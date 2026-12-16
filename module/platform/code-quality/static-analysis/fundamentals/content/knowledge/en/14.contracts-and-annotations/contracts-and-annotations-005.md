# Role of Annotations in Supplementing Intent Code Cannot Clearly Express

A Java method can accept a `String`, return a `String`, work with resources, or update object state. Looking only at the signature, a static analysis tool often cannot tell all the rules the API author wants callers to follow: **can the parameter be `null`, can the result be absent, who must close the resource, which field needs locking, which values must be validated before use**?

**Annotations** are a mechanism for attaching metadata to elements of a Java program. When defined and used properly, annotations can express additional **intent and contracts** that standard Java type syntax cannot clearly convey. Some annotations are understood directly by the compiler; others take effect only when an annotation processor, framework, or static analysis tool **recognizes and interprets** them.

This lesson belongs to the **Contracts and Annotations** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The focus is on how annotations support static analysis of Java source code and bytecode—particularly through CFG, data flow, interprocedural analysis, abstract interpretation, and evaluating **false positives**. At the same time, the lesson highlights the differences between "having an annotation," "a tool trusting an annotation," and "the program actually guaranteeing what the annotation declares" when working in the IDE, build, and CI.

## 1. Why doesn't code tell the whole API intent by itself?

Consider the following API:

~~~java
interface CustomerDirectory {
    String findDisplayName(String customerId);
}
~~~

The signature shows that both parameter and result have type `String`. Yet crucial questions remain:

- Can `customerId` be `null`?
- If the customer is not found, does the method return `null`, an empty string, or throw an exception?
- If a string is returned, is it already normalized?
- Are there constraints on the input parameter that the standard Java type system does not express?
- Is a caller invoking `findDisplayName(id).trim()` safe?

To answer, readers often must inspect JavaDoc, method bodies, tests, or project conventions. For **interprocedural static analysis tools**, all of those have limits: method bodies may sit in libraries without source code, deep analysis can be costly, and free-form JavaDoc is difficult for machines to parse completely.

A contract annotation can add information right at the signature:

~~~java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
interface CustomerDirectory {
    @Nullable String findDisplayName(String customerId);
}
~~~

Under **JSpecify** conventions inside the `@NullMarked`-annotated scope:

- `customerId` is a **non-null** parameter by nullness contract, unless marked otherwise.
- `@Nullable String` states that the result **may be `null`**.
- Standard Java syntax still allows calling the method with `null` or implementing it to return a contract-violating result; annotations do not automatically generate runtime checks. Only an analyzer supporting the right annotation set can detect violations.

**Note:** `org.jspecify.annotations.*` is an external dependency outside the JDK; the example requires adding the annotation library to the project and configuring a JSpecify-capable tool. Do not assume every compiler or analyzer checks these contracts automatically.

## 2. Annotations are metadata, not magic

Java allows declaring annotations with `@interface` and placing them at permitted locations:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.CLASS)
@Target({ElementType.METHOD, ElementType.PARAMETER})
@interface ReviewedContract {
    String reason();
}

final class Example {
    @ReviewedContract(reason = "Input has been verified by caller")
    static String handle(String input) {
        return input.trim();
    }
}
~~~

This snippet defines a custom annotation, yet **does not mean** `javac` automatically proves what is written in `reason`. For checking to occur, a tool or processor must understand `@ReviewedContract`'s semantics and tie it to concrete rules.

### Three layers of meaning to separate

| Layer | What does it state? | Example |
| --- | --- | --- |
| **Java semantics** | How the JVM and compiler actually handle calls, assignments, and exceptions | `Objects.requireNonNull(x)` throws NPE if `x == null`. |
| **Declared contract** | What the API author asserts or requires | `@Nullable` on a return type permits `null`. |
| **Checker / consumer** | Which tool reads the contract, applies which rules, and reports how | Analyzer promotes state to `NON_NULL` per `@NullMarked`. |

