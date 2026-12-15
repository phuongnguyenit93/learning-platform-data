# Structuring Bytecode Generators with Explicit Type Contracts (Java 15+)

## 1. The Problem: Generating Syntactically Valid Bytecode Is Not Enough

In Java, a *bytecode generator* can produce a `byte[]` array containing a class file and pass it to the JVM to define a class at runtime. Since **Java 15**, `MethodHandles.Lookup.defineHiddenClass` is a standard API for defining a **hidden class** from a class file: well suited for internal helper classes such as adapters, dynamically compiled expressions, or framework-generated implementations.

However, “producing a `.class` file” **does not mean** the generated class is usable. Failures can stem from:

- The class file's package name not matching the `Lookup`.
- A class file version incompatible with the runtime.
- Parameter or return type descriptors differing from the caller's expectation.
- The class missing an expected interface, constructor, or method.
- Invalid bytecode or violations of JVM verifier rules.
- The JVM accepting the class structure while the method **computes the wrong business result**.
- Improper `static` initialization, exception handling, or holding references to hidden classes with the wrong lifecycle.

A scalable solution is to place an **explicit type contract at the boundary between the code generator and the caller**. The generator must emit a class satisfying the contract; the definition/loading layer must verify the contract; the call site must use the exact published signature; and tests must verify both types and results.

A sound pipeline looks like:

~~~text
Business specification + Type contract
             |
             v
  Source / bytecode generator
             |
             v
     byte[] class file
             |
             v
Structural checks + version constraints
             |
             v
Lookup.defineHiddenClass(...)
             |
             v
Class<?> + Lookup + contract validation
             |
             v
instance / MethodHandle / typed API
             |
             v
        Actual behavior tests
~~~

**Key point:** `byte[]` is only the raw output of the generator. The true contract must express **which methods, parameters, return types, and accessibility guarantees the consumer can rely on**.

This lesson uses Java 15+ examples that remain applicable today. To avoid needing bytecode libraries outside the JDK, the sample program uses **`javax.tools.JavaCompiler` to compile Java source in memory into class bytes**, then calls `defineHiddenClass`. This is *one way to generate bytecode* through the compiler, **not directly emitting individual JVM instructions**. In larger projects, the byte-generation step can be swapped for ASM or Byte Buddy; the contract design, verification, and invocation layers remain the same.

## 2. What Should a Type Contract Contain?

Suppose the runtime wants to generate an operation that takes two integers and returns an integer. Instead of having the consumer invoke a method named `"apply"` and guess its signature, publish a Java interface:

~~~java
public interface IntBinaryOp {
    int apply(int left, int right);
}
~~~

This contract expresses:

1. **Operation name:** `apply`.
2. **Parameter count:** two.
3. **Parameter types:** `int, int`, Java's 32-bit primitives.
4. **Return type:** `int`.
5. **Invocation mechanism:** instance method through the interface; the implementation object must actually implement `IntBinaryOp`.
6. **Business constraints:** the interface alone does not specify rounding, overflow behavior, or error conditions; those require additional specification and tests.

The corresponding JVM method descriptor is `(II)I`. In the method handles API, this signature is represented by:

~~~java
MethodType expected = MethodType.methodType(
        int.class,
        int.class,
        int.class
);
~~~

`MethodType.methodType(returnType, parameterTypes...)` puts the **return type first**, followed by the parameter types. In this example, `expected` is `(int,int)int`.

**Two complementary layers of protection:**

- The `IntBinaryOp` interface establishes a **Java-level** contract: implementations must provide `int apply(int,int)`, checkable by both compiler and JVM.
- `MethodType` establishes an **invoke-level** contract: when using a `MethodHandle`, the consumer knows the exact parameter and return types rather than guessing from `Object`.

In complex frameworks, the specification may also include a contract version ID, nullability policy for reference types, checked exceptions, overflow handling rules, function purity, and thread-safety constraints. Parts **not expressed by the Java type system** must be documented as behavioral contracts and tested separately.

## 3. Separating Responsibilities into Testable Layers

