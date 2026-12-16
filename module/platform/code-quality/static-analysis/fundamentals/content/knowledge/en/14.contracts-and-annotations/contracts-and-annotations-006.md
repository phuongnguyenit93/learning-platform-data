# Distinguishing Tool-Supported Annotations from Documentation-Only Annotations

## Learning objectives

In Java source code, an annotation such as `@Nullable`, `@NonNull`, `@NotNull`, `@Contract`, or `@Owning` looks like a formal declaration about program behavior. Yet **an annotation appearing in a `.java` file does not mean the contract has been checked, enforced, or proved**. Some annotations are understood directly by the compiler, some are read by a specific static analysis tool, some are processed by a framework at runtime, and some **are merely descriptive** if no suitable processor exists.

This lesson belongs to the **Contracts and Annotations** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, aiming to help learners understand the limits of Java source and bytecode static analysis, interpret warnings accurately, recognize false positives/false negatives, and configure tools in the IDE, build, and CI.

After this lesson, you will be able to:

- Distinguish **annotation metadata**, **declared contracts**, **tool recognition**, and **enforced/verified guarantees**.
- Recognize different processing mechanisms: `javac`, annotation processors, static analyzers, runtime frameworks, reflection, and hand-written checks.
- Explain the effects of `@Target` and `@Retention(SOURCE/CLASS/RUNTIME)`, along with what they **do not guarantee**.
- Evaluate examples of nullness, ownership, API contracts, validation, and suppression without assuming every annotation is supported.
- Verify whether an annotation actually affects analysis results in the **exact version, configuration, module, and build phase**.
- Rewrite the conclusion "the code has annotations so it is safe" into a concrete, scoped, evidence-backed statement.

## 1. Four questions to separate when reading an annotation

Consider the code:

```java
// Suppose @NonNull is an annotation imported from a library.
@NonNull
String displayName() {
    return null;
}
```

Looking at this snippet alone, we **cannot yet conclude** that the compiler will report an error, the JVM will block `return null`, or a static analyzer will detect the contract violation. Four questions must be answered:

1. **Which annotation?** Which package and library version does `@NonNull` come from? Many ecosystems have annotations with identical names yet differing semantics.
2. **Who reads it?** `javac`, an IDE plugin, Checker Framework, NullAway, a SonarJava rule, a runtime framework, or code using reflection?
3. **What is the mechanism?** Does the tool check statically at compile time, inject null-checking code, invoke a runtime validator, or only display information?
4. **What does the outcome guarantee?** A potential warning, compilation error, runtime exception, or merely an unverified claim?

**A "supported" annotation does not mean all uses of that annotation are verified.** For instance, a checker may use `@NonNull` to warn callers passing possibly `null` values, without fully analyzing the body of an external library. In that case, the non-null return contract may only be **trusted as an assumption**.

### 1.1. From a line of code to a guarantee

```mermaid
flowchart TD
    A["Annotation in source or class file"] --> B{"Is there a matching processor?"}
    B -->|"No"| C["Only metadata/documentation within its retention scope"]
    B -->|"Yes"| D{"Which component?"}
    D --> E["javac: language rules"]
    D --> F["Static analyzer: inference/warnings"]
    D --> G["Annotation processor: generates code or reports errors"]
    D --> H["Runtime framework/validation: acts when triggered"]
    E --> I["Guarantee depends on javac rules"]
    F --> J["Guarantee depends on rules, models, and configuration"]
    G --> K["Depends on processor and output"]
    H --> L["Depends on entrypoint, framework, and runtime path"]
```

The diagram shows why both the **processor** and the **execution semantics** must be verified before calling an annotation "enforced."

## 2. Annotations are metadata, not automatic checks

Syntactically, a Java annotation is metadata attached to a program element or type use. Java allows defining annotations with `@interface`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface NonNullDoc {
    String reason() default "Null is not accepted per API contract";
}
```

The newly created annotation **only holds information**. It does not insert `Objects.requireNonNull`, add runtime checks, or cause `javac` to understand "must not be null."

We can write:

```java
static int length(@NonNullDoc String text) {
    return text.length();
}

