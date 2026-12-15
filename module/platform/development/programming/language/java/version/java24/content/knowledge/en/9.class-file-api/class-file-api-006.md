# Transforming Bytecode with ClassTransform, MethodTransform, and CodeTransform

> **Chapter:** Class-File API — **JAVA_VERSION_JAVA24**. This lesson guides you through reading a `.class` file into a model, transforming class/method/bytecode structures, writing a new file, and verifying the result using the three interfaces `ClassTransform`, `MethodTransform`, and `CodeTransform`. This provides a solid foundation for inspection, instrumentation, bytecode refactoring, code generation, and testing tools when upgrading JDKs.

**Update status:** The Class-File API (`java.lang.classfile`) became a **standard API in JDK 24 under JEP 484** and continues to be provided in subsequent JDKs. In JDK 22–23, earlier versions of the API were in preview; the code in this guide uses the **standardized Java 24+ API**, without needing `--enable-preview` or internal APIs like `jdk.internal.org.objectweb.asm`. Do not assume source code written against older preview APIs remains fully compatible with JDK 24.

## 1. Objectives and Use Cases

When building an instrumentation tool, you may need to transform already-compiled classes to **log method calls** without modifying the original source code. You might also strip test-only methods from a special build, or replace one API call with another sharing the same signature. Such changes act on **bytecode**, not the original Java source.

After this lesson, you will be able to:

1. Distinguish `ClassModel`/`ClassBuilder`, `MethodModel`/`MethodBuilder`, and `CodeModel`/`CodeBuilder`.
2. Use `ClassFile.parse`, `ClassFile.transformClass`, and `ClassFile.verify` in a complete workflow.
3. Write a `ClassTransform` to **keep, remove, or replace** elements at the class level.
4. Lift a `CodeTransform` from the bytecode instruction level to `MethodTransform` and `ClassTransform`, with conditional method selection.
5. Insert a logging call immediately before a `Math.abs(int)` instruction while preserving the original call.
6. Compose transforms using `andThen`; analyze risks involving operand stack, labels, stack-map frames, attributes, and runtime behavior.
7. Test the before/after `.class` files using `javap`, `ClassFile.verify`, and the JVM.

**Environment requirements:** JDK 24 or newer, terminal, UTF-8 editor. No frameworks outside the JDK are needed.

## 2. The Three-Level Model of the Class-File API

The Class-File API resides in `java.base` with the following packages:

- `java.lang.classfile`: `ClassFile`, models/builders/transforms at the class, method, and code levels;
- `java.lang.classfile.instruction`: elements representing bytecode such as `InvokeInstruction`, `FieldInstruction`, `LoadInstruction`;
- `java.lang.classfile.attribute`: class-file attributes;
- `java.lang.classfile.constantpool`: constant pool entries.

A class file has a nested structure:

~~~mermaid
flowchart TD
    A["ClassModel<br/>ClassElement"] --> B["FieldModel"]
    A --> C["MethodModel<br/>MethodElement"]
    A --> D["Class attributes"]
    C --> E["CodeModel<br/>CodeElement"]
    C --> F["Method attributes"]
    E --> G["Instructions<br/>labels / debug elements"]
    A -. "ClassTransform → ClassBuilder" .-> H["New .class file"]
    C -. "MethodTransform → MethodBuilder" .-> H
    E -. "CodeTransform → CodeBuilder" .-> H
~~~

| Level | Reading | Producing Output | Transform Interface | Elements Processed |
|---|---|---|---|---|
| Class | `ClassModel` | `ClassBuilder` | `ClassTransform` | `ClassElement` such as `MethodModel`, `FieldModel`, class attributes |
| Method | `MethodModel` | `MethodBuilder` | `MethodTransform` | `MethodElement` such as `CodeModel` and method attributes |
| Bytecode | `CodeModel` | `CodeBuilder` | `CodeTransform` | `CodeElement` such as invoke instructions, labels, branches, code metadata |

Models and elements are **immutable** descriptions of class-file components. The API may parse contents **lazily**: calling `ClassFile.parse(...)` does not necessarily read or expand all attributes and method bodies immediately. Model immutability does not imply all lazy-parsing accesses can be automatically shared safely across multiple threads; do not share an actively traversed model graph across threads without checking the API contract.

