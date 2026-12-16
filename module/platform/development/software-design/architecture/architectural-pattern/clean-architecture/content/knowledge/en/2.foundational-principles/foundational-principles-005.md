# Distinguishing Dependency Inversion, Dependency Injection, and IoC Container

## 1. Why Are These Three Concepts Often Confused?

In a system applying **Clean Architecture**, learners often hear three sentences like these:

- "Use **Dependency Inversion** so business logic does not depend on the database."
- "Use **Dependency Injection** to pass the repository into the use case."
- "Configure the **IoC Container** to automatically create and wire objects."

These three sentences relate to the same system, yet each addresses **a different kind of problem**. Treating them as one makes development teams create excessive interfaces, pull frameworks into business code, or believe that merely adding a dependency injection annotation makes an architecture clean.

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module, the goal is to separate business policies from UI, database, and framework according to the **Dependency Rule**, design entities, use cases, boundaries, adapters, and composition roots, and test dependencies. To achieve that, we must distinguish them accurately:

> **Dependency Inversion (DIP)** is a **dependency design principle**; **Dependency Injection (DI)** is a **technique for supplying dependencies**; **IoC Container** is a **tool for managing and wiring dependencies**, commonly executing DI.

After this lesson, you will be able to identify the right import direction between application and adapter, wire objects with manual DI or a container, explain why a system with DI can still violate DIP, and test use cases without booting a framework.

## 2. Quick Comparison Table

| Criterion | Dependency Inversion Principle (DIP) | Dependency Injection (DI) | IoC Container |
| --- | --- | --- | --- |
| Nature | A design principle from SOLID | A technique for passing dependencies into an object | A system/tool that creates, configures, and wires objects |
| Core question | **Whom should source code depend on?** | **How are dependencies supplied?** | **Who manages creating and wiring dependencies?** |
| Direct goal | High-level policies do not depend on low-level details; both depend on suitable abstractions | Separate using a dependency from instantiating it | Manage the dependency graph, lifetimes, and object creation config |
| How it appears | Interfaces/ports at boundaries needed by the policy side; adapters implement them | Constructor, method, or property injection | Provider/bean registration, resolution, lifecycle, scope |
| Requires a framework? | No | No | Usually a library/framework or a custom container |
| Can stand alone? | Yes, no container needed | Yes, manual DI suffices | Can exist without guaranteeing proper DIP design |
| Risk if misused | Abstractions in the wrong layer or leaking ORM/SDK types | Injecting concrete types directly, hiding required dependencies | Service locator, hidden dependencies, circular initialization, opaque config |

**IoC (Inversion of Control)** is the broader idea: control over certain execution steps or instantiation is transferred from application code to an orchestrator. An **IoC Container** is a concrete mechanism applying that idea to manage objects. DI is one form of IoC for supplying dependencies; not all IoC is DI, and not all DI needs a container.

## 3. Dependency Inversion: Inverting Source-Code Dependencies

### 3.1. The Rules of DIP

The Dependency Inversion Principle (the **D** in SOLID) is typically stated in two clauses:

1. **High-level** modules (containing important policies) should not depend directly on **low-level** modules (containing implementation details); both should depend on appropriate **abstractions**.
2. Abstractions should not depend on details; **details should depend on abstractions**.

"High-level" and "low-level" here refer to **policy level versus implementation mechanism**, not human priority or folder placement. For instance, a use case calculating shipping fees is high-level compared to PostgreSQL query code, because it expresses business intent while SQL is merely a means of supplying data.

Directly dependent design:

```text
application/QuoteShipping
          |
          | import, new, call concrete methods
          v
adapter/JdbcOrderReader ---> JDBC ---> PostgreSQL
```

If the use case knows the name `JdbcOrderReader` or the `ResultSet` API, switching storage mechanisms can force edits to business code.

Applying DIP with an **output port** owned by application:

```mermaid
flowchart TD
    U["QuoteShipping (use case)"] -->|"uses"| P["OrderReader (port/interface)"]
    J["JdbcOrderReader (adapter)"] -.->|"implements"| P
    J --> DB[("PostgreSQL")]
    U --> D["Order (domain entity)"]
```

At the **source-code dependency** level:

- `QuoteShipping` knows `OrderReader` and `Order`, and does not import `JdbcOrderReader`.
- `JdbcOrderReader` knows and implements `OrderReader`, and knows JDBC.
- Domain `Order` knows neither JDBC, Spring, nor any container.

At runtime, a call from the use case through `OrderReader` **can reach** `JdbcOrderReader`. Runtime call direction does not alter source-code dependency direction. This is the fundamental distinction enabling an inner component to use an outer component's functionality without being tied to its implementation.

### 3.2. DIP and the Clean Architecture Dependency Rule

In **Clean Architecture**, the *Dependency Rule* requires source-code dependencies to point **inward**, toward more stable policies. DIP is a key tool for enforcing this rule at boundaries such as databases, HTTP, gateways, or messaging:

- The **Dependency Rule** describes the **overall dependency direction across architectural rings/layers**.
- **DIP** guides **how to invert dependencies** when a policy needs to invoke an external mechanism.

The two concepts reinforce each other but are not identical: a system can apply DIP in a few classes while still letting domain import framework data types elsewhere, thereby failing full Dependency Rule compliance.

### 3.3. Not "Create an Interface for Every Class"

An interface only has value when it expresses a **reasonable need of the consumer** or establishes a meaningful boundary. For example, `OrderReader.findById` states what the use case needs to know. By contrast, `IGenericRepository` holding dozens of ORM operations that no use case fully needs usually just shifts tight coupling onto another name.

No interface is needed for a pure fee calculation function, a simple value object, or every class just to fill out layers. DIP addresses the **direction and nature of dependencies**, not interface count.

## 4. Dependency Injection: How Dependencies Are Supplied

DI occurs when an object **receives the collaborators it needs from outside**, instead of deciding how to instantiate all those collaborators itself.

Example violating isolation by instantiating details internally:

```java
// Counter-example: application directly knows the JDBC adapter.
public final class QuoteShipping {
    private final JdbcOrderReader orders = new JdbcOrderReader(/* ... */);

    public long execute(String orderId) {
        return orders.findById(orderId)
                .orElseThrow()
                .shippingFeeVnd();
    }
}
```

DI via constructor:

```java
// Application requires only a contract.
public final class QuoteShipping {
    private final OrderReader orders;

    public QuoteShipping(OrderReader orders) {
        this.orders = java.util.Objects.requireNonNull(orders);
    }

    public long execute(String orderId) {
        return orders.findById(orderId)
                .orElseThrow()
                .shippingFeeVnd();
    }
}
```

Now outer code is responsible for creating a concrete `OrderReader` and **injecting** it into the constructor. The use case can receive a JDBC implementation in production or a fake during testing.

### 4.1. Forms of DI

| Form | How it works | When appropriate | Notes |
| --- | --- | --- | --- |
| Constructor injection | Pass dependencies when instantiating with `new` | Mandatory dependencies fixed for the object's lifetime | Usually the clearest choice; convenient for unit tests |
| Method injection | Pass via a method parameter | Dependencies varying per call or per-request data | Avoid turning shared collaborators into unclear hidden dependencies |
| Property/setter injection | Assign after construction | Certain optional dependencies or specific framework hooks | Can create a window where the object is not ready for use |

For **mandatory** use case dependencies, constructor injection typically yields the clearest contract. Neither annotations nor a container are required to perform constructor injection.

### 4.2. DI Does Not Automatically Equal DIP

The snippet below **uses DI** because outer code passes an object into the constructor, yet **does not achieve DIP** because application still depends on a concrete implementation type:

```java
// Still violates the dependency direction Clean Architecture aims for.
public final class QuoteShipping {
    private final JdbcOrderReader orders;

    public QuoteShipping(JdbcOrderReader orders) {
        this.orders = orders;
    }
}
```

Changing the parameter from `JdbcOrderReader` to `OrderReader` is a **dependency design** change. Passing the object into the constructor is merely **wiring**. Both decisions must be right so business code does not have to know JDBC details.

## 5. Complete Example: From Policy to Adapter

Consider a shipping fee quoting feature: orders from **500,000 VND** get free shipping; orders below that threshold cost **25,000 VND** inner-city or **40,000 VND** outer-city. The goal is to allow swapping databases, adding a CLI, or testing rules without unnecessarily editing controllers or use cases.

