# Risks of Inaccurate Annotations and How to Verify Contracts

## 1. Annotations are not proof the program keeps its promise

Consider a Java method (the `@NonNull` notation in this opening example is a nullness annotation supplied by a library/tool; Java SE does not define a universal `@NonNull` annotation):

```java
@NonNull
static String accountName(String id) {
    if (id == null) {
        return null; // Contradicts the promise "non-null result".
    }
    return id.trim();
}

static int length(String id) {
    return accountName(id).length();
}
```

If a static analyzer **trusts `@NonNull` as true**, it may infer that `accountName`'s result is always non-`null` and emit no warning in `length`. Yet when `id == null`, the method returns `null` and `length` can throw `NullPointerException`. The annotation **does not fix** the `return null` branch and typically **does not insert runtime checks**. Some tools will report a violation inside `accountName` if they actually analyze its body; others seeing only compiled signatures may have to trust contracts from external libraries.

Two questions must therefore be separated:

1. **Does the declared contract match the implementation?**
2. **Who verifies the contract, and does that evidence hold in real build/runtime environments?**

This is the topic **"Risks of Inaccurate Annotations and How to Verify Contracts"**, belonging to the **Contracts and Annotations** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module builds foundations in Java source and bytecode static analysis, CFG, data flow, abstract interpretation, bug and security risk detection, reading false positives, and integrating tools across the IDE, build, and CI.

After this lesson, you should be able to:

- Read contracts covering **preconditions, postconditions, invariants, side effects, and exceptional conditions**.
- Distinguish metadata/annotations, compile-time checks, static analyzer checks, runtime validation, and tests.
- Explain how inaccurate annotations can lead to **false positives**, **false negatives**, or runtime failures.
- Check contracts within methods, across calls, overrides, generics, libraries, and frameworks.
- Design verification using Java code, tests, static rules, build/CI, and deployment observation.
- State guarantee scope clearly; never turn an unverified promise into a safety claim.

## 2. What is a software contract?

A **contract** describes the conditions for using a component properly and the outcomes one may expect when those conditions hold. It need not be written with annotations; it can be expressed via data types, APIs, Javadoc, `if` checks, assertions, exceptions, formal specifications, or tests.

| Contract type | Question | Example |
| --- | --- | --- |
| **Precondition** | What must the caller guarantee before calling? | `index >= 0`, `input != null` |
| **Postcondition** | After normal completion, what does the callee guarantee? | `result != null`, `result >= 0` |
| **Invariant** | What relation must be maintained at relevant points? | `balance >= 0` at business boundaries |
| **Frame/effect condition** | Which state locations may be modified? | Modifies only `account.balance`, not `account.owner` |
| **Exceptional behavior** | When may exceptions be thrown, and what state is guaranteed? | Malformed input throws `NumberFormatException` |
| **Resource/ownership contract** | Who is responsible for closing, releasing, or returning resources? | Caller must close the returned stream |
| **Security contract** | Which trust data/conditions must be preserved? | Values entering SQL must be parameterized with the right API |

In Hoare logic, a simple contract can be written:

```text
{ P } C { Q }

P : precondition
C : statement/program to analyze
Q : postcondition after C terminates normally
```

Example:

```java
static int squareNonNegative(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }
    return n * n;
}
```

If attempting to describe the postcondition "non-negative result" for all `int n >= 0`, remember **Java integer overflow**: for certain large values, `n * n` can overflow into negative numbers. A solid contract must choose an appropriate input domain, use `Math.multiplyExact`/wider types with result checks, or explicitly express modulo semantics. An annotation saying "non-negative" does not handle overflow by itself.

**Key point:** the Hoare triple above normally expresses *partial correctness*: if execution **terminates normally**, the result satisfies `Q` under matching premises. Guaranteeing **termination** requires an additional termination proof; guaranteeing **exception-throwing** paths requires a separate specification for exceptional exits.

## 3. Having an annotation does not mean having an enforcement mechanism

In Java, an annotation is a form of metadata with `@Name` syntax. What effect an annotation produces depends on whether **the compiler, annotation processors, static analyzers, frameworks, or runtime code** read and handle it.

| Mechanism | What can it do? | What does it not guarantee automatically? |
| --- | --- | --- |
| Java compiler | Checks certain annotations with defined semantics, such as `@Override` | Does not automatically check all third-party nullness annotations |
| Annotation processor | Generates code, checks parts of APIs, or emits compile-time diagnostics | Does not verify all CFG/heap paths by default |
| Static analyzer / type checker | Uses annotations as pre/postconditions, solves data flow, flags violations | May have to trust models/contracts of dependencies lacking bodies |
| Runtime framework | Reads annotations and triggers validation, transactions, serialization... under right conditions | May not run if objects are unmanaged or bypass trigger paths |
| Explicit checks in code | E.g., `Objects.requireNonNull(x)` actually throws at runtime when `x` is null | Does not prove properties beyond the checked expression |
| Tests | Observe behavior over specific inputs/runs | Do not by themselves prove the entire input space |

Examples of standard Java annotations having **different roles**:

- `@Override` lets the compiler confirm a method actually overrides/implements a matching method; misusing it is normally a compile error.
- `@Deprecated` indicates an API is discouraged; the compiler/IDE can emit appropriate warnings.
- `@SuppressWarnings` instructs supporting tools to silence a warning category; it **does not fix runtime bugs**.
- `@FunctionalInterface` requires an interface to have exact functional-interface form per Java rules, when applied.