Do not bundle everything into a single giant “generate code and invoke” function. A maintainable architecture separates:

| Layer | Input | Output / responsibility | Appropriate checks |
| --- | --- | --- | --- |
| **Contract** | Functional requirements | Interface, `MethodType`, behavioral rules | Compile-time API tests and contract tests. |
| **Generator** | Contract + configuration data | Class bytes `byte[]` | Generates valid bytes, matching class name/package, target class-file version. |
| **Definition** | Bytes + `Lookup` | Hidden class `Lookup` and `Class<?>` | `defineHiddenClass` succeeds, access rights are valid, link/verify errors handled. |
| **Validation** | `Class<?>` + contract | Determination that implementation is usable | `isAssignableFrom`, `findConstructor`, `findVirtual`/`MethodType`. |
| **Invocation** | Instance/handle + inputs | Result or controlled error | Exact descriptor, exact `invokeExact`, correct semantics. |
| **Lifecycle** | References to class, handle, and cache | Manages dynamic class lifecycle | Bounded caching, intentional initialization/unloading choices. |

In a real project, a generator might accept a specification object, such as:

~~~java
// Illustrative design API, not a standalone program.
interface BytecodeGenerator {
    byte[] generate(OperationContract contract);
}
~~~

Here `OperationContract` is a **project-defined domain type**, not a type built into the JDK. To make this API runnable, you must supply its concrete definition, versioning, validation, and implementations. The full example below uses a concrete Java interface instead of adding a hypothetical spec type.

**Important rule:** Every producer must agree on a single contract with its consumer. If the generator emits a different signature, fail at the **compile/verify/validation step** rather than silently coercing types or letting random errors surface later.

## 4. Complete Example: Generating Class Bytes in Memory and Enforcing a Type Contract

Goal: at runtime, generate a class implementing `IntBinaryOp`, invoke it both via the interface and via a `MethodHandle`, and use `Math.addExact` to catch integer overflow. The example uses standard Java 15 APIs with no external libraries.

Because `defineHiddenClass` requires class bytes describing a class in the **same package** as the `Lookup`, the example uses package `demo.codegen` for both the main class and the generated class.

### 4.1. Structure and Running the Program

Create a single file:

~~~text
demo/
  codegen/
    BytecodeContractDemo.java
~~~

Contents of **`demo/codegen/BytecodeContractDemo.java`**:

~~~java
package demo.codegen;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Locale;
import javax.tools.DiagnosticCollector;
import javax.tools.FileObject;
import javax.tools.ForwardingJavaFileManager;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class BytecodeContractDemo {
    public interface IntBinaryOp {
        int apply(int left, int right);
    }

    private static final String GENERATED_NAME =
            "demo.codegen.GeneratedAdder";

    private static final class Source extends SimpleJavaFileObject {
        private final String code;

        Source(String binaryName, String code) {
            super(URI.create("string:///" +
                    binaryName.replace('.', '/') +
                    Kind.SOURCE.extension), Kind.SOURCE);
            this.code = code;
        }

        @Override
        public CharSequence getCharContent(
                boolean ignoreEncodingErrors) {
            return code;
        }
    }

    private static final class Bytecode extends SimpleJavaFileObject {
        private final ByteArrayOutputStream buffer =
                new ByteArrayOutputStream();

        Bytecode(String binaryName, Kind kind) {
            super(URI.create("memory:///" +
                    binaryName.replace('.', '/') +
                    kind.extension), kind);
        }

        @Override
        public OutputStream openOutputStream() {
            return buffer;
        }

        byte[] getBytes() {
            return buffer.toByteArray();
        }
    }

    private static final class MemoryManager
            extends ForwardingJavaFileManager<StandardJavaFileManager> {
        private Bytecode output;

        MemoryManager(StandardJavaFileManager fileManager) {
            super(fileManager);
        }

        @Override
        public JavaFileObject getJavaFileForOutput(
                Location location,
                String className,
                JavaFileObject.Kind kind,
                FileObject sibling) throws IOException {
            if (!GENERATED_NAME.equals(className)
                    || kind != JavaFileObject.Kind.CLASS) {
                throw new IOException(
                        "Unexpected compiled class: " + className);
            }
            output = new Bytecode(className, kind);
            return output;
        }

        byte[] getClassBytes() {
            if (output == null) {
                throw new IllegalStateException(
                        "No class bytes were emitted");
            }
            return output.getBytes();
        }
    }

    static byte[] generateBytecode() throws IOException {
        String source = """
                package demo.codegen;
                public final class GeneratedAdder
                        implements BytecodeContractDemo.IntBinaryOp {
                    public GeneratedAdder() {}

                    @Override
                    public int apply(int left, int right) {
                        return Math.addExact(left, right);
                    }
                }
                """;

        JavaCompiler compiler =
                ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "Requires a JDK with JavaCompiler");
        }

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager standard =
                    compiler.getStandardFileManager(
                            diagnostics,
                            Locale.ROOT,
                            StandardCharsets.UTF_8);
                MemoryManager manager =
                    new MemoryManager(standard)) {

            List<String> options = List.of(
                    "--release", "15",
                    "-classpath",
                    System.getProperty("java.class.path"));

            Boolean ok = compiler.getTask(
                    null,
                    manager,
                    diagnostics,
                    options,
                    null,
                    List.of(new Source(GENERATED_NAME, source))
            ).call();

            if (!Boolean.TRUE.equals(ok)) {
                throw new IllegalStateException(
                        "Generated source invalid: " +
                                diagnostics.getDiagnostics());
            }

            return manager.getClassBytes();
        }
    }

    public static void main(String[] args) throws Throwable {
        byte[] bytes = generateBytecode();

        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup()
                        .defineHiddenClass(bytes, true);

        Class<?> hiddenClass = hiddenLookup.lookupClass();

        if (!hiddenClass.isHidden()
                || !IntBinaryOp.class.isAssignableFrom(
                        hiddenClass)) {
            throw new IllegalStateException(
                    "Contract not satisfied");
        }

        MethodHandle constructor =
                hiddenLookup.findConstructor(
                        hiddenClass,
                        MethodType.methodType(void.class));
        IntBinaryOp operation =
                (IntBinaryOp) constructor.invoke();

        MethodType signature = MethodType.methodType(
                int.class, int.class, int.class);

        MethodHandle apply =
                MethodHandles.lookup().findVirtual(
                        IntBinaryOp.class,
                        "apply",
                        signature);

        System.out.println(
                "hidden=" + hiddenClass.isHidden());
        System.out.println(
                "contract=" +
                        (operation instanceof IntBinaryOp));
        System.out.println(
                "result=" + operation.apply(7, 5));
        System.out.println(
                "handle=" +
                        (int) apply.invokeExact(operation, 7, 5));

        try {
            operation.apply(Integer.MAX_VALUE, 1);
            System.out.println("overflow=missed");
        } catch (ArithmeticException ex) {
            System.out.println("overflow=detected");
        }
    }
}
~~~

Compile and run from the **parent directory containing `demo/`**:

~~~bash
javac --release 15 -encoding UTF-8 demo/codegen/BytecodeContractDemo.java
java -cp . demo.codegen.BytecodeContractDemo
~~~

Running requires a **JDK containing the `jdk.compiler` module**; `ToolProvider.getSystemJavaCompiler()` can return `null` in a runtime image that omits the compiler. This example was verified on **JDK 24** with `javac --release 15`.

Exact output:

~~~text
hidden=true
contract=true
result=12
handle=12
overflow=detected
~~~

The code creates neither `GeneratedAdder.java` nor `GeneratedAdder.class` on disk. `Source` supplies the Java source to the compiler; `MemoryManager` captures the `.class` bytecode via `ByteArrayOutputStream`. Once the compiler returns the byte array, `defineHiddenClass` defines it as a **hidden class**, and the program invokes that class through the published contract.

### 4.2. Step-by-Step Mechanics