### Core Principle: The Builder Decides Which Elements Are Kept

The `XxxTransform` interface receives a **builder** and an **element**:

~~~java
ClassTransform passThrough = (builder, element) -> {
    builder.with(element);
};
~~~

- `builder.with(element)`: forwards the element to the resulting class file, preserving its modeled contents.
- Not calling `with` or any write method for the element: **drops that element**.
- Calling one or more methods on the builder: **replaces or adds elements**.
- On each transformation, the output is built from the elements written to the builder; neither `ClassModel` nor the original byte array is modified in place.

Do not think of `with(element)` as merely an inspection call: **omitting `with` in an `else` branch can drop code, fields, or vital attributes**.

## 3. Creating an Input Program to Test Transformation

Create a practice directory and create **`DemoTarget.java`**:

~~~java
public class DemoTarget {

    public static void main(String[] args) {
        System.out.println(Math.abs(-7));
    }

    // Never called in this example; will be removed in the new .class file.
    private static void debugUnused() {
        System.out.println("Debug only");
    }
}
~~~

The original program prints:

~~~text
7
~~~

Changes you will make:

1. Remove the `debugUnused()` method using **`ClassTransform`**.
2. Select only the `main(String[])` method for processing using **`MethodTransform`**.
3. Inside `main`'s code, detect `invokestatic java/lang/Math.abs(I)I` and insert `System.out.println("Calling Math.abs(int)")` immediately before that call using **`CodeTransform`**.
4. **Retain** the original `Math.abs` call, so the numeric output remains `7`.

The transformation is clearly scoped: this is an example of *instrumentation*, not replacing the entire implementation of `Math.abs`.

## 4. Reading a Class File: ClassFile and ClassModel

Standalone reading example:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class InspectClass {
    public static void main(String[] args) throws Exception {
        ClassFile api = ClassFile.of();
        ClassModel model = api.parse(Path.of("input/DemoTarget.class"));

        System.out.println("Class: "
                + model.thisClass().asInternalName());

        for (MethodModel method : model.methods()) {
            System.out.println("Method: "
                    + method.methodName().stringValue()
                    + method.methodTypeSymbol().descriptorString());
        }
    }
}
~~~

After compiling `DemoTarget.java` into the `input` directory, this snippet produces output like:

~~~text
Class: DemoTarget
Method: <init>()V
Method: main([Ljava/lang/String;)V
Method: debugUnused()V
~~~

The compiler also generates the default constructor `<init>`. Method descriptors are in JVM format: `([Ljava/lang/String;)V` means taking a `String` array and returning `void`; `()V` takes no parameters and returns `void`.

**Verification point:** `ClassFile.of().parse(Path)` returns a `ClassModel` for reading; `ClassFile.of().transformClass(ClassModel, ClassTransform)` creates a **new `byte[]` array**. All functions in `java.lang.classfile` are standard APIs in `java.base`, requiring no `--add-exports`.

## 5. ClassTransform: Intervening at the Class Level

First, create a transform that drops the method named `debugUnused`:

~~~java
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;

ClassTransform dropDebug = ClassTransform.dropping(element ->
        element instanceof MethodModel method
        && method.methodName().stringValue().equals("debugUnused")
);
~~~

`ClassTransform.dropping(Predicate<ClassElement>)` passes through every element **except** those for which the predicate is true. Here, `MethodModel` is also a `ClassElement`, so the entire `debugUnused` method along with its code and member attributes is excluded from the output class file.

Equivalent explicit lambda form:

~~~java
ClassTransform dropDebug = (builder, element) -> {
    if (element instanceof MethodModel method
            && method.methodName().stringValue().equals("debugUnused")) {
        return; // Do not emit element: drop the entire method.
    }

    builder.with(element); // Keep all other elements.
};
~~~

> **Note:** Dropping `debugUnused()` is safe within this learning program because nothing calls it. In real projects, a seemingly "unused" method might still be invoked via reflection, `MethodHandle`, frameworks, serialization, or code in another module. Do not apply name-based filters like `debug*` broadly without checking dependencies.

Key `ClassTransform` utilities:

| API | Meaning |
|---|---|
| `ClassTransform.ACCEPT_ALL` | Keeps all elements. |
| `ClassTransform.dropping(predicate)` | Drops class-level elements matching the condition. |
| `ClassTransform.transformingFields(fieldTransform)` | Applies a `FieldTransform` to fields. |
| `ClassTransform.transformingMethods(methodTransform)` | Applies a transform to methods. |
| `ClassTransform.transformingMethods(predicate, methodTransform)` | Applies only to selected methods. |
| `ClassTransform.transformingMethodBodies(predicate, codeTransform)` | Selects methods and directly transforms their code bodies. |
| `ClassTransform.andThen(next)` | Feeds output elements from the preceding transform into the next transform. |
| `ClassTransform.ofStateful(supplier)` | Supplies a fresh stateful transform for each traversal. |

## 6. CodeTransform: Inserting Instructions Before Math.abs(int)

A Java method compiles into a sequence of instructions. `Math.abs(-7)` appears in bytecode as an **`invokestatic`** to a method with:

- Owner: `java/lang/Math`;
- Name: `abs`;
- Descriptor: `(I)I` — takes `int`, returns `int`;
- Opcode: `INVOKESTATIC`.

You must check owner, name, descriptor, and opcode **simultaneously**. Checking only the name `abs` could accidentally match the `abs(long)` overload or a method on another class.

~~~java
import java.lang.classfile.CodeTransform;
import java.lang.classfile.Opcode;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;

ClassDesc math = ClassDesc.of("java.lang.Math");
ClassDesc system = ClassDesc.of("java.lang.System");
ClassDesc printStream = ClassDesc.of("java.io.PrintStream");

MethodTypeDesc absInt = MethodTypeDesc.ofDescriptor("(I)I");
MethodTypeDesc printlnString =
        MethodTypeDesc.ofDescriptor("(Ljava/lang/String;)V");

CodeTransform logAbs = (builder, element) -> {
    if (element instanceof InvokeInstruction invoke
            && invoke.opcode() == Opcode.INVOKESTATIC
            && invoke.owner().asSymbol().equals(math)
            && invoke.name().stringValue().equals("abs")
            && invoke.typeSymbol().equals(absInt)) {

        builder.getstatic(system, "out", printStream)
               .ldc("Calling Math.abs(int)")
               .invokevirtual(printStream, "println", printlnString);
    }

    builder.with(element); // Still keep the original Math.abs call.
};
~~~

**What do the inserted instructions do?**

~~~text
getstatic     java/lang/System.out : Ljava/io/PrintStream;
ldc           "Calling Math.abs(int)"
invokevirtual java/io/PrintStream.println : (Ljava/lang/String;)V
~~~

`System.out` is placed on the operand stack; `ldc` pushes the string; `println(String)` pops the two required values and returns nothing. Thus the stack returns to the state prior to the instrumentation snippet before executing the original `Math.abs(int)`. When inserting real instructions, you must still verify stack maps and control flow at the insertion site.

**Why must `builder.with(element)` be called outside the `if`?** The code only **adds** logging; it does not replace the `Math.abs` call. Omitting `with(element)` drops the original call, which can corrupt the operand stack and lead to invalid bytecode.

### When You Want to Replace an Instruction

A transform that **replaces** `Math.abs(int)` with `Math.absExact(int)` can be written as:

~~~java
CodeTransform strictAbs = (builder, element) -> {
    if (element instanceof InvokeInstruction invoke
            && invoke.opcode() == Opcode.INVOKESTATIC
            && invoke.owner().asSymbol().equals(math)
            && invoke.name().stringValue().equals("abs")
            && invoke.typeSymbol().equals(absInt)) {

        builder.invokestatic(math, "absExact", absInt, false);
    } else {
        builder.with(element);
    }
};
~~~

Here **`with` is not called for the old instruction**. Both `Math.abs(int)` and `Math.absExact(int)` take and return `int`, so the stack shape of the replaced instruction is equivalent. However, **the semantics are not identical**: `Math.abs(Integer.MIN_VALUE)` returns the same negative value due to overflow, whereas `Math.absExact(Integer.MIN_VALUE)` throws `ArithmeticException`. Replace only when business intent and tests accept this behavioral change. This is a standalone example and is not used in the main pipeline.

## 7. MethodTransform: Transforming the Code Body of Selected Methods

`CodeTransform` operates on `CodeElement`s inside a `CodeModel`, whereas `MethodTransform` operates on `MethodElement`s such as `CodeModel`, annotations, and method attributes. To inject logging **only into `main(String[])`**, lift the code transform to a method transform:

~~~java
import java.lang.classfile.MethodTransform;

MethodTransform instrumentMethod =
        MethodTransform.transformingCode(logAbs);
~~~

Then lift it further into a filtered class transform:

~~~java
import java.lang.classfile.ClassTransform;
import java.lang.constant.MethodTypeDesc;

MethodTypeDesc mainType =
        MethodTypeDesc.ofDescriptor("([Ljava/lang/String;)V");

ClassTransform instrumentMain = ClassTransform.transformingMethods(
        method -> method.methodName().stringValue().equals("main")
                && method.methodTypeSymbol().equals(mainType),
        instrumentMethod
);
~~~

Why check the `([Ljava/lang/String;)V` descriptor? A class can contain multiple overloads named `main`. Identifying **both the exact name and signature** ensures the tool transforms the exact target method, especially in projects with auto-generated bytecode.

A shorter equivalent form:

~~~java
ClassTransform instrumentMain = ClassTransform.transformingMethodBodies(
        method -> method.methodName().stringValue().equals("main")
                && method.methodTypeSymbol().equals(mainType),
        logAbs
);
~~~

Both approaches are standard Java 24+ API. However, the first form lets you clearly see the role of **`MethodTransform.transformingCode`** in the three-level chain.

### When Direct Control Over MethodElement Is Needed

You can write an identity method transform:

~~~java
MethodTransform unchanged = (builder, element) -> {
    builder.with(element);
};
~~~

Or apply conditional processing by `MethodElement` type, then continue calling `builder.with(element)` for attributes to retain. **Never drop the `CodeModel` of a concrete method** unless replacing it with a valid code body, as the class file may become invalid or unexecutable.

## 8. Composing ClassTransform, MethodTransform, and CodeTransform

The three levels can be combined into a single pipeline:

~~~mermaid
flowchart LR
    A["DemoTarget.class (input)"] --> B["ClassTransform<br/>dropDebug"]
    B --> C["ClassTransform<br/>transformingMethods"]
    C --> D["MethodTransform<br/>transformingCode"]
    D --> E["CodeTransform<br/>logAbs"]
    E --> F["ClassFile.transformClass"]
    F --> G["verify + write<br/>DemoTarget.class (output)"]
~~~

`ClassTransform.andThen(...)` runs transforms **as a chained stream**: elements output by the preceding transform become the input to the next transform. This is not two separate class-file writes.

~~~java
ClassTransform pipeline = dropDebug.andThen(instrumentMain);
byte[] transformed = ClassFile.of()
        .transformClass(classModel, pipeline);
~~~

In this order, `debugUnused` is dropped first, and the remaining `main` has its code transformed. If reversed, this specific example still produces a similar result because both transforms operate on disjoint methods; in more complex pipelines, **transform order can change the result**.

## 9. Complete Example from Reading to Writing the New File

Create **`BytecodeTransformer.java`**. This is the complete version containing imports, type descriptor constants, and logic from the previous sections:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodTransform;
import java.lang.classfile.MethodModel;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.Opcode;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class BytecodeTransformer {
    private static final ClassDesc MATH =
            ClassDesc.of("java.lang.Math");
    private static final ClassDesc SYSTEM =
            ClassDesc.of("java.lang.System");
    private static final ClassDesc PRINT_STREAM =
            ClassDesc.of("java.io.PrintStream");

    private static final MethodTypeDesc ABS_INT =
            MethodTypeDesc.ofDescriptor("(I)I");
    private static final MethodTypeDesc PRINTLN_STRING =
            MethodTypeDesc.ofDescriptor("(Ljava/lang/String;)V");
    private static final MethodTypeDesc MAIN =
            MethodTypeDesc.ofDescriptor("([Ljava/lang/String;)V");

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java BytecodeTransformer input.class output.class");
        }

        Path input = Path.of(args[0]);
        Path output = Path.of(args[1]);

        ClassFile api = ClassFile.of();
        ClassModel source = api.parse(Files.readAllBytes(input));

        // Level 1: drop the test-only method from the new class.
        ClassTransform dropDebug = ClassTransform.dropping(
                element -> element instanceof MethodModel method
                        && method.methodName().stringValue()
                                .equals("debugUnused")
        );

        // Level 3: match invokestatic Math.abs(int), insert log before the instruction.
        CodeTransform logAbs = (builder, element) -> {
            if (element instanceof InvokeInstruction invoke
                    && invoke.opcode() == Opcode.INVOKESTATIC
                    && invoke.owner().asSymbol().equals(MATH)
                    && invoke.name().stringValue().equals("abs")
                    && invoke.typeSymbol().equals(ABS_INT)) {
                builder.getstatic(SYSTEM, "out", PRINT_STREAM)
                       .ldc("Calling Math.abs(int)")
                       .invokevirtual(PRINT_STREAM, "println", PRINTLN_STRING);
            }
            builder.with(element);
        };

        // Level 2: lift CodeTransform to MethodTransform.
        MethodTransform instrumentCode =
                MethodTransform.transformingCode(logAbs);

        // Lift MethodTransform to ClassTransform; select only main(String[]).
        ClassTransform instrumentMain =
                ClassTransform.transformingMethods(
                        method -> method.methodName().stringValue()
                                    .equals("main")
                                && method.methodTypeSymbol().equals(MAIN),
                        instrumentCode
                );

        ClassTransform pipeline = dropDebug.andThen(instrumentMain);

        // Produce new byte[]; do not modify source file.
        byte[] result = api.transformClass(source, pipeline);

        List<VerifyError> errors = api.verify(result);
        if (!errors.isEmpty()) {
            throw new IllegalStateException(
                    "Bytecode verification failed: " + errors);
        }

        Path parent = output.toAbsolutePath().getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        Files.write(output, result);
        System.out.println("Wrote " + output);
    }
}
~~~

