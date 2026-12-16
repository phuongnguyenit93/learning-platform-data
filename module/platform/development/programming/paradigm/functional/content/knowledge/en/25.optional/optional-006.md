# ifPresent, ifPresentOrElse, and Side-Effect Boundaries

`Optional<T>` helps Java represent a value **that may be present or absent**. Many processing steps can continue in functional style: `map` transforms a value, `flatMap` chains computations that may yield no result, and `orElseGet` produces a fallback value when needed. Yet not every task is pure computation: sometimes a system must **display a message, write an audit entry, send an email, or update an external data source**.

The two methods `ifPresent` and `ifPresentOrElse` are used to **perform actions based on whether an Optional holds a value or not**. Right here is where the boundary between pure transformations and side effects must be drawn. Writing a lambda inside `ifPresent` does not automatically make side effects safe, transactional, or guaranteed to execute once system-wide.

This lesson belongs to the **Optional** chapter of the **FUNCTIONAL_PROGRAMMING** module. The content ties into pure functions, immutable data, higher-order functions, composition, and controlling effects in Java. The lesson uses Java 17+ examples while noting which features have existed since Java 8 or Java 9.

**Learning objectives:** explain the signatures and execution order of both methods; choose accurately among `map`, `flatMap`, `orElseGet`, `orElseThrow`, `ifPresent`, and `ifPresentOrElse`; keep computation logic pure in the core; handle errors, concurrency, retries, and I/O lifecycles explicitly; test present/absent branches and avoid callbacks containing unintended effects.

> **Main thesis:** `ifPresent` and `ifPresentOrElse` are endpoints that **terminate Optional consumption with an action**. They do not produce a new Optional and do not replace mechanisms for error handling, transactions, or asynchronicity.

## 1. Optional Expresses Absence, Not Every Error

An `Optional<T>` value has two semantic states:

~~~text
Optional<T>
   |
   +---- Some(T)  : has a value T
   |
   '---- Empty    : has no value
~~~

Example:

~~~java
import java.util.Optional;

Optional<String> found = Optional.of("Lan");
Optional<String> absent = Optional.empty();

System.out.println(found.isPresent());  // true
System.out.println(absent.isPresent()); // false
~~~

`Optional.of(value)` requires `value` to be non-`null`; `Optional.ofNullable(value)` creates an empty Optional when the value is `null`. `Optional.empty()` carries no reason for absence. It fits "lookup succeeded with no matching record", rather than **automatically meaning** "database failed", "unauthorized", or "timed out".

~~~java
String supplied = null;

Optional<String> a = Optional.ofNullable(supplied);
System.out.println(a.isEmpty()); // true, Java 11+

// Optional.of(supplied); // Throws NullPointerException.
~~~

For errors that need distinct causes, use contracted exceptions or `Result<T,E>` / an appropriate sum type. If a network outage is collapsed into `Optional.empty()`, the "not found" branch can misreport system status.

## 2. Two Signatures and Branch-Selection Rules

Core signatures:

~~~java
// On class java.util.Optional<T>:
public void ifPresent(
        java.util.function.Consumer<? super T> action
);

public void ifPresentOrElse(
        java.util.function.Consumer<? super T> action,
        java.lang.Runnable emptyAction
);
~~~

`ifPresent` has existed since **Java 8**, while `ifPresentOrElse` was added in **Java 9**. Both return `void`.

| State | `ifPresent(action)` | `ifPresentOrElse(action, emptyAction)` |
| --- | --- | --- |
| Present value `x` | Calls `action.accept(x)` | Calls `action.accept(x)` |
| Empty | Does nothing | Calls `emptyAction.run()` |
| Return type | `void` | `void` |

`Consumer<? super T>` accepts the present value; `Runnable` takes no parameters because the empty branch has no `T`. Both are functional interfaces, supporting lambdas and method references.

~~~java
import java.util.Optional;

Optional<String> user = Optional.of("Lan");

user.ifPresent(name ->
        System.out.println("Found: " + name)
);

user.ifPresentOrElse(
        name -> System.out.println("Hello " + name),
        () -> System.out.println("No user")
);
~~~

In **a single call** to `ifPresentOrElse`, the exact branch matching the Optional's state is chosen. This **does not prove** the action occurs only once across the entire application: the method might be called again or a request might be retried.

