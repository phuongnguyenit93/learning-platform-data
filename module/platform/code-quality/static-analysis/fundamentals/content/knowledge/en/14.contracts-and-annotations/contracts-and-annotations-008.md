# Library Models and Contracts for Dependencies Without Source Code

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, static analysis of Java source code and bytecode is used to reason about control flow, data flow, and abstract interpretation, thereby detecting defects and security risks. In real systems, applications often call dozens or hundreds of dependencies: vendor JARs, SDKs, JDBC drivers, native libraries, plugins, or external services. An analyzer cannot always read the implementations of those dependencies.

The **Contracts and Annotations** chapter poses a practical question: **when we cannot inspect the full body of a library method, what do we declare and verify so the analyzer can still reason on solid ground?** The answer is using *API contracts*, tool-understood *annotations*, and *external library models* to describe behaviors relevant to the rules being checked.

A useful contract does not just state "the method returns type `String`"; it can specify **when `null` is returned, which parameters must be non-null, where untrusted data can flow from and to, which objects can be modified, who owns resources, and which conditions cause the call to fail**. An inaccurate or stale contract can mask a real bug path; an overly broad contract can generate false alarms.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish missing **source** from missing **analyzable bytecode/implementation**.
2. Define preconditions, postconditions, return values, exceptions, and side effects of a library call.
3. Explain the difference between **Java annotations**, **documented contracts**, **stubs**, and **tool external models**.
4. Apply nullness annotations, taint specifications, typestate/ownership, and heap effects to Java examples.
5. Understand conservative modeling: `MAYBE_NULL`, `UNKNOWN`, **havoc**, and sets of possible call targets.
6. Establish a workflow for gathering evidence, writing summaries, testing, and managing contracts alongside dependency versions.
7. Read warnings in the IDE, build, and CI without confusing "annotated" with "proved right" or "0 findings" with "entire library is safe."

## 2. Missing source code does not mean missing analyzable code

In Java, a library packaged as a `.jar` typically contains `.class` files. Bytecode-capable analyzers can build an intermediate representation (IR), CFG, def-use chains, and partial call graphs **even without `.java` files**.

| Situation | Observable information | Appropriate approach |
| --- | --- | --- |
| Both dependency source and bytecode available | Source structure, bytecode, types, branches, calls | Analyze directly; add models for out-of-code behaviors |
| No source, yet implementation bytecode present | JVM instructions, CFG, IR expressions, signatures | Prefer bytecode analysis if supported by the tool |
| Only interfaces/signatures, missing implementation | Names, parameter/return types, present annotations | Use verified contracts and external models |
| Native/JNI methods | Java boundary, signatures, and wrappers if any | Model side effects, data, exceptions, resources |
| SDK making RPC/HTTP or database calls | Wrappers, request calls; remote system unseen | Separate API contracts from environment assumptions |
| Plugins/proxies/reflection | Runtime classes and call targets may be missing | Model dispatch/callbacks, state open-world limits |

Therefore, **the first step is not writing stubs**, but confirming which piece of information the tool actually lacks. A JAR left off the analysis classpath can mislead the analyzer into thinking "no implementation," when the real issue is **build or scanner configuration**.

Even when bytecode is available, behaviors of databases, filesystems, networks, native code, or frameworks may not be fully represented. Contracts are valuable precisely at those **observation boundaries**.

## 3. What is a library contract?

A **contract** is a set of commitments and conditions for using an API validly. In interprocedural analysis, it can replace expanding an entire callee body with an abstract relation between pre-call and post-call states.

~~~text
Pre-state:
  arguments, receiver, heap, global state

           CALL method(args)
                  |
                  v

Post-state:
  return value or exceptional exit
  heap/global effects, ownership, taint relationships
~~~

A typical contract includes:

| Component | Question | Example |
| --- | --- | --- |
| **Precondition** | What must the caller ensure before the call? | `key != null`; `index >= 0` |
| **Normal postcondition** | If the call returns normally, what holds? | `return != null`; `result >= 0` |
| **Conditional postcondition** | On which condition does the result depend? | If returning `true`, then `out.value != null` |
| **Exceptional behavior** | When are exceptions thrown, and what state remains? | Invalid input triggers `IllegalArgumentException` |
| **Heap effect** | Which objects may the library modify? | Adds/removes elements of input `List` |
| **Taint/data-flow effect** | Does the result or sink depend on input data? | Return depends on parameter 0 |
| **Ownership/typestate** | Who closes the resource? Which state does the call transition? | Caller owns returned stream |
| **Global/I/O effect** | Are there out-of-process interactions or callbacks? | Sends HTTP, writes cache, invokes callback |

**Note:** A contract may cover only **one property**. Nullness annotations do not substitute for taint models; taint models do not explain resource ownership. Never infer "no nullness warnings" means "all side effects are safe."

### 3.1. Distinguishing assumptions, guarantees, and enforcement

Suppose library documentation says:

~~~text
lookup(id)
Requires: id >= 0
Ensures on normal return: result != null
May throw: IllegalArgumentException if id < 0
~~~

- **Requires** is the caller's obligation: the analyzer needs to check `id >= 0` at call sites.
- **Ensures** applies strictly under the conditions/behaviors described by the contract.
- An **annotation does not enforce** runtime checks unless a framework, instrumentation, or code performs them.
- If an API changes behavior in a newer version, an old contract may no longer hold.

Never silently treat a precondition-violating path as **unreachable** just because the contract says "requires"; depending on its goal, the tool must **report a contract bug** or model behavior outside the guaranteed conditions.

## 4. How do annotations, stubs, and external models differ?

| Mechanism | Where it lives | Strengths | Limitations |
| --- | --- | --- | --- |
| **Java annotations** | In source, bytecode, or tool-readable metadata | Close to signatures; IDE/compiler/plugins can recognize them | Different analyzers support different annotations |
| **Contract documentation** | JavaDoc, API specs, vendor docs | Evidence source for intended behavior | Does not automatically become analyzer facts |
| **Stub files** | Declaration-only descriptor files without implementation | Can annotate APIs without editing vendor source | Syntax, precedence, and loading depend on tool |
| **External library models** | Rule packs, model files, tool configs, plugins | Express data-flow, taint, heap, exceptions, ownership | Usually engine- and version-specific |
| **Auto-inferred method summaries** | Output of dependency bytecode/source analysis | Reduces manual work and is reusable | Limited by observable code and assumptions |
| **Havoc / unknown models** | Conservative analyzer transfer functions | Avoids assuming libraries are harmless | Low precision, may yield many false positives |

**There is no universal syntax** across all Java tools for defining library models. The `text` blocks in this lesson describe **semantics to represent**, not drop-in config files for a specific scanner. In real implementations, consult the exact tool and version documentation.

### 4.1. When to prefer which option?

1. If implementation bytecode exists and rules support it, prefer **recovering observable behavior**.
2. For remaining native/remote gaps, use **evidence-backed API contracts**.
3. If the dependency cannot be modified, use **external stubs/annotations** or engine-supported external model mechanisms.
4. If behavior is unknown, use a **property-wise conservative unknown/havoc model**, documenting the uncertainty.
5. When upgrading dependencies, **inspect and re-validate** both models and classpath assumptions.

## 5. Nullness annotations in Java

Nullness is a clear example of a contract. Java allows a method declared as `String` to still return `null`; a reference type alone does not prove the result is non-null.

Common annotation systems have different notations and semantics—for example **JSpecify**, **Checker Framework**, **JetBrains Annotations**, or tool-specific sets. Do not treat every `@NonNull` and `@Nullable` from different packages as fully equivalent in defaults, placement, or analyzer behavior.

### 5.1. Example with JSpecify

The snippet below illustrates a **self-declared API** using JSpecify, assuming the dependency provides `org.jspecify.annotations` and the tool is configured to understand it:

~~~java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
public interface PartnerDirectory {
    @Nullable String findDisplayName(long customerId);

    String requireDisplayName(long customerId);
}
~~~

Within `@NullMarked`, implicit nullness for applicable type uses is interpreted as **non-null** under JSpecify rules; `@Nullable` marks cases that may be null.

