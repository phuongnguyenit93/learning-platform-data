# DSL Embedded in a Host Language

A Domain-Specific Language (DSL) can be built as a standalone language with its own syntax and processor, or expressed directly inside a general-purpose programming language. The second approach is called an **embedded DSL**, also commonly referred to as an **internal DSL**. An embedded DSL leverages the syntax, type system, functions, objects, and tools of a **host language** to express concepts of a specific domain.

For example, the Java Stream API lets you describe data filtering and transformation operations as a chain of expressions:

~~~java
List<String> customerNames = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .toList();
~~~

Readers can recognize the business meaning of the `filter` and `map` steps, while the compiler still parses the program using Java syntax. The Stream API methods create a DSL-like style of expression for the data stream processing domain.

An embedded DSL is appropriate when users can work within the host language, when the domain can be modeled well with APIs, and when the benefits of the host language's data types, IDE, compiler, and ecosystem outweigh the need for a completely independent syntax.

## 1. Concept and How It Works

### What Is a Host Language?

A host language is the general-purpose programming language that hosts the DSL representation. For example:

- Java can act as a host language for workflow configuration, testing, or data querying DSLs via APIs.
- Kotlin can act as a host language for UI-building, configuration, or testing DSLs using lambdas with receivers.
- Groovy can act as a host language for build configuration and automation DSLs.
- Scala can act as a host language for data processing or computational modeling DSLs.
- Ruby can act as a host language for configuration description, routing, or testing DSLs.

The host language provides the syntactic and semantic foundation. The embedded DSL adds a set of APIs, conventions, and data types whose names closely match business domain terminology.

### What Is an Embedded DSL?

An embedded DSL is a specialized form of expression built using valid constructs of a host language. Designers create functions, methods, classes, objects, data types, and composition rules so users can write programs close to the domain's language.

Typically, an embedded DSL does not need a standalone parser. The host language's compiler or interpreter parses the source code; the DSL's APIs receive the calls and construct structures, validate rules, or perform corresponding actions.

For example, a library may provide `rule`, `when`, and `then` methods. When a user writes:

~~~java
policy("standard")
    .rule("confirm paid orders", Order::isPaid, Order::confirm);
~~~

`policy` and `rule` are Java methods. The library defines their meaning in the order policy domain. The Java compiler checks syntax, parameter types, called methods, and return types.

### An Embedded DSL Is Not DSL Text Placed Inside a String

It is important to distinguish a true embedded DSL from another language placed inside a string literal in a host program.

For example:

~~~java
String sql = "select id, name from customer where active = true";
PreparedStatement statement = connection.prepareStatement(sql);
~~~

The SQL snippet sits inside a Java program, but the `select ... from ... where ...` syntax is not Java syntax. SQL has its own grammar and processor; Java merely stores and passes that string to the database management system. This is usually referred to as an external language embedded in source code or a query string, rather than an internal DSL expressed through Java APIs.

Conversely, when using a typed API like Criteria API or a query-building library with Java method calls, that expression is an embedded DSL. An application can combine both approaches: the Java API builds a query structure, and the library then generates SQL to send to the database.

## 2. Position of Embedded DSLs Within Internal and External DSLs

The two implementation directions are commonly distinguished as follows:

- **Internal DSL:** relies on the syntax and mechanisms of a host language. The DSL is typically expressed through typed APIs, expressions, lambdas, builders, or other language constructs.
- **External DSL:** has its own grammar and syntax, usually requiring a dedicated lexer/parser, semantic analyzer, intermediate model, and executor or code generator.

An embedded DSL is the representative implementation style of an internal DSL. However, a project can combine both: providing an external DSL for business specialists while offering an embedded API for developers who need deep integration with the application.

| Criterion | DSL Embedded in a Host Language | External DSL |
|---|---|---|
| Syntax | Follows host language syntax, shaped through APIs and conventions. | Has its own grammar designed for the domain. |
| Parsing | Uses the host language's parser. | Usually requires a dedicated lexer/parser or parser generator. |
| Type checking | Can leverage the host language's type system. | Must define and implement the DSL's own type/semantic checking. |
| IDE | Usually leverages code completion, navigation, refactoring, and error checking of the host IDE. | Needs plugins or custom language support for a comparable experience. |
| Freedom of syntax design | Constrained by the host language's grammar. | Can design syntax closer to business language. |
| Users | Usually suited for programmers familiar with the host language. | Can target business specialists if the syntax is approachable. |
| Integration | Directly calls types, functions, libraries, and components of the host application. | Requires integration mechanisms, data mapping, or code generation. |
| Deployment | Usually distributed as a library or module of the host language. | Must distribute a dedicated processor, tooling, and potentially a separate runtime environment. |
| Dependencies | Tied to the versions, conventions, and ecosystem of the host language. | Depends on the DSL's own processor and tooling. |

Neither direction is best in every case. The decision should be based on users, domain complexity, syntactic requirements, integration environment, and maintenance costs.

## 3. Techniques for Building Embedded DSLs

