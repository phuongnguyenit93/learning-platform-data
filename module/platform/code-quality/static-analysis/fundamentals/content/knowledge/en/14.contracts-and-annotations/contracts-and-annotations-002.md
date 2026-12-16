# Expressing Nullability on Parameters, Fields, and Return Values

In the **Contracts and Annotations** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, a very practical question when inspecting Java code is: **where can a reference hold `null`, and how do we express that information so both humans and static analysis tools understand it consistently?**

Not every dereference is dangerous. If a value is guaranteed non-`null`, calling `length()`, `toString()`, or reading a field can be null-safe. Conversely, a parameter, field, or return value that may be `null` must be handled according to a contract. **Nullability annotations** such as `@Nullable` or `@NonNull`/`@NotNull` (depending on the ecosystem) express part of that contract; **data-flow analysis** checks how the program actually uses those values.

This lesson places the topic within the broader goals of the module: understanding static analysis of source code and bytecode, control flow, data flow, abstract interpretation, bug/security detection, reading warnings, distinguishing *false positives*, and integrating Java analysis into the IDE, build, and CI. The focus is on **nullability across three critical interface positions: parameters, fields, and return values**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **"may be null"**, **"required to be non-null"**, **"proved non-null at a point"**, and **"contract unknown"**.
2. Read nullability annotations on **parameters**, **fields**, and **return values** of Java methods; determine the obligations of the *caller* and the *callee*.
3. Know that **Java does not enforce a single universal nullness annotation standard** automatically across all programs; handling depends on the framework/tool.
4. Understand **type-use annotations**, defaults scoped by constructs like `@NullMarked`, generics, and how type arguments are interpreted.
5. Distinguish **declared contracts** from **facts inferred via CFG/data flow**.
6. Explain issues involving field initialization, aliasing, mutable state, overriding, and inheritance.
7. Write Java examples with null checks in the right places, recognize false alarms or missed cases, and organize nullness checks in the IDE/build/CI.

## 2. Why does `null` need a contract?

Java allows many reference-type variables to hold `null`. Simply looking at the base type `String` cannot establish that the runtime value is always non-`null`:

~~~java
String name = findName();
System.out.println(name.length());
~~~

If `findName()` returns `null`, the second statement throws `NullPointerException`. The question to answer is not just "what type is the variable?" but also:

- **Value origin:** can `findName()` return `null`?
- **API contract:** do the documentation and annotations of `findName()` allow a `null` result or not?
- **Control paths:** is there an `if (name != null)` branch on every path to the dereference?
- **State changes:** can the variable/field change between the check and the use?
- **Trustworthiness:** are contracts from external code accurate and recognized by the tool?

Static analysis can partially answer these through **nullness analysis**, typically combining annotations with the CFG, data-flow equations, branch conditions, and interprocedural summaries.

### 2.1. The `null` value differs from the "unknown" analysis state

In a running program, a reference at a specific point is either `null` or a reference to an object. Static analyzers typically use an abstract domain:

| Abstract state | Meaning |
|---|---|
| `NULL` | Definitely `null` across all represented states |
| `NON_NULL` | Definitely a non-`null` reference |
| `MAYBE_NULL` / `UNKNOWN` | May be `null` or not; neither possibility has been ruled out |
| `BOTTOM` / `UNREACHABLE` | No feasible execution state reaches that point in the model |

**`MAYBE_NULL` does not mean a run will definitely receive `null`**, and **`BOTTOM` is not the Java `null` value**. These are analysis states.

A join operation where two CFG branches merge can yield:

\[
NON\_NULL \sqcup NULL = MAYBE\_NULL
\]

On the condition edge `x != null`, the tool can refine the abstract state to `NON_NULL`. Annotations provide the **initial contract**, while branch-specific facts can change knowledge **at each program point**.

## 3. Distinguishing four easily confused statements

| Statement | Example | What it says | What it does not automatically prove |
|---|---|---|---|
| **Value is allowed to be null** | `@Nullable String name` | Contract allows/requires caller to account for `null` | Value will always be `null` |
| **Value is required to be non-null** | `@NonNull String name` per framework | Provider commits to non-null; caller must satisfy the corresponding precondition | Java runtime checks everywhere automatically |
| **Proved non-null here** | `if (name != null) use(name);` | On paths to this use, the guard rules out null under assumptions | Every use elsewhere is safe |
| **Unannotated** | `String name` | Depends on scope, tool, and library nullness defaults | Automatically `@Nullable` or automatically `@NonNull` in every project |

**Unannotated** is especially important. In a package with a non-null default policy, unannotated reference types may be interpreted as **non-null**. In an API without a declared policy, a tool may treat them as **unspecified** or apply heuristics. One cannot interpret them consistently without knowing the annotation set and applied scope.

## 4. Three contract positions: parameters, fields, and returns

Consider an idealized API description:

~~~java
@NonNull String greet(@Nullable String nickname);
~~~

Here the annotation names are **illustrative**; to actually compile, a specific annotation library on the classpath is required. Under common nullness conventions:

- `@Nullable` on a **parameter**: the caller **is permitted to pass `null`**; the callee must handle it before dereferencing the parameter.
- `@NonNull` on a **return value**: the callee commits that **every normal return** yields a non-`null` result; the caller can rely on this commitment if the tool and runtime contract are trusted.
- Annotations on a **field**: describe what values the field may hold in the relevant object state; if the field can be null, every read must handle it appropriately.

~~~mermaid
flowchart LR
    A["Caller: supplies argument"] --> P["Callee parameter contract"]
    P --> B["Body/CFG analysis"]
    B --> R["Return contract"]
    R --> C["Caller: receives result"]
    B --> H["Field/heap writes"]
    H --> O["Object observers"]