### How to Run

Create two directories `input` and `output` in the working directory, then run:

~~~shell
mkdir input
mkdir output
javac -d input DemoTarget.java
javac BytecodeTransformer.java
java BytecodeTransformer input/DemoTarget.class output/DemoTarget.class
~~~

Run the **original class** and the **transformed class** separately:

~~~shell
java -cp input DemoTarget
java -Xverify:all -cp output DemoTarget
~~~

Expected output of the original class:

~~~text
7
~~~

Expected output of the new class:

~~~text
Calling Math.abs(int)
7
~~~

The Java command running the class in `output` uses the **same name `DemoTarget`** with a different classpath. Thus there is no need to rename the class inside the bytecode. If you run `java -cp . DemoTarget` when another `DemoTarget.class` exists in the current directory, you might accidentally run the wrong version.

### Inspecting with javap

~~~shell
javap -p -classpath input DemoTarget
javap -p -classpath output DemoTarget
javap -c -p -classpath output DemoTarget
~~~

Expected observations:

- `input/DemoTarget.class` has the `debugUnused` method.
- `output/DemoTarget.class` **no longer** has the `debugUnused` method.
- The bytecode of `main` in the new version contains instructions loading `System.out` and the log string, calling `PrintStream.println(String)`, and still calling `Math.abs(int)`.
- The execution result is still `7`, preceded by one new log line.

