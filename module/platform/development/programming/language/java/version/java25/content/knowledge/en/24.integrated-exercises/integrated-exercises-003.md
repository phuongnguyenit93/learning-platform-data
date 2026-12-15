# Refactoring Constructors with Input Validation and Object Invariants

## 1. Objectives and Java 25 Context

This lesson belongs to the **Integrated Exercises** chapter of the **JAVA_VERSION_JAVA25** module. The topic is designing constructors so that an object is considered valid only after initialization completes: input data is validated, values are normalized, collections are safely copied, and the class's invariants always hold.

Java 25 finalizes **Flexible Constructor Bodies — JEP 513**. Previously, a `this(...)` or `super(...)` call had to be the first statement in a constructor. Starting in Java 25, a constructor may have a restricted block of statements before that call. This section is called the *prologue*; the section after the call is the *epilogue*.

This feature helps:

- Validate parameters before the superclass constructor runs.
- Compute and prepare arguments for `super(...)` or `this(...)`.
- Initialize certain blank `final` fields of the current class before calling the superclass constructor.
- Reduce helper workarounds that only existed because of the old syntax restriction.

**JEP 513 is a finalized language feature in JDK 25**, no longer a preview. The Java 25 examples in this lesson do not need `--enable-preview`. Sample code focuses on current syntax and rules; do not use old preview syntax.

### Learning Outcomes

After this lab, you can:

1. Distinguish the prologue and epilogue of a constructor.
2. Write validation before `super(...)` and `this(...)`.
3. Compute constructor arguments using local variables and static helpers.
4. Understand the restriction against reading the instance under construction in the prologue.
5. Set blank `final` fields before `super(...)` in appropriate cases.
6. Design constructor chaining without duplicating validation.
7. Ensure classes and records preserve invariants after initialization.
8. Copy input collections to prevent callers from mutating internal state.
9. Write unit tests for invalid inputs, normalization, and defensive copying.
10. Evaluate the boundary between constructors, static factories, and business validation.

## 2. Good Constructors Must Protect Invariants

### 2.1. What Is an Invariant?

An invariant is a condition that must always hold true for every valid instance of a class after its constructor finishes. Examples:

- `accountId` is non-null, non-empty, and normalized.
- `balance` is non-negative if the business rules forbid overdrafts.
- `startDate` is not after `endDate`.
- `email` has a valid format according to application rules.
- The list of permissions is non-null and cannot be modified by external callers.
- Two related fields are always set consistently, such as `currency` and `amount`.

An object that violates an invariant can cause failures to appear in an entirely different method, making root cause analysis harder. The constructor is the right place to reject bad data before the instance is put into use.

### 2.2. Example of a Partially Checking Constructor

~~~java
public final class BankAccount {
    private final String accountId;
    private final long balance;

    public BankAccount(String accountId, long balance) {
        this.accountId = accountId;
        this.balance = balance;
    }
}
~~~

This code allows creating an instance with `accountId == null`, a blank string, or a negative balance. Every method using the account afterward would have to check these conditions itself, scattering the rules.

### 2.3. Placing Validation at the Initialization Boundary

~~~java
import java.util.Objects;

public final class BankAccount {
    private final String accountId;
    private final long balance;

    public BankAccount(String accountId, long balance) {
        String normalizedId = Objects.requireNonNull(accountId, "accountId").strip();

        if (normalizedId.isEmpty()) {
            throw new IllegalArgumentException("accountId must not be blank");
        }
        if (balance < 0) {
            throw new IllegalArgumentException("balance must not be negative");
        }

        this.accountId = normalizedId;
        this.balance = balance;
    }
}
~~~

In this example, `super()` is implicitly inserted by the compiler after an empty prologue and before the rest of the constructor. Because the class declares no superclass other than `Object`, the code is valid in current Java. However, if you need to check parameters before the superclass constructor runs, Flexible Constructor Bodies allows placing a prologue explicitly before `super(...)`.

Some guidelines for choosing exceptions:

| Situation | Common handling |
| --- | --- |
| Required parameter is null | `Objects.requireNonNull(...)` or `NullPointerException` with a message |
| Value does not satisfy valid domain | `IllegalArgumentException` |
| Existing object state forbids the operation | `IllegalStateException` in business methods |
| Resource not found during initialization | Exception matching the contract, often wrapping the I/O cause |

