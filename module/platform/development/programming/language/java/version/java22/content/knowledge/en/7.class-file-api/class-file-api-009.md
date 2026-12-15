# Injecting Logging or Timing into Bytecode While Preserving Method Behavior

The Class-File API enables reading, generating, and transforming Java class files using the standard JDK API. You can use this API to insert logging or timing calls into method bodies without manually rewriting all the bytecode.

A common example is measuring the execution time of the @@BT@@calculate@@BT@@ method: record the start time upon entering the method, compute the elapsed time before each return instruction, and send the result to a helper. The original instructions remain intact; the return value stays on the operand stack and is returned as before.

The Class-File API was in preview in Java 22 and Java 23, and then became a stable API in Java 24 under JEP 484. When applying it on modern JDKs, use the finalized @@BT@@java.lang.classfile@@BT@@ package; preview features do not need to be enabled.

## 1. Main classes in the Class-File API

The Class-File API models a class file as models and elements:

| Component | Role |
|---|---|
| @@BT@@ClassFile@@BT@@ | Creates a context for parsing and transforming class files |
| @@BT@@ClassModel@@BT@@ | Represents a parsed class file |
| @@BT@@MethodModel@@BT@@ | Represents a method, including metadata and code |
| @@BT@@CodeModel@@BT@@ | Represents the bytecode section in the Code attribute |
| @@BT@@ClassTransform@@BT@@ | Selects which class components to transform |
| @@BT@@CodeTransform@@BT@@ | Transforms each @@BT@@CodeElement@@BT@@ in a method body |
| @@BT@@CodeBuilder@@BT@@ | Emits new instructions and forwards original instructions |

The workflow typically has three steps:

@@BT@@@@BT@@@@BT@@mermaid
flowchart TD
    A["Read byte[] of class file"] --> B["ClassFile.parse"]
    B --> C["ClassModel"]
    C --> D["ClassTransform selects method"]
    D --> E["CodeTransform inserts instructions"]
    E --> F["ClassFile.transformClass"]
    F --> G["New class file byte[]"]
    G --> H["Verify and load transformed class"]
@@BT@@@@BT@@@@BT@@

@@BT@@ClassFile.transformClass(model, transform)@@BT@@ produces a new byte array. This call itself does not execute the class nor automatically replace a class already loaded by the JVM. Writing the file, loading it with a class loader, or integrating into a Java agent is a separate deployment step.

## 2. Example method to time

Suppose we have the following class:

@@BT@@@@BT@@@@BT@@java
package com.example;

public class PriceCalculator {

    public int calculate(int quantity, int unitPrice) {
        if (quantity <= 0 || unitPrice <= 0) {
            return 0;
        }

        return quantity * unitPrice;
    }
}
@@BT@@@@BT@@@@BT@@

When compiled, the @@BT@@calculate(int, int)@@BT@@ method has two return branches. We want to measure the time from when the method begins until immediately before each @@BT@@ireturn@@BT@@ instruction.

A helper that receives the method name and duration in nanoseconds:

@@BT@@@@BT@@@@BT@@java
package com.example;

public final class TimingLog {

    private TimingLog() {}

    public static void record(String methodName, long elapsedNanos) {
        // Send data to a logging or metrics system.
        // This helper must be designed not to throw exceptions outward.
    }
}
@@BT@@@@BT@@@@BT@@

In a real environment, the helper might write to a logger, metrics registry, or logging queue. Keep the helper short and ensure it does not throw exceptions outward so that logging errors do not alter the result of the method being measured.

## 3. Creating a CodeTransform to inject start and end timing

We need to store the start time in a new local variable. Upon encountering each return instruction, the transformer computes the elapsed time and calls @@BT@@TimingLog.record@@BT@@.

### Saving the start time in atStart

@@BT@@CodeTransform.atStart@@BT@@ is called before the original code elements are processed. You can use @@BT@@CodeBuilder.allocateLocal(TypeKind.LONG)@@BT@@ to request a new local slot, then call @@BT@@System.nanoTime()@@BT@@ and store the result:

@@BT@@@@BT@@@@BT@@java
int startTimeSlot = builder.allocateLocal(TypeKind.LONG);

builder.invokestatic(
    SYSTEM,
    "nanoTime",
    MethodTypeDesc.of(CD_long)
);
builder.lstore(startTimeSlot);
@@BT@@@@BT@@@@BT@@