An embedded DSL is usually formed from one or more of the techniques below. Techniques can be combined to produce an API that is both readable and strongly type-checked.

### 3.1. Fluent Interface and Method Chaining

A **fluent interface** is an API design style where method calls chain together into an expression readable as a sequence of operations. Methods typically return the current object or a subsequent builder object.

Example:

~~~java
List<Order> eligibleOrders = orders.stream()
    .filter(Order::isPaid)
    .filter(order -> !order.isCancelled())
    .sorted(Comparator.comparing(Order::createdAt))
    .toList();
~~~

The call chain expresses sequential conditions and operations on the collection of orders. Each method returns a `Stream` so the next step can continue chaining.

When designing an API of this style, note that:

- Method names should use domain vocabulary.
- Return types must permit valid subsequent steps.
- Call order must have a clear meaning.
- Chains should not become excessively long or force users to remember many implicit rules.
- It must be clear which operations only configure and which actually execute.

### 3.2. Builder Pattern

The builder pattern helps construct a configuration object or multi-step model with a readable API. It is particularly useful when the DSL has many optional properties, rules, or configuration branches.

Example of building a delivery policy:

~~~java
DeliveryPolicy policy = DeliveryPolicy.builder()
    .name("standard-delivery")
    .maxDistanceKm(30)
    .allowWeekendDelivery(false)
    .requireSignature(true)
    .build();
~~~

Users do not have to call a constructor with many hard-to-remember parameters. Each builder method conveys part of the configuration's meaning. The `build()` method can check required fields and invariants before creating the final object.

Builders work well when structures are described property by property. If the domain has conditional branches or action flows, builders can be combined with lambdas or nested configuration objects.

### 3.3. Lambdas and Functional Interfaces

Lambdas let users pass a piece of behavior into an API. In Java, functional interfaces such as `Predicate<T>`, `Function<T, R>`, `Consumer<T>`, `Supplier<T>`, and `BiFunction<T, U, R>` are commonly used to represent conditions, transformations, actions, or lazily computed values.

Example:

~~~java
List<Order> urgentOrders = orders.stream()
    .filter(order -> order.priority() == Priority.HIGH)
    .filter(order -> order.deliveryDate().isBefore(deadline))
    .toList();
~~~

The two lambdas express conditions in domain terms. API designers can choose function types to control the input data and results users are allowed to provide.

Lambdas also enable building nested structures:

~~~java
workflow("fulfill-order", workflow -> {
    workflow.step("validate", context -> validateOrder(context));
    workflow.step("reserve", context -> reserveInventory(context));
    workflow.step("ship", context -> createShipment(context));
});
~~~

In this example, the lambda receives a `workflow` configuration object and declares the steps. This structure is useful for DSLs describing workflows, tests, or policies.

### 3.4. Static Imports and Domain-Near API Naming

Java supports `static import`, allowing static methods to be called without writing the class name at every call. This can make DSL expressions shorter:

~~~java
import static com.example.policy.Policies.policy;

Policy standard = policy("standard")
    .rule("paid orders", Order::isPaid, Order::confirm)
    .build();
~~~

Method and parameter names should be chosen so readers understand the intent. However, generic names such as `of`, `do`, `with`, and `run` should not be overused everywhere if they remove context or cause import collisions.

### 3.5. Generics and Domain Data Types

Generics help a DSL API restrict valid data types and propagate type information across steps. For example, a builder can ensure one step only accepts `Order`, while a payment-processing step only accepts `Payment`.

~~~java
public interface Rule<T> {
    boolean matches(T value);
    void apply(T value);
}

public final class Rules {
    public static <T> Rule<T> rule(
            Predicate<T> condition,
            Consumer<T> action) {
        return new Rule<>() {
            @Override
            public boolean matches(T value) {
                return condition.test(value);
            }

            @Override
            public void apply(T value) {
                action.accept(value);
            }
        };
    }
}
~~~

When calling `Rules.rule(Order::isPaid, Order::confirm)`, the compiler can infer `T` as `Order` if method signatures are compatible. If a function not accepting `Order` is passed, a type error can be detected at compile time.

Domain data types also help prevent mixing up values that share the same primitive type. For instance, `OrderId` and `CustomerId` can be two distinct types rather than both using `String`. This makes the API clearer and reduces accidental data mix-ups.

### 3.6. Extension Functions and Receiver Lambdas

Some host languages support stronger API syntactic extensions than Java. Kotlin has extension functions and lambdas with receivers, allowing nested structures close to configuration languages.

~~~kotlin
data class Order(val id: String, val paid: Boolean)

class OrderPolicyBuilder {
    private val checks = mutableListOf<(Order) -> Boolean>()

    fun require(description: String, check: (Order) -> Boolean) {
        checks += check
    }
}

fun orderPolicy(block: OrderPolicyBuilder.() -> Unit): OrderPolicyBuilder {
    return OrderPolicyBuilder().apply(block)
}

val policy = orderPolicy {
    require("order must be paid") { order -> order.paid }
}
~~~