An annotation can be **machine-readable documentation**, **checker input**, **framework configuration**, or processed by the compiler per Java rules. One cannot infer backward that merely seeing an `@...` symbol means an invariant is already enforced at runtime.

### Some built-in JDK annotations

| Annotation | Primary role | Limitations |
| --- | --- | --- |
| `@Override` | Instructs the compiler to verify the declaration actually overrides/implements a matching method | Does not detect NPEs or prove postconditions. |
| `@Deprecated` | Marks an API as discouraged, optionally with `since` and `forRemoval` | Does not prevent executing the old API. |
| `@FunctionalInterface` | Requires the type to be a valid functional interface | Does not guarantee lambda contents are safe. |
| `@SuppressWarnings` | Requests the compiler/consumer to ignore recognized warning categories | Does not fix bugs; not all analyzers recognize the same warning keys. |
| `@Retention` and `@Target` | Describes how long the annotation is retained and where it applies | Does not define the full analytical semantics of that annotation. |

With a custom `@Nullable` not recognized by tools, adding the annotation may **produce no change** in diagnostics.

## 3. At which stage do annotations reach the analysis tool?

When defining custom annotations, two key meta-annotations are:

- `@Target`: restricts permitted placement, such as method, parameter, field, or `TYPE_USE`.
- `@Retention`: controls whether the annotation is kept in class files or available to runtime reflection.

| `RetentionPolicy` | Present in source | Stored in `.class` | Readable via standard runtime reflection |
| --- | --- | --- | --- |
| `SOURCE` | Yes | No | No |
| `CLASS` | Yes | Yes | No |
| `RUNTIME` | Yes | Yes | Yes |

**Consequences for static analysis:**

1. Tools reading **Java source/AST** can see `SOURCE` annotations.
2. Tools reading **`.class` bytecode** can use annotations with `CLASS` or `RUNTIME` retention, if the parser supports the corresponding attributes.
3. Frameworks using **runtime reflection** generally need `RUNTIME` retention to read annotations via standard reflection.

A bytecode analyzer cannot rely on a `@Nullable` with `SOURCE` retention if the annotation disappears after compilation and no supplemental metadata/contract exists.

### `TYPE_USE` positions and declaration annotations

Annotations like nullness are often useful when attached to **type uses** (*type-use annotations*), not only method or field declarations.

~~~java
import java.util.List;
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class Directory {
    List<@Nullable String> nicknames;
    @Nullable List<String> optionalList;
}
~~~

Within `@NullMarked` scope:

- `List<@Nullable String>`: the `List` itself is non-null by contract, yet **elements may be null**.
- `@Nullable List<String>`: **the reference to the List may be null**, while `String` elements are considered non-null under the marked default.
- These two forms describe **two different properties**, affecting where dereferencing is safe.

The example only illustrates `TYPE_USE` kinds, not field initialization. In a real class, assigning initial values and definite assignment/nullness rules still require separate checking.

## 4. Nullness: an end-to-end example from contract to warning

Consider a class using JSpecify:

~~~java
import java.util.Map;
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class UserDirectory {
    private final Map<String, String> names;

    UserDirectory(Map<String, String> names) {
        this.names = names;
    }

    @Nullable String lookup(String id) {
        return names.get(id);
    }

    String display(String id) {
        String found = lookup(id);
        return found == null ? "(anonymous)" : found.trim();
    }
}
~~~

In this example:

- `@NullMarked` declares a non-null contract default for type uses in the marked scope, unless adjusted by `@Nullable`.
- `lookup` may return `null` when the map lacks the key; the return type communicates that possibility.
- `display` checks `found == null` before calling `trim()`; assuming no relevant change occurs between the check and the use, the receiver on the `false` branch is definitely non-null.

### How does the analyzer reason?

~~~mermaid
flowchart TD
    A["Call lookup(id)"] --> B["Return contract: @Nullable String"]
    B --> C["found: MAYBE_NULL"]
    C --> D{"found == null?"}
    D -->|true| E["return (anonymous)"]
    D -->|false| F["found: NON_NULL"]
    F --> G["found.trim(): null-safe"]
