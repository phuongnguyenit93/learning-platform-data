# Handling Exceptions and Avoiding Side Effects When Initialization Fails

> **Chapter:** Flexible Constructor Bodies  
> **Version:** Java 25 — *Flexible Constructor Bodies*, JEP 513, is an official feature.  
> **Focus:** Placing data validation and exception handling **before** `super(...)` or `this(...)` when appropriate; understanding initialization order and designing safely against side effects if object creation fails.

## 1. The Problem: No Object Created, Yet the System Already Changed

Suppose class `Subscription` extends `Account`. `Account`'s constructor writes an event to an audit log; `Subscription`'s constructor validates the subscription duration in months.

A design that places validation **after** `super(...)` can unfold like this:

~~~text
new Subscription("CUS-01", -3)
  ├─ Account(...) logs audit "account created"
  ├─ Subscription checks duration < 0
  └─ IllegalArgumentException
~~~

At the end of the flow, **no valid `Subscription` is returned**, yet the audit entry, counter, or another side effect has already occurred. Java exceptions do not automatically roll back side effects such as file writes, HTTP calls, emitted messages, database updates, or counter increments.

Java 25 allows placing statements **before** another constructor invocation:

~~~java
Subscription(String customerId, int months) {
    if (months <= 0) {
        throw new IllegalArgumentException("months must be positive");
    }
    super(customerId);
    this.months = months;
}
~~~

This capability was standardized by **JEP 513**. It enables *fail-fast* behavior: rejecting invalid inputs before invoking the superclass constructor. However, **it does not turn object creation into an atomic transaction**. If the prologue itself produces side effects, or if the superclass constructor throws an exception after doing external work, those side effects can still persist.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the `prologue`, `super/this invocation`, and `epilogue` of a Java 25 constructor.
2. Use validation, data normalization, and `try/catch` inside a prologue without accessing incomplete instance state.
3. Explain what happens when an exception originates from the prologue, `super(...)`, an initializer, or the epilogue.
4. Demonstrate why throwing an exception **does not equal rollback**.
5. Design a factory or two-phase activation to manage resources or hard-to-reverse side effects.
6. Write tests confirming the **superclass has not been called** when input validation fails.
7. Avoid risky patterns such as performing early I/O, letting `this` escape from a constructor, or catching errors and continuing with an invalid object.

## 2. Java 25 Rules: Prologue, Constructor Invocation, Epilogue

A constructor with an explicit constructor invocation can be outlined as:

~~~java
class Child extends Parent {
    Child(String raw, int amount) {
        // (1) PROLOGUE: statements permitted before invocation.
        String clean = java.util.Objects.requireNonNull(raw).strip();
        if (clean.isEmpty() || amount <= 0) {
            throw new IllegalArgumentException("invalid arguments");
        }

        // (2) EXPLICIT CONSTRUCTOR INVOCATION:
        super(clean);

        // (3) EPILOGUE:
        this.amount = amount;
    }

    private final int amount;
}
~~~

Meaning of the three phases:

| Phase | Timing | What Can Be Done | Key Constraints |
|---|---|---|---|
| **Prologue** | Before `super(...)` / `this(...)` invocation | Validate parameters, compute locals, catch computation errors, directly assign certain fields of the current class | Constrained by **early construction context**; cannot use the instance as a fully initialized object |
| **Invocation** | Calls superclass constructor or another constructor of the same class | Passes normalized and validated data | A constructor body has at most one explicit invocation; cannot put `super(...)` in `if` / `try` |
| **Epilogue** | After the explicit invocation succeeds | Assign fields, run logic finishing class state | May throw errors; side effects from earlier steps persist |

If there is no explicit `super(...)` or `this(...)`, Java normally inserts an **implicit `super()` at the start**, rather than automatically treating the opening statements as a prologue. To execute validation before the superclass constructor, write an explicit invocation in the proper position.

~~~mermaid
flowchart TD
    A["new Child(args)"] --> B["Allocate object,\nset default values"]
    B --> C["Child's prologue"]
    C --> D{"Completes normally?"}
    D -->|No| X["Exception propagates out\nnext constructor not called"]
    D -->|Yes| E["Invoke this(...) or super(...)"]
    E --> F{"Invocation completes?"}
    F -->|No| X
    F -->|Yes| G["Instance/field initializers\nwhen class's turn arrives"]
    G --> H["Epilogue"]
    H --> I{"Completes normally?"}
    I -->|No| X
    I -->|Yes| J["new returns instance"]
