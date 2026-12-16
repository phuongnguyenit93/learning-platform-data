# Applying Functional Techniques in Spring Applications While Keeping Component Lifecycles Clear

**Functional programming and object-oriented programming are not mutually exclusive.** In a Spring application, we still need objects to manage dependencies, bean lifecycles, database communication, and HTTP. At the same time, business rules can be expressed as **pure functions** taking immutable data and returning new results. Combining them makes the program easier to test while keeping clear who manages resources and when side effects occur.

The challenge is not replacing every Java method with a lambda. The challenge is **not confusing a singleton bean with a per-request object**, not accidentally capturing user state inside a shared bean's closure, and not letting Stream laziness or callbacks obscure transaction, resource, or error-handling boundaries.

This lesson belongs to the **Object-Oriented Integration** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. Examples use Spring Boot 3.x, Spring Framework 6.x, and Java 17 as context, focusing on enduring concepts: pure functions, immutable data, higher-order functions, composition, bean lifecycles, and side-effect control. Specific configuration syntax can be adjusted for the version in use.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **Spring bean lifecycles** from **business data lifecycles**, HTTP requests, and I/O resources.
- Design applications with **functional core, imperative shell**: a pure core processing values, a shell orchestrating effects.
- Use `record`, `List.copyOf`, `Function`, `Predicate`, `Optional`, and Streams without over-abstracting.
- Write singleton `@Service` beans **holding no per-request state**, ensuring contracts fit concurrent execution.
- Understand `singleton`, `prototype`, `request`, and `session` scopes and when `ObjectProvider` or scoped proxies are needed.
- Identify `@Transactional` boundaries, Spring AOP proxies, `@Async`, listeners, and side effects not rolled back by database transactions.
- Test business functions without booting Spring; test wiring and infrastructure at appropriate integration levels.

## 2. Two Different Questions: Who Manages Objects vs. Who Performs Calculations?

The **Spring container** answers questions such as: when are beans created, how do they depend on other beans, what is their scope, are there init/destroy callbacks, and is a method wrapped by a proxy?

**Functional design** answers: what data goes in, does the calculation depend on external state, can outputs be mutated through aliases, and can steps be composed and tested independently?

Do not treat these two sets of questions as if they were one.

| Layer | Primary concern | Examples |
| --- | --- | --- |
| Spring container | Creating, wiring, and managing beans | `@Service`, `@Repository`, `@Bean`, bean scopes |
| Application / use case | Orchestrating a task | Fetching product prices, calling quote function, saving order |
| Business core | Calculations, rules, and invariants | `calculateQuote(lines, rules)` |
| Infrastructure | Side effects and resources | Database, HTTP client, message broker |
| Request/response | Data at communication boundaries | JSON requests, HTTP status codes, DTOs |

**A bean is not automatically a pure function.** A `@Service` method can query a database, read a clock, or publish notifications. Conversely, **a pure function does not have to be registered as a bean**. Sometimes a static method or small value object suffices.

The right balance uses the container to manage **objects with dependencies/lifecycles**, and pure functions to manage **logic deterministic from input data**.

## 3. Functional Core / Imperative Shell Architecture

A pragmatic split:

- **Functional core:** functions accepting valid values, querying no external systems, mutating no external state, and returning results derivable from inputs.
- **Imperative shell:** receives requests, validates boundary data, queries adapters, invokes the pure core, manages transactions, and executes designed effects.

```mermaid
flowchart TD
    A["HTTP request"] --> B["Spring Controller"]
    B --> C["Application Service (singleton)"]
    C --> D["Catalog/Repository adapter (I/O)"]
    D --> C
    C --> E["Functional Core: pure quote calculation"]
    F["Immutable PricingRules bean"] --> E
    E --> C
    C --> G["HTTP response / event / persistence"]
```

Written as a formula:

```text
Result = PureCore(validated data, immutable configuration)

Application = read data + PureCore + write/output result
                  ^                         ^
              effectful                 effectful
```

From a functional programming standpoint, we deliberately keep **entry/exit points of side effects** outside the calculation core. This simplifies unit tests and clarifies root causes when I/O fails.

## 4. Spring Bean Lifecycle Differs from Request Lifecycle

By default, a Spring-managed bean has **singleton scope within a single ApplicationContext**. That means the container usually creates **one bean instance per bean definition in the context**, and reuses that reference wherever the bean is injected.

**Spring singleton does not mean JVM-wide singleton**, nor does it mean a new object is created for each request.

| Scope | When is the bean created/used? | Common confusion |
| --- | --- | --- |
| `singleton` (default) | One bean instance per definition in container | Concurrent requests call methods on the same bean |
| `prototype` | New instance created whenever container is asked for the bean | Direct injection into a singleton does **not** create a new instance per method call |
| `request` | Lives for one HTTP request in a compatible web environment | Exists only while an active request scope is present |
| `session` | Tied to an HTTP session | Multiple requests in the same session can access the same bean state |
| Application/websocket scopes | Depend on supporting environment | Do not use as a substitute for immutable business data |

Example:

```java
@Service
public class QuoteService {
    // Without another scope declared, QuoteService is a singleton.
}
```

Two HTTP requests can invoke `QuoteService.calculate` **concurrently on the exact same instance**. Spring does not automatically synchronize singleton bean methods to guard mutable fields.

This is a key reason to **keep per-request data in local variables** and store only stable dependencies/configurations in `final` service fields.

### 4.1. Singleton Safety Does Not Come from `final` on the Class

A service holding only dependencies:

```java
@Service
class StatelessPricingService {
    private final PriceCatalog catalog;
    private final PricingRules rules;

    StatelessPricingService(PriceCatalog catalog, PricingRules rules) {
        this.catalog = catalog;
        this.rules = rules;
    }

    Quote calculate(QuoteRequest request) {
        // Use local variables for request data.
        // Do not store request in a bean field.
        return calculateFromRequest(request);
    }
}
```

