# The Builder Pattern

In **Internal Domain-Specific Language (Internal DSL)** design, the **Builder** pattern is a way to organize an API so users can describe a domain object or rule through an ordered, readable chain of calls. Instead of passing many arguments to a constructor or creating an object and calling a series of setters, users call methods with names close to business language, then end with `build()` to obtain the finished result.

Builder is commonly known as a creational design pattern. When designed with fluent methods, it can also form the syntax of an Internal DSL. For example, calling `Order.builder().customer(...).item(...).shippingTo(...).build()` both creates an `Order` object and expresses the steps of constructing an order in a business-friendly manner.

## 1. What Problem Does Builder Solve?

A domain object can have many attributes—some required, some optional, and some interdependent. Using a constructor with too many parameters makes calls hard to read, and callers can accidentally swap values of the same data type.

```java
Order order = new Order(
    "C-1024",
    "12 Nguyen Hue, Ho Chi Minh City",
    true,
    "BOOK-01",
    2,
    new BigDecimal("120000")
);
```

Looking at this call, the reader must remember the position and meaning of each argument. As more attributes are added, the constructor grows longer or requires multiple overloads.

Another option is creating an empty object and calling setters:

```java
Order order = new Order();
order.setCustomerId("C-1024");
order.setShippingAddress("12 Nguyen Hue, Ho Chi Minh City");
order.setPriority(true);
order.setItem("BOOK-01", 2, new BigDecimal("120000"));
```

This approach is easier to read with respect to attribute names, but the object can exist in an invalid state between calls. If a required setter is forgotten, the error may only surface later when the object is used.

Builder solves these problems by:

- Naming each value or operation that constructs the object.
- Allowing optional attributes to be specified without numerous constructor overloads.
- Consolidating validation at a completion point, typically `build()`.
- Producing an immutable result object or restricting changes after creation.
- Allowing the API to read like a descriptive sequence in the domain language.

## 2. Basic Structure of the Builder Pattern

The Builder pattern typically has the following components:

1. **Product**: the final object to be created, such as `Order`, `Query`, `DeploymentPlan`, or `Report`.
2. **Builder**: the intermediate object that stores values and provides methods to configure the Product.
3. **Fluent methods**: methods that return the current builder so calls can be chained.
4. **Build operation**: the method that finalizes validation and creates the Product.

General creation flow:

```mermaid
flowchart LR
    A[Product.builder] --> B[Builder created]
    B --> C[Set required attributes]
    C --> D[Add optional attributes or components]
    D --> E[build]
    E --> F{Data valid?}
    F -->|Yes| G[Completed Product]
    F -->|No| H[Report error]
```

A simple Builder can take this form:

```java
Report report = Report.builder()
    .title("Monthly sales")
    .period(startDate, endDate)
    .includeDetails(true)
    .build();
```

Each call describes part of the configuration. `build()` is the boundary between the declaration phase and the created object. An API can choose to disallow using the builder after building, or allow calling `build()` multiple times to create multiple Products from the same configuration; this behavior must be clearly defined.

## 3. Fluent APIs Turn a Builder into an Internal DSL

An API is called *fluent* when its methods are named and organized so consecutive calls read like a descriptive sentence. Builders commonly support this style by returning `this` after updating builder state.

```java
Order order = Order.builder()
    .customer("C-1024")
    .item("BOOK-01", 2, new BigDecimal("120000"))
    .shippingTo("12 Nguyen Hue, Ho Chi Minh City")
    .priority()
    .build();
```

The snippet above can be read like a business declaration: create an order for a customer, add an item, choose a shipping address, and mark it as priority. The reader does not need to care whether the builder stores data in internal lists or fields.

For a fluent API to become a good Internal DSL, method names must reflect domain vocabulary. For example, `.shippingTo(...)` is often clearer than `.setAddress(...)` in an ordering DSL; `.after("build")` may be more natural than `.addDependency("build")` in a workflow DSL. Choosing names depends on users and domain concepts, not just the API author's preference.

A fluent API also needs consistent call-chaining rules. If methods sometimes return the builder and sometimes return the Product without a clear reason, users will struggle to know what can be called next. Terminal methods such as `build()`, `execute()`, or `compile()` should clearly indicate when execution moves to the next phase.

