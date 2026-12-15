# `ClassTransform` and Preserving Unmodified Elements

## Objectives

After this lesson, you will be able to:

- Explain how `ClassTransform` processes the elements of a class file.
- Preserve elements outside the scope of transformation using `builder.with(element)`.
- Recognize why taking no action in a transform is equivalent to dropping the element.
- Choose helpers such as `transformingMethods`, `transformingMethodBodies`, `dropping`, and `andThen` to reduce boilerplate.
- Write a transformation that affects only selected methods or instructions.
- Verify the output class file and consider attributes when the class structure changes.

## Status of the Class-File API in Modern Java

The Class-File API resides in the `java.lang.classfile` package, providing a standard API to read, generate, and transform `.class` files. This API was introduced as a preview in JDK 22 via JEP 457, previewed a second time in JDK 23 via JEP 466, and became a stable API in JDK 24 via JEP 484.

`ClassTransform`, `CodeTransform`, `MethodTransform`, `FieldTransform`, and `ClassFile.transformClass(...)` are all part of the stable API as of JDK 24. On JDK 24 and later, neither `--enable-preview` nor `--add-exports` is needed to use them. The examples in this lesson use the current Java SE 27 API.

| Version | JEP | Status |
|---|---|---|
| JDK 22 | JEP 457 | First preview. |
| JDK 23 | JEP 466 | Second preview. |
| JDK 24 onward | JEP 484 | Stable API in `java.base`. |

Because the API evolved during its preview period, do not copy JDK 22 or 23 examples verbatim without checking current signatures. When writing new code, use `java.lang.classfile` from JDK 24+.

## What Elements Does `ClassTransform` Work With?

A class file consists of many elements: access flags, superclass, interfaces, fields, methods, and attributes. Each method in turn contains elements such as access flags, a descriptor, attributes, and a `CodeAttribute`; inside the code are instructions, labels, exception handlers, and debug information.

The Class-File API represents these elements through models such as `ClassModel`, `MethodModel`, and `CodeModel`. `ClassTransform` receives each `ClassElement` along with a `ClassBuilder`. The transform decides whether that element will be emitted into the new class file, replaced with different content, or dropped.

```mermaid
flowchart TD
    A[Input ClassModel] --> B[ClassTransform]
    B --> C{Element needs modification?}
    C -->|No| D[builder.with element]
    C -->|Yes| E[Emit new element to builder]
    C -->|Should be dropped| F[Emit no element]
    D --> G[ClassBuilder]
    E --> G
    F --> G
    G --> H[New class file]
```

A crucial detail of the API is that **a custom transform does not automatically retain elements**. For each element passed to `accept(builder, element)`, if you do not want to modify it, you must call `builder.with(element)`. If no operation is performed on the builder, that element is omitted from the result.

## The Key Rule: If Not Modifying, Call `builder.with(element)`

`ClassTransform` is a functional interface. Therefore, it can be written as a lambda:

```java
ClassTransform keepAll = (builder, element) -> {
    builder.with(element);
};
```

This is a transform that leaves elements unchanged. The API also provides `ClassTransform.ACCEPT_ALL` for this purpose:

```java
ClassTransform keepAll = ClassTransform.ACCEPT_ALL;
```

Compare the two behaviors:

```java
// Keep the element unchanged in the new class file.
ClassTransform keep = (builder, element) -> builder.with(element);

// Do not emit the element to the builder: the element will be dropped.
ClassTransform drop = (builder, element) -> {
    // Do not call builder.with(element) and do not emit a replacement.
};
```

Do not confuse not throwing an exception with preserving data. Inside a transform, only elements sent to the builder appear in the output. When replacing an element, the transform must emit the replacement element—and emit it only once if a strict one-to-one replacement is intended.

## Example: Removing Only One Method While Keeping the Rest

Suppose you need to remove the method named `legacyEntry` from a class. All fields, attributes, other methods, and remaining class elements must be preserved:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;

ClassTransform removeLegacyEntry = (builder, element) -> {
    if (element instanceof MethodModel method
            && method.methodName().stringValue().equals("legacyEntry")) {
        return; // Do not pass this method to the builder: drop it.
    }

    builder.with(element); // Keep all other elements.
};

