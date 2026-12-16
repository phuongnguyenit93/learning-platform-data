# Program State and Assignment Semantics

## 1. Why Must We Model State Before Analyzing Bugs?

Consider two Java code snippets:

```java
int count = 3;
int copy = count;
count = 8;
System.out.println(copy); // 3
```

```java
int[] counts = {3};
int[] alias = counts;
counts[0] = 8;
System.out.println(alias[0]); // 8
```

Both perform an assignment from one variable to another, yet their behavior differs. The first copies an **integer value**; the second copies a **reference value**, making both variables point to the same array object. If a static analyzer confuses "reference assignment" with "object copy," it can miss an important data mutation and produce false warnings.

Within the **Types and Semantics** chapter of module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, this lesson explains program state, Java assignment semantics, and how states are abstracted to analyze source code or bytecode. This knowledge connects directly to control flow, data flow, abstract interpretation, logic-bug detection, security risks, and evaluating false positives in IDEs, builds, or CI.

After this lesson, you will be able to:

1. Represent a program state using local variables, stack frames, heap memory, object fields, and execution location.
2. Explain an assignment `x = e` in terms of **evaluation order, return value, and storage update**.
3. Distinguish primitive variable assignment, reference assignment, field updates, array-element updates, compound assignments, and increment/decrement operators.
4. Trace a small Java program across multiple states and describe aliasing relationships.
5. Construct simple abstract state transitions for nullness, untrusted data, and conditional branches.
6. Understand why state-modeling flaws cause false positives or false negatives in static analysis.

## 2. What Is Program State?

**Program state** is the information required to describe where the program is currently executing and what values are stored at a given point. Depending on the abstraction level, a state may include:

| Component | Role | Example |
| --- | --- | --- |
| **Control location** (program counter / control location) | Indicates the next instruction or control block | About to execute `a[0] = 7` |
| **Stack frame** | Per-invocation data, including parameters and local variables | `x = 2`, `y = 5` in `compute` |
| **Heap** | Objects, arrays, and their fields/elements | Object `Cell#1` has `amount = 5` |
| **Static fields** | Class-level state shared per loaded class context | `Counter.total = 10` |
| **Exception and thread execution info** | Needed when modeling exception handling or multithreading | An exception is being thrown; one thread holds a lock |

To study sequential semantics, we use a simplified model:

```text
S = (pc, rho, H)

pc   : location of the statement currently executing
rho  : environment storing local variables and parameters of the current frame
H    : heap, mapping object addresses to their fields/elements
```

In this model, `rho(x) = 3` means local variable `x` holds value `3`; `rho(ref) = @O1` means variable `ref` holds a **reference value** to the abstract object denoted `@O1`; `H(@O1).amount = 7` means that object's `amount` field has value `7`.

This is a **custom notation for learning**, not a physical JVM address or an official `javac` format. A real Java program can have multiple stack frames, multiple threads, static storage, class loaders, and many VM details. The small model still suffices to understand many common Java bugs.

### Values vs. Storage Locations

Distinguish:

- **Value:** `42`, `true`, `null`, or a reference to an object.
- **Location:** the target being assigned, such as a local variable, field `obj.total`, or array slot `scores[i]`.
- **Object:** a heap data structure that one or more references can point to.

An `int` variable stores an integer value. A `Cell` variable stores a reference value to a `Cell`, or `null`. Reference variable assignment **does not create a copy of the object**.

## 3. Operational Semantics of Assignment `x = e`

**Operational semantics** describes the transition steps when a statement executes. For a simple assignment to local variable `x`:

1. Evaluate the right-hand side expression `e` in the current state. Evaluating `e` may have side effects, such as calling a method that mutates a field.
2. If evaluation succeeds, check and apply Java-permitted assignment conversions.
3. Write the resulting value into `x`'s storage location; unrelated variables/objects remain unchanged, except for mutations caused while evaluating `e`.
4. Continue at the next control location.

In shorthand:

```text
<e, S0>  --evaluate-->  (v, S1)
<x = e, S0> --assign--> S2 = updateLocal(S1, x, v)
```