Do not use `assert` to validate input data from callers. Assertions can be disabled when running the JVM and are not a validation mechanism for public constructors.

## 3. Flexible Constructor Bodies: Prologue and Epilogue

### 3.1. Constructor Structure in Java 25

A constructor can take the form:

~~~java
class Child extends Parent {
    Child(Input input) {
        // Prologue: validate and prepare data
        Prepared prepared = prepare(input);

        super(prepared.value());

        // Epilogue: can use the instance after super completes
        finishSetup();
    }
}
~~~

- **Prologue:** statements before the `super(...)` or `this(...)` call.
- **Constructor invocation:** one call to `super(...)` or `this(...)`.
- **Epilogue:** statements after the constructor invocation.

A constructor can have at most one constructor invocation. You cannot call both `this(...)` and `super(...)` in the same constructor. If no explicit call is written, the compiler inserts `super()` implicitly; in that case, the statements in the constructor form the epilogue.

### 3.2. What Is Allowed in the Prologue?

The prologue and the arguments to the constructor invocation belong to the *early construction context*. At this point, the current instance is not yet finished constructing. You may:

- Read constructor parameters.
- Declare and assign local variables.
- Call static methods.
- Create intermediate values and prepare arguments for `super(...)` or `this(...)`.
- Check conditions and throw exceptions.
- Assign blank instance fields of the class currently being initialized, following definite assignment rules.

You may not read the instance under construction:

- Do not use `this` as a value.
- Do not read instance fields, even without `this`.
- Do not call instance methods.
- Do not access fields or methods of `super`.
- Do not create anonymous/inner classes in a way that requires the instance under construction.
- Do not invoke method references bound to the instance under construction.

Invalid example:

~~~java
class InvalidChild extends Parent {
    private final String name = "child";

    InvalidChild(String input) {
        if (input == null) {
            throw new IllegalArgumentException("input is required");
        }

        System.out.println(name); // Error: reading instance field before super
        validate();               // Error: calling instance method before super
        super();
    }

    private void validate() { }
}
~~~

You can call `validateInput(input)` if it is a static method that does not access the instance:

~~~java
class ValidChild extends Parent {
    ValidChild(String input) {
        validateInput(input);
        super();
    }

    private static void validateInput(String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("input is required");
        }
    }
}
~~~

### 3.3. Intentional Exception: Assigning a Blank Field Before `super`

Java 25 allows assigning a field of the instance under construction in the prologue, while disallowing reading that field's value. A common case is a blank `final` field without an initializer:

~~~java
class Parent {
    Parent() {
        describe();
    }

    void describe() {
        System.out.println("Parent");
    }
}

final class Child extends Parent {
    private final String label;

    Child(String label) {
        this.label = Objects.requireNonNull(label, "label").strip();
        super();
    }

    @Override
    void describe() {
        System.out.println(label);
    }
}
~~~

When `Parent()` calls the overridden method, the `label` field already has its value instead of its default `null`. This is a special capability of Flexible Constructor Bodies.

However, designing a superclass that calls an overridable method from its constructor is prone to initialization bugs. Prefer not calling overridable methods in superclass constructors. Use early field assignment only when integrating with an existing superclass and when you understand the exact call flow.

**Condition:** the early-assigned field must be one not already initialized by an initializer and must obey `final` definite assignment rules. Do not assign it early and then assign it again in the epilogue.

### 3.4. When Should You Use a Prologue?

Use a prologue when parameter validation or preparation needs to happen before the superclass constructor:

- The superclass opens a resource, registers a listener, or records the object during construction.
- The superclass requires an already normalized value.
- Arguments to `super(...)` require multi-step calculation.
- Invalid input must be rejected before the superclass performs side effects.
- A blank field must be assigned before `super(...)` in a specific inheritance scenario.

If there is no such requirement, a standard constructor with validation and field assignment after `super()` remains easy to read. Do not add a prologue just to use new syntax.

## 4. Integrated Problem: Refactoring Customer

### 4.1. Superclass Design