Conversely, names like `@NonNull`, `@Nullable`, `@NotNull`, `@Contract`, `@MustBeClosed`, `@CheckReturnValue`, or `@Transactional` can be defined by different libraries/tools with **different semantics and enforcement points**. Never guess that identically named annotations are equivalent.

## 4. Retention, targets, and processors: does the annotation "reach" where it is needed?

Java provides meta-annotations such as `@Retention` and `@Target`:

| Retention | What normally happens | Consequence for verification |
| --- | --- | --- |
| `SOURCE` | Annotation is not written to class files by standard compiler | Useful for compile-time processing; bytecode-only tools cannot rely on lost metadata |
| `CLASS` | Metadata is stored in class files yet not required to be readable by runtime reflection | Bytecode tools can read it, yet runtime `getAnnotation` normally does not see it |
| `RUNTIME` | Metadata is written to class files and available to reflection | Frameworks/runtime code **can read it**; does not mean automatic validation |

Example of a custom annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface NonNullResult {
}
```

This annotation can be found via reflection on the method. **Yet `@NonNullResult` itself contains no executable code forbidding returning `null`.** Moreover, an analyzer not configured to recognize this annotation may treat it as irrelevant metadata.

`@Target` also affects valid positions:

- `METHOD`: method declaration.
- `PARAMETER`: parameter declaration.
- `FIELD`: field.
- `TYPE_USE`: type-use position, capable of expressing properties of generic type arguments, array components, etc., under framework-supported syntax/semantics.

**Illustrative type-use syntax** with a corresponding annotation declared `@Target(TYPE_USE)`:

```java
java.util.List<@NonNullElement String> names;
```

For this to compile, the project must **actually define/import `NonNullElement` with the right target**; the example only illustrates attaching an annotation to a type argument. In nullness analysis, a **non-null list** and a list where **every element is non-null** are two distinct contracts.

### Easy mistake when switching tools

An IDE analyzer may read source annotations while CI scans only class files. If an annotation has `SOURCE` retention and CI does not run a supporting compiler checker, results can differ. Similarly, using Bean Validation via reflection requires matching retention and validation mechanisms; "the class file contains metadata" does not prove validation ran.

## 5. Four common types of inaccurate annotations

### 5.1. Contract stronger than implementation

```java
// Suppose @NonNullResult is a contract understood by the analyzer.
@NonNullResult
static String findName(String id) {
    return lookupInCache(id); // May return null when not found.
}
```

The postcondition "returns non-null" **is false** if `lookupInCache` has cases returning null. If an analyzer trusts the false postcondition without checking the callee or library, it may miss an NPE in callers: a **potential false negative**.

### 5.2. Contract weaker than implementation

```java
// Function actually always returns a non-null string on all normal paths.
static String normalize(String input) {
    return input == null ? "" : input.strip();
}
```

Failing to provide strong enough info or placing `@Nullable` on a result that is always non-null can make a tool treat the return as `MAYBE_NULL`, creating **false positives** at callers. Add accurate annotations only with a mechanism to maintain/verify them; never make "reducing warnings" a goal in itself.

### 5.3. Annotation interpreted by no tool

A custom annotation named `@SafeInput` does not make data escaped or checked. Without a registered checker, processor, or framework, it may remain mere documentation. Teams may **believe checks occurred** when nothing actually ran.

### 5.4. Valid annotation, wrong placement or scope

A constraint placed on a **parameter** does not automatically apply to **every element** of a collection. A constraint placed on a DTO **field** is not guaranteed to fire when the object is constructed via `new` and skips the validator. An annotation on an interface method might not be read by a runtime framework the way the author assumed, depending on frameworks, proxies, bridge methods, and configuration.

### Risk matrix

| Error | Impact on analysis | Impact at runtime |
| --- | --- | --- |
| Writing `@NonNull` while sometimes returning null | May hide NPE if summary is trusted | NPE when caller dereferences |
| Writing `@Nullable` for always non-null value | May over-warn | Real behavior stays null-safe |
| Missing `@NotNull` on DTO with required data | Checkers/validators may not know constraint | Invalid data passes if no other check exists |
| Adding `@Transactional` without triggering interceptor | Analyzer or reviewer assumes wrong rollback | Operations may not run inside intended transaction |
| Wrong sanitizer/taint annotation | May treat dirty source as clean | Sink still receives dangerous data |
| Overly broad `@SuppressWarnings` | Hides useful diagnostics | Bugs remain |

**Do not assume an inaccurate annotation always produces one specific warning**: the consequence depends on whether the analyzer trusts metadata, inspects bodies, path sensitivity, and actual configuration.

## 6. Why is "trusting annotations" necessary yet dangerous?

Interprocedural static analysis often lacks source for every dependency or lacks budget to analyze the entire classpath. When calling an external library, tools may use **method summaries** supplied by annotations:

```text
findName:
  precondition : id != null
  postcondition: result != null
  effects      : unknown/pure/...
