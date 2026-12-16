# Distinguishing Same-Named Variables Across Different Scopes

In Java, two occurrences of the same name such as `count`, `value`, or `userInput` **do not necessarily refer to the same variable**. One name may be used for an object field, a method parameter, a local variable inside a block, or a separate declaration in another method. Conversely, multiple occurrences of one variable may sit on different lines and control branches while still referring to the exact same declaration.

This is a foundational problem of **program representation** in the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. To accurately detect null errors, uninitialized data, untrusted data flowing to dangerous sinks, or shadowed variables, a static analyzer must **bind every name use to the right declaration** before building control flow, data flow, and state inference. Grouping values merely by the string `"count"` can cause false alarms or miss real bugs.

## Learning Objectives

After this lesson, you can:

1. Distinguish **variable name**, **variable declaration**, **visibility scope**, and **symbol identifier**.
2. Determine which variable a Java expression refers to when field, parameter, and block variable names collide.
3. Recognize differences between *shadowing/hiding*, independent scopes, and duplicate-name declarations forbidden by Java.
4. Explain how ASTs, symbol tables, bytecode, CFGs, and IR/SSA keep variables distinct despite sharing source names.
5. Read static analysis warnings by **exact declaration and exact path**, especially for nullness and taint analysis.

## 1. The same name is not enough to conclude the same variable

Consider this Java class:

```java
class Meter {
    private int count = 5;           // Field: Meter.count

    void update(int count) {         // Parameter: Meter.update(int), param 0
        int oldCount = this.count;   // Read field

        if (count > 0) {             // Read parameter
            int increased = count + 1;
            this.count = increased;  // Write field
        }

        System.out.println(oldCount);
    }
}
```

Inside `update`, unqualified `count` points to the **parameter** `count`; `this.count` points to the **field** `count` of the current object. The two variables can hold different values, be assigned at different times, and must be analyzed independently. `oldCount` and `increased` are local variables distinct from both `count` variables.

We can represent the *use → declaration* mapping as follows:

| Expression | Referenced declaration | Why? |
|---|---|---|
| `count > 0` | Parameter `update(int count)` | The parameter is in scope throughout the method body and shadows the same-named field |
| `count + 1` | Same parameter `update(int count)` | Still the same parameter declaration |
| `this.count` in `oldCount` assignment | Field `Meter.count` | `this.` requests member access on the current object |
| `this.count = increased` | Same field `Meter.count` | Left-hand side is the field; `increased` is a local variable of the `if` block |
| `oldCount` in `println` | Local variable declared at start of `update` | Variable remains in method scope |

**Distinguishing four concepts:**

- **Name:** the text string `count` that can appear in many places.
- **Declaration:** the site introducing the entity, such as `private int count` or `int count` in a parameter list.
- **Scope:** the program region where the declaration can be referenced under language rules. Scope differs from the runtime **lifetime** of a value.
- **Symbol:** the semantic representation of a declaration in a compiler/analyzer; name uses are linked to the corresponding symbol. Two symbols may share the same display name.

To identify a variable, a tool may use internal IDs such as `Field:Meter.count` and `Parameter:Meter.update(int)#0`. These are **illustrative notations**, not mandatory standard names in Java or the JVM. The essential point is that identity is anchored to the **declaration and owning context**, rather than just the text `count`.

## 2. Common scope kinds in Java

Java has specific scope rules; you cannot simply infer that introducing `{ ... }` allows redeclaring any name.

| Declaration site | Typical usage region | Cases needing attention |
|---|---|---|
| Class field | Via member access on object/class, subject to access rights and context | Can be shadowed by parameters, local variables, or subclass fields |
| Method parameter | Method body | Shadows same-named fields; cannot declare a local variable with the same name in a nested block while the parameter scope is active |
| Local variable in `{}` block | Remainder of the block from declaration onward per Java rules | Sibling blocks may reuse the same name; nested inner blocks cannot redeclare a local still in scope |
| `for` loop control variable | Relevant parts of the loop (condition/update/body for standard `for`) | No longer in scope after the loop, so the name can be reused afterward |
| `catch` parameter | Corresponding exception handler block | Separate `catch` clauses can use the same name, e.g., `e` |
| Lambda parameter | Lambda body | Cannot collide with local variables or parameters still in enclosing scope; may match a field name |