In this formula, `S1` **may differ from `S0`** because evaluating the right-hand side caused side effects. For a primitive local variable and a pure right-hand side, the familiar transition is `rho' = rho[x ↦ v]`, with the heap unchanged.

**Exceptions:** if evaluating the right-hand side ends abruptly with an exception, the final write to `x` does not happen; however, **side effects that occurred before the exception are not automatically rolled back**. Evaluation rules for each kind of left-hand side (variable, field, array element) also involve receiver/index evaluation steps and runtime checks; you cannot reason about all cases by "evaluate RHS then look at LHS."

### Assignment Is an Expression in Java

In Java, an assignment is also a **value-producing expression**:

```java
int a;
int b = (a = 6);
System.out.println(a + ":" + b); // 6:6
```

The value of a simple assignment expression is the assigned value after appropriate conversions. Nonetheless, putting assignments inside conditions is easily confused with equality checks; explicit code is usually easier to review.

## 4. Tracing State Through a Complete Java Example

Create `ProgramStateDemo.java`:

```java
public final class ProgramStateDemo {
    static final class Cell {
        int amount;

        Cell(int amount) {
            this.amount = amount;
        }
    }

    public static void main(String[] args) {
        int x = 2;
        int y = x;
        x = 7;

        Cell a = new Cell(5);
        Cell b = a;
        b.amount += y;
        a = new Cell(100);

        System.out.printf(
            "x=%d, y=%d, a.amount=%d, b.amount=%d%n",
            x, y, a.amount, b.amount
        );
    }
}
```

Compile and run with the JDK:

```bash
javac ProgramStateDemo.java
java ProgramStateDemo
```

Expected output:

```text
x=7, y=2, a.amount=100, b.amount=7
```

Name the two created objects by convention: `@O1` for `new Cell(5)` and `@O2` for `new Cell(100)`. The following state trace table shows only relevant components:

| After executing | `rho(x)` | `rho(y)` | `rho(a)` | `rho(b)` | Relevant heap |
| --- | ---: | ---: | --- | --- | --- |
| `int x = 2` | 2 | Undeclared | Undeclared | Undeclared | No `Cell` yet |
| `int y = x` | 2 | 2 | Undeclared | Undeclared | No `Cell` yet |
| `x = 7` | 7 | 2 | Undeclared | Undeclared | Unchanged |
| `Cell a = new Cell(5)` | 7 | 2 | `@O1` | Undeclared | `@O1.amount = 5` |
| `Cell b = a` | 7 | 2 | `@O1` | `@O1` | `@O1.amount = 5` |
| `b.amount += y` | 7 | 2 | `@O1` | `@O1` | `@O1.amount = 7` |
| `a = new Cell(100)` | 7 | 2 | `@O2` | `@O1` | `@O1.amount = 7`; `@O2.amount = 100` |

Visualizing the references:

```text
After "Cell b = a":
  rho(a) ─────┐
              v
            @O1 { amount: 5 }
              ^
  rho(b) ─────┘

After "b.amount += y" and "a = new Cell(100)":
  rho(a) ───────> @O2 { amount: 100 }
  rho(b) ───────> @O1 { amount: 7   }
```

**Four conclusions:**

- `int y = x` **copies the numeric value** when executed. When `x` changes from 2 to 7, `y` stays 2.
- `Cell b = a` **copies the reference value** `@O1`. Both variables are now aliases of the same object.
- `b.amount += y` updates the **heap field** of `@O1`, so reading `a.amount` (while `a` still points to `@O1`) also sees 7.
- `a = new Cell(100)` changes only the **reference stored in `a`**; it does not change `b` or modify object `@O1`.

In practice, alias analysis tools must know **which references can point to the same heap location**. Otherwise, dataflow analysis can miss or misattribute side effects of method calls.

## 5. The Left-Hand Side Is Not Always a Simple Variable

Common forms:

| Statement | Updated location | Notes |
| --- | --- | --- |
| `x = 9` | Local variable `x` | Does not modify other variables |
| `this.count = 9` | Field `count` of the current object | Requires receiver `this` |
| `counter.value = 9` | Field `value` of the object referenced by `counter` | Change can be observed through aliases |
| `items[i] = 9` | `i`-th element of the array | Requires evaluating array reference/index and bounds checks |
| `Settings.limit = 9` | `static` field of class `Settings` | Shared class-level state |