Suppose the system has a superclass that registers an entity in a registry upon construction. The subclass constructor must ensure data is valid before invoking this constructor:

~~~java
import java.util.Objects;

abstract class RegisteredEntity {
    private final String id;

    protected RegisteredEntity(String id) {
        this.id = Objects.requireNonNull(id, "id");
        EntityRegistry.register(id);
    }

    public final String id() {
        return id;
    }
}
~~~

`EntityRegistry.register` represents a system side effect (such as recording an entity or registering metadata). If the superclass were called before validating data, the side effect could occur with invalid input.

### 4.2. Subclass Constructor Using a Prologue

~~~java
import java.util.Collection;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class Customer extends RegisteredEntity {
    private final String email;
    private final List<String> tags;

    public Customer(String id, String email, Collection<String> tags) {
        String normalizedId = requireText(id, "id");
        String normalizedEmail = normalizeEmail(email);
        List<String> immutableTags = normalizeTags(tags);

        super(normalizedId);

        this.email = normalizedEmail;
        this.tags = immutableTags;
    }

    private static String requireText(String value, String name) {
        Objects.requireNonNull(value, name);
        String normalized = value.strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
        return normalized;
    }

    private static String normalizeEmail(String email) {
        String value = requireText(email, "email").toLowerCase(Locale.ROOT);
        int at = value.indexOf('@');

        if (at <= 0 || at == value.length() - 1 || value.indexOf('@', at + 1) >= 0) {
            throw new IllegalArgumentException("email must contain one non-edge @");
        }
        return value;
    }

    private static List<String> normalizeTags(Collection<String> tags) {
        Objects.requireNonNull(tags, "tags");

        return tags.stream()
            .map(tag -> requireText(tag, "tag").toLowerCase(Locale.ROOT))
            .distinct()
            .toList();
    }

    public String email() {
        return email;
    }

    public List<String> tags() {
        return tags;
    }
}
~~~

The part before `super(normalizedId)` is the prologue:

- Validates `id`, `email`, and `tags`.
- Trims leading/trailing whitespace.
- Normalizes email and tags to lowercase using `Locale.ROOT`.
- Removes duplicate tags.
- Creates an unmodifiable list using `Stream.toList()`.

Only when these steps succeed does the constructor call `super(...)`. If validation throws an exception, the `RegisteredEntity` constructor has not run and `EntityRegistry.register(...)` has not been called.

The part after `super(...)` is the epilogue. Here the constructor assigns the `final` fields of `Customer`. Once the constructor finishes, the object has valid `id`, `email`, and `tags`.

The email check in the example is only a minimal format rule for illustration. Real systems should apply domain validation policies and should not treat checking for a single `@` character as full email address verification.

### 4.3. If You Want to Assign Fields Before `super`

You can move the two `final` field assignments into the prologue:

~~~java
public Customer(String id, String email, Collection<String> tags) {
    String normalizedId = requireText(id, "id");
    this.email = normalizeEmail(email);
    this.tags = normalizeTags(tags);

    super(normalizedId);
}
~~~

This is valid because `email` and `tags` are blank `final` fields, assigned once and never read before `super(...)`. It is useful when a superclass constructor might call an overridden method that needs to read subclass fields.

If the superclass does not call overridden methods and does not need to read subclass state, assigning fields in the epilogue is usually easier to understand. Do not use early field assignment as an excuse to allow a superclass to call overridden methods in its constructor.

### 4.4. Verifying Defensive Copy

`Stream.toList()` returns an unmodifiable list. Therefore, callers cannot mutate the collection through the reference returned by `tags()`:

~~~java
Customer customer = new Customer(
    "  C-100  ",
    "  USER@EXAMPLE.COM ",
    List.of("VIP", "NEWS")
);

System.out.println(customer.id());    // C-100
System.out.println(customer.email()); // user@example.com
System.out.println(customer.tags());  // [vip, news]
~~~

If the input is a mutable collection, the list created from the stream is a new result. Modifying the source collection after the constructor returns does not alter `customer.tags()`.

Note that this is a shallow defensive copy. If a collection contains mutable objects, `toList()` does not automatically deep-copy the elements. For complex domain objects, elements also need to be immutable or copied according to their own rules.

