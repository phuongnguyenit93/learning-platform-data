# MethodTransform, CodeTransform, and Transformation Scope

> Updated 29-11-2026. The Class-File API has been stable since JDK 24 under JEP 484. `MethodTransform` and `CodeTransform` in JDK 27 are official Java SE APIs, requiring neither `--enable-preview` nor a separate module because they belong to `java.base`.

When transforming bytecode, you need to choose the right level of the structure being modified. A method consists of components such as access flags, annotations, parameter metadata, exception declarations, and the `Code` body. The body itself contains instructions, labels, exception handlers, debug information, and several other attributes.

`MethodTransform` operates on the components of a method. `CodeTransform` operates deeper, only on the elements inside the `Code` attribute. Choosing the right scope helps preserve unrelated metadata and avoids accidentally altering the method's contract.

## 1. Structure and Scope of Transforms

The Class-File API represents a class file as nested models. Transformation scope can be visualized as follows:

```text
ClassModel
  └─ ClassTransform
       └─ MethodModel
            └─ MethodTransform
                 ├─ AccessFlags
                 ├─ MethodParametersAttribute
                 ├─ RuntimeVisibleAnnotationsAttribute
                 ├─ ExceptionsAttribute
                 ├─ SignatureAttribute
                 └─ CodeModel
                      └─ CodeTransform
                           ├─ Instruction
                           ├─ LabelTarget
                           ├─ ExceptionCatch
                           ├─ LineNumber
                           ├─ LocalVariable
                           └─ StackMapTableAttribute
```

| API | Input | Processing Scope | Target Builder |
| --- | --- | --- | --- |
| `ClassTransform` | `ClassElement` | Class-level elements, including methods, fields, and class attributes | `ClassBuilder` |
| `MethodTransform` | `MethodElement` | Elements of a method, including flags, metadata, and `CodeModel` if present | `MethodBuilder` |
| `CodeTransform` | `CodeElement` | Instructions, pseudo-instructions, and attributes inside a method body | `CodeBuilder` |

Both `MethodTransform` and `CodeTransform` are functional interfaces. Each transform receives a builder and an element; the transform decides whether to keep the element, replace it with another element, emit multiple elements, or drop it.

## 2. MethodModel and MethodElement

`MethodModel` describes a method in a class file. You can retrieve methods from `ClassModel.methods()` or receive `MethodModel` while traversing class elements.

A `MethodModel` can be read through accessors or traversed as a `CompoundElement<MethodElement>`. Commonly used members include:

- `methodName()`: method name.
- `methodType()`: method descriptor.
- `methodTypeSymbol()`: descriptor in `MethodTypeDesc` form.
- `flags()`: access flags.
- `code()`: `Optional<CodeModel>`, empty for methods without a code body such as `abstract` or `native` methods.
- `attributes()`: attributes attached to the method.

`MethodElement` is the marker interface for elements inside a method. Common types include `AccessFlags`, `CodeModel`, `ExceptionsAttribute`, `MethodParametersAttribute`, `RuntimeVisibleAnnotationsAttribute`, `RuntimeInvisibleAnnotationsAttribute`, `SignatureAttribute`, `DeprecatedAttribute`, `SyntheticAttribute`, and `UnknownAttribute`.

`AccessFlags` appears exactly once when traversing a method. `CodeModel` appears only if the method has a `Code` attribute. Therefore, a `MethodTransform` must handle the fact that not every method has a body to process.

## 3. MethodTransform Processes All Components of a Method

`MethodTransform` is a transform over a stream of `MethodElement` items. Use it when you need to operate at the method level, for example:

- Keeping, replacing, or removing a method attribute.
- Adjusting access flags within the limits allowed by the builder.
- Processing `CodeModel` through a `CodeTransform`.
- Performing a final action after all method elements have been traversed.

Useful factory methods:

| API | Purpose |
| --- | --- |
| `MethodTransform.ACCEPT_ALL` | Forwards all method elements to the builder |
| `MethodTransform.dropping(predicate)` | Forwards elements not matching the predicate; drops matching elements |
| `MethodTransform.transformingCode(codeTransform)` | Transforms `CodeModel` using `CodeTransform`, forwarding other method elements |
| `MethodTransform.endHandler(consumer)` | Forwards elements and invokes the consumer when method transformation finishes |
| `MethodTransform.ofStateful(supplier)` | Creates a transform with isolated state for each traversal |
| `andThen(next)` | Chains the current transform with the next transform |

