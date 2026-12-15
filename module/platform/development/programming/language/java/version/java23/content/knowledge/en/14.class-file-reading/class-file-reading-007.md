# Immutable Models and Element Traversal

The Class-File API represents `.class` contents using immutable *models* and *elements*. Instead of mutating an object representing a class file in place, a program reads models, traverses the required elements, and then uses a builder or transform to generate bytes for a new class file when changes are needed.

Models have a hierarchical structure: `ClassModel` represents the entire class; `FieldModel` and `MethodModel` represent fields and methods; `CodeModel` represents a method body. Each model can be read in two ways:

- **Random access:** calling accessors such as `fields()`, `methods()`, and `code()` when you already know the kind of data to retrieve.
- **Traversal:** using `elementStream()`, `forEach()`, `iterator()`, or `elementList()` to process member elements according to the class-file structure.

## Current API Status

The Class-File API was previewed in Java 22 and Java 23, then finalized by JEP 484 in Java 24:

| Version | JEP | Status |
|---|---|---|
| Java 22 | JEP 457 | First preview |
| Java 23 | JEP 466 | Second preview |
| Java 24 | JEP 484 | Final, no longer in preview |
| Java 25, 26, and 27 | — | Stable API carried forward from Java 24 |

In JDK 27, the types for reading class files reside in `java.base`, package `java.lang.classfile` and subpackages such as `java.lang.classfile.attribute`, `java.lang.classfile.constantpool`, and `java.lang.classfile.instruction`. `--enable-preview` is not needed when using these APIs on Java 24 or later.

## What Are Models and Elements?

A *model* describes a major structure in a class file, such as a class, field, method, or code body. An *element* is a component that can appear while traversing that structure. A model can simultaneously be an element of a parent model:

- `FieldModel` is the model of a field and also a `ClassElement` of `ClassModel`.
- `MethodModel` is the model of a method and also a `ClassElement` of `ClassModel`.
- `CodeModel` is the model of a method body and also a `MethodElement` of `MethodModel`.
- `Instruction` is a `CodeElement` representing a bytecode instruction.

The hierarchy can be visualized as follows:

```text
ClassModel
  |
  +-- ClassElement
  |     +-- AccessFlags
  |     +-- ClassFileVersion
  |     +-- Superclass / Interfaces
  |     +-- FieldModel
  |     |      +-- FieldElement
  |     |      +-- Attribute
  |     |
  |     +-- MethodModel
  |            +-- MethodElement
  |            +-- Attribute
  |            +-- CodeModel (if the method has a Code attribute)
  |                   +-- CodeElement
  |                          +-- Instruction
  |                          +-- PseudoInstruction
  |                          +-- Attribute
  |
  +-- Class-level Attribute
```

Not every method has a `CodeModel`. `abstract` methods, `native` methods, or methods lacking a `Code` attribute have no bytecode body; therefore `MethodModel.code()` returns `Optional<CodeModel>`.

## Why Are Models and Elements Immutable?

Models and elements are immutable descriptions of class-file contents. They provide no setters to rename a method, change access flags, or edit instructions directly on a parsed model. This design offers several benefits:

- Multiple analysis passes can read the same description without mutating the original content.
- Read results are predictable because accessors never alter the model structure.
- Class-file modifications are expressed explicitly via `ClassBuilder`, `MethodBuilder`, `CodeBuilder`, or `ClassTransform`/`MethodTransform`/`CodeTransform`.
- The boundary between input data and newly generated class files is clearer.

For instance, reading a method name simply queries the model:

```java
String name = method.methodName().stringValue();
```

There is no `method.setMethodName(...)` operation. If you want to change class-file contents, generate a new class file using a builder or transform. The old model continues to represent the parsed input.

**Immutability does not automatically imply thread safety.** The Class-File API parses on demand (*lazy inflation*): many parts of the class file are decoded only when an accessor or traversal reaches them. The Javadoc notes that models may not be thread-safe due to this lazy mechanism. Do not automatically share a single model across multiple threads concurrently without controlled access. For parallel workloads, parse independently per thread or pre-extract the needed data into thread-safe application structures.

