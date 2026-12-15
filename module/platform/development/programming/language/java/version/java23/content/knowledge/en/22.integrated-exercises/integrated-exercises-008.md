# Parsing, Transforming, and Verifying Class Files with the JDK 24+ API

This exercise takes a class file through the complete workflow: compiling source code, reading class structure, inspecting methods and bytecode, changing a single constant in one method, verifying the new class file, loading the transformed class in isolation to run it, and using `javap` to inspect the resulting bytecode.

The tool uses the **Class-File API** in package `java.lang.classfile`. This API was finalized in **JDK 24 under JEP 484**, so the example runs on JDK 24 and later, including JDK 27, without `--enable-preview` or `--enable-native-access`.

This exercise belongs to the integrated practice set in the Java 23 module, exploring improvements around Java 23 that remain relevant in modern Java. Because the Class-File API graduated from preview to a stable API in JDK 24, this lesson uses only the standardized API signatures and JDK 27 documentation; it does not use old preview examples from JDK 22/23.

## 1. Objectives and Learning Outcomes

After this lesson, you will be able to:

1. Compile a Java class into a `.class` file.
2. Use `ClassFile.parse(Path)` to read a class file without loading the class into the JVM.
3. Traverse `ClassModel` to inspect class version, method names, descriptors, and constants loaded in bytecode.
4. Use `ClassTransform.transformingMethodBodies(...)` to target a single method for modification.
5. Use `CodeTransform` to replace a constant instruction while forwarding all other code elements through the builder.
6. Write the new class file, call `ClassFile.verify(byte[])`, and re-parse the result.
7. Load the transformed class file using an isolated class loader to confirm runtime behavior.
8. Use `javap -c -p` to inspect the transformed bytecode.

Expected outcome: `answer()` returns `42` after transformation, while `unchanged()` still returns `7` and `label()` still returns its original string.

## 2. Status of the Class-File API Across Releases

The Class-File API is an API for manipulating Java Virtual Machine class files. It models class-file structures as immutable elements, enabling you to read, build, and transform classes without manually computing byte offsets, constant-pool indices, or instruction lengths.

| JDK | JEP | Status |
|---|---|---|
| JDK 22 | JEP 457 | First Preview |
| JDK 23 | JEP 466 | Second Preview |
| JDK 24 | JEP 484 | Final, stable API |
| JDK 25–27 | — | Continues as a stable API; expanded across JDK releases |

Since JDK 24, the primary package is `java.lang.classfile`. Related packages include:

- `java.lang.classfile.attribute`: models attributes such as `Code`, `Exceptions`, annotations, and metadata.
- `java.lang.classfile.constantpool`: models constant-pool entries.
- `java.lang.classfile.instruction`: models bytecode instructions.

Key abstractions:

| Abstraction | Role |
|---|---|
| `ClassFile` | Context for parsing, building, transforming, and verifying class files |
| `ClassModel` | Immutable model of a class file |
| `MethodModel` / `FieldModel` | Models of methods and fields |
| `CodeModel` | Code elements within a method body |
| `ClassTransform` / `CodeTransform` | Rules for transforming a class or bytecode |
| `ClassBuilder` / `CodeBuilder` | Builders for constructing new class or code structures |

### Why Not Use Older Preview APIs?

Examples from JDK 22/23 may use method names, factories, or traversal styles that differ from the final API. When compiling on JDK 24 and later:

- Import from `java.lang.classfile`.
- Do not enable `--enable-preview` for the Class-File API.
- Do not copy JEP 457 or JEP 466 snippets verbatim where signatures have changed.
- Cross-check the documentation of the exact JDK in use, especially when running tools on class files compiled by newer JDKs.

## 3. Exercise Problem Statement

We have a class `demo.Sample` with three methods:

- `answer()` returns integer `41`.
- `unchanged()` returns integer `7`.
- `label()` returns string `"class-file-api"`.

The task is to replace the constant `41` with `42` **only inside the bytecode of `answer()I`**. Do not alter the other two methods, fields, access flags, superclass, or class metadata.

