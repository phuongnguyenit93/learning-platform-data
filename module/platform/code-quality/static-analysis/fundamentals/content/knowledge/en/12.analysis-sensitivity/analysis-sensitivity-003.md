# Context Sensitivity

## 1. One Java Method, Many Different Calling Scenarios

Consider a very simple method:

```java
static String identity(String input) {
    return input;
}

static void example() {
    String first = identity("ready");
    String second = identity(null);
    System.out.println(first.length());   // Null-safe
    // System.out.println(second.length()); // If executed: NullPointerException
}
```

Both calls use `identity`, yet their **inputs are completely different**. At the first call, the result is definitely non-`null`. At the second call, the result is definitely `null`. If the analyzer merges all calls to `identity` into one shared state:

```text
input of identity = NON_NULL ⊔ NULL = MAYBE_NULL
output of identity = MAYBE_NULL
```

then both `first` and `second` may be described as `MAYBE_NULL`. That is still a **sound approximation** in the nullness model, yet not precise enough to rule out risk at `first.length()`. A corresponding analyzer may emit a spurious warning there.

If the tool keeps **two separate calling contexts**, it can record:

```text
Context C1: identity("ready") -> NON_NULL
Context C2: identity(null)    -> NULL
```

Then the return value of each call is more accurate, and `first.length()` can be proven null-safe. The ability to **distinguish analyzing the same method under different calling contexts** is called **context sensitivity**.

This lesson belongs to the **Analysis Sensitivity** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** course. The course aims to build understanding of static analysis of Java source code and bytecode, control-flow graphs, data-flow analysis, abstract interpretation, bug and security detection rules, identifying false positives, and integrating tools into IDEs, builds, and CI. **Context sensitivity** is a design decision that directly affects the precision and cost of those interprocedural analyses.

After this lesson, you should be able to:

1. Distinguish **caller**, **callee**, **call site**, **call context**, and **method summary**.
2. Explain why **context-insensitive analysis** can mix information across calls.
3. Trace examples using **0-CFA**, **1-call-site sensitivity**, and **2-call-site sensitivity** intuitively.
4. Understand **call-string context**, **object sensitivity**, **type sensitivity**, and the differences between these approaches.
5. Describe how data and return values propagate interprocedurally without mismatching call–return pairs.
6. Distinguish context sensitivity from flow, path, field, and heap sensitivity.
7. Explain why more detailed contexts can reduce false positives yet increase memory, time, and the number of states to process.
8. Apply this understanding when reading nullness, taint, resource, and alias warnings in Java projects.

## 2. Foundational Terminology

| Term | Meaning | Example |
| --- | --- | --- |
| **Caller** | Method containing the call | `example()` calls `identity(...)` |
| **Callee** | Method being called | `identity(String)` |
| **Call site** | Specific call location/instruction in the program or IR | `identity("ready")` and `identity(null)` are two call sites |
| **Call context** | Information representing the calling situation, used to distinguish analyses of a callee | Sequence of call sites, receiver object, receiver type… |
| **Interprocedural analysis** | Analysis propagating information across method boundaries | From caller inputs through callee and back |
| **Context-insensitive** | Typically uses one shared state/summary representation for a method, without distinguishing call situations | Merging both calls to `identity` |
| **Context-sensitive** | Retains some contextual distinction between calls | Separate summaries for call sites C1 and C2 |
| **Method summary** | Abstract description of a method's effects or input–output relation | “Returns the first argument unchanged”, “may mutate field x” |
| **Call graph** | Graph showing which methods can invoke which methods | `example → identity` |
| **ICFG** | *Interprocedural Control-Flow Graph*: CFG linking methods via call and return edges | `call → entry` and `exit → return site` edges |

A **call site** is typically a location in code/IR, **not a runtime invocation**. A call site inside a loop can execute many times with different inputs. Call-site-based context sensitivity does not automatically distinguish every such runtime invocation.

A **context** also does not necessarily contain the entire true call stack. To keep costs finite, tools typically use an **abstraction of context**: for example, remembering only the most recent call site or a short sequence of recent call sites.

## 3. Context-Insensitive: Why Do Results Get Mixed?

Returning to the code:

```java
static String identity(String input) {
    return input;
}

static void example() {
    String first = identity("ready"); // Call site A
    String second = identity(null);   // Call site B
    System.out.println(first.length());
}
```

Suppose we design a simple **interprocedural** nullness analyzer, with the domain:

```text
                  MAYBE_NULL
                  /        \
               NULL       NON_NULL
                  \        /
                       ⊥
```

The convention `a ⊑ b` means `a` is at least as precise as `b`; `⊔` is the join operator covering feasible paths/inputs.

### When All Call Sites Share One Callee State

```text
Call site A: actual input = NON_NULL ---+
                                       |
                                       v
                             identity.input
                                       |
                                  join ⊔
                                       |
                                       v
                                  MAYBE_NULL
                                       |
                                  return input
                                       |
                                       v
                              shared result = MAYBE_NULL
                                       |
             +-------------------------+------------------------+
             v                                                  v
      first = MAYBE_NULL                                second = MAYBE_NULL

Call site B: actual input = NULL ------------------------^
```

In a model with **a single shared output summary that only holds nullness state**, each call's result drops to `MAYBE_NULL`. The analyzer may fail to rule out the warning at `first.length()` even though call A always receives a string literal.

This is an **illustrative example of a specific design choice's limitation**, not a claim that every context-insensitive analyzer will necessarily warn. A sufficiently expressive **relational** summary can record `returnValue == argument0`, apply it to each actual argument, and still deduce separate results. Intraprocedural constant propagation or inlining can also prove some cases without creating two separate analyses of the callee.