## Lazy Parsing: Data Is Read Only When Needed

`ClassFile.of().parse(path)` creates a `ClassModel`, without necessarily decoding every attribute, constant pool entry, and instruction immediately. Components are inflated when the program requests them.

This makes reading more efficient when only part of a class file is needed. For example, if you only need the class name and list of methods, the program does not need to traverse the bytecode of every method.

On the other hand, a malformed class file might only be detected when a specific accessor is called. `parse()` can succeed, yet a subsequent call to `instruction.type()` or a deeper attribute may still throw `IllegalArgumentException` if the underlying binary structure is invalid. Therefore, apply error handling around both parsing and traversal/reading.

## CompoundElement: The Common Traversal Gateway

`ClassModel`, `FieldModel`, `MethodModel`, and `CodeModel` are all `CompoundElement<E>` instances. This interface provides ways to traverse member elements:

| API | Purpose | When to Use |
|---|---|---|
| `elementStream()` | Returns a `Stream<E>` containing member elements | Filtering, mapping, searching, or composing Stream pipelines |
| `forEach(consumer)` | Invokes a consumer for each element | Iterating and processing each element without a pipeline |
| `iterator()` | Returns an `Iterator<E>` | Sequential iteration with `while` or loops |
| `elementList()` | Returns a `List<E>` containing the elements | When you need to retain the list for repeated access |
| `toDebugString()` | Produces a debug string describing the structure | Quick inspection during debugging, not as an interchange format |

`elementList()` retains all traversed elements in a list; if you only need a single-pass filter or count, `elementStream()` is usually leaner. `toDebugString()` is strictly for debugging: the Javadoc does not guarantee a stable format, structure, or exact string content across releases.

A `CompoundElement` delivers member elements of compatible types if present. Some elements have cardinality rules requiring at most one or exactly one occurrence. When working with builders/transforms, if an element type allows only one instance and multiple are supplied, the last one takes effect; do not treat repeated elements as independent replacements.

## Approach 1: Random Access When You Know Exactly What to Read

