# Distinguishing Assumptions, Static Checks, and Mandatory Runtime Checks

## 1. An annotation does not turn bad data into valid data

In Java, developers often annotate that a parameter "must not be `null`", a list "must not be empty", or a value "has been validated." Such notes can help humans, IDEs, and static analyzers understand design intent. Yet **stating a condition does not mean the program executes a check for that condition**.

Consider the following illustrative code, assuming `@NonNullHint` is a project-defined annotation:

```java
@interface NonNullHint {}

static int length(@NonNullHint String text) {
    return text.length();
}
```

The `@NonNullHint` annotation alone **does not make the standard Java compiler reject `length(null)`**, nor does it insert an input-checking statement. If `text == null`, calling `text.length()` still throws `NullPointerException` **due to dereferencing**, not because the annotation was enforced.

To reason accurately about Java static analysis tools, three layers must be separated:

1. **Assumption / contract:** a declaration about permitted data or behavior; it can be a precondition, postcondition, or invariant.
2. **Static checking:** a tool reads source code or bytecode alongside contracts and models to **attempt to prove or warn** before the program runs.
3. **Runtime enforcement:** logic actually executed along the runtime path to check conditions, reject invalid inputs, or throw exceptions.

The lesson **Distinguishing Assumptions, Static Checks, and Mandatory Runtime Checks** belongs to the **Contracts and Annotations** chapter in the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It provides the foundation for understanding warnings about `null`, types, data flow, security, and false positives, while choosing how to integrate tools into the IDE, build, and CI without confusing "annotated" with "protected at runtime."

After this lesson, you will be able to:

- Distinguish what is **promised**, what was **checked by the analyzer**, and what is **actually enforced at runtime**.
- Identify which annotations supply only metadata and which are processed by a configured checker/validator.
- Use explicit checks such as `Objects.requireNonNull`, `if`, and exceptions to guard data boundaries.
- Explain why false assumptions can create false negatives and overly conservative models can produce false positives.
- Read analysis results accurately in the IDE/build/CI, especially with interprocedural calls and untrusted data.

## 2. What do program contracts express?

A **contract** describes the relationship between input state, execution behavior, and observable outcomes. Common forms:

| Contract form | Statement | Example |
| --- | --- | --- |
| **Precondition** | Condition that must be satisfied before calling an operation per contract. | `name != null`, `amount > 0`. |
| **Postcondition** | Condition guaranteed after the method **returns normally**, given matching preconditions and model. | `result != null`, `result >= 0`. |
| **Invariant** | Property that must hold at specified times/states. | `0 <= size && size <= capacity` in valid states of a data structure. |
| **Exceptional contract** | Conditions causing abnormal termination and how errors are represented. | `Objects.requireNonNull(x)` throws `NullPointerException` when `x == null`. |
| **Effect contract** | May it mutate the heap, invoke callbacks, or perform I/O? | Pure methods do not alter observable state per contract. |

Example of documented precondition and postcondition:

```java
/**
 * Precondition: input != null.
 * Normal postcondition: result >= 0.
 */
static int countCharacters(String input) {
    return input.length();
}
```

The comment here describes **intent**. `input.length()` returns a non-negative integer **only if the call completes normally**; when `input == null`, the call throws NPE. If callers always obey the precondition, the function works validly without an entry guard. However, with external inputs, **writing a comment cannot prove every caller will comply**.

### 2.1. A contract is a conditional proposition, not magic

Read a method with a contract in logical form:

```text
If:   precondition P holds when the method begins,
and:  the method terminates normally,
then: postcondition Q must hold when the method returns.
```

This is a **conditional** reading; it does not say the method definitely terminates, throws no errors, or that the precondition validates itself. Analysis can use the contract as a premise, yet a premise is useful only when **there is basis to believe it holds at the point of use**.

### 2.2. Three sources of contracts

- **Language / runtime:** type constraints and execution rules defined by Java/JVM—for instance, dereferencing a `null` reference throws NPE at execution.
- **Project- or library-declared contracts:** JavaDoc, annotations, interfaces, and API specs; degree of verification depends on configuration.
- **Analyzer assumptions:** premises about entry points, inputs, classpath, frameworks, multithreading, native code, or values deemed trustworthy.

The third source often **does not appear as a statement in the program**. For example, an analyzer configured with "parameter `userId` on every controller is always non-`null`." If the framework can actually invoke a controller with `null`, a `SAFE` verdict based on that assumption does not hold for all real execution paths.

## 3. Comparing three layers: assumptions, static checks, and runtime checks

| Question | Assumption / contract | Static check | Runtime check |
| --- | --- | --- | --- |
| When does it happen? | When designing/specifying an API or model. | Before running the app: in IDE, build, CI, or scan jobs. | When the program executes the path containing the check. |
| Focus of interest | What is **promised** to hold. | What can be **proved/warned** from code and models. | **Actual** values of the current run. |
| Automatically blocks invalid input? | No, if merely a declaration. | Not directly; can **fail the build** per policy. | Yes, if a guard actually executes and handles violations. |
| Can bugs still slip through? | Yes, if callers/system break promises. | Yes, due to model limits, precision, rules, or scope. | Yes, if guards are missing, bypassed, or check the wrong property. |
| Typical evidence | JavaDoc, annotations, API specs. | Diagnostics, proofs, abstract states, CFG/path conditions. | Exceptions, validator results, `if` branches, runtime logs/tests. |

A check can span **multiple layers simultaneously**. Example:

```java
static String normalize(String text) {
    java.util.Objects.requireNonNull(text, "text");
    return text.trim();
}
```

At runtime, `requireNonNull` checks the input and throws NPE if needed. Simultaneously, an analyzer that understands `Objects.requireNonNull`'s contract can infer that **along the normal continuation path**, `text = NonNull` before `trim()`. The two effects do not exclude each other: **the runtime guard is protective code**, while the static outcome is an **argument built on that protective code**.

```mermaid
flowchart TD
    A["API receives data at runtime"] --> B["Contract: text must be non-null"]
    B --> C["Analyzer reads code + model"]
    B --> D["Runtime: real check if guard exists"]
    C --> E["Warns or proves within assumption scope"]
    D --> F{"text == null?"}
    F -- "Yes" --> G["Throws exception / rejects input"]
    F -- "No" --> H["Continues execution"]
```