- `findDisplayName` **may** return `null`, e.g., when not found.
- `requireDisplayName` is declared with a non-null result by contract inside the marked scope.
- Annotations describe **commitments code must obey**, not proof the library actually obeys them.
- Tools must actually **recognize and interpret** those annotations; otherwise, declarations remain unused metadata for the rules.

Caller example:

~~~java
static String label(PartnerDirectory directory, long id) {
    String name = directory.findDisplayName(id);
    return name == null ? "(unknown)" : name.toUpperCase(java.util.Locale.ROOT);
}
~~~

Here, the `name == null` branch handles the nullable case. Calling `directory.findDisplayName(id).length()` directly lets a contract-aware nullness analyzer emit a `null`-dereference warning.

### 5.2. Annotations do not add runtime checks automatically

Compare:

~~~java
static String requireName(String input) {
    return java.util.Objects.requireNonNull(input, "input");
}
~~~

`Objects.requireNonNull` **actually checks at runtime** and throws `NullPointerException` when `input == null`. In contrast, a nullness label on an API is purely information for tools and API consumers unless a dedicated mechanism enforces the contract.

Never call `@NonNull` "automatically blocking all nulls" for every library. Bytecode itself may lack checks, annotations might not be retained where scanners read them, and implementations may violate commitments.

### 5.3. Lacking an annotation does not necessarily mean nullable

Across nullness systems, **unannotated** cases can carry different meanings depending on **package scope, defaults, configuration, and annotation kind**. For example, an API outside `@NullMarked` does not automatically share the same conclusion as one inside it.

Do not invent a rule: "missing `@Nullable` means definitely non-null." For opaque dependencies, the analyzer must know **the library's exact convention** before attaching conclusions.

### 5.4. Generics, arrays, and type-use nullness

Nullness can apply at multiple positions:

~~~java
import org.jspecify.annotations.Nullable;

java.util.List<@Nullable String> names;
@Nullable java.util.List<String> optionalNames;
~~~

The two declarations **differ in meaning**:

- `List<@Nullable String>`: reference to the list and **elements** may be null per the element annotation, within applicable defaults.
- `@Nullable List<String>`: **the list reference itself** may be null.

With multidimensional arrays, nested generics, and type variables, annotation placement also matters. Collapsing them into one overall "nullable" flag for the entire object easily causes extra warnings or misses real dereferences.

## 6. Attaching external contracts to unmodifiable dependencies

Suppose an SDK provides an API such as:

~~~java
package example.vendor;

public interface AccountGateway {
    Account findById(String id);
}
~~~

We cannot edit the vendor JAR, yet documentation for the version in use states: **returns `null` if the account is not found**.

A tool's stub mechanism might express the semantics:

~~~text
Target API:
  example.vendor.AccountGateway.findById(java.lang.String)
Property:
  return nullness = MAYBE_NULL
Evidence:
  vendor API contract, version = verified-version
Applies to:
  matching signature and dependency version
~~~

**This is a conceptual model**, not stub syntax loadable directly into Checker Framework, SonarJava, SpotBugs, Semgrep, or CodeQL.

A tool supporting external annotations/stubs can let you attach `@Nullable` to the **return type** of the matching signature without modifying the vendor file. Yet verify carefully:

- **Exact overload:** class name, method name, parameter list, return type, and call form.
- **Exact library version:** contracts can change across upgrades.
- **Exact annotation position:** return, parameter, receiver, or type argument.
- **Exact data source:** is the tool reading source stubs, bytecode annotations, or model files?
- **Exact precedence:** if vendor annotations and external stubs conflict, which source wins?
- **Do not turn fake stubs into runtime implementations:** the purpose is describing the API for analysis; **never replace real classes at runtime**.

### 6.1. Distinguish stubs from fake executable classes

Creating a fake Java class returning a constant and letting a scanner analyze it as if it were the real implementation can accidentally replace library behavior with an **overly narrow** path. That is more dangerous than using a proper declaration stub, because solvers may believe the callee **only** returns that constant.

If there is no dedicated stub support, prefer using the tool's official external model or marking the model as missing—**never insert fake classes into the application just to silence warnings**.

## 7. Conditional contracts: preconditions and postconditions

Writing only `@Nullable` or `@NonNull` is sometimes not enough. Some APIs return results depending on input state.