The following Java snippets illustrate separate files of a Java 17+ application. Framework pieces appear only in adapters and the composition root.

### 5.1. Entity Holds Business Rules

```java
// demo/domain/Order.java
package demo.domain;

import java.util.Objects;

public record Order(String id, long subtotalVnd, Area area) {
    public enum Area { INNER_CITY, OUTER_CITY }

    public Order {
        if (id == null || id.isBlank() || subtotalVnd < 0) {
            throw new IllegalArgumentException("Invalid order data");
        }
        Objects.requireNonNull(area, "area");
    }

    public long shippingFeeVnd() {
        if (subtotalVnd >= 500_000L) return 0L;
        return switch (area) {
            case INNER_CITY -> 25_000L;
            case OUTER_CITY -> 40_000L;
        };
    }
}
```

`Order` imports neither HTTP, JDBC, Spring, nor `OrderReader`. The rule is expressed using business language and data. Using integer VND units avoids floating-point rounding errors in the example; multi-currency applications need dedicated money models and rounding rules.

### 5.2. Application Owns the Output Port

```java
// demo/application/OrderReader.java
package demo.application;

import demo.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findById(String id);
}
```

`OrderReader` is a data-facing **boundary/port**: it expresses the need to "read an order by ID", without dictating a database, table name, or ORM. Crucially, **the abstraction belongs to the application side** because the use case needs it; the adapter will depend back on this interface.

```java
// demo/application/QuoteShipping.java
package demo.application;

import demo.domain.Order;
import java.util.Objects;

public final class QuoteShipping {
    private final OrderReader orders;

    public QuoteShipping(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public long execute(String orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found: " + orderId));
        return order.shippingFeeVnd();
    }
}
```

The use case holds the behavior: load the order, handle missing orders, and compute the fee. Because it imports no adapters, it can work with any `OrderReader` honoring the contract.

### 5.3. Adapter Implements the Port Using JDBC

```java
// demo/adapter/jdbc/JdbcOrderReader.java
package demo.adapter.jdbc;

import demo.application.OrderReader;
import demo.domain.Order;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcOrderReader implements OrderReader {
    private final DataSource dataSource;

    public JdbcOrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public Optional<Order> findById(String id) {
        String sql = "SELECT id, subtotal_vnd, area FROM orders WHERE id = ?";
        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            try (var rows = statement.executeQuery()) {
                if (!rows.next()) return Optional.empty();
                return Optional.of(new Order(
                        rows.getString("id"),
                        rows.getLong("subtotal_vnd"),
                        Order.Area.valueOf(rows.getString("area"))));
            }
        } catch (SQLException ex) {
            throw new IllegalStateException("Failed to read order", ex);
        }
    }
}
```

The adapter knows SQL and converts records into `Order`. The example assumes the `area` column stores valid enum names and required columns are non-null. In a real system, the adapter also needs to handle value mapping, data errors, transactions, and retry policies as required. Those decisions belong at the appropriate boundary rather than leaking `ResultSet` types into application.

### 5.4. Wiring with Manual DI

An application initialization component (**composition root**) instantiates and connects the objects:

```java
// demo/bootstrap/Bootstrap.java
package demo.bootstrap;

import demo.adapter.jdbc.JdbcOrderReader;
import demo.application.OrderReader;
import demo.application.QuoteShipping;
import javax.sql.DataSource;

public final class Bootstrap {
    private Bootstrap() {}

    public static QuoteShipping buildQuoteShipping(DataSource dataSource) {
        OrderReader orderReader = new JdbcOrderReader(dataSource);
        return new QuoteShipping(orderReader);
    }
}
```

This is already **DI**, and the use case code complies with **DIP** because it knows only `OrderReader`. There is no IoC Container yet, and **none is required** to achieve this dependency principle.

In a real application, the entry point supplies a configured `DataSource` to `Bootstrap.buildQuoteShipping(dataSource)` and passes the use case to the controller or task using it. This is a factory in the composition root, not the startup code for the entire application.

## 6. IoC Container: Automating Wiring

When a system has many use cases and adapters, manual instantiation can involve a long object chain:

```text
Web server
   -> Controller
       -> QuoteShipping
           -> OrderReader
               -> JdbcOrderReader
                   -> DataSource
```

