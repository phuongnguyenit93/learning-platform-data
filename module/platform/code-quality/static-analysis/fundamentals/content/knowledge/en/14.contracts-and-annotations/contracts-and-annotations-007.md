# Inheritance, Overriding, and Contract Compatibility

## Learning objectives

After this lesson, you will be able to:

- Distinguish a **method contract** from a **method signature** and what the Java compiler checks during `override`.
- State the **Liskov Substitution Principle (LSP)** using the rule **do not strengthen input requirements, do not weaken output guarantees**.
- Analyze compatibility of **preconditions**, **postconditions**, **object invariants**, **exceptions**, and **side effects / modified fields** when a subclass overrides a method.
- Use nullness annotations to identify behaviorally valid overrides: nullable/non-null parameters and nullable/non-null return values.
- Distinguish `@Override`, **overload**, **override**, **static method hiding**, **covariant return types**, and the limits of `@Inherited`.
- Trace a Java warning across **static types**, **runtime objects**, **dynamic dispatch**, and **method summaries**, thereby classifying false positives and false negatives.
- Evaluate annotation and contract assumptions when integrating source/bytecode analysis into the IDE, build, and CI.

This lesson belongs to the **Contracts and Annotations** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module studies Java source and bytecode static analysis via CFGs, data flow, abstract interpretation, bug/security detection rules, reading false positives, and integrating tools into development workflows. In this chapter, promises about how a method behaves must be evaluated **even when runtime selects an implementation different from the caller's declared type**.

> **Central question:** If a caller is written faithfully against a superclass or interface contract, will substituting a subclass object cause the caller to fail or receive results outside the commitment?

## 1. How does a contract differ from a method signature?

Consider the interface:

```java
interface DisplayName {
    String format(String raw);
}
```

The Java signature and types tell us the method name, `String` parameter, and `String` return type. Yet they **do not state**:

- whether `raw` is allowed to be `null`;
- whether the result can ever be `null`;
- which exceptions the method may throw on permitted inputs;
- whether it modifies external data or writes logs;
- which business rules the result must satisfy.

A **method contract** describes additional obligations and guarantees, typically in the form:

| Component | Before / after call | Example |
|---|---|---|
| **Precondition** | What must the caller satisfy for the callee to be obligated to act properly? | `raw` may be `null`; or must be non-`null` |
| **Postcondition** | After normal completion, what does the callee guarantee? | Result is always non-null |
| **Exceptional behavior** | When may an exception be thrown? | Must not throw NPE on contract-permitted inputs |
| **Frame condition / effects** | Which data may be mutated or affected? | Does not modify the input list |
| **Class invariant** | Which object properties must be maintained? | `balance >= 0` after valid operations |

Contracts may live in specifications, Javadoc, annotations, input-checking code, rich types, or summaries used by analysis tools. **Not every contract is enforced by the Java compiler.**

Example of a contract stated via Javadoc:

```java
interface DisplayName {
    /**
     * Accepts raw == null.
     * Returns a non-null string for every permitted input.
     */
    String format(String raw);
}
```

Under this contract, `format(null)` is a **valid** call, and callers are entitled to treat the result as non-null if the implementation honors the contract.

## 2. Liskov Substitution Principle: what an override must preserve

Suppose `Base` has method `f` and `Derived` overrides `f`. A `Derived` object can be passed where only type `Base` is known:

```java
Base value = new Derived();
value.f(...);
```

At runtime, `Derived`'s implementation executes because this is an overridable instance call. Therefore `Derived.f`'s contract must be compatible with what **callers of `Base.f` are permitted to rely on**.

Let:

- `Pre_B(x)`: inputs `x` permitted under the superclass contract.
- `Pre_D(x)`: inputs `x` permitted under the subclass contract.
- `Post_B(x,r)`: normal outcome `r` guaranteed by the superclass.
- `Post_D(x,r)`: outcome guaranteed by the subclass.

Fundamental substitution rules:

\[
\boxed{Pre_B(x)\Longrightarrow Pre_D(x)}
\]

\[
\boxed{Post_D(x,r)\Longrightarrow Post_B(x,r)}
\quad\text{for inputs permitted by the superclass contract.}
\]

In other words:

- **Do not strengthen preconditions:** if callers of `Base` are allowed to pass `x`, `Derived` must also handle `x` as promised.
- **Do not weaken postconditions:** what `Derived` guarantees must suffice to uphold every promise of `Base`.