~~~java
interface TokenRepository {
    // Result may be null if token does not exist.
    String findToken(String accountId);
}
~~~

In the absence of annotations, documentation might describe:

~~~text
Precondition:
  accountId != null

Normal return:
  result may be null

If result != null:
  result is associated with accountId

Exceptional:
  may fail on backend/network access
~~~

Another method might have a **postcondition conditioned on a boolean return value**:

~~~java
interface Cache {
    boolean hasEntry(String key);
    String get(String key);
}
~~~

Do not assume by default:

~~~text
hasEntry(key) == true  ==>  get(key) != null
~~~

unless the provider **explicitly promised** it. Data can change between the two calls—e.g., cache eviction by another thread or backend—and the API might allow storing null values. Relying on such a relation requires **an active contract valid under specific conditions**, including synchronization/exclusive access conditions if needed.

### 7.1. Preconditions are not arbitrary path pruning

~~~java
static int lengthOfName(String name) {
    return name.length();
}
~~~

If the caller contract states `name != null`, the analyzer can:

1. Check whether call sites guarantee the precondition.
2. For calls proved valid, apply the callee's postconditions.
3. If a caller passes null, report a contract violation or keep the corresponding exception path.

Do not treat `name != null` as an **unverified global axiom** and assume every call site is safe.

## 8. Taint models: sources, propagation, sanitizers, and sinks

For security, nullness is not enough. A library can return a **non-null** string that still carries **untrusted** data.

~~~java
interface ExternalFormatter {
    String normalize(String input);
}
~~~

Example method using HTTP input:

~~~java
static void search(
        java.sql.Statement statement,
        ExternalFormatter formatter,
        String userInput) throws java.sql.SQLException {

    String formatted = formatter.normalize(userInput);
    String sql = "SELECT id FROM users WHERE name = '" + formatted + "'";

    try (java.sql.ResultSet result = statement.executeQuery(sql)) {
        while (result.next()) {
            // Process data.
        }
    }
}
~~~

A conservative taint model must trace:

~~~mermaid
flowchart LR
    A["HTTP userInput: untrusted source"]
    B["ExternalFormatter.normalize"]
    C["String concatenation"]
    D["Statement.executeQuery: SQL sink"]
    A --> B --> C --> D
~~~

Without seeing `normalize`'s implementation, **never treat the name "normalize" as a sanitizer**. Trimming whitespace or changing case does not make input safe for SQL concatenation.

### 8.1. Conceptual external taint summary

~~~text
Target: ExternalFormatter.normalize(String)
Parameter 0:
  may be TAINTED
Return:
  may depend on parameter 0
  may remain TAINTED
Exceptions / side effects:
  unknown unless contract provides evidence
~~~

This is a **propagation rule**, not a claim that every implementation returns the input verbatim. It merely preserves the possibility of taint flowing from input to output to avoid losing a hazardous path.

The following labels serve **distinct roles**:

| Model kind | Meaning |
| --- | --- |
| **Source** | Untrusted data originating from requests, files, environment... |
| **Propagation** | Data may flow among parameters, receiver, return, or heap |
| **Sink** | Dangerous usage point for untrusted data, e.g., raw SQL execution |
| **Sanitizer** | Transformation proved safe for a **specific context** |
| **Barrier/parameterization** | API boundary separating data from syntax, e.g., SQL parameters |

Never attach **sanitizer** to a function solely because of its name or because warnings disappeared after calling it.

### 8.2. Fixing source code with parameterized APIs

~~~java
static void searchSafely(
        java.sql.Connection connection,
        ExternalFormatter formatter,
        String userInput) throws java.sql.SQLException {

    String formatted = formatter.normalize(userInput);
    String sql = "SELECT id FROM users WHERE name = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, formatted);

        try (java.sql.ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                // Process data.
            }
        }
    }
}
~~~

`PreparedStatement` parameterizes **values**, preventing direct concatenation into query syntax in this example. That does not by itself solve authorization, dynamic SQL identifiers, or all other application vulnerability classes.

## 9. Ownership and typestate: resources are more than return values

Consider a library API:

~~~java
interface ExternalSource {
    java.io.InputStream open(String key) throws java.io.IOException;
}
~~~

