# Class-File API Exercise: Analyzing Methods and Verifying Transformed Bytecode

## 1. Objectives and Still-Applicable API Selection

This practice exercise belongs to the **Practice and Migration** chapter of module **JAVA_VERSION_JAVA22 — Learning features introduced in Java 22 that remain useful in modern Java**. You will build a tool that reads a `.class` file, inspects its methods, performs a scoped change on one arithmetic operation, and verifies the result before writing a new file.

The Class-File API was introduced as a preview feature in Java 22 under JEP 457. It became a standard API in JDK 24 under JEP 484. This exercise uses the standard API in `java.lang.classfile` on **JDK 24 or later**, while keeping a sample target class compilable for Java 22 to maintain alignment with the module scope. See [significant changes in JDK 22](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-22.html) and [significant changes in JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html).

There is no need to resurrect old preview signatures to learn these operations. The tool code requires no `--enable-preview`, `--add-exports`, or external bytecode libraries.

After this lesson, you should be able to:

- List method names, descriptors, access flags, presence of a method body, and opcodes.
- Select the exact target method when overloads exist.
- Use `ClassTransform` and `CodeTransform` to apply changes within an exact scope.
- Verify bytecode at the API level and test-load it with the JVM.
- Run behavioral checks to distinguish “valid bytecode” from “transformation matching requirements”.

The APIs and commands in this lesson are cross-referenced against current Java documentation as of **2026-11-25**. No pre-run outputs are assumed for the learner's machine.

## 2. Problem Statement

### 2.1. Input Class

Create `src/demo/Calculator.java`:

```java
package demo;

public final class Calculator {
    public Calculator() {
    }

    public static int adjust(int amount, int adjustment) {
        int result = amount + adjustment;
        if (result < 0) {
            return 0;
        }
        return result;
    }

    public static int adjust(int amount) {
        return amount + 1;
    }
}
```

This class has two methods named `adjust`. The two-parameter method includes a conditional branch so the exercise covers control flow rather than transforming a trivial constant-returning function.

### 2.2. Permitted Transformation

Only inside `adjust(int, int)`, replace addition with subtraction:

```text
Before: result = amount + adjustment
After:  result = amount - adjustment
```

Keep the clamping of negative results to zero intact. Do not modify the `adjust(int)` overload, the constructor, the class name, or method signatures.

This is an **intentional behavioral change** so bytecode effects can be observed. Functional equivalence with the original class is not the goal.

| Call | Original | Transformed |
|---|---:|---:|
| `adjust(10, 3)` | 13 | 7 |
| `adjust(2, 5)` | 7 | 0 |
| `adjust(-5, 2)` | 0 | 0 |
| `adjust(0, 0)` | 0 | 0 |
| `adjust(4)` | 5 | 5 |

For boundary values, follow standard Java `int` semantics. Addition or subtraction may overflow under 32-bit arithmetic; this exercise does not replace them with `Math.addExact` or `Math.subtractExact`.

### 2.3. Acceptance Conditions

The tool may emit a new file only when:

1. The input is validated and the exact target method is found.
2. The target method contains exactly one `IADD` as in the sample class.
3. After transformation, that exact position becomes `ISUB`.
4. The method set, descriptors, access flags, and presence of `Code` still match expectations.
5. `ClassFile.verify` reports zero errors on the output.
6. The JVM loads both versions and all behavioral checks pass.
7. The input file remains untouched and the output is written to a different path.

If the expected opcode is absent or the input class shape has changed, fail explicitly. Never silently emit a file that did not fulfill the requirement.

## 3. Core Concepts Needed

### 3.1. Method Name Alone Is Insufficient to Select the Target

In the sample class:

| Method | Name in Class File | Descriptor |
|---|---|---|
| Constructor | `<init>` | `()V` |
| `int adjust(int, int)` | `adjust` | `(II)I` |
| `int adjust(int)` | `adjust` | `(I)I` |

The descriptor encodes parameter types inside parentheses and the return type after `)`. `I` is `int`, `V` is `void`. For a known class, select the method by **name + descriptor** to avoid touching the wrong overload. Descriptor rules are specified in [JVMS, Section 4.3.3](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.3.3).

`MethodModel.methodTypeSymbol()` returns a `MethodTypeDesc`, which allows typed descriptor comparison rather than manual string concatenation. `MethodModel.code()` returns `Optional<CodeModel>` because abstract or native methods have no bytecode body. See [MethodModel](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/MethodModel.html).