## 4. Java annotations: metadata does not mean an enforcement mechanism

Annotations are part of the Java language, attached to declarations or permitted type positions, with concrete semantics depending on **the annotation definition and the component reading it**. A user-created annotation does not automatically cause runtime behavior to change.

The following is a **standalone, compilable Java class** illustrating an annotation readable via reflection yet **not enforcing** non-`null` rules:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

public class AnnotationMetadataDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    @interface NonNullHint {}

    static int annotatedLength(@NonNullHint String text) {
        return text.length();
    }

    public static void main(String[] args) {
        try {
            System.out.println(annotatedLength(null));
        } catch (NullPointerException ex) {
            System.out.println("NPE from dereference");
        }
    }
}
```

`@Retention(RUNTIME)` lets the annotation remain queryable via reflection at runtime. Yet **having metadata at runtime does not mean the JVM invokes a validator**. The class above throws NPE because of `text.length()`, not because `@NonNullHint` blocked `null` at the boundary.

### 4.1. Three annotation retention policies

| Retention | Where does the annotation exist? | Automatically executes runtime checks? |
| --- | --- | --- |
| `SOURCE` | Present in source code for compilers or source processors; not kept in class files. | **No**. |
| `CLASS` | Written into class files, though not necessarily exposed via standard runtime reflection. | **No**. |
| `RUNTIME` | Present in class files and available to runtime reflection per annotation rules. | **No** — requires code/framework to read and enforce the rule. |

**Retention** describes only metadata persistence/visibility; **`@Target`** restricts placement positions; **neither property turns a nullness promise into a runtime guard**.

### 4.2. Do not assume all `@NotNull` or `@NonNull` annotations are the same kind

In the Java ecosystem, many libraries define similarly named annotations: nullness annotations for static checkers, constraints for validation frameworks, or IDE/build plugin annotations. They are **not equivalent by default** in package, retention, applicability to generics/type uses, or how they are checked.

Example:

```java
// Conceptual illustration: annotations here belong to external libraries outside the JDK.
// import org.somepackage.NonNull;
// import jakarta.validation.constraints.NotNull;
```

One cannot conclude from the short name `@NotNull` alone that `javac` will reject `foo(null)` or that runtime will throw an exception **at the boundary**. Before trusting any annotation, determine its **fully qualified class name**, supporting analyzer/validator, enabled scope, and error-handling behavior.

### 4.3. Annotations and contracts can be wrong

```java
// Suppose @NonNullHint above was declared for the whole method.
// A static checker may trust or check this contract;
// the Java runtime does not automatically ensure it holds.
```

If a function declares a non-`null` return while an actual branch returns `null`, the static outcome depends on whether the tool **checks the body** or **trusts the annotation as an axiom**. Trusting a wrong contract can miss bugs at callers; checking and reporting violations at the declaration catches issues earlier.

## 5. Static checking has multiple layers, and not all are done by `javac`

In a Java build, three components often lumped together under "compiler" must be separated:

1. **Mandatory Java language rules:** `javac` checks syntax, types, member accessibility, definite assignment, and other language-mandated rules. Violations normally fail compilation.
2. **Annotation processors, compiler plugins, or static checkers:** extension tools can read annotations or source code, apply nullness/taint/contract rules, and emit warnings or errors depending on configuration. This is **not default behavior of every `javac`**.
3. **Standalone analyzers:** tools can scan source/bytecode, build CFGs/call graphs, run data-flow/abstract interpretation or symbolic execution, and report to the IDE or build/CI. Some rules understand contracts; others do not.

For instance, standard `javac` normally compiles the following even though running it causes an NPE:

```java
static int dereferenceNull() {
    String text = null;
    return text.length();
}
```

This does **not** mean the compiler checks no errors: for instance, reading a local variable not definitely assigned violates the language's **definite assignment** rule. However, traditional Java **has no general rule** requiring every reference to be proved `NonNull` before dereferencing. An additional nullness checker can flag `text.length()` before execution.

### 5.1. Does static checking prove from code or trust an assumption?

Consider two ways of analyzing the same method:

```java
static int count(String text) {
    return text.length();
}
```

- **Without an input contract:** a conservative analyzer may set `text = MaybeNull` at entry and warn *possible null dereference*.
- **With an applied `text != null` assumption:** the analyzer may set `text = NonNull` at entry and prove the dereference safe **conditioned on the assumption holding**.

The second conclusion is a **conditional proof**. If a caller outside analysis scope can still pass `null`, one must not infer that every real execution is safe. Check caller conditions, framework-enforced contracts, or entry runtime guards.

### 5.2. Interprocedural analysis: where the checking burden sits

```java
static int callee(String input) {
    return input.length();
}

static int caller(String value) {
    return callee(value);
}
```

If `callee` has the precondition `input != null`, the **caller** bears the responsibility to ensure that condition when calling. An interprocedural analyzer can propagate `value`'s nullness to `input` and report at the call site or callee. If analyzing only the callee under the assumption that the contract holds, it may **fail to detect a violating caller** when the caller lies outside entry points/the call graph.

```mermaid
flowchart LR
    A["Caller: value may be null"] --> B["Call callee(value)"]
    B --> C["Precondition: input != null"]
    C --> D["Callee: input.length()"]
    A -. "must be checked / proved" .-> C
```

### 5.3. Factors causing static checkers to reach different conclusions

| Factor | Impact |
| --- | --- |
| **Exact annotation type** | Different packages can carry different semantics or go unrecognized by the checker. |
| **Included classpath and sources** | Missing callee bodies or dependencies weaken summaries or omit call targets. |
| **Package/module default nullness** | Default rules may treat reference types as non-null or unknown depending on config. |
| **Enabled rules, warning/error severity** | A warning might appear in the IDE without failing the build. |
| **Added summaries/contracts** | Can increase precision when accurate; can cause false negatives when wrong. |
| **Analysis bounds** | Depth limits, timeouts, reflection/native code yield incomplete conclusions. |

To use static checking as a **quality gate**, configure the checked rules, severities, and CI failure policies. Saying "annotations are enabled" is insufficient to claim the build rejects violating data or the program has runtime validation.

## 6. Runtime enforcement: checks must lie on actual execution paths

A **runtime check** is a condition evaluated when code runs. It may throw an exception, return an error, or branch elsewhere. The crux is **whether execution actually passes through the guard before using the value**.

### 6.1. Using `Objects.requireNonNull` for non-`null` preconditions

```java
import java.util.Objects;

