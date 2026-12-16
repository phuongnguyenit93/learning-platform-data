# Factory, Template Method, and Higher-Order Function Alternatives

Object-oriented programming and functional programming often solve **the same design needs** while placing extension points in different places. A system needs to vary how objects are created, select pricing rules, validate orders, or swap out a processing step without duplicating the entire algorithm. Object-oriented programming offers **Factory Method**, **Abstract Factory**, **Template Method**, and **Strategy**. Functional programming can express many of those variation points with **higher-order functions**: accepting another function as an argument or returning a function.

For example, instead of creating a subclass solely to change how a notice is generated, a method can accept a `Supplier<Message>`. Instead of inheriting from a processing class and overriding a fee-calculation step, a pipeline can accept a `Function<Order, Quote>`. The two approaches are not completely interchangeable: **inheritance, constructors, resource lifecycles, effect ordering, invariants, and API contracts** all matter.

This lesson belongs to the **Object-Oriented Integration** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module's goal is understanding pure functions, immutable data, higher-order functions, composition, and side-effect control; therefore, we will view Factory and Template Method as **two options for organizing variability** in software, rather than treating “object-oriented” as something to eliminate.

Examples target **Java 17** and the standard library. `record` is used to model named data, and `Function`/`Supplier`/`Consumer` are built-in functional interfaces. Snippets marked *separate illustration* are not necessarily standalone programs if pasted into the same file; examples with a complete `main` are noted explicitly. No frameworks or dependencies outside the JDK are required for the main examples.

## 1. Learning Objectives and Core Design Question

After studying this lesson, you can:

- Distinguish **static factory methods**, the **Factory Method pattern**, and **Abstract Factory** without equating them to a lambda.
- Recognize when `Supplier<T>`, `Function<A,R>`, `BiFunction<A,B,R>`, method references, or a named factory interface fit object-creation tasks.
- Compare **Template Method using inheritance and overrides** with **pipelines taking functions that implement individual steps**.
- Explain the difference between **varying an algorithm**, **varying the created object**, and **varying object lifecycles**.
- Preserve **invariants**, ordering rules, and I/O boundaries when moving from an OOP pattern to composition.
- Analyze `this`, closures, mutable state, exceptions, multithreading, and deferred evaluation of callbacks.
- Design test doubles for factories and pipelines without creating numerous subclasses solely for testing.
- Choose inheritance or composition based on actual requirements rather than line count alone.

The overarching question is:

> **Which part of the behavior must remain stable, which part must vary, and through what contract do we allow that part to vary?**

Once answered clearly, we can choose subclasses, object strategies, functional interfaces, or a hybrid structure.

## 2. Factory Is a Family of Ideas, Not a Single Pattern

In Java code, the word “factory” can refer to different mechanisms:

| Concept | Typical form | Point of variation |
| --- | --- | --- |
| **Static factory method** | `UserId.of(text)` or `Widget.create(...)` | Named method chooses how to construct/validate/return an object |
| **Factory Method pattern** | Base class declares factory method, subclasses override | Subclass decides which concrete product type is created |
| **Abstract Factory** | Interface creating **a family** of related objects | Swaps an entire consistent suite of products |
| **Factory function** | `Supplier<T>`, `Function<Config,T>`, constructor reference | Passes object creation as a value |

They may produce the same **observable output** in a simple case, yet do not share the same structure. For example, a `static of(...)` method on a record does not automatically become the GoF *Factory Method pattern* just because its name includes “factory.”

~~~java
import java.util.Objects;

record UserId(String value) {
    UserId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("empty user id");
        }
    }

    static UserId of(String raw) {
        return new UserId(raw.trim());
    }
}

UserId id = UserId.of("  u-42  ");
System.out.println(id.value()); // u-42
~~~

Here `of` is a **named static factory**: it can normalize and validate input. It uses neither inheritance nor dynamic dispatch to decide the product. This remains a good design when you want to name object construction more clearly than a constructor.

## 3. Factory Method via Inheritance: Subclasses Choose the Product

Suppose an application has two kinds of notices. Every notice has `render()`, but the logic to create the notice can vary:

~~~java
interface Notice {
    String render();
}

record EmailNotice(String title) implements Notice {
    @Override
    public String render() {
        return "EMAIL: " + title;
    }
}

record SmsNotice(String text) implements Notice {
    @Override
    public String render() {
        return "SMS: " + text;
    }
}

abstract class NoticeCreator {
    // Factory Method: subclass decides the product.
    protected abstract Notice createNotice(String message);

    // Common algorithm using the created product.
    public final String deliverPreview(String message) {
        Notice notice = createNotice(message);
        return notice.render();
    }
}

final class EmailNoticeCreator extends NoticeCreator {
    @Override
    protected Notice createNotice(String message) {
        return new EmailNotice(message);
    }
}

final class SmsNoticeCreator extends NoticeCreator {
    @Override
    protected Notice createNotice(String message) {
        return new SmsNotice(message);
    }
}
~~~

The caller chooses a creator object:

~~~java
NoticeCreator creator = new EmailNoticeCreator();

System.out.println(
    creator.deliverPreview("System notification")
); // EMAIL: System notification
~~~

The model here:

~~~text
NoticeCreator
├── createNotice(message)  ← extension point via override
└── deliverPreview(message) ← uses product per Notice contract
      ▲
      │
EmailNoticeCreator / SmsNoticeCreator
      │
      └── creates EmailNotice / SmsNotice
~~~

**Value of the pattern:** callers work with `NoticeCreator` and `Notice` without needing to know every product type. Subclasses can bind to dedicated configuration, resources, or creation workflows.

**Cost:** each creation variant may require an extra subclass; the choice is tied to the **creator object's type**, rather than easily passed as an arbitrary argument in a single call.

Note: `deliverPreview` in the example only returns a string and does not actually send email/SMS. Adding real I/O requires dedicated error and effect policies.

## 4. Replacing the Extension Point with `Supplier<Notice>`

If creating the product **needs no input information**, a `Supplier<Notice>` can take the role of a factory method in a small case:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

final class NoticePreview {
    private final Supplier<? extends Notice> factory;

    NoticePreview(Supplier<? extends Notice> factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    String render() {
        Notice notice = Objects.requireNonNull(
            factory.get(),
            "factory result"
        );
        return notice.render();
    }
}

NoticePreview email = new NoticePreview(
    () -> new EmailNotice("Maintenance")
);

NoticePreview sms = new NoticePreview(
    () -> new SmsNotice("Verification code")
);

System.out.println(email.render()); // EMAIL: Maintenance
System.out.println(sms.render());   // SMS: Verification code
~~~

`NoticePreview` has no subclasses. Instead of **overriding a method in a subclass**, we **pass how to create the object** into the constructor.

Type-wise:

\[
\operatorname{Supplier<Notice>} : ()\rightarrow Notice
\]

This is an example of a **higher-order function**: `NoticePreview` accepts a function object and decides **when to call `get()`**.

### `Supplier` Does Not Create a New Object by Default

~~~java
Notice shared = new EmailNotice("Saved");

Supplier<Notice> alwaysSame = () -> shared;
Supplier<Notice> newEachTime =
    () -> new EmailNotice("Saved");
~~~

Both Suppliers share the same signature yet differ in **lifecycle rules**. `alwaysSame.get()` returns the same instance; `newEachTime.get()` requests a fresh instance on every call. For simple immutable records, identity differences may matter little; for network connections, buffers, or stateful objects, they matter greatly.

You cannot infer “`Supplier<T>` is prototype scope” from the type alone. **Lifecycle must be part of the API contract.**

## 5. When the Factory Needs Data: `Function`, `BiFunction`, and Constructor References

The Factory Method example in section 3 needed a `message` parameter. We can express that exact same signature with `Function<String, Notice>`:

~~~java
import java.util.Objects;
import java.util.function.Function;

final class MessagePreview {
    private final Function<String, ? extends Notice> factory;