ClassFile classFile = ClassFile.of();
ClassModel model = classFile.parse(inputPath);
byte[] output = classFile.transformClass(model, removeLegacyEntry);
```

This example illustrates the core transform mechanism; `inputPath` is a `Path` pointing to the `.class` file to process. Checking the method name is merely the selection criterion. Before removing a method in a real application, confirm that no code, reflection, framework, or library still depends on it. If callers still exist, the class can still be written out, but the application may encounter `NoSuchMethodError` during linking or execution.

The `return` statement skips only the `MethodModel` currently being inspected. For every other element, `builder.with(element)` places it into the new class file. If you omit that line, fields, attributes, and non-matching methods will also be dropped.

## Selective Transformation with Built-in Helpers

In practice, you often only need to change a small part of a class file. The helpers on `ClassTransform` already forward elements outside the transformation scope to the builder automatically.

| Helper | Scope of Effect | Automatically Forwarded |
|---|---|---|
| `transformingFields(FieldTransform)` | `FieldModel` elements. | Other class elements. |
| `transformingMethods(MethodTransform)` | `MethodModel` elements. | Other class elements. |
| `transformingMethods(filter, transform)` | Only methods matching the predicate. | Non-matching methods and other class elements. |
| `transformingMethodBodies(CodeTransform)` | Code bodies of methods that have code. | Class elements and method elements outside the code body. |
| `transformingMethodBodies(filter, transform)` | Code bodies of methods matching the predicate. | Non-matching methods and other class elements. |
| `dropping(filter)` | Elements matching the predicate are dropped. | Non-matching elements are kept. |

Example using `dropping` to remove a method named `legacyEntry`:

```java
ClassTransform removeLegacyEntry = ClassTransform.dropping(
    element -> element instanceof MethodModel method
        && method.methodName().stringValue().equals("legacyEntry")
);
```

This helper keeps elements that do not match the condition. When writing a manual lambda, you must call `builder.with(element)` yourself for the branch to keep; when using a built-in helper, forwarding is already handled by the helper.

## Practical Example: Redirecting a Static Call in a Method

Suppose the class `Client` has a method `callFoo()` that invokes a static method in `com.example.Foo`. You need to redirect that call to `com.example.Bar`, while preserving all other instructions, other methods, and class metadata.

First, write a `CodeTransform` that processes the stream of `CodeElement` items:

```java
import java.lang.classfile.CodeTransform;
import java.lang.classfile.Opcode;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;

private static final ClassDesc BAR =
    ClassDesc.of("com.example.Bar");

CodeTransform redirectFooCalls = (builder, element) -> {
    if (element instanceof InvokeInstruction call
            && call.opcode() == Opcode.INVOKESTATIC
            && call.owner().name().stringValue().equals("com/example/Foo")) {

        builder.invokestatic(
            BAR,
            call.name().stringValue(),
            call.typeSymbol(),
            call.isInterface()
        );
    } else {
        builder.with(element); // Keep other instructions or code elements.
    }
};
```

The replacement branch emits a new `invokestatic` call whose owner is `Bar`, preserving the method name, method descriptor, and whether the owner is an interface or a class. The other branch calls `builder.with(element)`, so non-matching instructions, labels, exception handlers, and other code elements continue into the new code.

Next, lift the `CodeTransform` into a `ClassTransform` and apply it only to the method named `callFoo`:

```java
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;

ClassTransform transformClient =
    ClassTransform.transformingMethodBodies(
        method -> method.methodName().stringValue().equals("callFoo"),
        redirectFooCalls
    );
```

This helper expands the transformation only down into the code body of matching methods. Fields, attributes, other methods, and remaining class elements are forwarded automatically. Inside `CodeTransform` itself, you still must keep every unmodified code element via `builder.with(element)`.

To apply it to a class file:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

static void rewrite(Path input, Path output) throws IOException {
    ClassFile classFile = ClassFile.of();
    ClassModel model = classFile.parse(input);

    byte[] transformed = classFile.transformClass(model, transformClient);
    List<VerifyError> errors = classFile.verify(transformed);

    if (!errors.isEmpty()) {
        throw new IllegalStateException(errors.toString());
    }

    Files.write(output, transformed);
}
```

In a complete application, place the import declarations, the `BAR` field, `redirectFooCalls`, and `transformClient` inside the same utility class. `Foo` and `Bar` must provide a corresponding static method with the same name and descriptor; otherwise, the class may fail to link or run properly even if transformation and file writing succeed. Also ensure that the new owner type matches `call.isInterface()`.

## Composing Multiple Transforms with `andThen`

`andThen` lets you chain transforms at the same level. The output of the preceding transform is fed as input to the next transform, avoiding the need to materialize and re-parse an intermediate class model.

```java
ClassTransform transform = firstTransform
    .andThen(secondTransform)
    .andThen(thirdTransform);

byte[] output = classFile.transformClass(model, transform);
```

Order matters: `secondTransform` receives the elements emitted by `firstTransform`; `thirdTransform` receives the output of the second transform. When combining multiple steps, check whether an earlier step accidentally drops an element that a later step needs to process.

If a transform needs to maintain state while traversing elements, you can use `ClassTransform.ofStateful(supplier)`. The supplier is invoked to create a fresh transform instance for each transformation run. This prevents sharing mutable state from one traversal to another when reusing a transform.

`ClassTransform.endHandler(finisher)` is a helper that forwards elements to the builder and invokes a final callback upon completion. It is useful when you need to append or finalize content at the end of a transformation pass without writing the forwarding branch for every element yourself.

## Preserving Attributes and Understanding the Limits of Preservation

`builder.with(element)` preserves the element passed to the builder at the model level. That does not mean the output bytes must be identical to the input bytes. The Class-File API may rebuild the constant pool, reorder or re-encode structures, and update required indices. Therefore, compare the preserved structure and behavior rather than relying on byte-for-byte comparison.