~~~

An analyzer can start with the `MAYBE_NULL` fact from `lookup`'s result, then use the **CFG and refinement on conditional edges** to infer `NON_NULL` prior to `trim()`. This illustrates how **annotations supply initial facts for analysis**, while **the `if` statement supplies evidence about the executing branch**.

### When the caller does not check the result

~~~java
String nickname = directory.lookup("unknown");
System.out.println(nickname.length());
~~~

Per the contract, `nickname` may be `null`; calling `nickname.length()` risks an NPE. A JSpecify-aware nullness checker can emit a warning even if `lookup`'s body is not in the file being checked.

If `lookup` is changed to always return a non-null string, the contract can be updated accordingly. If `@Nullable` is kept, callers should handle absent results via conditionals, `Optional` per API design, or another business-appropriate approach.

## 5. Annotations do not replace runtime guarantees

Compare:

~~~java
import java.util.Objects;

static String requireValue(String value) {
    return Objects.requireNonNull(value, "value");
}
~~~

`Objects.requireNonNull` creates **actual Java behavior**: if `value == null`, it throws `NullPointerException`; if it returns normally, the returned value is non-null. An analyzer that has a model or inspects the method body leverages this postcondition even without annotations.

Meanwhile:

~~~java
import org.jspecify.annotations.NullMarked;

@NullMarked
final class BrokenContract {
    static String requireValue(String value) {
        return null; // Violates non-null return contract
    }
}
~~~

`@NullMarked` does not turn `null` into a valid string and does not stop the JVM from returning `null`. A compliant checker must treat this as a **contract violation**; if a tool blindly **trusts** the annotation without checking the implementation, it may reason too aggressively at callers and **miss bugs**.

### Four situations to distinguish

| Code and contract | If handled properly by tool | Risk |
| --- | --- | --- |
| Annotation matches actual behavior | Better diagnostics at the same analysis cost | Lower model risk. |
| Annotation is stricter than implementation | Must report violation at implementation or offending path | Callers may falsely assume value is always non-null. |
| Annotation is looser than implementation | Remains conservative, may warn more than needed | False positives at callers. |
| Annotation is unrecognized | May ignore metadata completely | Reduced precision or altered coverage. |

**An inaccurate contract is misinformation with wide blast radius**, as it can be reused across many callers and interprocedural summaries.

## 6. Method preconditions and postconditions

A contract is not only about `null`. It can express:

- **Precondition**: conditions the caller must satisfy before calling.
- **Postcondition**: conditions guaranteed to hold if the callee **returns normally**.
- **Exceptional behavior**: conditions causing exceptions or state after an exception is caught.
- **Side effects**: ability to mutate fields, passed-in objects, or resources.
- **Ownership**: which party is responsible for closing, releasing, or managing a resource.

Example:

~~~java
static int percent(int completed, int total) {
    if (total <= 0) {
        throw new IllegalArgumentException("total must be positive");
    }
    return completed * 100 / total;
}
~~~

The method body encodes the runtime condition `total > 0` on the normal return path. If a contract framework supports expressing `total > 0`, we can supply that condition to the checker, though **specific annotation names, semantics, and trust levels depend on the ecosystem**.

Do not invent an arbitrary `@Positive` and claim all static analyzers understand arithmetic constraints. Some annotations belong to **Bean Validation** and others to **static-analysis contracts**, with different activation mechanisms.

### Tool-specific contract example

In the JetBrains ecosystem, `@Contract` uses a syntax describing simple relationships between parameters and results. Illustrative example:

~~~java
import org.jetbrains.annotations.Contract;

final class Guards {
    @Contract("null -> fail")
    static String requireText(String value) {
        if (value == null) {
            throw new IllegalArgumentException("value is required");
        }
        return value;
    }
}
~~~

If the tool supports JetBrains' DSL, `"null -> fail"` states that on a `null` input, the method does not return normally. This is useful information for post-call reasoning.

