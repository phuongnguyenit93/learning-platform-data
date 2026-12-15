# Pluggable Type Systems and Static Checking in Java

Java is a language with a **static type system**: the `javac` compiler checks the types of expressions, variables, methods, assignments, and generics before execution. However, ordinary Java types **cannot express every constraint** of an application. For example, two values both have type `String`, yet one is allowed to be `null` while the other must be non-null; two strings both have type `String`, yet one is untrusted input while the other has been validated.

A **pluggable type system** allows attaching additional **type qualifiers** via annotations and using a **pluggable type checker** to detect violations at compile time. Java 8 introduced **type annotations** syntax, notably `@Target(ElementType.TYPE_USE)` and `TYPE_PARAMETER`, forming the foundation for describing properties of **how a type is used**.

Must remember:

> **Type annotations only carry information. For that information to become an extra static-checking rule, there must be a checker that actually understands the annotation, and that checker must run in the build pipeline.** Simply writing `@NonNull` or `@Nullable` does not make standard `javac` prove code never dereferences null.

This lesson uses features that **remain valid in modern Java**. The self-contained Java code running on **JDK 17+** has been independently verified. The **Checker Framework** configuration section is an example using an external checking library outside the JDK, with installation prerequisites clearly noted; do not confuse examples runnable with the standard JDK and examples requiring plugins.

## 1. What Can Java's Built-In Static Type Checking Do?

Java already checks fundamental type relationships:

~~~java
String label = "ready";
int size = label.length();

// int invalid = label; // ERROR: String does not convert to int.
~~~

Java also checks generics:

~~~java
List<String> messages = new ArrayList<>();
messages.add("hello");
// messages.add(42); // ERROR: Integer does not fit List<String>.
~~~

These two snippets are merely **illustrative code inside a method**, with `import java.util.*;`. The compiler catches wrong assignments and invalid element insertions **before runtime**.

Even so, ordinary Java still accepts:

~~~java
String title = null;
System.out.println(title.length()); // May throw NullPointerException at runtime.
~~~

Or:

~~~java
int total = distance + duration; // Both are int; units may be incompatible.
~~~

The second example assumes `distance` and `duration` are declared `int` variables. The compiler sees only two integers, unaware that one represents meters while the other represents seconds. Properties such as **nullness, input trustworthiness, units of measure, initialization state, lock discipline contracts, and regex validity** may require specialized checks.

**A pluggable type system does not replace Java type checking**. It places additional constraints atop existing types. A program whose `String` and `List<String>` types are valid to Java does not necessarily satisfy nullness or trust contracts declared by a project.

## 2. Three Components of a Pluggable Type System

A simple model consists of three layers:

1. **Type qualifier annotation**: a marker placed at a type-use position, such as `@Nullable String` or `List<@NonNull String>`. The annotation states the declared property.
2. **Checking rules**: define how qualifiers relate, which assignments/returns/arguments are valid, and when refinement occurs. For instance, a proven `@NonNull String` value can flow where `@Nullable String` is accepted; the reverse requires additional proof.
3. **Checker enforcement tool**: integrates with `javac`, annotation processing, compiler plugins, build tools, or IDEs to apply rules to code and emit diagnostics.

Model:

~~~text
Java source + type-use annotations
             |
             v
Java compiler (syntax and core Java types)
             |
             +--> pluggable checker enabled in build
                       |
                       +--> reads qualifiers + default rules
                       +--> checks assignments, calls, returns
                       +--> analyzes control flow and refinement
                       +--> reports errors violating additional contracts
             |
             v
Class files if the build is allowed to finish
~~~

This is a **conceptual diagram**; specific implementation mechanisms and execution order vary by tool. Not every checker uses the same pipeline or guarantees finding all property bugs.

### Type qualifiers do not create "a new Java class"

`@NonNull String` and `@Nullable String` are **not two different JVM classes**. Java still uses the `String` class. Qualifiers are extra information for the checker when analyzing types; qualifier relationship checking usually occurs at **compile time**.

If the checker does not run, the JVM does not automatically read `@NonNull` to block invalid assignments. Depending on `@Retention`, an annotation may remain in the class file or appear via reflection, yet **metadata persistence does not equal runtime validation**.