`javap` reads bytecode for comparison; it does not replace runtime verification, nor does it guarantee all application execution paths are correct.

## 10. Three API Levels Usable Independently

Transforms can be applied directly from the corresponding builders; you do not always need to write all three levels.

| Goal | Common API |
|---|---|
| Transform an entire class file | `ClassFile.transformClass(model, classTransform)` |
| Transform a method when you have a `ClassBuilder` | `ClassBuilder.transformMethod(methodModel, methodTransform)` |
| Transform code when you have a `MethodBuilder` | `MethodBuilder.transformCode(codeModel, codeTransform)` |
| Select methods and transform their code bodies | `ClassTransform.transformingMethodBodies(predicate, codeTransform)` |
| Transform all methods with the same logic | `ClassTransform.transformingMethods(methodTransform)` |
| Compose multiple operations at the same level | `classTransform1.andThen(classTransform2)` or `codeTransform1.andThen(codeTransform2)` |

Example API skeletons:

~~~java
// Preserve a class file unchanged via a pass-through transform.
byte[] classCopy = ClassFile.of().transformClass(
        sourceModel, ClassTransform.ACCEPT_ALL
);
~~~

~~~java
// Inside a lambda that already received a ClassBuilder classBuilder:
classBuilder.transformMethod(methodModel, methodTransform);
~~~