```

Summaries are a way to **reduce cost**: instead of expanding all library instructions, the analyzer uses contracts. Yet if a summary is overly strong, version-mismatched, or omits side effects, reasoning can become **unsound**.

Example:

```java
static String consume(java.util.Map<String, String> cache, String key) {
    String value = cache.get(key);
    return value.toUpperCase();
}
```

`Map.get` can return `null` when no mapping exists, and the map itself may store null values depending on the implementation. If someone mistakenly marks `Map.get` "always returns non-null," an analyzer may miss an NPE. An accurate contract must reflect **conditions depending on input/map state** or conservatively return `MAYBE_NULL`.

In particular, APIs with identical signatures can change behavior across versions. Contracts used by tools must match **the JAR, classpath, JDK, and configuration** of the build under inspection; never guess the used version from source code alone.

## 7. Four levels of evidence: declaration, static check, test, execution

| Level | Example | What can be concluded |
| --- | --- | --- |
| **Declaration** | `@NonNullResult` on method | Someone **claims** the result is non-null |
| **Static check** | Analyzer checks all reachable returns within model scope | Contract is verified under **the analyzer's rules and assumptions** |
| **Test** | Calling with `null`, empty strings, and boundary inputs; asserting results | Contract holds for **the tested inputs/execution paths** |
| **Runtime guard** | `Objects.requireNonNull(result)` | If execution reaches the guard with `null`, the program throws at the guard rather than returning null normally |

These support one another yet **do not replace one another**. Runtime guards do not guarantee "no bugs" — they convert contract violations into earlier, easier-to-diagnose exceptions. Tests can miss rare paths. Analyzers can miss native/reflective calls or fail to recognize an annotation type.

### Contracts can be **explicitly enforced**

```java
import java.util.Objects;

static String requireName(String input) {
    Objects.requireNonNull(input, "input");
    String result = input.trim();
    return Objects.requireNonNull(result, "result");
}
```

`Objects.requireNonNull` actually checks values at runtime and throws `NullPointerException` when null; it does not prove other properties such as "string must be non-empty" or "untainted." Complex contracts require appropriate validation/logic.

## 8. Preconditions and postconditions: verifying the right responsible party

Suppose a business API:

```java
static int withdraw(int balance, int amount) {
    if (amount < 0 || amount > balance) {
        throw new IllegalArgumentException("invalid withdrawal");
    }
    return balance - amount;
}
```

An intended contract:

```text
Pre:  balance >= 0 && 0 <= amount && amount <= balance
Post: result == balance - amount && result >= 0
Exceptional: for amount out of range, may throw IllegalArgumentException
```

For inputs satisfying `Pre`, the subtrahend does not exceed non-negative `balance`, so subtraction is non-negative and cannot overflow if both are `int`s satisfying those constraints. Yet the current implementation does not reject `balance < 0` in all cases; thus it must be clear **whether the callee is responsible for checking `balance >= 0` itself or that is the caller's obligation**. An annotation stating a precondition does not by itself validate data coming from networks/DBs.

In contract analysis:

- **Caller** is obligated to prove required preconditions at the call site, or install guards.
- **Callee** is obligated to prove postconditions on **all normal-completion paths** satisfying preconditions.
- For exceptions, verify throwing conditions and the state of objects modified prior to throwing.
- To guarantee state outside a heap region is unchanged, verify **frame/effect conditions**, not only return values.

### Control flow and logic gaps

```java
static String nonEmpty(String text) {
    if (text == null) {
        return "unknown";
    }
    if (text.isEmpty()) {
        return "";
    }
    return text;
}
```

If the postcondition states "result is non-null," that holds on normal completion paths. Yet if it states "result is always non-empty," it fails at `return ""`. Using a nullness checker alone **will not suffice** to verify non-empty; appropriate abstract domains/types, assertions, or tests are needed.

## 9. Overriding, interfaces, and the substitution principle

In Java, an implementation method is invoked through an interface or base class. Therefore, an overriding method's contract must suffice to **substitute** for the contract promised to callers using the base type (Liskov's principle).

### Preconditions must not be unreasonably tightened

Suppose by API contract, `Formatter.format` **permits `null`**:

```java
interface Formatter {
    // API contract: accepts null and returns non-null string.
    String format(String input);
}

final class StrictFormatter implements Formatter {
    @Override
    public String format(String input) {
        return input.trim(); // On null: violates original API precondition.
    }
}
```

If callers are allowed to call `format(null)` through `Formatter`, `StrictFormatter` cannot arbitrarily demand non-null input while preserving substitutability, unless the API contract actually forbade null. Looking at the Java signature alone does not tell whether `null` is accepted; the example **explicitly assumes** the contract in the comment.

### Postconditions must not be weakened

If the API promises **a non-null return**, an override cannot return null on normal paths and keep the contract:

```java
final class BrokenFormatter implements Formatter {
    @Override
    public String format(String input) {
        return null; // Violates non-null promise in assumed contract.
    }
}
```

| Property | Intuitive substitution rule |
| --- | --- |
| Precondition | Implementation must accept **at least** the inputs valid under the base API |
| Postcondition | Implementation must guarantee **at least** what the base API promised |
| Exceptions/effects | Must not exhibit behavior exceeding what callers may expect by contract |

Real analysis must consider annotations on **interfaces, base methods, overrides**, generic bridge methods, default nullness policies, and tool rules. The Java compiler does not enforce all these rules from third-party `@Nullable`/`@NonNull` annotations. Specialized nullness analyzers often check override rules, though details depend on the annotation system.

## 10. Nullness annotations: where false assurances arise easily

Nullness systems in the Java ecosystem can use annotations named `@Nullable`, `@NonNull`, `@NotNull`, `@NullMarked`, and other defaults. For example:

- **JSpecify** defines its own annotation set and nullness conventions, including marked nullness contexts.
- **Checker Framework**, **NullAway**, and similar checkers use annotations and type/data-flow analysis per the contracts they support.
- **JetBrains annotations** can be read by IDEs/checkers to assist checking.
- **Bean Validation** also has `@NotNull`, yet focuses on validation constraints on objects/inputs processed by a validator, not automatically as a data-flow type-checking system.

**Never merge these systems into one** solely because they share the word "NotNull." Identify **full package, type-use vs. declaration, default context, retention, checker, and version**.

### Three distinct questions

```java
// Illustrative notation, not tied directly to a specific annotation library:
// 1. Can the list reference be null?
// 2. Can an element of the list be null?
// 3. Can the method result be null?
static java.util.List<String> names() { ... }
```

An annotation on a **parameter/return** may not suffice to describe nullness of **generic elements**, or vice versa. A `List<String>` type use can also carry different meanings depending on the checker's default nullness scope.

### Mini-check

```java
static String safeName(String name) {
    if (name == null) {
        return "anonymous";
    }
    return name;
}