### When Is a Result Unsound If Merged Improperly?

A conservative analyzer should take `join` when mixing possible states. If it **arbitrarily picks** the state from call site A and uses it for call site B:

```text
Wrong conclusion: identity always returns NON_NULL.
Reality:          identity(null) returns null.
```

then it can miss a `NullPointerException`. Unlike precision loss causing false positives, dropping a real possibility is an **unsoundness** bug with respect to the analyzed property. Contexts can be merged to reduce cost, but the merge must preserve all relevant behaviors under the guaranteed model.

## 4. Context-Sensitive: Keeping State per Calling Situation

A basic organization uses a key:

```text
AnalysisKey = (method, context)
```

With the two call sites:

```text
(identity, A):
    IN.input  = NON_NULL
    OUT.value = NON_NULL

(identity, B):
    IN.input  = NULL
    OUT.value = NULL
```

Instead of one shared result for `identity`, each `(method, context)` pair has **its own analysis environment and summary**. Call A receives the result for context A, and call B receives the result for context B.

| Location | Context-Insensitive, Simple Nullness Summary | Call-Site Context-Sensitive |
| --- | --- | --- |
| `IN(identity)` from A | Merges `NON_NULL` and `NULL` into `MAYBE_NULL` | A: `NON_NULL` |
| `IN(identity)` from B | Same shared state above | B: `NULL` |
| `OUT(identity)` | `MAYBE_NULL` | A: `NON_NULL`; B: `NULL` |
| `first` at caller | May be `MAYBE_NULL` | `NON_NULL` |
| `second` at caller | May be `MAYBE_NULL` | `NULL` |

**Benefit:** avoids mixing facts from different call locations; reduces the chance of false warnings and aids data-origin tracing.

**Trade-off:** must store and compute multiple abstract versions of the same method; a common method called from hundreds of places can generate many contexts. Nor is the analysis automatically 100% precise: within the **same** context there may still be branches, aliases, loops, and multiple values requiring joins.

## 5. Call-String Sensitivity: Context Based on Call Chains

One way to build a context is to record the **sequence of recent call sites** along the call path from entry to the current method. Suppose the call path is:

```text
main --(site A)--> service --(site B)--> helper --(site C)--> identity
```

A full *call string* would be `[A, B, C]`. To avoid generating unboundedly many contexts, we keep at most the last `k` call sites:

```text
k = 0: []
k = 1: [C]
k = 2: [B,C]
k = 3: [A,B,C]
```

### Conceptual Rule

```text
push_k(context, callSite):
    return take_last_k(context + [callSite])
```

At callee entry, the new context is computed from the caller's context and the call site. Upon return, the analyzer must route the result back to the **exact point after the call** in the caller, or perform a safe join if it has abstracted away stack information.

| Name | Stored Context | What It Distinguishes |
| --- | --- | --- |
| **0-call-site-sensitive** | Empty sequence | Does not distinguish call-site history |
| **1-call-site-sensitive** | Most recent call site | Two direct calls at two different locations |
| **2-call-site-sensitive** | Two most recent call sites | Some cases sharing the immediate call site but differing in the caller above |
| **k-call-site-sensitive** | At most `k` call sites | Suffix of the call chain of length `k` |

In program analysis literature, **`k`-CFA** is often used for context sensitivity designs based on call strings of length `k`, though exact terminology and technical variants can differ. When reading tool documentation, check **what the context actually contains**, not merely the acronym.

### Intuitive Example: 1 Call Site Is Not Enough When a Wrapper Exists

```java
static String identity(String x) {
    return x;
}

static String wrapper(String x) {
    return identity(x);          // Call site I
}

static void run() {
    String safe = wrapper("ok"); // Call site W1
    String risky = wrapper(null);// Call site W2
}
```

The call paths are:

```text
run -(W1)-> wrapper -(I)-> identity
run -(W2)-> wrapper -(I)-> identity
```

If storing **only the most recent call site**:

```text
Context of wrapper:
  W1 and W2 differ.

Context of identity:
  Both are just [I].
```

Thus, a 1-call-site-sensitive analysis can distinguish the two states in `wrapper` yet **merge them at `identity`**, because both pass through call site `I` inside the wrapper. If the analyzer only has a plain nullness summary for `identity` at `[I]`, `NON_NULL` and `NULL` information can mix at that deeper level.

With 2-call-site sensitivity:

```text
identity from W1: context [W1,I] -> NON_NULL
identity from W2: context [W2,I] -> NULL
```

The two paths are better distinguished. Yet adding more wrapper layers would cause `k = 2` to drop the upper call site as well; **increasing `k` does not guarantee distinguishing every scenario**. An analyzer using relational summaries (e.g., “returns argument”) can preserve precision even with small `k`, so results depend on both the data domain and summarization strategy.

### One Call Site Can Execute Multiple Times

```java
for (String item : inputs) {
    String result = identity(item); // Only one call site here
    consume(result);
}
```

Even though the loop calls `identity` many times, the call-site context of those invocations can still be **identical**. If `inputs` contains both `null` and non-`null` strings, the state in that context may be `MAYBE_NULL`. Distinguishing individual elements requires additional information such as path-sensitive, value-sensitive, object-sensitive analysis, or a collection invariant.

## 6. ICFG and the Call–Return Matching Problem

Analysis within **a single method** typically uses an intraprocedural CFG. **Interprocedural** analysis must handle call and return paths:

```text
Caller:
   A0
    |
    v
 A1: y = identity(x) --call--> C0: identity entry
    |                            |
    |                       C1: return x
    |                            |
    +<--------return------------+
    |
    v
 A2: use(y)
```