    MessagePreview(Function<String, ? extends Notice> factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    String render(String message) {
        Notice result = Objects.requireNonNull(
            factory.apply(message),
            "created notice"
        );
        return result.render();
    }
}

MessagePreview email = new MessagePreview(EmailNotice::new);
MessagePreview sms = new MessagePreview(SmsNotice::new);

System.out.println(email.render("Hello")); // EMAIL: Hello
System.out.println(sms.render("Hello"));   // SMS: Hello
~~~

`EmailNotice::new` is a **constructor reference**, compatible with `Function<String, EmailNotice>`, and accepted as a factory returning a subtype of `Notice`. The constructor only runs when `apply(message)` is invoked, not when the method reference is created.

With two parameters, Java has `BiFunction<A,B,R>`:

~~~java
import java.util.function.BiFunction;

record Receipt(String id, long amountCents) {}

BiFunction<String, Long, Receipt> createReceipt = Receipt::new;

Receipt receipt = createReceipt.apply("R-7", 12500L);
System.out.println(receipt.amountCents()); // 12500
~~~

There is no standard `TriFunction` functional interface in `java.util.function`. When three or more arguments are needed, options include:

- Grouping inputs into a **named configuration record**.
- Defining a custom functional interface with a domain-specific signature.
- Using an object factory with clearly named methods.

Pick an option so **inputs carry meaning** and parameter-order mistakes are reduced when multiple parameters share the same type, rather than just optimizing for the shortest lambda.

## 6. Factories with Dedicated Config Types: Avoiding Positional Arguments

An object-creation API may take several parameters:

~~~java
record RetryConfig(
    int maxAttempts,
    long delayMillis,
    boolean auditEnabled
) {
    RetryConfig {
        if (maxAttempts <= 0 || delayMillis < 0) {
            throw new IllegalArgumentException("invalid retry config");
        }
    }
}

record WorkerPolicy(
    String name,
    RetryConfig retry
) {}
~~~

Instead of writing `BiFunction<Integer,Long,WorkerPolicy>` and figuring out where to pass the name and boolean flag, define a config record:

~~~java
import java.util.function.Function;

record WorkerSettings(
    String name,
    int maxAttempts,
    long delayMillis,
    boolean auditEnabled
) {}

Function<WorkerSettings, WorkerPolicy> createPolicy = config ->
    new WorkerPolicy(
        config.name(),
        new RetryConfig(
            config.maxAttempts(),
            config.delayMillis(),
            config.auditEnabled()
        )
    );
~~~

Here:

\[
\operatorname{createPolicy} :
\operatorname{WorkerSettings}\rightarrow\operatorname{WorkerPolicy}
\]

Constructing a result record is a **data transformation**: if it does not read the environment, mutate state, or throw on valid inputs, it can be reasoned about like a pure function.

**Immutability warning:** records do not automatically validate every component. For instance, `WorkerPolicy` does not yet forbid `name == null` or `retry == null`; if those are domain invariants, add checks in the constructor.

## 7. Factory Does Not Mean Singleton, Cache, or Object Pooling

The name “factory” says how **a product is supplied**, without yet specifying lifecycle:

| Policy | Implementation example | Meaning |
| --- | --- | --- |
| Fresh instance each time | `() -> new Builder()` | Each `get()` actively creates an object |
| Shared instance | `() -> sharedService` | Returns the same service |
| Input-based selection | `cfg -> create(cfg)` | Result depends on configuration |
| Keyed cache | `cfg -> cache.computeIfAbsent(cfg, this::create)` | Stateful with caching policy |
| Resource pool | `pool::borrow` | Requires borrow/return and close rules |

A caching factory:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Function;

class PolicyCache {
    private final ConcurrentMap<WorkerSettings, WorkerPolicy> cache =
        new ConcurrentHashMap<>();

    private final Function<WorkerSettings, WorkerPolicy> factory;

    PolicyCache(Function<WorkerSettings, WorkerPolicy> factory) {
        this.factory = java.util.Objects.requireNonNull(factory);
    }

    WorkerPolicy get(WorkerSettings settings) {
        return cache.computeIfAbsent(settings, factory);
    }
}
~~~

This is a **state-managing object**, not a pure function. `ConcurrentHashMap.computeIfAbsent` has its own concurrency contract and does not store `null` mapping results as cached values. The mapping function must also not arbitrarily mutate this map in ways that violate the contract. Long-lived systems also need size bounds, invalidation, and failure handling for caches.

A `Supplier` can sit inside such a design, yet **a `Supplier` by itself does not memoize** and does not determine thread safety.

## 8. Abstract Factory Creates a Consistent Family of Products

**Abstract Factory** does not merely pick one product type. It describes how to create **multiple products belonging to the same family**:

~~~java
interface TextButton {
    String label();
}

interface TextDialog {
    String heading();
}

interface UiFamily {
    TextButton button(String label);
    TextDialog dialog(String heading);
}

record ConsoleButton(String label) implements TextButton {}
record ConsoleDialog(String heading) implements TextDialog {}

final class ConsoleUiFamily implements UiFamily {
    @Override
    public TextButton button(String label) {
        return new ConsoleButton(label);
    }

    @Override
    public TextDialog dialog(String heading) {
        return new ConsoleDialog(heading);
    }
}
~~~

With `UiFamily`, both button and dialog come from the same **product-family policy**. Another family can create desktop objects or a suite of test doubles.

Two factory functions can be represented as a record:

~~~java
import java.util.function.Function;

record UiFactories(
    Function<String, TextButton> makeButton,
    Function<String, TextDialog> makeDialog
) {
    UiFactories {
        java.util.Objects.requireNonNull(makeButton);
        java.util.Objects.requireNonNull(makeDialog);
    }
}

UiFactories consoleFactories = new UiFactories(
    ConsoleButton::new,
    ConsoleDialog::new
);
~~~

This is useful when you only need **a stateless bundle of creation functions**. However, a record of two separate functions does not prove both belong to the same valid family; callers can still mix incompatible components. If **cross-product consistency** is a critical invariant, using a named abstract factory whose constructor/validation/implementation enforces compatibility makes more sense.

Do not replace every Abstract Factory with detached functions just because you know `Supplier`.

## 9. Dependency Injection: Replacing Subclasses with Contracted Collaborators

A factory function is also an **injectable dependency** (*dependency injection*). The object receiving the factory does not need to know the concrete implementation:

~~~java
import java.util.Objects;
import java.util.function.Function;

final class NoticeApplication {
    private final Function<String, ? extends Notice> createNotice;

    NoticeApplication(Function<String, ? extends Notice> createNotice) {
        this.createNotice = Objects.requireNonNull(createNotice);
    }

    String preview(String message) {
        return Objects.requireNonNull(
            createNotice.apply(message),
            "notice"
        ).render();
    }
}

NoticeApplication production = new NoticeApplication(
    EmailNotice::new
);

NoticeApplication test = new NoticeApplication(
    text -> new SmsNotice("TEST:" + text)
);
~~~

Model:

~~~text
Assembly layer (composition root)
  ├── selects real factory / fake factory
  └── new NoticeApplication(factory)
                      │
                      ▼
              preview(message)
                      │
                      ▼
               factory.apply
                      │
                      ▼
                 Notice.render()
~~~

This is **constructor injection** without a framework. With a DI framework, wiring can be automated, yet the core design value remains **explicitly declared dependencies**.

### When Is a Named Interface Better Than `Function`?

If the created object has complex business rules:

~~~java
@FunctionalInterface
interface NoticeFactory {
    Notice create(String message);
}
~~~

`NoticeFactory` still accepts lambdas and method references. It carries a **clearer domain name** than `Function<String,Notice>`, and can be documented with error handling, lifecycle, null policy, or thread-safety expectations.

Often this is the sweet spot: **using higher-order function mechanics while keeping a meaningful interface in the object-oriented design**.

## 10. Template Method: Fix the Algorithm, Open Specific Steps via Overrides

The **Template Method pattern** defines the **skeleton of an algorithm** in a base class and lets subclasses customize selected steps.

Example of processing a purchase line:

~~~java
record RawLine(String sku, int quantity, long unitPriceCents) {}
record AcceptedLine(String sku, int quantity, long unitPriceCents) {}
record PricedLine(String sku, int quantity, long lineTotalCents) {}
record Receipt(String sku, long totalCents, String status) {}

abstract class CheckoutTemplate {
    public final Receipt execute(RawLine raw) {
        AcceptedLine accepted = validate(raw);
        PricedLine priced = price(accepted);
        persist(priced);
        return finish(priced);
    }