This is a **structural sketch**; helper types and functions will be defined in the complete example below. The key point is never storing `currentRequest` or `currentQuote` as bean fields. `final` on dependencies prevents reassigning references, yet **does not automatically make mutable dependencies immutable or thread-safe**.

A singleton service can still be unsafe if a dependency it uses shares unsynchronized mutable state. Evaluate all reachable objects the service relies on.

## 5. Designing the Pure Core with Immutable Value Types

Let us take the problem of quoting a shopping cart. Illustrative rules:

1. Each line item has an SKU, unit price in VND, and positive quantity.
2. Item subtotal equals the sum of `unitPriceVnd × quantity`.
3. Apply a `10%` item discount, taking the integer quotient in VND.
4. If the **post-discount** amount is below `300,000` VND, add `30,000` VND shipping fee.
5. On `long` overflow, throw an exception rather than silently recording a wrong amount.

Assume prices are **fetched server-side** from an authoritative source. Never trust client-submitted prices directly to finalize payment amounts.

Use Java `record` to represent data:

```java
import java.util.Objects;

record PricedLine(String sku, long unitPriceVnd, int quantity) {
    PricedLine {
        Objects.requireNonNull(sku, "sku");

        if (sku.isBlank() || unitPriceVnd < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid priced line");
        }
    }
}

record PricingRules(
        int discountPercent,
        long freeShippingAtVnd,
        long shippingFeeVnd
) {
    PricingRules {
        if (discountPercent < 0 || discountPercent > 100 ||
            freeShippingAtVnd < 0 || shippingFeeVnd < 0) {
            throw new IllegalArgumentException("Invalid pricing rules");
        }
    }
}

record Quote(
        long subtotalVnd,
        long discountVnd,
        long shippingFeeVnd,
        long totalVnd
) {}
```

`PricedLine` and `PricingRules` contain only `String` and primitives, with no getters returning mutable objects. These values work smoothly with pure functions. A `record` will **not automatically provide deep immutability** if its components are arrays or mutable `List`s; in that case, use defensive copies.

Calculation function:

```java
import java.util.List;
import java.util.Objects;

final class QuoteFunctions {
    private QuoteFunctions() {}

    static Quote calculate(
            List<PricedLine> input,
            PricingRules rules
    ) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(rules, "rules");

        List<PricedLine> lines = List.copyOf(input);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Cart is empty");
        }

        long subtotal = lines.stream()
                .mapToLong(line -> Math.multiplyExact(
                        line.unitPriceVnd(),
                        line.quantity()
                ))
                .reduce(0L, Math::addExact);

        long discount = Math.multiplyExact(
                subtotal,
                rules.discountPercent()
        ) / 100L;

        long afterDiscount = Math.subtractExact(
                subtotal,
                discount
        );

        long shipping = afterDiscount >= rules.freeShippingAtVnd()
                ? 0L
                : rules.shippingFeeVnd();

        long total = Math.addExact(afterDiscount, shipping);

        return new Quote(subtotal, discount, shipping, total);
    }
}
```

With lines `BOOK × 2` at `100,000` VND and `PEN × 1` at `40,000` VND:

| Step | Value |
| --- | ---: |
| Merchandise subtotal | 240,000 VND |
| 10% discount | 24,000 VND |
| Subtotal after discount | 216,000 VND |
| Shipping fee | 30,000 VND |
| Total quote | 246,000 VND |

Why can `QuoteFunctions.calculate` be considered pure within valid inputs?

- Reads no database, clock, shared mutable variables, or Spring context.
- Does not mutate the source list or modify `PricedLine`.
- Calculation rules are explicitly passed via `PricingRules`.
- Given identical `input` and `rules`, returns identical results or the same arithmetic/validation error per contract.

`List.copyOf` snapshots the container, yet does not capture atomically if another thread concurrently modifies `input`; in real applications, ownership or boundary snapshots must be properly managed.

**Note:** This discount formula is an illustrative rule. Real financial applications must clearly define units, rounding, stacking order of promotions, fees, and large-amount handling. A pure function can still implement **the wrong business policy** if the initial rule design is flawed.

## 6. Spring Boot 3 / Java 17 Example: From Request to Pure Function

To see clearly how the container and business logic collaborate, here is a small Spring MVC application. The example uses `spring-boot-starter-web`, runs on Java 17, and intentionally uses a static in-memory catalog without introducing a real database or payment flow.

Place the entire example in `FunctionalQuoteApplication.java` under package `example.functional`. Static nested classes keep the snippet self-contained; in real projects, split types into separate files by module/layer.

