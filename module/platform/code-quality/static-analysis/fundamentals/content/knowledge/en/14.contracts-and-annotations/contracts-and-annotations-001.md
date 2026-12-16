# API Contracts, Preconditions, Postconditions, and Invariants

A Java method can **compile validly** yet still be called incorrectly, return an unexpected result, or corrupt object state. To evaluate such cases, we need to know the **contract** between the API provider and the API consumer: *what must the caller guarantee before calling, what does the method commit to upon completion, and what state must be maintained?*

In the **Contracts and Annotations** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, this concept is especially important for **static analysis of Java source code and bytecode**. An analyzer can leverage contracts to reason about control flow, data flow, nullness, value ranges, exception likelihood, and untrusted data propagation paths. However, the tool can only reason reliably when the contract **matches the implementation and is applied on the right call paths**. An annotation written in code does not by itself turn an assumption into a runtime guarantee.

Lesson objectives:

- Distinguish **preconditions**, **postconditions**, and **invariants**.
- Understand how to write an accurate API contract for inputs, results, exceptions, and side effects.
- Read Hoare notation `{P} C {Q}`, distinguishing *partial correctness* proofs from termination proofs.
- Analyze a stateful Java class to prove that constructors and methods preserve invariants.
- Know when the Java compiler, runtime checks, annotations, frameworks, or static analyzers actually **enforce/check** a contract.
- Detect flawed assumptions that can cause **false positives** or **false negatives**, and integrate appropriate rules into the IDE, build, and CI.

## 1. An API contract is a conditional promise

An API does not consist solely of a name, parameters, and a return type. A contract can describe properties that **cannot be adequately expressed by the standard Java type system**, such as a parameter having to be positive, a list being non-empty, a call having to occur inside a transaction, or a return value never being `null`.

| Component | When to evaluate | Question | Example |
| --- | --- | --- | --- |
| **Precondition — P** | Before the operation starts | What must the caller provide/maintain? | `quantity > 0` and `quantity <= available` |
| **Postcondition — Q** | When the operation **completes normally** | What does the implementation commit to? | Remaining quantity equals the old quantity minus `quantity` |
| **Invariant — I** | At specified points/boundaries | What property must always be preserved? | `0 <= used && used <= capacity` |
| **Exceptional postcondition** | When the operation terminates with an exception | Which exceptions can occur and what is the resulting state? | Invalid input throws `IllegalArgumentException` before modifying state |
| **Frame condition / effects** | Throughout the operation | Which storage locations may change? | Only `used` is updated, `capacity` does not change |

**Conditional contract:** If the caller satisfies P and the relevant environmental assumptions, the implementation is obligated to satisfy Q upon normal termination while maintaining I at the points specified by the contract. If P is false, **Q cannot be automatically applied**; the outcome for invalid input must be defined separately if the API wants to commit to how it handles it.

An API contract may appear in JavaDoc, interfaces, annotations, a separate specification, tests, or directly in input-checking code. However, **having written documentation** does not mean **a tool already checks it** or that **the runtime will enforce** that contract.

## 2. Preconditions: the caller's responsibility

Consider a simple calculation:

```java
static int incrementNonnegative(int value) {
    return value + 1;
}
```

If the API wants the result to always be a positive integer and **not overflow `int`**, the appropriate precondition is:

\[
P:\quad 0 \le value < Integer.MAX\_VALUE
\]

For inputs satisfying P, the result is `value + 1`, which lies in `[1, Integer.MAX_VALUE]`. However, **the current code does not check P**. If the caller passes `Integer.MAX_VALUE`, `int` addition overflows to `Integer.MIN_VALUE` under Java semantics, violating the postcondition "positive result".

To make the API detect invalid calls itself, add a guard:

```java
static int incrementNonnegative(int value) {
    if (value < 0 || value == Integer.MAX_VALUE) {
        throw new IllegalArgumentException("value must be in [0, MAX_VALUE)");
    }
    return value + 1;
}
```

Now we can describe two paths:

- **Normal completion path:** `0 <= value < Integer.MAX_VALUE`, the result is `value + 1` and `result > 0`.
- **Invalid input path:** the method proactively throws `IllegalArgumentException` before computing the result.

**Precondition** and **guard** are not synonyms. A precondition is **a condition in the specification**; a guard is **a runtime checking mechanism**. Many APIs place the responsibility for checking preconditions on the caller, whereas APIs at boundaries receiving untrusted data should usually have explicit validation.

### When is a precondition poor design?

An overly strong precondition can make an API difficult to use or mask a design flaw. For example, "the caller must know beforehand that the account has a non-negative balance, is not modified by another thread, and always exists" is a hard commitment to keep if the balance is shared and mutated elsewhere. Instead of imposing an unrealistic condition, the API can use an **atomic method**, checking and updating within the same synchronization scope or transaction.

Choosing P is a **decision about responsibility**; not every check should be pushed onto the caller.

## 3. Postconditions: promises about results and state

A postcondition describes what holds **after the operation terminates normally**. It can specify:

- Return value, for example `result != null`.
- Relationship with parameters, for example `result >= 0`.
- Relationship between **before and after state**, for example `used_after = used_before + quantity`.
- Changes to certain fields/objects, or a commitment **not** to modify them.
- Completed side effects, if that can genuinely be guaranteed.

Example transformation function:

```java
static String normalized(String input) {
    Objects.requireNonNull(input, "input");
    return input.strip();
}
```

The contract can be written as:

```text
Precondition on the normal path:
    input != null

Normal postcondition:
    result != null
    result.equals(input.strip())

Exceptional behavior when input == null:
    throws NullPointerException via Objects.requireNonNull
```

For a non-null reference, `String.strip()` returns a non-null `String`. Calling `Objects.requireNonNull` enforces the input condition at runtime and creates an exception path when it fails.

**Do not confuse a postcondition with the expected outcome "if nothing unusual happens."** If a method calls the network or a database, the result can also depend on timeouts, transactions, I/O errors, and retry mechanisms. In that case, the contract must explicitly document the success branch, the failure branch, and which side effects have or have not been committed.

### Pre-call values: `old` and snapshots

In contract documentation, the notation `old(x)` usually refers to the value of `x` **at the start of the operation**, not a built-in Java function. For example:

\[
Q:\quad used = old(used) + requested
\]

It means that upon normal completion, the current value of field `used` equals its pre-call value plus the requested amount. When writing tests, you can manually save a snapshot before the call for comparison; such a test only verifies **a few specific cases**, not a general proof.

```java
int before = pool.used(); // Assuming the API has a read-only accessor
pool.reserve(2);
assertEquals(before + 2, pool.used());
```

In this snippet, `assertEquals` is an assertion from a testing library (such as JUnit) after an appropriate import; it is not contract syntax natively understood by Java.

## 4. Invariants: properties that must be preserved

An **object invariant** is a property that must hold at **specified points** in an object's lifecycle. For example:

```text
capacity >= 0
0 <= used <= capacity
```

It is stronger than a single postcondition: we want this condition to hold after object creation and after valid public operations.

A **loop invariant** is a property that holds at the start (or a standard defined point) of each loop iteration; it helps prove the loop's outcome. The two kinds of invariants are related but **not identical**: an object invariant speaks about the state of an entity, whereas a loop invariant speaks about the state within a computation process.

### An object invariant does not necessarily hold at every intermediate statement

Suppose a method updates two fields simultaneously and only guarantees the invariant at **method boundaries**. During execution, an intermediate assignment may temporarily break the invariant, and the subsequent assignment restores it. This can be acceptable in a **single-threaded model with no observation of intermediate state**, when permitted by the contract.

However, if there are callbacks, calls to methods that can observe the object, intervening exceptions, or another thread reading unsynchronized state, that temporary state becomes a problem. Therefore, you must define **at which points the invariant is required to hold** and consider reentrancy, concurrency, and exceptions.

Do not use the phrase "the invariant holds at all times" as a universal claim without qualifying the observation points.

## 5. Complete Java example: contract of a ticket pool

Consider a class tracking the number of reserved tickets:

```java
public final class TicketPool {
    private final int capacity;
    private int used;

    public TicketPool(int capacity) {
        if (capacity < 0) {
            throw new IllegalArgumentException("capacity must be nonnegative");
        }
        this.capacity = capacity;
        this.used = 0;
    }

    public void reserve(int requested) {
        if (requested <= 0 || requested > capacity - used) {
            throw new IllegalArgumentException("invalid reservation");
        }
        used += requested;
    }

    public int remaining() {
        return capacity - used;
    }

    public int used() {
        return used;
    }
}
```

Analysis assumptions: the object is not modified via reflection/JNI or out-of-model mechanisms; the example only considers **sequential access**, with no protection for concurrent calls. All operations that modify `used` go through `reserve`.

### 5.1. Contract of the constructor

**Precondition for the successful creation path:** `capacity >= 0`. On input `capacity < 0`, the constructor throws `IllegalArgumentException`, so no successfully initialized `TicketPool` instance is handed to the caller.

**Postcondition on successful creation:**

\[
this.capacity = capacity \quad\land\quad this.used = 0
\]

From which the invariant follows:

\[
I:\quad 0 \le used \le capacity
\]

because `capacity >= 0` and `used = 0`.

### 5.2. Contract of `reserve`

Before the method, assume I holds. For the operation to complete normally:

\[
P:\quad requested > 0 \;\land\; requested \le capacity - used
\]

After executing `used += requested`:

\[
Q:\quad used = old(used) + requested
\quad\land\quad capacity = old(capacity)
\]

Checking preservation of I:

1. From I, `used >= 0`.
2. From P, `requested > 0`, so `used + requested >= 0`.
3. From P, `requested <= capacity - used`, which implies `used + requested <= capacity`.
4. Since `0 <= used <= capacity <= Integer.MAX_VALUE` and the sum does not exceed `capacity`, the addition `used + requested` **does not overflow `int`** on the normal path.

Thus after a successful operation, `0 <= used <= capacity` still holds. This is an **invariant preservation argument** based on both the guard and Java value ranges, not merely on the method name.

### 5.3. Behavior when the precondition fails

