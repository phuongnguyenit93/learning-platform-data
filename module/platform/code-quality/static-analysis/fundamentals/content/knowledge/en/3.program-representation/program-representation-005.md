# Symbol Tables, Variable Scopes, and Name Resolution

## 1. Why does a static analyzer need to know what a name points to?

Consider the Java expression `value.length()`. To assess the risk of a `NullPointerException`, a static analysis tool cannot rely solely on the character sequence `value`. It must determine **which exact variable** `value` refers to, where it is declared, what type it has, which scope it belongs to, and what its data state is at the point `length()` is called.

In Java, two declarations can share the same name yet denote distinct entities: a method parameter `value`, an object field `value`, or a variable in another method. If those entities are mistakenly conflated, a data-flow analyzer might wrongly conclude that a `null` check guards a field access.

The topic **"Symbol Tables, Variable Scopes, and Name Resolution"** belongs to the **Program Representation** chapter in the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. It is the foundation connecting Java source code with abstract syntax trees (ASTs), control flow (CFG), data flow, abstract interpretation, and bug/security detection rules. Understanding this mechanism makes it easier to read warnings from tools such as PMD, Error Prone, SpotBugs, or integrated platforms like SonarQube, while recognizing when missing classpath info degrades accuracy.

**Learning objectives:** after this lesson, you can:

1. Explain symbol, declaration, reference, scope, and name binding.
2. Construct a symbol table and scope diagram for a Java method featuring parameters, fields, local variables, and overloaded calls.
3. Distinguish **compile-time name resolution** from **runtime overridden method selection**.
4. Read the consequences of misresolving symbols for nullness analysis, data flow, and false positive/false negative warnings.
5. Know which information remains in bytecode, which information may disappear, and how to verify a project's analyzer configuration.

## 2. Five concepts to distinguish

| Concept | Meaning | Java example |
| --- | --- | --- |
| **Name / identifier** | Written syntax referring to a program entity | `count`, `user`, `process` |
| **Declaration** | Place introducing an entity into the program, with info like type and scope | `int count = 0;` |
| **Symbol** | Internal representation of a compiler/tool for a specific declaration | Symbol of parameter `count` in `update` |
| **Reference / use** | A site where a name is used and must be linked to its corresponding symbol | `count + 1` |
| **Name binding / resolution** | Mapping a reference to a valid declaration based on scope, types, and Java rules | `count` in `update` binds to the parameter, not the same-named field |

A **symbol table** is the data structure serving these mappings. In real implementations, it may be multiple per-scope tables, maps from names to symbols, or a scope/symbol graph rather than a single flat table.

A symbol record typically stores information such as:

- **Internal identifier:** a stable ID within the analysis pass to distinguish identically named declarations.
- **Name and symbol kind:** local variable, parameter, field, method, class, interface, type parameter, package…
- **Type:** e.g., `String`, `int[]`, generic type, or inferred type.
- **Owning scope:** block, method, class, or package.
- **Access and modifier attributes:** `private`, `public`, `static`, `final`…
- **Signature and location:** parameter list/return type for methods, declaration site for generating warnings with file paths and line numbers.

Depending on the task, tools also store annotations, definite-assignment state, links to inherited methods, bytecode descriptors, or metadata supporting data-flow analysis.

### Same name does not mean same variable

```java
class Account {
    private String id = "FIELD";

    void show(String id) {
        System.out.println(id);      // Parameter id
        System.out.println(this.id); // Instance field id
    }
}
```

Both `id` and `this.id` involve the characters `id`, but they **refer to two different symbols**. Checking or assigning to the parameter does not automatically change the field.

## 3. Lexical scope in Java: which names are visible where?

**Scope** describes the regions of code where a declaration can be used under language rules. Java primarily uses **lexical scope**: by inspecting code structure and blocks, most of a variable's effective region can be determined without running the program.

Some common practical rules:

| Declaration kind | Typical scope | Notes |
| --- | --- | --- |
| Local variable declared in block `{ ... }` | Remainder of the block from declaration onward per Java rules | Does not exist by name outside that block |
| Method/constructor parameter | Body of the corresponding method/constructor | Can shadow a same-named field |
| `for (int i = …)` loop variable | Parts of the `for` statement per Java rules | `i` cannot be used after the loop |
| `catch` parameter | Corresponding `catch` block | Cannot be referenced from another `catch` block |
| Lambda parameter | Lambda body | Has its own collision and capture rules |
| Field | Member of class/object, subject to Java access and hiding rules | Accessible via `this.field` from instance methods |
| Types and methods | Governed by declaration structure, `package`, `import`, inheritance, and accessibility | Method names are also distinguished by overloads/signatures |

Three aspects must be distinguished:

1. **Lexical scope:** in which code region can the name be found?
2. **Accessibility:** is the call site permitted to use that member/type—for instance due to `private` or Java modules?
3. **Data lifetime:** how long does the object or storage exist at runtime?

These three aspects are related but **not identical**. A `private` field may exist for the entire lifetime of an object even though it is inaccessible from another class; a local variable is scoped to a block even if the compiler reuses its storage slot afterward.

### Nested scope diagram

```text
Class SymbolScopeDemo scope
  ├─ field: label : String
  ├─ method: labelOf(Object)
  ├─ method: labelOf(String)
  └─ method: inspect(String)
       └─ inspect body scope
            ├─ parameter: label : String
            ├─ local: result : String
            └─ nested block scope
                 └─ local: suffix : int
```

When looking up a name not explicitly qualified by `this` or a type name, an analyzer typically checks valid declarations in the current scope and enclosing scopes. This is a **mental model** for lookup; Java's actual algorithm also applies specific rules per namespace, accessibility, imports, overloading, and inheritance.

## 4. Runnable example: shadowing, block scope, and overloading

Create file `SymbolScopeDemo.java`:

```java
public class SymbolScopeDemo {
    private String label = "field";

    static String labelOf(Object value) {
        return "Object";
    }

    static String labelOf(String value) {
        return "String";
    }

    void inspect(String label) {
        String result = labelOf(label);

        {
            int suffix = 2;
            System.out.println(
                label + ":" + this.label + ":" + suffix + ":" + result
            );
        }

        // System.out.println(suffix); // Compile error: out of scope
    }

    public static void main(String[] args) {
        new SymbolScopeDemo().inspect("parameter");

        Object text = "hello";
        System.out.println(labelOf(text));
        System.out.println(labelOf((String) text));
    }
}
```

Compile and run with the JDK:

```bash
javac SymbolScopeDemo.java
java SymbolScopeDemo
```

Output:

```text
parameter:field:2:String
Object
String
```

Let us explain each part in turn:

- `label` inside `inspect` is a **parameter** of type `String`. It shadows the field `label` when written with the unqualified name `label`. `this.label` still points to the instance field, whose value is `"field"`.
- `result` is a local variable of `inspect`'s body. It remains visible inside the nested block.
- `suffix` exists only inside the nested block. Uncommenting the line using `suffix` after the block causes `javac` to report that the symbol cannot be found.
- The call `labelOf(label)` receives an argument of **static type** `String`, so it selects the overload `labelOf(String)`.
- In `main`, `text` has static type `Object` even though the object it holds is a `String`. `labelOf(text)` selects `labelOf(Object)`; casting `(String) text` causes the last call to select `labelOf(String)`.

### Condensed symbol table for the example

The IDs below are **illustrative**, chosen for learners, not IDs emitted by `javac`:

| Symbol ID | Name/declaration | Kind | Type or signature | Scope |
| --- | --- | --- | --- | --- |
| S01 | `label` at field declaration | Instance field | `String` | Class `SymbolScopeDemo` |
| S02 | `label` at `inspect` parameter | Parameter | `String` | Method `inspect` |
| S03 | `result` | Local | `String` | Body block of `inspect` |
| S04 | `suffix` | Local | `int` | Nested block in `inspect` |
| S05 | `labelOf(Object)` | Static method | `(Object) → String` | Class `SymbolScopeDemo` |
| S06 | `labelOf(String)` | Static method | `(String) → String` | Class `SymbolScopeDemo` |
| S07 | `text` | Local | `Object` | Body block of `main` |