An **IoC Container** holds object creation configuration and resolves dependencies when wiring the graph. In Spring, container-managed objects are commonly called **beans**. A container can assist with:

1. **Registering how objects are created:** declaring beans/providers, annotations, or configuration.
2. **Finding and supplying dependencies:** using type, name, or qualifiers to select a matching implementation.
3. **Managing lifetimes/scopes:** e.g., singleton, prototype, or request scope depending on the container.
4. **Managing startup and shutdown:** wiring order, lifecycle callbacks, and managed resources.
5. **Detecting certain graph errors:** missing dependencies, multiple candidates, or unresolvable dependency cycles.

### 6.1. IoC Container Example Using Spring

Keep `Order`, `OrderReader`, `QuoteShipping`, and `JdbcOrderReader` above unchanged. Only configure wiring on the outside:

```java
// demo/bootstrap/AppConfiguration.java
package demo.bootstrap;

import demo.adapter.jdbc.JdbcOrderReader;
import demo.application.OrderReader;
import demo.application.QuoteShipping;
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AppConfiguration {
    @Bean
    OrderReader orderReader(DataSource dataSource) {
        return new JdbcOrderReader(dataSource);
    }

    @Bean
    QuoteShipping quoteShipping(OrderReader orderReader) {
        return new QuoteShipping(orderReader);
    }
}
```

When Spring has a configured `DataSource` bean, the container can create the `OrderReader` bean from it and pass `OrderReader` into `QuoteShipping`. Selecting and instantiating objects is the responsibility of the **composition root/container**; the use case remains plain Java and can still be instantiated manually in tests.

Spring here is **one example of a container**, not a requirement of Clean Architecture. With CDI, Guice, .NET DI, NestJS, or other containers, registration/resolution syntax may differ, while the wiring role is similar. If multiple `OrderReader` beans exist, a disambiguation mechanism such as qualifiers or explicit configuration is needed; a container cannot guess business policy.

### 6.2. Having a Container Does Not Automatically Mean Sound Architecture

An application class can be instantiated by Spring while still depending directly on an adapter:

```java
// Passing via Spring still fails to fix wrong-way dependencies.
@Component
public class QuoteShipping {
    private final JdbcOrderReader orders;

    public QuoteShipping(JdbcOrderReader orders) {
        this.orders = orders;
    }
}
```

This code may use **container-performed DI**, yet **violates DIP** because the policy class imports `JdbcOrderReader` from the outer layer. A container solves object instantiation; it does not decide which layer an abstraction belongs to.

Conversely, `@Configuration` in the composition root **is allowed to know both use cases and adapters** because its job is to connect components. Accepting concrete dependencies at the **outer-layer startup point** does not mean allowing them to spread into domain/application.

## 7. Runtime Call Flow and Import Direction Are Two Different Things

This is the most common source of confusion when learning Clean Architecture:

```mermaid
flowchart LR
    C["HTTP Controller"] -->|"calls"| U["QuoteShipping"]
    U -->|"type reference"| P["OrderReader"]
    J["JdbcOrderReader"] -.->|"implements"| P
    J --> DB[("PostgreSQL")]
    R["Composition root / Container"] -->|"creates, wires"| C
    R -->|"creates, wires"| U
    R -->|"creates, wires"| J
```

**At compile/import time**, `QuoteShipping` depends on `OrderReader`. `JdbcOrderReader` also depends on `OrderReader`. **At runtime**, `QuoteShipping.execute()` calls `OrderReader.findById()`, and the actual object receiving the call can be `JdbcOrderReader` wired in by the container.

In other words:

- **DIP determines the path of source-code dependencies.**
- **DI determines which object is supplied to a constructor.**
- **IoC Container orchestrates wiring, scopes, and lifecycles according to configuration.**

Do not misunderstand "dependency inversion" as "all runtime calls must point inward". The intermediary contract is precisely what lets calls go outward while keeping use case code independent of adapters.

## 8. Combinations Encountered in Projects