static int validatedLength(String text) {
    Objects.requireNonNull(text, "text");
    return text.length();
}
```

`requireNonNull` checks the reference during **that execution**. When `text == null`, it throws `NullPointerException` and execution **does not proceed normally** to `text.length()`. When `text != null`, execution continues and can use the value null-safely on the normal branch.

`requireNonNull` **does not turn** a null value into a non-null value. It implements a **fail-fast** policy at the boundary, making error origins clearer than letting an NPE occur deep inside algorithms.

### 6.2. Using `IllegalArgumentException` for value constraints

```java
static int takePrefixLength(String text, int maxLength) {
    java.util.Objects.requireNonNull(text, "text");
    if (maxLength < 0) {
        throw new IllegalArgumentException("maxLength must be >= 0");
    }
    return Math.min(text.length(), maxLength);
}
```

This snippet enforces `text != null` and `maxLength >= 0` when the method is called. `Math.min(...)` returns a non-negative result on the normal path under those preconditions. **No annotation is needed** for the runtime to execute both checks.

Distinguish:

- `NullPointerException`: a common API choice when a required reference parameter must not be `null` (as in `Objects.requireNonNull`).
- `IllegalArgumentException`: common choice when **parameter values** are invalid, e.g., negative numbers or malformed strings.
- `IllegalStateException`: common choice when **object state** disallows the operation, not necessarily invalid parameters.

Choosing exception types is part of **API contract design**; the runtime does not automatically decide policies for project-specific rules.

### 6.3. Index checks via conditions or library APIs

```java
static int getAt(int[] data, int index) {
    java.util.Objects.requireNonNull(data, "data");
    java.util.Objects.checkIndex(index, data.length);
    return data[index];
}
```

`Objects.checkIndex(index, length)` checks `0 <= index < length` and throws `IndexOutOfBoundsException` otherwise. The example uses an API available since Java 9. Java already performs bounds checking on array access; explicit guards **place protection before the usage site** and can aid error reporting or static analysis, rather than turning array reads into unchecked operations.

### 6.4. Guards can be in the wrong position

```java
static int wrongOrder(String text) {
    int len = text.length(); // Can throw NPE before guard runs
    java.util.Objects.requireNonNull(text, "text");
    return len;
}
```

Having a guard **afterward** does not protect a dereference **before** it. Accurate analysis must be *flow-sensitive* to recognize order; an annotation on the method does not alter this runtime order either.

### 6.5. `null` and invalid values are two different properties

```java
static String normalizeUsername(String userName) {
    java.util.Objects.requireNonNull(userName, "userName");
    String normalized = userName.trim();
    if (normalized.isEmpty()) {
        throw new IllegalArgumentException("userName must not be blank");
    }
    return normalized;
}
```

Checking **non-`null`** does not prove a string is **non-empty**. Checking **non-empty after `trim()`** does not prove every security property of the string. Each contract must be stated and checked for the exact property to guarantee.

## 7. Java `assert` differs from mandatory input validation

Java provides `assert condition;` or `assert condition : message;`. **Assertions are toggleable runtime checks**, typically used to verify internal assumptions during development; they are not equivalent to mandatory validation at API boundaries.

```java
static int usingAssert(String text) {
    assert text != null : "text must not be null";
    return text.length();
}
```

By default in typical JVM runs, assertions are **disabled** unless configured. When `assert` is disabled, the condition expression is not evaluated to perform the check, and `text == null` can still cause an NPE at `length()`. When assertions are enabled with `-ea` or `-enableassertions` for the relevant class/scope, a failing assertion throws `AssertionError`.

```bash
# When saved in a runnable class, e.g., ContractDemo:
java ContractDemo
java -ea ContractDemo
```

**Warning:** `-ea` is a JVM runtime option for matching classes/packages; it is not a compile-time transformation making `assert` always run. An application may be deployed in an environment **without** assertions enabled, so never use `assert` as the sole protection for inputs from HTTP, networks, files, databases, or users.

### 7.1. `assert` with side effects causes inconsistent behavior

```java
int counter = 0;
assert ++counter > 0;
System.out.println(counter);
```

When assertions are disabled, `++counter` does not run and `counter` stays `0`; when assertions are enabled, `counter` becomes `1`. Never put **state-mutating logic** inside an assertion expression. That is a major reason to use assertions only for checking invariants already guaranteed by other program logic, not as mandatory business steps.

### 7.2. `assume` in analyzers is not Java's `assert` statement

Some symbolic execution solvers provide an operation or API like `assume(x != null)`: it **narrows the analyzed state space** to states satisfying the condition. Without a corresponding runtime guard, `assume` **does not stop** real callers from passing `null`.

```text
Analysis: assume(input != null)
-> drops input == null paths from the model under consideration.

Runtime: Objects.requireNonNull(input)
-> if input == null, throws NPE on that run.
```

Java **has no general `assume` keyword** with standard verification semantics. When encountering `assume`, identify whether it is a model construct, a testing framework API, or a custom helper; never infer that it enforces contracts in deployed production code.

## 8. Validation frameworks: annotations can execute if a trigger exists

For example, **Jakarta Validation** uses annotations such as `@NotNull` and `@Size` to declare constraints; a compatible **Validation provider** and a validation call or framework integration evaluate them. These annotations **do not execute automatically merely by appearing in source**.

```java
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public class CreateUserRequest {
    @NotNull
    @Size(min = 1, max = 40)
    public String username;
}
```

**Note:** `jakarta.validation.*` is not available in every plain JDK. The example requires the API dependency and a compatible Validation provider; this is an **external library usage example**, not a standalone JDK program.

An explicit checking path can look like:

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import java.util.Set;

static void check(CreateUserRequest request) {
    java.util.Objects.requireNonNull(request, "request");
    ValidatorFactory factory = Validation.buildDefaultValidatorFactory();
    try {
        Validator validator = factory.getValidator();
        Set<ConstraintViolation<CreateUserRequest>> violations =
                validator.validate(request);
        if (!violations.isEmpty()) {
            throw new IllegalArgumentException("Invalid request: " + violations.size());
        }
    } finally {
        factory.close();
    }
}
```