static void demo() {
    length(null); // Java still allows such a call without another checker.
}
```

If `demo()` is called, dereferencing `text.length()` throws `NullPointerException`. `@NonNullDoc` itself **did not prevent** the call. An analyzer written specifically to read `@NonNullDoc` could warn, but **we have not configured such an analyzer**.

### 2.1. In what sense is an annotation documentation-only?

"Documentation-only" here means **no active component is configured to turn that metadata into checks, code generation, or runtime behavior**. It does not require the annotation to have `SOURCE` retention or `Doc` in its name.

A `RUNTIME` annotation can still be documentation-only if no code uses reflection to read and process it. Conversely, a `SOURCE` annotation can be processed very strictly by a source analysis tool or annotation processor **before compilation finishes**.

### 2.2. Why annotation names are not enough

`@NotNull` and `@NonNull` appear in many libraries with different goals. Ecosystems you may encounter include:

- JSpecify: nullness/type-use annotations such as `org.jspecify.annotations.Nullable`, `NonNull`, `NullMarked`.
- Checker Framework: type qualifiers and type-system checkers, such as `org.checkerframework.checker.nullness.qual.Nullable` and `NonNull`.
- JetBrains annotations: info for IDE analysis and compatible tools, such as `org.jetbrains.annotations.Nullable` and `NotNull`.
- Jakarta Bean Validation: `jakarta.validation.constraints.NotNull`, a **validation constraint** processed when the validation mechanism runs.
- Other libraries/processors: Lombok's `lombok.NonNull`, or annotations tailored to specialized tools.

**Do not equate semantics, processing time, or code-generation effects** simply because names look equivalent. When writing documentation or investigating a warning, record the **package-qualified name** and inspect the actual version and support mechanism.

## 3. What do `@Target` and `@Retention` decide?

Two key meta-annotations:

- `@Target` restricts the **syntactic positions** where the annotation can be attached.
- `@Retention` decides **until which stage the annotation is preserved**.

Neither **defines business checking rules on its own**.

### 3.1. Three retention policies

| Retention | Where does it primarily exist? | Who can use it? | What must not be inferred? |
| --- | --- | --- | --- |
| `SOURCE` | In source; not retained in `.class` files by standard mechanism | Source analyzers, annotation processors during compilation | "Not stored in bytecode" does **not** mean "cannot be statically checked" |
| `CLASS` | Stored in class files, not necessarily available via standard runtime reflection | Bytecode analyzers, class-file readers | Being stored does not mean the JVM enforces it |
| `RUNTIME` | Stored in class files and available to appropriate reflection | Runtime frameworks, reflection, many other analyzers | Does not mean the annotation runs automatically when the method is called |

`RUNTIME` describes **metadata retrievability**, not a requirement for the JVM to check values automatically. A framework enforces constraints only when the framework's processing path is triggered.

### 3.2. Target matters for the type-use model

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.CLASS)
@interface TypeHint {
}
```

A `TYPE_USE` annotation can appear at **type-use positions** such as generic type arguments or array elements, for example:

```java
List<@TypeHint String> names;
```

This differs from annotations attached to method, field, or parameter **declarations**. When analyzing nullness of a `List`, the difference is crucial:

- The list itself may be non-`null` while **elements** may still be `null`.
- One can distinguish a "nullable container" from a "container holding nullable elements."
- If a tool reads annotations only on declarations and ignores type-use annotations inside generics, conclusions may lose precision.

This example is illustrative syntax; `List` must be imported and the annotation defined above used in the same project to compile.

### 3.3. Do not confuse annotation retention with JavaDoc

JavaDoc and comments can explain API conventions yet do not provide a structured contract automatically understood by all analyzers. A `@Nullable` annotation from the right package that is **unsupported by the tool** can similarly serve only as documentation for the current pipeline.

Conversely, JavaDoc parsed by a custom tool can affect checking, yet that is a **tool capability**, not a universal Java rule.

## 4. At least four distinct enforcement mechanisms exist

| Mechanism | Example | When does it take effect? | Does it enforce runtime null checks by default? |
| --- | --- | --- | --- |
| **Java compiler rules** | `@Override`, `@FunctionalInterface` | When `javac` checks code | No |
| **Annotation processor / code transformation** | Custom processors; certain Lombok annotations | During code processing/compilation, build-dependent | Only if the processor actually generates/modifies checking code |
| **Static analyzer** | Checker Framework, NullAway, or configured nullness rules | During source/bytecode analysis in IDE/build/CI | Usually no, as output consists of analysis warnings/errors |
| **Runtime framework / reflection** | Jakarta Bean Validation, metadata-processing frameworks | When a runtime flow invokes the processing mechanism | Possibly, along properly triggered paths |

The two most commonly confused layers are **static analysis** and **runtime validation**:

- Static analyzers can warn before execution, catching dangerous paths not yet covered by tests.
- Runtime validators check only **calls/values that actually pass through the validation mechanism**.
- An application can use **both**; yet "the validator exists on the classpath" does not prove every entrypoint invokes it.

## 5. Annotations understood directly by the Java language

Certain standard annotations carry specific rules in the Java compiler.

### 5.1. `@Override` is checked by `javac`

```java
class Parent {
    void process() {
    }
}

class Child extends Parent {
    @Override
    void process() {
        System.out.println("running");
    }
}
```

If the method name in `Child` is changed to `proccess` while keeping `@Override`, `javac` reports an error because it does not override/implement a valid supertype method. This is **real language/compiler support**.

However, `@Override` does not prove the method implements the right logic. It concerns only the Java-defined override relationship.

### 5.2. `@FunctionalInterface` checks interface shape

```java
@FunctionalInterface
interface Formatter {
    String format(String value);
}
```

The compiler checks that the interface satisfies functional-interface constraints. If an incompatible abstract method is added, compilation can fail. This annotation **does not** verify the logic of `format`.

### 5.3. `@Deprecated` and `@SuppressWarnings` have narrow scopes

```java
class LegacyApi {
    @Deprecated
    static void oldMethod() {
    }
}
```

`@Deprecated` signals that an API is discouraged; the compiler or IDE may emit warnings when other code calls it, depending on context and settings. **It does not stop the Java runtime from calling the method.**

```java
@SuppressWarnings("unchecked")
static <T> T unsafeCast(Object value) {
    return (T) value;
}
```