When there are **two** places calling `identity`, the ICFG may connect both call sites to the same callee entry and from the callee exit back to both return sites. A naive traversal over the flat graph risks generating the path:

```text
Enter identity from call site A
return to call site B
```

This is an **unrealizable path** under ordinary sequential execution: a return must resume after the **active call**, not jump arbitrarily to another site.

**Context sensitivity** helps retain information to distinguish such paths; some methods use stack/call-return matching models or equivalent summaries to preserve pairing. However, **having context sensitivity does not automatically guarantee perfect call-return matching** if contexts are bounded or the ICFG/summary construction is imprecise.

### What Happens with Exceptions?

A Java call can:

- Complete normally and return after the call site.
- Throw an exception, propagating to a matching handler or exiting the method.
- Cause side effects on the heap before returning or before throwing.

Therefore, a summary does not store only the **return value**; depending on the problem, it must also model **heap state, exceptions, and corresponding exit paths**. A tool that matches only normal return edges while omitting exception edges can miss buggy paths.

## 7. Receiver-Based Context Sensitivity (Object Sensitivity)

In object-oriented Java, an instance method can be invoked on multiple receivers:

```java
final class Reader {
    private final String label;

    Reader(String label) {
        this.label = label;
    }

    String read() {
        return label;
    }
}

static void inspect() {
    Reader one = new Reader("ok");
    Reader two = new Reader(null);
    String a = one.read();
    String b = two.read();
}
```

It is the same method `Reader.read()`, yet receivers `one` and `two` point to **two different objects** with different `label` field contents. If the analysis merges all receivers into one abstract receiver, it may return `MAYBE_NULL` for both calls.

**Object-sensitive analysis** uses information about the **receiver object of the call** or a chain of abstract receiver objects across call levels to separate contexts. An illustrative model:

```text
Context(read on one) = receiver @R1
Context(read on two) = receiver @R2

@R1.label = NON_NULL
@R2.label = NULL
```

If `@R1` and `@R2` are kept separate in the heap abstraction, `read()`'s result can be tracked per receiver.

### Object Sensitivity Does Not Necessarily Distinguish Every Runtime Instance

A static analyzer typically uses **abstract objects**, rather than tracking every runtime object. If two objects are created at **the same allocation site inside a loop**, a purely allocation-site-based object-sensitive analysis may still merge them.

```java
Reader[] readers = new Reader[2];
for (int i = 0; i < readers.length; i++) {
    readers[i] = new Reader(i == 0 ? "ok" : null);
}
```

At runtime, there are two distinct `Reader` objects. Yet if the same `new Reader(...)` site is abstracted into a single abstract object, contexts based on the abstract receiver may not separate them. Precision depends on **heap abstraction, allocation-site strategy, context depth, and condition analysis**.

### How Do Object Sensitivity and Call-Site Sensitivity Differ?

| Situation | Call-Site Sensitivity | Object Sensitivity |
| --- | --- | --- |
| Two calls at different locations with the same receiver | Can separate because call sites differ | May merge if receiver contexts match |
| One call site invoked on multiple receivers | May merge due to single call site | Can separate if abstract receivers differ |
| `static` methods without a receiver | Naturally uses call site/call chain | Needs a fallback variant/context because there is no `this` |
| Factory creating many objects in a loop | Does not automatically separate runtime objects | Depends on how objects are abstracted |

One cannot claim object sensitivity is always better than call-site sensitivity or vice versa. They **distinguish along different axes**; effectiveness depends on application style (static utility libraries, object-oriented domain models, framework code, callbacks…) and analyzer design.

## 8. Type Sensitivity and Other Context Variants

Some analyses use the **receiver's type**, or a sequence of types associated with the receiver/call chain, instead of individual abstract object identities. For example:

```java
interface Formatter {
    String format(String text);
}

final class UpperFormatter implements Formatter {
    public String format(String text) {
        return text.toUpperCase();
    }
}

final class NullFormatter implements Formatter {
    public String format(String text) {
        return null;
    }
}
```

If the callee/receiver can belong to two different classes, a type-based analysis can separate certain contexts. However, **dynamic dispatch** can already separate `UpperFormatter.format` and `NullFormatter.format` into two distinct method targets, even in a context-insensitive analysis. Therefore, when evaluating the benefit of **type-sensitive context**, one must separate the effect of **call graph resolution** from the effect of retaining extra context.

Common variants include:

- **Call-site/call-string sensitivity:** context based on recent call locations.
- **Object sensitivity:** context based on the receiver object or chain of receivers.
- **Type sensitivity:** context based on the receiver's type or chain of types.
- **Hybrid sensitivity:** combines call site, object, type, or other information.
- **Selective/adaptive context sensitivity:** separates contexts only for methods or cases yielding significant precision gains.

These are **strategy families**, not a single standard. Two tools both using the label “object-sensitive” can differ in depth, abstractions, and edge cases; always consult the tool's exact documentation.

## 9. Comparison Table: Context Sensitivity and Other Sensitivity Dimensions

An analyzer can be strong on one dimension while weak on another.

| Sensitivity Dimension | What It Distinguishes | Example Question |
| --- | --- | --- |
| **Flow-sensitive** | State **before and after each statement** | In `x = null; x = "ok";`, what is `x` at the end? |
| **Path-sensitive** | Different **branching paths** | After `if (x != null)`, what condition holds on the true branch? |
| **Context-sensitive** | Different **calling situations for the same callee** | Are `identity("ok")` and `identity(null)` mixed? |
| **Field-sensitive** | Different **fields** of an object | Are `user.name` and `user.token` merged? |
| **Object/heap-sensitive** | Different **objects/heap locations** | Are two `Reader` instances distinguished? |
| **Interprocedural** | Propagating information across **method calls** | Does it know what `sanitize(input)` does? |
| **Concurrency-sensitive** | Partial interactions between **threads/happens-before** | Can a value be mutated by another thread? |