In `reserve`, the check happens **before** the statement modifying `used`. If `requested <= 0` or exceeds the remaining tickets, the method throws `IllegalArgumentException` and `used` has not been modified by this method.

This is a useful **exceptional postcondition**:

```text
If the guard detects invalid requested:
    throw IllegalArgumentException
    used_after == used_before
    capacity_after == capacity_before
```

This commitment is based on **the specific code** and the sequential access assumption. It does not mean every method that throws an exception automatically rolls back state.

### 5.4. Contract of `remaining`

`remaining()` does not write any field on the normal path. From the invariant `0 <= used <= capacity`, it follows that:

\[
0 \le capacity-used \le capacity
\]

So the normal postcondition is:

```text
result == capacity - used
result >= 0
Does not modify the state of TicketPool
```

Making `remaining` read-only helps callers reason more easily, but it **does not provide synchronization**. If threads access `used` concurrently, a separate concurrency contract must be designed rather than assuming a check result at one instant remains valid when another thread calls `reserve`.

## 6. Expressing with Hoare logic: `{P} C {Q}`

A **Hoare triple** has the form:

\[
\{P\}\ C\ \{Q\}
\]

Where:

- `P`: precondition.
- `C`: statement / program fragment.
- `Q`: postcondition.

In the traditional **partial correctness** sense, the triple states: *if P holds before executing C and C terminates normally, then Q holds after execution*. The triple itself **does not assert that C always terminates**.

Example:

\[
\{x\ge0 \land x<Integer.MAX\_VALUE\}
\quad x=x+1 \quad
\{x>0\}
\]

If the statement in the example is interpreted as a Java `int` assignment, the precondition rules out overflow and makes the assertion true.

### Partial correctness and total correctness

| Concept | Guarantee expressed | What is missing? |
| --- | --- | --- |
| **Partial correctness** | If the operation terminates normally, the postcondition holds | Does not guarantee that the operation will terminate |
| **Total correctness** | The operation terminates and satisfies the postcondition under the assumptions | Requires an additional termination proof, and clear definition of which termination paths count |
| **Exception-aware contract** | Separately describes the normal path and exception paths | Needs an accurate model of exception types and post-exception state |

With Java, care is needed because statements can **throw exceptions**. A specification that only states a normal postcondition usually says nothing about the final state of exception paths. Richer logics/provers may use multiple postconditions per outcome, or model exception edges in the CFG.

### Weakest precondition: reasoning backward from the postcondition

To make the statement `x = x + 1` guarantee `x > 0` after execution, we can substitute `x` in the postcondition with the right-hand-side expression:

\[
wp(x := x+1,\ x>0) \ \text{(over mathematical integers)}
\quad \equiv\quad x+1>0
\]

However, with **overflowing Java `int`**, computing `wp` must use bit-vector semantics or include preconditions that prevent overflow. For instance, `x >= 0 && x < Integer.MAX_VALUE` is strong enough to prove a positive result without overflow, even though it is not the weakest condition across all `int` values.

Key point: tools can **go forward** (*forward data-flow*) or **derive requirements backward** (*backward reasoning*) to determine what the caller must guarantee.

## 7. Loop invariants: initialization, preservation, and deriving the result

Consider the Java code:

```java
static int sumUpTo(int limit) {
    if (limit < 0 || limit > 1_000) {
        throw new IllegalArgumentException();
    }

    int sum = 0;
    int i = 0;

    while (i < limit) {
        i++;
        sum += i;
    }
    return sum;
}
```

A useful loop invariant at the start of each condition check is:

\[
I:\quad 0\le i\le limit
\quad\land\quad
sum = \frac{i(i+1)}{2}
\]

**Three proof obligations:**

1. **Initialization:** before the loop, `i = 0` and `sum = 0`, so I holds.
2. **Preservation:** if I holds, `i < limit`, and the loop body executes, `i` increments by one and `sum` adds the new value of `i`. We have:

   \[
   sum'=\frac{i(i+1)}{2}+(i+1)=\frac{(i+1)(i+2)}{2}
   \]

   and since `i < limit` before the iteration, `i + 1 <= limit`, so I continues to hold.
3. **Loop termination:** when the condition `i < limit` is false and I holds, because `i <= limit` we get `i == limit`. Hence `sum = limit(limit+1)/2`.

The input bound `limit <= 1000` caps the maximum sum at 500,500, which fits within `int`. Therefore, the arithmetic in this Java implementation does not overflow. If this bound were removed, the formula over **mathematical integers** would not by itself prove the Java `int` result accurate.

A **ranking function** that can be used to prove loop termination is `limit - i`: upon entering the loop body it is a positive integer, and it decreases by 1 each iteration while `limit` remains constant. This is the **termination** obligation complementing the partial correctness proof.

## 8. Frame conditions: what is the API allowed to modify?

Knowing `Q` about the return value is **not enough** when the program has a mutable heap.

```java
static int getAndAdvance(Counter counter) {
    int before = counter.value;
    counter.value++;
    return before;
}
```