A subclass **may accept more inputs** than the superclass, or **return results with stronger guarantees**, provided it does not break obligations to existing callers.

### Set-based illustration

If `D_B` and `D_D` are the sets of accepted inputs:

\[
D_B\subseteq D_D.
\]

If `R_B(x)` and `R_D(x)` are the sets of behaviors/results permitted by the contracts for a valid input `x`, an idealized refinement model is:

\[
R_D(x)\subseteq R_B(x),\qquad x\in D_B.
\]

Here the behavior set can include **return values, permitted exceptions, side effects, and observable state changes**. When applying this formalism, define clearly which observations fall within contract scope; do not rely solely on return types.

## 3. What does the Java compiler check during an override?

Some rules are **Java language rules**, producing compile errors if violated:

| Java rule | Example / meaning |
|---|---|
| Only instance methods with matching signatures override | Changing parameter type `String` to `Object` normally creates an overload, not an override |
| Return type must be compatible under return-type substitutability | May return a narrower reference type (*covariant return*) |
| Cannot reduce visibility | Cannot override a `public` method with `protected` |
| `final` instance methods cannot be overridden | `final` prevents child implementations from replacing them |
| Checked exceptions on overrides are restricted | Cannot declare new/broader checked exceptions disallowed by the parent method |
| `static` methods are not overridden like instance methods | Static methods may be *hidden* under different rules |
| `private` methods are not overridden in the dispatch sense | They are not inherited for overriding |
| `@Override` helps catch non-overrides | Compiler checks this annotation per language rules |

Example of a valid **covariant return**:

```java
class BaseReader {
    CharSequence read() {
        return "base";
    }
}

class TextReader extends BaseReader {
    @Override
    String read() {
        return "text";
    }
}
```

`String` is a subtype of `CharSequence`; Java permits a narrower return type. However, **type `String` still permits `null` at runtime**: covariant returns do not automatically create a non-null postcondition.

### `@Override` does not prove behavioral contracts

```java
interface NameSource {
    // Written contract: returns non-null string.
    String name();
}

final class BrokenNameSource implements NameSource {
    @Override
    public String name() {
        return null;
    }
}
```

This snippet is **valid in types and signature**: `@Override` does not check the "non-null" Javadoc. Yet the caller:

```java
static int nameLength(NameSource source) {
    return source.name().length();
}
```

may receive `BrokenNameSource` and encounter `NullPointerException`. A contract/nullness checker can flag a **postcondition violation**, even though the compiler accepts the override.

## 4. Overriding, overloading, and static hiding are not the same

**Overriding** uses a matching signature to replace an instance implementation at runtime:

```java
class Parent {
    String handle(CharSequence value) {
        return "parent";
    }
}

class Child extends Parent {
    @Override
    String handle(CharSequence value) {
        return "child";
    }

    String handle(String value) {
        return "overload";
    }
}
```

Two distinct things occur here:

- `Child.handle(CharSequence)` **overrides** the parent method.
- `Child.handle(String)` **overloads** it because the parameter type list differs.

Given:

```java
Parent p = new Child();
String result = p.handle("hello"); // "child"
```

The compiler selects the signature `handle(CharSequence)` based on **static type `Parent`**; dynamic dispatch then invokes the overridden implementation in `Child`. The overload `handle(String)` is not chosen merely because the runtime object is `Child`.

### `static` methods

```java
class ParentStatic {
    static String id() {
        return "parent";
    }
}

class ChildStatic extends ParentStatic {
    static String id() {
        return "child";
    }
}

ParentStatic p = new ChildStatic();
String text = p.id(); // "parent" (calling via an instance is discouraged).
```

Static methods are resolved using the **compile-time type** of the expression/qualifier; there is no instance dispatch like overriding. In real code, write `ParentStatic.id()` or `ChildStatic.id()` for clarity.

**Static analysis relevance:** call graphs must separate static call targets from dynamic call targets. Conflating overloads and static hiding with overrides can create spurious call edges or miss real callees.

## 5. Precondition violation: subclass demands more

Consider an interface permitting `null`:

```java
interface Formatter {
    /** raw may be null; result must be non-null. */
    String format(String raw);
}

final class StrictFormatter implements Formatter {
    @Override
    public String format(String raw) {
        return raw.trim(); // NPE if raw == null.
    }
}
```

Callers know only `Formatter`, so the call:

```java
static int consumer(Formatter formatter) {
    return formatter.format(null).length();
}
```

is permitted by **the interface contract**. Yet with `new StrictFormatter()`, `raw.trim()` causes an NPE. The implementation **quietly added the precondition `raw != null`**, breaking substitutability.

Model:

\[
Pre_{\mathrm{Formatter}}(raw)=\mathrm{true},
\]

\[
Pre_{\mathrm{Strict}}(raw)=(raw\ne null).
\]

When `raw=null`, `Pre_{\mathrm{Formatter}}` is true while `Pre_{\mathrm{Strict}}` is false, so `Pre_B\Rightarrow Pre_D` **fails**.

### A compatible implementation

```java
final class SafeFormatter implements Formatter {
    @Override
    public String format(String raw) {
        return raw == null ? "(unknown)" : raw.trim();
    }
}
```

This implementation accepts `null` and returns non-null. **The `"(unknown)"` policy is merely illustrative**; real applications must match the published business contract.

### Reversing it: a subclass may accept more

If the parent contract requires `raw != null`, a subclass implementation may **also handle `null`** without breaking callers following the old contract. That is **weakening the precondition**, not a violation.

## 6. Postcondition violation: subclass guarantees less

Base contract:

```java
interface MessageProvider {
    /** Guarantees a non-null string on normal completion. */
    String message();
}

final class IncompleteProvider implements MessageProvider {
    @Override
    public String message() {
        return null; // Breaks interface postcondition.
    }
}
```

With caller:

```java
static int messageSize(MessageProvider provider) {
    return provider.message().length();
}
```

an error occurs if the implementation is `IncompleteProvider`. This differs from Section 5:

- **Precondition**: the caller passed no invalid input.
- **Postcondition**: the callee returned a result **violating its guarantee**.

Logically:

\[
Post_B(result)=(result\ne null),
\]

\[
Post_D(result)=\mathrm{true}
\quad\text{(if the implementation guarantees nothing about nullness).}
\]

When `result=null`, `Post_D` can hold while `Post_B` fails. Hence `Post_D\Rightarrow Post_B` does not hold.

### Strengthening postconditions is permitted

If the base only promises "the result **may be null**," a subclass returning **always non-null** is a stronger guarantee. It deprives existing callers of no rights; callers simply gain stronger info if a tool recognizes the specific implementation.

## 7. Nullability annotations: contract variance table

Suppose an annotation system interprets:

- `@Nullable T`: value is allowed to be `null` or non-null.
- `@NonNull T`: value must be non-null per contract.

Annotation names and implementations **are not uniform across all libraries/tools**. `@NonNull`, `@NotNull`, `@Nullable`, or package/module defaults may have differing fine-grained semantics. The table below speaks of **conceptual nullness contracts**, without claiming the default Java compiler enforces these annotations.

| Position | Parent contract | Child contract | LSP-compatible? | Reason |
|---|---|---|---|---|
| Parameter | Nullable | NonNull | **No** | Child rejects `null` that parent callers are allowed to pass |
| Parameter | NonNull | Nullable | **Yes**, for nullness | Child accepts more inputs |
| Parameter | Nullable | Nullable | **Yes** | Preserves input set |
| Parameter | NonNull | NonNull | **Yes** | Preserves input set |
| Return | NonNull | Nullable | **No** | Child may return `null`, breaking parent guarantee |
| Return | Nullable | NonNull | **Yes**, for nullness | Child guarantees more |
| Return | Nullable | Nullable | **Yes** | Preserves guarantee |
| Return | NonNull | NonNull | **Yes** | Preserves guarantee |

This is why many **nullness contract checkers** treat parameter requirements as **contravariant** and return guarantees as **covariant**.

**Note:** Parameter types in Java override syntax must still satisfy Java signature rules. "Contravariant in nullability contract" **does not** mean Java lets you change parameter `String` to `Object` and call it an override.

### Full illustrative annotation example

The following declares two custom annotations so the Java code compiles:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target({ElementType.TYPE_USE, ElementType.METHOD, ElementType.PARAMETER})
@Retention(RetentionPolicy.CLASS)
@interface NonNull {}

@Target({ElementType.TYPE_USE, ElementType.METHOD, ElementType.PARAMETER})
@Retention(RetentionPolicy.CLASS)
@interface Nullable {}

interface LabelMaker {
    @NonNull String make(@Nullable String input);
}