**Step 1 — Contract is declared before the generator.** `IntBinaryOp` is an interface with one method `int apply(int,int)`. The generated source uses `implements BytecodeContractDemo.IntBinaryOp` and `@Override`. If someone changes the method to `long apply(long,long)` while keeping the interface, compilation fails before the code ever runs.

**Step 2 — Generator returns class bytes, not arbitrary objects.** `generateBytecode()` returns `byte[]`. `JavaCompiler` calls a custom `JavaFileManager` to write bytecode into memory. `GENERATED_NAME` is used consistently across the source and output manager, and the manager rejects unexpected extra classes. This is an intentional policy for a **single-class example**; if generating multiple classes or lambdas/nested classes, the output manager must support a map of binary names instead of a single buffer.

**Step 3 — Lock the class-file target.** `--release 15` checks Java 15 language and API compatibility and emits the matching class file target. In a real project, identify the lowest JDK your runtime must support. Class files generated for a newer Java version are not automatically backward compatible with older runtimes.

**Step 4 — Define with the right `Lookup`.** `MethodHandles.lookup()` is called inside `BytecodeContractDemo` in the same package `demo.codegen` as the generated class. `defineHiddenClass(bytes, true)` requires a `Lookup` with *full privilege access*, valid class bytes, and a matching package. Here `true` requests initializing the hidden class immediately during the call; it does not alter method signatures.

**Step 5 — Validate the contract before calling.** `hiddenClass.isHidden()` confirms the new type is a hidden class; `IntBinaryOp.class.isAssignableFrom(hiddenClass)` confirms the new type implements the agreed interface. If the check fails, the caller fails fast instead of calling a mismatched implementation.

**Step 6 — Look up the constructor with the right type.** `findConstructor(hiddenClass, MethodType.methodType(void.class))` requests a no-argument constructor. Casting the result of `constructor.invoke()` to `IntBinaryOp` is safe once the JVM has verified the type relationship.

**Step 7 — Invoke via the interface or `MethodHandle`.** `operation.apply(7,5)` is a type-checked Java call; `MethodHandles.lookup().findVirtual(IntBinaryOp.class, "apply", signature)` returns a handle to the interface method. `invokeExact(operation,7,5)` requires exact static types at the call site.

**Step 8 — Verify business behavior.** `Math.addExact` returns `12` for `7+5` and throws `ArithmeticException` when `int` addition overflows. The type contract `int apply(int,int)` **does not itself guarantee** overflow behavior; behavioral tests verify that part.

## 5. `MethodType` and `invokeExact`: Where Type Contracts Commonly Break

### 5.1. An Instance Method Handle's Descriptor Includes the Receiver

`MethodType.methodType(int.class,int.class,int.class)` describes the **declared signature** `int apply(int,int)`.

When using:

~~~java
MethodHandle handle = MethodHandles.lookup()
        .findVirtual(IntBinaryOp.class, "apply", signature);
~~~

the **actual type of the handle** prepends the receiver:

~~~text
(IntBinaryOp, int, int)int
~~~

Therefore, the call:

~~~java
int value = (int) handle.invokeExact(operation, 7, 5);
~~~

must be compiled with `operation` having static type `IntBinaryOp`, two `int` arguments, and return type `int`. `invokeExact` is a signature-polymorphic method: the static types of the arguments and the return context are used to form the call-site descriptor.

**Do not confuse `invokeExact` with `invoke`:**

- `invokeExact` requires the call-site descriptor to **match the handle's type identically**; otherwise `WrongMethodTypeException` may be thrown.
- `invoke` permits certain type conversions according to method handle rules, but it cannot turn a broken contract into a business-correct one.

For example, assigning `Object obj = operation;` and calling `handle.invokeExact(obj, 7, 5)` gives a static receiver type of `Object`, **not matching** `IntBinaryOp`, so it fails even though the runtime object implements the right interface.

An alternative when method handles are unnecessary is calling `IntBinaryOp.apply` directly. That is usually the **clearest contract** whenever the consumer can depend on the interface.

### 5.2. Confusing `findVirtual` and `findStatic`