| Scenario | Correct DIP? | Has DI? | Has container? | Assessment |
| --- | --- | --- | --- | --- |
| Use case receives `JdbcOrderReader` via constructor | No | Yes | Optional | Better object supply than `new` inside, but dependency direction is still wrong |
| Use case receives `OrderReader`, `main` constructs `JdbcOrderReader` and passes it in | Yes | Yes | No | Often sufficient for small systems or apps with few dependencies |
| Spring passes bean `JdbcOrderReader` directly into use case | No | Yes | Yes | Framework does not fix broken dependency design |
| Spring configures `OrderReader` port and external JDBC implementation | Yes | Yes | Yes | Separates policy, mechanism, and wiring |
| Pure domain function accepting values with no external services | DIP not needed here | No service injection needed | Not needed | Avoid creating interfaces/containers when no dependency needs isolation |

**Note:** "Has DIP" in the table means **at the application → persistence boundary of the example**, not a certification that the entire system obeys every architectural rule.

## 9. Unit Testing the Use Case: Proof of Boundaries

When a use case receives an `OrderReader` via constructor, we can swap the real adapter for a fake **without starting Spring or opening a PostgreSQL connection**:

```java
// demo/application/QuoteShippingTest.java (JUnit 5)
package demo.application;

import demo.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class QuoteShippingTest {
    @Test
    void appliesShippingPolicyUsingFakeReader() {
        OrderReader fake = id -> Optional.of(
                new Order("A1", 200_000L, Order.Area.INNER_CITY));

        QuoteShipping useCase = new QuoteShipping(fake);

        assertEquals(25_000L, useCase.execute("A1"));
    }

    @Test
    void reportsMissingOrder() {
        OrderReader fake = id -> Optional.empty();
        QuoteShipping useCase = new QuoteShipping(fake);

        assertThrows(IllegalArgumentException.class,
                () -> useCase.execute("NOT-FOUND"));
    }
}
```

The first fake intentionally serves a single case; in a larger test suite, a fake can use `Map<String, Order>` to reflect ID lookups. Plain tests work because of explicit dependency design, **not relying on Spring's auto-wiring features**.

**Integration tests** for `JdbcOrderReader` against a real schema or representative environment are still required: verifying SQL queries, `area` mapping, connection errors, and transactions. Container configuration must also be tested for missing beans, correct scopes, and successful resolution; unit tests do not prove wiring works.

### Checking Dependency Direction with Tools

Besides behavioral tests, you can enforce module rules or import checks:

```text
domain       -> must not import application, adapter, bootstrap, Spring
application  -> may import domain; must not import adapter, bootstrap, JDBC/Spring
adapter      -> may import application/domain and technical libraries
bootstrap    -> allowed to import application, adapter, and framework to wire dependencies
```

These rules can be verified with ArchUnit, module boundary checkers, lint rules, or appropriate build configurations. Enforcement depends on actual module/package layout; the goal is to make wrong-way imports easy to catch before deployment.

## 10. Common Design Mistakes

### 10.1. Using a Container as a Global Service Locator

```java
// Avoid pulling the container into the use case to look up dependencies itself.
public final class QuoteShipping {
    public long execute(String id) {
        OrderReader orders = GlobalContainer.getBean(OrderReader.class);
        return orders.findById(id).orElseThrow().shippingFeeVnd();
    }
}
```

`QuoteShipping`'s dependency is no longer visible in its constructor; unit tests must prepare a container or global state; application code depends on an external API. A better approach is **letting the composition root resolve dependencies** and pass `OrderReader` into the use case. Do not confuse the container instantiating dependencies at startup with domain/use case actively fetching objects from the container.

### 10.2. Putting Framework Annotations in Domain Before Necessary

Placing `@Component`, `@Autowired`, or persistence annotations all over entities/use cases just for container component scanning can make policies hard to decouple from the framework. Not all annotations carry equal harm; the checkpoint is **whether domain/application must import framework libraries to compile or be tested**.

Using `@Bean` configuration in the bootstrap layer as shown above allows domain and use cases to remain independent of Spring. When another approach is chosen in practice, weigh dependency cost rather than applying rules mechanically.

### 10.3. Abstractions Leaking Infrastructure Details

```java
// Unsuitable for a port owned by application:
interface OrderReader {
    java.sql.ResultSet findById(String id);
}
```

Although it is an interface, `ResultSet` forces the use case to know JDBC and connection lifecycles. Ports should return business types or data types defined on the inside. Similarly, avoid bringing `JpaRepository`, HTTP requests, ORM entities, or SDK responses into use case contracts if they are merely adapter details.