Here **calling `validator.validate(request)` triggers constraint evaluation** for the object and appropriate constraint groups. Then `if (!violations.isEmpty())` enforces the rejection policy. Without such a call or equivalent framework path, the object can still hold `username == null` without the JVM throwing automatically just because the field is marked `@NotNull`.

### 8.1. `@NotNull` and `@Size` constraints are not the same

Under typical Jakarta Validation rules:

- `@NotNull` requires the value to be non-`null`, **without** asserting the string has characters.
- `@Size(min = 1, max = 40)` checks size on supported types, yet **`null` is treated as valid by `@Size`**; combine with `@NotNull` if `null` must be forbidden.
- An all-whitespace string of length greater than `0` can pass `@Size(min = 1)`; if blank strings must be rejected, use a constraint or check suited to that requirement.

This shows that **constraints check distinct properties**. Never interpret `@Size(min=1)` as "guaranteed non-null and valid for all purposes."

### 8.2. Automatic validator invocation in frameworks is a configuration condition, not a Java law

A framework can integrate validation at boundaries such as controllers, binders, or method interceptors when properly annotated and configured. Still, verify **version, validator registration, trigger points, groups, and call flows**. One cannot assume every direct Java call to a method is validated just because the method carries constraint annotations.

Some AOP/proxy mechanisms apply validation only to calls **going through the proxy**; direct internal calls or objects created outside the container may bypass interceptors. This varies by framework and configuration, so verify in practice rather than treating it as a universal rule across all libraries.

### 8.3. `@Valid` directs nested traversal, not an independent guarantee

In Jakarta Validation, `@Valid` specifies *cascaded validation* on related objects when a validation pass runs. Adding `@Valid` alone **does not trigger** a validation pass without a validator or proper integration point.

A request validated at an HTTP boundary may be valid on entry and later mutated by internal code into a violating state. To preserve long-term invariants, choose proper object design, checks on mutation, or data immutability; a single entry validation **does not permanently guarantee** all subsequent states remain valid.

## 9. Some annotations have build-time checking effects — yet which effects?

Saying "annotations are just metadata" is **inaccurate if taken to mean no annotation produces tooling effects**. Java and build extensions include annotations processed by the compiler or processors under concrete rules. What must be separated is **who processes them** and **what kind of check it performs**.

### 9.1. `@Override` is checked by the compiler

```java
class Base {
    void work() {}
}

class Child extends Base {
    @Override
    void work() {}
}
```

`@Override` is understood by `javac` per language rules: if the method **does not actually override/implement** a matching method, the compiler emits an error. Thus this annotation has a **compile-time static checking effect**. Yet it **does not** prove `work()` cannot throw NPE or corrupt data; the checked scope is the override relationship.

### 9.2. `@FunctionalInterface` and `@SuppressWarnings` are not like runtime guards

```java
@FunctionalInterface
interface Action {
    void run();
}
```

`@FunctionalInterface` requires the interface declaration to satisfy Java's functional-interface definition; the compiler can reject invalid declarations. `@SuppressWarnings` instructs the compiler or recognizing tools **to reduce or hide matching warnings**, yet does not fix the root bug or insert runtime checks.

**Do not infer that any annotation causes compile errors when a contract is broken** just because `@Override` does. Read the semantics of each annotation and the enabled processors.

### 9.3. Processors can generate code, yet inspect the generated code

Some libraries/code-generation tools have annotations or mechanisms that emit **additional code**, such as adding `null` checks into processed methods at build time. In that case, runtime enforcement happens via **the generated code** if the compilation pipeline actually applies that transformation.

However, this is behavior of **a specific processor**, not a default JVM rule for every `@NonNull` annotation. When verification is needed, check whether the tool is active, build configuration, compiled bytecode, test results, and behavior when called from code outside the framework.

## 10. Runtime guards are an information source for data-flow analysis

A flow-sensitive analyzer can use real checking statements to narrow states at each CFG location. This explains why **placing explicit guards** sometimes both improves runtime safety and reduces false positives.

### 10.1. After `requireNonNull`, only the normal path continues

```java
static int count(String text) {
    java.util.Objects.requireNonNull(text, "text");
    return text.length();
}
```

Suppose `text = MaybeNull` at entry. An analyzer knowing `requireNonNull`'s contract can create two paths:

```text
Path 1: text == null  -> requireNonNull throws NPE.
Path 2: text != null  -> requireNonNull returns normally,
                         text = NonNull at text.length().
```

Saying "`count(null)` is safe" is **wrong** if taken to mean calling the function throws no exception; `count(null)` throws NPE. Yet saying "dereferencing at `text.length()` cannot receive `null` on reachable paths" is **true in the model**. Analyzer conclusions must always be tied to **the exact error site and property kind**.

### 10.2. Catching exceptions can create extra paths

```java
static int fallback(String input) {
    try {
        return count(input);
    } catch (NullPointerException ex) {
        return 0;
    }
}
```

`fallback(null)` can return `0` by catching NPE. However, **catching all `NullPointerException`s is not an ideal way to validate inputs**: if `count` later develops another NPE from a programming bug, `fallback` may mask that bug too. An explicit guard like `if (input == null) return 0;` usually expresses intent more clearly. Analyzers must consider both **normal and exceptional edges** when tracking call effects.

### 10.3. Nullness changes over time

```java
static int changed(String input, boolean clear) {
    if (input == null) return 0;
    if (clear) input = null;
    return input.length();
}
```

The first check guarantees `input != null` at one point; the assignment on `clear == true` changes the state to `Null` right before the dereference. An analyzer keeping only "seen `input != null` before" without tracking **assignment transfers** will miss the bug. Contracts or annotations at the top of a method likewise do not preserve non-`null` across reassignments.

### 10.4. Not every field read yields the same value

