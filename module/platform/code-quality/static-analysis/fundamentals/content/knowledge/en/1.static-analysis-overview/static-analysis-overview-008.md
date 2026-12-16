# Background Knowledge on Variables, Types, Methods, Branches, and Loops

## 1. Why Master These Constructs When Studying Static Analysis?

**Static analysis** inspects source code or bytecode without running the program on a specific dataset. To find bugs, a tool must understand what kind of value a variable holds, which assignment created that value, which methods can be called, and what execution paths branches or loops create. This forms the foundation for learning **control flow**, **data flow**, **abstract interpretation**, bug-detection rules, and security alerts in Java.

After this lesson, you can:

- Recognize variable declarations, initialization, reassignment, and reads; distinguish primitive types from reference types.
- Read a method call, identifying parameters, return values, exceptions, and side effects.
- Trace basic paths through `if`, `switch`, `for`, `while`, `break`, `continue`, and `return`.
- Explain how static analysis tools infer bugs like `null` dereference, out-of-bounds indices, unsafe arithmetic, and unreachable code.
- Relate Java source constructs to jump instructions and local-variable operations in JVM bytecode.

### Running Example

```java
static int sumPositive(int[] numbers) {
    if (numbers == null) {
        throw new IllegalArgumentException("numbers must not be null");
    }

    int total = 0;
    for (int i = 0; i < numbers.length; i++) {
        int value = numbers[i];
        if (value <= 0) {
            continue;
        }
        total += value;
    }
    return total;
}
```

This short snippet contains all five core concepts: `total`, `i`, `value` are **variables**; `int` and `int[]` are **types**; `sumPositive` is a **method**; the two `if` statements are **branches**; `for` is a **loop**. An analyzer can infer that after the first check, `numbers` is non-`null`; the condition `i < numbers.length` combined with `i` starting at `0` helps prove array index accesses are valid. However, `total += value` can still suffer **`int` integer overflow** for sufficiently large inputs. Correctness in one aspect does not guarantee correctness in every aspect.

## 2. Variables: Where Values Live and Where Data Flow Starts

### Declaration, Initialization, Assignment, and Reading

```java
int count;             // Declare local variable
count = 1;             // First assignment
count = count + 2;     // Read old count, compute, and assign new count
System.out.println(count); // Read value: 3
```

A **definition (def)** is typically a site writing a value to a variable; a **use** is a site reading the value. In `count = count + 2`, the same line both uses the prior value and defines a new value. Data-flow analyzers determine which definitions can reach which uses (*reaching definitions*, *def-use* relationships).

Java enforces **definite assignment** for local variables before reading:

```java
int result;
if (ready) {
    result = 10;
}
// System.out.println(result); // Compile error: ready may be false
```

The compiler already catches the uninitialized case here. Static analysis tools often go beyond compiler rules, such as detecting a value that is assigned and never used, or overwritten before being read.

### Scope and Lifetime

| Variable Kind | Where It Appears | Initial Value / Notes |
| --- | --- | --- |
| Local variable | Inside a method or `{ ... }` block | Must be assigned before reading; accessible only within its declaration scope. |
| Parameter | Method parameter list | Receives value on method call; also treated like a local variable. |
| Instance field | Inside a class, without `static` | Each object has its own value; receives a default value if not explicitly assigned. |
| Static field | Inside a class, with `static` | Belongs to the class, shared across calls; requires considering state mutation and concurrency. |

For example, an `int` field defaults to `0` and a reference field defaults to `null`; **local variables do not automatically receive these defaults**. Two variables with the same name in non-overlapping scopes can be two distinct entities. A local variable can also *shadow* a class field of the same name.

`final` prevents reassigning a variable after it has been assigned, yet **does not make the referenced object immutable**:

```java
final int[] values = {1, 2};
values[0] = 99;  // Valid: mutates an array element
// values = new int[]{3, 4}; // Invalid: reassigning a final variable
```

### Two Names Can Point to the Same Object

```java
int[] first = {1, 2};
int[] second = first;
second[0] = 42;
System.out.println(first[0]); // 42
```

`first` and `second` are two variables referencing the same array. This is **aliasing**. If a method modifies the array via `second`, reads via `first` are affected too. *Points-to/alias* analysis attempts to determine which references can point to the same object so side effects are not missed.

## 3. Data Types: Which Values and Operations Are Valid?

Java is a **statically typed** language: every expression has a type checked at compile time. Types let tools constrain what operations can occur, though they do not always determine exact runtime values.