```java
package example.functional;

import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.OptionalLong;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Repository;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@SpringBootApplication
public class FunctionalQuoteApplication {

    public static void main(String[] args) {
        SpringApplication.run(FunctionalQuoteApplication.class, args);
    }

    // -------- HTTP request --------

    public record RequestedLine(String sku, int quantity) {
        public RequestedLine {
            if (sku == null || sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid requested line"
                );
            }
        }
    }

    public record QuoteRequest(List<RequestedLine> lines) {
        public QuoteRequest {
            if (lines == null || lines.isEmpty() ||
                    lines.stream().anyMatch(Objects::isNull)) {
                throw new IllegalArgumentException("Invalid cart");
            }
            lines = List.copyOf(lines);
        }
    }

    // -------- Immutable domain values --------

    public record PricedLine(
            String sku,
            long unitPriceVnd,
            int quantity
    ) {
        public PricedLine {
            if (sku == null || sku.isBlank() ||
                    unitPriceVnd < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid priced line"
                );
            }
        }
    }

    public record PricingRules(
            int discountPercent,
            long freeShippingAtVnd,
            long shippingFeeVnd
    ) {
        public PricingRules {
            if (discountPercent < 0 || discountPercent > 100 ||
                    freeShippingAtVnd < 0 || shippingFeeVnd < 0) {
                throw new IllegalArgumentException(
                        "Invalid pricing rules"
                );
            }
        }
    }

    public record Quote(
            long subtotalVnd,
            long discountVnd,
            long shippingFeeVnd,
            long totalVnd
    ) {}

    // -------- Functional core: no Spring dependency --------

    public static final class QuoteFunctions {
        private QuoteFunctions() {}

        public static Quote calculate(
                List<PricedLine> source,
                PricingRules rules
        ) {
            Objects.requireNonNull(source, "source");
            Objects.requireNonNull(rules, "rules");
            List<PricedLine> lines = List.copyOf(source);

            if (lines.isEmpty()) {
                throw new IllegalArgumentException("Cart is empty");
            }

            long subtotal = lines.stream()
                    .mapToLong(line -> Math.multiplyExact(
                            line.unitPriceVnd(),
                            line.quantity()
                    ))
                    .reduce(0L, Math::addExact);

            long discount = Math.multiplyExact(
                    subtotal,
                    rules.discountPercent()
            ) / 100L;

            long afterDiscount =
                    Math.subtractExact(subtotal, discount);

            long shipping =
                    afterDiscount >= rules.freeShippingAtVnd()
                            ? 0L
                            : rules.shippingFeeVnd();

            return new Quote(
                    subtotal,
                    discount,
                    shipping,
                    Math.addExact(afterDiscount, shipping)
            );
        }
    }

    // -------- Port + adapter: read prices server-side --------

    public interface PriceCatalog {
        OptionalLong findUnitPriceVnd(String sku);
    }

    @Repository
    public static class FixedPriceCatalog implements PriceCatalog {
        private final Map<String, Long> prices = Map.of(
                "BOOK", 100_000L,
                "PEN", 40_000L
        );

        @Override
        public OptionalLong findUnitPriceVnd(String sku) {
            Long price = prices.get(sku);
            return price == null
                    ? OptionalLong.empty()
                    : OptionalLong.of(price);
        }
    }

    // -------- Application shell: orchestrate dependencies --------

    @Service
    public static class QuoteService {
        private final PriceCatalog catalog;
        private final PricingRules rules;

        public QuoteService(
                PriceCatalog catalog,
                PricingRules rules
        ) {
            this.catalog = catalog;
            this.rules = rules;
        }

        public Quote calculate(QuoteRequest request) {
            Objects.requireNonNull(request, "request");

            List<PricedLine> pricedLines =
                    request.lines().stream()
                            .map(line -> new PricedLine(
                                    line.sku(),
                                    catalog.findUnitPriceVnd(line.sku())
                                            .orElseThrow(() ->
                                                    new IllegalArgumentException(
                                                            "Unknown SKU: " +
                                                            line.sku()
                                                    )
                                            ),
                                    line.quantity()
                            ))
                            .toList();

            return QuoteFunctions.calculate(pricedLines, rules);
        }
    }

    // -------- HTTP adapter --------

    @RestController
    @RequestMapping("/quotes")
    public static class QuoteController {
        private final QuoteService service;

        public QuoteController(QuoteService service) {
            this.service = service;
        }

        @PostMapping
        public Quote create(@RequestBody QuoteRequest request) {
            return service.calculate(request);
        }
    }

    @RestControllerAdvice
    public static class QuoteErrors {
        @ExceptionHandler(IllegalArgumentException.class)
        public ResponseEntity<Map<String, String>> badInput(
                IllegalArgumentException error
        ) {
            return ResponseEntity.badRequest().body(
                    Map.of("error", error.getMessage())
            );
        }
    }

    // -------- Spring manages immutable configuration --------

    @Configuration(proxyBeanMethods = false)
    public static class PricingConfiguration {
        @Bean
        public PricingRules pricingRules() {
            return new PricingRules(10, 300_000, 30_000);
        }
    }
}
```

Illustrative request:

```http
POST /quotes HTTP/1.1
Content-Type: application/json

{
  "lines": [
    { "sku": "BOOK", "quantity": 2 },
    { "sku": "PEN", "quantity": 1 }
  ]
}
```

Business outcome:

```json
{
  "subtotalVnd": 240000,
  "discountVnd": 24000,
  "shippingFeeVnd": 30000,
  "totalVnd": 246000
}
```

### 6.1. Which Components Have a Spring Lifecycle?

| Component | Who manages lifecycle? | Holds per-request state? |
| --- | --- | --- |
| `QuoteController` | Spring, default singleton bean | No |
| `QuoteService` | Spring, default singleton bean | No; holds only `final` dependencies |
| `FixedPriceCatalog` | Spring, default singleton bean | Holds unmodifiable `Map.of` |
| `PricingRules` | Spring creates via `@Bean`; default singleton | Immutable record |
| `QuoteFunctions` | **Not a bean**; Java class with static method | No |
| `QuoteRequest`, `RequestedLine` | Created from HTTP data during binding | Per-request data |
| `PricedLine` and `Quote` | Created during business call | Value data for that calculation |

Even though `QuoteService` is a singleton, every call to `calculate` gets its own local `request` and `pricedLines` variables. Per-request state is **never written to a field** on the service.

### 6.2. Why Doesn't the Controller Calculate Prices Directly?

The controller focuses on HTTP. `QuoteService` orchestrates fetching prices from `PriceCatalog` and calling the pure function. `QuoteFunctions` focuses on calculation rules.

This allows swapping `FixedPriceCatalog` for a JDBC/JPA adapter or HTTP client **without editing the quote formula**. Conversely, when changing discount rules, tests for `QuoteFunctions` run without booting a Spring context.

