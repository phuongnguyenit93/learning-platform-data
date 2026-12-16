# CPD and the Boundary Between Duplicate Code and Behavioral Equivalence

## 1. Do Two Identical-Looking Methods Always Do the Same Thing?

In a large Java codebase, we often encounter `if/else` blocks, loops, DTO processing, logging, or data queries that were **copied and edited** across multiple classes. Duplication can allow a bug to be fixed in one place while remaining in another, make code harder to maintain, and create opportunities for *duplicate-code detection* tools to assist reviewers.

A popular tool for this task is **CPD (Copy/Paste Detector)** in the **PMD** ecosystem. CPD finds **duplicate or similar source token sequences according to configured normalization rules**. However, it is **not** a prover that two Java snippets perform identical behavior on all inputs. Conversely, two algorithms with identical business outcomes can be written with structures different enough that CPD does not match them.

**Lesson question:** When CPD reports two identical blocks, what do we know for sure? When CPD stays silent, do the two blocks differ in behavior? And when is extracting duplicated code into a shared function safe?

This lesson, **CPD and the Boundary Between Duplicate Code and Behavioral Equivalence**, belongs to the **Java Tools** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. We connect CPD's token matching with **ASTs, CFGs, dataflow, Java types, bytecode, abstract interpretation, and static analysis limits** to read warnings accurately, recognize false positives/false negatives relative to goals, and integrate checks into IDEs, builds, and CI.

After this lesson, you can:

- Explain **at which representation layer** CPD detects duplication and what token thresholds mean.
- Distinguish *code clone* categories commonly termed Type 1, Type 2, Type 3, and Type 4 from **behavioral equivalence**.
- Identify Java counterexamples involving **binding, overloads, object state, side effects, exceptions, `null`, integer arithmetic, and concurrency**.
- Design control tests to prevent **noisy alerts** or **missing duplication patterns outside tool capability**, without equating them with security vulnerabilities.
- Decide to **keep code separate, extract a shared helper, or split abstractions** based on semantics and maintainability rather than code-similarity percentages alone.

> **Tool scope:** CLI option names, output formats, normalization modes, and support scope can differ across PMD/CPD versions. Configurations and reports explicitly marked *illustrative* are not commands for one specific release. When deploying, consult documentation and `--help` for your installed CPD version.

## 2. Three Statements Easily Confused

Consider three distinct statements:

1. **Textual duplication:** two source regions contain the same characters (optionally ignoring whitespace/line-ending differences if chosen by the tool).
2. **Token duplication:** after lexical analysis and optional normalization, two regions have identical token sequences per the detector's matching criteria.
3. **Behavioral equivalence:** under a **defined observation scope and input state set**, two segments produce the same relevant outcomes and side effects; scope may include return values, exceptions, I/O, heap, concurrency, and termination.

These three statements **are not equivalent**. Identical token sequences in two different type/binding contexts do not prove identical behavior; two programs computing the same mathematical function do not need identical token sequences either.

### 2.1. Quick Illustration: Different Text, Same Result

```java
static int maximumA(int a, int b) {
    return a >= b ? a : b;
}

static int maximumB(int a, int b) {
    return Math.max(a, b);
}
```

For **two `int` parameters** and the observable property **returned `int` value upon normal return**, these two methods yield identical results. Yet their body tokens differ substantially, so a token-sequence-based CPD **has no obligation** to flag them as clones. This illustrates **equivalence on a behavioral property** without syntactic copy/paste.

### 2.2. Counter-Illustration: Identical Expressions, Different Context

```java
interface Reader {
    int read();
}

static int sumTwoReads(Reader reader) {
    return reader.read() + reader.read();
}
```

Every token of the method body above stays unchanged when `reader` references different implementations. Yet one implementation may always return `2`, whereas another increments a counter on each `read()`. The final value depends on **dynamic dispatch and side effects**, not merely the text of the addition. If two classes both have `return reader.read() + reader.read();` while field `reader` is assigned different implementations, **body duplication** does not prove **two methods across the program behave equivalently**.

### 2.3. Equivalence Must Be Stated Within a Scope

| Observable Property | Question | Why It Matters? |
| --- | --- | --- |
| Return value | Do both functions return the same value for all valid inputs? | Refactoring could break business outputs. |
| Exceptions | Do they throw the same exception types under the same conditions? | Guards or different called APIs may change contracts. |
| Heap/side effects | Do they write the same fields, collections, or databases? | Swapping a seemingly identical function can alter state. |
| I/O ordering | Do they preserve log, event, request, or transaction order? | Preserving return values alone is insufficient. |
| Concurrency | Are observable interleavings equivalent? | Caches and `synchronized`/`volatile` can differ. |
| Termination/performance | Do both always terminate with similar resource bounds? | An infinitely looping implementation can still match the first few lines. |

In this lesson, whenever **"equivalence"** is used, understand it as **equivalence under stated assumptions**, not a universal proof over all Java behaviors. Proving general program equivalence has theoretical and practical limits that CPD does not solve.

## 3. Code Clone Types and What CPD Can Recognize

A classification commonly used in code-clone detection research and practice distinguishes four types:

| Clone Type | Relationship Between Snippets | Java Example | Token-Based CPD |
| --- | --- | --- | --- |
| **Type 1** | Identical except formatting, whitespace, comments. | Two `if` bodies copied and re-wrapped across lines. | Usually easiest to detect after lexical analysis. |
| **Type 2** | Additional differences in variable names, identifiers, literals, or types per clone definition. | `int total = base + fee;` vs. `int sum = amount + tax;`. | Can detect **partially** with suitable normalization config; not automatic for all cases. |
| **Type 3** | Similar code with added/deleted/modified statements and gaps (*near-miss/gapped clone*). | Copying a method and inserting a guard in the middle. | **Contiguous sequence** matching can find shared chunks without automatically bridging gaps into one clone. |
| **Type 4** | Similar or equivalent semantics/behavior with substantially different syntax. | `Math.max` vs. ternary operator. | Token-based CPD **is not intended to prove/fully detect** this type. |

**Note:** definitions of Types 1–4 vary across papers and products. Do not interpret this as "CPD 100% supports Type 1 and Type 2 and never sees Type 3"; a Type 3 snippet may contain **long contiguous matching token runs** that CPD still reports, even though it does not recognize the full semantic transformation.

### 3.1. Type 1: Different Formatting Does Not Necessarily Mean Different Tokens

```java
static int addA(int x, int y) {
    return x + y;
}

static int addB(int x,int y){return x+y;}
```

Both methods differ in **method name** (`addA`, `addB`), so if a detector **does not normalize identifiers** and compares signatures as well, the whole snippet does not match completely. Yet the **method bodies** share identical token sequences after lexical analysis. When the matched span meets the threshold, CPD can flag the duplicated body; on this short snippet, a **high minimum threshold stays silent**, even though copy/paste is obvious.

Hence **"no CPD findings" does not mean "no similar lines"**; it may simply mean no **sufficiently long token sequence** satisfied the tool's criteria.

### 3.2. Type 2: Renaming Can Hide or Reveal Clones

```java
static int computeBill(int price, int fee) {
    int total = price + fee;
    return total;
}

static int computeCharge(int amount, int tax) {
    int result = amount + tax;
    return result;
}
```

Preserving identifier tokens makes the snippets textually distinct. If an analyzer normalizes **identifiers**, both bodies align more closely. Yet normalizing names can equate expressions with **different value constraints and side effects**; it is merely a *matching* choice, not a proof that the two methods are equivalent.

### 3.3. Type 3: A Single Guard Changes the Length of Shared Runs

```java
static String cleanA(String raw) {
    String text = raw.trim();
    return text.toLowerCase(java.util.Locale.ROOT);
}

static String cleanB(String raw) {
    if (raw == null) return "";
    String text = raw.trim();
    return text.toLowerCase(java.util.Locale.ROOT);
}
```

Both methods share the last two statements, yet `cleanB(null)` returns `""` while `cleanA(null)` throws NPE. If CPD reports only the **shared token run** and a reader refactors away the guard to "unify code", they introduce a real bug. If the token threshold exceeds the shared portion, CPD may **stay silent**, even though copying clearly occurred.