~~~

The diagram summarizes the conceptual flow. Detailed order with `this(...)` chains follows object initialization rules in **JLS §12.5**: each constructor may have its own prologue; if it calls `this(...)`, the delegated constructor continues the chain toward the superclass, and the class's initialization executes once in the proper sequence rather than repeating arbitrarily. Consult the JLS for complex cases.

**A common misconception:** memory for the object may already be allocated and classes may already be statically initialized before the prologue runs. "Fail fast before `super`" means avoiding **executing the subsequent constructor**, not that zero memory was allocated or zero class initialization occurred.

## 3. Example 1 — Blocking Bad Input Before Superclass Side Effects

Save as `ValidateFirst.java`:

~~~java
public class ValidateFirst {

    static class Account {
        static int createdAttempts;

        Account(String customerId) {
            createdAttempts++;
            System.out.println("Account constructor: " + customerId);
        }
    }

    static final class Subscription extends Account {
        final int months;

        Subscription(String customerId, int months) {
            if (customerId == null || customerId.isBlank()) {
                throw new IllegalArgumentException("customerId required");
            }
            if (months <= 0) {
                throw new IllegalArgumentException("months must be positive");
            }

            String normalized = customerId.strip();
            super(normalized);
            this.months = months;
        }
    }

    public static void main(String[] args) {
        try {
            new Subscription("CUS-01", -3);
        } catch (IllegalArgumentException ex) {
            System.out.println("Rejected: " + ex.getMessage());
        }

        System.out.println("Account calls: " + Account.createdAttempts);

        var active = new Subscription(" CUS-02 ", 12);
        System.out.println("Months: " + active.months);
        System.out.println("Account calls: " + Account.createdAttempts);
    }
}
~~~

Run on JDK 25:

~~~bash
java --version
javac --version
javac ValidateFirst.java
java ValidateFirst
~~~

Expected output:

~~~text
Rejected: months must be positive
Account calls: 0
Account constructor: CUS-02
Months: 12
Account calls: 1
~~~

**Explanation:** With `months = -3`, the prologue throws `IllegalArgumentException`. `Account`'s constructor is never called, so the counter does not increment. With valid input, the normalized string is passed to `super(normalized)`, and then the epilogue assigns `months`.

This is what **Java 25 handles well**: intercepting known invalid inputs **before a superclass constructor with side effects**. It does not claim the superclass is safe against every failure (for instance, the superclass itself might write a log and then throw an exception).

## 4. Comparison: Validation After super Does Not Prevent Side Effects

Save as `LateValidation.java`:

~~~java
public class LateValidation {

    static class Account {
        static int calls;

        Account(String customerId) {
            calls++;
            System.out.println("Account constructor called");
        }
    }

    static final class BadSubscription extends Account {
        BadSubscription(String customerId, int months) {
            super(customerId);  // Runs before months is validated.
            if (months <= 0) {
                throw new IllegalArgumentException("invalid months");
            }
        }
    }

    static final class GoodSubscription extends Account {
        GoodSubscription(String customerId, int months) {
            if (months <= 0) {
                throw new IllegalArgumentException("invalid months");
            }
            super(customerId);
        }
    }

    public static void main(String[] args) {
        try {
            new BadSubscription("A", -1);
        } catch (IllegalArgumentException ignored) {
            System.out.println("BadSubscription failed");
        }
        System.out.println("calls after bad: " + Account.calls);

        try {
            new GoodSubscription("B", -1);
        } catch (IllegalArgumentException ignored) {
            System.out.println("GoodSubscription failed");
        }
        System.out.println("calls after good: " + Account.calls);
    }
}
~~~

Output:

~~~text
Account constructor called
BadSubscription failed
calls after bad: 1
GoodSubscription failed
calls after good: 1
~~~

The lesson from the final `1`: a construction failure **does not undo** the counter increment from `BadSubscription`. `GoodSubscription` blocked bad input before incrementing the counter, yet the historical counter does not revert to `0`. If the side effect were a database write, an email, or a message, the impact would be even greater.

## 5. Exception Control Inside the Prologue

A Java 25 prologue may contain statements like `if`, `try/catch`, and local calculations valid in an **early construction context**. It is a good place to process input data before passing it to `super(...)` or `this(...)`.