**Context-sensitive does not mean path-sensitive.** An analysis may generate separate summaries for call sites A and B, yet inside each summary still merge two `if/else` branches into one state. Conversely, an analysis that is very path-sensitive within a single method can still merge all callers interprocedurally.

**Context-sensitive does not mean flow-sensitive.** A points-to analysis may store contexts by call site without tracking statement order inside each method; or an analysis may be flow-sensitive yet context-insensitive.

**Interprocedural is not automatically context-sensitive either.** An analyzer can trace calls into `identity` while using a single shared summary for all callers.

### Example When a Single Sensitivity Dimension Is Not Enough

```java
final class Account {
    String userName;
    String token;
}

static void update(Account a, String value) {
    a.userName = value;
}
```

Even if separate contexts are created for every call site of `update`, if a **field-insensitive** model merges `userName` and `token` into one memory cell, it may infer that writing `userName` can also affect `token`. To understand the result, both **field sensitivity** and the **alias model** must be examined, not just context sensitivity.

## 10. Method Summaries, Caching, and Interprocedural Propagation

An analyzer does not have to re-run every statement of a callee on each call. It can compute a **summary**:

```text
Summary(method, context):
  precondition / abstract input
  possible return values
  possible heap effects
  possible exceptional outcomes
  taint/nullness/resource effects (if tracked)
```

Example:

```java
static String trimOrEmpty(String input) {
    return input == null ? "" : input.trim();
}
```

An input–output summary can state that **the result is always non-`null`** if both branches behave as written and library methods are modeled appropriately. This summary can be applied across many call sites without cloning contexts merely to prove nullness.

Conversely, for:

```java
static String preserve(String input) {
    return input;
}
```

a summary stating only “return may be null” may be too coarse; a **relational** summary `result == argument0` allows precise use at the caller. Thus there are two ways to improve precision:

1. Separate contexts to compute separate results per call pattern.
2. Increase summary expressiveness (e.g., parameter–result relations).

Both can be combined, though both carry costs.

### Context-Aware Worklist

A *conceptual* algorithm sketch:

```text
StateKey = (method, context, basicBlock)

worklist = [(entryMethod, emptyContext, entryBlock)]

while worklist is not empty:
    (m, ctx, block) = pop(worklist)

    input  = join state from valid dependencies
    output = transfer(block, input)

    if output changed:
        store output for (m, ctx, block)

        if block contains a call at site s:
            for each possible target m2:
                ctx2 = selectContext(ctx, s, receiver, m2)
                pass actual arguments to formal parameters
                update (m2, ctx2, entry)

        update CFG successors and return dependencies
        add affected keys to worklist
```

This is only a **dependency-flow sketch**. A full implementation must handle call edges, return matching, exceptional exits, recursion, heap effects, call graph updates, and cache invalidation. In particular, when a callee produces a new result, it must notify **the exact call sites awaiting that result** and apply the summary in the caller's context.

### Cache Keys Must Carry Enough Information

If a cache uses only `methodName` as its key while the same method is analyzed under two different contexts, it can return a **wrong-context summary**.

Depending on the architecture, a sound cache key might include:

```text
(method identity,
 context abstraction,
 abstract input or context-independent summary arguments,
 analyzer/rule version,
 relevant classpath/model configuration)
```

Exact designs vary across tools: some summaries are generic and apply to many inputs; others must be recomputed when inputs or heap abstractions change. **Do not assume** every cache needs that exact tuple; the mandatory condition is that **reused results remain valid for the current invocation**.

## 11. Loops, Recursion, and Context Counts

Java code can make recursive calls:

```java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
```

With **unbounded call strings**, recursion can generate histories:

```text
[R]
[R,R]
[R,R,R]
...
```

With a finite `k`, histories longer than `k` are **collapsed by suffix**; the number of call-site contexts is bounded by the total call-site combinations of length at most `k` in a fixed model. This prevents endlessly spawning new contexts due to recursion depth, though it can lose distinction across call levels.

The analysis must also solve cyclic dependencies among recursive summaries. **Fixed-point** iteration over the abstract domain, worklists, SCCs, and **widening** when needed help compute a stable approximation.

### Do Not Over-Infer Real Values from the Recursion Example

The `factorial` function above can **overflow `int`** for sufficiently large inputs. A value analysis using mathematical integers that ignores Java's 32-bit wraparound can reach unsound conclusions. Context sensitivity distinguishes calling contexts, yet **does not automatically solve overflow**, exceptions, or termination.

### When Does Cost Grow?

A method called at many sites can be analyzed many times; contexts can also multiply across call layers. The actual context count also depends on depth `k`, number of call sites, the call graph, heap sensitivity, libraries, and capping strategies.

In worst cases, context counts can grow very rapidly with `k`. One should not apply a fixed generic complexity formula like `O(n^k)` to **every** analyzer: cost also depends on the abstract domain, convergence behavior, variable counts, heap, solver, and summary caching.

Cost-saving strategies:

- Limit call-string depth or object-context depth.
- Use input–output relational summaries instead of duplicating entire methods.
- Separate contexts only for methods relevant to the property under check.
- Merge contexts that have equivalent states in the abstract domain.
- Use SCCs/worklists to iterate over the exact dependency regions.
- Enforce an analysis budget; upon budget exhaustion, **approximate conservatively or report limits**, never silently treat unanalyzed paths as safe.