### 3.4. Type 4: Identical Behavior Yet Different Token Sequences

```java
static boolean isEvenA(int x) {
    return x % 2 == 0;
}

static boolean isEvenB(int x) {
    return (x & 1) == 0;
}
```

For **every Java `int`**, both return `true` for even numbers and `false` for odd numbers, including negatives. Yet modulo and bitwise syntax differ. CPD is not a tool for asserting these two methods are equivalent; proving a behavioral property requires semantic reasoning or specialized tools.

## 4. At Which Layer of the Static Analysis Pipeline Does CPD Operate?

Conceptually, a token-based detector follows these steps:

```mermaid
flowchart TD
    A["Select Java files in scope"] --> B["Lexing: token stream with source locations"]
    B --> C["Optional normalization: names/literals/metadata"]
    C --> D["Find duplicate token runs meeting threshold"]
    D --> E["Group matching regions and attach file/line"]
    E --> F["CPD report: duplicate sites, token count, source snippet"]
    F --> G["Review: refactor needed? same semantics?"]
```

This is a **role-explaining diagram**, not a commitment to the internal algorithm of every CPD version. Tools may employ different data structures and optimizations for efficient matching; what matters to report readers is that **token sequences and normalization rules** dictate matches, rather than a whole-program proof of behavioral equality.

### 4.1. What Is a Token?

Given source:

```java
int total = price + fee;
```

A lexer might produce the conceptual sequence:

```text
KEYWORD(int), IDENT(total), OP(=), IDENT(price), OP(+), IDENT(fee), SEMI(;)
```

Whitespace and many comments are typically omitted from code-token comparison. How **literals**, identifiers, annotations, escape sequences, and lexical errors are handled depends on the **Java lexer and options in use**. Never equate token counts with **line counts**, **statement counts**, **AST nodes**, or **algorithmic complexity**.

### 4.2. Components Needed in a CPD Report

A typical duplication finding may include **match length in tokens**, **list of file/line/column occurrences**, and the **shared source excerpt**. One sequence may appear in three files; do not automatically count that as three independent runtime bugs. A duplication report presents **evidence about code representation**, while reviewers determine whether there is **maintenance debt** worth fixing.

### 4.3. How Does CPD Differ from AST, CFG, and Dataflow Analyzers?

| Technique | Analysis Target | Typical Questions Answered |
| --- | --- | --- |
| **CPD/token clone detector** | Token streams of source regions. | Do two code regions match beyond a threshold? |
| **AST-based rules** | Syntax trees, constructs, resolved names/types. | Is a notable syntactic pattern or structure present? |
| **CFG/reachability** | Possible control-transfer branches. | Which edges can reach a statement? |
| **Dataflow/abstract interpretation** | States, values, taint, nullness, joins. | Can a value be `null` or reach a sink? |
| **Symbolic execution/solvers** | Path constraints and symbolic states. | Is there a witness input triggering the modeled failure? |
| **Semantic equivalence checking** | Program semantics/observable properties, assumptions. | Are two programs equivalent within a defined scope? |

A tool suite may **combine multiple techniques** in one pipeline, yet never treat CPD as a rule set that proves null safety, detects SQL injection, or understands all polymorphic calls. Seeing two duplicate SQL snippets in CPD is a **review signal**, not yet proof of a security vulnerability.

## 5. Same Tokens Yet Different Semantics: First Java Counterexamples

The gap between **a method's written text** and **bindings resolved by the compiler** is a critical boundary when reading CPD.

### 5.1. Two `compute()` Bodies Match Tokens, Yet `reader` Differs in Class

```java
class FixedReader {
    int read() { return 2; }
}

class CounterReader {
    private int counter;
    int read() { return ++counter; }
}

class FixedReport {
    private final FixedReader reader = new FixedReader();

    int compute() {
        int first = reader.read();
        int second = reader.read();
        return first + second;
    }
}

class CounterReport {
    private final CounterReader reader = new CounterReader();

    int compute() {
        int first = reader.read();
        int second = reader.read();
        return first + second;
    }
}
```

Both `compute()` bodies from `{` to `}` **match tokens completely**. However:

```text
new FixedReport().compute()   -> 2 + 2 = 4
new CounterReport().compute() -> 1 + 2 = 3
```

With `CounterReader`, each `read()` also **mutates `counter` state**; with `FixedReader`, no such effect happens. Whether CPD flags this region depends on **token thresholds and matching scope**, yet even when detected accurately, CPD **does not prove** the two methods are interchangeable.

**Right reasoning:** resolve `reader` to its corresponding field/type, inspect `read()` implementations and side effects. That is the job of **name/type resolution, call graphs, and effect analysis**, not CPD's copy-paste token matching.

### 5.2. Calls with Identical Names Can Select Different Overloads

```java
class TextPrinter {
    String convert(String text) { return text; }
}

class NumberPrinter {
    String convert(int number) { return Integer.toString(number); }
}
```

If two caller bodies both contain `return printer.convert(value);` while the static type of `printer` or `value` differs, **compile-time overload resolution** can pick a different method. Even with identical text, the invoked method can return different values, throw different exceptions, or perform different side effects.

This difference can also appear with **generics, bridge methods, overridden methods, autoboxing, and varargs**. Looking only at a call's token string cannot fully determine interprocedural semantics.

### 5.3. Same `==` Yet Reference vs. Primitive Types

```java
static boolean sameNumber(int left, int right) {
    return left == right;
}

static boolean sameReference(String left, String right) {
    return left == right;
}
```

`left == right` matches tokens. For `int`, `==` compares **numeric value**; for two `String` references, `==` compares **reference identity**, not character content. `new String("hi")` and another `String` with identical characters can yield `false` with `==`.

If a refactor collapses both into a shared abstraction without considering type semantics, it can corrupt logic. CPD does not verify operator semantics after symbol/type binding.

### 5.4. Different Annotations or Contracts Change Validity Conditions

One method with a `@NonNull` contract or an active validator may only be called where input has already been checked; another method with an identical body may receive raw network input. **Identical method bodies** do not imply both entry points share the same preconditions. When an annotation is mere metadata without an active checker/guard, never assume it enforces runtime guarantees either.

## 6. Different Tokens Yet Potentially Equivalent Behavior

The converse matters too: CPD may **not flag** two implementations computing the exact same result.

### 6.1. `if/else` vs. Library Method

```java
static int maxByBranch(int a, int b) {
    if (a >= b) return a;
    return b;
}

static int maxByLibrary(int a, int b) {
    return Math.max(a, b);
}
```

For **`int` inputs**, both versions return identical values. However, invoking a method (`Math.max`) instead of branching inline can alter **debugging stack traces** or aspects outside the chosen observable property. Proving *return-value equivalence* **does not by default** prove all program behaviors are equivalent in every context.

### 6.2. Loops vs. `Arrays.stream(...).sum()`

```java
static int sumLoop(int[] values) {
    int sum = 0;
    for (int value : values) {
        sum += value;
    }
    return sum;
}

static int sumStream(int[] values) {
    return java.util.Arrays.stream(values).sum();
}
```

Within scope of **a non-null `int[]` array not mutated concurrently by another thread**, observing **the Java `int` sum**, both methods compute the sum of elements. `int` addition wraps according to Java rules; reordering additions of the **`int` addition operator** yields the same result modulo \(2^{32}\). Yet never inflate that claim into *full behavioral equivalence* if `values` is `null`, concurrent mutation occurs, performance matters, or other pipelines have side effects.

CPD may only see scattered tokens without a long enough shared run; it is not designed to conclude these two algorithms match.

### 6.3. Search Loops vs. Library APIs

```java
static boolean containsLoop(java.util.List<String> values, String wanted) {
    for (String value : values) {
        if (java.util.Objects.equals(value, wanted)) return true;
    }
    return false;
}

static boolean containsLibrary(java.util.List<String> values, String wanted) {
    return values.contains(wanted);
}
```