### 3.2. Model, Builder, and Transform

Main processing pipeline:

```text
input byte[]
    |
    v
ClassModel --> inspect MethodModel and CodeModel
    |
    v
ClassTransform selects method body
    |
    v
CodeTransform replaces IADD with ISUB
    |
    v
output byte[]
    |
    +--> verify via API
    +--> check transformation scope
    +--> load and run behavioral checks via JVM
    |
    v
write new file
```

Models describe the input; transforms stream elements to a builder to produce output. Models are not mutated in place. For each element, a transform may keep, replace, or drop it.

In a custom transform, `builder.with(element)` forwards an element you intend to keep. Forgetting that branch can drop non-instruction elements such as labels or line-number metadata. See the [Class-File API transformation model](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html#transforming-classfiles).

### 3.3. Instructions Are Not All CodeElements

`CodeModel` contains an ordered sequence of `CodeElement` items. An element may be a JVM instruction or other metadata representing the method body.

When counting opcodes:

```java
for (CodeElement element : code) {
    if (element instanceof Instruction instruction) {
        System.out.println(instruction.opcode());
    }
}
```

Count only elements that are `Instruction`. Do not treat the total element count in `CodeModel` as the bytecode instruction count. See [CodeModel](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeModel.html) and [Instruction](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/Instruction.html).

## 4. Why Can Replacing IADD with ISUB Pass the Verifier?

Both instructions pop two `int` values from the operand stack and push one `int` value back:

```text
Before IADD or ISUB: ..., value1:int, value2:int
After IADD:          ..., (value1 + value2):int
After ISUB:          ..., (value1 - value2):int
```

Their effect on operand stack types and depth is identical, while the computed value differs. In the sample class, the next instruction stores the result into a local variable and subsequent branches still receive a valid `int`.

Therefore, the verifier can accept both versions. It does not know whether the business contract calls for addition or subtraction. Also note operand order: `ISUB` computes `value1 - value2`, without swapping the two values. See [IADD and ISUB semantics in JVMS](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-6.html#jvms-6.5.isub).

In this replacement, both opcodes have the same byte length and introduce no new labels. Even so, the tool delegates class file construction and derived data handling to the API instead of patching raw bytes matching the opcode value.

Raw byte search-and-replace is algorithmically unsafe: the same byte value can occur in operands, the constant pool, or attributes. The exercise requires identifying the instruction inside the exact target method.

## 5. Complete Reference Solution

Save as `src/lab/ClassFileLab.java`. The program takes two paths: the original `.class` file and the output `.class` file.

```java
package lab;

import static java.lang.constant.ConstantDescs.CD_int;

import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.Instruction;
import java.lang.classfile.MethodModel;
import java.lang.classfile.Opcode;
import java.lang.constant.MethodTypeDesc;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class ClassFileLab {
    private static final ClassFile CLASS_FILE = ClassFile.of();
    private static final String BINARY_NAME = "demo.Calculator";
    private static final MethodTypeDesc TARGET_TYPE =
            MethodTypeDesc.of(CD_int, CD_int, CD_int);

    public static void main(String[] args) throws Exception {
        require(args.length == 2,
                "Usage: ClassFileLab <input.class> <output.class>");

        Path input = Path.of(args[0]).toAbsolutePath().normalize();
        Path output = Path.of(args[1]).toAbsolutePath().normalize();
        require(!input.equals(output), "Input and output must differ");
        if (Files.exists(output)) {
            require(!Files.isSameFile(input, output),
                    "Input and output refer to the same file");
        }

        byte[] originalBytes = Files.readAllBytes(input);
        verifyOrThrow("before", originalBytes);
        ClassModel original = CLASS_FILE.parse(originalBytes);
        require(original.thisClass().asInternalName()
                        .equals("demo/Calculator"),
                "Expected demo/Calculator");
        report("BEFORE", original);

        List<MethodModel> targets = original.methods().stream()
                .filter(ClassFileLab::isTarget)
                .toList();
        require(targets.size() == 1,
                "Expected exactly one adjust(II)I");
        MethodModel target = targets.get(0);
        require(target.code().isPresent(), "Target has no code");
        long additions = opcodes(target).stream()
                .filter(op -> op == Opcode.IADD)
                .count();
        require(additions == 1, "Expected exactly one target IADD");

        CodeTransform addToSubtract = (builder, element) -> {
            if (element instanceof Instruction instruction
                    && instruction.opcode() == Opcode.IADD) {
                builder.isub();
            } else {
                builder.with(element);
            }
        };

        byte[] transformedBytes = CLASS_FILE.transformClass(
                original,
                ClassTransform.transformingMethodBodies(
                        ClassFileLab::isTarget, addToSubtract));

        verifyOrThrow("after", transformedBytes);
        ClassModel transformed = CLASS_FILE.parse(transformedBytes);
        checkScope(original, transformed);
        report("AFTER", transformed);
        checkBehavior(originalBytes, transformedBytes);

        Files.createDirectories(output.getParent());
        Files.write(output, transformedBytes);
        require(Arrays.equals(transformedBytes, Files.readAllBytes(output)),
                "Output readback differs");
        require(Arrays.equals(originalBytes, Files.readAllBytes(input)),
                "Input file was modified");
        System.out.println("PASS: wrote " + output);
    }

    private static boolean isTarget(MethodModel method) {
        return method.methodName().stringValue().equals("adjust")
                && method.methodTypeSymbol().equals(TARGET_TYPE);
    }

    private static String key(MethodModel method) {
        return method.methodName().stringValue()
                + method.methodTypeSymbol().descriptorString();
    }

    private static List<Opcode> opcodes(MethodModel method) {
        List<Opcode> result = new ArrayList<>();
        method.code().ifPresent(code -> {
            for (CodeElement element : code) {
                if (element instanceof Instruction instruction) {
                    result.add(instruction.opcode());
                }
            }
        });
        return List.copyOf(result);
    }

    private static void report(String stage, ClassModel model) {
        System.out.printf("%s class=%s version=%d.%d%n",
                stage, model.thisClass().asInternalName(),
                model.majorVersion(), model.minorVersion());

        for (MethodModel method : model.methods()) {
            List<Opcode> operations = opcodes(method);
            System.out.printf(
                    "  %s flags=%s code=%s instructions=%d%n",
                    key(method), method.flags().flags(),
                    method.code().isPresent(), operations.size());
            System.out.println("    " + operations);
        }
    }

    private static Map<String, MethodModel> index(ClassModel model) {
        Map<String, MethodModel> methods = new LinkedHashMap<>();
        for (MethodModel method : model.methods()) {
            require(methods.put(key(method), method) == null,
                    "Duplicate method key: " + key(method));
        }
        return methods;
    }

    private static void checkScope(
            ClassModel before, ClassModel after) {
        require(before.thisClass().asInternalName()
                        .equals(after.thisClass().asInternalName()),
                "Class name changed");
        require(before.majorVersion() == after.majorVersion()
                        && before.minorVersion() == after.minorVersion(),
                "Class file version changed");
        require(before.flags().flagsMask() == after.flags().flagsMask(),
                "Class access flags changed");

        Map<String, MethodModel> left = index(before);
        Map<String, MethodModel> right = index(after);
        require(left.keySet().equals(right.keySet()),
                "Method set or descriptors changed");

        for (Map.Entry<String, MethodModel> entry : left.entrySet()) {
            MethodModel oldMethod = entry.getValue();
            MethodModel newMethod = right.get(entry.getKey());
            require(oldMethod.flags().flagsMask()
                            == newMethod.flags().flagsMask(),
                    "Method flags changed: " + entry.getKey());
            require(oldMethod.code().isPresent()
                            == newMethod.code().isPresent(),
                    "Code presence changed: " + entry.getKey());

            List<Opcode> expected = new ArrayList<>(opcodes(oldMethod));
            if (isTarget(oldMethod)) {
                expected.replaceAll(op ->
                        op == Opcode.IADD ? Opcode.ISUB : op);
            }
            require(expected.equals(opcodes(newMethod)),
                    "Unexpected opcode sequence: " + entry.getKey());
        }
    }

    private static void verifyOrThrow(String stage, byte[] bytes) {
        List<VerifyError> errors = CLASS_FILE.verify(bytes);
        if (!errors.isEmpty()) {
            errors.forEach(error ->
                    System.err.println(stage + ": " + error));
            throw new IllegalStateException(
                    stage + ": verification errors=" + errors.size());
        }
        System.out.println(stage + ": API verification errors=0");
    }

    private static void checkBehavior(
            byte[] beforeBytes, byte[] afterBytes) throws Exception {
        Class<?> beforeClass = new ByteLoader().define(beforeBytes);
        Class<?> afterClass = new ByteLoader().define(afterBytes);
        require(beforeClass != afterClass,
                "Expected distinct class definitions");

        beforeClass.getDeclaredConstructor().newInstance();
        afterClass.getDeclaredConstructor().newInstance();
        Method oldPair = beforeClass.getMethod(
                "adjust", int.class, int.class);
        Method newPair = afterClass.getMethod(
                "adjust", int.class, int.class);

        int[][] cases = {
                {10, 3}, {2, 5}, {-5, 2}, {0, 0},
                {Integer.MAX_VALUE, 1}, {Integer.MIN_VALUE, 1}
        };
        for (int[] test : cases) {
            int amount = test[0];
            int adjustment = test[1];
            int actualBefore = (int) oldPair.invoke(
                    null, amount, adjustment);
            int actualAfter = (int) newPair.invoke(
                    null, amount, adjustment);
            require(actualBefore == Math.max(0, amount + adjustment),
                    "Original behavior mismatch");
            require(actualAfter == Math.max(0, amount - adjustment),
                    "Transformed behavior mismatch");
        }

        Method oldSingle = beforeClass.getMethod("adjust", int.class);
        Method newSingle = afterClass.getMethod("adjust", int.class);
        for (int amount : new int[]{-1, 0, 4, Integer.MAX_VALUE}) {
            require((int) oldSingle.invoke(null, amount) == amount + 1,
                    "Original overload mismatch");
            require((int) newSingle.invoke(null, amount) == amount + 1,
                    "Untargeted overload changed");
        }
        System.out.println("JVM loading and behavior checks passed");
    }

    private static final class ByteLoader extends ClassLoader {
        ByteLoader() {
            super(ClassFileLab.class.getClassLoader());
        }

        Class<?> define(byte[] bytes) {
            Class<?> type = defineClass(
                    BINARY_NAME, bytes, 0, bytes.length);
            resolveClass(type);
            return type;
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
```

### 5.1. Scope of the Transform

`ClassTransform.transformingMethodBodies(predicate, transform)` applies the transformation to bodies of methods matching the predicate and forwards all other elements unchanged. The lambda `addToSubtract` does not choose the method; the `isTarget` predicate does.

`builder.isub()` emits the replacement instruction. The `else` branch forwards every remaining element. See [ClassTransform](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html) and [CodeBuilder.isub](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html#isub()).

### 5.2. What Does the Method Report Prove?

The report shows method names, descriptors, flags, whether a bytecode body exists, instruction counts, and opcode sequences. Across both overloads, the sample input contains two `IADD` instructions; only the `IADD` inside `adjust(II)I` is replaced.

`checkScope` compares the method set, access flags, body presence, and opcode sequences. This is a scope check tailored to the small transformation in this lesson. It is not a full comparison of every operand, constant pool entry, annotation, or custom attribute.

Therefore, `checkScope` alone cannot declare any two arbitrary class files equivalent. When extending a transformer, expand the checks to cover whatever data could be affected.

## 6. Compiling and Running the Exercise

### 6.1. Directory Layout

In a dedicated practice directory, place the two source files as follows:

```text
classfile-lab/
  src/
    demo/
      Calculator.java
    lab/
      ClassFileLab.java
  out/
    original/
    tool/
    transformed/
```

Run `java -version` and `javac -version` to check your toolset. The example below uses JDK 24 or later supporting the `--release` values in the commands.

From `classfile-lab`:

```powershell
New-Item -ItemType Directory -Force -Path out/original, out/tool | Out-Null

javac --release 22 -g -encoding UTF-8 -d out/original src/demo/Calculator.java
javac --release 24 -g -encoding UTF-8 -d out/tool src/lab/ClassFileLab.java

java -cp out/tool lab.ClassFileLab out/original/demo/Calculator.class out/transformed/demo/Calculator.class
```

The two `--release` values serve different purposes:

- `--release 22` produces an input class compatible with Java 22 because `Calculator` uses only ordinary syntax and APIs.
- `--release 24` compiles the tool against the standard API introduced in Java 24.
- The JVM running the tool must be JDK 24 or later. Reading a Java 22 input class does not make the tool backward-compatible with a Java 22 runtime.

`--release` controls the language level, class file target, and allowed platform APIs at compile time. It does not backport new APIs to older JDKs. See [javac options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html).

Do not add `out/original` or `out/transformed` to the classpath when running the tool. `ByteLoader` takes the byte arrays directly, so it does not look up `demo.Calculator` on the classpath.

### 6.2. Expected Output to Observe

The program should print:

```text
before: API verification errors=0
BEFORE class=demo/Calculator version=...
  <init>()V ...
  adjust(II)I ...
  adjust(I)I ...
after: API verification errors=0
AFTER class=demo/Calculator version=...
  ...
JVM loading and behavior checks passed
PASS: wrote ...
```

This illustrates the expected output shape, not a captured execution log. Exact instruction counts, flag formatting, and full paths depend on the compiled file and environment.

In the post-transformation report:

- `adjust(II)I` has `ISUB` where `IADD` stood previously.
- `adjust(I)I` still has `IADD`.
- Method names, descriptors, and access flags remain unchanged.
- The constructor is preserved and remains invocable.

If the expected `IADD` does not appear exactly once, the tool halts at the precondition check. This usually means you passed a different class, modified the source, or fed an already-transformed output back as input.

### 6.3. Cross-Checking with javap

Run:

```powershell
javap -p -s -c -v out/original/demo/Calculator.class
javap -p -s -c -v out/transformed/demo/Calculator.class
```

Options to inspect details:

| Option | Information |
|---|---|
| `-p` | All members |
| `-s` | Internal descriptors |
| `-c` | Bytecode disassembly |
| `-v` | Verbose details such as version, stack, locals, and attributes |

See [javap documentation](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html).

Locate the `(II)I` descriptor block before searching for `iadd` or `isub`. Searching the entire output and still seeing an `iadd` does not mean the transformation failed: the single-parameter overload must keep addition.

Do not rely on the output byte array differing from the input byte array as sufficient evidence. The builder may emit different constant pool layouts or metadata without matching the business requirement. In this lesson, the primary evidence is the scoped opcode change plus behavioral verification.

## 7. Layered Verification After Transformation

### 7.1. Parsing Is Not Verifying

`ClassFile.parse` creates a model to inspect a class file. Parsing is lazy: errors may surface only when traversing deeper structures rather than during the `parse` call itself.

Therefore, the statement below is not complete bytecode verification:

```java
ClassModel model = ClassFile.of().parse(bytes);
```

`ClassFile.verify(bytes)` returns a list of `VerifyError`; an empty list means the verifier found no verification errors. If malformed input causes parsing or model traversal to throw an exception, that is still a failure to report. Never turn an exception into an empty list and report success. See [ClassFile.parse and verify](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html).

`verifyOrThrow` prints each diagnostic and stops before writing the file when the list is non-empty. The element type here is `java.lang.VerifyError`.

### 7.2. The Verifier Checks Validity, Not Intent

| Verification Layer | Question Answered | Limitation |
|---|---|---|
| Reading and traversing the model | Can the structures needed for analysis be read? | Does not prove all bytecode flows are valid |
| `ClassFile.verify` | Are any class file verification errors detected? | Unaware of business requirements |
| Scope checking | Were the expected method and opcode changed? | Covers only the invariants explicitly written |
| Loading, linking, and invoking via JVM | Does the class definition work in the test environment? | A single run does not cover every scenario |
| Behavioral testing | Do chosen examples and boundary cases satisfy the contract? | Does not prove correctness for all possible inputs |

For instance, if you accidentally flip both overloads from addition to subtraction, `ClassFile.verify` can still return an empty list. Only `checkScope` and checking `adjust(4) == 5` catch the out-of-scope edit.

Conversely, if you perform no transformation and merely copy the original class, the verifier will not object either. Checking the opcode sequence and expecting `adjust(10, 3) == 7` catches that error.

Type-checking and control-flow verification rules are specified in [JVMS, Section 4.10](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html#jvms-4.10).

### 7.3. Why Two Class Loaders Are Needed

Both the original and transformed classes share the binary name `demo.Calculator`. To compare them inside the same JVM, the program defines each version using a fresh `ByteLoader`.

In the JVM, class identity is determined by name plus defining class loader. Two definitions with the same name but different loaders are distinct types. Do not define both in the same loader, and do not call `Class.forName("demo.Calculator")` expecting it to select the right byte array. See [JVMS on class creation and loading](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-5.html#jvms-5.3).

`ByteLoader.define` invokes `defineClass` directly on the byte array and then `resolveClass`. The program then locates the constructor and methods and invokes them. Thus, testing does not stop at merely obtaining a `Class<?>` object. See [ClassLoader.defineClass and resolveClass](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ClassLoader.html).

The exercise uses public static methods taking and returning `int`, allowing results to be compared without passing `Calculator` instances across loader boundaries.

If you extend to custom types, never cast an instance created from the first loader to the same-named class from the second loader. They are two separate types.

## 8. Negative Control Case: Intentionally Producing Broken Bytecode

A verification exercise should include at least one case that the pipeline must reject.

### 8.1. Dropping a Value from the Operand Stack

Try replacing `IADD` handling with:

```java
builder.iadd();
builder.pop();
```

After `IADD`, there is one `int` result on the stack. `POP` discards that result. In the sample class, the next instruction expects to store a value into a local variable, yet the stack is empty:

```text
iload_0       stack: [amount]
iload_1       stack: [amount, adjustment]
iadd          stack: [result]
pop           stack: []
istore_2      needs an int to pop --> error
```

This is a data-flow structural error, unlike choosing addition vs. subtraction. The edit may still emit instruction-shaped bytes, yet the sequence is invalid to execute.

### 8.2. Negative Verification Snippet

You can add the method below to `ClassFileLab` and call `demonstrateInvalidTransformation(original)` after behavioral checks, before writing the valid output:

```java
private static void demonstrateInvalidTransformation(
        ClassModel source) {
    ClassFile strict = ClassFile.of(
            ClassFile.StackMapsOption.GENERATE_STACK_MAPS);

    CodeTransform broken = (builder, element) -> {
        if (element instanceof Instruction instruction
                && instruction.opcode() == Opcode.IADD) {
            builder.iadd();
            builder.pop();
        } else {
            builder.with(element);
        }
    };

    byte[] invalidBytes;
    try {
        invalidBytes = strict.transformClass(
                source,
                ClassTransform.transformingMethodBodies(
                        ClassFileLab::isTarget, broken));
    } catch (IllegalArgumentException failure) {
        System.out.println(
                "Negative case rejected during build: " + failure);
        return;
    }

    List<VerifyError> errors = strict.verify(invalidBytes);
    if (errors.isEmpty()) {
        throw new IllegalStateException(
                "Broken bytecode was unexpectedly accepted by verify");
    }
    System.out.println("Negative case rejected during verification");
    errors.forEach(System.out::println);
}
```

The negative control case may be rejected during stack-map generation or reported during verification if bytes are produced. It is not required that a broken `byte[]` always be emitted before calling the verifier.

When documenting results, record the **actual stage and message**. If you encounter a missing dependency or class file version error, fix the environment issue first; do not count that error as proof of catching stack underflow.

Stack-map generation options and code-generation failures are documented in [ClassFile.StackMapsOption](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html).

### 8.3. Semantically Wrong Yet Structurally Valid Case

Try removing the predicate and applying the transform to all method bodies:

```java
ClassTransform.transformingMethodBodies(addToSubtract)
```

Then the `adjust(I)I` overload may also be changed. Predict:

- Will the verifier detect this violation of requirements?
- Where does `checkScope` stop?
- If `checkScope` is removed, which overload check fails?

This case shows why a pipeline needs both bytecode verification and requirement validation. Do not treat all failures as the same kind of error.

## 9. Stack Maps, Labels, and Class Dependencies When Extending

### 9.1. Preserving Untransformed Elements

Every label, line-number entry, and other unmodified element must pass through `builder.with(element)`. Forwarding only `Instruction` instances and dropping other elements can corrupt branch targets or code-region metadata.

The reference solution does not manually recompute jump offsets or rewrite `max_stack` and `StackMapTable`. Stack maps are derived data that the builder can regenerate or reuse when compatible.

Distinguish two responsibilities:

- Preserving the model elements needed to accurately describe the method body.
- Letting the API manage derived data according to selected options.

That does not guarantee every custom attribute is automatically updated correctly after arbitrary transformations. When a transformer alters more complex structures, review attribute-handling policies and add corresponding checks.

### 9.2. Reference Types and Class Hierarchy Resolver

The sample class operates primarily on `int`, so there is no complex merging of reference types across control-flow branches.

If you add logic involving application classes, interfaces, or branches producing distinct reference types, stack-map generation or verification may need inheritance hierarchy information. The resolver must see the types from the target environment, especially when the analysis tool runs under a different classpath or class loader from the application.

Use `ClassFile.ClassHierarchyResolverOption` and an appropriate `ClassHierarchyResolver` when needed. Never work around missing hierarchy information by disabling all checks and treating the output as valid. See [ClassHierarchyResolver](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassHierarchyResolver.html).

### 9.3. Adding Method Invocations Is a Larger Problem

If you replace addition with a helper method call, you must also handle owner, descriptor, invocation kind, accessibility, and runtime availability of the helper. A helper present on the transformer's classpath may not exist in the loader executing the transformed class.

This lesson avoids those elements to focus on method analysis and verifying a small change. When adding them to a transformer's scope, add corresponding linking and execution tests.

## 10. Test Case Matrix to Submit

| Group | Case | Expectation |
|---|---|---|
| Main flow | Valid input matching sample class | Writes new file after all checks pass |
| Target selection | Two overloads with the same name | Only `adjust(II)I` changes |
| Positive branch | `adjust(10, 3)` | Original 13, new 7 |
| Clamped branch | `adjust(2, 5)` | Original 7, new 0 |
| Negative result | `adjust(-5, 2)` | Both return 0 |
| Zero boundary | `adjust(0, 0)` | Both return 0 |
| Integer bounds | `MAX_VALUE` and `MIN_VALUE` with second arg 1 | Matches `int` arithmetic and negative clamping |
| Out-of-scope methods | `adjust(4)` and constructor | Behavior remains unchanged |
| Mismatched target | Class lacks target descriptor or lacks exactly one `IADD` | Stops clearly before writing |
| Invalid bytecode | Append `POP` after `IADD` | Rejected during code generation or verification |
| Out-of-scope edit | Apply transform to every overload | Scope check or behavioral check fails |
| Identical input and output | Same path or same existing file | Stops before writing |

Do not test only pairs of inputs where both original and transformed classes return zero. Those cases fail to distinguish addition from subtraction.

For methods without `Code`, the analyzer must report `code=false` without throwing on an unconditional `Optional.get()`. You may add a separate abstract or native class as input to the **analysis** stage, though such a class is not a valid input for the `Calculator`-specific transformation in the solution.

## 11. Common Mistakes

| Symptom | What to Revisit |
|---|---|
| Filtering only by name `adjust` | Did not distinguish descriptors |
| Verify returns empty list yet output is wrong | Missing behavioral checks or wrong scope edited |
| Transformed class behaves like original | Failed to swap opcode, picked wrong overload, or loaded wrong class definition |
| Duplicate class definition error | Reused the same defining class loader |
| Labels or conditional branches broken | Forgot to forward non-instruction `CodeElement` items |
| Initial parse succeeds yet traversing body fails | Overlooked lazy parsing |
| Cannot compile `java.lang.classfile` with `--release 22` | Tool uses the standard API from Java 24 |
| Can read class file yet cannot run tool on JDK 22 | Confused input file version with transformer runtime version |
| Second run on output fails precondition | Transform is single-shot: target no longer has expected `IADD` |
| Using byte diff to claim all metadata stayed intact | Did not choose proper structural and behavioral comparisons |

The reference transform intentionally fails if re-applied to its own output. It is not designed as an idempotent transform that skips already-processed classes. If idempotency is required, define an explicit marker and second-run behavior.

## 12. Extension Exercises and Completion Criteria

After completing the main flow, pick one extension direction:

1. **Richer reporting:** summarize opcode counts per method, separate constructors, and handle bodyless methods.
2. **Operand checking:** expand `checkScope` to compare local variable slots, branch targets, or invocation metadata when transformations can affect them.
3. **Trace injection:** insert a call to a public static helper and test helper resolution inside the target execution loader.
4. **Multi-class processing:** record parse, build, verify, and behavior results separately per class; one failing class must not receive a success label.
5. **Repeatability testing:** decide explicitly whether a second run must reject or skip an already-transformed class, then write tests for that policy.

Deliverables include both source files, the original class, the transformed class, before/after method reports, verification diagnostics, and behavioral test results. Record the compiler/runtime JDK versions, `--release` flags, exact commands run, and negative control results.

The exercise is complete when you can explain why `IADD → ISUB` can still be valid to the JVM, prove the right method was targeted, and show how behavioral checks catch errors that the verifier cannot judge against business requirements.