Assume `counter != null` has been checked. The postcondition "`result == old(counter.value)`" is true but **omits** that the function mutates `counter.value`. The caller also needs to know:

```text
result == old(counter.value)
counter.value == old(counter.value) + 1
Does not modify other fields of Counter
```

This is a **side-effect contract** or *frame condition*. In some specification systems, it can be expressed as a set of memory locations permitted to be written (*modifies/assignable clause*).

### Why aliasing makes contracts harder

```java
Counter first = new Counter();
Counter second = first;

getAndAdvance(first);
int current = second.value; // Update is observed
```

If `first` and `second` alias the same object, the promise "only modifies `first.value`" can still change the value read through `second.value`. It does not mean `second` is a distinct, unchanged object. Interprocedural analysis must combine **frame contracts** with **points-to/alias analysis** to know where side effects take place.

A **non-modification condition** must also state its scope clearly: "does not modify direct fields of the object" does not necessarily mean "does not modify any object reachable through reference fields." Contracts over the **heap graph** must distinguish the host object from referenced objects.

## 9. Annotations express contracts, but who reads them?

In Java, an annotation is **metadata** with explicit syntax. Its practical meaning depends on the compiler, annotation processor, IDE, analyzer, framework, or runtime code **designed to consume that annotation**.

| Expression mechanism | Automatically enforced by Java/JVM? | Practical meaning |
| --- | --- | --- |
| `@Override` | Java compiler checks override rules | This is an annotation with well-defined language semantics |
| `@Deprecated` | Compiler/IDE may warn optionally | Does not prevent runtime calls to the API |
| Jakarta Validation `@NotNull` | **No**, not automatically just because the annotation is present | Requires a bean validation step triggered by the caller/framework |
| Nullness annotations for static analyzers | Depends on supporting tool and configuration | Usually enriches value assumptions; does not inject guards by default |
| Java `assert condition;` | Typically disabled by default unless assertions are enabled at runtime | Should not be used as a guard for public API inputs |
| `Objects.requireNonNull(value)` | **Yes:** this is a Java call checked at execution time | Throws NPE if the value is null on the path reaching the statement |
| `if (...) throw ...` | **Yes:** if execution reaches the condition and it evaluates to true | Enforces the contract with concrete code |

This table avoids two opposite misconceptions: **annotations are not useless**, because tools can leverage them for checking; yet **annotations do not automatically turn into runtime guards** without a component that consumes them.

### Nullness annotations in static analysis

Example of contract intent (illustrative syntax, without picking a specific nullness library):

```java
// Assume @NonNull is defined and the analyzer understands its meaning correctly.
@NonNull String findName(@NonNull String id);
```

An analyzer can treat this as:

- Caller precondition: `id != null`.
- Postcondition on normal return: `result != null`.

If a caller invokes `findName(null)`, the tool can warn of a **precondition violation**. If the implementation actually has a `return null;` path, a tool checking the implementation can report a **postcondition violation**.

However, if the analyzer **trusts the annotation without checking the implementation**, an incorrect annotation can mask downstream NPE bugs. Therefore, a quality process needs to distinguish **declared contracts**, **statically verified contracts**, and **runtime-enforced contracts**.

## 10. Jakarta Bean Validation and Spring: contracts at the boundary

Consider a DTO using Jakarta Validation:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Min;

public record CreateOrderRequest(
        @NotBlank String customerId,
        @Min(1) int quantity
) {}
```

The two annotations state **intended constraints**: `customerId` must not be null/empty/whitespace according to `@NotBlank`, and `quantity >= 1`. However, this snippet **does not automatically prevent** all invalid calls:

```java
CreateOrderRequest request = new CreateOrderRequest("", 0);
```

Java does not automatically trigger Bean Validation when a record constructor is invoked with the syntax above. To check it, there must be a **Validator explicitly invoked**, or an integration/framework that triggers validation at a specific boundary. Example of an explicit check:

```java
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ConstraintViolation;
import java.util.Set;