## 3. `ifPresent`: Action When a Value Exists

Suppose we only want to log a customer's name if found:

~~~java
record Customer(String id, String name) {}

Optional<Customer> customer = Optional.of(
        new Customer("C-101", "Lan")
);

customer.ifPresent(c ->
        System.out.println(c.id() + ": " + c.name())
);
~~~

If the Optional is empty, the callback does not run:

~~~java
Optional<Customer> missing = Optional.empty();

missing.ifPresent(c ->
        System.out.println("This line will not run")
);
~~~

Model:

~~~text
ifPresent(action):
  if x present -> action.accept(x)
  if empty     -> no action
~~~

This fits **optional actions**: displaying a note if present, rendering a download link if available, or adding supplementary details to a report.

However, "do nothing if missing" must be an **intentional policy**. If missing a customer means returning HTTP 404, producing a domain error, or displaying an alert, single-branch `ifPresent` can hide an important obligation.

## 4. `ifPresentOrElse`: Two Actions Based on Presence

When both cases require a reaction, use `ifPresentOrElse`:

~~~java
Optional<Customer> found = Optional.of(
        new Customer("C-101", "Lan")
);

found.ifPresentOrElse(
        c -> System.out.println("Found customer " + c.name()),
        () -> System.out.println("Customer not found")
);

Optional<Customer> absent = Optional.empty();

absent.ifPresentOrElse(
        c -> System.out.println("Found customer " + c.name()),
        () -> System.out.println("Customer not found")
);
~~~

The empty branch is a `Runnable` so it receives no `Customer`. However, the callback can close over outer variables that are `final` or *effectively final*:

~~~java
String requestedId = "C-999";

absent.ifPresentOrElse(
        c -> System.out.println("Found " + c.id()),
        () -> System.out.println("Missing ID " + requestedId)
);
~~~

Diagram:

~~~text
           Optional<Customer>
                  |
           Customer present?
            /             \
          yes              no
          |                 |
  Consumer.accept(c)   Runnable.run()
          |                 |
          +--------+--------+
                   |
                   v
                  void
~~~

`ifPresentOrElse` does **not** mean "try the first branch, and if it fails run the second branch". The second branch is solely for an **empty Optional**, not for failures thrown by the first branch.

## 5. Java 8, Java 9, and Handling Absence Before `ifPresentOrElse`

Related APIs and versions introduced:

| API | Version | Role |
| --- | --- | --- |
| `Optional.ifPresent` | Java 8 | Single-branch action |
| `Optional.ifPresentOrElse` | Java 9 | Two-branch action |
| `Optional.or` | Java 9 | Find alternative Optional when empty |
| `Optional.stream` | Java 9 | Create 0- or 1-element Stream |
| `Optional.isEmpty` | Java 11 | Check absence |
| `Stream.toList` | Java 16 | Collect into unmodifiable List |

In Java 8, when both branches are needed, use an explicit `if/else`:

~~~java
Optional<Customer> customer = lookupInMemory("C-101");

if (customer.isPresent()) {
    Customer value = customer.get();
    System.out.println("Found customer " + value.name());
} else {
    System.out.println("Not found");
}
~~~

`lookupInMemory` here is an illustrative function name; a matching implementation must exist in the application. `get()` should only be used right after checking that exact Optional. Calling `get()` on an empty Optional throws `NoSuchElementException`.

**Do not force every branch into a lambda.** An `if/else` block can be clearer when multiple steps, checked exceptions, or return statements are involved.

## 6. `Consumer` and `Runnable`: What Do `void` Signatures Tell Us?

Both `Consumer<T>` and `Runnable` describe **performing an action** without returning a value to the caller:

~~~java
@FunctionalInterface
interface ConsumerLike<T> {
    void accept(T value);
}

@FunctionalInterface
interface RunnableLike {
    void run();
}
~~~

These are illustrative interfaces for reading the signatures, **not redeclarations of Java's standard interfaces**.

A `Consumer` callback typically contains side effects:

~~~java
Optional<String> text = Optional.of("Order created");

text.ifPresent(System.out::println);
~~~

Printing to standard output is observable external behavior. Sending email, writing to a database, updating UI, or modifying shared state are also side effects.

However:

