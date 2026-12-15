# Transforming Classes or Methods with Transforms and Preserving Unmodified Elements

The Class-File API in the `java.lang.classfile` package allows reading, generating, and transforming Java bytecode using strongly typed models, builders, and transforms. When only part of a class file needs to be modified, a transform can replace or drop the exact target element while forwarding the remaining elements to the builder to preserve their contents.

The Class-File API appeared in preview in Java 22 via JEP 457, continued in preview in Java 23 via JEP 466, and became an official API starting in Java 24 via JEP 484. This article uses the stable API from Java 24 onward, with examples based on the Java SE 27 Javadoc. `--enable-preview` does not need to be enabled.

## 1. Models, builders, and transforms

The Class-File API represents a class file in a hierarchical structure. A class can contain fields, methods, and attributes; a method can contain attributes and bytecode instructions. Each layer has its corresponding model, element, and builder.

| Concept | Role | Examples |
| --- | --- | --- |
| Model | Immutable description of parsed class-file data. | `ClassModel`, `MethodModel`, `CodeModel` |
| Element | A component that can appear when traversing a model. | `ClassElement`, `MethodElement`, `CodeElement` |
| Builder | Receives elements to build a new class file. | `ClassBuilder`, `MethodBuilder`, `CodeBuilder` |
| Transform | Decides to keep, drop, or replace each element when feeding data into a builder. | `ClassTransform`, `MethodTransform`, `CodeTransform` |

Reading a class file into a `ClassModel`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Files;
import java.nio.file.Path;

byte[] originalBytes = Files.readAllBytes(Path.of("Example.class"));

ClassFile classFile = ClassFile.of();
ClassModel model = classFile.parse(originalBytes);
```

`ClassModel` and child models are immutable descriptions; they do not mutate the bytecode being read in place. To modify a class file, create a transform and ask `ClassFile` to build a new byte array.

## 2. How does a transform work?

A transform receives a builder and an element. For each element, the transform can do one of three things:

1. **Keep:** call `builder.with(element)` to pass the current element to the builder.
2. **Drop:** do not send that element to the builder.
3. **Replace:** emit one or more new elements via builder methods, without passing the old element to the builder.

You can think of a transform as a mapping over a stream of elements: each input element maps to zero elements, one element, or multiple output elements.

<text color="secondary" size="sm">Rule to remember when writing custom transforms:</text>

```java
import java.lang.classfile.CodeTransform;
import java.lang.classfile.instruction.NopInstruction;

CodeTransform removeNops = (builder, element) -> {
    if (!(element instanceof NopInstruction)) {
        builder.with(element); // Keep all other instructions unchanged.
    }
};
```

In this example, `NopInstruction` is removed from the method body; all other elements are forwarded as-is.

If you neither call `builder.with(element)` nor emit a replacement element, that element is omitted from the output. This is the most common mistake when writing transforms: a conditional branch handles the case to replace, but forgets to forward the remaining cases.

`builder.with(element)` preserves the element's content at the class-file model level. This does not mean the output must be byte-for-byte identical to the original file: the constant pool, indices, and dependent structures may be regenerated during writing.

## 3. Transform levels

The Class-File API provides transforms corresponding to different structures:

| Transform | Operates on | How to lift to a higher level |
| --- | --- | --- |
| `CodeTransform` | Elements in `CodeModel`, primarily instructions and pseudo-instructions. | `MethodTransform.transformingCode(...)` or `ClassTransform.transformingMethodBodies(...)` |
| `MethodTransform` | Elements of a method, including `CodeModel` and method attributes. | `ClassTransform.transformingMethods(...)` |
| `ClassTransform` | Elements of a class, including methods, fields, and class attributes. | Used directly with `ClassFile.transformClass(...)`. |

Lifting transforms lets you write logic at the smallest necessary level and then apply it to a single method or the entire class. Elements outside the selected scope are forwarded to the builder.

## 4. Transforming a class and keeping other elements

Suppose a library generates helper methods whose names start with `debug`. We want to remove those methods from the class before packaging, while preserving fields, constructors, normal methods, and other attributes.

You can use `ClassTransform.dropping(...)`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;

ClassFile classFile = ClassFile.of();
ClassModel model = classFile.parse(originalBytes);

ClassTransform removeDebugMethods = ClassTransform.dropping(
        element -> element instanceof MethodModel method
                && method.methodName().stringValue().startsWith("debug")
);

byte[] transformedBytes = classFile.transformClass(model, removeDebugMethods);
```

`ClassTransform.dropping(predicate)` drops elements when the predicate returns `true` and forwards all other elements. Because the predicate only selects `MethodModel`s whose names start with `debug`, the remaining methods, fields, class attributes, and other elements are kept in the new class.

Do not delete methods solely by name prefix if those methods are still called from bytecode, reflection, frameworks, or external code. A transform can produce a structurally valid class file, but it cannot automatically know whether deleting a method alters application behavior.

### 4.1. Writing an explicit transform