try (var factory = Validation.buildDefaultValidatorFactory()) {
    Validator validator = factory.getValidator();

    CreateOrderRequest request = new CreateOrderRequest("", 0);
    Set<ConstraintViolation<CreateOrderRequest>> violations =
            validator.validate(request);

    if (!violations.isEmpty()) {
        throw new IllegalArgumentException("Invalid order request");
    }
}
```

To run the example, the application must have a Jakarta Validation provider and the required dependencies; the snippet uses `var` and `record` from the corresponding Java versions. Creating a `ValidatorFactory` per request is not recommended in a real application; the example only illustrates that **validation is an invoked operation**, not an automatic mechanism.

In Spring MVC, a handler may declare:

```java
@PostMapping("/orders")
ResponseEntity<Void> create(@Valid @RequestBody CreateOrderRequest request) {
    service.create(request);
    return ResponseEntity.accepted().build();
}
```

In an appropriate Spring configuration, binding and validation can be triggered when the request passes through the **HTTP path**. However, if a direct Java call to `service.create(...)` bypasses that validation step, **one must not infer** that the DTO annotations have always been enforced.

**Points to verify:** where the annotation sits, which component processes it, which validation groups apply, through which paths the handler/service is invoked, and whether data conditions can change after validation. A static analyzer relying on framework contracts must state or model these premises.

## 11. Do not use Java `assert` in place of a public input contract

Consider:

```java
static int divide(int total, int divisor) {
    assert divisor != 0 : "divisor must not be zero";
    return total / divisor;
}
```

In a typical JVM when assertions are not enabled, `assert` does not execute the check. If `divisor == 0`, integer division still causes `ArithmeticException`. If assertions are enabled (e.g., via runtime option `-ea`), the code may throw `AssertionError` earlier.

For **untrusted input** or public API preconditions that require runtime enforcement, use a guard:

```java
static int divide(int total, int divisor) {
    if (divisor == 0) {
        throw new IllegalArgumentException("divisor must not be zero");
    }
    return total / divisor;
}
```

`assert` remains useful for **internal assumptions** that must hold if the program is written correctly, where enabling/disabling assertions does not alter the API's safety obligations. However, authorization checks, request validation, or a condition preventing dangerous operations **should not depend on whether `assert` is enabled or disabled**.

## 12. Contracts under inheritance: do not disappoint existing callers

A subclass overriding a method must pay attention to **behavioral subtyping** and the **Liskov Substitution Principle**. If an object of a subtype is passed where a base type is expected, a caller relying on the base contract must still be able to use it properly.

Contract thinking:

- **Do not strengthen preconditions** relative to the base contract: the subtype must not reject inputs that the base promised to accept.
- **Do not weaken postconditions**: the subtype must uphold at least what the base commits to upon normal completion.
- **Preserve relevant invariants** and side-effect/exception rules that base callers have the right to rely on.

Example of a flawed design with respect to contracts:

```java
interface Formatter {
    // Contract: accepts every non-null String; returns non-null String.
    String format(String input);
}

final class RestrictiveFormatter implements Formatter {
    @Override
    public String format(String input) {
        Objects.requireNonNull(input);
        if (input.isBlank()) {
            throw new IllegalArgumentException("blank input");
        }
        return input.trim();
    }
}
```

If `Formatter`'s contract **accepts every non-null string**, including `""` and `"   "`, then `RestrictiveFormatter` has **added** a "must not be blank" requirement. A caller promised support for whitespace strings by the base contract may be rejected by the subtype.

The fix is to keep the base contract, or redefine the requirement directly in the base interface and apply it consistently across all implementations. The fact that code **compiles** does not prove that it preserves the behavioral contract.

### Return values and nullness

Suppose the base API guarantees a `NON_NULL` return. A subtype must not relax the promise to "may be null" if callers rely on the base to dereference safely. Conversely, a subtype returning a guaranteed non-null result when the base permits null is usually a **stronger postcondition**, beneficial to callers, provided it does not break other obligations.

The Java compiler only checks **language-defined override rules** such as compatible return types and checked exception bounds. The standard compiler does not automatically prove all business preconditions, invariants, or postconditions of every implementation.

## 13. Contracts on exception paths: do not assume automatic rollback

A normal postcondition typically **does not apply** if the method throws an exception. Consider:

```java
final class Ledger {
    private int processed;

    void process(String input) {
        processed++;              // State already modified
        Objects.requireNonNull(input);
        // Process input...
    }
}
```

If `input == null`, the method throws `NullPointerException` after `processed` **has already been incremented**. One cannot infer that "if an exception occurs, state is unchanged."

The guard can be moved earlier:

```java
void process(String input) {
    Objects.requireNonNull(input, "input");
    processed++;
    // Process input...
}
```

On the **null path at the guard**, `processed` has not yet been modified. However, if operations **after** `processed++` throw an exception, state can still have changed. To have an "all errors roll back" contract, a design ensuring appropriate **exception safety** is needed: validate before any side effects, compute on a copy and then commit, or use a clearly scoped transaction/compensation mechanism.

### Transactions are also conditional contracts

`@Transactional` in Spring can attach transactions to call paths properly intercepted by the framework. It is not Java syntax that automatically guarantees atomicity for every call, every data source, and every side effect outside the database. There can be self-invocation bypassing the proxy, a transaction manager not managing the relevant resource, or differing rollback rules depending on exceptions and configuration.

Therefore, a static analyzer should not automatically infer "seeing `@Transactional` means all heap, file, and database changes are rolled back." It must model the transaction scope and the actual framework contract.

## 14. Contracts and untrusted data: validation differs from sanitization

An API may have preconditions such as `name != null` or `name.length() <= 100`. Those conditions help prevent nullness errors or bound data, but **do not guarantee** the data is suitable for every security sink.

Consider:

```java
static void lookup(Connection connection, String name) throws SQLException {
    Objects.requireNonNull(name);

    String sql = "SELECT id FROM users WHERE name = '" + name + "'";
    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        // Process results
    }
}
```

The precondition `name != null` is checked at runtime, yet the value of `name` **is still untrusted input** if it comes from a request. Concatenating that value into SQL can create a SQL injection risk.

Proper handling for a **value parameter**:

```java
static void lookup(Connection connection, String name) throws SQLException {
    Objects.requireNonNull(name);

    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (ResultSet rows = statement.executeQuery()) {
            // Process results
        }
    }
}
```

The security API contract can be expressed as:

- **Source:** `name` may be user-controlled.
- **Nullness precondition:** `name != null`.
- **Sink:** a SQL statement being executed.
- **Requirement:** data values must be passed via parameterization, not concatenated into query syntax.

**There is no universal sanitizer for every context**: HTML encoding does not protect SQL, and "alphanumeric only" validation is not a general substitute for prepared statements. A taint analyzer must understand **the API contract at the sink**, not merely an annotation named "safe".

## 15. How do static analyzers use contracts?

A CFG/data-flow analysis tool can handle a method call in two ways:

1. **Analyze the implementation:** step into the method body and infer what happens on normal and exception paths.
2. **Use a contract or summary:** avoid expanding the entire body; use preconditions, postconditions, the set of modified fields, and the documented exceptions.

Example:

```text
Call site:
    String name = repository.findName(id);
    int n = name.length();