~~~java
// Inside a lambda that already received a MethodBuilder methodBuilder:
methodBuilder.transformCode(codeModel, codeTransform);
~~~

The last two snippets only illustrate **statements inside an existing builder context**, not standalone programs. To build a complete program, refer to `BytecodeTransformer.java`.

## 11. Common Errors and Technical Risks

| Symptom | Cause | How to Handle |
|---|---|---|
| `package java.lang.classfile does not exist` | Using a JDK older than 24 or `javac` points to the wrong JDK | Check `java --version`/`javac --version`; use JDK 24+ for code using the standard API. |
| Using `ClassFile.transform(...)` from old examples gives a compiler error | Using a signature from a preview release or confusing with general builder APIs | Use `ClassFile.transformClass(ClassModel, ClassTransform)` in JDK 24+. |
| Methods or fields disappear after transform | Forgot `builder.with(element)` in the unhandled branch | Add pass-through calls for elements to keep; use `ACCEPT_ALL` when keeping everything. |
| `VerifyError` / `ClassFormatError` | Corrupting operand stack, invoke instruction, label, stack map, attribute, or descriptor | Check against the JVM Specification, `ClassFile.verify(...)`, `-Xverify:all`, and `javap -c -v`. |
| Log instruction inserted multiple times | Transform applied to multiple methods/calls, or transformer run repeatedly on already-instrumented classes | Restrict with predicates, check/mark instrumented status before re-running, test idempotency if required. |
| `NoSuchMethodError` | Removed a method still called from another class or changed name/descriptor incompatibly | Analyze dependencies, run cross-class tests, and roll back the output artifact. |
| Changes not visible at runtime | Classpath resolves an older `.class` first or wrong method transformed | Use explicit classpath paths, `javap -classpath output`, and compare outputs. |
| Renamed only the method and the JVM cannot find it | Changed name or descriptor without updating corresponding references | Plan updates for all call sites; method signature changes require binary compatibility checks. |
| Errors when processing classes from a newer JDK | Class file has a major version or element/attribute unsupported by the reading runtime | Use a sufficiently new JDK, check format, and handle unknown elements/attributes carefully. |
| Transformer compiles cleanly yet JVM rejects the new class | Build-time checks do not cover all load/link scenarios or cross-class interactions | Run integration tests on the real JVM with the application's classpath/module path. |

### 11.1. Labels, Branches, and Stack-Map Frames

At the bytecode level, even a small edit can affect **jump offsets**, exception tables, local variables, and stack-map frames. The Class-File API has mechanisms to help rebuild related structural info, but it cannot guarantee that an arbitrary transform is valid or semantically sound.

- If adding code before an instruction, ensure the **operand stack** returns to the expected state.
- If inserting/deleting branches, handle `Label`s, jump targets, and exception handler ranges accurately.
- Options `ClassFile.StackMapsOption`, `DeadCodeOption`, and `ShortJumpsOption` affect bytecode emission. Prefer defaults before customizing.
- Generating stack maps may require resolving class hierarchies; when writing agents or handling classes outside the system class loader, see `ClassHierarchyResolverOption` to supply an appropriate resolver.

`ClassFile.verify(byte[])` returns a list of detected `VerifyError`s. **An empty list does not mean the program is business-correct**, and does not replace tests on a real JVM.

### 11.2. Constant Pool, Attributes, and Debug Information

By default, the API may **share the constant pool from the input** to make small transformations more efficient. Thus, after dropping a method, some old constant-pool entries may still remain in the new class. That is not necessarily an error, but it matters if a tool requires normalizing, shrinking size, or stripping sensitive data from the constant pool.

- `ClassFile.ConstantPoolSharingOption` controls how the constant pool is shared.
- Unrecognized or custom attributes need to be evaluated via `AttributesProcessingOption` and `AttributeMapperOption`.
- `LineNumberTable`, local variables, and stack maps have specialized handling models; do not assume every attribute appears verbatim as a trivially removable `CodeElement`.
- If a tool aims to **erase every trace of a secret string**, simply dropping the method containing it is **not enough**: the string may remain in the constant pool, attributes, or other resources.