| Item | Value |
|---|---|
| Method name | `answer` |
| Method descriptor | `()I` |
| Original constant | `41` |
| Transformed constant | `42` |

Descriptor `()I` means a method taking no parameters and returning `int`. Using the descriptor prevents accidentally matching another overload with the same name.

## 4. Preparing the Project

Create the directory structure:

~~~text
class-file-lab/
├── src/
│   ├── demo/
│   │   └── Sample.java
│   └── tool/
│       └── ClassFileExercise.java
├── out/
└── transformed/
~~~

`Sample.java`:

~~~java
package demo;

public class Sample {

    public int answer() {
        return 41;
    }

    public int unchanged() {
        return 7;
    }

    public String label() {
        return "class-file-api";
    }
}
~~~

This is the input class. We will compile it into `out/demo/Sample.class`, then emit a transformed class file at `transformed/demo/Sample.class`.


## 5. Reading and Inspecting a Class File

`ClassFile.of()` creates a context with default options. A class file can be parsed directly from a `Path`:

~~~java
ClassFile classFile = ClassFile.of();
ClassModel model = classFile.parse(Path.of("out/demo/Sample.class"));
~~~

`parse(Path)` returns a `ClassModel`. This is an immutable model, not a `Class<?>` object loaded by the JVM. You can inspect metadata without executing the analyzed class's static initializer.

Parsing is performed lazily on demand. For malformed class files, `IllegalArgumentException` may be thrown only when accessing model accessors or child elements, not necessarily during the `parse` call itself. Therefore, handle errors during both parsing and model traversal.

### Reading Class Metadata and Method Lists

~~~java
System.out.println("Major version: " + model.majorVersion());
System.out.println("Minor version: " + model.minorVersion());

for (MethodModel method : model.methods()) {
    System.out.println(
            method.methodName().stringValue()
            + method.methodType().stringValue()
    );
}
~~~

`ClassModel` provides `thisClass()`, `superclass()`, `interfaces()`, `fields()`, `methods()`, `majorVersion()`, and `minorVersion()`.

`MethodModel` provides `methodName()`, `methodType()`, `flags()`, `attributes()`, and `code()`. `code()` returns `Optional<CodeModel>` because abstract/native methods have no bytecode body.

### Traversing Constant Instructions

Instructions that load constants are represented by `ConstantInstruction`. The constant value is read via `constantValue()`:

~~~java
for (MethodModel method : model.methods()) {
    System.out.println(
            method.methodName().stringValue()
            + method.methodType().stringValue()
    );

    method.code().ifPresent(code ->
            code.forEach(element -> {
                if (element instanceof ConstantInstruction constant) {
                    System.out.println(
                            "  constant = " + constant.constantValue()
                    );
                }
            })
    );
}
~~~

Not all bytecode instructions are `ConstantInstruction`. For example, `invokevirtual`, `getfield`, branches, and returns have their own models. Pattern matching lets you handle the instructions of interest while forwarding all remaining elements unchanged.

For the sample class, the key output before transformation looks like:

~~~text
answer()I
  constant = 41
unchanged()I
  constant = 7
label()Ljava/lang/String;
  constant = class-file-api
~~~

Besides constant instructions, a method body may contain labels, exception handlers, line numbers, local-variable metadata, and pseudo-instructions. Do not drop them just because the task only edits one constant.

## 6. Writing a CodeTransform to Replace the Target Constant

`CodeTransform` is a functional interface accepting `CodeBuilder` and `CodeElement`. We define the rule:

- If the element is a `ConstantInstruction` with value `Integer.valueOf(41)`, emit constant `42` into the builder.
- For all other elements, call `builder.accept(element)` to preserve them as-is.

~~~java
int[] replacementCount = {0};

CodeTransform replace41With42 = (builder, element) -> {
    if (element instanceof ConstantInstruction constant
            && Integer.valueOf(41).equals(constant.constantValue())) {

        replacementCount[0]++;
        builder.loadConstant(42);

    } else {
        builder.accept(element);
    }
};
~~~

