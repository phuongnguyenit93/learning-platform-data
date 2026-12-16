# When Do You Need a Context Type or an External Functional Library?

A functional-style Java program can start very simply: pure functions, immutable `record`s, `Function`/`Predicate`, `Stream`, `Optional`, and `java.util.concurrent` classes. Yet as business flows grow, code may accumulate nested conditionals, errors threaded through layers of functions, configuration passed across tiers, or side effects needing controlled coordination. At that point, teams face a decision:

> **Stick with standard Java, build a small system-specific context type, or adopt an external functional programming library?**

This is not a contest to see who can write the most monads. Every context type and library introduces **a contract, a mental model, and an operational cost**. A good choice makes business rules clearer, represents failures accurately, and simplifies frequent compositions — without forcing maintainers to learn a whole foreign language just to read an API call.

This lesson belongs to the **Design Evaluation** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module scope covers functional thinking at the language-model level: pure functions, immutability, higher-order functions, composition, recursion, lazy evaluation, reasoning about side effects, and Functor/Monad concepts. Accordingly, this lesson focuses on **design decision criteria**, without assuming every Java project should convert wholesale to an FP framework.

Standalone examples are written for **Java 17** using standard JDK APIs. External library names are cited only to categorize options and discuss trade-offs, without assuming specific APIs or versions are immutable; before adopting any library, teams must check documentation, compatibility, and support policies for the actual version used.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what a **context** is and why `Optional<T>`, `Result<T,E>`, `CompletableFuture<T>`, or `Reader<Env,T>` is more than “just a wrapper”.
- Distinguish **missing values**, **typed failures**, **error accumulation**, **environment dependencies**, **explicit state**, **deferred effects**, **asynchrony**, and **multi-element streams**.
- Inspect a business flow and pick the **simplest sufficiently expressive** modeling type.
- Recognize when standard Java's `Optional`, exceptions, `CompletableFuture`, and `Stream` are already enough.
- Design a minimal `Result<T,E>` with accurate `map` and `flatMap` semantics.
- Explain why **fail-fast** differs from **error-accumulating validation**.
- Pass environments explicitly rather than hiding dependencies in singletons or globals.
- Distinguish **describing a side effect** from **executing a side effect**, and understand the limits of plain `Supplier`.
- Evaluate external libraries on **capabilities, interoperability, correctness, maintenance, complexity, licensing, testing, performance, and operations**.
- Plan incremental adoption, contain library type leakage, and define exit criteria.

**Success criterion:** pick a context type or library for a concrete case study with clear rationale, error contracts, and a test plan — never merely “use Monad because FP”.

## 2. What Is a “Context”?

A plain pure function is typically written:

\[
f:A\rightarrow B
\]

For example, `calculateSubtotal: OrderLine -> Money`. Yet many real functions do not simply return a bare `B`. They might:

- **Have no value:** `Optional<B>`.
- **Succeed or fail:** `Result<B,E>`.
- **Not be finished yet:** `CompletableFuture<B>`.
- **Produce many values:** `Stream<B>`.
- **Depend on an environment:** `Environment -> B`.
- **Carry updated state:** `State<S,B>` under an explicit model.
- **Represent a runnable action for later:** an effect/IO type.

We can write roughly:

\[
f:A\rightarrow F<B>
\]

where `F` expresses **an additional rule surrounding the outcome**: missingness, failure, deferred computation, state, etc.

### Not All Wrappers Share the Same Meaning

| Type / shape | What the caller must understand |
| --- | --- |
| `Optional<Customer>` | Customer present or absent |
| `Result<Customer,LookupError>` | Customer or a modeled failure |
| `CompletableFuture<Customer>` | Result completing later or failing asynchronously |
| `Stream<Customer>` | A sequence of elements processed in a pipeline |
| `Function<Config,Customer>` | Must supply configuration when computing the value |
| `State<Inventory,Receipt>` | Returns a value paired with next state by convention |

The crux is **the contract of combination operations**. On `Optional`, `flatMap` propagates absence. On `Result`, `flatMap` propagates failure. On `Future`, combination respects completion timing and async failures. You cannot swap these types casually merely because they share a method named `map`.

## 3. Four Questions Before Adding an Abstraction

Before creating `Result`, `Reader`, `State`, or pulling in an external library, answer:

1. **What is the recurring problem?** Are dozens of methods repeating error propagation, sharing one retry scheme, or is there just one long function?
2. **Are semantics consistent?** Is “missing data” genuinely normal across every call site? Which errors are retryable?
3. **How much does standard Java already solve?** `Optional`, records, sealed types, exceptions, `Stream`, `CompletableFuture`, `try-with-resources`?
4. **Who must understand and operate the abstraction?** The team, newcomers, library consumers, observability tools, and Java version?

An abstraction pays off when it lowers **system-wide cognitive load**, not merely when it shortens one expression.

### Signs Worth Considering One

- Dozens of methods repeat `if (error != null) return error;`.
- Parse, validation, permission, and timeout errors are all collapsed into `null` or untyped `RuntimeException`s.
- Config, clock, and user context are read implicitly from hard-to-test singletons.
- Many similar workflows need the same composition strategy and law tests.
- The team genuinely needs cancellation, backpressure, or cross-task resource safety.

### Signs You Do Not Need One Yet

- A small program with two pure calculation steps.
- A single potentially absent value already well expressed by `Optional`.
- Simple sequential I/O clearly handled with `try-with-resources` and typed exceptions.
- No cross-cutting need to compose the new type in many places.
- The team lacks capacity to maintain or test the proposed abstraction.

## 4. What Does Standard Java 17 Already Provide?

| Need | JDK tool | Strengths | Limits to understand |
| --- | --- | --- | --- |
| Immutable value data | `record`, `List.copyOf` | Less boilerplate, value equality | Records do not guarantee deep immutability |
| One of several states | `sealed interface` + records | Explicit state types, compiler checks | Must write composition methods yourself |
| Potentially missing value | `Optional<T>` | `map`, `flatMap`, `orElseGet` | Does not explain why value is missing |
| Element sequences | `Stream<T>` / primitive streams | `map`, `filter`, `collect` | Single-use; not a collection |
| Higher-order functions | `Function`, `Predicate`, `Consumer` | Basic composition | Lacks domain semantics and typed errors |
| Future results | `CompletableFuture<T>` | Async composition, errors, executors | Cancellation does not auto-stop underlying I/O |
| Protocol-level reactive streams | `java.util.concurrent.Flow` | Publisher/subscriber concepts | Low-level API, few convenience operators |
| Synchronous resource safety | `AutoCloseable`, `try-with-resources` | Closes resources on all paths | Does not model async lifecycles |
| Injected time | `Clock`, `Instant` | Deterministic testing | Callers must still pass values properly |

**You do not need a single uniform style across an entire project.** A service can use `Optional` in repositories, sealed errors at domain boundaries, `CompletableFuture` in one async client, and standard Java loops elsewhere.

## 5. Use `Optional<T>` When Absence Is a Valid Outcome

Suppose a user has not set a nickname. That is not an error:

~~~java
import java.util.Optional;

record Profile(String userId, Optional<String> nickname) {}

static String displayNickname(Profile profile) {
    return profile.nickname()
        .filter(name -> !name.isBlank())
        .orElse("No nickname set");
}
~~~

`Optional` fits because **having no nickname is a normal business state**, and callers only care about presence vs. absence.

### Cases That Should Not Be Forced into `Optional`

~~~java
Optional<Customer> findCustomer(String id);
~~~

Returning empty when the **ID does not exist** makes sense. Returning empty on a **database timeout** or **corrupted row** leaves callers unable to distinguish:

~~~text
Record absent  ≠  DB unreachable  ≠  Malformed record
~~~

Infrastructure failures should propagate via exceptions or explicit error types per contract. `Result<Optional<Customer>, LookupError>` can express both dimensions:

- `Ok(Optional.of(customer))`: found.
- `Ok(Optional.empty())`: query succeeded, no match.
- `Err(error)`: query could not execute per contract.

However, nested wrappers add complexity. If callers do not need structured failure inspection, `Optional<Customer>` paired with documented infrastructure exceptions can be **simpler and still accurate**.

### `orElse` vs. `orElseGet`

~~~java
Optional<String> maybeName = Optional.of("An");

String a = maybeName.orElse(expensiveFallback());
String b = maybeName.orElseGet(
    () -> expensiveFallback()
);
~~~

`expensiveFallback` is an illustrative caller-supplied function. The argument to `orElse` evaluates **before the call**, even when the `Optional` has a value; `orElseGet` calls the supplier only when empty. When the fallback does I/O, heavy computation, or side effects, this distinction is critical.

## 6. When You Need Typed Errors: `Result<T,E>` or `Either<E,T>`

A workflow may distinguish expected business failures:

~~~text
parse amount    → InvalidNumber
validate amount → NegativeAmount
check policy    → NotEligible
reserve item    → OutOfStock
~~~

Instead of throwing generic exceptions and hoping callers parse error message strings, return **one of two cases**:

\[
Result<T,E> = Ok(T)\;|\;Err(E)
\]

Conceptually, `Either<Left,Right>` is also a sum type; many libraries treat right as success and left as failure by convention. **That is an API convention**, not a mandatory mathematical truth.

### `map` and `flatMap` Contracts

| Input | `map(f)` | `flatMap(g)` |
| --- | --- | --- |
| `Ok(x)` | `Ok(f(x))` | `g(x)`, where `g` returns `Result` |
| `Err(e)` | `Err(e)` | `Err(e)` |

`flatMap` helps when the next step **can fail**, avoiding nested `Result<Result<T,E>,E>`.

Add `Result` only when it genuinely improves how callers interpret errors or chain multiple failable steps. If a project has one clear exception boundary, building a full `Result` hierarchy may bring little value.

## 7. Minimal `Result<T,E>` in Java 17

Java 17 lets `sealed interface` and `record` model a sum type cleanly. Define `map`/`flatMap` on both variants to spare callers repeated state checks:

~~~java
import java.util.Objects;
import java.util.function.Function;

sealed interface Result<T, E>
    permits Result.Ok, Result.Err {

    <U> Result<U, E> map(
        Function<? super T, ? extends U> f
    );

    <U> Result<U, E> flatMap(
        Function<? super T, ? extends Result<U, E>> f
    );

    record Ok<T, E>(T value) implements Result<T, E> {
        public Ok {
            Objects.requireNonNull(value, "value");
        }

        public <U> Result<U, E> map(
            Function<? super T, ? extends U> f
        ) {
            Objects.requireNonNull(f, "mapper");
            return new Ok<>(
                Objects.requireNonNull(f.apply(value), "mapped value")
            );
        }

        public <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> f
        ) {
            Objects.requireNonNull(f, "mapper");
            return Objects.requireNonNull(
                f.apply(value), "mapped result"
            );
        }
    }

    record Err<T, E>(E error) implements Result<T, E> {
        public Err {
            Objects.requireNonNull(error, "error");
        }

        public <U> Result<U, E> map(
            Function<? super T, ? extends U> f
        ) {
            Objects.requireNonNull(f, "mapper");
            return new Err<>(error);
        }

        public <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> f
        ) {
            Objects.requireNonNull(f, "mapper");
            return new Err<>(error);
        }
    }
}
~~~

Both records reject `null`. This is a **deliberate design decision**: `Ok(null)` is not valid. If a domain allows nullable success, model it explicitly or put `Optional` inside the success value.

### Why Forward Errors Without Calling the Mapper?

When the state is already `Err`, a step depending on a success value **cannot proceed**. Therefore `flatMap` skips the mapper and preserves the error. This is **fail-fast**, not error accumulation.

### Not Yet a Complete Production Library

This type lacks `mapError`, `fold` for handling both variants, conversions, serialization, cancellation, resource management, and multi-error collections. The aim is understanding **minimal semantic contracts**, not pasting toy code into every project as a DIY framework.

## 8. Composing `parse → validate → calculate` with `Result`

Simple input types:

~~~java
record InputError(String code, String message) {}

record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
    }
}
~~~

Failable transformation functions:

~~~java
static Result<Integer, InputError> parseQuantity(
    String text
) {
    if (text == null) {
        return new Result.Err<>(
            new InputError("REQUIRED", "quantity is missing")
        );
    }

    try {
        return new Result.Ok<>(
            Integer.parseInt(text.trim())
        );
    } catch (NumberFormatException ex) {
        return new Result.Err<>(
            new InputError("NOT_INTEGER", "quantity must be integer")
        );
    }
}

static Result<Quantity, InputError> requirePositive(
    int quantity
) {
    if (quantity <= 0) {
        return new Result.Err<>(
            new InputError("NOT_POSITIVE", "quantity must be positive")
        );
    }
    return new Result.Ok<>(new Quantity(quantity));
}

static Result<Long, InputError> calculateSubtotal(
    Quantity quantity,
    long priceCents
) {
    if (priceCents < 0) {
        return new Result.Err<>(
            new InputError("NEGATIVE_PRICE", "price must be nonnegative")
        );
    }
    try {
        return new Result.Ok<>(
            Math.multiplyExact(
                (long) quantity.value(), priceCents
            )
        );
    } catch (ArithmeticException ex) {
        return new Result.Err<>(
            new InputError("OVERFLOW", "subtotal exceeds long range")
        );
    }
}
~~~

Chaining the steps:

~~~java
static Result<Long, InputError> priceLine(
    String quantityText,
    long priceCents
) {
    return parseQuantity(quantityText)
        .flatMap(DesignExample::requirePositive)
        .flatMap(quantity ->
            calculateSubtotal(quantity, priceCents)
        );
}
~~~

`DesignExample` is an **illustrative enclosing class name** for these `static` methods. The chain preserves the **first failure** from parsing, validation, or pricing, skipping subsequent steps once an `Err` occurs.

| Input | Outcome per contract |
| --- | --- |
| `"2"` and `50_000L` cents | `Ok(100_000L)` |
| `"abc"` and `50_000L` | `Err(NOT_INTEGER)` |
| `"0"` and `50_000L` | `Err(NOT_POSITIVE)` |
| `"2"` and `-1L` | `Err(NEGATIVE_PRICE)` |
| `"2"` and `Long.MAX_VALUE` | `Err(OVERFLOW)` |

**Key observation:** `Result` makes errors easy to test, yet requires unifying `E` across steps with different error kinds. Large systems need a sealed error hierarchy, boundary mapping, or broad enough typed error schemas. Avoid collapsing every error into arbitrary `String`s just to please the type checker.

## 9. Fail-Fast Differs from Accumulating Errors: When Do You Need `Validation`?

A signup form may check three **independent** fields: email, age, and address. If all three are invalid, users usually expect to see **all three errors at once**. A fail-fast `Result.flatMap` chain reports only the first.

~~~text
Fail-fast:
  parse email fails ──► Err(email) ──► stop

Accumulating validation:
  validate email   ─┐
  validate age     ├──► Errors[email, age, address]
  validate address ┘
~~~

`Validation<T,E>` typically uses `Valid(T)` or `Invalid(NonEmptyList<E>)` with an Applicative-style independent combiner.

### Distinguish Sequential Dependency from Independent Checks

- **Dependent:** cannot compute final total before parsing quantity → fail-fast `flatMap` makes sense.
- **Independent:** email and address can both be checked from the raw form → accumulating both errors makes sense.
- **Hybrid:** parse each field accumulating field errors; once valid domain entities exist, run cross-field business rules.

Do not pick `Validation` to blindly accumulate every exception. DB timeouts or security failures typically require **halting immediately**, unlike user-fixable input errors.

## 10. Accumulating Independent Errors Without an External Library

Before adding a Validation library, standard Java handles simple forms cleanly:

~~~java
import java.util.ArrayList;
import java.util.List;

record FieldError(String field, String code) {}

record Registration(String email, int age, String address) {}

record RegistrationCheck(
    Registration value,
    List<FieldError> errors
) {
    RegistrationCheck {
        errors = List.copyOf(errors);
        if (value != null && !errors.isEmpty()) {
            throw new IllegalArgumentException(
                "successful validation cannot have errors"
            );
        }
        if (value == null && errors.isEmpty()) {
            throw new IllegalArgumentException(
                "failed validation must have errors"
            );
        }
    }
}

static RegistrationCheck validateRegistration(
    String email,
    int age,
    String address
) {
    List<FieldError> errors = new ArrayList<>();

    if (email == null || !email.contains("@")) {
        errors.add(new FieldError("email", "INVALID"));
    }
    if (age < 18) {
        errors.add(new FieldError("age", "TOO_YOUNG"));
    }
    if (address == null || address.isBlank()) {
        errors.add(new FieldError("address", "REQUIRED"));
    }

    if (!errors.isEmpty()) {
        return new RegistrationCheck(null, errors);
    }
    return new RegistrationCheck(
        new Registration(email, age, address),
        List.of()
    );
}
~~~

This is a **self-contained error-policy example**, not a full RFC email validator. It uses local `ArrayList` mutation to collect errors and returns an immutable copy, with zero shared state or I/O.

### When Do You Genuinely Need `Validation<T,E>`?

When many distinct models must:

- Combine independent checks under a uniform rule.
- Represent one or more **non-empty** errors on failure.
- Feed validated fields into multi-argument constructors.
- Reuse `map`, `ap`, `mapN`, or an accumulating `zip`.
- Run property tests verifying error-combination laws and ordering.

At that scale, a well-designed, tested `Validation` type — possibly from an external library — avoids sprawling `if` blocks, prevents dropped errors, and standardizes validation.

### Do Not Use “Error Lists” to Hide Unrecoverable Failures

If the system cannot fetch data due to an infrastructure outage, appending `FieldError("database","FAILED")` to a form **distorts semantics**: the user cannot fix that error. Categorize failures by who owns resolution, retryability, and transaction boundaries.

## 11. `Reader`: Turning Environment Dependencies into Inputs

