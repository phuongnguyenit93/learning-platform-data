# Cross-Checking Class-File Reading Results with `javap`

After Java code is compiled, the artifact directly consumed by the JVM is the `.class` file, not the `.java` file. You can inspect class-file contents in two complementary ways:

- `javap` is the JDK command-line tool that renders a class file as human-readable text: class file version, fields, methods, descriptors, constant pool, attributes, and bytecode.
- The Class-File API (`java.lang.classfile`) is a Java API with a typed data model. A program can parse `.class` files and query classes, fields, methods, attributes, and instructions without parsing `javap` text output.

Cross-checking the two results helps verify that your program is reading the right file, understand the descriptors and bytecode produced by the compiler, and spot differences between `javap`'s diagnostic view and the Class-File API's structured model.

## Status and Versions

The Class-File API was previewed in Java 22 and Java 23, and became an official API in Java 24:

| Version | JEP | Status |
|---|---|---|
| Java 22 | JEP 457 | First preview |
| Java 23 | JEP 466 | Second preview |
| Java 24 | JEP 484 | Final, no longer in preview |
| Java 25, 26, and 27 | — | Stable API carried forward from Java 24 |

As of November 29, 2026, the Class-File API resides in `java.base`, package `java.lang.classfile`, and has been available since Java 24. Code using `ClassFile`, `ClassModel`, `MethodModel`, or `CodeModel` does not need `--enable-preview` on JDK 24 or later.

`javap` is a tool bundled with the JDK, defined in the `jdk.jdeps` module. It is not a preview API and does not require enabling preview. When cross-checking, use `javap` from the same JDK as the compiler/runtime under test to avoid mistaking tool-version differences for file differences.

## What Does `javap` Display?

`javap` disassembles one or more class files. Its output varies by option:

| Option | Contents |
|---|---|
| `-p` or `-private` | Shows all class members, including private ones |
| `-s` | Shows internal type descriptors of fields and methods |
| `-c` | Disassembles bytecode in each method |
| `-v` or `-verbose` | Shows verbose details such as constant pool, class version, flags, attributes, stack/locals, and code |
| `-l` | Shows the line number table and local variable table if present |
| `-constants` | Shows constant values of applicable `static final` fields |
| `-verify` | Displays additional class verification information |
| `-sysinfo` | Shows path, size, date, and SHA-256 of the class file |

For a comprehensive inspection of a class while learning, a useful combination is:

```bash
javap -p -s -c -v demo.PriceCalculator
```

If passing a file path directly, `javap` also accepts `.class` files:

```bash
javap -p -s -c -v out/demo/PriceCalculator.class
```

The output is text intended for human reading. Formatting, constant pool numbering, and instruction annotations can change across JDK versions; do not parse `javap` output with regex as a stable data protocol.

## The Class-File API Provides a Structured Model

The Class-File API parses a class file into immutable models:

| Model | Contents |
|---|---|
| `ClassFile` | Context to parse, build, transform, and verify class files |
| `ClassModel` | Class name, superclass, interfaces, version, flags, constant pool, fields, methods, and attributes |
| `FieldModel` | Field name, descriptor, access flags, and attributes |
| `MethodModel` | Method name, descriptor, access flags, attributes, and code if present |
| `CodeModel` | Code elements inside the `Code` attribute, including instructions and pseudo-instructions |
| `Instruction` | A JVM instruction with an opcode and byte size |

To read a file from a path, the basic API is:

```java
ClassModel model = ClassFile.of().parse(Path.of("out/demo/PriceCalculator.class"));
```

`ClassFile.of()` creates a context with default options; `parse(Path)` reads the file and returns a `ClassModel`. You can read from `byte[]` via `parse(byte[])` if the program already holds the bytes in memory.

### Reading Metadata, Fields, and Methods