When transforming an existing method, @@BT@@allocateLocal@@BT@@ allocates a new slot after the local region used by the original method. As a result, the added variable does not overwrite existing parameters or local variables.

### Inserting timing instructions before ReturnInstruction

@@BT@@ReturnInstruction@@BT@@ represents method return instructions, including returning @@BT@@void@@BT@@, integers, floating-point types, @@BT@@long@@BT@@, @@BT@@double@@BT@@, or references.

At this position, the method's return value is already on the operand stack. We push the helper's arguments on top of it, call the helper, and then forward the original return instruction:

@@BT@@@@BT@@@@BT@@java
if (element instanceof ReturnInstruction) {
    builder.loadConstant(methodName);

    builder.invokestatic(
        SYSTEM,
        "nanoTime",
        MethodTypeDesc.of(CD_long)
    );

    builder.lload(startTimeSlot);
    builder.lsub();

    builder.invokestatic(
        TIMING_LOG,
        "record",
        MethodTypeDesc.of(CD_void, CD_String, CD_long)
    );
}

builder.with(element);
@@BT@@@@BT@@@@BT@@

The sequence above produces a call of the form @@BT@@TimingLog.record(methodName, System.nanoTime() - startTime)@@BT@@.

@@BT@@builder.with(element)@@BT@@ forwards the original instruction. If the current element is @@BT@@ireturn@@BT@@, it is still emitted after the helper call.

The crucial point is that the return value is already sitting beneath the new arguments on the operand stack. Calling the helper consumes the method name and duration and returns @@BT@@void@@BT@@, so the original value remains on the stack for the return instruction to use. This approach applies to both primitive and reference return types.

## 4. Complete CodeTransform

The following code creates a transformer with its own state for each method body transformation:

@@BT@@@@BT@@@@BT@@java
package com.example;

import java.lang.classfile.CodeBuilder;
import java.lang.classfile.CodeElement;
import java.lang.classfile.CodeTransform;
import java.lang.classfile.TypeKind;
import java.lang.classfile.instruction.ReturnInstruction;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;

import static java.lang.constant.ConstantDescs.CD_String;
import static java.lang.constant.ConstantDescs.CD_long;
import static java.lang.constant.ConstantDescs.CD_void;

public final class TimingTransforms {

    private static final ClassDesc SYSTEM =
        ClassDesc.of("java.lang.System");

    private static final ClassDesc TIMING_LOG =
        ClassDesc.of("com.example.TimingLog");

    private TimingTransforms() {}

    public static CodeTransform measureNormalReturns(String methodName) {
        return CodeTransform.ofStateful(() -> new CodeTransform() {

            private int startTimeSlot;

            @Override
            public void atStart(CodeBuilder builder) {
                startTimeSlot = builder.allocateLocal(TypeKind.LONG);

                builder.invokestatic(
                    SYSTEM,
                    "nanoTime",
                    MethodTypeDesc.of(CD_long)
                );

                builder.lstore(startTimeSlot);
            }

            @Override
            public void accept(CodeBuilder builder, CodeElement element) {
                if (element instanceof ReturnInstruction) {
                    builder.loadConstant(methodName);

                    builder.invokestatic(
                        SYSTEM,
                        "nanoTime",
                        MethodTypeDesc.of(CD_long)
                    );

                    builder.lload(startTimeSlot);
                    builder.lsub();

                    builder.invokestatic(
                        TIMING_LOG,
                        "record",
                        MethodTypeDesc.of(CD_void, CD_String, CD_long)
                    );
                }

                // Keep the original code element unchanged.
                builder.with(element);
            }
        });
    }
}
@@BT@@@@BT@@@@BT@@

There are two important details:

- @@BT@@CodeTransform.ofStateful@@BT@@ takes a supplier that creates a new transformer for each code traversal. The @@BT@@startTimeSlot@@BT@@ variable therefore belongs individually to each method being transformed.
- @@BT@@atStart@@BT@@ runs once before the code elements; @@BT@@accept@@BT@@ processes each element and forwards elements that do not need modification using @@BT@@builder.with(element)@@BT@@.

In this example, the name @@BT@@measureNormalReturns@@BT@@ emphasizes that duration is only recorded when the method reaches a normal return instruction. If the method throws an exception before returning, the transformer does not record an end time for that call.

