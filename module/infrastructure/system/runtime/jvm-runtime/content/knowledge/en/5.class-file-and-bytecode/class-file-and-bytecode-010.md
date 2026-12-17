# Reading javap Output to Correlate Source Code with Runtime Behavior

When a Java program behaves differently from what we infer from source code, a useful step is inspecting the bytecode inside the `.class` file. The JDK's `javap` tool helps read class file structure, method signatures, the constant pool, and instructions emitted by the compiler. This enables tracing how the JVM performs a call, accesses a field, branches, handles exceptions, or initializes an object.

In the JVM runtime module, the skill of reading `javap` bridges source code and bytecode before diving into JIT, memory, and performance diagnostics. Keep in mind that `javap` displays bytecode inside the class file; it does not display native machine code that the JIT may generate while the application is running.

## 1. Creating an Inspectable Class File

Let us start with a small example:

~~~java
package com.example;

public class PriceCalculator {
    private static final int VAT_PERCENT = 10;
    private final int basePrice;

    public PriceCalculator(int basePrice) {
        this.basePrice = basePrice;
    }

    public int total() {
        return basePrice + basePrice * VAT_PERCENT / 100;
    }

    public static String label(int price) {
        return "price=" + price;
    }
}
~~~

Compile the source code with JDK 17 and retain debug info:

~~~shell
javac --release 17 -g -d build/classes src/com/example/PriceCalculator.java
~~~

- `--release 17` compiles against Java 17 APIs and compatibility level.
- `-g` requests emitting debug information such as source line numbers and local variables.
- `-d build/classes` places `.class` files in the output directory.

Then inspect the bytecode:

~~~shell
javap -classpath build/classes -c -p -l -s com.example.PriceCalculator
~~~

Option meanings:

| Option | Result |
|---|---|
| `-classpath` or `-cp` | Specifies where to locate classes for analysis |
| `-c` | Displays bytecode inside each method |
| `-p` or `-private` | Displays private members as well |
| `-l` | Displays line number and local variable info if stored in the class file |
| `-s` | Displays field and method descriptors |
| `-v` or `-verbose` | Displays detailed info such as class file version, constant pool, and attributes |

When you need to see the entire structure, you can run:

~~~shell
javap -classpath build/classes -c -p -v com.example.PriceCalculator
~~~

When you only need to read instruction flow, `-c -p` is usually easier to read. Increase detail level when you need to determine descriptors, the constant pool, exception tables, annotations, or metadata.

## 2. Recognizing the Structure of javap Output

A complete output typically contains the following sections:

1. Source filename recorded in metadata, if present.
2. Class, interface, or enum declaration along with modifiers.
3. Class file version.
4. Constant pool.
5. Fields and methods with descriptors.
6. Method `Code` content.
7. Additional attributes such as `LineNumberTable`, `LocalVariableTable`, `StackMapTable`, `BootstrapMethods`, or exception tables.

Condensed example:

~~~text
Compiled from "PriceCalculator.java"
public class com.example.PriceCalculator
  minor version: 0
  major version: 61

Constant pool:
   #1 = Methodref          #2.#3
   #2 = Class              #4
   #3 = NameAndType        #5:#6
   #4 = Utf8               java/lang/Object
   #5 = Utf8               <init>
   #6 = Utf8               ()V
   ...

private final int basePrice;
  descriptor: I
  flags: ACC_PRIVATE, ACC_FINAL

public int total();
  descriptor: ()I
  Code:
    stack=3, locals=1, args_size=1
       0: aload_0
       1: getfield      #7
       4: aload_0
       5: getfield      #7
       8: bipush        10
      10: imul
      11: bipush        100
      13: idiv
      14: iadd
      15: ireturn
~~~

This is a condensed illustrative output; constant pool indices, offsets, and comment formatting can vary across compilers and JDK versions. In actual analysis, use output from the exact `.class` file being deployed.

### 2.1. Class File Version