`CodeBuilder.loadConstant(42)` instructs the API to emit the appropriate instruction to load that `int` value. The tool does not have to choose between `iconst`, `bipush`, or `sipush`; the builder handles selecting the right encoding.

The `replacementCount` array ensures the exercise actually replaces exactly one constant. If the source changes or the compiler generates different bytecode lacking constant `41` in the target method, the tool fails loudly rather than silently producing an unexpected output.

## 7. Applying the CodeTransform Only to the Target Method

Do not apply `CodeTransform` across every method. Use `ClassTransform.transformingMethodBodies(Predicate<MethodModel>, CodeTransform)` to select the method by name and descriptor:

~~~java
ClassTransform transform =
        ClassTransform.transformingMethodBodies(
                method ->
                        method.methodName().stringValue().equals("answer")
                        && method.methodType().stringValue().equals("()I"),
                replace41With42
        );
~~~

This overload applies the code transform only to `MethodModel` instances matching the predicate. Other methods and non-code class elements are forwarded to the builder.

This preserves the structural invariants of the exercise:

- Only `answer()I` is transformed with `replace41With42`.
- Code elements other than constant `41` are forwarded via `builder.accept(element)`.
- Method `unchanged()I` is untouched.
- Method `label()Ljava/lang/String;` is untouched.
- Class attributes, fields, and other method elements are preserved according to the transform rules.

## 8. Transforming and Verifying the Class File

Once you have `ClassModel` and `ClassTransform`, invoke:

~~~java
byte[] transformedBytes =
        classFile.transformClass(original, transform);
~~~

`transformClass` produces the bytes of the new class file. It does not overwrite the input file. You can write the output to a separate path for comparison, rollback, or independent inspection.

Before writing and loading the class, call `verify(byte[])`:

~~~java
List<VerifyError> errors = classFile.verify(transformedBytes);

if (!errors.isEmpty()) {
    throw new IllegalStateException(
            "Class file verification failed: " + errors
    );
}
~~~

If the list is empty, the Class-File API found no verification errors in this check. This is a structural and bytecode verification step; it does not replace loading the class on a real JVM, behavioral testing, or verifying compatibility across all dependencies.

After verification succeeds, write the file:

~~~java
Files.createDirectories(outputClass.toAbsolutePath().getParent());
Files.write(outputClass, transformedBytes);
~~~

Re-parse the output with `classFile.parse(transformedBytes)` to inspect the transformed model. You can run `printModel` again to confirm `answer()` has constant `42` while the remaining methods keep their original constants.

## 9. Complete ClassFileExercise Program

Create `src/tool/ClassFileExercise.java`:

~~~java
package tool;

import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.MethodModel;
import java.lang.classfile.instruction.ConstantInstruction;