### 5.1. Distinguishing Syntax Errors from Business Rule Errors

Suppose the parent constructor expects a valid `URI` and only HTTPS is accepted. Save `UriEndpointDemo.java`:

~~~java
import java.net.URI;
import java.net.URISyntaxException;

public class UriEndpointDemo {

    static class EndpointBase {
        final URI uri;

        EndpointBase(URI uri) {
            this.uri = uri;
            System.out.println("EndpointBase initialized");
        }
    }

    static final class SecureEndpoint extends EndpointBase {

        SecureEndpoint(String address) {
            URI parsed;

            try {
                parsed = new URI(address);
            } catch (URISyntaxException ex) {
                throw new IllegalArgumentException("Malformed URI", ex);
            }

            if (!"https".equalsIgnoreCase(parsed.getScheme())
                    || parsed.getHost() == null) {
                throw new IllegalArgumentException("Expected absolute HTTPS URI");
            }

            super(parsed);
        }
    }

    public static void main(String[] args) {
        try {
            new SecureEndpoint("not a valid URI %%%");
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
            System.out.println(ex.getCause() instanceof URISyntaxException);
        }

        try {
            new SecureEndpoint("http://example.org");
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
        }

        var valid = new SecureEndpoint("https://example.org/api");
        System.out.println(valid.uri.getHost());
    }
}
~~~

Expected output:

~~~text
Malformed URI
true
Expected absolute HTTPS URI
EndpointBase initialized
example.org
~~~

On the failure paths, `EndpointBase` is not initialized because both cases are rejected in the prologue.

**Exception choices:**

- `IllegalArgumentException` fits parameters violating the API contract; `Objects.requireNonNull(...)` yields a `NullPointerException` with a clear message.
- Checked exceptions such as `URISyntaxException` can be declared in `throws` for the caller to handle, or wrapped in an API-level exception **with the cause preserved**.
- Avoid `catch (Exception ex)` followed by throwing a new exception without retaining the cause; that destroys diagnostic evidence.
- When validation is a pure rule, prefer a **side-effect-free** expression or helper, making tests easier.

### 5.2. Checked Exceptions Can Still Be Declared from the Prologue

Illustrative example:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class FileConfig extends BaseConfig {
    FileConfig(Path file) throws IOException {
        String content = Files.readString(file); // May throw IOException.
        if (content.isBlank()) {
            throw new IllegalArgumentException("Empty config");
        }
        super(content);
    }
}

class BaseConfig {
    BaseConfig(String text) {}
}
~~~

This snippet is valid in Java 25: `throws IOException` describes a failure from the prologue. However, it is **not necessarily an optimal design**: reading a file is I/O; even as a read operation, it takes time, can fail, and makes the constructor harder to test. In many real applications, read, parse, and validate configuration **outside the constructor** and pass prepared data into the object. The example demonstrates language capability, not a recommendation for every constructor to perform I/O.

## 6. Important Limit: Do Not Put super(...) Inside try/catch

`super(...)` or `this(...)` is a **special constructor invocation**, not a method call that can be moved arbitrarily into blocks.

**Intentionally invalid, does not compile**:

~~~java
class Parent {
    Parent(int value) {}
}

class InvalidChild extends Parent {
    InvalidChild(int value) {
        try {
            super(value);   // Invalid: invocation is not directly in the body.
        } catch (RuntimeException ex) {
            System.out.println("Cannot catch super here");
        }
    }
}
~~~

Likewise, you cannot place `super(value)` inside `if`:

~~~java
class AnotherInvalidChild extends Parent {
    AnotherInvalidChild(int value) {
        if (value > 0) {
            super(value); // Invalid: cannot put invocation in an if branch.
        } else {
            super(0);     // Invalid: cannot have two alternative invocations in if.
        }
    }
}
~~~

**Correct approach:** validate/branch to **compute the parameter**, then write **one top-level invocation**:

~~~java
class ValidChild extends Parent {
    ValidChild(int value) {
        int normalized = Math.max(value, 0);
        super(normalized);
    }
}
~~~

If the superclass constructor does throw an exception after starting execution, the subclass constructor **has no local mechanism to catch just the `super(...)` invocation**. The exception propagates to the caller or a factory wrapping `new Child(...)`; handling, cleanup, or compensating for side effects belongs there or directly inside the class that owns the side effect.

