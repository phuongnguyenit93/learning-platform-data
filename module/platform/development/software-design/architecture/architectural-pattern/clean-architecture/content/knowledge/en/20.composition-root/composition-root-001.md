# Composition Root as the Place to Wire Implementations into a Runnable Application

## 1. A System with Enough Interfaces Can Still Fail to Run

Suppose you have split a shipping quote issuance feature into components:

- Domain has `Order`, `ShippingQuote`, and the fee calculation policy.
- Use case has `QuoteShippingInputPort` and `QuoteShippingInteractor`.
- Application defines `OrderReader`, `QuoteStore`, and `QuoteIdGenerator`.
- Adapters implement the ports using JDBC, an API, or in-memory storage.
- Controller/CLI only calls the input port.

These classes can compile individually, yet **there is no object graph**: who creates `QuoteShippingInteractor`, which `OrderReader` is passed in, which clock is provided, when is the connection pool opened, and how are resources closed?

If each class resolves dependencies on its own via `new` or container lookups, the system easily ends up with hidden dependencies, dependency cycles, environment misconfigurations, and policy classes tightly coupled to infrastructure.

The **composition root** is the place where **concrete implementations are chosen, dependencies are created/configured, and they are assembled into a working application**. It usually resides at the **entry point/startup** of an application or a process, outside the policy layers.

Anti-pattern example:

```java
// Anti-example: controller knows about and creates infrastructure itself.
public final class ShippingController {
    public QuoteShippingResult quote(String orderId) {
        OrderReader orders = new JdbcOrderReader(createDataSource());
        QuoteStore store = new JdbcQuoteStore(createDataSource());
        QuoteShippingInputPort useCase = new QuoteShippingInteractor(
                orders, store, new UuidQuoteIdGenerator(),
                Clock.systemUTC(), new ShippingFeePolicy());
        return useCase.issue(new QuoteShippingCommand(orderId));
    }
}
```

This is **anti-example illustrative code**, not a self-compiling file: `createDataSource()` and several adapters are undeclared. The problem is not the `new` keyword itself; the problem is that **the protocol-handling class owns the infrastructure wiring decision**, creates multiple `DataSource` instances, and forces the controller to change whenever the graph structure or provider changes.

This lesson belongs to the **Composition Root** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. Following the module objectives, we apply Clean Architecture to separate business policies from UI, databases, and frameworks under the **Dependency Rule**; designing entities, use cases, boundaries, adapters, composition roots, and dependency tests so that the system is easier to change.

**Learning objectives:** After this lesson, you will be able to locate the composition root; distinguish the dependency graph from runtime flow; assemble objects using plain Java or an IoC container; manage configuration, resource lifetimes, and scopes; organize multiple entry points; test wiring; and recognize anti-patterns such as service locator and creating adapters directly inside use cases.

## 2. Definition: Composition Root as the Object Graph Configuration Point

A composition root does not have to be a class named `CompositionRoot`. It can be:

- The `main()` method and a few startup configuration functions.
- The initialization module of an HTTP server, background worker, or CLI.
- A set of `@Configuration`/`@Bean` definitions, a dependency injection module, or a bootstrap function.
- The entry point of a desktop/mobile app, a command handler, or another process.

Its main responsibilities include:

1. **Reading and validating deployment configuration** per environment: endpoints, connection details, timeouts, and required feature flags.
2. **Selecting the implementation for each port**: JDBC or HTTP gateway, real clock, ID generator, notifier.
3. **Instantiating objects and injecting dependencies**: interactors receive ports; controllers receive input ports; presenters receive display configuration.
4. **Managing resource lifetimes**: connection pools, HTTP clients, caches, thread pools, consumers, and shutdown hooks.
5. **Attaching cross-cutting concerns** if required by the architecture: transaction decorators, logging/tracing, bounded retries, authorization boundaries.
6. **Detecting configuration errors early**: missing environment variables, duplicate beans, invalid graphs, invalid URL configurations.
7. **Launching the entry point** once the graph is ready; supporting shutting down components in the proper order on exit.

**The composition root should not make business decisions.** It may select a `ShippingFeePolicy` according to approved configuration, but calculating the free-shipping threshold and the conditions for issuing a quote must remain in the domain/application layers.

### 2.1. What the Composition Root Actually Creates

```text
Bootstrap / composition root
  ├── Config (read and validate)
  ├── DataSource / HTTP client (resources)
  ├── JdbcOrderReader implements OrderReader
  ├── JdbcQuoteStore implements QuoteStore
  ├── UuidQuoteIdGenerator implements QuoteIdGenerator
  ├── Clock.systemUTC()
  ├── ShippingFeePolicy
  ├── QuoteShippingInteractor implements QuoteShippingInputPort
  └── ShippingController / QuoteShippingCli
         └── receives QuoteShippingInputPort via constructor
```

The object graph is the **dependency reference structure**. It differs from the **functional flow diagram**: at runtime, the controller calls the use case, and the use case calls adapters through ports; however, at startup, the composition root knows about and wires together the concrete objects.

### 2.2. When Does Assembly Happen?

Saying "at startup" is a useful default mental model, but not every object has to be created eagerly up front. The composition root can register a **factory** to create objects per request, job, or tenant, provided that:

- Factories and implementation selection remain managed at the appropriate boundary.
- Business policies do not directly look up containers or assemble technical resources.
- Lifetimes, object count limits, and initialization error handling are defined.

A process typically has one **logical composition root**, even if split across multiple configuration methods or modules. Independent processes such as an API server, a migration CLI, and a background consumer can have **separate roots**, reusing the domain/application layers while wiring different adapters.

## 3. Dependency Rule: Why Can the Root Know Both Inner and Outer Layers?

Under the Dependency Rule, **code in an inner layer does not depend on names or types from an outer layer**. The composition root sits on the outside and is tasked with wiring concrete implementations, so it is **allowed to import application, domain, and adapter layers**.

```mermaid
flowchart TB
  subgraph Outer["Outer layer / entry point"]
    ROOT["Composition root"]
    CLI["CLI / HTTP controller"]
    JDBC["JDBC / in-memory adapters"]
    ID["UUID generator"]
  end
  subgraph App["Application"]
    INPUT["QuoteShippingInputPort"]
    UC["QuoteShippingInteractor"]
    ORDERS["OrderReader"]
    STORE["QuoteStore"]
    IDPORT["QuoteIdGenerator"]
  end
  subgraph Dom["Domain"]
    FEE["ShippingFeePolicy"]
    QUOTE["Order / ShippingQuote"]
  end
  CLI --> INPUT
  UC -.->|"implements"| INPUT
  UC --> ORDERS
  UC --> STORE
  UC --> IDPORT
  UC --> FEE
  UC --> QUOTE
  JDBC -.->|"implements"| ORDERS
  JDBC -.->|"implements"| STORE
  ID -.->|"implements"| IDPORT
  ROOT --> CLI
  ROOT --> JDBC
  ROOT --> ID
  ROOT --> UC
  ROOT --> FEE
```

The arrows describe **source-code dependencies / implementation relationships**. Having `ROOT` know about `JdbcQuoteStore` is normal; having `QuoteShippingInteractor` import `JdbcQuoteStore` is a sign of violating the boundary.

| Component | Allowed to know | Should not know |
| --- | --- | --- |
| Domain | Core Java and domain types | Bootstrap, controller, SQL, Spring, provider SDKs |
| Application/use case | Domain and application ports | Concrete adapters, IoC containers, infrastructure configuration |
| Controller/entry adapter | Input port, command/result, respective protocol | How the graph is built, DB credentials |
| Persistence/network adapter | Ports, domain data, technical libraries | Unnecessary use case rules |
| Composition root | All types needed to assemble the graph | Must not contain core business policies |

### 3.1. Three Easily Confused Concepts: DIP, DI, and IoC Container

