# Events: Declaration, Assignment, Read, and Value Use

In the **Data Flow** chapter, a foundational question of static analysis is: *Where does the value currently used here come from?* To answer it, a tool must identify the **events** occurring on variables, object fields, or array elements: declaring, creating/writing a value, reading a value, propagating a value, and using a value in a computation or decision. On this basis, the tool can reason about uninitialized variables, ineffective assignments, `null` possibilities, dangerous values flowing from input to sensitive APIs, or conditions that can only evaluate to one outcome.

This lesson belongs to the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, where Java source code or bytecode is modeled via control-flow graphs (CFGs), data flow, abstract interpretation, and bug/security detection rules. The content focuses on **the meaning of an event**, relationships between events, and the limits of inference, rather than configuration syntax for a specific tool.

After this lesson, you will be able to distinguish *declaration*, *definition*, *assignment*, *read*, and *use*; manually label events for a Java snippet; explain **definition–use chains**, **reaching definitions**, **GEN/KILL**, branch union/join, and the idea of **SSA**; recognize cases requiring alias, heap, path, or framework semantics analysis; and read warnings as a verifiable causal chain.

## 1. What Is an Event in Data Flow?

An analysis tool does not merely read characters appearing in code. It typically associates each expression/statement with operations on a **storage location** or a produced value. For Java local variables, we can start with five concepts:

| Concept | Meaning | Example | Common point of confusion |
| --- | --- | --- | --- |
| **Declaration** | Introduces the name, type, and scope of a variable | `int amount;` | Declaring a local variable may **not yet** give it a usable value |
| **Definition** (often written **def**) | A point that creates/assigns a value version for a tracked location | `amount = 5;` | A `def` is not necessarily a "declaration"; method parameters have values at entry |
| **Assignment** | Operation writing a new value to the left-hand side after evaluating required parts | `amount = price + tax;` | The right-hand side often contains **reads**; compound assignments also read the old left-hand value |
| **Read** | Retrieves the current value from a variable/storage location | `total = amount * 2;` reads `amount` | A name appearing in code is not enough to conclude it is being read |
| **Use** | A value is used for computation, branch decisions, passing arguments, returning, etc. | `if (amount > 0)`, `return amount;` | **Use** is typically built on **read**, and also conveys "used for what purpose" |

In much data-flow literature, **write** and **definition** are used closely for scalar variables; **use** serves as a general label for a value read. Check the tool's exact definitions: for instance, an "object creation event" and a "reference assignment event" are two distinct things in heap analysis.

### An Example Containing All Event Types

```java
static int calculate(int input) {
    int base;                 // (1) Declare base, uninitialized
    base = input + 1;         // (2) Read input, write/define base
    int total = base * 2;     // (3) Declare + define total; read base
    total += input;           // (4) Read old total and input, write new total
    return total;             // (5) Read total to produce return value
}
```

At **method entry**, parameter `input` has already received a value passed by the caller, so it can be treated as an **initial definition** in an interprocedural analysis model. Line (1) does **not** produce a default `int` value of 0 for local variable `base`; Java requires it to be definitely assigned before first use. Line (2) is a **def of `base`** and **use of `input`**. Line (4) must be analyzed as **read–modify–write**: retrieve old `total`, compute the sum, then write the new result.

A simplified event table:

| Point | Definition / write | Read / use |
| --- | --- | --- |
| Method entry | `input₀` from argument | None yet |
| `int base;` | Declaration only | None yet |
| `base = input + 1;` | `base₁` | `input₀` |
| `int total = base * 2;` | `total₁` | `base₁` |
| `total += input;` | `total₂` | `total₁` and `input₀` |
| `return total;` | Return value at exit | `total₂` |

The subscripts ₀, ₁, ₂ are **value-version labels for explanation**, not Java variable syntax.

## 2. You Must Identify **Which Variable** Before Linking Def to Use

A variable name is syntactic information, whereas the **resolved symbol** is the entity to track. Two occurrences written as `value` can refer to variables in **different scopes**:

```java
class Report {
    private int value = 10;        // Object field

    int compute(int value) {       // Parameter shadows field name
        int result = value + 1;    // Reads parameter
        return result + this.value; // Reads result and field
    }
}
```