The lambda `OrderPolicyBuilder.() -> Unit` has `OrderPolicyBuilder` as its receiver. Inside the block, users can call `require` directly without writing `builder.require(...)`. This is a common technique for building Kotlin DSLs.

Java does not have extension functions or receiver lambdas in the way Kotlin provides. In Java, a similar experience can be achieved with builders, nested methods, static imports, and lambdas receiving an explicit configuration object.

### 3.7. Operator Overloading and Host-Specific Syntax

Some languages allow redefining the meaning of operators for user-defined types. Kotlin and Scala have such mechanisms; Java does not support user-defined operator overloading.

For example, Kotlin can use the `plus` operator for a domain type:

~~~kotlin
data class Money(val amount: Long) {
    operator fun plus(other: Money) = Money(amount + other.amount)
}

val total = Money(100) + Money(50)
~~~

The `+` expression has the meaning of adding two monetary values. When using operator overloading, ensure the meaning stays close to the operator's intuition and does not create surprising behavior. Familiar operators should not be used for operations with side effects or unpredictable business meanings.

Languages like Scala also offer rich abstraction capabilities for building concise DSLs. However, the more syntax relies on advanced features of the host language, the more newcomers need to understand the host language to read and edit the DSL.

## 4. Example of Building an Embedded DSL in Java

Suppose we need to describe order confirmation rules. Users want to declare conditions and actions using domain terminology while leveraging Java's type system.

### Target API

A desired usage style:

~~~java
Policy policy = policy("standard-order")
    .rule("confirm paid orders", Order::isPaid, Order::confirm)
    .rule("reserve confirmed orders", Order::isConfirmed, Order::reserveItems)
    .build();
~~~

The API needs to provide:

- `policy(name)` to start declaring a policy.
- `rule(name, condition, action)` to add a rule.
- `condition` as a condition taking an `Order` and returning `boolean`.
- `action` as an action taking an `Order` and returning no value.
- `build()` to validate and produce an immutable or finalized policy object.

### Minimal Domain Types

~~~java
public final class Order {
    private boolean paid;
    private boolean confirmed;
    private boolean itemsReserved;

    public boolean isPaid() {
        return paid;
    }

    public boolean isConfirmed() {
        return confirmed;
    }

    public void confirm() {
        confirmed = true;
    }

    public void reserveItems() {
        itemsReserved = true;
    }
}
~~~

This is a minimal model to illustrate the DSL. In a real application, domain methods must protect invariants, check current state, and handle errors properly.

### Implementing the Builder and Rules

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Predicate;

public final class Policy {
    private final String name;
    private final List<Rule> rules;

    private Policy(String name, List<Rule> rules) {
        this.name = name;
        this.rules = List.copyOf(rules);
    }

    public String name() {
        return name;
    }

    public void apply(Order order) {
        for (Rule rule : rules) {
            if (rule.condition().test(order)) {
                rule.action().accept(order);
            }
        }
    }

    private record Rule(
        String description,
        Predicate<Order> condition,
        Consumer<Order> action
    ) {}

    public static PolicyBuilder policy(String name) {
        return new PolicyBuilder(name);
    }

    public static final class PolicyBuilder {
        private final String name;
        private final List<Rule> rules = new ArrayList<>();

        private PolicyBuilder(String name) {
            this.name = Objects.requireNonNull(name);
            if (name.isBlank()) {
                throw new IllegalArgumentException("Policy name is required");
            }
        }

        public PolicyBuilder rule(
                String description,
                Predicate<Order> condition,
                Consumer<Order> action) {
            rules.add(new Rule(
                Objects.requireNonNull(description),
                Objects.requireNonNull(condition),
                Objects.requireNonNull(action)
            ));
            return this;
        }

        public Policy build() {
            return new Policy(name, rules);
        }
    }
}
~~~

The snippet illustrates a small implementation where the builder collects rules and `Policy.apply` executes them in declaration order. Rules are represented using `Predicate<Order>` and `Consumer<Order>`, so the compiler checks the types of passed arguments.

### Using the DSL

~~~java
import static com.example.Policy.policy;

Policy standardPolicy = policy("standard-order")
    .rule("confirm paid orders", Order::isPaid, Order::confirm)
    .rule("reserve confirmed orders", Order::isConfirmed, Order::reserveItems)
    .build();

Order order = new Order();
standardPolicy.apply(order);
~~~

Readers can understand the overall intent without looking at the builder implementation. However, for a DSL to be reliable in production, decisions not handled by the minimal example must be addressed:

- If an action changes the condition of a subsequent rule, is the policy intended to re-evaluate that condition?
- If an action throws an error, do remaining rules continue running?
- If two rules conflict, does declaration order determine the outcome?
- Should execution stop after the first matching rule?
- Do duplicate names, unreachable rules, or conflicting conditions need to be checked?
- Do actions need to run inside a transaction to ensure consistency?

These questions belong to the DSL's semantics and must be explicitly defined. Readable fluent syntax does not automatically guarantee correct behavior.

## 5. Some Common Forms of Embedded DSLs

### Data Query and Transformation DSLs

The Java Stream API is a prominent example. Users describe a pipeline consisting of a data source, intermediate operations, and a terminal operation:

~~~java
Map<Department, Long> counts = employees.stream()
    .filter(Employee::isActive)
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.counting()
    ));
~~~

Operations such as `filter`, `map`, `flatMap`, `sorted`, `groupingBy`, and `counting` form the vocabulary of the data processing domain. Users compose operations using Java syntax and gain benefits from generic types, lambdas, and type checking.

### Testing DSLs

Testing frameworks often provide APIs readable like a scenario:

~~~java
assertThat(order.status())
    .isEqualTo(OrderStatus.CONFIRMED);

verify(paymentGateway).capture(order.total());
~~~

Behavior-testing libraries also allow expressing conditions, actions, and outcomes through consecutive calls. Testing DSLs make the intent of a test case clearer while still running within the host language ecosystem.

### Build Configuration DSLs

Gradle supports DSLs in Groovy or Kotlin. Kotlin DSL example:

~~~kotlin
plugins {
    java
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.0")
}

tasks.test {
    useJUnitPlatform()
}
~~~

The `plugins`, `dependencies`, and `tasks.test` blocks are configuration APIs expressed in Kotlin syntax. Users declare desired configuration; Gradle reads that structure to build and execute the task graph.

### Routing or Application Configuration DSLs

Web frameworks can provide APIs for declaring routes:

~~~java
router.get("/orders/{id}", request -> {
    String id = request.pathParam("id");
    return orderService.findById(id);
});
~~~

Calls like `get`, `pathParam`, and handler lambdas create a specialized style of expression for the HTTP routing domain. Data types and function signatures help users know what data is accessible at each step.

### Transaction or Query Description DSLs via APIs

An API can describe query conditions using objects and method calls:

~~~java
Predicate<Order> condition = order ->
    order.status() == OrderStatus.PENDING
        && order.total().compareTo(minimumTotal) >= 0;
~~~

At a more advanced level, a library can build an expression tree to analyze, optimize, or generate query statements. When an API only creates and holds an expression structure, it can defer execution to another time.

## 6. Leveraging the Host Language's Type System

An important advantage of embedded DSLs is the ability to use the host language's type system. Instead of parsing arbitrary text and manually checking every kind of value, the DSL can encode many constraints directly in API signatures.

### Compile-Time Type Checking

Suppose the API requires a `Predicate<Order>`:

~~~java
rule("paid", Order::isPaid, Order::confirm);
~~~

If a user passes a method incompatible with `Order`, the compiler can report an error. This helps catch some mistakes before the program runs.

However, type checking does not replace business validation. The compiler can confirm that a function takes an `Order` and returns `boolean`, but it does not know whether that condition aligns with the organization's payment policy. Rules such as “payment has been accepted” still must be verified through domain modeling and testing.

### Domain Types Instead of Primitives

Instead of using `String` for every identifier, you can define:

~~~java
public record OrderId(String value) {}
public record CustomerId(String value) {}
~~~

An API accepting `OrderId` will not accidentally accept `CustomerId` if the two types have no conversion relationship. Types such as `Money`, `Quantity`, `EmailAddress`, and `TimeRange` can also encapsulate their own validation rules.

### State Types and Staged APIs

A DSL can use distinct types for each builder stage to prevent out-of-order calls. For example, a reservation request builder might only allow `confirm()` after selecting a room and time.

~~~java
interface NeedRoom {
    NeedTime room(RoomId roomId);
}

interface NeedTime {
    Ready at(TimeRange timeRange);
}

interface Ready {
    Booking build();
}
~~~

Staged APIs make certain invalid states hard to even express at compile time. In return, the number of types and API complexity increase. They should only be used when the benefit of error prevention is large enough.

### Limits of Static Checking

Not all conditions are known at compile time. A rule may depend on database records, the user's current permissions, or the status of external services. The DSL must distinguish between:

- **Syntax or type errors:** malformed call structure, incompatible parameter types.
- **Static configuration errors:** missing required fields, duplicate declarations, or invalid references detectable before running.
- **Runtime rule violations:** actual data failing business conditions at execution time.
- **Environment errors:** external service unavailable, timeouts, or access failures.

Error messages should clearly indicate the error type, relevant location or rule, and how to resolve it if possible.

## 7. Designing the Syntax of an Embedded DSL

An embedded DSL does not have the freedom to invent an entirely new grammar, so design is mainly about designing APIs and combining valid constructs of the host language.

### Start from Domain Vocabulary

Gather verbs, nouns, and conditions that domain experts commonly use. For example, in the delivery domain:

- Nouns: `Shipment`, `Address`, `DeliveryWindow`, `Carrier`.
- Verbs: `dispatch`, `assign`, `track`, `cancel`, `confirm`.
- Conditions: `withinDistance`, `available`, `requiresSignature`.
- Outcomes: `scheduled`, `inTransit`, `delivered`, `failed`.

Choose API names that make sense in context. Avoid creating a vocabulary completely divorced from business terminology.

### Design for Outside-In Reading

A DSL call should help readers quickly answer:

1. What object is being declared or acted upon?
2. What condition or action is being described?
3. What data is being used?
4. What result or side effects may occur?

Example:

~~~java
deliveryPolicy("regional")
    .allowWhen(address -> address.region().equals("NORTH"))
    .requireSignature()
    .maxDistance(Duration.ofKilometers(30))
    .build();
~~~

Readers recognize this as a regional delivery policy configuration. However, it must be made clear what unit `maxDistance` uses, whether distance is measured straight-line or by route, and what happens when the limit is exceeded.

### Consider Nested Syntax

Nested lambdas or builders work well when configuration has a parent-child structure:

~~~java
workflow("refund")
    .step("validate", step -> step
        .requires("payment exists")
        .action(context -> validatePayment(context)))
    .step("refund", step -> step
        .requires("refund is allowed")
        .action(context -> issueRefund(context)))
    .build();
~~~

Nesting groups settings belonging to the same step. Avoid nesting too many levels deep, which makes it hard for users to identify lambda scope or which variable is being referenced.

### Avoid APIs with Ambiguous Semantics

Some methods such as `apply`, `execute`, `process`, and `use` can be too generic without context. Use specific domain names or provide clear parameter and return types.

For example, `cancelOrder(order)` is easier to understand than `process(order)` if the actual action is cancelling an order. Similarly, distinguish `validate`, `authorize`, `reserve`, and `confirm` because they can be distinct business steps.

## 8. Semantics and Execution Model

Designing an embedded DSL does not stop at making a pleasant API. You must precisely define what each call means and when behavior occurs.

### Eager Execution

A call can perform its action immediately when invoked. For example, `repository.save(order)` usually writes data during the call itself, depending on the API contract.

The advantage is straightforward control flow. The disadvantage is that when the DSL is used to describe a plan or workflow, immediate execution can make it harder to analyze, optimize, preview, or validate the entire configuration before running.

### Building Structure Then Executing (Deferred Execution)

A DSL can build a representation object or expression tree first, and execute it later:

~~~java
Query<Order> query = query(Order.class)
    .where(order -> order.status().eq(OrderStatus.PENDING))
    .orderBy(Order::createdAt);

List<Order> result = query.execute();
~~~

Here, the initial calls describe the query. `execute()` is what asks the system to run the query. The library can validate, optimize, or translate that structure into SQL.

Both execution styles can coexist in one DSL. Name things clearly so users know which calls only build configuration and which cause side effects.

### Imperative Model and Declarative Model

An **imperative** DSL describes the steps to perform:

~~~java
order.validate();
inventory.reserve(order);
payment.capture(order);
shipment.create(order);
~~~

A **declarative** DSL describes desired conditions or outcomes:

~~~java
orderPolicy("standard")
    .requirePaidBeforeConfirmation()
    .reserveAvailableInventory()
    .shipAfterConfirmation();
~~~

A declarative style helps users focus on policy and lets the library decide how to execute. However, the DSL must clearly define ordering, priorities, conflict resolution, and failure behavior.

## 9. Benefits of Embedded DSLs

### Leveraging the Compiler and Type System

Syntax errors, misspelled method names, wrong argument counts, and many type errors can be detected by the host language's compiler. The team does not need to build a full lexer, parser, and type checker for a new syntax.

### Direct Integration with Application Code

The DSL can directly invoke domain objects, services, libraries, and existing components. There is no need for a translation layer from DSL text to application models if the API already represents the required structure.

### Leveraging IDEs and Development Tools

Users can get code completion, go-to-definition, renaming, find references, code formatting, and test execution using the host language's tools. The actual experience depends on how the API is designed and IDE support levels.

### Familiar Distribution and Dependency Management

DSLs are typically packaged alongside libraries or modules of the host language. Teams can use existing dependency, build, test, and release systems.

### Easy Reuse of Host Language Mechanisms

Functions, generics, modules, interfaces, annotations, exceptions, and standard libraries can all be leveraged. These capabilities reduce the amount of custom infrastructure needed.

### Well Suited for Programmers

When users are already proficient in the host language, they can learn the DSL by understanding the domain's vocabulary and APIs. They do not have to learn a brand-new editor or toolchain.

## 10. Limitations and Costs to Consider

### Constrained by Host Language Syntax

The host language dictates which expressions are valid. If its syntax does not support natural expressions for the domain, the API can become verbose, filled with parentheses, or hard to read.

For example, Java does not allow defining new operators or extension functions like Kotlin. An expression may require static method calls or multi-step builders instead of notation close to business language.

### Users Must Understand the Host Language

An embedded DSL is often hard to approach for non-programmers. Business specialists may have to understand data types, lambdas, generics, imports, or program structure to modify configurations.

### APIs Can Leak Technical Details

If users must know too much about implementation classes, repositories, transactions, or frameworks, the DSL no longer expresses the domain language well. An abstraction layer must be clear enough to hide unnecessary details.

### Business Validation Still Needs to Be Built

The host language's compiler only understands host language rules and API signatures. It does not automatically know business policies. The team still needs semantic checks, data validation, error messages, and domain tests.