**Limitation:** `@Contract` is not a built-in JDK annotation, and not all tools understand the same set of contract patterns. Exact effects must be checked against the documentation of the plugin/version in use. The method body must still implement what is declared.

## 7. Annotations help connect data flow across method boundaries

Consider caller and callee:

~~~java
static void render(UserDirectory directory, String id) {
    String name = directory.lookup(id);
    System.out.println(name.trim());
}
~~~

An interprocedural analysis tool has two options:

1. Step into `lookup`'s body, inspect how it retrieves data, and compute all return paths.
2. Use the accepted **summary/contract** of `lookup` to know the result may be `null`.

Annotations can serve as **inputs to summaries**; summaries are then reused across many call sites without re-analyzing the entire callee. This matters when:

- The callee is a library method without source code.
- The codebase is large, with time budgets in the IDE or CI.
- Calls go through an interface with multiple implementations.
- Data passes through callbacks or helpers whose key properties the checker needs to know.
- Modules compile separately and exchange only APIs and metadata.

~~~mermaid
flowchart LR
    A["Declared API + annotations"] --> B["Contract/summary recognized by checker"]
    C["Caller CFG + facts"] --> D["Call site"]
    B --> D
    D --> E["Post-call facts"]
    E --> F["Nullness, taint, resource rules..."]
    F --> G["Finding / no finding"]
~~~

However, annotations do not automatically construct an **accurate call graph**. For polymorphic calls, the checker must still consider which implementations may execute and overriding relationships, while ensuring contracts match the implementations.

## 8. Contracts in interfaces and overridden methods

An interface describes what callers are allowed to rely on, so implementations must **respect the shared contract**.

~~~java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
interface Handler {
    void accept(@Nullable String message);
}

@NullMarked
final class GoodHandler implements Handler {
    @Override
    public void accept(@Nullable String message) {
        if (message != null) {
            System.out.println(message.trim());
        }
    }
}
~~~

`Handler.accept` accepts `null` by contract. `GoodHandler` handles both `null` and non-null.

An unsafe implementation:

~~~java
@NullMarked
final class UnsafeHandler implements Handler {
    @Override
    public void accept(String message) {
        System.out.println(message.trim());
    }
}
~~~

Inside `@NullMarked`, the `message` parameter in the implementation is interpreted as non-null. Thus the implementation **demands a stricter input condition** than the interface, where callers were permitted to pass `null`. A checker supporting nullness override rules should detect this incompatibility; the standard Java compiler does not enforce JSpecify nullness rules automatically.

### Substitutability-oriented contract rules

- An implementation **must not increase demands** on callers beyond the interface/base contract, or it will reject previously valid calls.
- An implementation **must not weaken output guarantees** that callers rely on.
- Exception-throwing behavior and side effects must also comply with published guarantees if the contract framework tracks those properties.

A note on `@Override`: this annotation lets the compiler check overriding relationships at the Java language level. It **does not** automatically check compatibility of `@Nullable`, `@MustBeClosed`, or annotations from other analysis systems.

## 9. Annotations on generic type uses provide fine-grained information

With collections, the question "can it be `null`?" arises at multiple levels:

~~~java
import java.util.List;
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class Response {
    List<@Nullable String> items;
    @Nullable List<String> optionalItems;
}
~~~

If only the `List<String>` label is used in Java without a nullness checker, the runtime does not prohibit `null` elements; Java generic type arguments do not enforce non-null rules.

From the contract above:

| Usage point | Conclusion per contract | What to do? |
| --- | --- | --- |
| `response.items.size()` | `items` reference is non-null per marked contract | Still needs implementation to initialize per contract. |
| `response.items.get(0).trim()` | Element may be null | Must check element or add contract. |
| `response.optionalItems.size()` | `optionalItems` reference may be null | Check list before dereferencing. |
| `response.optionalItems.get(0).trim()` after checking list | Element is non-null per marked scope contract | Still depends on whether implementation and data obey contract. |

In practice, **index validity** must also be considered when calling `get(0)`; proving nullness **does not** prove the list has elements. A problem may require combining nullness, range analysis, and interprocedural data.