Inside `compute`, `value` and `this.value` are **two distinct storage locations**. If an analyzer connects every occurrence of the string "value" into one def–use chain, the result will be wrong. Likewise, variables in two different methods may share a name without being related.

The AST helps distinguish declarations, calls, and expressions; **symbol resolution** adds variable kind, scope, type, and identity. When only bytecode is available, local slots can be reused across different live ranges, so the analysis must also account for scope and instruction offsets.

**Practical rule:** before asking "which value reaches this read?", you must know **exactly which variable/field/element** the read refers to.

## 3. Appearing on the Left-Hand Side Does Not Mean Write-Only

### Simple Assignment: The Right-Hand Side Evaluates Before the New Value Exists

```java
int x = 5;        // Definition x₁
x = x + 2;        // Read x₁, then definition x₂
System.out.println(x); // Read x₂
```

The statement `x = x + 2` is both a **use + def** of the same variable; if a rule merely lists assignment lines, it may miss the use of the old value. With `x = compute()`, the assignment result is only written if the necessary evaluation completes normally; if `compute()` throws an exception, the new assignment does not happen along that exception path.

### Compound Assignments and Increment/Decrement Operators

```java
int count = 3;
count += 4;     // Read old count, add 4, write new count
count++;        // Read old count, write new count
int old = count++; // old receives count's value before increment
int now = ++count; // now receives count's value after increment
```

Both `count += 4` and `count++` create a **new definition**, while also **reading the previous definition**. An analysis must not treat them as equivalent to "write a constant to count". For `x += expression`, Java's evaluation order, type conversion, and side-effect rules must be respected; intuitively it is a read followed by a write, but it cannot be arbitrarily replaced by `x = x + expression` in all contexts.

### Fields and Arrays: Reading a Reference to Write Elsewhere

```java
int[] scores = {2, 4, 6};
int index = 1;
scores[index] = 8;           // Read scores and index, write element scores[1]
int selected = scores[index]; // Read scores, index, and element value
scores[index]++;             // Read and write element, while also reading reference/index
```

The statement `scores[index] = 8` does **not** reassign the local variable `scores`; it writes into a **slot inside the array object** referenced by `scores`. For `obj.field = value`, the analysis must likewise distinguish **reading reference `obj`** from **writing the object's field**. These operations require a heap model when tracking data across aliases.

### Declaring Does Not Mean a Valid Definition Exists

```java
static int choose(boolean enabled) {
    int result;
    if (enabled) {
        result = 42;
    }
    return result; // Compile error: result might not have been initialized
}
```

Java enforces **definite assignment**: a local variable must be proven by the compiler to be assigned before being read. Because the `enabled == false` path does not assign `result`, the example above does not compile. This is a language-level check based on control-flow analysis.

By contrast, **fields** and **array elements** receive default values when the object/array is created:

```java
class Box {
    int quantity;       // Default value is 0
    String description; // Default value is null
}
```

Those are Java's initialization rules, which do not allow inferring that **local variables** also default to 0 or `null`. When modeling analysis, place default heap initialization definitions at the exact point of object/array creation.

## 4. Types of Value Use: Computation and Condition

Some textbooks classify **use** into:

- **Computational use (c-use):** the value participates in a calculation, is passed to a function, used in another assignment, output, or returned.
- **Predicate use (p-use):** the value is used to select a control branch, such as an `if`, `while`, `for` condition, or ternary condition.

```java
static int fee(int total) {
    int discounted = total - 10; // c-use(total), def(discounted)

    if (discounted > 100) {       // p-use(discounted)
        return discounted / 2;    // c-use(discounted)
    }
    return discounted;            // c-use(discounted)
}
```

This classification is useful in **data-flow testing**: has a definition been exercised through its uses in calculations or at decision branches? However, tools may name these differently; associating "p-use with CFG edges" versus "p-use at condition nodes" is a modeling choice.

The key point is that **a variable appearing in a condition is still a read/use**. It is not only function arguments or assignment operands that count as data uses.

## 5. Control Flow Determines Which Definition Can Reach a Use

The same variable can receive values on multiple branches:

```java
static int bucket(int score) {
    int level;
    if (score >= 60) {
        level = 2; // d1
    } else {
        level = 1; // d2
    }
    return level;  // u1
}
```

Conceptual CFG diagram:

```mermaid
flowchart TD
    A[Entry: score has a value] --> B{score >= 60?}
    B -->|true| C[def d1: level = 2]
    B -->|false| D[def d2: level = 1]
    C --> E[use u1: return level]
    D --> E
```

At `return level`, the definitions that **may reach** are **d1 or d2**. On **each** actual run reaching `return`, one branch is taken and one of the two definitions supplies the value; in static analysis without knowing concrete `score`, the result set must contain both.

If we delete the `else` branch and keep `int level;`, there is a path that does not assign `level` before `return`; the Java compiler rejects it. Distinguish two questions:

1. **Reaching definitions:** *which definitions can produce the value at this use?* The answer is typically a **set**.
2. **Definite assignment:** *has every valid path to this use performed an appropriate assignment?* This is an **all-paths** requirement.

Both analyses may use the same CFG, yet **the semantics of the merge operator** and the result domain differ.

### Overwriting a Definition on the Same Path: Kill

```java
int points = 2;   // d1
points = 5;       // d2
send(points);     // u1: d2 reaches, d1 is overwritten before use
```

For local variable `points`, `d2` **kills** `d1` in the sense that `d1` is no longer a reaching definition at `u1`. This can suggest a **dead store**: the assignment `points = 2` does not affect the final value read. However, when evaluating side effects, be careful:

```java
int points = expensiveCall(); // Return value is overwritten...
points = 5;
send(points);
```

The value stored in `points` may not be used, but **the call `expensiveCall()` might still have side effects or throw exceptions**. Do not mechanically suggest deleting the entire statement without examining those behaviors.

## 6. GEN/KILL Formulas and Reaching Definitions

A classic data-flow problem is **reaching definitions**: for each program point, determine which assignments can reach that point along a path **without being overwritten by another assignment to the same location**.

Let:
- `IN[B]` be the set of definitions that can reach **before** basic block `B`.
- `OUT[B]` be the set of definitions that can reach **after** basic block `B`.
- `GEN[B]` be the definitions created in `B` and not overwritten before the end of the block.
- `KILL[B]` be the definitions of the same variable overwritten by statements in `B`.

The familiar equations for **forward, may-analysis** reaching definitions, under a local scalar variable definition model, are:

\[
IN[B] = \bigcup_{P \in pred(B)} OUT[P]
\]

\[
OUT[B] = GEN[B] \cup (IN[B] \setminus KILL[B])
\]

At branch join points, **union** is used because a definition only needs to arrive along **at least one path** to be considered "able to reach". With loops, these sets are typically computed iteratively to a **fixed point** on the control-flow graph, rather than in a single line-order pass.

Basic block example:

```java
int count = 1; // d1
count = 4;     // d2
result = count; // u
```

Considering definitions of `count` at the end of the block, `GEN` contains `d2`, while `d1` has been overwritten. At `u`, only `d2` reaches on the normal path. In whole-program analysis, other definitions of `result` must also be tracked per variable.

**Scope of the formula:** the simple GEN/KILL form fits locations with definite identity, such as local scalar variables. For fields, arrays, aliases, or function calls with side effects, determining **whether the same memory slot is written** is harder; **weak updates** or call-effect summaries may be needed instead of absolute kill.

## 7. Definition–Use Chains: Connecting Cause to Consumer

A **def–use (DU) chain** connects a definition to the uses it can affect. Conversely, a **use–def (UD) chain** lists the definitions that can supply a value to a use.

Consider:

```java
static int total(int subtotal, boolean member) {
    int price = subtotal;      // d1
    if (member) {
        price = subtotal - 5;  // d2, reads subtotal
    }
    return price;              // u1
}
```

- At `u1`, the UD chain of `price` consists of **d1 and d2** when `member` is unknown.
- A DU chain from `d1` to `u1` exists along the `member == false` branch.
- A DU chain from `d2` to `u1` exists along the `member == true` branch.
- `subtotal` is a parameter defined at method entry; it is used when initializing `price` and when computing the discounted price.

