# Method Summaries: Preconditions, Postconditions, and Side Effects

In **interprocedural analysis**, the hardest challenge rarely lies in a single assignment or a standalone `if` branch. Java programs constantly invoke other methods: passing arguments, receiving results, mutating objects, throwing exceptions, or crossing into library APIs. If a static analyzer understands only the code inside the current method, it may not know **what a call just did** to the values being tracked.

A key technique for solving this is the **method summary** (or *function summary*): a concise description of **which inputs lead to which behaviors**, **what properties the return value has**, and **which state may be modified**. Rather than re-reading the entire callee body at every call site, the analyzer can apply precomputed summaries to continue propagating facts through the call graph.

This lesson belongs to the **Interprocedural Analysis** chapter of the Java source and bytecode static analysis module. It focuses on three questions: **preconditions**, **outcomes**, and **side effects**, while connecting them to nullability, dataflow, abstract interpretation, taint analysis, bug warnings, and integration into IDE, build, and CI.

After this lesson, you can:

1. Distinguish a *summary* from a Java signature, API comments, and direct *inlining* of the method body.
2. Read a summary containing **preconditions**, **postconditions**, **exceptional outcomes**, and **frame/modifies conditions**.
3. Write a summary for a Java method, including pre/post object states and return values.
4. Apply a summary at a call site, handling both normal return paths and exceptional paths.
5. Understand summaries for nullability, resources, taint, aliasing, polymorphism, recursion, and unknown library calls.
6. Assess why an overly coarse summary can cause false positives, whereas an overly optimistic summary can cause false negatives.

## 1. What Is a Method Summary?

A method can be viewed as a transformation from a **pre-call state** to **one or more post-call states**. A summary records the relevant aspects of this transformation without necessarily retaining all internal statements.

For instance, a summary might state:

> If the input argument is non-null, the method returns a non-null string; it does not write to the input object; if the condition fails, it throws `IllegalArgumentException`.

This is **semantic** information, not merely syntactic information. A signature like `String normalize(String text)` by itself **does not guarantee** a non-null result, does not say whether objects are mutated, and does not reveal which exceptions may be thrown.

### 1.1. Common Components

A mnemonic notation, not a mandatory tool format:

```text
Summary(method) = {
    assumptions / preconditions,
    normal outcomes (return value + postconditions),
    exceptional outcomes,
    reads / writes / allocates / escapes,
    extra facts relevant to the analysis
}
```

| Component | Question answered | Example |
| --- | --- | --- |
| **Precondition** | When is calling permitted or when is the success path guaranteed? | `amount >= 0`; `receiver != null` |
| **Normal postcondition** | Once the method returns normally, what is guaranteed to hold? | `result >= 0` or `result != null` |
| **Result–input relation** | How does the result depend on inputs? | `result == old(balance) + amount` |
| **Exceptional outcome** | When and how can the method throw an error? | May throw `NullPointerException` if input is null |
| **Side effects / effects** | What can the method alter besides its return value? | Writes `account.balance`, updates collections, performs I/O |
| **Frame/modifies condition** | Which state may be modified, and which is preserved? | Writes only `account.balance`; other modeled fields stay unchanged |
| **Specialized facts** | Which property supports the rule being checked? | Taint flows from argument to result; resource closed on which path |

Some checkers store only nullability and exceptions; taint tools may record source–sink relations; numeric analyses may store intervals or relational value constraints. **There is no universal summary structure mandated across all Java tools.**

### 1.2. How Does a Summary Differ from Inlining?

**Analysis inlining** at a call site corresponds to bringing the callee's body into the current context and continuing analysis through it. It can be accurate in that context, but grows expensive if the same method is called many times.

**Using a summary** replaces the method body with a reusable input–output description:

```mermaid
flowchart LR
    A["Caller: calls method(arg)"] --> B["Bind arguments to parameters"]
    B --> C["Look up or compute method summary"]
    C --> D["Apply conditions, results, and effects"]
    D --> E["Caller: continue analysis"]
    D --> F["Exceptional branch if feasible"]
```

The strengths of summaries are **reusability** and **scalability**. The trade-off is that a summary can omit relations useful only to a specific caller. An engine can combine general summaries with context-specific re-analysis when needed.

## 2. Preconditions: `requires`, Assumptions, and Caller Obligations