```java
class SharedConfig {
    volatile String endpoint = "service";

    int length() {
        if (endpoint != null) {
            return endpoint.length();
        }
        return 0;
    }
}
```

If another thread can assign `endpoint = null` between **two reads of the volatile field**, the first read is non-`null` while the second read is `null`. `volatile` provides visibility and ordering guarantees, **not atomic check-then-use**.

In this situation, reading a **local snapshot** and then checking and using that same snapshot avoids NPEs caused by the field changing between two reads:

```java
int length() {
    String snapshot = endpoint;
    return snapshot == null ? 0 : snapshot.length();
}
```

A `@NonNull` annotation on a mutable field does not solve concurrency if runtime can still write `null`. Here contracts, data flow, and concurrency models must be examined together.

### 10.5. Side effects of calls can temporarily break invariants

```java
class Session {
    String token = "active";

    void invalidate() {
        token = null;
    }

    int size() {
        if (token == null) return 0;
        invalidate();
        return token.length();
    }
}
```

After `if`, `token` is known non-`null`; after `invalidate()`, the field is set to `null`. To conclude accurately, the analyzer needs **method summaries / heap effects** of the call, not just annotations on `token`. This becomes even harder when side effects come from unmodeled native code or framework callbacks.

## 11. Contracts across multiple methods and the substitution principle

Contracts can be viewed as **two-sided** responsibilities:

- **Caller:** establishes preconditions prior to the call.
- **Callee:** performs behavior and guarantees promised postconditions on normal return, under stated assumptions.

### 11.1. Failure because caller assumes callee checks

```java
static int countLetters(String text) {
    return text.length(); // Contract precondition: text != null.
}

static int api(String rawInput) {
    return countLetters(rawInput);
}
```

If `rawInput` can be `null`, and `countLetters` only **promises** a non-null requirement without **enforcing** it at the boundary, `api(null)` still causes NPE. The fix depends on design: `api` validates input per API rules, or `countLetters` guards its own boundary. A precondition-aware static checker should warn at the violating **caller** if it tracks data flow accurately enough.

### 11.2. Failure because callee promises a postcondition without keeping it

```java
static String fetchName(boolean found) {
    if (found) return "guest";
    return null;
}

static int useName(boolean found) {
    return fetchName(found).length();
}
```

If a library or annotation **declares** `fetchName` always returns `NonNull` on all normal return paths, that promise is **false** in this example when `found == false`. An analyzer that trusts postconditions without **inspecting the body** can miss the NPE in `useName(false)`. Analyzers checking declaration–implementation consistency have a chance to catch **contract violations at the source**.

### 11.3. Overrides must not arbitrarily make contracts harder to satisfy

Consider an interface and implementation:

```java
interface LabelService {
    String label(String input);
}

class StrictLabelService implements LabelService {
    @Override
    public String label(String input) {
        java.util.Objects.requireNonNull(input, "input");
        return input.toUpperCase();
    }
}
```

If `LabelService.label`'s contract **permits `input == null`**, the implementation above **rejects** `null`: it strengthened the **precondition** compared to the interface. In substitution-based contract design (*Liskov substitution*), an implementation must not **strengthen preconditions** or **weaken postconditions** of the base type in ways that break valid callers.

**Note:** The Java compiler does not automatically infer or check all behavioral contract violations of this kind. `@Override` confirms the override relationship, **not** compatibility of nullness or side effects. Some nullness checkers can verify contract inheritance rules if configured with corresponding annotations.

### 11.4. Postconditions hold only on normal return paths

```java
static String checked(String input) {
    return java.util.Objects.requireNonNull(input);
}
```

One can state the contract **"if `checked` returns normally, the result is non-`null`"**; one cannot state **"the function always returns a non-`null` result for all inputs"** if `input` can be `null`, because in that case it **throws NPE**. Static analysis and API documentation must keep normal and exceptional branches distinct.

## 12. Protecting trust boundaries with layered checks

In real systems, inputs can arrive from HTTP, CLI, files, databases, message brokers, or third-party libraries. Such data may violate internal contracts. A design can layer defenses:

```text
External input
    |
    v
Parse / verify data structure
    |
    v
Runtime validation at boundary (reject invalid values)
    |
    v
Data verified within a defined scope
    |
    v
Domain/service/repository
    |
    └─ Static checker can verify calls obey contracts
```

### 12.1. "Validated once" requires scope and time bounds

If a mutable object is validated at a controller and then mutated by a service, invariants may no longer hold. Therefore:

- **At boundaries:** check data arriving from untrusted sources.
- **In domain objects:** design constructors/factories/setters to maintain invariants, or check before critical operations.
- **Between methods:** document clear contracts and verify caller–callee compliance with static analysis where possible.
- **Before sensitive sinks:** apply property-specific safeguards, not merely relying on non-`null` input.

### 12.2. Annotations are inputs for proofs, not free passes

An annotation can be an **input to reasoning**: if `input` is declared non-null and the tool trusts the contract, it can prune the `input == null` path. Yet for results to mean anything at runtime, we must know **who guarantees the contract** and by what mechanism: compile-time proof at every caller, runtime guards at every entry point, or an independently verified environmental assumption.

If a plugin calls a method directly outside the HTTP/controller flow that holds the validator, the contract must also be applied **on the plugin call path**, or the method must defend itself. Never assume every caller goes through a specific interceptor.

## 13. Security: non-null or validated data can still be dangerous

Security flaws often involve **data properties and how data is used**, not merely whether data satisfies a structural constraint. For example, a `String` that is non-`null`, under length 40, and non-empty **can still contain special characters** altering SQL syntax if concatenated directly into a query.

### 13.1. Anti-pattern: treating structural validation as SQL sanitization

```java
import java.sql.SQLException;
import java.sql.Statement;

static void findUser(Statement statement, String userInput)
        throws SQLException {
    java.util.Objects.requireNonNull(statement, "statement");
    java.util.Objects.requireNonNull(userInput, "userInput");
    if (userInput.length() > 40) {
        throw new IllegalArgumentException("Input too long");
    }

    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + userInput + "'");
}
```