static String unsafeName(String name) {
    return name; // If contract "returns non-null" and caller passes null: wrong.
}
```

Accurate analysis must inspect **all paths**. In `safeName`, both branches return non-null. In `unsafeName`, the result equals the input; if the input contract allows null, non-null cannot be promised.

**A relational summary** `result == input` can be more accurate than putting a blanket `@Nullable`/`@NonNull` across all calls: it expresses the dependency between result and parameter.

## 11. Bean Validation: annotations may require a validator and trigger point

In the Jakarta Bean Validation ecosystem, annotations such as `@NotNull`, `@Size`, `@Min`, or `@Pattern` are interpreted by a **validation provider** when validation is triggered per API/framework rules.

**Illustrative** example with the appropriate Jakarta Validation dependency:

```java
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

final class RegisterRequest {
    @NotNull
    @Size(min = 3, max = 30)
    String username;
}
```

Here:

- `@NotNull` requires a non-null value **when validation actually runs**.
- `@Size` checks length/size on supported data types; many constraints allow null to stay orthogonal to `@NotNull` (check each constraint's specification).
- Merely constructing `new RegisterRequest()` and accessing `username` **does not invoke the validator automatically**.

Direct invocation (requires appropriate dependencies and validation provider):

```java
jakarta.validation.Validator validator =
    jakarta.validation.Validation
        .buildDefaultValidatorFactory()
        .getValidator();
java.util.Set<jakarta.validation.ConstraintViolation<RegisterRequest>> errors =
    validator.validate(request);
```

In framework applications, validation may be triggered by injection/controller/method-validation configurations, yet one should not assume every internal call, every controller, or every object passes through an interceptor.

**Important:** validation "catching invalid inputs" does not mean input is sanitized for SQL/HTML/shell. Format validation and injection prevention are distinct properties.

## 12. Transaction, serialization, and ORM metadata can also mislead

Annotations beyond nullness carry operational contracts:

| Annotation/mechanism | Risk when over-interpreted |
| --- | --- |
| `@Transactional` in frameworks | Assuming all calls have transactions/rollbacks; actually depends on proxy/interceptor, config, propagation, exception types, and trigger paths |
| `@Column(nullable = false)` in ORMs | Assuming the live database definitely has the matching constraint; schema/migrations may be out of sync |
| Serialization/validation annotations | Assuming all JSON is validated; may differ by deserialization/constructor path and config |
| Authorization annotations | Assuming every method call is permission-checked; internal calls or code outside the framework can bypass interception points |
| Cache annotations | Assuming cache always matches DB; requires key, invalidation, and transaction policies |

For example, in proxy-based transaction interceptor architectures, an **internal call from `this` to a method on the same object** may bypass the proxy, so a transaction annotation active only under framework interception may have no effect on that call path. Yet configurations using weaving or different interception can behave differently. **Do not draw conclusions from annotation names without knowing the runtime mechanism.**

Similarly, if database DDL is deployed through standalone migrations, ORM annotations are only one **source of metadata**. Ensuring data constraints requires checking both the deployed schema and application execution.

## 13. Side-effect contracts: how dangerous are wrong "pure" or "immutable" labels?

Consider:

```java
final class Counter {
    int value;
}

static int readAndIncrement(Counter counter) {
    return ++counter.value;
}
```

If a tool or author wrongly attaches a **pure/no side effects** contract, the analyzer may assume `counter.value` is unchanged after the call. Yet in reality the method writes to the heap through the parameter.

```java
Counter c = new Counter();
int next = readAndIncrement(c);
System.out.println(c.value); // 1
```

This matters in **alias analysis**: multiple variables can point to the same `Counter`, and calling a function through any alias can affect later reads. With native methods or libraries lacking source, proving no side effects is even harder.

An **immutable** contract must also specify:

- Immutability of the **reference** or immutability of **object state**?
- Does it expose a reference to an internal mutable collection?
- Can another alias mutate the same object?
- Does immutability hold across reflection, unsafe, or native code in the model under consideration?

`final` on a reference variable **does not guarantee the object is immutable**. A method that only returns a value with no direct writes in the current file can still cause side effects via callbacks or libraries.

## 14. Resource annotations: who closes and after when?

Example:

```java
static java.io.InputStream open(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}