## 5. Selecting the method and transforming the class file

We use @@BT@@ClassTransform.transformingMethodBodies@@BT@@ to apply the CodeTransform only to the method to measure.

The example below selects only @@BT@@calculate(int, int)@@BT@@. The descriptor @@BT@@(II)I@@BT@@ means taking two @@BT@@int@@BT@@ parameters and returning @@BT@@int@@BT@@:

@@BT@@@@BT@@@@BT@@java
package com.example;

import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;

public final class InstrumentPriceCalculator {

    private InstrumentPriceCalculator() {}

    public static byte[] instrument(byte[] originalBytes) {
        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(originalBytes);

        ClassTransform transform =
            ClassTransform.transformingMethodBodies(
                method ->
                    method.methodName().stringValue().equals("calculate")
                    && method.methodType().stringValue().equals("(II)I"),
                TimingTransforms.measureNormalReturns("calculate")
            );

        return classFile.transformClass(model, transform);
    }
}
@@BT@@@@BT@@@@BT@@

If the class has multiple overloads with the same name, check the method descriptor as well to select only the exact signature. You can extend the predicate to skip constructors, static initializers, bridge methods, or synthetic methods if you do not want to measure those cases.

@@BT@@transformingMethodBodies@@BT@@ transforms only the code part of methods matching the predicate. Other methods and class components outside the transform scope are forwarded.

## 6. Writing and verifying the new class file

After obtaining the transformed byte array, you can write it to a separate output directory:

@@BT@@@@BT@@@@BT@@java
import java.nio.file.Files;
import java.nio.file.Path;

Path inputClassPath = Path.of("build/classes/com/example/PriceCalculator.class");
Path outputClassPath = Path.of("build/instrumented/com/example/PriceCalculator.class");

byte[] original = Files.readAllBytes(inputClassPath);

byte[] instrumented =
    InstrumentPriceCalculator.instrument(original);

Files.createDirectories(outputClassPath.getParent());
Files.write(outputClassPath, instrumented);
@@BT@@@@BT@@@@BT@@

Do not overwrite the original class on the first attempt. Keep the original for comparison and so you can roll back if the transformed class does not run properly.

JDK 24 provides @@BT@@ClassFile.verify(byte[])@@BT@@ to check a class file and return a list of verification errors:

@@BT@@@@BT@@@@BT@@java
import java.lang.classfile.ClassFile;
import java.util.List;

ClassFile classFile = ClassFile.of();

List<VerifyError> errors = classFile.verify(instrumented);

if (!errors.isEmpty()) {
    throw new IllegalStateException(
        "Invalid transformed class: " + errors
    );
}
@@BT@@@@BT@@@@BT@@

After the verification step, you should still load the class in a test environment and verify results across multiple execution paths. Structural class-file verification does not replace behavioral testing when running the application.

## 7. Why does this injection preserve the return value?

Consider the original method:

@@BT@@@@BT@@@@BT@@java
public int calculate(int quantity, int unitPrice) {
    return quantity * unitPrice;
}
@@BT@@@@BT@@@@BT@@

Before the @@BT@@ireturn@@BT@@ instruction, the original bytecode has already placed the result value on the operand stack. The transformer adds instructions to call the helper without popping or altering that value:

@@BT@@@@BT@@@@BT@@mermaid
flowchart TD
    A["Original bytecode computes result"] --> B["Push int result onto operand stack"]
    B --> C["Push method name and elapsed time"]
    C --> D["Call TimingLog.record"]
    D --> E["Original int value remains on stack"]
    E --> F["Original ireturn"]
@@BT@@@@BT@@@@BT@@

This preserves:

- Computations and conditional branches in the method body.
- The return value when going through a normal return path.
- Original instructions, because the transformer always calls @@BT@@builder.with(element)@@BT@@.
- Original exception propagation on paths that do not go through @@BT@@ReturnInstruction@@BT@@, because this transform pattern does not catch or replace exceptions.

However, instrumentation still introduces an extra method call and consumes time. To avoid altering observable results, the logging helper must not throw exceptions outward. If the helper throws an exception, that exception may replace the original return value. Logging can also cause extra allocations, I/O, or thread contention; design the helper to meet performance requirements.