## 12. Dynamic Dispatch, Overloading, and Call Graphs

In Java, instance method calls can have multiple targets:

```java
interface Provider {
    String get();
}

final class FixedProvider implements Provider {
    @Override
    public String get() {
        return "fixed";
    }
}

final class EmptyProvider implements Provider {
    @Override
    public String get() {
        return null;
    }
}

static String load(Provider provider) {
    return provider.get();
}
```

For `load(provider)`, the target method of `provider.get()` can depend on the receiver's **runtime type**. A coarse call-graph analysis may include both targets; a more precise analysis may prove that in one context the receiver is definitely `FixedProvider` and exclude `EmptyProvider.get()` from that call.

**However, two sources of precision must be distinguished:**

1. **Call graph/points-to precision:** determining which targets can occur.
2. **Context sensitivity:** distinguishing states and targets based on different calling situations.

The two are related, not identical. A call graph that accurately resolves target methods can still have overly coarse context-insensitive summaries; a context-sensitive analysis with the wrong target set can still reach wrong conclusions.

In Java, **overload resolution** is primarily determined by static types and signatures at compile time, whereas **override/dynamic dispatch** can choose an implementation based on the runtime object. When analyzing bytecode, opcodes like `invokestatic`, `invokespecial`, `invokevirtual`, `invokeinterface`, and `invokedynamic` have different invocation semantics; the analyzer must build the call graph according to actual invocation types.

### Reflection, Proxies, Dependency Injection, and Callbacks

Java application code frequently relies on frameworks:

- Reflection can instantiate objects or invoke methods by name or runtime metadata.
- Proxies/dynamic proxies can route calls through a handler.
- Dependency injection can supply implementations from external configuration.
- Callbacks, lambdas, and schedulers can create call edges hard to spot from AST alone.
- JNI/native methods can mutate state whose bodies the analyzer cannot inspect.

Context sensitivity cannot by itself compensate for gaps in modeling these mechanisms. If the call graph omits a real target, the analysis risks a **false negative**. If it adds too many infeasible targets, **false positives** can arise from overly broad merging.

## 13. Context Sensitivity and Aliases/Heap

Example:

```java
final class Counter {
    int value;
}

static void write(Counter counter, int value) {
    counter.value = value;
}

static void example(boolean same) {
    Counter left = new Counter();
    Counter right = same ? left : new Counter();
    write(left, 10);
    write(right, 20);
    System.out.println(left.value);
}
```

If `same == true`, `right` aliases `left`, so `left.value` after both calls is 20. If `same == false`, they are two distinct objects and `left.value` is 10.

To reason accurately, the analyzer needs to combine:

- **Control-flow/path information** about `same`.
- **Points-to/may-alias** between `left` and `right`.
- **Heap effects** of `write` (it writes the `value` field of its first parameter).
- **Context sensitivity** if needed to separate information for `write(left,10)` and `write(right,20)`.

A context-sensitive analyzer that **does not distinguish fields or objects** can still merge all `Counter.value` fields. A context-insensitive analyzer with a relational summary “writes `counter.value = value`” can still track effects at the caller if points-to is accurate enough. Once again, the label “context-sensitive” alone does not define an analysis's full capability.

### How Do Strong Update and Weak Update Relate?

When there is proof that a write definitely affects **one distinct heap location**, the analyzer can perform a **strong update**: replacing old facts with the new value. If the receiver may point to multiple objects or an abstract object representing multiple instances, a **weak update** is required to retain old possibilities.

Context sensitivity can shrink points-to sets by separating calls, enabling strong updates in more situations. However, **having separate contexts does not automatically make strong updates valid**; the condition still depends on the uniqueness of the written heap location.

## 14. Taint and Security Analysis: Why Is Calling Context Useful?

A helper may be called with untrusted data from an HTTP request or with a safe constant string:

```java
static String passThrough(String text) {
    return text;
}

static void example(String requestValue) {
    String trusted = passThrough("constant");
    String untrusted = passThrough(requestValue);

    System.out.println(trusted);
    System.out.println(untrusted);
}
```

In a taint problem, `requestValue` is marked **tainted** if it genuinely comes from an untrusted source in the system; `"constant"` carries no taint. If `passThrough`'s summary stores only a shared `MAYBE_TAINTED` state, both results can be flagged as “potentially tainted.”

With call-site context:

```text
Call site trusted:   input = CLEAN   -> output = CLEAN
Call site untrusted: input = TAINTED -> output = TAINTED
```

This avoids false warnings where `trusted` is consumed. However, a **relational** summary “return taint equals argument0 taint” can also be precise without duplicating the callee. Thus, choosing between contexts and relational summaries depends on the architecture.

### Do Not Confuse Taint with a Vulnerability

`System.out.println` in the example is not always a **security sink**. To detect SQL injection, command injection, or XSS, tools must model **data sources, propagation paths, sanitizers, and sinks in their usage context**.

Example of data flowing to a SQL query:

```java
static void findUser(java.sql.Connection conn, String name)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement statement =
             conn.prepareStatement(
                 "SELECT id FROM users WHERE name = ?")) {
        statement.setString(1, name);
        try (java.sql.ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getInt("id"));
            }
        }
    }
}
```

Parameterizing the query protects **data values** from being interpreted as SQL syntax in that scenario. Distinguishing call contexts alone does not validate whether a security API is used properly; one must still verify parameter binding, authorization, validators, libraries, and sink policies.

### Every Warning Still Needs a Real Path