The two methods **cannot be assumed equivalent for every custom `List`**: `List.contains` can be overridden with custom behavior, and `iterator()` could have different effects/exceptions than `contains`. For a standard `ArrayList` without concurrent modification obeying `List`'s contract, membership results match. This counterexample teaches an important principle: **equivalence depends on API contracts and implementation sets**, not merely method-name intent.

### 6.4. You Cannot Replace Proof with a Few Test Inputs

Running `maxByBranch(3,5)` and `maxByLibrary(3,5)` and getting the same answer shows only **one case**. Over the finite yet vast `int` space, testing a few values does not prove general equivalence. For two very simple methods, case analysis on `a >= b` and `a < b` suffices; for large programs with heap, exceptions, I/O, and concurrency, general equivalence proofs can be hard or impossible.

**Do not judge CPD's quality by "must find all behaviorally equivalent code pairs"**: that is not the goal of a token-based tool.

## 7. Subtle Semantic Differences That Refactors Easily Miss

### 7.1. Expression Evaluation Order and Side Effects

Java specifies **left-to-right operand evaluation order**. Even for mathematically commutative operations, two expressions swapping calls with side effects can behave differently.

```java
class Counter {
    private int value;

    int next() { return ++value; }

    int leftFirst() {
        return next() * 10 + next();
    }

    int rightFirst() {
        return next() + next() * 10;
    }
}
```

On **two fresh instances** with `value = 0`, `leftFirst()` returns `1 * 10 + 2 = 12`, whereas `rightFirst()` returns `1 + 2 * 10 = 21`. The bodies look quite similar in tokens, yet **which coefficient binds to the first vs. second call** differs. You cannot refactor using algebraic commutativity while ignoring side effects.

### 7.2. `&&` Differs from `&` on Booleans

```java
static boolean safeGuard(String s) {
    return s != null && s.length() > 0;
}

static boolean unsafeGuard(String s) {
    return s != null & s.length() > 0;
}
```

When `s == null`, the first method returns `false` via **short-circuiting**, while the second can throw NPE because `&` on booleans evaluates both operands. A detector treating regions differing by **one operator token** as clones cannot assert identical behavior. If someone refactors `&` to `&&` or vice versa, semantic analysis is required.

### 7.3. Order of Validation and Dereference

```java
static int before(String input) {
    java.util.Objects.requireNonNull(input, "input");
    return input.length();
}

static int after(String input) {
    int length = input.length();
    java.util.Objects.requireNonNull(input, "input");
    return length;
}
```

When `input == null`, both throw NPE, yet **at different locations** with different messages/stack traces. A rule checking **guarded dereferences** evaluates them differently. Do not extract "shared validation" in a way that moves guards if contracts require fail-fast behavior with a specific message.

### 7.4. Overflow, Integer Division, and Type Conversions

```java
static int avgA(int a, int b) {
    return (a + b) / 2;
}

static int avgB(int a, int b) {
    return a + (b - a) / 2;
}
```

Both expressions appear to compute an **average**, yet **are not equivalent for all Java `int`s**. For `a = Integer.MAX_VALUE, b = Integer.MAX_VALUE`, `avgA` overflows on addition before division and returns a different result from `avgB`. Even `avgB` can overflow on subtraction for other pairs. A mathematical integer model ignoring overflow reaches false conclusions about Java equivalence.

**Note:** this example does not propose a universally overflow-safe average implementation; it demonstrates the need to examine **overflow and evaluation order** when judging clones/refactors.

### 7.5. `null`, Autounboxing, and Overloads

```java
static int countPrimitive(int x) { return x + 1; }
static int countBoxed(Integer x) { return x + 1; }
```

For non-null `Integer` values, both versions compute the same result. Yet `countBoxed(null)` throws NPE due to **unboxing**, whereas `countPrimitive` cannot accept `null` at its parameter type. **Identical body tokens** do not justify ignoring input-domain and failure-behavior differences.

### 7.6. Concurrency, `synchronized`, and Shared State

```java
class Accumulator {
    private int count;

    synchronized int addSynchronized() { return ++count; }
    int addUnsynchronized() { return ++count; }
}
```

`return ++count;` matches tokens, yet **synchronization** alters the set of observable behaviors under concurrent thread access. Never extract an unsynchronized helper and call it from both methods without verifying **locks, visibility, and atomicity**. CPD does not perform equivalence proofs under the **Java Memory Model**.

## 8. Token Normalization: Higher Recall Also Raises Noise

CPD can offer settings to **ignore or normalize certain elements of the token stream**; exact option names and behaviors must be verified against your tool version. In principle, dropping each distinction **expands the set of clone candidates**, yet can also make semantically unrelated snippets look alike.

### 8.1. Ignoring Identifier Differences

```java
static int finalPrice(int price, int tax) {
    int total = price + tax;
    return total;
}

static int finalAmount(int amount, int fee) {
    int result = amount + fee;
    return result;
}
```

An **ignore identifiers** setting makes both snippets match after normalization. This helps catch copy/paste with bulk variable renaming. However, two distinct identifiers may carry **different contracts, aliases, or bound objects**. Clone detection is a **review prompt**, not a verdict that names can be swapped arbitrarily.

### 8.2. Ignoring Literal Differences

```java
static boolean isAdult(int age) {
    return age >= 18;
}

static boolean isSenior(int age) {
    return age >= 65;
}
```

If the detector normalizes **numeric literals**, bodies differing only in `18` and `65` may be treated as similar. Yet `isAdult(30)` returns `true` while `isSenior(30)` returns `false`. Those two cutoffs may represent **separate business rules**; matching tokens after literal normalization **does not justify merging them into one policy**.

A safe extraction might only share a helper **with an explicit threshold parameter** when both truly belong to the same rule family; sometimes keeping them **separate** preserves independent change.

### 8.3. Ignoring Annotations or Comments

Comments generally do not change Java runtime semantics, yet may carry **contract documentation, suppressions, tool metadata**, or ownership markers. Annotations can be read by compilers, annotation processors, or frameworks to drive **generated code, validation, dependency injection, or access control**. Hence if a matching mode **ignores annotations**, it widens source-duplication matching without **proving ignored annotations are behaviorally inert**.

Illustrative example:

```java
// Two methods share identical bodies, yet external behavior may differ.
@Transactional
void saveOrder(Order order) {
    repository.save(order);
}

void saveOrderWithoutAdvice(Order order) {
    repository.save(order);
}
```

`@Transactional`, `Order`, and `repository` here represent APIs/frameworks **outside plain JDK**. If a transaction interceptor actually runs on the first method, the two methods **can behave differently** on errors, rollbacks, locks, or composition. CPD seeing identical bodies does not verify identical AOP behavior; conversely, **an annotation's presence alone does not guarantee** an interceptor runs on every path (e.g., self-invocation in proxy-based AOP).

### 8.4. Stronger Normalization Demands More Context Review

| Matching Choice | Detection Benefit | Confusion Risk to Check |
| --- | --- | --- |
| Keep identifiers and literals | Fewer loose matches. | Misses copy/paste with renamed vars or changed constants. |
| Normalize identifiers | Finds bulk-renamed clones. | Variables at the same token slot have different bindings. |
| Normalize literals | Spots code patterns using different values. | Constants represent distinct business rules. |
| Ignore annotations | Sees similar bodies despite differing metadata. | Framework/compiler behaviors may diverge. |
| Lower token threshold | Detects shorter snippets. | Lots of boilerplate, getters, common idioms. |
| Raise token threshold | Focuses on long repetitions. | Overlooks short yet critical copies. |

Not every option in this table shares the same name or availability across all CPD versions. The table aims to **clarify technical trade-offs** for reading and testing a specific configuration.

## 9. Token Thresholds and Interpreting CPD Reports

### 9.1. Thresholds Are Not Line Counts

Suppose the tool is configured with a **minimum threshold of \(M\) tokens**. A code region with only 12 lexer tokens will generally **not be reported as duplicate** if the minimum exceeds that length; adding spaces or splitting one line into five **does not automatically add code tokens**.