The entry guards enforced **`statement != null`**, **`userInput != null`**, and **max length 40** on normal paths. Yet they **do not eliminate the input's ability to alter SQL structure** when concatenated directly. If `userInput` comes from an untrusted source, this remains a **SQL injection** risk pattern.

### 13.2. Safer pattern: parameterized queries

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void findUserSafely(Connection connection, String userInput)
        throws SQLException {
    java.util.Objects.requireNonNull(connection, "connection");
    java.util.Objects.requireNonNull(userInput, "userInput");

    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (ResultSet results = statement.executeQuery()) {
            while (results.next()) {
                System.out.println(results.getLong("id"));
            }
        }
    }
}
```

`PreparedStatement` with placeholders separates **SQL structure** from **data values** for value parameters. `@NotNull`, `Objects.requireNonNull`, or length checks cannot replace that. A static taint analyzer must track **sources** (untrusted inputs), **flows** (concatenation, parameter passing), and **sinks** (SQL APIs), while evaluating whether paths to the sink are executable.

### 13.3. Distinguishing three contract types in the same flow

| Condition type | Example | What does it fail to prove? |
| --- | --- | --- |
| **Nullness** | `userInput != null` | Does not guarantee input format or SQL safety. |
| **Structural/business validation** | `1 <= length <= 40` | Does not sanitize taint or rule out all dangerous payloads. |
| **Safe API usage** | `PreparedStatement` placeholders for data | Does not prove the caller is authorized to query, or that the query is business-correct. |

A proper design often needs **all** corresponding checks. Never apply "validated" as a blanket label and infer every security property is guaranteed.

### 13.4. Call paths bypassing validators can break security assumptions

If a controller validates requests yet a service can be called directly by **message handlers, scheduled jobs, CLI, unit tests, or plugins**, the service's inputs do not always originate from the controller. An analyzer assuming "service inputs are validated" without proving all entry points pass through validation can miss bad or dangerous data on alternate paths.

This is why **interprocedural analysis, call graphs, entry points, and framework modeling** are essential when using contracts in security assessments.

## 14. How false assumptions impact soundness and false negatives

Static analyzers must often **approximate** program behavior. Sometimes tools adopt assumptions like "this parameter is non-null" or "this method has no side effects" to prune paths. If the assumption **truly holds**, reasoning becomes sharper. If the assumption is **false**, pruning paths can cause the analyzer to **miss real bugs**.

### 14.1. An assumption can mistakenly prune an NPE path

```java
static String sometimesNull(boolean exists) {
    return exists ? "ok" : null;
}

static int read(boolean exists) {
    return sometimesNull(exists).length();
}
```

If an external contract **falsely asserts** `sometimesNull` always returns `NonNull`, an analyzer trusting the contract may not warn at `read(false)`. Runtime still throws NPE when `exists == false`. This is an example of a **false negative due to a false premise**.

Conversely, an analyzer unaware of the body that treats the result as `MaybeNull` can report *possible NPE*. If the real implementation always returns non-null, that warning may be a false positive. You cannot evaluate either scenario without **assessing whether the contract is trustworthy**.

### 14.2. Unknown effects also carry two treatments, two risks

```java
class Holder {
    String value = "ready";
}

static native void modify(Holder holder);

static int risky(Holder holder) {
    if (holder == null || holder.value == null) return 0;
    modify(holder);
    return holder.value.length();
}
```

If `modify` is a native implementation capable of setting `holder.value` to `null`, an analyzer assuming "no side effects" will **miss** the NPE. If the analyzer conservatively assumes the function may mutate that field, it can warn; if the native code does not modify the field, the warning is a **false positive due to approximation**.

"Pure"/"does not mutate" annotations or summaries have value only when **verified against the running implementation version**. Reflection, dynamic class loading, and native code can all leave method bodies absent from Java source/bytecode analysis.

### 14.3. `SAFE`, `POTENTIAL`, `CONFIRMED`, and `UNKNOWN`

| Conceptual label | Appropriate evidence | What must not be inferred |
| --- | --- | --- |
| **`SAFE` per property and scope** | Sound proof in the model under stated assumptions. | Does not mean all inputs/deployments are protected if assumptions fail. |
| **`POTENTIAL` / warning** | Abstract domain includes potentially faulty states, no confirmed witness yet. | Does not assert the bug definitely occurs. |
| **`CONFIRMED` / witness** | Path/input proves the bug per confirmation criteria. | Does not assert the tool found all other bugs. |
| **`UNKNOWN` / `INCOMPLETE`** | Timeouts, truncated paths, unmodeled libraries, unsolved constraints. | Must never be treated as proved safe. |

These are **conceptual labels for interpreting results**, not a standard state system across all analyzers. Interpret outputs according to **rule kind, warning semantics, and actual tool documentation**.

### 14.4. Accuracy of the Java model also matters

```java
static boolean alwaysGreater(int x) {
    return x + 1 > x;
}
```

Over mathematical integers, the expression is always true. For Java `int`, `x = Integer.MAX_VALUE` overflows addition to `Integer.MIN_VALUE`, making the expression `false`. A checker using unbounded integer arithmetic and claiming the `false` branch is infeasible uses **the wrong model for Java**, risking missed bugs. Similarly, autounboxing, short-circuiting, `try/catch`, aliasing, concurrency, and evaluation order must be accounted for when reasoning with contracts.

## 15. Integrating into IDE, build, and CI without false assurances

A development team typically combines **annotations**, **static checking**, and **runtime checks**. Yet each mechanism must have its **scope and trigger point** verified.

| Environment | Primary goal | What to verify |
| --- | --- | --- |
| **IDE** | Early warnings, explaining potential contract violations. | Is the plugin/checker enabled, annotation recognized, which rules run? |
| **Compile/build** | Apply mandatory checks when producing artifacts. | Do compiler plugins/processors/analyzers actually run, and do warnings fail the build per policy? |
| **CI** | Consistent checks and retaining results for review. | Matching JDK, classpath, rules, tool versions; separate findings from incomplete analysis. |
| **Runtime** | Guard boundaries against real data. | Do guards, validators, or interceptors actually execute on relevant call paths? |

### 15.1. Avoiding a "green" build missing a checking layer

Suppose a team puts `@NonNull` on all parameters, IDE plugins show warnings, yet the CI pipeline runs plain `javac` without enabling the corresponding nullness checker. A call passing `null` can **still compile**. Then "green CI" proves only that the checks **configured in CI** passed, not that nullness contracts were checked project-wide.

Conversely, if CI has a checker failing calls with `null`, **build failure is a static-checking policy**; it does not mean runtime automatically injects guards protecting the app from callers outside checker scope.

### 15.2. Testing whether configuration actually works

One way to verify in a test project is creating an **intentional error sample**:

```java
static int sourceOfWarning() {
    String value = null;
    return value.length();
}
```

If the team expects an NPE rule to emit warnings/errors, verify whether **the configured scan** actually catches that sample. Distinguish plain `javac` from specialized checkers, since the standard compiler does not necessarily catch runtime NPEs in such code. Keep experiments in a dedicated test environment and **never commit intentional bugs to production code**.

Another example is unit/integration tests hitting endpoints with constraint-violating requests to verify the framework **rejects them as designed**, rather than merely asserting `@NotNull` is present.

### 15.3. Three questions for a contract in code review

1. **Who guarantees the precondition?** Were callers verified by static proof, or does the boundary have real guards?
2. **Who verifies the postcondition?** Was the callee checked by a checker, or is the annotation merely trusted as a promise?
3. **Which execution paths can bypass checking?** Other entry points, direct calls bypassing proxies, mutation after validation, reflection, or native code?

If left unanswered, the contract should be treated only as an **unconfirmed assumption/specification**, not safety evidence.

### 15.4. Suppress only after establishing a path argument

When a tool reports *possible NPE* yet you believe the API contract holds, do not suppress immediately. First determine:

- Can any runtime path actually feed `null` into the call site?
- Is any annotation or summary **trusted** without being checked?
- Do guards run only at certain entry points or after the dereference?
- Could native calls / heap mutations / aliasing invalidate the prior assumption?
- Did the tool record `UNKNOWN`, depth limits, missing dependencies, or disabled rules?

If the faulty path is proved infeasible within clear scope, document the false positive and suppress narrowly per project process. If unknown, add evidence or runtime guards before considering the warning handled.

## 16. Standalone Java experiment: promises and real checks

The following example runs on a standard JDK, **without external Validation dependencies**. It uses a project-defined annotation, a promise-only method, and a guarded method:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Objects;

public class ContractLayersDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    @interface NonNullHint {}

    static int promiseOnly(@NonNullHint String text) {
        return text.length();
    }

    static int checked(String text) {
        Objects.requireNonNull(text, "text");
        return text.length();
    }

    static int safeFallback(String text) {
        if (text == null) return 0;
        return text.length();
    }

    public static void main(String[] args) {
        System.out.println(safeFallback(null)); // 0

        try {
            promiseOnly(null);
        } catch (NullPointerException ex) {
            System.out.println("promiseOnly: NPE at dereference");
        }

        try {
            checked(null);
        } catch (NullPointerException ex) {
            System.out.println("checked: NPE from guard");
        }
    }
}
```