From the signature alone, we cannot conclude:

- Does `open` return a non-null stream in all cases?
- Is the returned stream **caller-owned** or SDK-managed?
- Is the stream open, readable, or self-closing?
- Can the call open another resource and then throw an exception?
- If the caller passes a stream into the library, does the library close it?

A resource model can use **typestate**:

~~~text
State(stream) ∈ {UNOPENED, OPEN, CLOSED, UNKNOWN}
Ownership(stream) ∈ {CALLER, LIBRARY, SHARED, UNKNOWN}
~~~

If the contract says **the caller owns the stream and must close it**, the typical Java pattern is:

~~~java
static int firstByte(ExternalSource source, String key)
        throws java.io.IOException {

    try (java.io.InputStream stream = source.open(key)) {
        return stream.read();
    }
}
~~~

`try-with-resources` calls `close()` upon leaving the block per Java rules. However, if the library **permits returning null**, `stream.read()` can still NPE. If the caller does **not** own the resource, closing it oneself may violate the contract. Both **nullness and ownership** must be modeled, not just one.

### 9.1. Resource-closing annotations are not universal

Some tools/libraries provide annotations for closing resources or transferring ownership, yet **Java SE provides no all-purpose annotation** describing every open/close protocol. When using them, verify:

- Annotation package and version.
- Whether the scanner checks that contract.
- Whether rules apply to returns, parameters, factory methods, or wrappers.
- How exceptions and ownership transfers are handled.

## 10. Heap, aliasing, and side effects of opaque libraries

~~~java
interface ExternalMutator {
    void update(java.util.List<String> values);
}

static int diff(
        ExternalMutator mutator,
        java.util.List<String> values) {

    int before = values.size();
    mutator.update(values);
    int after = values.size();
    return after - before;
}
~~~

`update` returns `void` yet can add or remove elements. If the analyzer assumes:

~~~text
update(values) has no side effects
~~~

and concludes `after == before`, the model **can be overly narrow** and miss real behavior.

A more conservative model can state:

~~~text
Mutates:
  may modify mutable state reachable from parameter 0

Normal return:
  void

Exceptional exit:
  may throw exceptions not ruled out by evidence
~~~

Depending on the checker, the analyzer can **havoc** (forget known facts about) `values.size()` after the call.

### 10.1. Aliasing spreads side effects to other names

~~~java
java.util.List<String> first = new java.util.ArrayList<>();
java.util.List<String> second = first;

mutator.update(first);
int count = second.size();
~~~

`first` and `second` point to the same object. If the library modifies the list via `first`, `second` sees the change too. Contracts must describe **objects/heap locations**, not only a single local name.

On the other hand, havocing **all local variables** is overly broad: a callee cannot directly reassign a caller's primitive local variable under standard Java pass-by-value semantics. A good model relaxes only **states the callee can affect** per points-to and checking scope.

### 10.2. Commonly forgotten side effects

- Global/static state and caches.
- Retaining an input reference to mutate later.
- Callbacks into application code.
- Spawning asynchronous threads/tasks.
- Native/JNI and I/O to files, databases, networks.
- Exceptions altering control flow.

A summary stating only `return = UNKNOWN` is not necessarily conservative if it omits the effects above.

## 11. Polymorphic libraries, call graphs, and contracts on interfaces

~~~java
interface PaymentGateway {
    Receipt charge(String accountId, long amount);
}
~~~

A call site may receive different implementations: local gateway, remote gateway, proxy, or test adapter. Annotations on an **interface** form the contract that implementations must obey to be valid subtypes; they are not runtime proof that **every real implementation** obeys them.

Under **Liskov substitution / behavioral subtyping**, an implementation must not:

- Increase demands on callers beyond the interface's precondition.
- Lower postconditions promised by the interface (e.g., allowing null when the interface guarantees nonnull).
- Break published effect/ownership guarantees.

If a scanner sees only the interface without resolving all call targets, it must apply contracts with **explicit scope and assumptions**. In plugin/open-world environments, an unloaded implementation may still exist.

### 11.1. Critical questions