Declared/summarized contract of findName:
    requires id != null
    ensures result != null   // Only on the normal return path
```

If the analyzer **trusts** `ensures result != null` and detects no violation in the implementation, it can treat `name.length()` as safe against a null-receiver NPE. This trust may be sound if the contract has been verified, or it can produce a **false negative** if the implementation sometimes returns null.

If the tool has no summary, it may conservatively treat the return value as `MAYBE_NULL` and report **possible null dereference**, creating a **false positive** if the API genuinely always returns non-null.

### Modeling a method without source

For calls to bytecode-only libraries or external APIs, an analyzer may not be able to inspect the full body. An accurate contract acts as an **information bridge**:

| Contract information | What analysis does it help? |
| --- | --- |
| `requires parameter != null` | Detects caller violations; refines incoming state when satisfied |
| `ensures result != null` | Proves post-call dereferences are safe on the normal path |
| `ensures result >= 0` | Bounds value ranges for index/size checks |
| `modifies receiver.field` | Tracks heap side effects, aliasing, and taint |
| `throws ... if condition` | Adds exception edges to the CFG, avoiding assuming every call returns |
| `result aliases parameter` | Connects data flow and object mutations across the call |
| `pure / no state change` | Preserves knowledge about heap locations not modified, if the commitment holds |

**The accuracy of a summary determines the reliability of the reasoning.** An overly broad summary can cause false alarms; a summary omitting side effects or exception paths can cause the analyzer to falsely conclude safety.

### Inference vs. verification

- **Contract inference:** the tool infers a property that appears to hold from code and models.
- **Contract verification:** the tool checks whether the implementation satisfies the declared contract.
- **Contract assumption:** the tool tentatively trusts the contract at call sites without checking (or being able to check) the implementation.
- **Runtime validation:** code/software actually checks the condition at runtime.

These four activities are not interchangeable. A conclusion "returns non-null per annotation" needs to identify whether the result is **proved**, **inferred**, or merely **assumed**.

## 16. Wrong contracts lead to false positives and false negatives

### False positive because the tool lacks the postcondition

```java
static String createLabel() {
    return "READY";
}

static int labelLength() {
    String label = createLabel();
    return label.length();
}
```

In this illustrative snippet, `createLabel()` always returns a non-null string literal. If the analyzer does not see the implementation and lacks a summary, it may treat the result as `MAYBE_NULL` and warn at `length()`. An accurate "normal return non-null" contract helps reduce this warning.

### False negative because of trusting a wrong annotation

```java
// Suppose @NonNull has meaning according to a configured analysis tool.
@NonNull
static String maybeName(boolean ok) {
    return ok ? "OK" : null;
}
```

When `ok == false`, the implementation actually returns `null`. If the tool trusts `@NonNull` without checking the method body, a call `maybeName(false).length()` may go unwarned despite having an NPE path. This is a **false negative due to a false contract assumption**.

If the analyzer checks the implementation, it can report a violation at `return null`. Therefore, annotations are most valuable when paired with a **consistency-checking** policy.

### False positive from missing an enforced precondition

```java
static int guardedLength(String text) {
    Objects.requireNonNull(text);
    return text.length();
}
```

If analyzing the **normal path** after `requireNonNull`, `text` is guaranteed non-null. A tool that does not model the postcondition of `Objects.requireNonNull` may report an NPE at `length()`. Meanwhile, passing `null` still causes the method to throw an NPE right at the guard, so one must not write an overly broad conclusion like "the method cannot throw an NPE."

**Triage rule:** inspect **at which location and on which path** the tool is warning, and whether it is reporting a **precondition violation** or a **potential bug after the guard has already executed**.

## 17. Contracts in concurrent design and callbacks

An invariant such as `0 <= used <= capacity` on `TicketPool` can be proved for **sequential** calls, but does not automatically mean `reserve` is safe when two threads call it concurrently:

```java
// Two threads can both read remaining tickets,
// both pass the guard, and both update used.
pool.reserve(1);
```

Because `used += requested` is not an atomic update, an unsynchronized implementation can suffer **lost updates** or check-then-update conditions that no longer hold under interleaving between two threads. To commit to **linearizability** or concurrent correctness, proper synchronization design is required—such as locks or atomic mechanisms—along with a proof for the corresponding interleavings.

A precondition checked only at the start of a method can be invalidated immediately afterward by another thread. For shared mutable data, preconditions and invariants must be paired with **ownership, visibility, synchronization, and atomicity conditions**.

Similarly, a framework-invoked callback can re-enter an object while its invariant is temporarily broken. If a public method invokes externally provided code between two assignments, the caller/callback may observe an intermediate state. In that case, a contract stating "invariant only holds upon return" may be insufficient.

## 18. Workflow for writing and checking contracts for a Java API

A useful workflow when designing or reviewing an API:

1. **Choose the scope:** method, constructor, class, interface, or endpoint; identify callers and actual call paths.
2. **List valid inputs:** nullness, numeric domain, format, object state, permissions, and cross-parameter constraints.
3. **Write normal postconditions:** result, side effects, heap mutations, and relationships with input state.
4. **Write exceptional behavior:** exception types, triggering conditions, and what is preserved after failure.
5. **Select invariants:** properties holding after initialization and at which public/callback/concurrency boundaries.
6. **Check overflow, aliasing, I/O, and environment:** ensure the contract uses exact **Java semantics** and deployment conditions.
7. **Place enforcement mechanisms:** runtime guards, validators, static checkers, tests, or verifiers; explicitly document caller/callee responsibilities.
8. **Check overrides and dependencies:** do subtypes preserve the base contract? Do summaries match the API version?
9. **Integrate into CI:** monitor new violation warnings, regression tests, and unproved assumptions.
10. **Update contracts alongside code:** code changes can make annotations or JavaDoc stale and wrong, which is more dangerous than lacking annotations.

### A short contract documentation template

```text
API: TicketPool.reserve(int requested)