Save in `ContractLayersDemo.java`, then run in a dedicated experiment directory:

```bash
javac ContractLayersDemo.java
java ContractLayersDemo
```

Expected output:

```text
0
promiseOnly: NPE at dereference
checked: NPE from guard
```

**Layer-by-layer explanation:**

- `@NonNullHint` is merely **metadata** defined in the example. It does not block `promiseOnly(null)`.
- `promiseOnly(null)` throws NPE **when dereferencing** `text.length()`. Its throwing NPE is not proof the annotation was enforced.
- `checked(null)` throws NPE **right at `Objects.requireNonNull`**, before using the value.
- `safeFallback(null)` deliberately **returns `0`**, representing a different business policy from fail-fast.

All three methods can be statically analyzed, with warning levels depending on checker and configuration. **One run with a few inputs does not prove all other behaviors safe**; the experiment's value is separating condition sources from check points.

## 17. Self-check exercises

For each case, answer **(a) what is declared, (b) what tools can check before running, and (c) what runtime actually enforces**. Examples are standalone; some snippets must be placed inside a valid Java class or given appropriate dependencies when practicing.

### Exercise 1 — Project-defined annotation

```java
@interface NonNullHint {}

static int length(@NonNullHint String s) {
    return s.length();
}
```

With only the annotation declaration above, must standard `javac` reject `length(null)`? If executed, where does the error originate? Is a runtime guard needed if the API wants to reject `null` explicitly at entry?

### Exercise 2 — An annotation retained until runtime

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface Required {}
```

What does `RetentionPolicy.RUNTIME` guarantee? Does it make the JVM automatically check `@Required` when calling the method? If not, which component must perform the check?

### Exercise 3 — `assert` is not mandatory validation

```java
static int count(String s) {
    assert s != null;
    return s.length();
}
```

What happens with `count(null)` when assertions are off? With `-ea` enabled, how can the result differ? Should `assert` be used as the sole step protecting HTTP inputs?

### Exercise 4 — Guard in the wrong position

```java
static int beforeCheck(String s) {
    int n = s.length();
    java.util.Objects.requireNonNull(s, "s");
    return n;
}
```

With `s == null`, does the guard protect the dereference? Where should a flow-sensitive static analyzer warn?

### Exercise 5 — `@NotNull` and `@Size` in Jakarta Validation

Suppose a `username` field has `@Size(min = 1, max = 30)` without `@NotNull`. If the value is `null`, does the size constraint treat it as a violation under typical Jakarta Validation rules? Without a provider or validation call, does the annotation throw an exception upon field assignment?

### Exercise 6 — Annotation on method yet promise broken

```java
static String getName(boolean found) {
    return found ? "alice" : null;
}