A small reference table:

| Reference | Selected symbol | Reason |
| --- | --- | --- |
| `label` in `labelOf(label)` | S02 | Parameter shadows the same-named field |
| `this.label` in `inspect` | S01 | `this` explicitly specifies the instance field receiver |
| `suffix` inside the block | S04 | Declaration is in scope |
| `suffix` after the block's `}` | No valid symbol | Scope of S04 has ended |
| `labelOf(text)` in `main` | S05 | Argument has static type `Object` |
| `labelOf((String) text)` | S06 | Cast argument has static type `String` |

**Core takeaway:** names are merely syntactic surface; each use must be linked to a **specific declaration** and, for methods, to a call valid by type/signature.

## 5. From AST to symbol table: what does a tool do?

A Java source analyzer typically performs a sequence of steps roughly like this; exact ordering and internal structures vary by product:

```text
Java source code
      |
      v
Parsing -> AST
      |
      v
Collect declarations, establish scopes and symbols
      |
      v
Bind name references -> symbols (considering types, imports, inheritance)
      |
      v
Semantic checks, type inference/matching, and overload resolution
      |
      v
Symbol- and type-annotated AST/IR
      |
      +--> CFG + data-flow analysis
      +--> Bug, security, and code quality rules
```

Simplified AST example for `label + ":" + this.label`:

```text
BinaryExpression (+)
  ├─ BinaryExpression (+)
  │    ├─ Identifier "label"  -> S02 (parameter)
  │    └─ StringLiteral ":"
  └─ FieldAccess
       ├─ ThisExpression
       └─ Identifier "label"  -> S01 (field)
```

Once symbols are attached, the two nodes reading `label` are treated as **two distinct storage locations**. If a tool relies purely on text search to identify variables, it will easily conflate them.

### Process for resolving a reference

When encountering a name, ask these questions in order:

1. **What syntactic position is this?** Are we looking for a variable name, type name, method, field, or label? They do not follow a single unified lookup rule.
2. **Is there a qualifier?** `this.label`, `account.id`, and `java.util.List` provide different information than bare `label` or `List`.
3. **Which declarations are currently in effect?** Identify block/method/class, parameters, inherited members, package, and relevant imports.
4. **Is the declaration accessible?** Consider `private`, `protected`, `static`/instance context, and applicable type/module constraints.
5. **If it is a method call, which overload applies?** Consider argument count, static types of arguments, valid conversions, specificity, and generics/varargs if present.
6. **Is there one valid match, multiple ambiguous matches, or none?** The compiler will accept the call, require disambiguation, or report an error.

Note that putting all symbols into one table and picking "the nearest declaration with the same name" is **not enough** to implement Java properly. Actual rules also depend on namespaces and language rules.

## 6. Java situations prone to misresolution

### 6.1. Field shadowing differs from local redeclaration

In `inspect(String label)`, parameter `label` shadows field `label`: **valid**.

Conversely, declaring a local variable with the same name as a local variable still in scope in an enclosing block like this is **invalid in Java**:

```java
void invalid() {
    int number = 1;
    {
        int number = 2; // Error: number is already declared in enclosing scope
    }
}
```

A simplistic explanation saying "inner blocks can always redeclare names from outer blocks" is **wrong for Java local variables**. Whether shadowing is allowed depends on declaration kind and specific rules. Do not extrapolate JavaScript or Python rules to Java.

### 6.2. Loop variables and lambda parameters

```java
for (int i = 0; i < 3; i++) {
    System.out.println(i); // i is valid
}
// System.out.println(i); // i is no longer in scope
```

A lambda may read a local variable from an enclosing scope if it is **final or effectively final**:

```java
int threshold = 10;
java.util.function.IntPredicate above = x -> x > threshold;
// threshold++; // Compile error while lambda captures threshold
```

