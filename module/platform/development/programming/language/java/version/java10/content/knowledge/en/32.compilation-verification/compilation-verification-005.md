# Inspecting Class Files and Local Variable Types with `javap` (Java 10+)

## 1. Lesson Objectives

In **Java 10**, **JEP 286 — Local-Variable Type Inference** added `var` syntax for **local variable declarations with an initializer**. When encountering:

~~~java
var count = 21;
var label = "Java 10";
~~~

`javac` determines the **static type** of each variable **at compile time**: `count` is `int`, and `label` is `String`. `var` **does not** create a special dynamic type at runtime, does not turn Java into a dynamically typed language, and does not emit a JVM opcode named `var`.

Practical question: **how do you verify the inferred type after compilation, rather than merely reading the source code?** The standard JDK tool is **`javap`** (*class-file disassembler*). With the right `javac` and `javap` flags, you can inspect:

- **Class-file version** to see the target class-file format.
- **Method descriptors** and bytecode such as `iload`, `istore`, `aload`, `astore`.
- **`LocalVariableTable`**, recording the name, JVM descriptor, slot, and scope range of a local variable.
- **`LocalVariableTypeTable`**, recording the generic signature if a variable has a parameterized/generic type.
- **`LineNumberTable`**, mapping source lines to bytecode when debug data is retained.
- Other **`Signature` attributes**, representing generic types of fields/methods/classes where applicable.

**Crucial point:** these local-variable tables are **optional debug metadata**. You must explicitly compile with **`javac -g`** or at least **`-g:vars`** if you want to inspect local names and types easily. `javap` cannot reliably recover variable names or generic types from a class stripped of debug metadata.

This article uses **runnable Java 17+ examples**, while clearly marking which `var` syntax originated in **Java 10**. The tools and class-file formats remain documented in **Oracle JDK 25/26** and are not legacy techniques.

### Expected Outcomes

After this lesson, you will be able to:

1. Compile a program using `var` and run it to verify functional output.
2. Use `javap -c -l -p` to view bytecode and local-variable entries.
3. Use `javap -v` to distinguish **descriptor** from **generic signature**.
4. Explain why `var` source and explicitly typed source can produce **identical bytecode**.
5. Compare compilations with `-g`, `-g:vars`, default, and `-g:none`.
6. Distinguish **`--release`**, `major version`, `StackMapTable`, `LocalVariableTable`, and `MethodParameters`.
7. Avoid drawing false conclusions from a single disassembly line or from an optimized/obfuscated `.class` file.
8. Use the inspection results for debugging, code review, and build artifact verification instead of treating `javap` as a Java source decompiler.

## 2. From Java Source to Class File

Simplified processing pipeline:

~~~text
VarJavapDemo.java
      |
      |  javac checks syntax and infers static type of var
      v
Symbol/type checking and code generation
      |
      +---- bytecode + descriptors needed by the JVM
      |
      +---- debug metadata (if -g/-g:vars selected)
      v
VarJavapDemo.class
      |
      |  javap -v -c -l -p
      v
Class version, bytecode, local slots, descriptor, generic signature
      |
      |  java -cp out VarJavapDemo
      v
JVM verification, linking, execution
~~~

**`javac`** is the compiler; **`javap`** is a tool for **reading/disassembling class files**. `javap` does not execute `main`, does not compile source, and does not prove business logic is correct. When loading a class, the JVM performs its own checks that `javap` output does not replace.

### 2.1. Scope of `var` in Java 10

`var` is a **reserved type name / contextual type identifier**, not a Java object type and not a keyword usable anywhere. Valid forms:

~~~java
var score = 21;                 // int
var greeting = "Hello";        // String
var names = java.util.List.of("A", "B"); // List<String>
~~~

`var` applies to local variables with initializers inside methods, constructors, and initializer blocks; it also supports variables in `for` and enhanced `for` loops, as well as resource declarations in `try-with-resources`.

Invalid in Java 10:

~~~java
// INVALID examples, used solely to explain compiler errors:
// var missing;                // missing initializer
// var unknown = null;         // cannot infer type from standalone null
// class Demo { var field = 1; } // fields cannot use var
// void f(var p) {}            // method parameters cannot use var
// var f = x -> x + 1;         // lambda lacks a target type
~~~

Version note: **`var` in lambda parameters** was added in **Java 11 (JEP 323)**, not Java 10. Do not confuse that feature with the local-variable type inference verified in this lesson.

`var` does not allow a variable to change type on its own. Example:

~~~java
var n = 21;       // int
// n = "text";    // compile error: String cannot be assigned to int
~~~

This is **static type inference**, completed before bytecode is emitted.

## 3. Why Do We Need `javap`?

Looking only at source code:

~~~java
var a = new java.util.ArrayList<String>();
var b = java.util.List.of("Ada", "Linh");
var c = b.get(0);
~~~

you can deduce that:

- `a` has static type `ArrayList<String>`.
- `b` has static type `List<String>`.
- `c` has static type `String`.

However, in real projects, initializer expressions can involve **generic inference, overload resolution, method chaining, wildcard capture, nested types, and libraries**. You must distinguish **the type inferred by the compiler** from **the actual runtime object returned by `getClass()`**.