This problem uses an **instance method** `apply`, so `findVirtual` is appropriate. If the generator emits `public static int apply(int,int)`, the contract must change accordingly; you cannot simultaneously rely on the instance interface `IntBinaryOp` and assume the implementation is a static method.

For static methods, the appropriate API is `Lookup.findStatic(ownerClass, "apply", methodType)` and the handle **has no receiver**. Choose upfront: an instance interface contract, a static utility, or a factory. Do not mix the two styles without a clear adapter layer.

### 5.3. Runtime Validation Does Not Replace the Verifier

`isAssignableFrom` and `findVirtual` verify type relationships, member existence, and API-level access rights. The JVM verifier checks different bytecode structural constraints such as operand stack types, local variables, and control flow.

Yet **the verifier does not prove business correctness**. A method `int apply(int,int)` returning `0` for every input can be valid bytecode satisfying the interface while completely failing the requirement to add two numbers.

Hence three layers of checks are needed:

1. **Class-file/bytecode validation:** emit valid classes accepted by the JVM.
2. **Type-contract validation:** verify methods, descriptors, interfaces, and access rights.
3. **Behavior-contract validation:** test logic, exceptions, edge cases, and performance against requirements.

## 6. When Generators Use ASM, Byte Buddy, or a Source Compiler

In real systems, the `byte[]` generation step can be implemented in different ways. Choose based on code complexity and required control:

| Approach | Output and control | Things to watch |
| --- | --- | --- |
| `JavaCompiler` via `javax.tools` | Compiles Java source to class bytes; leverages `javac` type checking and diagnostics. | Requires the compiler at runtime; compilation overhead and classpath/module management. |
| **ASM** (bytecode library) | Creates and transforms JVM instructions, descriptors, and metadata directly. | Managing class-file version, frames/stack, descriptors, verifier; requires deep bytecode knowledge. |
| **Byte Buddy** (code-generation library) | High-level API to define/implement types, methods, and interceptors; can extract class bytes from generated types. | Must understand how the framework resolves types, class loading/hidden class integration, and library version. |
| Build-time source/class generation | Separates code generation from application runtime. | Suitable when type structures are known ahead of time and do not vary dynamically per request. |

**The sample uses `JavaCompiler` solely to illustrate the pipeline**, not to suggest that production bytecode generators must generate source first. If you use ASM or Byte Buddy, you should still maintain `IntBinaryOp` or an equivalent stable contract at the producer–consumer boundary.

For example, with a generator emitting JVM bytecode directly:

- The `implements` clause must list the exact interface.
- The `apply` method must have descriptor `(II)I`, exact name, and exact visibility.
- The constructor must exist if the consumer looks up a no-arg constructor.
- Every instruction, operand stack type, and stack map frame must be valid.
- The class-file major version must match the runtime.
- If the class uses other APIs or modules, type references must resolve during linking and execution.

Do not rely on identical method names as a contract guarantee: `apply(int,int)` and `apply(long,long)` have **two different descriptors**. An `apply(int,int)` returning `long` also violates the promised signature.

## 7. Special Conditions When Defining Hidden Classes in Java 15+

When the consumer uses `Lookup.defineHiddenClass`, include additional lifecycle and access constraints in the technical contract.

### 7.1. Same Runtime Package and `Lookup` Privileges

The class bytes must declare a class in the **same package** as the lookup class. `Lookup` needs **full privilege access**. In the example, both the main class and the generated class name belong to `demo.codegen`.

If a class is generated into `other.package` while `MethodHandles.lookup()` runs in `demo.codegen`, `defineHiddenClass` is not a mechanism that “moves the class into your package automatically”. The operation will fail the API preconditions. If the environment uses Java modules with access boundaries, design the lookup/module context properly rather than trying to bypass access controls.

### 7.2. Hidden Classes Have Distinct Identities and Are Not Looked Up by Normal Name

`defineHiddenClass` creates a **new hidden class** from the byte array. It has its own `Class<?>` and can still implement an ordinary interface such as `IntBinaryOp`. Do not expect `Class.forName("demo.codegen.GeneratedAdder")` to locate that hidden class through normal named class loading.