## 5. Constructor Chaining with `this(...)`

### 5.1. Prologue Before a Same-Class Constructor

Flexible Constructor Bodies also allows validating and normalizing data before a `this(...)` call:

~~~java
public final class TenantCode {
    private final String value;

    public TenantCode(CharSequence raw) {
        String normalized = normalize(raw);
        this(normalized);
    }

    private TenantCode(String normalized) {
        this.value = normalized;
    }

    private static String normalize(CharSequence raw) {
        Objects.requireNonNull(raw, "raw");
        String value = raw.toString().strip().toUpperCase(Locale.ROOT);

        if (value.isEmpty()) {
            throw new IllegalArgumentException("tenant code must not be blank");
        }
        return value;
    }

    public String value() {
        return value;
    }
}
~~~

The constructor taking `CharSequence` normalizes the input and then delegates to the constructor taking `String`. The target constructor is responsible for assigning the field.

### 5.2. Avoiding Duplicate Validation Across Constructors

When there are multiple overloads, choose one constructor as the standard initialization point (the canonical constructor of the class by design convention):

~~~java
public final class Endpoint {
    private final URI uri;
    private final Duration timeout;

    public Endpoint(URI uri) {
        this(uri, Duration.ofSeconds(3));
    }

    public Endpoint(String uri, Duration timeout) {
        String normalized = Objects.requireNonNull(uri, "uri").strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("uri must not be blank");
        }

        this(URI.create(normalized), timeout);
    }

    public Endpoint(URI uri, Duration timeout) {
        this.uri = validateUri(uri);
        this.timeout = validateTimeout(timeout);
    }

    private static URI validateUri(URI uri) {
        Objects.requireNonNull(uri, "uri");
        if (!uri.isAbsolute()) {
            throw new IllegalArgumentException("uri must be absolute");
        }
        return uri.normalize();
    }

    private static Duration validateTimeout(Duration timeout) {
        Objects.requireNonNull(timeout, "timeout");
        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException("timeout must be positive");
        }
        return timeout;
    }
}
~~~

In this example, the overload taking `String` checks the string first and then delegates. The constructor taking `URI` performs final validation and assigns the fields. For data that can be created from multiple sources, this is the central place enforcing object invariants.

Design rules:

- Choose one constructor as the point for field assignment and final invariant enforcement.
- Convenience overloads only convert/prepare parameters and call `this(...)`.
- Do not duplicate the same complex validation across every overload.
- Do not create cyclic constructor delegation, e.g., A calling B and B calling A.
- A constructor using `this(...)` does not also call `super(...)`; the target constructor calls the superclass.

### 5.3. Checking Order and Scope

In the prologue, use only parameters and already declared local variables. Do not pass `this` into `this(...)`, do not call instance methods to compute arguments, and do not read uninitialized fields.

If validation requires external configuration or dependencies, consider a static factory that accepts those dependencies explicitly. Constructors should not look up a service locator or perform complex I/O.

## 6. Records: Compact Constructors and Component Invariants

### 6.1. Compact Canonical Constructor

A record can validate and normalize components in a compact constructor:

~~~java
import java.util.Objects;

record UserName(String value) {
    UserName {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }
}
~~~

In a compact constructor:

- No parameter list is written; record components are implicit parameters.
- You can validate and reassign component parameters.
- The compiler automatically assigns the final parameter values to component fields after the body finishes.
- Do not manually assign `this.value = value` in a compact constructor.

When `value` is normalized with `strip()`, the record stores that normalized value.

### 6.2. Noncanonical Record Constructors and Prologue

A noncanonical constructor of a record must delegate with `this(...)`; it cannot call `super(...)`. Java 25 allows placing statements before that call:

~~~java
record SizeInput(int width, int height) { }

record Size(int width, int height) {
    Size(SizeInput input) {
        Objects.requireNonNull(input, "input");

        int checkedWidth = input.width();
        int checkedHeight = input.height();

        this(checkedWidth, checkedHeight);
    }

    Size {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }
    }
}
~~~

The constructor taking `SizeInput` checks for null and extracts data into local variables before `this(...)`. The compact canonical constructor is the single place checking the final invariant of `Size`.