### 2.1. Same name in independent blocks: valid

```java
void showBoth() {
    {
        int result = 10;           // Declaration A
        System.out.println(result); // Use A
    }

    {
        int result = 20;           // Declaration B
        System.out.println(result); // Use B
    }
}
```

The two blocks are **siblings**, so the scopes of the two `result` declarations do not overlap. Both are valid, yet the analyzer must not merge A and B into one data-flow value. `result` in the first block prints `10`, while `result` in the second prints `20`.

### 2.2. Redeclaring a same-named local in a nested block: invalid

```java
void invalid() {
    int result = 10;

    if (result > 0) {
        int result = 20; // Compile error: duplicate local variable name
        System.out.println(result);
    }
}
```

Java **forbids** declaring a local variable with the same name as a local variable or method parameter whose outer scope still covers the inner declaration site. Therefore, in standard Java, *local-shadowing-local* as shown above is a compile error. Do not assume this is valid based on experience with JavaScript or other languages.

### 2.3. Parameter shadowing a field: valid

```java
class Account {
    private String name;

    Account(String name) {
        this.name = name;
    }
}
```

On the right-hand side, `name` is the constructor parameter; on the left-hand side, `this.name` is the field. This pattern is very common. Using `this.` clarifies field-access intent and prevents misreading warnings, though it does not alter the underlying nature of the two declarations.

### 2.4. Hiding inherited fields and enclosing-class fields

```java
class Base {
    protected int level = 1;
}

class Derived extends Base {
    private int level = 2;

    int combined() {
        return this.level + super.level; // 2 + 1
    }
}
```

`Base.level` and `Derived.level` are two distinct fields. Declaring a field in a subclass **hides the same-named field** in the superclass; it is not method *overriding*. `this.level` and `super.level` select two different declarations.

With non-`static` inner classes, `Outer.this.field` can also refer to the enclosing instance's field. Inside `static` methods there is no `this`; distinguishing `static` fields uses class names or contextual symbol resolution.

### 2.5. Loop and lambda scopes

```java
void loops() {
    for (int i = 0; i < 2; i++) {
        System.out.println(i); // loop's i
    }

    int i = 100;                 // Valid: for-loop i is out of scope
    System.out.println(i);      // new i
}
```

A lambda cannot declare a parameter with the same name as an enclosing local variable still in scope:

```java
void invalidLambda() {
    int amount = 5;
    java.util.function.IntUnaryOperator f = amount -> amount + 1;
    // Compile error: lambda parameter 'amount' collides with outer local variable.
}
```

A valid version uses another name, such as `n -> n + amount`; here `amount` is **captured** by the lambda and must be `final` or *effectively final*. Both rules matter when tools resolve names inside callbacks, though they do not mean every lambda creates a namespace allowing arbitrary duplicate declarations.

### 2.6. Pattern variables: control-flow-dependent scope

With `instanceof` *pattern variables*, Java brings the new variable into scope only where the type check guarantees it exists:

```java
void inspect(Object first, Object second) {
    if (first instanceof String text) {
        System.out.println(text.length()); // Pattern variable A
    }

    if (second instanceof String text) {
        System.out.println(text.isEmpty()); // Pattern variable B
    }
}
```

The two `text` variables are declared by **two distinct patterns** and have independent valid scopes inside the two `if` branches. An analyzer relying solely on `{}` brace counting or the name `text` may fail to model pattern *flow scoping* accurately. Exact scoping rules also depend on condition structure, negation, and `return` paths; use a semantic model matching the project's Java version.

## 3. How does an analyzer bind names to the right declarations?

At the source level, a tool typically builds an **AST** (*abstract syntax tree*), creates a symbol environment from declarations, and uses **name resolution** to map each reference to the right entity.

A simple mental picture:

```text
Source:  class Meter { int count; void update(int count) { this.count = count; } }

AST:
  ClassDeclaration Meter
  ├─ FieldDeclaration count             ──► symbol F = Meter.count
  └─ MethodDeclaration update
     ├─ Parameter count                 ──► symbol P = Meter.update(int)#0
     └─ Assignment
        ├─ FieldAccess this.count        ──► F
        └─ NameExpression count         ──► P
```