If a result is marked `TAINTED` at a sink, ask: which **caller context** did it come from, was it merged with other sources, is the call path genuinely feasible, and is there a context-appropriate check/sanitizer? The answers usually matter far more than knowing the tool carries a “context-sensitive” label.

## 15. Compilable and Runnable Java Example

Create `ContextSensitivityLab.java` to observe Java's **true runtime behavior**, then use it as a target to practice abstract reasoning.

```java
public final class ContextSensitivityLab {
    private ContextSensitivityLab() {}

    static String identity(String value) {
        return value;
    }

    static String wrapper(String value) {
        return identity(value);
    }

    static final class Box {
        int number;

        Box(int number) {
            this.number = number;
        }

        int read() {
            return number;
        }
    }

    static int read(Box receiver) {
        return receiver.read();
    }

    static void write(Box target, int value) {
        target.number = value;
    }

    static void run(boolean same) {
        String safe = wrapper("hello");  // Site W1
        String risky = wrapper(null);   // Site W2
        System.out.println(safe.length()); // 5
        System.out.println(risky == null);  // true

        Box first = new Box(10);
        Box second = same ? first : new Box(20);

        write(first, 30);
        write(second, 40);

        System.out.println(read(first));  // same: 40; otherwise: 30
        System.out.println(read(second)); // 40 in both cases
    }

    public static void main(String[] args) {
        run(true);
        run(false);
    }
}
```

Compile and run:

```bash
javac ContextSensitivityLab.java
java ContextSensitivityLab
```

Expected output:

```text
5
true
40
40
5
true
30
40
```

To inspect the Java calls at the bytecode level:

```bash
javac -g ContextSensitivityLab.java
javap -c -p ContextSensitivityLab
```

The `javap` command only displays JVM instructions; it **does not perform context-sensitive analysis**. Learners can locate `invokestatic` sites calling `wrapper`/`write` and `invokevirtual` for `receiver.read()`, then construct the ICFG by hand.

### Table to Fill In Before Running

| Program Part | Context 1 | Context 2 |
| --- | --- | --- |
| `wrapper` | W1 with input `"hello"` | W2 with input `null` |
| `identity` in `wrapper` | `[W1,I]` if keeping two call sites | `[W2,I]` if keeping two call sites |
| `run` | `same = true` | `same = false` |
| `second` | Aliases `first` | Different object from `first` |
| Final `first.number` | 40 | 30 |

When analyzing on a CFG/ICFG, the input `same` may be unknown; to deduce two separate columns within **the same call site `run`**, path/call-context information or appropriate branch splitting is also needed. Context based solely on **call site** does not automatically distinguish `run(true)` and `run(false)` inside `run` if they share one call site and use a coarse summary.

## 16. Analyzing Warnings: What Level of Evidence Is Enough?

Suppose a tool reports **possible null dereference** at `safe.length()` in the example:

| Question | How to Check |
| --- | --- |
| Which call did `safe` get its result from? | `wrapper("hello")` at W1 |
| Does `wrapper` call another helper? | Yes, `identity(value)` at site I |
| Were callers W1 and W2 merged inside `identity`? | Possible in a 1-call-site or coarse context-insensitive summary |
| Does the summary preserve result/argument relation? | If so, `safe != null` can be proved even when contexts merge |
| Is there any reassignment of `safe` or side effect? | Not in this example |
| Is there evidence of a real bug at `safe.length()`? | No: `safe` is always `"hello"` in the sample program |

If the tool genuinely warns within the valid semantics of the example, it may be a **false positive** from imprecise analysis; yet do not immediately blame “lack of context sensitivity” without verifying **the actual rule, bytecode, classpath, and how summaries work**. If it does not warn, that does not prove the tool uses 2-CFA either: there are multiple ways to reach the same conclusion.

### “May Be Null” vs. “Definitely Null” Warnings Differ

At `risky.length()` if uncommented and executed, the dereference definitely causes an NPE in the Java example; at `safe.length()` it does not. In an analyzer with two contexts, `NULL` and `NON_NULL` can be kept separate. In an analyzer that merges them into `MAYBE_NULL`, **the same “possible” warning severity** can appear at both locations even though the actual risk differs.

This is why reviewers must distinguish:

- **May report:** the analysis could not rule out the dangerous path.
- **Must report:** the analysis proved the hazard occurs on every valid path within the examined scope, when the rule/model allows that conclusion.
- **Concrete reproduction:** there is an input and test reproducing the bug on an actual Java/JVM runtime.

Individual tools' severity names and classifications may differ from these terms; do not infer guarantee levels solely from colors or priority labels on a dashboard.

## 17. Context Sensitivity Does Not Solve Every False Positive

Other situations can cause an analysis to over-warn or miss bugs:

| Cause | Example | How Far Context Sensitivity Helps |
| --- | --- | --- |
| Merging unrelated callers | Two calls to `identity` with different nullness | Can help directly |
| Lack of path sensitivity | One call site has an `if` excluding null | May not help |
| Overly coarse heap/alias | Two objects at the same allocation site are merged | Only helps if object/heap abstraction is also improved |
| Lack of field sensitivity | Writing `user.name` treated as writing `user.token` | Does not resolve directly |
| Over-approximate call graph targets | Interface assumed to have infeasible implementations | Can help when context/points-to filters targets; not always |
| Missing call graph targets | Reflection or native call unmodeled | Does not fix incompleteness |
| Java overflow or exceptions | Mathematical integer model instead of 32-bit `int` | Does not solve semantic modeling issues |
| Bounded loops/recursion | Dropping deep paths or unconverged summaries | Requires fixed points/invariants and soundness checks |
| Cache/baseline errors | Using stale results from an old commit/ruleset | Requires invalidation and reproducibility |