### 6.3. Defensive Copying in Records

Records do not automatically make collection components immutable. Copy them in the compact constructor:

~~~java
record AccessPolicy(Set<String> roles) {
    AccessPolicy {
        roles = Set.copyOf(Objects.requireNonNull(roles, "roles"));
    }
}
~~~

`Set.copyOf` creates an unmodifiable snapshot and rejects null collections or null elements. The record holds a reference to the new snapshot, not the mutable collection passed by the caller.

This is still a shallow copy. If elements are mutable objects, separate immutability/copying rules are needed for the elements.

## 7. Common Design Mistakes

### 7.1. Forgetting Explicit `super(...)` When a Prologue Is Wanted

If a constructor contains no explicit `super(...)` or `this(...)` call, the compiler implicitly inserts `super()` at the beginning of the constructor. Thus, the statements in the constructor body are the epilogue, not a prologue.

To run validation before the superclass constructor, write out even the no-arg `super()` call explicitly:

~~~java
class Child extends Parent {
    Child(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }

        super();
    }
}
~~~

If the superclass has no accessible no-arg constructor, you must call the appropriate constructor with `super(arguments...)`.

### 7.2. Calling an Instance Method in the Prologue

Wrong:

~~~java
class Child extends Parent {
    Child(String value) {
        validate(value); // Invalid if validate is an instance method
        super();
    }

    private void validate(String value) { }
}
~~~

Right:

~~~java
class Child extends Parent {
    Child(String value) {
        validate(value);
        super();
    }

    private static void validate(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
    }
}
~~~

If a helper needs instance state to determine validity, redesign the input data or perform that check in the epilogue before the object is published.

### 7.3. Calling the Superclass Before Validating Input

If the superclass constructor opens a file, registers a listener, or creates a resource, calling it before validation can leave side effects when subclass input is invalid.

Use a prologue to check any conditions that can be verified independently of the instance before `super(...)`. However, a prologue does not automatically roll back side effects. If the epilogue still has steps that can fail after the superclass has created a resource, design cleanup/transactions or use a static factory to orchestrate the lifecycle.

### 7.4. Letting `this` Escape Before the Constructor Finishes

Do not register `this` in a registry, event listener, static collection, or another thread before all field invariants are established. Do not start a thread from a constructor if that thread could observe the instance before the constructor ends.

An object published prematurely can be seen by other threads in a partial state. Finish initialization first and publish the instance from a factory or lifecycle method.

### 7.5. Duplicating Validation in Every Overload

If every constructor overload normalizes and validates separately, rules can drift over time. Use `this(...)` to funnel data into one canonical constructor and let only that constructor assign fields.

If overloads have genuinely different semantics, extract static factories with descriptive names instead of using confusing boolean flags.

### 7.6. Using Constructors to Do Too Much Work

A constructor should establish initial state and invariants. Avoid:

- Making HTTP/database calls to load data.
- Reading large configuration files or loading models.
- Registering multiple external callbacks before the object is complete.
- Starting background threads.
- Running long business workflows.
- Looking up dependencies from a global service locator.

These operations can fail, block, or require retries. Place them in a factory/service that can express timeouts, exceptions, cleanup, and observability clearly.

## 8. Unit Tests for Validation and Invariants

You can use JUnit Jupiter to verify constructor contracts. For example, using the `Size`, `UserName`, and `AccessPolicy` records built earlier:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.HashSet;
import java.util.Set;

import org.junit.jupiter.api.Test;

class ConstructorInvariantTest {

    @Test
    void rejectsInvalidDimensions() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new Size(0, 10)
        );
    }

    @Test
    void normalizesRecordComponent() {
        UserName name = new UserName("  Alice  ");

        assertEquals("Alice", name.value());
    }

    @Test
    void rejectsBlankRecordComponent() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new UserName("   ")
        );
    }

    @Test
    void copiesMutableInputCollection() {
        Set<String> input = new HashSet<>(Set.of("reader"));
        AccessPolicy policy = new AccessPolicy(input);

        input.add("admin");

        assertEquals(Set.of("reader"), policy.roles());
    }

    @Test
    void exposesUnmodifiableCollection() {
        AccessPolicy policy = new AccessPolicy(Set.of("reader"));

        assertThrows(
            UnsupportedOperationException.class,
            () -> policy.roles().add("admin")
        );
    }
}
~~~