### 6.3. Intentional Limitations of the Example

- The catalog is fixed in-memory data, not a database or time-varying product prices.
- `PricingRules` is built from constants to highlight lifecycle; real applications can bind config via `@ConfigurationProperties`, validate values, and define config-reload policies.
- `QuoteErrors` illustrates mapping one input error to HTTP 400; JSON parse errors may be wrapped by Spring MVC in different exception types, so production APIs need fuller HTTP-boundary error handling.
- `ArithmeticException` from overflow does not automatically become a 400 input error. Classification, logging, and responses when monetary calculations exceed bounds must be defined.
- There is no tax, inventory, stacked promotions, or order persistence; do not use this demo as a production payment system.

## 7. Singleton Beans Can Hold Functions, Not Request State

A dangerous mistake:

```java
@Service
class UnsafeCartService {
    private List<String> currentSkus;

    void start(List<String> skus) {
        this.currentSkus = skus;
    }

    int count() {
        return currentSkus.size();
    }
}
```

Suppose request A calls `start(["BOOK"])`, request B calls `start(["PEN", "BAG"])`, and then A calls `count()`. Both use **the same singleton instance**, so A can receive B's result.

Adding `final` to the list reference will not fix this if the list itself is still mutated. Nor should you blindly add `synchronized` to the whole service to “isolate each request”: that creates bottlenecks and fails to define boundaries across multi-method use cases.

A simpler way is passing data via **parameters**:

```java
@Service
class SafeCartService {
    int count(List<String> skus) {
        return skus.size();
    }
}
```

Here no request state is stored on the bean. If the input source is mutable and could be modified from another thread, the application must also define ownership, snapshots, and concurrency guarantees at the proper boundary.

### 7.1. Closures Can Also Hold Dangerous References

Lambdas are values that can capture data:

```java
List<String> skus = new ArrayList<>(List.of("BOOK"));

Supplier<Integer> countLater = () -> skus.size();

skus.add("PEN");
System.out.println(countLater.get()); // 2
```

`skus` is an effectively final local variable, yet **the `ArrayList` object it points to remains mutable**. The lambda holds a reference, not an immutable snapshot of list contents.

Stashing `countLater` in a singleton field, cache, or async queue risks dragging request data and mutable state beyond their intended lifetime.

When computation truly needs to be deferred, take a snapshot:

```java
List<String> snapshot = List.copyOf(skus);
Supplier<Integer> stableCount = () -> snapshot.size();
```

With immutable `String` elements, this snapshot's content is stable. If elements are mutable objects, defensive measures must continue at the element level.

## 8. Choose Scopes by State Semantics, Not Syntactic Preference

Not everything should be a singleton. Yet you should also not switch a service to request scope just because poor design left it holding per-request state.

### 8.1. When Is Request Scope Needed?

Some information genuinely belongs to a request lifecycle, such as an object aggregating metadata provided through the container:

```java
import jakarta.servlet.http.HttpServletRequest;

import org.springframework.context.annotation.ScopedProxyMode;
import org.springframework.stereotype.Component;
import org.springframework.web.context.annotation.RequestScope;

@Component
@RequestScope(proxyMode = ScopedProxyMode.TARGET_CLASS)
class RequestTrace {
    private final String traceId;

    RequestTrace(HttpServletRequest request) {
        String header = request.getHeader("X-Trace-Id");
        this.traceId = header == null ? "" : header;
    }

    String traceId() {
        return traceId;
    }
}
```

With request scope, each HTTP request can receive its own `RequestTrace` object. When a singleton bean needs to reference a request-scoped bean, a **scoped proxy** resolves the target object in the current request.

Still, do not be misled:

- Injecting a proxy into a singleton **does not make the singleton request-scoped**.
- Request scope requires an active request context; invoking it from a background thread without context can fail.
- Security data or access rights must still be authenticated; headers like `X-Trace-Id` are not trustworthy on their own.
- Passing an immutable value via parameters is usually simpler than overusing scoped beans throughout the business core.

### 8.2. Prototype Is Not Recreated on Every Service Method Call

Consider a bean:

```java
@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
class WorkBuffer {
    // State used for a single task.
}
```

If `WorkBuffer` is injected directly into a **singleton service**'s constructor, that dependency is typically resolved once when the singleton is created. Spring does not automatically create a fresh `WorkBuffer` on each call to a service method.

To fetch a new prototype on demand, use an explicit lookup mechanism such as `ObjectProvider`:

```java
import org.springframework.beans.factory.ObjectProvider;

@Service
class BufferService {
    private final ObjectProvider<WorkBuffer> buffers;

    BufferService(ObjectProvider<WorkBuffer> buffers) {
        this.buffers = buffers;
    }

    void handleOneTask() {
        WorkBuffer buffer = buffers.getObject();
        // Each getObject call requests a prototype instance.
    }
}
```

The Spring container generally handles creation and initialization of prototypes; **it does not track or invoke destruction callbacks for prototype instances** the way it does for singletons. If a prototype holds closeable resources, consumers must clearly own cleanup.

**Trade-off:** When a task only needs local variables or immutable records, do not create a prototype bean. Use prototype only when an object genuinely has its own state/lifecycle and needs container-assisted dependency injection.

### 8.3. Session Scope Does Not Guarantee Concurrency Safety

A single session can have multiple concurrent requests. If a session-scoped bean has mutable fields, using this scope does not eliminate race conditions. You still need proper state modeling, synchronization, or storage strategies.

In short: **scope is a bean ownership rule**, not a promise that bean state is immutable or thread-safe.

## 9. Constructor Injection Separates Functionality from Infrastructure

Dependency injection works best when every bean's dependencies are **explicit**:

```java
@Service
class NotificationUseCase {
    private final MessageGateway gateway;
    private final MessageFormatter formatter;

    NotificationUseCase(
            MessageGateway gateway,
            MessageFormatter formatter
    ) {
        this.gateway = gateway;
        this.formatter = formatter;
    }

    void send(Notification notification) {
        String text = formatter.format(notification);
        gateway.send(text);
    }
}
```

This snippet illustrates a structure; `MessageGateway`, `MessageFormatter`, and `Notification` are application-defined domain types.

- `formatter.format` should be a pure transformation: `Notification → String`.
- `gateway.send` is a side effect belonging to the adapter.
- `NotificationUseCase` coordinates both responsibilities without holding per-request state.
- Constructor injection lets unit tests supply fakes/stubs instead of booting a Spring context.

A class with a **single constructor** does not require `@Autowired` in modern Spring for constructor injection.

### 9.1. Should You Inject `Function`/`Predicate` Directly?

You can define a bean with a functional interface type:

```java
@Configuration(proxyBeanMethods = false)
class DiscountFunctions {
    @Bean
    UnaryOperator<Long> cappedAtMillion() {
        return amount -> Math.min(amount, 1_000_000L);
    }
}
```

However, when multiple `Function<A,B>` or `Predicate<T>` beans share the same generic signature, injection becomes ambiguous and requires `@Qualifier` or a specialized interface type.

More importantly, a business name is usually more valuable than a generic `Function` type:

```java
@FunctionalInterface
interface DiscountPolicy {
    long discountFor(long subtotalVnd);
}
```

If this is a **policy configured/swapped** per environment, registering it as a bean may make sense. Yet if it is just a one-line helper with no dependencies or lifecycle, registering it in the Spring container adds unnecessary bean clutter.

**Rule of thumb:** Do not turn every lambda into a bean, and do not forget to define pure operation contracts just because you used `@Component`.

## 10. Initialization and Destruction Lifecycles: Proper Place for Resource-Management Effects

Spring supports lifecycle callbacks such as `@PostConstruct` and `@PreDestroy`:

```java
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
class ManagedClient {
    @PostConstruct
    void initialize() {
        // Initialize resources / validate configuration.
    }

    @PreDestroy
    void shutdown() {
        // Close resources owned by this bean.
    }
}
```

Notes:

- Constructors should prioritize establishing invariants and dependencies. Pure calculation functions should not depend on Spring having invoked lifecycle callbacks.
- Some startup I/O initialization may belong in a lifecycle hook or managed startup mechanism; when retries/health-checks are needed, design for operational behavior rather than putting arbitrary I/O in constructors.
- For Spring-managed singletons, the container is typically responsible for invoking destroy callbacks during normal context shutdown.
- Prototypes follow different destruction rules; request/session-scoped resources must also be managed per scope contract.
- `@PreDestroy` is not guaranteed to run if the process terminates abruptly. Do not rely on it as the sole mechanism for finalizing critical transactions or dispatching vital events.

A `Supplier` or lambda expression **has no independent Spring lifecycle** unless itself registered as a bean or attached to a lifecycle-managed component. Capturing an `InputStream` or transaction inside a closure for later use easily leaks resources.

## 11. `@Transactional`: Effect Boundary, Not a Property of Pure Functions

When a database is involved, transactions belong to the **application shell/persistence boundary**, not hidden inside value-calculation formulas.

Illustrative example with a DB-persisting repository:

```java
@Service
class CheckoutService {
    private final DatabaseOrders orders;
    private final QuoteCalculator calculator;

    CheckoutService(
            DatabaseOrders orders,
            QuoteCalculator calculator
    ) {
        this.orders = orders;
        this.calculator = calculator;
    }

    @Transactional
    public SavedOrder checkout(CheckoutCommand command) {
        Quote quote = calculator.calculate(command);
        return orders.save(command, quote);
    }
}
```

`DatabaseOrders`, `QuoteCalculator`, `CheckoutCommand`, and `SavedOrder` are application interface boundaries, not built-in Spring classes. Key points:

- `QuoteCalculator.calculate` can be a pure function if it only accepts prepared data.
- `orders.save` is an I/O operation inside the transaction scope.
- `@Transactional` ties into Spring's transaction management, normally operating via a **proxy**.
- Having `@Transactional` does not mean external systems like HTTP APIs or message brokers automatically roll back with the database transaction.

### 11.1. Spring AOP Proxies and Self-Invocation

In standard proxy-based Spring configurations, calls must **go through the proxy** to trigger advice:

```java
@Service
class InvoiceService {

    public void process() {
        persist(); // self-invocation: calls through this, bypassing proxy.
    }

    @Transactional
    public void persist() {
        // Database operations.
    }
}
```

If `process()` is called through the proxy, the internal call to `persist()` is still a call on `this`, so **`persist()`'s transaction advice is not applied independently** in standard proxy mode. Never assume a new transaction starts merely because an internal method carries the annotation.

Similarly, a method reference `this::persist` does not “turn” the current object into a proxy when the callback runs. Place transaction boundaries on bean methods invoked through proxies or use an explicit transaction-management mechanism.

Spring also has constraints depending on proxy mode, method interceptability, and transaction configuration. Do not annotate `private` helpers assuming the proxy will intercept them.

### 11.2. Side Effects Outside Transactions

Consider a workflow:

```text
Save order to DB → send email → commit DB
```

If the email is sent yet the DB transaction rolls back, **Spring cannot unsend the email**. If the DB commits yet the process dies before sending the email, the notification can be lost.

For events requiring durability, consider a **transactional outbox**: write both business data and an event record in the same DB transaction; a separate worker reads the outbox and delivers events with retry/idempotency policies. `@TransactionalEventListener(phase = AFTER_COMMIT)` defers a listener until after commit, yet **does not provide durability across process crashes**.