The following example prints structural information for a class:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class InspectClass {
    public static void main(String[] args) throws Exception {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        String className = model.thisClass().name().stringValue();
        String superName = model.superclass()
                .map(entry -> entry.name().stringValue())
                .orElse("<none>");

        System.out.println("Class: " + className);
        System.out.println("Version: " + model.majorVersion()
                + "." + model.minorVersion());
        System.out.println("Superclass: " + superName);

        for (FieldModel field : model.fields()) {
            System.out.printf("FIELD flags=%s name=%s descriptor=%s%n",
                    field.flags().flags(),
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue());
        }

        for (MethodModel method : model.methods()) {
            System.out.printf("METHOD flags=%s name=%s descriptor=%s%n",
                    method.flags().flags(),
                    method.methodName().stringValue(),
                    method.methodType().stringValue());
        }
    }
}
```

These accessors correspond directly to the sections displayed by `javap -v`:

- `majorVersion()` and `minorVersion()` read the class-file version.
- `thisClass()` and `superclass()` read the class name and superclass.
- `fields()` and `methods()` return lists of member models.
- `fieldType()` and `methodType()` return descriptors as JVM strings.
- `flags().flags()` returns the decoded set of access flags rather than just a raw bitmask integer.

### Reading Bytecode in Methods

`MethodModel.code()` returns `Optional<CodeModel>` because abstract methods, native methods, or methods without a `Code` attribute have no code section. Instructions are accessed through `CodeModel`:

```java
import java.lang.classfile.Instruction;

model.methods().forEach(method -> {
    System.out.println("Method: " + method.methodName().stringValue());

    method.code().ifPresent(code ->
            code.elementStream()
                    .filter(Instruction.class::isInstance)
                    .map(Instruction.class::cast)
                    .forEach(instruction ->
                            System.out.println("  " + instruction.opcode())
                    )
    );
});
```

`CodeModel` is a sequence of `CodeElement`s containing executable instructions and pseudo-instructions representing structure or debug information. Filter with `Instruction.class::isInstance` to select only executable opcodes. If you need deeper details, pattern match on instruction subtypes such as `FieldInstruction`, `InvokeInstruction`, `BranchInstruction`, or `ConstantInstruction` to read decoded operands.

The Class-File API does not necessarily print the same formatting as `javap`. The API returns typed objects such as `FieldModel`, `MethodModel`, and `Instruction`; the program decides how to filter, check, and present the data.

## Hands-On Example: Reading the Same Class with Both Tools

We will compile a small class containing a field, a constructor, and an arithmetic method, then read that exact `.class` file using both the Class-File API and `javap`.

### Step 1: Create the Sample Class

Create the file `src/demo/PriceCalculator.java`:

```java
package demo;

public final class PriceCalculator {
    private final int unitPrice;

    public PriceCalculator(int unitPrice) {
        this.unitPrice = unitPrice;
    }

    public int total(int quantity) {
        return unitPrice * quantity + 10;
    }
}
```

### Step 2: Compile the Sample Class

To produce a class file targeting Java 23, use `--release 23`:

```bash
javac --release 23 -d out src/demo/PriceCalculator.java
```

A Java 23 class file has major version `67`. Running `javap -v` shows `major version: 67`; the Class-File API likewise returns `model.majorVersion() == 67`.

### Step 3: Run the Class-File API Reader

Save `InspectClass.java` in a separate source directory or the working directory. Compile the inspector with JDK 24 or later because the Class-File API was introduced in Java 24:

```bash
javac -d out -cp out InspectClass.java
java -cp out InspectClass out/demo/PriceCalculator.class
```

Example abbreviated output:

```text
Class: demo/PriceCalculator
Version: 67.0
Superclass: java/lang/Object
FIELD flags=[PRIVATE, FINAL] name=unitPrice descriptor=I
METHOD flags=[PUBLIC] name=<init> descriptor=(I)V
METHOD flags=[PUBLIC] name=total descriptor=(I)I
```

Class and superclass names in `ClassEntry` use internal names with `/`. Descriptor `I` represents `int`; `(I)V` is a method taking one `int` and returning `void`; `(I)I` is a method taking one `int` and returning `int`.

### Step 4: Run `javap` on That Exact File

```bash
javap -classpath out -p -s -c -v demo.PriceCalculator
```

In the output, the key sections look like:

```text
public final class demo.PriceCalculator
  minor version: 0
  major version: 67

private final int unitPrice;
  descriptor: I