~~~

A contract is a **two-way responsibility**: the caller must satisfy the callee's **preconditions**; the callee must satisfy the promised **postconditions**. Fields also carry the responsibility of maintaining the object's **state invariant**.

## 5. Nullness annotations in Java: not a single unified name

Java supports the annotation mechanism, yet **the standard Java language and compiler do not enforce a universal semantics for every `@Nullable` or `@NonNull`**. Projects and tools use different annotation sets.

| Ecosystem / example annotation names | Related usage | Points to verify |
|---|---|---|
| **JSpecify**: `org.jspecify.annotations.Nullable`, `NullMarked` | Nullness specification of *type uses*, including scoped defaults | Does the tool understand JSpecify and the semantic version in use? |
| **Checker Framework**: `@Nullable`, `@NonNull` with its own qualifiers | Type checker with nullness rules, data flow, qualifier polymorphism | Are the corresponding annotations and checker configured? |
| **JetBrains annotations**: `@Nullable`, `@NotNull` | IDE inspections and contract specification support | Version, placement, IDE/build scope |
| **AndroidX annotations**: `@Nullable`, `@NonNull` | Android APIs and lint/IDE analysis | Project policy and whether the tool reads them |
| **Some `javax.annotation` / `jakarta.annotation` or legacy sets** | Often appear in legacy codebases/libraries | Must verify the *exact package* and how the tool interprets it |
| **Bean Validation: `jakarta.validation.constraints.NotNull`** | Data validation constraint checked when validation runs | Not by default a static nullness checker for every dereference |
| **Lombok `@NonNull`** | Can generate input checks via Lombok's mechanism | Not identical to all nullness annotations and requires Lombok/annotation processing setup |

Names like `@Nullable`, `@NotNull`, and `@NonNull` **may look identical while having different packages, retention, targets, and semantics**. One should not search for a keyword as plain text and assume they share the same contract.

### 5.1. Annotations do not automatically block `null` at runtime

A declaration pattern such as:

~~~java
@Nullable
String findById(String id);
~~~

does not make the JVM automatically check the result at every usage site, nor does it automatically rewrite the bytecode of the returning method in a general way. Depending on the annotation system, there may be:

- A compiler plugin or static checker verifying at **build time**;
- An IDE flagging issues or inferring types while editing code;
- Runtime validation added by a framework, bytecode weaving, or tool-generated code;
- Or **no enforcement mechanism at all**, if the annotation is purely metadata.

The key point is **to verify who actually enforces the contract**. If the analysis tool does not recognize the annotation, simply adding the symbol may provide no checking whatsoever.

### 5.2. Source, class files, and retention

Java annotations have common retention policies:

- `SOURCE`: exists only in source; typically not stored in the class file.
- `CLASS`: stored in the class file, though not necessarily visible via standard runtime reflection.
- `RUNTIME`: stored and readable by reflection mechanisms.

Type-use annotations can be stored in dedicated class-file metadata attributes when retention allows. **Having metadata does not mean the JVM automatically enforces non-null.** A bytecode analyzer wishing to read nullness must also properly parse the annotation format and understand the corresponding package's semantics.

## 6. Example with JSpecify: `@NullMarked` and `@Nullable`

The example below uses **JSpecify** annotations. To compile, the project must declare the corresponding dependency; the snippet assumes no specific version. `@NullMarked` and `@Nullable` here are not built into the JDK.

~~~java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
public final class UserProfile {
    private final String userId;
    private @Nullable String nickname;

    public UserProfile(String userId, @Nullable String nickname) {
        this.userId = userId;
        this.nickname = nickname;
    }

    public String userId() {
        return userId;
    }

    public @Nullable String nickname() {
        return nickname;
    }

    public void setNickname(@Nullable String newNickname) {
        this.nickname = newNickname;
    }

    public String displayName() {
        String current = nickname;
        return current == null ? userId : current;
    }
}
~~~

In the example:

- `@NullMarked` sets a **non-null default for applicable type uses within the marked scope**, under JSpecify semantics; there remain exceptions/specifics regarding generics and type variables that require consulting the framework documentation.
- `userId` is expected to be non-`null` by contract because its type use lacks `@Nullable` inside the `@NullMarked` scope.
- `nickname` **may be null**: the field, corresponding parameter, and return value are explicitly marked `@Nullable`.
- `displayName()` returns a non-null `String` by contract, assuming the `userId != null` invariant actually holds.
- `String current = nickname` takes a local snapshot, and then the guard `current == null` explains the result. Checking a mutable field directly and re-reading it later could observe state changes in certain scenarios.

**Important warning:** the `@NullMarked` annotation **does not automatically insert** `Objects.requireNonNull(userId)` into this constructor. If a caller violates the contract by passing `null` in an unenforced environment, the runtime value can still be null. To defend against invalid input at public boundaries, use runtime checks where appropriate.

### 6.1. Which part is the annotation, and which part is the language rule?

~~~java
public UserProfile(String userId, @Nullable String nickname) {
    this.userId = userId;
    this.nickname = nickname;
}
~~~

The Java compiler can accept the assignment `this.userId = userId` even if `userId == null` at runtime, unless a checker/post-processor verifies it. **A declared contract is not yet proof of enforcement.** This is critical for libraries called from code where no nullness checker is enabled.

## 7. Expressing nullness on parameters: the callee's precondition

Consider an API taking a postal code:

~~~java
static int postalCodeLength(String postalCode) {
    return postalCode.length();
}
~~~

If the project has a **non-null** policy for the `postalCode` parameter, the caller is responsible for not passing `null`. Yet that contract might reside only in documentation or annotations, with no guarantee of a runtime guard.

### 7.1. Non-null contract: the caller must satisfy it