static byte[] load(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in = open(path)) {
        return in.readAllBytes();
    }
}
```

`open`'s contract may require **the caller to close the returned stream**. Yet if the analyzer does not know the method returns a new resource needing closure, it may miss leaks. Conversely, a "must close" annotation misplaced on a getter returning a resource **managed by another object** can cause callers to close prematurely or generate extra warnings.

Tricky case:

```java
static java.io.InputStream forward(java.io.InputStream in) {
    return in; // Returns the same reference; creates no new resource.
}
```

To analyze accurately, the summary must describe **return aliases parameter 0** and corresponding ownership. A simple "return must be closed" annotation may not suffice to express full responsibility when the resource was already owned by the caller.

**Try-with-resources** is the language mechanism that actually invokes `close` upon leaving scope per Java rules, including exception-throwing paths. Yet that alone does not prove **the entire application has no leaks**; out-of-scope resources or unmodeled library contracts may still exist.

## 15. Wrong security annotations: taint, sources, sanitizers, and sinks

Suppose a helper:

```java
static String cleanForHtml(String input) {
    return input.replace("&", "&amp;").replace("<", "&lt;");
}
```

Even if this helper is marked "sanitized," there is no basis to claim it is safe for **every HTML context**, let alone SQL or shell commands. Characters, encodings, and sink contexts can demand different handling.

A taint analyzer typically needs to know:

- **Source:** which inputs may be untrusted?
- **Propagation:** through which parameters, returns, mutable fields, collections, or aliases does data flow?
- **Sanitizer/declassifier:** which functions genuinely remove risks for a specific **sink type and context**?
- **Sink:** which APIs consume data in dangerous ways?

If a sanitizer annotation is overly broad, the tool may **stop tracking taint too early** and create false negatives. If it fails to recognize a valid sanitizer, it may keep treating data as dirty, causing false positives.

### Proper way for SQL data values

```java
static void findByName(java.sql.Connection c, String name)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (java.sql.PreparedStatement ps = c.prepareStatement(sql)) {
        ps.setString(1, name);
        try (java.sql.ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                System.out.println(rs.getInt("id"));
            }
        }
    }
}
```

For data values, **parameter binding** via `PreparedStatement` is a key defense against SQL injection within the appropriate API scope. Attaching a "safe" annotation to directly concatenated strings **does not replace** using the right API. Some SQL parts like table/column names cannot be bound as data values and require proper query structure/allowlist design.

## 16. `@SuppressWarnings` and baselines: hiding warnings does not prove bugs are fixed

```java
@SuppressWarnings("unchecked")
static java.util.List<String> unsafeCast(Object input) {
    return (java.util.List<String>) input;
}
```

With Java generics, an unchecked cast cannot fully verify element types at runtime. `@SuppressWarnings("unchecked")` can **hide compiler warnings** at that spot, yet does not confirm every element is actually a `String`.

Concrete scenario:

```java
java.util.List<Integer> nums = java.util.List.of(1, 2);
java.util.List<String> strings = unsafeCast(nums);
// strings.get(0) can lead to ClassCastException when used as String.
```

With some checkers, other suppression annotations like `@SuppressWarnings("nullness")` or rule-ID suppressions may be supported; **rule name strings depend on the tool**. Do not assume the compiler's `@SuppressWarnings` silences all reports from SpotBugs, PMD, Error Prone, or Sonar.

### How to manage suppressions

1. Suppress only **a specific rule, in the narrowest possible scope**.
2. Document the technical reason and evidence ruling out the hazardous path.
3. Link an issue/test or review deadline where appropriate.
4. Re-verify that the suppression stays valid after refactoring, library upgrades, or config changes.
5. Never treat a warning count of 0 after suppression as proof the code is safe.

A baseline "block only new issues" is a **results-management policy**, not proof that old issues were resolved.

## 17. Verifying contracts with data-flow analysis

To prove a "non-null return postcondition" in a method, a tool can:

1. Build the **CFG** from source or bytecode.
2. Establish **entry assumptions** from parameter and caller contracts.
3. Propagate nullness state across assignments, branches, calls, and exception edges.
4. At every normally completing `return`, check that the returned value is **NON_NULL** across all reachable states.
5. Whenever a `NULL` or `MAYBE_NULL` path appears, emit a diagnostic or prove additional path conditions.
6. If the tool cannot see callees/libraries, use conservative summaries/unknowns and record the limitation.

Example:

```java
static String select(boolean flag, String value) {
    if (flag) {
        return "present";
    }
    return value;
}
```

If `value` may be null:

```text
Branch flag=true:
  return "present" -> NON_NULL

Branch flag=false:
  return value     -> MAYBE_NULL

All returns:
  NON_NULL ⊔ MAYBE_NULL = MAYBE_NULL
```

Attaching an "always non-null" contract is **too strong**. To fix, replace `return value;` with a guaranteed non-null fallback or revise the return contract to reflect actual behavior.

### Path conditions and avoiding false positives

```java
static String choose(boolean flag, String value) {
    if (!flag && value == null) {
        return "default";
    }
    return flag ? "fixed" : value;
}
```

An analysis tracking relationships between `flag` and `value` can prove the result is always non-null. A coarse join analysis losing relations at merge points may return `MAYBE_NULL`. This is a **domain/analysis limitation**, not necessarily a wrong contract; classifying a false positive requires proving the hazardous path infeasible.

## 18. How do symbolic execution and contract-based testing assist?

Symbolic execution represents inputs as symbolic variables and maintains **path conditions**. For `select`:

```text
PC_return_null =
    (!flag) && (value == null)