### Example: Dropping Parameter Name Metadata of a Method

`MethodParametersAttribute` stores parameter names and flags. If a tool only wants to strip this metadata from a method, it can use `MethodTransform.dropping(...)`:

```java
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodTransform;
import java.lang.classfile.MethodParametersAttribute;

MethodTransform removeParameterNames = MethodTransform.dropping(
        element -> element instanceof MethodParametersAttribute);

ClassTransform transformCreateMethod = ClassTransform.transformingMethods(
        method -> method.methodName().equalsString("create"),
        removeParameterNames);
```

`ClassTransform.transformingMethods(predicate, methodTransform)` applies `MethodTransform` only to the method named `create`. Other methods and other class-level elements are forwarded intact.

Dropping `MethodParametersAttribute` does not change the method descriptor and does not alter how the JVM invokes the method. However, reflection may no longer provide parameter names compiled into the class file; `Parameter.isNamePresent()` may return `false`. Frameworks that rely on parameter names for data binding can be affected. Only strip metadata when you understand its consumers.

### Limits of MethodBuilder

`MethodBuilder` supports building a code body with `withCode(...)`, transforming a code body with `transformCode(...)`, and setting access flags with `withFlags(...)`. The `ACC_STATIC` flag cannot be changed after the builder has been created because doing so could break consistency with data already supplied to the builder.

`MethodTransform` processes the elements of an existing method; it is not a general tool for renaming a method or changing its descriptor. Such changes require recreating the method at the `ClassBuilder` level and updating call sites, method handles, reflection metadata, generic signatures, and other related components.

## 4. CodeModel and CodeElement

`CodeModel` describes a method's body—that is, its `Code` attribute. `CodeModel` is a `CompoundElement<CodeElement>` and can be accessed via `MethodModel.code()`.

`CodeElement` falls into three main groups:

1. **Instructions:** executable bytecode instructions such as load/store, arithmetic, invoke, branch, return, throw, and type checks.
2. **Pseudo-instructions:** elements representing structure or positions in code, such as label targets, line numbers, local variable scopes, and exception handlers.
3. **Attributes:** metadata attached to code such as the stack map table, type annotations, or unknown attributes.

The ordering of instructions and certain pseudo-instructions is significant. If you move or remove an element, you must ensure branch targets, exception ranges, local variable scopes, and stack maps still match the new bytecode.

## 5. CodeTransform Processes Only the Method Body

`CodeTransform` is a transform over a stream of `CodeElement` items. Use it when you want to modify instructions or metadata inside `CodeModel`, such as:

- Replacing one method call with another call that shares a compatible contract.
- Inserting or removing an instruction.
- Changing how a constant or operation is handled.
- Adjusting labels, branches, or parts of code metadata when needed.

`CodeTransform` does not handle the method name, descriptor, access flags, method-level annotations, or `ExceptionsAttribute`. Those elements fall under the scope of `MethodTransform`.

Commonly used factory methods:

| API | Purpose |
| --- | --- |
| `CodeTransform.ACCEPT_ALL` | Forwards all code elements |
| `CodeTransform.endHandler(consumer)` | Calls the consumer when code transformation finishes |
| `CodeTransform.ofStateful(supplier)` | Creates a transform with separate state for each traversal |
| `andThen(next)` | Chains multiple code transforms |

`CodeBuilder` provides factory methods named after bytecode mnemonics, such as `aload`, `invokevirtual`, `invokestatic`, `branch`, `return_`, and `athrow`. When emitting new instructions, ensure operand stack order and data types match the instruction signature.

## 6. Key Rule: Forward Unmodified Elements

When writing a custom transform, if you do not want to modify an element, you must forward it to the builder using `builder.with(element)`.

```java
CodeTransform keepAll = (builder, element) -> builder.with(element);
```

If a transform takes no action on an element, that element is omitted from the output. This is the most important rule when writing transforms as lambdas.

Example of a transform that replaces `iconst_0` with `iconst_1` while preserving all other elements:

```java
import java.lang.classfile.CodeTransform;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeBuilder;
import java.lang.classfile.instruction.ConstantInstruction;
import java.lang.classfile.Opcode;

CodeTransform replaceZeroWithOne = (builder, element) -> {
    if (element instanceof ConstantInstruction constant
            && constant.opcode() == Opcode.ICONST_0) {
        builder.iconst_1();
    } else {
        builder.with(element);
    }
};
```