## 10. Annotations for ownership and resources

In Java, objects such as `InputStream`, `Reader`, or `Connection` often need closing. Yet seeing a `InputStream` return signature is not enough to tell whether **caller or callee** is responsible.

Example of an annotation in the Error Prone ecosystem:

~~~java
import com.google.errorprone.annotations.MustBeClosed;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class Streams {
    @MustBeClosed
    static InputStream open(Path path) throws IOException {
        return Files.newInputStream(path);
    }
}
~~~

`@MustBeClosed` is an external-to-JDK annotation used by certain **Error Prone** checks to express that the returned resource value must be closed under the rules enforced by the checker. This is an **API usage contract**; it does not mean the JVM automatically calls `close()` if the caller forgets.

Proper usage in normal context:

~~~java
try (InputStream in = Streams.open(path)) {
    // Use in
}
~~~

The `try-with-resources` construct is the **Java language structure** that invokes `close` on block-exit paths per its semantics. Checkers combine annotations with the CFG, exception paths, and ownership analysis to identify leak risks.

**Not every `return stream` is a leak bug in the callee.** Returning a resource can transfer closing responsibility to the caller. Ownership contracts help avoid redundant warnings and clarify where to report.

### Cases requiring caution

- Resource assigned to a field: who is the owner and when is it closed?
- Resource passed into a callback: does the callback retain or only borrow the reference?
- A call throwing an exception before closing: does the CFG model exceptional edges?
- A method returning a wrapper holding a resource: is ownership transferred indirectly?

A single `@MustBeClosed` annotation does not solve every case of aliasing, polymorphism, and lifecycle.

## 11. Annotations for security: untrusted data and sinks

A taint analysis system tracks **source → propagation → sink** paths. Annotations or contracts can serve to:

- Mark an API's result as a **source of untrusted data**.
- Describe that a parameter or return value satisfies a specific safety condition.
- Describe a valid **sanitizer** function for a usage context.
- Mark a **sink** requiring special conditions before invocation.

Thought experiment:

~~~java
String userInput = request.getParameter("name");
String sql = "SELECT * FROM users WHERE name = '" + userInput + "'";
statement.executeQuery(sql);
~~~

If a checker knows `getParameter` is a source and `executeQuery` is a sink, it can detect the path of untrusted data into SQL syntax.

**You cannot arbitrarily add `@Safe` or `@Sanitized` and treat data as safe.** An analysis system only understands that annotation when rules and semantics are explicitly defined. Even `trim()`, `toLowerCase()`, or stripping certain characters **does not automatically guarantee** SQL safety.

For JDBC, using parameterized queries with `PreparedStatement` and appropriate parameter binding reduces the risk of concatenating SQL syntax directly from input. This is a **code/runtime defense**, irreplaceable by an annotation asserting "already safe."

### A security contract can be wrong by context

A string escaped for HTML is not automatically safe when used as a file path or shell argument. Therefore, taint/sanitization annotations must bind to **specific sink types and contexts**, not an absolute "clean" label.

## 12. Annotations about threads, locks, and immutability

In multithreaded code, looking at a field alone often does not reveal which lock must protect it:

~~~java
final class Counter {
    private final Object lock = new Object();
    private int count;

    int incrementAndGet() {
        synchronized (lock) {
            return ++count;
        }
    }
}
~~~

Some ecosystems provide annotations like `@GuardedBy("lock")` to express the intent: accesses to the annotated field must be protected by the corresponding lock.

However:

- `@GuardedBy` is not a single built-in annotation with identical semantics across all Java libraries.
- Annotations **do not automatically insert `synchronized`** or create *happens-before* relationships.
- Checkers must resolve the lock named by the string and analyze read/write paths, aliases, and related calls.
- With multithreaded code, conclusions also depend on thread escape, publication, and Java Memory Model semantics.

When a tool does not recognize lock annotations, it may ignore synchronization intent and emit missing or redundant warnings. When a contract is declared inaccurately relative to actual locks, trusting the annotation is also dangerous.