DU/UD links are the building blocks for:
- **Constant propagation:** if every definition reaching a use carries the same constant, that value can be inferred under appropriate conditions.
- **Dead store detection:** an assignment whose value is never used afterward is a candidate for review.
- **Nullness:** whether `null`-assigning sources and checked paths can lead to a dereference.
- **Taint analysis:** how untrusted data flows from source through assignments/transformations to a sink.
- **Explainable diagnostics:** warnings can walk the reader step-by-step through "value created → transformed → used".

"Having a DU chain" does not by itself signify a **bug**: it merely describes a data relationship. Detecting bugs requires attaching conditions, API models, and expected rules.

## 8. SSA: Treating Each Definition as a New Version

**Static Single Assignment (SSA)** is an intermediate representation in which **each SSA variable name is assigned once**. It helps tools identify which version is being read without reasoning through repeated overwrites of the same name.

Java example:

```java
int selected;
if (premium) {
    selected = 100;
} else {
    selected = 50;
}
print(selected);
```

Conceptual SSA representation (not compilable Java):

```text
if premium:
    selected_1 = 100
else:
    selected_2 = 50

selected_3 = φ(selected_1, selected_2)
print(selected_3)
```

The `φ` (*phi*) function at the join point selects the version arriving from the **CFG edge actually traversed**. It is not a real Java call taking two values at once; it is notation representing data flow at a branch join.

SSA turns `selected = ...` operations into unique definitions, but **does not by itself resolve aliases or heap updates**. Comprehensive analysis IRs may add *memory SSA*, representing stores/loads and summarizing function side effects.

### Loops Must Merge Both Entry Values and Previous-Iteration Values

```java
int i = 0;             // d0
while (i < 3) {        // p-use(i)
    i = i + 1;         // read(i) + def(i)
}
System.out.println(i); // use(i)
```

At condition `i < 3`, `i` can come from **d0 on the first iteration** or from the **definition in the loop body** on subsequent iterations. The CFG has a **back edge**, so reaching definitions must propagate result sets until stabilized.

When analyzing data flow through loops, assuming "we just scan the code once top-to-bottom" is wrong. Constant, interval, or nullness analyses may require appropriate abstract domains and convergence mechanisms.

## 9. Paths and Exceptions Can Change Which Events Occur

An accurate analysis must respect **execution conditions** rather than treating every textual line as executing.

### Short-Circuiting in Conditions

```java
static int safeLength(String text) {
    if (text == null || text.isBlank()) {
        return 0;
    }
    return text.length();
}
```

- When `text == null`, the left side of `||` is `true`; `text.isBlank()` is **not evaluated**.
- Only when `text != null` is the receiver read to call `isBlank()`.
- The path reaching `return text.length()` corresponds to both conditions being `false`, hence `text` is non-null.

If a tool fails to model short-circuit operators, it may emit a false positive at `isBlank()` or miss nullness facts that prove `length()` safe.

### Exceptions Prevent a Definition from Taking Place

```java
int retries = 2;                // d1
retries = parseRetries(input);  // May write d2 if call completes
use(retries);                   // Only called on normal path
```

If `parseRetries(input)` throws an exception, the assignment to `retries` **does not complete**, and the subsequent `use(retries)` does not execute on normal flow. With `try/catch/finally`, exception edges in the CFG become crucial; a handler can read the old value if the assignment did not finish.

Read/write rules for resource safety must also inspect these paths: creating a resource and then throwing an exception may require cleanup depending on how `try-with-resources` is structured.

## 10. Aliases and the Heap: One Object, Multiple References

Tracking local variables alone is not enough to know how an object's contents are used:

```java
StringBuilder original = new StringBuilder(); // Def of variable original
StringBuilder alias = original;                // Read original, def alias
alias.append("A");                             // Mutates object state
int length = original.length();                // Reads object contents
```

`original` and `alias` hold the **same object reference** in this snippet. `alias.append("A")` does not redefine variable `original`, yet it alters the **heap state** observed by `original.length()`.