### Host Language Changes Can Affect the DSL

Upgrading the language version, standard library, or framework can alter the DSL's behavior, APIs, or compatibility. Maintainers must manage versioning and regression testing.

### Can Produce Hard-to-Maintain APIs

A fluent API with excessive overloads, complex generics, deeply nested lambdas, or confusing builder states increases learning and maintenance costs. Short syntax is not necessarily understandable syntax.

## 11. When Should You Choose an Embedded DSL?

An embedded DSL is usually appropriate when:

- Users are primarily programmers familiar with the host language.
- The domain can be expressed using API calls, expressions, data types, and function constructs.
- Tight integration with the application's object model, libraries, and services is needed.
- Leveraging the existing type system, IDE, compiler, and build tools is desired.
- Custom syntax is not a strict requirement.
- The language scale and number of rules can be managed with a well-structured library.

An embedded DSL may not be suitable when:

- Primary users are business specialists unfamiliar with programming.
- The domain requires syntax very different from the host language for readability and control.
- Users need to edit configurations independently of the application's compilation process.
- A DSL program must be analyzed, validated, transformed, or optimized as an independent document.
- Multiple host languages or different execution environments must be supported.
- Strict execution permissions, resource limits, or sandboxing are required for user-supplied code.

These are considerations to weigh, not absolute rules. An embedded DSL can still serve business configuration if the API is simple enough and users have suitable skills; an external DSL can also require users to understand many technical concepts.

## 12. Comparing Java, Kotlin, Groovy, and Scala for Building Embedded DSLs

Each host language provides a different level of expressiveness. The choice should consider team skills, runtime environment, and existing ecosystem.

| Host Language | Features Commonly Used to Build DSLs | Points to Consider |
|---|---|---|
| Java | Fluent APIs, builders, lambdas, method references, generics, static imports, annotations. | Relatively explicit syntax; no user-defined operator overloading or extension functions. |
| Kotlin | Lambdas with receivers, extension functions, infix functions, operator overloading, type-safe builders. | Requires understanding additional Kotlin syntax and DSL conventions; JVM-compatible, but API ergonomics from Java must be considered. |
| Groovy | Closures, dynamic dispatch, builders, methodMissing, and flexible syntax. | Dynamic features keep DSLs concise, but some errors only appear at runtime; API contracts must be carefully managed. |
| Scala | Higher-order functions, implicit/given, extension methods, operator notation, rich type system. | High expressive power, but an overly abstract DSL can be hard to learn and debug for those unfamiliar with Scala. |

### Java

Java is suitable when a project already uses the JVM and needs explicit, statically typed APIs. Builders, generics, lambdas, and static imports can produce an internal DSL readable enough for many domains. Syntactic limitations are offset by explicitness and strong tooling support.

### Kotlin

Kotlin has features favorable to embedded DSLs such as extension functions and lambdas with receivers. This enables nested structures resembling configuration languages while preserving type checking. Kotlin is often chosen when a concise DSL syntax is desired while remaining in the JVM ecosystem.

### Groovy

Groovy has flexible syntax and closures, often used for writing build configurations or automation scripts. Its dynamic capabilities can make a DSL easy to read, but error messages and configuration validation must be carefully designed to reduce errors caught only at execution time.

### Scala

Scala provides powerful abstractions for creating highly expressive DSLs. Higher-order functions, data types, and operator notation can help express complex computations. Teams must keep abstraction levels in check so the DSL does not become confusing for ordinary readers.

## 13. Organizing Source Code of an Embedded DSL

As a DSL grows, source code should be organized by responsibility rather than lumping the entire API into a single utility class.

An illustrative structure:

~~~text
order-policy-dsl/
  domain/
    Order.java
    Payment.java
    OrderStatus.java
    Quantity.java
  api/
    Policies.java
    PolicyBuilder.java
    RuleBuilder.java
    Policy.java
  validation/
    PolicyValidator.java
    ValidationIssue.java
  execution/
    PolicyExecutor.java
    ExecutionContext.java
  integration/
    InventoryGateway.java
    PaymentGateway.java
  examples/
    StandardOrderPolicy.java
  tests/
    PolicyBuilderTest.java
    PolicyValidationTest.java
    PolicyExecutionTest.java
~~~

Meaning of each part:

- `domain` contains domain concepts and rules independent of how the DSL is written.
- `api` provides vocabulary and constructs for users to declare the DSL.
- `validation` checks configuration and catches errors before execution when possible.
- `execution` interprets or executes the policy model.
- `integration` defines boundaries with external systems.
- `examples` provides sample programs.
- `tests` tests API syntax, semantics, validation, and behavior.

Separating the domain model from the DSL API allows changing the expression style without rewriting all business rules. It also lets the team test the model independently of how users declare it.

## 14. Testing Embedded DSLs

An embedded DSL is host-language code, yet it still has its own semantics that need testing. One should not just test that the program compiles successfully.

### Testing APIs and Builders

Check that the builder produces the right structure, rejects missing or invalid values, and preserves invariants. For example, an empty policy name or a rule without a condition must be handled according to the API contract.

