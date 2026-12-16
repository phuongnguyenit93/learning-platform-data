# False Positives Caused by Missing Types, Contracts, or Library Models

A Java static analysis tool may warn that `result.length()` causes a `NullPointerException`, even when the developer knows `result` is produced by an API that always returns a non-`null` string. That warning **may be a false positive** if the tool cannot see type information, does not understand the API's contract, or lacks a corresponding library behavior model. Yet there are also cases where the warning is completely **true** because the contract was merely an assumption, the API has a different overload, or the actual library does not behave the way the author imagined.

To handle this properly, do not stop at saying "the tool isn't smart enough." You must identify **which link of information is missing**: does the analyzer not know *which exact method is being called*, not know *what the method promises*, or know the signature without knowing *what effects the method body has*? Those three gaps are related, yet each requires a different fix.

This topic belongs to the **False Positives and Negatives** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The lesson focuses on static analysis of Java source code and bytecode, control flow, nullability, taint, heap/aliasing, false positive and false negative potential, and verification workflows when using tools in IDEs, builds, and CI.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **missing type information and call resolution**, **missing API contracts**, and **missing or incorrect library models**.
2. Explain why an unknown call may be conservatively approximated as `MAYBE_NULL`, `UNKNOWN`, or "may mutate the heap."
3. Prove via concrete paths when an NPE or taint warning is a **false positive**, instead of relying solely on intuition.
4. Recognize **false negatives** arising when a tool makes overly optimistic assumptions about returns, side effects, sanitizers, or virtual call targets.
5. Distinguish **type declarations**, **annotations**, **preconditions**, **postconditions**, **effect summaries**, and actual library behavior.
6. Analyze examples involving `Objects.requireNonNullElse`, `Optional`, `String.valueOf` overloads, third-party libraries, and dynamic dispatch.
7. Establish a workflow to fix at the right layer: classpath/type resolution, annotations/contracts, library models, rule configuration, or actual buggy code.
8. Reproduce and govern false positives with regression cases, version metadata, and appropriate quality gates.

## 2. False Positive Is an Evidence-Based Conclusion, Not a Feeling

Suppose a rule warns "receiver may be `null` at the call `s.length()`."

- **True positive (TP):** There is a valid execution path reaching `length()` with `s == null` within the program scope under consideration.
- **False positive (FP):** The rule issues a warning, yet there is **no** valid execution path causing that exact error condition under the specified contract and environment.
- **False negative (FN):** A real defect of the checked type/target exists, yet the tool fails to warn.
- **Unverified (unknown):** Insufficient evidence to confirm TP or FP. An ambiguous library call or a timed-out path typically falls into this group.

A warning that is hard to reproduce **is not automatically an FP**. A defect may appear only on rare data, exception branches, a specific library version, or an uncommon event ordering.

### 2.1. A Warning Can Be True in the Approximation yet False for the Real Program

In conservative abstract analysis, the state set inferred by the tool is typically a **superset** of real states:

\[
\operatorname{Reachable}_{\text{concrete}}(p)
\subseteq
\gamma(\operatorname{State}_{\text{abstract}}(p)).
\]

If an `UNKNOWN` region is interpreted as "may be `null`", the analyzer may fail to prove safety and warn redundantly. That is **the cost of retaining possibilities that cannot yet be ruled out**, not proof that runtime actually returns `null`.

Conversely, if the tool arbitrarily treats the result of an unknown call as `NON_NULL` to reduce warnings, it can miss a real error path. **Fewer warnings do not equal higher correctness.**

### 2.2. Two Levels of Claims

| What We Know | Accurate Statement | Must Not Infer |
| --- | --- | --- |
| Analyzer has `MAYBE_NULL` at use site | "The model has not ruled out the possibility of null." | "An input definitely triggers NPE." |
| API documentation specifies non-null return | "By contract, the result is non-null if preconditions hold." | "Every implementation/version obeys the contract." |
| Tested with 10 inputs and no NPE occurred | "Not reproduced with those 10 inputs." | "No NPE path exists." |
| Witness exists with valid input and environment | "A real error path exists within the verified scope." | "The call always fails." |
| Library lacks source/bytecode to analyze | "Necessary model/behavior is missing." | "The library is safe or has no side effects." |

## 3. Three Core Gaps and the Boundaries Between Them

A call can be described across three layers:

```text
1. TYPE / RESOLUTION
   what type is the receiver?
   which overload is called?
   which runtime implementations can receive the call?

2. CONTRACT
   what must the caller guarantee?
   what does the callee promise regarding results, exceptions, nullability?
   which side effects are permitted?

3. LIBRARY MODEL / IMPLEMENTATION SEMANTICS
   what does the callee/constructor actually do?
   which parameters does the return depend on?
   which sources, sinks, sanitizers, side effects, heap, or exceptional paths exist?
```

### 3.1. Quick Diagnostic Table

| Gap Type | Common Symptoms | Potential Consequence | Investigation Direction |
| --- | --- | --- | --- |
| **Missing type information** | Unresolved symbols, missing classes, unknown receiver, undetermined overload | Spurious call targets, loss of type/nullability relations | Check source sets, classpath, bytecode/JDK target, generics, build |
| **Missing contract** | Tool sees method but lacks precondition/postcondition | Return value treated as `MAYBE_NULL`; exception branches unclear | Javadoc, annotations, API specification, caller obligations |
| **Missing library model** | Tool has signature but cannot track return, taint, or heap effects | Redundant warnings or missed interprocedural paths | Library summaries, body/bytecode, model packs, source/sink/propagators |
| **Incorrect or outdated model** | Same API has different behavior in an updated version | Both FPs and FNs, sometimes unsound guarantees | Cross-check JAR/JDK version against actual summary |
| **Wrong configuration/scope** | Class present at compile time but absent when analyzer runs | Call downgraded to unknown, missing data paths | Verify target, dependency scopes, exclusions, timeouts |

Do not treat the rows as completely independent causes. For example, **missing classpath** prevents resolving the exact type; from there, the analyzer cannot pick the **right contract** or **right model** for the method. Fixing the classpath can restore all three layers.