In *design by contract*, a **precondition** describes what the caller must ensure to receive the promised postcondition. When analyzing a Java method that validates inputs and explicitly throws exceptions, distinguish:

- **Condition for the normal return path to occur.** E.g., `amount >= 0`.
- **Condition the API asks callers to respect.** E.g., documentation stating `requires amount >= 0`.
- **Condition checked in code that leads to an exceptional path when false.** E.g., `if (amount < 0) throw ...`.

These three can be related, yet are not always identical. A caller failing to guarantee a precondition **does not automatically prove a runtime bug**, if the API explicitly handles invalid input via an exception path; the summaries of all exits must be read together.

### Example: A Pure Function with a Normal Condition

```java
static int percentage(int value, int total) {
    if (total <= 0) {
        throw new IllegalArgumentException("total must be positive");
    }
    return value * 100 / total;
}
```

A **simplified** summary:

```text
normal requires: total > 0
normal result:   result = JavaIntDivide(JavaIntMultiply(value, 100), total)
exception:       total <= 0 -> IllegalArgumentException
modifies:        does not mutate heap visible via parameters
```

Do not write `result = (value * 100) / total` and arbitrarily conclude the result lies in `[0,100]`: `value` is unconstrained, and `int` multiplication can overflow. A summary must match Java semantics and the property being proved.

**Analysis at the caller:** if the caller proves `total > 0`, it can prune the `IllegalArgumentException` branch caused by this check. Otherwise, it must keep the throwing possibility or refine conditions per branch.

## 3. Outcomes and Side Effects: A Running Java Example

Consider the class and method below:

```java
import java.util.Objects;

final class Account {
    int balance;

    Account(int balance) {
        this.balance = balance;
    }
}

static int addCredit(Account account, int delta) {
    Objects.requireNonNull(account, "account");

    if (delta < 0) {
        throw new IllegalArgumentException("negative credit");
    }

    int updated = Math.addExact(account.balance, delta);
    account.balance = updated;
    return updated;
}
```

This is an **illustrative analysis example**, not a complete financial design: `int` and concurrent threads would be unsuitable for real monetary balances. Standalone `static` methods in this lesson are understood to reside in an appropriate Java class. The example clearly highlights **field reads**, **field writes**, **return value**, and **exceptional paths**.

### 3.1. Separating Output Cases

Let `b₀ = old(account.balance)` denote the field value immediately before the call, and `d = delta`. On the normal return path, these conditions must hold:

```text
account != null
delta >= 0
Integer.MIN_VALUE <= b₀ + delta <= Integer.MAX_VALUE
                  (addition in the formula is over mathematical integers)
```

Then:

```text
returnValue = b₀ + delta
account.balance (after) = returnValue
delta (after) = delta (before)
```

Here `old(...)` denotes the **pre-call** state, not Java syntax. The initial balance is not required to be positive: the code does not check that. `Math.addExact` ensures `int` addition throws `ArithmeticException` instead of silently overflowing.

Main exceptional paths:

| Condition | Outcome | Writes `account.balance`? |
| --- | --- | --- |
| `account == null` | `NullPointerException` from `requireNonNull` | No |
| `account != null ∧ delta < 0` | `IllegalArgumentException` | No |
| `account != null ∧ delta >= 0` and sum overflows `int` | `ArithmeticException` from `addExact` | No |
| Valid inputs and no overflow | Returns new total | **Performs a write** to the field |

All branches are listed under ordinary sequential execution, excluding abnormal environment errors or concurrent threads modifying `balance`. The null check executes first; therefore if both `account == null` and `delta < 0`, the actual exception comes from the null check, not the `delta` check.

### 3.2. Writing a Summary for the Method

A concise summary could read:

```text
METHOD: addCredit(account: Account, delta: int) -> int

NORMAL OUTCOME:
  requires account != null
           AND delta >= 0
           AND sum(old(account.balance), delta) fits Java int
  ensures  return == old(account.balance) + delta
           AND account.balance == return
  writes   account.balance
  preserves other Account fields, in the sequential model

EXCEPTIONAL OUTCOMES:
  account == null                     -> NullPointerException
  account != null AND delta < 0       -> IllegalArgumentException
  account != null AND delta >= 0
     AND sum does not fit int         -> ArithmeticException
  writes on these paths: none
```

This summary is stronger than `"method returns int"`: it expresses **the relation between return value and object field**, separates normal and exceptional paths, and identifies **the written field**.