## 4. Java Example: Building an Order

The following example uses Java 17 to describe an immutable `Order`. An order has a customer, a list of items, a shipping address, and a priority flag. The builder collects data, checks necessary conditions, and then creates the finished object.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public record Order(
        String customerId,
        List<OrderLine> lines,
        String shippingAddress,
        boolean priority) {

    public Order {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("An order needs at least one item");
        }
        if (shippingAddress == null || shippingAddress.isBlank()) {
            throw new IllegalArgumentException("shippingAddress is required");
        }

        // Prevent callers from mutating the list after the Order is created.
        lines = List.copyOf(lines);
    }

    public static Builder builder() {
        return new Builder();
    }

    public record OrderLine(
            String sku,
            int quantity,
            BigDecimal unitPrice) {

        public OrderLine {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("sku is required");
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
            Objects.requireNonNull(unitPrice, "unitPrice is required");
            if (unitPrice.signum() < 0) {
                throw new IllegalArgumentException("unitPrice cannot be negative");
            }
        }
    }

    public static final class Builder {
        private String customerId;
        private final List<OrderLine> lines = new ArrayList<>();
        private String shippingAddress;
        private boolean priority;

        private Builder() {
        }

        public Builder customer(String customerId) {
            this.customerId = customerId;
            return this;
        }

        public Builder item(String sku, int quantity, BigDecimal unitPrice) {
            lines.add(new OrderLine(sku, quantity, unitPrice));
            return this;
        }

        public Builder shippingTo(String address) {
            this.shippingAddress = address;
            return this;
        }

        public Builder priority() {
            this.priority = true;
            return this;
        }

        public Builder standardDelivery() {
            this.priority = false;
            return this;
        }

        public Order build() {
            return new Order(
                    customerId,
                    lines,
                    shippingAddress,
                    priority
            );
        }
    }
}
```

Using the Builder:

```java
Order order = Order.builder()
    .customer("C-1024")
    .item("BOOK-01", 2, new BigDecimal("120000"))
    .item("PEN-02", 5, new BigDecimal("8000"))
    .shippingTo("12 Nguyen Hue, Ho Chi Minh City")
    .priority()
    .build();
```

Here, `Order` is the Product; `Order.Builder` is the Builder. The methods `customer`, `item`, `shippingTo`, and `priority` form the Internal DSL vocabulary. `build()` checks invariants through the record constructor and creates a new `Order`. `List.copyOf` protects the internal list from being mutated via external references.

The example also demonstrates an important principle: the builder can be mutable during configuration, but the Product once created should have stable state. If the domain object must be immutable, do not expose a directly mutable list or allow the builder to continue mutating an already-created Product.

## 5. Designing Steps and Validation Conditions

A builder may allow calling methods in many orders. While flexible, this can lead to invalid or confusing calls. For instance, `build()` might be called before a customer or shipping address is provided. There are two common ways to handle this.

### 5.1. Validating When Calling `build`

The simple approach allows configuration in any order, then validates all conditions inside `build()` or the Product constructor.

```java
Order order = Order.builder()
    .item("BOOK-01", 1, new BigDecimal("120000"))
    .customer("C-1024")
    .shippingTo("12 Nguyen Hue")
    .build();
```

The advantage is that the API is easy to implement and users can arrange calls in whatever order feels natural. The drawback is that certain errors are only detected when `build()` is called—at the very end of the configuration chain.

### 5.2. Step Builder

A **Step Builder** splits construction into distinct interfaces or types, each exposing only the methods valid at the current step. This approach can enforce at compile time that required attributes are supplied in a defined order.

Abbreviated example:

```java
interface CustomerStep {
    ItemStep customer(String customerId);
}

interface ItemStep {
    ItemStep item(String sku, int quantity);
    ShippingStep finishItems();
}

interface ShippingStep {
    BuildStep shippingTo(String address);
}