final class DefaultLabelMaker implements LabelMaker {
    @Override
    @NonNull
    public String make(@Nullable String input) {
        return input == null ? "UNKNOWN" : input.strip();
    }
}
```

The example uses Java 11+ due to `String.strip()`. The two annotations above **do not carry built-in nullness-checking semantics**: the Java compiler only records them as annotations; for static tools to apply the LSP table, the tools must **support or be configured to understand these annotations**. In real projects, choose an annotation system recognized by your project's checkers.

### Do not confuse having annotations with runtime checks

```java
@NonNull String value = null;
```

With custom annotations as above, this line **does not automatically throw an exception or get rejected by the Java compiler**. A configured checker can emit a warning/analysis error. To enforce at runtime, an explicit check such as `java.util.Objects.requireNonNull(value)` is required.

## 8. Changing exception contracts: how far does Java check?

A subclass should not introduce **new exceptional outcomes** on inputs that parent callers are entitled to consider valid, if doing so violates the observable contract.

Example:

```java
interface PriceRule {
    /** amount >= 0 is valid, does not throw for amount == 0. */
    int apply(int amount);
}

final class BrokenRule implements PriceRule {
    @Override
    public int apply(int amount) {
        if (amount == 0) {
            throw new IllegalArgumentException("zero");
        }
        return amount / 2;
    }
}
```

Java **permits** this example because `IllegalArgumentException` is an *unchecked exception*. Yet if `0` is a valid input per the interface and callers are guaranteed a normal result, the implementation has **tightened the precondition and broken the exception contract**.

### Checked exceptions are partly verified by the compiler

```java
import java.io.IOException;
import java.io.FileNotFoundException;

class BaseLoader {
    String load() throws IOException {
        return "data";
    }
}

class ChildLoader extends BaseLoader {
    @Override
    String load() throws FileNotFoundException {
        return "cached";
    }
}
```

The override declares `FileNotFoundException`, a checked exception **narrower** than `IOException`, which is valid. If a subclass tries to declare a **new checked exception that is not a compatible subtype** of the parent method's declaration, the Java compiler typically rejects it.

Conversely, the compiler **does not prevent any unchecked exceptions** an implementation might throw. Never treat `throws` rules as proof that **every normal execution completes** or that `NullPointerException` is impossible.

### Contracts can permit specific exceptions

An API may commit that "invalid inputs throw `IllegalArgumentException`"; subclass implementations are permitted to follow that commitment. LSP evaluation must consider **which inputs are valid**, **which exceptions are permitted**, and **what is guaranteed on normal completion paths**, rather than merely counting `throw` statements.

## 9. Class invariants: subclasses must not break what the parent guarantees

A **class invariant** is a property of object state that must hold at times required by the contract, typically after object construction and at appropriate public method boundaries.

Example:

```java
class Account {
    protected int balance;

    Account(int opening) {
        if (opening < 0) {
            throw new IllegalArgumentException("negative");
        }
        balance = opening;
    }

    int balance() {
        return balance;
    }
}

class MutableAccount extends Account {
    MutableAccount(int opening) {
        super(opening);
    }