**Note:** `writes account.balance` describes *a write operation occurring* on the normal path; it does not guarantee the final value differs from the initial value. If `delta == 0`, the field is written with the same value.

### 3.3. Applying the Summary at a Call Site

```java
Account a = new Account(20);
int result = addCredit(a, 5);
System.out.println(a.balance + ":" + result);
```

Immediately before the call, the analyzer knows:

```text
reference a != null
old(a.balance) = 20
delta = 5
```

It maps the callee's formal parameter `account` to the caller's actual reference `a`, and `delta` to `5`. From the summary it infers:

```text
normal result = 25
a.balance after call = 25
none of the three listed exceptions occur
```

Therefore, in a sequential model with no hidden effects, `println` prints `25:25`. The analyzer **need not re-open the entire body** of `addCredit` if the summary is sufficiently accurate.

By contrast:

```java
Account a = new Account(Integer.MAX_VALUE);
int result = addCredit(a, 1);
```

The no-overflow constraint fails: `Math.addExact` throws `ArithmeticException`; `account.balance = updated` **does not execute**. An analyzer that merges all paths and naively assumes the field was updated after the call will reach a wrong conclusion.

## 4. Types of Postconditions to Distinguish

A postcondition is not just "the return value." It can describe **properties**, **relations**, **heap state**, **resource ownership**, or **data flow**.

### 4.1. Result Properties Independent of Concrete Values

```java
static String normalizeName(String name) {
    if (name == null) {
        return "";
    }
    return name.trim();
}
```

A nullability summary can be:

```text
requires: no non-null condition on name
normal ensures: return != null
exceptional: no NPE solely due to name == null
modifies: no heap mutations observable through name
```

`String.trim()` returns a non-null `String` on a non-null receiver, and `String` is *immutable*. The method neither assigns fields nor mutates input objects.

A caller can write:

```java
String normalized = normalizeName(source);
int length = normalized.length(); // No NPE from normalized == null.
```

The analyzer must distinguish the possibility `source == null` before the call from the non-nullness of `normalized` after the call. Marking the output "maybe null" simply because the input can be null produces unnecessary warnings.

### 4.2. Relations Between Result and Inputs

```java
static int clampToNonnegative(int value) {
    return Math.max(value, 0);
}
```

A strong postcondition valid for every `int`:

```text
return >= 0
return == value    if value >= 0
return == 0        if value < 0
```

A summary saying `return != null` is meaningless for primitive `int` and misses the property being checked. An **interval-domain** summary can retain `return ∈ [0, Integer.MAX_VALUE]`; a relational summary can further preserve the dependency on `value`.

### 4.3. Frame Condition: What Is Not Modified

Consider:

```java
final class Order {
    int quantity;
    String note;
}

static void updateQuantity(Order order, int newQuantity) {
    Objects.requireNonNull(order);
    order.quantity = newQuantity;
}
```

On the normal return path, the method writes `order.quantity` but does not write `order.note`. If the analyzer knows `order.note != null` before the call, a summary with an accurate *frame condition* preserves that fact after the call.

Conversely, if a tool assumes **every field of every passed object may be mutated**, it can wipe out facts that still hold, causing false positives. Still, frame conditions must account for **aliasing** and indirect calls; one cannot assume "only the variable name `order` appears, so no other reference can change."

## 5. Side Effects: Why Tracking Only Return Values Is Insufficient

Side effects (*effects*) can include:

| Effect kind | Java example | Analysis concern |
| --- | --- | --- |
| **Field write** | `user.active = true` | Post-call heap state |
| **Array element write** | `values[0] = 7` | Index and array aliasing |
| **Collection mutation** | `list.add(item)` | Size/contents, ownership, aliasing |
| **Object allocation** | `return new Account(0)` | Fresh object, unaliased with certain existing objects if proved |
| **I/O** | Reading files, sending requests, logging | I/O failures, security, determinism, side effects |
| **Resources** | Opening/closing streams, transactions | Closing obligations and exception paths |
| **Synchronization/concurrency** | Locks, volatiles, starting threads | Shared state and ordering assumptions |
| **Throwing exceptions** | `throw new IllegalStateException()` | Abnormal control flow |

Some analyzers distinguish only `pure` vs. `impure`; others track exact memory regions via `may-write`, `must-write`, `read`, and `escape`. **Having no heap-write effects** does not necessarily mean having no observable effects (for instance, reading system time or throwing an exception).