    protected AcceptedLine validate(RawLine raw) {
        if (raw == null ||
            raw.sku() == null ||
            raw.sku().isBlank() ||
            raw.quantity() <= 0 ||
            raw.unitPriceCents() < 0L) {
            throw new IllegalArgumentException("invalid line");
        }
        return new AcceptedLine(
            raw.sku().trim(),
            raw.quantity(),
            raw.unitPriceCents()
        );
    }

    // Required variation point.
    protected abstract PricedLine price(AcceptedLine accepted);

    // Required variation point with intentional side effects.
    protected abstract void persist(PricedLine priced);

    protected Receipt finish(PricedLine priced) {
        return new Receipt(
            priced.sku(),
            priced.lineTotalCents(),
            "CREATED"
        );
    }
}
~~~

A subclass:

~~~java
import java.util.ArrayList;
import java.util.List;

final class LocalCheckout extends CheckoutTemplate {
    private final List<PricedLine> saved = new ArrayList<>();

    @Override
    protected PricedLine price(AcceptedLine line) {
        long total = Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceCents()
        );
        return new PricedLine(
            line.sku(),
            line.quantity(),
            total
        );
    }

    @Override
    protected void persist(PricedLine line) {
        saved.add(line);
    }

    List<PricedLine> savedSnapshot() {
        return List.copyOf(saved);
    }
}
~~~

Calling `execute` fixes the order:

~~~text
validate → price → persist → finish
   │         │         │         │
common     override  override  common
~~~

Advantages:

- The base class **owns the algorithm order**; `execute` is `final` so subclasses cannot alter that sequence.
- Overrides clearly highlight what must be implemented.
- Certain invariants can be protected before allowing further processing.

Trade-offs:

- Must create subclasses for many variations.
- Overridden hooks have access to subclass state, easily causing coupling and hidden effects.
- Cross-combining variations across multiple steps can create many subclasses or conditional logic.

In the example, `saved` is mutable state illustrating mock I/O. This class is **not yet thread-safe**; it must not be shared across concurrent requests without appropriate synchronization design.

## 11. Replacing Hooks with Callbacks: “Algorithm Skeleton + Injected Functions”

A higher-order function variant keeps the **stable processing skeleton** while receiving each step as a dependency:

~~~java
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Function;

final class CheckoutPipeline {
    private final Function<RawLine, AcceptedLine> validate;
    private final Function<AcceptedLine, PricedLine> price;
    private final Consumer<PricedLine> persist;
    private final Function<PricedLine, Receipt> finish;

    CheckoutPipeline(
        Function<RawLine, AcceptedLine> validate,
        Function<AcceptedLine, PricedLine> price,
        Consumer<PricedLine> persist,
        Function<PricedLine, Receipt> finish
    ) {
        this.validate = Objects.requireNonNull(validate);
        this.price = Objects.requireNonNull(price);
        this.persist = Objects.requireNonNull(persist);
        this.finish = Objects.requireNonNull(finish);
    }

    Receipt execute(RawLine raw) {
        AcceptedLine accepted = validate.apply(raw);
        PricedLine priced = price.apply(accepted);
        persist.accept(priced);
        return finish.apply(priced);
    }
}
~~~

From a type perspective:

\[
\begin{aligned}
\operatorname{validate}&: RawLine\rightarrow AcceptedLine\\
\operatorname{price}&: AcceptedLine\rightarrow PricedLine\\
\operatorname{persist}&: PricedLine\rightarrow void\\
\operatorname{finish}&: PricedLine\rightarrow Receipt
\end{aligned}
\]

Looking at `execute`, readers immediately see the **data flow** and **effect boundary**:

~~~text
RawLine --validate--> AcceptedLine --price--> PricedLine
                                            │
                                            ├──persist (I/O)
                                            │
                                            └──finish--> Receipt
~~~

Instead of overriding methods in a subclass, we **wire callbacks** when constructing `CheckoutPipeline`:

~~~java
import java.util.ArrayList;
import java.util.List;

List<PricedLine> saved = new ArrayList<>();

CheckoutPipeline pipeline = new CheckoutPipeline(
    raw -> {
        if (raw == null ||
            raw.sku() == null ||
            raw.sku().isBlank() ||
            raw.quantity() <= 0 ||
            raw.unitPriceCents() < 0) {
            throw new IllegalArgumentException("invalid input");
        }
        return new AcceptedLine(
            raw.sku().trim(),
            raw.quantity(),
            raw.unitPriceCents()
        );
    },
    line -> new PricedLine(
        line.sku(),
        line.quantity(),
        Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceCents()
        )
    ),
    saved::add,
    priced -> new Receipt(
        priced.sku(),
        priced.lineTotalCents(),
        "CREATED"
    )
);

Receipt result = pipeline.execute(
    new RawLine("SKU-1", 2, 15_000L)
);

System.out.println(result.totalCents()); // 30000
System.out.println(saved.size());        // 1
~~~

`saved::add` is a method reference compatible with `Consumer<PricedLine>`: the boolean return value of `List.add` is **ignored** when Java adapts it to a `void`-returning function under statement-expression compatibility rules. For readability, you can write `priced -> saved.add(priced)`.

**Strength:** swapping pricing steps or storage targets needs no new subclass. **Weakness:** letting callers inject every step without boundary checks can accidentally skip validation or violate invariants. Therefore, function configurability should come with **contract enforcement**.

## 12. Fix What Is Invariant, Inject Only What Truly Needs to Vary

Do not mechanically turn **every protected method** into a callback. If validation is an invariant every variant must obey, keep it inside the pipeline:

~~~java
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Function;

final class SafeCheckout {
    private final Function<AcceptedLine, PricedLine> pricing;
    private final Consumer<PricedLine> persistence;

    SafeCheckout(
        Function<AcceptedLine, PricedLine> pricing,
        Consumer<PricedLine> persistence
    ) {
        this.pricing = Objects.requireNonNull(pricing);
        this.persistence = Objects.requireNonNull(persistence);
    }

    Receipt execute(RawLine raw) {
        AcceptedLine accepted = checked(raw);
        PricedLine priced = Objects.requireNonNull(
            pricing.apply(accepted),
            "priced line"
        );

        if (!priced.sku().equals(accepted.sku()) ||
            priced.quantity() != accepted.quantity() ||
            priced.lineTotalCents() < 0L) {
            throw new IllegalStateException(
                "pricing violated checkout contract"
            );
        }

        persistence.accept(priced);
        return new Receipt(
            priced.sku(),
            priced.lineTotalCents(),
            "CREATED"
        );
    }

    private static AcceptedLine checked(RawLine raw) {
        Objects.requireNonNull(raw, "raw");
        String sku = Objects.requireNonNull(raw.sku(), "sku").trim();

        if (sku.isEmpty() ||
            raw.quantity() <= 0 ||
            raw.unitPriceCents() < 0L) {
            throw new IllegalArgumentException("invalid raw line");
        }

        return new AcceptedLine(
            sku, raw.quantity(), raw.unitPriceCents()
        );
    }
}
~~~

Here callbacks only replace the **pricing rule** and **persistence target**; the pipeline retains:

1. Input data validation.
2. Checking that pricing output does not contradict input data.
3. Persisting before returning the receipt.

Those rules belong to the **algorithm skeleton**, whether implemented via Template Method or higher-order functions.

However, `SafeCheckout` still leaves a design decision: if persistence succeeds yet creating the receipt fails, what is the rollback behavior? The example does not implement transactions; a real system must specify that at the I/O boundary.

## 13. Why Template Method and Callback Pipelines Are Not Completely Equivalent

Considering the same goals:

| Criterion | Template Method (inheritance) | Pipeline with higher-order functions |
| --- | --- | --- |
| Extension point | `protected abstract`/hook in subclass | `Function`, `Consumer`, or named interface passed in |
| Holder of algorithm | Base class (often via `final` method) | Pipeline object or higher-order function |
| Changing one step | Create/choose subclass or override | Pass a different callback |
| Combining multiple policies | May need many subclasses or extra Strategy | Compose functions/strategy objects at composition root |
| Implementation state | Easily lives in subclass instance | Can live in closure or injected object |
| Testing step independently | May need fake subclass | Use lambda/test double directly |
| Polymorphism mechanism | Dynamic dispatch on object | Function call via functional interface |
| Order protection | `final` template method and restricted hooks | Fixed processing function; callbacks only swap allowed steps |
| Carrying multiple methods/lifecycles | Multi-behavior class/interface has an advantage | A single lambda fits one SAM; larger combos suit named objects |
| Hard-to-replace traits | `super`, protected state, override hierarchy | Closure capture rules, ownership, and effect boundaries |

**Choosing an approach is not based solely on writing fewer lines.** Look at the number of variation points, their relationships, lifecycles, risk of breaking invariants, and how implementations evolve as multiple developers maintain them.

## 14. How Does Template Method Differ from Strategy?

**Template Method** and **Strategy** both aim to vary behavior, yet place extension points differently:

- **Template Method:** one class owns a **multi-step processing skeleton**; subclasses swap one or several steps.
- **Strategy:** an **algorithm or policy** is encapsulated behind a contract, then used by another object as a dependency.

Example of a pricing strategy:

~~~java
@FunctionalInterface
interface PricingPolicy {
    long priceCents(AcceptedLine line);
}

PricingPolicy regular = line -> Math.multiplyExact(
    (long) line.quantity(),
    line.unitPriceCents()
);

PricingPolicy halfPrice = line -> {
    long subtotal = Math.multiplyExact(
        (long) line.quantity(),
        line.unitPriceCents()
    );
    return subtotal / 2L;
};
~~~

`PricingPolicy` is a **named functional interface**. It matches a `Function<AcceptedLine,Long>` at the callback-shape level, but the name `priceCents` and `long` return type communicate the domain contract more clearly.

A coordinating object can accept `PricingPolicy` without inheritance:

~~~java
final class QuoteCalculator {
    private final PricingPolicy policy;

    QuoteCalculator(PricingPolicy policy) {
        this.policy = java.util.Objects.requireNonNull(policy);
    }

    long quote(AcceptedLine line) {
        return policy.priceCents(line);
    }
}
~~~

**A strategy can be implemented with a lambda**, whereas Template Method is a **multi-step backbone structure**. They can coexist: a Template Method class can retain validation and persistence while **injecting a `PricingPolicy`** into the pricing step. It is not necessary to replace one pattern entirely with the other.

### When Strategy Needs State or Multiple Behaviors

A policy may need multiple methods, such as `supports(...)`, `estimate(...)`, and `explain(...)`. Then a multi-abstract-method interface **is no longer a functional interface** expressible by a single lambda; a named implementing class may be the right choice.

Do not try to cram an entire behavioral system into `Function<Object,Object>` just to “look like functional programming.”

## 15. Composing Policies with `Function.compose` and `andThen`

An advantage of higher-order functions is **composing type-compatible transformations** without new subclasses.

~~~java
import java.util.function.Function;
import java.util.function.UnaryOperator;

class PricingComposition {
    static void demo() {
        Function<AcceptedLine, Long> subtotal = line ->
            Math.multiplyExact(
                (long) line.quantity(),
                line.unitPriceCents()
            );

        UnaryOperator<Long> tenPercentOff = value ->
            value - value / 10L;

        Function<AcceptedLine, Long> discounted =
            subtotal.andThen(tenPercentOff);

        AcceptedLine line =
            new AcceptedLine("SKU-A", 2, 10_000L);

        System.out.println(discounted.apply(line)); // 18000
    }
}
~~~

`andThen` expresses:

\[
(g \circ f)(x) = g(f(x))
\]

In the example:

\[
\operatorname{discounted}(line)
= \operatorname{tenPercentOff}(
    \operatorname{subtotal}(line)
)
\]

Conversely, `f.compose(g)` calls `g` **first**, then `f`. Signatures must match: you cannot call `subtotal.compose(tenPercentOff)` because `tenPercentOff` returns `Long` while `subtotal` expects `AcceptedLine`.

### Combining Multiple Pure Steps

~~~java
import java.util.function.Function;
import java.util.function.UnaryOperator;

UnaryOperator<String> trim = String::trim;
UnaryOperator<String> uppercase =
    text -> text.toUpperCase(java.util.Locale.ROOT);
UnaryOperator<String> addPrefix = text -> "ID:" + text;

Function<String, String> normalize =
    trim.andThen(uppercase).andThen(addPrefix);

System.out.println(normalize.apply("  abc  ")); // ID:ABC
~~~

Here `trim.andThen(uppercase).andThen(addPrefix)` has type `Function<String,String>`, so the receiving variable is declared directly as `Function<String,String>`. If a target API requires `UnaryOperator<String>`, adapt it with a lambda like `text -> normalize.apply(text)`.

**Do not swap order arbitrarily.** Writing `addPrefix.andThen(trim)` leaves spaces between the prefix and content. Associativity of composition (when functions are pure and well-defined) differs from **commutativity**; usually `f.andThen(g)` is **not** equivalent to `g.andThen(f)`.

### When Effects Enter the Pipeline

~~~java
import java.util.function.Function;

Function<String, String> logAndReturn = text -> {
    System.out.println(text);
    return text;
};
~~~

This function has the same `String → String` signature yet is **impure**, because it writes externally. Composing or reordering such functions can alter the observable trace. Do not apply pure-function mathematical laws to callbacks without checking for side effects.

## 16. Decorator and Higher-Order Functions: Wrapping Behavior Without Subclasses

The **Decorator pattern** adds surrounding behavior to an object or call under the same contract. With `Function<T,R>`, we can write a function taking a function and returning another function:

~~~java
import java.util.Objects;
import java.util.function.Function;
import java.util.function.Consumer;

final class FunctionDecorators {
    private FunctionDecorators() {}

    static <T, R> Function<T, R> afterSuccess(
        Function<T, R> original,
        Consumer<? super R> observer
    ) {
        Objects.requireNonNull(original);
        Objects.requireNonNull(observer);

        return input -> {
            R result = original.apply(input);
            observer.accept(result);
            return result;
        };
    }
}
~~~

Example using a test double:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

List<Integer> observed = new ArrayList<>();

Function<Integer, Integer> square = n -> n * n;

Function<Integer, Integer> observedSquare =
    FunctionDecorators.afterSuccess(
        square,
        observed::add
    );

System.out.println(observedSquare.apply(3)); // 9
System.out.println(observed);                 // [9]
~~~

Benefits:

- Avoids declaring subclasses like `LoggingSquareStrategy` or `AuditingSquareStrategy` for every calculation.
- Wrappers can be assembled at the **composition root**.
- Preserves the `T → R` contract, so the callback still works wherever `Function<T,R>` is expected.

However, `afterSuccess` **has side effects**. If `observer` throws an exception after the calculation finishes, the caller receives an error even though `original` produced a result. If a wrapper emits network events or writes to a database, it needs a contract for **retries, idempotency, and failure policies**.