Attributes require special attention. Some attributes depend on the constant pool or labels that the API can update. Other attributes depend on information that the API does not fully track, such as an index into the class's interfaces list. `ClassFile.AttributesProcessingOption` controls how such attributes are handled:

| Option | Behavior |
|---|---|
| `PASS_ALL_ATTRIBUTES` | Keeps all original attributes as-is; this is the default. |
| `DROP_UNKNOWN_ATTRIBUTES` | Drops attributes with `UNKNOWN` data dependency stability. |
| `DROP_UNSTABLE_ATTRIBUTES` | Drops attributes with `UNSTABLE` dependency stability or higher. |

Example explicitly configuring attribute retention:

```java
ClassFile classFile = ClassFile.of(
    ClassFile.AttributesProcessingOption.PASS_ALL_ATTRIBUTES
);
```

`PASS_ALL_ATTRIBUTES` preserves original attributes, but it does not prove that every attribute remains semantically valid after a transformation that alters the data referenced by that attribute. If you change structural elements such as methods, interfaces, code offsets, or annotations, evaluate attributes that depend on those structures and choose an appropriate policy. When you need to drop attributes whose correctness cannot be guaranteed, consider `DROP_UNKNOWN_ATTRIBUTES` or `DROP_UNSTABLE_ATTRIBUTES` and document the effect in your transformation tool.

## Verifying the Class File After Transformation

After transforming, you should check at least three classes of issues:

1. **Class file structure:** call `ClassFile.verify(byte[])` to obtain a list of `VerifyError` instances; an empty list means the API detected no verification errors within the scope of its checks.
2. **Symbolic reference linking:** check whether new classes, methods, fields, and descriptors exist, have the right visibility, and use the right invocation kind.
3. **Runtime behavior:** run tests or load the class in the target environment to catch linkage, access, bootstrap, or business-behavior discrepancies.

`verify()` does not replace runtime testing. A method reference can be well-formed in bytecode yet point to a method that does not exist in the target class; that error may only surface when the JVM resolves the reference.

To inspect bytecode before and after transformation, you can use `javap` bundled with the JDK:

```bash
javap -c -v -p -classpath output com.example.Client
```

`-c` displays bytecode, `-v` displays detailed information such as the constant pool and attributes, and `-p` shows non-public members as well. `javap` is an inspection tool; it does not replace `ClassTransform` when generating a new class file.

## Common Mistakes

- **Forgetting `builder.with(element)`:** any element not emitted will be dropped. Always include a branch that keeps unmodified elements.
- **Handling only instructions and forgetting other code elements:** the code stream also contains labels, exception handlers, and debug information; retain non-matching elements with `builder.with(element)`.
- **Using a helper and also forwarding redundantly:** `transformingMethodBodies`, `transformingMethods`, and `dropping` already forward out-of-scope elements automatically; read the helper's contract to avoid emitting an element twice.
- **Replacing an invocation with the wrong descriptor:** the target method must be compatible in name, parameter types, return type, and invocation kind.
- **Assuming a successful transform means the class will run:** you still need to verify, check symbolic references, and run runtime tests.
- **Assuming every attribute is automatically safe:** `PASS_ALL_ATTRIBUTES` keeps attributes intact but cannot validate every semantic reference after structural changes.
- **Using JDK 22/23 preview APIs:** from JDK 24 onward, use the stable API in `java.lang.classfile` without preview flags.

## Conclusion

`ClassTransform` transforms a class file by processing each `ClassElement` and emitting results to a `ClassBuilder`. The core rule is: if an element does not need modification, call `builder.with(element)`; if neither the element nor a replacement is emitted, it will be removed from the output. Helpers such as `transformingMethodBodies`, `transformingMethods`, and `dropping` automatically forward elements outside their scope. The Class-File API has been stable since JDK 24, so it can be used directly in modern projects without enabling preview features. After transforming, verify the bytecode, attributes, linkage, and runtime behavior to ensure the new class file still satisfies the application's contract.

## References

- [JEP 457: Class-File API (Preview)](https://openjdk.org/jeps/457) — first preview in JDK 22.
- [JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466) — second preview in JDK 23.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — API finalization in JDK 24.
- [Java SE 27 API — `ClassTransform`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassTransform.html) — helpers, `ACCEPT_ALL`, `dropping`, `transformingMethodBodies`, `andThen`, and `ofStateful`.
- [Java SE 27 API — `ClassFileTransform`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileTransform.html) — the `builder.with(element)` rule and how omitting emission drops elements.
- [Java SE 27 API — `ClassFile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html) — parsing, transforming, verifying, and options of the Class-File API.
- [Java SE 27 API — `ClassFile.AttributesProcessingOption`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.AttributesProcessingOption.html) — policies for retaining or dropping attributes after transformation.
- [Java SE 27 API — `CodeTransform`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeTransform.html) — transforming `CodeElement` items and applying to method bodies.
- [Java SE 27 API — `CodeBuilder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html) — methods for emitting instructions into a code builder.