Preconditions for normal completion:
  0 <= used <= capacity
  requested > 0
  requested <= capacity - used

Normal postconditions:
  used_after == used_before + requested
  capacity_after == capacity_before

Exceptional behavior:
  Invalid request -> IllegalArgumentException before changing used

Class invariant:
  capacity >= 0
  0 <= used <= capacity

Frame:
  Only used is mutable by reserve; capacity does not change

Assumptions:
  Sequential access; no reflection/JNI mutation of private state
```

This template **is not automatically executed by Java or the IDE**. It serves as a basis for implementing guards, writing tests, building analyzer summaries, or verifying with contract-aware tools.

## 19. Integrating contracts into the IDE, build, and CI

| Layer | Practical role | Limitations to remember |
| --- | --- | --- |
| **IDE** | Checks nullable/non-null, types, and data flow near call sites; surfaces JavaDoc and annotations | Does not automatically prove all interprocedural or framework side effects |
| **Java compiler** | Enforces language rules such as types, overrides, and definite assignment | Does not automatically verify arbitrary business conditions and custom annotations |
| **Static analyzer in the build** | Checks API usage against summaries; warns on nullness, value ranges, and resources | Depends on rules, annotation support, library models, and code scope |
| **Runtime validator** | Actually checks a set of constraints when **invoked/triggered** | Does not automatically check every call path or replace all security conditions |
| **JUnit/integration tests** | Observes results/behavior for specific inputs and environments | Does not prove all inputs and all thread interleavings |
| **CI/deep SAST** | Analyzes source–sink, heap, API contracts, and new warnings | Can hit false positives, false negatives, and budget limits |

Java tools such as Error Prone, PMD, SpotBugs, or specialized SAST engines do not necessarily interpret nullness annotations, Bean Validation, Spring transactions, and API summaries identically. You must verify **the specific rules and tool version**, rather than assuming a tool understands every contract just because it performs static analysis.

A sensible pipeline can **start with compiler and lightweight rules**, then run deep analysis on critical areas. When changing annotations or adding summaries, compare new warnings, confirmed bugs, and disappeared warnings; **fewer warnings do not prove better analysis** if a summary is wrong.

### When receiving a contract-related warning

Ask:

- Is the warning **caller violating P** or **callee violating Q/I**?
- Is this contract from **runtime checking code**, an annotation, JavaDoc, or an analyzer summary?
- Has the tool **verified** the contract or merely trusted it?
- Does the call path through the framework actually trigger the validation/proxy?
- Are there exception paths, aliasing, or concurrency breaking the assumption?
- Can a unit test/trace be written to prove or refute the reported path?

Mark the status as **unverified** when evidence is lacking. A warning may uncover a real bug; it may also reflect a missing or incorrect assumption, or an overly coarse model.

## 20. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Having `@NotNull` means runtime will never receive null." | Depends on the component processing the annotation and the call path; Java does not automatically enforce every annotation. |
| "Precondition means the method must check it itself." | A precondition is a contract; it may be guaranteed by the caller, or the callee may choose a runtime guard. |
| "Postcondition always holds even when the method throws an exception." | Normal postconditions typically apply only to normal termination paths; error paths need separate contracts. |
| "Exceptions automatically roll back all changes." | Code may already have modified heap/files/DB before throwing; proper exception safety or transactions are required. |
| "An invariant must hold after every internal assignment." | Observation boundaries must be defined; callbacks/concurrency can make intermediate states observable. |
| "`assert` is a reliable way to validate requests." | Java assertions can be disabled; external input needs active guards/validators. |
| "`final` makes the entire object graph immutable." | A `final` reference field does not make the referenced object immutable. |
| "Compiler accepts the override, so the contract is preserved." | The compiler checks language rules, not all business conditions. |
| "Adding a non-null annotation fixes the warning." | A wrong annotation can hide bugs, causing false negatives. |
| "Having input validation means safe from SQL injection." | Validation and parameterization/sink-specific security are different. |
| "No warnings means all contracts are satisfied." | Rule scope, source/bytecode, entrypoints, models, and budgets all have limits. |

## 21. Self-check exercises

### Exercise 1 — Identify P, Q, and exceptions

```java
static int doublePositive(int x) {
    if (x <= 0 || x > Integer.MAX_VALUE / 2) {
        throw new IllegalArgumentException();
    }
    return x * 2;
}
```

Write the precondition for the normal completion path, the postcondition on the result, and the behavior on invalid input. Why is the upper bound needed?

### Exercise 2 — Preserving an object invariant

Given a `TicketPool` with `capacity = 10`, `used = 7`. Call `reserve(2)` and `reserve(4)` sequentially. Determine the state/exception after each operation and explain why the invariant is preserved.

### Exercise 3 — Normal vs. exceptional

```java
static void process(Counter c, String value) {
    c.value++;
    Objects.requireNonNull(value);
}
```

If `value == null` and `c` is non-null, what happens to `c.value`? Can a normal postcondition be used to assert that state did not change?

### Exercise 4 — Hoare triples and loops

A proof establishes `{P} C {Q}` under partial correctness. Is that sufficient to conclude `C` definitely terminates? To prove a loop terminates, what information is helpful?

### Exercise 5 — Bean Validation

A record has a field annotated with `@NotBlank`. A caller directly invokes `new` to create the record with an empty string. Does Java automatically throw an exception because of `@NotBlank`? What mechanism is needed to check it?

### Exercise 6 — Behavioral subtyping

A base interface permits any non-null string, but a new implementation throws an exception when receiving an empty string. What is violated and where should it be fixed?

### Exercise 7 — Taint and API contracts

A method checks `input != null` and then concatenates `input` into a SQL string before `executeQuery`. Which precondition has been guaranteed, and why can we not yet conclude security safety?

### Exercise 8 — Identifying false positives and false negatives

A tool assumes `repository.load()` always returns non-null due to an annotation, yet there is a `return null` branch. What is the risk? Conversely, if an implementation always returns `"OK"` while the tool has no summary, what warning might appear?

### Exercise 9 — Frame conditions and aliasing

Two variables `a` and `b` point to the same object. A method modifies `a.count` and its contract states "only modifies the `count` field of the passed object." Can we infer that `b.count` does not change?

### Suggested answers

1. `P: 1 <= x <= Integer.MAX_VALUE / 2`. `Q: result == 2*x` and `result > 0`, with no overflow. Inputs outside P throw `IllegalArgumentException`. The upper bound prevents `int` overflow.
2. From `used=7`, `reserve(2)` is valid, resulting in state `used=9`, `remaining=1`. The next call `reserve(4)` is invalid and throws `IllegalArgumentException` before writing; `used` remains 9. Both cases preserve `0 <= used <= 10`.
3. `c.value` has already been incremented before `Objects.requireNonNull` throws NPE. No; normal postconditions do not apply to exception paths, and exceptions do not automatically roll back.
4. Not yet. Partial correctness only constrains the result **if** normal termination occurs. A ranking function decreasing in a well-founded domain and a proof of the corresponding loop condition may be needed.
5. No. A Jakarta Validator must be called, or an integration that properly triggers validation on that call path must be used.
6. The implementation **strengthened the precondition** compared to the base, violating behavioral subtyping. Either preserve the base contract in the implementation, or change the interface contract and verify compatibility across all callers/implementations.
7. It guaranteed that input is non-null on paths after the guard. This does not prevent characters controlling SQL structure; use `PreparedStatement` with context-appropriate parameterization and review source–sink paths.
8. Trusting an inaccurate annotation can cause a **false negative** at callers. Missing a non-null postcondition when the implementation is valid can cause a **false positive** at dereferences.
9. No. Because `a` and `b` alias, both paths `a.count` and `b.count` refer to the same field slot; a frame condition describes which heap location is modified, not that other reference variables cannot observe the change.

**Key takeaway:** **Preconditions** describe the caller's obligations, **postconditions** are the callee's commitments upon normal termination, and **invariants** are properties that must be preserved at defined boundaries. Good contracts also state **exceptions, frame conditions, concurrency assumptions, and environment assumptions**. In Java, annotations can supply valuable information for static analysis, but they are only trustworthy when we know **who enforces them, who checks them, and who is merely assuming them**. That is the foundation for reading SAST warnings with sound reasoning and reducing both false positives and false negatives in the IDE, build, and CI.