public demo.PriceCalculator(int);
  descriptor: (I)V
  Code:
     0: aload_0
     1: invokespecial #1  // Method java/lang/Object."<init>":()V
     4: aload_0
     5: iload_1
     6: putfield      #7  // Field unitPrice:I
     9: return

public int total(int);
  descriptor: (I)I
  Code:
     0: aload_0
     1: getfield      #7  // Field unitPrice:I
     4: iload_1
     5: imul
     6: bipush        10
     8: iadd
     9: ireturn
```

Constant pool indices such as `#1` or `#7` depend on the specific contents of the class file; do not hard-code them when writing analysis tools.

## Cross-Reference Table: Class-File API vs. `javap`

| Item to Verify | Class-File API | `javap` |
|---|---|---|
| Class name | `model.thisClass().name()` | The `class` declaration line |
| Superclass | `model.superclass()` | The `extends` part in the header |
| Class-file version | `majorVersion()`, `minorVersion()` | `major version`, `minor version` with `-v` |
| Fields | `model.fields()` and `FieldModel` | List of fields in output |
| Methods | `model.methods()` and `MethodModel` | List of methods in output |
| Descriptors | `fieldType()`, `methodType()` | `descriptor:` when using `-s` or `-v` |
| Access flags | `flags().flags()` | `flags:` when using `-v` |
| Bytecode | `MethodModel.code()` and `CodeModel` | `Code:` when using `-c` |
| Opcodes | `Instruction.opcode()` | Mnemonics such as `aload_0`, `getfield`, `ireturn` |
| Constant pool | `model.constantPool()` and `PoolEntry`s | `Constant pool:` section with `-v` |
| Attributes | `AttributedElement.attributes()` and attribute models | Sections such as `SourceFile`, `LineNumberTable`, `StackMapTable`, `RuntimeVisibleAnnotations` with `-v` |

The two tools may present the same information at different levels of abstraction. For example, `javap -c` prints bytecode offsets and mnemonics; the Class-File API provides an `Instruction` with an opcode and dedicated accessors for operands. An instruction may reference a constant pool entry, and the API exposes a typed entry rather than forcing the program to split `javap` comment strings.

## Cross-Checking Bytecode: What to Read from the Output?

For the `total(int)` method in the example, the bytecode can be interpreted as follows:

| Instruction in `javap` | Meaning |
|---|---|
| `aload_0` | Pushes `this` from local variable slot 0 onto the operand stack |
| `getfield` | Reads field `unitPrice` of the current object |
| `iload_1` | Pushes parameter `quantity` from local variable slot 1 onto the stack |
| `imul` | Multiplies two `int` values on the stack |
| `bipush 10` | Pushes constant `10` onto the stack |
| `iadd` | Adds two `int` values on the stack |
| `ireturn` | Returns the `int` result |

Cross-checking with the Class-File API, you can traverse `CodeModel`, filter for `Instruction`, and classify opcodes. With `FieldInstruction`, the `owner()`, `name()`, and `type()` accessors reveal the owning class, field name, and descriptor. With `InvokeInstruction`, you can inspect the invoked method. Thus, a tool can find every method that reads a field or invokes a specific API without parsing text output.

## When the Two Outputs Appear to Differ

If the outputs of the Class-File API and `javap` do not match character-for-character, that does not automatically mean the class file is wrong. Check in order:

1. **Same input file?** Ensure `javap` and your parser program use the same `.class` path, rather than one reading an old file in `target/classes` and the other reading a newer file in `out`.
2. **Same JDK?** Record `java -version`, `javac -version`, and `javap -version`. Different JDKs may support different class versions or format output differently.
3. **Same scope of information?** `javap` hides private members by default; pass `-p`. To see descriptors, pass `-s` or `-v`; to see bytecode, pass `-c`.
4. **Comparing a model to text or comparing values?** The Class-File API returns internal class names such as `demo/PriceCalculator`; `javap` displays Java names such as `demo.PriceCalculator`.
5. **Are debug attributes present?** `LineNumberTable` and `LocalVariableTable` appear only if the compiler emitted the corresponding debug info. Use `javac -g` when you need to inspect line/local-variable metadata.
6. **Is the class file newer than the parser's JDK?** `ClassFile.parse()` throws `IllegalArgumentException` if the class file has a format version unsupported by the current runtime or contains malformed data.
7. **Is it a lazy parsing error?** The Class-File API parses on demand; some malformed data is detected only when calling the corresponding accessor, not necessarily at `parse()`.