`@SuppressWarnings` tells the compiler **to ignore recognized warning categories** within the appropriate scope. It does not make the cast safe, does not block `ClassCastException`, and **does not guarantee all third-party analyzers honor that warning string**.

Some tools have their own suppression mechanisms. Proper triage requires checking the actual rule ID and suppression mechanism of the tool.

### 5.4. Names resembling Java keywords do not imply language guarantees

There is no universal `javac` rule saying **every** annotation named `@NonNull` prevents a method from returning `null`. Without a suitable checker/processor, Java allows contract-violating logic to compile.

## 6. Nullness: a classic example of "annotated yet unchecked"

Consider JSpecify-style code (requires adding the dependency containing the annotations):

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class GreetingService {

    String greet(@Nullable String name) {
        return "Xin chào " + name.trim();
    }
}
```

**Contract intent:** `@NullMarked` sets a non-null default scope for relevant type positions; `@Nullable` allows parameter `name` to be `null`. Hence `name.trim()` is suspicious.

**Reality when merely adding the annotation library:** JSpecify provides annotations to express nullness semantics, **not a replacement for an analyzer or automatic runtime checks**. Without running a tool that understands the annotations and without a guard, the code still compiles and throws `NullPointerException` when `greet(null)` is called.

### 6.1. Code-fixed version matching the contract

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class GreetingService {

    String greet(@Nullable String name) {
        if (name == null) {
            return "Xin chào khách";
        }
        return "Xin chào " + name.trim();
    }
}
```

The Java guard provides a clear basis for reasoning: on the post-check branch, `name` is non-`null` along normal flow. When an analyzer has **flow-sensitive nullness**, it can use this evidence.

The strength of fixing the code is that runtime behavior also aligns with the business decision (accepting `null` and using a default). If the contract rejects `null`, a different choice applies.

### 6.2. Fixing preconditions with runtime checks

```java
import java.util.Objects;

static String greet(String name) {
    Objects.requireNonNull(name, "name");
    return "Xin chào " + name.trim();
}
```

`Objects.requireNonNull` is an **executable Java call**: if `name == null`, it throws `NullPointerException` right at the guard. This differs from an annotation merely declaring "name is non-null."

Desired behavior depends on the API: some return a default, some throw `IllegalArgumentException`, and some treat `null` as valid. Never alter a business contract solely to clear a warning.

### 6.3. Return annotations can also be mere assumptions

```java
// Pseudocode: @NonNull comes from a compatible annotation library.
@NonNull
static String loadName() {
    return lookupNameFromDatabase(); // Could this return null?
}
```

If a tool **trusts the return annotation** without checking the body or modeling `lookupNameFromDatabase`, callers may be analyzed as though the result is guaranteed non-null. If the actual contract is wrong, this is a source of *false negatives*.

A responsible report must distinguish:

- **Body checked** and non-null return proved within analysis scope.
- **Trusted library annotation** as an assumption.
- **Runtime guard present** without proving it covers all paths.

## 7. Comparing nullness annotation systems in practice

The following table is solely a **mechanism classification**, not a compatibility claim for any specific version.

| Ecosystem | Example annotations | Typical meaning | What to verify? |
| --- | --- | --- | --- |
| **JSpecify** | `@NullMarked`, `@Nullable`, `@NonNull` | Nullness spec at type-use positions; documented scoping rules | Does the analyzer support the exact JSpecify version and semantics? |
| **Checker Framework** | `@NonNull`, `@Nullable` in checker packages | Qualifier system for type checking and dataflow | Is the Nullness Checker actually running in the build? |
| **JetBrains annotations** | `@NotNull`, `@Nullable`, `@Contract` | Info for IntelliJ IDEA and supporting tools, including contract analysis | Do the IDE/analyzer enable inspections and recognize the annotations? |
| **NullAway** | Configured/supported nullness annotations | Nullness checker integrated into Java compilation | Are analyzed packages, migration rules, and configuration accurate? |
| **Jakarta Validation** | `@NotNull`, `@Size` | Bean/property validation constraints per framework | Is the Validator invoked or triggered by the framework at the required boundary? |
| **Lombok** | Lombok's `@NonNull` | Can generate null-check code when processor/transformation runs | Does transformed code contain the guard, and is the processor running properly? |

**Do not switch imports from one `@Nullable` package to another just to silence IDE warnings.** Doing so can drop semantics relied upon by consumers, compiler plugins, or other libraries.

### 7.1. "Nullness rule enabled" is still insufficient if scope is missing

A tool may check only designated packages. If module `billing` is checked while module `legacy` is excluded from configuration, "0 nullness errors" speaks only for the scanned sources and methods.

Verify:

- Exact source sets/modules checked.
- Whether library dependencies/JARs and bytecode carry annotations.
- Whether annotations on **parameters**, **return types**, **generic elements**, or **array elements** are understood.
- How far overrides, virtual dispatch, reflection, and generated code are handled.
- Whether the tool uses annotations as **verified proof** or **trusted assumptions**.

### 7.2. Nullness issues with generics

```java
// Example when using a library/type checker supporting JSpecify:
import java.util.List;
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class Names {
    static int firstLength(List<@Nullable String> names) {
        return names.get(0).length();
    }
}
```