| Concept | Question | Example |
| --- | --- | --- |
| **Dependency Inversion Principle (DIP)** | Which abstraction do source-code dependencies point toward? | Interactor knows `OrderReader` instead of `JdbcOrderReader` |
| **Dependency Injection (DI)** | How does an object receive dependencies from outside? | `new QuoteShippingInteractor(reader, store, ids, clock, policy)` |
| **IoC container** | Which tool manages creating/wiring objects? | Spring managing `@Bean` definitions and constructor injection |

DI can be done **manually**, without Spring. Using Spring does not automatically guarantee DIP either: if an interactor directly injects an adapter's `JpaOrderRepository`, the dependency is still locked to a detail. Conversely, using `new` inside a **composition root** does not violate the Dependency Rule.

### 3.2. Compile-Time Dependency Differs from Runtime Flow

```mermaid
sequenceDiagram
    participant R as Composition root
    participant A as CLI adapter
    participant U as InputPort / Interactor
    participant P as OrderReader port
    participant M as InMemoryOrderReader
    participant D as ShippingFeePolicy
    participant S as QuoteStore / InMemoryQuoteStore
    R->>M: new adapter + configuration
    R->>U: new Interactor(M, S, ID, Clock, D)
    R->>A: new CLI(U)
    Note over R,A: Graph is ready
    A->>U: issue(QuoteShippingCommand)
    U->>P: findById(orderId)
    P->>M: dispatch implementation
    M-->>U: Order
    U->>D: feeFor(Order)
    D-->>U: feeVnd
    U->>S: save(ShippingQuote)
    U-->>A: QuoteShippingResult
```

At runtime, calls can flow from the use case out to an adapter through an interface. That does **not** mean the application imports the adapter. Inspect import directions to evaluate the Dependency Rule, and inspect the object graph to evaluate wiring.

## 4. Walkthrough Example: Wiring a Shipping Quote CLI Application

We build a small application **runnable with Java 17** without a framework:

1. The CLI receives an order ID, for example `O-42`.
2. The use case reads the order via `OrderReader`.
3. The domain policy calculates the fee: orders from **500,000 VND** get free shipping; otherwise inner-city is **25,000 VND** and outer-city is **40,000 VND**.
4. The use case obtains a quote ID from `QuoteIdGenerator`, gets the timestamp from `Clock`, and saves the `ShippingQuote` via `QuoteStore`.
5. The CLI displays the result or an order-not-found message.
6. The composition root decides that the example version uses in-memory adapters and UUIDs; production can swap in JDBC/API adapters.

These fee amounts and thresholds are **teaching assumptions**, not real shipping regulations. Each Java block below is **a separate file at the path written in the comment**, not multiple public classes merged into one file. The domain/application parts do not import frameworks or adapter packages.

### 4.1. Illustrative Package Structure

```text
src/
  example/
    domain/
      Order.java
      QuoteId.java
      ShippingQuote.java
      ShippingFeePolicy.java
    application/
      QuoteShippingCommand.java
      QuoteShippingResult.java
      QuoteShippingInputPort.java
      OrderReader.java
      QuoteStore.java
      QuoteIdGenerator.java
      OrderNotFound.java
      QuoteShippingInteractor.java
    adapter/
      memory/
        InMemoryOrderReader.java
        InMemoryQuoteStore.java
      id/
        UuidQuoteIdGenerator.java
      cli/
        QuoteShippingCli.java
    bootstrap/
      CliCompositionRoot.java
      Main.java
```

This is the layout of a **single-process CLI example**. In larger projects, it can be split into multiple modules enforcing dependency rules rather than relying only on packages. There is no need to add classes just because a folder has such a name.

### 4.2. Domain: Entities/Snapshots and Business Calculations

```java
// example/domain/Order.java
package example.domain;

import java.util.Objects;

public record Order(String id, long subtotalVnd, Zone zone) {
    public enum Zone { INNER_CITY, OUTER_CITY }

    public Order {
        if (id == null || id.isBlank() || subtotalVnd < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        Objects.requireNonNull(zone, "zone");
    }
}
```

```java
// example/domain/QuoteId.java
package example.domain;

public record QuoteId(String value) {
    public QuoteId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid quote ID");
        }
    }
}
```

```java
// example/domain/ShippingFeePolicy.java
package example.domain;

import java.util.Objects;

public final class ShippingFeePolicy {
    public long feeVndFor(Order order) {
        Objects.requireNonNull(order, "order");
        if (order.subtotalVnd() >= 500_000L) return 0L;
        return order.zone() == Order.Zone.INNER_CITY
                ? 25_000L : 40_000L;
    }
}
```

```java
// example/domain/ShippingQuote.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public record ShippingQuote(
        QuoteId id,
        String orderId,
        long shippingFeeVnd,
        long totalVnd,
        Instant issuedAt) {

    public ShippingQuote {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(issuedAt, "issuedAt");
        if (orderId == null || orderId.isBlank()
                || shippingFeeVnd < 0 || totalVnd < shippingFeeVnd) {
            throw new IllegalArgumentException("Invalid quote");
        }
    }
}
```

The domain decides the fee rates and business-meaningful data constraints. It does not know whether prices will be read from SQL, an API, a cache, or a `Map`. `ShippingQuote` is an **immutable snapshot of a quote** and does not by itself prove uniqueness or idempotency of the quote-creation operation.

### 4.3. Application: Command, Result, and Ports

```java
// example/application/QuoteShippingCommand.java
package example.application;

public record QuoteShippingCommand(String orderId) {
    public QuoteShippingCommand {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing order ID");
        }
        orderId = orderId.strip();
    }
}
```

```java
// example/application/QuoteShippingResult.java
package example.application;

import java.time.Instant;

public record QuoteShippingResult(
        String quoteId,
        String orderId,
        long shippingFeeVnd,
        long totalVnd,
        Instant issuedAt) {}
```

```java
// example/application/QuoteShippingInputPort.java
package example.application;

@FunctionalInterface
public interface QuoteShippingInputPort {
    QuoteShippingResult issue(QuoteShippingCommand command);
}
```

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findById(String id);
}
```

```java
// example/application/QuoteStore.java
package example.application;

import example.domain.ShippingQuote;

@FunctionalInterface
public interface QuoteStore {
    void save(ShippingQuote quote);
}
```

```java
// example/application/QuoteIdGenerator.java
package example.application;

import example.domain.QuoteId;

@FunctionalInterface
public interface QuoteIdGenerator {
    QuoteId nextId();
}
```

```java
// example/application/OrderNotFound.java
package example.application;

public final class OrderNotFound extends RuntimeException {
    public OrderNotFound(String id) {
        super("Order not found: " + id);
    }
}
```

The three outbound ports express **capabilities the application needs**, without describing implementation technology:

- `OrderReader`: finds an order to calculate its fee.
- `QuoteStore`: persists an issued quote.
- `QuoteIdGenerator`: issues a domain quote ID.

`QuoteShippingInputPort`, by contrast, is the **input port** that the CLI/controller calls to request a use case. All interfaces reside in **application** because the application defines the semantics of these capabilities.

### 4.4. Interactor Receives Dependencies Only via Constructor

```java
// example/application/QuoteShippingInteractor.java
package example.application;