The transform above merely illustrates the rule for replacing a single instruction. In a real class file, only apply such a change if altering the constant does not break business results or control logic. Other elements such as labels, exception handlers, line numbers, and stack maps are forwarded.

## 7. Combining MethodTransform and CodeTransform

A common case is transforming calls only inside the body of a specific method. You can combine two transform levels:

1. `CodeTransform` identifies and replaces the instructions to modify.
2. `MethodTransform.transformingCode(...)` scopes the code transform to a single method.
3. `ClassTransform.transformingMethods(predicate, ...)` selects the method to process in the class.

The following example redirects static calls from `example.Foo` to `example.Bar`, only inside the method `run`:

```java
import java.lang.classfile.ClassTransform;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.MethodTransform;
import java.lang.classfile.Opcode;
import java.lang.classfile.instruction.InvokeInstruction;
import java.lang.constant.ClassDesc;

class RedirectStaticCalls {
    private static final ClassDesc BAR = ClassDesc.of("example.Bar");

    static CodeTransform redirectFooToBar() {
        return (builder, element) -> {
            if (element instanceof InvokeInstruction invoke
                    && invoke.opcode() == Opcode.INVOKESTATIC
                    && invoke.owner().name().equalsString("example/Foo")) {
                builder.invokestatic(
                        BAR,
                        invoke.name().stringValue(),
                        invoke.typeSymbol(),
                        invoke.isInterface());
            } else {
                builder.with(element);
            }
        };
    }

    static ClassTransform transformRunMethod() {
        MethodTransform methodTransform =
                MethodTransform.transformingCode(redirectFooToBar());

        return ClassTransform.transformingMethods(
                method -> method.methodName().equalsString("run"),
                methodTransform);
    }
}
```

The example preserves the called method name, method descriptor, and interface/class flag from the original instruction. `example.Bar` must actually provide a static method with a compatible descriptor. If the signature or return type is incompatible, the bytecode may fail the verifier or fail during linking/execution.

### Shorter Way When Transforming Only Method Bodies

If you do not need to process other components of the method, you can use the `ClassTransform.transformingMethodBodies(...)` overload directly:

```java
ClassTransform transformRunBody = ClassTransform.transformingMethodBodies(
        method -> method.methodName().equalsString("run"),
        RedirectStaticCalls.redirectFooToBar());
```

Both approaches have the same code-body scope. Going through `MethodTransform` is useful when the same transformation also needs to handle metadata or other method elements. `transformingMethodBodies` is more concise when only the code needs to be changed.

## 8. Transforming Multiple Methods or All Methods

You can omit the predicate to apply the transform to every method that has a `CodeModel`:

```java
ClassTransform transformAllMethodBodies =
        ClassTransform.transformingMethodBodies(
                RedirectStaticCalls.redirectFooToBar());
```

Or use `ClassTransform.transformingMethods(methodTransform)` when you need to process all elements of every method.

Choose the narrowest scope that meets your requirements. For example, if you only need to instrument `run`, do not transform every method in the class. Restricting scope avoids unintentionally modifying constructors, class initializers, bridge methods, synthetic methods, or framework-generated methods.

## 9. Composition with andThen

`andThen(...)` composes the current transform with the next transform. Elements sent to the builder by the first transform become the input of the next transform.

For example, you can compose two code edits:

```java
CodeTransform first = ...;   // A valid CodeTransform
CodeTransform second = ...;  // A valid CodeTransform

CodeTransform combined = first.andThen(second);
```

Composition lets multiple transforms run sequentially without materializing an intermediate class file after each step. Keep in mind that the second transform sees the output elements emitted by the first transform, not necessarily the original elements. Therefore, if the first transform replaces or removes an instruction, the subsequent transform receives that post-change state.

The API implements `andThen(...)` via chained builders. Ordinarily, you should not override this method yourself in application-defined transforms.

## 10. Stateful Transforms and Start/End Handling

A transform may need to remember information encountered during traversal, such as whether an annotation has been seen or whether the first instruction has already been processed. `ofStateful(...)` takes a `Supplier` that creates a new transform for each traversal:

```java
CodeTransform stateful = CodeTransform.ofStateful(() -> {
    class State {
        boolean foundCall;
    }

    State state = new State();

    return (builder, element) -> {
        if (element instanceof InvokeInstruction) {
            state.foundCall = true;
        }
        builder.with(element);
    };
});
```

State is freshly allocated for each traversal, avoiding shared mutable state across multiple methods or multiple reuses of the transform. If you hold mutable state inside a singleton transform and reuse it across multiple classes, results can depend on previous processing order.