Therefore, consumers should retain the **`Class<?>` / `Lookup` / instance / handle** they need instead of piecing together names to look it up again. Avoid relying on a hidden class's debug name string as a stable business identifier.

### 7.3. Class Initialization Is Not Contract Verification

The `initialize` parameter in `defineHiddenClass(bytes, true)` requests **class initialization immediately before the method returns normally**; `false` does not actively initialize at that step. It **does not select method signatures** and **does not make invalid bytes valid**.

If the class has `static { ... }`, choosing `true` can trigger side effects right at definition time; choosing `false` can defer initialization failures until first use. Document this policy and test it separately when it matters.

### 7.4. Lifecycle and Caching

By default, a hidden class can be unloaded independently when no longer kept alive, even while its defining class loader remains alive; use `MethodHandles.Lookup.ClassOption.STRONG` when you need a lifetime tied to the loader like a normal class.

Storing `Class<?>`, `Lookup`, `MethodHandle`, or instances in a cache can extend a hidden class's lifetime. A generator that creates a new class per request while caching every handle indefinitely can pressure class metadata/metaspace. Cache only by explicit scope and policy, and do not write unit tests that depend on exact GC/unloading timing.

`ClassOption.NESTMATE` adjusts nest access relationships, which is **distinct** from `STRONG` and distinct from `initialize`. These options do not change the `IntBinaryOp` contract unless runtime access to classes/members is part of the system specification.

## 8. Managing Errors at Each Pipeline Boundary

A well-structured code generator knows **which layer produced a failure**, so it can report clearly to operators and support targeted tests.

| Symptom / exception | Common failing layer | Action |
| --- | --- | --- |
| `ToolProvider.getSystemJavaCompiler() == null` | Environment lacks compiler | Run on a JDK with the `jdk.compiler` module or use a bytecode generator that does not need `javac`. |
| `JavaCompiler.getTask(...).call()` returns `false` | Generated source fails to compile | Inspect `DiagnosticCollector`; check class name, `@Override`, imports, and classpath. |
| `UnsupportedClassVersionError` | Class file target is newer than runtime supports | Emit bytes compatible with the target runtime; control class-file version. |
| `ClassFormatError` or `VerifyError` | Invalid byte/bytecode structure | Inspect emitter, frames, descriptors, instructions, and class file. |
| `IllegalAccessException` at `defineHiddenClass` | `Lookup` lacks sufficient privileges | Obtain a lookup in the right runtime/module/package; do not bypass access checks. |
| `IllegalArgumentException` due to mismatched class package | Class bytes are not in the same package as `Lookup` | Set the package properly in the generator and validate before defining. |
| `IntBinaryOp.class.isAssignableFrom(hiddenClass) == false` | Missing contract interface | Reject the generated class; fix the generator to implement the contract. |
| `NoSuchMethodException` at `findConstructor` or `findVirtual` | Required member/descriptor missing | Synchronize signatures between contract and bytecode. |
| `WrongMethodTypeException` from `invokeExact` | Call-site descriptor mismatches handle | Verify static types of receiver, parameters, and return type. |
| `ClassCastException` when casting instance | Required type relationship unsatisfied | Check contract before casting; avoid blind casts. |
| `ExceptionInInitializerError` / initialization error | `static` logic in generated class failed | Separate initialization failures from verifier/generator errors; log the cause. |
| Wrong result while class executes cleanly | Behavioral contract unsatisfied | Add input, boundary/overflow, and oracle comparison tests. |

**Do not swallow every `Throwable` and label it “bad bytecode”.** A `Throwable` can come from the generator, linker, initializer, business method, or runtime resources; accurate logging and classification are needed to fix the right layer.

In the sample program, `main throws Throwable` keeps the example concise when calling `MethodHandle.invoke`/`invokeExact`. **Production applications** should separate exceptions by boundary rather than using `throws Throwable` as a default error-handling design.

## 9. Security and Untrusted Data