Code readers must distinguish a lambda referencing a captured variable from an instance field that can change value over time. Scope and capture rules help shape the analyzer's data paths.

### 6.3. Static vs. instance contexts

```java
class Service {
    private String endpoint;

    static void print() {
        // System.out.println(endpoint); // No 'this' object here
    }

    void printInstance() {
        System.out.println(this.endpoint); // Valid
    }
}
```

A field existing in a class does not mean every method of that class can access it without a receiver. Inside a `static` method, reading an instance field requires a reference to a specific object.

### 6.4. Packages, imports, and colliding type names

Two packages may provide classes with the same simple name. For instance, `java.awt.List` and `java.util.List` are different types. With both wildcard imports:

```java
import java.awt.*;
import java.util.*;

class ImportsDemo {
    // List<String> values; // Ambiguous: which package does List come from?
    java.util.List<String> values; // Qualified name, unambiguous
}
```

Type resolution must combine declarations in the compilation unit, valid imports, packages, and precedence/qualified-name rules. In addition, dependencies must reside on the corresponding classpath or module path; missing dependencies can prevent tools from resolving names or types.

### 6.5. Overloading selects a signature; overriding selects an implementation

**Overloading:** methods with the same name and different parameter lists. `labelOf(Object)` and `labelOf(String)` are chosen primarily by the **compile-time static type of the argument expression**. Do not infer that because `text` holds a `String` object, the `String` overload will be chosen if `text`'s declared type is `Object`.

**Overriding:** a subclass reimplements an overridable instance method. Standalone example:

```java
class Parent {
    String describe() {
        return "parent";
    }
}

class Child extends Parent {
    @Override
    String describe() {
        return "child";
    }
}

class DispatchDemo {
    public static void main(String[] args) {
        Parent obj = new Child();
        System.out.println(obj.describe()); // child
    }
}
```

When compiling `obj.describe()`, Java validates the method against the **static type `Parent`** and the call signature. At runtime, dynamic dispatch for instance methods selects the overriding implementation matching the **actual runtime type `Child`**. Static analyzers must model the set of possible call targets when building a call graph; looking only at the name `describe` can miss an execution branch.

Not all calls use dynamic dispatch in that way: `static`, `private`, constructors, and special invocation forms have different rules. Do not conflate "overload selection" and "override implementation selection" into a single step.

## 7. How do symbols enter CFG and data-flow analysis?

Consider the following example; assume the field may be uninitialized:

```java
class Session {
    private String token;

    int lengthOfField(String token) {
        if (token != null) {
            return this.token.length();
        }
        return 0;
    }
}
```

Simplified diagram:

```text
           if (token != null)
            /             \
        true              false
          |                 |
 parameter token        return 0
  is NON_NULL
          |
 this.token.length()
          |
 field token can still be NULL
```

In the true branch, the **parameter symbol** `token` is known to be non-null, whereas the **field symbol** `this.token` has not been checked. The field `token` defaults to `null` if never assigned; this path can throw `NullPointerException`. An analyzer that binds both names to the same symbol will draw a **false** safety conclusion.

We can describe the abstract analysis environment at method entry:

| Symbol | Initial state (without extra info) | After `token != null` branch |
| --- | --- | --- |
| Parameter `token` | `MAYBE_NULL` | `NON_NULL` |
| Field `this.token` | `MAYBE_NULL`, or `NULL` if proved unassigned | Unchanged by checking the parameter alone |

This example also illustrates why we must distinguish:

- **Scope/name resolution:** knowing which symbol each expression references.
- **CFG:** knowing which conditional branch leads to `this.token.length()`.
- **Data-flow/abstract interpretation:** tracking and transferring nullness state per symbol across branches.
- **Bug detection rule:** reporting possible null dereference at the field usage site when safety guarantees are absent.

In intermediate representations such as SSA (*Static Single Assignment*), one variable can be split into multiple **value versions** across assignments, e.g., `count_1` and `count_2`. Those are data versions for analysis, **not two Java variables declared with the same name**. Proper symbol resolution is a prerequisite for constructing those data relationships.

### Connection to security analysis