## 7. Failure Order and Side Effects: Four Scenarios

| Where the failure occurs | Which step definitely already ran? | Can side effects remain? | Design guidance |
|---|---|---|---|
| In the prologue before invocation | Next constructor has not run yet | **Yes**, if the prologue itself performed I/O or updated shared state | Put pure validation first; avoid side effects in the prologue |
| While evaluating arguments of `super(...)` / `this(...)` | Prologue ran; target constructor may not have started | Yes, from prologue or argument evaluation | Avoid side-effecting functions in arguments |
| Inside the superclass constructor or delegated constructor | Part of the constructor chain logic may have run | Yes, from steps already executed | Superclass preserves its own invariants; factory/caller handles external cleanup |
| In instance initializers/epilogue after invocation | Superclass completed; earlier initializers may have run | **Yes**, from superclass and completed initializers | Defer publishing/registering resources; activate after object is complete |

According to **JLS §12.5**, if the prologue completes abnormally, constructor processing ends abruptly immediately; if the invocation does not complete, subsequent initializers and epilogue are skipped. If an initializer or epilogue fails, earlier completed steps are not automatically undone.

### Issues Still Occurring Even When Validation Is Early

~~~java
class ParentService {
    ParentService(String key) {
        ExternalAudit.record("constructing " + key);
        throw new IllegalStateException("remote setup failed");
    }
}

class ChildService extends ParentService {
    ChildService(String key) {
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException("key required");
        }
        super(key);
    }
}
~~~

Even though `ChildService` checks the input before `super(key)`, if `ParentService` writes an audit entry and then throws, the audit record still remains. Do not mistake "flexible constructor bodies" for a rollback mechanism for side effects at **any layer**.

In this example, `ExternalAudit` is a hypothetical service illustrating a side effect, not a built-in JDK class.

## 8. Trap: Causing Side Effects Inside the Prologue Itself

The following syntax is **permitted** sequentially, yet is usually an unsafe design:

~~~java
class Parent {
    Parent(String id) {
        System.out.println("Parent constructed: " + id);
    }
}

class RiskyChild extends Parent {
    RiskyChild(String id, int amount) {
        System.out.println("Sending notification for " + id); // Side effect!
        if (amount <= 0) {
            throw new IllegalArgumentException("invalid amount");
        }
        super(id);
    }
}
~~~

With `new RiskyChild("CUS-3", -1)`, the notification line has already been printed/recorded before `IllegalArgumentException` occurs. If `println` were replaced with sending an email, initiating a payment, or publishing a message, the side effect might be irreversible.

### Practical Principles

- **Validate first:** check inputs and invariants as early as possible.
- **Pure computation:** normalize strings, convert units, and parse in-memory data when possible; do not touch external state.
- **Do not publish the instance:** never pass `this` to callbacks, registries, listeners, or running threads before the constructor succeeds.
- **Do not allocate long-lived owned resources too early:** if sockets, files, or connections must be opened, use a lifecycle with explicit cleanup.
- **Commit last:** write to a database or send messages after the object reaches a valid state; when multiple steps are involved, use transactions, outbox patterns, or compensating actions as needed by the domain.

"Pure validation" reduces side effects; it **does not** turn a constructor into a cross-system distributed transaction.

## 9. Organizing a `this(...)` Constructor Chain to Avoid Duplicate Validation

Java 25 also permits a prologue before `this(...)`. For example, accepting a timeout in seconds while the internal constructor takes a `Duration`.

Save as `DelegatingConstructor.java`:

~~~java
import java.time.Duration;
import java.util.Objects;

public class DelegatingConstructor {

    static final class ClientPolicy {
        final String name;
        final Duration timeout;

        ClientPolicy(String rawName, long timeoutSeconds) {
            String normalized = Objects.requireNonNull(rawName).strip();

            if (normalized.isBlank()) {
                throw new IllegalArgumentException("name required");
            }
            if (timeoutSeconds <= 0 || timeoutSeconds > 300) {
                throw new IllegalArgumentException("timeout out of range");
            }

            this(normalized, Duration.ofSeconds(timeoutSeconds));
        }

        private ClientPolicy(String name, Duration timeout) {
            this.name = name;
            this.timeout = timeout;
            System.out.println("Policy initialized");
        }
    }