A service may need `Clock`, discount thresholds, and display policies. Hard-to-test style:

~~~java
// Counterexample: threshold and clock hidden in global state.
static boolean eligible(Order order) {
    return order.totalCents() >= GlobalConfig.discountThreshold()
        && Instant.now().isBefore(GlobalConfig.campaignEndsAt());
}
~~~

`GlobalConfig` here illustrates a global dependency. Two calls with the same `order` can return different answers as global config or time changes.

### Start with Explicit Inputs Before Reaching for `Reader`

~~~java
import java.time.Instant;

record PricingConfig(
    long discountThresholdCents,
    Instant campaignEndsAt
) {}

record Order(long totalCents) {}

static boolean eligibleAt(
    Order order,
    PricingConfig config,
    Instant checkedAt
) {
    return order.totalCents() >=
            config.discountThresholdCents()
        && checkedAt.isBefore(config.campaignEndsAt());
}
~~~

This is a straightforward pure function. Most codebases **do not need** `Reader` just to avoid two parameters.

### When Many Steps Share an Environment

We can view `Reader<Env,A>` as:

\[
Reader<Env,A>\cong Env\rightarrow A
\]

In Java, the closest shape is `Function<Env,A>`:

~~~java
import java.util.function.Function;

record Environment(
    PricingConfig pricingConfig,
    Instant checkedAt
) {}

Function<Environment, Boolean> isEligibleFor(
    Order order
) {
    return env -> eligibleAt(
        order, env.pricingConfig(), env.checkedAt()
    );
}
~~~

**`Reader` does not imply side effects.** It represents **a computation awaiting an environment**; if the environment contains immutable values and accesses perform no I/O, the computation can be pure.

### When `Reader` Helps

- Many pure computations share one common environment.
- You want to compose steps without manually threading `env` through every layer.
- Tests or variants need to swap environments cleanly.
- You need localized configuration overrides for **one sub-branch** of computation.

### When `Reader` Adds Unnecessary Burden

- Only one or two dependencies exist; regular parameters are clearer.
- `Environment` becomes a “magic bag” holding every service, making real dependencies **harder to see**.
- `Reader` is used to wrap HTTP/DB I/O while claiming every function is pure.
- Service classes already handle this cleanly via simple constructor injection.

**Rule of thumb:** make dependencies explicit first. Introduce `Reader` only if **composing many environment-dependent computations** yields recurring value.

## 12. `State`: Explicit State Threading Is Not Secret Mutation

Consider a simple ID counter. Updating a global variable:

~~~java
// Counterexample: hidden state, concurrency risk.
static int nextId() {
    return ++GlobalCounter.current;
}
~~~

A pure approach takes the prior state and returns **the updated state alongside the value**:

\[
step:S\rightarrow (S,A)
\]

~~~java
record Step<S, A>(S nextState, A value) {}

static Step<Integer, String> allocateLabel(int nextNumber) {
    int following = Math.addExact(nextNumber, 1);
    return new Step<>(
        following,
        "item-" + nextNumber
    );
}
~~~

~~~java
Step<Integer, String> first = allocateLabel(10);
Step<Integer, String> second =
    allocateLabel(first.nextState());

System.out.println(first.value());       // item-10
System.out.println(second.value());      // item-11
System.out.println(second.nextState());  // 12
~~~

You do not need a generic `State<S,A>` monad when code only has a few steps like this.

### Conceptual State Monad

A `State<S,A>` represents:

\[
S\rightarrow (A,S)
\]

With `flatMap`, each step receives the updated state produced by the previous step, avoiding manual `nextState` plumbing across long chains.

### When Is It Useful?

- Simulating algorithms with many explicit state-transition steps.
- Parsers or generators threading cursor positions or PRNG seeds.
- Pure algorithms tracking forward state without mutable globals.
- Testing individual steps by `(value, nextState)` pairs.

### When Is It Unsuitable?

- Managing DB transactions or concurrent shared state: the State monad **does not replace transactions, locks, or atomic updates**.
- Single-variable state inside one simple method.
- Teams find `State.flatMap` chains harder to read than a local-variable loop.

**`State` models state threading, not thread safety.**

## 13. `Writer`: Returning Results Paired with Auxiliary Metadata

A calculation may also emit **descriptive metadata**: decision reasons, logic traces, or command lists for later execution.

~~~java
import java.util.List;

record DecisionTrace(String rule, String explanation) {}

record WithTrace<T>(
    T value,
    List<DecisionTrace> traces
) {
    WithTrace {
        traces = List.copyOf(traces);
    }
}

static WithTrace<Boolean> checkDiscount(
    long subtotalCents
) {
    boolean eligible = subtotalCents >= 100_000L;
    return new WithTrace<>(
        eligible,
        List.of(new DecisionTrace(
            "MINIMUM_SUBTOTAL",
            eligible ? "eligible" : "below threshold"
        ))
    );
}
~~~

Both result and traces are **immutable data**, without logging to files or console yet. A generic `Writer<W,A>` combines traces across steps using a lawful `W` combine operation.

### When Do You Need `Writer`?

- Many pure steps emit the same kind of trace or audit commands.
- Descriptions must accumulate in order under verified combination laws.
- You want to separate **decisions** from **sending audits/logs to infrastructure**.

### When Is It Unnecessary?

- One test needs a single explanation string.
- A plain `List<String>` is already clear.
- The need is **operational logging** requiring correlation IDs, sampling, masking, and structured log sinks — which belong in infrastructure rather than forced into `Writer`.

**A trace value is not a confirmed persisted log.** If traces contain sensitive data or reliable commands, the boundary still needs secure persistence/delivery.

## 14. `IO`/Effect: Describing an Action Differs from Running It

Consider:

~~~java
String text = Files.readString(path);
~~~

Calling this **executes I/O immediately** and can throw `IOException`. An `IO` type in some functional libraries models an action as a **value**, allowing composition, error handling, and execution at a chosen boundary.

### Simulating Deferral with `Supplier`

~~~java
import java.util.function.Supplier;

Supplier<String> deferredMessage = () -> {
    System.out.println("effect executed");
    return "hello";
};

// Lambda body has not run yet.
String first = deferredMessage.get();  // Prints once
String second = deferredMessage.get(); // Prints again
~~~

`Supplier` creates a **thunk**: work does not run until `get()` is called. However, **never mistake `Supplier<T>` for a full effect system**.

It lacks built-in support for:

- Lawful bracket-style resource management.
- Checked exceptions in `Supplier.get()`.
- Unified cancellation, retry, timeout, and concurrency semantics.
- Controlling repeated execution or memoization.
- Effect tracing under runtime policies.

### When `IO`/Effect Types Become Valuable

In apps juggling many async calls and resources, teams may want to express:

~~~text
Read configuration
   ↓
Acquire connection
   ↓
Read customer
   ↓
Validate domain
   ↓
Write result
   ↓
Release resource on success/failure/cancel
~~~

When many workflows require **uniform error/cancellation/resource-safety contracts** and composition throughout, a well-designed effect library brings more consistency than ad-hoc combinations of `Supplier`, `Future`, `try/finally`, and loose callbacks.

Still, the **learning curve and divergence from idiomatic Java** can be steep. A simple synchronous CRUD backend rarely needs a dedicated effect runtime.

## 15. `CompletableFuture<T>`: Asynchronous Result Context

In Java 17, many async needs already have a standard solution:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

static CompletableFuture<CustomerView> loadViewAsync(
    String customerId,
    CustomerClient client,
    Executor ioExecutor
) {
    return CompletableFuture
        .supplyAsync(
            () -> client.load(customerId),
            ioExecutor
        )
        .thenApply(CustomerView::fromCustomer);
}
~~~

This is an **API example**: `CustomerClient`/`CustomerView` are undefined application types in this snippet. It illustrates wrapping a **blocking call** onto a dedicated executor; `supplyAsync` **does not turn `client.load` into non-blocking I/O**.

### `thenApply` and `thenCompose`

~~~java
CompletableFuture<Customer> customerFuture =
    customerService.fetchAsync(id);

CompletableFuture<CustomerView> viewFuture =
    customerFuture.thenApply(CustomerView::fromCustomer);

CompletableFuture<OrderSummary> summaryFuture =
    customerFuture.thenCompose(
        customer -> orderService.summaryAsync(customer.id())
    );
~~~

Use `thenApply` when the mapper returns a plain value; use `thenCompose` when it returns **another future**, avoiding `CompletableFuture<CompletableFuture<T>>`.

### Error Contracts Are Mandatory

- Futures can complete normally or exceptionally.
- `join()` throws `CompletionException` on failure.
- `orTimeout(...)` completes the future with a timeout error **without guaranteeing the underlying I/O was cancelled**.
- `CompletableFuture.cancel(true)` does not automatically interrupt running tasks merely because `true` was passed.
- `thenApplyAsync`/`thenComposeAsync` need explicit executor and thread policies; otherwise tasks may run on default shared pools.

### When You Do Not Need a Reactive Library