interface BuildStep {
    BuildStep priority();
    Order build();
}
```

An entry API can return `CustomerStep`; after supplying the customer, the user receives `ItemStep`, and then must finish the item list and supply an address before `build()` can be called.

A Step Builder guides users through the type system, though the number of interfaces and implementation types grows. It fits well when ordering or required fields are a crucial part of the API contract. For small DSLs or configurations with multiple valid orders, a regular Builder paired with validation is often easier to maintain.

## 6. Nested Builders for Complex Structures

Some DSLs construct structures composed of multiple child objects. For example, a `DeploymentPlan` has multiple `Service` entries, each with an image, port, and environment variables. Nested builders can represent this hierarchy.

```java
DeploymentPlan plan = DeploymentPlan.builder()
    .environment("staging")
    .service("api", service -> service
        .image("example/api:2.1")
        .port(8080)
        .environment("LOG_LEVEL", "INFO"))
    .service("worker", service -> service
        .image("example/worker:2.1")
        .environment("QUEUE", "orders"))
    .build();
```

In this style, a lambda receives the child object's builder. Users can describe nested structures without creating intermediate variables for each builder. This API style is commonly called a nested builder or lambda-based builder.

Another variant returns the child builder and requires calling `end()` to return to the parent builder:

```java
planBuilder.service("api")
    .image("example/api:2.1")
    .port(8080)
    .end()
    .service("worker")
    .image("example/worker:2.1")
    .end()
    .build();
```

The `end()` method must have clear semantics: it finalizes the child object and returns the parent builder. Avoid holding onto a reference to the child builder after `end()` if further modifications could mutate the object already added to the parent builder.

Nested builders are especially useful when the DSL structure has clear parent-child relationships, such as queries with conditions, pipelines with steps, forms with fields, or service configurations with resources.

## 7. Builders Can Create an AST or Domain Model

A builder does not necessarily have to construct the final business object immediately. In DSL architecture, it can also build an **Abstract Syntax Tree (AST)** or a declarative model for later processing.

Example of an Internal DSL describing a rule:

```java
Rule rule = rule("eligible-customer")
    .when(customer -> customer.age() >= 18)
    .and(customer -> customer.isActive())
    .then(customer -> customer.markEligible())
    .build();
```

These calls can construct a representation comprising:

- The rule name `eligible-customer`.
- The conditions `age >= 18` and `isActive`.
- The action `markEligible` when conditions are satisfied.

Once the model is constructed, an engine can validate, optimize, store, interpret, or transform the rule. This separates **rule declaration** from **rule execution**. Users describe what should happen, while the engine decides when and how to perform it.

This is a key insight when using Builder as the foundation for an Internal DSL: the fluent API is the surface syntax, the builder produces a structured model, and a runtime or compiler processes that model.

```mermaid
flowchart LR
    A[Fluent Builder API] --> B[AST or Domain Model]
    B --> C[Validation]
    C --> D[Interpreter or Compiler]
    D --> E[Behavior or Target Code]