### Testing Semantics

Test the meaning of each DSL construct. If `rule` is declared before `build`, verify that rules are kept in the right order and applied according to the defined policy.

### End-to-End Behavior Testing

Create sample DSL programs, apply them to representative data, and verify the outcomes. For example, an order confirmation policy must not confirm unpaid orders.

### Testing Errors and Diagnostics

Check messages when configuration is invalid, actions throw exceptions, external data is missing, or integration services fail. Messages should help users know which declaration caused the error and how to fix it.

### Compatibility Testing

When upgrading the host language or library, run tests against previously released sample DSL programs. This helps detect behavioral changes or source-compatibility regressions.

JUnit test example:

~~~java
@Test
void confirmsOnlyPaidOrders() {
    Policy policy = policy("standard")
        .rule("confirm paid", Order::isPaid, Order::confirm)
        .build();

    Order order = new Order();
    policy.apply(order);

    assertFalse(order.isConfirmed());
}
~~~

This example assumes a newly created `Order` is unpaid. In a real test suite, there should be cases for successful payment, unpaid orders, and invalid states.

## 15. Documentation and User Experience

A good embedded DSL needs guide documentation written from the user's perspective, not just Javadoc for individual methods.

It should provide:

- **Domain vocabulary:** explaining the meanings of concepts, states, and rules.
- **Complete examples:** compilable or runnable DSL programs with inputs and expected results.
- **Task-oriented guides:** how to create a common policy, query, workflow, or configuration.
- **API documentation:** parameter types, return values, exceptions, side effects, and call ordering.
- **Error guides:** explaining common errors and how to fix them.
- **Compatibility rules:** API changes, library versions, and how to migrate old code.

Examples should demonstrate both successful and rejected cases. If the API has multiple builder types, documentation should indicate valid next steps and when configuration is executed.

## 16. Security and Execution Boundaries

An embedded DSL can run with the full privileges of the host program. If users are allowed to supply lambdas or arbitrary code snippets, they can call any API permitted by the execution context. Therefore, an embedded DSL should not be treated as an automatic sandbox.

For code written solely by trusted developers and compiled as part of the application, execution privileges are normally managed through the software development process. For configurations or code supplied by external users, closer evaluation is required:

- Who is allowed to create and edit DSL programs?
- Does the DSL allow executing arbitrary lambdas, or only declaring data and restricted expressions?
- Can the program access files, networks, environment variables, or sensitive services?
- Are there limits on execution time, memory, and number of service calls?
- Are creators, approvers, and execution history recorded?
- Can configurations be validated before entering the production environment?

If untrusted users need to declare rules, an external DSL with a restricted grammar and expression set may be easier to control. Whichever direction is chosen, permission and data boundaries must be clearly defined.

## 17. Versioning and Compatibility Management

Because an embedded DSL depends on host language APIs, changing method signatures can cause existing DSL code to fail to compile or behave differently.

Some principles:

1. Treat public DSL methods and types as a contract used by external code.
2. Prefer adding new APIs while keeping old call styles during a transition period.
3. When a method must be removed, mark it deprecated and provide a replacement path.
4. Write compatibility tests for representative DSL programs.
5. Clearly state supported Java/Kotlin/Groovy/Scala versions and library versions.
6. Distinguish API syntax changes from business semantic changes.
7. If behavior changes, clearly describe the impact on data, results, and existing DSL programs.

For example, renaming `requirePaid()` to `requirePaymentAccepted()` may be a clearer API change but breaks compilation of old source code. Conversely, keeping the old name while changing its meaning can cause harder-to-detect business bugs. Both source compatibility and behavioral compatibility must be managed.

## 18. Common Design Mistakes

**Trying to mimic the syntax of another language.** A host language has its own rules. Trying to force syntax that looks like an external DSL can lead to excessive parentheses, confusing overloads, and poor error messages.

**Naming after implementation details.** APIs like `invokeProcessor`, `setFlag`, or `executeInternalStep` expose technical details. Look for domain vocabulary if users need to understand business behavior.

**Using lambdas for everything.** Short lambdas are concise, but many nested blocks can become hard to read and debug. Consider named methods, data types, or builders when structures grow complex.

**Overusing generics and overloads.** The API can become hard for type inference, producing long or ambiguous error messages. Prefer explicit types and a moderate number of overloads.

**Not distinguishing configuration from execution.** Users cannot tell whether a call already caused a side effect or merely recorded a declaration. Method names and documentation must clarify execution timing.

**Letting call order produce surprising behavior.** If swapping two calls changes the outcome, ensure that is intentional semantics and document it clearly.

**Lacking domain-specific error messages.** A generic exception such as `IllegalStateException` is insufficient if users need to know which business rule was violated. Define domain errors and attach appropriate context.

**Mixing the DSL API with the business model.** If domain classes contain many methods solely serving builder syntax, changing how the DSL is written impacts the model. Separate the API layer from the semantic layer when needed.

**Not treating DSL programs as a product.** Provide examples, semantic tests, compatibility tests, and documentation for DSL users.