`atStart(builder)` and `atEnd(builder)` are hooks in the transform lifecycle. They run before and after traversing member elements. The `endHandler(...)` factory methods create a transform that forwards elements and executes a final action.

Note: `endHandler` marks the end of the transformation process while building the class file; it does not mean that code inserted there will automatically execute at the end of every method invocation. To instrument every return path or every exception path in a method, you must analyze control flow and insert instructions on the corresponding branches.

## 11. Constraints When Modifying CodeElement

CodeTransform can change the order and contents of code elements, but the bytecode must still conform to JVM structure rules:

- **Operand stack:** new instructions must consume the right number and types of operands; merge points must have compatible stack states.
- **Return type:** return opcodes must match the method descriptor.
- **Branches and labels:** when deleting or replacing an instruction with a label target, ensure every branch still points to a valid position.
- **Exception handlers:** start/end/handler labels must continue to describe the protected region properly.
- **Local variables:** slots and label scopes must match the variables used after transformation.
- **Stack maps:** control-flow changes may require recomputing stack maps; the hierarchy resolver must be able to see the relevant types.
- **Debug metadata:** line numbers and local variable tables may no longer reflect source lines accurately if instructions are moved.
- **Custom/unknown attributes:** attributes referencing offsets or labels may need an appropriate mapper or must be dropped under an explicit policy.

Do not replace an instruction based solely on opcode name while ignoring its descriptor, operand types, owner, invoke kind, or interface flag. In particular, replacing `invokestatic` with `invokevirtual` is not an equivalent change because it changes how the JVM obtains the receiver and resolves the method.

## 12. Transformation Scope and What Is Not Updated Automatically

A `CodeTransform` only modifies a single `CodeModel`; it does not automatically update other methods that call this method. A `MethodTransform` only processes one method model; it does not automatically locate every class referencing the method.

For example:

- Renaming a method requires updating all invocations, method handles, bootstrap arguments, reflection strings, framework configurations, and related metadata.
- Changing a descriptor requires updating callers and rechecking overload resolution, bridge methods, and generic signatures.
- Removing annotations can alter the behavior of dependency injection, ORM, validation, serialization, or proxy frameworks.
- Modifying method code while dropping line numbers or local variable metadata can cause debuggers and profilers to display less accurate information.

Therefore, before transforming, determine whether the requirement affects only a single method body or changes the public contract of the method/class. If the contract changes, you must design a pipeline that updates the entire dependency graph and runs integration tests.

## 13. Verifying the Class File After Transformation

After generating the new bytes, verify the class file and test it in the target runtime environment:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.util.List;

static byte[] transformAndVerify(ClassModel model, ClassTransform transform) {
    ClassFile classFile = ClassFile.of();
    byte[] output = classFile.transformClass(model, transform);

    List<VerifyError> errors = classFile.verify(output);
    if (!errors.isEmpty()) {
        throw new IllegalStateException("Bytecode verification failed: " + errors);
    }

    return output;
}
```

`ClassFile.verify(...)` helps detect verifier errors in the generated class file. It does not prove that the class can link against every dependency or that business behavior remains correct. You still need to load the class with the target class loader, run tests for modified branches, and verify frameworks that consume method metadata.

## 14. Status Across Java Versions

| JDK | JEP | Class-File API Status |
| --- | --- | --- |
| 22 | [JEP 457](https://openjdk.org/jeps/457) | Preview 1 |
| 23 | [JEP 466](https://openjdk.org/jeps/466) | Preview 2 |
| 24 | [JEP 484](https://openjdk.org/jeps/484) | Stable, included in Java SE |
| 25–27 | — | Stable API; use directly without enabling preview |

Java 23 was the second preview round of the Class-File API. With JDK 27, use the stable `java.lang.classfile` package in `java.base`. Do not pass `--enable-preview`, do not pass `--add-modules`, and do not use old preview APIs from JDK 22/23.

## References

- [JEP 466 — Class-File API (Second Preview), JDK 23](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API, JDK 24](https://openjdk.org/jeps/484)
- [MethodTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodTransform.html)
- [MethodElement — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodElement.html)
- [MethodModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodModel.html)
- [MethodBuilder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/MethodBuilder.html)
- [CodeTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeTransform.html)
- [CodeElement — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeElement.html)
- [CodeModel — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeModel.html)
- [CodeBuilder — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/CodeBuilder.html)
- [ClassTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassTransform.html)
- [ClassFileTransform — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFileTransform.html)