### Evaluation Order Changes Outcomes

Java specifies expression evaluation order: parts of the left-hand side such as receiver or array index are evaluated at the prescribed point before the right-hand side, and the value is written after required checks succeed. For example:

```java
int[] numbers = {10, 20};
int i = 0;
numbers[i++] = i * 100;

System.out.println(i);          // 1
System.out.println(numbers[0]); // 100
System.out.println(numbers[1]); // 20
```

The left-hand side identifies `numbers[0]` when `i++` returns 0 and increments `i` to 1. Then the right-hand side reads `i == 1`, computes 100, and stores it into slot 0. You cannot treat the entire statement as simple textual substitution.

Another example:

```java
int n = 1;
n = n++;
System.out.println(n); // 1
```

`n++` returns the **old value** 1 while incrementing `n` to 2 as a side effect. The final assignment writes 1 back into `n`. That is why accurate analysis must track both **expression values** and **post-evaluation state**.

### Exceptions Do Not Roll Back All State

```java
class ExceptionStateDemo {
    static int fail() {
        throw new IllegalStateException("boom");
    }

    static void example() {
        int x = 4;
        try {
            x = fail();
        } catch (IllegalStateException ignored) {
            // x was not assigned a result because fail() did not return.
        }
        System.out.println(x); // 4
    }
}
```

If `fail()` wrote to a field or array before throwing, that mutation persists after the exception is caught. Accurate static analysis must account for **exceptional control-flow edges** and side effects occurring before the throw point.

## 6. Assignments Follow Java Types and Conversion Rules

Types help the compiler decide whether an assignment is valid and in what form the value is stored.

### 6.1. Primitives, Conversions, and Overflow

```java
int small = 12;
long widened = small;  // Widening primitive conversion

byte b = 127;
b += 1;                // b becomes -128 due to byte-range wraparound

// b = b + 1;          // Does not compile: addition produces int
// b = 1000;           // Does not compile: outside byte range
```

`b += 1` includes an implicit **cast to the left-hand variable's type** per compound-assignment rules, so it compiles even though the result overflows `byte`. In `b = b + 1`, addition promotes to `int` and cannot be implicitly assigned back to `byte`.

Static analysis must use Java's exact **value ranges and overflow rules**. `int` performs 32-bit arithmetic with Java wraparound; tools must not treat every addition as unbounded mathematical integers. For example:

```java
int n = Integer.MAX_VALUE;
n = n + 1;
System.out.println(n); // -2147483648
```

When intentional or unexpected overflow should be caught, operations like `Math.addExact` (throwing `ArithmeticException` on overflow) can be used where business contracts require it.

### 6.2. Reference Assignment and `null` Possibility

```java
Object obj = "hello";
String text = (String) obj; // Valid cast in this execution
obj = null;                 // obj changes, text still references the old String
```

Static types govern whether an assignment or cast compiles; reference casts may require runtime type checks and throw `ClassCastException`. Any normal Java reference type can hold `null` (unless constrained and modeled via annotations or tools); nullness annotations do not make values non-nullable at the JVM level.

Array covariance also enforces runtime checks:

```java
Object[] values = new String[1];
// values[0] = 42; // Compiles, but throws ArrayStoreException at runtime
```

An analyzer that checks only the static type `Object[]` and ignores the runtime array type `String[]` can miss this bug.

### 6.3. Compound Assignment Differs from Mechanical Text Substitution