If DU chains are built solely on variable names, the tool will miss the data flow "append via alias → read via original". Practical analyses may use:
- **Points-to analysis:** the set of objects each reference can point to.
- **Alias analysis:** whether two reference expressions can denote the same location.
- **Heap abstraction:** representing fields or array elements, possibly summarizing multiple objects into one abstract location.
- **Strong update / weak update:** definitely kill old state only when known to write to a single unique location; when multiple aliases are possible, multiple possible states generally must be preserved.

Example:

```java
User first = new User();
User second = first;
second.name = "Lan";        // Write object field
String result = first.name; // Read field back via alias
```

If `first` and `second` definitely refer to the same object, data flow can connect the write to the read. If aliasing is only **possible**, the analyzer must represent the uncertainty; assuming they are definitely distinct risks **false negatives**.

### Distinguishing "Reading a Reference" from "Reading a Field's Value"

In `obj.name`, evaluating `obj` is a read of the **reference**; reading `name` is a **field** access. If `obj` is `null`, the field access fails before returning any field value. This affects nullness, exception flow, read points, and where warnings are attached.

## 11. From Events to Quality and Security Warnings

### Using an Uninitialized Value

The example `int value; return value;` is rejected by the Java compiler due to definite assignment. For other languages, or when analyzing bytecode/generated code, tools may use appropriate algorithms to detect potential read-before-write. For **Java source**, this should not be presented as a runtime bug that an ordinary compiler would let through.

### Assigning Without Using

```java
int response = 200;  // Potentially a dead store
response = 404;
log(response);
```

The first definition is overwritten on every path to the use. A rule may report "initial assigned value is never used"; check right-hand-side side effects and the intentional role of the initialization.

### Reading a Possibly Null Value

```java
String name = findName(id);       // Definition of name; may be null
int size = name.length();        // Read/use name, dereference
```

We need to know `findName`'s contract or return paths. Without knowing it, a conservative nullness analysis may warn of a risk rather than claiming a certain bug. A good warning should state the **source definition** and the **dereferencing use**, accompanied by path conditions when possible.

### Tracking Untrusted Data Sources

```java
String user = request.getParameter("user"); // Source: input from request
String trimmed = user == null ? "" : user.trim(); // Data propagation/transformation
String sql = "SELECT id FROM users WHERE name = '" + trimmed + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql); // SQL sink
```

A **taint analysis** model tracks `user`'s definition across reads, transformations, `trimmed`'s definition, string concatenation, and the argument to `executeQuery`. Calling `trim()` only strips leading/trailing whitespace; it is **not a SQL injection defense**. Thus, a dangerous source–sink path may exist.

