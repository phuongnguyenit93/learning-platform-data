# Relationship Between `var` and Statically Typed Bytecode (Java 10+)

## 1. The Core Answer

Starting in **Java 10 (JEP 286 — Local-Variable Type Inference)**, you can write:

~~~java
var count = 40;
~~~

instead of:

~~~java
int count = 40;
~~~

However, **`var` does not create a dynamically typed variable**. The `javac` compiler infers the type from the initializer expression **at compile time**; in the example above, `count`'s type is strictly `int`. When emitting bytecode, the compiler uses standard JVM instructions and type references, such as `istore`, `iload`, `iadd`, and type `I` in debug metadata. **There is no JVM data type named `var`** and no special "`var`" opcode dedicated to Local-Variable Type Inference.

This lesson belongs to **Compilation and Verification**, module **Java 10**. It focuses on the relationship between:
- Inferred types in source code;
- Compile-time static type checking;
- Bytecode instructions and type descriptors inside `.class` files;
- Debug info **`LocalVariableTable`** and **`LocalVariableTypeTable`**;
- JVM **bytecode verification** and generic erasure boundaries.

Content is presented for Java 10 and modern JDKs (JDK 17, 21, 25). Examples can be compiled with JDK 17+ using `--release 10` to observe Java 10-compatible bytecode without needing an outdated JDK 10 installation.

### What Will You Understand?

1. Why `var` is **compile-time type inference**, not dynamic typing like variables in JavaScript.
2. Why, once inferred, a local variable's type **does not change across subsequent assignments**.
3. Why bytecode instructions such as `istore`, `aload`, `invokevirtual`, and method descriptors remain statically typed.
4. Why `javap` never reveals a "runtime type `var`".
5. When `var` and an explicit declaration yield equivalent operational bytecode.
6. When **an inferred type is more specific than an explicit supertype**, changing overload resolution and call-site bytecode.
7. Generic type inference occurs before **type erasure**, while the JVM executes using erased types.
8. How the roles of the compiler and the bytecode verifier differ.
9. How to observe these details with `javac -g`, `javap -c`, `javap -v`, and `javap -s`.
10. Limitations of `var` and common compile-time errors.

**Upfront conclusion:** `var` shortens source code when the compiler can infer the type. **Java remains a statically typed language.** Neither bytecode nor the JVM has to "guess the type of `var` at runtime."

## 2. Visualizing the Flow from Source Code to JVM

~~~text
Java source
    │
    ├── var count = 40;
    ├── var name = "Lan";
    └── var total = count + 2;
    │
    ▼
javac: Parsing and type inference
    │
    ├── count : int
    ├── name  : String
    └── total : int
    │
    ▼
javac: Type checking / overload resolution
    │
    ├── Checks assignments, operators, method calls
    ├── Rejects incompatible types
    └── Selects overloads, inserts necessary conversions
    │
    ▼
Class file (.class)
    │
    ├── Bytecode instructions: iload, istore, iadd, aload, ...
    ├── Method/field descriptors: I, Ljava/lang/String;, ...
    ├── Constant pool and symbolic references
    └── Optional debug metadata: local variable types/names
    │
    ▼
JVM: Load → Verify → Link → Execute / JIT
    │
    ├── Verifier checks bytecode type safety
    ├── Interpreter/JIT executes instructions
    └── Runtime objects retain their actual runtime classes
~~~

Key observations:
- **`var` type inference belongs to the Java compiler**, not the bytecode verifier.
- **The verifier checks whether bytecode is type-safe**, without re-reading source syntax or inferring `var`.
- Local variables reside in frame **slots**; bytecode has instructions keyed to value categories.
- A runtime object has an actual class identity; that **does not make the local variable's declared type dynamic**.

**Two meanings of "type inference" must be kept separate:** JEP 286 is **Java source-level** type inference. The JVM Specification also refers to **type inference in legacy verification algorithms or frame analysis rules**; that refers to `.class` verification, **not Java 10's `var` feature**.

## 3. What Is `var` in the Java Language?

`var` is a **reserved type name**, not a general keyword. It appears in place of a type name in valid local variable declarations. The compiler uses the type of the **initializer** to determine a static type.

Examples:

~~~java
var number = 10;                         // int
var big = 10L;                           // long
var ready = true;                        // boolean
var title = "Java";                      // String
var value = Integer.valueOf(7);          // Integer
var items = new java.util.ArrayList<String>();
                                        // ArrayList<String>
~~~

Once determined:
- `number` is `int` throughout the local variable's scope.
- `title` has static type `String`, even if assigned another `String`.
- `value` has static type `Integer` and does not automatically widen to `Object` on reassignment.
- `items` has static type `ArrayList<String>`; the compiler checks `add` and `get` via generics.