import example.domain.Order;
import example.domain.QuoteId;
import example.domain.ShippingFeePolicy;
import example.domain.ShippingQuote;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class QuoteShippingInteractor
        implements QuoteShippingInputPort {

    private final OrderReader orders;
    private final QuoteStore quotes;
    private final QuoteIdGenerator ids;
    private final Clock clock;
    private final ShippingFeePolicy feePolicy;

    public QuoteShippingInteractor(
            OrderReader orders,
            QuoteStore quotes,
            QuoteIdGenerator ids,
            Clock clock,
            ShippingFeePolicy feePolicy) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.quotes = Objects.requireNonNull(quotes, "quotes");
        this.ids = Objects.requireNonNull(ids, "ids");
        this.clock = Objects.requireNonNull(clock, "clock");
        this.feePolicy = Objects.requireNonNull(feePolicy, "feePolicy");
    }

    @Override
    public QuoteShippingResult issue(QuoteShippingCommand command) {
        Objects.requireNonNull(command, "command");
        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));

        long feeVnd = feePolicy.feeVndFor(order);
        long totalVnd = Math.addExact(order.subtotalVnd(), feeVnd);
        QuoteId id = ids.nextId();
        Instant issuedAt = clock.instant();
        ShippingQuote quote = new ShippingQuote(
                id, order.id(), feeVnd, totalVnd, issuedAt);
        quotes.save(quote);

        return new QuoteShippingResult(
                id.value(), order.id(), feeVnd, totalVnd, issuedAt);
    }
}
```

The interactor knows the **interfaces** and domain/JDK types. It does not import `InMemoryOrderReader`, `UuidQuoteIdGenerator`, `System.out`, or an IoC container.

`java.time.Clock` is already a Java abstraction, so the example does not create a separate `TimeSource`. In tests, you can pass `Clock.fixed(...)`. If a real system requires special time-source semantics, the use case can own an appropriate port, but **do not add wrappers just to increase the number of interfaces**.

### 4.5. In-Memory Adapter: Reading Orders

```java
// example/adapter/memory/InMemoryOrderReader.java
package example.adapter.memory;

import example.application.OrderReader;
import example.domain.Order;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class InMemoryOrderReader implements OrderReader {
    private final Map<String, Order> data;

    public InMemoryOrderReader(Map<String, Order> data) {
        this.data = Map.copyOf(Objects.requireNonNull(data, "data"));
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }
}
```

This is a suitable adapter for learning, demos, or tests. Because the map is copied on initialization, mutating the external source `Map` does not modify data inside the adapter. If the application needs to write/update orders in memory, design a dedicated abstraction and synchronization instead of pretending an immutable map is a database.

### 4.6. In-Memory Adapter: Saving Quotes

```java
// example/adapter/memory/InMemoryQuoteStore.java
package example.adapter.memory;

import example.application.QuoteStore;
import example.domain.QuoteId;
import example.domain.ShippingQuote;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

public final class InMemoryQuoteStore implements QuoteStore {
    private final ConcurrentHashMap<QuoteId, ShippingQuote> data =
            new ConcurrentHashMap<>();

    @Override
    public void save(ShippingQuote quote) {
        Objects.requireNonNull(quote, "quote");
        if (data.putIfAbsent(quote.id(), quote) != null) {
            throw new IllegalStateException("Duplicate QuoteId");
        }
    }

    // Observation method for adapter demo/tests; not part of the port.
    public Optional<ShippingQuote> findLocal(QuoteId id) {
        return Optional.ofNullable(data.get(id));
    }
}
```

`ConcurrentHashMap.putIfAbsent` only protects **QuoteId uniqueness within this process**. Data does not persist across restarts, is not shared across multiple instances, and does not guarantee idempotency of a business intent. When replacing it with a database, appropriate unique constraints, transactions, and retry/duplicate policies are required.

### 4.7. Quote ID Generator Adapter

```java
// example/adapter/id/UuidQuoteIdGenerator.java
package example.adapter.id;

import example.application.QuoteIdGenerator;
import example.domain.QuoteId;
import java.util.UUID;

public final class UuidQuoteIdGenerator implements QuoteIdGenerator {
    @Override
    public QuoteId nextId() {
        return new QuoteId(UUID.randomUUID().toString());
    }
}
```

The interactor requests a `QuoteId` without knowing the UUID generation algorithm. Another adapter can be configured when needed, as long as it preserves the port's semantics and constraints. UUIDs have a very low collision probability, but they are not an absolute proof against collisions; storage must still enforce uniqueness.

### 4.8. CLI Adapter Only Calls the Input Port

```java
// example/adapter/cli/QuoteShippingCli.java
package example.adapter.cli;

import example.application.OrderNotFound;
import example.application.QuoteShippingCommand;
import example.application.QuoteShippingInputPort;
import example.application.QuoteShippingResult;
import java.io.PrintStream;
import java.util.Objects;

public final class QuoteShippingCli {
    private final QuoteShippingInputPort input;
    private final PrintStream out;
    private final PrintStream err;

    public QuoteShippingCli(
            QuoteShippingInputPort input, PrintStream out, PrintStream err) {
        this.input = Objects.requireNonNull(input, "input");
        this.out = Objects.requireNonNull(out, "out");
        this.err = Objects.requireNonNull(err, "err");
    }

    public int run(String[] args) {
        if (args == null || args.length != 1 || args[0].isBlank()) {
            err.println("Usage: Main <orderId>");
            return 2;
        }
        try {
            QuoteShippingResult result =
                    input.issue(new QuoteShippingCommand(args[0]));
            out.printf("quoteId=%s%n", result.quoteId());
            out.printf("orderId=%s%n", result.orderId());
            out.printf("shippingFeeVnd=%d%n", result.shippingFeeVnd());
            out.printf("totalVnd=%d%n", result.totalVnd());
            out.printf("issuedAt=%s%n", result.issuedAt());
            return 0;
        } catch (OrderNotFound ex) {
            err.println("Order not found");
            return 3;
        }
    }
}
```

The CLI knows the command-line protocol, exit codes, and how to print output; it only calls `QuoteShippingInputPort`. Injecting `PrintStream` keeps unit tests from having to mutate the global `System.out`/`System.err`. Do not log full internal system exceptions directly to user output.

### 4.9. Manual Composition Root: Assembling the Graph at Bootstrap

```java
// example/bootstrap/CliCompositionRoot.java
package example.bootstrap;

import example.adapter.cli.QuoteShippingCli;
import example.adapter.id.UuidQuoteIdGenerator;
import example.adapter.memory.InMemoryOrderReader;
import example.adapter.memory.InMemoryQuoteStore;
import example.application.OrderReader;
import example.application.QuoteIdGenerator;
import example.application.QuoteShippingInputPort;
import example.application.QuoteShippingInteractor;
import example.application.QuoteStore;
import example.domain.Order;
import example.domain.ShippingFeePolicy;
import java.io.PrintStream;
import java.time.Clock;
import java.util.Map;
import java.util.Objects;

public final class CliCompositionRoot {
    private CliCompositionRoot() {}

    public static QuoteShippingCli build(
            Clock clock, PrintStream out, PrintStream err) {
        Objects.requireNonNull(clock, "clock");

        OrderReader orders = new InMemoryOrderReader(Map.of(
                "O-42", new Order(
                        "O-42", 200_000L, Order.Zone.INNER_CITY),
                "O-500", new Order(
                        "O-500", 500_000L, Order.Zone.OUTER_CITY)));
        QuoteStore quotes = new InMemoryQuoteStore();
        QuoteIdGenerator ids = new UuidQuoteIdGenerator();
        ShippingFeePolicy policy = new ShippingFeePolicy();

        QuoteShippingInputPort input = new QuoteShippingInteractor(
                orders, quotes, ids, clock, policy);
        return new QuoteShippingCli(input, out, err);
    }
}
```

```java
// example/bootstrap/Main.java
package example.bootstrap;

import java.time.Clock;

public final class Main {
    private Main() {}

    public static void main(String[] args) {
        QuoteShippingCliAdapterRunner.run(args);
    }