```mermaid
flowchart TD
    A["A seemingly redundant warning"] --> B{"Types and call targets resolved accurately?"}
    B -->|"No"| C["Check classpath, overloads, dispatch, JDK"]
    B -->|"Yes"| D{"Reliable API contract available?"}
    D -->|"No"| E["Check pre/postconditions, annotations, exceptions"]
    D -->|"Yes"| F{"Analyzer applies accurate library model?"}
    F -->|"No / unclear"| G["Check summary, taint, heap effects, version"]
    F -->|"Yes"| H["Examine path/aliasing and runtime evidence"]
    C --> I["Re-analyze with verified information"]
    E --> I
    G --> I
    H --> I
    I --> J{"Real error path exists?"}
    J -->|"Yes"| K["Fix the real bug"]
    J -->|"No and proven"| L["FP: fix model/rule or narrow suppression"]
    J -->|"Unknown"| M["Keep status as needs verification"]
```

## 4. Missing Type Information: Not Knowing Exactly Which API Is Called

Java has a static type system, yet an analyzer does not necessarily receive all the information a compiler has. Analysis may lack JARs, use the wrong JDK target, miss generated classes, fail to resolve generic signatures, or fail to narrow down all implementations of a virtual call.

### 4.1. Signature and Call Targets Determine Interpretation

```java
static void send(Formatter formatter, String input) {
    String result = formatter.format(input);
    consume(result);
}
```

From the illustrative signature alone:

```java
interface Formatter {
    String format(String value);
}
```

we do not know whether `format` returns `null`, mutates fields, or returns the input unchanged. If runtime has multiple implementations:

```java
final class SafeFormatter implements Formatter {
    @Override
    public String format(String value) {
        return value == null ? "" : value.strip();
    }
}

final class NullableFormatter implements Formatter {
    @Override
    public String format(String value) {
        return null;
    }
}
```

proving `result != null` depends on **which call targets can actually occur**. If callers always construct `new SafeFormatter()`, a sufficiently precise type-resolution/points-to analysis can rule out `NullableFormatter`; if callers receive arbitrary implementations from plugins, **you must not rule out** a nullable target solely because the interface is named "Formatter."

### 4.2. Missing Classpath Can Produce Redundant Warnings

Suppose a dependency contains the only `Formatter` implementation called at runtime, yet the analyzer lacks that bytecode/summary:

```text
Runtime:
    caller -> SafeFormatter.format -> non-null String

Analyzer (dependency unresolved):
    caller -> unknown Formatter.format -> MAYBE_NULL
    result.length() -> possible NPE
```

If it is proven that the application only ever has `SafeFormatter` on all relevant paths and that the API returns non-null, the NPE finding can be an FP. Before concluding, inspect injection frameworks, reflection, alternate implementations, and production packaging.

### 4.3. Overload Resolution: An Easily Misunderstood Example

```java
static String fromCharArray(char[] chars) {
    // When chars == null, the char[] overload does not return "null":
    return String.valueOf(chars);
}

static String fromObject(char[] chars) {
    // Casting selects the Object overload.
    return String.valueOf((Object) chars);
}
```

With `chars == null`:

- `String.valueOf(char[])` selects the **char array overload**; it can throw `NullPointerException` when attempting to read the array.
- `String.valueOf(Object)` selects the **Object overload**; by API contract, for a `null` reference it returns the non-null string `"null"`.

An analysis relying on the method name **`valueOf`** without resolving overloads can warn falsely or miss defects. **Parameter type information at the call site** is what determines selection.

### 4.4. Boxing and Unboxing Change Error Locations

```java
static int toPrimitive(Integer count) {
    return count; // Unboxing can NPE if count == null.
}

static Integer keepWrapper(Integer count) {
    return count; // No unboxing; may return null.
}
```

`int` cannot represent `null`, yet converting a nullable `Integer` to `int` can still trigger an NPE. If an analyzer does not see the unboxing operation in source/bytecode, using the primitive return type to claim "no NPE" for the whole call is wrong.

### 4.5. Generics, Type Erasure, and Nullability

`List<String>` describes the **element type under Java's type system**; it does not by default assert every element is non-null. Java allows:

```java
java.util.List<String> names = new java.util.ArrayList<>();
names.add(null); // The standard Java type system does not forbid this.
```

Similarly, generic signatures may be erased in bytecode and the analyzer must reconstruct type relationships from remaining metadata. Missing generic information can widen the target set, yet **accurately recovering generics is still insufficient to infer non-null** without corresponding annotations/contracts.

### 4.6. Which Kind of Type Information Is Actually Missing?

| Type Information | Example | Risk When Missing |
| --- | --- | --- |
| Static receiver type | Which implementation is `service`? | Widens call graph, merges returns |
| Parameter/overload type | `String.valueOf(char[])` or `valueOf(Object)`? | Misinterprets null behavior |
| Return type | `int`, `Integer`, `String` | Loses unboxing NPE relationships |
| Generic signature | `Optional<String>`, `List<String>` | Loses precision on data and call targets |
| Possible runtime types | Proxy, subclass, `ServiceLoader` | Unknown actual callee |
| Classpath/module metadata | Dependencies, JDK, generated implementations | Unresolved symbols, mismatched models |

## 5. Missing API Contracts: Knowing the Method Without Knowing What It Guarantees

A method may have a clear signature, yet to interpret data flow accurately, the analyzer also needs its **contract**:

- **Precondition:** What the caller must guarantee for the call to be valid.
- **Normal-path postcondition:** Return value and state after normal completion.
- **Exceptional postcondition:** When throwing an exception, what effects may have occurred?
- **Frame/effect condition:** Which heap regions/resources may be modified?
- **Nullability:** Are parameters/returns/fields permitted to be `null`?
- **Relation:** How does the return depend on arguments/receiver?

Do not equate a **signature** with a **contract**. `String normalize(String)` does not itself state that it returns non-null, whereas an explicit contract may specify "on all normal return paths, the result is non-null."

### 5.1. Example: `Objects.requireNonNullElse`

```java
static int safeLength(String input) {
    String normalized = java.util.Objects
            .requireNonNullElse(input, "guest");
    return normalized.length();
}
```

By the Java API contract for `Objects.requireNonNullElse`, if the first argument is non-null it returns it; if null it returns the fallback which **must be non-null**; if both are null it throws `NullPointerException`. In the snippet above, the fallback is the non-null literal `"guest"`.

On the normal completion path, the invariant is:

\[
normalized \neq null.
\]

An analyzer with an accurate model can infer that `normalized.length()` cannot throw an NPE due to a null receiver. An analyzer that only knows `requireNonNullElse` returns type `String` without postconditions may assign `normalized = MAYBE_NULL` and warn redundantly.