In `-v` output, the `major version` line indicates the class file version. For example:

| Major version | Corresponding Java Version |
|---:|---|
| 52 | Java 8 |
| 55 | Java 11 |
| 61 | Java 17 |
| 65 | Java 21 |

If the runtime does not support the class file version, the JVM can reject loading the class and report `UnsupportedClassVersionError`. This commonly happens when compiling with a newer JDK yet deploying onto an older runtime.

Do not check only the JDK version on the build machine. Check the bytecode version of the artifact and the actual runtime version on the target machine.

### 2.2. Constant Pool

The constant pool is a table of constants and references used by the class file. It can contain:

- Class, interface, field, and method names.
- String literals and numeric values.
- Field and method descriptors.
- Symbolic references to other fields, methods, or classes.
- Method handles, method types, and info supporting `invokedynamic`.

In disassembly, an instruction can reference the constant pool via an index such as `#7`. With `-v`, `javap` can annotate what that index points to. Comments like `Field basePrice:I` or `Method java/lang/Object."<init>":()V` connect the instruction to the referenced component.

The index `#7` is neither a memory address nor a source line number. It is an index into the constant pool of the current class file.

## 3. Reading Descriptors and Method Signatures

Java source uses readable type names like `int`, `String`, or `PriceCalculator`. Inside class files, types are represented by descriptors.

### 3.1. Basic Type Symbols

| Descriptor | Java Type |
|---|---|
| `Z` | `boolean` |
| `B` | `byte` |
| `C` | `char` |
| `S` | `short` |
| `I` | `int` |
| `J` | `long` |
| `F` | `float` |
| `D` | `double` |
| `V` | `void` |
| `Ljava/lang/String;` | `java.lang.String` |
| `[I` | `int[]` |
| `[Ljava/lang/String;` | `String[]` |

Object types are enclosed in `L...;`, with forward slashes replacing dots in package names. Each `[` denotes one array dimension.

### 3.2. Method Descriptors

A method descriptor has the form:

~~~text
(parameter-list)return-type
~~~

Example:

~~~java
int add(int left, int right)
~~~

has descriptor:

~~~text
(II)I
~~~

Method:

~~~java
String label(int price)
~~~

has descriptor:

~~~text
(I)Ljava/lang/String;
~~~

A constructor has no return type in Java source, yet its descriptor ends with `V`, for example:

~~~text
(I)V
~~~

When matching overloads, descriptors distinguish methods with the same name but different parameter type lists. A method name alone is insufficient to identify a call in bytecode.

## 4. Understanding the Code Attribute: stack, locals, and Instructions

Every method with bytecode normally contains a `Code` attribute. `javap -v` output can display:

~~~text
Code:
  stack=3, locals=1, args_size=1
     0: aload_0
     1: getfield #7
     4: ...
~~~

The first three values mean:

- **stack**: maximum depth of the operand stack required by the method.
- **locals**: number of slots in the local variable array.
- **args_size**: number of slots used for parameters per the method's representation, including `this` for instance methods.

The JVM is an operand-stack-based virtual machine. Instructions typically pop operands from the stack, perform operations, and push results back onto the stack.

### 4.1. Local Variable Slots

In instance methods, slot 0 normally holds the `this` reference. Subsequent parameters are placed in appropriate slots. In static methods there is no `this`, so the first parameter starts at slot 0.

Example:

~~~java
public int add(int left, int right) {
    return left + right;
}
~~~

For this instance method:

| Slot | Value |
|---:|---|
| 0 | `this` |
| 1 | `left` |
| 2 | `right` |

The `long` and `double` types occupy two slots in the local variable array and operand stack under the JVM model. Compilers can reuse local variable slots once a variable's live range ends.

### 4.2. Operand Stack

For the bytecode of `total()` in the example, the stack can be traced as follows. Each row describes the stack after the instruction completes; the rightmost item is the top of the stack.