Connection to functional programming: **the pure core produces results or describes events to emit**, while the shell decides **when and how** to execute effects, avoiding confusion between computation and transactions.

## 12. Lazy Evaluation and Transaction/Resource Lifetimes

`Stream` is typically lazy: `map`/`filter` run only when a terminal operation executes. This is useful, yet dangerous if a Stream is constructed inside a transaction and **consumed after the transaction closes**.

Design to avoid:

```java
@Service
class ReportService {
    private final StreamingRepository repository;

    ReportService(StreamingRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Stream<OrderRow> getRows() {
        return repository.streamRows();
    }
}
```

`StreamingRepository` and `OrderRow` here are hypothetical application APIs. If `streamRows()` returns a Stream backed by DB connections or a persistence context, returning the stream out of the method can cause the caller to consume it **after the transaction boundary has ended**.

A usually safer approach is running the terminal operation **inside the resource boundary** and returning materialized data:

```java
@Transactional(readOnly = true)
public List<OrderSummary> listSummaries() {
    try (Stream<OrderRow> rows = repository.streamRows()) {
        return rows
                .map(row -> new OrderSummary(
                        row.id(),
                        row.amountVnd()
                ))
                .toList();
    }
}
```

This assumes the repository-returned Stream supports `close()` to release resources and `OrderSummary` is a value holding no lazy JPA objects.

**Two points to remember:**

1. `@Transactional` only scopes the method actually invoked through the transaction infrastructure; it does not extend indefinitely over a returned Stream's lifetime.
2. `Stream.toList()` materializes data. It does not automatically close every I/O Stream; closeable sources must be managed via `try-with-resources` or equivalent.

In systems with huge datasets, calling `toList()` to hold everything in RAM may not fit. You can consume chunks **inside the transaction/resource scope** and stream outputs using an appropriate protocol, provided backpressure, pagination, errors, and memory limits are intentionally designed.

## 13. `@Async`, Threads, and Request Scope: Context Does Not Migrate Automatically

When a singleton bean calls an `@Async` method through a properly configured proxy, work can run on a different executor thread. However, **beans or data tied to an HTTP request do not automatically remain valid on background threads**.

Capturing references to `HttpServletRequest`, request-scoped beans, or entities bound to a persistence context and using them after the request/transaction ends is dangerous.

A pragmatic approach is **converting needed data into immutable values before handing off to background tasks**:

```java
record AuditCommand(
        String orderId,
        String actorId,
        long amountVnd
) {}

AuditCommand command = new AuditCommand(
        orderId,
        actorId,
        amountVnd
);

// Submit standalone value to background task via managed API.
// auditDispatcher.submit(command);
```

Instead of:

```java
// Avoid: callback drags request or mutable state out of scope.
// auditDispatcher.submit(() -> requestScopedBean.readAndSend());
```

If a workflow needs transactions, user identity, trace context, or security context across threads, **propagate/restore context via supported mechanisms** rather than assuming `ThreadLocal` or request-thread scope is present.

**Distinction:** `java.util.stream.Stream` is not Spring WebFlux's Reactor `Mono`/`Flux`. Reactor types have their own subscription, scheduler, and async model. Never convert a blocking API to reactive by wrapping it in a lambda and invoking it directly on the event loop, or treat `parallelStream()` as a network-task orchestrator.

## 14. `Optional` and `Result` at Domain/Adapter Boundaries

Pure functions compose cleanly when **absence of a valid result** is distinguished from **failure**.

Catalog port example:

```java
interface PriceCatalog {
    OptionalLong findUnitPriceVnd(String sku);
}
```

- `OptionalLong.empty()`: SKU is absent from the catalog under this contract.
- Exceptions from database or HTTP: source access failures, which should not all be converted into empty.
- Negative price: model invariant violation, to be checked at data/pricing boundaries.

When bridging from adapter to core:

```java
long unitPrice = catalog.findUnitPriceVnd(sku)
        .orElseThrow(() ->
                new UnknownProductException(sku)
        );
```

`UnknownProductException` is an application-defined business exception, not a built-in Spring class. In the HTTP adapter, map it to an appropriate status code. Keep `ResponseEntity` or `HttpStatus` out of the pure domain.

When multiple failure modes should be **returned as data**, use a sealed interface:

```java
sealed interface QuoteOutcome
        permits QuoteSucceeded, QuoteRejected {}

record QuoteSucceeded(Quote value) implements QuoteOutcome {}

record QuoteRejected(String reason) implements QuoteOutcome {}
```

Yet do not wrap every call in `Result` if a single error path is handled cleanly via exceptions or absent values. Pick error models based on **business rules and composability**, not syntactic fashion.

## 15. Test Pure Functions First, Test Spring Wiring Second

A major benefit of this design is verifying pricing rules **without starting the container**.

### 15.1. Unit Testing the Business Core

JUnit 5 example for types in `FunctionalQuoteApplication`:

```java
package example.functional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.Test;

import example.functional.FunctionalQuoteApplication.PricedLine;
import example.functional.FunctionalQuoteApplication.PricingRules;
import example.functional.FunctionalQuoteApplication.Quote;
import example.functional.FunctionalQuoteApplication.QuoteFunctions;

class QuoteFunctionsTest {

    @Test
    void computesQuoteFromImmutableInputs() {
        List<PricedLine> lines = List.of(
                new PricedLine("BOOK", 100_000L, 2),
                new PricedLine("PEN", 40_000L, 1)
        );

        PricingRules rules =
                new PricingRules(10, 300_000L, 30_000L);

        Quote result = QuoteFunctions.calculate(lines, rules);

        assertEquals(
                new Quote(240_000L, 24_000L, 30_000L, 246_000L),
                result
        );
    }

    @Test
    void rejectsInvalidAmount() {
        PricingRules rules =
                new PricingRules(10, 300_000L, 30_000L);

        assertThrows(
                ArithmeticException.class,
                () -> QuoteFunctions.calculate(
                        List.of(new PricedLine(
                                "EXPENSIVE",
                                Long.MAX_VALUE,
                                2
                        )),
                        rules
                )
        );
    }
}
```