- `void` **does not prove a side effect exists**; a callback might simply do nothing.
- `Function<T,R>` in `map` **does not prove purity either**; Java code inside it can still perform I/O.
- The distinction "`map` is for computing, `ifPresent` is for acting" is a **helpful architectural convention**, not a compiler-enforced purity law.

## 7. `map`, `flatMap`, and `ifPresent` Serve Different Needs

Suppose we have `Optional<Customer>`.

**Transform the value:** use `map`, obtaining a new Optional.

~~~java
Optional<Customer> customer = Optional.of(
        new Customer("C-101", "Lan")
);

Optional<String> name = customer.map(Customer::name);

System.out.println(name); // Optional[Lan]
~~~

**Chain a lookup that also returns Optional:** use `flatMap`, avoiding nested Optionals.

~~~java
import java.util.Map;

Map<String, String> addresses =
        Map.of("C-101", "Hanoi");

Optional<String> city = customer.flatMap(c ->
        Optional.ofNullable(addresses.get(c.id()))
);
~~~

**Perform an action:** use `ifPresent`, producing no new value.

~~~java
customer.ifPresent(c ->
        System.out.println("Viewing customer " + c.id())
);
~~~

Selection table:

| What is needed? | Choose API | Result type |
| --- | --- | --- |
| `T -> R` when present | `map` | `Optional<R>` |
| `T -> Optional<R>` when present | `flatMap` | `Optional<R>` |
| Execute action when `T` is present | `ifPresent` | `void` |
| Execute one of two actions | `ifPresentOrElse` | `void` |
| Get a fallback `T` value | `orElse` / `orElseGet` | `T` |
| Require `T` to be present | `orElseThrow` | `T` or exception |

You cannot chain `map` after `ifPresent`:

~~~java
// Does not compile because ifPresent returns void:
// var result = customer
//         .ifPresent(c -> System.out.println(c.id()))
//         .map(Customer::name);
~~~

If further computation is required, keep the `Optional` and apply transformations; terminate with an action only when actually touching I/O or UI.

## 8. Pure Core and Effectful Shell

A functional-style design looks like:

~~~text
Data fetched from external source
            |
            v
     Optional<Customer>
            |
            | map(welcomeText)
            v
      Optional<String>
            |
            | ifPresent(sendMessage)
            v
    email / UI / log / HTTP
~~~

We separate **content computation** from **content delivery**:

~~~java
record CustomerInfo(String id, String name, String email) {}

static String welcomeText(CustomerInfo customer) {
    return "Hello " + customer.name() + "!";
}

Optional<CustomerInfo> found = Optional.of(
        new CustomerInfo("C-101", "Lan", "lan@example.com")
);

// This part only transforms data.
Optional<String> welcome = found.map(
        MyService::welcomeText
);

// Action executes at the end.
welcome.ifPresent(System.out::println);
~~~

Here `MyService` is just an illustrative class name holding `welcomeText`. You can use the lambda `c -> welcomeText(c)` when everything is in the same class.

Putting `sendEmail` inside `map` still compiles, yet hides side effects:

~~~java
// Discouraged:
// Optional<String> name = found.map(c -> {
//     sendEmail(c.email(), welcomeText(c)); // Performs I/O.
//     return c.name();
// });
~~~

**Distinction to keep in mind:** `Optional.map` is not lazy like `Stream.map`. When Optional is present, `Optional.map`'s mapper runs immediately inside the `map` call. The issue here is not skipping a callback for optimization, but **placing computation and effect responsibilities in the right spots**.

## 9. Complete Application Example: Sending a Greeting or Recording Absence

The following Java 17 example separates a pure function from ports that may perform I/O. You can save it as `OptionalBoundaryExample.java` if you want to run it yourself:

~~~java
import java.util.Objects;
import java.util.Optional;

public class OptionalBoundaryExample {

    record Customer(String id, String name, String email) {
        Customer {
            Objects.requireNonNull(id);
            Objects.requireNonNull(name);
            Objects.requireNonNull(email);
        }
    }

    interface CustomerRepository {
        Optional<Customer> findById(String id);
    }

    interface MailGateway {
        void send(String email, String content);
    }

    interface Audit {
        void write(String event);
    }

    // Pure core: takes data and returns data only.
    static String welcomeText(Customer customer) {
        return "Hello " + customer.name() + "!";
    }