| Category | Examples | Notes for Analysis |
| --- | --- | --- |
| Primitive | `boolean`, `byte`, `short`, `char`, `int`, `long`, `float`, `double` | Hold values directly; cannot be `null`. Integer types have representation bounds. |
| Reference | `String`, `User`, `int[]`, `List<String>` | Can hold `null`; different variables can point to the same object. |
| Declared vs. runtime type | `Object item = "hello";` | Declared type is `Object`, runtime object is `String`; virtual calls dispatch based on the actual object. |
| Generic types | `List<String>` | Support type checking in source code; Java bytecode generally erases most type-parameter info (*type erasure*). |

Risks often emerge at the boundary between types and values:

```java
String text = null;    // Type-valid
// text.length();      // Throws NullPointerException if executed

int max = Integer.MAX_VALUE;
int wrapped = max + 1; // -2147483648: int overflow, throws no exception
long safe = (long) max + 1; // 2147483648L
```

`int` uses 32 signed bits; ordinary integer addition **wraps around on overflow** per Java semantics. Casting one operand to `long` **before addition** computes the result in a wider range. For addition requiring overflow detection, `Math.addExact(a, b)` can be used to get `ArithmeticException` if the result exceeds bounds.

For references, distinguish three questions: **can the variable be `null`?**, **what class is the actual object?**, and **can anything else mutate that object?**. The answers depend on prior assignments, branches, and method calls, not solely on declared types.

## 4. Methods: Data Flowing Through Calls

Consider the following method:

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}

int size = lengthOrZero("Java"); // size = 4
```

- **Name** `lengthOrZero`, **parameter** `String input`, and **return type** `int` describe the method's interface.
- When called, the argument `"Java"` supplies the value for parameter `input`.
- `return` terminates the current invocation and returns a value; `throw` also exits normal flow, transferring control to exception handling.
- The call `input.length()` can run only on the path where `input != null`, thanks to the `return 0` branch above.

Java **passes arguments by value**. For primitives, the method receives a copy of the value; for references, it receives a copy of the **reference value**. Hence, reassigning the parameter does not change the caller's variable, yet mutating the object the parameter points to can alter state observed by the caller.

```java
static void edit(int[] data) {
    data[0] = 7;         // Mutates caller's array
    data = new int[]{9}; // Only reassigns local parameter
}

int[] a = {1};
edit(a);
System.out.println(a[0]); // 7
```

**Side effects** include modifying fields, mutating objects, writing files, or interacting with external systems. To know whether a value is safe after a call, a tool may need **interprocedural analysis**: stepping from call site into the callee, inspecting return values, exceptions, and state changes.

For instance, `Objects.requireNonNull(input)` is usually understood by Java tools as establishing `input != null` along normal continuation paths. For external libraries or unresolved dynamic calls, tools may have to fall back on conservative approximate models. That contributes to **false positives** (warnings for cases that do not happen in reality); meanwhile, zero warnings still does not prove the program is completely bug-free.

## 5. Branches: One Condition Creates Multiple Execution Paths

### `if`, `else if`, `else`, and Short-Circuit Conditions

```java
static int classify(int score) {
    if (score < 0) {
        return -1;
    } else if (score >= 60) {
        return 1;
    }
    return 0;
}
```

Static analysis can infer constraints per path:

| Path | Known Condition | Result |
| --- | --- | --- |
| First branch | `score < 0` | `-1` |
| Second branch | `score >= 0` and `score >= 60` | `1` |
| Final branch | `0 <= score` and `score < 60` | `0` |

A **Control-Flow Graph (CFG)** represents each basic block and transition edges between blocks:

```mermaid
flowchart TD
    A[Enter classify] --> B{score < 0?}
    B -- True --> C[return -1]
    B -- False --> D{score >= 60?}
    D -- True --> E[return 1]
    D -- False --> F[return 0]
    C --> G([End])
    E --> G
    F --> G
```

In Java, `&&` and `||` perform **short-circuit** evaluation: the right-hand side is evaluated only when needed. This is critical for `null` checks:

```java
if (name != null && !name.isBlank()) {
    System.out.println(name.length()); // No null dereference on this path
}

// Bug: when name == null, the right-hand side still runs and causes NPE.
if (name != null || !name.isBlank()) {
    System.out.println(name);
}
```

`&` and `|` also work on `boolean`, yet **do not short-circuit**; replacing `&&` with `&` in a `null` guard can therefore cause a bug.

### `switch`, `break`, and Unreachable Code

`switch` creates multiple control edges depending on expression values. With traditional `case ...:` syntax, missing `break` allows execution to continue into the next branch (*fall-through*); with modern `case ... ->` syntax, branches do not automatically fall through. When analyzing, inspect the **actual syntax**, not just `case` labels.

```java
static void check(int x) {
    if (x > 10) {
        if (x < 5) {
            System.out.println("Unreachable");
        }
    }
}
```

Both conditions cannot hold simultaneously. Tools that track per-path constraints (*path-sensitive analysis*) can identify the inner branch as **unreachable**. Analyses that merge branch states without retaining path conditions may miss conclusions of this kind.

## 6. Loops: Paths That Can Repeat Many Times

Java has `while`, `do ... while`, `for`, and `for-each` loops:

```java
int i = 0;
while (i < 3) {
    i++;
}

