# Inspecting Inferred Types Using Compiler Tools and IDEs (Java 10+)

*Parent topic: `var` Fundamentals. The techniques in this lesson using `javac`, `javap`, JShell, and IDEs remain useful with modern Java; runnable programs are compiled for Java 17 and later.*

## 1. Objectives and the nature of "inspecting inferred types"

After this lesson, you will be able to:

1. Determine the **compile-time type** of a variable declared with `var`.
2. Use an **IDE** to view the inferred type, including generic type arguments.
3. Use **`javac`** and type error messages to confirm how the compiler interprets an expression.
4. Use **JShell `/vars`** to quickly test the types of simple declarations.
5. Use **`javap`** to inspect type information in bytecode and debug tables, while understanding the limits of that inspection.
6. Recognize cases where the inferred type differs from the author's intent and choose between `var` and an explicit type.

In Java, `var` is **local variable type inference**, introduced in Java 10. The compiler infers **a single static type** from the initializer expression. That type does not change while the program runs; Java still checks assignments, member access, and method calls according to the static type system.

Example:

```java
var amount = 15;                    // int
var label = "Java";                 // String
var languages = java.util.List.of("Java", "Kotlin"); // List<String>
// amount = "mười lăm";             // Compile error: String cannot be assigned to int
```

**Three distinct questions to separate:**

- *What is the static type of the variable?* For example, `List<String>`. The IDE, compiler, and debug info (if present) can help answer this.
- *What is the actual class of the object currently referenced?* For example, the concrete implementation class of the list, inspectable via `getClass()` when the object is non-null.
- *What is the current value of the variable?* For example, `["Java", "Kotlin"]`, visible in a debugger when the program is paused.

Do not use `getClass()` to deduce static types or generic type arguments. For example, `List<String>` and `List<Integer>` can be backed by the same runtime class due to **type erasure**.

## 2. Sample program for observing types

Create a file named **`TypeInferenceDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class TypeInferenceDemo {
    public static void main(String[] args) {
        var count = 4;
        var topics = List.of("Java", "JVM");
        var scores = new ArrayList<Integer>(List.of(7, 8, 9));
        var total = scores.stream()
                .mapToInt(Integer::intValue)
                .sum();
        var mean = scores.stream()
                .mapToInt(Integer::intValue)
                .average()
                .orElse(0.0);

        System.out.println("count=" + count);
        System.out.println("topics=" + topics);
        System.out.println("scores=" + scores);
        System.out.println("total=" + total);
        System.out.println("mean=" + mean);
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac --release 17 TypeInferenceDemo.java
java TypeInferenceDemo
```

Exact output:

```text
count=4
topics=[Java, JVM]
scores=[7, 8, 9]
total=24
mean=8.0
```

Types to look up with tools:

| Variable | Initializer expression | Inferred static type |
| --- | --- | --- |
| `count` | `4` | `int` |
| `topics` | `List.of("Java", "JVM")` | `List<String>` |
| `scores` | `new ArrayList<Integer>(...)` | `ArrayList<Integer>` |
| `total` | `IntStream.sum()` | `int` |
| `mean` | `OptionalDouble.orElse(0.0)` | `double` |

`var` does not change an API's return type. `sum()` on `IntStream` returns `int`; `orElse(0.0)` on `OptionalDouble` returns `double`. Type inference depends on API signatures and expression types, not on what values the application prints.

## 3. Viewing types in an IDE: the fastest way while coding

Modern IDEs analyze code using the Java language model matching your JDK and project settings. With the sample file open:

1. Place the cursor on the **variable name** `topics`, `scores`, `total`, or `mean` (not only on the word `var`). Open type information via **hover / Quick Info / Show Type / Type Information** provided by your IDE.
2. Observe the displayed type, especially generics such as `List<String>` and `ArrayList<Integer>`. Also check the **initializer expression's type**, such as `List.of(...)`, if you need to trace the source of inference.
3. Enable **inlay hints / type hints** for local variables if your IDE offers that option. Hints can appear next to `var` or the variable name, saving you from hovering repeatedly.
4. Try replacing `var` with the **explicit type** suggested by the IDE's refactoring/quick fix, if available. Review the replacement before applying it: changing the declared type can affect subsequent calls, especially when you intentionally want to declare by interface.
5. Run a build using the same Java version/language level as the project to verify that both the IDE and `javac` accept that type.

Common IDE workflows (menu names and shortcuts vary by version/configuration):