### 5.1. May-Write vs. Must-Write

```java
static void maybeReset(Account account, boolean reset) {
    if (reset) {
        account.balance = 0;
    }
}
```

Given `account != null`:

- `may-write(account.balance) = true`: the `reset == true` branch writes the field.
- `must-write(account.balance) = false`: the `reset == false` branch does not write.
- If `reset == true` is known, the write occurs on the normal return path.

A summary recording only "method modifies `balance`" without distinguishing **may** from **must** can suffice for conservative analysis, yet is too coarse for rules requiring assurance that an update definitely occurred.

### 5.2. Aliasing Spreads Effects Across Multiple References

```java
static void setBoth(Account first, Account second) {
    first.balance = 10;
    second.balance = 20;
}
```

Assume `first` and `second` are non-null. If they **point to the same object**, the resulting `balance` is `20`. If they are distinct, `first.balance == 10` and `second.balance == 20`.

A sufficiently expressive summary can distinguish:

```text
Case 1: first == second
    normal: first.balance == 20

Case 2: first != second
    normal: first.balance == 10 AND second.balance == 20
```

A summary recording only `writes first.balance` and `writes second.balance` can still suffice to weaken facts on aliased heap locations, though it cannot infer the exact postconditions shown above.

**Core takeaway:** Passing object references in Java passes **the value of the reference**. A callee cannot change the caller's local variable `a` by reassigning its own parameter, yet it can mutate **the object that both references point to**.

## 6. Summarizing Two Exit Paths: Normal and Exceptional

A Java method does not always return. It can throw checked or unchecked exceptions, transferring control to `catch`/`finally` or out of the caller.

```java
static int safeParse(String raw) {
    Objects.requireNonNull(raw);
    return Integer.parseInt(raw);
}
```

In the method model:

```text
normal:
    raw != null
    raw is a valid integer string per parseInt rules
    return is the parsed int value

exceptional:
    raw == null -> NullPointerException
    raw != null but unparseable -> NumberFormatException

heap effects:
    does not write to the raw object
```

If the caller writes:

```java
try {
    int value = safeParse(text);
    consume(value);
} catch (NumberFormatException ex) {
    handleBadNumber();
}
```

the `NumberFormatException` path is caught in the caller; the `NullPointerException` path from the null check is not caught by `catch (NumberFormatException)`. An analyzer recording only "may throw `RuntimeException`" loses precision about **which handler receives control**.

### Exceptions Also Determine Side Effects

```java
static void save(Account account, int delta) {
    int next = Math.addExact(account.balance, delta);
    account.balance = next;
}
```

If `Math.addExact` throws `ArithmeticException`, the field assignment **has not executed**. If a summary asserts the field is always updated regardless of outcome, it misrepresents the code.

For methods with `try/finally` or `try-with-resources`, summaries must account for cleanup effects along the appropriate exit paths. For instance, `close()` can be **invoked** yet still throw `IOException`; never equate "attempted to close" with "definitely closed cleanly."

## 7. Specialized Summaries for Security and Taint Analysis

In *taint analysis*, summaries generally care more about **label sources**, **propagation paths**, **sanitizers/validators**, and **sinks** than exact numeric values.

An illustrative example using Servlet and JDBC (assuming imports from `jakarta.servlet.http` and `java.sql`):

```java
static String readName(HttpServletRequest request) {
    return request.getParameter("name");
}

static String makeQuery(String name) {
    return "SELECT id FROM users WHERE name = '" + name + "'";
}

static void lookup(HttpServletRequest request, Connection connection)
        throws SQLException {
    String sql = makeQuery(readName(request));

    try (Statement stmt = connection.createStatement();
         ResultSet rows = stmt.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

### 7.1. Three Summaries Combining into One Data Path

| Method/API | Required taint summary | Role |
| --- | --- | --- |
| `request.getParameter(...)` | Return value may originate from user-supplied data | **Source** |
| `readName(request)` | Return inherits label from `getParameter` | Propagates label across call |
| `makeQuery(name)` | Return inherits label from `name` via string concatenation | **Propagation** |
| `Statement.executeQuery(sql)` | Untrusted data in SQL structure poses risk | **Sink** |

```mermaid
flowchart TD
    A["HTTP request parameter<br/>source"] --> B["readName(): return tainted"]
    B --> C["makeQuery(name): taint propagates to SQL"]
    C --> D["lookup(): Statement.executeQuery(sql)"]
    D --> E["SQL injection warning with data path"]