```

Without a guard, this query has a solution: `flag=false` and `value=null`. That is a counterexample in the model, which can be tried as a test. For `choose` with the guard, reaching `return value` on `flag=false` requires `value != null`; adding `value == null` creates a contradiction, so no faulty path exists in the constructed model.

**`SAT`/`UNSAT`/`UNKNOWN` must be distinguished:**

- **SAT:** constraints have a solution in the model; cross-check with environment/JVM, can generate test inputs.
- **UNSAT:** the hazardous path is infeasible **in the encoded formula**.
- **UNKNOWN:** inconclusive; never automatically safe.

Test cases generated by symbolic execution do not replace proving all paths, especially when tools bound path/loop counts or lack models for native code, reflection, or external services.

### Contracts do not speak only about returns

A "does not mutate input" contract must check **heap effects**, aliasing, and interprocedural calls. A "throws no exceptions" contract must check **exceptional exits**. A "returns a fresh object" contract needs **allocation/aliasing** analysis, which cannot be inferred from return types alone.

## 19. Standalone Java lab: wrong annotation seen by reflection yet unenforced

Create `ContractRiskLab.java`, **requiring no external libraries**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Objects;

public final class ContractRiskLab {
    private ContractRiskLab() {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface NonNullResult {}

    @NonNullResult
    static String broken(String input) {
        return null; // Violates the contract named NonNullResult.
    }

    @NonNullResult
    static String safe(String input) {
        return input == null ? "ok" : input.trim();
    }

    static String checked(String input) {
        String result = broken(input);
        return Objects.requireNonNull(result, "broken result");
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        Method method = ContractRiskLab.class
            .getDeclaredMethod("broken", String.class);
        System.out.println("annotationPresent="
            + method.isAnnotationPresent(NonNullResult.class));

        String value = broken("input");
        System.out.println("brokenResultIsNull=" + (value == null));

        try {
            checked("input");
        } catch (NullPointerException ex) {
            System.out.println("caught="
                + ex.getClass().getSimpleName());
        }

        System.out.println("safeLength=" + safe(null).length());
    }
}
```

Compile and run:

```bash
javac ContractRiskLab.java
java ContractRiskLab
```

Expected output:

```text
annotationPresent=true
brokenResultIsNull=true
caught=NullPointerException
safeLength=2
```

Interpretation:

1. `@NonNullResult` has `RUNTIME` retention so reflection finds it.
2. `broken` can still return `null` because the annotation **has no validator code**.
3. `checked` explicitly calls `Objects.requireNonNull` so the violation is caught at runtime.
4. `safe` has code actually guaranteeing a non-null result across both branches.

You can inspect bytecode metadata with:

```bash
javap -v -p ContractRiskLab
```

`javap` reveals class files and annotation metadata, **without automatically proving contracts**. This annotation is **custom-defined**; do not claim Error Prone, SpotBugs, PMD, or other checkers automatically understand its meaning without configuring matching rules/processors.

## 20. Test example: when do tests expose false promises?

With JUnit Jupiter properly declared in a project, one can check:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class ContractRiskLabTest {
    @Test
    void brokenViolatesDeclaredPostcondition() {
        assertNotNull(ContractRiskLab.broken("input"));
        // This test must FAIL: broken returns null.
    }

    @Test
    void safeReturnsNonNullForNullInput() {
        assertNotNull(ContractRiskLab.safe(null));
    }

    @Test
    void checkedRejectsBrokenReturn() {
        assertThrows(NullPointerException.class,
            () -> ContractRiskLab.checked("input"));
    }
}
```

This is a **test template**, not part of `ContractRiskLab.java`; running it requires JUnit dependencies and a test runner. The first test intentionally **fails**, proving a falsely declared postcondition. Never treat this test's failure as a reason to suppress warnings: it is direct evidence that the implementation or contract must be fixed.

### Boundary tests and property tests

For a "result != null" contract, test at least relevant input classes: `null`, empty strings, whitespace strings, Unicode, boundary values, and library interaction branches. For numeric contracts, examine `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, 0, -1, and sign-change points. For resource contracts, test both normal return and exception-throwing paths.

Testing many inputs does not prove all inputs; combine tests with sound checkers or mandatory boundary guards.

## 21. Workflow for verifying an annotation in a Java project

When encountering an unfamiliar annotation or one used to "resolve warnings," step through:

### Step 1 — Identify the annotation's source and semantics

Record the **fully qualified class name**, JAR/version, documentation, and applicability scope:

```text
Annotation FQN:
Library/version:
Target:
Retention:
Declared meaning:
Defaults and type-use rules:
```

Do not infer meaning from short names (`NotNull` can come from many libraries). If annotations cross Kotlin or another JVM language, note type/nullability interop and corresponding platform-type semantics within tool scope.

### Step 2 — Identify who enforces/checks

- Does the Java compiler emit specific diagnostics?
- Which annotation processor or static checker is enabled **in the real build**?
- Does a runtime framework actually trigger validators/interceptors?
- Does the tool scan **source**, **bytecode**, or both? Do retention/target match?
- Do rules work with generated code, classpath, and active dependencies?

### Step 3 — Check implementation via CFG and data flow