    // Compact style: place the runner helper right inside the entry point.
    private static final class QuoteShippingCliAdapterRunner {
        private static void run(String[] args) {
            int code = CliCompositionRoot.build(
                    Clock.systemUTC(), System.out, System.err).run(args);
            if (code != 0) System.exit(code);
        }
    }
}
```

**Key observation:** `CliCompositionRoot` is allowed to import **concrete adapters** and **use cases**; `QuoteShippingInteractor` does not need to know how the root constructs it. All classes in the example use Java 17+ and the standard library; Spring is not required.

You could write `Main.main` shorter by calling `CliCompositionRoot.build(...).run(args)` directly; the nested runner here merely illustrates separating the execution step from graph construction. For real applications, consider how exit codes are returned and how resources are closed before exiting.

**Example output** (the ID and `issuedAt` change on each run):

```text
> java -cp out example.bootstrap.Main O-42
quoteId=<new UUID>
orderId=O-42
shippingFeeVnd=25000
totalVnd=225000
issuedAt=<UTC Instant at runtime>
```

Order `O-500` meets the free-shipping threshold, so `shippingFeeVnd=0`. A non-existent order ID causes the CLI to report an error with exit code 3. This is in-memory sample data, **not a production storage system**.

### 4.10. What Did We Wire Together?

| Constructed object | Concrete implementation | Interface/consumer |
| --- | --- | --- |
| `orders` | `InMemoryOrderReader` | `OrderReader` required by the interactor |
| `quotes` | `InMemoryQuoteStore` | `QuoteStore` required by the interactor |
| `ids` | `UuidQuoteIdGenerator` | `QuoteIdGenerator` required by the interactor |
| `clock` | `Clock.systemUTC()` chosen by the entry point | `Clock` required by the interactor |
| `policy` | `ShippingFeePolicy` | Domain logic used by the interactor |
| `input` | `QuoteShippingInteractor` | `QuoteShippingInputPort` called by the CLI |
| `cli` | `QuoteShippingCli` | Entry adapter receiving the input port and streams |

The root centralizes **configuration decisions**, rather than holding the shipping fee formula, order ID validation, or business state transitions. If a dependency changes, the first place to inspect is the root's wiring/adapters, rather than editing every controller or entity.

## 5. The Same Graph Can Be Wired with Spring

When using Spring, the container helps instantiate objects, manage beans, resolve dependencies, and configure lifecycles. **It does not replace the design role of the composition root**: the development team still has to decide which port uses which implementation and what its lifecycle is.

### 5.1. A Configuration That Creates Beans by Port

Corresponding example for the in-memory configuration above:

```java
// example/bootstrap/QuoteShippingConfiguration.java
package example.bootstrap;

import example.adapter.cli.QuoteShippingCli;
import example.adapter.id.UuidQuoteIdGenerator;
import example.adapter.memory.InMemoryOrderReader;
import example.adapter.memory.InMemoryQuoteStore;
import example.application.OrderReader;
import example.application.QuoteIdGenerator;
import example.application.QuoteShippingInputPort;
import example.application.QuoteShippingInteractor;
import example.application.QuoteStore;
import example.domain.Order;
import example.domain.ShippingFeePolicy;
import java.time.Clock;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
public class QuoteShippingConfiguration {

    @Bean
    public Clock quoteClock() {
        return Clock.systemUTC();
    }

    @Bean
    @Profile("demo")
    public OrderReader demoOrderReader() {
        return new InMemoryOrderReader(Map.of(
                "O-42", new Order(
                        "O-42", 200_000L, Order.Zone.INNER_CITY),
                "O-500", new Order(
                        "O-500", 500_000L, Order.Zone.OUTER_CITY)));
    }

    @Bean
    @Profile("demo")
    public QuoteStore demoQuoteStore() {
        return new InMemoryQuoteStore();
    }

    @Bean
    public QuoteIdGenerator quoteIdGenerator() {
        return new UuidQuoteIdGenerator();
    }

    @Bean
    public ShippingFeePolicy shippingFeePolicy() {
        return new ShippingFeePolicy();
    }

    @Bean
    public QuoteShippingInputPort quoteShippingInputPort(
            OrderReader orders,
            QuoteStore quotes,
            QuoteIdGenerator ids,
            Clock clock,
            ShippingFeePolicy policy) {
        return new QuoteShippingInteractor(
                orders, quotes, ids, clock, policy);
    }

    @Bean
    public QuoteShippingCli quoteShippingCli(
            QuoteShippingInputPort input) {
        return new QuoteShippingCli(input, System.out, System.err);
    }
}
```

When the `demo` profile is active, Spring creates `InMemoryOrderReader` and `InMemoryQuoteStore`; both beans are injected into the interactor by **port type**. For real deployment, equivalent `OrderReader` and `QuoteStore` beans must be configured via JDBC/HTTP/persistence adapters—for example, in another configuration targeting `prod`.

**Enable the `demo` profile only in demo environments.** A production application must never silently fall back to in-memory storage if a durable storage bean is missing: let startup **fail fast** when a required dependency is not configured.

### 5.2. Boot Launcher / Entry Point

```java
// example/bootstrap/SpringQuoteApplication.java
package example.bootstrap;

import example.adapter.cli.QuoteShippingCli;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class SpringQuoteApplication {
    public static void main(String[] args) {
        SpringApplication.run(SpringQuoteApplication.class, args);
    }

    @Bean
    CommandLineRunner quoteCliRunner(QuoteShippingCli cli) {
        return args -> {
            int exitCode = cli.run(args);
            if (exitCode != 0) {
                throw new IllegalStateException(
                        "CLI exited with code " + exitCode);
            }
        };
    }
}
```

The Spring application above is **another variant** of the plain-Java `Main`; do not run both launchers in the same process. Running the demo requires enabling the `demo` profile, having the appropriate Spring Boot dependencies, and supplying valid CLI input. The exit-code handling here is illustrative; a production CLI can use `ExitCodeGenerator` or the framework's lifecycle/exit handling.

Classes in **domain** and **application** have zero Spring annotations. Therefore:

- Interactor unit tests still instantiate the interactor with a plain Java constructor.
- The composition root decides between Spring and manual wiring.
- If the DI framework changes, the policy code does not necessarily need modification.
- Spring context tests ensure beans are wired properly, not to replace business unit tests.

### 5.3. Component Scanning Does Not Exempt Wiring Responsibility

Putting `@Component` on every implementation and relying on Spring to auto-scan may suffice for a small app, but you still need to control:

- Are there **multiple implementations** of the same interface? If so, which bean is the intentional choice?
- Are any test/demo-only beans leaking into production?
- Does any dependency require specific configuration, such as a timeout or endpoint?
- Is any **scope** inappropriate, such as session data inside a singleton?
- Does any bean create a connection/resource before credentials are validated?

`@Qualifier`, `@Primary`, `@Profile`, conditional configuration, or explicit `@Bean` declarations help make choices explicit. Use them **centrally in bootstrap/configuration**, rather than letting the domain or use case check active profiles itself.

## 6. Choosing Implementations by Environment and Purpose

A port often has multiple potential implementations:

| Port/capability | Demo/test | Production options | Conditions to uphold |
| --- | --- | --- | --- |
| `OrderReader` | In-memory fake | JDBC, service API, cache-aware gateway | Distinguish not-found from source errors; data carries proper domain semantics |
| `QuoteStore` | In-memory map | Transactional JDBC/JPA, persistence service | Durable storage, uniqueness, errors, and transactions per contract |
| `QuoteIdGenerator` | Fixed ID generator | UUID/ULID or ID issuance mechanism | Format, uniqueness, and ID semantics |
| `Clock` | `Clock.fixed(...)` | `Clock.systemUTC()` or controlled source | Consistent timestamp semantics |
| Input adapter | CLI test harness | HTTP controller, message handler, CLI | Translate input into the input port per contract |

To swap an adapter, **change the wiring at the root** after verifying that the new adapter satisfies the contract. Do not write:

```java
// Anti-example: use case knows the deployment environment.
if ("prod".equals(System.getenv("APP_ENV"))) {
    this.orders = new JdbcOrderReader(...);
} else {
    this.orders = new InMemoryOrderReader(...);
}
```

Application code is then coupled to both the environment and concrete adapters. Reading configuration, building connections, and choosing implementations belong to the **composition root / outer layer**.

### 6.1. Example of Selecting a Production Adapter

If production uses a database, the root can swap in:

```java
// Wiring pseudocode: JdbcOrderReader, JdbcQuoteStore, and dataSource
// are implementations/resources provided by production infrastructure.
OrderReader orders = new JdbcOrderReader(dataSource);
QuoteStore quotes = new JdbcQuoteStore(dataSource);
QuoteIdGenerator ids = new UuidQuoteIdGenerator();