The JVM verifier enforces certain class-file validity and type-safety rules, **not turning arbitrary bytecode into trusted code**. A validly defined class can still read sensitive data, perform I/O, or spin in CPU-heavy loops if the code is permitted and invoked.

Therefore:

- Only define class bytes from **trusted sources** or through a strictly controlled pipeline.
- Restrict the bytecode constructs the generator is allowed to emit; test an allowlist of operations when accepting dynamic requests.
- Do not treat `defineHiddenClass` as a security sandbox or a way to bypass module access.
- Do not concatenate user-supplied strings directly into arbitrary Java source to compile without injection and execution controls.
- Bound bytecode size, number of generated classes, compile time, memory, and generator concurrency.
- Do not dump full generated source or sensitive data into diagnostic logs if exposure poses a risk.

In the sample, the generated source is a **program-controlled constant** and the implementation uses `Math.addExact`. If that source were assembled from untrusted input, a valid type contract **would not guarantee** a safe implementation.

## 10. Testing the Contract: From Compile-Time to Runtime

A test suite should cover the layers below.

### 10.1. Contract Structure Tests

Verify that the generator emits bytes accepted by `defineHiddenClass`:

- The class is in the right package.
- The required interface can be implemented and resolved.
- Method names and descriptors match.
- Required constructors/factory methods exist.
- The class-file version is supported.
- `Class<?>` satisfies `IntBinaryOp.class.isAssignableFrom`.

**Useful negative test:** intentionally have the generator emit `public long apply(long,long)` while still declaring `implements IntBinaryOp`. With `JavaCompiler` and `@Override`, compilation must fail; with a direct bytecode emitter, verification/validation must catch it or contract-nonconforming usage must be rejected.

### 10.2. Invocation and Semantics Tests

Run the implementation through **the exact APIs consumers will use**. For the example:

| Input | Expected result / behavior |
| --- | --- |
| `apply(7, 5)` | `12`. |
| `apply(0, 0)` | `0`. |
| `apply(-4, 2)` | `-2`. |
| `apply(Integer.MAX_VALUE, 1)` | Throws `ArithmeticException` with the `Math.addExact` implementation. |
| `apply(Integer.MIN_VALUE, -1)` | Throws `ArithmeticException`. |

Also compare results invoked via the interface against results invoked via `MethodHandle`. That does not mean testing two call paths suffices for every generator; test domain inputs and error paths specifically.

### 10.3. Version and Environment Tests

- Compile targeting the published Java release, such as `--release 15`.
- Run on the target JDK required by the application.
- Test when the compiler is absent (if deployment uses a minimal runtime image), when the classpath/module path lacks the contract, and when the generator emits no class bytes.
- If the interface version changes, have a compatibility strategy: introduce a new contract version, regenerate classes, or reject incompatible bytes rather than blindly casting.
- If running concurrently, verify how bytecode caches, compiler/file managers, and instances are used; avoid sharing state not designed to be thread-safe.

**Note:** The sample `MemoryManager` is designed for **compiling one class at a time**, not as a full library for multi-output or concurrent compilation. In production, managers and output buffers should be scoped per compilation task, keyed by binary class name, and handle structured diagnostics.

## 11. Common Design Mistakes