**Distinguish FPs from other possible errors:** this example proves the nullability property at `length()`; it does not prove the method always completes or that every line in the system is safe.

### 5.2. State Table for `requireNonNullElse`

| `input` | `defaultObj` | API Result |
| --- | --- | --- |
| Non-null | Anything, including null | Returns non-null `input` |
| Null | Non-null | Returns non-null `defaultObj` |
| Null | Null | Throws `NullPointerException`, no normal return |

**Distinguishing normal vs. exceptional returns** is what enables the analyzer to conclude accurately. Do not construct an inaccurate summary like "always returns fallback string" or "never throws exceptions" for all inputs.

### 5.3. Example: `Objects.requireNonNull` in the CFG

```java
static int afterGuard(String name) {
    java.util.Objects.requireNonNull(name, "name");
    return name.length();
}
```

Crucial semantics:

```text
If name == null:
    requireNonNull throws NPE -> does not reach length()

If name != null:
    requireNonNull returns normally -> name != null
    length() is safe with respect to null receiver
```

An analyzer lacking an **exception-aware contract** may merge the null path into the program point after the call and warn on `name.length()`. That is an FP if it is proven there is no normal path reaching `length()` when `name` is null.

```mermaid
flowchart TD
    A["name has unknown nullability"] --> B["Objects.requireNonNull(name)"]
    B -->|"name == null"| C["NPE, exceptional path"]
    B -->|"name != null"| D["Normal path: NON_NULL"]
    D --> E["name.length(): no NPE from receiver"]
```

### 5.4. `Optional` and Non-Null Contracts on Normal Returns

```java
static int optionalLength(String input) {
    String value = java.util.Optional.ofNullable(input)
            .orElse("anonymous");
    return value.length();
}
```

`Optional.ofNullable(input)` returns an empty `Optional` when input is null; `orElse("anonymous")` returns the contained value or the non-null fallback. Because the fallback is a literal, `value` is non-null on the return path in this example.

However:

```java
static String maybeNull(String input, String fallback) {
    return java.util.Optional.ofNullable(input).orElse(fallback);
}
```

if both `input` and `fallback` are null, the result can be null. Therefore, **never declare a blanket model claiming `Optional.orElse` always returns non-null**. The postcondition depends on the **argument and the Optional state**.

### 5.5. Annotations Are Valuable Only When Understood and Enforced

```java
// Illustrative notation: annotation defined by a specific tool/framework.
@NonNull
String loadLabel(String key);
```

The token `@NonNull` is not a universal runtime enforcement mechanism in Java. Different tools interpret annotations within their own ecosystems; similarly named annotations can still differ on:

- Whether they apply to **parameters, returns, fields, or type uses**;
- Whether they express preconditions or postconditions;
- Whether they are checked by the compiler, IDE, or analyzer;
- Whether they cover calls through compiled libraries;
- Whether they apply to all overrides and implementations.

If an annotation claims "returns non-null" yet the library actually returns null sometimes, **blindly trusting the annotation** can cause FNs. If the analyzer ignores a trustworthy annotation and treats the return as `MAYBE_NULL`, it can report FPs. To use annotations as evidence, verify **their definition, origin, version, caller/callee compliance, and contract enforcement**.

### 5.6. Interface Contracts Do Not Replace Implementation Checks

```java
interface LabelProvider {
    // Assumes a verified contract: returns non-null.
    String label();
}
```

If an implementation violates the contract and returns null, the application can still NPE. An **assume–guarantee** analyzer can rely on pre/postconditions, yet results are valid only when:

1. Implementations are **proven compliant** or reasonably trusted under policy;
2. All runtime call targets within scope are covered;
3. Calling code does not violate preconditions;
4. Runtime dependencies and artifacts match the verified contract revision.

**Missing evidence of implementations should not be papered over by arbitrarily adding `@NonNull`.** That can turn an FP into an FN.

## 6. Missing Library Models: Right Signature, Missing Behavioral Semantics

A **library model** or **method summary** supplies the information an analyzer needs to reason across a call without necessarily analyzing the entire library body. A model can describe:

```text
input constraints
normal return value/nullability
exceptional exit
relation: return derived from parameter X
heap effects: may-write fields reachable from parameter Y
alias relation: return may-alias receiver or input
resource behavior: opens/closes/transfers ownership
taint source / propagation / sanitizer / sink
```

Lacking one of these can cause redundant warnings or missed bugs depending on how unknown calls are handled.

### 6.1. Example: Library Formatter Returning Non-Null

Suppose an external library has the implementation:

```java
// Illustrative assumed and verified library body.
final class KnownFormatter {
    String normalize(String input) {
        return input == null ? "" : input.strip();
    }
}
```

Application code:

```java
static int size(KnownFormatter formatter, String value) {
    String result = formatter.normalize(value);
    return result.length();
}
```

When `formatter != null` and `normalize` completes normally, the illustrative body guarantees `result != null`. If the analyzer only sees the signature `String normalize(String)` and treats the return as unknown, it may warn on `result.length()`.

**Yet two distinct errors must be separated:**

- `formatter == null` can cause an NPE at **`formatter.normalize(value)`**;
- `result == null` concerns **`result.length()`**.

You cannot conclude the entire `size` method is NPE-free just because `normalize` has a non-null postcondition. A good report must pinpoint the **exact dereference site** and corresponding receiver value.

### 6.2. A Sufficient Summary to Eliminate Redundant Warnings

```text
METHOD KnownFormatter.normalize(input):
  PRE:
      receiver != null for instance method call to succeed
  NORMAL POST:
      return != null
      return depends on input
  EXCEPTIONAL:
      exceptions possible per body/model
  HEAP EFFECTS:
      no writes to shared objects in the illustrative body
```

The analyzer need not inline the entire library code at every caller if it has an accurate summary bound to the **exact method signature + version**.

### 6.3. Missing Taint Propagation Model Causes Missed Defects

```java
static void dangerous(
        String untrusted, java.sql.Connection connection)
        throws java.sql.SQLException {
    String normalized = ExternalNormalizer.cleanWhitespace(untrusted);
    String sql = "SELECT id FROM users WHERE name = '" + normalized + "'";
    try (java.sql.Statement stmt = connection.createStatement()) {
        stmt.executeQuery(sql);
    }
}
```

Suppose `cleanWhitespace` **only removes whitespace**, does not escape SQL, and returns a string still dependent on `untrusted`. An accurate taint model for the normal path must state:

```text
taint(return of cleanWhitespace) ⊇ taint(argument 0)
```

If the tool **lacks the body/summary** and defaults unknown function returns to `CLEAN`, taint vanishes at the normalization step and can cause a **SQL injection FN**.

Conversely, if an API genuinely guarantees it **only returns one of a set of safe fixed literals** for the SQL context in use, yet the model conservatively taints all results, the detector can warn redundantly. Check the **actual semantics of the transform and sink**, rather than replacing every unknown call with "sanitized."

### 6.4. Missing Heap Effect Model

```java
final class Box {
    String label;
    Box(String label) { this.label = label; }
}

interface Plugin {
    void mutate(Box box);
}

static int readAfterPlugin(Box box, Plugin plugin) {
    java.util.Objects.requireNonNull(box);
    java.util.Objects.requireNonNull(box.label);
    plugin.mutate(box);
    return box.label.length();
}
```

Before calling `plugin`, `box.label != null` on the normal path. However, `plugin.mutate` can **overwrite the field**:

```java
final class ClearPlugin implements Plugin {
    @Override
    public void mutate(Box box) {
        box.label = null;
    }
}
```

If the call graph/runtime can choose `ClearPlugin`, the NPE after the call is a **real bug**. A model that defaults `plugin.mutate` to a **no-op** to avoid warnings will cause an **FN**.

Conversely, if all actual implementations are proven **never to write `label`**, yet an overly conservative unknown model assumes it may write, it can turn `box.label` into `MAYBE_NULL` and create an FP at `length()`.

The deciding factor is the **modifies/may-write set** and runtime callee set, not just return nullability.

### 6.5. Resources, Ownership, and Exceptional Effects

A library can open, close, or transfer ownership of a resource. For example:

```java
static void upload(java.io.InputStream source, RemoteClient client)
        throws Exception {
    client.send(source);
}
```

From the signature `send(InputStream)` alone, we do not know:

- Whether the client closes `source` itself;
- Whether it closes on the success path or also on exceptional paths;
- Whether the caller still owns the resource after the call;
- Whether the method retains a reference and reads asynchronously.

If the tool defaults to "every callee closes the stream," it can miss leaks. If it defaults to "no callee ever closes," it can warn redundantly on APIs with verified **consume and close** contracts. Lacking an **ownership transfer** model leaves resource-leak rules missing essential facts.

## 7. Why Do Missing Types, Contracts, and Models Cause Both FPs and FNs?

One way to view it:

```mermaid
flowchart LR
    A["Missing type/contract/library model"] --> B{"How is unknown interpreted?"}
    B -->|"Conservative: more possibilities"| C["MAYBE_NULL / may-write / taint-propagating"]
    C --> D["Can generate false positives"]
    B -->|"Optimistic: fewer effects"| E["NON_NULL / no-op / CLEAN"]
    E --> F["Can generate false negatives"]
    B -->|"Report as unknown"| G["UNKNOWN / incomplete coverage"]
    G --> H["Requires evidence or further analysis"]
```

| Missing Information | Conservative Approximation May Cause FP | Optimistic Assumption May Cause FN |
| --- | --- | --- |
| Return nullability | Treats return as possibly null when API is always non-null | Treats return as non-null when implementation returns null |
| Method targets | Keeps spurious call targets returning null | Drops real error-producing call targets |
| Heap effects | Assumes callee may write fields when it does not | Treats call as no-op when it mutates fields |
| Taint propagation | Propagates taint through functions that actually return constant literals | Clears taint in transforms that still depend on input |
| Sanitizer behavior | Fails to recognize context-appropriate safe encoding | Treats wrong-context encoder as a sanitizer |
| Resource ownership | Reports leak when callee actually closes per contract | Fails to report leak when callee does not close |
| Exceptional behavior | Assumes method can throw unrealistic exceptions | Ignores real exceptions that break cleanup |

**Important:** Not every tool picks one of the two extremes in this table. Some engines return `UNKNOWN`, some analyze backwards on demand, and some have partial models. To diagnose accurately, observe the **actual transfer function**, trace, rule description, and published scope of the tool.

## 8. Where Can Type Information Be Lost?

### 8.1. Classpaths Differ Between Compile, Test, and Analyzer

Java projects often have multiple dependency sets:

```text
Production compile:
  app sources + API dependencies

Production runtime:
  app classes + runtime dependencies

Test:
  app classes + tests + test dependencies

Static analyzer:
  inputs selected by the configured plugin/task
```

If an analyzer runs with only a partial dependency classpath, it may emit `unresolved symbol` or downgrade callees to `unknown`, even though the compiler succeeded with a different classpath. This is a technical issue to fix **before arguing whether a warning is an FP**.

### 8.2. Generated Sources and Annotation Processors

```java
// Handwritten interface; implementation may be produced by a generator.
interface CustomerMapper {
    CustomerDto convert(CustomerEntity input);
}
```

If the implementation only appears **after generation/compilation**, a scanner running on source **before generation** will not see the body. Do not assume `convert` returns non-null or has no taint impact; proper task ordering, bytecode, or generator summaries are needed.

It is possible to **suppress style warnings on generated code** while still using generated implementations as **dataflow context**. Those two decisions are not the same and depend on tool capabilities.

### 8.3. Mismatched Java Targets and Bytecode

An older analyzer might not understand bytecode constructs or APIs from a newer JDK. When it cannot read classes/instructions or lacks platform API models, coverage or precision drops. Do not conclude safety simply because a scanner reports **0 issues** after skipping unsupported classes.

### 8.4. Module System, Shading, and Dynamic Loading

Factors such as JPMS, class loaders, shading, reflection, proxies, and `ServiceLoader` can cause the runtime call graph to differ from engine assumptions. Missing runtime information leads the analyzer to:

- Retain **too many** callees (redundant warnings);
- Miss **real callees** (missed defects);
- Inspect only the subset of paths it can resolve;
- Fail to adequately report unexamined parts if logs/quality gates are poorly designed.

**Do not patch annotations if the root issue is missing artifacts or runtime classpath.**

## 9. Reliable Contracts Must Be Proven or Governed

A contract can come from several sources:

| Contract Source | Strength | What Must Be Verified |
| --- | --- | --- |
| JDK API specification | Relatively stable contracts for a specific JDK version | Overloads, preconditions, normal/exceptional behavior |
| Library Javadoc | Semantics documented by the author | Does it match the exact version and implementation? |
| Nullability annotations | Machine-readable if supported by frameworks | Annotation semantics; are callers/overrides checked? |
| Tool-provided method summaries | Fast, usable interprocedurally | Does the model pack match JAR/version and context? |
| Custom external models/stubs | Fits internal/domain-specific APIs | Are conformance tests, reviews, and versioning in place? |
| Static proof of the callee | Proven under the model used | Scope, soundness, paths, aliasing, exceptions |
| Unit/integration tests | Reproducible runtime examples | Does not prove all inputs and all paths |

### 9.1. Do Not "Fix" an FP with a Lie

Suppose:

```java
static String normalize(String input) {
    return input == null ? null : input.strip();
}
```

If an `@NonNull` annotation is arbitrarily placed on the return so the tool stops reporting NPEs at callers, the contract is **false**: `input == null` still returns null. The old warning might be right; the scan output looks cleaner after the annotation, yet the code is **no safer**.

**Add contracts only after** verifying all implementations and preconditions. If an API is legitimately allowed to return null, **fix callers** or make `@Nullable` explicit rather than forcing a wrong model.

### 9.2. A Precondition Is Not a Postcondition

```java
static String trimNonNull(String input) {
    java.util.Objects.requireNonNull(input);
    return input.strip();
}
```

A postcondition "non-null return on normal return" is valid for this example; however, the method **does not accept null and return an empty string**. It has a normal-execution precondition `input != null` enforced via `requireNonNull`; on null, it throws an exception.

If an analyzer drops the exceptional path and infers "the method always returns non-null and never throws," it interprets the contract too strongly. The accurate conclusion must record the **normal return path** and **exceptional path** separately.

### 9.3. Contracts Change Across Versions

A library API might change from "returns null when not found" to "returns Optional" or "throws an exception" in a newer version. Even when the method name stays identical, postconditions, exceptions, and heap effects can change due to bug fixes or implementations.

Good models must key at minimum on **fully qualified type, name/overload distinction, library version, normal/exceptional semantics, and API contract**; avoid attaching a blanket summary like "all methods named `get` are non-null."

## 10. Practical Steps to Verify a False Positive

When you see a warning on a Java line, follow this process:

### Step 1. Read the Exact Warning

```text
Rule: Possible null dereference
Finding: result.length()
Claim: result may be null at this program point
```

Do not rush to conclude "the whole method is unsafe" or "the library is buggy." Identify **which receiver/value/field** is being referenced.

### Step 2. Reconstruct the Control and Data Flow

Record:

```text
Where is result created?
Which call does it come from?
Which null branches can reach it?
Can the field/object be modified through an alias?
Can the return on the normal path actually be null?
```

For taint, replace `result.length()` with the **source → propagator/transform → sink** path and verify context-appropriate sanitizers/validators.

### Step 3. Check Type Resolution

Verify **fully qualified method**, **overload**, **static vs. virtual dispatch**, **generic types**, classpath, and which runtime implementations can be invoked. For `String.valueOf`, casts or argument types determine the overload; for interfaces, inspect the call graph.

### Step 4. Check the Contract

Read the API spec/Javadoc for the exact version, nullability annotations, and pre/postconditions. Distinguish:

- "Non-null input **required**" vs. "null input converted to fallback";
- "Returns non-null on normal return" vs. "never throws exceptions";
- "Does not mutate parameters" vs. "does not mutate any heap state";
- "Safe for HTML text" vs. "safe for SQL syntax."

### Step 5. Check the Library Model Used by the Analyzer

Inspect traces/diagnostics or model configuration if exposed by the tool. Determine whether the analyzer:

1. Knows the body of the library call?
2. Uses a summary matching the exact version?
3. Analyzes exceptional paths and heap effects?
4. Recognizes taint propagation or sanitizers accurately?
5. Treats unknowns conservatively or optimistically?

Do not assume a tool has a model merely because it recognizes the class name.

### Step 6. Verify the Real Error Path

Use path logic, invariants, contract proofs, bytecode/library body inspection, or reproducible tests **within permitted scope**. If you can prove every path to the sink satisfies the safety condition, that is FP evidence. If you find an input/path triggering the error, that is a TP.

### Step 7. Remediate at the Right Layer

| Root Cause | Appropriate Action |
| --- | --- |
| Missing dependency/classpath/call target | Fix resolution config, build order, artifacts |
| Existing contract not understood by tool | Select proper annotation integration, supply verified summary |
| Wrong or missing library model | Fix model/propagator/sink/effect, add regression cases |
| Real code violates contract | Fix code/caller, do not suppress |
| Detector loses branch correlation | Path refinement or improve rule if available |
| Proven FP where analyzer cannot yet be fixed | Narrow suppression recording invariant, scope, owner, rationale |
| Unknown/timeout/insufficient evidence | Keep status unverified, do not convert to PASS |

### Step 8. Re-evaluate Results Under the Exact Same Configuration

After fixing classpath/models or code, compare with the same **application revision, analyzer/rule pack, source/bytecode targets, and dependency versions**. If multiple things change at once, a disappearing finding does not tell you which change caused it.

## 11. Sample Verification Record

Suppose the tool reports:

```text
Location: CustomerService.java
Expression: displayName.length()
Rule: possible null dereference
Source: displayName = Objects.requireNonNullElse(raw, "guest")
```

The triage record should document:

| Item | Evidence |
| --- | --- |
| **Rule claim** | Receiver `displayName` may be null at `length()` |
| **Type/call resolution** | `java.util.Objects.requireNonNullElse(T,T)`, matching JDK target |
| **Key precondition** | Fallback literal `"guest"` is non-null |
| **Normal postcondition** | Returns `raw` if non-null, otherwise returns non-null fallback |
| **Exceptional path** | Throws if both `raw` and fallback are null; impossible with literal |
| **Path to dereference** | Only after normal return from the call; `displayName != null` |
| **Narrow conclusion** | This finding is an FP **if** the analyzer specifically reports null receiver at `length()` in the shown code |
| **Proposed fix** | Improve `requireNonNullElse` model / JDK support rather than disabling the whole rule |
| **Limitations** | Does not conclude other snippets or the whole system are NPE-free |

What makes an FP argument solid is **resolving each relevant runtime possibility**, not merely having an impression that "the JDK is probably fine."

### 11.1. Caution with Overloads