QuoteShippingInputPort input = new QuoteShippingInteractor(
        orders, quotes, ids, Clock.systemUTC(),
        new ShippingFeePolicy());
```

This is an **illustrative production wiring snippet**, not standalone compilable Java in the example: `JdbcOrderReader`, `JdbcQuoteStore`, and `dataSource` were not defined in the in-memory demo. Before real deployment, you must implement the adapters, configure pooling/transactions, and prove that the port contracts hold.

The **domain and interactor** can be reused. However, "just swapping the wiring" does not mean the new adapter is automatically equivalent: if JDBC lacks the error handling, transaction behavior, or idempotency the use case requires, you must redesign the contract or add the appropriate mechanism.

### 6.2. Do Not Let Missing Configuration Become a Valid State

Suppose production requires `DATABASE_URL` and `DATABASE_PASSWORD`. If the root silently falls back to an in-memory database when environment variables are missing, the application may accept requests successfully yet lose data after a restart. That is a critical bug.

One strategy is to **validate configuration before opening resources**:

```java
// example/bootstrap/StorageSettings.java
package example.bootstrap;

import java.net.URI;
import java.util.Objects;

public record StorageSettings(URI endpoint, String username) {
    public StorageSettings {
        Objects.requireNonNull(endpoint, "endpoint");
        if (endpoint.getScheme() == null) {
            throw new IllegalArgumentException("Endpoint missing scheme");
        }
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("Missing user");
        }
    }
}
```

This is a small configuration example; JDBC URLs are not always valid `URI`s under standard syntax, so real JDBC usage should employ configuration/validation types suitable for the driver. **Do not include passwords in a record's `toString()` if configuration may be logged.** Secrets should be supplied at runtime via a secret manager/credential provider with lifecycle management, never placed in source code or hard-coded examples.

### 6.3. Constructing the Graph in a Sensible Order

Typically:

1. Read config/secret sources and validate required values.
2. Initialize shared resources: connection pools, HTTP clients, message consumers.
3. Create adapters that use those resources.
4. Create domain policies and application interactors with the ports.
5. Create controllers/CLIs/workers that receive the input ports.
6. Register routes/jobs and transition to readiness once prerequisites are met.
7. Start accepting requests; on shutdown, stop accepting new requests and then close resources.

An IoC container can instantiate beans according to the dependency graph rather than manual ordering; however, **readiness** requirements and resource shutdown ordering still need explicit design when asynchronous tasks exist.

## 7. Lifetimes and Scopes: A Type-Correct Graph Can Still Fail at Runtime

Constructor injection solves **who supplies a dependency**; it does not automatically solve **how long a dependency lives**.

### 7.1. Scope Table

| Object | Typically appropriate scope | Risk if chosen wrongly |
| --- | --- | --- |
| Pure, stateless domain policy | Can be shared within the process | Negligible if it holds no mutable state |
| Stateless interactor | Can be shared if dependencies are thread-safe | Storing request data in a field lets one request read another's data |
| In-memory store | Process-scoped in demos | Data is non-durable and not shared across instances |
| JDBC connection pool | Process/application-scoped | Creating a pool per request exhausts resources |
| JDBC `Connection` | Typically per transaction/operation | Sharing one connection across threads leaks transactions |
| HTTP client | Usually reused depending on the client | Recreating clients/connections repeatedly can be expensive |
| Request command/result | Per invocation | Must not be stored in a mutable singleton field |
| Presenter with a `viewModel` field | Per request if stateful | Leaks data across requests when shared as a singleton |
| Job/consumer handler | Per process or per job depending on design | Inconsistent lifecycle/acknowledgment and shutdown |

A common mistake:

```java
// Anti-example: singleton interactor retains data from the previous request.
public final class BadQuoteUseCase {
    private String currentCustomerId;

    public void execute(String customerId) {
        currentCustomerId = customerId;
        // Another request can overwrite this field right here.
    }
}
```

The interactor in the main example holds only **immutable dependencies**; per-request data lives in local variables and records. Therefore, one interactor instance can be reused across many calls, assuming its adapters are safe under the contract.

### 7.2. Resource Ownership and Shutdown

The root or container should be responsible for closing resources it creates:

- Stop accepting new requests / take the service out of readiness.
- Wait for or cancel in-flight tasks per the graceful shutdown policy.
- Flush/acknowledge events if needed and within the allowed window.
- Close HTTP clients/connection pools/consumers according to the implementation's API.
- Do not close `System.out`/`System.err` as a resource owned by a single request.

Not every resource interface is `AutoCloseable`. For instance, `javax.sql.DataSource` does not promise a `close()` method; you may need to close the concrete pool object or let the container run a destroy callback. When the root directly manages an `AutoCloseable`, `try-with-resources` can be used when the lifetime fits.

### 7.3. Avoiding Dependency Cycles

Example of a cyclic graph:

```text
OrderService -> NotificationService -> OrderService
```

A container may fail at startup or require lazy injection to break the cycle. **Lazy injection does not fix a flawed responsibility split.** Check:

- Are the two classes mixing responsibilities?
- Could a port or domain event decouple the flow?
- Should an orchestrating interactor be separated from supporting adapters?
- Is an explicitly managed actor/factory needed to break a genuine cycle?

The object graph should have an easy-to-follow dependency direction; if there is a cycle at the module level, re-check the Dependency Rule as well.

## 8. Decorators and Cross-Cutting Concerns Are Wired at the Root

Concerns like counting order reads, measuring latency, or adding caching are usually **cross-cutting** concerns, not shipping fee policies.

Suppose we want to count calls to `OrderReader` in the demo:

```java
// example/adapter/observability/CountingOrderReader.java
package example.adapter.observability;

import example.application.OrderReader;
import example.domain.Order;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.LongAdder;

public final class CountingOrderReader implements OrderReader {
    private final OrderReader delegate;
    private final LongAdder calls = new LongAdder();

    public CountingOrderReader(OrderReader delegate) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
    }

    @Override
    public Optional<Order> findById(String id) {
        calls.increment();
        return delegate.findById(id);
    }

    public long callCount() {
        return calls.sum();
    }
}
```

The root can wrap the adapter with the decorator:

```java
OrderReader jdbc = new JdbcOrderReader(dataSource);
OrderReader reader = new CountingOrderReader(jdbc);
QuoteShippingInputPort input = new QuoteShippingInteractor(
        reader, quoteStore, idGenerator, clock, policy);
```

This wiring snippet is **production pseudocode** because the JDBC adapter and resource variables are not implemented in the demo. The interactor knows only `OrderReader`; it needs no edits to gain metrics. The decorator also adheres to the port's contract.

### 8.1. Decorators Should Not Alter Semantics Without a Contract

- **Caching** can return stale data; TTL and invalidation must be specified before use on time-sensitive business logic.
- **Retries** can cause duplicate writes if an operation is not idempotent; a timeout does not prove the earlier attempt did not execute.
- **Transactions** require choosing the right boundary; do not blindly include a slow HTTP call inside a database transaction.
- **Tracing/logging** must avoid logging tokens, PII, or sensitive payloads.

The root can attach these behaviors, but **policy semantics and port characteristics** must be defined first.

### 8.2. Where Do Transaction Boundaries Belong?

If a use case needs to save a quote and an outbox event in the same transaction, calling two separate `save` gateways does not automatically guarantee atomicity. You can use:

- An application port with a combined operation that carries full transaction semantics.
- A transaction executor/decorator supported by an application contract or infrastructure boundary.
- The outbox pattern with an actual transaction inside the persistence adapter.

Conceptual example of a decorator around an input port:

```java
// Pseudocode: TransactionRunner is an abstraction owned by the appropriate layer.
public final class TransactionalQuoteShipping
        implements QuoteShippingInputPort {
    private final QuoteShippingInputPort delegate;
    private final TransactionRunner transactions;

    public QuoteShippingResult issue(QuoteShippingCommand cmd) {
        return transactions.inTransaction(() -> delegate.issue(cmd));
    }
}
```

This snippet is **not a standalone file** because constructors/imports/the definition of `TransactionRunner` are intentionally omitted to highlight the idea. In a real implementation, define the owner of the transaction contract, scope, isolation, retries, and what work is allowed inside the transaction. The root decides to attach the decorator, **but does not replace designing data consistency**.

## 9. One Root, Multiple Entry Points, and Per-Request Factories

Not every program has only a single controller:

```text
HTTP API process
  Root API -> HTTP controllers -> Application input ports
                                  -> JDBC/API adapters