- Are all implementations present on the analysis classpath?
- Do annotations sit on the interface, the implementation, or external models?
- If two classes declare differing nullness, does the analyzer report an override violation or merge them?
- Do proxies/reflection create targets absent from the call graph?
- Are callbacks and exceptions modeled across calls?

Missing implementations can cause **false negatives**; adding too many spurious targets can also cause **false positives**.

## 12. Guarantee levels of contracts: sound over-approximation

When aiming to prove safety, a conservative library model must **cover real behaviors relevant to the property** within the considered scope.

~~~text
Behaviors_real(method) ⊆ Behaviors_model(method)
~~~

Example with nullness:

| Real behavior | Summary | Risk |
| --- | --- | --- |
| May return null | `MAYBE_NULL` | Appropriate coverage |
| May return null | `NONNULL` | **Too narrow**, hides real null dereference |
| Always returns nonnull | `MAYBE_NULL` | May produce false alarms |
| Always returns nonnull | `NONNULL` | Accurate if contract is valid and preconditions hold |

A `MAYBE_NULL` model can make a scanner over-warn yet never drops real null behavior. An unsubstantiated `NONNULL` model can make a scanner miss bugs.

### 12.1. From documentation to evidence

Every contract clause should have:

1. **Source:** API documentation, bytecode, vendor annotations, verified contract.
2. **Version:** specific artifact and version.
3. **Scope:** method signature, overload, generic specialization, deployment environment.
4. **Applicability conditions:** preconditions, object state, configuration.
5. **Property:** nullness, taint, heap, ownership, exceptions...
6. **Confidence level:** spec commitment, test observation, or conservative assumption.
7. **Unknowns:** kept as unknown/havoc where needed.

A single test returning non-null **does not prove** the method never returns null for all inputs. Increase confidence with boundary tests, property-based tests, bytecode inspection, and contract checks, while distinguishing **observations** from **formal commitments**.

## 13. Workflow for building external models for dependencies

### Step 1 — Lock down the checking question

For example: "Can `AccountGateway.findById` return null?" or "Can HTTP input flow through `ExternalFormatter.normalize` to a SQL sink?" Do not build a giant model without clear targets.

### Step 2 — Inspect what the dependency actually contains

Check the scanner's access to bytecode, annotations, and signatures on the classpath. Identify versions, artifacts, dynamic call targets, and behavior outside the JVM.

### Step 3 — Gather contracts and preconditions

Record nullness commitments, exceptions, side effects, ownership, and data flow. For clauses without evidence, keep `UNKNOWN` rather than guessing.

### Step 4 — Choose the engine-supported model mechanism

This could be external annotations, stubs, API summaries, or taint config rules. **Do not reuse another tool's syntax** without verification. Each engine has its own conventions for annotation kinds, precedence, and file locations.

### Step 5 — Create test cases with expected outcomes

Nullness example:
- A call site dereferencing a `@Nullable` result without a guard must be warned.
- A call site checking null before dereferencing should not be warned for that property alone.
- A call site violating a precondition must be flagged or keep the corresponding hazardous state.

Taint example:
- Untrusted data passing through a name-formatting function must still be tracked if the model permits propagation.
- Data passed via `PreparedStatement.setString` is not concatenated into SQL syntax in the illustrative test.

### Step 6 — Validate before/after model changes

Compare:
- How did findings change?
- Are there new false alarms?
- Did real bug paths disappear unexpectedly?
- Are there warnings about unloaded models, overload collisions, or unresolved classes?

### Step 7 — Manage models alongside dependency versions

Upgrading a JAR can alter nullness, exceptions, ownership, or sanitizer logic. When dependencies change, **review contracts, re-run model tests, and re-run CI analysis**.

## 14. Reviewable contract documentation template

This is a **conceptual documentation template**, not engine syntax:

~~~text
Dependency:
  group: example.vendor
  artifact: partner-sdk
  version: <verified-version>

Target:
  example.vendor.AccountGateway.findById(java.lang.String)

Property:
  nullness

Precondition:
  id != null         (documented / to verify)

Normal return:
  MAYBE_NULL         (documented when not found)

Exceptions:
  may throw on transport failure (to verify)

Heap/side effects:
  unknown unless evidenced

Source of truth:
  vendor API documentation, matching version