### Difference Between Named Wrappers and Deeply Nested Lambdas

~~~java
Function<String, String> messy = text ->
    "[" + text.trim().toUpperCase() + "]";
~~~

A short lambda like this can be completely sufficient. Do not create three decorators just to wrap `trim`, `upperCase`, and `addBrackets` if doing so slows down reading. Composition is a tool, **not a mandate to split every operator into runtime configuration**.

## 17. `this`, Closures, and State: A Lambda Is Not a Stateless Object

When replacing subclasses with callbacks, state does not magically vanish. It can shift from an **object field** to an **object captured** by the lambda.

~~~java
import java.util.function.IntSupplier;

class MutableSequence {
    private int next = 0;

    IntSupplier supplierFromThis() {
        return () -> ++this.next;
    }
}
~~~

The lambda here **reads and modifies `this.next`** on `MutableSequence`. It is not a pure function, even though it implements a functional interface.

A callback capturing external state:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntSupplier;

AtomicInteger next = new AtomicInteger();
IntSupplier sharedCounter = next::incrementAndGet;
~~~

`next` is an effectively final reference to a mutable object; `getAsInt()` mutates that object's state. Creating a fresh `AtomicInteger` each time yields isolated state regions; sharing the same instance shares state.

### Lambdas Do Not Create Their Own `this` Like Anonymous Classes

~~~java
class Owner {
    private final String id = "owner";

    Runnable lambda() {
        return () -> System.out.println(this.id);
    }

    Runnable anonymous() {
        return new Runnable() {
            private final String id = "anonymous";

            @Override
            public void run() {
                System.out.println(this.id);
            }
        };
    }
}
~~~

Inside a lambda, `this` refers to the enclosing `Owner` object. Inside an anonymous class method, `this` refers to the anonymous class instance. If a Template Method override uses `this` as a synchronization lock or accesses subclass-specific fields, replacing it with a lambda can change **the target object**.

Changing syntax does not guarantee equivalence in identity, locking, or lifecycle. When refactoring, inspect **what is captured** and **which object owns the state**.

## 18. Deferring Dependency Creation: `Supplier` Is a Factory, Not a Cache

Suppose a service only needs a formatter when rendering a report:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

interface Formatter {
    String format(String value);
}

final class ReportRenderer {
    private final Supplier<? extends Formatter> formatterFactory;

    ReportRenderer(Supplier<? extends Formatter> formatterFactory) {
        this.formatterFactory =
            Objects.requireNonNull(formatterFactory);
    }

    String render(String text) {
        Formatter formatter = Objects.requireNonNull(
            formatterFactory.get(),
            "formatter"
        );
        return formatter.format(text);
    }
}
~~~

Each call to `render` requests a formatter via `get()`. If the factory opens a connection or builds an expensive object, that is a **lifecycle decision** that must be justified. It is not automatically better than creating the formatter once in the constructor.

### Avoiding Unnecessary Effectful Factories

~~~java
Formatter shared = text -> text.strip();

ReportRenderer reused = new ReportRenderer(() -> shared);

ReportRenderer fresh = new ReportRenderer(
    () -> text -> text.strip()
);
~~~

Both variants yield the same result for a pure formatter. Yet `reused` returns an existing instance, whereas `fresh` evaluates a callback expression on demand (the JVM may optimize/cache non-capturing lambda instances; do not rely on specific identity or allocation counts).

If a factory creates an `AutoCloseable` resource, you must answer **who closes it**. `Supplier<T>` has no `close()`, so it cannot express every creation-and-release policy. A named abstraction like `ResourceFactory<T extends AutoCloseable>` combined with `try-with-resources` may fit better.

## 19. Exceptions: `Function` Does Not Declare Checked Exceptions

`Function<T,R>.apply` declares no checked exceptions:

~~~java
import java.io.IOException;
import java.util.function.Function;

class Reading {
    static String loadFromFile(String path) throws IOException {
        return "content";
    }

    static void demo() {
        // Does not compile without handling IOException:
        // Function<String, String> reader = Reading::loadFromFile;
    }
}
~~~

Replacing a hook `protected abstract Parsed read(...) throws IOException` with `Function<Path,Parsed>` **changes the exception contract**. This is not a purely mechanical refactor.

One solution is defining a domain functional interface with the declaration:

~~~java
import java.io.IOException;
import java.nio.file.Path;

@FunctionalInterface
interface IoLoader<T> {
    T load(Path path) throws IOException;
}

final class IoExecutor {
    static <T> T loadOne(
        Path path,
        IoLoader<T> loader
    ) throws IOException {
        return loader.load(path);
    }
}
~~~

Another choice is **turning expected errors into data**, such as `Result<T, LoadError>`. What matters is **never arbitrarily catching `Exception` and returning null** just to force callback compatibility with `Function`.

### Do Not Use `RuntimeException` to Mask Every Difference

~~~java
Function<String, String> adapter = path -> {
    try {
        return Reading.loadFromFile(path);
    } catch (IOException ex) {
        throw new java.io.UncheckedIOException(ex);
    }
};
~~~

An adapter may fit an **API designed around unchecked exceptions**, yet it still changes the error-handling contract. Callers need to know `UncheckedIOException` may occur. Depending on the problem, a `Result` carrying typed error details may be more appropriate.

## 20. Modeling Business Errors Before Creating and Persisting Objects

A pipeline can fail during **validation** or **pricing** before persistence should run. Treating every step as `Function<A,B>` and throwing exceptions for all cases can make it hard for callers to distinguish valid input rejections from infrastructure errors.

In Java 17, `sealed interface` and records can be used:

~~~java
sealed interface ParseLine
    permits ParseLine.Valid, ParseLine.Invalid {

    record Valid(AcceptedLine value) implements ParseLine {}
    record Invalid(String code, String message)
        implements ParseLine {}
}
~~~

Validation function:

~~~java
import java.util.Objects;

static ParseLine validateLine(RawLine raw) {
    if (raw == null || raw.sku() == null ||
        raw.sku().isBlank()) {
        return new ParseLine.Invalid(
            "INVALID_SKU", "SKU must not be blank"
        );
    }

    if (raw.quantity() <= 0 || raw.unitPriceCents() < 0L) {
        return new ParseLine.Invalid(
            "INVALID_PRICE_OR_QUANTITY",
            "Quantity must be positive and price non-negative"
        );
    }

    return new ParseLine.Valid(
        new AcceptedLine(
            raw.sku().trim(),
            raw.quantity(),
            raw.unitPriceCents()
        )
    );
}
~~~

Then, in the orchestration layer:

~~~java
ParseLine parsed = validateLine(raw);

if (parsed instanceof ParseLine.Invalid error) {
    return "Rejected: " + error.code();
}

ParseLine.Valid valid = (ParseLine.Valid) parsed;
AcceptedLine line = valid.value();

// Only after validation succeeds do pricing and persistence proceed.
~~~

The `return` statements here illustrate one branch inside an orchestration **method returning `String`**, not standalone top-level statements. In real code, place them in a properly signed method and continue the success branch.

The key point is not “mandating `Result` for every check.” The key point is that the **data-creation – validation – effect sequence** must expose business state accurately, and a failed callback must never let the system silently proceed to persistence.

## 21. Functional Core, Imperative Shell: Placing Both Styles Properly

**Functional core / imperative shell** is a way of structuring a system:

- **Calculation core:** functions taking data and returning new data, with little or no side effects.
- **Coordinating shell:** reading/writing databases, calling APIs, fetching time, mandatory logging, managing transactions and retries.

For the checkout example:

~~~text
                       IMPERATIVE SHELL
                  ┌─────────────────────────┐
                  │ read request / data      │
                  │ fetch config snapshot    │
                  └────────────┬────────────┘
                               │ RawLine
                               ▼
                       FUNCTIONAL CORE
                  ┌─────────────────────────┐
                  │ validate                │
                  │ calculate (pricing)     │
                  │ build command/result    │
                  └────────────┬────────────┘
                               │ CheckoutDecision
                               ▼
                       IMPERATIVE SHELL
                  ┌─────────────────────────┐
                  │ persist / transaction   │
                  │ publish / log / retry   │
                  └─────────────────────────┘
~~~

A pure core can return a **data-represented command** rather than writing to the database directly:

~~~java
record SaveLineCommand(
    String sku,
    long totalCents
) {}

record CheckoutDecision(
    Receipt receipt,
    SaveLineCommand command
) {}

static CheckoutDecision decide(
    AcceptedLine line,
    PricingPolicy policy
) {
    long total = policy.priceCents(line);
    if (total < 0L) {
        throw new IllegalArgumentException("negative total");
    }

    return new CheckoutDecision(
        new Receipt(line.sku(), total, "PENDING"),
        new SaveLineCommand(line.sku(), total)
    );
}
~~~

`decide` does not call a repository, making it easy to test from inputs/`PricingPolicy`. Yet the `"PENDING"` status is still **a decision/intent**, not proof of successful persistence. The outer shell executes `SaveLineCommand` and records/returns the saved state once evidenced.

This is a strong combination of OOP and FP: **classes/interfaces hold system structure and dependency lifecycles**, while **pure functions keep domain logic easy to reason about**. You do not need to delete all objects to practice functional programming.

## 22. Do Not Equate Purity with Avoiding Objects

A function using records can still be pure:

~~~java
record Money(long cents) {}

static Money add(Money left, Money right) {
    return new Money(
        Math.addExact(left.cents(), right.cents())
    );
}
~~~

Provided both inputs do not change and addition stays within representable bounds, `add` returns a deterministic new value. It neither modifies old `Money` instances nor reads the environment.

Conversely, a lambda can still be impure:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

AtomicInteger sequence = new AtomicInteger();
Supplier<Integer> nextId = sequence::incrementAndGet;
~~~

`nextId.get()` returns different results across calls and mutates shared state. **Lambdas are syntax and a mechanism for passing behavior**, not proof that behavior is side-effect-free.

### Responsibility-Based View

| Component | Priority responsibility |
| --- | --- |
| Domain record | Describe values, component names, and invariants |
| Pure function | Transform data, compute rules, create decisions |
| Interface/factory | Abstract providing dependencies/products |
| Template/pipeline | Maintain step order and boundaries |
| Repository/client/adapter | Execute I/O and manage technical failures |
| Composition root | Choose implementations, configure lifecycles |

This is not a mandatory class diagram for every small app, but a tool for **separating where behavior is managed from where data is computed**.

## 23. From Template Method to Callbacks: Safe Refactoring Sequence

A replacement should proceed in small steps to preserve behavior:

1. **List the invariant algorithm:** e.g., `validate → price → persist → finish`.
2. **Find all overridden hooks:** which hooks only compute, which mutate state, which perform I/O?
3. **Document type and error contracts:** inputs, outputs, exceptions, nulls, visibility, preconditions/postconditions.
4. **Pick the minimal variation points:** you may only need to inject `PricingPolicy` rather than injecting `validate`.
5. **Turn each pure hook into a named function or interface:** keep inputs/outputs explicit.
6. **Keep coordination fixed:** if `persist` must run before `finish`, do not let callbacks decide that order.
7. **Establish state and resource boundaries:** which object owns fields from the old subclass; what do new closures capture?
8. **Compare observable behavior:** results, exceptions, logs, I/O counts, callback order, locks, lifecycles.
9. **Gradually switch dependency wiring:** configure from subclass to function/strategy at the composition root.
10. **Delete the old hierarchy only when API consumers no longer depend on the old contract.**

Transformation diagram:

~~~text
Before
  AbstractTemplate.execute()
     ├── protected validate()
     ├── subclass.price()
     ├── subclass.persist()
     └── protected finish()

After
  CheckoutService.execute()
     ├── fixed validate
     ├── PricingPolicy.priceCents(line)
     ├── Repository.save(result)
     └── create Receipt
~~~

The goal is not creating a lambda list as long as the number of overridden methods. The goal is **preserving critical invariants and making varying dependencies visible via types**.

## 24. Concurrency, Synchronization, and Callback Lifetime

When a factory or pipeline is used across multiple threads, check **who owns the state**, not merely whether an interface accepts lambdas.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> events = new ArrayList<>();
Consumer<String> collectEvent = events::add;
~~~

This callback is **not thread-safe** if multiple threads concurrently call `accept` and mutate `ArrayList`. Switching from a subclass to a lambda does not add synchronization. Used inside a single sequential call, it may be fine; shared across requests, it requires another solution.

### Three Common Scopes

| Scope | Example | Risks / notes |
| --- | --- | --- |
| Per call | `new ArrayList<>()` inside one request | Easier state isolation; prevent references escaping scope |
| Per service instance | Field `private final Repository repo` | Shared when threads call the same service; repository needs proper contract |
| System-wide | Static cache, mutable singleton policy | Requires contention design, cache invalidation, shutdown |

Choosing between a **singleton service** and a **per-request service** belongs to **dependency lifecycle**, not lambda syntax or `Supplier` itself.

### Changing `this` in a Lock Can Break Behavior

~~~java
class CounterOwner {
    private int count = 0;

    Runnable asLambda() {
        return () -> {
            synchronized (this) {
                count++;
            }
        };
    }

    Runnable asAnonymous() {
        return new Runnable() {
            @Override
            public void run() {
                synchronized (this) {
                    count++;
                }
            }
        };
    }
}
~~~

In the lambda, `this` is **`CounterOwner`**. In the anonymous class, `this` is the **anonymous `Runnable` object**. Different monitors mean mechanical substitution can break the assumption that “all updates to `count` share the same lock.”

A clearer approach is defining `private final Object lock = new Object()` in the owner, and having all paths accessing `count` use that same lock. When refactoring from Template Method/anonymous classes to callbacks, **re-verify `this` and `super` receivers**, not just method signatures.

### Parallel Stream Boundaries

~~~java
import java.util.List;

List<AcceptedLine> lines = List.of(
    new AcceptedLine("A", 2, 100L),
    new AcceptedLine("B", 3, 200L)
);

List<Long> amounts = lines.parallelStream()
    .map(line -> Math.multiplyExact(
        (long) line.quantity(),
        line.unitPriceCents()
    ))
    .toList();
~~~

`map` here only computes values without mutating shared objects; this is far better than a callback appending to an external mutable list. Still, not every factory should be called in `parallelStream()`: if it allocates non-thread-safe resources, reads unsynchronized state, or calls rate-limited APIs, **parallelization is an independent design decision**.

## 25. Testing Factories and Pipelines Without Fake Subclasses

A practical advantage of higher-order functions is **concise test doubles**. We can substitute a factory with a fixed callback and count invocations:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

class NoticeApplicationTest {
    static void run() {
        AtomicInteger calls = new AtomicInteger();

        NoticeApplication app = new NoticeApplication(message -> {
            calls.incrementAndGet();
            return new SmsNotice("FAKE:" + message);
        });

        String result = app.preview("hello");

        if (!"SMS: FAKE:hello".equals(result)) {
            throw new AssertionError("unexpected preview");
        }
        if (calls.get() != 1) {
            throw new AssertionError("factory must run once");
        }
    }
}
~~~

This test verifies **the output and how many times the factory ran**. No `FakeNoticeCreator` class is needed just for the test case.

### Testing Template Method Ordering via Event Trace

With the pipeline from section 11:

~~~java
import java.util.ArrayList;
import java.util.List;