    // Effectful shell: lookup, send, and log.
    static void sendWelcome(
            String requestedId,
            CustomerRepository repository,
            MailGateway mail,
            Audit audit
    ) {
        Optional<Customer> found = repository.findById(requestedId);

        found.ifPresentOrElse(
                customer -> {
                    String text = welcomeText(customer);
                    mail.send(customer.email(), text);
                    audit.write("WELCOME_SENT:" + customer.id());
                },
                () -> audit.write("NOT_FOUND:" + requestedId)
        );
    }

    public static void main(String[] args) {
        CustomerRepository repo = id ->
                "C-101".equals(id)
                        ? Optional.of(new Customer(
                                "C-101", "Lan", "lan@example.com"))
                        : Optional.empty();

        MailGateway mail = (email, text) ->
                System.out.println("EMAIL " + email + ": " + text);

        Audit audit = System.out::println;

        sendWelcome("C-101", repo, mail, audit);
        sendWelcome("C-404", repo, mail, audit);
    }
}
~~~

Design points:

1. `welcomeText` is a pure transformation on valid `Customer` data.
2. `CustomerRepository` is a port for lookup; a real implementation might read a database or network.
3. `MailGateway` and `Audit` are side-effecting ports.
4. `sendWelcome` is the orchestration layer (*imperative shell*), picking an action from the lookup result.
5. The `NOT_FOUND` branch represents a lookup that **succeeded with empty**, not a handler for database failures.

**This is not yet a reliable email delivery system.** If `mail.send` succeeds and `audit.write` then fails, the email may have gone out without an audit entry. If sending mail fails, the empty branch does not run as a fallback. Proper error policies, retries/idempotency, or an outbox are needed if the domain requires strong consistency.

## 10. `ifPresentOrElse` Is Not `try/catch`

A conceptual error is thinking `emptyAction` will run if `action` fails.

~~~java
Optional<String> name = Optional.of("Lan");

name.ifPresentOrElse(
        value -> {
            System.out.println("Processing " + value);
            throw new IllegalStateException("Task failed");
        },
        () -> System.out.println("This branch does not run")
);
~~~

When Optional is present, the present branch is invoked. If that branch throws an exception, the exception **propagates outward**; the empty branch is not a fallback for exceptions.

~~~text
Optional present?      -> run Consumer
Optional empty?        -> run Runnable

Not:
Consumer fails?        -> run Runnable
~~~

If you need to handle send failures, use a catching/error-representation mechanism with a clear contract, such as exception handling in the orchestration layer, returning `Result`, or emitting an error event. Do not swallow exceptions and continue as if sending succeeded.

## 11. Checked Exceptions and Limits of `Consumer`

`Consumer.accept` and `Runnable.run` declare no checked exceptions. Therefore, a lambda directly calling an API that throws `IOException` cannot let it escape unhandled:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;

Optional<Path> file = Optional.of(Path.of("config.txt"));

// Does not compile:
// file.ifPresent(path ->
//         System.out.println(Files.readString(path)));
~~~

One option is catching and wrapping the error:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;

file.ifPresent(path -> {
    try {
        System.out.println(Files.readString(path));
    } catch (IOException ex) {
        throw new UncheckedIOException(ex);
    }
});
~~~

`UncheckedIOException` preserves `IOException` as its *cause*, yet **only changes how the error propagates**; it does not make I/O pure.

If a checked exception should escape through an orchestration method's signature, `if` is often simpler:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;

static void printFileIfPresent(Optional<Path> file)
        throws IOException {
    if (file.isPresent()) {
        System.out.println(Files.readString(file.get()));
    }
}
~~~

There is no reason to force every complex exception handler into a callback. A `Result` type or a custom `ThrowingConsumer<T,E>` interface may fit when reuse is needed, though the standard `ifPresent` API still expects `Consumer`, requiring an adapter if you change interfaces.

## 12. `orElse`, `orElseGet`, `orElseThrow`, and `ifPresentOrElse`

Methods containing "else" serve distinct purposes:

~~~java
import java.util.Optional;

Optional<String> name = Optional.of("Lan");

String a = name.orElse("Guest");
String b = name.orElseGet(() -> "Guest");
String c = name.orElseThrow(
        () -> new IllegalArgumentException("Missing name")
);