If an app has a few isolated async calls, chains 2–3 steps, and does not process long streams with backpressure, `CompletableFuture` is often **completely sufficient**.

## 16. `Stream` and Reactive Streams Are Not the Same Concept

`Stream<T>` typically represents a multi-element data pipeline:

~~~java
long totalCents = items.stream()
    .filter(Item::eligible)
    .mapToLong(Item::payableCents)
    .sum();
~~~

Here `Item` is a domain record/interface with `eligible()` and `payableCents()`. The pipeline reads a local data source and returns once its terminal operation finishes.

Reactive libraries (such as **Project Reactor** and **RxJava**) model potentially asynchronous event streams with composition operators, execution schedulers, error signals, and — depending on the Publisher/Observable type — demand-driven flow control.

### Key Differences to Know

| Criterion | Java `Stream` | Reactive stream |
| --- | --- | --- |
| Typical source | Collection, array, generator | Publisher, events, async I/O, event streams |
| Consumption model | Terminal operation | Subscription / signals |
| Backpressure | No asynchronous backpressure protocol | Certain stream types support demand protocols |
| Time dimension | Usually runs when terminal is invoked | Can emit items over time |
| Cancellation | Closes Stream if resource-backed; no auto async cancel | Depends on subscription/cancellation API |
| Errors | Exceptions during processing | Error signals per stream type's protocol |

Do not claim **every Rx stream implements backpressure identically**: different abstractions have different demand strategies. Inspect the contract of the **specific `Publisher` type** and library version.

### When Reactive Libraries Make Sense

- Multiple sources emit items asynchronously over time.
- Asynchronous pipelines need transformation, merging, throttling, or demand control.
- Many concurrent I/O streams need bounded concurrency and deliberate backpressure.
- The application framework and infrastructure **already standardize on the reactive model**.

### When Reactive May Be Overkill

- A synchronous API receiving a request, querying a blocking DB once, and returning a DTO.
- The team lacks tooling/experience debugging subscriptions, schedulers, and hot/cold signals.
- Reactive is introduced just to replace `List.stream().map()` or a `CompletableFuture`.

**Choose by workload model, not out of desire for every method to return an exotic “context”.**

## 17. Resource Safety: Prioritize Closing Contracts First

A legitimate reason to consider an effect library is **managing resource lifecycles** across async boundaries and cancellation. Yet for simple synchronous I/O, Java already provides a robust mechanism:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static long countLines(Path path) throws IOException {
    try (var lines = Files.lines(path)) {
        return lines.count();
    }
}
~~~

`try-with-resources` guarantees `Stream<String>` from the file closes at scope exit, even on exceptions. In Java, not every `Stream` owns external resources, yet with `Files.lines`, closing the stream is critical.

### An Abstraction Does Not Replace a Resource Contract

If you wrap:

~~~java
Supplier<Stream<String>> source = () -> openLines(path);
~~~

`openLines` here is illustrative and may open resources without stating who closes them. Returning a `Stream` from `Supplier` **does not guarantee** the resource gets closed, especially if callers forget `close()` or cancel early.

A resource/effect library earns its keep when it enforces **acquire–use–release** laws across success, failure, and cancellation. Verify that behavior with tests, never by assuming from a type named `Resource`.

## 18. Which Contexts Cannot Be Composed Directly?

Suppose you have:

~~~java
Optional<Customer> findCustomer(String id);
CompletableFuture<Order> loadOrderAsync(Customer customer);
Result<Receipt, PaymentError> pay(Order order);
~~~

Someone new to FP might expect all three to combine via one `flatMap`. In reality, multiple design choices arise:

- Nesting order: `CompletableFuture<Result<Optional<Receipt>,PaymentError>>`.
- Modeling absence: converting missing customer into `PaymentError.CustomerNotFound`.
- Modeling async failures: future exception vs. `Err` value.
- Task boundaries: when does I/O start, and when is it cancelled?
- Retry policy: retry transient errors only, never validation errors.

### Decide Meaning Before Designing Nested Types

A practical flow often looks cleaner as:

~~~text
loadCustomer (future)
   │
   ├── not found      → Result.Err(CustomerNotFound)
   ├── unavailable    → Result.Err(UpstreamUnavailable)
   └── customer       → loadOrderAsync
                             │
                             ▼
                       pay via boundary
                             │
                             ▼
                   CompletableFuture<Result<Receipt,Error>>
~~~

When many services share **futures of results**, a helper, transformer, or effect library can cut boilerplate. Still, determine **context order, error mapping, and cancellation** first; adding a “monad transformer” will not answer those domain questions for you.

### Context Nesting Is Not Always Commutative

`Future<Result<A,E>>` differs from `Result<Future<A>,E>` in when and where failures occur. Likewise, `List<Optional<A>>` differs from `Optional<List<A>>`: some missing elements do not mean the whole list is missing.

A context type is valuable only when **its structure matches the states and combinations the system needs to express**.

## 19. Functor, Applicative, and Monad Laws Help Evaluate Abstractions

Why do so many libraries offer `map`, `ap`, and `flatMap`? They correspond to **algebraic structural patterns**. Their laws justify refactoring code while preserving outputs.

### Functor: Transforming Values Inside a Context

For `F<A>` with `map`, we expect:

\[
map(id,fa)=fa
\]

\[
map(g\circ f,fa)=map(g,map(f,fa))
\]

In Java:

~~~java
Optional<Integer> maybe = Optional.of(4);

Optional<Integer> a = maybe
    .map(x -> x + 1)
    .map(x -> x * 2);

Optional<Integer> b = maybe
    .map(x -> (x + 1) * 2);

System.out.println(a.equals(b)); // true
~~~

Important condition: mapped functions must be **pure, deterministic, and respect the context's value domain**. Notably, `Optional.map` converts `null` returns into empty, so fusing two `map` calls can differ if an intermediate function returns null and the second handles null. Apply laws only to **valid functions for that context** (here, non-null-returning integer functions). If `f` logs, reads the clock, or throws time-dependent errors, “equal values” does not imply equal observable behavior.

### Applicative: Combining Independent Computations

`ap` applies a wrapped function to a wrapped value. Exact meaning depends on `F`:

- For accumulating `Validation`, it merges errors across independent inputs.
- For certain effects, it expresses independent computations whose results combine.

**Never assume every Applicative executes in parallel automatically.** *Data independence* and *execution concurrency* are distinct properties.

### Monad: Chaining Dependent Steps

`flatMap` lets later steps use earlier outcomes:

\[
flatMap(pure(a),f)=f(a)
\]

\[
flatMap(m,pure)=m
\]

\[
flatMap(flatMap(m,f),g)=
flatMap(m,x\mapsto flatMap(f(x),g))
\]

These are the three core laws: **left identity**, **right identity**, and **associativity**. When writing custom `Result`/`Reader`/`State` types, teams should **test these laws** against real data domains and error rules.

### Why Do Laws Matter for Decisions?

If a custom `flatMap` secretly sends email, stamps timestamps onto errors, or alters callback order, law-based refactors alter side effects. Calling it a `Monad` creates a **false sense of safety**. Reputable libraries state clear contracts and law tests, yet you must still inspect **the exact semantics and limits of each concrete type**.

## 20. Context Types Do Not Replace Domain Modeling

Compare:

~~~java
Result<Boolean, String> processPayment(Payment payment);
~~~

with:

~~~java
Result<PaymentAuthorization, PaymentFailure>
authorizePayment(PaymentRequest request);
~~~

The second signature tells callers:

- The action is **authorize**, not capture or refund.
- Success returns a meaningful **`PaymentAuthorization`**.
- Failures are categorized via `PaymentFailure`.

`Result` models “one of two outcomes”, while **the contents of `T` and `E` determine whether code is actually readable**.

Using `Either<String,Object>` everywhere brings an FP library into the codebase **without improving domain modeling**.

### Sometimes a Domain Type Alone Suffices

~~~java
sealed interface TransferDecision
    permits TransferDecision.Approved,
            TransferDecision.Rejected {

    record Approved(String confirmationId)
        implements TransferDecision {}

    record Rejected(String reasonCode)
        implements TransferDecision {}
}
~~~

When a use case has two specific states, this sealed type reads clearer than `Result<TransferReceipt,TransferError>` if cross-module `map`/`flatMap` chaining is unneeded.

**Do not invent a generic context just because one domain type has two variants.** Reusable composition must deliver concrete value, not theoretical elegance.

## 21. Three Decision Tiers: JDK → Domain Type → External Library

A sensible decision flow:

~~~text
Does a clear JDK API already fit the problem?
    ├── Yes ──► prefer JDK; measure/test actual gaps
    └── No
         │
         ▼
Does only one domain/use case need extra modeling?
    ├── Yes ──► sealed result / record / small domain helper
    └── No
         │
         ▼
Does the exact composition pattern repeat across modules?
    ├── No  ──► keep the simpler solution
    └── Yes
         │
         ▼
Does an existing library match contracts at acceptable cost?
    ├── Yes ──► run scoped pilot, test, then adopt incrementally
    └── No  ──► consider bounded internal abstraction