| Instruction | Effect | Stack After Instruction |
|---|---|---|
| `aload_0` | Push `this` | `[this]` |
| `getfield basePrice` | Read field from object | `[basePrice]` |
| `aload_0` | Push `this` again | `[basePrice, this]` |
| `getfield basePrice` | Read field again | `[basePrice, basePrice]` |
| `bipush 10` | Push integer 10 | `[basePrice, basePrice, 10]` |
| `imul` | Multiply top two integers | `[basePrice, basePrice * 10]` |
| `bipush 100` | Push integer 100 | `[basePrice, basePrice * 10, 100]` |
| `idiv` | Integer division | `[basePrice, basePrice * 10 / 100]` |
| `iadd` | Add two integers | `[basePrice + tax-part]` |
| `ireturn` | Return int | Method stack ends |

Tracing the stack helps identify which values an instruction consumes, why a variable is loaded multiple times, and why operation ordering may differ from source-code appearance.

## 5. Reading Common Instructions

You do not need to memorize every opcode right away. Learn to recognize instruction groups commonly encountered when inspecting applications.

### 5.1. Loading and Storing Values

| Instruction | Meaning |
|---|---|
| `iload`, `iload_0` | Load an int local variable onto the stack |
| `lload`, `fload`, `dload` | Load a long, float, or double local variable |
| `aload` | Load an object or array reference |
| `istore`, `astore` | Store a value from the stack into a local slot |
| `ldc` | Load a constant from the constant pool |
| `bipush`, `sipush` | Push a small or medium integer constant onto the stack |

Narrow primitive types such as byte, short, char, and boolean are typically handled by integer instructions on the operand stack.

### 5.2. Arithmetic and Type Conversions

| Group | Examples | Meaning |
|---|---|---|
| Integer | `iadd`, `isub`, `imul`, `idiv` | Add, subtract, multiply, divide ints |
| Long | `ladd`, `lmul` | Long arithmetic |
| Floating-point | `fadd`, `ddiv` | Float/double arithmetic |
| Comparison | `if_icmpge`, `ifnull`, `if_acmpeq` | Compare integers or references |
| Type conversion | `i2l`, `l2i`, `i2d` | Numeric type conversion |
| Object creation | `new` | Create an uninitialized object on the stack |
| Array creation | `newarray`, `anewarray`, `multianewarray` | Create arrays |

When reading arithmetic, note Java's numeric rules. For instance, `idiv` performs integer division; fractional parts are truncated per Java integer division rules.

### 5.3. Field Access

| Instruction | Meaning |
|---|---|
| `getfield` | Read an instance field |
| `putfield` | Write an instance field |
| `getstatic` | Read a static field |
| `putstatic` | Write a static field |

Constructor example:

~~~java
public PriceCalculator(int basePrice) {
    this.basePrice = basePrice;
}
~~~

Bytecode typically looks like:

~~~text
0: aload_0
1: invokespecial #1  // Object.<init>
4: aload_0
5: iload_1
6: putfield      #7  // basePrice:I
9: return
~~~

- `aload_0` loads the `this` reference.
- `invokespecial` calls the superclass constructor.
- `iload_1` loads the `basePrice` parameter.
- `putfield` writes the value into the object's field.

Java constructors normally call a superclass constructor or another constructor in the same class via `invokespecial`. This distinguishes object initialization from mere memory allocation.

### 5.4. Method Calls

| Instruction | Typical Case |
|---|---|
| `invokestatic` | Call a static method |
| `invokevirtual` | Call an instance method via class dynamic dispatch |
| `invokeinterface` | Call a method via an interface |
| `invokespecial` | Call a constructor, private method, or special superclass call |
| `invokedynamic` | Call a call site dynamically linked via a bootstrap method |

Example:

~~~java
Math.max(10, 20);        // static method
calculator.total();     // instance method
service.execute();      // may be invokeinterface if service has an interface type
~~~