For pre/postconditions, list **all relevant returns, throws, and branches**. For aliasing/side effects, list **heap locations that may be modified**. For taint, trace source→propagation→sink; for resources, trace open/close, ownership, and exception paths.

### Step 4 — Inspect contracts at override and call boundaries

Note which callers can send inputs, which callees polymorphism can select, default annotations on packages/classes/methods, and whether contracts are tightened/weakened against substitutability.

### Step 5 — Try counterexamples and boundary tests

Ask: "If the promise is false, what minimal input/call path exposes it?" Try `null`, empty, overflow, exceptions, resource aliases, other dependency versions, or call paths through frameworks. Where possible, write regression tests independent of hard-to-reproduce environment state.

### Step 6 — Deploy findings into CI

Align checkers and rule sets across IDE/build/CI; record commit, JDK, dependencies, profile, annotation library, validation provider, compiler flags, and scan scope. For runtime frameworks, maintain integration tests proving interceptors/validators **actually get invoked** in the corresponding request/transaction paths.

### Step 7 — Record conclusions with confidence levels

| Conclusion | Required evidence |
| --- | --- |
| **Contract valid within verified scope** | Matching checker/tests/logic and explicit assumptions |
| **Contract wrong** | Execution path/test or proof demonstrating violation |
| **Analyzer false positive** | Proof that the hazardous path is infeasible under real semantics |
| **Inconclusive** | Missing source, libraries, configuration, side effects, or timeouts |

A warning that looks wrong yet has not been reproduced is insufficient to conclude false positive. Conversely, a widely used annotation is not proof it holds in every implementation version.

## 22. Integrating annotation checking in IDE, build, and CI

| Environment | Useful role | Risks to avoid |
| --- | --- | --- |
| **IDE** | Get diagnostics near edits; view contracts on APIs and call chains | IDE understands annotation while build/CI does not enable matching checker |
| **Local build** | Run compile-time checks with fixed JDK and dependencies | Annotation processor disabled or skipped in other modules |
| **CI** | Block new contract violations; store reports and regression tests | Cache/classpath/rule set differs from IDE; suppressions create falsely clean dashboards |
| **Integration tests** | Verify validation, transactions, authorization through real frameworks | Testing methods directly without going through required proxies/interceptors |

Relevant tools play different roles:

- **Error Prone** checks certain bug patterns at compile time; annotation reading depends on specific checkers/rules.
- **NullAway**, **Checker Framework**, or equivalent nullness checkers provide rules for nullness contracts within configured scopes.
- **SpotBugs** analyzes bytecode via detectors; requires matching metadata/classpath and rules.
- **PMD** has source/AST rules with environment-dependent symbol/type resolution.
- **SonarQube** aggregates issues and enforces quality gates, yet conclusions depend on analyzers and quality profiles.

**Do not assume** these tools understand the same annotation sets, or that an annotation supported by tool A is also verified by tool B. When comparing two results, record plugin/checker versions, rule IDs, JDK, source sets, generated sources, retention, and actual JARs on the classpath.

### Builds must not trust false metadata without checking

A commonly useful strategy:

1. Checkers verify **implementations** for contracts in team-owned code.
2. External dependencies are treated as **documented trusted boundaries** or checked additionally if source/tests exist.
3. Public APIs have boundary contract tests.
4. Runtime guards protect critical preconditions that external data may violate.
5. CI runs the same checks as official builds and tracks suppressions/exceptions.

Not every tool has a "verify every annotation" mode; this is a process goal to design around the real capabilities of your toolset.

## 23. Practice exercises

### Exercise A — Find the postcondition-violating path

Consider:

```java
static String greeting(String input, boolean guest) {
    if (guest) {
        return "guest";
    }
    return input;
}
```

Suppose there is a "return non-null" contract. Construct the path condition yielding `null`; give a concrete counterexample input. Then propose fixing the implementation or weakening the contract.

**Reference:** `guest == false && input == null` leads to returning null. If all callers ensure `input != null` when `guest == false`, prove that at call boundaries rather than assuming it.

### Exercise B — Difference between annotations and runtime guards

Run `ContractRiskLab`. Why does reflection see `@NonNullResult` while `broken` still returns null? What does `Objects.requireNonNull` change at runtime? What must be added for a static analyzer to verify the custom annotation?

### Exercise C — Preconditions and overriding

An API accepts null input and guarantees a non-null return. An implementation:

```java
@Override
public String format(String input) {
    return input.toUpperCase();
}
```

State the violated substitution rule, minimal reproducing input, and a contract-compliant implementation. Can the interface contract be changed instead, and which callers must be inspected?

### Exercise D — Validation does not auto-enable

A DTO contains `@NotNull` and `@Size(min=3)` on `username`. A learner constructs the DTO with `new` and passes it straight to a service. Explain why data can still be invalid; describe a way **to trigger `Validator`** or boundary validation; distinguish that result from static nullness checking.

### Exercise E — Security contexts

A team marks `escapeForHtml` as "sanitized" for all sinks. Data then enters a string-concatenated SQL statement. Do the following:

1. Point out where the contract assumption is wrong.
2. State the taint source, sink location, and evidence to collect.
3. Propose a replacement API when the input value is SQL data.
4. Explain why hiding the warning with suppression does not fix the hazard.

### Exercise F — Side effects and aliasing