~~~

This is not a rigid law. If your organization **already standardizes on an established library** and the team knows it well, using it early can save effort. Conversely, pulling in a dependency with heavy legal or operational overhead for a couple of helpers rarely pays off.

### Top Selection Criterion

**Semantic correctness outranks syntactic brevity.** If `Validation` accumulates errors wrongly, neither a library nor a hand-rolled type is worth using. If `IO` makes cancellation and connection cleanup opaque, concise chains are not a win.

## 22. External Library Categories to Know (Without Needing All of Them)

In the Java ecosystem, different libraries address different needs:

| Need category | Example library / family | Typical purpose |
| --- | --- | --- |
| Functional values, collections, control types | **Vavr** | `Option`, `Either`, `Try`, `Validation`, and library-specific immutable data structures |
| Reactive streams and composition | **Project Reactor** | `Mono`, `Flux`, operators, coordinating reactive pipelines |
| Alternative reactive programming | **RxJava** | Reactive stream types and operators with type-specific semantics |
| Query/stream helpers | **jOOλ** | Extra sequence utilities and functional helpers |
| Deeper FP integration | Other FP libraries matching runtime/version | Effect systems, transformers, functional data types |

This table **illustrates solution categories**, not a ranking or guarantee about licensing or compatibility of current releases. Before choosing a dependency, inspect documentation and maintenance status **for the exact version you plan to adopt**.

### Two Cautions to Remember

1. Never adopt **Reactor** just because you want a typed `Either`; it solves a different class of problems.
2. Never adopt **Vavr** expecting non-blocking HTTP streaming with backpressure; control types and reactive runtimes are not the same category of tool.

A project may adopt **one library for one specific need**, without forcing every type in that library across the codebase.

## 23. “What Can It Do?” Is Not Enough: Evaluate Full Lifecycle Costs

Library evaluation spans multiple dimensions:

| Criterion | Practical question |
| --- | --- |
| **Semantic fit** | Does it match your error, lazy/eager, null, and ordering policies? |
| **Java interop** | Does it convert cleanly with records, `Optional`, `CompletableFuture`, collections, exceptions? |
| **API ergonomics** | Can newcomers read and debug it in the IDE? |
| **Dependency scope** | Needed inside the domain core or only at integration boundaries? |
| **Test maturity** | Are laws, failures, cancellations, and resource cleanups thoroughly tested? |
| **Maintenance health** | Are releases, security patches, and support cadence acceptable? |
| **JDK/framework compatibility** | Does it support Java 17 and your active frameworks/runtimes? |
| **Licensing** | Do license terms comply with organizational policy? |
| **Operability** | Are stack traces, metrics, tracing, schedulers, and thread models observable? |
| **Performance/resources** | How do allocations, GC, throughput, and latency behave under real load? |
| **Training** | Can enough team members review, debug, and support on-call incidents? |
| **Exit strategy** | If dropped later, at which boundaries can it be swapped and at what cost? |

### Future Costs Matter Too

A library might save 50 lines of boilerplate today while:

- Coupling domain objects to generic types that serialize poorly.
- Requiring whole-chain upgrades during framework migrations.
- Making async stack traces across schedulers harder to debug.
- Complicating public APIs for consumers outside the library.
- Requiring on-call engineers to understand cancellation and backpressure internals.

**Design cost includes comprehension, changeability, on-call support, migrations, and dependency risk**, not just line count.

## 24. Match Libraries to Problem Types, Not Hype

Suppose a team has three distinct problems:

**Problem A:** Every form needs independent error accumulation. A `Validation` library with clean combinators, lawful error lists, and smooth interop fits very well.

**Problem B:** A service manages tens of thousands of streaming connections with demand pacing and cancellation. A reactive model integrated with the framework beats wiring loose callbacks manually.

**Problem C:** A batch job chains three `Optional` lookups. Standard Java `flatMap` is likely the clearest and cheapest choice.

### Scoped Pilot Experiments

Never adopt a library repo-wide merely because a toy PoC looks shorter:

1. Pick **one real business flow** with both success and failure paths.
2. Write a baseline using standard JDK or simple domain types.
3. Write a candidate version using the external library.
4. Compare correctness, readability, tests, traces, and resource cost.
5. Measure how far library types **leak into other APIs**.
6. Record the decision and **abort criteria** if costs outweigh benefits.

A happy-path-only PoC proves nothing about error handling, cancellation, or resource cleanup.

## 25. Adapters and Boundaries to Prevent Dependency Leakage

When the domain core need not know about an external library, use **domain types at boundaries**:

~~~text
          Domain core
    CustomerLookupResult
             │
             ▼
      Integration adapter
             │
       convert outcomes ↔
             │
             ▼
   Vavr / Reactor / JDBC / HTTP
~~~

A service can use a library internally while returning `CustomerLookupResult` or stable records on its public domain API. This limits migration blast radius if the library changes.

### When Is Exposing Library Types on Public APIs Reasonable?

- The application standardizes on **one model across the entire stack**.
- All API consumers know and accept the dependency.
- Library operators are **part of the required contract** (e.g., returning a reactive publisher to callers).
- The team has vetted compatibility and versioning policies.

### When Should Adapters Block Leakage?

- The domain core must stay stable long-term across many consumers.
- Multiple frameworks or polyglot services coexist.
- Strict layering requires unit-testing the domain without starting runtimes.
- A library is used only to call a few APIs or convert collections.

**Avoid extremes:** wrapping every library call behind five adapter layers creates needless boilerplate. Wrap boundaries where **dependency isolation and implementation swappability** yield real value.

## 26. Interoperability: Repeated Type Conversions Have Real Cost

A pipeline can look like:

~~~text
JDK Optional<Customer>
      ↓
Vavr Option<Customer>
      ↓
Reactor Mono<Customer>
      ↓
CompletableFuture<Customer>
      ↓
Domain Result<Customer, Error>
~~~

Every conversion raises questions:

- Does empty mean error, absence, or empty completion?
- Are exception causes and stack traces preserved?
- Does caller cancellation propagate upstream?
- When does data emit? Can subscribing trigger re-execution?
- Where are resources closed?
- Are nulls permitted?

### Pragmatic Rule

**Pick one primary model per boundary.** Convert only when required for compatibility, never solely to borrow one operator from another library.

If code repeatedly converts `Optional ↔ Option` across dozens of layers, **library boundaries were poorly scoped**.

### Testing Conversion Adapters

| Input | What must be preserved |
| --- | --- |
| Present value | Exact value and type |
| Absent value | True absence semantics, no fake errors |
| Exception with cause | Preserve useful root cause |
| Cancelled task | Never falsely report success |
| Resource-backed stream | Close properly per lifecycle |
| Malformed external data | Classify accurately, never drop silently |

**One faulty conversion can erase all the type safety above it.**

## 27. Runtime, Cancellation, and Resources Cannot Be Inferred from Operator Names

Names like `map`, `flatMap`, and `zip` appear in many APIs, yet **what runs and when** varies widely:

~~~text
Optional.map(f)          → runs immediately if present
Stream.map(f)            → lazy; runs when terminal consumes
CompletableFuture.thenApply(f)
                         → callback upon stage completion
ReactivePublisher.map(f) → governed by framework subscription/signals
Reader.map(f)            → builds computation awaiting Environment
~~~

When evaluating external libraries, inspect:

- **Eager vs. lazy:** at pipeline construction, subscription, execution, or signal emission?
- **Cold vs. hot:** do new subscribers re-trigger the source?
- **Concurrency:** which executor/scheduler runs operators?
- **Cancellation:** how far does cancellation propagate? Does it abort external I/O?
- **Resources:** when are resources acquired and released, including error branches?
- **Retries:** can retries duplicate side effects? Are idempotency keys supported?
- **Backpressure:** how are demand and buffers bounded?

Never guess behavior from operator names. **API documentation and tests on the exact implementation/version** determine operational behavior.

## 28. Performance: Abstractions Aren't Free, Yet Guessing Is Often Wrong

Some context types allocate extra wrappers or lambdas:

~~~java
Result<Long, InputError> value =
    new Result.Ok<>(100_000L);
~~~

Actual performance depends on JIT compilation, escape analysis, boxing, input distributions, and CPU caches. You cannot deduce “every `flatMap` costs 10%” from syntax.

### What Should You Measure?

| Workload type | Relevant metrics |
| --- | --- |
| Hot parser/validator | Throughput, `ns/op`, `B/op`, failure rate |
| Synchronous API service | End-to-end latency, p95/p99, CPU, GC, DB wait |
| Reactive I/O | In-flight ops, queue/buffer depth, backpressure, latency, rejections |
| Resource effects | Open handles/connections after failures or cancellations |
| Batch streams | Total batch duration, peak memory, allocation rate |

Write **correctness tests** first, then run JMH or representative load tests. A `Result` preventing costly business bugs easily justifies minor allocations; an ultra-low-latency path may warrant closer inspection. **Optimize for real constraints, not stereotypes about FP or OOP.**