Here `List` may be non-null by `@NullMarked` default, yet **elements** are marked `@Nullable`. A type-use-aware checker can report a potential null dereference at `names.get(0).length()`. This code can also throw `IndexOutOfBoundsException` if the list is empty — a **different property** that nullness annotations do not solve.

When fixing, check both **`!names.isEmpty()`** and **non-null element value** if the contract aims to return length safely.

## 8. Jakarta Bean Validation: meaningful annotations that do not auto-run everywhere

Example:

```java
import jakarta.validation.constraints.NotNull;

final class SignupRequest {

    @NotNull
    String email;

    SignupRequest(String email) {
        this.email = email;
    }
}
```

This is bean constraint metadata. If the object is checked by a **Jakarta Validation provider** via `Validator` or a properly integrated validation framework, `email == null` can produce a violation.

Yet this remains valid Java:

```java
SignupRequest request = new SignupRequest(null);
// Simply instantiating the object with new does not invoke Validator.
```

### 8.1. Example of intentionally triggering validation

```java
// Requires Jakarta Validation API dependency and a compatible provider.
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import jakarta.validation.ConstraintViolation;

import java.util.Set;

try (ValidatorFactory factory = Validation.buildDefaultValidatorFactory()) {
    Validator validator = factory.getValidator();

    SignupRequest request = new SignupRequest(null);
    Set<ConstraintViolation<SignupRequest>> violations =
            validator.validate(request);

    System.out.println(violations.size()); // Expects @NotNull violation.
}
```

`ValidatorFactory` provides `close()` to release resources; using `try-with-resources` here illustrates lifecycle management with a compatible API provider. Running the example requires real Jakarta Validation dependencies and a provider.

**A framework-supported annotation** does not necessarily take effect on every object creation or method call path. If the application uses controller validation via interceptors/proxies, inspect the exact **entrypoint and trigger mechanism**.

### 8.2. Validation differs from static proofs

- Bean Validation typically detects violations on **runtime values that have been validated**.
- Static nullness checkers analyze paths and report hazardous possibilities **before execution**.
- Both can coexist, yet they do not prove the same properties.

If `email` is validated at an HTTP controller while another service instantiates `SignupRequest(null)` and bypasses the validator, the assumption "every `SignupRequest` is valid" **no longer holds**.

## 9. Annotations can trigger code generation — only when the processor runs

Some annotations lead to **new code** or **modified compiled code** via annotation processing or tool transformations.

Example with Lombok (meaningful only when Lombok is configured and supported in the build):

```java
import lombok.NonNull;

final class InvoiceService {

    void submit(@NonNull String invoiceId) {
        System.out.println(invoiceId.length());
    }
}
```

Depending on version and configuration, Lombok can generate a `null` check for the parameter. Key points:

1. Know the annotation belongs to **package `lombok`**.
2. Appropriate code processing/transformation must occur.
3. Inspect the **source actually seen by the compiler** or the generated bytecode.
4. Do not infer identical behavior for `@NonNull` from JSpecify or other libraries.

If the processor does not run, one cannot claim the code definitely has runtime guards merely from the annotation in source.

### 9.1. Running a processor does not mean all logic was checked

A processor can:

- Generate builder, getter, or constructor boilerplate.
- Validate metadata and emit compile errors.
- Generate source/resource files for another tool.
- Or simply collect information.

Having a processor run does not by default guarantee nullness, security, or ownership contracts are verified. Check **what the specific tool generated/checked**.

## 10. `@Contract` and tool-specific commitments

An annotation expressing "if parameter is null then method throws" or "if parameter is true then result is non-null" can help an IDE reason **across calls**, rather than only inside the method.

Conceptual example:

```java
static String requireText(String value) {
    if (value == null) {
        throw new IllegalArgumentException("missing value");
    }
    return value;
}
```

An analyzer inspecting the body or reading an equivalent contract can infer:

```text
Condition: method terminates normally
Conclusion: return value is non-null
```

Some annotation systems like JetBrains `@Contract` provide custom syntax for input–output relationships and side effects. However:

- It is **not standard `javac` contract syntax**.
- Tools not supporting `@Contract` may ignore the metadata.
- A miswritten contract can produce false warnings or miss bugs if the analyzer trusts it.
- Conclusions still depend on caller/callee analysis, virtual dispatch, and exception-path modeling.

**Do not invent an arbitrary `@Contract` string** without checking the exact format and tool version; a wrong contract can cause more harm than omitting it.

### 10.1. Method contracts and runtime correctness are two separate layers

Even if an analyzer infers a non-`null` result on normal return paths, that does not prove:

- The function always terminates.
- The function throws no exceptions.
- The function does not log, open files, or produce side effects.
- The function meets business requirements.

To state accurately, specify **which property**, under **which conditions**, and under **which model**.

## 11. Ownership and resource contracts: not every annotation understands `close()`

Ownership rules express who is responsible for closing a resource and when it must be closed.

```java
static InputStream open(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

By API design, `open` may **transfer ownership** of the stream to the caller. An analyzer seeing only an opened resource returned outward might mistake this for a leak if it does not understand transfer contracts.

Dedicated checking systems or annotation libraries use concepts such as `@Owning`, `@MustCall`, `@MustBeClosed`, or resource-closing obligations. **There is no single Java SE ownership annotation automatically understood by all static analyzers.**

### 11.1. Verbal and code contract example

```java
/**
 * Opens a new stream.
 * Caller owns the returned stream and must close it after use.
 */