## 13. Bean Validation is not identical to static nullness

In Java applications using Jakarta Bean Validation, one often sees:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

final class CreateUserRequest {
    @NotNull
    String id;

    @NotBlank
    String displayName;
}
~~~

These annotations describe **constraints for the validation framework**. They take effect when the validation pipeline is triggered (e.g., via a validator or framework integration). Merely declaring them **does not make the JVM automatically check every field assignment or call**.

Also distinguish their meanings:

- `@NotNull` in Bean Validation checks that a value is non-null when validation runs.
- `@NotBlank` constrains a string to be non-null and contain at least one non-whitespace character per that constraint's specification.
- `@Nullable` in a nullness checker denotes nullability in **type and data-flow analysis**.
- `@NullMarked` defines default nullness in JSpecify scope for supporting analyzers.

Some tools may integrate or interpret Bean Validation annotations for static analysis, yet **one should not assume such integration always exists**. Even when the validation contract is valid, you must know **whether validation is invoked before using the data**.

### Example of bypassed validation

~~~java
CreateUserRequest request = new CreateUserRequest();
request.id = null;

System.out.println(request.id.length());
~~~

Without a validation step or runtime check, `@NotNull` on the field does not prevent the final line from throwing an NPE. Contracts are useful only if **enforced or checked** at the right boundary.

## 14. How should annotations and code-inferred information work together?

There are two sources of information:

1. **Code analysis:** traversing the CFG, transfer functions, branch conditions, points-to, and interprocedural calls to infer facts.
2. **Reading contract annotations:** using preconditions/postconditions or library models to add facts where code bodies are insufficient or unanalyzed.

Example:

~~~java
import java.util.Objects;

static String normalize(String input) {
    String nonNull = Objects.requireNonNull(input);
    return nonNull.trim();
}
~~~

Evidence that `nonNull` is non-null after the call comes from **behavior encoded in code and/or the library model of `requireNonNull`**. If the API also carries matching nullness annotations, the checker has an additional consistent metadata source.

Conversely, if an annotation states non-null while code has a `return null` path, a quality checker must treat that as a **contract contradiction** and detect/warn at the implementation or corresponding usage.

### Trust levels for contracts

| Contract source | Strength | Must verify |
| --- | --- | --- |
| Annotations on analyzed source | Easily visible and usable at APIs | Does the implementation satisfy it? |
| Annotations in `.class` dependencies | Useful for bytecode/static analysis | Do retention and parser read it? |
| External annotations / analyzer model files | Supplies info for unannotated libraries | Do version, signatures, and library behavior match? |
| Contracts generated from method body analysis | Closer to actual paths | Context, path, alias, and exception limits. |
| Documentation/Javadoc | Helps humans understand intent | Does the analyzer turn it into machine-readable contracts? |

Tools can combine sources, yet when they conflict a clear resolution policy is needed. One must never assert that an arbitrary annotation always overrides actual code facts.

## 15. How do inaccurate annotations cause false positives and false negatives?

### 15.1. False positives due to an overly broad contract

Suppose an API actually always returns a non-null string, yet is annotated `@Nullable`:

~~~java
@Nullable
String getStatus() {
    return "READY";
}
~~~

If the checker does not inspect the method body or prioritizes this metadata, it may flag risk when a caller calls `getStatus().length()`, even though under the real implementation and no other changes, the result is always non-null.

Marking `@Nullable` here does not make the method wrong in a dangerous direction, yet it can **reduce reasoning precision** and create unnecessary warnings.

### 15.2. False negatives due to a dangerously wrong contract

~~~java
@NullMarked
final class BrokenApi {
    static String getStatus(boolean unavailable) {
        return unavailable ? null : "READY";
    }
}
~~~

Within `@NullMarked`, the result is advertised as non-null, yet the `unavailable == true` branch returns `null`. If the checker solely trusts the contract and skips this path, callers may be falsely assessed as safe.

This is why **annotation consistency must be checked against implementations** whenever possible, especially on public APIs called across many modules.