- **IntelliJ IDEA:** hover or use expression type / quick documentation actions; check Java **inlay hints** and intentions for replacing `var` with an explicit type.
- **Eclipse IDE (JDT):** hover over the variable and view Java type information; you can use navigation/inspection tools to examine declarations, generics, and method return types.
- **Visual Studio Code:** install Java language support with a Java analyzer, hover over the variable name to read the type; enable **inlay hints** supported by the Java extension to display them inline in the editor.

**Do not treat debugger value snapshots as proof of inferred types.** A debugger shows runtime values and classes, whereas the IDE's code analyzer answers "what type does the compiler understand this variable to have?" An editor that has not loaded the Java project or uses the wrong language level may show incomplete/inaccurate hints; in that case, align the JDK configuration and run `javac`.

### 3.1. Checking the difference between inferred and explicitly declared types

Consider these two declarations:

```java
// Illustrative snippet inside a method:
var one = new ArrayList<String>();
List<String> two = new ArrayList<>();
```

An IDE will typically show:

- `one` has static type **`ArrayList<String>`** because the type is inferred from `new ArrayList<String>()`.
- `two` has static type **`List<String>`** because you deliberately declared it by interface, even though the created object is also an `ArrayList`.

When an API aims to hide implementation details, an explicit type such as `List<String>` can communicate the contract more clearly. Use `var` when the inferred type is obvious and is the type you want readers to rely on.

## 4. Querying `javac` with intentional compile errors

### 4.1. `javac` checks types, though it has no standard flag to list every `var` type

When code is valid, `javac` usually does not print inferred type names. A helpful checking technique while learning or debugging is to intentionally write a type-mismatched operation and inspect the compiler's response. Keep error tests separate from working programs.

Create a file named **`BadInference.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class BadInference {
    public static void main(String[] args) {
        var quantity = 10;
        quantity = "10";                 // Error: quantity is int

        var names = List.of("An", "Binh");
        names.add(42);                   // Error: names is List<String>

        var items = new ArrayList<>();   // Infers ArrayList<Object>
        items.add("Java");               // Valid: String is Object
        String first = items.get(0);     // Error: get returns Object
    }
}
```

Compile to observe diagnostics:

```bash
javac --release 17 -Xdiags:verbose BadInference.java
```

**This program is intentionally uncompilable**, so there is no `java BadInference` command or stdout. Diagnostic wording may vary across JDKs, yet it must reflect these constraints:

1. `quantity` is `int`, so `String` cannot be assigned.
2. `names.add(42)` does not accept `int` as a `String` element.
3. `items.get(0)` has static type `Object`, so it cannot be assigned directly to `String`.

The `-Xdiags:verbose` flag requests more detailed diagnostics in modern OpenJDK `javac`; exact formatting may vary. Do not depend on the error message literally printing the words "inferred type." The diagnostic's meaning lies in the **source type, target type, method signature, and generic type arguments**.

### 4.2. Catching errors at method boundaries to understand generics

A more readable technique than arbitrary bad assignments is writing a helper method with an explicit parameter type:

```java
// Illustrative snippet inside the same class:
static void acceptStrings(List<String> values) {
    System.out.println(values.size());
}

static void check() {
    var names = List.of("A", "B");
    acceptStrings(names); // Valid: names is List<String>

    var unknown = new ArrayList<>();
    // acceptStrings(unknown); // Error: ArrayList<Object> is not List<String>
}
```

The commented line fails if uncommented. This confirms what type an API actually expects in practice. Do not "fix" it with an unsafe cast just to make it compile; specify the right element type right when creating the collection:

```java
var known = new ArrayList<String>();
acceptStrings(known); // Valid
```

The two snippets above **illustrate code inside a class/method** and are not two standalone Java files. They clarify how type inference affects API usage.

## 5. Quickly testing types in JShell with `/vars`

**JShell** is the REPL tool bundled with modern JDKs, handy for checking small expressions without creating a Java file. Start it from a terminal:

```bash
jshell
```

Enter the following lines one by one in JShell (do not type the `jshell>` prompt):

```java
var count = 4;
var topics = java.util.List.of("Java", "JVM");
var scores = new java.util.ArrayList<Integer>();
var empty = new java.util.ArrayList<>();
```

Then enter a **JShell command**, not a Java statement:

```text
/vars
```

`/vars` lists JShell variables, their types, and their values. You should observe the corresponding types:

```text
count   -> int
topics  -> java.util.List<String> or List<String>
scores  -> java.util.ArrayList<Integer> or ArrayList<Integer>
empty   -> java.util.ArrayList<Object> or ArrayList<Object>
```