import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class ClassFileExercise {

    private ClassFileExercise() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: ClassFileExercise <input.class> "
                    + "<output.class> <output-root>"
            );
        }

        Path inputClass = Path.of(args[0]);
        Path outputClass = Path.of(args[1]);
        Path outputRoot = Path.of(args[2]);

        ClassFile classFile = ClassFile.of();

        // 1. Parse the input class file.
        ClassModel original = classFile.parse(inputClass);

        System.out.println("== Original class ==");
        printModel(original);

        // 2. Confirm the target method exists.
        boolean targetFound = original.methods().stream()
                .anyMatch(method ->
                        method.methodName().stringValue().equals("answer")
                        && method.methodType().stringValue().equals("()I")
                );

        if (!targetFound) {
            throw new IllegalStateException(
                    "Target method answer()I was not found"
            );
        }

        // 3. Replace only int constant 41 with 42.
        int[] replacementCount = {0};

        CodeTransform replace41With42 = (builder, element) -> {
            if (element instanceof ConstantInstruction constant
                    && Integer.valueOf(41).equals(
                            constant.constantValue())) {

                replacementCount[0]++;
                builder.loadConstant(42);

            } else {
                // Preserve all other code elements.
                builder.accept(element);
            }
        };

        // 4. Apply CodeTransform only inside answer()I.
        ClassTransform transform =
                ClassTransform.transformingMethodBodies(
                        method ->
                                method.methodName().stringValue()
                                        .equals("answer")
                                && method.methodType().stringValue()
                                        .equals("()I"),
                        replace41With42
                );

        // 5. Generate the new class file.
        byte[] transformedBytes =
                classFile.transformClass(original, transform);

        if (replacementCount[0] != 1) {
            throw new IllegalStateException(
                    "Expected one replacement, actual: "
                    + replacementCount[0]
            );
        }

        // 6. Verify before writing and loading the class.
        List<VerifyError> errors =
                classFile.verify(transformedBytes);

        if (!errors.isEmpty()) {
            throw new IllegalStateException(
                    "Class file verification failed: " + errors
            );
        }

        // 7. Write the transformed class file to a separate output path.
        Files.createDirectories(
                outputClass.toAbsolutePath().getParent()
        );
        Files.write(outputClass, transformedBytes);

        // 8. Re-parse the output to check the structure after transformation.
        ClassModel transformed = classFile.parse(transformedBytes);

        System.out.println();
        System.out.println("== Transformed class ==");
        printModel(transformed);
        System.out.println("ClassFile.verify: OK");
        System.out.println("Replacements: " + replacementCount[0]);

        // 9. Load the transformed class via an isolated loader and invoke it.
        loadAndInvoke(outputRoot);
    }

    private static void printModel(ClassModel model) {
        System.out.println(
                "Class-file version: "
                + model.majorVersion()
                + "."
                + model.minorVersion()
        );

        for (MethodModel method : model.methods()) {
            System.out.println(
                    "method "
                    + method.methodName().stringValue()
                    + method.methodType().stringValue()
            );

            method.code().ifPresent(code ->
                    code.forEach(element -> {
                        if (element instanceof ConstantInstruction constant) {
                            System.out.println(
                                    "  constant = "
                                    + constant.constantValue()
                            );
                        }
                    })
            );
        }
    }

    private static void loadAndInvoke(Path outputRoot)
            throws Exception {

        URL outputUrl = outputRoot.toAbsolutePath().toUri().toURL();

        // Parent is platform loader so we do not load the original demo.Sample
        // from the application class path.
        try (URLClassLoader loader = new URLClassLoader(
                new URL[]{outputUrl},
                ClassLoader.getPlatformClassLoader())) {

            Class<?> sampleClass =
                    Class.forName("demo.Sample", true, loader);

            Object sample = sampleClass
                    .getDeclaredConstructor()
                    .newInstance();

            Object answer = sampleClass
                    .getMethod("answer")
                    .invoke(sample);

            Object unchanged = sampleClass
                    .getMethod("unchanged")
                    .invoke(sample);

            Object label = sampleClass
                    .getMethod("label")
                    .invoke(sample);

            System.out.println();
            System.out.println("== Runtime result ==");
            System.out.println("answer() = " + answer);
            System.out.println("unchanged() = " + unchanged);
            System.out.println("label() = " + label);
        }
    }
}
~~~

The class loader uses `ClassLoader.getPlatformClassLoader()` as its parent. This prevents the parent application class loader from picking up the original `demo.Sample` from `out`. As a result, reflective invocation actually executes the new class file in `transformed`.

## 10. Compiling and Running on Windows PowerShell

Open PowerShell in the `class-file-lab` directory. Verify the JDK in use:

~~~powershell
java -version
javac -version
javap -version
~~~

Use JDK 24 or later for both compiler and runtime. Create the output directory and compile both source files:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null

javac -d out src/demo/Sample.java src/tool/ClassFileExercise.java
~~~

Run the tool with three arguments:

1. Input class file.
2. Output path for the transformed class file.
3. Root directory used to load the transformed class.

~~~powershell
java -cp out tool.ClassFileExercise out/demo/Sample.class transformed/demo/Sample.class transformed
~~~