name.ifPresentOrElse(
        value -> System.out.println(value),
        () -> System.out.println("No name")
);
~~~

- `orElse(T other)` accepts a value already evaluated as a normal Java argument.
- `orElseGet(Supplier<? extends T>)` **invokes the supplier only when empty**, returning `T`.
- `orElseThrow` throws an error when empty; returns `T` when present.
- `ifPresentOrElse` **runs one of two actions** and returns `void`.

Eager evaluation trap:

~~~java
static String expensiveFallback() {
    System.out.println("Creating fallback...");
    return "Guest";
}

String first = name.orElse(expensiveFallback());
// Prints message even though name already has "Lan".

String second = name.orElseGet(() -> expensiveFallback());
// Does not build fallback when name has a value.
~~~

With `ifPresentOrElse`, the lambda body of the unselected branch **does not execute**. However, Java still evaluates expressions used to **construct the callback arguments** before calling the method:

~~~java
static Runnable createEmptyAction() {
    System.out.println("Creating callback");
    return () -> System.out.println("Empty branch");
}

name.ifPresentOrElse(
        System.out::println,
        createEmptyAction()
);

// Prints "Creating callback" first, yet Runnable.run does not run.
~~~

If you only need a **fallback value**, do not use `ifPresentOrElse` and try to mutate an outer variable; use `orElseGet` or `map(...).orElse(...)`.

## 13. Do Not Use `AtomicReference` to "Extract Data" from `ifPresent`

A roundabout pattern:

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

Optional<String> name = Optional.of("Lan");
AtomicReference<String> output =
        new AtomicReference<>("UNKNOWN");

name.ifPresent(n -> output.set(n.toUpperCase()));

String result = output.get();
~~~

It can be written more clearly and purely:

~~~java
String result = name
        .map(String::toUpperCase)
        .orElse("UNKNOWN");
~~~

The latter requires no mutable state or synchronization. `AtomicReference` does not make a computation "functional"; it simply provides atomic updates when genuinely sharing data across threads.

Similarly, avoid single-element arrays or `StringBuilder` outside callbacks just to bypass the *effectively final* rule when the real goal is computing a `T`.

## 14. `Optional.empty` and Infrastructure Errors Are Two Different Outcomes

A repository lookup can have three outcomes:

1. Customer found.
2. Lookup succeeded, but no customer was found.
3. Lookup failed due to timeout or unavailable database.

`Optional<Customer>` models the first two cases; it does not carry failure details on its own.

In Java 17, a sum type can be used:

~~~java
sealed interface LookupOutcome
        permits Found, NotFound, Unavailable {}

record Found(Customer customer) implements LookupOutcome {}
record NotFound(String requestedId) implements LookupOutcome {}
record Unavailable(String reason) implements LookupOutcome {}
~~~

Or use a typed-error result:

~~~text
Result<Optional<Customer>, StorageError>
    Ok(Optional.of(customer)) -> found
    Ok(Optional.empty())      -> not found
    Err(storageError)         -> infrastructure failure
~~~

If a repository catches connection errors and returns `Optional.empty()`, `ifPresentOrElse` can falsely report "not found" when the data source is actually down. That is a **data contract bug**.

Note also: if `repository.findById(id)` throws an exception **before returning an Optional**, `ifPresentOrElse` has not even been called yet, so no `emptyAction` will handle the query failure.

## 15. Separating Pure Conditions from Notification Actions

Example: remind a customer only if an order is unpaid and past deadline. We can pass the clock and inspected data as **explicit inputs**:

~~~java
import java.time.Instant;

record ReminderContext(
        boolean paid,
        Instant deadline,
        Instant now
) {}

static boolean shouldRemind(ReminderContext context) {
    return !context.paid()
            && context.deadline().isBefore(context.now());
}
~~~

`shouldRemind` does not call `Instant.now()` or touch a database itself. Given valid immutable inputs, it is a pure check.

An orchestrator can use:

~~~java
Optional<ReminderContext> context =
        Optional.of(new ReminderContext(
                false,
                Instant.parse("2025-01-01T00:00:00Z"),
                Instant.parse("2025-01-02T00:00:00Z")
        ));

context.filter(MyService::shouldRemind)
        .ifPresent(MyService::sendReminder);
~~~

In the example, `MyService` is just an illustrative class containing `shouldRemind` and an I/O-performing `sendReminder` method; the effectful method must be defined in an actual codebase.