The test needs no `@SpringBootTest`: `QuoteFunctions` has no Spring, database, or network dependencies. This clearly demonstrates that calculation logic is decoupled from the container.

### 15.2. Unit Testing the Service with a Fake Adapter

Because `QuoteService` receives dependencies via constructor, a fake catalog can be passed directly:

```java
import java.util.OptionalLong;

import example.functional.FunctionalQuoteApplication.*;

PriceCatalog fake = sku ->
        "BOOK".equals(sku)
                ? OptionalLong.of(100_000L)
                : OptionalLong.empty();

QuoteService service = new QuoteService(
        fake,
        new PricingRules(10, 300_000L, 30_000L)
);

Quote quote = service.calculate(
        new QuoteRequest(List.of(new RequestedLine("BOOK", 2)))
);

System.out.println(quote.totalVnd()); // 210000
```

Inputs have merchandise subtotal `200,000` VND, discount `20,000` VND, leaving `180,000` VND plus `30,000` VND shipping, totaling `210,000` VND.

**Note:** This snippet is an illustration runnable inside a test method; to compile as a standalone Java file, place statements inside an appropriate method/class. No Spring context is required to verify orchestration logic against fake ports.

### 15.3. When Are Spring Integration Tests Needed?

Use `@SpringBootTest` or test slices like `@WebMvcTest` and `@DataJpaTest` to test what **only the container/infrastructure provides**:

- Wiring of `@Bean`, `@Component`, qualifiers, and configuration properties.
- JSON handling, validation, HTTP status codes, and exception handlers.
- Transaction proxies, database mappings, and lifecycle callbacks.
- Scope/proxy interactions with HTTP requests.
- Real infrastructure connections or security behaviors.

Do not use `@SpringBootTest` for every `Math.addExact` calculation or list filter. Spring-booting tests are slower and uncover fewer pure-logic bugs than focused unit tests with explicit input data.

## 16. Using Higher-Order Functions and Composition in the Right Places

A goal of the functional programming module is knowing when to pick meaningful **higher-order functions** and **composition**.

For example, order-selection rules expressed via `Predicate`s:

```java
record Order(String id, boolean paid, long amountVnd) {}

Predicate<Order> isPaid = Order::paid;
Predicate<Order> highValue =
        order -> order.amountVnd() >= 300_000L;

Predicate<Order> eligible =
        isPaid.and(highValue);

List<Order> selected = orders.stream()
        .filter(eligible)
        .toList();
```

This shows function shapes; `orders` and `Order` are assumed to be in scope. When predicates are pure functions, separating and composing them makes each rule easy to test.

There is no need to create `IsPaidPredicate` and `HighValuePredicate` beans just for two functions. Conversely, if a rule is a configurable strategy or has special dependencies, a Spring-injected business interface can fit well.

### 16.1. Do Not Turn Pipelines into Hard-to-Track Effect Runners

Avoid:

```java
List<Receipt> receipts = orders.stream()
        .map(order -> paymentGateway.charge(order))
        .toList();
```

If `charge` actually sends payment requests, `map` becomes a side-effecting step, while the pipeline's name and shape mislead readers into thinking it is purely data transformation. Furthermore, switching `toList` to `count` or `findFirst` alters how often/when the mapper runs; with parallel streams, ordering and concurrency also change.

If the goal is **creating payment requests**, map purely into immutable `PaymentCommand`s. Then the application shell executes the commands under proper transaction, idempotency, retry, and error-handling policies.

What to avoid is hiding money transfers or DB writes inside an expression meant to “filter, map, and collect,” not banning all I/O in programs that use Streams.

## 17. Decision Table for Combining OOP and FP in Spring

| Need | Suitable placement | Reason |
| --- | --- | --- |
| Compute totals, discounts, taxes from deterministic rules | Pure function / pure domain service | Easy to test, data-driven reasoning |
| Validate value invariants | Record constructor or pure validator | Keep invalid values out of the core |
| Look up products from DB/HTTP | Repository/adapter | Clear boundaries for I/O and infrastructure errors |
| Orchestrate a use case | Stateless singleton `@Service` | Constructor DI, wires dependencies, manages transactions |
| Accept and return HTTP | `@RestController` | Keeps framework types out of domain |
| Configure stable policies | `@Bean` / `@ConfigurationProperties` returning immutable objects | Lifecycle/configuration managed by container |
| Per-request values | Parameters, immutable DTOs; request scope when truly needed | Avoids holding state in singletons |
| Mutable objects created fresh per container request | Prototype + `ObjectProvider` when justified | Clear allocation and release points |
| Open/close connections, files, transactions | Adapter or resource scope | Keeps resources out of closures |
| Reliably emit events post-commit | Outbox/worker with retry mechanism | DB transactions do not cover network |
| Parallel computations on independent data | Pure pipelines, associative reductions | Avoids races and ordering effects |
| Long-running async workflows | Suitable executor/queue/reactive pipeline | Manages context, errors, retries, cancellation, resources |

The goal is keeping **data flow** and **side-effect flow** clear enough that maintainers can pinpoint what belongs to the domain, what to the container, and what to infrastructure.

## 18. Common Design Mistakes

**“Annotating `@Service` makes every call thread-safe.”** No. Singleton scope allows multiple requests to invoke the same bean; shared mutable state must be handled explicitly.

**“Spring creates a new singleton service per HTTP request.”** No. Singleton is the default within the ApplicationContext, not per request.