### 15.3. Missing annotations do not mean missing safety

A method lacking `@NonNull` can still be safe because code always returns a non-null value. A checker can infer that property from the body. Conversely, adding many annotations without a supporting checker does not guarantee new bugs will be found.

**Principle:** annotations are **one source of evidence or assumptions**, not a substitute for reasoning about behavior.

## 16. Suppressions: do not turn metadata into a way to hide bugs

When a tool reports a warning, some ecosystems allow suppression:

~~~java
@SuppressWarnings("unchecked")
void useRawType() {
    // Example of asking the compiler to ignore a warning category
}
~~~

`@SuppressWarnings` is a standard Java annotation, yet **recognized warning names depend on the compiler and tool**. For instance, `"unchecked"` is supported by `javac`; other analyzers may use separate mechanisms or annotations.

Some tools like SpotBugs have their own suppression annotations in their libraries. You cannot assume rule IDs from tool A are understood by tool B.

Good workflow:

1. Identify the **exact data flow and location** causing the warning.
2. Check which contract/annotation the checker is using.
3. Fix the code or contract if inaccurate.
4. If genuinely a false positive, document the **specific technical reason**.
5. Suppress in the narrowest reasonable scope; avoid disabling an entire rule unnecessarily.
6. Re-evaluate suppressions when refactoring or upgrading tool versions.

A suppression only changes **the tool's reporting output**; it does not fix input data or turn a buggy path into a safe path.

## 17. Integrating annotations into the IDE, build, and CI

For annotations to contribute usefully, all environments must agree on **the annotation set, interpretation, and version**.

### In the IDE

- Enable inspections supporting the chosen annotations, if the IDE/plugin provides them.
- Watch warnings at both **callers** and **implementations**: a method marked non-null that returns `null` should be caught where the API is written.
- Prioritize fixing inconsistent contracts, as they can affect many call sites.
- Check type-use annotations and default scopes when refactoring generics or packages.

### In the build

- Declare annotation dependencies required by the compiler and analyzers.
- Configure the specific checker/processor so contracts are read and verified.
- Ensure generated code, bytecode, and dependent modules retain compatible metadata.
- Confirm which rules are actually enabled; do not infer from a passing build that nullness/taint checkers ran.

### In CI

- Use consistent JDK versions, dependencies, checkers, and configuration matching the baseline.
- Review diffs in findings after changing `@Nullable`, `@NullMarked`, or ownership annotations.
- Track both **new implementation violations** and **new caller warnings**.
- Separate real code defects from shifts caused by newly recognized contracts.
- Document limitations: unmodeled callbacks/reflective calls, missing external annotations, or bytecode stripped of needed metadata.

### Checklist before trusting an annotation

| Question | Why ask it? |
| --- | --- |
| Which library/standard does the annotation belong to? | Identical names do not guarantee identical semantics. |
| What retention/target does it have? | It might be stripped before a bytecode checker reads it. |
| Does the active analyzer support it? | Without support, it remains mere metadata. |
| Which rule/checker turns the annotation into diagnostics? | Importing the dependency alone is not enough to check. |
| In what scope does the contract apply? | `@NullMarked` and type-use have scoping rules. |
| Is the implementation checked? | Avoid trusting false contracts. |
| Are library versions/models aligned? | API changes can invalidate older external contracts. |
| Are exception paths, aliases, or callbacks unexamined? | A single contract may not suffice to prove safety. |

## 18. Practice exercises with answers

### Exercise 1. What do Java types fail to express?

~~~java
interface Inventory {
    String findLabel(String code);
}
~~~

**Question:** From the signature alone, can we conclude `findLabel` never returns `null`?

**Answer:** No. Standard Java `String` does not guarantee non-null. An explicit contract or implementation analysis under suitable assumptions is required.

### Exercise 2. Returning a nullable result

~~~java
@Nullable String lookup(String key) {
    return values.get(key);
}

String text = lookup("missing");
System.out.println(text.trim());
~~~