### 10.4. Circular Dependencies and Inappropriate Scopes

If `ServiceA` needs `ServiceB` and `ServiceB` needs `ServiceA`, a container may report an error or require complex object-creation workarounds. This is usually a signal to revisit responsibilities or interaction protocols between the two components, not just silence the container.

If a singleton directly holds an object containing per-request mutable data, unintended shared state can occur. Scope and thread safety are distinct implementation concerns that DI/containers do not automatically guarantee for arbitrary designs.

### 10.5. Overusing Abstractions and Containers

For a small task with just a few pure functions, putting every object in a container increases code-reading, configuration, and debugging overhead. Prefer the simplest model that fits real needs: manual constructor injection can suffice for a long time. Introduce a container only when dependency graphs, lifecycles, or configuration become worthwhile to automate.

## 11. How to Decide in a Real Project

When starting or refactoring a feature, follow this order:

1. **Identify policies to protect:** fee rules, refund conditions, use case orchestration, business constraints.
2. **Identify replaceable details:** JDBC, HTTP clients, payment gateways, filesystem, message brokers, UI.
3. **Design ports around use case needs:** place interfaces and contract types in the appropriate application/domain layer; keep external types out of return values.
4. **Write adapters depending on ports:** adapters handle mapping and technical interactions.
5. **Choose how to supply dependencies:** manual constructor injection or an IoC Container in the composition root.
6. **Verify:** test use cases with fakes, test adapters with integration tests, test wiring, and block wrong-way imports.

For example, if the team swaps PostgreSQL for an HTTP order-reading service: add `HttpOrderReader implements OrderReader` and update wiring. If data contracts and behavior remain unchanged, `QuoteShipping` and shipping fee logic can stay intact. If the new source cannot uphold consistency guarantees required by the use case, reassess the port and workflow; DIP does not make every infrastructure swap free.

## 12. Self-Check: Do You Distinguish Them Properly?

**Question 1.** A use case accepts `PaymentGateway` via constructor, adapter `StripeGateway` implements `PaymentGateway`, and `main` instantiates with `new` and passes it in. Does the system need Spring to be Clean Architecture?

*Hint:* No. The port owned by the policy side and the adapter depending on the port demonstrate DIP; `main` passing the object is DI; a container is just one option for managing wiring.

**Question 2.** A class has `@Autowired`, yet its constructor parameter is a concrete `MysqlUserRepository`. Does the class use DI? Does it obey DIP at the persistence boundary?

*Hint:* Yes, it uses DI; it does not yet reflect DIP at that boundary because the policy layer depends on a concrete adapter.

**Question 3.** To unit test a use case, you have to call `SpringApplication.run(...)` before you can instantiate an object. Is this guaranteed proof of flawed architecture?

*Hint:* Not enough to conclude for the whole system. Find the root cause: does the use case need beans/framework due to leaked technical details, or merely because of how the test was written? A pure use case with constructor dependencies can usually be instantiated directly.

**Question 4.** Why is `AppConfiguration` allowed to import `JdbcOrderReader`, whereas `QuoteShipping` should avoid importing it?

*Hint:* `AppConfiguration` is the outer composition root tasked with wiring implementations; `QuoteShipping` holds policy and should remain independent of the JDBC choice.

**Mini-exercise:** Draw a source-code diagram and a runtime call diagram for the flow "place order → calculate fees → send email". Mark the port for the email service, the SMTP adapter, and the composition root. Try replacing SMTP with an email API: specify exactly which code changes and which tests should run.

## 13. Key Takeaways

- **DIP** answers: *Who depends on which abstraction?* High-level policies are not locked into low-level details.
- **DI** answers: *How does an object receive its collaborators?* Constructor injection can be done entirely manually.
- **IoC Container** answers: *Who creates, wires, and manages objects?* Containers automate wiring/lifecycle but do not automatically design proper boundaries.
- The **Dependency Rule** in Clean Architecture requires imports to point toward policies. **Ports belong inside, adapters implement outside, and the composition root connects them**.

Recognizing these three concepts accurately helps make Clean Architecture designs easier to change, keeps frameworks out of business logic, and keeps use case tests independent of databases or containers.