Analyzer integration:
  external annotation / stub / model chosen for tool

Validation:
  positive test: nullable result is reported at dereference
  negative test: caller null guard is respected

Owner/review:
  team maintaining dependency and scanner configuration
~~~

Labels like `to verify` indicate **questions needing verification**, not confirmed facts about a real SDK. The distinction between "guaranteed by documentation" and "our guess" must remain visible in reviews.

## 15. Integration into IDE, build, and CI

In the IDE, plugin-supported annotations can help developers spot nullness bugs right at call sites. Yet appearing in the IDE **does not guarantee** the same rules/models are loaded in Maven/Gradle or CI.

A controlled contract workflow should:

- Version JARs and models together; pin dependencies via the project's dependency management.
- Ensure the analysis classpath includes **the exact dependencies** to inspect.
- Configure scanners to actually load annotation/stub/model files; inspect model-loading logs.
- Run model-verification tests whenever versions or tools change.
- Control suppressions: every ignored warning must have a reason and scope.
- Distinguish successful jobs from skipped, timed-out, or partial-coverage jobs.
- Track unmodeled calls to prioritize additions.

### 15.1. An illustrative warning

~~~text
Rule: possible-null-dereference
Call: AccountGateway.findById(String)
Model: external nullness model
Return state: MAYBE_NULL
Use: account.getId()
Dependency version: 3.x
Analysis status: completed
~~~

To evaluate:
1. Are the method signature and overload exact?
2. Is the `MAYBE_NULL` model backed by vendor docs or a fallback for missing implementation?
3. Does the caller guard against null before `account.getId()`?
4. Are there exception branches or other calls modifying state?
5. Does the model file match the scanned version?
6. Can a test for the "not found" case be written to confirm the contract?

A `MAYBE_NULL` warning can be a **model-based hazard**, not proof that an input already triggers an NPE. With a reproducing witness, the conclusion is stronger.

### 15.2. "0 warnings" does not prove the contract is right

A report such as:

~~~text
Findings: 0
Dependency JAR: unresolved
External model: not loaded
Source coverage: partial
~~~

is insufficient to conclude safety. The tool might not see call paths, might ignore annotations, or might apply rules only narrowly. Confirm **the job completed, models loaded, call targets resolved**, and coverage is adequate before claiming guarantees.

## 16. Common modeling mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating every reference-returning method as nonnull | Misses real null dereferences | Rely on contracts and `MAYBE_NULL` when unknown |
| Treating any function named "sanitize" as a sanitizer | Can hide SQL injection and other flaws | Prove safety per **sink context** |
| Treating `void` as side-effect-free | Misses heap mutations, callbacks, I/O | Model effects and aliasing |
| Treating annotations as runtime checks | Runtime can still violate contracts | Use actual checks/validation where needed |
| Stub mismatches overload or version | Rule fails to apply or applies wrongly | Test model loading and version pinning |
| Assuming all implementations match the interface | Misses violating subclasses, proxies | Check call graph and behavioral subtyping |
| Havocing all state indiscriminately | Excessive false positives | Scope to modifiable objects and properties |
| Ignoring exceptional exits | Misses NPEs, I/O failures, cleanup bugs | Model exception CFG and throws contracts |
| Treating a single test as a global guarantee | Overly narrow model | Use versioned contracts and boundary tests |
| Trusting "0 warnings" when scanner didn't load models | False negatives from missing analysis | Check logs, classpath, model coverage |

## 17. Practice exercises with answers

### Exercise A — No source, JAR present

You receive `partner-sdk.jar` containing `.class` files without `-sources.jar`.

**Question:** Must every method in the SDK be treated as opaque? What should you check?

**Answer:** No. If the scanner supports bytecode and the JAR is on the classpath, many Java methods can still be analyzed directly. Check native/RPC/reflection usage, classpath configuration, and unobservable behaviors before adding models.

### Exercise B — Nullness annotation

~~~java
import org.jspecify.annotations.Nullable;

interface Directory {
    @Nullable String lookup(String id);
}

static int nameLength(Directory directory, String id) {
    return directory.lookup(id).length();
}
~~~

**Question:** What can a nullness rule report, assuming JSpecify support? How should the caller be fixed?