`ClassTransform.dropping(...)` is a convenience factory. You can write the same logic with a lambda to clearly see the element-keeping step:

```java
ClassTransform removeDebugMethods = (builder, element) -> {
    if (!(element instanceof MethodModel method
            && method.methodName().stringValue().startsWith("debug"))) {
        builder.with(element);
    }
    // The other branch does not send debug methods to the builder, so they are dropped.
};
```

When a transform needs to handle multiple cases, writing it explicitly gives control over keeping, replacing, or dropping each element kind. Always include a branch that forwards elements the transform does not intend to modify.

## 5. Transforming selected methods or method bodies

`MethodTransform` operates on the elements of a method. If you only want to modify bytecode while keeping method metadata and other attributes intact, use `MethodTransform.transformingCode(CodeTransform)`.

For example, an application calls the static function `legacy.Clock.now()`. We want to redirect those calls to `app.ClockFacade.now()` inside the `calculate` method, while keeping all other instructions unchanged.

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.MethodTransform;
import java.lang.classfile.Opcode;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;

CodeTransform redirectClockCalls = (builder, element) -> {
    if (element instanceof InvokeInstruction call
            && call.owner().name().equalsString("legacy/Clock")
            && call.opcode() == Opcode.INVOKESTATIC) {

        // Do not forward the old instruction to the builder.
        // Replace with a call to app.ClockFacade with the same name and method descriptor.
        builder.invokestatic(
                ClassDesc.of("app.ClockFacade"),
                call.name().stringValue(),
                call.typeSymbol(),
                call.isInterface()
        );
    } else {
        // Keep all instructions that do not match the replacement condition.
        builder.with(element);
    }
};

MethodTransform transformMethodBody =
        MethodTransform.transformingCode(redirectClockCalls);

ClassTransform transformCalculateOnly = ClassTransform.transformingMethods(
        method -> method.methodName().stringValue().equals("calculate"),
        transformMethodBody
);

ClassFile classFile = ClassFile.of();
ClassModel model = classFile.parse(originalBytes);
byte[] transformedBytes = classFile.transformClass(model, transformCalculateOnly);
```

This process goes through three layers:

1. `CodeTransform` inspects each instruction in the method body. Only `invokestatic` calls with owner `legacy/Clock` are replaced.
2. `MethodTransform.transformingCode(...)` applies the code transform to the method's `CodeModel` and forwards all other method elements.
3. `ClassTransform.transformingMethods(predicate, ...)` applies the method transform only to the method named `calculate`; other methods and remaining class elements are kept.

`ClassTransform.transformingMethodBodies(predicate, codeTransform)` is a shorthand when you only need to filter methods and apply a `CodeTransform` directly:

```java
ClassTransform transformCalculateOnly = ClassTransform.transformingMethodBodies(
        method -> method.methodName().stringValue().equals("calculate"),
        redirectClockCalls
);
```

Both approaches express transforming code in a selected set of methods. Separating `MethodTransform` is useful when you need to compose multiple method-level transformations or reuse a transform in multiple places.

### 5.1. Conditions for safely replacing instructions

The call-replacement example is only safe when the target method is compatible with the original call. You must ensure:

- The new method exists with the exact name and method descriptor passed to the builder.
- Parameter count, order, and types are compatible with the values currently on the operand stack.
- The return type is compatible with the instruction and subsequent instructions.
- The invocation kind is `invokestatic`; do not replace it with an instance or interface call without adjusting the bytecode accordingly.
- The target class can be resolved and accessed in the actual runtime environment.

The Class-File API checks class-file representation bounds, but it does not automatically prove that the target method exists or that the change preserves business logic.

## 6. Preserving unmodified elements at each level

The `builder.with(element)` rule applies at every transform level:

| Level | Elements to keep | Forwarding builder |
| --- | --- | --- |
| Class | Unmodified methods, fields, class attributes | `ClassBuilder.with(element)` |
| Method | Unmodified `Code` attribute, annotations, and method attributes | `MethodBuilder.with(element)` |
| Code | Unmodified instructions, labels, exception handlers, and debug pseudo-instructions | `CodeBuilder.with(element)` |

Built-in transform factories typically forward elements outside their modification scope automatically. For example:

- `ClassTransform.dropping(filter)` keeps elements that do not match the filter.
- `ClassTransform.transformingMethods(xform)` only processes methods and forwards other class elements.
- `MethodTransform.transformingCode(xform)` only processes `CodeModel` and forwards other method elements.
- `ClassTransform.transformingMethodBodies(xform)` only processes method bodies and forwards the remaining class elements.

When writing custom transforms, forwarding is the responsibility of the transform's code. If a `switch` handles only a few instruction kinds, you can use `default -> builder.with(element)` to keep kinds you do not need to touch. This also lets the transform continue forwarding new elements added in future JDKs.

If a transform must understand and inspect every element kind to enforce a strict security or formatting property, you can choose explicit handling and reject unrecognized element kinds. That is a different policy from transforms that modify only part of a class and preserve the rest.

## 7. Composing multiple transforms

Transforms at the same level can be composed using `andThen(...)`. Output elements sent to the builder by the first transform become the input to the next transform. This allows multiple modification steps to run within a single class-file build pass.

```java
CodeTransform replaceClock = (builder, element) -> {
    if (element instanceof InvokeInstruction call
            && call.owner().name().equalsString("legacy/Clock")
            && call.opcode() == Opcode.INVOKESTATIC) {
        builder.invokestatic(
                ClassDesc.of("app.ClockFacade"),
                call.name().stringValue(),
                call.typeSymbol(),
                call.isInterface()
        );
    } else {
        builder.with(element);
    }
};