Background worker process
  Root Worker -> Message consumers -> Application input ports
                                     -> JDBC/API adapters

CLI/admin process
  Root CLI -> Command handler -> Application input ports
                               -> JDBC/API adapters
```

All three can share the application/domain modules; each process has a root **tailored to its entry point and runtime dependencies**. The worker may need a message broker, the API needs an HTTP server, and the CLI only needs the console. There is no need to make the application aware of which environment it runs in.

### 9.1. One Graph Can Have Multiple Input Adapters

For example, both an HTTP controller and a CLI call `QuoteShippingInputPort.issue(command)`. The root creates one interactor and passes it to both input adapters if lifetime/concurrency permit.

If channels require **different authorization policies**, do not rely on one channel performing checks while another skips them. Put data- and action-protection rules in the use case/domain or a trusted boundary, and authenticate at each input adapter.

### 9.2. Factories When Objects Must Be Created Per Request

Some objects, such as stateful presenters or transaction contexts, must be created fresh per request. The root can inject a **factory** into the controller rather than injecting a mutable singleton presenter.

```java
// Conceptual example in a web adapter: factory creates a presenter per request.
public interface QuotePresenterFactory {
    QuotePresenter create();
}
```

The composition root can provide the factory to the web adapter. Application policies do not need to know the lifetime of a view model. If only an immutable output is needed, a stateless presenter taking a response model and returning a view model is simpler.

**Do not turn a factory into a generic service locator.** It should express a clear intent—such as creating a new presenter or transaction session—rather than allowing any class to fetch arbitrary dependencies by string name.

## 10. Testing: Separating Policy, Adapters, and Wiring

A composition root that successfully builds a graph does not prove the graph executes business logic correctly. Conversely, passing use-case unit tests do not prove the application can configure real adapters. Three layers of testing complement each other.

| Test type | Goal | Dependencies used in tests | Failures caught |
| --- | --- | --- | --- |
| **Domain/use-case unit test** | Fee rules and quote issuance sequence | Fake ports, `Clock.fixed` | Wrong thresholds, wrong fees, missing save, incorrect ID/clock usage |
| **Adapter test** | Port implementation upholds its contract | Memory adapter or real DB / test container | Bad mapping, duplicate IDs, transaction bugs, resource leaks |
| **Composition smoke/integration test** | Graph is constructed and entry point runs | Real or demo adapters, valid config | Missing beans, wrong injection, dependency cycles, wrong profile |
| **End-to-end test** | System over real protocols | Launched app, HTTP/CLI/DB per use case | Broken routes, credentials, environment errors, serialization |

### 10.1. Unit Testing the Interactor with Fake Ports

This is the deeper purpose of pushing dependencies to the constructor: **tests can supply minimal implementations** without booting the production graph.

```java
// example/application/QuoteShippingInteractorTest.java — JUnit 5
package example.application;