do {
    i--;
} while (i > 0);

for (int j = 0; j < 3; j++) {
    System.out.println(j);
}

for (String word : words) {
    System.out.println(word);
}
```

`while` checks the condition **before** each iteration; `do ... while` runs the loop body at least once. `for (init; condition; update)` runs initialization once, checks the condition before each iteration, and runs update after normal iterations. `for-each` traverses elements of an array or `Iterable`, hiding the underlying index/iterator mechanics.

Control flow of a typical `for` loop contains a **back edge**:

```mermaid
flowchart TD
    A[Initialize i = 0] --> B{i < length?}
    B -- False --> E[Exit loop]
    B -- True --> C[Loop body]
    C --> D[i++]
    D --> B
```

`break` exits the nearest enclosing loop or `switch`; `continue` skips the rest of the current iteration and moves to the next (in `for`, passing through the update step before re-checking the condition). `return` exits the method; `throw` follows exception edges. In nested loops, unlabeled `break` and `continue` affect only the innermost loop.

### Array Indices and Off-by-One Errors

```java
static int last(int[] a) {
    return a[a.length - 1]; // Bug if array is empty
}

static int sum(int[] a) {
    int total = 0;
    for (int i = 0; i <= a.length; i++) { // Bug: must use <
        total += a[i];
    }
    return total;
}
```

Valid indices for an array of length `n` run from `0` to `n - 1`. In the second example, on iteration `i == a.length`, `a[i]` throws `ArrayIndexOutOfBoundsException`. Change the condition to `i < a.length`, while also ensuring `a != null` when necessary. In `last`, check `a.length > 0` if the array can be empty.

### Why Are Loops Harder to Analyze Than Single Branches?

A loop can run `0`, `1`, `2`, or arbitrarily many times. If a tool tries to enumerate every iteration and every concrete state, the cases become too large or infinite. Instead, tools usually work over **abstract states**, such as a variable's interval: `i ∈ [0, length]`.

A **loop invariant** is a predicate holding at a specific point on every iteration—for example, before each condition check in a standard `for` loop we may know `0 <= i <= a.length` (assuming `a` is not reassigned inside the loop). **Abstract interpretation** uses domains such as numeric intervals, nullability, or sets of possible values to reach a stable point without executing each input; techniques like *widening* ensure reasoning terminates on large loops. Because states are approximated, tools sometimes warn even when all actual runs are safe.

## 7. From Java Code to JVM Bytecode

The constructs above exist in both source code and bytecode, though represented differently:

| Java Code | Common JVM Bytecode Representation |
| --- | --- |
| `int` local variable, assignment | Local variable slots; `iload`, `istore`, `iinc`, and arithmetic ops like `iadd`. |
| Comparisons and `if` | Conditional jump instructions such as `ifeq`, `if_icmpge`; short-circuit expressions may produce multiple jumps. |
| `for` / `while` | Condition check and a `goto` jumping back to an earlier offset. |
| Method calls | `invokestatic`, `invokevirtual`, `invokeinterface`, or `invokespecial` depending on call kind. |
| `return`, `throw` | `ireturn`, `areturn`, `return`, `athrow` depending on type and operation. |

Source example:

```java
class Example {
    static int repeat(int n) {
        int i = 0;
        while (i < n) {
            i++;
        }
        return i;
    }
}
```

You can compile and inspect bytecode using tools bundled with the JDK:

```bash
javac Example.java
javap -c -p Example
```

**Illustrative** bytecode excerpt (exact offsets and instructions may vary by compiler/flags):

```text
 0: iconst_0
 1: istore_1
 2: iload_1
 3: iload_0
 4: if_icmpge 13
 7: iinc 1, 1