**“Using lambdas makes a method pure.”** No. Lambdas can write to databases, increment counters, or make network calls; purity depends on behavior.

**“Every function must be a `@Bean` to be managed.”** No. Small pure functions with no dependencies or lifecycles can be plain methods/modules.

**“Switching a bean to prototype creates a new instance on every method call.”** No. Injecting a prototype into a singleton usually resolves once when the singleton is built; use `ObjectProvider` or equivalent when fresh instances are needed per call.

**“Request-scoped beans can be held and used in background tasks.”** Never assume that. Request scope has a bounded lifetime; background threads may lack an active request context.

**“`@Transactional` on an internal method always activates.”** Not in standard Spring AOP proxy mode when self-invocation bypasses the proxy.

**“DB transactions automatically roll back sent emails.”** No. Effects outside the database do not become part of the DB transaction just by sitting inside a `@Transactional` method.

**“A Stream created inside a transaction can be returned and consumed anytime.”** Never assume that. Streams tied to connections/persistence contexts can become invalid once the transaction method exits.

**“Using `forEachOrdered` makes the entire parallel pipeline safe.”** No. It only constrains terminal action ordering; intermediate callbacks can still run concurrently and race.

**“A record is always deeply immutable.”** No. If a record contains mutable `List`s, arrays, or nested objects with setters, defensive copying/validation is needed.

**“Every error should become `Optional.empty()` to write functional code.”** No. `Optional` expresses absence; I/O failures, invalid inputs, and invariant violations need intentional error models.

**“Tests with a Spring context are always better than unit tests.”** No. Pure cores should be tested directly; integration tests are for wiring, proxies, transactions, and framework mechanisms.

## 19. Practice Exercises

### Exercise 1 — Choose Bean vs. Pure Function

Given three requirements:

1. Round a monetary amount according to a fixed rule.
2. Fetch exchange rates from an external API.
3. Generate transaction IDs from a database.

Indicate which responsibility belongs in the pure core and which in adapters/application shell. Explain why a calculation function may not need `@Component`.

### Exercise 2 — Spot a Race Condition in a Singleton

```java
@Service
class ReportService {
    private String currentUserId;

    void begin(String userId) {
        currentUserId = userId;
    }

    String ownerOfReport() {
        return currentUserId;
    }
}
```

Describe an execution schedule with two requests where user A receives user B's data. Fix the API to accept `userId` as a parameter and return results without storing fields. If obtaining user ID relies on a security context, point out where to turn it into an authenticated value.

### Exercise 3 — Extract a Functional Core

A `@Service` method queries a repository for products, computes promotions, logs, and builds an HTTP response. Split it into:

- Product query port.
- Pure function computing quotes from validated prices.
- Coordinating application service.
- Controller mapping results/errors to HTTP.

State which data should be immutable records and why `ResponseEntity` should stay out of the domain.

### Exercise 4 — Prototype and `ObjectProvider`

Explain why:

```java
@Service
class ExportService {
    private final MutableBuffer buffer;

    ExportService(MutableBuffer buffer) {
        this.buffer = buffer;
    }
}
```

does not create a fresh buffer per method call merely because `MutableBuffer` is prototype-scoped. Rewrite using `ObjectProvider<MutableBuffer>`, or drop the bean if local variables suffice.

### Exercise 5 — Transaction Proxy

Given a bean whose `process()` calls `this.persist()`, where only `persist()` is annotated `@Transactional`. Explain why transaction advice may not run on the internal call. Propose a separate service owning the transactional method or placing `@Transactional` on the proxy-invoked use-case entry point.

### Exercise 6 — Streams and Resource Lifetimes

A repository returns `Stream<OrderEntity>` backed by a DB connection. The service has `@Transactional` yet returns the Stream for the controller to call `toList` later. What is the problem? Redesign to consume the Stream inside the transaction and return an immutable `List<OrderSummary>`, or use a streaming mechanism with explicit resource management.

### Exercise 7 — Outbox and Side Effects

An order commits successfully yet the notification email is not sent because the process crashes. Why is `@TransactionalEventListener(AFTER_COMMIT)` alone insufficient to guarantee no lost events? Describe the outbox pattern with a transaction saving order + event, an event-sending worker, retries, and idempotency requirements.

### Exercise 8 — Testing Without Booting Spring

Using `QuoteFunctions.calculate`, write tests for:

- A two-line cart totaling `240,000` VND.
- Free-shipping threshold evaluated **after discount**.
- Rejecting quantity `0`.
- Overflow when `unitPriceVnd × quantity` exceeds `long`.

Then pick one Spring-only integration test: e.g., verifying `PricingRules` is injected properly or error JSON maps per the HTTP contract.

### Self-Check Question

**If a singleton service has only `final` fields, can we conclude all its methods are pure and thread-safe?**

**No.** `final` prevents field reassignment yet does not guarantee referenced dependencies are immutable, does not prevent I/O, and does not stop clock or external state access. You must examine actual data read/written, bean scope, and concurrent invocation patterns.

## 20. Summary

Combining functional programming with Spring does not mean replacing the entire object-oriented architecture with lambdas. It means **putting pure computations where data-based reasoning works** and **putting dependencies, scopes, transactions, I/O, and resources where lifecycles are explicit**.

Keep `@Service` beans stateless by default, pass request data via parameters/immutable records, use constructor injection to keep dependencies visible, and write business logic as functions accepting values and returning results. When stateful beans are needed, pick scopes based on **real ownership and lifecycles**; when I/O is needed, structure it in the shell with proper error, transaction, concurrency, and resource management.

With this design, Spring handles what the container excels at, while functional programming thinking brings **determinism, composability, and testability** to the business core—two models complementing rather than conflicting with each other.