    void forceDebt() {
        balance = -10;
    }
}
```

Suppose `Account`'s contract asserts **`balance >= 0` at all appropriate public observation points**. `MutableAccount.forceDebt()` breaks that invariant. A caller receiving `Account` can call `balance()` and rely on a non-negative value; with `MutableAccount` after `forceDebt()`, that no longer holds.

Logically, a stronger subclass invariant should imply the parent invariant:

\[
Inv_D(s)\Longrightarrow Inv_B(s).
\]

Yet **implication alone is not enough**: the subclass's constructors and permitted operations must also **preserve** the invariant upon completion per the contract. A subclass must not add a public method letting callers break the base invariant while still claiming all subtype instances satisfy the base invariant.

### Invariants and encapsulation

- When possible, make fields `private` and provide methods that preserve invariants.
- Restrict exposing references to mutable internal data structures.
- Do not call overridable methods from constructors while object state is unready, unless the design controls the risk.
- For concurrent code, specify whether the invariant holds **at all times** or only at synchronization/contract points.

In Java, `final` on a **reference field** does not make the referenced object immutable; a checker must distinguish the two.

## 10. Frame conditions and side effects: a right return value is not enough

Consider the contract:

```java
interface Normalizer {
    /**
     * Does not modify the contents of the input list.
     * Returns a cleaned copy.
     */
    java.util.List<String> normalize(java.util.List<String> input);
}
```

A violating implementation:

```java
final class InPlaceNormalizer implements Normalizer {
    @Override
    public java.util.List<String> normalize(
            java.util.List<String> input) {
        input.replaceAll(String::trim);
        return input;
    }
}
```

With a **mutable** list, the returned result may contain the right trimmed strings. However, the callee **modified data to which the caller still holds a reference**, violating the promise "does not modify the input list." If the list is unmodifiable, `replaceAll` may even throw an exception.

An implementation compatible with that contract:

```java
final class CopyingNormalizer implements Normalizer {
    @Override
    public java.util.List<String> normalize(
            java.util.List<String> input) {
        java.util.List<String> result = new java.util.ArrayList<>();
        for (String value : input) {
            result.add(value.trim());
        }
        return result;
    }
}
```

Both versions assume **`input` and its elements are non-null** under an additional contract; if the input is allowed to contain `null`, both must handle it properly. The lesson is that **side effects must be treated as part of the contract**, not just return contents.

### Frame conditions as sets of modified locations

If `Mod_B` is the set of memory locations the parent **allows** updating and `Mod_D` is what the child may modify, a simple compatibility condition is:

\[
Mod_D\subseteq Mod_B.
\]

For instance, the base promises not to modify `input`, so the set of modifiable locations on that object is empty; a subclass mutating `input` expands effects beyond the contract.

In practice, separating ownership, observable effects, aliasing, and heap regions may be necessary. A tool-supported `@Pure` or `@SideEffectFree` is a **commitment to be verified**, not magic making a method pure.

## 11. Combined problem: one override violating multiple contract layers

Contract:

```java
interface DiscountPolicy {
    /**
     * Precondition: amount >= 0.
     * Postcondition: 0 <= result && result <= amount.
     * Does not throw exceptions for any valid amount.
     */
    int apply(int amount);
}
```

Flawed implementation:

```java
final class WrongDiscount implements DiscountPolicy {
    @Override
    public int apply(int amount) {
        if (amount == 0) {
            throw new IllegalArgumentException("must be positive");
        }
        return amount + 1;
    }
}
```

For `amount == 0`:

- Input is **valid** per the interface.
- Subclass throws an exception ⇒ **strengthened precondition / exception contract violation**.

For `amount == 10`:

- Implementation returns `11`.
- Postcondition requires `0 <= result <= 10` ⇒ **postcondition violation**.

For `amount == Integer.MAX_VALUE`:

- `amount + 1` overflows to `Integer.MIN_VALUE` in Java.
- Result is negative, also violating the postcondition; an analyzer using mathematical integers without modeling overflow could reason inaccurately about path details.

### A compatible implementation

```java
final class HalfDiscount implements DiscountPolicy {
    @Override
    public int apply(int amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("negative");
        }
        return amount / 2;
    }
}
```

Every valid input `amount >= 0` receives a result in `[0,amount]`. For `amount < 0`, the base contract requires no specific outcome so the implementation may reject it unless further committed. Division `amount / 2` here neither overflows nor divides by zero.

### Decision table

| Scenario | Base contract | `WrongDiscount` | `HalfDiscount` |
|---|---|---|---|
| `amount = 0` | Must complete normally, return 0 | Throws exception, **wrong** | Returns 0, **valid** |
| `amount = 10` | Result in [0,10] | Returns 11, **wrong** | Returns 5, **valid** |
| `amount = MAX_INT` | Result in [0,MAX_INT] | Overflows to negative, **wrong** | Returns MAX_INT/2, **valid** |
| `amount = -1` | Outside base input domain | Outcome not used to verify LSP from this contract | May throw by its own choice |

This is a classic illustration of why a rule checking only `@Override`/return type is **insufficient** to verify **behavioral subtyping**.

## 12. Annotation inheritance in Java does not mean contract inheritance

Java has a meta-annotation named `@Inherited`, yet its scope is far narrower than LSP.

Illustrative example:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface TrackedType {}

@TrackedType
class ParentType {}

class ChildType extends ParentType {}
```

When querying annotations on the **class** under corresponding reflection rules, `ChildType` may be seen as inheriting `@TrackedType` from `ParentType`. However:

- `@Inherited` applies to **class declarations**, and **does not make method or parameter annotations automatically inherit via that mechanism**.
- It **does not mean** annotations on interfaces propagate to implementing classes via the same mechanism.
- `@Retention(RUNTIME)` controls whether annotation metadata is available to runtime reflection; `CLASS`/`SOURCE` serve other purposes.
- A static analyzer may **infer override contracts from the base** even when Java reflection does not show method annotations directly on the child method.

Therefore, distinguish **Java annotation metadata inheritance** from **contractual behavioral obligation inheritance**.

### Annotations can appear on type uses

With `@Target(TYPE_USE)`, annotations can describe type positions like `List<@NonNull String>`. Yet the ability to analyze this meaning still depends on checker support and configuration. Do not assume every `List<String>` lacks null elements, or `@NonNull List<String>` means every **element** is non-null: those are two distinct constraints.

## 13. Reading analyzer warnings: which static type does the caller have, which runtime object is the callee?

Consider:

```java
interface Formatter {
    /** Accepts null; returns non-null. */
    String format(String text);
}

final class UnsafeFormatter implements Formatter {
    @Override
    public String format(String text) {
        return text.trim();
    }
}

final class RequestHandler {
    static int length(Formatter formatter, String input) {
        return formatter.format(input).length();
    }
}
```

A call graph can contain:

```text
RequestHandler.length
           |
           v
     Formatter.format       <- static call type
           |
     dynamic dispatch
           |
           +----> UnsafeFormatter.format
           |          |
           |      text.trim()
           |          |
           |      if text == null -> NPE
           |
           +----> other implementations (if possible)
```

To detect the violation:

1. **Inspect `Formatter.format`'s contract**: `input=null` is valid and result is non-null.
2. **Resolve the call graph**: is `UnsafeFormatter` a reachable runtime implementation?
3. **Propagate state into callee**: when `input=null`, `text=null` at the override's entry.
4. **Analyze method body**: `text.trim()` causes NPE.
5. **Compare contracts**: child rejects input permitted by base.

If a tool looks only at `RequestHandler.length` and **assumes by default every implementation obeys the contract**, it may miss the bug in the violating implementation. If a tool assumes every implementation can return `null` without using trustworthy contracts, it may over-warn at properly guarded callers.

### Soundness claims must state annotation assumptions

A checker can give a conditional guarantee: "If every method annotated non-null **genuinely obeys its contract**, calls aligned with the annotations are safe within the model." This is not a guarantee if other classes or libraries break their promises without the checker verifying them.

A critical part of the workflow is **checking override implementations**, not solely confirming callers use interfaces properly.

## 14. Characteristic false positives and false negatives of inheritance contracts

| Situation | Likely outcome | Explanation |
|---|---|---|
| Analyzer drops non-null guard before call | **False positive** | Caller ruled out `null`, yet model forgot branch condition |
| Analyzer includes implementations never instantiated in a verified closed world | **False positive** | Spurious dispatch edge from overly broad call graph |
| Analyzer assumes all overrides obey `@NonNull` even when real impl returns null | **False negative** | Missed postcondition-violating path |
| Analyzer assumes external library `void` call does not modify heap despite side effects | **False negative** | Unsound summary for frame/effects |
| Analyzer omits unchecked exceptions newly added by override | **False negative** | Real throwing path ignored |
| Analyzer treats unrecognized annotation as enforced contract | **Unsupported conclusion** | Metadata existence does not mean checker enforcement |
| Analyzer misses implementations loaded via reflection/plugins | **False negative or incomplete** | Open/closed world scope and entry points mismatched |

Note that **the same "possible NPE" warning** can be valid if **there exists** one feasible implementation causing an NPE; another caller using a safe implementation is insufficient to refute the warning. To conclude false positive, one must prove **all valid call paths within the stated scope are safe**.

### When override bug reporting holds even if a specific caller does not fail

`UnsafeFormatter` breaks the contract by not handling `null`. Still, a caller passing only non-null strings may run safely. The two facts do not contradict:

- **The implementation violates the base contract** (there exists a base-permitted input it handles wrongly).
- **A particular call site need not fail** if that call's input stays within the domain the implementation handles.

Rules detecting override violations and rules detecting NPEs at a specific call site **do not share the same true/false case set**. Check whether the rule evaluates **general substitutability** or a **concrete failure path**.

## 15. Limits of interprocedural contract analysis

A Java analysis tool can use:

- **AST or bytecode** to find override relations, calls, field accesses, and exception edges.
- **Call graphs** (CHA, RTA, points-to...) to find executable implementations.
- **Method summaries** to capture preconditions, postconditions, exceptional outcomes, and side effects.
- **Abstract interpretation / data-flow** to verify nullness, numeric ranges, taint, or object states.
- **Symbolic execution** to construct counterexamples like `formatter.format(null)`.
- **Annotation info** and package/class default configurations to supply declared contracts.

Sources of limitations:

| Limitation | Practical consequence |
|---|---|
| Missing classpath or older bytecode version | Missing implementations; contract inheritance may be misread |
| Reflection, dynamic proxies, method handles, plugins | Dynamic dispatch may miss targets |
| Generics, bridge methods, overloads | Must resolve exact signatures and dispatch after type erasure |
| Nullness annotations across differing systems | Tool may not recognize or may interpret inconsistently |
| Heap/aliasing, object escape | A callee can mutate state unseen by the caller |
| Recursion, many callers/contexts | Overly broad summaries, reduced precision |
| Exceptions and concurrency | Behavior outside normal completion paths ignored |
| Undeclared business invariants | Tool cannot automatically know all domain expectations |

### Generics and compiler-generated bridges

The Java compiler can generate **bridge methods** to preserve dispatch when generics and covariant returns meet type erasure. A bytecode analyzer should neither treat a bridge as an independent business implementation introducing new bugs nor omit real dispatch edges. Still, bridge details do not alter the basic rule: **overrides must preserve observable contracts for callers via the base type**.

## 16. Contracts in the IDE, build, and CI: checking at the right boundaries

A practical adoption workflow can be split across layers:

| Where it runs | What to check | Guarantee notes |
|---|---|---|
| **IDE** | `@Override`, parameter/return nullness, local preconditions | May not resolve all implementations and generated sources |
| **Build** | Compiler rules, configured annotation processors/checkers, method signatures | Standard Java compiler does not enforce custom nullness contracts by default |
| **PR/CI** | Overrides altered in libraries/interfaces, affected callers, multi-module summaries/call graphs | Changing a base contract can affect implementations untouched in the PR |
| **Deep analysis** | Full implementations, reflection models, side effects, invariants, security paths | Higher cost and still subject to model assumptions |

### Example of a contract change causing regressions

Originally an interface promised only `@Nullable String fetch()`. After changing it to `@NonNull String fetch()`, callers may remove null checks based on the new annotation.

If an existing implementation **can still return null**, changing only the interface annotation without **reviewing overrides** can introduce new NPEs. CI should:

1. Identify implementations of the base method whose contract changed.
2. Re-check the body/summary of each implementation against the new contract.
3. Analyze callers that might change due to the new non-null assumption.
4. Use tests/paths to confirm critical violations.

**Changing annotations alone does not make real code safer.** In fact, if a tool trusts the new annotation without checking implementations, the change can make warnings vanish while runtime hazards remain.

### Code review checklist for overrides

1. Does the method truly **override**, or only **overload/hide**?
2. Which **inputs** does the parent contract permit, including `null` and boundary values?
3. Does the child implementation **reject additional inputs** allowed by the parent?
4. Do child results satisfy **all parent postconditions** on valid inputs?
5. Is there a new **unchecked exception** breaking normal-completion promises?
6. Does it expand **side effects or heap modification rights** beyond the frame condition?
7. Does it preserve **base invariants** at observable boundaries?
8. Which system do the annotations belong to, and which tool **actually understands and checks** them?
9. Is the set of runtime implementations complete (interfaces, subclasses, plugins, reflection)?
10. Do existing callers need re-checking when the base contract changes?

## 17. Self-check exercises

Exercises apply LSP rules and contracts explicitly stated in each prompt. When a snippet uses annotations, interpret `@Nullable`/`@NonNull` as **conceptual contracts**; do not assume the standard Java compiler understands them.

### Exercise A — Tighter subclass parameter

Base allows `@Nullable String`. Override accepts only `@NonNull String`. Is it compatible? Why?

### Exercise B — Broader subclass parameter

Base permits only `@NonNull String`. Override accepts both `null` and non-null. Does this break LSP on preconditions?

### Exercise C — Postcondition

Base promises `@NonNull String` on return; override may return `null`. What error can a call via a base-typed variable encounter if it calls `.length()`?

### Exercise D — Strengthening return

Base permits nullable return; override always returns non-null. Compatible with respect to nullness?