Lowering the threshold from 100 to 30 tokens across a large Java codebase can surface many matches around `if`, `try/catch`, validation, and short idioms. Raising from 30 to 100 removes many short copies from reports. That is a **change in detection criteria for duplication**, not proof code became cleaner or less buggy.

### 9.2. Illustrative Report Example

```text
CPD DUPLICATION (illustrative, not a specific tool output)
Token span: 84
Occurrences: 2
  src/main/java/example/InvoiceService.java:40
  src/main/java/example/ReceiptService.java:76
Preview: validation + lookup + result construction
```

Most certain takeaway: **under the configured tokenization and matching policy**, an 84-token region was matched across two locations. It **does not say** those 84 tokens contain a bug, must be deleted, or share identical runtime contracts.

### 9.3. One Clone Group Does Not Equal Multiple Bugs

If a token sequence appears in three places, a detector may display one **group with three occurrences**, or pairwise combinations depending on report format. Never convert occurrence counts directly into **vulnerability counts**, **mandatory refactoring tasks**, or **security severity**. Sometimes three copies serve independent systems; sometimes one shared utility resolves them cleanly.

### 9.4. Why Duplicated-Line Counts Should Not Be the Sole Quality Score

- Changing token normalization or thresholds shifts duplication counts **without editing source**.
- Moving code into generated sources or altering include/exclude paths changes **sample scope**.
- Extracting a shared function can cut duplication while increasing **coupling** or obscuring domain differences.
- A short duplicated snippet holding a **security flaw** can matter greatly even below CPD's threshold.
- A long block of auto-generated code may not deserve manual refactoring priority.

When tracking CI trends, record **CPD version, language, threshold, normalization mode, file scope, and measurement method**. Comparing metrics without those conditions easily misleads.

## 10. Should Reported Clones Be Refactored?

CPD supplies a **signal of structural repetition**, not an **immediate mandate to extract a function**. A refactoring decision can follow this order:

1. **Verify the real overlap:** read both regions together with surrounding code, not just preview snippets.
2. **Identify why it repeats:** accidental copy/paste, genuinely shared business rule, framework-mandated contract, generated code, or deliberate independence?
3. **Compare semantics:** inputs, nullness, exceptions, side effects, transaction boundaries, logging, concurrency, return values.
4. **Assess change co-evolution:** will these fragments always change together, or do two domains merely **coincide today**?
5. **Choose an abstraction if warranted:** helper, strategy, generics, template method, utility, or no refactor.
6. **Add regression tests:** verify both shared behavior to preserve and **intentional differences that must remain**.

### 10.1. When Might Extracting a Helper Be Beneficial?

Both methods enforce a **single business rule** expected to evolve together; share the same API contract; do not depend on distinct side effects/transactions; and yield a helper with a clear name and parameters. Extraction lets you fix bugs in one place, reduces *drift*, and aids testability.

### 10.2. When Might Keeping Duplication Be Better?

Two modules may happen to share a formula today while belonging to **separate ownership or release cadences**, or have diverging validation/error rules; a shared helper could couple them into unwanted lockstep changes. A few short lines of framework-mandated boilerplate are sometimes far more readable than a flag-ridden abstraction created solely to lower duplication metrics.

### 10.3. Parameterized Abstractions Must Not Erase Contract Differences

```java
static boolean withinAgeLimit(int age, int minAge) {
    return age >= minAge;
}

static boolean adult(int age) {
    return withinAgeLimit(age, 18);
}

static boolean senior(int age) {
    return withinAgeLimit(age, 65);
}
```

This extracts the **comparison mechanism** while keeping **separate business thresholds**. It is not always better than two one-line expressions; value arises only when the abstraction is meaningful, reusable, and keeps rules clear. Naming `adult`/`senior` also distinguishes domains far better than collapsing into one method with an opaque boolean flag.

### 10.4. Optimizing Duplication Metrics Can Worsen Design

An anti-pattern is creating a method controlled by piles of flags:

```java
// Illustrative structure needing review: too many confusing flags.
static Result process(Request request,
                      boolean enableAudit,
                      boolean strictMode,
                      boolean retry,
                      boolean useCache) {
    // ... chains of conditional branches
    return null; // illustrative placeholder, not a real implementation.
}
```

`Request` and `Result` are illustrative types only; the snippet above **is incomplete**. It highlights a hazard: merging duplicated code from distinct contracts into one flag-heavy function can **increase branching, hurt readability, and permit invalid configuration combinations**. CPD does not score whether an abstraction accurately reflects the domain.

## 11. Safe Refactoring: Separate Shared Mechanics, Keep Business Boundaries

A practical approach is to first **freeze behavior** with tests, then extract only what is genuinely shared. Consider two services formatting display names with different input policies:

```java
static String formatForReport(String name) {
    java.util.Objects.requireNonNull(name, "name");
    String normalized = name.trim();
    return normalized.toUpperCase(java.util.Locale.ROOT);
}

static String formatForPreview(String name) {
    if (name == null) return "(unknown)";
    String normalized = name.trim();
    return normalized.toUpperCase(java.util.Locale.ROOT);
}
```

Both functions share the **last two normalization lines**, yet differ on `null` contract: `formatForReport(null)` throws NPE, whereas `formatForPreview(null)` returns `"(unknown)"`.

### 11.1. Wrong Extraction: Accidentally Erasing Distinct Contracts

```java
// Wrong if used to replace both APIs without preserving preconditions:
static String normalizeEverything(String name) {
    if (name == null) return "(unknown)";
    return name.trim().toUpperCase(java.util.Locale.ROOT);
}
```

If `formatForReport` is replaced by `normalizeEverything`, `null` **is no longer rejected**. That is a behavioral change, even though non-null inputs match. A reviewer looking only at CPD findings might miss this risk.

### 11.2. Right Extraction: Factor Only Steps Sharing Preconditions

```java
private static String normalizeNonNull(String name) {
    return name.trim().toUpperCase(java.util.Locale.ROOT);
}

static String formatForReport(String name) {
    java.util.Objects.requireNonNull(name, "name");
    return normalizeNonNull(name);
}

static String formatForPreview(String name) {
    if (name == null) return "(unknown)";
    return normalizeNonNull(name);
}
```

In this example, `normalizeNonNull` is only invoked after a guard or `requireNonNull`. The **helper precondition** is `name != null`; both callers preserve their prior `null` handling. This refactor preserves the **observable behavior of both APIs** within the example's scope, without proving all similar refactors are automatically sound.

### 11.3. Tests Should Check Both Shared and Divergent Cases

| Input | `formatForReport` | `formatForPreview` | What It Protects |
| --- | --- | --- | --- |
| `" Ada "` | `"ADA"` | `"ADA"` | Shared normalization mechanics. |
| `""` | `""` | `""` | No extra invented validation. |
| `null` | Throws NPE at guard | `"(unknown)"` | Distinct nullness contracts remain intact. |

Checks can run via unit tests, yet watch for side effects, callbacks, exception messages, and transaction boundaries in real code. **Safe refactoring** does not mean merely that two happy-path inputs still return the same string.

## 12. Duplicate Code and Security Risk Are Two Different Signals

One value of clone detection is highlighting **a defect that may have been copied** into multiple spots. Yet **duplicate code is not a vulnerability by definition**; conversely, a vulnerability can sit in one very short line with no clone meeting threshold.

### 12.1. Two Copies of a SQL Anti-Pattern

```java
static void findUser(java.sql.Statement statement, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
    statement.executeQuery(sql);
}

static void findOrder(java.sql.Statement statement, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM orders WHERE owner = '" + userInput + "'";
    statement.executeQuery(sql);
}
```

CPD with suitable literal normalization can recognize **similar code structure** if the match reaches threshold. Yet a CPD alert only indicates *structural similarity*. A **taint analyzer** is needed to see whether `userInput` is an **untrusted source**, flows into **SQL text**, and executes via `Statement.executeQuery` on a **feasible path**.

If both methods are called with HTTP input, a SQL injection bug may exist **in both**. Yet if one method only receives internal strings restricted by an allowlist, risk conclusions differ. **Never label an entire clone group High Security merely because string concatenation appears** without verifying source–sink–path.