**Question:** Which warning is justified?

**Answer:** `lookup` may return `null`, so `text.trim()` risks an NPE. Check `text` or change the API design if callers should receive a non-null result.

### Exercise 3. Distinguishing a nullable list from nullable elements

~~~java
@NullMarked
final class Example {
    List<@Nullable String> a;
    @Nullable List<String> b;
}
~~~

**Question:** Which entity is marked nullable?

**Answer:** For `a`, the `String` elements may be null; for `b`, the reference to the `List` may be null. The `@NullMarked` default applies to the remaining positions.

### Exercise 4. Do annotations guarantee runtime enforcement?

~~~java
@NotNull
String name;
~~~

**Question:** If this is `jakarta.validation.constraints.NotNull`, does the JVM automatically block the assignment `name = null`?

**Answer:** No. The constraint is checked when the appropriate Bean Validation workflow runs. Adding the annotation alone does not modify all assignment paths or dereferences.

### Exercise 5. Contract violation in the implementation

~~~java
@NullMarked
final class Service {
    String status(boolean missing) {
        return missing ? null : "OK";
    }
}
~~~

**Question:** Why is it dangerous if the analyzer only trusts the annotation?

**Answer:** The contract advertises a non-null result, yet the `missing == true` branch returns `null`. Trusting the summary blindly can cause the checker to miss NPEs at callers. The violation must be reported at the implementation.

### Exercise 6. Until which stage is an annotation retained?

**Question:** Does an annotation with `SOURCE` retention automatically appear in `.class` files for a bytecode-only checker to analyze?

**Answer:** No. `SOURCE` retention is not stored in class files. Proper retention, external metadata, or another mechanism is needed for bytecode checkers to obtain the information.

### Exercise 7. Ownership

~~~java
@MustBeClosed
static InputStream open(Path path) throws IOException {
    return Files.newInputStream(path);
}
~~~

**Question:** Once `@MustBeClosed` is declared, does the JVM automatically close the stream if the caller omits `close`?

**Answer:** No. The annotation lets supporting checkers emit ownership diagnostics. Runtime cleanup must be ensured by resource-usage code/contracts, such as `try-with-resources`.

### Exercise 8. Overriding contracts

**Question:** An interface allows `@Nullable String` as a parameter, yet the implementation assumes the parameter is always non-null and calls `trim()` without checking. Does this satisfy substitutability?

**Answer:** No. Callers are allowed by the interface to pass `null`; an implementation must not tighten preconditions without breaking the contract. An override-aware nullness checker should diagnose this.

### Exercise 9. Custom annotations

**Question:** A team defines `@SafeInput` without configuring any analyzer/processor to read it. Can it be considered to have prevented SQL injection?

**Answer:** No. The annotation has no consumer and does not alter runtime behavior. Proper rules/models, source → sink tracking, and real defenses such as SQL parameterization are needed.

### Exercise 10. Warning disappears after suppression

**Question:** After adding `@SuppressWarnings`, the IDE no longer shows a warning on a dereference line. Does that prove NPEs are impossible?

**Answer:** No. Suppression alters reporting, not the program. You must verify paths reaching the dereference and the feasibility of `receiver == null`.

## 19. Key takeaways

**Annotations add a structured layer of intent** on top of Java code and signatures: which parameters can be `null`, which values need special handling, which resources need closing, or what constraints exist at API boundaries. This helps analyzers construct **interprocedural contracts/summaries** and reason more accurately without always deeply analyzing every library.

Yet annotations only have meaning for tools that **actually recognize and interpret them**, and contract accuracy must still be verified against implementations and runtime semantics. **Annotations do not prevent bugs by themselves, Bean Validation does not run automatically, suppressions do not fix defects, and inaccurate metadata can cause both false positives and false negatives.**

When encountering a warning in the IDE, build, or CI, check **whose annotation it is, where it applies, which tool understands it, and what evidence shows the implementation actually obeys the contract**. That is how annotations serve as a reliable input for Java static analysis rather than an illusion of absolute safety.