The block above is an **expected type summary**, not a literal required stdout transcript; how JShell abbreviates package names and formats output depends on the version and feedback mode.

Try next:

```java
count = "four";
```

JShell rejects the assignment because `count` already has type `int`. Then type `/vars` to see that the variable still keeps its initial static type. Use `/exit` to quit.

**JShell limitations:** `/vars` lists variables declared at the JShell session scope; it is no substitute for analyzing local variables deep inside a method, lambda, or large application. In those cases, use an IDE or `javac` on the actual project source code.

## 6. Inspecting bytecode with `javap` and understanding debug info limits

### 6.1. What does `javap` show?

`javac` compiles `.java` source into `.class` bytecode. For a class containing debug information, `javap` can display:

- **LocalVariableTable:** variable names, bytecode scope ranges, slot indices, and JVM type representations (descriptors) of local variables.
- **LocalVariableTypeTable:** generic signature information for some variables, if written into the class file.
- **LineNumberTable:** mapping between bytecode offsets and source lines.
- Bytecode inside method bodies, when using `-c` or `-v`.

To inspect the sample program, recompile with debug information:

```bash
javac --release 17 -g TypeInferenceDemo.java
javap -v -l TypeInferenceDemo
```

In the output, locate `main`, **LocalVariableTable**, and **LocalVariableTypeTable**. Typical type representations may appear:

| Variable | JVM descriptor / type info | How to interpret |
| --- | --- | --- |
| `count`, `total` | `I` | `int` |
| `mean` | `D` | `double` |
| `topics` | `Ljava/util/List;` | `List` after generic type erasure |
| `scores` | `Ljava/util/ArrayList;` | `ArrayList` after generic type erasure |
| `topics` (generic signature if present) | `Ljava/util/List<Ljava/lang/String;>;` | `List<String>` |

For `scores`, the generic signature if present corresponds to `ArrayList<Integer>`. Real `javap` output includes constant pool indices, bytecode offsets, and entries for other variables, so do not memorize the line-by-line layout. `javap -c -l TypeInferenceDemo` is suitable if you want more compact instructions and variable tables.

**Very important limitations:**

1. **Bytecode does not mark whether a variable was originally written with `var` or an explicit type name.** For instance, `var count = 4;` and `int count = 4;` can produce equivalent execution behavior and type metadata.
2. **Generics undergo type erasure.** The descriptor `Ljava/util/List;` alone cannot tell you the list is `List<String>`. Generic signatures may be recorded in debug metadata, yet are not proof that the runtime stores type arguments per object.
3. **Local variable tables depend on compilation flags.** Without corresponding debug symbols, `LocalVariableTable` or `LocalVariableTypeTable` may be absent. Use `-g` in your own test files; do not conclude a variable is missing from source code just because its name does not appear in another `.class` file.
4. Bytecode is not the most convenient tool for learning type inference day-to-day. IDE hints and `javac` errors are more direct; `javap` is useful when you need to see exactly what information survives compilation.

### 6.2. Why can't `getClass()` replace `javac` or an IDE?

Consider:

```java
List<String> asInterface = new ArrayList<>();
var asConcrete = new ArrayList<String>();
```

Both can return the same result from `getClass()` because both reference an `ArrayList` object. However, the static type is **`List<String>`** for `asInterface` and **`ArrayList<String>`** for `asConcrete`. Nor does the runtime class return the `String` generic type argument of a regular `ArrayList` object. Therefore, choose your tool according to what you need to prove: IDE/`javac` for static types, debugger and `getClass()` for runtime objects, `javap` for post-compilation representation.

## 7. Misleading inference patterns

The table below lists cases worth verifying with hover, JShell, and compiled test assignments:

| Declaration | Inferred type / result | Why |
| --- | --- | --- |
| `var x = 3;` | `int` | Default integer literal |
| `var x = 3L;` | `long` | `L` suffix |
| `var p = 2.5;` | `double` | Default floating-point literal |
| `var text = "Java";` | `String` | String literal |
| `var names = List.of("A", "B");` | `List<String>` | Type inference of the generic `List.of` method |
| `var values = new ArrayList<String>();` | `ArrayList<String>` | Element type specified in the constructor |
| `var values = new ArrayList<>();` | `ArrayList<Object>` | No target context requiring a specific element type |
| `var values = List.of();` | `List<Object>` | No elements from which to infer a narrower type |
| `var size = List.of("A").size();` | `int` | Return type of `size()` |
| `var result = true ? 1 : 2.5;` | `double` | Typing rules of the numeric conditional operator |