Inference does not inspect later assignments. Example:

~~~java
var count = 5;    // int
count = 6;        // valid
// count = "six"; // compile error: String cannot be assigned to int
~~~

This is a hallmark of **static typing**. A variable's value can change, **its static type does not**.

### `var` Is Not Equivalent to `Object`

~~~java
var text = "hello";   // static type: String
Object general = "hello";
~~~

With `text`, the compiler allows calling `String` methods (such as `length()`). With `general`, the compiler sees only members defined on `Object` unless you cast or use another mechanism.

~~~java
System.out.println(text.length()); // valid
// general.length();               // error: Object has no length()
~~~

Both variables may hold a `String` object at runtime, yet **member access rules depend on static type** and differ accordingly.

## 4. From Java Types to Bytecode: Primitives and References

The JVM instruction set distinguishes value categories. Common instructions:

| Java Value | Source Example | Common Bytecode | Interpretation |
| --- | --- | --- | --- |
| `int` | `var x = 1;` | `istore`, `iload`, `iadd` | Integer arithmetic / local slots |
| `long` | `var x = 1L;` | `lstore`, `lload`, `ladd` | 64-bit long |
| `float` | `var x = 1.0f;` | `fstore`, `fload`, `fadd` | Float |
| `double` | `var x = 1.0;` | `dstore`, `dload`, `dadd` | Double |
| Reference | `var s = "hi";` | `astore`, `aload` | Store/load object reference |
| `boolean` | `var ok = true;` | Usually `i`-group instructions | Booleans use int-category VM operations |

This illustrates **instruction families**, with no guarantee that a compiler emits the exact same sequence for every Java line: compilers can perform constant folding, reorder evaluation, use compact opcodes, and select instructions depending on expressions.

For primitives `byte`, `short`, `char`, and `boolean`, the JVM lacks separate arithmetic/local-variable instructions for every source type; many operations share `int`-category instructions. **"Statically typed" does not imply a distinct opcode for every Java source type.**

### Common Type Descriptors

Inside a class file, **descriptors** encode types as strings:

| Java Type | Descriptor |
| --- | --- |
| `int` | `I` |
| `boolean` | `Z` |
| `byte` | `B` |
| `short` | `S` |
| `char` | `C` |
| `long` | `J` |
| `float` | `F` |
| `double` | `D` |
| `String` | `Ljava/lang/String;` |
| `Number` | `Ljava/lang/Number;` |
| `int[]` | `[I` |
| `String[]` | `[Ljava/lang/String;` |
| `void` (return type) | `V` |

In method descriptors:
- `(I)I` is a method taking `int` and returning `int`.
- `(Ljava/lang/String;)V` takes `String` and returns no value.
- `(Ljava/lang/Number;)V` and `(Ljava/lang/Integer;)V` are **two different descriptors**.

There is no `var` descriptor. It is resolved by the compiler **before** the `.class` file is generated.

## 5. When Are `var` and an Explicit Declaration Equivalent?

Two methods:

~~~java
static int withVar() {
    var count = 40;
    return count + 2;
}

static int withExplicit() {
    int count = 40;
    return count + 2;
}
~~~

In both:
- `count` has type `int`.
- `return` has type `int`.
- The compiler can generate semantically equivalent operations: push constant `40` onto stack, store in an `int` local slot, load it back, add `2`, return `int`.

A **typical** `javap -c` output for either method body:

~~~text
bipush        40
istore_0
iload_0
iconst_2
iadd
ireturn
~~~

**Offsets may differ in full output, and this snippet illustrates instruction sequence rather than a byte-for-byte guarantee across all compilers.** Differences in method names, line numbers, metadata, or optimizations can prevent **entire class files from being identical**, even when runtime operations of the two bodies are equivalent.

More precisely: **when the inferred static type matches the explicit type and other expressions/semantics remain identical**, using `var` introduces no "dynamic variable" mechanism in the JVM. Bytecode is emitted for values and calls already type-checked by the compiler.

## 6. When Does `var` Make the Static Type More Specific Than Another Declaration?

Do not interpret "`var` can replace an explicit type" as meaning **all explicit types behave identically**.

Example:

~~~java
Number wide = Integer.valueOf(7);
var precise = Integer.valueOf(7);
~~~

Static types:
- `wide`: `Number`, written explicitly by the programmer.
- `precise`: `Integer`, inferred by the compiler from `Integer.valueOf(7)`.

Suppose two overloads exist:

~~~java
static void choose(Number value)  { /* ... */ }
static void choose(Integer value) { /* ... */ }
~~~