class CheckoutPipelineTest {
    static void run() {
        List<String> trace = new ArrayList<>();

        CheckoutPipeline pipeline = new CheckoutPipeline(
            raw -> {
                trace.add("validate");
                return new AcceptedLine(
                    raw.sku(), raw.quantity(), raw.unitPriceCents()
                );
            },
            line -> {
                trace.add("price");
                return new PricedLine(
                    line.sku(), line.quantity(), 400L
                );
            },
            priced -> trace.add("persist"),
            priced -> {
                trace.add("finish");
                return new Receipt(
                    priced.sku(), priced.lineTotalCents(), "OK"
                );
            }
        );

        Receipt receipt = pipeline.execute(
            new RawLine("A", 2, 200L)
        );

        if (!trace.equals(List.of(
            "validate", "price", "persist", "finish"
        ))) {
            throw new AssertionError("wrong step order: " + trace);
        }

        if (receipt.totalCents() != 400L) {
            throw new AssertionError("wrong amount");
        }
    }
}
~~~

`trace` is intentionally mutable state **strictly inside a sequential test** to observe callback ordering. In production code, never rely on a shared mutable list to decide prices or synchronize transactions.

### Testing That Errors Prevent Calling the Persistence Step

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

AtomicBoolean saved = new AtomicBoolean(false);

CheckoutPipeline pipeline = new CheckoutPipeline(
    raw -> {
        throw new IllegalArgumentException("bad input");
    },
    accepted -> {
        throw new AssertionError("price must not run");
    },
    priced -> saved.set(true),
    priced -> {
        throw new AssertionError("finish must not run");
    }
);

try {
    pipeline.execute(new RawLine("", 0, -1));
    throw new AssertionError("validation should fail");
} catch (IllegalArgumentException expected) {
    // Expected branch.
}

if (saved.get()) {
    throw new AssertionError("persist must not run");
}
~~~

This is an **observable behavior test**: when validation fails, persistence is not called. With real transactions, you also need to test what was committed if the repository fails and whether rollback is required.

### Testing Purity of Pricing Calculations

With the same `AcceptedLine` and pure `PricingPolicy`:

~~~java
AcceptedLine line = new AcceptedLine("A", 3, 700L);

long first = regular.priceCents(line);
long second = regular.priceCents(line);

if (first != second) {
    throw new AssertionError("pricing is not deterministic");
}
~~~

This test is a simple necessary check, not a general proof of purity: a function reading a clock might coincidentally return the same result twice. In design, verify **dependency sources and side effects**, not just two sample outputs.

## 26. Performance Trade-offs: Classes, Lambdas, Allocation, and Dynamic Dispatch

A lambda may look shorter than a subclass, yet **fewer lines of code is not proof of better performance**.

Practical factors:

- **Dynamic dispatch:** calling methods on an interface/class or via `Function.apply` can be JIT-inlined depending on context.
- **Lambda objects:** the runtime may cache non-capturing lambdas; do not depend on specific identity or allocation counts.
- **Closures:** a capturing lambda holds a **reference** to captured objects, potentially extending object or resource lifetimes.
- **Product allocation:** a factory creating many objects consumes memory regardless of whether invoked via override or `Supplier`.
- **Boxing:** `Function<Integer,Integer>` crosses a wrapper boundary, whereas `IntUnaryOperator` has a primitive signature.
- **I/O:** database queries or network calls usually dominate callback invocation overhead.
- **Pipeline optimization:** creating many intermediate objects can differ from primitive streams or direct folding.

Example:

~~~java
import java.util.function.IntUnaryOperator;
import java.util.function.Function;

IntUnaryOperator doublePrimitive = x -> x * 2;
Function<Integer, Integer> doubleBoxed = x -> x * 2;
~~~

Both callbacks have the same mathematical meaning, yet **different signatures**: `applyAsInt(int)` needs no wrappers at call boundaries, while `apply(Integer)` accepts/returns reference types. The JVM can optimize many cases; to decide for a hot loop, use a benchmark like JMH with **warmup, consumed results, representative data, and GC metrics**.

### Avoid Creating a New Factory per Element When Unnecessary

~~~java
// May allocate a new coordinating object per element:
var results = lines.stream()
    .map(line -> new QuoteCalculator(regular).quote(line))
    .toList();
~~~

If `QuoteCalculator` holds no per-element state, assemble one instance beforehand:

~~~java
QuoteCalculator calculator = new QuoteCalculator(regular);

var results = lines.stream()
    .map(calculator::quote)
    .toList();
~~~

This makes the **dependency lifecycle clearer**. Still, do not guess exact performance differences without measuring: JIT may eliminate some allocations. Good decisions start with **semantics: does each element truly need a new instance?**

## 27. Choose Patterns by Need Rather Than “School of Thought”

| Situation | Initial recommendation | Reason |
| --- | --- | --- |
| Need clear names for object creation/validation | Static factory method | `of`, `from`, `create` reveal policy |
| Existing framework/hierarchy uses overrides with lifecycles | Keep Template Method or Factory Method | Avoid breaking established inheritance contracts |
| Small, variable computation step | `Function`/`UnaryOperator` or named SAM interface | Reduces unnecessary subclasses |
| Need on-demand object creation per request | `Supplier<T>` with lifecycle contract | Caller controls when factory is invoked |
| Policy used across places with clear domain name | Strategy interface, able to accept lambdas | Decouples rules from coordinator |
| Multiple products must form a compatible family | Named Abstract Factory | Preserves cross-product invariants |
| Stable multi-step skeleton with a few variable hooks | Template Method or fixed pipeline + callbacks | Protects step order and pre/post conditions |
| Wrapping instrumentation/logging/retry behavior | Decorator / higher-order wrapper | Reuses surrounding logic; manages effects |
| Multiple operations and object lifecycle state | Named class and rich interface | Single lambda cannot convey full contract |
| Pure computation with complex I/O | Functional core / imperative shell | Separates easy-to-reason logic from orchestration |

You do not have to pick **only one** solution. For instance, an object-oriented service can accept a `PricingPolicy` as a lambda, use records for data, compose pure functions to compute prices, and call a repository interface inside an explicitly managed transaction.

## 28. Common Mistakes

| Misunderstanding / practice | Problem | Better approach |
| --- | --- | --- |
| “Factory Method just means a static method named `create`.” | Confuses method naming with inheritance pattern | Distinguish static factory from Factory Method pattern |
| Using `Supplier<T>` and assuming it always creates new objects | Supplier can return a shared object | Specify lifecycle explicitly in contract |
| Turning every factory into `Function<Object,Object>` | Loses types and semantics | Use specific generics or domain interfaces |
| Splitting an Abstract Factory into unrelated lambdas | Incompatible products can be mixed | Keep a unified family contract |
| Moving Template Method to callbacks but dropping validation | Breaks algorithm invariants | Keep mandatory steps inside coordinating core |
| Letting callers freely reorder persist/finish | Can break transactions and logs | Fix ordering; expose only permitted steps |
| Assuming lambdas are pure because there is no subclass | Closures can mutate state or perform I/O | Classify pure callbacks vs. effectful callbacks |
| Replacing anonymous class with lambda without checking `this` | Changes receiver/monitor | Inspect scope of `this` and `super` |
| `Supplier` creates resources with no close policy | Leaks connections/files/sockets | Define ownership and `try-with-resources` |
| Forcing checked exceptions into `Function` by returning null | Loses errors and contract | Use SAM with `throws` or `Result` |
| Wrapping every function with a logger inside computation pipeline | Effect order and counts become obscure | Coordinate logging at clear boundaries |
| Capturing mutable `ArrayList` in parallel stream | Race condition | Pure computation or proper contract collector |
| Wiring a new factory on every call unnecessarily | Confusing lifecycle, potential extra work | Choose scope based on requirements |
| Believing DI interface automatically guarantees thread safety | Shared dependencies may be mutable | Define concurrency contracts |
| Creating too many config callbacks for short flows | Hard to locate decision points | Prefer clearer method names and simpler structure |
| Overusing inheritance for tiny variants | Subclass explosion | Use composition where fitting |
| Removing all inheritance just for FP | Loses useful extension/lifecycle contracts | Evaluate trade-offs, migrate incrementally |
| Testing only return values and not I/O | Refactor alters effect order/counts | Add test doubles and event traces |