Do not deduce dispatch type solely from the method name. Inspect the opcode and symbolic reference in the constant pool. For `invokevirtual` or `invokeinterface`, the final implementation can be selected based on the receiver's actual type at runtime.

### 5.5. Branching and Loops

Constructs like `if`, `while`, `for`, and conditional operators are translated into comparison and jump instructions:

| Instruction | Meaning |
|---|---|
| `ifeq`, `ifne` | Branch if int equals 0 or differs from 0 |
| `iflt`, `ifge` | Branch on less than or greater than/equal to 0 |
| `if_icmplt`, `if_icmpge` | Compare two ints |
| `ifnull`, `ifnonnull` | Check for null reference |
| `goto` | Unconditional jump |
| `tableswitch` | Dispatch across a contiguous range of integer keys |
| `lookupswitch` | Dispatch across sparse keys |

Example:

~~~java
if (count > 0) {
    process(count);
} else {
    skip();
}
~~~

Bytecode may load `count`, compare with 0, and use a conditional jump to pick the branch. Offsets after opcodes indicate instruction positions within the method, not source line numbers.

## 6. Correlating Java Constructs with Bytecode

Source code is a human-friendly representation. The compiler can turn a construct into multiple instructions or generate additional methods and metadata.

### 6.1. Constant Variables and Inlined Values

In the example, `VAT_PERCENT` is a `static final int` initialized with a constant expression. The compiler can inline the value 10 directly into the bytecode of `total()`.

Consequently, the method uses:

~~~text
bipush 10
~~~

instead of reading the field via `getstatic`. This means reading a constant variable may produce no field access at runtime. If the constant's value is changed and only part of a module is recompiled, older client classes may continue holding the inlined value. When changing a public constant in a library, consider recompiling dependent clients.

Not every `final` field is a constant variable. Object fields, `Integer`, or `String` instances created with `new` do not satisfy Java's definition of a constant variable.

### 6.2. Lambdas and invokedynamic

Example:

~~~java
Runnable task = () -> System.out.println("work");
~~~

With modern Java compilers, lambdas are normally represented via `invokedynamic` and a bootstrap method, typically involving `LambdaMetafactory`. The compiler may generate a synthetic method holding the lambda body.

When running `javap -v`, look for:

- The `invokedynamic` instruction.
- `InvokeDynamic` entries in the constant pool.
- The `BootstrapMethods` attribute.
- Synthetic methods named like `lambda$...` if generated by the compiler.

Do not expect a separate class for every lambda. Representation is a compiler/runtime implementation detail and can vary across versions.

### 6.3. String Concatenation

Example:

~~~java
String message = "price=" + price;
~~~

Modern Java compilers can often use `invokedynamic` with bootstrap methods involving `StringConcatFactory`. Older compilers may emit chains of `StringBuilder` calls.

Therefore, if outputs from two JDKs differ, that does not necessarily mean the source code changed. Verify compiler versions and compilation flags before comparing bytecode.

### 6.4. Generics and Bridge Methods

Java generics typically undergo type erasure during compilation. Compilers can generate bridge methods to preserve polymorphism after generic types are erased.

Example:

~~~java
class Parent<T> {
    T get() {
        return null;
    }
}

class Child extends Parent<String> {
    @Override
    String get() {
        return "child";
    }
}
~~~

In `Child`'s class file, the compiler can emit an additional bridge method with a descriptor matching the erased return type. Use `javap -p -v` to look for flags such as `ACC_BRIDGE` and `ACC_SYNTHETIC`.

Synthetic methods do not necessarily appear in source code, yet they can appear in stack traces, reflection, or profilers.

### 6.5. try-catch and the Exception Table

Example:

~~~java
try {
    return readValue();
} catch (IOException e) {
    return fallback();
}
~~~

A method's bytecode can contain an exception table describing protected instruction regions, caught exception types, and handler locations. In `javap -v`, look for the `Exception table` section.