**Soundness and precision are two distinct criteria.** A context-insensitive analysis can be **sound yet imprecise** when merging states with `join`. A context-sensitive analysis can still be **unsound** if it omits targets, exceptions, aliases, or uses summaries that do not cover all behaviors.

In practical tools, missing warnings can also occur because a rule is **disabled**, code types are excluded, resources ran out, or the bug falls outside the analyzer's scope. “No warnings seen” is not synonymous with “proven safe.”

## 18. Trade-offs: Precision, Performance, and Reproducibility

### Why Not Set `k` Very Large?

Retaining more call sites in contexts increases distinguishing power, but can also:

1. Multiply the number of state versions/summaries stored for the same method.
2. Enlarge points-to tables, call graphs, and data-flow graphs.
3. Increase worklist iteration counts, especially with recursion and interprocedural loops.
4. Make cache invalidation after code edits more complex.
5. Push IDE/CI response times past budget, even though reports may become more precise.

For a small method called in thousands of places, deeply analyzing every context can cost more than the precision gained. Conversely, for a security helper called with both trusted and untrusted data from many sources, separating contexts can sharply improve warning quality.

### What Should Be Measured?

| Metric | Meaning |
| --- | --- |
| Number of contexts per method | Measures state-space growth |
| Number of states/worklist iterations | Estimates computational work |
| Time and memory | Usability in IDE/build/CI |
| New or disappeared warnings | Observes impact of configuration changes |
| Verified warning rate | Real quality, not just warning volume |
| Results on bug fixtures/tests | Checks false positives and false negatives against a known benchmark |

One should not merely count “fewer warnings” to declare an analyzer better: fewer warnings can result from **more precise analysis**, or from **missed paths/scope limits**. Evaluation requires tests, evidence, and comparable configurations.

## 19. Bringing Knowledge to IDE, Build, and CI

Java analysis tools differ in scope and architecture:

- **Error Prone:** checks bug patterns during Java compilation; do not assume every checker uses context-sensitive interprocedural analysis.
- **PMD:** many rules over source/AST and type resolution; data-flow depth depends on the rule and version.
- **SpotBugs:** analyzes bytecode for bug patterns; detectors do not necessarily share the same abstract domain or level of context sensitivity.
- **Aggregator platforms like SonarQube:** provide rules, dashboards, and quality gates; inspect the specific analyzer and configuration to know its reasoning depth.

When a warning appears only in CI or disappears after a plugin upgrade, record:

| Field to Record | Example Information |
| --- | --- |
| Commit/branch | Revision actually scanned by the report |
| JDK and compiler | Version used to build source/bytecode |
| Source vs. bytecode analysis | Source, bytecode, and accompanying debug metadata |
| Classpath and dependencies | Classes and implementations visible to the analyzer |
| Tool, plugin, and rule version | Rule ID, severity level, scope |
| Analysis settings | Context/timeout limits if configurable and documented |
| Test suite/reproduction path | Input and relevant call chain |
| Cache, generated code, baseline | Were stale results properly invalidated? |

Without tool documentation confirming “running 1-CFA”, **do not claim** it uses 1-CFA merely because a warning resembles an example. In a report, write: “Hypothesis: facts from two calls were merged in the callee; verify against trace, rule, and analyzer documentation.”

When suspecting inconsistent incremental analysis caches, compare against a clean full-scope scan on the same commit, ruleset, and dependencies—if the tool supports it. Do not attribute warning count changes to code edits if configuration changed simultaneously.

## 20. Hands-On Multi-Context Tracing Exercises

### Exercise A — Identifying Caller, Callee, and Call Sites

With:

```java
static int inc(int n) { return n + 1; }

static int twice(int n) {
    return inc(inc(n));
}

static void run() {
    int a = twice(4);
    int b = twice(8);
}
```

1. Identify which method is the caller/callee in each relationship.
2. Count the **call sites** of `twice` in `run` and of `inc` in `twice`.
3. For `twice(4)` and `twice(8)`, write call strings of max length 1 and 2 for the inner `inc` calls.
4. Explain why the two `inc(n)` expressions occur **at two different syntactic locations** in `inc(inc(n))`, even though they call the same method.

### Exercise B — Nullness Across Two Calls

Given:

```java
static String identity(String x) { return x; }

static void run() {
    String a = identity("ok");
    String b = identity(null);
}
```

1. Compute `IN`/`OUT` of `identity` using one shared nullness summary merging both calls.
2. Recompute if the summary is split by the two call sites.
3. State a **relational** summary that can preserve precision even without splitting contexts.

**Check:** shared nullness summary gives `MAYBE_NULL`; two contexts give `NON_NULL` and `NULL`; a relational summary can express `return == argument0`.

### Exercise C — 1-Call-Site Differs from 2-Call-Site

With `wrapper` from Section 5:

1. Label W1, W2, and I for the three call sites.
2. Write the contexts of `wrapper` and `identity` when `k = 1`.
3. Write the contexts of `identity` when `k = 2`.
4. Explain why changing from `k=1` to `k=2` can reduce merging at the helper layer.
5. Give one reason a relational summary might still not need `k=2`.

**Check:** when `k=1`, both calls to `identity` from `wrapper` share context `[I]`; when `k=2`, they are `[W1,I]` and `[W2,I]`.

### Exercise D — Object Sensitivity and Points-To

Given:

```java
Reader first = new Reader("ok");
Reader second = new Reader(null);
String a = first.read();
String b = second.read();
```