static InputStream open(Path path) throws IOException {
    return Files.newInputStream(path);
}

static int firstByte(Path path) throws IOException {
    try (InputStream stream = open(path)) {
        return stream.read();
    }
}
```

Even without ownership annotations, this code has a **clear API contract** and `try-with-resources` handles cleanup at the caller.

If applying an annotation from a resource checker, verify whether the tool understands:

- Is the stream **newly created or borrowed** from the caller?
- Does returning mean **ownership transfer**?
- Does a wrapper close its inner resource?
- Under exceptions, how are cleanup obligations accounted for?
- Which aliases point to the same stream?

Do not assume adding `@Owning` makes all leaks vanish; the tool might not run, might not support that annotation, or might lack alias modeling.

## 12. Taint and security annotations also require source/sink semantics

In security analysis, annotations can document:

- Which inputs are untrusted **sources**.
- Which APIs are dangerous **sinks**.
- Which transformations are **sanitizers** or declassifiers.
- Which authentication/authorization conditions are trusted to have occurred.

Example:

```java
static String normalize(String raw) {
    return raw == null ? "" : raw.trim();
}
```

A custom annotation marking `normalize` as "safe" **does not make `trim()` a SQL sanitizer**. If the result enters a query via string concatenation:

```java
String input = request.getParameter("name");
String sql = "SELECT id FROM users WHERE name='" + normalize(input) + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);
```

there is still a path carrying untrusted data into SQL syntax. The appropriate measure is using placeholders:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, normalize(input));

    try (ResultSet rows = ps.executeQuery()) {
        // Read results.
    }
}
```

A taint analyzer treats an annotation as a sanitizer only when **the analyzer itself is configured to understand those semantics**. Mislabeling a sanitizer can create severe **false negatives**: the tool thinks data is clean while runtime remains unsafe.

## 13. Annotations on interfaces and overrides: contracts across dispatch

A contract attached to an interface method can span multiple implementations:

```java
interface UserDirectory {
    String findDisplayName(String id);
}

final class DatabaseDirectory implements UserDirectory {
    @Override
    public String findDisplayName(String id) {
        return queryDatabase(id);
    }
}
```

Suppose a checker attaches a non-null contract to the interface's return. If `DatabaseDirectory.findDisplayName` sometimes returns `null`, the implementation may **violate the contract** even though the Java compiler is unaware of the non-null annotation.

### 13.1. Compatibility rules under contract thinking

An overriding method normally must not **demand stronger preconditions** or **promise weaker postconditions** if it is to substitute for the base method under *substitutability*.

Nullness thinking examples:

- If the interface **permits null input**, the implementation should not require "input definitely non-null" without handling null.
- If the interface promises **non-null return**, an implementation returning possibly null values violates the contract.
- If the interface requires non-null input, an implementation may handle null as well, yet should not unilaterally alter all callers' expectations without changing the contract.

Variance and type qualifier details depend on the annotation/checker system. **Do not claim a specific annotation enforces override rules unless you have confirmed the tool supports it.**

### 13.2. Annotation inheritance does not work identically automatically

`@Inherited` in Java pertains to finding annotations on **class declarations** under class inheritance, following specific rules. It **does not mean** method, parameter, field, or generic type annotations are automatically "inherited" for compilers/checkers as desired.

Distinguish **Java reflection metadata inheritance** from **overridden method contract inference** implemented by analysis tools.

## 14. Annotation suppressions: risk of creating checking gaps

Some developers use annotations to silence warnings:

```java
@SuppressWarnings("unchecked")
static <T> T cast(Object value) {
    return (T) value;
}
```

There can be valid reasons when code must perform a cast the compiler cannot prove at compile time. However, suppression only **hides the corresponding warning category**; it does not make the cast safe.

Similarly, analyzers like SpotBugs may support their own suppression annotations (e.g., `@SuppressFBWarnings` when the compatible library and tool are present). Never infer that:

- `@SuppressWarnings("all")` will be honored by all static analyzers.
- IDE suppressions automatically apply in CI.
- Suppressing rule A disables rule B.
- Adding a suppression annotation fixes a runtime bug.

### 14.1. Proper warning triage workflow

1. Read **rule ID, documentation, severity, and scope**.
2. Check whether a real bug exists using CFG, data flow, call graph, and input conditions.
3. If real, fix the logic/guard/ownership/SQL API and add appropriate tests.
4. If a false positive, write **evidence of an infeasible path or sufficiently strong contract**.
5. If suppression is needed, choose the narrowest scope, specify the exact rule, and state the reason.
6. Re-run IDE/build/CI to confirm the suppression acts only where intended, without masking a broader group of defects.

**Never use annotation suppressions to turn an unverified warning into a safety claim.**

## 15. Verifying whether an annotation is genuinely supported: six-step workflow

Suppose a team wants to use `@Nullable` to catch NPEs before merge. A practical verification method:

### Step 1 — Exactly identify the annotation

Record the **fully qualified name** and dependency:

```text
Example:
  org.jspecify.annotations.Nullable
Not merely:
  @Nullable
```

Include the artifact version or dependency lock in the project. Two annotations with the same name in different packages must not be treated as interchangeable without evidence.