~~~java
static int postalCodeLength(@NonNull String postalCode) {
    return postalCode.length();
}
~~~

With this illustrative notation:

- Caller passes a value in state `NON_NULL`: compliant.
- Caller passes the literal `null` or an expression proved `NULL`: contract violation.
- Caller passes `MAYBE_NULL`: the checker may warn or require a guard.
- If the caller ignores the warning, the dereference inside the callee can still throw `NullPointerException`.

### 7.2. Nullable contract: the callee must handle it

~~~java
static int postalCodeLength(@Nullable String postalCode) {
    if (postalCode == null) {
        return 0;
    }
    return postalCode.length();
}
~~~

In this example, the caller may pass `null`. The callee uses a guard so `postalCode != null` can be proved at `postalCode.length()`.

**`@Nullable` does not mean "on every call, the argument is definitely null."** It states that null is a case that must be accepted/handled if permitted by the contract. The actual value at a call site may still be non-null.

### 7.3. Guarding with `Objects.requireNonNull`

If null is **not a valid input**, it can be checked right at the boundary:

~~~java
import java.util.Objects;

static int postalCodeLength(String postalCode) {
    String checked = Objects.requireNonNull(
        postalCode, "postalCode"
    );
    return checked.length();
}
~~~

This is a **runtime** check; `Objects.requireNonNull` throws `NullPointerException` if the argument is null and returns the reference if non-null. An analyzer with a JDK summary can infer that `checked` is non-null after the call completes normally.

Do not confuse this behavior with `@NonNull` from an annotation set that only supplies metadata. **Enforcement must be demonstrated from running code or the active framework.**

## 8. Expressing nullness on return values: the callee's postcondition

There are two common contract styles:

~~~java
@Nullable String findNickname(String userId);

@NonNull String requireNickname(String userId);
~~~

These are **illustrative signatures**, not complete source files with imports.

For a method returning **nullable**:

- The callee may return `null` as a valid business outcome, such as "not found".
- The caller must handle this possibility before dereferencing.
- If a tool reports `MAYBE_NULL`, that is not an assertion that the callee always returns null.

For a method returning **non-null**:

- The callee must ensure every `return` that **completes normally** yields a non-`null` reference.
- The caller may rely on the contract within the scope of the checking system/assumptions.
- If the callee has a `return null;` branch, the checker should flag a **contract violation on the callee side**, not only warn at callers.

### 8.1. A nullable-returning function and caller handling

~~~java
static String findNickname(boolean found) {
    return found ? "An" : null;
}

static String greeting(boolean found) {
    String nickname = findNickname(found);
    return nickname == null ? "Xin chào" : "Xin chào " + nickname;
}
~~~

If `findNickname` is declared `@Nullable`, the caller has the right model to check for null. If the return were mistakenly declared non-null, the annotation would **contradict the implementation**.

### 8.2. Guaranteed on normal returns, not on all paths

~~~java
static String requireNickname(@Nullable String candidate) {
    if (candidate == null) {
        throw new IllegalArgumentException("nickname required");
    }
    return candidate;
}
~~~

On the null path, the method throws an exception; **there is no normal return value**. On the normal return path, `candidate != null`. A CFG checker that handles exceptional edges can prove the non-null return contract.

An appropriate method summary:

~~~text
requireNickname(candidate):
    normal return:
        result == candidate
        result != null
    exceptional return:
        may throw IllegalArgumentException if candidate == null
~~~

Do not require a non-null method **to return under all circumstances**: it may throw exceptions; the return nullness contract applies **only when a normal return occurs**.

### 8.3. Does returning `Optional` solve everything?

~~~java
import java.util.Optional;

static Optional<String> findNickname(String userId) {
    return Optional.empty();
}
~~~

Using `Optional<String>` can represent the absence of a value more explicitly than `@Nullable String`, especially for *lookup* APIs. However:

- **A variable holding an `Optional` can still be `null`** if an implementation violates its contract.
- `Optional.of(null)` throws `NullPointerException`; `Optional.ofNullable(null)` creates an empty one.
- `Optional.get()` when empty can throw `NoSuchElementException`.
- You should not replace every nullable field or parameter with `Optional` without considering API requirements, serialization, performance, and project conventions.

`Optional` is an API design choice, **not a replacement** for complete nullness analysis.

## 9. Expressing nullness on fields: object state and lifecycle

Fields differ from local variables because they live in **objects** or `static` state, and can be read/written by multiple methods and multiple aliases.

~~~java
class Session {
    private @Nullable String token;

    void login(String newToken) {
        token = newToken;
    }

    void logout() {
        token = null;
    }

    @Nullable String token() {
        return token;
    }
}
~~~

The snippet uses the illustrative `@Nullable` annotation; exact imports/scope depend on the annotation library. For the `token` field:

- When a new instance is created, Java initializes reference fields to `null` by default before constructors/initializers run.
- `login` can assign a non-null value if the caller satisfies the `newToken` contract.
- `logout` resets it to null.
- The `token()` method returns nullable because the field can be null.

If `token` were declared non-null while `logout` is still allowed to assign `null`, **the contract would be contradictory**. A checker can detect the invalid assignment.

### 9.1. A non-null field needs an initialization invariant

~~~java
import java.util.Objects;

final class Order {
    private final String id;

    Order(String id) {
        this.id = Objects.requireNonNull(id, "id");
    }

    String id() {
        return id;
    }
}
~~~

The field `id` can be considered **non-null after the constructor completes normally**, because the constructor assigns the result of `requireNonNull`. Yet right after Java allocates the object, **reference fields hold default null** prior to initialization.