### 12.2. Non-Duplicate Code Can Still Carry the Same Risk

```java
// Pattern A: direct concatenation with + operator
String sqlA = "SELECT * FROM users WHERE name = '" + userName + "'";

// Pattern B: built with StringBuilder
StringBuilder sqlB = new StringBuilder("SELECT * FROM users WHERE name = '");
sqlB.append(userName).append("'");
```

Both expressions can carry **the same untrusted source** into SQL text. CPD may not match them due to differing tokens, yet an analyzer modeling `StringBuilder.append` and SQL sinks can detect both. This is the **boundary between a duplicate detector and a dataflow security analyzer**.

### 12.3. Refactoring Buggy Clones Without Fixing the Bug Is Insufficient

If two SQL-concatenating methods are merged into one helper:

```java
static String sqlWithUserInput(String table, String userInput) {
    return "SELECT id FROM " + table + " WHERE name = '" + userInput + "'";
}
```

Duplication drops, yet **injection risk remains**, and even adds risk if `table` is externally influenced. Never use a drop in CPD findings as proof a security flaw was fixed.

### 12.4. Pass SQL Values via Placeholders, SQL Structure via Allowlists

```java
static void findByName(java.sql.Connection connection,
                       String userInput) throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (java.sql.PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, userInput);
        try (java.sql.ResultSet result = ps.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getLong("id"));
            }
        }
    }
}
```

`PreparedStatement` with placeholders separates **data values** from **SQL structure**. If `sql` structure is still built with `"ORDER BY " + userInput`, calling `prepareStatement` **does not make the structural part safe**; when dynamic columns or keywords are needed, choose from an **allowlisted set of constant identifiers**.

### 12.5. Lesson on Review Prioritization

| Situation | CPD Assessment | Appropriate Security Action |
| --- | --- | --- |
| Two methods share the same SQL injection pattern | May report duplicate. | Fix all source–sink paths, do not just extract a helper. |
| SQL injection occurs once in a short snippet | May stay silent. | Taint/SAST rules must still inspect it. |
| Two parameterized SQL queries using `PreparedStatement` | May report duplicate. | Do not automatically treat duplicates as vulnerabilities. |
| Two snippets with different tokens posing the same SQL risk | May stay silent. | Analyze dataflow and runtime context. |

CPD supports **spotting repetitive patterns for maintenance review**, while security analyzers require **property-specific vulnerability evidence**. The two tools **complement** each other rather than replacing one another.

## 13. Generated Code, Frameworks, and Libraries: What Belongs in CPD?

### 13.1. Generated Code Can Duplicate Heavily Due to Templates

DTOs from schemas, mappers, REST clients, or serializers can contain many identical fragments because **generators emit identical templates**. Running CPD directly on generated sources can flood reports with clones of little manual refactoring value.

Yet excluding generated code from CPD **does not mean** excluding it from all other static analyses. A generated mapper can pass **untrusted** data from an HTTP DTO into a query builder; if a taint analyzer drops generated code from dataflow as well, it can **miss real risks**. Scope policies must separate **clone detection** from **security dataflow**.

### 13.2. Build-Time Generated Source Differs from Runtime Proxies

| Code Form | Present in Source Scans? | Present in Bytecode Scans? | CPD Impact |
| --- | --- | --- | --- |
| Hand-written source | Yes, if included. | Present in bytecode if build succeeds. | Regions can be matched. |
| Build-generated source | Only **after generation step**. | Usually present once compiled. | Can trigger many template clones. |
| AST/bytecode transformation | Pre-transform source may differ from final code. | Post-compile artifacts carry effects. | Source CPD does not see transformed structure. |
| Runtime proxies / dynamic classes | Usually absent from source tree. | May not exist when scanning build artifacts only. | Cannot catch runtime-generated code automatically. |

CPD typically operates on **specified source files**, rather than interpreting runtime proxy intent to prove semantic clones. If generated code is excluded, document it as a **clone-detector noise-reduction policy**, not a claim that framework runtime code cannot fail.

### 13.3. Annotations, Aspects, and Transactions Can Alter Behavior

```java
// Conceptual framework example: metadata and lifecycle differ.
@Transactional
void transferA(Account account) {
    repository.save(account);
}

void transferB(Account account) {
    repository.save(account);
}
```

CPD may report identical bodies, yet the framework can apply **transaction boundaries, rollbacks, or interceptors** on the first method when properly configured and invoked through a proxy. When refactoring, never strip annotations or move methods in ways that bypass interceptors. Nor assume merely adding an annotation guarantees transactions run on all direct Java calls.

### 13.4. Third-Party Libraries and Ownership

A vendored library in source may contain clones for historical reasons. Refactoring it manually can hinder upstream upgrades, create a fork, or break compatibility. Weigh **source ownership**, dependency upgrade plans, and review responsibility. CPD only provides duplication evidence; it does not decide **where an organization has authority or capability to edit**.

### 13.5. Pick Scope Fitting the Measurement Goal

To measure **team-authored code duplication**, focus on defined `src/main/java` with clear generated-code rules. To assess **product-wide vulnerability detection**, inspect full **artifacts, dependencies, entry points, generated implementations, and framework models** for the relevant rules. Never apply one blind exclusion list across every checker.

## 14. Redefining False Positives and False Negatives for CPD

In a SAST rule like **null dereference**, a false positive means the tool flags a possible NPE where no feasible runtime path exists within defined scope. For CPD, the primary target is **finding clones per a chosen definition and config**, not proving runtime errors.

### 14.1. Two Kinds of "False Positive" Often Confused

**(A) False positive against the chosen clone definition:** the tool flags a pair not meeting the **duplication criteria defined by the organization**, perhaps due to normalizer, parser error, or unexpected rule matching.

**(B) Accurate CPD finding that is not worth refactoring:** two fragments truly share enough matching tokens, yet are framework boilerplate or belong to two domains meant to evolve independently. This **is not necessarily a detector false positive**; it is **noise relative to a code-maintenance goal**.

### 14.2. Two Kinds of "False Negative" Also Differ

**(A) Missing a clone of the type CPD was configured to detect:** e.g., two long repeated token runs where one file was accidentally excluded; this is a scope or pipeline gap.

**(B) Failing to detect Type 4 semantic clones:** two algorithms with differing tokens yet identical behavior. This **is not automatically a defect of token-based CPD**, as it lies outside tool goals. Detecting semantic clones requires different techniques, and even those tools must state assumptions and thresholds.

### 14.3. A Clone-Detector Quality Evaluation Matrix

| Case | Goal-Based Oracle | Expectation |
| --- | --- | --- |
| Two long bodies matching tokens | Type 1 / exact minimum match. | **Must detect** if both in scope and above threshold. |
| Two bodies copied with renamed identifiers | Type 2 under name normalization. | **Must detect** if config supports it and above threshold. |
| `Math.max` vs. ternary | Semantic return-value equivalence. | **Do not require CPD** to report. |
| Two generated DTOs sharing templates | Token matches, yet intentionally excluded. | **Absent from CPD reports per policy**; does not imply skipping other SAST. |
| Two methods matching tokens with differing field bindings | Token clone, differing behavior. | **May be reported as clone**; review must not infer equivalence. |
| A long clone in a new file | CI scope test. | Must appear if new file is in scope and config unchanged. |

Separating the **detection oracle** from the **refactoring decision** keeps teams from demanding capabilities outside the tool's purpose while still verifying the detector works as promised.

### 14.4. Fewer Findings Does Not Mean Improvement

A config change raising the threshold from 50 to 150 tokens makes duplication alerts disappear. That **does not delete duplicated code**, only shifts **observation granularity**. Similarly, disabling CPD for an entire package beautifies dashboards without resolving maintenance debt. When reviewing quality gates, demand visibility into **policy changes, scanned regions, and clone fixtures that must still trigger**.

## 15. Integrating CPD into IDE, Build, and CI

### 15.1. Adoption Path Considerations