```

If a builder directly invokes services and produces side effects inside each method, the call chain becomes hard to inspect before execution. For DSLs that require previewing, validating, saving configurations, or re-running multiple times, building a model first and processing it later is usually more flexible.

## 8. Builder and Other Creational Patterns

Builder is often compared with constructors, static factories, and setters. Each fits different levels of complexity.

| Creation Style | Strengths | Limitations | Best Suited When |
|---|---|---|---|
| Constructor | Direct, simple | Many parameters are hard to read; numerous overloads | Few parameters and stable structure |
| Static factory | Function name expresses intent; can return subtypes | Can still take many parameters | A few distinct creation paths exist |
| Setter | Easy to configure individual attributes | Can leave object in an invalid state | Mutable object and lifecycle allows gradual configuration |
| Builder | Readable with many attributes; supports optionals and centralized validation | Adds extra types and boilerplate | Complex objects or DSLs needing a fluent API |

Builder should not be applied mechanically to every object. For a value object with only two required attributes, a constructor or static factory is usually more concise. Builder adds value when there are many options, nested structures, or when a language requires a clear declarative chain.

## 9. Principles for Designing a Good Builder

### 9.1. Distinguish Required and Optional Attributes

Required attributes must be validated explicitly. They can be required in the Builder constructor, enforced through a Step Builder, or checked in `build()`. Optional attributes should have documented defaults.

Do not leave default values ambiguous. For example, `timeout = 0` could mean no waiting, using a system default, or unlimited. The DSL must specify a single consistent interpretation.

### 9.2. Keep the Product in a Valid State

Validation inside the builder is helpful, yet the Product should still protect its own invariants. If the Product can be constructed from elsewhere, its constructor or factory must ensure mandatory constraints cannot be violated.

### 9.3. Return Appropriate Types

Configuration methods typically return the builder to chain calls. Terminal methods should return the Product or constructed model. Avoid returning `Object` or an overly general type that loses necessary type information.

### 9.4. Protect Mutable Data

If a builder holds lists or maps, the Product should copy them or create immutable collections upon building. If the builder is reusable, decide whether `build()` creates an independent snapshot or shares data structures with the builder.

### 9.5. Do Not Overload the Builder with Responsibilities

A builder should focus on collecting configuration and creating the Product. Database access, network calls, or complex business execution typically belong in services or the runtime. Maintaining this boundary keeps the API testable and makes the constructed model reusable.

### 9.6. Design Readable Method Chains

Method names should be consistent in grammar and level of abstraction. Avoid mixing technical setter names like `setX` with business vocabulary like `deliverTo` unless there is a clear convention. Avoid creating numerous aliases that differ only in name while sharing identical behavior.

### 9.7. Define Builder Reusability

A Builder can be single-use or reusable. If reusable, `build()` should create an independent Product from the current state and prevent subsequent builder edits from modifying already-created Products. If the builder is single-use, track a built state flag and reject further calls to prevent confusion.

## 10. Common Pitfalls

| Issue | Consequence | Mitigation |
|---|---|---|
| Builder allows missing required fields | Product fails only when later used | Validate in `build()` or use a Step Builder |
| Too many synonymous configuration methods | DSL is hard to learn and maintain | Standardize domain vocabulary and method names |
| `build()` returns an unintentionally mutable object | State can change after confirmation | Copy collections and protect invariants |
| Builder calls external services during configuration | Hard to validate, preview, and re-run | Construct a model first, execute in a separate step |
| Nested builder lacks a clear completion boundary | Users do not know when they return to the parent structure | Use lambdas or `end()` with a clear contract |
| Using Builder for a very simple object | Implementation code outweighs benefits | Use a constructor or static factory |
| Allowing arbitrary call order despite domain ordering requirements | Can produce invalid configurations | Use a Step Builder or state-based validation |

## 11. Testing and Documenting an Internal DSL Using Builder

Because the fluent API is the DSL's syntax, testing should examine both the output and how users interact with the API.

- **Product tests**: verify values after `build()` match the configuration.
- **Validation tests**: verify missing required fields, wrong data types, or domain rule violations produce appropriate errors.
- **Default tests**: ensure unspecified attributes have the documented values and meanings.
- **Immutability tests**: mutating input collections after building does not mutate the created Product.
- **Call-chain tests**: confirm valid method combinations produce the correct model and forbidden combinations are caught.
- **API compatibility tests**: if users write DSL code across multiple modules or projects, changing method names or return types can be a breaking change.

Documentation should include a short complete example explaining call order, required fields, default values, behavior when `build()` fails, and nested methods. Users should be able to understand how to write common configurations from examples without inspecting the Builder's source code.

## 12. When Should You Use Builder in an Internal DSL?

Builder is especially suitable when:

- The domain object or model has many optional attributes.
- Creation involves multiple steps or nested components.
- Method names can directly reflect business vocabulary.
- Multiple conditions must be validated before producing the final object.
- You want to construct an AST or declarative model for later validation, storage, interpretation, or code generation.
- Users need to read and review configurations as structured descriptive sequences.

Builder is less necessary when an object has few parameters, constructors are already clear, or construction is a simple transformation. You should also consider alternatives if users need syntax completely independent of Java, since Builder remains bound by the host language's syntax.

The Builder pattern is therefore both an object-creation technique and a practical foundation for building Internal DSLs. When methods are named in the domain language, configuration steps are organized consistently, and `build()` produces a valid model, Java code can express business rules or structures in a way that is readable, verifiable, and maintainable.