Therefore, a field initialization analyzer must understand **constructor phases**, chained constructor calls, field initializers, early publication, and the point at which the object is deemed to have established its invariant. One cannot check every moment between allocation and constructor completion as if the object were already fully initialized.

### 9.2. Fields that are assigned later (*lazy initialization*)

~~~java
class Cache {
    private String data; // initially null per Java

    String data() {
        if (data == null) {
            data = load();
        }
        return data;
    }

    private String load() {
        return "ready";
    }
}
~~~

This snippet demonstrates **lazy initialization**: the `data` field starts as null and is assigned when needed. Annotating the field as non-null right from object creation may **not fit** a checker tracking invariants. Possible approaches include:

- Keeping the field nullable until initialized;
- Dedicated initialization states (e.g., qualifiers/analyses supporting lazy initialization);
- Eager constructor initialization to keep the invariant simple;
- Or a getter using a local snapshot and explicit checks.

Do not assume every library has the same annotation for "nullable before init, non-null after init." Some specialized frameworks distinguish these lifecycle phases/state types.

### 9.3. Checking a field and re-reading it is not always simple

~~~java
class SharedHolder {
    private @Nullable String value;

    int length() {
        if (value != null) {
            return value.length();
        }
        return 0;
    }
}
~~~

If the field can be modified by another thread without proper synchronization, **two reads of `value` may observe different states**. An analyzer that simply applies the condition to every read of the field may miss concurrency issues.

Using a **local snapshot** ensures both uses of the reference operate on the exact same read value:

~~~java
int length() {
    String current = value;
    return current == null ? 0 : current.length();
}
~~~

Here, even if another thread modifies the field after the read, the local `current` still holds the read reference; however, this does not mean all concurrency effects on the **object's state** have been resolved. Ensuring invariants across multiple fields or mutable state requires proper synchronization/ownership design.

## 10. Type-use annotations: nullness of the type itself and type arguments

Traditional annotations attach to declarations (fields, methods, parameters). **Type-use annotations** can attach to **type-use positions**, including generic type arguments or array component types.

Example with JSpecify:

~~~java
import java.util.List;
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class Team {
    List<String> confirmedNames;
    List<@Nullable String> namesWithMissingValues;

    Team(List<String> confirmedNames,
         List<@Nullable String> namesWithMissingValues) {
        this.confirmedNames = confirmedNames;
        this.namesWithMissingValues = namesWithMissingValues;
    }
}
~~~

Conceptual meaning:

- Inside a JSpecify non-null marked scope, `List<String>` represents a **non-null list** whose `String` elements are expected to be non-null at that type use.
- `List<@Nullable String>` represents **list elements that may be null**, even though the `List` reference itself is non-null.
- **`@Nullable List<String>`** (when used with a compatible type-use framework) expresses that **the list reference itself may be null**, which is completely different from **elements** being nullable.

### 10.1. Two levels of nullness are two different meanings

| Conceptual notation | Can the List be null? | Can elements be null? |
|---|---|---|
| `List<String>` in a suitable non-null default scope | No by contract | No by contract |
| `@Nullable List<String>` | Yes | No by contract |
| `List<@Nullable String>` | No by contract | Yes |
| `@Nullable List<@Nullable String>` | Yes | Yes |

This table **is an interpretation within a type-use nullness system with a corresponding non-null default**. Outside a default scope or under another checker, `List<String>` may have unspecified nullness.

Generic cases like type variables, wildcards, method references, generic bounds, and array dimensions have subtle rules defined by the annotation set's specification. Do not guess the meaning of an annotation on a multidimensional array without checking the **exact type-use position** to which the compiler/framework attaches it.

### 10.2. Example reading nullable elements

~~~java
import java.util.List;
import org.jspecify.annotations.Nullable;

static void printNames(List<@Nullable String> names) {
    for (String name : names) {
        if (name == null) {
            System.out.println("<missing>");
        } else {
            System.out.println(name.toUpperCase());
        }
    }
}
~~~

With a checker that understands type-use annotations, `name.toUpperCase()` is valid only inside the branch checked to be non-null. Without a checker, the standard Java compiler still permits code that dereferences null and throws a runtime exception.

**Do not confuse nullable type arguments with a nullable container**: if `names` itself can be null, the enhanced-for loop must also guard against it.

## 11. Default nullness and package/module boundaries

In large codebases, placing `@NonNull` on every type use is verbose. Some ecosystems apply a **default nullness** per package, class, or marked scope—for example, JSpecify `@NullMarked` for applicable type usages within that scope.

An API can be partitioned into zones:

~~~text
New package:
    NullMarked scope -> unannotated applicable reference uses are non-null
    @Nullable used when null is permitted

Legacy package:
    No policy yet -> nullness of unannotated types is unknown
~~~

When the two zones call each other, the checker must decide how to reason about **unannotated code**. Assuming by default that every legacy API is non-null simply because it is called from a marked package can lead to unsound conclusions.

### 11.1. Do not confuse "unannotated" with "non-null"

~~~java
String value = legacyLibrary.find();
~~~

Here:

- If the library API has declared a non-null contract understood by the tool, the caller can rely on that contract.
- If the API has no contract and the tool cannot analyze the body, the result may be `UNKNOWN/MAYBE_NULL` or a platform/unspecified nullness representation depending on the system.
- If the project attaches external annotations (*external annotations*), their version and accuracy must be verified.

Migrating to a non-null default should have a verification strategy, especially at **boundaries with legacy libraries, generated code, reflection, and native code**.

## 12. Contracts and data-flow analysis complement each other

Annotations mainly describe **conditions at API boundaries** or **type uses**. CFG-based data-flow analysis enables reasoning about **values at a specific program point**.