**Answer:** `lookup` may return `null`, so calling `length()` directly risks NPE. Separate the result and check it:

~~~java
static int nameLength(Directory directory, String id) {
    String result = directory.lookup(id);
    return result == null ? 0 : result.length();
}
~~~

Returning 0 when not found is a **business choice in this example**, not a universal API requirement.

### Exercise C — Library precondition

An API guarantees a nonnull result **if `key != null`**. A caller invokes it with a possibly null `key`.

**Question:** Can the nonnull postcondition be applied unconditionally?

**Answer:** No. Check the precondition, report the contract violation, or preserve unguaranteed behavior when `key==null`. Never prune the null path merely to apply a convenient summary.

### Exercise D — Two ways to mark taint

~~~java
String normalized = formatter.normalize(userInput);
statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + normalized + "'");
~~~

**Question:** Is the name `normalize` enough to mark the return CLEAN? Without implementation code, what is the safe modeling direction?

**Answer:** No. A function name does not prove it prevents SQL injection. If input data can be untrusted, the model can preserve **taint propagation** through the return until context-appropriate sanitizer evidence exists. Fix the code using parameterized queries.

### Exercise E — Resources

~~~java
interface FileSource {
    java.io.InputStream open(String key)
            throws java.io.IOException;
}
~~~

**Question:** Can we assert the caller must always close the stream from the signature alone? What else does a summary need?

**Answer:** Not yet. It needs **ownership**, nullness, open/closed state, exceptional behavior, and transfer rules. Once the contract confirms caller ownership, `try-with-resources` is appropriate.

### Exercise F — Void and heap mutation

~~~java
interface Mutator {
    void update(java.util.List<String> items);
}
~~~

**Question:** Can we preserve `items.size()==2` after `update(items)` without knowing the implementation?

**Answer:** No. The callee can modify the list. Either a verified "does not modify size" contract is needed, or the size state must be relaxed per possible effects.

### Exercise G — Model version mismatch

In the old version, `findById` always returned a non-null object; the new version allows returning `null` when not found. CI still uses the old summary.

**Question:** What is the risk and what must be done?

**Answer:** The overly narrow `NONNULL` summary can cause **false negatives**. Update the model to `MAYBE_NULL`, confirm the active version, add tests, and re-run analysis on dereferencing callers.

### Exercise H — Model planning template

Choose a dependency API in a project and fill out the table:

| Field | What to record? |
| --- | --- |
| Method signature | FQN, overload, parameter and return types |
| Dependency/version | Artifact, verified version |
| Preconditions | Caller obligations |
| Postconditions | Guarantees on normal return |
| Nullable/taint/ownership | Rule-relevant properties |
| Heap/exception effects | Possible side effects |
| Evidence | API docs, bytecode, tests, annotations |
| Unknowns | Unproved behaviors |
| Scanner integration | Specific stub/model and loading verification |
| Validation | Positive/negative tests, expected outcomes |

**Self-assessment criterion:** Be able to point out **which statements are verified commitments, which are assumptions, and which are unknown**. Never replace `UNKNOWN` with a safe conclusion or use info from another version.

## 18. Key takeaways

- **Missing source does not mean missing bytecode**. Before writing external models, pinpoint exactly which behavior the tool cannot observe.
- **Contracts** describe preconditions, postconditions, results, exceptions, side effects, and data relationships. **Annotations** are merely one way to represent contracts; they do not prove implementations comply.
- For unmodifiable dependencies, use **external annotations, stubs, or tool-specific library models** through supported mechanisms; never mock a runtime implementation to silence warnings.
- Nullness, taint, typestate/ownership, and heap effects are **distinct properties**. A `@NonNull` does not mean output is sanitized, and `void` does not mean no-op.
- Models used to prove safety must **not drop real relevant behaviors** within the assumed scope. Overly narrow models cause false negatives; overly conservative ones can cause false positives.
- **Right version, right overload, right classpath, and right tool** are required for contracts to work. Test model loading and review whenever upgrading dependencies.
- When using results in the **IDE, build, and CI**, verify rules, evidence sources, coverage, opaque calls, job status, and suppression handling before interpreting "0 warnings."