CodeTransform addNopAfterCalls = (builder, element) -> {
    builder.with(element);
    if (element instanceof InvokeInstruction) {
        builder.nop(); // NOP does not alter the operand stack.
    }
};

CodeTransform combined = replaceClock.andThen(addNopAfterCalls);
```

In this example, `addNopAfterCalls` forwards the current instruction and then appends a `nop` after each call. `nop` neither consumes nor produces values on the operand stack. When two transforms are composed, the second step receives both the instructions replaced by the first step and the instructions kept unchanged. For real bytecode changes, you must still check stack effects, instruction ordering, exception regions, and control flow.

For transforms that maintain state across multiple elements, use the `ofStateful(Supplier)` factory so each traversal receives a fresh transform and state. Do not share mutable state across transform runs if that state is meant for a single pass.

## 8. Checking the class file after transformation

After generating new bytes, you can use `ClassFile.verify(...)` to check for class-file verification errors detected by the API:

```java
byte[] transformedBytes = classFile.transformClass(model, transformCalculateOnly);

var errors = classFile.verify(transformedBytes);
if (!errors.isEmpty()) {
    throw new IllegalStateException("Invalid class file: " + errors);
}
```

Verification helps catch issues such as invalid bytecode or mismatched stack maps. It does not replace behavioral testing, checking method/class linkage, checking access permissions, or running the application in the target environment.

When working with class files that have custom attributes, supply an appropriate `AttributeMapper` if you want to read and write those attributes as typed models. If new attributes or elements are unrecognized, transforms that only modify part of a class should forward them using `builder.with(element)` when the contract permits. `ClassFile` options also let you tune how attributes, debug information, line numbers, stack maps, and the constant pool are processed.

## 9. Common mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Forgetting `builder.with(element)` in the unmodified branch | Element is not emitted to the builder and is dropped from the result. | Forward all unmodified elements. |
| Calling `builder.with(element)` after emitting a replacement element | Both old and new versions appear together. | Only emit the replacement in the handled branch. |
| Using `ClassTransform` when only a method's bytecode needs modification | Forces manual handling of more class elements than necessary. | Use `CodeTransform` and lift it via `MethodTransform` or `ClassTransform`. |
| Filtering only by method name when overloads exist | May transform multiple methods with the same name. | Also filter by `methodTypeSymbol()` to select the exact overload. |
| Replacing an invocation with a different method descriptor | The operand stack may become invalid. | Keep the method descriptor identical or redesign the entire related instruction sequence. |
| Assuming the new class file will definitely run correctly | Verification does not check all linkage and runtime behavior. | Verify, test, and run in the target environment. |
| Handling a few instructions and ignoring the rest | Instructions not matching the condition are lost. | Use `default -> builder.with(element)` when the goal is to modify only a subset. |

## Key takeaways

- The Class-File API is an official API starting in Java 24 (JEP 484); Java 22 and 23 were preview rounds before the API was finalized.
- `ClassTransform`, `MethodTransform`, and `CodeTransform` let you choose the right level to transform.
- `ClassFile.transformClass(model, transform)` generates new bytes from a model and a transform.
- In custom transforms, call `builder.with(element)` to keep unmodified elements. Taking no action means the element is dropped.
- Factories such as `ClassTransform.dropping`, `transformingMethods`, and `transformingMethodBodies` automatically forward elements outside the selected scope.
- Modifying bytecode must preserve consistency of descriptors, the operand stack, control flow, and related metadata.
- Use `ClassFile.verify(...)` to check the class file after transformation, and still test linkage and application behavior afterward.

## References

- [JEP 457: Class-File API (Preview, JDK 22)](https://openjdk.org/jeps/457)
- [JEP 466: Class-File API (Second Preview, JDK 23)](https://openjdk.org/jeps/466)
- [JEP 484: Class-File API (Final, JDK 24)](https://openjdk.org/jeps/484)
- [Java SE 27 API — `ClassFile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [Java SE 27 API — `ClassTransform`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassTransform.html)
- [Java SE 27 API — `MethodTransform`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodTransform.html)
- [Java SE 27 API — `CodeTransform`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeTransform.html)
- [Java SE 27 API — `ClassFileTransform`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileTransform.html)
- [Java SE 27 API — `CodeBuilder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html)
- [Java SE 27 API — `InvokeInstruction`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/instruction/InvokeInstruction.html)