The tool parses the input class, prints methods and constants, replaces `41` with `42`, verifies the output, writes the new file, and loads the class to invoke its methods.

Finally, inspect the bytecode of the transformed class:

~~~powershell
javap -classpath transformed -c -p demo.Sample
~~~

## 11. Equivalent Commands on Linux/macOS

From the `class-file-lab` directory:

~~~shell
mkdir -p out
javac -d out src/demo/Sample.java src/tool/ClassFileExercise.java
java -cp out tool.ClassFileExercise out/demo/Sample.class transformed/demo/Sample.class transformed
javap -classpath transformed -c -p demo.Sample
~~~

Do not add `--enable-preview`. The Class-File API is a stable API in `java.base` since JDK 24.

## 12. Expected Output

The tool's pre-transformation output shows:

~~~text
== Original class ==
method answer()I
  constant = 41
method unchanged()I
  constant = 7
method label()Ljava/lang/String;
  constant = class-file-api
~~~

After transformation:

~~~text
== Transformed class ==
method answer()I
  constant = 42
method unchanged()I
  constant = 7
method label()Ljava/lang/String;
  constant = class-file-api
ClassFile.verify: OK
Replacements: 1

== Runtime result ==
answer() = 42
unchanged() = 7
label() = class-file-api
~~~

The order in which methods and constants print may depend on element ordering in the class file. The critical checks must match:

| Check | Expected result |
|---|---|
| Constant in `answer()I` before transform | `41` |
| Constant in `answer()I` after transform | `42` |
| Constant in `unchanged()I` | Still `7` |
| String in `label()` | Still `class-file-api` |
| `ClassFile.verify` | Empty error list |
| Runtime `answer()` | `42` |
| Runtime `unchanged()` | `7` |

### Inspecting with javap

In the output of `javap -c -p demo.Sample`, `answer()` must contain an instruction loading `42`, for example:

~~~text
public int answer();
  Code:
     0: bipush        42
     2: ireturn
~~~

Method `unchanged()` must still load `7`. Exact opcode names or bytecode offsets may differ if the compiler or JDK version picks another encoding, but the returned value must remain preserved.

## 13. Understanding Why Other Components Are Preserved

`ClassTransform.transformingMethodBodies(filter, codeTransform)` is designed to transform the `CodeAttribute` of methods matching the predicate while forwarding all remaining elements. Inside `CodeTransform`, the call:

~~~java
builder.accept(element);
~~~

passes the current code element to the builder without altering that element's content.

If you omit the `builder.accept(element)` branch and emit only the new constant, the code body can lose instructions, labels, exception handlers, or other metadata. A proper transform handles both branches: replacing elements that need changes and forwarding all remaining elements.

The Class-File API uses immutable elements, builders, and transforms. Serialization may rewrite constant-pool indices, bytecode offsets, instruction encodings, or internal data ordering. Thus, "preserving" in this exercise means **preserving semantics and structures outside the scope of the transformation**, not requiring byte-for-byte identity with the input file.

## 14. Parsing, Verifying, and Loading Are Three Distinct Steps

| Step | Tool | What it confirms |
|---|---|---|
| Parse | `ClassFile.parse` | Class-file structure can be read and the model traversed |
| Verify | `ClassFile.verify` | The Class-File API finds no verification errors in the generated bytes |
| Load and invoke | `ClassLoader` / reflection | The JVM actually loads the class and methods execute with expected behavior |
| Inspect bytecode | `javap -c -p` | Emitted bytecode written to disk can be observed directly |

Do not substitute any single step for the others:

- Parsing successfully does not prove the bytecode runs correctly.
- Verifying successfully does not prove business logic is correct.
- Loading successfully does not prove other methods were not accidentally altered.
- `javap` displays bytecode without executing the class.

In real build or instrumentation pipelines, keep structural checks, verification, runtime tests, and output inspection together.