The resolver considers expression structure, active declarations, variable scope, receiver type, access rights, inherited members, and Java name lookup rules. The intuitive flow can be described as:

1. **Encountering a declaration:** create a symbol, record entity kind (field/parameter/local), type, location, owning method or class, and valid scope region.
2. **Encountering a use:** based on syntax (`name`, `this.name`, `super.name`, `object.name`) and semantic environment, locate the matching declaration.
3. **Attaching the binding:** store a pointer or ID from the using AST node to the declaring symbol; if unresolvable, keep an *unresolved* state rather than guessing by name.
4. **Building downstream analyses:** use symbol IDs to construct CFGs, read/write sets, live variable sets, def–use chains, and data-flow states.

Looking up by "prefer the nearest declaration" is a **helpful intuition but insufficient to implement full Java**: fields, methods, types, and packages follow different lookup rules; `this`, `super`, receiver types, and inherited members alter resolution. A serious analyzer should use a Java semantic model/type resolver or a framework supporting those rules.

### Do not use the name string as the sole key

Suppose an analyzer stores states in a map:

```text
state["count"] = NON_NULL
```

This loses owner information. With two identically named declarations, one assignment can overwrite the other variable's state. Conceptually, the right approach is:

```text
state[SymbolId(Parameter:Meter.update(int)#0)] = KNOWN_VALUE
state[SymbolId(Field:Meter.count)]           = UNKNOWN_VALUE
```

`SymbolId(...)` here merely denotes an internal ID; the descriptive name inside helps readers cross-reference. In real tools, IDs may be object identities or unique keys issued by the compiler/framework. **Display names, line numbers, and column numbers are reporting metadata**; they do not replace the identity of a declaration.

## 4. Bytecode does not have to preserve source variable names

After compilation, JVM bytecode represents field accesses differently from local variable/parameter accesses. Consider a minimal class:

```java
class Gauge {
    int level;

    void setLevel(int level) {
        this.level = level;
    }
}
```

The core bytecode of `setLevel` typically looks like this (offsets and constant pool annotations omitted):

```text
aload_0                 // load reference 'this' (local slot 0)
iload_1                 // load int parameter 'level' (local slot 1)
putfield Gauge.level:I  // write object field 'level'
return
```

The JVM separates the two storage locations even when source names collide:

- **Fields** are accessed via instructions like `getfield`/`putfield` referencing the class field (owner, name, descriptor) and appropriate receiver. `static` fields use `getstatic`/`putstatic`.
- **Method parameters and locals** are stored in **local-variable slots** inside the method's stack frame. For instance methods, slot 0 usually holds `this`; for `static` methods, there is no implicit `this`. `long`/`double` values occupy two slots.
- **Source local names may not exist** in `.class` files. `LocalVariableTable` holds names, slots, and valid offset ranges if emitted, but this debug attribute is optional. One slot can be reused for different values across non-overlapping instruction ranges.

Therefore, **a slot index is not a global identifier for a source variable**. When analyzing bytecode, you must consider at least the method, instruction offset, effective range, type/stack info, and def–use to track values accurately. You cannot conclude that `iload_1` in two methods is the same variable; nor should you assume two variables sharing a name in `LocalVariableTable` come from the same declaration.

Inspection commands when the JDK and `Gauge.java` are available:

```bash
javac -g Gauge.java
javap -c -l -p Gauge
```

`-c` prints bytecode, `-l` prints line/local-variable tables if present, and `-p` reveals non-public members. If compiled without debug info, tools can still read bytecode and field signatures, though mapping warnings back to **source local variable names** becomes harder. This is one cause of differences between IDE warnings and CI warnings when scanning `.class`/`.jar` files.

## 5. CFG, IR, and SSA preserve variable identity

A **control-flow graph** (CFG) depicts traversable blocks and edges; an **intermediate representation** (IR) makes reads and writes explicit operations. **Static single assignment** (SSA) assigns each version of a variable exactly once and merges values at join points using `phi`. To get this right, the IR must keep **source symbols** and **value versions** distinct.