~~~java
static int lengthOrZero(@Nullable String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
~~~

Diagram:

~~~mermaid
flowchart TD
    E["Entry: text MAYBE_NULL"] --> C{"text == null?"}
    C -->|True| N["text NULL -> return 0"]
    C -->|False| Y["text NON_NULL -> text.length()"]
    N --> X["Exit"]
    Y --> X
~~~

At **entry**, the `@Nullable` contract permits null. At `text.length()`, the guard on the false edge proves `text` is non-null, provided no operation can alter this local variable between the guard and the statement.

### 12.1. Join operation at a merge point

~~~java
static String choose(boolean useFirst,
                     String first,
                     @Nullable String second) {
    String selected;
    if (useFirst) {
        selected = first;      // NON_NULL by contract
    } else {
        selected = second;     // MAYBE_NULL
    }
    return selected;
}
~~~

If the method is declared to return non-null inside a marked scope, the checker must warn: the `else` branch may return null.

At the merge point:

\[
OUT_{\mathrm{join}}(selected)
=
NON\_NULL \sqcup MAYBE\_NULL
=
MAYBE\_NULL
\]

Possible fixes include:

- Changing the return contract to nullable if **null is a valid state**;
- Replacing null with a business-appropriate default value;
- Or rejecting null with an intentional exception.

You should not **merely change the annotation** to silence the warning if the implementation does not uphold what is stated.

### 12.2. False positives from losing path precision

~~~java
static int safeLength(@Nullable String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
~~~

A *path-insensitive* tool or one whose CFG ignores early `return` might report "text might be null." If the analysis is sound and sufficiently path-sensitive, it will recognize that the null branch cannot reach the call. This is a case for checking **CFG and conditional-edge transfer**, not hastily deleting `@Nullable`.

## 13. Interprocedural analysis: contracts become method summaries

Consider:

~~~java
static String requireId(@Nullable String id) {
    if (id == null) {
        throw new IllegalArgumentException("id required");
    }
    return id;
}

static int consume(@Nullable String raw) {
    String id = requireId(raw);
    return id.length();
}
~~~

If analysis only inspects the body of `consume`, the result of `requireId(raw)` might be treated as unknown. However, interprocedural analysis or a supported summary can record:

~~~text
requireId:
    PARAM id: MAYBE_NULL allowed
    NORMAL RETURN: result NON_NULL, result == id
    EXCEPTION: may throw when id == null
~~~

As a result, when the call returns normally, `id.length()` is null-safe. **The exceptional condition does not invalidate the non-null return contract.**

Sources of summaries can include:

- Analyzed actual method bodies;
- Recognized annotations;
- Library model files;
- Contracts inferred from code/bytecode;
- Manual summaries used in a specialized verification framework.

**Trustworthiness depends on the source.** If a library annotation is wrong, the analysis may treat a result as non-null while runtime returns null.

### 13.1. Caller and callee have different obligations

| Position | Caller responsibility | Callee responsibility |
|---|---|---|
| Non-null parameter | Do not pass null per contract | May rely on precondition if environment guarantees it |
| Nullable parameter | Allowed to pass null | Must handle all cases permitted by the contract |
| Non-null return | Can treat as non-null if contract is trustworthy | Must not return null on any normal return |
| Nullable return | Must guard/handle before dereference | May return null; must not falsely advertise non-null |
| Non-null field | Methods mutating the object must preserve invariant | Initialize, update, and publish state properly |
| Nullable field | Readers must handle missing state | Writers may assign null per contract |

Do not turn this table into "automatic runtime procedures": these are **contract obligations**, dependent on how checkers and validation mechanisms are applied.

## 14. Overriding and the substitution principle

Nullness annotations must also remain consistent when a subclass **overrides** a superclass or interface method. Conceptually, **a subclass must not demand more from callers and must not promise less about results** than the base contract.

### 14.1. Parameters: do not arbitrarily tighten

Suppose an interface permits callers to pass `null`:

~~~java
import org.jspecify.annotations.Nullable;

interface NameFormatter {
    String format(@Nullable String input);
}
~~~

An implementation **should not** override it with a method accepting only non-null, because callers were allowed by the interface to pass null:

~~~java
// Illustrating a nullness contract violation:
class StrictFormatter implements NameFormatter {
    @Override
    public String format(String input) { // suppose String is NON_NULL
        return input.toUpperCase();
    }
}
~~~

If code calls through `NameFormatter` with `null`, the implementation violates the committed precondition. A proper nullness checker should flag the incompatible override according to the active policy/defaults.

Conversely, if the base contract requires non-null input, an implementation may **also accept null** while keeping all remaining guarantees.

### 14.2. Return values: do not arbitrarily loosen

~~~java
interface TokenProvider {
    String token(); // suppose NON_NULL by scope
}
~~~

A subclass overriding `token()` that may return `null` breaks the contract, since callers rely on the interface's non-null return.

Conversely, if the interface returns nullable, an implementation may **guarantee stronger non-null**, since callers lose no rights.

Table:

| Base contract | Override permitted by substitution principle | Dangerous override |
|---|---|---|
| **Nullable** param | Still accepts nullable | Accepts only non-null |
| **Non-null** param | Accepts non-null, or broader | Adds an improper precondition |
| **Nullable** return | Nullable, or guarantees non-null | Promises otherwise without fulfilling |
| **Non-null** return | Non-null | May return null |

This is **behavioral subtyping**. Whether a specific checker supports nullness override verification and how default type-use rules apply depend on the framework.

## 15. Standalone Java example: descriptive annotations and runtime checks

To practice **without external libraries**, the following example defines two annotations purely as **illustrative metadata**. They are **not JSpecify, JetBrains, or Checker Framework**, and are not automatically interpreted by the standard compiler under nullness rules.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Objects;

public class NullabilityContractDemo {
    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.CLASS)
    public @interface Nullable {}

    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.CLASS)
    public @interface NonNull {}

    static final class Account {
        private final @NonNull String id;
        private @Nullable String nickname;

        Account(@NonNull String id) {
            this.id = Objects.requireNonNull(id, "id");
        }

        @NonNull String displayName() {
            String current = nickname;
            return current == null ? id : current;
        }

        @Nullable String nickname() {
            return nickname;
        }

        void rename(@Nullable String newNickname) {
            this.nickname = newNickname;
        }
    }

    static int lengthOrZero(@Nullable String text) {
        if (text == null) {
            return 0;
        }
        return text.length();
    }

    public static void main(String[] args) {
        Account account = new Account("user-1");

        System.out.println(account.displayName());
        System.out.println(lengthOrZero(null));

        account.rename("An");
        System.out.println(account.displayName());

        try {
            new Account(null);
        } catch (NullPointerException ex) {
            System.out.println("Runtime guard rejected null id");
        }
    }
}
~~~