| Mistake | Why is it hard to maintain or dangerous? | Proper approach |
| --- | --- | --- |
| Describing a contract solely with `String methodName` | Lacks receiver/descriptor; prone to overload and return-type mismatches. | Use explicit interfaces and `MethodType`. |
| Letting the generator decide class, package, and method names independently of consumers | Integration breaks easily when one side changes. | Share a common contract and version it when needed. |
| Generating bytecode and calling immediately without validation | Errors surface late and are hard to trace. | Separate define, validate, and invoke steps. |
| Using `Object` everywhere and casting | Loses static type info and breaks `invokeExact`. | Prefer interfaces or strongly typed handles. |
| Assuming the JVM verifier checks “business-correct” addition | The verifier checks bytecode validity, not algorithm correctness. | Write semantics and boundary tests. |
| Confusing `findStatic` with `findVirtual` | Static and instance methods have different descriptors/receivers. | Clarify operation kind before generating. |
| Emitting class files for a newer JDK and loading on an older JDK | Newer major version is unsupported. | Select target release upfront. |
| Generating a class in a different package and calling `defineHiddenClass` | Violates same-package/lookup access requirements. | Generate classes in the right runtime package. |
| Using `Class.forName` to look up a hidden class | Hidden classes are not found like normally named classes. | Retain `Lookup`/`Class<?>`/typed instances. |
| Confusing `initialize` with unloading policy | When `static` runs differs from class/loader retention. | Choose initialization and `STRONG` separately. |
| Caching every hidden class/handle indefinitely | Keeps class metadata alive, consuming metaspace. | Design explicit cache bounds and lifecycle. |
| Treating a type contract as a sandbox | Valid classes can still perform arbitrary side effects. | Process only trusted code and control execution. |

## 12. Self-Check

**Question 1.** Why should a generator create a class that `implements IntBinaryOp` instead of merely having a method named `apply`?

**Answer:** An interface establishes a type contract that the Java compiler and JVM can verify, covering name, parameter count, and types. A method merely sharing a name does not prove the signature and invocation semantics required by the consumer.

**Question 2.** What does `MethodType.methodType(int.class,int.class,int.class)` mean?

**Answer:** A method **returning `int`** and taking two `int` parameters. `MethodType` places the return type first. With `findVirtual(IntBinaryOp.class, "apply", signature)`, the handle's type also includes the `IntBinaryOp` receiver first when invoked.

**Question 3.** Does `invokeExact` automatically accept a variable with static type `Object` if the runtime object implements `IntBinaryOp`?

**Answer:** No. `invokeExact` requires the call-site descriptor to match the handle exactly. A static `Object` variable produces a different call-site receiver than `IntBinaryOp`; keep the static type exact or apply an explicit handle adaptation.

**Question 4.** What does `defineHiddenClass(bytes, true)` ensure that `false` does not proactively do?

**Answer:** `true` instructs the JVM to **initialize the hidden class during the call** before returning normally. Both still define and link the class; running initialization does not replace contract validation.

**Question 5.** Is using `JavaCompiler` to produce bytes at runtime the same as manually emitting bytecode instructions?

**Answer:** No. That compiles Java source into class bytes via the compiler. For generators emitting instructions directly such as ASM, you should still maintain the same contract and validation pipeline.

**Question 6.** If a generated class implements the right interface yet returns wrong results, is the system already safe?

**Answer:** No. Interfaces and the JVM verifier check type relationships and structural validity, **not business logic correctness**. Behavioral tests and code-origin controls are still required.

## Key Takeaways

- **Define the type contract before generating bytecode.** Use interfaces, method descriptors/`MethodType`, and documented semantics.
- **Separate generator → class bytes → define → validate → invoke → test.** Each boundary has its own errors, checks, and diagnostics.
- **`invokeExact` is strictly typed.** For instance method handles, the receiver is part of the call-site signature.
- **`defineHiddenClass` requires a privileged `Lookup` and class bytes in the same package**, and creates a distinct class identity.
- **Valid bytecode is not automatically business-correct or safe.** Test edge cases and never use hidden classes as a sandbox.
- **`JavaCompiler`, ASM, and Byte Buddy are different ways to produce bytes; type contracts and lifecycle control remain essential.**

### Authoritative Documentation Still Applicable

- [Oracle Java — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass`, `findVirtual`, `findStatic`, `findConstructor`, and access requirements.
- [Oracle Java — MethodType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html): descriptors and specifying parameter/return types.
- [Oracle Java — MethodHandle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact`, `invoke`, type conversions, and exceptions.
- [Oracle Java — JavaCompiler](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html): compiler API, `JavaFileManager`, diagnostics, and compilation tasks.
- [OpenJDK JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): hidden classes standardized since Java 15.
- [Java Virtual Machine Specification — Class File Format](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html): descriptors, class-file structures, and verification-related constraints.