If parameter `requestParam` is marked as an untrusted data source, a tool can propagate the *tainted* property through assignments, string concatenations, and method calls to a *sink* such as SQL execution. To avoid mixing up data, the tool must know precisely which parameter/field is being read, which overload is called, and which target methods can run.

For example, two overloads with the same name—one using `PreparedStatement` and the other concatenating SQL strings—carry different risk flows. Resolving the wrong overload can cause **false positives** or **false negatives**. Correct resolution does not guarantee the entire security analysis is right, but without it source → propagation → sink tracking quickly loses reliability.

## 8. Name resolution in source code vs. when only bytecode remains

Tools in the Java ecosystem can analyze at different layers:

| Information source | What can be observed | Limitations to keep in mind |
| --- | --- | --- |
| **Source code + AST** | Names written in code, declarations, blocks, imports, expressions, types, positions | Full resolution may require compiler model and dependencies |
| **`.class` bytecode** | JVM instructions, named field/method references with descriptors, class types, constant pool, local slots | Local variable names may not be preserved if debug info is absent |
| **Optional debug metadata** | `LocalVariableTable`, line positions in `LineNumberTable` if emitted | May be missing, stripped, or not reflect every source construct |
| **Dependencies/classpath/module path** | Related library types, superclasses, interfaces, and methods | Missing/mismatched versions leave type resolution and call targets incomplete |

In bytecode, the compiler has already chosen overloads and typically records method references with **owner, name, and descriptor** in the constant pool or related structures. For example, differing `Object` and `String` parameters yield different descriptors:

```text
labelOf(Object) : (Ljava/lang/Object;)Ljava/lang/String;
labelOf(String) : (Ljava/lang/String;)Ljava/lang/String;
```

Descriptors reflect JVM-level types (and have already undergone type erasure for generics). For polymorphic instance method calls, bytecode identifies the referenced method and corresponding invocation rule, while final implementation choice may depend on the runtime object.

Local variables in bytecode are accessed via **slot index**, not necessarily via source names like `label` or `suffix`. Instance methods typically reserve slot 0 for `this`, whereas `static` methods have no implicit `this` parameter. Values of type `long` and `double` occupy two slots. A local variable name table (if present) helps debugging, not bytecode execution.

You can inspect compiled class files with the JDK:

```bash
javac -g SymbolScopeDemo.java
javap -c -p -l SymbolScopeDemo
```

- `-c` displays bytecode.
- `-p` shows private members.
- `-l` shows line/local variable tables if present; `javac -g` requests debug info generation.

If compiled without debug metadata, a bytecode reader can still find bugs from instructions and type/method references, but its ability to pinpoint **source variable names and exact line positions** will be limited. Consequently, bytecode reports sometimes say "local variable in slot …" or indicate less specific positions than AST-based reports.

## 9. Real-world situations causing name resolution to fail or lose accuracy

### Missing dependencies or version mismatches

If a tool needs to resolve `client.fetch()` while the library containing `client` is absent from the classpath, determining the return type and method body can fail. Depending on the tool, this can yield configuration errors, unresolved names/types, lower-confidence warnings, or skipped analyses. **Do not automatically infer that all remaining warnings are false or that silent areas are safe.**

### Generated code, annotation processors, and Lombok

In projects with build-time generated code, the raw pre-processing AST may lack constructors, getters, setters, or methods generated by annotation processors. The compilation model configuration and tool execution order must align. A "cannot resolve symbol" error in a tool may stem from an **incomplete project model**, not necessarily uncompilable application code.

### Inheritance, interfaces, and polymorphism

When calling through an interface, multiple implementing classes may exist. The analyzer must approximate target method sets from the call graph, class hierarchy, and assumptions like reflection, dependencies, or runtime config. Missing an implementation can drop a dangerous flow; adding too many targets can produce warnings needing verification.

### Colliding imports, access modifiers, and compile errors

If a program fails to compile due to ambiguous names, missing imports, wrong modifiers, or `static` context violations, first distinguish **language resolution errors** from **static analysis warnings on valid programs**. Some tools work best when code compiles and all dependencies are properly supplied.