A good analysis distinguishes two levels:

- **Declaration identity:** parameter `p`, field `f`, and local `x` are distinct entities even if their display names match.
- **Value version:** across assignments to the same local, a tool may create `x0`, `x1`, `x2`. These are different values originating from a single local declaration `x`. For fields, tools usually model memory reads/writes and aliasing rather than treating every field as a simple SSA local.

Java example:

```java
class Report {
    private String label; // Field may be null

    int length(String label) { // Parameter shares field's name
        if (label != null) {
            return label.length();
        }
        return this.label.length();
    }
}
```

Simplified illustrative IR:

```text
p0 = PARAM(0)                  // Symbol: Report.length(String)#0
if p0 != null goto B1 else B2

B1:
    n1 = CALL String.length(p0)
    return n1

B2:
    f0 = LOAD_FIELD(this, Report.label)  // Symbol: Report.label
    n2 = CALL String.length(f0)
    return n2
```

In branch `B1`, checking `label != null` proves the **parameter** is non-null on that branch. It **does not prove** `this.label` is non-null. In branch `B2`, `f0` can be null and `String.length()` can throw `NullPointerException` if the field was never assigned a non-null value. That remains true even though both are written as `label` in source.

For example, an **abstract interpretation** pass may track parameter nullness over `p0 ∈ {NULL, NON_NULL, MAYBE_NULL}`. On the edge to `B1`, the state narrows to `NON_NULL`; meanwhile the field's state comes from a separate memory model, typically remaining `MAYBE_NULL` absent guaranteeing evidence. Reasoning is sound only when abstract states attach to the **right variable or memory location**.

If an analyzer merges states purely because names match, it can cause:

1. **False positive:** taking the `NULL` state of the parameter in branch `B2` and wrongly applying it to the field, even when the field is already proved non-null by its own constraints.
2. **False negative:** taking the `NON_NULL` state of the parameter in branch `B1` and wrongly treating `this.label` as safe.

Not every null warning on the field in this example is wrong: the field itself truly can be null. Distinguish **true warnings caused by field data** from **warnings caused by mistaken identity**. Accurate analysis also accounts for constructors, setters, aliasing, mutations in other methods, and feasible paths.

### Data flow and merge points

For a local assigned across different branches, an IR may use `phi`:

```java
int choose(boolean flag) {
    int result;
    if (flag) {
        result = 1;
    } else {
        result = 2;
    }
    return result;
}
```

```text
if flag goto B1 else B2
B1: result1 = 1; goto B3
B2: result2 = 2; goto B3
B3: result3 = phi(B1: result1, B2: result2)
    return result3
```

`result1`, `result2`, and `result3` are **SSA versions of the same declaration `result`**, whereas `this.label` and parameter `label` in the previous example belong to **two separate declarations**. `phi` is an IR concept, not a JVM instruction or Java source syntax.

## 6. Impact on bug and security rules

| Check type | If same-named variables are misresolved | How the analysis model fixes it |
|---|---|---|
| Null dereference | Transfers parameter condition `x != null` onto field `this.x` | Attach nullness to the exact symbol or memory location, refine per CFG branch |
| Uninitialized variable / definite assignment | Uses an assignment to variable A to conclude variable B is assigned | Track each declaration and its assignment state; follow Java's definite assignment rules |
| Unused variable / dead store | Sees variable `n` read in another scope and assumes every `n` is used | Compute def–use and read/write sets by symbol, basic block, and scope |
| Taint analysis | Mixes untrusted input parameter with same-named field from another source | Track source–propagation–sink via value/heap abstraction, combining alias, call graph, and sanitizers |
| Shadowing rule | Flags two local declarations in sibling blocks as a hiding bug | Distinguish same-named declarations in disjoint scopes from fields shadowed by parameters |

For instance, if a method receives `String message` from a request while the class also has a field `message`, taint analysis must treat `message` and `this.message` as **two distinct sources/states**. Even if the field holds a constant value at one program point, that does not guarantee it is always safe if it can be overwritten; rely on program contracts and actual memory analysis.