    public static void main(String[] args) {
        try {
            new ClientPolicy(" service ", 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
        }

        var p = new ClientPolicy(" service ", 30);
        System.out.println(p.name + ": " + p.timeout.getSeconds());
    }
}
~~~

Output:

~~~text
timeout out of range
Policy initialized
service: 30
~~~

**Key points:**

1. The outer constructor normalizes and validates values in its prologue.
2. When valid, it makes a single `this(normalized, Duration.ofSeconds(timeoutSeconds))` call.
3. The target constructor performs field assignment; if the prologue throws, the target constructor is not invoked.
4. `this(...)` is not a method that can go inside `try` or `if`; it remains a top-level constructor invocation.

Note: even a delegated constructor should uphold its own invariants. If an internal constructor has other call paths (same package, reflection, or future extensions), do not rely blindly on the assumption that every caller already validated inputs.

## 10. Early Field Initialization: New Feature and Safety Boundaries

Java 25 also permits **directly assigning certain instance fields of the class under construction** in the prologue, even though reading or generally using the instance before `super(...)` remains prohibited.

One scenario is a superclass constructor calling an overridable method:

~~~java
public class EarlyFieldAssignment {

    static class Parent {
        Parent() {
            display(); // Dispatches to override even though Child is incomplete!
        }

        void display() {}
    }

    static class Child extends Parent {
        final int code;

        Child(int code) {
            if (code < 0) {
                throw new IllegalArgumentException("invalid code");
            }
            this.code = code; // Direct assignment permitted in prologue.
            super();
        }

        @Override
        void display() {
            System.out.println("code=" + code);
        }
    }

    public static void main(String[] args) {
        new Child(42);
    }
}
~~~

Expected:

~~~text
code=42
~~~

**Why is this allowed?** The JLS / Oracle Java 25 permits a **simple assignment** to an instance field of the current class in an early construction context. However:

- You cannot **read** the field, such as `int x = this.code;` or `code++`, before the invocation.
- You cannot call instance methods like `this.display()` or `display()`, or let the `this` reference escape through normal means.
- You cannot access superclass instance fields as if the object were already initialized.
- Subclass instance variable initializers (if any) are processed **after** the superclass constructor when their turn arrives; check ordering to avoid unintended overwrites, especially for non-`final` fields.

**Safety recommendation:** permitting early field assignment does not mean a parent constructor calling overridable methods is a good pattern. A lower-risk design is still **avoiding overridable method calls in constructors**; if a hook is needed, prefer `final`/`private` methods or run operations after the object is fully constructed.

## 11. When a Constructor Needs Resources: Factory Creation and Cleanup

A Java constructor cannot catch exceptions by wrapping `super(...)` in `try/catch`. If you need to acquire a resource and then run a constructor chain that might throw, there should be a cleanup owner **outside the `new` expression**, such as a static factory.

The example below illustrates cleanup when the parent constructor fails. Save as `FactoryCleanupDemo.java`:

~~~java
import java.util.Objects;

public class FactoryCleanupDemo {

    static final class Lease implements AutoCloseable {
        private boolean closed;

        Lease() {
            System.out.println("lease opened");
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println("lease closed");
            }
        }
    }

    static class Base {
        Base(String name) {
            if ("reject".equals(name)) {
                throw new IllegalStateException("base rejected");
            }
        }
    }

    static final class ManagedClient extends Base implements AutoCloseable {
        private final Lease lease;

        private ManagedClient(String name, Lease lease) {
            super(name);
            this.lease = lease;
        }

        static ManagedClient open(String name) {
            Objects.requireNonNull(name, "name");

            // Validate before opening resources whenever possible.
            if (name.isBlank()) {
                throw new IllegalArgumentException("blank name");
            }

            Lease lease = new Lease(); // Create resource that may have side effects.
            try {
                // If super(name) throws, the catch outside "new" runs.
                return new ManagedClient(name, lease);
            } catch (RuntimeException | Error failure) {
                try {
                    lease.close();
                } catch (RuntimeException closeFailure) {
                    failure.addSuppressed(closeFailure);
                }
                throw failure;
            }
        }

        @Override
        public void close() {
            lease.close();
        }
    }