If a method has `finally`, the compiler must ensure cleanup runs on both normal exit paths and exception-throwing paths. Consequently, bytecode may duplicate certain cleanup instructions or use handler structures. Do not look for a single opcode named `finally`; it is a language construct represented by bytecode and exception handling.

With try-with-resources, bytecode also reflects `close()` calls and suppressed exception handling when both the try body and close throw errors.

### 6.6. synchronized

Example:

~~~java
synchronized (lock) {
    update();
}
~~~

The compiler normally emits `monitorenter` to acquire the monitor and `monitorexit` to release it. An exception handler is used to ensure the monitor is released when execution exits the synchronized region due to an exception.

For synchronized instance or static methods, synchronization is represented by method flags such as `ACC_SYNCHRONIZED`; `monitorenter`/`monitorexit` pairs do not necessarily appear in the method body.

## 7. Reading Metadata and Attributes for Additional Context

Beyond instructions, class files contain metadata critical for the JVM and diagnostic tools.

| Attribute or Metadata | What Is It Used For? |
|---|---|
| `SourceFile` | Source filename recorded by the compiler |
| `LineNumberTable` | Maps bytecode offsets to source lines |
| `LocalVariableTable` | Local variable names, descriptors, and scopes if debug info is present |
| `StackMapTable` | Frames supporting type checking and bytecode verification |
| `Exceptions` | List of exceptions declared in the method signature |
| `RuntimeVisibleAnnotations` | Annotations required at runtime |
| `Signature` | Generic signature supplementing erased type info |
| `BootstrapMethods` | Bootstrap data for dynamic call sites |
| `NestHost`, `NestMembers` | Nestmate metadata in modern Java |
| `Record` | Metadata for record classes |

Some metadata only exists if the compiler emits or preserves it. For instance, if compiled without local variable info, `javap -l` may not show variable names. That does not mean the JVM lacks local slots; it only means the class file does not store variable names and scopes in a debugger-readable way.

## 8. Workflow for Correlating Source Code with Runtime Behavior

When investigating a method, follow a repeatable sequence:

1. **Identify the right artifact:** locate the JAR file or classes directory actually used by the process.
2. **Confirm versions:** check build JDK, runtime JDK, and the class file's major version.
3. **Locate the right class:** use the full package name and exact classpath.
4. **Read the signature:** distinguish overloads by descriptor, modifiers, and return type.
5. **Follow instruction flow:** start at the method entry point and read loads/stores, operations, branches, and calls.
6. **Follow symbolic references:** use `-v` to decode the constant pool whenever referenced fields or methods are unclear.
7. **Check exceptions and metadata:** inspect the exception table, line numbers, stack maps, and synthetic methods.
8. **Cross-check runtime:** inspect class loaders, classpath, and agents if observed bytecode mismatches process behavior.

### 8.1. Commonly Used Commands

Read a class in a build directory:

~~~shell
javap -classpath build/classes -c -p com.example.PriceCalculator
~~~

Read a class inside a JAR:

~~~shell
javap -classpath service.jar -c -p com.example.ServiceMain
~~~

Display detailed descriptors and metadata:

~~~shell
javap -classpath service.jar -c -p -s -v com.example.ServiceMain
~~~

Read a specific class inside a dependent library:

~~~shell
javap -classpath "service.jar;lib/dependency.jar" -c -p com.example.DependencyType
~~~

The classpath separator depends on the operating system: semicolon on Windows and colon on Unix-like systems. If running in another shell, follow its quoting and separator rules.

If a JAR contains multiple class versions in a multi-release structure, select the right version to analyze. `javap` supports `--multi-release` on compatible JDKs. Example:

~~~shell
javap --multi-release 17 -classpath library.jar -c -p com.example.FastPath
~~~

This command requests inspecting the class variant matching the specified multi-release version, if the JAR provides that variant.

## 9. Limitations of javap When Investigating a Running Process