## 3. Type Annotations from Java 8: Attaching to *Type Uses*

Java had annotations before Java 8, such as `@Override` or `@Deprecated`. **Type annotations** expand where annotations may be attached to **the use of a type**, not solely on method/class/field declarations.

### 3.1. `TYPE_USE`

~~~java
import java.lang.annotation.*;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface DemoNonEmpty {
}
~~~

This is an **illustrative annotation declaration**; it is not yet a checker. `@Target(TYPE_USE)` allows the annotation to appear at valid Java *type-use* positions, such as:

~~~java
@DemoNonEmpty String title = "hello";
List<@DemoNonEmpty String> labels = new ArrayList<>();
~~~

In this example, `@DemoNonEmpty` is a **name we invented ourselves**. `javac` knows the annotation position is valid; **it has no idea what "string must not be empty" means** unless a checker is written and enabled to enforce that contract.

If changed to:

~~~java
@DemoNonEmpty String title = "";
~~~

then **standard `javac` still compiles it**, because the custom annotation has no static checker yet. That snippet contradicts the annotation's implied meaning without violating core Java typing rules.

### 3.2. `TYPE_PARAMETER`

`ElementType.TYPE_PARAMETER` allows attaching annotations to **type parameter declarations**:

~~~java
@Target(ElementType.TYPE_PARAMETER)
@interface DocumentedTypeParameter {}

class Holder<@DocumentedTypeParameter T> {
    private T value;
}
~~~

These are illustrative declarations. Distinguish:

- `class Holder<@X T>`: annotation sits on the **type parameter declaration `T`**.
- `List<@X String>`: annotation sits on the **type argument `String` being used**.

If `@Target` declares both `TYPE_USE` and `TYPE_PARAMETER`, one annotation can serve the corresponding positions. Per `ElementType`, `TYPE_USE` also includes certain declaration contexts related to type/type-parameter declarations; do not guess scope solely from enum names without reading `@Target` and the specification.

### 3.3. Do not confuse *declaration annotations* with *type annotations*

~~~java
@Override
public String toString() {
    return "ok";
}
~~~

`@Override` checks the **override relationship of the method declaration**, not the nullness of the returned `String` type.

An annotation with `@Target(ElementType.METHOD)` sits on the **method declaration**; `@Target(ElementType.TYPE_USE)` can be used on a **return type** or a component of a generic type. One annotation can allow multiple targets, while the meaning of each position is still decided by the tool interpreting it.

## 4. Qualifiers at Each Generic Level: Placement Matters Greatly

Imagine `@Nullable` and `@NonNull` are qualifiers recognized by a nullness checker:

~~~java
@Nullable List<@NonNull String> maybeList;
@NonNull List<@Nullable String> valuesWithMissingElements;
~~~

This is **illustrative syntax requiring the corresponding annotation library on the classpath** (for example from the Checker Framework) and nullness semantics defined by the checker.

| Qualified type | Intended meaning in a nullness checker |
| --- | --- |
| `@Nullable String` | The `String` value may be `null` |
| `@NonNull String` | Must not be null per the qualifier contract |
| `@Nullable List<@NonNull String>` | The **list reference** may be null; elements are contractually non-null when a list exists |
| `@NonNull List<@Nullable String>` | The list reference is non-null, while individual elements may be null |
| `List<@Nullable String>` | Element qualifier is nullable; nullness of the list itself follows the checker's default |
| `List<@NonNull String>` | Element is non-null; nullness of the list itself follows the checker's default |

**Do not** interpret `List<@Nullable String>` as "the list may be null". The annotation sits on the **element type**, not the outer reference. Distinguishing these two levels helps uncover nullness bugs in collections, `Optional`, `Map`, and nested generics.

Example with `Map`:

~~~java
Map<@NonNull String, @Nullable String> lookup;
~~~

This models "non-null keys, possibly null values" under the chosen checker's contract. It does not make every `Map` automatically enforce that condition: it requires the checker, default rules, and matching API documentation.

### Annotations on arrays

Java also supports type annotations on each array dimension. The syntax can feel less intuitive:

~~~java
@NonNull String @Nullable [] array;
~~~

With a suitable nullness checker, the qualifier right before `String` targets the `String` element/reference, while the qualifier before `[]` targets the **array reference** at that dimension. For multidimensional arrays, qualifier placement matters even more. Do not interpret these two annotations simply as "two labels on a variable"; check the JLS and checker guide when annotating complex arrays.

## 5. A Standalone Annotation Is Not Enough: Subtyping Rules and Data Checking Are Required

A nullness checker may use a qualifier ordering model:

~~~text
         @Nullable T
             ^
             |
         @NonNull T
~~~

The diagram shows a common **additional subtyping relationship for nullness**: a definitely non-null value can be used where nullable is accepted; a *possibly null* value cannot automatically flow backward to definitely non-null.

Conceptual example:

~~~java
@NonNull String always = "ready";
@Nullable String sometimes = fetchLabel();

sometimes = always; // Usually permitted by nullness contracts.
always = sometimes; // Checker requires proof that 'sometimes' is non-null.
~~~

This is **illustrative code**; `fetchLabel()` must exist in the application and annotations must come from a specific checker. Usually the qualifier on `fetchLabel()`'s return type also needs to be declared/inferred properly.

The Java compiler's inference of `String` does not automatically deduce `@NonNull String` in all situations. A checker can add **flow-sensitive analysis**:

~~~java
static int safeLength(@Nullable String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

With a suitable Nullness Checker, after `if (value == null) return 0;`, the remaining branch proves `value` is non-null, so `value.length()` is valid. The tool can apply *refinement* based on control flow, not merely read a fixed label.

Note: refinement can behave differently across local variables, fields mutable by other threads, aliases, and methods with side effects. Do not assume a single null check at the start of a method guarantees every dereference in concurrent code is always safe.

## 6. Real-World Example: Checker Framework and Nullness Checker

The **Checker Framework** is an actively maintained pluggable type-checking ecosystem. It adds qualifiers and checkers used with the Java compiler to enforce stronger contracts than core Java types.

Representative checkers in current documentation include:

- **Nullness Checker:** detects dereferences or passing/assignments risking nullness contract violations.
- **Initialization Checker:** helps ensure fields requiring initialization are handled properly.
- **Tainting Checker:** tracks untrusted data as it flows through a program, detecting flows into sinks requiring safe data per corresponding rules.
- **Regex Checker:** helps validate regex syntax and certain capture-group conditions via qualifiers.
- **Resource Leak Checker:** helps verify resource-closing/lifecycle obligations.
- **Index Checker, Lock Checker, etc.:** use type qualifiers/analysis for various bug categories.

**Each checker has its own scope and assumptions**. Do not assume installing the Checker Framework once automatically checks every risk category listed above. Each checker must be selected, enabled, configured, and its results evaluated.

### 6.1. A nullness bug that standard `javac` can miss

Example **using an external dependency**, which cannot compile with the bare JDK without the annotation library:

~~~java
import org.checkerframework.checker.nullness.qual.Nullable;

public class NullnessCase {
    static int broken(@Nullable String text) {
        return text.length(); // Nullness Checker reports dereference risk.
    }

    static int safe(@Nullable String text) {
        if (text == null) {
            return 0;
        }
        return text.length();
    }
}
~~~

This code uses the real `@Nullable` from the Checker Framework, not our custom `@DemoNonEmpty`. When the annotation library is present and the **Nullness Checker** is running, `broken` should trigger a warning/error because `text` may be null; `safe` illustrates the null-checked branch.

Distinguish two build setups:

1. **`javac` has the library containing `@Nullable` but does not run the checker**: Java checks that the annotation exists and is validly placed, yet **does not apply Nullness Checker rules**; `broken` can still pass ordinary compilation.
2. **`javac` runs an appropriate Nullness Checker**: the checker adds control-flow analysis and rejects the nullness contract violation.

### 6.2. How to enable a checker

Per the official guide, after installing the Checker Framework and configuring JARs matching your version/JDK, you can run a checker with options such as:

~~~bash
javac -processor org.checkerframework.checker.nullness.NullnessChecker NullnessCase.java
~~~

**The command above is a conceptual core form**, not a self-contained command in an empty directory: you need the **Checker Framework javac wrapper** or properly configured annotation classpath, processor path, and required dependencies. The [Running a checker](https://checkerframework.org/manual/#running-a-checker) and [Installation](https://checkerframework.org/manual/#installation) guides explain installation, running with Maven/Gradle/IDEs, and corresponding options.

In Checker Framework distributions, the documentation also covers using the distribution's `javac` wrapper to help configure classpath and compiler integration. If a project uses Maven/Gradle, integrate the checker into a **consistent build step** instead of only running it manually on a single file on a developer's machine.

**Do not claim `NullnessCase.java` was executed with the Checker Framework in this lesson**: it is a guide example using an external plugin. The `PluggableTypesDemo.java` program in Section 10 is the example runnable on a standard JDK 17 with verified stdout.

### 6.3. Important note for JDK 23+

Starting in **JDK 23**, `javac` **no longer automatically runs annotation processors simply because they happen to sit on the classpath** as in some older setups. Builds must explicitly declare/request annotation processing using appropriate options such as `-processor`, processor path, or `-proc:full` depending on the JDK/build system.

Therefore, when upgrading JDK versions or build systems:

- Verify the checker **actually runs** in CI, not just that the JAR is in dependencies.
- Inspect logs/diagnostics or use a **negative compile test**: introduce code intentionally violating the contract and require the build to fail.
- Use explicit configuration compatible with your Checker Framework version and compiler.
- Do not disable processing with `-proc:none` when expecting an annotation-processor checker to be active.

This point is crucial for **current knowledge**. Configuration details depend on the JDK and compiler version, so prefer the official documentation of the tool in use rather than copying legacy JDK 8 bootclasspath/processor instructions.

## 7. Why Does `@Retention(RUNTIME)` Alone Not Perform Checking Either?

`@Retention` describes how far an annotation is preserved:

| Retention | Main effect | Equivalent to a static checker? |
| --- | --- | --- |
| `SOURCE` | Exists only in source during compilation | No; processors/checkers can still read eligible annotations in source |
| `CLASS` | Written into class files, usually not exposed via standard runtime reflection | No |
| `RUNTIME` | Written into class files and queryable via appropriate reflection | No |

`@Retention(RUNTIME)` does not mean the JVM will **validate data at runtime**. To ensure an input is non-empty when calling a method, a runtime guard may still be necessary:

~~~java
static String requireNonEmpty(String input) {
    if (input == null || input.isEmpty()) {
        throw new IllegalArgumentException("empty");
    }
    return input;
}
~~~

This is an illustrative method reused in the complete program. The runtime guard protects directly at the call boundary; a static checker can warn about errors **before running** in cases the tool can infer.

The two approaches **complement** each other:
- Static checker: catches bugs early, clarifies contracts, and improves code quality.
- Runtime guard/validation: protects against data from HTTP/JSON/databases, reflection, native code, unchecked plugins, or other execution environments.

Do not remove all runtime validation simply because a project has a nullness checker, especially for **untrusted data and external boundaries**.

## 8. Static Checking Must Be Distinguished from General Annotation Processing

Java provides the `javax.annotation.processing` mechanism (JSR 269) so tools can read annotations and program elements during compilation. An **annotation processor** can generate code, generate resources, or emit diagnostics; many tools build on compiler/processor infrastructure for integration.

**However, not every annotation processor is a pluggable type checker**:

| Tool category | Typical goal | Necessarily analyzes qualifier subtyping/flow? |
| --- | --- | --- |
| Core Java compiler type checker | Checks core types, generics, access, overrides | No |
| Code generator using annotation processing | Generates source, mappers, builders, metadata | No |
| Pluggable type checker | Adds qualifiers and verifies their contracts | Yes, within the checker's scope |
| Linter/static analyzer | Reports risky patterns or code smells | Not necessarily with a qualifier type hierarchy |
| Runtime validator | Validates actual values as the program runs | No, that is not static proof |

For example, a processor might read `@GenerateBuilder` to generate a class and ignore nullness altogether. A Nullness Checker can combine a qualifier hierarchy, default rules, flow analysis, and signature annotations. The difference lies in the **purpose and analysis performed**, not whether the tool mentions the word "annotation".

### "Pluggable" does not mean "everything is replaceable"

A checker draws conclusions based on assumptions such as: external libraries are accurately annotated, annotations are trustworthy, reflection/dynamic loading are properly handled, and unchecked code sections are managed. Its guarantees **have scope**. A library that falsely declares `@NonNull` while returning null can break the conditions the checker relies on, especially if library code lies outside analyzed scope.

For public APIs, do not put strong annotations like `@NonNull` over data that is actually nullable. **A wrong contract is more dangerous than no contract**, because it creates a false sense of safety.

## 9. Process for Adopting Static Checking in a Project

A current implementation roadmap suitable for CI:

1. **Choose the error class to reduce**: e.g., `NullPointerException` in the domain layer, unclosed resource leaks, or untrusted data reaching a sensitive sink.
2. **Choose a checker with matching scope**: Nullness/Tainting/Resource Leak/Index, etc., based on docs, JDK support, and libraries used.
3. **Set up reproducible build configuration**: pin tool versions, declare annotation dependencies, processor path, compiler/plugin settings, and JDK toolchain.
4. **Place qualifiers at meaningful boundaries**: method parameters, return types, field types, and generic elements. Avoid annotating every local variable densely if the checker already performs suitable flow inference.
5. **Declare/verify default rules**: e.g., a Nullness Checker may treat certain unannotated type uses as non-null by default, with exceptions and configuration; do not assume "unannotated" means the exact same thing across every checker.
6. **Run the checker and fix real bugs**: prefer fixing contracts or handling null/validating data rather than suppressing warnings wholesale.
7. **Add stubs/annotations for libraries missing metadata** if the checker supports them, rather than editing unowned third-party source.
8. **Try an intentionally wrong example** to ensure the checker is actually enabled; distinguish core Java errors from errors only the checker detects.
9. **Add the check step to CI** and agree on warning/error policy, source scope to check, incremental adoption mode, and build time budget.
10. **Keep runtime validation at input boundaries**, because static analysis does not replace validating external data.

### Negative test example for the Nullness Checker

~~~java
import org.checkerframework.checker.nullness.qual.Nullable;

class NegativeNullnessTest {
    static int length(@Nullable String s) {
        return s.length(); // Only a nullness checker flags this contract violation.
    }
}
~~~

This snippet is **a separate file used to test tool configuration**; it requires `checker-qual` on the classpath and an active Nullness Checker. If compiled solely with standard `javac` plus the annotation dependency, the absence of diagnostics **does not prove** the nullness checker ran. When the checker runs properly, the dereference line must be flagged per the Nullness Checker contract.

You should also add a matching **positive test**:

~~~java
import org.checkerframework.checker.nullness.qual.Nullable;

class PositiveNullnessTest {
    static int length(@Nullable String s) {
        return s == null ? 0 : s.length();
    }
}
~~~

In a proper setup, this case shows the checker recognizes the null check and accepts it. These two files are separate examples; do not merge both classes into one `public` file with a mismatched name.

## 10. Standalone Java 17+ Program: Type-Use Metadata ≠ Enforcement

The following program defines a custom `@DemoNonEmpty` annotation with `@Target(TYPE_USE, TYPE_PARAMETER)` and keeps metadata until runtime to inspect with reflection. It **intentionally** places the annotation on an empty string: standard `javac` still compiles it because **no checker interprets "NonEmpty"**. The program then uses a runtime guard to illustrate enforcing a contract at another boundary.

Save as **PluggableTypesDemo.java**:

~~~java
import java.lang.annotation.*;
import java.lang.reflect.*;
import java.util.*;

public class PluggableTypesDemo {
    @Target({ElementType.TYPE_USE, ElementType.TYPE_PARAMETER})
    @Retention(RetentionPolicy.RUNTIME)
    @interface DemoNonEmpty {}

    static final class MessageBox {
        List<@DemoNonEmpty String> values =
                List.of("hello", "java");
        @DemoNonEmpty String headline = "hello";
    }

    static String display(@DemoNonEmpty String value) {
        return value.toUpperCase(Locale.ROOT);
    }

    static String requireNonEmpty(String value) {
        if (value == null || value.isEmpty()) {
            throw new IllegalArgumentException("empty");
        }
        return value;
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        Field valuesField = MessageBox.class.getDeclaredField("values");
        AnnotatedParameterizedType annotated =
                (AnnotatedParameterizedType) valuesField.getAnnotatedType();
        boolean elementTagged =
                annotated.getAnnotatedActualTypeArguments()[0]
                        .isAnnotationPresent(DemoNonEmpty.class);

        Field headlineField = MessageBox.class.getDeclaredField("headline");
        boolean fieldTypeTagged = headlineField.getAnnotatedType()
                .isAnnotationPresent(DemoNonEmpty.class);

        Method displayMethod = PluggableTypesDemo.class
                .getDeclaredMethod("display", String.class);
        boolean parameterTagged =
                displayMethod.getAnnotatedParameterTypes()[0]
                        .isAnnotationPresent(DemoNonEmpty.class);

        @DemoNonEmpty String invalid = "";
        List<@DemoNonEmpty String> alsoInvalid = List.of("");

        System.out.println("elementTagged=" + elementTagged);
        System.out.println("fieldTypeTagged=" + fieldTypeTagged);
        System.out.println("parameterTagged=" + parameterTagged);
        System.out.println("annotationDoesNotCheck=" + invalid.isEmpty());
        System.out.println("nestedUnchecked=" + alsoInvalid.get(0).isEmpty());
        System.out.println("valid=" + display(requireNonEmpty("safe")));
        try {
            requireNonEmpty(invalid);
        } catch (IllegalArgumentException expected) {
            System.out.println("runtimeGuard=" + expected.getMessage());
        }
    }
}
~~~

Compile and run from the directory containing the file, using JDK 17 or newer:

~~~bash
javac --release 17 -encoding UTF-8 PluggableTypesDemo.java
java PluggableTypesDemo
~~~

**Stdout verified by actual execution:**

~~~text
elementTagged=true
fieldTypeTagged=true
parameterTagged=true
annotationDoesNotCheck=true
nestedUnchecked=true
valid=SAFE
runtimeGuard=empty
~~~

### Explanation of each output

1. `elementTagged=true`: reflection reads the annotation placed on **type argument `String`** inside `List<...>`, not an annotation on the `values` field declaration.
2. `fieldTypeTagged=true`: reflection reads the annotation of the **field type** `@DemoNonEmpty String`.
3. `parameterTagged=true`: reflection reads the annotation of the **parameter type** of method `display`.
4. `annotationDoesNotCheck=true`: `@DemoNonEmpty String invalid = "";` is still accepted by `javac`. This example **intentionally demonstrates the limits** of annotations, not a recommendation to write broken contracts.
5. `nestedUnchecked=true`: even `List<@DemoNonEmpty String>` can contain an empty string without a matching checker/rule. Java generic checking only knows the element type is `String`.
6. `valid=SAFE`: `requireNonEmpty("safe")` runs runtime validation, then `display` converts it to uppercase.
7. `runtimeGuard=empty`: calling `requireNonEmpty(invalid)` with an empty string causes the runtime guard to throw `IllegalArgumentException`; the program catches and prints the message.

**Do not confuse reflection with type checking:** here reflection only **reads metadata** from `RUNTIME`-retained type-use annotations. It does not check semantic values. In particular, `MessageBox` only illustrates annotation placement; the program does not declare `@DemoNonEmpty` as a qualifier recognized by the Checker Framework. **If you want static NonEmpty guarantees**, you must define a qualifier per a checker's rules and build/deploy a checker analyzing values properly, or use a supported checker with an equivalent contract.

## 11. Pluggable Types and Safety in Modern APIs

### 11.1. Nullness checking for Optional

`Optional<T>` expresses presence or absence of a value in a container per the Java API; it **does not make `@Nullable` on every type redundant**. For instance, a method can return `Optional<String>` instead of a nullable `String`, while parameters, fields, and collection elements may still require separate nullness contracts.

~~~java
Optional<String> maybeName = Optional.ofNullable(source);
String printable = maybeName.orElse("(missing)");
~~~

This snippet assumes `source` is a possibly null `String` and `java.util.Optional` is imported. `Optional` helps express certain absence paths explicitly; an additional checker can analyze Optional or nullness contracts within its own scope. Do not call `Optional.get()` unconditionally assuming a pluggable nullness checker will fix every mistake.

### 11.2. Checkers for untrusted data

A type qualifier can represent **tainted** / **untainted**, applying rules to track values received from untrusted sources and consumers requiring properly sanitized data.

Conceptual example:

~~~java
@Tainted String raw = requestParameter();
@Untainted String cleaned = validateAndNormalize(raw);
sendToSensitiveSink(cleaned);
~~~

**This is solely pseudocode illustrating a contract**, not a standalone program: `@Tainted`, `@Untainted`, `requestParameter`, `validateAndNormalize`, and `sendToSensitiveSink` must be declared/integrated per a specific tool. Java itself does not have these qualifiers in `java.lang`, and a function named `validateAndNormalize` does not automatically certify data as safe.

**Important for security:** for SQL, the safe default solution is **prepared statements with parameter binding**; do not replace that by relying solely on annotations or a generic "sanitize" function. A checker adds an extra layer of defense, without replacing sink-appropriate defenses.

### 11.3. Regexes, resources, and object states

Qualifiers can express properties outside core types, such as "string known to be a valid regex" or "resource currently needing to be closed". A checker can track those properties across Java statements. However, each domain requires **its own model**; you cannot use `@NonNull` to catch every regex error, or `@Regex` to ensure resources are closed.

Choose checkers by **the bug class to reduce** and verify support scope: every checker has exceptions, default rules, and code patterns it cannot completely analyze.

## 12. Risks and Limitations You Must Understand

| Situation | Why it is easy to misunderstand | Correct handling |
| --- | --- | --- |
| Only adding annotations to source | Thinking annotations enforce meaning themselves | Enable the right checker and integrate it into the build |
| Having `@Retention(RUNTIME)` | Thinking the JVM will validate | Retention only states how long metadata is kept |
| Code accepted by `javac` | Thinking the nullness contract was proven | Run negative tests with the checker and inspect diagnostics |
| Checker enabled on one module but not another | Build has inconsistent checking scope | Explicitly declare scope and verify in CI |
| External library lacks qualifiers | Checker must fall back to defaults/assumptions that may be imprecise | Use annotation stubs or signature metadata per docs |
| Clean checker result | Thinking external input validation is unnecessary | Keep runtime validation at trust boundaries |
| `List<@Nullable T>` | Mistaking the list reference as nullable | Annotation sits on the element type |
| `@Nullable List<T>` | Mistaking the element as nullable | Annotation sits on the outer list type |
| Raw code / unchecked casts | Can weaken type guarantees | Reduce unchecked casts and guard API boundaries |
| Incompatible annotation and checker versions | May fail compilation or misconfigure | Pin tool versions, JDK, and build guides |
| Defining custom `@NonEmpty` | Thinking default nullness tools will understand it | Choose a checker with matching semantics or write a custom checker |
| Suppressing warnings too broadly | Hides serious bugs | Suppress narrowly, with justification and tests |
| Reflection, native code, or dynamic data | Runtime facts fall outside static analysis scope | Use boundary checks and accurate contracts |
| Flow analysis on shared objects | State can change via aliases/other threads | Combine thread safety, immutable design, or synchronization |
| One checker reports safe | Thinking all bug classes vanished | Conclusions hold only for the bug class and assumptions checked |

### What is a "static guarantee"?

A strong checker can promise to catch a specific class of bugs **in checked code under the checker's assumptions**. Assumptions such as accurate library annotations, avoiding unsafe escape hatches, and full analysis coverage are part of that guarantee. Read the *What the checker guarantees* section in your checker's manual.

Never claim "Nullness Checker is installed, so the whole application can never have an NPE" if peripheral code, reflection, unchecked assumptions, modules without active processing, or unchecked runtime data still exist.

## 13. Decision Table: When Do You Need a Pluggable Type Checker?

| Sign in the project | A pluggable checker can help when... | Complementary measures |
| --- | --- | --- |
| Frequent NPEs from undeclared null data | You want checkable nullness contracts across methods/modules | Input validation, null test cases |
| Many untrusted data sources | You want source/sink tracking with clear taint rules | Parameterized queries, context-aware escaping |
| Regexes used in many places | You want to catch known regex errors at compile time | Tests with real inputs |
| Resources with complex lifecycles | You want to check leak/close obligations | Try-with-resources, integration tests |
| Mixed units of measure / indices | You want qualifiers and arithmetic rules | Clear domain types, property tests |
| Large public Java API | You want contracts on fields/returns/generic elements | JavaDoc, semantic versioning, runtime boundary checks |
| Very small, low-risk project | Setup cost may outweigh benefits | Core Java typing + tests/validation |

Checkers deliver the clearest value when **the extra contract pays off across many call sites** and is **enforced consistently**. If a constraint applies to a single business branch only, a **domain type** or runtime validation can be simpler and more durable than a complex custom qualifier system.

## 14. Self-Check Exercises

1. Which positions does `@Target(TYPE_USE)` allow an annotation to appear in that differ from `@Target(METHOD)`? Give an example with a generic type argument.
2. Why does `@DemoNonEmpty String x = "";` still compile with standard `javac`?
3. Distinguish `@Nullable List<@NonNull String>` from `@NonNull List<@Nullable String>`. Which position describes collection nullness and which describes element nullness?
4. If a Nullness Checker knows `@NonNull String` is a subtype of `@Nullable String`, which assignment direction is always safer?
5. Why does `if (value == null) return;` let a checker allow dereferencing `value` afterward in many cases?
6. Does `@Retention(RUNTIME)` implement runtime validation by itself? How can reflection read a type-use annotation in Java?
7. Compare a code-generating annotation processor and a pluggable static type checker. Why cannot they be equated?
8. When upgrading to JDK 23+, what can happen if a build relies on unconfigured processor auto-discovery?
9. Write a negative compile test with `@Nullable String` and `text.length()`; can a build that includes the dependency without running the checker count as a passing verification?
10. Why does a nullness checker not equal protection against SQL injection? What must be used for SQL statements containing user data?
11. Name three places to put qualifiers before annotating every local variable: API parameters, return types, and generic element types.
12. When using a library without nullness annotations, how can you add metadata in a maintainable way?
13. Code uses `List<String>` while distinguishing "trusted" and "untrusted" strings in logic. What information is missing from core Java types?
14. Why does type erasure not turn every `List<@Nullable String>` into a different runtime type from `List<String>`?
15. Describe a CI pipeline that proves a checker is actually active rather than merely having dependencies on the classpath.

## 15. Official References and Further Study

- [Java Language Specification — `9.7.4 Where Annotations May Appear](https://docs.oracle.com/javase/specs/jls/se26/html/jls-9.html#jls-9.7.4)
- [Java Language Specification — `4.11 Where Types Are Used](https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html#jls-4.11)
- [Java SE 17 — `ElementType.TYPE_USE` and `TYPE_PARAMETER`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/ElementType.html)
- [Java SE 17 — AnnotatedType](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedType.html)
- [Java SE 17 — AnnotatedParameterizedType](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedParameterizedType.html)
- [Checker Framework Manual — Introduction, Nullness Checker, and Running a checker](https://checkerframework.org/manual/)
- [Checker Framework — Nullness Checker](https://checkerframework.org/manual/#nullness-checker)
- [OpenJDK — JDK 23 annotation processing default change](https://inside.java/2024/06/18/quality-heads-up/)
- [javac Tool Reference — `-processor` / `-proc`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html)

**Conclusion:** **Type-use annotations** enable describing properties on Java types at finer positions such as generic elements and method parameters. A **pluggable type checker** is the component that turns qualifier information into meaningful static checks based on qualifier relationships and code analysis. In modern Java, **enable the checker explicitly in the build/CI, verify with negative tests, maintain accurate contracts, and continue runtime validation at untrusted data boundaries**. Do not equate annotations, reflection, annotation processing, and static type checking.