## 19. Process for Designing an Embedded DSL

A practical process can follow these steps:

1. **Identify users and goals:** who will write the DSL, what work do they want to describe, and what is their familiarity with the host language?
2. **Discover domain vocabulary:** gather concepts, actions, conditions, states, and rules from business examples.
3. **Build the domain model:** define data types, relationships, invariants, and required behaviors.
4. **Choose the host language:** consider the existing ecosystem, expressiveness, data types, tooling, and team skills.
5. **Sketch usage examples:** write a few sample DSL snippets before implementing the API to check readability.
6. **Choose API techniques:** fluent interface, builder, lambda, generics, extension functions, or other suitable constructs.
7. **Define semantics:** clarify ordering, execution timing, side effects, errors, state, and conflict handling.
8. **Implement and test:** build the API, validate configurations, and test types, semantics, and end-to-end behavior.
9. **Document:** provide examples, guides, API reference, and meaningful error messages.
10. **Release and maintain:** manage versions, compatibility, user feedback, and domain model changes.

### Sketching the API Before Writing Implementation

Before creating many classes, write several example programs illustrating the desired experience. For example:

~~~java
orderPolicy("standard")
    .requirePaymentAccepted()
    .reserveAvailableItems()
    .allowCancellationBeforeShipment()
    .build();
~~~

Then check with users:

- Do they understand the meaning of each line?
- Are any terms inconsistent with business terminology?
- Are any important rules still unexpressible?
- Do any cases need clearer parameters or conditions?
- Can the configuration be read without inspecting implementation code?

If the initial examples are already hard to read, implementing more classes usually will not solve the core problem. Adjust the style of expression and model before expanding the API.

## 20. How to Evaluate the Quality of an Embedded DSL

An embedded DSL can be evaluated from multiple angles:

| Criterion | Evaluation Question |
|---|---|
| Expressiveness | Does the API express the important concepts and rules of the domain? |
| Readability | Can someone with domain knowledge understand the configuration without tracing the entire library source code? |
| Type safety | Does the compiler catch misuse that can be detected statically? |
| Clear semantics | Are call ordering, execution timing, side effects, and errors defined? |
| Integrability | Does the DSL work naturally with application objects, services, and libraries? |
| Testability | Can configuration, semantics, and execution outcomes be tested separately? |
| Tooling experience | Does the IDE support suggestions, navigation, refactoring, and helpful error messages? |
| Maintainability | Can the API evolve and change without breaking too many DSL programs? |
| Security | Are execution permissions and resource access appropriately restricted? |
| Learning cost | How much of the host language must target users know to use the DSL effectively? |

A DSL with short syntax where users must know many internal details can carry a high learning cost. A more explicit DSL is sometimes easier to maintain and debug. Evaluate on real tasks, not solely on line count.

## 21. Illustrative Exercises

### Exercise 1: Identifying Embedded DSLs

Look at the following code snippets and identify which part is an embedded DSL and which is an external language stored in a string.

~~~java
// A
orders.stream()
    .filter(Order::isPaid)
    .toList();

// B
String query = "select * from orders where status = 'PAID'";
connection.prepareStatement(query);

// C
assertThat(order.status()).isEqualTo(OrderStatus.PAID);
~~~

Hint: A and C use Java APIs to express specialized operations; B stores a SQL statement with its own syntax and processor inside a Java string.

### Exercise 2: API Design

Design an embedded DSL to describe a discount policy. The DSL needs to support:

- Naming the policy.
- Specifying applicability conditions by customer tier.
- Specifying the percentage discount.
- Capping the maximum discount amount.
- Specifying the validity period.
- Building the policy object after validating the configuration.

A desired usage style could be:

~~~java
discountPolicy("member-sale")
    .forCustomerTier(CustomerTier.GOLD)
    .percent(10)
    .maximumDiscount(Money.of(500_000))
    .validDuring(period)
    .build();
~~~

Identify the data types, method signatures, invariants, and error messages needed. For example, the percentage must be within a valid range, the maximum discount must be non-negative, and the end time must be after the start time.

### Exercise 3: Defining Semantics

Suppose the DSL allows declaring multiple discount rules. Answer the following:

- If a customer satisfies two rules, are both applied or only the highest-priority rule?
- Does declaration order affect the result?
- Are conditions evaluated when building the policy or when calculating the price?
- If customer tier data changes during execution, which value is used?
- Should it record which rule produced the final discount?

These questions show that a DSL requires semantics to be defined before implementing the API.

## 22. Conclusion on Using Embedded DSLs

Embedded DSLs enable building specialized languages directly inside a general-purpose programming language. By combining fluent interfaces, builders, lambdas, generics, domain data types, and host-language-specific features, teams can create APIs that express business concepts while still leveraging the compiler, IDE, libraries, and existing development workflows.

In return, the DSL's syntax is constrained by the host language and users usually need to understand that language. Designers must clearly define semantics, execution timing, side effects, error handling, and compatibility policies. An effective embedded DSL helps users express their work accurately in domain terminology while keeping the API typed, readable, testable, and sustainable long-term.