If you only need the list of fields and methods, use the dedicated accessors on `ClassModel`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class RandomAccessReader {
    public static void main(String[] args) throws Exception {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        System.out.println("Class: "
                + model.thisClass().name().stringValue());

        for (FieldModel field : model.fields()) {
            System.out.printf("FIELD %s : %s%n",
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue());
        }

        for (MethodModel method : model.methods()) {
            System.out.printf("METHOD %s %s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());
        }
    }
}
```

`fields()` returns a list of `FieldModel`s; `methods()` returns a list of `MethodModel`s. This approach suits tools that count methods, inspect fields, retrieve descriptors, or filter methods by name.

## Approach 2: Traversing All ClassElements

When you want to observe not only fields and methods, but also access flags, class version, superclass, interfaces, and attributes, use `ClassModel.elementStream()` or `forEach()`.

```java
import java.lang.classfile.Attribute;
import java.lang.classfile.ClassElement;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.FieldModel;
import java.lang.classfile.MethodModel;
import java.nio.file.Path;

public class ClassElementWalker {
    public static void main(String[] args) throws Exception {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        model.elementStream().forEach(ClassElementWalker::describe);
    }

    private static void describe(ClassElement element) {
        switch (element) {
            case FieldModel field -> System.out.printf(
                    "FIELD %s : %s%n",
                    field.fieldName().stringValue(),
                    field.fieldType().stringValue());

            case MethodModel method -> System.out.printf(
                    "METHOD %s %s%n",
                    method.methodName().stringValue(),
                    method.methodType().stringValue());

            case Attribute<?> attribute -> System.out.println(
                    "ATTRIBUTE " + attribute.attributeName().stringValue());

            default -> System.out.println(
                    "CLASS ELEMENT " + element.getClass().getSimpleName());
        }
    }
}
```

`ClassElement` is a sealed interface describing members of `ClassModel`. Types you may encounter include `AccessFlags`, `ClassFileVersion`, `Superclass`, `Interfaces`, `FieldModel`, `MethodModel`, and attributes. A `default` branch helps ensure your program can still handle new element types introduced as the class-file format or API evolves.

Pattern matching in `switch` has been final since Java 21. It provides a concise way to classify known subtypes without chains of `instanceof` checks and manual casts.

## Drilling Down from ClassModel to MethodModel and CodeModel

The hierarchical model lets you start from a class, examine each method, and descend into its code body:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.MethodModel;
import java.lang.classfile.Attribute;
import java.lang.classfile.instruction.Instruction;
import java.lang.classfile.instruction.PseudoInstruction;
import java.nio.file.Path;

public class MethodWalker {
    public static void main(String[] args) throws Exception {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));

        model.methods().forEach(MethodWalker::inspectMethod);
    }

    private static void inspectMethod(MethodModel method) {
        System.out.println("Method: "
                + method.methodName().stringValue());

        method.code().ifPresentOrElse(
                code -> code.elementStream().forEach(element -> {
                    switch (element) {
                        case Instruction instruction -> System.out.println(
                                "  INSTRUCTION " + instruction.opcode());
                        case PseudoInstruction pseudo -> System.out.println(
                                "  PSEUDO ELEMENT");
                        case Attribute<?> attribute -> System.out.println(
                                "  ATTRIBUTE "
                                        + attribute.attributeName().stringValue());
                        default -> System.out.println("  OTHER CODE ELEMENT");
                    }
                }),
                () -> System.out.println("  <no Code attribute>")
        );
    }
}
```

`MethodModel.code()` returns `Optional<CodeModel>`. Use `ifPresent()` or `ifPresentOrElse()` to handle methods without code. Do not assume every method has bytecode: abstract methods and native methods are common examples without a `CodeModel`.

`CodeModel` is also a `CompoundElement<CodeElement>`, so you can call `elementStream()`, `forEach()`, `iterator()`, or `elementList()` to traverse its code contents.

## Traversing CodeElement: Instruction, PseudoInstruction, and Attribute

`CodeModel.elementStream()` contains more than executable bytecode instructions. A `CodeElement` can belong to the following groups:

| Group | Meaning | Examples |
|---|---|---|
| `Instruction` | Executable JVM instruction in the code array | `LoadInstruction`, `FieldInstruction`, `InvokeInstruction`, `ReturnInstruction` |
| `PseudoInstruction` | Metadata representing positions or information attached to code | `LabelTarget`, `LineNumber`, `LocalVariable`, `ExceptionCatch` |
| `Attribute<?>` | Attribute modeled within the code body | Type annotations or unrecognized attributes |

If you only need executable opcodes, filter for `Instruction`. If you are building control-flow analysis or bytecode transformation tools, retain `PseudoInstruction`s as well, because labels and positional information may be required to resolve jump targets or debug locations.

```java
import java.lang.classfile.Attribute;
import java.lang.classfile.CodeModel;
import java.lang.classfile.instruction.Instruction;
import java.lang.classfile.instruction.PseudoInstruction;

static void inspectCode(CodeModel code) {
    code.elementStream().forEach(element -> {
        switch (element) {
            case Instruction instruction -> System.out.printf(
                    "INSTRUCTION %s (%d bytes)%n",
                    instruction.opcode(),
                    instruction.sizeInBytes());

            case PseudoInstruction pseudo -> System.out.println(
                    "PSEUDO " + pseudo.getClass().getSimpleName());

            case Attribute<?> attribute -> System.out.println(
                    "CODE ATTRIBUTE "
                            + attribute.attributeName().stringValue());

            default -> System.out.println(
                    "OTHER " + element.getClass().getSimpleName());
        }
    });
}
```

The order of elements in `CodeModel` is meaningful. The order of `Instruction`s must be preserved because it reflects the instruction order in the code array. Certain pseudo-instructions such as `LabelTarget` and `LineNumber` also have positional ordering relative to instructions. Do not sort or process code elements in parallel in a way that loses this ordering.

### Filtering a Specific Instruction Type

You can filter directly using `instanceof`/pattern matching or a Stream filter. For example, finding field access instructions:

```java
import java.lang.classfile.instruction.FieldInstruction;
import java.lang.classfile.instruction.Instruction;

code.elementStream()
        .filter(FieldInstruction.class::isInstance)
        .map(FieldInstruction.class::cast)
        .forEach(fieldAccess -> System.out.printf(
                "%s %s.%s : %s%n",
                fieldAccess.opcode(),
                fieldAccess.owner().name().stringValue(),
                fieldAccess.name().stringValue(),
                fieldAccess.type().stringValue()
        ));
```

`FieldInstruction` provides the owner, field name, and descriptor via a decoded constant pool reference. This is more reliable than parsing comments or constant pool index numbers from disassembler output.

If you need method calls, filter for `InvokeInstruction`; to find object allocations, filter for `NewObjectInstruction`; to analyze branches, filter for `BranchInstruction`, `TableSwitchInstruction`, and `LookupSwitchInstruction`. Each instruction type provides accessors suited to its operands.

## Traversing Attributes Using Dedicated Accessors

Models may implement `AttributedElement`, providing `attributes()`, `findAttribute()`, and `findAttributes()`. Use dedicated accessors if you only need a single attribute:

```java
import java.lang.classfile.Attributes;

method.findAttribute(Attributes.exceptions())
        .ifPresent(attribute ->
                attribute.exceptions().forEach(exception ->
                        System.out.println(exception.name().stringValue())
                )
        );
```

If you need all attributes, you can use:

```java
method.attributes().forEach(attribute ->
        System.out.println(attribute.attributeName().stringValue())
);
```

Not every attribute appears as a member element in every traversal. For example, `StackMapTableAttribute` is accessed via explicit attribute lookup because it is treated as derived data for the code body; `BootstrapMethodsAttribute` is modeled as part of the constant pool. When you need a specific attribute, check the API of the corresponding model rather than assuming it always appears in `elementStream()`.

## When Do Traversal Methods Differ?

| Traversal Method | Example | Advantages | Caveats |
|---|---|---|---|
| Random access | `model.methods()` | Reads the exact data type, easy to understand | Does not automatically traverse other elements such as class attributes |
| Stream | `model.elementStream()` | Easy to filter/map/collect and compose pipelines | Avoid breaking encounter order when traversing `CodeModel` |
| forEach | `model.forEach(...)` | Simple when you only need to process each element | Less convenient when short-circuiting or complex aggregation is needed |
| Iterator | `for (var e : model)` or `iterator()` | Sequential iteration in `Iterable` style | Requires managing stop conditions and handling manually |
| List | `model.elementList()` | Allows repeated indexed access | Allocates a list retaining traversed elements, using extra memory |

Choose the traversal method based on your goal. If you know you need fields, use `fields()`. If you need to scan all element kinds in a class, use `elementStream()`. If you need to read bytecode, start from `MethodModel.code()` and traverse `CodeModel`.

## Notes on Ordering and Single-Occurrence Elements

Not every compound model shares the same ordering rules:

- For `CodeModel`, element order is meaningful because instructions and certain pseudo-instructions correspond to bytecode positions.
- For `ClassModel`, `MethodModel`, and `FieldModel`, use dedicated accessors to retrieve grouped data when the goal is purely metadata inspection. Do not infer semantic ordering across arbitrary element types unless the Javadoc guarantees it.
- Some elements appear at most once or exactly once, such as `AccessFlags` and `ClassFileVersion` in a `ClassModel` traversal.
- `Superclass` and `Interfaces` may be absent or appear at most once depending on the kind of class file.

Sealed hierarchies support pattern matching on concrete types, yet the Java Platform may add new subtypes as the class-file format evolves. Include a `default` branch or unknown-element handler so your class-file reader remains resilient.

## Debugging Models Without Relying on String Formats

`toDebugString()` is useful when you need a quick look at a model:

```java
System.out.println(model.toDebugString());
```

This string is intended for debugging. Its exact format, structure, and contents are not specified as stable and may change in any future release. Do not persist `toDebugString()` as a data format, and do not parse it with regular expressions as a substitute for typed model traversal.

## Immutable Models Are Not the Way to Edit Class Files

Models are input descriptions. When you need to modify a class file, use a builder or transform to produce new contents:

```text
ClassFile.parse(...)
       |
       v
   ClassModel (immutable)
       |
       +-- read accessors / traverse elements
       |
       +-- ClassTransform / ClassBuilder
                    |
                    v
             new class file byte[]
```

`ClassFile.transformClass(model, transform)` takes the original model, traverses its elements, and feeds retained or replaced elements into a builder to produce new bytes. This keeps a clean boundary between the parsed model and the transformed output.

Do not attempt to cast models to internal implementation classes, use reflection to mutate private fields of implementations, or treat `elementList()` as a way to edit the original structure. The API types are sealed interfaces with JDK-managed implementations.

## Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Treating a model as a reflection `Class<?>` object | `ClassModel` describes a binary file, not a loaded class | Use Class-File API accessors to read metadata |
| Looking for setters to mutate `MethodModel` | Models and elements are immutable | Use a builder or transform to create a new class file |
| Assuming `parse` has already read/validated the entire class file | Parsing is performed lazily | Wrap both accessors and traversal in error handling |
| Sharing one lazy model concurrently across threads | Models may not be thread-safe due to lazy inflation | Avoid concurrent access or parse separately per thread |
| Assuming `elementStream()` yields only bytecode instructions | Class/field/method/code traversals contain multiple element types | Pattern match on `FieldModel`, `MethodModel`, `Attribute`, `Instruction`, `PseudoInstruction` |
| Handling only `Instruction` in every code analysis task | May drop labels, line numbers, or exception metadata | Retain pseudo-instructions when analyzing code structure |
| Sorting `CodeElement`s before processing | Breaks instruction and label ordering | Preserve the encounter order of `CodeModel` |
| Using `toDebugString()` as a data format | Format is not guaranteed to be stable | Use model accessors and element traversal |
| Writing exhaustive switches without a `default` branch | Sealed hierarchies may expand in future JDKs | Include a branch for unknown elements |

## Compiling and Running on JDK 27

The Class-File API is an official API starting in Java 24, belonging to `java.base`. Examples using `ClassFile`, `ClassModel`, `CompoundElement`, and models/elements do not require enabling preview or adding modules:

```bash
javac --release 27 ClassElementWalker.java
java ClassElementWalker out/demo/PriceCalculator.class
```

If you want to read class files generated by a newer JDK, run the parser on a JDK that supports that class file version. `ClassFile.parse()` may throw `IllegalArgumentException` if the class file is malformed or has a version unsupported by the current runtime.

## References

- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — finalized the API in Java 24.
- [Class-File API — Java Virtual Machine APIs, Java SE 27](https://docs.oracle.com/en/java/javase/27/vm/jvm-apis.html) — immutable model/element principles, tree structure, and lazy parsing.
- [java.lang.classfile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — packages and Class-File API model.
- [ClassModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassModel.html) — metadata access and class traversal.
- [CompoundElement — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CompoundElement.html) — `elementStream()`, `elementList()`, `forEach()`, `iterator()`, and member element rules.
- [FieldModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/FieldModel.html) — field model and field member elements.
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html) — method model, `code()`, and traversal.
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html) — code elements, instruction order, and pseudo-instructions.
- [java.lang.classfile.instruction — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/package-summary.html) — instructions, pseudo-instructions, and reading instructions with pattern matching.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — preview status of the API in Java 23.