import example.domain.Order;
import example.domain.QuoteId;
import example.domain.ShippingFeePolicy;
import example.domain.ShippingQuote;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteShippingInteractorTest {
    static final class CapturingStore implements QuoteStore {
        ShippingQuote saved;
        int calls;

        @Override
        public void save(ShippingQuote quote) {
            this.saved = quote;
            calls++;
        }
    }

    @Test
    void issuesQuoteWithDeterministicIdTimeAndFee() {
        OrderReader reader = id -> Optional.of(
                new Order("O-42", 200_000L,
                        Order.Zone.INNER_CITY));
        CapturingStore store = new CapturingStore();
        QuoteIdGenerator ids = () -> new QuoteId("Q-TEST-1");
        Instant fixed = Instant.parse("2026-12-10T09:00:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);

        QuoteShippingInputPort useCase = new QuoteShippingInteractor(
                reader, store, ids, clock, new ShippingFeePolicy());
        QuoteShippingResult result = useCase.issue(
                new QuoteShippingCommand("O-42"));

        assertEquals("Q-TEST-1", result.quoteId());
        assertEquals("O-42", result.orderId());
        assertEquals(25_000L, result.shippingFeeVnd());
        assertEquals(225_000L, result.totalVnd());
        assertEquals(fixed, result.issuedAt());
        assertEquals(1, store.calls);
        assertNotNull(store.saved);
        assertEquals(new QuoteId("Q-TEST-1"), store.saved.id());
    }

    @Test
    void rejectsMissingOrderBeforeIdGenerationAndSave() {
        OrderReader reader = id -> Optional.empty();
        QuoteStore store = quote -> {
            throw new AssertionError("Must not save quote");
        };
        QuoteIdGenerator ids = () -> {
            throw new AssertionError("Must not generate ID");
        };
        var useCase = new QuoteShippingInteractor(
                reader, store, ids, Clock.systemUTC(),
                new ShippingFeePolicy());

        assertThrows(OrderNotFound.class,
                () -> useCase.issue(
                        new QuoteShippingCommand("missing")));
    }

    @Test
    void usesFreeShippingForLargeOrder() {
        OrderReader reader = id -> Optional.of(
                new Order("O-500", 500_000L,
                        Order.Zone.OUTER_CITY));
        CapturingStore store = new CapturingStore();
        var useCase = new QuoteShippingInteractor(
                reader, store, () -> new QuoteId("Q-TEST-2"),
                Clock.fixed(
                        Instant.parse("2026-12-10T09:00:00Z"),
                        ZoneOffset.UTC),
                new ShippingFeePolicy());

        var result = useCase.issue(
                new QuoteShippingCommand("O-500"));

        assertEquals(0L, result.shippingFeeVnd());
        assertEquals(500_000L, result.totalVnd());
    }
}
```

The tests do not import `example.adapter` or `example.bootstrap`. They prove that **application/domain logic can be tested independently** of how the composition root wires the graph.

### 10.2. Unit Testing the CLI with a Fake Input Port

```java
// example/adapter/cli/QuoteShippingCliTest.java — JUnit 5
package example.adapter.cli;

import example.application.QuoteShippingCommand;
import example.application.QuoteShippingInputPort;
import example.application.QuoteShippingResult;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteShippingCliTest {
    @Test
    void forwardsOrderIdToInputPortAndFormatsResult() {
        AtomicReference<QuoteShippingCommand> captured =
                new AtomicReference<>();
        QuoteShippingInputPort fake = command -> {
            captured.set(command);
            return new QuoteShippingResult(
                    "Q-1", command.orderId(),
                    25_000L, 225_000L,
                    Instant.parse("2026-12-10T09:00:00Z"));
        };
        ByteArrayOutputStream outBytes = new ByteArrayOutputStream();
        ByteArrayOutputStream errBytes = new ByteArrayOutputStream();
        var cli = new QuoteShippingCli(
                fake,
                new PrintStream(
                        outBytes, true, StandardCharsets.UTF_8),
                new PrintStream(
                        errBytes, true, StandardCharsets.UTF_8));

        int exit = cli.run(new String[] {"O-42"});

        assertEquals(0, exit);
        assertEquals("O-42", captured.get().orderId());
        String out = outBytes.toString(StandardCharsets.UTF_8);
        assertTrue(out.contains("quoteId=Q-1"));
        assertTrue(out.contains("shippingFeeVnd=25000"));
        assertTrue(out.contains("issuedAt=2026-12-10T09:00:00Z"));
        assertEquals("", errBytes.toString(StandardCharsets.UTF_8));
    }

    @Test
    void returnsUsageErrorWithoutCallingUseCase() {
        QuoteShippingInputPort fake = command -> {
            throw new AssertionError("Must not call use case");
        };
        var cli = new QuoteShippingCli(
                fake, System.out, System.err);

        assertEquals(2, cli.run(new String[0]));
    }
}
```

The second test uses `System.err`, so it prints a usage line to test output; if a completely isolated test is desired, supply buffered `PrintStream`s as in the first test. The goal is to verify CLI mapping and exit codes, **not to boot a database**.

### 10.3. Smoke Testing the Manual Composition Root

Another smoke test checks that **all components are wired together properly**:

```java
// example/bootstrap/CliCompositionRootTest.java — JUnit 5
package example.bootstrap;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CliCompositionRootTest {
    @Test
    void assembledGraphCanHandleOneRealRequest() {
        ByteArrayOutputStream outBytes = new ByteArrayOutputStream();
        ByteArrayOutputStream errBytes = new ByteArrayOutputStream();
        Clock fixed = Clock.fixed(
                Instant.parse("2026-12-10T09:00:00Z"),
                ZoneOffset.UTC);

        var cli = CliCompositionRoot.build(
                fixed,
                new PrintStream(
                        outBytes, true, StandardCharsets.UTF_8),
                new PrintStream(
                        errBytes, true, StandardCharsets.UTF_8));
        int exit = cli.run(new String[] {"O-42"});

        assertEquals(0, exit);
        String output = outBytes.toString(StandardCharsets.UTF_8);
        assertTrue(output.contains("orderId=O-42"));
        assertTrue(output.contains("shippingFeeVnd=25000"));
        assertTrue(output.contains("totalVnd=225000"));
        assertTrue(output.contains("issuedAt=2026-12-10T09:00:00Z"));
        assertTrue(errBytes.size() == 0);
    }
}
```

This smoke test uses the **real demo implementations**, not the fakes from use-case unit tests. It does not assert a specific UUID because IDs are generated randomly; the test only confirms that execution flows properly and produces stable business results.

What the smoke test proves:

- The root can build the complete graph.
- The CLI receives a non-null input port.
- The interactor receives working adapters.
- Domain policy and input time produce the expected result.

What the smoke test does **not** prove: JDBC transactions, Spring production configuration, HTTP security, multi-instance distribution, outbox, idempotency, or durability across restarts.

### 10.4. Spring Context Test for Wired Beans

When using Spring Boot, you can test `@Configuration` in isolation using `ApplicationContextRunner`:

```java
// example/bootstrap/QuoteShippingConfigurationTest.java
package example.bootstrap;

import example.application.OrderReader;
import example.application.QuoteShippingInputPort;
import example.application.QuoteStore;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import static org.assertj.core.api.Assertions.assertThat;

class QuoteShippingConfigurationTest {
    private final ApplicationContextRunner runner =
            new ApplicationContextRunner()
                .withInitializer(context ->
                        context.getEnvironment()
                               .setActiveProfiles("demo"))
                .withUserConfiguration(
                        QuoteShippingConfiguration.class);

    @Test
    void demoProfileBuildsRequiredPorts() {
        runner.run(context -> {
            assertThat(context).hasSingleBean(OrderReader.class);
            assertThat(context).hasSingleBean(QuoteStore.class);
            assertThat(context).hasSingleBean(
                    QuoteShippingInputPort.class);
        });
    }
}
```

This example requires **Spring Boot Test and AssertJ** on the test classpath. It checks the bean set under the `demo` profile without starting a full HTTP server. For production, add tests for the production profile configuration and verify that **missing dependencies cause startup to fail**, rather than accidentally falling back to an in-memory store.

Some beans are created via conditional configuration or dynamic proxies; real tests should inspect the graph, types, qualifiers, resource cleanup, and external configurations appropriately, rather than merely counting beans.

### 10.5. Checking Inward Dependencies

Architecture tests such as ArchUnit or module rules can detect invalid cross-layer imports:

```text
example.domain:
  MUST NOT import example.application, example.adapter,
  example.bootstrap, or frameworks/ORM

example.application:
  MAY import example.domain
  MUST NOT import example.adapter, example.bootstrap, Spring,
  JDBC/ORM types, or deployment config

example.adapter:
  MAY import example.application/domain
  MAY import required technical libraries

example.bootstrap:
  MAY import all components needed to assemble the graph
```

**Do not treat the bootstrap's permission to import everything as an excuse to place business logic there.** The root depends on many components because it *wires* them, not because it *owns* policies.

## 11. Common Anti-Patterns When Assembling Applications

### 11.1. Putting `new` Adapters Inside Controllers or Interactors

```java
// Boundary violation: application decides the persistence implementation itself.
class QuoteShippingInteractor {
    private final OrderReader orders =
            new JdbcOrderReader(openDatabaseConnection());
}
```

The use case cannot be tested in isolation and becomes coupled to JDBC and connection configuration. Move creating `JdbcOrderReader` to the composition root so the interactor receives `OrderReader` via constructor.

### 11.2. Using a Service Locator Everywhere

```java
// Hidden dependency inside business code.
OrderReader orders = GlobalContainer.get(OrderReader.class);
```

Code declares its dependencies only at runtime, making requirements invisible from the constructor, hard to test outside the container, and coupled to a global framework. **The container should serve configuration/startup**, not act as a registry for every business object.

### 11.3. Using the Root as a "God Object"

A custom `ApplicationContext` class with hundreds of getters:

```java
context.getDatabase();
context.getPayments();
context.getClock();
context.getMailClient();
context.getRepositories();
```

if passed deep into use cases, becomes a **service locator in disguise**. Inject only the required ports into each constructor. You can split configuration across multiple modules/files to keep the logical root manageable, without granting arbitrary lookup power to the domain.

### 11.4. Reading Environment Variables Inside the Domain

```java
// Misplaced if fees are a deployment-configured policy.
String tier = System.getenv("SHIPPING_TIER");
long fee = ...;
```

If a policy truly has configurable parameters, the root can construct a `ShippingFeePolicy` with validated configuration data, or the use case can receive the policy from a contracted source. **Do not let entities or domain services know about the deployment environment.** Distinguish business-approved policy configuration from technical deployment details.

### 11.5. Creating Separate Pools per Adapter for the Same Resource

```java
// Anti-example: each adapter opens its own connection pool.
new JdbcOrderReader(newConnectionPool());
new JdbcQuoteStore(newConnectionPool());
```

In many cases, let the root create one configured pool and pass the shared `DataSource`. However, sharing a pool **does not automatically share transactions**: each operation must still manage its connection/transaction context properly.

### 11.6. Singletons Holding Per-Request State

A `@Singleton` presenter or interactor with a `currentUserId` field is easily overwritten by two concurrent requests. The root must understand **scopes**, and classes must also be designed to be stateless or properly confined. A DI container does not automatically make mutable objects thread-safe.

### 11.7. Root Knows Adapter Names but Ignores Semantics

`RemoteOrderReader` and `JdbcOrderReader` may implement the same interface yet differ in consistency, latency, timeouts, or access control. Do not only check "same method signature"; run contract tests and verify use-case correctness when switching adapters.

### 11.8. Falling Back to In-Memory When Production Storage Fails

When unable to connect to the database, silently switching to in-memory makes the app appear operational while losing data. Unless the business explicitly approves an offline/degraded mode with its own contract, the root should fail fast or mark itself unhealthy, **never pretending persistence guarantees remain intact**.

### 11.9. Ignoring Errors During Resource Initialization or Shutdown

A successful connection at startup does not guarantee continuous availability. Readiness, timeouts, retries, shutdown, and telemetry must be defined. When the root opens one resource and the next step fails, it must close already-opened resources to avoid leaks.

### 11.10. Turning Everything into an Interface Just to "Wire DI"

A pure `ShippingFeePolicy` can be instantiated directly in the root. There is no need to invent `IShippingFeePolicyFactoryProvider` without real variation or a genuine boundary need. **A composition root does not require every class to have an interface**; it requires important dependencies to be wired at a responsible boundary.

## 12. Composition Root Design Checklist

When reviewing a pull request that adds a port, adapter, or entry point, ask:

1. **Where is the root?** Can you identify the central point that creates and wires implementations?
2. **Does the use case receive dependencies via constructor?** Does it import concrete adapters, Spring context, or a service locator?
3. **Are ports owned by the consuming policy side?** Do signatures leak framework/SDK/ORM types?
4. **Is each port bound to an intentional implementation?** How are multiple beans or duplicate qualifiers handled?
5. **Is configuration validated?** Do missing endpoints, secrets, currencies, or timezones fail fast rather than silently defaulting wrongly?
6. **Are resource lifetimes clear?** Who creates and closes pools, clients, and workers; is any resource created per request?
7. **Are scopes safe?** Do singletons hold request state or share mutable formatters?
8. **Is there business logic in the root?** If so, move it back to the domain/application or appropriate policy configuration.
9. **Do cross-cutting decorators preserve semantics?** Are retries safe on ambiguous timeouts? Does caching make business data stale?
10. **Are bootstrap errors observable?** Does startup clearly report missing beans/config, and are readiness and shutdown correct?
11. **Can unit tests run without the root?** Does the use case work with fake ports and a fixed clock?
12. **Are there smoke/integration tests for the root?** Correct profile, correct adapters, no dependency cycles, graph executes a real request?
13. **Do other entry points reuse the application?** Do those paths enforce authentication and business authorization properly?
14. **Are adapter swaps verified?** Are contract tests and transaction/idempotency requirements preserved?

One particularly useful review question: **"If we switch PostgreSQL to another storage adapter tomorrow, which classes must change?"** Ideally, only adapters/mappings, composition root/config, and relevant tests—not entities, use cases, or unrelated controllers.

## 13. Refactoring Process from a Self-Wiring Application

Suppose a controller currently instantiates `JdbcOrderReader`, calls `UuidQuoteIdGenerator`, and builds the interactor on every request.

1. **Map the current graph.** Note all concrete dependencies and locations of `new`/`getBean`/`System.getenv`.
2. **Identify business policies.** Separate fee calculations, entity invariants, and use-case orchestration from controller code.
3. **Define the input port and outbound ports.** Name them after use-case needs; keep SQL/HTTP types out of signatures.
4. **Switch the interactor to constructor injection.** Require `OrderReader`, `QuoteStore`, `QuoteIdGenerator`, and the appropriate clock/policy.
5. **Move infrastructure mapping into adapters.** JDBC/HTTP/in-memory implementations implement the ports and are tested separately.
6. **Create the composition root at bootstrap.** Assemble config/resources, adapters, policies, interactors, and controller/CLI in order.
7. **Remove wiring from the input adapter.** Controller/CLI receives the input port and only translates requests and results.
8. **Design lifecycles and error handling.** Scopes, connection pools, transactions, shutdown, and missing config.
9. **Write layered tests.** Domain/use-case unit tests, adapter contract tests, composition smoke tests, and essential end-to-end tests.
10. **Test swapping an implementation.** Switch between fake/memory/different JDBC by changing wiring; verify no policy changes are dragged along.

You do not need to refactor the entire application in one pull request. Pick one use case with behavior tests, establish the boundary, and gradually move dependencies into the root. The root can be split into multiple feature configurations as dependencies grow, as long as a clear **final assembly path** remains at the entry point.

## 14. Practice Exercises

### Exercise A — Draw the Object Graph and Classify Dependencies

A web controller calls `ReserveSeatInteractor`. The interactor needs `SeatReader`, `ReservationWriter`, and `Clock`. Production has `JdbcSeatReader` and `JdbcReservationWriter`; tests have fake ports.

**Task:** Draw the graph at the composition root, indicating who owns each interface and where importing JDBC classes is permitted.

*Hint:* Input port belongs to application; output ports belong to application; adapters implement output ports; root creates and passes them into the interactor; the web controller knows only the input port and application DTOs.

### Exercise B — Refactor `new` Out of the Controller

```java
@PostMapping("/orders/{id}/quote")
public QuoteResponse quote(@PathVariable String id) {
    var useCase = new QuoteShippingInteractor(
            new JdbcOrderReader(dataSource),
            new JdbcQuoteStore(dataSource),
            new UuidQuoteIdGenerator(),
            Clock.systemUTC(),
            new ShippingFeePolicy());
    return map(useCase.issue(new QuoteShippingCommand(id)));
}
```

**Task:** Change the controller to receive `QuoteShippingInputPort` via constructor; move adapter/interactor instantiation into the root using plain Java or Spring `@Configuration`.

*Hint:* Build a shared graph at startup, make the controller dependency `private final QuoteShippingInputPort`, create commands per request, and map results to HTTP DTOs in the adapter.

### Exercise C — Using Two Implementations by Profile

You have `InMemoryQuoteStore` for demo and `JdbcQuoteStore` for production. Both implement `QuoteStore`.

**Task:** Describe conditional configuration by environment/profile. What happens if production is missing the DB URL or both beans are registered simultaneously?

*Hint:* The root explicitly picks the implementation; fail fast if production lacks configuration; if two beans exist, require an appropriate qualifier/conditional; never let the interactor call `System.getenv`.

### Exercise D — Lifecycle and Concurrency Bugs

A `@Singleton` controller has a `currentUserId` field. A `JdbcOrderReader` keeps a `Connection` open permanently in a field. Two concurrent requests arrive.

**Task:** Analyze at least two risks, fix the scope/ownership, and state the root's role.

*Hint:* Controller should use local variables/immutable commands; reader should hold a shared `DataSource` and borrow/close a `Connection` per operation/transaction. The root creates the pool, manages shutdown, and avoids request state in singletons.

### Exercise E — Testing Wiring Without Confusing It with Business Tests

Write a unit test for `QuoteShippingInteractor` with a fake reader, store, and ID generator. Write an additional smoke test for `CliCompositionRoot` with a fixed clock.

**Task:** What does each test prove, and what does it not prove?

*Hint:* The unit test verifies fees, orchestration order, and saved data; the smoke test verifies the demo graph wires cleanly and the CLI runs. Neither test replaces JDBC integration tests, Spring production profile tests, or real security systems.

### Exercise F — Transaction Decorator and Idempotency

A use case saves an order and then publishes an event. When publishing times out, the client retries the entire command and may create a second order.

**Task:** Explain why merely injecting `EventPublisher` is insufficient; propose a transaction/outbox/idempotency design and where to wire decorators.

*Hint:* The root attaches transaction decorators/configuration, but the use-case/port contract must define consistency. An outbox in the same transaction plus an idempotent consumer can reduce risks, depending on the architecture.

## 15. Takeaways

**The composition root is the application's assembly point, not a place to put business policies.** It reads configuration, selects port implementations, initializes resources, constructs interactors, connects input adapters, and manages lifecycles. The root is allowed to know both adapters and the application layer because it resides in the outer layer; the domain/use cases must never import back into the root or implementation details.

**Dependency Injection does not require an IoC container.** In plain Java, the root intentionally uses constructors and `new`. In Spring, `@Configuration` and `@Bean` let the container construct the graph, while the designer remains responsible for scopes, configuration, adapter selection, and contract compatibility.

When the domain, use cases, boundaries, adapters, and composition root each have clear responsibilities, you can swap UIs, databases, frameworks, or integration providers by changing the appropriate outer components. Unit tests protect policies; adapter tests protect contracts; composition smoke tests protect wiring; and integration tests verify that the application **actually runs under the chosen configuration**.