10: goto 2
13: iload_1
14: ireturn
```

`iload_0` loads parameter `n`, `iload_1` loads variable `i`; `if_icmpge` jumps out of the loop when `i >= n`; `goto 2` forms the back edge. Bytecode tools like SpotBugs must reconstruct control flow and data flow from such instructions. Source analyzers like certain SonarJava rules can rely on the syntax tree and source semantic models. The two tool classes can detect different sets of issues due to differing inputs and analysis models.

## 8. Putting It All Together Into a Static Analysis Problem

Consider a snippet summing string lengths from input data:

```java
static int totalLength(String[] names) {
    int total = 0;
    for (String name : names) {
        if (name == null) {
            continue;
        }
        total += name.length();
    }
    return total;
}
```

An analysis pass might proceed as follows:

1. **Resolve types:** `names` is a reference to a `String` array, `name` is a `String` reference, `total` is `int`.
2. **Build CFG:** includes loop entry, skipping `null` elements, adding length, loop back edge, and `return`.
3. **Track values:** after `if (name == null) continue`, on the path reaching `name.length()` it can infer `name != null`.
4. **Assess risks:** `names` can be `null` at the start of `for-each`; `int` sum can overflow for large total lengths.
5. **Place warnings:** the tool may flag `for (String name : names)` for `NullPointerException` risk, or `total += name.length()` for overflow risk if rules and context support that check.

A version expressing a clearer input contract and using a wider sum type:

```java
import java.util.Objects;

static long totalLength(String[] names) {
    Objects.requireNonNull(names, "names");
    long total = 0L;
    for (String name : names) {
        if (name != null) {
            total += name.length();
        }
    }
    return total;
}
```

This version **explicitly rejects a `null` array** with an exception at the check point, rather than failing when iteration starts; if `null` should mean an empty array, a different contract must be chosen. `long` significantly reduces sum overflow risk. Checking `name != null` guards the `length()` call. Assess the impact of changing return type `int` to `long` on callers when applying this to a real API.

For security issues like SQL injection, tools also need **taint analysis**: untrusted data enters via parameters, passes through string concatenation or method calls, and reaches a sensitive sink like query execution. Merely passing through an `if` branch does not sanitize data; for instance, checking `name != null` does nothing to eliminate the risk of concatenating `name` directly into SQL. The proper JDBC mitigation is parameterizing the query with `PreparedStatement`.

### Distinguishing Levels of Assurance

| Observation | What Can Be Concluded? |
| --- | --- |
| Java reports a compile error for an uninitialized local variable | The code is not valid to compile under Java rules. |
| Analyzer reports `possible null dereference` | There is a path **under the analysis model** where the reference can be `null`; check actual conditions and input contracts. |
| Tool reports nothing | Only that enabled rules found no issue; does not prove the program is bug-free. |
| Warning is a false positive | The model or information used by the tool lacks a real guarantee; gather proof before ignoring. |

## 9. Self-Check and Practice Tracing Paths

Try reasoning **without running the program** before viewing answers.

**Exercise 1 — Guarding a Reference**

```java
static boolean hasText(String s) {
    return s != null && s.length() > 0;
}
```

When `s == null`, does `s.length()` execute? If `&&` is replaced by `&`, what changes?

**Exercise 2 — Definitions Reaching a Read**

```java
int x = 2;
if (enabled) {
    x = 5;
}
System.out.println(x);
```

Which values can be printed? How many assignments can reach the final read?

**Exercise 3 — Loop and Array Bounds**

```java
static int count(int[] a) {
    int result = 0;
    for (int i = 0; i <= a.length; i++) {
        if (a[i] > 0) {
            result++;
        }
    }
    return result;
}
```

Identify the path leading to an exception. For the method to handle empty arrays too, which condition must be fixed? What input condition must also be stated?

**Exercise 4 — Infeasible Path**

```java
static int inspect(int n) {
    if (n < 0) {
        return -1;
    }
    if (n < 0) {
        return -2;
    }
    return n;
}
```

Is there any execution path returning `-2`? Explain using path conditions.

<details>
<summary>Answer Hints</summary>

1. With `&&`, the right-hand side does not run when `s == null`, so no null dereference occurs here. With `&`, both `boolean` operands are evaluated, so `s.length()` throws `NullPointerException` when `s == null`.
2. The program can print `2` or `5`. Both definitions `x = 2` and `x = 5` can reach the final read, depending on `enabled`.
3. When `i == a.length`, `<=` still holds, and `a[i]` goes out of bounds. Change to `i < a.length`; an empty array will run `0` iterations if `a` is non-`null`. Decide the contract for `a == null` and add an appropriate check.
4. No. To get past the first `if`, `n >= 0`; therefore `n < 0` in the second `if` is always false.

</details>

## 10. Takeaways When Reading Java Tool Warnings

When encountering a warning, identify **which variable** is being read, its **type and value domain**, **which definitions** can reach that location, **which method calls** mutated state, and **which branches/loops** allow reaching the flagged line. Read the full path provided by the tool instead of looking only at the flagged line.

From this foundation, you will be able to understand deeply how tools build CFGs, compute data along edges, model loops via abstract states, and weigh false positives before deciding to fix code, adjust rules, or integrate analysis into the IDE, build, and CI.