**Semantic note:** after `filter`, an empty Optional can carry two meanings: no context existed initially, or a context existed yet the condition was unmet. If auditing requires distinguishing them, record the cause as data instead of collapsing both into a single "not found" state.

## 16. Side Effects Are Neither Atomic Nor Auto-Rollback

Suppose a present branch calls three services:

~~~java
// Illustrating side effects inside a callback:
customer.ifPresent(c -> {
    saveAudit(c);
    sendEmail(c);
    updateStatus(c);
});
~~~

The names `saveAudit`, `sendEmail`, and `updateStatus` stand for external APIs to be defined. Java executes calls sequentially inside a standard callback, yet **creates no atomic transaction** across them.

| Where does failure occur? | Observable consequence |
| --- | --- |
| `saveAudit` fails | Email and status update have not been called |
| `sendEmail` fails | Audit may already be written; email may or may not have been sent |
| `updateStatus` fails | Audit and email may already have completed |
| Whole workflow is retried | Earlier effects may be duplicated |

When business requirements demand reliability, you may need database transactions, outbox patterns, idempotency keys, recovery mechanisms, or reconciliation. **Picking the right Optional branch** is local control flow; **exactly-once delivery and consistency** belong to side-effecting systems architecture.

## 17. Concurrency: An Optional Is Not a Lock or Transaction

An Optional value can be a **snapshot at lookup time**. While the callback runs, external state may change.

~~~text
Thread A: check inventory -> Optional.of(stockAvailable)
Thread B: another order   -> stock decreases
Thread A: ifPresent(stock -> reserve(stock))
~~~

Holding the stale snapshot does not guarantee enough stock remains when placing the order. If two threads both query and update unsynchronized, **lost updates** can occur.

A safe design checks update conditions at the state holder: transactions, version-conditional writes, or appropriate compare-and-set. Pure state-transition functions verify business rules, while concurrency mechanisms protect real state.

And even with the exact same Optional:

~~~java
Optional<String> email =
        Optional.of("lan@example.com");

email.ifPresent(System.out::println);
email.ifPresent(System.out::println);

// Two calls can produce two actions.
~~~

Optional does not remember that a callback already executed. Selecting a branch **per call** does not guarantee only one action system-wide.

## 18. Asynchronicity: `CompletableFuture<Optional<T>>`

`Optional` does not run async on its own. When using `CompletableFuture<Optional<Customer>>`, distinguish **future succeeded with empty Optional** from **future failed**:

~~~java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

CompletableFuture<Optional<String>> future =
        CompletableFuture.supplyAsync(() ->
                Optional.of("Lan")
        );

CompletableFuture<Void> handled = future.thenAccept(
        optional -> optional.ifPresentOrElse(
                value -> System.out.println("Present: " + value),
                () -> System.out.println("No value")
        )
);

handled.join();
~~~

`CompletableFuture.supplyAsync` schedules execution when called; `Optional.ifPresentOrElse` handles the Optional only once the callback receives it. If the future **completes exceptionally**, normal `thenAccept` does not run, so the `emptyAction` branch **is not an error handler for the future**.

For async failures, use `CompletableFuture` mechanisms such as `handle`, `exceptionally`, or `whenComplete` per policy. The `thenAccept` callback can also throw an unchecked exception, causing the dependent future to complete exceptionally.

Do not assume `thenAccept` always runs on a separate thread or that cancelling a future automatically aborts all running I/O.

## 19. Use `Optional.stream` When the Goal Is Transforming a List of Optionals

Suppose we have a list of optional values:

~~~java
import java.util.List;
import java.util.Optional;

List<Optional<String>> values = List.of(
        Optional.of("A"),
        Optional.empty(),
        Optional.of("B")
);
~~~

One can collect into a mutable list using `ifPresent`:

~~~java
import java.util.ArrayList;

List<String> output = new ArrayList<>();

values.forEach(optional -> optional.ifPresent(output::add));
~~~

Yet if the goal is solely **collecting data**, the clearer functional-style approach is `Optional.stream()` (Java 9+):

~~~java
List<String> output = values.stream()
        .flatMap(Optional::stream)
        .toList();

System.out.println(output); // [A, B]
~~~