If the method called is `String.valueOf(chars)` instead of `Objects.requireNonNullElse`, examine the type of `chars`. A conclusion based on "`String.valueOf(null)` always returns the text `null`" is **wrong** for the `char[]` overload. This illustrates why reading API names while ignoring types can lead to **suppressing a real bug**.

## 12. Security Scenario: False Positives from Misidentifying Sanitizers

### 12.1. Data Flow After Transformation

```java
static void query(java.sql.Connection conn, String userInput)
        throws java.sql.SQLException {
    String normalized = userInput == null ? "" : userInput.strip();
    String sql = "SELECT id FROM users WHERE name = '" + normalized + "'";
    try (java.sql.Statement statement = conn.createStatement()) {
        statement.executeQuery(sql);
    }
}
```

If `userInput` comes from an untrusted request, `strip` only changes formatting; it does not eliminate the ability of data to alter SQL syntax. This **is not an FP just because a normalize function was called**. A wrong model treating `strip` as a SQL sanitizer causes an **FN**.

### 12.2. Same Taint Source, but Safe Sink by API Mechanism

```java
static void queryBound(java.sql.Connection conn, String userInput)
        throws java.sql.SQLException {
    String normalized = userInput == null ? "" : userInput.strip();
    String sql = "SELECT id FROM users WHERE name = ?";
    try (java.sql.PreparedStatement statement =
            conn.prepareStatement(sql)) {
        statement.setString(1, normalized);
        statement.executeQuery();
    }
}
```

`normalized` still originates from input; however, with a fixed SQL literal and the value **bound** at a placeholder, it is not concatenated into SQL syntax at that position. A SQL injection rule claiming "user data is concatenated into SQL text" for this code can be an **FP due to an inaccurate sink model**, not because `strip` made the result "trusted."

### 12.3. Sanitizer Context Table

| Path | Accurate Assessment | Common Mistake |
| --- | --- | --- |
| `input.strip()` then SQL concat | Still depends on input; injection possible | Treating `strip` as a SQL sanitizer |
| `input` bound via `PreparedStatement#setString` | Data separated from SQL syntax at that value position | Reporting injection just because taint reaches `setString` |
| HTML text encoded for right context | Can protect that specific HTML text context | Reusing the encoder for JavaScript/SQL/shell |
| Data parsed to `int` | Value domain constrained by numeric grammar | Inferring authorization or business validity |
| Calling library sanitizer without body | Effectiveness for target sink is unknown | Assuming "the function name contains safe so it must be safe" |

To fix the tool, update the **sink/propagator context model**, rather than erasing all taint paths through libraries.

## 13. Analysis Scope: Source, Bytecode, and External Libraries

Java tools can inspect source, bytecode, or IR. Each form carries different information:

- **Source:** signatures, generics, annotations, `new` expressions, control-flow branches; some generated sources may not yet exist.
- **Bytecode:** actual post-compile instructions, dynamic dispatch, exception tables, runtime-visible annotations, and partial generic metadata; not all source comments/annotations are retained.
- **Library JARs:** may allow body analysis; however, missing, obfuscated, or native-containing JARs reduce visibility.
- **External models:** supplement contracts/taint/effects when bodies are absent or too expensive to analyze.

Code compiling successfully does not prove **static analysis saw everything completely**. A Java build can have distinct source sets and dependency scopes:

```text
src/main/java         -> production sources
src/test/java         -> test sources
generated sources     -> may compile into production
compile dependencies  -> used at compile time
runtime dependencies  -> used at runtime
test dependencies     -> typically used only for tests
```

The names/directories above are common conventions and do not apply rigidly to every Maven/Gradle build.

### 13.1. Dangerous Scenario: Missing Model yet Green Result

```text
Analyzer target:     app source
Classpath:           missing external-plugin.jar
Plugin call:         unknown
Assumption:          no heap writes
Finding:             none at box.label.length()
CI gate:             PASS
```

This is **weak evidence**, since `PASS` may result from an unfounded no-op assumption. Supply the dependency/model or explicitly report the limitation. "No warnings found" does not mean "proven free of error paths."

### 13.2. Noisy Scenario: Spurious Call Targets

```text
Analyzer target:     app source
Classpath:           full types, but coarse points-to
Dispatch:            {SafeFormatter, NullableFormatter}
Runtime evidence:    caller only constructs SafeFormatter
Return state:        MAYBE_NULL
Finding:             possible NPE
```

If it is proven that the caller **cannot** receive `NullableFormatter`, improve **call graph/context sensitivity** or encode the verified invariant in the model. Do not merely lower severity: the root cause is an **overly broad abstract target set**.

## 14. IDE, Build, and CI: Managing Warnings Caused by Missing Information

### 14.1. In the IDE

The IDE may not have downloaded all dependencies, compiled generated implementations, or finished full analysis while using temporary incremental checks. Warnings appearing during incomplete project import/refresh may change once full type resolution finishes.

Correct actions:

1. Check the IDE's project model/JDK/classpath.
2. Open rule details, location, and reasoning trace.
3. Determine whether there are unknown calls or unrecognized annotations.
4. Compare against a **build with full classpath** if the IDE still lacks context.

Do not immediately suppress an entire rule just because the IDE has not synced the project.

### 14.2. In the Build

`mvn verify` and `gradlew check` only run the plugins/tasks actually configured. For bytecode-reading analyzers, ensure classes are compiled and dependency JARs have the right versions; for source-reading analyzers, provide appropriate source roots, generated sources, and annotation contracts.

If the compiler and analyzer use **different JDK targets**, API/bytecode visibility and precision can diverge. When diagnostics warn of missing types/classes, resolve that **before interpreting finding counts**.

### 14.3. In CI

A trustworthy pipeline needs:

- **Pinned/recorded versions:** application, JDK, dependencies, analyzer, rule pack, and library models.
- **Recorded scope:** scanned code and source sets; whether external JARs serve only as context or are directly audited.
- **Incomplete reporting:** unresolved types, skipped methods, timeouts, and `UNKNOWN`.
- **Archived finding evidence:** call traces, sources/sinks, receivers, path conditions, model assumptions.
- **Baseline governance:** marking proven FPs within narrow scope, with rationale and owners.
- **Regression testing:** added models must reduce targeted FPs without introducing FNs on real error paths.

### 14.4. Quality Gates Must Not Reward Loss of Coverage

If an analyzer/model upgrade drops warning counts from 50 to 15, you cannot yet conclude the improvement succeeded. You must know:

| Metric | Verification Question |
| --- | --- |
| Reduced finding count | Which warning paths disappeared and why? |
| Unresolved types | Are there fewer or more than before? |
| Unknown calls/summary coverage | Are more paths accurately modeled? |
| Timeouts/skips | Was the same amount of code checked? |
| Regression TP cases | Does the tool still catch known defects? |
| Regression FP cases | By what evidence did the tool eliminate spurious paths? |
| Build artifacts | Same commit, dependencies, JDK, and ruleset? |

A noisy detector can be annoying, yet a detector that **ignores library calls** to achieve "0 issues" can be far more dangerous.

## 15. Designing Regression Cases When Fixing Models

A good model must be tested on **both sides**: cases that should warn and cases that should not.

### 15.1. Negative Case: Should Not Warn on NPE Given JDK Contract

```java
static int safe(String input) {
    String s = java.util.Objects.requireNonNullElse(input, "x");
    return s.length(); // No NPE from null s.
}
```

**Expectation:** When a tool claims to understand this JDK API, there is no finding specifically claiming `s == null` at `length()`.

### 15.2. Positive Case: Do Not Make the Model Too Strong

```java
static String maybeNull(String input, String fallback) {
    return java.util.Optional.ofNullable(input).orElse(fallback);
}

static int unsafe() {
    return maybeNull(null, null).length(); // NPE.
}
```

**Expectation:** If the tool analyzes the call/contract, it preserves the NPE possibility. Modeling `Optional.orElse` as "always non-null" causes this test to fail soundness.

### 15.3. Missing Heap Effect Case

```java
static int afterMutation() {
    Box box = new Box("ok");
    Plugin plugin = new ClearPlugin();
    plugin.mutate(box);
    return box.label.length(); // NPE.
}
```

**Expectation:** With `ClearPlugin` body/summary resolved, the analyzer must not assume `box.label` remains unchanged.

### 15.4. Proper SQL Sink Protection Case

```java
static void sqlBound(
        java.sql.Connection conn, String input) throws Exception {
    try (java.sql.PreparedStatement ps =
            conn.prepareStatement("SELECT id FROM t WHERE name = ?")) {
        ps.setString(1, input);
        ps.executeQuery();
    }
}
```

**Expectation:** A rule specifically for SQL text injection does not warn merely because external data is bound to a placeholder; yet it must still catch actual SQL string concatenation cases.

### 15.5. Two-Way Test Matrix

| Test Case | Real Bug or Not? | What Is Being Tested |
| --- | --- | --- |
| `requireNonNullElse(input,"x").length()` | No NPE from null receiver | JDK normal postcondition |
| `Optional.ofNullable(null).orElse(null).length()` | Real NPE | Avoid overly optimistic summaries |
| `String.valueOf((Object)null).length()` | No NPE from null receiver | Select correct Object overload |
| `String.valueOf((char[])null)` | NPE inside API | Select correct char[] overload |
| `ClearPlugin` then read field | Real NPE | Heap effects and dispatch |
| Whitespace-only normalization → SQL concat | Injection risk exists | Taint propagation through transforms |
| JDBC bind input into fixed SQL | No SQL text injection via bound value | Context-accurate sink model |

**Note:** Expectations are stated under accurate modeling and the shown code paths, not claiming every tool implements all these rules. Expert evaluation/runtime testing happens at appropriate steps and is not inferred solely from Markdown files.

## 16. Practice Exercises with Answers

### Exercise 1. Classifying the Cause

An analyzer reports NPE at `s.length()` after `s = Objects.requireNonNullElse(input, "guest")`. Logs show the analyzer resolved the API but lacks its postcondition.

**Question:** Missing type, missing contract, or missing library model? Which action is right?

**Answer:** Primarily a missing API **postcondition/summary**, not a missing type name. Provide or enable an accurate model for `requireNonNullElse` where on the normal return path the result is non-null when the fallback literal is non-null. Do not suppress all NPE warnings.

### Exercise 2. Overloads Determine the Error Path

```java
char[] chars = null;
String a = String.valueOf(chars);
String b = String.valueOf((Object) chars);
```

**Question:** Which operation can throw NPE? Why is a model based solely on method name dangerous?

**Answer:** `String.valueOf(chars)` selects the `char[]` overload and throws NPE if the array is null, so in sequential execution in this exact order the program **never reaches** the line creating `b`. Considered in isolation, the second call's `Object` overload returns `"null"`. A name-only model fails to distinguish the two behaviors and can cause both FPs and FNs.

### Exercise 3. Is `Optional.orElse` Always Non-Null?

```java
String value = java.util.Optional.ofNullable(input).orElse(fallback);
```

**Question:** Can we unconditionally attach a model `return != null`?

**Answer:** No. If both `input` and `fallback` are null, the result is null. The non-null postcondition holds only when the `Optional` holds a value or the fallback is non-null. An overly strong model will miss NPEs in callers.

### Exercise 4. Do Annotations Prove Runtime Behavior?

A Java interface declares `@NonNull String label()`, yet an implementation returns null.

**Question:** Why is the analyzer staying silent at the caller not necessarily proof of safety?

**Answer:** The annotation may be only an **assumed contract**. If an implementation violates it without a runtime check, the caller can still NPE. Verify contract conformance and runtime dispatch rather than trusting metadata alone.

### Exercise 5. Can an Unknown Call Write to the Heap?

```java
Objects.requireNonNull(box.label);
plugin.mutate(box);
return box.label.length();
```

**Question:** What is the risk of treating `mutate` as a no-op? What is the downside of treating it as may-write to all fields?

**Answer:** No-op can cause **FNs** if a plugin actually sets `label = null`. Conservative may-write can cause **FPs** if all relevant implementations leave `label` untouched. Determine the exact call graph and effect summary.

### Exercise 6. Classpath Present, Library Body Absent

The scanner knows the signature `Formatter.format(String)` from an API JAR, but lacks the runtime implementation and summary.

**Question:** Is there enough information to conclude the return is non-null?

**Answer:** Not yet. A `String` return type does not guarantee non-null. You need the implementation, contract, or a reliable model. If called across multiple implementations, analysis must account for all possible call targets.

### Exercise 7. Conservative vs. Optimistic

An unknown library function returns `String`. Analyzer A treats the return as `MAYBE_NULL`; analyzer B treats it as `NON_NULL`.

**Question:** Which analysis errors can each approach cause?