## 29. Case Study: Choosing Processing Models for an Order Workflow

An e-commerce system receives:

~~~text
quantityText, productId, customerId
~~~

Processing flow:

~~~text
HTTP request
   │
   ▼
Parse raw fields
   │
   ▼
Validate independent fields
   │
   ▼
Load product/customer
   │
   ▼
Check policies and calculate price
   │
   ▼
Reserve inventory
   │
   ▼
Persist order / publish event
   │
   ▼
HTTP response
~~~

Do not force one context type across every stage. Classify each stage individually:

| Stage | Semantics | Reasonable starting choice |
| --- | --- | --- |
| Parse `quantityText` | String → integer or syntax error | `Result<Integer,ParseError>` or boundary exception |
| Validate email + address | Multiple independent errors | `List<FieldError>`; consider `Validation` later |
| Look up product | Might not exist | `Optional<Product>` + infra exception, or typed `Result` |
| Calculate price | Pure function on valid data | Plain function + immutable records |
| Read policy config | Explicit dependency | Parameters / constructor injection; `Reader` if many steps share |
| Reserve inventory | I/O and state contention | Port/adapter, transaction/idempotency; never `State` monad alone |
| Persist order | Failable side effect | Appropriate sync/async API, tested with transactions |
| Emit event | Reliability and retries | Outbox/idempotency; never treat `Writer` as proof of delivery |
| Send response | Map domain outcome/errors to status | Clear boundary mapper |

### Option A: No External Libraries Yet

Using Java 17:

~~~text
Controller
  ├── parse/validation -> sealed error types
  ├── service -> pure price calculation
  ├── ports -> repository/payment/inventory
  └── response mapper -> HTTP result
~~~

Strong choice when the team can maintain a few helpers, most flows are synchronous, and complex combinators are unnecessary.

### Option B: Add a Functional Data-Types Library

If 15–20 use cases repeat identical `Result`, `Validation`, `mapError`, `traverse`, and conversion patterns, a control-type library reduces hand-rolled code and standardizes laws.

Conditions: **error models remain domain types**, interop is tested, and dependency overhead is accepted.

### Option C: Reactive / Effect Model

If most upstream/downstream services are async, data streams continuously, and backpressure/cancellation are central, an appropriate reactive runtime models the system more accurately — while requiring deliberate thread scheduling, resource scoping, retries, and observability.

**You cannot prove B or C beats A from a diagram alone.** Decisions must rest on **recurring needs and test/operational evidence**.

## 30. Self-Contained Java 17 Program to Test `Result`

This example shows **zero external dependencies** still suffices to model a multi-step failable flow. Save as `ContextChoiceLab.java`.

~~~java
import java.util.Objects;
import java.util.function.Function;

public final class ContextChoiceLab {
    private ContextChoiceLab() {}