A safer fix for query **values** is:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, trimmed);
    try (ResultSet rows = statement.executeQuery()) {
        // Process results
    }
}
```

Here, we must combine **data flow** with **JDBC library modeling**: placeholders and `setString` bind data into a query parameter slot, unlike direct SQL string concatenation. Counting assignments/reads alone is not enough to classify vulnerabilities; we must know **sources, propagation, sinks, and API contracts**.

### Framework Effects

Frameworks can populate fields via dependency injection, bind parameters from HTTP requests, or invoke methods via proxies/reflection. An analyzer that only sees `@Autowired` cannot assume by default that a field is non-null on **all** construction paths; the object might be instantiated directly with `new`. Conversely, ignoring controller entrypoints can cause the tool to miss HTTP inputs as sources. State **framework and configuration assumptions** explicitly when linking data-flow events.

## 12. How to Read a Warning with a Definition–Use Chain

Suppose SAST reports:

> Possible null dereference: `name` may be null when calling `name.length()`.

Instead of looking only at the last line, inspect in sequence:

1. **Failing use:** what operation actually reads `name`, and what does Java do if the receiver is `null`?
2. **Reaching definitions:** where is the value created—parameter, assignment, field, method return value, or framework?
3. **CFG and conditions:** are there `null` checks, overwriting assignments, or infeasible paths?
4. **Aliases/heap:** can it be modified through another reference or a called method?
5. **Library/framework contracts:** can the called method return `null`? Are annotations enforced or merely descriptive?
6. **Certainty:** is this a guaranteed failing path, merely *may be*, or did the tool lack a model and produce a false positive?
7. **Action:** fix the root cause, add tests/input checks, improve the model, or scope a documented suppression.

A **"may be null"** warning indicates a possibility within the analysis model; it does not by itself prove the bug will happen on every run. Conversely, silence does not prove code is correct if the tool missed entrypoints, aliases, exception paths, or interprocedural rules.

## 13. Integrating Data Flow into IDE, Build, and CI

| Step | Commonly useful analyses | How to use results |
| --- | --- | --- |
| **IDE** | Type checks, read-before-assign, small-scope nullness, dead assignments | Highlight def/use locations and suggest fixes right while coding |
| **Compile/build** | Java compiler definite assignment; source/bytecode rules from integrated tools | Distinguish guaranteed compiler errors from heuristic analyzer warnings |
| **Pull request CI** | Interprocedural data flow, nullness, dead stores, source–sink security | Prioritize new warnings with clear paths and impact |
| **Integration tests** | Exercise real execution paths, cross-check framework and input assumptions | Provide evidence to confirm or refute warnings |
| **Model review** | Track libraries, aliases, exception paths, Java and framework configuration | Reduce false positives without masking false negatives |

Java tools such as Error Prone, SpotBugs, PMD, or specialized security analysis engines have **different data-flow capabilities and depths**. Do not assume a tool implements full reaching definitions, taint analysis, or points-to analysis just because it is called a "static analyzer". In CI, verify **specific rules**, source/bytecode scope, dependency modeling, and path/location reporting.

## 14. Self-Check Exercises

**Exercise 1 – Labeling Events.**

```java
static int demo(int x) {
    int y;
    y = x * 2;
    y++;
    return y;
}
```

Identify the declaration, the parameter's initial definition, the uses, and the new definitions of `y`.

**Exercise 2 – Two Branches.**

```java
int amount = 1;       // d1
if (discount) {
    amount = 2;       // d2
}
System.out.println(amount); // u1
```

At `u1`, which definitions *can reach*? When is `d1` actually used?

**Exercise 3 – Failing Path.**

```java
int out = 0;
out = parse(raw);
consume(out);
```

If `parse(raw)` throws an exception, which definition of `out` exists on the exception path, and does `consume(out)` execute?

**Exercise 4 – Aliasing.**

```java
StringBuilder a = new StringBuilder();
StringBuilder b = a;
b.append("ok");
System.out.println(a.length());
```

Why is linking definition–use solely on variable `a` insufficient to infer the result of `a.length()`?

**Exercise 5 – Choosing the Right Judgment.**

An analyzer detects that `String s` may be `null` at `s.length()`, even though the Spring handler has validation annotations. Should the warning be automatically dismissed based solely on the annotation? What additional evidence is needed to conclude?

### Suggested Solutions

1. `x` has a definition at method entry; `int y;` is only a declaration. `y = x * 2` reads `x` and creates the first definition for `y`. `y++` both reads old `y` and writes new `y`. `return y` reads the post-increment version of `y`.
2. `u1` can receive `d1` when `discount == false` or `d2` when `discount == true`. Definition `d1` is killed along the path through assignment `d2`, but still reaches along the non-assigning branch.
3. `out = parse(raw)` has not completed its assignment if `parse` throws an exception; `d1` from `out = 0` remains the latest definition of the variable on that path if a handler reads it. The subsequent `consume(out)` does not execute on an exception path not caught at an appropriate point.
4. `b` and `a` point to the same object. `append` mutates heap state via `b`, while `length` reads that state via `a`. An alias and heap model is needed, not just local variable versions.
5. **No.** Check which component processes the annotation, whether validation executes on **all relevant call paths**, and whether the variable can be modified after validation. Direct calls outside the container can bypass validation; conclusions should explicitly state assumptions and confidence.

**Takeaway:** **Declaration** establishes variable identity; **definition/assignment** creates a value version; **read/use** retrieves and consumes the value; **CFG** determines which definitions reach a use; **aliases and heap** extend analysis across objects; **data flow combined with semantic rules** produces meaningful warnings. An accurate def–use path is the foundation for Java static analysis to detect issues, explain root causes, and handle false positives systematically.