### Note on Multi-Release JARs

`javap` does not automatically pick a versioned entry in a multi-release JAR under all invocation forms. When analyzing a JAR with multiple implementations per Java release, pass `--multi-release <version>` or specify the exact URL of the entry to read. When using the Class-File API, read the desired entry from the JAR using `JarFile`/`ZipFile`, obtain its bytes or path, and pass it to `ClassFile.parse(...)`.

## When to Use `javap` vs. the Class-File API?

| Need | Tool to Choose |
|---|---|
| Quick check of a class's methods and access modifiers | `javap -p` |
| Understanding a method's bytecode | `javap -c -v` |
| Viewing descriptors, constant pool, class version, and attributes | `javap -s -v` |
| Manually inspecting a single class file during debugging | `javap` |
| Scanning thousands of classes and aggregating methods/annotations/descriptors | Class-File API |
| Searching instructions by kind or operand | Class-File API |
| Building static analysis, bytecode indexing, or migration tools | Class-File API |
| Automatically transforming or generating class files | Class-File API |

`javap` is well suited for observation and diagnostics. The Class-File API is well suited when you need structured analysis, generation, or transformation logic inside a Java program. There is no need to write a custom parser for `javap` output when the Class-File API already provides the corresponding model.

## Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Using `javap` but missing private fields/methods | Default mode shows only package/protected/public members | Add `-p` |
| Bytecode not displayed | Disassembly not enabled | Add `-c` |
| Descriptors not shown | Internal signatures not requested | Add `-s` or `-v` |
| Parsing a newer Java class file with an older JDK | Runtime does not support that major version yet | Use a sufficiently new JDK to read the file |
| Treating the Class-File API on Java 23 as a stable API | Java 23 only had the second preview | Use Java 24+ or enable preview on the exact older JDK only for historical testing |
| Confusing `ClassModel` with reflection `Class<?>` | `ClassModel` describes a binary file, not a loaded class | Use `ClassModel` to read file structure; no need to load the class into the JVM |
| Hard-coding constant pool indices from `javap` output | Indices depend on class-file contents | Use constant-pool entry models and symbolic accessors |
| Comparing two different `.class` files | `javap` and the API are reading different output directories or JARs | Verify paths and hashes before comparing |

## Recommended Practice Workflow

1. Compile the sample class into a clean output directory, choosing `--release` to match your test target.
2. Record the absolute or relative path of the generated `.class` file.
3. Run `javap -p -s -c -v` on that exact file to inspect class version, fields, methods, descriptors, and bytecode.
4. Use `ClassFile.of().parse(Path)` to read the same file and print the corresponding information.
5. Cross-check item by item against the table: version, class name, superclass, field/method descriptors, flags, and opcodes.
6. When automating analysis, use the typed models of the Class-File API rather than reading/regex-parsing `javap` output.
7. Pay attention to API and class-file JEPs/versions; use a JDK new enough to parse the class version being inspected.

## Compiling and Running

The Class-File API is an official API starting in Java 24. The inspector example can be compiled with JDK 24 or later without enabling preview:

```bash
javac -d out -cp out InspectClass.java
java -cp out InspectClass out/demo/PriceCalculator.class
```

`javap` runs directly from the JDK:

```bash
javap -classpath out -p -s -c -v demo.PriceCalculator
```

`--enable-preview` is not required for the Class-File API or `javap` in Java 24 and later.

## References

- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — finalized the Class-File API in Java 24.
- [java.lang.classfile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — package, data model, and how to read class files.
- [ClassFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — `of()`, `parse()`, build, transform, and verify.
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — class metadata, fields, methods, superclass, and constant pool.
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — method name, descriptor, flags, and code.
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html) — traversing code elements and instructions.
- [Instruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/Instruction.html) — opcode and instruction size.
- [The `javap` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html) — options `-p`, `-s`, `-c`, `-v`, `-l`, `--multi-release`.
- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — first preview in Java 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — second preview in Java 23.