In value, `x += y` resembles `x = (T)(x + y)` (where `T` is `x`'s type), except the left-hand side of a compound assignment is **evaluated exactly once**. This matters if the left-hand side involves method calls, index updates, or side effects.

```java
int[] a = {5, 10};
int index = 0;
a[index++] += 3;

System.out.println(index); // 1
System.out.println(a[0]);  // 8
```

Manually rewriting this into an expression that evaluates `index++` twice alters behavior. Source analyzers must preserve the exact semantics of the language construct.

## 7. Method Parameters: Java Passes by Value

Java **passes parameters by value**. For reference types, the value copied into the parameter is the **reference**, not a copy of the object. Consequently, a method can mutate the shared object, yet cannot directly reassign the caller's variable.

```java
class ArgumentDemo {
    static final class Box {
        int value;
        Box(int value) {
            this.value = value;
        }
    }

    static void change(Box param) {
        param.value = 99;   // Mutates shared object
        param = new Box(0); // Reassigns local parameter variable only
    }

    public static void main(String[] args) {
        Box original = new Box(1);
        change(original);
        System.out.println(original.value); // 99
    }
}
```

State model:

```text
main's frame:     original -> @O1
change's frame:   param    -> @O1
Heap:             @O1.value = 1

After "param.value = 99":
Heap:             @O1.value = 99

After "param = new Box(0)":
change's frame:   param    -> @O2
main's frame:     original -> @O1
Heap:             @O1.value = 99; @O2.value = 0
```

This forms the basis for **interprocedural side-effect analysis**. A call like `update(box)` can mutate the heap even though `box` at the call site is never reassigned.

## 8. Declaration, Initialization, Definite Assignment, and `final`

Distinguish whether a variable is **declared**, **in scope**, **definitely assigned**, and **holding a specific value**.

```java
int value;
// System.out.println(value); // Compilation error: local not definitely assigned
value = 10;
System.out.println(value);    // Valid
```

Java local variables do not automatically default to `0` or `null` for reading before assignment. The compiler enforces **definite assignment** along control flow. By contrast, **instance and static fields** are initialized to default values before other class/object initialization steps run (`0`, `false`, `null`, etc., depending on type).

```java
final int result;
if (System.currentTimeMillis() >= 0) {
    result = 1;
} else {
    result = 2;
}
System.out.println(result);
// result = 3; // Error: final local already assigned
```

Here, every path assigns once before `result` is used; a `final` local can receive its value in one of the branches, provided definite assignment/unassignment rules are satisfied.

`final` on a reference variable prevents only **reassigning the reference**, not mutating the object's internal state:

```java
final int[] points = {1, 2};
points[0] = 9;   // Valid: modifies array element
// points = new int[2]; // Error: reassigns final variable
```

Similarly, a `final List<String>` field does not make the list contents immutable. This directly impacts **immutability** checks and side-effect analysis.

## 9. From Concrete State to Abstract State

Static analyzers usually cannot enumerate every concrete state. Even for a single `String`, infinitely many values and paths can arise. **Abstract interpretation** replaces many concrete states with compact, useful properties such as "definitely null," "definitely non-null," or "maybe null."

### 9.1. An Abstract Domain for Nullness

Using an illustrative domain:

```text
                MAYBE_NULL
                /        \
             NULL      NON_NULL
                \        /
                     ⊥

⊥          : unreachable path / no reachable state yet
NULL       : definitely null
NON_NULL   : definitely non-null
MAYBE_NULL : may be null or non-null
```

Here `⊥` denotes the **empty set of states (unreachable)**, not the value `null` and not "unassigned local variable." Arrows in the lattice represent information precision; when merging two paths, we compute the **join**:

```text
join(NULL, NON_NULL) = MAYBE_NULL
join(NULL, NULL) = NULL
join(NON_NULL, NON_NULL) = NON_NULL
join(⊥, X) = X
```

### 9.2. Transfer Functions for Assignment and Branching

Example:

```java
static int safeLength(String input) {
    String value = input;
    if (value == null) {
        value = "";
    }
    return value.length();
}
```

If nothing is known about `input`, we can interpret it as:

| Point | State of `value` | Reasoning |
| --- | --- | --- |
| After `value = input` | `MAYBE_NULL` | No input guarantee |
| True branch `value == null` | `NULL` | Condition refines state |
| After `value = ""` | `NON_NULL` | String literal is a non-null reference |
| False branch | `NON_NULL` | Condition `value != null` |
| After branches merge | `NON_NULL` | `join(NON_NULL, NON_NULL)` |
| At `value.length()` | `NON_NULL` | Null-safe operation in this example |

Simplified **transfer functions** can be written as:

```text
T(value = null, state)    : state[value] <- NULL
T(value = "ok", state)    : state[value] <- NON_NULL
T(value = other, state)   : state[value] <- state[other]

T(if value == null, true) : state[value] <- NULL
T(if value == null, false): state[value] <- NON_NULL
```

These formulas are **illustrative for local reference variables** and do not capture assignments with side effects, heap aliasing, generics, or unknown method returns. In production tools, transfer functions must preserve **sound over-approximation**: never claim `NON_NULL` if any valid path can yield `null`.

### 9.3. Precision and False Positives

Consider:

```java
String label = null;
if (flag) {
    label = "enabled";
}
System.out.println(label.length());
```

After the branch, the simplified nullness domain yields `MAYBE_NULL`; the tool has reason to warn about a potential `NullPointerException` when `flag == false`.

If the codebase proves `flag` is always true via an external invariant the tool does not model, the warning may require verification to classify as a **false positive in the actual context**. Never dismiss a warning merely because "that path doesn't usually happen": examine conditions, input contracts, and callers.

### 9.4. Heap Writes and Aliasing: Strong vs. Weak Updates

Suppose two variables can point to the same object:

```java
Box left = new Box(1);
Box right = left;
right.value = 10;
int observed = left.value; // 10
```

If the tool knows precisely that `right` points only to `@O1`, a field assignment can perform a **strong update** on `@O1.value`. If `right` could point to `@O1` **or** `@O2`, a conservative analysis may need a **weak update**: joining the old and new states of all potentially affected locations so uncertain cases are not missed.

An overly coarse heap model can mark too many locations "may-modified," producing false positives. An overly optimistic model can miss an alias and cause false negatives. That is a classic trade-off in pointer and dataflow analysis.

## 10. Connections to SSA, CFGs, and Java Bytecode

### 10.1. One Source Variable Can Have Multiple Value Versions

In **Static Single Assignment (SSA)** form, each versioned name is assigned at most once. Source example:

```java
int total = 1;
total = total + 2;
if (flag) {
    total = total * 3;
}
System.out.println(total);
```

Conceptually, an SSA-style IR looks like (illustrative notation, not runnable Java):

```text
total_0 = 1
total_1 = total_0 + 2
if flag:
    total_2 = total_1 * 3
else:
    total_3 = total_1
total_4 = phi(total_2, total_3)
print(total_4)
```

The `phi` function at the merge point represents the value arriving from whichever branch executed; it is **not a Java method call at runtime**. SSA makes **def-use chains** explicit for dataflow analysis.

### 10.2. How Does Bytecode Represent Loads and Stores?

During compilation, Java lowers variable/field/array operations into JVM instructions; for example:

| Meaning | Typical JVM bytecode instructions |
| --- | --- |
| Load/store `int` local variable | `iload` / `istore` |
| Load/store reference local variable | `aload` / `astore` |
| Read/write instance field | `getfield` / `putfield` |
| Read/write static field | `getstatic` / `putstatic` |
| Read/write `int[]` array element | `iaload` / `iastore` |
| Perform `int` addition | `iadd` |

You can use the JDK to inspect compiled bytecode (from the directory containing the demo file):

```bash
javac -g ProgramStateDemo.java
javap -c -p -l ProgramStateDemo
```

Actual instruction order and slot numbers can vary across compiler versions, optimizations, or code structures. Bytecode tools like SpotBugs reason over **JVM instruction and operand-stack/data flows**, whereas source/AST tools directly inspect Java statements, declarations, and expressions.

In bytecode, local variable names are not always preserved: `LocalVariableTable` is optional debug metadata. Still, **slot loads/stores and field/array mutations** remain present for execution. Static analyzers must connect them into appropriate state and def-use relations.

## 11. Tracking Untrusted Data and Detecting Security Risks

State tracking is not limited to nullness or overflow. **Taint analysis** tags values as "untrusted data" and tracks them through assignments, string concatenations, method calls, and objects to sensitive operations.

Illustrative JDBC risk pattern:

```java
void findUser(java.sql.Connection connection, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
    try (java.sql.Statement statement = connection.createStatement()) {
        statement.executeQuery(sql); // SQL injection risk
    }
}
```

If `userInput` comes from an HTTP request without safe constraints, the *tainted* property propagates from the parameter through string concatenation into `sql`, then into the SQL execution operation (*sink*). Here a tool can warn. The proper fix for SQL values is parameterized queries:

```java
void findUserSafely(java.sql.Connection connection, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (java.sql.PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (java.sql.ResultSet results = statement.executeQuery()) {
            while (results.next()) {
                System.out.println(results.getInt("id"));
            }
        }
    }
}
```

This is a *simplified* example of tracking data to a query. In real applications, identify actual sources, SQL context, parameterization, and execution methods. You cannot conclude every string assignment risks injection, nor conclude safety just because no warning appears.

## 12. Limitations: Multithreading and the Java Memory Model

The state tables above assume sequential single-threaded execution. In multithreaded programs, two threads can access a shared field, and the observed order of reads/writes depends on the **Java Memory Model (JMM)** and *happens-before* relationships.

```java
class SharedState {
    int count;

    void increment() {
        count++; // Read, add, write: not an atomic operation
    }
}
```

If two threads call `increment()` without synchronization, updates can be lost (*lost update*). A single sequential state trace cannot prove the final result.

`volatile` gives qualifying accesses visibility and ordering guarantees under the JMM, yet **does not automatically make `count++` atomic**. To increment safely, use proper synchronization or `AtomicInteger.incrementAndGet()`.

When reading a **concurrency warning**, check whether the tool models multiple threads, locks, invariants, or happens-before relations. Tools built purely for sequential dataflow do not necessarily catch every data race.

## 13. Reading Warnings and Applying Knowledge to Builds, IDEs, and CI

A state-based static analysis rule generally needs to answer:

1. **Where is the reported point?** Which instruction reads, writes, dereferences, or passes a value to a sink?
2. **What is the state before the instruction?** E.g., `MAYBE_NULL`, potentially overflowing integer, or value containing untrusted data.
3. **Which path leads to that state?** Conditional branches, exception edges, method calls, or heap updates via aliases?
4. **What are the analysis assumptions?** Are classpath, bytecode, annotations, library models, and thread info complete?
5. **Can the conclusion be verified?** Build a boundary test, inspect the path, and match code versions and rule configuration.

For example, if a tool reports "possible null dereference" at `box.value`: check whether `box` can be `null` on **any valid path**; checking a same-named variable in another block proves nothing if it is a different symbol. For field-value warnings, also check whether earlier method calls could mutate the object via an alias.

In Java projects, tools typically serve complementary roles:

| Where run | Practice | Role of state / assignment |
| --- | --- | --- |
| **IDE** | Use inspections for immediate feedback while editing | Easy tracking of local variables and branches inside a method |
| **Local build** | Run the same rule set on compiled code or corresponding AST | Enables interprocedural analysis and catches defects before PRs |
| **CI** | Save reports, compare against baselines, evaluate new code | Separates new warnings from legacy debt and ensures repeatability |

SpotBugs analyzes Java bytecode and can spot certain invalid value usages; PMD and Error Prone have distinct rules, analysis depths, and execution phases. Never assume tools use the **same abstract domain** or catch the same bug patterns. When comparing IDE, build, and CI reports, record JDK versions, tool versions, rulesets, and analysis scope.

**False positive:** the tool warns, yet an evidenced contract or invariant rules out the dangerous path. **False negative:** a real bug exists that the tool missed, e.g., because it missed an alias update or failed to model a call. If unverified, mark it **needs investigation** rather than hastily labeling it a false positive.

## 14. Comprehensive Hands-On Exercises

### Exercise A — Draw Concrete States

For `ProgramStateDemo` in section 4:

1. Write states `rho` and `H` after each assignment line.
2. Identify the moment when both `a` and `b` point to `@O1`.
3. Explain why `a.amount` and `b.amount` differ at the end of the program.
4. If `b.amount += y` were replaced with `b = new Cell(y)`, predict both final values before running.

### Exercise B — Evaluation Order and Side Effects

Without running first, predict and then verify against Java:

```java
int[] arr = {1, 2, 3};
int i = 0;
arr[i++] = i + 10;
int k = 5;
k = k++;
System.out.println(i + "," + arr[0] + "," + k);
```

**Verification hint:** `i` increments while selecting the array index; the value of `k++` is its value before incrementing. Expected output is `1,11,5`.

### Exercise C — Abstract Null-State Transitions

Given:

```java
String result = maybeNull();
if (result == null) {
    result = "unknown";
}
int size = result.length();
```

Assume `maybeNull()` returns a nullable `String` with no notable side effects. Write `NULL`, `NON_NULL`, or `MAYBE_NULL` at three points: right after the call, after the true branch, and at `length()`. Explain the join at the branch merge point.

### Exercise D — Distinguish Locals, Heap, and Aliases

For `ArgumentDemo` in section 7, point out **which location is written** in each statement of `change`. Explain why the caller sees `original.value == 99` yet `original` is not switched to `@O2`.

### Exercise E — Read Signals from Bytecode and Tool Reports

Run `javap -c -p -l ProgramStateDemo` to locate operations related to local variables, field reads/writes, and object creation. Next, choose a Java analyzer available in the project, record its name, version, and configuration, and scan a snippet that could cause a null dereference or overflow. For **one actual reported warning**, provide:

- Location, rule ID, version, and trigger condition.
- State before the dangerous instruction, along with the path or update that produced that state.
- A reproduction step/test or source-code evidence.
- Decision (`true positive`, `false positive`, or `needs investigation`) with rationale; if the tool emits no warning, document that as a limitation to investigate rather than fabricating a warning record.

### Completion Criteria

| Criterion | Met when |
| --- | --- |
| State model | Correctly separates local variables, references, and heap storage cells |
| Assignment semantics | Distinguishes RHS value, side effects, and the write step |
| Types and exceptions | Explains `byte += 1`, overflow, and RHS throwing exceptions |
| Data flow | Computes null states before/after branches and at join points |
| Aliasing | Pinpoints field mutations via aliases vs. reference reassignments |
| Tool application | Provides trigger conditions, paths, and evidence to triage warnings |

## 15. Common Misconceptions

- **"`b = a` copies the object."** False for reference types: it copies the *reference value*; the object is not automatically cloned.
- **"Reassigning a parameter inside a method changes the caller's variable."** False: Java passes parameters by value, including reference values.
- **"`final` makes the object immutable."** Untrue for objects with mutable fields or elements.
- **"An assignment changes at most one variable."** The right-hand side can have side effects; field/array assignments mutate the heap observable through multiple aliases.
- **"`x += y` is always identical to textual substitution `x = x + y`."** Inaccurate regarding implicit casts and left-hand side side effects.
- **"Because static analysis doesn't execute the program, the tool knows all paths."** Tools rely on approximations, resource bounds, and library models, so they can still over-report or miss issues.
- **"Adding `volatile` makes `count++` thread-safe."** No: incrementing involves multiple steps and does not become atomic via `volatile`.

## 16. Self-Check Questions

1. In `S = (pc, rho, H)`, when assigning `x = 10` to a primitive local variable, which component is updated? When assigning `obj.x = 10`, which component is typically updated?
2. After `int a = 1; int b = a; a = 9;`, what is `b`? Does replacing `int` with `int[]` change the answer regarding the **original array**?
3. Why does `numbers[i++] = i * 100` require tracking both the chosen index value and the updated state of `i`?
4. If the right-hand side of an assignment throws an exception after mutating a field, what does not happen and what can still persist?
5. Why must `join(NULL, NON_NULL)` equal `MAYBE_NULL` when both branches can reach the merge point?
6. How do strong updates and weak updates differ when a receiver may point to multiple objects?
7. What is the difference between definite-assignment checking for local variables and default values of Java fields?
8. Why must an untrusted-data warning track assignments, aliases, calls, and sink operations rather than merely searching for SQL strings in code?

**Takeaway:** Assignment in Java is a transition from a **pre-state** to a **post-state**, encompassing expression value, target location, aliasing, type checks, and side effects/exceptions. Static analysis uses abstract models of those state transitions to predict bugs without running every possible input. Knowing what changes and what stays unchanged after each instruction is foundational for accurately reading warnings and verifying analysis results in a Java project.