```

The summary for `makeQuery` does not need to remember **the entire SQL string** if the goal is only taint label propagation, yet it must show that the return depends on argument `name`.

Not every method named `sanitize` actually cleans data adequately. A **sanitizer** clears a taint label only when properly modeled for the **sink context** (SQL, HTML, shell, URL, etc.). An HTML-escaping function does not prove a string is safe for direct concatenation into SQL.

### 7.2. Fix at the Query-Building API, Not Just by Renaming Variables

For SQL condition values, use placeholders:

```java
static void lookupSafely(String name, Connection connection)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, name);
        try (ResultSet rows = ps.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

`PreparedStatement` separates **parameter values** from SQL structure in this case. An analyzer can use summaries for `setString`/`executeQuery` to recognize that untrusted data is passed as a **bound value** rather than interpolated directly into SQL syntax.

Similarly, other security summaries can track secrets through helpers to a logger, request data through path-construction functions, or validated inputs to a sensitive API.

## 8. Computing and Applying Summaries in the Call Graph

Summaries are computed during interprocedural analysis, usually combining the **call graph**, IR/CFG, and dataflow state transformers.

Suppose:

```java
static String normalize(String s) {
    return s == null ? "" : s.trim();
}

static int displayLength(String s) {
    String n = normalize(s);
    return n.length();
}

static void render(String s) {
    System.out.println(displayLength(s));
}
```

Simple call graph:

```mermaid
flowchart TD
    A["render(s)"] --> B["displayLength(s)"]
    B --> C["normalize(s)"]
```

Conceptual analysis sequence:

1. Find and resolve calls that can occur in the program.
2. Analyze `normalize`, obtaining the summary **return is non-null** and **does not mutate relevant state**.
3. Apply that summary at the call inside `displayLength`: `n` is non-null; `n.length()` cannot throw NPE from a null receiver.
4. Compute the summary of `displayLength`: accepts null or non-null input, returns `int >= 0` per string length semantics; does not mutate `s`.
5. Apply `displayLength`'s summary at `render`; continue analyzing the print call.

Not every tool computes summaries in a fixed bottom-up leaf-to-root order. With mutual calls, recursion, or dynamic dispatch, the engine may need to iterate and widen states.

### 8.1. Call-Site Application Sequence

At a call `r = m(a1, a2)`, a general procedure:

```text
1. Evaluate receiver and arguments in Java evaluation order.
2. Determine possible target methods.
3. Map actual receiver/arguments to formal parameters.
4. Check/refine the summary's preconditions.
5. Produce the normal post-call state and return value r.
6. Apply heap / alias / resource / taint updates.
7. Create exceptional edges to matching handlers/exits.
8. Join or keep separate states across multiple call targets.
```

The **argument evaluation** step must not be skipped. For example, `m(nextId(), current())` has side effects and left-to-right execution order; replacing the call with a summary must not drop effects occurring **before the callee begins**.

### 8.2. Preconditions at the Call Site

If a summary has precondition `arg != null`, the caller may:

- **Prove satisfaction:** apply the stronger postcondition of the valid path.
- **Prove violation:** a contract failure or specific exception path may occur if the API models throwing.
- **Lack sufficient info:** split conditions across branches, keep multiple possibilities, or emit a conservative warning per tool policy.

A precondition **is not an authorization to blindly assume truth**. If an analyzer applies a postcondition after assuming `arg != null` without checking the caller, it can silently suppress real bug paths.

## 9. Polymorphism and Dynamic Dispatch: Whose Summary Applies?

In Java, a call through an interface or superclass can reach **multiple implementations** depending on the runtime object type.

```java
interface PricePolicy {
    int finalPrice(int base);
}

final class NoDiscount implements PricePolicy {
    public int finalPrice(int base) {
        return base;
    }
}

final class TenOff implements PricePolicy {
    public int finalPrice(int base) {
        return Math.max(0, base - 10);
    }
}

static int quote(PricePolicy policy, int base) {
    return policy.finalPrice(base);
}
```

If `policy` is non-null and can only be one of the two classes above, a conservative summary for `quote` can say:

```text
return ∈ { base, max(0, base - 10) }
does not write to policy in these two implementations
```

Do not automatically infer `return >= 0` if `base` can be negative: `NoDiscount` can return negative values. Also account for `int` subtraction overflow in `TenOff`: although `Math.max(0, base - 10)` always returns a non-negative value, that value does not necessarily equal `max(0, base - 10)` when subtraction on the right-hand side is interpreted over unbounded mathematical integers.

If **another implementation** at runtime can throw an exception or mutate state, the virtual call's summary must reflect that possibility. Common strategies:

| Strategy | Approach | Trade-off |
| --- | --- | --- |
| **Class hierarchy analysis (CHA)** | Considers possible targets from class/interface hierarchy | Broad; may include infeasible targets |
| **Points-to/call-graph refinement** | Uses info on which objects can reach the receiver | More precise when points-to info is strong |
| **Context-sensitive analysis** | Separates callers or receiver objects | Less conflation, higher resource cost |
| **Conservative unknown call** | Fallback for unknown targets | Preserves soundness, loses substantial precision |

Reflection, dynamic class loading, native code, and external libraries can make the call graph **incomplete**. A sound summary must rest on explicit assumptions about which targets the analyzer actually covers.

## 10. Recursion, Cycles, and Summary Fixed Points

When a method calls itself or methods call one another mutually, summaries cannot be computed in a single pass from leaves to roots.

```java
static int factorialBounded(int n) {
    if (n <= 1) return 1;
    return n * factorialBounded(n - 1);
}
```

Calling `factorialBounded` with large `n` can overflow `int` multiplication, so we cannot attach the postcondition "always returns exact mathematical `n!`" for all `n`. Relationships across recursive calls also depend on the `n - 1` constraint and base condition.

A tool may:

1. Find **strongly connected components** (SCCs) of the call graph containing recursive functions.
2. Start with an approximate summary in the appropriate abstract domain and boundary state.
3. Analyze method bodies using current summaries for internal calls.
4. Update summaries and iterate to a **fixed point**, or apply a depth bound or **widening** strategy.

If summaries can grow indefinitely in an infinite-height domain, a convergence mechanism is needed. If a tool **cuts off recursion depth** and drops unexplored paths, it cannot conclude from that cutoff that all calls are safe.

### Context-Sensitive vs. Context-Insensitive Summaries

A context-insensitive summary may say "`normalizeName` always returns a non-null string" and remain useful for all callers. Yet for methods strongly dependent on inputs, conditional summaries are usually better:

```java
static String maybeUppercase(String input, boolean enabled) {
    if (!enabled) return input;
    return input == null ? "" : input.toUpperCase();
}
```

Conditional summary:

```text
enabled == true  -> return != null
enabled == false -> return == input
heap: does not write to input
```

An overly coarse summary `return MAYBE_NULL` is **sound** yet can trigger false positives for callers where `enabled == true`. Keeping argument-dependent branches in summaries supports reuse without prematurely losing precision.

## 11. Libraries Without Source Code, Bytecode, and Declared Summaries

An analyzer can process:

- **Source code:** uses AST, types, CFGs, and method bodies to infer summaries.
- **`.class` bytecode:** uses JVM instructions, exception tables, local slots, type descriptors, and invocations to analyze when source is absent.
- **Annotations/API contracts:** uses declared or verified specs, e.g., nullability, purity/no-heap-writes, resource checks.
- **Specialized library models:** built-in knowledge of `Map.get`, `Objects.requireNonNull`, `PreparedStatement`, or framework APIs.
- **Unknown summary:** when code or models are missing, applies conservative fallbacks per tool policy.

**Do not treat comments or method names as absolute proof.** For instance, the name `safeParse` does not guarantee no exceptions are thrown; `@NonNull` means something only under the active checker and annotation conventions. A hand-written summary that is **wrong** can hide real bugs.

### Unknown Calls Must Retain Possible Effects

```java
static int readAfterPlugin(Account a, Plugin plugin) {
    int before = a.balance;
    plugin.update(a);
    return a.balance - before;
}
```

Without knowing what `plugin.update` does, an analyzer sound for the relevant property must consider that `update` could modify `a.balance`, throw exceptions, or store references elsewhere. It cannot assume:

```text
plugin.update(a) -> no effect
```

merely because no method body appears in the current source. Conservative models may treat reachable heap regions as written or results as unknown. The exact "havoc" scope depends on alias analysis, contracts, and tool limits.

Conversely, if solid evidence proves the plugin only reads `a`, supplying a *no-write summary* can suppress spurious warnings.

## 12. Soundness of Summaries and False Positives / False Negatives

A **sound over-approximation** summary must cover all outcomes and side effects possible under the modeled assumptions. Intuitively:

```text
ConcreteOutcomes(method, allowed inputs)
    ⊆ OutcomesAllowedBySummary(method, allowed inputs)
```

This does not necessarily minimize warnings. The wider the summary, the more spurious paths the analysis must keep, especially at branch join points.

| Summary flaw | Consequence | Example |
| --- | --- | --- |
| **Omitting real effects** | Risk of false negative | Not modeling that `plugin.update(account)` writes `balance` |
| **Overly optimistic return** | Risk of false negative | Marking result `@NonNull` despite a null-returning branch |
| **Omitting exceptional exits** | Missed bug/resource paths | Assuming `readLine()` always returns normally |
| **Overly broad havoc** | Prone to false positives | Treating all heap fields as potentially modified after a pure call |
| **Merging branches into one result** | Loses relations, over-warns | `enabled == true` still treated as possibly returning null |
| **Missing a virtual call target** | Risk of false negative | Ignoring an interface implementation that throws |

Having zero warnings **does not mean** every summary is accurate. When reading warnings, know where the analyzer gets its summaries: source bodies, bytecode, annotations, API model packs, or fallback assumptions.

### How to Investigate a Warning with an Interprocedural Origin

1. **Open the call chain** from the warning site back to the method supplying the data.
2. **Identify preconditions** and actual argument values at call sites.
3. **Trace returns/postconditions:** is the value guaranteed non-null, nonzero, in-range, or validated?
4. **Look for effects:** can the callee modify fields, collections, resources, or shared state used by the caller?
5. **Check exceptional outcomes:** is there a throwing path before an update or cleanup executes?
6. **Verify API models and call targets:** are libraries, classpaths, bytecode, reflection, or dynamic dispatch missing?
7. **Fix faulty code or contracts**, re-run tests/analyzers; if truly a false positive, apply a narrow suppression with justification.

## 13. Applying Summaries in IDE, Build, and CI

Java IDEs and checkers do not always display summaries explicitly as `requires/ensures/modifies`. Some report only at the error site, while others display data-flow traces or paths across multiple methods.

| Context | Role of summaries | Practical considerations |
| --- | --- | --- |
| **IDE** | Reuses API models and local summaries for quick feedback while editing | Avoids heavy whole-call-graph analysis on every keystroke |
| **Build** | Has full source/bytecode, types, and classpath to compute or apply summaries | Plugins must be configured in the build lifecycle/task graph |
| **CI** | Compares interprocedural findings on changes and detects security paths | Manage scan budgets, high-severity rules, and false positives |
| **Deep scans** | Can allocate more resources to context-sensitive, taint, and recursion analysis | Never equate timeouts with safety conclusions |

A command like `mvn verify` or `gradlew check` **only executes plugins/tasks attached to the build**. Interprocedural capability depends on tools, versions, configurations, classpaths, and library models.

Do not set a policy that "every summary must be 100% exact," as that is generally impossible; instead evaluate by **rule objectives**, **conservatism**, **path evidence**, and **acceptable cost**.

## 14. Exercises with Answers

### Exercise 1. Writing a Summary for a Non-Null-Returning Method

```java
static String fallback(String text) {
    return text == null ? "unknown" : text;
}
```

**Question:** Write the precondition, postcondition, and caller-relevant effects.

**Answer:** Does not require `text != null`. On normal return: `return != null`; if `text == null` returns `"unknown"`, otherwise `return == text`. No observable heap writes. A caller can invoke `fallback(input).length()` without an NPE from a null return value.

### Exercise 2. Distinguishing Result from State Mutation

```java
static int replace(Account account, int amount) {
    int old = account.balance;
    account.balance = amount;
    return old;
}
```

**Question:** Given `account != null`, what summary accurately describes the return and heap? What if `account == null`?

**Answer:** Returns `old(account.balance)`, after normal call `account.balance == amount`; writes `account.balance`. If `account == null`, the first read throws `NullPointerException` before the field write; a separate exceptional path is needed.

### Exercise 3. Conditional Side Effects

```java
static void activate(User user, boolean approved) {
    if (approved) {
        user.active = true;
    }
}
```

**Question:** Distinguish may-write and must-write when `user != null`.

**Answer:** `may-write(user.active)` holds because the `approved` branch writes; it is not `must-write` across all normal returns because the `approved == false` branch does not write. If `approved == true` and `user != null`, the field is assigned `true`. If `user == null` and `approved == true`, the write causes an NPE; the `approved == false` branch can return without accessing `user`.

### Exercise 4. Summary with an Exception Branch

```java
static int readPositive(int n) {
    if (n <= 0) throw new IllegalArgumentException();
    return n;
}
```

**Question:** If the caller knows `n ∈ [-2, 5]`, which paths must be preserved?

**Answer:** The exceptional path `n <= 0` can occur; the normal return path `n > 0` can also occur, with results in `[1,5]`. One cannot assume `n` was already positive before the call; states can be split per case.

### Exercise 5. Security Interprocedural Analysis

```java
static String query(String part) {
    return "SELECT * FROM items WHERE name = '" + part + "'";
}

static void run(String input, Statement statement) throws SQLException {
    statement.executeQuery(query(input));
}
```

**Question:** What must the taint summary of `query` express so an analyzer detects the risk?

**Answer:** The return depends directly on `part` via string concatenation; if `part` is tainted, the return may be tainted. In `Statement.executeQuery(String)`, this string is parsed as SQL command text, creating an injection risk if `input` is untrusted. The appropriate fix for condition values is `PreparedStatement` with placeholders and bound parameters, not merely renaming `query`.

### Exercise 6. Aliasing Complicates Summaries

```java
static void setBoth(Account a, Account b) {
    a.balance = 1;
    b.balance = 2;
}
```

**Question:** Given non-null `a` and `b`, is `a.balance` after the call always `1`?

**Answer:** No. If `a == b`, the second write overwrites the first, so `a.balance == 2`; if `a != b`, `a.balance == 1`. An accurate summary must track alias relations or at least avoid making false assertions when aliasing is unknown.

### Exercise 7. Choosing a Conservative Option When Library Code Is Missing

A plugin receives `Account` and may modify `balance`, yet the analyzer has neither its source body nor an official contract.

**Question:** Can we assign `modifies: none` to reduce warnings?

**Answer:** Unjustified. If the plugin actually mutates `balance`, that summary causes false negatives. Use a conservative model for potentially mutable state, supply source/bytecode/trusted contracts, or use an API that restricts write access.

### Exercise 8. Parameter-Dependent Postconditions

```java
static String toLabel(String text, boolean useDefault) {
    return useDefault ? "N/A" : text;
}
```

**Question:** What can a caller conclude if it has proved `useDefault == true`? Why is the summary `return MAYBE_NULL` too coarse?

**Answer:** The caller can conclude `return == "N/A"`, hence non-null. When `useDefault == false`, the return equals `text` and may be null if `text` is null. A summary of just `MAYBE_NULL` remains sound yet discards the relation between the flag and the return, easily causing false positives in callers where `useDefault == true`.

## 15. Takeaways

1. **Summaries** describe behavior **across method boundaries**, not just Java signatures or API names.
2. **Preconditions** must be paired with corresponding postcondition paths; never assume preconditions hold when the caller has not proved them.
3. **Postconditions** may be return properties, return–input relations, heap states, or data labels.
4. **Side effects** must be tracked across references, aliases, arrays, collections, I/O, exceptions, and resources; `may-write` differs from `must-write`.
5. **Normal return and exceptional paths** can have different effects; model the exact timing of writes and cleanup.
6. **Call graphs, polymorphism, and recursion** determine which summaries apply and when combining or fixed-point iteration is needed.
7. **Conservative summaries** prevent missing behaviors within the supported model but can induce false positives; overly optimistic summaries can **miss real bugs**.
8. When reading an interprocedural warning, ask: **what does the callee require, what does it guarantee, what can it mutate, and what conditions did the caller supply?**

**Conclusion:** A Java static analyzer can understand behavior spanning multiple methods through summaries representing **preconditions → normal/exceptional outcomes → side effects**. A summary's utility lies in preserving essential relations while remaining reusable across call sites. Understanding how summaries are built and applied helps evaluate warnings, recognize false positives, uncover security risks, and select suitable analysis settings for IDE, build, and CI.