static int use(boolean found) {
    return getName(found).length();
}
```

Suppose an annotation/contract declares `getName` always returns `NonNull` on normal return. Is that true? What mistake can an analyzer make if it blindly trusts the contract without checking the body?

### Exercise 7 — Validation running only at certain entry points

A controller automatically invokes Jakarta Validation for `CreateUserRequest`, yet a scheduled job constructs the request directly and calls the service without passing through the controller. Can we rely on `@NotNull` on the request to assert service inputs are always valid? Propose a more reliable approach.

### Exercise 8 — Checking `null` does not solve SQL injection

```java
static void lookup(Statement statement, String input) throws SQLException {
    java.util.Objects.requireNonNull(input);
    statement.executeQuery("SELECT * FROM users WHERE name = '" + input + "'");
}
```

Assume `statement` is non-`null` and `input` is untrusted. What has `requireNonNull` guaranteed? What security risk remains? Which mechanism should replace the query part?

### Exercise 9 — Postcondition on normal paths

```java
static String checked(String s) {
    return java.util.Objects.requireNonNull(s);
}
```

Which claim is more accurate: "`checked` always returns a non-null value" or "if `checked` returns normally, the result is non-null"? Why?

### Exercise 10 — What does `@Override` do?

```java
class Parent {
    void process() {}
}

class Child extends Parent {
    @Override
    void proces() {} // misspelled name
}
```

Does standard `javac` have reason to emit a compile error? Does this error mean the compiler checked nullness or business contracts of the method?

### Exercise 11 — Check invalidated under data race

```java
class Shared {
    volatile String message = "hello";

    int size() {
        if (message != null) return message.length();
        return 0;
    }
}
```

If another thread can assign `message = null`, can an NPE occur at `message.length()`? What did `volatile` help with, and what is a simple fix?

### Exercise 12 — Green CI yet missing nullness checker

A team adds nullness annotations project-wide and the IDE warns when passing `null`; CI runs only plain `javac` without a matching checker. Can a green build be taken as proof that all callers satisfy non-null preconditions? What must be checked in the pipeline?

### Exercise 13 — `UNKNOWN` differs from `SAFE`

An analyzer uses a summary saying `NativeBridge.fetch()` returns `NonNull`, yet no native body exists in scanned artifacts. The scan also timed out on some reflection call paths. Can all result-dereferencing paths be claimed safe? How should assumptions and unchecked parts be documented?

### Exercise 14 — Override contracts

Interface `Formatter.format(String)` promises to accept `null` and return a non-`null` string; an implementation throws NPE when input is `null`. What is the contract design flaw? Does `@Override` automatically detect it?

<details>
<summary>Answers and explanations</summary>

1. **No.** A custom annotation creates no default nullness rule for `javac`. `length(null)` throws NPE at `s.length()`. If the API wants to reject `null` explicitly at entry, use a guard like `Objects.requireNonNull(s)` or an actually invoked validation mechanism.
2. `RUNTIME` makes metadata queryable via reflection under Java rules; it does **not** enforce validation automatically. Code, a processor/runtime library, or a configured framework must read the annotation and apply the corresponding constraint.
3. With assertions off, the condition is not checked and `s.length()` throws NPE. With matching assertions enabled, `assert s != null` throws `AssertionError` before dereference. **Do not** use `assert` as the sole guard for external data because it can be disabled.
4. No. `s.length()` executes **before** `requireNonNull`; when `s == null`, NPE occurs before the guard. Analyzers should flag the hazard right at `s.length()` and not treat a trailing guard as prior protection.
5. Under typical Jakarta Validation rules, `@Size` **treats `null` as valid**, so `@NotNull` is needed to forbid `null`. Without a validator/provider and trigger point, the annotation **does not throw** upon field assignment.
6. False: when `found == false`, `getName` returns `null` normally. An analyzer **trusting the wrong contract** can miss the NPE at `use(false)`. Check the body/postcondition or guard call sites.
7. No. The scheduled job can bypass controller validation. Check at the service boundary, use constructors/factories maintaining invariants, or ensure all entry points actually invoke validation with confirming tests.
8. `requireNonNull(input)` enforces only `input != null` along continuing paths; it does not check `statement` in the example and does not ensure input is SQL-safe. SQL injection risk remains via string concatenation. Use `PreparedStatement` with placeholders and appropriate setters for values.
9. The second statement is accurate: **if it returns normally, the result is non-`null`**. When `s == null`, `requireNonNull` throws NPE so there is no normal return path.
10. Yes. `@Override` requires the method to override/implement a matching member; `proces()` is misspelled so the compiler errors. It **does not** prove nullness or business properties of `process()`.
11. Yes. Two reads of a volatile field can see different values if another thread writes `null` in between. `volatile` helps visibility/ordering, **not atomic check-then-use**. Taking `String snapshot = message`, then checking and using `snapshot` avoids this in the `String` example.
12. No. Green CI says only that the checks **that ran** succeeded. Verify an annotation-compatible checker is activated in build/CI, rules run, and proper failure policies apply; runtime boundaries also need guards if callers exist outside static checking scope.
13. No general claim can be made. Summary-based results hold only if the native contract is actually guaranteed; timed-out reflection paths are **unverified**. Document the native summary, binary versions, entry points, classpath, timeouts, and `UNKNOWN`/`INCOMPLETE` status.
14. The implementation **strengthened the precondition** relative to the interface because it no longer accepts `null`, breaking valid contract substitutability. `@Override` confirms only the override relationship, not behavioral nullness contracts.

</details>

## 18. Summary: a promise needs both a guarantor and a verification mechanism

**Assumptions/contracts** describe what is **promised**; **static checks** try to prove or detect violations before execution inside a model; **runtime checks** actually evaluate conditions on the current execution path. Annotations can help declare contracts, be processed by checkers, or be read by validation frameworks; yet **merely seeing an annotation is insufficient to claim runtime enforcement**.

In Java, distinguish `javac` language checks, supplemental checkers for nullness/data flow, guards like `Objects.requireNonNull`, assertions toggleable by JVM options, and validation frameworks running only when triggered. Postconditions typically apply to **normal return paths**; native calls, aliases, other threads, or assignments after a guard can invalidate earlier facts.

When integrating static analysis tools into **the IDE, build, and CI**, ask three questions: **who declares the contract, who checks the contract before execution, and which code enforces the condition at runtime?** Then inspect analyzer scope, caller–callee boundaries, frameworks, classpath, and `UNKNOWN` outcomes. Keeping these distinctions clear prevents missed bugs from false assumptions, reduces false positives from unmodeled guards, and leads to systems with explicit trust boundaries.