Run with JDK 11+:

~~~bash
javac NullabilityContractDemo.java
java NullabilityContractDemo
~~~

Expected output:

~~~text
user-1
0
An
Runtime guard rejected null id
~~~

### 15.1. Lessons from the example

- Custom `@Nullable`/`@NonNull` annotations **do not alter** runtime behavior on their own.
- `Objects.requireNonNull(id, "id")` is the call that **actually rejects null** in the constructor.
- The `nickname` field can be null, so the getter returns nullable and `displayName` uses a guard.
- The `lengthOrZero` method **accepts null** and eliminates the hazard before dereferencing.
- If a checker **does not know the semantics of the two custom annotations**, it has no common basis to rely on them as contracts. In real projects, use an annotation set/framework supported by your tools.

**Do not treat successfully compiling/running a few inputs as proof that all code is safe.** This example illustrates annotation obligations and runtime checks, not verification of all call paths.

## 16. Do not equate nullness with other properties

A **non-null** variable can still be business-invalid or cause other errors.

~~~java
String name = "";        // NON_NULL, yet may be invalid
int number = Integer.parseInt(name); // NumberFormatException
~~~

A **non-null** list can be empty, and `get(0)` can throw `IndexOutOfBoundsException`. A non-null file handle can already be closed. A non-null SQL string can still contain untrusted data causing SQL injection.

### 16.1. Nullness is not a security sanitizer

~~~java
String name = input == null ? "" : input;
String sql =
    "SELECT id FROM users WHERE name = '" + name + "'";
statement.executeQuery(sql);
~~~

The null guard only makes `name` non-null after the conditional expression. It **does not neutralize SQL syntax** inside `input`. A nullness analyzer may be completely satisfied while **taint analysis** still warns of SQL injection risk.

Appropriate handling for values in SQL is typically `PreparedStatement` with placeholders and parameter binding:

~~~java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, name);
    try (var rows = ps.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getLong(1));
        }
    }
}
~~~

Nullness, taint, resource analysis, and bounds analysis track **different properties** of a program. A non-null contract **does not prove safety against all errors**.

## 17. Incorrect or missing contracts can cause false positives and false negatives

An illustrative warning:

~~~text
POSSIBLE_NULL_DEREFERENCE
Location: UserController.java:42
Expression: profile.nickname().length()
Reason:
    UserProfile.nickname() returns @Nullable String
    Return value is dereferenced without null guard
~~~

Interpret the finding using these questions:

1. **Right symbol?** Which overload/override and class does `nickname()` resolve to?
2. **Right contract?** Which package was the annotation imported from? Does a scope's non-null default affect it?
3. **Right control path?** Was there a preceding guard guaranteeing a non-null return? Does the guard check **the exact value of this call** or a separate call?
4. **Can the field change?** Are two consecutive calls to `nickname()` guaranteed to return the same value, especially with mutable fields?
5. **Is the library adequately modeled?** Are dependencies/classpath and annotation metadata available?
6. **Are suppressions or external annotations altering the outcome?**
7. **Has the contract been verified at the callee?** A library `@NonNull` is not necessarily enforced at runtime.

### 17.1. Typical false positive