When calling:

~~~java
choose(wide);    // compile-time picks choose(Number)
choose(precise); // compile-time picks choose(Integer)
~~~

**Why?** Java resolves overloads using **the static type of expressions at the call site**, without waiting until runtime to inspect the object's class.

Call-site bytecode can reference different method descriptors:

~~~text
choose:(Ljava/lang/Number;)V
choose:(Ljava/lang/Integer;)V
~~~

Thus, **replacing an explicit supertype declaration with `var` can change call-site bytecode** — because **the inferred type changed compile-time overload resolution**, not because `var` introduces dynamic dispatch.

### Separating Overload from Override

- **Overload:** the compiler selects the method signature from static types, e.g., `choose(Number)` vs. `choose(Integer)`.
- **Override / virtual dispatch:** for overridable instance methods, the JVM selects the implementation from the receiver's runtime class, yet **compile time still verifies and fixes the invoked method signature**.

`var` **does not alter** overriding rules. With `invokevirtual` or `invokeinterface`, runtime polymorphism works just as it did before Java 10.

## 7. Complete Java 17+ Program to Observe Results

Create **`VarStaticBytecodeDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class VarStaticBytecodeDemo {

    static int withVar() {
        var count = 40;
        return count + 2;
    }

    static int withExplicit() {
        int count = 40;
        return count + 2;
    }

    static void choose(Number value) {
        System.out.println("choose=Number");
    }

    static void choose(Integer value) {
        System.out.println("choose=Integer");
    }

    public static void main(String[] args) {
        System.out.println("withVar=" + withVar());
        System.out.println("withExplicit=" + withExplicit());

        Number wide = Integer.valueOf(7);
        var precise = Integer.valueOf(7);

        choose(wide);
        choose(precise);

        var names = new ArrayList<String>();
        names.add("Lan");

        List<String> general = new ArrayList<>();
        general.add("An");

        System.out.println(
                "names=" + names.get(0)
                + ", general=" + general.get(0));

        var flag = true;
        System.out.println("flag=" + flag);
    }
}
~~~

All syntax and APIs in this program existed in **Java 10**. On JDK 17+ if you wish to emit Java 10-compatible bytecode:

~~~bash
javac --release 10 -g VarStaticBytecodeDemo.java
java VarStaticBytecodeDemo
~~~

**Exact stdout:**

~~~text
withVar=42
withExplicit=42
choose=Number
choose=Integer
names=Lan, general=An
flag=true
~~~

**Explanation:**
1. `withVar` and `withExplicit` both add `int` values, returning `42`.
2. `choose(wide)` calls the `Number` overload, even though the held object is an `Integer`.
3. `choose(precise)` calls the `Integer` overload, because the compiler inferred `Integer` from the initializer.
4. `names` has static type `ArrayList<String>`; `general` has static type `List<String>`. Both hold `String` elements.
5. `flag` has static type `boolean`, not a dynamic runtime type.

**Why use `--release 10`?** When run on a JDK 17+ compiler supporting that target, `--release 10` checks Java 10 language rules/APIs and emits a Java 10-compatible class file. Java 10 class files use **major version 54**. Remember: this flag does not test all JDK 10 runtime behavior; it sets the compile target.

If you only care about compiling and running on JDK 17+, you can also run:

~~~bash
javac -g VarStaticBytecodeDemo.java
java VarStaticBytecodeDemo
~~~

With the second command, the **class-file version** follows the current compiler's default target, while `var` still means static type inference.

## 8. Using `javap` to Verify Bytecode

`javap` reads the structure of `.class` files; it **does not execute the program** to probe types. After compilation:

~~~bash
javap -c -p VarStaticBytecodeDemo
~~~

Options:
- `-c`: disassembles `Code` attributes into instructions.
- `-p`: shows all members, including private ones (convenient for completeness here).
- `-l`: displays line and local variable tables if present.
- `-s`: displays internal type signatures/descriptors.
- `-v`: displays detailed class-file attributes and constant pool.

Also try:

~~~bash
javap -c -l -p VarStaticBytecodeDemo
javap -s -p VarStaticBytecodeDemo
javap -v -p VarStaticBytecodeDemo
~~~

### Inspecting `withVar` and `withExplicit`

Locate the methods:

~~~text
static int withVar();
static int withExplicit();
~~~

You will see instructions along the lines of:

~~~text
bipush 40
istore_0
iload_0
iconst_2
iadd
ireturn
~~~

**Meaning:**
- `bipush 40`: pushes integer 40 onto operand stack.
- `istore_0`: stores `int` value into local slot 0.
- `iload_0`: loads from slot 0.
- `iconst_2`: pushes 2 onto operand stack.
- `iadd`: adds two `int` values.
- `ireturn`: returns an `int`.

In actual bytecode, `istore_0` carries neither the string `count` nor `var`; the **slot index** locates the value in the method frame. Only when debug info is present can `LocalVariableTable` link the slot, bytecode range, name `count`, and descriptor `I`.

### Inspecting Both Overloads

Locate the method references:

~~~text
choose:(Ljava/lang/Number;)V
choose:(Ljava/lang/Integer;)V
~~~

Inside `main`, the `invokestatic` calls for `choose` point to **these two distinct method descriptors**. This proves the compiler **chose the signatures at compile time**.

**There is no `var` opcode in the class file.** What the JVM sees are parameter/method descriptors, instruction constraints, operand stacks, and local slots.

### A `javap` Run Is Not a Benchmark

Do not infer from two methods having near-identical instructions that performance will always be equal in all scenarios. JIT, constant folding, inlining, runtime profiling, CPU, and workload all affect results. However, `var` itself **adds no mandatory runtime dynamic typing mechanism**.

## 9. `LocalVariableTable`: How Can Bytecode Types Be Seen?

When compiled with `-g`:

~~~bash
javac --release 10 -g VarStaticBytecodeDemo.java
~~~

the compiler can emit **optional debug attributes**, including `LocalVariableTable`.

Illustration of table layout (exact offsets/lengths depend on compiler output):

~~~text
LocalVariableTable:
  Start  Length  Slot  Name   Signature
      3       4     0 count  I
~~~

Here:
- **Start/Length:** range of instruction offsets where the local variable maps to the slot.
- **Slot:** local variable slot index.
- **Name:** source variable name `count`.
- **Signature** in `LocalVariableTable`'s display: the **JVM descriptor**, here `I` = `int`.

**This table does not store a `var` type for the JVM.** Retaining source variable names is debug metadata, not something that determines a dynamic type for local variables.

### What If Compiled Without Local Variable Info?

Try:

~~~bash
javac --release 10 -g:none VarStaticBytecodeDemo.java
javap -l -p VarStaticBytecodeDemo
java VarStaticBytecodeDemo
~~~

With `-g:none`, debug tables such as `LocalVariableTable` are omitted, yet the program **runs identically as before**.

This is critical proof:
- `LocalVariableTable` is **optional debug information**.
- The JVM does not need to read the source name `count` to execute `iload`/`istore`.
- The bytecode verifier obtains type information from **instructions, descriptors, and verification frames** per the JVMS, without relying on `LocalVariableTable` being present.

**Practice warning:** `javac -g:none` overwrites the `.class` file in the same location. To examine both variants side by side, compile into two separate output directories instead of overwriting the same class file.

## 10. `LocalVariableTypeTable` and Generic Erasure

Generic types are the easiest source of confusion. With:

~~~java
var names = new java.util.ArrayList<String>();
~~~

the compiler infers **`ArrayList<String>`**, not `ArrayList<Object>`. It checks:

~~~java
names.add("Lan");   // valid
// names.add(123);  // compile error: Integer cannot match String
~~~

At the JVM class-file level, the normal **erased** reference type is:

~~~text
Ljava/util/ArrayList;
~~~

In debug metadata, the compiler can record local generic information inside **`LocalVariableTypeTable`**:

~~~text
Ljava/util/ArrayList<Ljava/lang/String;>;
~~~

Attributes to distinguish:

| Attribute | Contents | Mandatory in Class File? |
| --- | --- | --- |
| `LocalVariableTable` | Slot, scope, name, and erased descriptor, e.g., `Ljava/util/ArrayList;` | **No** |
| `LocalVariableTypeTable` | Generic signature of a local using a parameterized type or type variable | **No** |
| `Signature` | Generic signature for class/member constructs defined by the JVM spec | Does not mean all generic locals are stored there |
| `StackMapTable` | Verification types/frame states at control-flow merge points per bytecode version | Not a "`var` names" table; may be absent in linear methods |

To view them:

~~~bash
javac --release 10 -g VarStaticBytecodeDemo.java
javap -v -p VarStaticBytecodeDemo
~~~

**Do not claim every compiler or every local variable will always have a `LocalVariableTypeTable`.** It depends on debug settings, generic types, and compiler behavior. When generic metadata is absent from the class file, the program still runs; the compiler already performed source-level checks.

### Why Are Java Generics Still Statically Typed Despite Erasure in Bytecode?

- **Compiler:** enforces that `ArrayList<String>` only adds/reads `String` per Java rules.
- **Class file / runtime:** most generic information is **erased** to raw reference types and inserted casts where needed.
- **JVM:** enforces safety of bytecode references and remaining type constraints; it does not re-check every `<String>` type argument as a reified runtime type parameter.

For example, calling `names.get(0)` can emit **`checkcast java/lang/String`** before using the value as a `String` when needed by usage, because after erasure `List.get` returns `Object`.

**Do not conclude generics are dynamic typing.** Generic constraints are largely enforced by the compiler at source level; that is static checking even though runtime generic type arguments are erased.

## 11. How Does `var` with Diamond `<>` Affect Type Inference?

Compare:

~~~java
java.util.List<String> strings =
        new java.util.ArrayList<>();

var objects = new java.util.ArrayList<>();
~~~

In the first declaration, the **target type** on the left provides context allowing diamond `<>` to infer `String`. The variable has static type **`List<String>`**.

In the second declaration, there is no explicit target type for the initializer in the same way. `new ArrayList<>()` typically infers **`ArrayList<Object>`**, and `objects` gets that static type.

Consequently:

~~~java
objects.add("Lan"); // valid
objects.add(123);   // valid because element type is Object
~~~

Whereas for `strings`:

~~~java
strings.add("Lan"); // valid
// strings.add(123); // compile error
~~~

**Conclusion:** `var` does not "lose types dynamically." It causes Java to apply type inference to the initializer **without an explicit declaration type acting as target** here. The final static type can differ from a declaration with target typing.

If you want `var` while keeping `String`, write:

~~~java
var strings2 = new java.util.ArrayList<String>();
~~~

Then the compiler infers **`ArrayList<String>`**.

### Does Bytecode Differ?

Between `ArrayList<String>` and `ArrayList<Object>`, both normally use **reference descriptor `Ljava/util/ArrayList;`** for the local and the same runtime class `java.util.ArrayList`. The generic difference mainly involves **compile-time constraints**, and can affect casts, method calls, or debug metadata where code uses those values.

Do not rely on a few identical instructions to conclude two declarations **have the same static generic type**.

## 12. `var`, Subtypes, Method Dispatch, and Reflection

### 12.1. Static Type Determines Which Members Can Be Called

~~~java
var list = new java.util.ArrayList<String>();
java.util.List<String> asInterface =
        new java.util.ArrayList<>();
~~~

- `list` has static type `ArrayList<String>`.
- `asInterface` has static type `List<String>`.

Therefore, the compiler allows `list.ensureCapacity(20)` but rejects `asInterface.ensureCapacity(20)` (because `List` does not declare that method).

Bytecode may use different **method references** for certain calls depending on the chosen static receiver/method. **`var` does not introduce a new dynamic dispatch mechanism.**

### 12.2. Runtime Type vs. Static Type

~~~java
Number number = Integer.valueOf(7);
~~~

- Static type of `number` is `Number`.
- Runtime class of the object can be `Integer`.
- Java still performs virtual method dispatch according to standard overriding rules.
- Overload signatures are selected at compile time.

`var` affects only how the compiler infers the initial static type; it does not change Java's polymorphism rules.

### 12.3. Java Reflection Does Not List Local Variables Like Fields

`Class.getDeclaredFields()` returns **fields**, not local variables inside method bodies. Local variable names and descriptors may exist in **optional debug attributes**, requiring bytecode tools or a debugger to read.

Therefore:
- There is no "`var` runtime object" for `Class` reflection to inspect.
- Not all source-level info about locals is preserved.
- A debugger can show local types using debug metadata and JVM state, which **is completely different from a dynamically typed language**.

## 13. What Does the Bytecode Verifier Check?

When loading/linking a class, the JVM performs **verification** per the JVMS. Its purpose is to verify that bytecode obeys value-type constraints, control flow, stack/local variable usage, and other safety requirements.

Examples of checks:
- `iadd` receives values suitable for integer arithmetic.
- `iload` and `istore` operate on local slots containing values of the appropriate kind.
- `aload` and `astore` operate on reference values accordingly.
- Method invocations match method descriptors and expected stack operands.
- Branches and exception handlers maintain valid stack/frame states.
- Modern class-file versions use **`StackMapTable`** and verification type states per JVMS rules.

**The verifier does not re-read source code to ask "was this variable declared with `var` or `int`?"** If a class file is valid, the verifier analyzes the constraints **expressed in the class file**.

### `StackMapTable` Is Not `LocalVariableTable`

- **LocalVariableTable:** debug metadata; may contain source variable names and descriptors. Can be stripped and the JVM still runs.
- **LocalVariableTypeTable:** metadata for generic signatures of locals. Also optional.
- **StackMapTable:** verification type-frame information at bytecode offsets per JVMS; used to verify control flow and operand/local types, and **contains no `var` keyword**.

A straight-line method with no branches may **not display an explicit `StackMapTable`** in `javap -v`; that does not mean the JVM skips type checking. Do not draw wrong conclusions from the absence of an attribute in a trivial method.

### Runtime Objects Still Have Real Types

The verifier enforces instruction-level type safety; when Java performs casts or array accesses, the JVM also enforces appropriate **runtime checks**. That has long been part of Java, **not a new cost introduced by `var`**.

## 14. Valid Constraints of `var` in Java 10

`var` can be used only where the compiler can infer the local variable type per language rules.

### Valid Forms

~~~java
var n = 10;  // local with initializer

for (var i = 0; i < 3; i++) {
    System.out.println(i);
}

for (var word : java.util.List.of("a", "b")) {
    System.out.println(word);
}

try (var reader = new java.io.StringReader("abc")) {
    System.out.println(reader.read());
}
~~~

These are **syntax snippets**, not a standalone program with class/main/imports. All shown constructs are valid in Java 10 inside an allowed method context.

### Invalid Forms

~~~java
// var x;              // missing initializer
// var x = null;       // cannot infer type from null literal
// var x = () -> 1;    // lambda needs an appropriate target type
// var x = String::new;// method reference needs a target type
// var x = {1, 2};     // bare array initializer cannot be inferred this way
// var first = 1, second = 2; // multiple variables cannot be declared this way
~~~

For lambdas:

~~~java
java.util.function.Supplier<Integer> supplier = () -> 1;
~~~

**`Supplier<Integer>`** provides the target functional interface. Without a target type, a lambda expression cannot tell the compiler what `var` type to infer for a local declaration.

### Fields and Method Parameters?

~~~java
class Example {
    // var field = 1; // invalid: var cannot be used for fields

    // void call(var x) {} // invalid: var cannot be used
                           // for ordinary method parameters
}
~~~

**Still-applicable update:** Java 11 extended `var` to **lambda parameters** under specific rules. This **does not make `var` dynamically typed** and **does not allow** `var` arbitrarily on fields or normal method parameters. This lesson focuses on Java 10 local-variable inference behavior.

### Do Not Use `var` to Hide Types Needed by Readers

Example:

~~~java
var result = process();
~~~

If `process()` does not make the return type obvious, the code can be harder to read:

~~~java
OrderSummary result = process();
~~~

Deciding whether to use `var` should be guided by **clarity of the type and intent from the initializer**, not trying to omit types everywhere.

## 15. Java 10 `var`: What Does Not Change at Runtime

| Characteristic | With Explicit Declaration | With `var` |
| --- | --- | --- |
| Type specification/inference | Programmer writes static type | Compiler infers static type from initializer |
| Assignment checking | Compile time | Compile time |
| Overload resolution | Static types at call site | Inferred static types at call site |
| Virtual dispatch on override | Based on runtime receiver type | Unchanged |
| Generic erasure | Yes | Unchanged |
| Bytecode verifier | Checks class file | Checks class file normally |
| Runtime reflection of locals | Not exposed like fields by Java Reflection | No special mechanism |
| `var` bytecode opcode | Does not exist | Does not exist |
| Variable changing Java static type at runtime | No | No |
| Optional local debug metadata | Depends on compiler flags | Same |

**Often-overlooked clarification:** You cannot claim "changing every declaration to `var` always keeps bytecode identical" because **the inferred type can differ from a previously written explicit type**, altering overload resolution, target typing, and inserted casts. Only when **the types and expressions are equivalent** is the difference confined mainly to source syntax.

## 16. Step-by-Step Verification Experiments

### Step A — Verify the Program Runs Correctly

~~~bash
javac --release 10 -g VarStaticBytecodeDemo.java
java VarStaticBytecodeDemo
~~~

Compare stdout with section 7. If `--release 10` errors, check your **JDK compiler**; some newer JDKs may retire very old `--release` targets. In that case, use an appropriate JDK build or compile with the modern JDK default to still verify `var` language behavior.

### Step B — Inspect Primitive Instructions

~~~bash
javap -c -p VarStaticBytecodeDemo
~~~

Locate `withVar` and `withExplicit`: both operate on `int`, with no `var` instruction.

### Step C — Inspect Overload Method Descriptors

~~~bash
javap -s -p VarStaticBytecodeDemo
javap -c -p VarStaticBytecodeDemo
~~~

Locate `choose:(Ljava/lang/Number;)V` and `choose:(Ljava/lang/Integer;)V`. The compiler resolved the call based on static type.

### Step D — View Local Debug Types

~~~bash
javap -v -p VarStaticBytecodeDemo
~~~

Look for `LocalVariableTable` with names like `count`, `wide`, `precise`, and descriptors like `I`, `Ljava/lang/Number;`, `Ljava/lang/Integer;`. For generic locals, look for `LocalVariableTypeTable` if emitted by the compiler.

### Step E — Strip Debug Info While Keeping Behavior

~~~bash
javac --release 10 -g:none VarStaticBytecodeDemo.java
javap -l -p VarStaticBytecodeDemo
java VarStaticBytecodeDemo
~~~

The program still produces the stdout from section 7 even without local-variable debug metadata. **The verifier does not need source variable names to validate bytecode.**

### Step F — Trigger a Compile Error to Prove Static Typing

In a separate test file:

~~~java
class IncompatibleVarAssignment {
    void run() {
        var count = 10;
        count = "ten"; // compile-time error
    }
}
~~~

With a compiler supporting `var`:

~~~bash
javac IncompatibleVarAssignment.java
~~~

This command is **expected to fail compilation**; exact wording depends on the JDK/compiler, yet the cause is **inability to assign `String` to `int`**. The JVM never runs the program, giving direct evidence that static type rules apply **before runtime**.

## 17. Pitfalls When Reading `javap`

**Pitfall 1 — Not seeing `var` in bytecode and thinking the compiler ignored types.**  
False: the compiler inferred and checked types, then emitted corresponding typed operations and references.

**Pitfall 2 — Not seeing `LocalVariableTable` and thinking the program "lost types."**  
False: this is an optional debug attribute, not required for execution or verification.

**Pitfall 3 — Thinking `LocalVariableTypeTable` means the JVM enforces full generics.**  
False: generic local signatures serve debug metadata; generic erasure still applies at runtime.

**Pitfall 4 — Thinking two bodies with similar instructions mean byte-for-byte identical `.class` files.**  
False: method names, constant-pool entries, line tables, or metadata can differ.

**Pitfall 5 — Thinking `Number x = Integer.valueOf(7)` behaves identically to `var x = Integer.valueOf(7)` at every call.**  
False: static types differ; overload selection can differ.

**Pitfall 6 — Thinking the JVM uses `var` to pick overloads by runtime class.**  
False: overload resolution is compile-time. Override dispatch is a separate mechanism.

**Pitfall 7 — Thinking a `var` variable can change type after assignment.**  
False: a local's static type never changes.

**Pitfall 8 — Thinking `var x = null` is valid because `null` is a reference.**  
False: the `null` literal provides no usable type for inference in that declaration.

**Pitfall 9 — Thinking `var` is equivalent to `Object`.**  
False: the compiler normally infers a more specific type.

**Pitfall 10 — Thinking `var x = new ArrayList<>()` surely holds `String` because you add `String` later.**  
False: inference does not inspect later assignments/adds to determine the initializer's type; it typically infers `ArrayList<Object>`.

**Pitfall 11 — Thinking default compilation on JDK 25 produces a Java 10 class file.**  
False: the default compile target normally matches the current JDK; pass `--release 10` if supported when targeting Java 10.

**Pitfall 12 — Thinking `StackMapTable` stores variable names and `var`.**  
False: `StackMapTable` stores verification type states, not local variable debug names.

**Pitfall 13 — Using a single `javap -c` output as a speed benchmark.**  
False: benchmark at runtime with JIT, realistic workloads, and real environments.

**Pitfall 14 — Thinking different `javap` output across compiler versions means `var` is no longer static.**  
False: compilers can vary bytecode generation; Java's static typing semantics stay unchanged.

## 18. Checklist for Verifying a `var` and Bytecode Lesson

1. Confirm source compiles under **Java 10+ language rules**.
2. Verify the initializer supplies enough type information for inference.
3. Determine the **inferred static type** of each local.
4. Compare with an explicit declaration: **same static type, or a different supertype/interface?**
5. Check which overload the compiler selects.
6. Inspect `javap -c` to see load/store, arithmetic, and invocations.
7. Inspect `javap -s` to verify method descriptors.
8. Use `javac -g` when needing local-variable debug metadata.
9. Distinguish `LocalVariableTable` from `LocalVariableTypeTable`.
10. Do not confuse generic signatures with runtime generic type enforcement.
11. Do not conflate optional debug metadata with bytecode verification requirements.
12. Test compile-time errors using an intentionally invalid example.
13. Verify stdout of the runnable program.
14. Do not claim class files are byte-identical solely from semantic equivalence.
15. Separate overload resolution from virtual method overriding.
16. Use `--release` to lock the target level when supported by the compiler.
17. Do not infer new runtime overhead merely because source uses `var`.
18. Keep code readable: use `var` when the initializer clearly communicates the type.

## 19. Self-Check Questions

**1. Does `var` introduce dynamic typing to Java?**  
No. The inferred type is determined at compile time and becomes the local variable's static type.

**2. What static type does `var n = 10;` have?**  
`int`.

**3. After `var n = 10;`, can you assign `n = "ten";`?**  
No. The compiler reports a type mismatch without needing the JVM to run it.

**4. Is there a `var` opcode in the JVM?**  
No. The JVM executes typed instructions such as `iload`, `istore`, `aload`, `astore`.

**5. Why does `Number x = Integer.valueOf(7)` differ from `var x = Integer.valueOf(7)`?**  
The first has static type `Number`, whereas the second infers `Integer`; overload resolution can differ.

**6. Is `LocalVariableTable` mandatory for the JVM to run?**  
No. It is an optional debug attribute.

**7. What kind of information does `LocalVariableTypeTable` store?**  
Generic signatures of local variables with parameterized/type-variable types, when emitted by the compiler.

**8. What is `StackMapTable` used for?**  
Providing verification type-frame info per the JVMS; it does not store the source `var` keyword.

**9. Why are Java generic types still static despite runtime erasure?**  
The compiler checks constraints at source level; runtime relies primarily on erased types and appropriate casts/checks.

**10. Does `var list = new ArrayList<>()` always infer `ArrayList<String>`?**  
No. Without context or constructor arguments, it typically infers `ArrayList<Object>`.

**11. Can `var` be used for fields or ordinary method parameters?**  
No. Java 11 has a separate mechanism for `var` in lambda parameters, which does not change this rule.

**12. What does `javap -c` show?**  
Disassembly of bytecode instructions from the class file.

**13. What does `javap -s` help inspect?**  
Descriptors/signatures of members such as method parameters and return types.

**14. Does `javac -g:none` make `var` dynamic?**  
No. It strips debug metadata; it does not alter Java's static typing.

**15. Does the JVM verifier infer `var` like `javac`?**  
No. It checks class-file instructions, frame states, and type constraints; it does not re-read source syntax.

**16. Do two methods using `var int` and `int` always produce byte-for-byte identical class files?**  
Cannot be guaranteed. We can only say runtime operations are normally equivalent when inferred types and expressions match.

**17. Can you compare Java 10 target bytecode using a newer JDK?**  
Yes, if `javac` supports `--release 10`; then inspect the class file and its `major version`.

**18. What is the best way to prove `var` does not change type upon assignment?**  
Create an example assigning an incompatible static type and observe the **compile error**, without waiting for runtime.

## 20. Summary

- **Java 10 / JEP 286** added `var` for local-variable type inference **without making Java dynamically typed**.
- A local's type is **inferred from its initializer at compile time**, then used to check assignments, member access, and overload resolution.
- In bytecode, the JVM uses **typed instructions, local slots, and method/field descriptors**; there is no runtime `var` instruction or `var` class-file type.
- `var` and an explicit type with the **same static type** normally yield equivalent bytecode operations; however, replacing an **explicit supertype** with a more specific inferred type can change overload call descriptors.
- **`LocalVariableTable`** and **`LocalVariableTypeTable`** are **optional debug metadata**; omitting them does not strip bytecode of type safety.
- **Generics** are checked at compile time; types like `ArrayList<String>` are typically erased to `ArrayList` at runtime, accompanied by casts and metadata.
- The **bytecode verifier** checks class-file consistency via instructions, descriptors, and verification frames, **without re-inferring source `var`**.
- Use `javac --release 10 -g`, `javap -c/-s/-v`, program stdout, and a compile-error case to verify directly.
- In production code, use `var` when the initializer makes the type obvious; when a static API type should stay fixed or abstract, an explicit type can be better.

**Official and Current Documentation:**
- [OpenJDK — JEP 286: Local-Variable Type Inference](https://openjdk.org/jeps/286).
- [OpenJDK Project Amber — Local Variable Type Inference FAQ](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-faq.md).
- [Oracle Java SE 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html).
- [Dev.java — Using the Var Type Identifier](https://dev.java/learn/language-basics/using-var/).
- [Oracle Java Virtual Machine Specification, Java SE 25 — Chapter 2: Types, Frames, Operand Stacks](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-2.html).
- [Oracle JVM Specification, Java SE 25 — Class File Descriptors, LocalVariableTable, LocalVariableTypeTable, StackMapTable, and Bytecode Verification](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html).
- [Oracle JVM Specification, Java SE 25 — JVM Instruction Set](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-6.html).
- [Oracle Java SE 25 — javac command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html).
- [Oracle Java SE 25 — javap command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html).