Also distinguish **name collision** from **aliasing**. `String a = input; String b = a;` involves two differently named variables pointing to the same string object at that point. Conversely, a field and parameter sharing a name may hold references pointing to the same object. *Variable identity* and *heap object identity/aliasing* are related yet distinct problems. Even after correct symbol resolution, an analyzer still needs alias analysis to track updates through references and method calls.

## 7. How to read and investigate a real warning

When encountering messages like "Possible null dereference of `value`", "Unused variable `result`", or "Variable `name` hides a field", check:

1. **Which declaration?** Open the declaration location linked by the IDE/engine; distinguish parameter, local, field, inherited field, or lambda variable. Use *Go to Declaration/Definition* if available.
2. **Which read/write?** Look at whether the expression has `this.`, `super.`, or another receiver; do not match solely by the name in the message.
3. **Do scopes overlap?** Two locals named `result` in sibling blocks are not the same variable; duplicate local declarations in nested blocks may be a compiler error before SAST even runs.
4. **Where does the state come from?** For nullness or taint, trace branch conditions, data sources, assignments, sinks, and calls affecting the exact symbol/object.
5. **Are the tool's inputs complete?** For source analyzers, check type resolution and classpath; for bytecode, check classes, dependencies, debug attributes, and source-line mapping accuracy.
6. **Is the warning feasible?** Conclude a false positive only with proof from control/data flow or an upheld contract. If it is a real bug, fix the logic; if caused by missing tool info, consider adding annotations/configuration before suppressing.

For example, in `Report.length`, a warning on `this.label.length()` may be a genuine bug. Valid fixes depend on the contract: initialize and guarantee the field is always non-null, check `this.label` before calling, or use a business-appropriate fallback. Adding `if (label != null)` for the **parameter** does not fix the **field** bug.

### Avoiding misunderstandings across IDE, build, and CI integration

Some AST rules easily spot that parameter `name` shadows a same-named field. Bytecode analysis often drops local names, yet still distinguishes parameter slot reads from `getfield` reads. IR enables per-path reasoning. Thus, differences between IDE and CI warnings may trace back to **name resolution models, classpath, analyzer version, rule config, or post-compile metadata**. Do not judge which tool is right solely by warning count; verify symbol, location, and failure path.

## 8. Self-check exercises

### Exercise 1 — Identify declarations

For the following Java snippet, state whether each use of `size` accesses the field or the parameter, and what error the last line can throw:

```java
class Box {
    private Integer size;

    int get(int size) {
        if (size > 0) {
            return size;
        }
        return this.size.intValue();
    }
}
```

### Exercise 2 — Valid or invalid?

Evaluate these three cases:

```java
// A
{ int x = 1; }
{ int x = 2; }

// B (inside the same method)
int x = 1;
{ int x = 2; }

// C
class C {
    int x;
    void set(int x) { this.x = x; }
}
```

### Exercise 3 — Designing an analysis model

An analyzer keys state by `"value"` and reports that `this.value` has already been checked non-null because it saw `if (value != null)`. State two reasons this conclusion is unreliable, and propose what key should be used instead.

### Suggested answers

- **Exercise 1:** both unqualified `size` uses (the condition and first `return`) refer to the parameter; `this.size` is the field `Box.size`. If the field is still `null` and execution reaches the last branch, `intValue()` throws `NullPointerException`.
- **Exercise 2:** A is valid because the two blocks are siblings; B fails to compile because the local variable is redeclared within an overlapping scope; C is valid because parameters are allowed to shadow fields and `this.x` accesses the field.
- **Exercise 3:** the condition checks only the parameter/local named `value` and does not prove the same-named field is non-null; moreover, the field can be modified by other writes and across calls. Each use must be mapped to the **symbol ID of its declaration**; for fields and heap objects, receiver, aliasing, and memory state must also be analyzed.

**Key takeaway:** variable names are how code is written in source; **symbols determine which variable is actually being referenced**. Scope governs where a declaration is valid, while CFG/IR/SSA show how that declaration's values change and propagate. Properly resolving same-named variables is a prerequisite for meaningful Java bug and security warnings, especially as analysis moves between source code, bytecode, IDEs, builds, and CI.