### Troubleshooting approach on a project

When a warning looks nonsensical or a call is not analyzed deeply, check:

1. Exact name and path of the **declaration** displayed by the tool; identical names can be distinct symbols.
2. Static types of receiver/arguments, overloads, interfaces, and potentially overriding classes.
3. Classpath, module path, source level, JDK, annotation processing outputs, and compiled artifacts.
4. Whether the tool reads **source/AST** or **bytecode**, and whether adequate debug information and matching class files exist.
5. Whether rule sets, versions, and configurations match across IDE, build, and CI.

This is especially important when triaging false positives: you must have proof of a **non-failing path under the actual symbol/types** before suppressing a warning.

## 10. Hands-on lab: build a symbol table and cross-check tools

**Task A — Scope resolution.** From `SymbolScopeDemo.java` in section 4, draw the three scopes: class, `inspect` body, and nested block. For every use of `label`, `this.label`, `suffix`, and `result`, state its symbol ID in the table and its scope. Uncomment the line using `suffix` after the block, recompile, and note the error cause.

**Task B — Overload prediction.** Keep `Object text = "hello";` and compare the results of `labelOf(text)` and `labelOf((String) text)`. Explain using **static types**. Change the declaration to `String text = "hello";` and predict the results before re-running.

**Task C — Overload vs. override.** With `DispatchDemo` in section 6, identify the method checked via static type `Parent` and the method actually executed from `Child`. Explain why sharing the name `describe` does not mean a single implementation is statically known in every program.

**Task D — Null warning diagnosis.** Revisit `Session.lengthOfField` in section 7. Record the null state of both `token` symbols at method entry and on the true branch. Fix the method under **one clear contract**: either return the length of the checked parameter, or check the field before reading the field. Use at least one test or call with an uninitialized field to verify.

**Task E — Inspecting bytecode.** Compile `SymbolScopeDemo.java` with `javac -g`, run `javap -c -p -l`, and locate:

- The instruction reading field `this.label` (e.g., `getfield`).
- Overloaded calls containing different descriptors.
- Variable names in `LocalVariableTable` (if generated) and their associated slot indices.

Re-run compiling **without local variable debug information**, e.g., `javac -g:none SymbolScopeDemo.java`, and compare the displayed information. Note what disappeared and why the bytecode still runs.

### Submission checklist

| Component | Minimum evidence |
| --- | --- |
| Scope diagram | Accurate blocks/declarations and visibility range of `suffix` |
| Symbol table | Distinguishes parameter `label` from field `label` and both overloads |
| Output prediction | Correctly explains `Object`/`String` output via static types |
| Null warning | Distinguishes parameter and field states; describes the NPE path |
| Bytecode | Points out call descriptors and local variable info limitations |
| Project application note | Lists at least one configuration factor that degrades symbol/type resolution |

## 11. Self-check questions

1. Must two references both written as `id` necessarily point to the same symbol? Give an example.
2. Why might `this.id` and `id` inside a method with parameter `id` require two different data-flow states?
3. Why is `int x` in a nested block not always allowed to shadow an `int x` still in scope from an outer block in Java?
4. Does resolving `labelOf(text)` rely on the declared type `Object` or the `String` object currently held in `text`? Which step involves dynamic dispatch?
5. In what ways can an AST represent block structure and source variable names more clearly than bytecode? What role does `LocalVariableTable` play?
6. Why can a missing classpath or ungenerated annotation-processor code affect a static analysis rule's conclusions?
7. When receiving a `possible null dereference` warning on `this.token`, why is seeing `if (token != null)` insufficient to prove the warning is a false positive?

**Key takeaway:** A symbol table answers **"which entity is this reference?"**, scope answers **"where can this declaration be used?"**, and name resolution answers **"which declaration/call target does the language select here?"**. On that foundation, CFG and data-flow analysis can attribute states, risks, and warnings to the **right values in the right context**. This is essential knowledge when evaluating Java warnings in IDEs, builds, and CI.