```java
static void reset(java.util.List<String> items) {
    items.clear();
}

static int use() {
    java.util.List<String> a = new java.util.ArrayList<>();
    a.add("x");
    java.util.List<String> b = a;
    reset(b);
    return a.size();
}
```

Predict the result (0), identify the written heap location, and explain why a "pure" contract on `reset` breaks analyzer reasoning. If the method lives in an external library, how would you verify the summary?

### Exercise G — Responsible suppression

Given the unchecked cast method in Section 16, try constructing a case where the real element is `Integer` yet used as `String`. Record evidence why the warning is valuable; in a case where suppression is permitted behind a stronger invariant, describe that invariant and how to test/check it.

### Exercise H — Contracts across three checking layers

Pick a real API in a project with annotations for nullness, validation, ownership, transactions, or authorization. Build a table:

| Item | Required evidence |
| --- | --- |
| Annotation | Fully qualified name, JAR/version, target/retention |
| Contract | Preconditions, postconditions, effects, exceptions |
| Static checking | Rule ID, scope, and actually enabled checker |
| Runtime | Which validator/interceptor/guard fires on usage paths |
| Test | Boundary inputs, regression tests, error/exception paths |
| Caller/override | Call sites and implementations that could violate |
| Conclusion | Verified within assumptions / violated / needs investigation |

If the project lacks a checker or diagnostic, record the gap explicitly; **never invent rule IDs** and never treat a passing build as proof of complete contracts.

### Completion criteria

| Competency | Achieved when |
| --- | --- |
| Metadata understanding | Distinguishes read annotations from enforced annotations |
| Semantic checking | Writes a counterexample for a wrong contract |
| Interprocedural reasoning | Identifies obligations of caller, callee, and override |
| Nullness/validation | Does not conflate static nullness with Bean Validation |
| Security | Distinguishes sink-specific sanitizers from format validation |
| Runtime | Checks guards, framework proxies/interceptors, and exceptions |
| Tooling | Records JDK, FQN, JAR, rules, classpath, and scan scope |

## 24. Misconceptions to avoid

1. **"Adding `@NonNull` means the JVM cannot return null."** No; checking code or matching tool/framework mechanisms are needed.
2. **"RUNTIME retention means the framework auto-runs validation."** It only means metadata is readable at runtime.
3. **"Annotations with the same name in two packages definitely share the same semantics."** Depends on specifications and checkers.
4. **"Bean Validation `@NotNull` is identical to a type nullness checker."** They serve different mechanisms.
5. **"Passing a test with one input proves the contract holds for all inputs."** No.
6. **"Checker reports nothing means the body is fully proved."** Scope, dependencies, annotation support, and limits still apply.
7. **"`@SuppressWarnings` fixes the root bug."** It silences diagnostics within supported scope.
8. **"Interface allows null yet implementation can demand non-null."** Violates substitutability if valid callers send null.
9. **"Only check returns; skip exceptions and side effects."** Many contracts involve the heap and exceptional exits.
10. **"`@Transactional` works on every call path."** Depends on interceptors/proxies and deployment config.
11. **"A sanitizer contract works for all sink types."** Encoding/SQL/HTML/shell contexts differ.
12. **"Nullable at the list level is the same as nullable at the element level."** Distinguish type-use positions.
13. **"Dependency summaries cannot go stale."** Libraries and models can change.
14. **"Wrong annotations only cause false positives."** An overly strong promise can **hide real bugs**.
15. **"No contracts needed because we have a static analyzer."** Analyzers often rely on those exact contracts at external boundaries.

## 25. End-of-lesson self-check questions

1. Is an annotation accepted by the Java compiler enough to prove a postcondition? Why?
2. How do `SOURCE`, `CLASS`, and `RUNTIME` retention differ for source/bytecode/runtime checkers?
3. Whose responsibility are preconditions, postconditions, and exceptional behavior contracts?
4. What false negative can a method annotated non-null yet having a `return null` branch cause at callers?
5. When can an overly weak contract create false positives?
6. Why do `@NonNull` in a nullness checker and `@NotNull` in Bean Validation not replace each other?
7. If an interface accepts null while an override immediately dereferences the parameter, which rule is violated?
8. Under what runtime circumstances might `@Transactional` have no effect?
9. Why does a function returning `InputStream` need an ownership contract, not merely nullness?
10. How can an inaccurate sanitizer annotation cause taint analysis to miss hazardous paths?
11. Does `@SuppressWarnings` alter the bytecode or business logic of an unchecked cast?
12. In `ContractRiskLab`, how do reflection and `Objects.requireNonNull` demonstrate two different things?
13. When an analyzer warns of a contract violation, what paths/assumptions should be checked before classifying it as a false positive?
14. If the IDE understands an annotation while CI does not warn, which configs and metadata sources should be compared?
15. Why does guaranteeing "non-null return" still not allow inferring "non-empty return" or "sanitized return"?

**Key takeaway:** Annotations are **statements of intended behavior**, not automatically **proof of real behavior**. The greatest risks arise when analyzers, reviewers, or frameworks **trust a false contract**, misunderstand retention/targets, overlook runtime trigger paths, or use summaries mismatched to the library version. Verifying contracts requires combining **Java/JVM semantics, CFG and data flow, caller–callee obligations, aliasing/heap and exceptions, static checkers, boundary tests, and runtime guards**, while stating assumptions explicitly. Backed by evidence, annotations document and automate code quality; without evidence, they are merely promises that can fail.