## 15. Common Errors and Troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| `package java.lang.classfile does not exist` | Compiling with JDK 23 or earlier | Check `javac -version`; use JDK 24+ |
| Forced to add `--enable-preview` from older examples | Using preview samples from JDK 22/23 | Switch to the final JEP 484 API |
| `IllegalArgumentException` on parse/accessor | Malformed class file, invalid constant pool, or version newer than runtime supports | Check input file, JDK tools, and `javap -verbose` |
| Constant `41` was not replaced | Method descriptor mismatch or compiler did not emit expected constant instruction | Print method names, descriptors, and constant instructions before transforming |
| Wrong overload transformed | Filtered only by method name | Filter by method descriptor as well |
| Transformed class file fails verification | Transform dropped needed elements or replaced instruction with wrong stack type | Forward all other elements via builder and check stack semantics |
| Loaded class still returns `41` | Parent class loader loaded the original class ahead of transformed class | Use an isolated loader and check the class path |
| `javap` displays original class | Wrong `-classpath` or output path | Run `javap -classpath transformed -c -p demo.Sample` |
| Class file with custom attributes fails or drops metadata | Default attribute mapper/options unsuitable for that class file | Configure `ClassFile.AttributeMapperOption` and check `AttributesProcessingOption` per docs |

### Class-File Version Limits

The Class-File API can only parse class-file versions supported by the current runtime. For example:

| JDK | Major version |
|---|---:|
| JDK 24 | 68 |
| JDK 25 | 69 |
| JDK 26 | 70 |
| JDK 27 | 71 |

If the tool runs on JDK 24 while the input was compiled to a JDK 27 class file, the JDK 24 parser is not guaranteed to understand the newer version. Run the tool with a JDK equal to or newer than the JDK that produced the class file.

## 16. Extension Exercises

After completing the main exercise, you can continue with:

1. Change a string constant in `label()` without altering any other method.
2. Traverse `FieldModel` to print field names, descriptors, and access flags.
3. Transform only static methods having a specific descriptor.
4. Change multiple constants while scoping the change to a single method.
5. Add a class-level marker attribute or annotation and inspect it with `javap -v`.
6. Parse class files containing lambdas, records, sealed classes, or annotations to observe their different attributes.
7. Compare before/after class files with `javap -v` and classify which differences come from your transform versus the serializer.

When making more complex bytecode edits, pay attention to the operand stack, local-variable slots, branch targets, exception tables, stack-map frames, and offset-dependent attributes. Do not edit instructions manually without understanding the JVM verifier's constraints.

## 17. Completion Checklist

- [ ] Confirm JDK 24 or later is used and `javac`, `java`, `javap` match versions.
- [ ] Compile `Sample.java` into a class file.
- [ ] Parse the class with `ClassFile.of().parse(Path)`.
- [ ] Print major/minor versions, method names, descriptors, and constant instructions.
- [ ] Select the target method using both name and descriptor.
- [ ] Replace exactly one constant `41` with `42`.
- [ ] Forward all unchanged code elements using `builder.accept(element)`.
- [ ] Apply the transform only to the selected method body.
- [ ] Assert the replacement count equals 1.
- [ ] Write output to a separate class file.
- [ ] `ClassFile.verify` returns an empty error list.
- [ ] Load the output using an isolated class loader.
- [ ] Verify `answer()` returns `42`, `unchanged()` returns `7`, and `label()` is unchanged.
- [ ] Use `javap -c -p` to verify the bytecode written to disk.

## References

- [JEP 484 — Class-File API (Final, JDK 24)](https://openjdk.org/jeps/484)
- [JEP 466 — Class-File API (Second Preview, JDK 23)](https://openjdk.org/jeps/466)
- [JEP 457 — Class-File API (Preview, JDK 22)](https://openjdk.org/jeps/457)
- [Class-File API package — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html)
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html)
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html)
- [ClassTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassTransform.html)
- [CodeTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeTransform.html)
- [CodeBuilder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html)
- [ConstantInstruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/ConstantInstruction.html)
- [JVM APIs — Java SE 27, Class-File API overview](https://docs.oracle.com/en/java/javase/27/vm/jvm-apis.html)
- [javap — Java SE 27 command reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html)