~~~java
static int length(@Nullable String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
~~~

If a checker still reports that `name.length()` may be null because it fails to understand the guard/early return, that may be a **path-analysis false positive**, not proof that the annotation is wrong.

Another case: a library genuinely always returns non-null but lacks a contract in the model. The tool may assign `MAYBE_NULL` to the result, leading to redundant warnings. This can be addressed with accurate contracts/external annotations, verified against the implementation and version.

### 17.2. Typical false negative

~~~java
@NonNull String broken(boolean fail) {
    return fail ? null : "ready";
}
~~~

If a tool blindly trusts the `@NonNull` promise without checking the implementation, callers may be falsely deemed safe. This is a source of **false negatives due to an inaccurate contract**. Similarly, a mutable field annotated non-null that has a `null` write path through another alias can cause the analysis to miss bugs if heap effects are not modeled.

**The soundness of a conclusion is valid only within the scope of the stated model and assumptions**, including the assumption that library contracts are accurate.

## 18. Common annotation design mistakes

| Situation | Mistake | Fix / approach |
|---|---|---|
| A method can return `null` when not found | Marking return non-null to silence warnings | Declare nullable or change API to an explicit result |
| Parameter is nullable yet dereferenced immediately | Thinking the annotation guards it automatically | Add a guard, intentional throw, or fallback |
| Field assigned after constructor | Declaring non-null without accounting for initialization phase | Use an initialization checker, nullable/lazy state, or eager init |
| Non-null list has nullable elements | Annotating only container nullness | Express `List<@Nullable T>` if checker supports it |
| Non-null default scope calls legacy API | Trusting every unannotated return is non-null | Review library boundaries; configure external contracts |
| Override tightens nullable param to non-null | Breaking substitutability | Honor the interface's precondition |
| Override changes non-null return to nullable | Breaking postcondition | Keep return non-null or revise the base contract |
| Writing a contract and thinking runtime enforces it | Skipping input validation | Add runtime checks at necessary boundaries |
| Calling a mutable getter twice | Assuming the first check protects the second call | Use a local snapshot; consider concurrency/state |
| Wrong annotation package | Tool doesn't understand or interprets differently | Standardize annotation set and correct imports |
| Scanning bytecode missing annotation metadata | Values treated as unspecified | Verify retention, dependencies, and engine |

## 19. Rollout strategy in a Java project

A multi-module project often mixes new code, legacy libraries, and generated code. To adopt nullness contracts under control:

1. **Choose one primary nullness system** supported by your static checker/IDE; document package imports and default policies.
2. **Prioritize public APIs and system boundaries**: inputs from controllers, repositories/DAOs, DTOs, service interfaces, and library adapters.
3. **Define null semantics**: is null a valid state (not found/logged out) or a programming error to reject?
4. **Annotate all three positions accurately**: parameter, field, return. For generics, consider both container and element nullness.
5. **Check implementations and overrides**: returns must satisfy postconditions; post-constructor field invariants must be consistent; subclasses must not break contracts.
6. **Add runtime validation where needed** at public boundaries, especially for untrusted data or callers without the same checker.
7. **Run the nullness analyzer in the build and IDE**, analyzing with the right JDK, dependencies, annotation processors, and classpath.
8. **Triage warnings**: real contract bug, missing annotation, missing model, precision-losing branch, or caller misusing the API.
9. **Migrate incrementally and measure regressions**, rather than slapping `@NonNull` everywhere to reduce findings before inspecting real null-return paths.
10. **Record verification limits** in CI reports, especially when only some modules or packages enforce the policy.

### 19.1. IDE: early feedback, yet environment-dependent

The IDE may show:

~~~text
Passing nullable argument to non-null parameter
Possible null dereference
Returning nullable value from non-null method
Assignment of nullable expression to non-null field
~~~

However, while code is still being edited, the IDE may lack complete compiler, annotation processor, or framework model information. When IDE and CI results differ, compare **classpath, JDK, plugin versions, and nullness configuration** before concluding a rule is wrong.

### 19.2. Build/CI: do not treat "0 findings" as a universal proof

A good CI report should state:

~~~text
Nullness analysis: COMPLETED
Scope: Java source/classes in analyzed modules
Annotation policy: selected framework and defaults
Findings: 0 new violations
Exclusions/baseline: recorded separately
Unsupported libraries/paths: recorded separately
Proof of overall safety: NOT CLAIMED
~~~

**Zero warnings** only shows no findings under the configured ruleset/model and applied filters. A program can still have nullness bugs in unanalyzed code, reflection/native calls, inaccurate library contracts, or unmodeled paths.

### 19.3. Reading warnings at source and bytecode levels

In source code, annotations attach to AST/type uses alongside readable variable names. On bytecode, tools read descriptors, field/method signatures, type-annotation metadata, and control/call instructions; they may need to reconstruct local variable info, recognize null checks, and map back to source lines.

If an annotation is not retained in the class file (e.g., `SOURCE` retention only), a binary-only tool may not see it. Conversely, if metadata is present but the tool does not support the **semantics** of that annotation set, it cannot infer nullness accurately either.

## 20. Practice exercises

### Exercise 1 — Responsibility of a nullable parameter

~~~java
static int count(@Nullable String value) {
    return value.length();
}
~~~

**Question:** What does the contract allow the caller to do? What is wrong in the method body? Give two fixes with different business semantics.

### Exercise 2 — Does the return violate the contract?

~~~java
static String find(boolean exists) {
    return exists ? "item" : null;
}
~~~

**Question:** If the return is declared non-null by package policy, what is violated? If changed to a nullable return, what obligation does the caller have?

### Exercise 3 — Fields and initialization

~~~java
final class Config {
    private String endpoint;

    String endpoint() {
        return endpoint;
    }
}
~~~

**Question:** Why can a reference field initially be null? Is marking the field non-null enough to guarantee a non-null getter? Propose an improved design.

### Exercise 4 — Container or element?

In a non-null default type-use scope, distinguish:

~~~java
List<String> a;
List<@Nullable String> b;
@Nullable List<String> c;
~~~

**Question:** Which expressions may hold a null container? Which lists permit null elements? In `for (String s : b)`, where is a check needed?

### Exercise 5 — Guards along control flow

~~~java
static void print(@Nullable String s) {
    if (s == null) {
        return;
    }
    System.out.println(s.toUpperCase());
}
~~~

**Question:** What nullness state does `s` have at entry and right before `toUpperCase()`? Why does the annotation not contradict dereferencing in the final branch?

### Exercise 6 — Overriding

~~~java
interface Formatter {
    String apply(@Nullable String text);
}
~~~

**Question:** Can a subclass require `text` to be non-null when overriding? Can it return null on a normal return if the interface's return contract is non-null?

### Exercise 7 — Reading a field twice

~~~java
private @Nullable String token;

int tokenLength() {
    if (token != null) {
        return token.length();
    }
    return 0;
}
~~~

**Question:** Why may reading a field twice require caution? Rewrite using a local snapshot.

### Exercise 8 — Annotations and runtime

Define a custom annotation:

~~~java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.CLASS)
@interface NonNull {}
~~~

Then place `@NonNull` on a method parameter.

**Question:** Does the standard Java compiler automatically generate a runtime check before calling the method? What must be added to enforce it?