A very important point: `javap` analyzes class files it finds on the specified classpath or module path. It does not automatically know which class loader defined a class in a specific running process.

In applications with many libraries or plugins, multiple classes with the same name can exist in different JARs. Picking the wrong JAR still yields valid output, yet it will not describe the class used by the running process.

Additionally, classes can be modified upon loading by Java agents or instrumentation frameworks. Frameworks can dynamically generate classes, proxies, or new bytecode in memory without corresponding `.class` files easily found on the filesystem. In such cases, identify the class loader and instrumentation mechanism before drawing conclusions.

`javap -c` also does not show exact native machine code produced by the JIT. The JVM can compile a hot method into native code, inline calls, or optimize using runtime profiles. To analyze JIT behavior, combine runtime tools and data such as JFR, compilation logs, or appropriate profilers.

Therefore, use `javap` to answer: **which instructions and metadata does this class file describe?** To answer: **which version did the actual process load and execute?**, gather additional evidence from class loaders, launch commands, agents, and runtime observability tools.

## 10. Investigation Example: Why Is a Field Not Read at Runtime?

Suppose source code has:

~~~java
public class Limits {
    public static final int MAX_RETRIES = 3;

    public static int retriesFor(int failures) {
        return Math.min(failures, MAX_RETRIES);
    }
}
~~~

After compiling, run:

~~~shell
javap -c -p -v com.example.Limits
~~~

In `retriesFor`, you may see the value `3` pushed directly by a constant-pushing instruction and passed to `Math.min`. There is not necessarily a `getstatic MAX_RETRIES`.

Explanation:

1. `MAX_RETRIES` is a constant variable because it is a `final` field of primitive type initialized by a constant expression.
2. The compiler can inline the constant value into the method's bytecode.
3. The method does not need to read the field at runtime to obtain that value.
4. Therefore, when reading a constant variable, do not expect a static field access in bytecode.

If `MAX_RETRIES` is changed in a library without recompiling client classes that inlined the value, clients can continue using the old constant. When investigating, inspect bytecode of both the constant-declaring class and client classes using the constant.

## 11. Common Mistakes When Reading javap

| Misconception | Accurate Understanding |
|---|---|
| Bytecode offset is the Java line number | Offsets are instruction positions inside the method; use LineNumberTable to map back to source lines |
| `#7` is a memory address | It is an index into the class file's constant pool |
| Each Java line corresponds to one opcode | One source line can produce many instructions; compilers can also generate synthetic methods |
| Instruction order matches source verbatim | Compilers can choose different representations while preserving Java semantics |
| `javap -c` displays native code | It displays JVM bytecode inside the class file |
| Missing variable names means no variables exist | The class file might not store LocalVariableTable |
| A class name is unique across the entire application | Multiple class loaders can define classes with the same name as distinct runtime types |
| Identical bytecode guarantees identical performance | JIT, runtime profiles, CPU, and environment can produce different performance |

## 12. Summary

- Use `javap -c` to read bytecode, `-p` to inspect private members, `-l` to inspect debug info, and `-v` to read detailed class file structures.
- Read descriptors to determine exact parameter types, return types, and overloads.
- Trace local slots and the operand stack to understand how instructions consume and produce values.
- Use the constant pool to decode field, method, class, and dynamic call site references.
- Check the exception table, line numbers, and synthetic/bridge methods when source code does not fully explain output.
- Compilers can inline constant variables or transform lambdas, string concatenation, try-with-resources, and synchronized blocks into distinct bytecode constructs.
- Always verify the exact artifact and class loader; bytecode on disk is not necessarily the final bytecode loaded by the process.
- `javap` describes the class file, whereas the JIT and profilers provide visibility into native code execution at runtime.

When a stack trace, method call behavior, or field access fails to match inferences from source code, locate the exact class file and read the descriptors, constant pool, and instruction flow of the relevant method. Correlating code this way explains JVM-level behavior with concrete evidence rather than relying solely on Java source appearance.