### Step 2 — Identify the tool consuming the annotation

```text
Analyzer/checker:
  name + version

Execution path:
  javac plugin / IDE inspection / Gradle task / Maven goal / runtime validator

Scanned modules:
  module A, module B, ...
```

Having the annotation JAR on the classpath is only **a prerequisite for code to reference the annotation**; it does not prove the checker ran.

### Step 3 — Verify how the tool reads the annotation

Ask whether the tool understands:

- Declaration annotations or `TYPE_USE` annotations?
- `@NullMarked` defaults or package-level defaults?
- Annotations on library bytecode without source?
- Nullable generic elements like `List<@Nullable String>`?
- Contracts of overriding methods?
- The annotation versions and nullness standards in use?

If the tool supports only a subset, rely solely on that subset.

### Step 4 — Create a definite violation probe

Add a small probe in an appropriate test/fixture scope (do not leave intentional bugs in production code):

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class NullnessProbe {

    static int unsafe(@Nullable String value) {
        return value.length();
    }
}
```

**Expectation:** if the checker is configured to verify dereferences of nullable objects, it must flag `value.length()` or produce an equivalent diagnostic.

If the probe produces **no** warning in the pipeline, the checker may be disabled, the annotation unrecognized, the file excluded, or the rule limited. Never claim nullness contracts are enforced before explaining this.

### Step 5 — Check a valid case

```java
@NullMarked
final class NullnessProbeSafe {