## 8. Measuring timing when a method throws an exception

The @@BT@@measureNormalReturns@@BT@@ pattern only records duration for paths that end with a normal return. It does not record duration if an inner call throws an exception, if the method executes @@BT@@athrow@@BT@@, or if an exception escapes from another piece of code.

To measure both success and failure cases, you must add an exception handler wrapping the method body:

1. Record the start time before running the original code.
2. Place start and end labels for the protected region.
3. In the handler, store the original exception in a local variable.
4. Record the failure duration using a non-throwing helper.
5. Re-throw the exact original exception using @@BT@@athrow@@BT@@.

This is a more complex transformation because it must coordinate with the existing exception table, compiler-generated @@BT@@try/finally@@BT@@ bytecode, jump labels, and stack maps. You must carefully check handler ordering and ensure the original exception is not replaced. For basic needs, measuring normal return paths is usually an easier starting point to verify.

## 9. Limitations to note

| Issue | Impact and handling |
|---|---|
| Constructor | Do not insert helper calls before the constructor finishes initializing @@BT@@this@@BT@@ if the helper could observe an uninitialized object state |
| Method overloads | Filter by both name and descriptor to avoid mistakenly transforming methods with the same name |
| Abstract or native methods | Have no normal Code attribute in which to insert instructions |
| Exception paths | The pattern above only records duration on normal return paths |
| Logging helper | Must be accessible by the target class's class loader and module; should not throw exceptions |
| Local variables | Use @@BT@@allocateLocal@@BT@@ to avoid overwriting original slots |
| Operand stack | Keep the return value on the stack; the helper must have an exact descriptor and return @@BT@@void@@BT@@ |
| Class version and attributes | Inspect the class file after transformation, especially when processing classes with special structures or attributes |
| Performance | Accounts for extra @@BT@@nanoTime@@BT@@ calls, logging helper, and transformation overhead |
| Class loading | The ClassFile API produces a new byte array; a file write, class loader, or agent step is needed to use that class |

Do not transform constructors, synchronized methods, or methods with special lifecycles mechanically. For example, inserting logging before the return of a synchronized method still runs while the monitor is held; a slow helper can extend lock hold times. Consider the insertion point and the helper's impact on execution flow.

## 10. When should you use the Class-File API?

The Class-File API is suitable when you need to:

- Inject logging, tracing, or timing into compiled methods.
- Build bytecode analysis and transformation tools that run across modern JDK releases.
- Write class-file processors without depending on internal JDK packages.
- Transform only a subset of methods using a predicate while keeping other class components unchanged.
- Compose multiple CodeTransforms or ClassTransforms into reusable processing steps.

The Class-File API processes class-file structures; it does not itself provide a mechanism to install an agent or replace loaded classes. If you want to transform classes as the JVM loads them, integrate the transform step with an appropriate class-loading mechanism, such as the Java Instrumentation API or a custom class loader.

## Conclusion

The Class-File API allows inserting logging or timing by combining @@BT@@ClassTransform@@BT@@ and @@BT@@CodeTransform@@BT@@. With the timing pattern, @@BT@@atStart@@BT@@ stores the start time in a new local slot, while @@BT@@accept@@BT@@ inserts helper calls before @@BT@@ReturnInstruction@@BT@@s and forwards original instructions.

This approach preserves business instructions and return values on normal return paths, provided the logging helper does not throw exceptions. The basic pattern does not record duration for paths exiting via exceptions; supporting that case requires adding an exception handler and carefully checking the exception table.

The Class-File API was finalized in Java 24 under JEP 484. It is the standard API usable on modern JDKs for analyzing, generating, and transforming bytecode without relying on internal packages.

## References

- [JEP 457: Class-File API (Preview), JDK 22](https://openjdk.org/jeps/457)
- [JEP 466: Class-File API (Second Preview), JDK 23](https://openjdk.org/jeps/466)
- [JEP 484: Class-File API, JDK 24](https://openjdk.org/jeps/484)
- [Java SE 24 API — ClassFile](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [Java SE 24 API — ClassTransform](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassTransform.html)
- [Java SE 24 API — CodeTransform](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeTransform.html)
- [Java SE 24 API — CodeBuilder](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/CodeBuilder.html)
- [Java SE 24 API — ReturnInstruction](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/instruction/ReturnInstruction.html)