- **IDE / pull request:** spot fresh copy-paste early, inspect matching spans in context, and judge whether extracting a helper fits.
- **Build:** run duplicate detection with defined threshold and scope; emit reports for joint review alongside other analyses.
- **CI:** verify duplication does not grow beyond policy, compare against baseline, or block significant new clones—while confirming the tool ran and reports are complete.
- **Architectural review:** decide between keeping abstractions vs. justified duplication, weighing behavior and ownership.

### 15.2. Illustrative CPD Configuration, Not a Real Schema

```yaml
# PSEUDO-CONFIG: for policy design thinking, not directly executable.
cpd_policy:
  language: java
  source_roots:
    - src/main/java
  excluded_roots:
    - generated-sources
  minimum_matching_tokens: 90
  normalize_identifiers: false
  normalize_literals: false
  format: report
  fail_on_new_duplicates: true
```

YAML keys such as `minimum_matching_tokens`, `normalize_literals`, and `fail_on_new_duplicates` **are not claims about PMD CLI flags or file schemas**. They express choices a real pipeline must establish: **language, threshold, scope, normalization, output, and gate policy**.

### 15.3. Principled CLI Usage

Example operational steps when running an installed CPD version:

```text
1. Identify the PMD executable/version and CPD subcommand.
2. Consult CLI help for that exact version.
3. Select Java source directories, encoding, and min-token threshold.
4. Configure identifier/literal normalization and excludes if supported.
5. Run on sources of a known revision.
6. Archive file/line/token reports and check full exit status.
7. Apply review / new-duplicate gate policies (if integrated).
```

Avoid pasting fixed commands without checking versions: CLI syntax, option placement, and output formats **can change** across PMD/CPD releases and build plugins. When learners practice on their own machines, inspect `--help` from the installed version or its official docs.

### 15.4. Why Pin Parameters When Tracking Trends?

| Property to Record | Impact on Results |
| --- | --- |
| CPD/Java parser version | Can alter tokenization, new syntax support, or report format. |
| `minimum tokens` | Determines which short/long blocks appear. |
| Normalization policy | Changes Type 1/Type 2 match scope. |
| Source roots + excludes | Changes file counts and covered code areas. |
| Encoding, line endings, generated sources | Can affect source reading, locations, or scope. |
| Build/revision | Explains new clones from source changes. |
| Baseline/gate policy | Governs which findings fail CI, not whether CPD detected them. |

For example, "40% fewer duplicate lines" is meaningless if last week scanned generated sources and this week excluded them, or if the token threshold changed. Track technical debt using a **consistent yardstick**.

### 15.5. CPD Does Not Replace Security Rule Quality Gates

Even if CPD detects zero new clones, a project can still introduce SQL injection, NPEs, or reflection-based taint flows. Combine tools **by property**: CPD for duplication, compiler/type checking for syntax/types, nullness/dataflow analyzers for defects, and security analyzers for sources–sinks. Each tool carries its own **detection limits, false alerts, and blocking policies**.

## 16. Testing CPD Configuration with Both Must-Match and Optional Cases

When adding CPD to CI, a key question is **whether the detector actually runs and enforces the chosen policy**. An effective verification uses a dedicated **Java source fixture suite** with clear oracles. Because CPD relies on token sequences and thresholds, fixtures must be long enough, sit in exact source roots, and run against the **pinned tool version**.

### 16.1. Distinguish Three Oracle Groups

1. **`REQUIRED_CLONE`:** two regions must match under the *token-matching semantics of the tested config*. If absent, check scope, parser, threshold, and tool execution.
2. **`EXCLUDED_BY_POLICY`:** regions that would duplicate yet are **intentionally excluded** from clone reports, e.g., generated sources. Silence here reflects **scope policy**, not proof no duplication exists.
3. **`NOT_REQUIRED_TO_MATCH`:** two segments with shared behavior yet distinct tokens, or shorter than threshold. **Silence is expected**; do not cite this to claim CPD is weak when semantic equivalence is not its job.

The best positive control is a **Type 1 pair exceeding the threshold** with obvious copy/paste; it confirms the detector works independently of normalization flags.

### 16.2. Test Matrix with Hypothetical Threshold

Suppose policy sets threshold \(M=80\) tokens; this number is **illustrative**, not a universal recommendation for all projects.

| Fixture | Input Condition | CPD Oracle | Why? |
| --- | --- | --- | --- |
| `clone-exact-long` | Two regions > 80 identical code tokens, both in scope. | **Must report** a matched group/span. | Type 1 positive control. |
| `clone-renamed-long` | Two long regions differing only in identifiers, with normalization enabled for it. | **Must report** if normalization confirms alignment. | Tests Type 2 per configuration. |
| `clone-short` | Overlap shorter than 80 tokens, outside any longer match. | Not required to report. | Tests length threshold. |
| `clone-generated-excluded` | Generated code with large overlap excluded by policy. | Absent from effective CPD report. | Tests file scope. |
| `semantic-max` | Ternary vs. `Math.max(int,int)`. | Not required to report. | Semantic equivalence does not imply token clone. |
| `same-body-diff-binding` | Identical body tokens, differing field types, >= 80 tokens. | May have to report **per token policy**. | Do not infer identical behavior from match. |
| `new-source-in-scope` | New clone pair in a newly CI-added Java folder. | Must report if meeting threshold. | Guards against accidentally narrow scope. |

**Watch out:** if identifier/literal normalization is configured differently, expected findings can shift. Tests must specify the **configuration**; do not demand all detectors match identical pairs across every mode.

### 16.3. A Two-Way Test Pipeline

```text
Stage 1. Prepare fixtures + source roots
   -> confirm required files are actually present

Stage 2. Run CPD with pinned version + language + threshold + normalization
   -> confirm tool exits cleanly without skipping files on lexer errors

Stage 3. Assert positive controls
   -> clone-exact-long pair is reported
   -> if ignore-identifiers mode is active, clone-renamed-long is reported

Stage 4. Assert scope/threshold controls
   -> excluded generated region is absent per policy
   -> do not require semantic-max to be reported

Stage 5. Evaluate quality gate
   -> determine whether report introduces blocking findings
   -> separate tool-execution failures from "no duplicates"
```

If you assert only `0 duplicates`, a pipeline **not running CPD**, **skipping all sources**, or **raising thresholds excessively** can also PASS. Keeping positive controls catches **disabled quality guardrails**.

### 16.4. Re-Run Oracles Whenever Thresholds Change

Raising thresholds can drop previously matched snippets below cutoff. Positive-control fixtures must **be updated** to stay above the new threshold, or policy must explicitly state which clones the higher threshold ignores. Never adjust thresholds just to turn CI green and call that **eliminating duplication**.

### 16.5. Not Every Clone Group Must Block Merges

In a project, some duplicated code may be **approved to remain distinct** due to API contracts, ownership, or generated sources. A policy can grant a narrow exception on a **specific finding/group** while still flagging significant new clones. Verify **the excepted finding is suppressed** while **other clones under the same rule/threshold still report**, matching exception-testing principles of other quality gates.

## 17. Independent Java Practice: Matching Bodies, Divergent Behavior

The following program compiles with a **standard JDK**. It illustrates three boundaries: **(1) `compute` bodies match tokens yet bindings differ; (2) distinct syntax yields identical `max` results; (3) a single operator token alters behavior on `null`.** This is a **semantic lab**, not a CPD implementation; no PMD/CPD calls reside inside it.

Save as `CloneBoundaryDemo.java`:

```java
public class CloneBoundaryDemo {
    static class ConstantReader {
        int read() { return 2; }
    }

    static class CountingReader {
        private int count;
        int read() { return ++count; }
    }

    static class FixedReport {
        private final ConstantReader reader = new ConstantReader();

        int compute() {
            int first = reader.read();
            int second = reader.read();
            return first + second;
        }
    }

    static class CountingReport {
        private final CountingReader reader = new CountingReader();

        int compute() {
            int first = reader.read();
            int second = reader.read();
            return first + second;
        }
    }

    static int maxByBranch(int a, int b) {
        return a >= b ? a : b;
    }

    static int maxByLibrary(int a, int b) {
        return Math.max(a, b);
    }

    static boolean safeGuard(String s) {
        return s != null && s.length() > 0;
    }

    static boolean unsafeGuard(String s) {
        return s != null & s.length() > 0;
    }

    public static void main(String[] args) {
        System.out.println("Fixed compute: " + new FixedReport().compute());
        System.out.println("Counting compute: " + new CountingReport().compute());
        System.out.println("Branch max: " + maxByBranch(4, 9));
        System.out.println("Library max: " + maxByLibrary(4, 9));
        System.out.println("Safe null guard: " + safeGuard(null));

        try {
            System.out.println("Unsafe null guard: " + unsafeGuard(null));
        } catch (NullPointerException ex) {
            System.out.println("Unsafe null guard: NPE");
        }
    }
}
```