**Common root cause of these mistakes:** choosing a tool before defining the **contracts that must be preserved**. Type signatures catch many errors, yet do not automatically enforce concurrency policies, transactions, idempotency, or arithmetic correctness.

## 29. Practice Exercises

Write **Java 17**, describe input/output types, predict behavior before running, and distinguish **value results** from **observable side effects**. No extra frameworks are needed for the basic exercises.

### Exercise 1 — Distinguish Three Factory Forms

Given three designs:

1. `UserId.of(String)` normalizes input.
2. `abstract Creator.create()` is overridden in each subclass.
3. `UiFamily` creates both buttons and dialogs.

Classify **static factory method**, **Factory Method pattern**, and **Abstract Factory**. Explain why sharing the word “factory” does not imply the same behavior-substitution mechanism.

### Exercise 2 — From Factory Method to `Function`

Write an inheritance-based `NoticeCreator` creating `EmailNotice` and `SmsNotice`. Then replace it with `Function<String, ? extends Notice>` injected via constructor. Compare **rendered values**, number of classes required, and implementation selection sites.

### Exercise 3 — `Supplier` and Lifecycles

Write two `Supplier<Formatter>` instances: one returning a pre-created instance, one creating a fresh instance each time. Call `get()` twice and distinguish **value equality** from **object identity**. Describe a stateful formatter scenario where the two policies are not equivalent.

### Exercise 4 — Constructor Reference

Given `record Receipt(String id, long cents)`. Write `BiFunction<String,Long,Receipt>` using a constructor reference. Then create `Function<ReceiptConfig,Receipt>` with a named config record. Explain the advantage of avoiding multiple same-typed positional parameters.

### Exercise 5 — Template Method and Hooks

Write a base class `DocumentTemplate` with `final process(RawDocument)` calling `validate`, `render`, and `save` in order. Create two subclasses varying only `render`. Point out which step should remain fixed to protect invariants.

### Exercise 6 — Replacing Hooks with Higher-Order Functions

Convert `DocumentTemplate` from Exercise 5 into an object taking `Function<ValidatedDocument,RenderedDocument>` and `Consumer<RenderedDocument>`. Keep `validate` inside the object rather than letting callers skip it. Write a test verifying the order of the three steps.

### Exercise 7 — Composition and Ordering

Write two `UnaryOperator<String>` functions: `trim` and `addPrefix`. Compare `trim.andThen(addPrefix)` with `addPrefix.andThen(trim)` on strings with whitespace. Explain **associative composition that is not commutative** in a pure function model.

### Exercise 8 — Decorator with Controlled Effects

Build a `Function<T,R>` decorator recording successful results into a test list. Test when the original function throws: does the observer run? Then test when the observer throws: does the caller receive the computed result? Propose an error policy for mandatory logging.

### Exercise 9 — Checked Exceptions

Write a factory or loader reading data from a file, able to throw `IOException`. Explain why it cannot be assigned directly to `Function<Path,String>` without handling checked exceptions. Write `@FunctionalInterface IoLoader<T>` with `throws IOException` and an error-handling coordinator.

### Exercise 10 — State and `this`

Compare an anonymous-class `Runnable` with a lambda where both use `synchronized(this)` to update a field of the enclosing object. Identify which monitor is locked and why mechanical refactoring can break. Write a fixed version using a `private final Object lock` field.

### Exercise 11 — Pure Core and Imperative Shell

Using `RawLine`, `AcceptedLine`, `PricedLine`, and `Receipt`, design:

- A validation function returning valid data or typed errors.
- A pure pricing function taking `PricingPolicy`.
- A `SaveLineCommand` record describing save intent.
- A service executing the command via repository, handling transaction errors.

Identify which step has side effects and why a record representing “save intent” **does not prove commit succeeded**.

### Exercise 12 — Testing Without Fake Subclasses

Write `NoticeApplication` accepting a factory callback. Create a fake lambda incrementing a counter and returning a `Notice` with a test prefix. Verify the output and that the factory ran exactly once during one `preview` call. Contrast with creating a fake subclass of `NoticeCreator`.

### Exercise 13 — Combining Multiple Policies

Suppose a system has three pricing methods, two persistence targets, and two report formats. Compare:

- Creating subclasses for every combination.
- Using Template Method with one internal Strategy.
- Using a coordinating object injected with `PricingPolicy`, `Repository`, and `Formatter`.

Evaluate combination count, lifecycle responsibilities, and invariant protection; **do not choose solely by minimal Java line count**.

### Exercise 14 — Upgrading to Parallel Execution

Given a pure pricing pipeline over `List<AcceptedLine>`. Use `parallelStream().map(...).toList()` and explain when the result is safe. Then replace the pricing callback with one appending to a shared `ArrayList`. Point out the race condition and propose separating persistence from parallel mapping.

## 30. Checklist for Replacing OOP Patterns with Higher-Order Functions

Before refactoring:

1. **What is the exact original pattern?** Static factory, Factory Method, Abstract Factory, Template Method, or Strategy?
2. **Where is the variation point?** Object creation, rule calculation, formatting, persistence, or error handling?
3. **What invariants does the algorithm skeleton have?** Which steps must run in exact order, and which cannot be skipped?
4. **Can the variation point be expressed by a single SAM?** If multiple behaviors/state are needed, a class or named interface may be clearer.
5. **Are inputs/outputs clearly named and typed?** Avoid `Object`, vague tuples, or unnecessary casts.
6. **Who owns object lifecycles?** Does the Supplier create fresh instances, return shared ones, manage a cache, or open resources?
7. **Are callbacks pure?** Reading clocks, mutable state, I/O, or exceptions can alter behavior.
8. **Do `this`/`super` contracts change?** Especially synchronization locks and enclosing-class state.
9. **Are there checked exceptions to preserve?** Choose suitable interfaces/errors instead of hiding failures.
10. **Could it run in parallel?** Avoid sharing accumulators or non-thread-safe dependencies.
11. **Can success and expected failures be distinguished?** Consider `Result`/`Optional`/exceptions per responsibility.
12. **Which layer performs I/O?** Separate pure decisions from transaction commits clearly.
13. **Do behavioral tests exist?** Covering results, hook order, factory call counts, exceptions, logs, and persistence.
14. **Must API compatibility be preserved?** Changing base classes or protected methods can impact library extenders.
15. **Has real performance been measured?** Do not assert lambdas/subclasses are always faster than each other.

## 31. Key Takeaways

**Factory Method and Template Method use inheritance to create extension points; higher-order functions allow passing behavior as values and composing at dependency-wiring sites.** `Supplier<T>` suits zero-argument factories, while `Function<A,R>` and `BiFunction<A,B,R>` fit when products depend on input data. A named SAM interface enables passing behavior via lambdas while retaining domain semantics.

**Template Method** controls a multi-step algorithm and delegates specific hooks to subclasses. **Callback pipelines** can preserve the same ordering via a coordinating object/function, yet are only safe when **invariants, error boundaries, and effects** remain protected. When multiple products belong to one family, **Abstract Factory with a consistency contract** still holds an advantage; when objects carry state, lifecycles, and multiple behaviors, **named classes** exist for good reason.

In **Functional Programming**, the goal is not turning every class into a lambda. The goal is **bringing dependencies and policies into the open**, keeping pure calculations where value-based reasoning works, isolating mutable state and I/O at explicit boundaries, and using OOP for abstraction/lifecycle management where it genuinely helps. Good design combines both styles: **records for data, pure functions for rules, interfaces for dependencies, and services orchestrating side effects**—making Java code easier to test, extend, and maintain.