    sealed interface Result<T, E> permits Ok, Err {
        <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> mapper
        );
    }

    record Ok<T, E>(T value) implements Result<T, E> {
        public Ok {
            Objects.requireNonNull(value, "value");
        }

        public <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");
            return Objects.requireNonNull(
                mapper.apply(value), "mapped result"
            );
        }
    }

    record Err<T, E>(E error) implements Result<T, E> {
        public Err {
            Objects.requireNonNull(error, "error");
        }

        public <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");
            return new Err<>(error);
        }
    }

    record Issue(String code) {
        public Issue {
            Objects.requireNonNull(code, "code");
        }
    }

    static Result<Integer, Issue> parseQuantity(String text) {
        if (text == null) {
            return new Err<>(new Issue("REQUIRED"));
        }
        try {
            return new Ok<>(Integer.parseInt(text.trim()));
        } catch (NumberFormatException ex) {
            return new Err<>(new Issue("NOT_INTEGER"));
        }
    }

    static Result<Integer, Issue> requirePositive(Integer q) {
        if (q <= 0) {
            return new Err<>(new Issue("NOT_POSITIVE"));
        }
        return new Ok<>(q);
    }

    static Result<Long, Issue> calculateCents(
        Integer quantity,
        long unitPriceCents
    ) {
        if (unitPriceCents < 0L) {
            return new Err<>(new Issue("NEGATIVE_PRICE"));
        }
        try {
            return new Ok<>(
                Math.multiplyExact(
                    quantity.longValue(), unitPriceCents
                )
            );
        } catch (ArithmeticException ex) {
            return new Err<>(new Issue("OVERFLOW"));
        }
    }

    static Result<Long, Issue> priceLine(
        String quantityText,
        long unitPriceCents
    ) {
        return parseQuantity(quantityText)
            .flatMap(ContextChoiceLab::requirePositive)
            .flatMap(quantity ->
                calculateCents(quantity, unitPriceCents)
            );
    }

    public static void main(String[] args) {
        Result<Long, Issue> valid = priceLine("2", 50_000L);
        Result<Long, Issue> invalid = priceLine("abc", 50_000L);

        if (!valid.equals(new Ok<>(100_000L))) {
            throw new AssertionError("expected success");
        }
        if (!invalid.equals(new Err<>(new Issue("NOT_INTEGER")))) {
            throw new AssertionError("expected parse failure");
        }

        System.out.println(valid);
        System.out.println(invalid);
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Run in the directory containing the saved file:

~~~bash
javac --release 17 ContextChoiceLab.java
java ContextChoiceLab
~~~

Expected output:

~~~text
Ok[value=100000]
Err[error=Issue[code=NOT_INTEGER]]
ALL CHECKS PASSED
~~~

**Main workshop takeaway:** a small `Result` suffices while flows stay simple. Once the system needs error accumulation, generic `traverse`, `mapError`, async composition, and extensive laws, expanding custom internal code can become **more expensive than adopting a vetted library**.

### When a Demo Is Not Production-Ready

Real systems also need independent validation, infrastructure error models, observability, serialization, exception causes, data security, and evolution policies. **Never copy `Issue(String)` as a system-wide error schema just because the example compiles.**

## 31. Incremental Adoption Strategy

Proposing “migrate every service to library X” carries high blast radius and risk. A safer strategy:

1. **Name the problem:** which three concrete flows suffer from boilerplate or design flaws?
2. **Lock down contracts:** absence, errors, cancellation, resources, concurrency, null policy.
3. **Measure baseline:** duplication count, stack trace clarity, bug rates, test coverage.
4. **Pilot one small feature:** pick one module; avoid changing multiple dependencies together.
5. **Maintain adapters:** translate cleanly between domain/JDK types and library types at boundaries.
6. **Write tests:** `map`/`flatMap` laws, failures, edge cases, interop, resources.
7. **Review with the team:** can engineers who did not write the PoC read and debug it?
8. **Measure real performance:** if on hot paths or async pipelines.
9. **Record the decision:** document rationale, allowed scope, and rollback criteria.
10. **Expand only on evidence:** do not force migration across every use case.

### Explicitly State “Do Nots”

During migration, a key rule is **never silently changing error semantics** just to match a library type. For example:

~~~text
Before migration: 404 → Optional.empty
After migration:  404 → Err(UpstreamFailure)
~~~

That is a **business contract change**, not an API refactor. If intentional, document it and update tests and consumers.

### Avoid Uncontrolled Mixing

A codebase mixing `Optional`, `Option`, `Either`, `Try`, `Result`, and `CompletableFuture` at every layer often pays more in **type-conversion friction** than it gains from abstractions. Whenever adopting a library, establish **usage rules and ownership zones**.

## 32. Cases Where Standard Java Remains Ideal Long-Term

Staying library-free can be a high-quality engineering decision:

### Synchronous CRUD Applications

Read, validate, persist under clear transactions. Domains use records and pure helpers; adapters use typed exceptions. `Optional` handles lookups; `try-with-resources` or framework resource managers handle lifecycles.

### One-Shot Batch Processing

Read file → parse → transform → write output. `Stream`, loops, `Files.lines`, `Collector`, and sealed error types suffice. Adding an effect runtime solves no new problem.

### Public Libraries Targeting Broad JVM Consumers

Keeping public APIs on standard JDK types minimizes consumer dependency conflicts. Internals may differ behind clean boundary conversions.

### Specialized Pure Algorithms

An AST using `sealed Expr` and a custom `foldExpr` needs no heavyweight higher-kinded-type machinery if it only has five constructors and a few algebras. When a library offers little reuse value, purpose-built code is **easier to maintain**.

## 33. Cases Where External Libraries Deliver Clear Advantages

### A. Many Forms Sharing Consistent Error Rules

If hundreds of fields across many forms need `mapN` error accumulation with consistent ordering and policies, a `Validation` library eliminates duplication and unifies tests.

**Conditions:** distinguish independent errors from immediate-stop errors; never mix I/O exceptions carelessly into form error lists.

### B. An Already-Adopted Reactive Stack

When the HTTP server, DB drivers, messaging, and metrics all run on a publisher model, a reactive library unifies cancellation, data flow, and schedulers. Onboarding a new service onto that stack costs less than writing fragile custom bridges.

**Conditions:** the team understands backpressure, hot vs. cold streams, retries, context propagation, observability, and limits.

### C. Heavy Effects with Strict Resource/Cancellation Guarantees

If an application coordinates many complex acquire–use–release workflows, concurrency, and cancellation, an effect abstraction with a contract-enforced runtime can pay off.

**Conditions:** verify real Java/framework support, error/resource models, and operational readiness. Never assume a library automatically solves DB transactions or exactly-once processing.

### D. Shared Algebraic Data Types Across Modules

When the whole team is fluent in `Either`/`Validation` and uses them consistently across modules, typeclass-style combinators make APIs predictable.

**Conditions:** avoid accidentally leaking library types across every public boundary.

## 34. Decide via Decision Matrices, Not Personal Taste

Teams can score options `0–3` (0: unmet, 3: strong) as a **structured discussion aid**, not a mechanical truth formula.

| Criterion | Standard JDK | Internal domain types | External library |
| --- | --- | --- | --- |
| Fit for custom error policy | Depends on helpers | Directly tailored | Depends on interop/mapping |
| Boilerplate on repeated patterns | Can be high | Moderate if invested | Can be low via combinators |
| Java developer familiarity | Usually high | Must learn domain types | Must learn API & semantics |
| External dependency cost | None | None | Present |
| Generic-type maintenance burden | Low | Can grow high if self-built | Shifts to vendor/community assessment |
| Async/reactive workflow support | Basic `CompletableFuture`/`Flow` | Must build yourself | Strong if right category chosen |
| Public API control | Easy to keep JDK types | Easy to keep domain types | Needs adapters/versioning |
| Resource/cancellation risk | Usage-dependent | Self-owned | Must verify runtime contract |

### Weighted Scoring Approach

If using weights:

\[
Score(option)=\sum_i weight_i\times rating_i(option)
\]

Ensure:

1. **Mandatory gates** act as hard filters (e.g., Java 17 compatibility, approved license, no data leaks).
2. Scores cite **concrete evidence**, not gut feel.
3. Weights reflect **real workload and risk**, not FP enthusiasm.
4. “Insufficient evidence — run a PoC” is an acceptable outcome instead of forcing a winner.

A high-scoring option that **violates licensing or mandatory cancellation contracts** must still be rejected.

## 35. Common Mistakes When Choosing Context Types

| Claim or practice | Real issue | Better approach |
| --- | --- | --- |
| “Every function must return a Monad.” | Monads are abstractions, not business goals | Use simpler types when sufficient |
| “Use `Optional` for every error.” | Absence and failure mean different things | Use error types or exceptions when needed |
| “Put every error into `Err(String)`.” | Loses categorization, hurts retries/UI | Sealed error cases, error codes |
| “Having `map` guarantees a lawful Functor.” | Method names don't enforce laws | Test identity and composition |
| “Having `flatMap` makes code pure.” | Callbacks can still do I/O or mutate | Establish explicit effect boundaries |
| “`Validation` is just `Result` renamed.” | Fail-fast vs. error accumulation differ | Choose based on check independence |
| “Accumulate as many errors as possible.” | Infra/auth failures often require halting | Classify failures by responsibility |
| “`Reader` frees us from knowing dependencies.” | Oversized environments hide real coupling | Parameter/constructor injection or small `Reader` |
| “State monad makes DB transactions safe.” | Pure state threading lacks isolation/commit | Use real transactions and concurrency primitives |
| “`Writer` means audits were saved.” | It may only hold trace/command data | Execute I/O in shell; test persistence separately |
| “`Supplier` is a complete IO Monad.” | Lacks resource/cancellation/retry contracts | Use proper APIs or an effect system when warranted |
| “`supplyAsync` makes I/O non-blocking.” | Blocking calls still occupy executor threads | Use async clients or bounded I/O executors |
| “`CompletableFuture.cancel(true)` always interrupts.” | Not guaranteed by `CompletableFuture` | Cancel/timeout via underlying source APIs |
| “Reactive is always faster than Stream.” | Workloads, schedulers, buffers, and I/O govern speed | Measure on representative load |
| “Every reactive source backpressures identically.” | Demand semantics depend on stream type | Read Publisher/Observable contracts |
| “Pick Reactor for `Either`.” | Wrong feature category | Match tool to problem |
| “Pick Vavr for HTTP streaming.” | Control types ≠ reactive runtimes | Pick the right tool for the problem |
| “Popular libraries need no vetting.” | Versions, licenses, and compatibility vary | Review deps, versions, and security |
| “A library `Resource` guarantees safe release.” | Check error/cancel paths and multi-acquire | Integration-test resource lifecycles |
| “Never expose library types on public APIs.” | Some APIs intentionally export reactive contracts | Scope boundaries to consumers |
| “Wrap every library behind 10 adapters.” | Adds boilerplate and obscures semantics | Wrap boundaries needing isolation |
| “More `Option↔Optional` layers add flexibility.” | Conversions can erase error/empty/cancel semantics | Minimize conversions and test bridges |
| “Fewer lines prove better design.” | Hard-to-debug/operate code is worse | Assess comprehension, testing, and ops costs |
| “Pure functions never throw exceptions.” | Pure functions can have deterministic failures | Define explicit failure contracts |
| “Typeclasses automatically parallelize work.” | Combination laws ≠ execution schedules | Design concurrency explicitly |
| “Wrapper performance equals count of `new`.” | JIT/escape/GC alter real allocations | Profile and benchmark real workloads |
| “A happy-path PoC proves dependency readiness.” | Misses failure, cancellation, cleanup, interop | Test error paths and load |
| “Standardize one library across every module.” | Forces wrong abstraction onto simple domains | Adopt per use-case fit |
| “Switching `404→Err` is just a type tweak.” | Alters behavior callers rely on | Contract-managed migration |
| “Writing our own `Result` is just a few lines.” | Laws, interop, ergonomics, compatibility cost long-term | Keep custom implementations small and scoped |

The biggest danger is not picking an overly powerful library, but **silently altering system behavior**: errors turning into empty, commands firing twice on retries, or resources leaking when tasks cancel.

## 36. Practice Exercises

All exercises use **Java 17**. For each, state: **the problem, input/output/error contract, least-complex option, why alternatives are rejected, and required tests**. Where external libraries are mentioned, installation is unnecessary; complete the design reasoning first.

### Exercise 1 — Classify Contexts

Match each situation to an appropriate type:

1. Nickname may not be set yet.
2. Reading a config file may fail due to permissions.
3. Three form fields must all be checked and all errors displayed.
4. An HTTP request completes later.
5. An algorithm threads a counter state.
6. A pure calculation depends on a discount threshold.

Can multiple valid options exist? Explain selection criteria rather than merely listing type names.

### Exercise 2 — When `Optional` Is Enough

A service provides `findNickname(userId)`. When missing, the UI displays a default. Write code using `Optional` and `orElseGet`. Explain why `Either` is unnecessary when callers do not distinguish error causes.

### Exercise 3 — Never Mask Infrastructure Errors as Empty

Repository `findCustomerById` has three outcomes: found, not found, DB timeout. Model it using:

1. `Optional<Customer>` + infrastructure exception.
2. `Result<Optional<Customer>, LookupError>`.

Compare pros/cons of both signatures and specify tests for all three outcomes.

### Exercise 4 — `Result.map` Laws

Write a minimal `Result<T,E>` and verify both Functor laws on pure integer functions:

~~~text
map(id, r) == r
map(g ∘ f, r) == map(g, map(f, r))
~~~

Test both `Ok` and `Err`. Pick non-null, non-overflowing functions in the test domain so preconditions stay clear.

### Exercise 5 — Three Monad Laws

Add `flatMap` to `Result`. Verify left identity, right identity, and associativity across both successes and failures. Do not use logging/DB callbacks. If a mapper returns `null`, what should `Result`'s contract do and why?

### Exercise 6 — Parse and Validate Dependent Steps

`quantityText` must parse to `int` before checking positivity. Write a fail-fast pipeline with `flatMap`. Test `"abc"`, `"0"`, `"2"`, proving the subtotal step never runs after a parse error.

### Exercise 7 — Accumulating Validation

A form has `email`, `age`, and `address`. Implement two versions:

1. Fail-fast `Result.flatMap`.
2. Accumulate errors across three independent checks.

With all three fields invalid, compare outputs. Give an example where errors must not accumulate because a later check depends on an unparsed value.

### Exercise 8 — When You Do Not Need a `Validation` Library

A form has just two fields, validated in one place in the entire codebase. Analyze the cost of writing a sealed `Validation<T,E>` with `mapN` vs. a function returning `List<FieldError>` alongside the valid value. Propose criteria for **when** to revisit the decision.

### Exercise 9 — Dependency Injection vs. `Reader`

`isEligibleAt(order, config, now)` is called in three places. Write the plain parameter version and the `Function<Environment, Boolean>` version. Which reads better at this scale? Would the answer change if 30 functions shared the same environment?

### Exercise 10 — Pure `State` vs. Real Concurrency

Write `allocateLabel: int -> Step<int,String>`, chain three calls, and verify unique IDs sequentially. Explain why this **does not generate unique IDs** across concurrent requests starting from the same initial state.

### Exercise 11 — `Writer` and Command Auditing

Write a computation returning `WithTrace<Decision>` alongside immutable `AuditCommand`s. Assert command contents without network calls. Then design the shell dispatching audits: what if sending fails? Does `Writer` guarantee exactly-once delivery?

### Exercise 12 — `Supplier` Is Not an Effect Runtime

Create a `Supplier<String>` that increments a counter. Call `get()` twice and describe the output. Discuss what is missing if the work needs **timeouts, cancellation, and connection cleanup**. Why does a deferred lambda not supply those?

### Exercise 13 — Nested Futures

Given `fetchCustomerAsync` returning `CompletableFuture<Customer>` and `fetchOrdersAsync` returning `CompletableFuture<List<Order>>`, write a pipeline using `thenCompose`, compare with `thenApply`, and explain why `thenApply` yields nested futures.

### Exercise 14 — Cancellation and Task Bounds

A batch uses `CompletableFuture.supplyAsync` for blocking JDBC calls. Specify who owns the executor, how queues are bounded, where timeouts live, and why `cancel(true)` does not guarantee JDBC stops immediately.

### Exercise 15 — `Stream` vs. Reactive

Compare two workloads:

- Reading a 500-element `List<Order>`, filtering, and building a summary.
- Ingesting a continuous message stream where a slow consumer needs demand throttling.

Pick `Stream` / `CompletableFuture` / reactive publisher appropriately, explaining backpressure and operational costs.

### Exercise 16 — Resource Safety

Write `countLines(Path)` using `Files.lines` and `try-with-resources`. Discuss how to verify stream closure when reading fails. If moving to async processing, how must resource scope/lifecycle be redesigned?

### Exercise 17 — Context Nesting Order

Explain the semantic difference among:

~~~text
Optional<List<Customer>>
List<Optional<Customer>>
CompletableFuture<Result<Customer, Error>>
Result<CompletableFuture<Customer>, Error>
~~~

Give a business example for each, pinpointing where errors or absences surface. Do not merely read generic types left-to-right.

### Exercise 18 — Data-Types Library vs. Reactive Runtime

One team needs form error accumulation across 40 use cases while another service handles real-time event streams. Propose **two separate library evaluations**, avoiding forcing one library just because both are called “functional”.

### Exercise 19 — Evidence-Based Proof of Concept

Design a PoC comparing plain Java 17 against a candidate `Either`/`Validation` library. List required tests: values, error accumulation, conversions, `map`/`flatMap` laws, compatibility, hot-path allocations, and stack-trace debuggability.

### Exercise 20 — Contract-Preserving Migration

A public `findCustomer` API currently returns `Optional<Customer>` and throws infrastructure exceptions. Internals move to `Result`. Design an adapter keeping the public API unchanged. Specify mappings for `Ok(Some)`, `Ok(None)`, and `Err`; add tests catching bugs that turn `Err` into empty.

### Exercise 21 — Deciding on External Libraries

A four-person team maintains a Java 17 backend with 30 synchronous endpoints and three simple error types, with no reactive framework. Evaluate adopting an external FP library using section 34's matrix, recommend a starting choice, and list triggers to re-evaluate later.

### Exercise 22 — The Opposite Scenario

A platform already uses Reactor pervasively with publishers everywhere, needing cancellation propagation, deadlines, and request context. A new module uses `CompletableFuture` and converts back and forth across seven layers. Propose a model reducing conversions, a test plan, and clean boundaries.

### Exercise 23 — Vetting a Candidate Dependency

Prepare an evaluation checklist for an unapproved dependency: Java 17 support, license, maintenance, security advisories, release policy, docs, interop, tests, benchmarks, observability, and rollback path. Separate **hard disqualifiers** from **scorable criteria**.

### Exercise 24 — Writing an Architecture Decision Record

Write a short ADR answering “Internal sealed `Result` vs. adding a functional data-types library?” covering context, options, decision, rationale, consequences, tests, and review triggers. Do not fabricate benchmark numbers.

## 37. Architecture Decision Record (ADR) Template

Durable decisions belong in concise written records, not buried in a pull request comment. Example:

~~~text
ADR: Modeling parse/validation errors for the order service
Status: Proposed

Context:
  - Java 17, 8 use cases requiring typed error handling.
  - Already using Optional and sealed error types.
  - Must distinguish NOT_FOUND from DB_UNAVAILABLE.

Options:
  A. Exceptions + Optional per current convention
  B. Small domain-internal sealed Result<T,OrderError>
  C. External functional data-types library

Decision:
  Pilot B in one use case with documented error branches;
  keep public API unchanged and defer adopting C app-wide.

Why:
  Need multi-step fail-fast flow with typed errors.
  No broad need for mapN/traverse yet.
  Team already understands sealed hierarchies and standard Java.

Consequences:
  Must test map/flatMap, null policy, and interop ourselves.
  If error accumulation or helpers duplicate across modules,
  re-evaluate custom maintenance cost.

Validation:
  Unit tests, error-mapping tests, three monad laws,
  API contract tests, debug walkthrough with non-PoC author.

Review triggers:
  > 15 use cases with duplicated code;
  accumulating Validation becomes necessary;
  new framework integration changes contracts.
~~~

Numbers `8` and `15` are **illustrative placeholders**, not universal rules. Each team defines triggers from observed costs.

## 38. Checklist Before Adding a Context Type or FP Library

1. **Is the need real and recurring?** Or merely syntactic preference?
2. **What does the context model?** Absence, failure, validation, environment, state, effect, async, or stream?
3. **Which cases must stay separate?** Not found vs. infra error, form error vs. system error?
4. **Do steps depend on prior results?** If yes, does fail-fast/`flatMap` fit?
5. **Do independent checks need error accumulation?** If yes, consider `Validation`/applicative?
6. **Does Java 17 already suffice?** `Optional`, records, sealed types, `Stream`, `CompletableFuture`, `try-with-resources`?
7. **Would a sealed domain type solve it?** Is generic `map`/`flatMap` reuse actually needed?
8. **If rolling your own `Result`, are laws tested?** Identity, composition, monad laws, nulls, and failures?
9. **Are side effects hidden in callbacks?** Naming a method `map` never proves purity.
10. **Are time/randomness/config hidden?** Is parameter injection enough, or is `Reader` justified?
11. **Is pure `State` confused with transaction/concurrency safety?**
12. **Are `Writer`/traces treated as confirmed persisted audits?**
13. **Is `Supplier` treated as a full effect runtime?** Does it cover resources, cancellation, checked errors?
14. **Does async flow really need reactive streams?** Or is `CompletableFuture` enough?
15. **If using streams, are demand/backpressure and buffers bounded?**
16. **Are eager/lazy and hot/cold semantics clear?** Any risk of duplicate effect execution?
17. **Do errors and cancellation survive conversions?** Never turn errors into empty.
18. **Are resource scopes and cleanup verified on failure/cancellation?**
19. **Does the library align with JDK, framework, license, and security rules?**
20. **Can the team review, debug, and support it on-call?** Are training and contract docs ready?
21. **Are public APIs locked to the library?** If so, is that deliberate?
22. **Are there excessive conversions among `Optional`/`Option`/`Mono`/`Future`/`Result`?**
23. **Do tests cover laws, errors, cancellation, resources, and interop?**
24. **Was the right workload benchmarked if speed motivated the choice?** Never guess from wrapper count.
25. **Was a PoC compared against a standard Java baseline?** Not just happy paths.
26. **Does the ADR state rationale and re-evaluation triggers?**
27. **Is there a rollback/removal plan if needed?**
28. **Do long-term benefits exceed learning and maintenance costs?**

## 39. Key Takeaways

**Context types are not mandatory accessories of functional programming.** They make sense when a program must explicitly model **how values are produced, absent, failed, dependent, deferred, or combined**, and when lawful composition reduces real bugs.

**Standard Java 17 already covers many cases:** `Optional` for absence, `record` and `sealed interface` for domain modeling, `Stream` for data pipelines, `CompletableFuture` for future results, `Clock`/explicit parameters for purity, and `try-with-resources` for synchronous resources. A small `Result` or sealed domain outcome handles several failable flows. `Validation`, `Reader`, `State`, `Writer`, and richer effect types should enter only when **contracts and reuse clearly justify them**.

**External libraries pay off when they solve recurring problems cleanly, interoperate smoothly, and carry acceptable total cost.** Control types, reactive streams, and effect runtimes serve different purposes; never conflate them. Always evaluate Java version, debuggability, licensing, operations, cancellation, resources, performance, and public API exposure.

In **FUNCTIONAL_PROGRAMMING**, understanding Functor/Applicative/Monad reveals sound composition principles; yet design quality comes from **picking the smallest abstraction that accurately expresses domain semantics**, isolating side effects at testable boundaries, and documenting evidence so decisions stay revisable. **A simple, accurate, clear design beats an elegant chain of functional operators that obscures failures and operational cost.**