### 17.1. Compile and Run

```bash
javac CloneBoundaryDemo.java
java CloneBoundaryDemo
```

Expected output:

```text
Fixed compute: 4
Counting compute: 3
Branch max: 9
Library max: 9
Safe null guard: false
Unsafe null guard: NPE
```

### 17.2. Reading Results Through Analysis Techniques

| Code Region | Similarity Form | What Is Needed to Understand Behavior? |
| --- | --- | --- |
| `FixedReport.compute` and `CountingReport.compute` | Method bodies **match tokens**. | Field `reader` resolution, `read` implementation, heap side effects. |
| `maxByBranch` and `maxByLibrary` | Identical **return value** for `int` pairs yet differing tokens. | Contract of `Math.max`, case analysis. |
| `safeGuard` and `unsafeGuard` | Differ by one token `&&`/`&`. | CFG, short-circuiting, and `s == null` case. |

Do not claim CPD **will definitely** flag the `compute` pair in this short program, because token threshold and scanned file scope matter. What this lesson demonstrates is that **even if a detector reports matching bodies**, that fact **does not suffice to assert behavioral equivalence**.

### 17.3. Self-Guided Extensions

- Change `CountingReader.read()` to return constant `2`: `compute` results may match `FixedReport`, while **neither `compute` source body changed**; dependency semantics changed instead.
- Change `safeGuard` to `s != null & s.length() > 0`: changing one token causes runtime NPE on `null`.
- Try `maxByBranch(Integer.MIN_VALUE, Integer.MAX_VALUE)` and `maxByLibrary` on the same input: both still return the same value; that is **one test case**, not a general proof.
- If you have real CPD installed, place this exact Java file in a **separate fixture** and observe which spans hit **your actual threshold**; do not infer a CPD report from demo output alone.

## 18. Code Review Case Study: One Clone Worth Fixing and One Worth Keeping

Suppose a new pull request causes CPD to report two `validate + normalize + map` regions in `BillingService` and `ShippingService`. One reviewer wants to extract everything because the match spans 120 tokens. Another worries about **divergent contracts**.

### 18.1. Questions to Ask Before Splitting

| Question | Billing | Shipping | Merge Risk |
| --- | --- | --- | --- |
| On `null`, what is the behavior? | Throws `IllegalArgumentException`. | May substitute a fallback address. | Alters input contract. |
| Does it write events or database? | May write mandatory audit records. | May only normalize data. | Loses or adds side effects. |
| Are there transaction boundaries? | Requires business rollback. | May run outside transactions. | Alters atomicity and exception semantics. |
| Who owns the logic? | Billing team. | Shipping team. | Couples release/change cadences. |
| Is there a truly shared step? | Normalizes strings after validation. | Normalizes strings after picking fallback. | Can extract the **normalize step** while keeping separate wrappers. |

Here, a **small extraction with a clear precondition** reduces duplication without sacrificing contracts. Extracting the **entire workflow** into one flag-driven method can be worse than leaving the copy/paste intact. No single choice fits every team, yet a good decision states **rationale, scope, behavioral tests, and maintenance ownership**.

### 18.2. Testing Before and After Refactoring

1. **Characterization tests:** record current outputs, exceptions, and side effects in both workflows, including `null`, empty strings, Unicode data, and dependency errors.
2. **Divergent cases:** one workflow requires audit/rollback while the other uses fallback; verify differences **remain intact**.
3. **Shared cases:** verify the extracted normalization step produces identical results on valid inputs.
4. **Specialized static analysis:** scan nullness, taint, SQL sinks, and other rules to catch new defects introduced by refactoring.
5. **Re-run CPD with identical configuration:** inspect whether clone spans remain, without using count reduction as sole proof of a sound refactor.

### 18.3. Reviewing Reports Does Not Mean Auto-Fix

A CPD report does not supply a **semantically safe patch** replacing both blocks with one shared function. Even if a tool or IDE suggests extraction, the author must review **exception contracts, overloads/generic types, side effects, allocations, logging, security validation, and thread safety**. Specifically, never delete `Objects.requireNonNull` or parameterization merely because they lengthen code and make snippets differ.

## 19. Checkup Exercises: Distinguishing Clones from Behavioral Equivalence

Answer each question before reading the solution. Whenever a question asks for a CPD prediction, **always state threshold, token normalization, and file scope conditions**, because a token-based tool gives different answers under different configs. Code snippets are abbreviated for learning; to compile, wrap them in Java classes with required imports/dependencies.

### Exercise 1 — What Object Is CPD Looking For?

A report states two regions share 120 matching tokens. Can you infer for sure that both return identical values, throw identical exceptions, and mutate identical heap state? What is the **smallest accurate conclusion** from that report?

### Exercise 2 — Different Whitespace and Method Names

```java
static int f(int x) { return x * 2; }

static int g(int x) {
    return x*2;
}
```

Which part shares matching tokens? If CPD uses an 80-token threshold, must it report this? Why?

### Exercise 3 — Clone Types 1–4

Classify approximately: (a) differing only in line breaks, (b) copied then variable names changed, (c) copied then a guard statement added, (d) one uses `Math.max`, the other `if/else` returning max.

### Exercise 4 — What Does Ignoring Literals Change?

```java
static boolean allowA(int age) { return age >= 18; }
static boolean allowB(int age) { return age >= 65; }
```

If numeric literal normalization causes both methods to be flagged as clones, can both be refactored into `age >= 18`? Give an input counterexample.

### Exercise 5 — Identical Body yet Different Field Binding

Two classes both have the body:

```java
int compute() {
    int first = reader.read();
    int second = reader.read();
    return first + second;
}
```

Class A's reader always returns `2`; Class B's reader increments by `1` from `0` per call. Results on fresh instances of both? Why cannot CPD conclude they are equivalent?

### Exercise 6 — Value Equivalence Yet Different Tokens

```java
static int a(int x, int y) { return x >= y ? x : y; }
static int b(int x, int y) { return Math.max(x, y); }
```

For `int` parameters observing only the return value, are they equivalent? Is CPD obligated to detect this pair?

### Exercise 7 — Single-Token Operator, Different Nullness Risk

```java
static boolean a(String s) { return s != null && s.length() > 0; }
static boolean b(String s) { return s != null & s.length() > 0; }
```

When `s == null`, what does each method do? If flagged as a clone, what must be reviewed before merging?

### Exercise 8 — Autounboxing

```java
static int plusOnePrimitive(int x) { return x + 1; }
static int plusOneBoxed(Integer x) { return x + 1; }
```

Bodies match tokens, yet are their input domains equivalent? What happens on `plusOneBoxed(null)`?

### Exercise 9 — Overflow in Java

```java
static int a(int x, int y) { return (x + y) / 2; }
static int b(int x, int y) { return x + (y - x) / 2; }
```

Are they equal for all `int` values? Check `x = Integer.MAX_VALUE`, `y = Integer.MAX_VALUE`.

### Exercise 10 — Similar Code and Transaction Mechanisms

One method has `@Transactional`, one does not; both bodies call `repository.save(entity)`. Under what condition can observable behavior differ? Can the annotation be removed during refactoring solely from CPD?

### Exercise 11 — SQL Injection and Clone Detection

```java
String sqlA = "SELECT * FROM users WHERE name='" + input + "'";

StringBuilder sqlB = new StringBuilder("SELECT * FROM users WHERE name='");
sqlB.append(input).append("'");
```