`javap` helps you:

- Inspect the artifact actually **generated by `javac`**, rather than guessing by eye.
- Identify which load/store instructions the JVM uses for primitives versus references.
- View the **erased descriptor** and, when debug data is present, the **generic signature**.
- Compare a CI-built class against an IDE-built class to detect differing debug metadata.
- Count how many local **slots** are used; understand `long`/`double` occupy two slots.
- Check the class-file major version before deploying to an older runtime.

**Important limitation:** `javap` is not a full source decompiler and cannot definitively tell whether the original source used `var`. An explicit declaration `int n = 21;` can produce the exact same bytecode and debug entries as `var n = 21;`.

## 4. `javac` and `javap` Options to Remember

| Tool / Flag | Effect |
| --- | --- |
| `javac -d out` | Writes class files to the `out` directory |
| `javac -g` | Emits full debug information, including local variable names/types |
| `javac -g:vars` | Emits debug data for local variables |
| `javac -g:lines,vars,source` | Explicitly selects all three debug information groups |
| `javac -g:none` | Emits no optional debug information |
| `javac --release 17` | Compiles for Java 17 API/language and class-file target |
| `javap -c` | Prints bytecode instructions of methods |
| `javap -l` | Prints `LineNumberTable` and local variable tables if present |
| `javap -v` | Prints verbose details: version, constant pool, attributes, signatures... |
| `javap -p` | Displays private members as well |
| `javap -s` | Prints JVM **descriptors** of members/methods |
| `javap -cp out` | Searches for user class files in directories/JARs on the classpath |
| `javap -sysinfo` | Prints path, size, last-modified date, and hash of the read class |
| `javap --multi-release N` | Selects the corresponding version when reading a multi-release JAR |

This table reflects current JDK tools; flags can be combined:

~~~bash
javap -v -p -c -l -classpath out VarJavapDemo
~~~

In this lesson, `-v` reveals the most detail, while `-c -l -p` is usually enough to view bytecode and local variables. `javap` output depends on JDK version, compiler, class file, and debug flags; do not compare hardcoded **bytecode offsets** across different builds.

### Distinguishing `--release` from `-g`

- `--release 17`: controls **language, API, and class-file target**.
- `-g`: controls **debug attributes** embedded into the class file.

They are independent. You can compile for **target Java 17** with or without debug data. Adding `-g` **does not change the static type** `javac` infers from a `var` expression.

### Verifying the Actual JDK in Use

~~~bash
java -version
javac -version
javap -version
~~~

In CI, `javac` and `javap` should come from an explicitly chosen JDK. If `java` executes a different runtime than the compiler, version outputs or classpaths can cause confusion.

## 5. Complete Java 17+ Program for Verification

Save the file as **VarJavapDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class VarJavapDemo {
    public static int inferred() {
        var number = 21;
        var doubled = number * 2;
        return doubled;
    }

    public static int explicit() {
        int number = 21;
        int doubled = number * 2;
        return doubled;
    }

    public static void main(String[] args) {
        var message = "Java 10";
        var names = List.of("Ada", "Linh");
        var copy = new ArrayList<>(names);
        var size = copy.size();

        System.out.println(
                "same result: " + (inferred() == explicit())
        );
        System.out.println("message: " + message);
        System.out.println("size: " + size);
    }
}
~~~

### 5.1. Type Analysis Before Running

| Local Variable | Initializer Expression | Inferred Static Type |
| --- | --- | --- |
| `number` in `inferred()` | `21` | `int` |
| `doubled` in `inferred()` | `number * 2` | `int` |
| `message` | `"Java 10"` | `java.lang.String` |
| `names` | `List.of("Ada", "Linh")` | `java.util.List<String>` |
| `copy` | `new ArrayList<>(names)` | `java.util.ArrayList<String>` |
| `size` | `copy.size()` | `int` |

The types of `names` and `copy` are **parameterized types**, while JVM descriptors represent their **erasure**, `List` and `ArrayList`.

### 5.2. Compile and Run

In the directory containing `VarJavapDemo.java`:

~~~bash
mkdir out
javac --release 17 -g -d out VarJavapDemo.java
java -cp out VarJavapDemo
~~~

**Exact stdout verified with the JDK:**

~~~text
same result: true
message: Java 10
size: 2
~~~

Output is deterministic because both methods compute `21 * 2 = 42`, `List.of` has two elements, and the program uses no clock, randomness, or network.

`--release 17` suits JDK 17+ and emits **class-file major version 61**. If you want to verify **specifically target Java 10**, on a JDK that still supports release target 10 you can run:

~~~bash
javac --release 10 -g -d out VarJavapDemo.java
java -cp out VarJavapDemo
~~~

The snippet uses APIs already present in Java 10 (`List.of` is from Java 9), so it fits release 10. **Tested on OpenJDK 24 with `--release 10`**, yielding the same stdout above and a class file with **major version 54**.

**Important:** not every future JDK has to support `--release 10` forever; `javac --help` lists releases still supported by your specific compiler. If your JDK does not support target 10, use `--release 17` or another supported target; never assume compilation will succeed blindly.