### 11.3. Choosing Compatibility Bounds and API Status

| JDK Version | Class-File API Status | Recommendation |
|---|---|---|
| JDK 22 | JEP 457 — preview | Historical reference only; do not use directly with Java 24 standard API examples without checking differences. |
| JDK 23 | JEP 466 — second preview | Preview API may differ in signatures and models. |
| **JDK 24** | **JEP 484 — standardized** | Minimum version to compile this lesson's examples directly. |
| JDK 25+ | Standard API continues to be provided | Check the Javadoc of the running version and test bytecode when upgrading. |

JDK 24 is a non-LTS release. When deploying real-world tools, prefer a currently maintained JDK matching the project lifecycle, while **pinning the generated class-file level** for the target runtime. Do not assume class files generated by a newer JDK can run on an older JVM. To use the API to transform code targeting an older JVM version, verify whether `ClassFileVersion`, instructions, and attributes are supported by that target version.

## 12. Exercises and Verification Checklist

1. **Preserve bytecode:** Replace the pipeline with `ClassTransform.ACCEPT_ALL`, compare methods, and re-run `DemoTarget`. The content is structurally/behaviorally equivalent even though the byte array need not be byte-for-byte identical in every case.
2. **Drop a method:** Use `ClassTransform.dropping` to remove `debugUnused` and prove the method is gone using `javap -p`.
3. **Flatten layers:** Write `ClassTransform.transformingMethodBodies(predicate, logAbs)` directly and compare with chaining via `MethodTransform.transformingCode`.
4. **Select by signature:** Add an overloaded `main()` or another method named `main`. Confirm only `main(String[])` is instrumented.
5. **Swap invoke instructions:** Try replacing `Math.abs(int)` with `Math.absExact(int)` in a test build. Test `-7` and `Integer.MIN_VALUE` to observe the behavioral difference.
6. **Guard against double instrumentation:** Build a check to see if the method already contains the log sequence, and instrument only when absent. Avoid transforming an already-transformed class repeatedly.
7. **Test failure case:** Deliberately omit `builder.with(element)` inside `CodeTransform` (only in a test environment) and observe `ClassFile.verify` or JVM errors. Then restore it.
8. **Inspect bytecode with javap:** Use `javap -c -v -p` on both input and output; distinguish owner names, descriptors, opcodes, and constant pool.
9. **Compatibility:** Describe a test plan for class files after upgrading the JDK or changing the compiler, covering `verify`, bytecode diff, smoke tests, and regression tests.
10. **Performance:** If processing many classes, measure parse/transform/write time, model reopen count, constant pool sharing overhead, and memory; do not assume the new API is automatically faster than every external bytecode library.

**Completion criterion:** You can explain how a `CodeTransform` is **lifted** to a `MethodTransform` and then a `ClassTransform`; run the example yourself, verify the method was removed, the log was inserted, the new class executes, and state the limits of the `verify` step.

## 13. Official References

1. OpenJDK, [JEP 484: Class-File API](https://openjdk.org/jeps/484) — standardization status in JDK 24, API goals, and read/write/transform design.
2. Oracle, [Class-File API — JDK 24 JVM Guide](https://docs.oracle.com/en/java/javase/24/vm/jvm-apis.html) — architecture of elements, models, builders, and transforms.
3. Oracle, [`java.lang.classfile` Package Summary — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html) — guide to traversing, transforming, lifting, and composing transforms; constant pool/attribute behavior.
4. Oracle, [`ClassFile` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — `parse`, `transformClass`, `verify`, and options.
5. Oracle, [`ClassTransform` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html) — `dropping`, `transformingMethods`, `transformingMethodBodies`, and `andThen`.
6. Oracle, [`MethodTransform` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/MethodTransform.html) — transforming `MethodElement` and `transformingCode`.
7. Oracle, [`CodeTransform` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeTransform.html) — transforming `CodeElement`.
8. Oracle, [`CodeBuilder` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html) — `getstatic`, `ldc`, `invokevirtual`, `invokestatic`, and stack discipline.
9. Oracle, [`ClassFile` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — reference for checking continued API support on newer JDKs.