**Answer:** A may warn redundantly if the API genuinely always returns non-null; B may miss NPEs if the API sometimes returns null. Never pick B simply for fewer warnings. When information is lacking, maintain a conservative model or `UNKNOWN` status per tool contract.

### Exercise 8. Taint Lost Across Normalize

```java
String normalized = ExternalNormalizer.cleanWhitespace(untrusted);
String sql = "SELECT * FROM t WHERE name = '" + normalized + "'";
stmt.executeQuery(sql);
```

Suppose the normalize function only strips whitespace.

**Question:** Why can marking `normalized` as clean cause an FN?

**Answer:** The string still depends on external data and can carry SQL control characters into manually concatenated SQL. You must preserve taint propagation or prove context-specific sanitization. Having "clean" in the method name `cleanWhitespace` is insufficient.

### Exercise 9. Data Flow Exists, yet No Injection at Sink

```java
String sql = "SELECT * FROM t WHERE name = ?";
try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setString(1, input);
    ps.executeQuery();
}
```

**Question:** Why is a rule claiming "input concatenated into SQL text" a redundant warning here?

**Answer:** `sql` is a literal with a placeholder; `input` passes through a bound parameter rather than being concatenated into the SQL string. A SQL syntax injection rule must distinguish this sink. That does not prove the input is business-valid or that the user is authorized.

### Exercise 10. Generated Code and Build Order

A mapper implementation is generated during compilation, whereas the analyzer reads source before compilation and misses the mapper.

**Question:** Should you fix the warning by putting `@NonNull` on the service?

**Answer:** Not without knowing what the real mapper guarantees. Fix the analysis/generation order, feed generated bytecode to the tool, or supply a verified summary. Unfounded annotations can hide real bugs.

### Exercise 11. Is "Cannot Reproduce" an FP?

The scanner warns of an NPE after an external API call. A developer tries three inputs and sees no error.

**Question:** Is that enough to suppress as FP?

**Answer:** No. Three tests only cover the tested paths. You need the contract, paths, dependency version, whether callers can pass null, and exception/heap models. Keep the status **unverified** and investigate instead of concluding prematurely.

### Exercise 12. Fewer Warnings After Updating a Model

A new model version marks every method named `sanitize` as "clean," dropping taint findings by 60%.

**Question:** Is this a quality improvement? What should be checked?

**Answer:** Insufficient basis. A true sanitizer **must match the sink context and actual implementation**; name-based regexes can create FNs. Check TP/FP regression tests, source-sink paths, library versions, coverage, timeouts, rules, and model diffs. Fewer warnings do not prove safety.

## 17. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "Code compiles, so the analyzer must have all types." | The analyzer may use a different classpath/targets than the compiler. |
| "Return type `String` means it cannot be null." | Java `String` references can be null without a contract. |
| "Annotation `@NonNull` automatically enforces at runtime." | It depends on frameworks/checks; the JVM has no universal enforcement. |
| "JDK `valueOf` always turns null into `"null"`." | Must distinguish `Object` and `char[]` overloads. |
| "Without a model, a library cannot mutate the heap." | Unknown does not mean no-op; effects can be critical. |
| "Functions named `strip`/`sanitize` are clean for every sink." | Transforms and sanitizers must be checked per sink context. |
| "Adding a non-null contract always fixes false positives." | Wrong contracts can turn results into false negatives. |
| "Cannot reproduce the warning means false positive." | May simply lack the path/input/environment to reproduce. |
| "A clean scan score proves the library is safe." | The library may only serve as context or have been skipped/timed out. |
| "Lowering severity is how you fix false warnings." | Fix code, models, resolution, or apply narrow evidenced suppressions. |

## 18. Checklist for Verifying Warnings Caused by Missing Information

1. **Rule and claim:** is the warning about null, taint, heap, resources, or another property?
2. **Program point:** exact receiver/field/return on which line?
3. **Method identity:** fully qualified class, method descriptor, overload, and runtime targets accurate?
4. **Classpath:** are JDK, JARs, modules, source sets, and generated classes complete?
5. **Contracts:** are preconditions, normal/exceptional postconditions, and annotations trustworthy?
6. **Models:** do libraries have version-matched summaries for return dependency, nullability, taint, and heap effects?
7. **Path feasibility:** can the null branch really reach the error site; which calls can throw early?
8. **Aliasing:** can a callee mutate fields via another reference?
9. **Sink context:** which exact context does the sanitizer/parameterization protect; do authorization or other risks remain?
10. **Scope:** does the analyzer read source or bytecode; what was skipped, timed out, or unknown?
11. **Decision:** proven TP, FP, or still unknown; which trace/test/contract serves as evidence?
12. **Action:** fix code, fix config/type resolution, update model, add regression case, or narrow suppression?

## 19. Summary

1. **Missing types** prevent an analyzer from identifying the right overload, call target, or API version; this can create spurious warning paths or miss real call targets.
2. **Missing contracts** leave pre/postconditions, nullability, and exceptions unexploited; APIs that always return non-null on normal paths may be treated as `MAYBE_NULL`.
3. **Missing library models** lose return dependencies, taint propagation, heap effects, or resource ownership; depending on unknown handling, this yields FPs or FNs.
4. **An annotation or method name is not runtime truth.** Contracts must match the version, overload, and implementations, and be verified when needed.
5. **Conservative approximations** can warn excessively, yet **unproven optimistic approximations** can miss real bugs; fewer findings are not a sufficient measure of quality.
6. **Read the exact error site:** `formatter.normalize` can NPE on a null `formatter` receiver even if `normalize`'s return value is always non-null.
7. **To prove an FP**, argue that every valid runtime path fails to violate the exact reported property; failing to reproduce is not a proof.
8. **Fix at the right layer:** supply classpaths, contracts, models, call-graph resolution, or fix code; avoid arbitrary suppressions/global disables.
9. **IDE/build/CI** should record scope, dependencies/versions, unknowns, timeouts, regression cases, and evidence, without turning missing coverage into an unconditional `PASS`.

**Conclusion:** False warnings arising from missing types, missing contracts, or missing library models should not be handled by silencing the tool. Verify the **exact method invoked**, **exact conditions guaranteed by the API**, **exact effects of the running library version**, and **exact path to the error site**. Once you locate the missing link, you can update models/configurations or code on solid ground—reducing false positives without trading them for false negatives—and integrate Java static analysis into IDEs, builds, and CI with clear confidence.