## 6. Inspecting the Class File Step by Step with `javap`

After compiling with `-g`:

~~~bash
javap -classpath out VarJavapDemo
~~~

This prints the list of **visible fields/methods**. To disassemble bytecode:

~~~bash
javap -c -p -classpath out VarJavapDemo
~~~

To view local variable names/types:

~~~bash
javap -c -l -p -classpath out VarJavapDemo
~~~

To read complete class-file details:

~~~bash
javap -v -p -c -l -classpath out VarJavapDemo
~~~

If running from another folder, update `out` to the right classpath. With `javap`, you can pass class name `VarJavapDemo` with `-classpath out`, or pass the path to the `.class` file directly depending on the command.

### 6.1. Reading the Class-File Major Version

When compiled with `--release 10`, a line in `javap -v` reads:

~~~text
major version: 54
~~~

With `--release 17`:

~~~text
major version: 61
~~~

Useful milestone table:

| Target Java | Class-file major version |
| --- | --- |
| Java 8 | 52 |
| Java 9 | 53 |
| **Java 10** | **54** |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |

**Do not confuse the class-file version with the version of `javap` running.** If `javac` 24 compiles with `--release 10`, the class file stays major **54** rather than becoming major 68.

An older JVM normally cannot run a class file whose major version exceeds what it supports; the typical error is `UnsupportedClassVersionError`. Still, the major version **only** indicates the class-file target and does not guarantee all dependencies on the classpath are compatible.

### 6.2. JVM Method Descriptors Do Not Mention `var`

In verbose output, the method:

~~~java
public static int inferred()
~~~

has the method descriptor:

~~~text
descriptor: ()I
~~~

`()` denotes **no parameters** and `I` denotes **return type `int`**.

For `main(String[] args)`:

~~~text
descriptor: ([Ljava/lang/String;)V
~~~

`[Ljava/lang/String;` is the `String[]` array parameter, and `V` is `void`. These descriptors specify **method linkage/verification**, not every local variable inside the method body.

**Conclusion:** looking at `descriptor: ()I` cannot tell whether a local inside the method was declared with `var` or `int`; you must inspect bytecode and debug tables.

## 7. Opcodes Prove the `int` Type Was Already Determined

For `inferred()`, a bytecode excerpt (observed on OpenJDK 24 when compiling for target Java 10) is:

~~~text
0: bipush        21
2: istore_0
3: iload_0
4: iconst_2
5: imul
6: istore_1
7: iload_1
8: ireturn
~~~

Instruction breakdown:

| Opcode | Meaning |
| --- | --- |
| `bipush 21` | Pushes `int 21` constant onto the operand stack |
| `istore_0` | Stores `int` into local slot 0 |
| `iload_0` | Loads `int` from slot 0 |
| `iconst_2` | Pushes `int 2` onto the operand stack |
| `imul` | Multiplies two `int` values |
| `istore_1` | Stores the `int` result into slot 1 |
| `iload_1` | Loads the result from slot 1 |
| `ireturn` | Returns the `int` value |

The two methods:

~~~java
public static int inferred() {
    var number = 21;
    var doubled = number * 2;
    return doubled;
}

public static int explicit() {
    int number = 21;
    int doubled = number * 2;
    return doubled;
}
~~~

generate the **exact same instruction sequence** on the tested compiler. This proves `var` is resolved **inside the compiler**, while the JVM executes using the known types; no special opcode is needed for `var`.

**Scope of inference:** generating the same bytecode sequence in two methods in one example **does not guarantee the entire class files are byte-for-byte identical**: method names, constant pools, line numbers, metadata, and compiler options can still differ.

### 7.1. When Do `aload`/`astore` Appear?

For a reference variable:

~~~java
var message = "Java 10";
~~~

the compiler emits instructions operating on **references**, such as `aload`/`astore`, in the appropriate places.

Common instruction families:

| JVM type/category | Local opcode family |
| --- | --- |
| `int` and primitives using the int category (`boolean`, `byte`, `char`, `short`) | `iload` / `istore` |
| `long` | `lload` / `lstore` |
| `float` | `fload` / `fstore` |
| `double` | `dload` / `dstore` |
| Object references and arrays | `aload` / `astore` |

`aload` indicates only that the value belongs to the **reference category**; it is **not** enough to distinguish `String`, `List<String>`, `ArrayList<String>`, or an application class. That is why you need **debug metadata**, signatures, method calls, or other type information to deduce more.

## 8. `LocalVariableTable`: Name, Slot, Scope, and JVM Descriptor

When you compile with `javac -g`, `javap -v -l` can print the table:

~~~text
LocalVariableTable:
  Start  Length  Slot  Name       Signature
      3      74     1  message    Ljava/lang/String;
     11      66     2  names      Ljava/util/List;
     20      57     3  copy       Ljava/util/ArrayList;
     26      51     4  size       I
~~~

The **Start/Length** numbers above come from a build tested with **OpenJDK 24, `javac --release 10 -g`**. Do not rely on them as a contract: compiler versions or optimizations can produce different bytecode offsets while keeping semantics identical.

Column meanings:

- **`Start`**: bytecode offset (program counter) where the entry's scope begins.
- **`Length`**: length of the range in bytecode offsets.
- **`Slot`**: local-variable slot index in the method's frame.
- **`Name`**: variable name stored in debug metadata.
- **`Signature`** in the **`LocalVariableTable` header**: actually holds the **JVM field descriptor**, not the full generic type signature.

### 8.1. `var` Declarations Become Concrete Types

The entries:

~~~text
size       I
message    Ljava/lang/String;
names      Ljava/util/List;
copy       Ljava/util/ArrayList;
~~~

contain no `var` syntax. Instead:

- `I` means **`int`**.
- `Ljava/lang/String;` means **reference `java.lang.String`**.
- `Ljava/util/List;` is the **erased type** `java.util.List`.
- `Ljava/util/ArrayList;` is the **erased type** `java.util.ArrayList`.

The `L...;` syntax represents a class/interface reference using internal slash-separated names. A `String[]` array has descriptor `[Ljava/lang/String;`.

### 8.2. A Slot Is Not a Variable Name or a RAM Address

In static `main`, slot 0 typically holds the `String[] args` parameter; local variables may use slots 1, 2, 3... depending on the compiler. However:

- **Slot index is not a physical memory address.**
- Slots can be **reused** across blocks whose lifetimes do not overlap.
- `long` and `double` occupy **two local slots**.
- Slot layout does not guarantee Java source variables remain intact at runtime.
- For instance methods, slot 0 is typically **`this`**; static methods have no `this`.

**`Start + Length` is the span of a debug entry in bytecode**, not a timestamp or an object's heap lifetime.

## 9. `LocalVariableTypeTable`: How to View Generic Types

For the two variables:

~~~java
var names = List.of("Ada", "Linh");
var copy = new ArrayList<>(names);
~~~

the compiler infers parameterized types:

~~~text
List<String>
ArrayList<String>
~~~

However, **standard JVM field descriptors undergo erasure**:

~~~text
Ljava/util/List;
Ljava/util/ArrayList;
~~~

When compiled with local-variable debug information, `LocalVariableTypeTable` can additionally record **generic signatures**:

~~~text
LocalVariableTypeTable:
  Start  Length  Slot  Name    Signature
     11      66     2  names   Ljava/util/List<Ljava/lang/String;>;
     20      57     3  copy    Ljava/util/ArrayList<Ljava/lang/String;>;
~~~

Both entries were also observed in the Java 10-targeted compilation of this example. They supplement the generic information stripped from normal descriptors, primarily so debuggers can show more informative local variable types.

### 9.1. Why Do Only Some Variables Appear in `LocalVariableTypeTable`?

Per **JVMS §4.7.14**, this table serves local variables with generic/parameterized types or type variables requiring detailed signatures. Plain variables such as `int` or `String` normally need only `LocalVariableTable`.

| Local Type | Descriptor in LVT | Generic Signature in LVTT |
| --- | --- | --- |
| `int` | `I` | Normally omitted |
| `String` | `Ljava/lang/String;` | Normally omitted |
| `List<String>` | `Ljava/util/List;` | `Ljava/util/List<Ljava/lang/String;>;` |
| `ArrayList<String>` | `Ljava/util/ArrayList;` | `Ljava/util/ArrayList<Ljava/lang/String;>;` |

**`LocalVariableTypeTable` is an optional attribute** and is not guaranteed to exist in every class file. When building without `-g:vars`, do not require it to be present.

### 9.2. Are `Signature` Attribute and `LocalVariableTypeTable` the Same?

Not entirely.

- **`Signature`** attaches to a class, field, or method, describing generic metadata where specified by the JVMS.
- **`LocalVariableTypeTable`** resides inside a method's **`Code` attribute**, describing the generic types of **local variables** over a bytecode range.
- **`LocalVariableTable`** holds JVM descriptors plus local names, slots, and ranges.

When `javap -v` displays **`Signature`** in multiple places, read the **attribute scope** to tell whether it is a method generic signature or a local generic signature.

### 9.3. Can Runtime Reflection Read Local Generic Types?

The Java Reflection API can inspect generic signatures of **fields, method return types, and method parameters** when matching metadata is present, but it **provides no general API to retrieve all local variable names/types inside a method**. Do not call `Method.getGenericReturnType()` expecting a list of `var` declarations from a local block.

If debug metadata is missing, inferring `List<String>` back from the JVM erased descriptor `Ljava/util/List;` is **unreliable**. `javap` can display the generic table when recorded, yet it cannot reconstruct arbitrary generic local types from erased bytecode.

## 10. `-g`, `-g:vars`, Default, `-g:none`: How Do They Differ?

Run the commands into **separate output directories** so earlier classes are not overwritten:

~~~bash
mkdir out-all out-vars out-default out-none
javac --release 17 -g -d out-all VarJavapDemo.java
javac --release 17 -g:vars -d out-vars VarJavapDemo.java
javac --release 17 -d out-default VarJavapDemo.java
javac --release 17 -g:none -d out-none VarJavapDemo.java
~~~

Inspect each artifact:

~~~bash
javap -v -p -classpath out-all VarJavapDemo
javap -v -p -classpath out-vars VarJavapDemo
javap -v -p -classpath out-default VarJavapDemo
javap -v -p -classpath out-none VarJavapDemo
~~~

### 10.1. Expectations to Distinguish

| Build | SourceFile / lines | Local Variable Names/Types | Notes |
| --- | --- | --- | --- |
| `-g` | Present if compiler generates | Includes `LocalVariableTable`; generics may include LVTT | Ideal when studying `javap` |
| `-g:vars` | Does not require every debug group | Includes local variable debug entries | Focuses on the lesson's core topic |
| Default `javac` | Typically includes source + line info | By default **omits** local variable debug tables | Missing local names is normal |
| `-g:none` | Omits corresponding debug info | No local-variable debug tables | Bytecode still executes normally |

The Oracle `javac` man page explicitly notes that by default only **line number** and **source file** information are generated; to include local-variable information, pass `-g` or `-g:vars`.

**Do not confuse:** a class file **without `LocalVariableTable`** does not mean the Java source had no local variables. The JVM still executes load/store opcodes via local slots; only **debugger metadata** was omitted.

### 10.2. Verifying on the Same Source

~~~bash
javap -c -l -p -classpath out-all VarJavapDemo
javap -c -l -p -classpath out-none VarJavapDemo
~~~

In the `-g:none` build, you still see the bytecode for `inferred()`:

~~~text
bipush 21
istore_0
iload_0
iconst_2
imul
istore_1
iload_1
ireturn
~~~

However, there is no local table mapping **slot 0 = `number`** or **slot 1 = `doubled`** to source names. From opcodes alone you can recognize `int`-typed operations, yet **you cannot reliably recover variable names, generic arguments, or `var` syntax**.

## 11. `-parameters` Does Not Replace `-g:vars`

A common misconception:

~~~bash
javac -parameters -d out VarJavapDemo.java
~~~

`-parameters` generates **`MethodParameters`** metadata so the Reflection API can read **method/constructor parameter** names.

Example:

~~~java
static int add(int left, int right) {
    var result = left + right;
    return result;
}
~~~

- `left` and `right` are **method parameters**.
- `result` is a **local variable**.

`-parameters` does not store the name `result`. To view local variable names/types via `javap`, use **`-g` or `-g:vars`**.

If you need both parameter metadata for reflection/frameworks **and** local debugging, pass both:

~~~bash
javac --release 17 -parameters -g -d out VarJavapDemo.java
~~~

Still, do not turn on every metadata flag out of curiosity: in production builds with binary-size or security policies, decide deliberately whether to retain debug data and parameter names.

## 12. Bytecode Semantics: Why Does `var` Not Appear?

Compare two declarations:

~~~java
int number = 21;
var otherNumber = 21;
~~~

In the compiler, `var` is a request to **infer the type** from the initializer. After analysis:

~~~text
number      : int
otherNumber : int
~~~

To the JVM, both locals are **`int`** values sitting in local slots. `javap` has no opcodes like `varload` or `varstore`.

**What `javap` can prove:**

- The local table shows `number`/`doubled` have descriptor `I`.
- Bytecode uses `iload`/`istore`.
- Generic local tables can show `names` is `List<String>` when debug data is present.

**What `javap` CANNOT prove:**

- Whether the author typed `var` or wrote the type explicitly.
- Whether the compiler would infer the same way for different source code.
- Whether the actual runtime object's class matches the variable's static type identically.
- Whether a generic argument is preserved after erasure.
- Whether every source variable keeps a dedicated permanent slot.

You can use `javap` to verify **the resulting class-file types**, but to determine **original source syntax**, you need the source code or appropriate source maps/debug info; class files do not necessarily retain that detail.

## 13. Subtle Aspects of Type Inference with `var`

### 13.1. Primitive vs. Wrapper

~~~java
var primitive = 1;              // int
var boxed = Integer.valueOf(1); // Integer
~~~

`javap` with debug data:

~~~text
primitive  I
boxed      Ljava/lang/Integer;
~~~

`primitive` and `boxed` do not share the same static type. Autoboxing or unboxing instructions can appear in bytecode where needed. Do not call `getClass()` to inspect the type of `int`, because primitives have no methods.

### 13.2. `var` with `new ArrayList<>()` and Target Typing

~~~java
var a = new java.util.ArrayList<>();
java.util.List<String> b = new java.util.ArrayList<>();
~~~

On the first line, there is no `List<String>` target type on the left, so the diamond normally infers `ArrayList<Object>`. The second line provides **target type** `List<String>`, giving generic inference an additional constraint.

**Avoid assuming `var` always preserves the reader's intended generic type.** Write the target type explicitly when it matters:

~~~java
java.util.List<String> names = new java.util.ArrayList<>();
~~~

Or supply a type witness:

~~~java
var names = new java.util.ArrayList<String>();
~~~

### 13.3. `var` Does Not Make a Type Dynamic

~~~java
var value = "text";
// value = 42;  // compile-time error
~~~

The LVT may record `value Ljava/lang/String;`; there is no JVM `var` slot type that morphs arbitrarily into `int`.

### 13.4. `var` with `null`

~~~java
// var unknown = null; // error: cannot infer type
var known = (String) null; // valid: static type String
~~~

In the second case, the variable has type `String` even though the runtime value may be `null`; inspecting class-file metadata does not reveal **runtime values**.

### 13.5. Overload Resolution Completes at Compile Time

~~~java
static void print(Object value) { }
static void print(String value) { }

static void example() {
    var s = "hello"; // String
    print(s);         // overload print(String)
}
~~~

When overloads exist, the compiler picks the method based on **static type**. `javap -c` shows which method descriptor is invoked (for example `(Ljava/lang/String;)V`). This helps diagnose bugs when refactoring to `var` changes the inferred static type from what was intended.

### 13.6. `var` with Non-Trivial Inferred Types

Type inference can produce types involving wildcards, captures, or intersection types in certain contexts. When debug metadata is emitted, the resulting JVM generic signature or compiler representation may be hard to read; that does not mean a separate runtime class named after that signature exists.

For public APIs or very complex types, **explicit type declarations** make the contract clearer for reviewers. Use `var` when the initializer makes the type obvious, not blindly for every local declaration.

## 14. Reading Real Descriptors and Generic Signatures

Basic descriptor table:

| JVM Notation | Java Type |
| --- | --- |
| `Z` | `boolean` |
| `B` | `byte` |
| `C` | `char` |
| `S` | `short` |
| `I` | `int` |
| `J` | `long` |
| `F` | `float` |
| `D` | `double` |
| `V` | `void` (as method return type) |
| `Ljava/lang/String;` | `java.lang.String` |
| `[I` | `int[]` |
| `[Ljava/lang/String;` | `String[]` |

Example generic signature:

~~~text
Ljava/util/List<Ljava/lang/String;>;
~~~

reads as `List<String>`.

Distinguish:

~~~text
LVT descriptor:
    Ljava/util/List;

LVTT generic signature:
    Ljava/util/List<Ljava/lang/String;>;
~~~

LVT matches the erased JVM type descriptor; LVTT adds generic info that debuggers can use. **Do not** treat optional generic metadata as proof that the JVM checks `String` on every runtime `List` access: Java generics rely on erasure and compile-time type safety.

## 15. What Is `StackMapTable`, and Does It Replace Local Debug Tables?

In verbose output, you may see:

~~~text
StackMapTable:
  number_of_entries: ...
~~~

**`StackMapTable`** supports JVM type-verification frames at key bytecode locations. It describes the types of the operand stack and local variables using **verification types**.

However:

- It is **not** a dump of `LocalVariableTable`.
- It **is not required to store source variable names**.
- It **is not designed to preserve generic source types like `List<String>`**.
- It can appear even in `-g:none` builds.

Therefore, seeing `StackMapTable` without `LocalVariableTable` does **not** mean the class file is broken; they serve different purposes.

### Why Can Bytecode Still Be Verified Without Local Names?

The JVM verifier relies on the class file, instructions, descriptors, and verification types to enforce class-file safety rules. It **does not need** variable names like `number` or `names` to execute code, because local slots and verification types already represent everything the JVM requires.

## 16. `javap` and Verifying Real Build Artifacts

### 16.1. Verifying the Exact Built Class

~~~bash
javap -sysinfo -classpath out VarJavapDemo
~~~

On modern JDKs, `-sysinfo` prints the **path, size, last-modified time, and SHA-256 hash** of the class being inspected. This ensures you are not accidentally reading a stale `.class` file from another classpath.

Do not assume every build yields the exact same SHA-256: debug flags, source timestamps, compiler differences, and class-file attributes can alter the hash.

### 16.2. Checking Package Paths

If source contains:

~~~java
package demo.verify;

public class Example {
    public static void main(String[] args) { }
}
~~~

then compiling:

~~~bash
javac -g -d out Example.java
~~~

places the class at a path like:

~~~text
out/demo/verify/Example.class
~~~

Use the **fully qualified** name:

~~~bash
javap -v -p -c -l -classpath out demo.verify.Example
~~~

If `javap` reports **class not found**, check the package name, output directory, classpath, and class name first instead of concluding the compiler omitted local types.

### 16.3. Reading Classes Inside a JAR

With an archive artifact:

~~~bash
jar --create --file demo.jar -C out .
javap -c -l -p -classpath demo.jar VarJavapDemo
~~~

With a **multi-release JAR**, note that `javap` may by default read the **base entry** on the classpath rather than the versioned entry chosen by every runtime. `javap --multi-release <version>` is the modern option to specify the version in the appropriate context; when auditing multi-release artifacts, check which entry/version is being analyzed to avoid inspecting the wrong class.

For build-pipeline artifacts, always verify **the exact JAR and the exact classloader/dependency version**; `javap` shows **the specified class**, without guaranteeing a production process loads that same artifact if its runtime classpath/module path differs.

## 17. Comparing Bytecode: Does Using `var` Make an Application Faster?

There is no rule that "`var` is faster than explicit type declarations." `var` is a **source syntax / type inference** convenience.

Comparing:

~~~java
var number = 21;
var doubled = number * 2;
~~~

and:

~~~java
int number = 21;
int doubled = number * 2;
~~~

both can emit **identical bytecode** on current compilers. Therefore:

- Do not rely on `var` to optimize GC, allocations, or JIT.
- Do not interpret the absence of the word `var` in `javap` as the compiler skipping code.
- Do not benchmark `var` vs. `int` and attribute differences to runtime type inference: inference happens at compile time.
- Performance differences after refactoring come from **a genuinely different inferred static type**, different overload/boxing, or different algorithms, not from the `var` token itself.

This is another reason **reading exact bytecode** and **type signatures** helps verify whether a source edit changed semantics.

## 18. When `javap` Does Not Show the Types You Expect

| Situation | Possible Explanation | Resolution |
| --- | --- | --- |
| No `LocalVariableTable` found | Source compiled with defaults or `-g:none` | Recompile with `-g`/`-g:vars` if permitted |
| LVT exists, but `List<String>` is missing | Descriptor is erased | Inspect `LocalVariableTypeTable` if present |
| Only `I` is shown | JVM descriptor for `int` | Consult descriptor table |
| `aload` seen, object type unknown | Opcode handles generic reference category | Check LVT, call signatures, and source |
| `javap` cannot find class | Wrong `-cp`, package, module, or JAR | Verify output artifact path |
| Class-file major higher than runtime | Wrong build target | Use `javac --release` for target platform |
| Same local slot used by two variables | Compiler reused slot for non-overlapping lifetimes | Read `Start`/`Length`; don't infer from slot alone |
| Generic names missing in obfuscated build | Debug data stripped/rewritten | Analyze only remaining metadata |
| `-parameters` present, local names still missing | Flag applies only to formal parameters | Add `-g:vars` |
| `javap` reads wrong JAR version | Multi-release JAR has multiple class variants | Check `--multi-release`/artifact |
| Bytecode differs across compilers | Compiler code generation may vary | Compare semantics, descriptors, and output |
| `StackMapTable` present, LVT missing | Verification vs. debug metadata serve different roles | Not an error |
| Generic local type differs from your guess | Inference/target typing/erasure subtleties | Inspect compiler types and source context |

**Do not try to "recover" local names by guessing from opcodes** when conducting security reviews or strict verification. Missing metadata is a limitation of the artifact; obtain the source, a build with debug symbols, or appropriate analysis tools.

## 19. Practice Exercises and Answers

### Exercise 1 — Finding the Type of `var`

~~~java
var count = 100;
var name = "Ada";
~~~

**Question:** Which descriptors will LVT use if compiled with local debug data?

**Answer:** `count I`; `name Ljava/lang/String;`. Both are static types resolved by the compiler; there is no `var` descriptor.

### Exercise 2 — Checking Generics

~~~java
var names = java.util.List.of("A", "B");
~~~

**Question:** Why does LVT usually show only `Ljava/util/List;`?

**Answer:** JVM descriptors represent **erasure**. When compiled with `-g` and the compiler emits local generic info, LVTT can display `Ljava/util/List<Ljava/lang/String;>;`.

### Exercise 3 — Missing Local Variable Names

**Question:** `javap -c -l` shows `istore_1` bytecode, yet no `LocalVariableTable` appears. Does the program have no local variables?

**Answer:** No. The class file uses slots and instructions, but the compiler did not save local name/type metadata; recompile with `javac -g` to include that data.

### Exercise 4 — `-parameters` or `-g`?

**Question:** To see the name `result` in `int add(int left,int right) { var result=left+right; return result; }`, which flag is right?

**Answer:** `-g` or `-g:vars`. `-parameters` handles `left` and `right` as method-parameter metadata.

### Exercise 5 — Class-File Target

**Question:** Using JDK 24 to run `javac --release 10`, what major version does `javap -v` print?

**Answer:** **54**, as verified experimentally. Running without `--release` on JDK 24 typically produces target **68**, though defaults can depend on flags/compiler.

### Exercise 6 — Does `var` Have a Runtime Type?

**Question:** `var x = 10;` and `int x = 10;` both emit `istore`. Can `javap` prove the original source used `var`?

**Answer:** No. `var` is source syntax already resolved by the compiler; bytecode does not record "this variable was declared with `var`."

### Exercise 7 — Local Slots and Type Width

**Question:** A `long` variable starts at local index 2. How many slots does it use?

**Answer:** **Two**, slots 2 and 3, per the JVM local-variable model. Do not confuse slot counts with heap object counts.

### Exercise 8 — Understanding List Type

~~~java
var list = new java.util.ArrayList<>();
~~~

**Question:** Can you assume the type is `ArrayList<String>` just because a `String` is added later?

**Answer:** No. Without an explicit target type, generic inference can yield `ArrayList<Object>`; adding a `String` afterward **does not retroactively change the inferred static type**.

### Exercise 9 — Source vs. Runtime

**Question:** `var list = List.of("A")` infers `List<String>`. Does `list.getClass().getSimpleName()` guarantee returning `List<String>`?

**Answer:** No. `List<String>` is the static/generic type; the actual runtime class may be an internal implementation of `List.of`, and runtime class names do not contain type arguments like `String`.

### Exercise 10 — Distinguishing `Signature` and LVTT

**Question:** In `javap -v`, you see a `Signature` on a class field and a `LocalVariableTypeTable` inside a method. Are they the same attribute?

**Answer:** No. They operate at different **scopes**: generic field/method/class vs. local generic variables inside a `Code` attribute.

### Exercise 11 — Which Command Works Best?

**Question:** Which command displays bytecode, private members, debug locals, and class attributes at once?

**Answer:**

~~~bash
javap -v -p -c -l -classpath out VarJavapDemo
~~~

Provided the class file was compiled with local debug data if you want to see LVT/LVTT.

### Exercise 12 — Real Type Change

**Question:** If you refactor `List<String> a = List.of("x");` into `var a = new ArrayList<String>();`, is this purely a syntax change to `var`?

**Answer:** No. The static type changed from **`List<String>`** to **`ArrayList<String>`**, and the initializer expression changed as well. Such a refactor can alter overload resolution and application behavior. Do not attribute the entire change to `var`.

## 20. Checklist When Inspecting Class Files of a Java Build

- [ ] Verified **JDK version**, `javac -version`, `javap -version`.
- [ ] Selected `--release` matching target platform; verified the current compiler supports that target.
- [ ] Compiled with `-g` or `-g:vars` if local names/types are needed.
- [ ] Ran the program to verify behavior, recording stdout **matching the code**.
- [ ] Used `javap -v` to inspect **major version** and descriptors.
- [ ] Used `javap -c` to read opcodes for primitives/references.
- [ ] Used `javap -l` to check **`LocalVariableTable`** (when present).
- [ ] Read **`LocalVariableTypeTable`** when variables have generic types.
- [ ] Did not treat a field/method `Signature` as generic info for all locals.
- [ ] Did not confuse `MethodParameters`/`-parameters` with `-g:vars`.
- [ ] Distinguished **slot** and **bytecode range** from source variable lifetime; did not treat slots as RAM addresses.
- [ ] Noted explicitly if `-g:none` prevents determining local names/types.
- [ ] Confirmed inspecting the right classpath, package, and JAR/module.
- [ ] For multi-release JARs, checked the right versioned class entry.
- [ ] Did not infer from the class file whether the source used `var` or explicit types.
- [ ] Used source code and tests to verify semantics, since `javap` cannot replace unit/integration testing.

## 21. Quick Summary

| Question | Conclusion |
| --- | --- |
| Where does `var` come from? | **JEP 286, Java 10**, local-variable type inference |
| Is `var` a dynamic type? | **No**, the compiler infers a static type |
| Is there a `var` opcode? | **No**; opcodes reflect the JVM type determined |
| Want to see locals? | **`javac -g`** then **`javap -c -l -p`** |
| Want to see generic `List<String>`? | Check **`LocalVariableTypeTable`** if emitted |
| Does LVT retain full generics? | **No**; descriptors undergo erasure |
| Is `-parameters` enough for local names? | **No** |
| Does a missing LVT mean a broken class? | **No**; debug metadata is optional |
| Java 10 class-file major version? | **54** |
| Java 17 class-file major version? | **61** |
| Can bytecode tell whether source used `var`? | **Not reliably**; `var` and explicit typing can emit identical bytecode |
| Does `javap` replace tests? | **No**; it is a class-file inspection tool |

## 22. Official Documentation Sources

1. [OpenJDK — JEP 286: Local-Variable Type Inference (Java 10)](https://openjdk.org/jeps/286).
2. [dev.java — Using the var Type Identifier](https://dev.java/learn/language-basics/using-var/).
3. [Oracle Java SE 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html).
4. [Oracle JDK 25 — The javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `-g`, `-g:vars`, `-g:none`, `--release`, `-parameters`.
5. [Oracle JDK 25 — The javap Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html): `-c`, `-l`, `-v`, `-p`, `-s`, `-sysinfo`, `--multi-release`.
6. [Java Virtual Machine Specification SE 25 — Chapter 4, Class File Format](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html): especially §4.3 descriptors, §4.7.13 `LocalVariableTable`, §4.7.14 `LocalVariableTypeTable`, and related attributes.
7. [Java Virtual Machine Specification SE 25 — Chapter 6, Instruction Set](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-6.html): `iload`, `istore`, `aload`, `astore`.
8. [Oracle JDK 25 — Class-File API / LocalVariableTableAttribute](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/attribute/LocalVariableTableAttribute.html): how debug metadata is modeled in the modern Class-File API.
9. [OpenJDK — JEP 323: Local-Variable Syntax for Lambda Parameters (Java 11)](https://openjdk.org/jeps/323): separate milestone so lambda-parameter `var` is not misattributed to Java 10.

**Conclusion:** In Java 10+, `var` merely **shortens local variable declarations**; `javac` still determines static types and emits ordinary JVM bytecode. To see how the class file represents those types, **compile with local debug info**, run **`javap -v -c -l -p`**, and read **descriptors in `LocalVariableTable`** and **generic signatures in `LocalVariableTypeTable`**. Remember that this metadata is **optional**, and `javap` **cannot prove** the original source typed `var` instead of an explicit type.