If `input` comes from HTTP and both strings reach `Statement.executeQuery`, must CPD report both regions as clones? Which analyzer fits evaluating sink risk?

### Exercise 12 — `PreparedStatement` Is Not a Universal Sanitizer

```java
String sql = "SELECT id FROM users ORDER BY " + userColumn;
PreparedStatement statement = connection.prepareStatement(sql);
```

If `userColumn` is client-controlled, what risk remains? To pick between columns `id`/`name`, what solution should be used?

### Exercise 13 — Generated Code Has Many Clones

CPD reports hundreds of duplicated spans in schema-generated DTOs. The team excludes the generated-source directory from **CPD**. Can the same exclusion drop generated mappers from **taint analysis**, if mappers copy HTTP input fields into query DTOs?

### Exercise 14 — Changing Thresholds

A pipeline raises the minimum threshold from 40 to 120 tokens and reports drop 80% with unchanged source. Which conclusion holds: (a) 80% of duplicated code was removed, (b) the scope of reported matching runs changed, (c) security bugs dropped 80%?

### Exercise 15 — Positive Control for CPD

CI runs CPD and returns `0 duplicates`. Name a fixture to add to confirm the **detector is truly active**. If that fixture goes unreported, what should be checked before concluding production code has zero clones?

### Exercise 16 — Missing Type 4 Finding

Two Java functions compute the same `int[]` array sum: one uses a `for` loop, the other `Arrays.stream(...).sum()`. CPD reports nothing. Is this a false negative of a **token clone detector**? State the minimum scope required if claiming they are equivalent.

### Exercise 17 — Refactor Altering `null` Contract

```java
static String report(String name) {
    java.util.Objects.requireNonNull(name);
    return name.trim().toUpperCase(java.util.Locale.ROOT);
}

static String preview(String name) {
    if (name == null) return "(unknown)";
    return name.trim().toUpperCase(java.util.Locale.ROOT);
}
```

Extract only which part to reduce duplication while preserving behavior? Write at least two test cases before/after refactoring.

### Exercise 18 — Distinguishing CPD False Positives from Unworthy Refactors

Two 150-token regions genuinely match after lexing. They belong to two independent systems maintained separately and not expected to change together. A reviewer says "CPD is wrong because we shouldn't refactor". Is that comment accurate? Separate **matching** from **decision**.

### Exercise 19 — `synchronized` and Cloned Bodies

```java
class Counter {
    int count;
    synchronized int safeIncrement() { return ++count; }
    int ordinaryIncrement() { return ++count; }
}
```

Why can't you rely only on `return ++count;` matching tokens to delete synchronization or merge methods? What additional property must be checked?

### Exercise 20 — End-of-Cycle Quality Report

A team reports "CPD 0 findings, nullness checker did not run, taint analyzer timed out on 12 paths, CI green." Can they declare the Java system proven free of NPE/SQL injection? Write a more accurate conclusion.

<details>
<summary>Answers and Explanations</summary>

1. **No.** What is certain is that the two regions met **CPD's token-matching criteria under its lexer, normalization, scope, and threshold**. Equivalence of returns/exceptions/heap requires separate semantic analysis.
2. **The body** `return x * 2;` can match tokens after stripping whitespace; signatures differ in method name. With threshold 80, this short region need not be reported despite real copy/paste.
3. (a) near Type 1; (b) Type 2; (c) Type 3/near-miss; (d) Type 4 within return-value observation scope. Labels categorize clones, not promises CPD finds all types.
4. **No.** At `age = 30`, `allowA` is `true` while `allowB` is `false`. If merged, keep **threshold parameter/contract** or separate policies; literal normalization only serves matching.
5. A returns `2 + 2 = 4`; B returns `1 + 2 = 3` and mutates the counter. **`reader.read()`'s binding and side effects** differentiate behavior despite identical body tokens.
6. **Yes** for the returned `int` value assuming normal execution; both pick the larger value. CPD **is not obligated** to match syntactically different expressions by semantic equivalence.
7. When `s == null`, `a` returns `false` while `b` throws NPE. `&&` short-circuits whereas `&` on booleans evaluates both sides. Keep the exact operator, path condition, and exception behavior.
8. **Not fully.** `plusOneBoxed(null)` throws NPE due to **autounboxing**; primitive parameters cannot accept `null`. Java types are part of semantics.
9. **No.** With both equal to `Integer.MAX_VALUE`, `a` overflows addition to `-2` and divides to `-1`; `b` returns `Integer.MAX_VALUE`. **Java integer overflow** must be modeled rather than ordinary mathematical integer algebra.
10. If the framework executes a transaction interceptor across the right boundary, the annotated method can differ in commit/rollback, exceptions, or locking. **Never remove annotations** just to make clones match; also verify interceptors actually fire instead of trusting annotations magically.
11. CPD **is not obligated** to match two token-different structures. Taint analysis must trace the HTTP source across concatenation/`StringBuilder` to the **SQL sink**, checking feasible paths and parameterization.
12. `userColumn` affects **SQL structure** before `prepareStatement`; **value** placeholders cannot directly substitute column names. Use an **allowlist mapping** input onto constant column names `id` or `name`.
13. **No.** CPD exclusions serve duplication metrics only, whereas taint analysis may need generated mappers to trace **source → field mapping → sink**. Dropping mappers from dataflow can cause **security false negatives**.
14. Answer **(b)**. Raising the threshold changes **which runs meet reporting policy**; code and vulnerabilities may be completely unchanged.
15. Create **two Type 1 regions with identical token runs exceeding the threshold**, placed in exact scanned source roots and language. If unreported: check tool execution, Java lexer, threshold, normalization, include/exclude paths, generated code, encoding, and error/skip logs.
16. **Not necessarily a CPD false negative**, since Type 4 lies outside token matching as defined. If comparing sum values, specify **non-null `int[]`, no concurrent mutation, and observable property is `int` sum**; never generalize from a few tests that all behaviors match.
17. Extract a helper like `normalizeNonNull(name)` for **`trim().toUpperCase(Locale.ROOT)`**, keeping `requireNonNull` in `report` and fallback in `preview`. Test `" Ada "` returning `"ADA"` for both; test `null` throwing NPE in `report` and returning `"(unknown)"` in `preview`.
18. The comment is **inaccurate** regarding **token matching**: CPD correctly detected a clone by its criteria. Choosing **not to refactor** due to ownership and change cadence is a **maintenance decision**, not a detection defect.
19. `synchronized` alters **atomicity/visibility guarantees and happens-before edges** on relevant calls. Identical body tokens do not imply identical interleavings or multithreaded safety; refactoring must preserve locks and concurrency contracts.
20. **No.** A better statement: "Within current configuration scope, CPD reported no code clones meeting threshold; nullness checks did not run and taint analysis timed out on 12 paths, leaving insufficient evidence to conclude the application is free of NPE or SQL injection."

</details>

## 20. Summary: CPD Finds Clues of Repetition, Not Identical Behavior

**CPD (Copy/Paste Detector)** identifies **source regions with similar token sequences under chosen tokenization, normalization, threshold, and scope**. That is valuable for spotting copy/paste, maintenance debt, and potentially cloned bugs. Yet **matching tokens does not mean behavioral equivalence**: types and bindings, dynamic dispatch, `null`, autounboxing, exceptions, side effects, concurrency, annotations, and frameworks can make identical bodies behave differently.

The converse holds too: **behavioral equivalence on a property does not require matching tokens**. Loops, standard library calls, branched arithmetic, or bitwise expressions can produce identical results within clear bounds without sharing a threshold-length token sequence. CPD is not obligated to detect all Type 4 clones or prove general Java equivalence.

To use CPD effectively in **IDEs, builds, and CI**, pin versions/thresholds/normalization/scope, test **both clones that must trigger and intentionally excluded areas**, read reports in context, and weigh **co-evolution, contracts, ownership, and tests** before refactoring. Combine CPD with AST/CFG/dataflow/nullness/taint analyzers to address properties duplicate detection cannot prove. **A lower duplication metric is a maintainability signal, not by itself proof that programs are equivalent, secure, or bug-free.**