    static int safe(@Nullable String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

**Expectation:** a flow-sensitive checker understanding the guard should not report an NPE at `value.length()`. At the same time, this test checks the checker's ability to **reduce false positives**.

Bad probes and safe probes are **configuration evidence**; they do not by themselves prove the entire system has no NPEs.

### Step 6 — Verify the same policy in CI

Verify:

- The plugin/goal/task is bound to the actual pipeline.
- Modules and test sources are properly selected.
- Severe warnings fail the build per policy.
- IDE and CI share the same annotation semantics.
- When a tool fails to run or times out, the pipeline reports an incomplete status.
- Baselines/suppressions did not accidentally hide the probe.

Only after these six steps is there a basis to say: **"This annotation is supported by checker X and active in configuration Y, over scope Z."**

## 16. IDE, build, and CI: do not confuse having a dependency with having checks enabled

### 16.1. IDE

The IDE may understand an annotation system and emit warnings as you type. However, results depend on:

- IDE, version, inspection profile.
- Selected module classpath and Java language level.
- Configured nullness annotation set.
- Support for source/generic type-use and library models.

A project with a clean IDE but no checker running in CI **lacks equivalent nullness assurance**. Conversely, CI may run a stricter checker than IDE inspections.

### 16.2. Maven

```bash
mvn -B clean verify
```

This command only runs plugins/goals bound to lifecycle phases with their configurations; it **does not automatically enable Checker Framework, NullAway, PMD, SpotBugs, or all SonarJava rules**.

An annotation dependency and a checker-executing plugin are **two separate components**. Adding:

```text
dependency: library containing @Nullable/@NonNull
```

is insufficient to guarantee:

```text
build runs nullness analysis
bad probe fails the build
annotation library is recognized
```

For bytecode tools, compiled class files must exist, and annotations need retention/encoding suitable for that path. For processors or `javac` plugins, ensure compile classpath/processor path and JDK version are properly configured.

### 16.3. Gradle and CI

For Gradle, the same principle holds: plugins/tasks take effect only when actually configured and executed. If the pipeline runs only `test` without running the analyzer task, never say "all static analysis checks completed."

When comparing local and CI runs, record:

| Component | Question to compare |
| --- | --- |
| JDK/compiler | Same Java language level and compiler options? |
| Analyzer | Same tool, version, rule profile? |
| Annotations | Same package/version and interpretation? |
| Source scope | Scanning all modules, generated sources, and test sources under review? |
| Build tasks | Did the analyzer actually run before reporting PASS? |
| Error policy | Do warnings fail the build, or merely log? |
| Suppression | Is a baseline or broad suppression hiding probes? |
| Runtime validation | Does the framework invoke validators at all entrypoints needing protection? |

## 17. Limitations when annotations are supported yet contracts are wrong

Even a strong checker can **trust bad input data**. Situations requiring vigilance:

### 17.1. Annotation does not match implementation

```java
// Pseudocode: @NonNull is a qualifier trusted by the analyzer.
@NonNull
String getToken() {
    return externalLibrary.readToken(); // Library may return null.
}
```

If the checker inspects only callers and **trusts the annotation**, it may miss an NPE path. Clearly distinguish **contract assumed** from **contract verified**.

### 17.2. Annotation on interface differs from implementation

A non-null contract on an interface can be used to check callees across virtual dispatch. If an unanalyzed implementation violates it, callers can still fail at runtime.

### 17.3. Tool does not understand callbacks, reflection, or dynamic loading

Even when annotations are read properly, missing call-graph edges can omit dangerous paths. Annotations do not automatically add all dynamic call targets.

### 17.4. Misplaced annotation

```java
// Two different ideas:
List<@Nullable String> elements; // Non-null list that can hold null elements.
@Nullable List<String> list;     // The list itself may be null.
```

Exact semantics also depend on nullness defaults and annotation system. If misplaced, the checker can reason accurately **according to the annotation** yet contrary to the author's intent.

### 17.5. Runtime validator not triggered

An object with `@NotNull` can still be constructed with `new` and a null field. Without a path calling `Validator` or a validating interceptor, violations go unblocked. That is an **enforcement integration error**, not proof that annotations are useless in general.

## 18. Reading warnings and evaluating false positives / false negatives

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| `@Nullable` present yet dereference unflagged | Checker disabled; annotation package unsupported; file excluded | Add violation probe, check build logs |
| IDE warns yet CI does not | Different inspections/profiles or CI skips analyzer | Compare tool, rules, and modules |
| CI reports NPE despite guard | Analyzer lacks flow/path sensitivity or misses guard | Draw CFG, prove all paths to use eliminate null |
| Caller assumed non-null yet runtime NPE | Callee violates tool-trusted annotation; library lacks model | Inspect implementation and contract validation |
| Factory returning resource flagged as leak | Checker doesn't understand ownership transfer | Check caller, API docs, and `@Owning` models |
| Tainted data treated as safe | Wrong sanitizer annotation or tool trusts assumption | Inspect source/sink, parameterized queries, call paths |
| Suppression works in IDE yet not in CI | Different suppression mechanism or rule ID | Check suppression syntax for each tool |
| `RUNTIME` annotation without validation | Runtime processor/validator never invoked | Trace entrypoints and interceptors |
| No report due to tool timeout | Incomplete analysis treated as PASS | Report UNKNOWN/inconclusive and inspect exit code |

When you see an annotation, do not immediately ask "is it right or wrong?"; ask **"What is its contract, who trusts that contract, who checks it, and when?"**

## 19. Comprehensive practical case: nullable email across layers

A controller receives input data:

```java
// Simulates receiving data from a request.
static String receiveEmail(String email) {
    return UserService.normalizeEmail(email);
}

final class UserService {
    static String normalizeEmail(String email) {
        return email.trim().toLowerCase(java.util.Locale.ROOT);
    }
}
```

The API author wants to allow `null` email because the field is optional. Simply placing `@Nullable` on the controller parameter without propagating semantics across the method call still allows `normalizeEmail` to be called with null.

### 19.1. Adding an annotation alone has not fixed behavior

```java
// Suppose @Nullable is a tool-supported nullness annotation.
static String receiveEmail(@Nullable String email) {
    return UserService.normalizeEmail(email);
}
```

If the analyzer does not run, the code still risks an NPE. If the analyzer runs and understands nullness, it can flag passing a nullable value to a non-null-requiring parameter, yet **it has not decided what the business logic should do**.

### 19.2. Choose a clear contract and then fix the code

An optional email field can normalize to `null`:

```java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class UserService {

    static @Nullable String normalizeEmail(@Nullable String email) {
        if (email == null) {
            return null;
        }
        return email.trim().toLowerCase(java.util.Locale.ROOT);
    }
}

@NullMarked
final class RequestService {

    static @Nullable String receiveEmail(@Nullable String email) {
        return UserService.normalizeEmail(email);
    }
}
```

Now **contract and code match**: it can accept null and can return null. Downstream callers must still handle the nullable value. An enabled nullness checker can help verify this.

Another design is rejecting null with `Objects.requireNonNull` and omitting `@Nullable`. Both are valid if matching requirements, yet one must not mix "permits null" with "always returns non-null" without clarifying the policy.

### 19.3. What is guaranteed after the fix?

We can state:

- On normal paths, if `email == null`, `normalizeEmail` returns `null` without dereferencing.
- If `email != null`, code calls `trim` and `toLowerCase` on a non-null string.
- The nullable return contract is reflected in the type-use annotation.

**Do not state** that the email is format-valid, account ownership was verified, it is safe to concatenate directly into SQL, or every caller handles null, based solely on the result above.

## 20. Self-check exercises

### Exercise 1 — Does RUNTIME mean enforced?

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface RequiredDoc {}

static void send(@RequiredDoc String value) {
    System.out.println(value.length());
}
```

**Question:** if `send(null)` is called without a corresponding runtime validator or static analyzer, does the annotation prevent the error?

**Answer:** no. `@RequiredDoc` is purely metadata; `RetentionPolicy.RUNTIME` makes it readable via reflection, not automatically checked on parameters. `send(null)` can throw `NullPointerException` at `value.length()`.

### Exercise 2 — SOURCE does not mean useless

A `SOURCE` annotation is read by an annotation processor and used to emit a compile error on misconfiguration.

**Question:** does it have practical effect? Can runtime reflection read that annotation?

**Answer:** it takes effect during source processing if the processor runs. However, it is not retained to runtime under `SOURCE` retention, so core reflection cannot see it at runtime.

### Exercise 3 — What does `@Override` prove?

```java
class Parent {
    void execute() {}
}
class Child extends Parent {
    @Override
    void execute() {}
}
```

**Question:** what is checked by the compiler and what remains unproved?

**Answer:** the compiler checks a valid override relationship. It does not prove `Child.execute` meets business requirements or has no side effects.

### Exercise 4 — Bean Validation does not auto-run

```java
final class Profile {
    @jakarta.validation.constraints.NotNull
    String username;

    Profile(String username) {
        this.username = username;
    }
}
Profile p = new Profile(null);
```

**Question:** does creating `Profile` as above necessarily throw a validation error?

**Answer:** no. Validation must be triggered by a `Validator` or appropriate framework mechanism. Otherwise, the object can still hold null.

### Exercise 5 — Nullness on generics

```java
List<@Nullable String> values;
String first = values.get(0);
int size = first.length();
```

**Question:** what are two distinct hazards?

**Answer:** the first element may be null, leading to an NPE at `first.length()`; the list may also be empty, causing `IndexOutOfBoundsException` at `get(0)`. One must know the default nullness of `values` itself and have a type-use-aware tool; element annotations do not address bounds checking.

### Exercise 6 — Annotation trusted by tool yet implementation is wrong

A library method is annotated with a non-null return yet sometimes returns null. The analyzer uses that annotation to conclude the caller is safe.

**Question:** can a false negative occur?

**Answer:** yes. If the tool **trusts** the contract without checking the body, runtime violations can be missed. Verify the library's contract, add tests, or use a checker with appropriate scope.

### Exercise 7 — Does suppression change runtime?

```java
@SuppressWarnings("unchecked")
static <T> T cast(Object value) {
    return (T) value;
}
```

**Question:** does suppression eliminate the possibility of `ClassCastException`?

**Answer:** no. It applies only to recognized compiler warnings. The cast can still cause a runtime error at the cast or value usage site, depending on the cast form and type erasure.

### Exercise 8 — Configuration probe

A team adds the JSpecify dependency, yet CI does not report dereferencing `@Nullable`.

**Question:** before calling the checker inaccurate, what should be checked?

**Answer:** whether a nullness tool actually runs, supports the exact JSpecify version, includes the file/module in scope, whether baselines/suppressions hide the rule, whether build logs prove the task ran, and whether the error policy turns diagnostics into build failures.

### Exercise 9 — Ownership annotations are not magic

```java
static InputStream open(Path p) throws IOException {
    return Files.newInputStream(p);
}
```

Someone suggests adding an arbitrary `@Owning` annotation and claiming "no more leaks."

**Question:** is this conclusion valid?

**Answer:** not yet. Confirm the annotation comes from the right package and is read by the analyzer, whether it expresses ownership transfer or a closing obligation, and whether callers manage the stream per contract. If callers forget `close`, leaks can still happen.

### Exercise 10 — Evaluating a CI claim

A report states: "All `@NonNull` methods are safe because `mvn verify` passed."

**Question:** rewrite this statement more accurately.

**Answer:** "The Maven build passed with the actually configured plugins and rules. To conclude anything about `@NonNull`, verify that a nullness checker supporting the exact annotation package/version scanned the relevant modules, succeeded, and flagged a violation probe; conclusions remain valid only within the stated scope and assumptions."

## 21. Checklist distinguishing effective annotations from descriptive annotations

Before accepting an annotation as checking evidence:

- [ ] Record the **fully qualified name**, artifact, and version of the annotation.
- [ ] Understand the **declared semantics**: nullness, resource obligation, validator, override, or suppression.
- [ ] Distinguish **declaration annotations** from **type-use annotations**; verify target and retention match.
- [ ] Confirm the **processing unit**: `javac`, processor, static analyzer, or runtime framework.
- [ ] Confirm the **processing path actually ran** in IDE/build/CI or runtime entrypoint.
- [ ] Know whether the tool **checks the implementation** or merely **trusts the written contract**.
- [ ] Have at least one **violation probe** yielding the expected diagnostic.
- [ ] Have at least one **safe probe** showing the tool does not over-warn.
- [ ] Check **call graph, overrides, libraries, generics, aliases, and exceptional CFG** when the property depends on them.
- [ ] Read reports noting **scope, assumptions, coverage, timeouts, and unsupported features**.
- [ ] Never use broad suppressions to mask a configuration gap.
- [ ] Make guarantee claims only with **specific rule/tool/version/module and evidence**.

## 22. Summary

- **Annotations are structured metadata, not by default a check or runtime behavior.**
- `@Target` states where an annotation can be placed; `@Retention` states how long metadata is kept. **Neither enforces contracts on its own.**
- Some standard annotations like `@Override` and `@FunctionalInterface` carry **compiler rules**. Many nullness, ownership, and security annotations take effect only when **a suitable tool is configured and executed**.
- Jakarta Validation `@NotNull` can produce **runtime violations** when a validator is called; it does not prove objects self-validate along all paths.
- An annotation understood by a tool may serve as an **assumption**, not necessarily a **contract proved from the implementation**. Wrong contracts can cause false negatives; missing support can leave checkers silent; overly broad approximations can create false positives.
- **Adding an annotation dependency differs from enabling an analyzer.** Verify the real pipeline with violation probes, safe probes, and complete configuration.
- When reading results, ask: **which package owns the annotation, which tool processes it, at which stage, checking which property, and with what evidence for that scope?**

The safest operating principle is: **treat an annotation as a contract declaration; treat it as checked evidence only after verifying the mechanism, configuration, scope, and actual check results.** That turns annotations into a trustworthy component of Java static analysis rather than an illusion of safety when bringing code into the IDE, build, and CI.