1. Assign labels `@R1` and `@R2` to the two abstract receivers for the two allocation sites.
2. Compute the state of field `label` per receiver.
3. Show why merging receivers can produce `MAYBE_NULL` at both calls.
4. Change the code so both objects are created at a single allocation site inside a loop; explain why receiver contexts might merge again.

### Exercise E — Comparing Flow, Path, and Context

With:

```java
static String choose(String x, boolean useDefault) {
    if (useDefault) {
        return "default";
    }
    return x;
}

static void run() {
    String a = choose(null, true);
    String b = choose(null, false);
}
```

1. Identify the **two call sites** of `choose`.
2. Explain how context sensitivity helps separate the `useDefault` inputs of the two calls.
3. Why does an analysis inside `choose` still need to model the **true/false branches**?
4. Write the runtime values of `a` and `b`.
5. If an analyzer merges contexts yet retains a relational summary on `useDefault`, can the result still be precise?

**Check:** `a = "default"`, `b = null`; precision depends on how conditions and summaries are represented.

### Exercise F — Verifying a Warning in a Project

Pick **one real warning** appearing in a Java project (nullness, taint, resource, alias, or helper return value). You do not need to pick a new tool if the project already has an appropriate analyzer.

Fill out the table:

| Evidence | Information to Record |
| --- | --- |
| Warning | Tool, version, rule ID, code line, and commit |
| Call chain | Caller → call site → callee → return location |
| Assumed context | Which call sites/receivers might have been merged? |
| State | Nullness/taint/points-to at the point of use |
| Verification | Reproducing test, guard conditions, API contract, or other calls |
| Conclusion | True positive, false positive, or needs investigation |

Do not invent rule IDs or claim the tool uses 1-CFA/object sensitivity without documentation evidence. If the report has no relevant warnings, record that fact along with the scan's limitations.

### Self-Assessment Checklist

| Competency | Achieved When |
| --- | --- |
| Recognizing call sites | Distinguishes call location from runtime invocation |
| 0/1/2 call context | Manually constructs call-string suffixes for `k` |
| Interprocedural data-flow | Explains why merging inputs can lose precision |
| Return matching | Does not route a return from call A back to site B |
| Object sensitivity | Distinguishes runtime receivers from abstract receivers |
| Independent sensitivities | Does not confuse context with path/flow/field |
| Warnings | Provides a call path and evidence for conclusions |
| Performance | Explains the benefits and costs of increasing context depth |

## 21. Common Misconceptions

1. **“Context-sensitive means analyzing every execution path.”** No; path sensitivity is a different dimension.
2. **“Context-insensitive always warns falsely.”** No; relational summaries or local rules can still be precise enough.
3. **“One call site equals one runtime call.”** False; a call site in a loop can execute many times.
4. **“`k=1` always distinguishes every caller.”** No; two different callers can reach a helper through the same call site inside a wrapper.
5. **“Making `k` larger never has a cost.”** False; states, summaries, and processing costs can grow sharply.
6. **“Object-sensitive means every runtime object is distinguished.”** No; one abstract receiver can represent many instances.
7. **“Having a call graph means it is already context-sensitive.”** No; knowing method targets does not automatically create contexts.
8. **“Without a receiver, object sensitivity still works identically.”** Static methods have no `this`, requiring different rules/contexts.
9. **“A single summary always loses input–output relationships.”** No; a relational summary can express effects in terms of parameters.
10. **“Context sensitivity automatically fixes aliases, fields, overflow, and reflection.”** No; those components require additional modeling.
11. **“Every Java analyzer uses 1-CFA or 2-CFA.”** No; strategies vary by tool, rule, and version.
12. **“A warning disappearing after raising sensitivity means the code is definitely bug-free.”** No; coverage and model soundness must still be verified.

## 22. End-of-Lesson Self-Check Questions

1. What does context sensitivity distinguish that a context-insensitive interprocedural analysis typically merges?
2. Two calls to the same callee on two different lines of code represent how many call sites? What about a single line called inside a loop?
3. Why can `identity("ready")` and `identity(null)` produce `MAYBE_NULL` when using a shared nullness summary?
4. How does a summary `return == argument0` overcome that limitation?
5. Write the call strings for `k=0,1,2` along `main → wrapper → identity`.
6. Why can `k=1` fail to distinguish `identity` called through two different contexts of `wrapper`?
7. On what basis does object sensitivity select contexts? Why does allocation-site abstraction affect the result?
8. Give an example that is context-sensitive yet path-insensitive; give an example that is flow-sensitive yet context-insensitive.
9. Why must call/return paths be matched properly in an ICFG? What goes wrong if A's return flows to B?
10. With recursion, why can we not store infinite call strings while guaranteeing a finite analysis budget?
11. In a Java program with dynamic dispatch, why can context sensitivity not replace call-graph resolution?
12. When a taint warning arises in a shared helper, which callers must be examined and why?
13. When warning counts drop after a configuration change, what must you measure and verify before claiming quality improved?
14. If IDE and CI give different results, what roles do JDK, classpath, rules, bytecode, and caches play?

**Key takeaway:** **Context sensitivity** enables static analysis to distinguish **the same method across different calling situations**, rather than always mixing all inputs, heap effects, and results into one shared summary. Call-site sensitivity records call locations; object/type sensitivity uses receiver or type information. Separating contexts can improve precision for nullness, taint, alias, and resource reasoning, yet carries a cost and **does not replace** flow, path, field sensitivity, or accurate Java/JVM modeling. When reading warnings, trace **which context led to the dangerous state**, path evidence, and practical tool limits, rather than guessing from an algorithm's name.