### Exercise 9 — Nullness and SQL injection

~~~java
String name = raw == null ? "" : raw;
String sql = "SELECT * FROM users WHERE name = '" + name + "'";
st.executeQuery(sql);
~~~

**Question:** What issue did the null check address? Why is it insufficient to address SQL injection risk?

### Exercise 10 — Triaging a warning

A scanner reports **possible null dereference** at `user.name().length()`. `name()` is declared non-null in a library, yet a bug causes it to return `null` on certain inputs.

**Question:** If the scanner blindly trusts the library's contract, what mistake can it make? Where must we inspect and fix?

### Exercise 11 — Null-marked scope meets legacy library

Class `Service` resides in a non-null default scope and calls `LegacyApi.fetch()`, which lacks nullness annotations and whose body cannot be read. It then immediately dereferences the result.

**Question:** Can the return be considered non-null solely because the caller is in a non-null scope? How should this boundary be handled?

### Exercise 12 — Distinguishing three conclusion levels

CI shows:

~~~text
Nullness checker: completed
New findings: 0
Suppressed findings: 7
Legacy module: excluded
~~~

**Question:** Can one claim "the entire application is proved never to have a NullPointerException"? Write an accurate reporting statement.

### Suggested answers

1. The caller **is permitted to pass null**. The callee dereferences directly and can throw `NullPointerException`. We can (a) return a default value when null; (b) actively reject null with an exception matching the contract/design if null is invalid.
2. The `exists == false` branch returns `null`, violating non-null return. If the return is nullable, the caller must guard/handle or take appropriate measures before dereferencing.
3. Java reference fields default to `null` before initialization. Adding an annotation alone does not initialize them. Pass `endpoint` into the constructor, use `Objects.requireNonNull`, and assign it to `final String endpoint`.
4. `a` has non-null container, non-null elements; `b` has non-null container with possibly null elements; `c` has possibly null container with elements disallowed from being null by contract. When iterating `b`, guard **each `s`** before dereferencing.
5. At entry it is `MAYBE_NULL` by contract; after the `s == null` branch executes `return`, at `toUpperCase()` it is `NON_NULL`. The annotation describes **input possibilities**, while the CFG rules out the null branch at the use site.
6. It must not tighten the parameter to accept only non-null when the interface allows null. If the return contract is non-null, the override must also not return null on normal returns.
7. A mutable field can change between two reads if concurrency or other modeled effects exist. Use `String current = token; return current == null ? 0 : current.length();`. If consistency across multiple fields is required, appropriate synchronization/ownership is needed.
8. **No**. A custom annotation does not cause the Java compiler or JVM to enforce it. You need a checker/plugin supporting the semantics, hand-written runtime guards, code generation, or a framework with its own enforcement mechanism.
9. The guard ensures `name` is non-null, but does not sanitize dangerous SQL data inside `raw`. Parameterize the query with `PreparedStatement` instead of concatenating untrusted values into SQL.
10. A **false negative** can occur because the checker trusts an inaccurate annotation. Inspect source/bytecode, library version, and return paths; fix the implementation, update the contract, or add a boundary guard when the library cannot yet be trusted.
11. **No**. The caller's non-null default does not automatically assign non-null semantics to all legacy APIs. Verify documentation/implementation, use appropriate external annotations, or check for null at the boundary.
12. **No**. Accurate statement: "Nullness checker completed on the analyzed modules; no new findings under the configuration; 7 suppressed findings remain and the legacy module was not scanned; overall application safety proof is not claimed."

## 21. Checklist before relying on a nullness annotation

When encountering `@Nullable` or `@NonNull` in a code review, confirm:

1. **Which package import?** Same name does not guarantee same semantics.
2. **Which type-use position is annotated?** Parameter, return, field, list, type argument, array component?
3. **What is the scope default?** Null-marked, unmarked, or another framework?
4. **What are caller vs. callee responsibilities?** Argument precondition or return postcondition?
5. **Does the implementation uphold the contract?** All return paths, constructors, field writes, and overrides?
6. **Does the guard protect the exact value used?** Local variables, mutable fields, repeated getter calls, exceptional paths?
7. **Do generics preserve the right nullability levels?** Container differs from elements.
8. **Does the checker understand the annotation?** Version, classpath, annotation processor, source/bytecode retention?
9. **Are separate runtime checks needed?** Public boundaries, external data, code without the same nullness checker?
10. **Is the conclusion scoped accurately?** Nullness is only one property; it does not replace taint, bounds, resource, or business correctness.

## 22. Key takeaways

- A **nullable parameter** is permission for the **caller** and a handling obligation for the **callee**; a **non-null parameter** requires the caller to satisfy the precondition.
- A **non-null return** is a promise by the **callee on every normal return**; a **nullable return** forces the caller to account for possible null.
- **Field nullness** involves **initialization, object invariants, updates through aliases, and mutable/concurrent state**, not merely a method signature.
- Nullability annotations in Java **do not share a single universal name or enforced semantics**. You must identify the annotation set, default scope, and active checker.
- **Type-use annotations** distinguish nullability of **containers and type arguments**; `List<@Nullable String>` differs from `@Nullable List<String>`.
- **CFG, branch refinement, joins, method summaries, and alias analysis** determine inferred nullness at each program point beyond merely reading annotations.
- **Overrides must respect the base contract**; an implementation must not demand more strictly from callers or deliver weaker returns.
- **Zero nullness warnings do not prove complete application safety.** Check scope, assumptions, suppressions, and unmodeled libraries.

The pivotal question when reviewing a dereference is: **"Is this value *promised* non-null by some contract, or has it been *proved* non-null on every path to this location—and are that contract and proof actually trustworthy?"**