### Exercise E — Is `@Override` enough?

```java
interface Message {
    /** Always returns non-null String. */
    String text();
}
class BadMessage implements Message {
    @Override
    public String text() {
        return null;
    }
}
```

Question: Must the Java compiler reject `text()` solely due to the Javadoc? Which violation could a static checker detect?

### Exercise F — Override or overload?

```java
class A {
    String parse(CharSequence value) {
        return "A";
    }
}
class B extends A {
    String parse(String value) {
        return "B";
    }
}
```

Question: Does `B.parse(String)` override or overload? With `A x = new B(); x.parse("hi");`, what is the result?

### Exercise G — Checked/unchecked exceptions

Base declares no checked exceptions and promises not to throw for `amount == 0`. Override throws `IllegalArgumentException` when `amount == 0`. Does Java let it compile? What about LSP?

### Exercise H — Invariants

`Account` promises a non-negative balance after every public operation. A subclass adds `forceDebt()` setting balance to `-10`. Contract-compatible?

### Exercise I — Frame conditions

Base promises not to mutate `List<String> input`. Override calls `input.replaceAll(...)` and returns `input` itself. Is returning strings with the right contents enough to consider the override compatible?

### Exercise J — Context-aware warning interpretation

An overriding implementation does not handle `null` even though base permits it. Yet one specific caller passes only the string literal `"OK"`. Do the rule **"override breaks contract"** and the rule **"this caller causes NPE"** necessarily reach the same verdict?

### Exercise K — `@Inherited`

If a **class-declared** annotation is marked with `@Inherited`, does it automatically cause annotations placed on **methods** of the parent class to appear as direct annotations on overridden methods via Java reflection?

### Exercise L — Changing interfaces in CI

An interface switches from nullable return to promising non-null. Why is scanning only the modified interface line insufficient to assess safety?

### Answers and explanations

| Exercise | Answer |
|---|---|
| **A** | **No**. Child strengthens the precondition and may reject `null` that parent callers are permitted to pass. |
| **B** | **Does not break** nullness: child accepts more inputs, so the precondition is weaker. |
| **C** | **Incompatible** on postcondition; caller `baseMethod().length()` may hit `NullPointerException`. |
| **D** | **Yes** on nullness: child guarantees more, without stripping callers of base guarantees. |
| **E** | **No**: Java compiler does not enforce Javadoc nullness. A checker can detect a postcondition violation if it recognizes the contract. |
| **F** | **Overload**, not override. Call through static type `A` selects `parse(CharSequence)` and returns **`"A"`**. |
| **G** | Java **allows** unchecked `IllegalArgumentException`. If `0` is valid and base promised normal completion, the override **breaks the contract**. |
| **H** | **No** if `forceDebt()` creates an observable state violating the base invariant. |
| **I** | **No**. Child mutates the input list against the frame condition, even if return values look right. |
| **J** | **Not necessarily**. The override violates general substitutability, yet a caller passing `"OK"` may not trigger an NPE along that path. |
| **K** | **No**. `@Inherited` is a mechanism for class-level annotations; it does not make method annotations automatically inherit that way. |
| **L** | Must verify all implementations selected by dynamic dispatch genuinely return non-null, and whether callers relying on the new contract are safe. |

## 18. Summary

In Java static analysis, **inheritance and overriding** are not merely syntactic relationships between classes and interfaces. They determine **which method actually executes** and **which commitments callers have a right to rely on**. Consequently:

- **An override's precondition must not be stronger** than the base precondition.
- **An override's postcondition must not be weaker** than the base postcondition.
- **Exceptions, frame conditions, and invariants** are also parts of the contract that must be preserved across corresponding paths and states.
- `@Override` and Java's signature/checked-exception restrictions are **language checks**, not substitutes for LSP proofs.
- Nullable/non-null annotations are valuable when **tools understand them, apply them properly on overrides, and verify real implementations**.
- Warnings must be judged by **the property being checked**: "incompatible override" differs from "current caller definitely fails."
- Analyzing across source code, bytecode, libraries, and CI requires accurate **call graphs**, implementation assumptions, summaries, and Java semantics.

**Key takeaway:** A subtype **can do more** (accept more inputs, guarantee stronger results) yet **must not demand more from callers or promise less in results**. That is the foundation for verifying inheritance contracts accurately, avoiding both false alarms and missed bugs when Java selects implementations at runtime.