**Key point:** the initializer expression is analyzed according to Java's rules; `var` merely receives the inferred result. Readers should not look at a single runtime value and guess the type.

### 7.1. Invalid declarations

```java
// All are intentionally wrong; used only to recognize errors:
var x = null;            // No type can be inferred from null
var y;                   // Missing initializer
var z = {1, 2, 3};       // Bare array initializer needs type context
var f = value -> value;  // Lambda lacks target functional interface
```

Corresponding valid forms:

```java
String x = null;
var z = new int[] {1, 2, 3};
java.util.function.Function<String, String> f = value -> value;
```

These are **declaration-illustration snippets**, not standalone Java programs. For lambdas, if you want to use `var`, you must supply a functional interface target context via an appropriate expression; the explicit form is usually easier to read. `var` is used for local variables with initializers (and other supported positions in Java syntax), not in place of return types, field types, or regular method parameters.

### 7.2. Do not confuse type with mutability, nullability, or polymorphism

- `var names = List.of("An");` has type `List<String>`, yet the list created by `List.of` **forbids modification**. The type `List<String>` alone does not confirm whether a collection is mutable.
- `var maybeName = methodReturningNullableString();` still has type `String` even though the runtime value may be `null`. Nullability must be analyzed via API contracts and appropriate checks.
- `var animal = new Dog();` infers type `Dog` if `Dog` is the class of the `new` expression. Writing `Animal animal = new Dog();` gives static type `Animal` while still holding an actual `Dog` object. This affects which members can be called at compile time.

## 8. Workflow for resolving a tricky inference case

When the IDE reports an error on a `var` variable or generic code fails to compile, follow these steps in order:

1. **Read the initializer expression:** is it a literal, constructor, generic factory, method call, lambda, or conditional operator?
2. **Hover over the variable name and expression** in the IDE; note the full type, including `<T>`, wildcards, and arrays if any.
3. **Check the source method's signature** via IDE navigation or the Java API: what do `List.of`, `stream`, `map`, `sum`, `toList`, etc. return?
4. **Run `javac`** with the matching Java configuration; if an error occurs, use `-Xdiags:verbose` to see the conflicting source/target types or generic arguments.
5. **Isolate the expression in JShell** and check `/vars` if you want to quickly test a standalone initializer.
6. Only **use `javap`** when you need to see what variable tables, generic signatures, or bytecode contain; compile with `-g` in your experiment.
7. **Decide on the clearer form:** keep `var` if inference is obvious; write an explicit type if you need to lock an interface/generic contract or avoid unintended `Object` inference.

Example needing a fix:

```java
// This declaration has type ArrayList<Object>:
var labels = new ArrayList<>();
labels.add("A");
// String first = labels.get(0);  // Compile error: Object -> String

// Fix at the inference source:
var typedLabels = new ArrayList<String>();
typedLabels.add("A");
String first = typedLabels.get(0); // Valid
```

Do not cast `(String) labels.get(0)` to mask a missing generic constraint. Fixing the element type where the list is created ensures subsequent operations are properly checked from the start.

## 9. Verifiable hands-on practice

1. Open `TypeInferenceDemo.java` in your IDE and record the types the IDE shows for the five variables `count`, `topics`, `scores`, `total`, and `mean`. Compare with the table in section 2.
2. Run `javac --release 17 TypeInferenceDemo.java` and `java TypeInferenceDemo`. Compare stdout against the five lines shown earlier.
3. Compile `BadInference.java` with `-Xdiags:verbose`. For each error, identify the **source** type, **target** type, or mismatched generic type argument. The failing program not being runnable is the expected outcome.
4. Open `jshell`, declare `var items = new java.util.ArrayList<>();`, then run `/vars`. Verify why the element type is `Object`.
5. Recompile the sample program with `-g` and inspect `javap -v -l TypeInferenceDemo`. Locate descriptors `I`, `D`, `Ljava/util/List;`, and generic signatures where present. Explain why this metadata **does not indicate** whether the source wrote `var` or an explicit type name.
6. Try replacing `var scores` with `List<Integer> scores` (keeping the initializer unchanged). The program may still run identically, yet the IDE will report a different **variable** type: `List<Integer>` instead of `ArrayList<Integer>`.

**Mastery criterion:** be able to answer "what is the variable's static type, why did the compiler infer that type, and which tool proves what?" before relying on runtime values. This is a foundational skill for using `var` properly, reading generic APIs more easily, and fixing Java compile errors faster.