    public static void main(String[] args) {
        try {
            ManagedClient.open("reject");
        } catch (IllegalStateException ex) {
            System.out.println(ex.getMessage());
        }

        try (var client = ManagedClient.open("ok")) {
            System.out.println("client ready");
        }
    }
}
~~~

Output:

~~~text
lease opened
lease closed
base rejected
lease opened
client ready
lease closed
~~~

**Mechanism:**

- Inputs that can be checked before opening `Lease` are rejected early in the factory.
- The factory opens `Lease` and then calls `new ManagedClient(...)`.
- If `Base` throws an exception, `ManagedClient` does not complete; the factory catches the error and closes the resource **that the factory itself created**.
- If the constructor succeeds, ownership of `Lease` transfers to `ManagedClient`, and the caller closes `ManagedClient` via `try-with-resources`.

If `Lease.close()` can throw a **checked exception**, catch/suppress according to its actual signature; the example above uses a `close()` declaring no checked exceptions to focus on the ownership model. In real systems, handle cleanup errors, idempotency, and partial close outcomes as well.

**Do not confuse:** a factory does not automatically roll back database writes or emails sent by a superclass. It controls only the resources and actions that the factory **actually owns**.

### Another Option: Two-Phase Activation

Instead of having constructors open network connections, register event listeners, or start threads:

~~~text
validate input
  → new object with in-memory state
  → start()/connect()/register()
  → only upon success publish the object externally
~~~

When the `start()` phase fails, the component is responsible for cleanup and restoring deterministic state. This is often far cleaner for services, database clients, or infrastructure components with lifecycles. It also aligns naturally with dependency injection frameworks, where lifecycle management is explicitly defined.

## 12. Safe Design When Exceptions Originate from the Superclass

A subclass does not always control parent constructor behavior, especially when extending a library class.

Suppose a superclass does:

~~~java
class RemoteSession {
    RemoteSession(String endpoint) {
        registry.add(endpoint);       // Shared state already modified.
        connect(endpoint);            // May throw an exception.
    }
}
~~~

This is **conceptual illustration code** (`registry` and `connect` are not built-in Java APIs). If `connect(...)` fails, `registry.add(...)` has already occurred. A subclass using Java 25 validation before `super(endpoint)` only blocks errors **predictable from inputs**; it cannot fix transaction boundaries inside `RemoteSession`.

When you control superclass design, you should:

1. Validate parameters before causing side effects.
2. Defer registering resources or objects until configuration and initialization logic reach a valid state.
3. Use `try/finally` or `try-with-resources` at **the resource owner** to clean up on failure.
4. Ensure cleanup failures do not mask the original exception; attach cleanup errors as `suppressed` when appropriate.
5. Use transactions for transactional database work, and outbox/compensation patterns for out-of-transaction side effects (messages, emails, network).
6. Avoid calling overridable methods from constructors if doing so exposes unready state.

**Do not assume every side effect can be rolled back.** An email already sent or an event emitted to another system may require a compensating action or corrective notification rather than being "undone" with a `catch`.

## 13. Limits of the Early Construction Context

JEP 513 relaxes the "`super(...)` must be the first statement" rule without removing protections for uninitialized instances.

| Intended action in the prologue | Status in Java 25 | Reason / Resolution |
|---|---|---|
| Validate parameters with `if` | Valid | Does not need to read instance |
| Normalize parameters into local variables | Valid | Operates on inputs/locals |
| `try/catch` around parsing | Valid | Invocation stays top-level |
| Call `static` helper not using instance | Valid | Does not reference object under construction |
| `this.code = input` | Can be valid | Simple assignment to direct field of current class; obeys definite assignment |
| `int old = this.code` | Invalid before invocation | Reads instance too early |
| `this.code++` | Invalid before invocation | Involves reading before writing |
| `this.validate()` | Invalid before invocation | Calls instance method too early |
| `registry.add(this)` | Invalid before invocation | Lets `this` escape before completion |
| `super.toString()` | Invalid before invocation | Accesses superclass instance |
| `try { super(...); } catch (...) {}` | Invalid | Explicit constructor invocation must appear directly in constructor body |
| `if (...) super(...); else super(...);` | Invalid | Cannot place invocation inside branches |
| Both `super(...)` and `this(...)` invocations | Invalid | Constructor body has at most one explicit invocation |