This test suite checks both invalid inputs and post-construction behavior. A constructor protects its invariants when callers cannot create an invalid object or mutate internal state through the source collection.

For the `Customer` class, add tests verifying that:

- Blank `id` and `email` are rejected.
- Null or blank tags are rejected according to contract.
- Tags are normalized and deduplicated.
- `EntityRegistry.register(...)` is not called when prologue validation fails.
- Upon successful construction, the registry receives only the normalized ID.

If the registry is a real dependency, inject an abstraction or use a test double rather than relying on static global state.

## 9. Integrated Practice: Building Safe Customer and Subscription Models

### 9.1. Business Requirements

Build a subscription system model with these rules:

- Customer ID is required, with leading/trailing whitespace stripped.
- Email is required and normalized per application policy.
- Tag set is non-null, contains no null/blank elements, and has no duplicates.
- Start date and end date must be valid.
- Amount is non-negative and currency belongs to the supported list.
- Collections are stored as unmodifiable snapshots.
- Subclass constructors must validate data before calling a superclass with side effects.

### 9.2. Part A — Define Invariants

Write down invariants before writing constructors. For example:

| Property | Invariant |
| --- | --- |
| `customerId` | Non-null, non-blank, stripped |
| `email` | Non-null, non-blank, normalized |
| `tags` | Non-null, unmodifiable, no null/blank, no duplicates |
| `startDate` | Non-null |
| `endDate` | Non-null, not before startDate |
| `amount` | Non-null, non-negative signum |
| `currency` | Non-null, within supported currencies |

Do not mix syntactic rules with business rules. For instance, email format can be checked in the constructor, whereas whether email ownership has been verified is business state requiring its own workflow.

### 9.3. Part B — Use a Prologue to Prepare Superclass Arguments

Create a subclass receiving raw data. In the prologue:

1. Validate customer ID.
2. Normalize ID.
3. Validate other independent parameters.
4. Create defensive copies for collections.
5. Call `super(normalizedId)` only after all required validation passes.

Ensure the superclass constructor receives only the normalized ID. If the superclass has side effects, verify that invalid inputs do not trigger those side effects.

### 9.4. Part C — Centralize Invariants in the Canonical Constructor

Create an overload accepting `CharSequence` or an input DTO. This overload only reads input, normalizes it, and calls `this(...)`. The target constructor:

- Calls the superclass.
- Assigns all `final` fields.
- Does not repeat the same validation if data is already guaranteed by internal contract.
- Does not publish `this` before completion.

You may keep defensive validation on public constructors if they are API boundaries. Private/internal constructors can receive already normalized data from a factory, provided no untrusted caller can bypass validation.

### 9.5. Part D — Create a Record Value Object

Create `SubscriptionPeriod` as a record:

~~~java
import java.time.LocalDate;
import java.util.Objects;

record SubscriptionPeriod(LocalDate start, LocalDate end) {
    SubscriptionPeriod {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");

        if (end.isBefore(start)) {
            throw new IllegalArgumentException("end must not be before start");
        }
    }
}
~~~

Create an overload taking an input DTO and delegating to the canonical constructor via `this(...)` after checking for null input and preparing local variables. Do not write `super(...)` in a record constructor.

### 9.6. Part E — Testing

Write tests for:

- Null, empty, and whitespace-padded IDs.
- Null, blank, and malformed emails per the chosen policy.
- Null tag set, null elements, blank elements, and duplicate tags.
- End date before start date.
- Negative amount and unsupported currency.
- Source collection mutated after constructor returns.
- Collection returned from getter being unmodifiable.
- Superclass not receiving invalid input.
- Every overload enforcing the same invariants for equivalent data.

### 9.7. Completion Criteria

The lab passes when:

1. No instance violating invariants can be created through any public constructor.
2. Inputs are normalized once under a consistent contract.
3. The superclass runs only after prologue validation.
4. All `final` fields are assigned exactly once.
5. No mutable reference from a caller alters internal state unexpectedly.
6. Record components are validated in compact constructors.
7. Unit tests prove both valid and invalid cases.
8. Code requires no preview flag on JDK 25.