`Optional.stream()` turns an Optional into a Stream of **0 or 1 element**; `flatMap` flattens them and `toList` collects the results. No caller-created list needs mutation.

If you genuinely need to invoke an I/O action per present value, that is again effect orchestration; clarify responsibilities for ordering, exceptions, and retries before choosing a callback.

## 20. Testing Branches with Fake Callbacks

A test can record events into a List to verify which branch executed:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

List<String> events = new ArrayList<>();

Optional.of("Lan").ifPresentOrElse(
        x -> events.add("FOUND:" + x),
        () -> events.add("MISSING")
);

System.out.println(events); // [FOUND:Lan]

events.clear();

Optional.<String>empty().ifPresentOrElse(
        x -> events.add("FOUND:" + x),
        () -> events.add("MISSING")
);

System.out.println(events); // [MISSING]
~~~

Mutation here is a **test observation harness**. Do not mistake it for a reason to use mutation in a pure business core.

Cases to test:

| Scenario | Expectation |
| --- | --- |
| Present and calling `ifPresent` | Action receives the exact value |
| Empty and calling `ifPresent` | Action does not run |
| Present and calling `ifPresentOrElse` | Only the present branch runs |
| Empty and calling `ifPresentOrElse` | Only the empty branch runs |
| Action throws exception | Exception propagates outward; `emptyAction` does not run as fallback |
| Repository fails before returning Optional | Error handled at separate boundary policy |
| Mail sent then audit fails | State of each effect must be verifiable/recoverable |
| Same request retried | Requires idempotency, not just callback unit tests |

For the orchestrator, use fake `MailGateway` and `Audit` doubles to verify call counts and arguments; add integration tests for infrastructure failures and concurrency.

## 21. Common Mistakes

| Mistake | Accurate understanding |
| --- | --- |
| "`ifPresent` returns another Optional to chain `map`." | It returns `void`. |
| "`ifPresentOrElse` is a `try/catch`." | The empty branch does not handle exceptions from the present branch. |
| "`Optional.empty` means the DB failed." | It only means absence by contract. |
| "`ifPresentOrElse` is another version of `orElseGet`." | One runs a void action; the other returns a `T` value. |
| "`Optional.map` is lazy like `Stream.map`." | Optional's mapper runs right when `map` is called if a value is present. |
| "Putting I/O in `map` is the standard way to compose." | Prefer pure transformations and push effects to boundaries. |
| "`Consumer.accept` can throw checked exceptions directly." | The SAM declares no checked exceptions. |
| "`ifPresent` guarantees an action runs once." | It provides no guarantee across multiple calls, retries, or nodes. |
| "Optional is a state-locking mechanism." | It provides neither synchronization nor transactions. |
| "A failed Future calls `emptyAction`." | A failed future differs from an empty Optional. |
| "You need `AtomicReference` to extract a value from Optional." | Usually `map(...).orElse(...)` suffices. |
| "`ifPresentOrElse` existed in Java 8." | It was added in Java 9. |
| "An empty Optional after `filter` always means not found." | It may simply be a present value that failed the predicate. |
| "Sending mail succeeding followed by status update failing auto-rolls back." | No; separate effects require dedicated consistency policies. |

## 22. Design Checklist at the Optional Boundary

Before choosing `ifPresent` or `ifPresentOrElse`, ask:

1. **Do I need to return data or execute an action?** Use `map`/`flatMap` for data, `ifPresent` for actions where appropriate.
2. **Is absence a valid outcome?** If an error must be reported, do not silently ignore it.
3. **Must errors be distinguished from not found?** If yes, use Result/sum types or an exception policy.
4. **Are two action branches needed?** Java 9+ provides `ifPresentOrElse`.
5. **Is a fallback value needed?** Choose `orElseGet` or `orElse` instead of void callbacks.
6. **Does the callback contain I/O or mutation?** Keep calculation logic pure and place effects in the orchestrator.
7. **Can the callback throw checked exceptions?** Pick a catch, wrap, or `throws` method strategy.
8. **Are atomicity, retries, or idempotency required?** Handle them with infrastructure mechanisms, not Optional.
9. **Is execution asynchronous?** Futures/Tasks own scheduling and failure handling separately.
10. **Are all branches and error states tested?** Use fake ports, unit tests, and integration tests accordingly.

## 23. Practice Exercises