Compiler error messages in JDK 25 may say things like "cannot reference this before supertype constructor has been called" or vary depending on context. Do not treat one specific error message string as a language rule; consult JLS §8.8.7 and §8.8.7.1 to pinpoint the exact boundaries.

## 14. Regression Testing: Do Not Run Parent Constructor on Invalid Input

To verify the "fail before superclass" property, you can write a **JUnit 5** test using a test-local counter. Assuming the project uses the same `ValidateFirst.Subscription` type defined in Section 3, create `ValidateFirstTest.java`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ValidateFirstTest {

    @BeforeEach
    void resetCounter() {
        ValidateFirst.Account.createdAttempts = 0;
    }

    @Test
    void invalidDurationNeverRunsSuperclassConstructor() {
        assertThrows(IllegalArgumentException.class,
                () -> new ValidateFirst.Subscription("CUS-1", -5));

        assertEquals(0, ValidateFirst.Account.createdAttempts);
    }

    @Test
    void validInputRunsSuperclassExactlyOnce() {
        new ValidateFirst.Subscription(" CUS-2 ", 12);

        assertEquals(1, ValidateFirst.Account.createdAttempts);
    }
}
~~~

With JUnit 5 on the test classpath and JDK 25, this test confirms an **observable invariant**: invalid input does not trigger the simulated side effect in the superclass.

In real systems:

- Do not use a **global static counter** in parallel-running tests without isolation/resetting; here it is a brief example with shared state unsuitable for parallel tests.
- Verify side effects via fakes, in-memory repositories, test adapters, or mocks where appropriate.
- Add tests for exceptions originating from the superclass: does the factory close the resource? Are the cause and suppressed exceptions preserved?
- If the side effect is an external call, avoid integration tests sending real messages or emails without a sandbox environment.

### Minimal Test Matrix

| Scenario | Input / Error | Result to Prove |
|---|---|---|
| Validation fails before `super` | `months = -5` | Correct exception type, superclass not called |
| All inputs valid | `months = 12` | Constructor chain completes, fields accurate |
| Parse error in prologue | Invalid URI | Exception preserves cause, superclass uninvoked |
| Superclass throws on its own | Parent constructor throws | Subclass constructor fails; side effects prior to throw may remain |
| Resource opened before `new` fails | Factory opened `Lease` | Factory closes resource, rethrows original exception |
| Initializer/epilogue throws | Logic after `super` throws | No valid object returned; audit prior side effects |
| `this(...)` delegation fails early | Invalid timeout | Target constructor does not run |

## 15. Common Pitfalls When Migrating Projects to Java 25

| Symptom | Cause | Fix |
|---|---|---|
| Compiler says `call to super must be first statement` | Older `javac` or `--release` configured below 25 | Check `java --version`, `javac --version`, compiler plugin/toolchain |
| Using Java 25 yet IDE reports errors | IDE language level or compiler lacks support | Update SDK and language level to 25 |
| `this`/instance methods disallowed before `super` | Early construction context restricts operations | Use only inputs/locals/static helpers, or valid simple field assignments |
| Putting `super(...)` in `try` causes error | Invalid placement of explicit constructor invocation | Move invocation to top level; catch failures outside `new` |
| Both `if` branches call `super(...)` | Constructor body forbids invocations in branches | Compute arguments via branches/conditionals, then one `super(...)` |
| Invalid input yet counter/log still changes | Side effect executed **before** validation | Move pure validation to the top of the prologue |
| Prologue validates properly yet side effects occur on failure | Superclass/initializer/epilogue had side effects before failure | Move cleanup to owner, use factory/transaction, defer external side effects |
| Resource leaks when superclass throws | Opened resource then called `new` without cleanup | Use factory owning the resource; clean up in catch/finally |
| Intermittent test failures on counter | Shared mutable test state | Reset/isolate fixture; avoid parallel tests on static counters |
| Unexpected field data after `super` | Instance initializer ran after prologue and wrote a new value | Review JLS §12.5 order; avoid redundant field overwrites |
| Parent constructor calls override while subclass unready | Dynamic dispatch happens during instantiation | Avoid overridable methods in constructors; if unavoidable, tightly control field init |
| New exception masks root cause | Catch-and-throw drops cause or cleanup throws new error | Use exception chaining and suppressed exceptions properly |

## 16. Practice Exercises

### Exercise A — Switching from Late Validation to Fail-Fast

Given two classes:

~~~java
class PaymentBase {
    PaymentBase(String accountId) {
        System.out.println("registered " + accountId);
    }
}

class PaymentRequest extends PaymentBase {
    PaymentRequest(String accountId, long cents) {
        super(accountId);
        if (cents <= 0) {
            throw new IllegalArgumentException("cents");
        }
    }
}
~~~

**Task:** move the validation `cents > 0` and non-blank `accountId` before `super(...)`. Explain what no longer happens on invalid input. During testing, do not send real payments; substitute a test-local counter or log for the side effect.

### Exercise B — Preserving the Cause of a Checked Exception

Given a constructor receiving a path or URI string, write a prologue with `try/catch` to parse it; if parsing fails, throw `IllegalArgumentException` with the original cause **before** calling the superclass constructor. Verify via `assertSame`/`assertInstanceOf` or `getCause()` that the cause is not lost.

### Exercise C — Designing Cleanup When the Parent Constructor Fails

Simulate a resource using `AutoCloseable` with `opened`/`closed` counters, where the superclass sometimes throws `IllegalStateException`. Write a factory that invokes `new` inside `try` and ensures the resource closes in `catch`; once the object succeeds, the caller closes it normally via `try-with-resources`.

### Exercise D — Distinguishing Errors from Rollback

Suppose a parent constructor increments an in-memory counter and then throws an error. Predict the counter value after a failed construction. Why does moving the subclass's validation into a prologue **fail to** undo this side effect if the error happens inside the parent class?

### Self-Assessment Questions

1. Where are the prologue and epilogue located when a constructor has `super(...)`?
2. Does an exception in the prologue prevent the parent constructor from running? When is the answer "yes"?
3. Why can you not write `try { super(...); } catch (...)` inside a constructor?
4. Can you assign `this.code = code` before `super(...)`? Can you read `this.code` at that point?
5. If `super(...)` calls a subclass's overridden method, what is the main risk?
6. If a factory opens a connection and the constructor throws an error, who is responsible for closing the connection?
7. Why does "no object was returned" not mean "no side effects occurred"?
8. When should you use a static factory or two-phase activation instead of a constructor performing heavy I/O?

## 17. Safe Design Checklist

- [ ] Project uses **JDK 25** for compiler and runtime; not relying on old preview guides.
- [ ] Input validation not needing instance state runs before `super(...)` / `this(...)`.
- [ ] Prologue favors pure operations—no sending emails/messages or creating unintended transactions.
- [ ] A constructor body has at most one explicit constructor invocation at top level.
- [ ] No reading/exposing `this` or calling instance methods in the early construction context.
- [ ] If early-assigning fields, definite assignment and post-`super(...)` initializer order are accounted for.
- [ ] Parent constructors avoid calling overridable methods whenever possible.
- [ ] Exceptions preserve causes; if cleanup fails, consider suppressed exceptions.
- [ ] Resources opened before a potentially failing step have a clear cleanup owner.
- [ ] Hard-to-reverse side effects are triggered **after the object reaches a valid state** or wrapped by appropriate transactions/compensation.
- [ ] Tests cover invalid input skipping superclass constructor, mid-construction failures, and cleanup.
- [ ] When using Maven/Gradle/IDEs, toolchain and source level both support Java 25.

## 18. Official References

- [OpenJDK JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): proposal finalized in JDK 25, covering early validation/initialization goals and restrictions.
- [Oracle JDK 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): examples of prologue before `super(...)`, early construction context, direct field assignment, and record constructors.
- [Java SE 25 JLS §8.8.7 — Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): prologue/epilogue syntax and constructor invocation limits.
- [Java SE 25 JLS §8.8.7.1 — Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7.1): rules for explicit `this(...)` / `super(...)` and early construction context.
- [Java SE 25 JLS §12.5 — Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5): processing order of prologue, invocation, instance initializers, and epilogue when exceptions occur.
- [Java SE 25 JLS §16 — Definite Assignment](https://docs.oracle.com/javase/specs/jls/se25/html/jls-16.html): rules for assigning fields and local variables in constructors.

> **Remember:** Java 25 lets constructors **validate and reject early** before `super(...)` / `this(...)`, yet **does not automatically roll back** I/O, resources, or state mutations that have already occurred. Put pure validation in the prologue; assign cleanup ownership to where resources are acquired and defer side effects until state is confirmed.