## 10. When to Use Constructor, Static Factory, or Builder?

| Creation mechanism | Best used when | Caveats |
| --- | --- | --- |
| Constructor | Required inputs, clear rules, direct instantiation | Use validation to protect invariants |
| Static factory | Descriptive name needed, choosing implementations, returning cached/special instances, or multi-step coordination | Can throw checked exceptions and call dependencies |
| Builder | Many optional parameters, multi-step configuration, or fluent API desired | `build()` must still enforce final invariants |
| Record compact constructor | Value object with fixed components | Normalize/validate components before implicit assignment |

Flexible Constructor Bodies expands what constructors can do, but does not replace static factories or builders. If object creation requires calling a database, checking permissions, resolving dependencies, or opening multiple resources, a factory/service usually expresses the lifecycle more clearly.

## 11. Constructor Review Checklist

### Input and Invariants

- [ ] Every required parameter is checked for null.
- [ ] Strings are normalized according to clear rules.
- [ ] Ranges and relationships between parameters are checked.
- [ ] Exceptions reflect the exact category of invalid input.
- [ ] `assert` is not used in place of validation.

### Flexible Constructor Body

- [ ] Prologue uses only parameters, local variables, and static helpers.
- [ ] No fields are read and no instance methods are called before `super(...)`/`this(...)`.
- [ ] Explicit constructor call is present when a prologue is needed.
- [ ] Only one constructor invocation exists.
- [ ] Blank `final` fields are assigned at most once if assigned before `super(...)`.
- [ ] Early field assignment is not abused to mask dangerous superclass constructors.

### Object Lifecycle

- [ ] `this` does not escape before the constructor completes.
- [ ] No I/O or long workflows are executed in constructors.
- [ ] Input collections are defensively copied.
- [ ] Mutable elements are handled under an explicit policy.
- [ ] Constructor chaining funnels into a single field-assignment point.
- [ ] Record compact constructors do not manually assign `this.component`.

### Testing and Build

- [ ] Tests cover null, blank, range, and boundary cases.
- [ ] Tests cover normalization and defensive copying.
- [ ] Tests cover constructor overloads.
- [ ] Tests prove the superclass does not run when prologue validation fails.
- [ ] Compiles on JDK 25 or later without preview enabled for JEP 513.

## 12. Self-Assessment Questions

1. Which JEP finalizes Flexible Constructor Bodies in JDK 25?
2. How do the prologue and epilogue differ?
3. Why does a constructor need clear invariants?
4. When do you need to write an explicit `super()` to have a prologue?
5. What data is a prologue allowed to read?
6. Why cannot a prologue call instance methods?
7. Can static helpers be called in a prologue?
8. Under what conditions can a blank `final` field be assigned before `super(...)`?
9. Why can't a field just assigned in the prologue be read in the prologue?
10. When should `this(...)` be used to centralize initialization logic?
11. Why should constructor chaining avoid duplicating validation?
12. When does a record compact constructor assign component fields?
13. Why should you not manually assign `this.component` in a compact constructor?
14. How must a noncanonical record constructor delegate?
15. How do `List.copyOf` or `Stream.toList()` help protect collection invariants?
16. How does a shallow defensive copy differ from a deep copy?
17. Why should `this` not be published before a constructor completes?
18. Why shouldn't constructors make HTTP or database calls?
19. When is a static factory more appropriate than a constructor?
20. What tests prove an object cannot be constructed in an invalid state?

## 13. References

- [OpenJDK JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): scope and goals of the feature finalized in JDK 25.
- [Oracle Java 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): prologue, epilogue, early construction context, field assignment before `super(...)`, and record constructors.
- [Java Language Specification, Java SE 25 — Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8): constructor body syntax, constructor invocations, and definite assignment rules.
- [Oracle Java 25 — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): canonical constructors, compact constructors, and component fields.
- [Java SE 25 API — Objects](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html): `requireNonNull` and null-checking helpers.
- [Java SE 25 API — List](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): `copyOf` and unmodifiable collections.
- [Java SE 25 API — Set](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html): `copyOf` and immutable set contract.