**Exercise 1 — Basic `ifPresent`.** Given `Optional.of("Lan")` and `Optional.empty()`, write `ifPresent` to print a greeting. What prints when empty?

**Exercise 2 — Two branches.** Given `Optional<Customer>`, use `ifPresentOrElse` to log `FOUND:<id>` or `NOT_FOUND:<requestedId>`. Where does the empty branch get the requested ID from?

**Exercise 3 — Returning a value.** A method must return the uppercase name or `"UNKNOWN"`. Should you use `ifPresentOrElse` or `map(String::toUpperCase).orElse("UNKNOWN")`? Why?

**Exercise 4 — Java 8.** If the project targets Java 8 only, replace `ifPresentOrElse` with a safe `if/else` branch.

**Exercise 5 — Exceptions.** With a present Optional, the action throws `IllegalStateException`; does `emptyAction` run? Explain.

**Exercise 6 — `IOException`.** Why is `file.ifPresent(path -> Files.readString(path))` invalid without handling `IOException`? Write a catch/wrap approach preserving the cause.

**Exercise 7 — Pure architecture.** Separate the logic building `welcomeText` from `mail.send`. State which function belongs to the core and which belongs to the effectful shell.

**Exercise 8 — Database failure.** A repository can find a customer, find nothing, or time out. Why cannot `Optional<Customer>` express all three? Name an alternative result type.

**Exercise 9 — Transactions.** After sending email succeeds, writing the audit log fails. Does `ifPresentOrElse` roll back the email automatically? Propose a way to reduce inconsistency.

**Exercise 10 — Concurrency.** Two users concurrently look up `Optional.of(stock)` and place orders. What mechanism is needed to prevent lost updates?

**Exercise 11 — Async.** A `CompletableFuture<Optional<Customer>>` completes exceptionally; does the `emptyAction` branch inside `thenAccept` run? Where must the failure be handled?

**Exercise 12 — Optional and Stream.** Given `List<Optional<Integer>>` with `Optional.of(1)`, `Optional.empty()`, and `Optional.of(3)`, use `Optional.stream` to obtain `List<Integer>` without mutating a shared List.

**Exercise 13 — Lazy fallback.** Contrast `orElse(expensiveFallback())`, `orElseGet(() -> expensiveFallback())`, and `ifPresentOrElse(action, emptyAction)` regarding execution timing and return type.

**Exercise 14 — Testing callbacks.** Write a test using a List recording events for both present and empty Optionals. Why does this test not prove exactly-once execution across retried requests?

**Exercise 15 — `filter` losing causes.** What meanings can an empty Optional after `filter(shouldRemind)` have? Propose a clearer model when each cause must be audited separately.

**Reference hints:** Exercise 1: empty does not invoke the callback. Exercise 2: empty branch closes over effectively final `requestedId`. Exercise 3: use `map(...).orElse(...)`, avoiding mutable state. Exercise 4: `isPresent()` then `get()` after guard, or an explicit control branch. Exercise 5: no, the exception exits `action`. Exercise 6: `Consumer.accept` declares no checked exceptions; use `try/catch(IOException)` with `UncheckedIOException` or a dedicated throwing method. Exercise 7: build greeting in the core, send mail in the shell. Exercise 8: `Result<Optional<Customer>, StorageError>`. Exercise 9: requires outbox/idempotency/transaction depending on mechanism. Exercise 10: version check or transaction at the store. Exercise 11: failed future skips `thenAccept`; handle via `handle`/`exceptionally`. Exercise 12: `values.stream().flatMap(Optional::stream).toList()`. Exercise 13: `orElse` evaluates argument eagerly; `orElseGet` is lazy when empty; `ifPresentOrElse` returns void. Exercise 14: local branch tests do not verify distributed retries. Exercise 15: originally missing or present yet failed condition; use a result type retaining reasons.

---

**Takeaway:** `Optional.ifPresent` executes an action when a value exists; `Optional.ifPresentOrElse` chooses between a present action and an empty action. Both return `void` and **do not replace** `map`, `flatMap`, or `orElseGet` when data computation should continue. In functional-style design, **compute in the pure core, execute I/O at boundaries**, represent errors separately from absence, and do not expect Optional to handle transactions, exactly-once guarantees, concurrency, or asynchronicity on its own.
