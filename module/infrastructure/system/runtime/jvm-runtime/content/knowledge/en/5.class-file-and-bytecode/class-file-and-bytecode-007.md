# invokedynamic, Bootstrap Methods, and Dynamic Call Site Linking

## Learning Objectives

After this lesson, you will be able to:

- Explain why the JVM has the `invokedynamic` instruction and how it differs from traditional method invocation instructions like `invokevirtual`, `invokeinterface`, `invokestatic`, and `invokespecial`.
- Read the `CONSTANT_InvokeDynamic` structure in the constant pool and the `BootstrapMethods` attribute of a class file.
- Describe the roles of the bootstrap method, `MethodHandles.Lookup`, `MethodType`, `MethodHandle`, and `CallSite` during linking.
- Explain how lambda expressions, method references, and modern string concatenation use this mechanism.
- Use `javap -v -c` to locate call sites, bootstrap methods, and linking arguments in a class file.
- Diagnose common errors such as `BootstrapMethodError`, access errors, and method handle type mismatches.

## 1. Why Does the JVM Need `invokedynamic`?

Traditional method invocation instructions generally describe calls with relatively well-defined targets in bytecode:

- `invokestatic` invokes a static method identified by a symbolic reference.
- `invokespecial` serves special calls such as constructors, private methods, and `super` calls.
- `invokevirtual` invokes an instance method using dynamic dispatch based on the receiver's actual class.
- `invokeinterface` invokes a method through an interface.

These mechanisms fit Java's object-oriented model well. However, languages running on the JVM can also need more flexible calling forms: lambdas, method references, first-class functions, dynamic languages, methods selected based on runtime context, or string concatenation optimized for actual data types.

If every such feature had to be translated into an adapter class or a chain of reflection calls, the compiler and runtime would struggle to coordinate optimizations. The JVM needed a bytecode-level extension point: the compiler describes a call site and provides a mechanism for the runtime to decide how to link that call site.

`invokedynamic` is a bytecode instruction introduced in Java 7. It allows a call to be linked via a **bootstrap method**. The bootstrap method receives information about the calling class, call site name, method type, and static arguments, and then returns a `CallSite` containing a target `MethodHandle`. The JVM uses this target for subsequent executions of the call site.

The core idea is that the compiler does not have to hardcode a fixed target method into the instruction. The compiler records a call site description; the bootstrap method and runtime establish the execution target according to rules defined by the language or runtime library.

`invokedynamic` is not synonymous with reflection. This mechanism uses method handles and call sites to link calls at the JVM level. Reflection might be used inside a framework or bootstrap method, but it is not a prerequisite for `invokedynamic`.

## 2. The Big Picture of Linking a Call Site

An `invokedynamic` call site can be understood across three stages:

1. **Compiler generates the description:** bytecode contains an `invokedynamic` instruction; the constant pool has a `CONSTANT_InvokeDynamic` entry; the class file has a `BootstrapMethods` attribute describing the bootstrap method and static arguments.
2. **JVM links:** when the instruction needs to execute for the first time, the JVM resolves the entry and invokes the bootstrap method. The bootstrap method creates or selects a `CallSite` with an appropriate target method handle.
3. **JVM executes:** subsequent calls use the `CallSite`'s target. The target may remain fixed or change depending on the call site type.

```mermaid
flowchart TD
    A[Compiler generates invokedynamic bytecode] --> B[CONSTANT_InvokeDynamic in constant pool]
    B --> C[BootstrapMethods attribute]
    C --> D[JVM resolves call site]
    D --> E[Invoke bootstrap method]
    E --> F[CallSite with MethodHandle target]
    F --> G[invokedynamic executes]
    G --> H[CallSite target handles call]
    H --> I{Does target change?}
    I -->|No| H
    I -->|Yes| J[Update target per CallSite type]
    J --> H
```

The bootstrap method is normally invoked when the call site is resolved, not necessarily at class-loading time. Linking can happen lazily: the JVM only needs to resolve an instruction when the application actually reaches it. Therefore, a bootstrap failure may surface only when a particular code branch executes for the first time.

Each `invokedynamic` instruction in a class file defines a distinct call site. Two instructions with the same name and descriptor can still use different bootstrap methods, static arguments, or targets. Do not assume a bootstrap method runs only once for an entire class or the whole application.

## 3. Related Class File Structures

### 3.1. `CONSTANT_InvokeDynamic` in the Constant Pool

`invokedynamic` uses an entry with tag `CONSTANT_InvokeDynamic` (tag 18). The main structure of the entry consists of:

```text
CONSTANT_InvokeDynamic_info {
    u1 tag;                         // 18
    u2 bootstrap_method_attr_index;
    u2 name_and_type_index;
}
```

The two indices play different roles:

- `bootstrap_method_attr_index` selects an item in the `bootstrap_methods` array of the class-level `BootstrapMethods` attribute. This index is zero-based.
- `name_and_type_index` points to a `CONSTANT_NameAndType` entry holding the call site name and call site descriptor.

The call site name is the name received by the bootstrap method. It often corresponds to the abstract method name of a functional interface in lambdas, though inherently the JVM does not require this name to match an existing method in the calling class.

The descriptor is a method descriptor following JVM rules. It describes the parameter types passed into the call site and the return type. For example:

```text
()Ljava/lang/Runnable;
```

This descriptor describes a call site taking no arguments and returning a `Runnable`. For capturing lambdas, the descriptor may contain the captured data types as input parameters of the call site.

### 3.2. The `invokedynamic` Instruction

In bytecode, the instruction has the format:

```text
invokedynamic indexbyte1 indexbyte2 0 0
```

The first two bytes form a 16-bit index into the `CONSTANT_InvokeDynamic` constant pool entry. The last two bytes are reserved and must be 0 in this instruction format.

When executing the instruction, the JVM pops arguments matching the descriptor from the operand stack, invokes the call site's target with those arguments, consumes the input values, and pushes the return value onto the operand stack if the descriptor's return type is not `void`.

Notably, the instruction does not directly contain a machine method address or a pointer to a concrete implementation. It points to metadata describing the call site; the linking process produces the target method handle.

### 3.3. The `BootstrapMethods` Attribute

`BootstrapMethods` is a class-level attribute added alongside the `invokedynamic` mechanism. It stores a list of bootstrap methods and the static arguments passed to each corresponding bootstrap method.

General structure:

```text
BootstrapMethods_attribute {
    u2 attribute_name_index;
    u4 attribute_length;
    u2 num_bootstrap_methods;
    {
        u2 bootstrap_method_ref;
        u2 num_bootstrap_arguments;
        u2 bootstrap_arguments[num_bootstrap_arguments];
    } bootstrap_methods[num_bootstrap_methods];
}
```

Where:

- `bootstrap_method_ref` points to a `CONSTANT_MethodHandle` entry describing the bootstrap method to invoke.
- `num_bootstrap_arguments` indicates the count of static arguments.
- `bootstrap_arguments[]` holds constant pool indices of the static values passed to the bootstrap method.

Static arguments can be constant pool types permitted by the JVMS, such as strings, class types, integers, floating-point numbers, method handles, method types, and certain dynamic constants depending on the class file version. They are linking data recorded in the class file, not runtime arguments passed on each `invokedynamic` execution.

For example, a lambda's bootstrap method may receive a `MethodType` describing the functional interface's abstract method, a `MethodHandle` pointing to the implementation method, and a `MethodType` describing the instantiated type. These values are stored in the constant pool and listed in `BootstrapMethods`.

### 3.4. Class File Versions

`invokedynamic` and the `BootstrapMethods` attribute were introduced with class file major version 51, corresponding to Java 7. JVMs older than Java 7 do not support this mechanism. A class file using `invokedynamic` must have an appropriate version, and the runtime must understand the associated structures.

Related milestones:

| Java release | Major version | Notes |
|---:|---:|---|
| Java 7 | 51 | Introduces `invokedynamic` and `BootstrapMethods` |
| Java 8 | 52 | `javac` uses this mechanism for lambdas and method references |
| Java 9 | 53 | String concatenation emitted by `javac` typically uses `StringConcatFactory` |
| Java 11 | 55 | Adds dynamic constant `CONSTANT_Dynamic` (tag 17), using bootstrap linkage for constants |

Do not confuse `CONSTANT_InvokeDynamic` with `CONSTANT_Dynamic`. `invokedynamic` links a method call; dynamic constants (`condy`) link a constant value that can be computed or created at runtime. Both can use bootstrap methods and `BootstrapMethods`, but their constant pool structures and bootstrap outcomes differ.

## 4. Bootstrap Method: The Runtime Extension Point

### 4.1. What Does a Bootstrap Method Receive?

A bootstrap method is invoked by the JVM with three foundational arguments:

1. `MethodHandles.Lookup caller`: a lookup object representing the class context executing the call site. It carries access privileges according to JVM access control rules.
2. `String name`: the call site name taken from `CONSTANT_NameAndType`.
3. `MethodType type`: the parameter types and return type of the call site.

Following these three arguments are the static arguments declared in the `BootstrapMethods` attribute. The bootstrap method must return a `CallSite` object matching the described method type.

A typical bootstrap method looks like:

```java
static CallSite bootstrap(
        MethodHandles.Lookup caller,
        String name,
        MethodType type) throws Throwable {
    // Find or create a MethodHandle with a matching type.
    MethodHandle target = ...;
    return new ConstantCallSite(target);
}
```

This is an illustrative signature for a call site without static arguments. When bootstrap arguments are present, the method also receives corresponding parameters after the three mandatory parameters. A bootstrap method is typically static, though what matters to the JVM is that `CONSTANT_MethodHandle` identifies a bootstrap method with an invocation type and return value conforming to the specification.

### 4.2. `MethodHandles.Lookup`

`Lookup` allows a bootstrap method to find or create method handles within the access rights of the calling class. It can be used to locate methods, constructors, or field handles.

Example:

```java
MethodHandle target = caller.findStatic(
        MathOps.class,
        "doubleValue",
        MethodType.methodType(int.class, int.class)
);
```

This snippet looks up the static method `doubleValue(int)` returning `int`. Lookup success depends on the method existing, the descriptor matching, and access permissions allowing it. If the bootstrap method attempts to access a forbidden member, linking can fail.

Do not view `Lookup` as global unrestricted access. It is created for the caller's context and constrained by JVM access rules. A bootstrap method must handle access permissions properly rather than assuming it can call any private method of any class.

### 4.3. `MethodType` and `MethodHandle`

`MethodType` describes the exact type of an invocation: return type and parameter type list. `MethodHandle` is an object representing an invocable capability for a method, constructor, getter/setter, or other supported operation.

A method handle with type:

```text
(int, int)int
```

means it takes two `int` parameters and returns `int`. If the call site has descriptor `(II)I`, the target must match the call site's type exactly when installed in the `CallSite`. A bootstrap method can use `asType()` or combinators to build a target with the required final type.

`MethodHandle.invokeExact()` and `MethodHandle.invoke()` are signature-polymorphic APIs. They typically appear as calls with special descriptors in bytecode and are handled by the JVM under specific rules. They are not the `invokedynamic` instruction; they belong to another mechanism in the `java.lang.invoke` library.

### 4.4. Why Must the Target Match the Call Site Type?

Suppose a call site's descriptor is:

```text
(int, int)int
```

If the bootstrap method returns a `CallSite` whose target accepts `(String)String`, that target cannot be used for this instruction. The JVM must ensure values on the operand stack can be passed to the target according to the exact descriptor. The bootstrap method must construct or adapt the method handle before creating the call site.

An adaptation example:

```java
MethodHandle raw = caller.findStatic(
        MathOps.class,
        "doubleValue",
        MethodType.methodType(long.class, long.class)
);

MethodHandle adapted = raw.asType(
        MethodType.methodType(long.class, int.class)
);
```

`asType()` creates a method handle adapted to the requested type if the type conversions are supported. It cannot make arbitrary incompatible type pairs compatible; if a conversion is invalid, the operation can fail with a type error.

## 5. `CallSite` and Linkage Types

The bootstrap method returns a `CallSite`. A `CallSite` binds a target method handle to an `invokedynamic` call site. The JVM executes this target when the instruction is invoked.

Java provides several common `CallSite` types:

| Type | Characteristics | Use Case |
|---|---|---|
| `ConstantCallSite` | Target cannot change after creation | Link once and keep a stable implementation |
| `MutableCallSite` | Target can be changed via `setTarget()` | Runtime needs to swap implementations based on state or strategy |
| `VolatileCallSite` | Target changes with stronger visibility via volatile semantics | Need to update target and make changes visible across threads |

With `MutableCallSite`, updating the target does not automatically ensure other threads observe the change immediately. The `MutableCallSite.syncAll()` API can be used to synchronize publishing new targets. `VolatileCallSite` provides volatile semantics for the target, potentially at a different cost. Choosing between them depends on runtime requirements.

Conceptual example:

```java
MutableCallSite site = new MutableCallSite(
        MethodType.methodType(int.class, int.class)
);

site.setTarget(firstTarget);

// When the runtime needs to change the implementation:
site.setTarget(secondTarget);
MutableCallSite.syncAll(new MutableCallSite[] { site });
```

This snippet illustrates target swapping; a real bootstrap method also needs to construct properly typed method handles and return `site` to the JVM.

A mutable call site can support inline caching: initially the target checks conditions such as receiver type or runtime state; if a common condition holds, the target updates to handle that case fast. When the assumption ceases to hold, the call site can fall back to a general target or rebuild the dispatch strategy.

## 6. Lambda Expressions and Method References

### 6.1. How Are Lambdas Compiled?

Since Java 8, `javac` typically uses `invokedynamic` to create implementations for lambda expressions and method references. The bootstrap method is usually `java.lang.invoke.LambdaMetafactory.metafactory()` or the `altMetafactory()` variant.

Example:

```java
import java.util.function.IntUnaryOperator;

public class LambdaExample {
    static int triple(int value) {
        return value * 3;
    }

    static IntUnaryOperator operation() {
        return value -> value * 3;
    }

    static IntUnaryOperator reference() {
        return LambdaExample::triple;
    }
}
```

The compiler needs to produce an object usable as an `IntUnaryOperator`. Bytecode typically contains an `invokedynamic` instruction at the site creating the lambda or method reference. `LambdaMetafactory`'s bootstrap method receives information about:

- The calling class's lookup context.
- The functional interface's abstract method name, here `applyAsInt`.
- The factory call site type, describing captured values and the returned functional interface type.
- The functional interface's abstract method type.
- A method handle pointing to the implementation method.
- The instantiated method type after applying generic rules and type conversions.

From this information, the runtime creates an implementation matching the functional interface. When the application calls `applyAsInt()`, the implementation delegates the call to the linked method handle.

### 6.2. Capturing Lambdas and Non-Capturing Lambdas

A lambda capturing no external variables:

```java
IntUnaryOperator triple = value -> value * 3;
```

The factory call site may require no capture arguments. The runtime may reuse a single instance for non-capturing lambdas, though applications must not rely on object identity or assume every lambda evaluation returns the exact same object.

A lambda capturing a variable:

```java
static IntUnaryOperator add(int offset) {
    return value -> value + offset;
}
```

Here `offset` is captured. The factory call site descriptor typically takes an `int` value and returns an `IntUnaryOperator`. When executing `invokedynamic`, the current value of `offset` is passed to the call site; the runtime creates or retrieves an implementation carrying that captured value.

Captured local variables must be final or effectively final per Java language rules. That does not mean the captured object becomes immutable. If the captured variable references a mutable object, the lambda can still observe and mutate that object according to normal sharing rules.

### 6.3. `metafactory` and `altMetafactory`

`LambdaMetafactory.metafactory()` handles the standard case: creating an implementation of a functional interface from an implementation method handle and associated method types.

`altMetafactory()` supports extended cases such as:

- Functional interface implementations needing additional marker interfaces.
- Generating bridge methods to satisfy differing method types after type erasure.
- Lambdas requiring serializability via the requested mechanism.

Do not assume every lambda always generates a separate class file like traditional anonymous inner classes. Runtime mechanisms and optimizations can differ across JDKs. When you need to know what the compiler actually emitted, inspect bytecode with `javap`.

## 7. String Concatenation and `StringConcatFactory`

Prior to Java 9, `javac` typically compiled string concatenation into a sequence of `StringBuilder` operations or a similar mechanism. Since Java 9, modern compilers typically emit `invokedynamic` for string concatenation using bootstrap methods from `java.lang.invoke.StringConcatFactory`.

Example:

```java
public class MessageExample {
    static String message(int id, String name) {
        return "id=" + id + ", name=" + name;
    }
}
```

Rather than mandating `new StringBuilder`, `append`, and `toString` instructions in bytecode, the compiler can describe the concatenation as a call site. `StringConcatFactory`'s bootstrap method receives the name, call site type, and static arguments such as a recipe and auxiliary constants. The runtime produces a target tailored to the actual parameter types.

The recipe describes the positions of dynamic values and constants in the resulting string. Knowing the types and counts of parameters at the call site allows the runtime to choose an appropriate concatenation strategy. Specific implementation details belong to the JDK; applications should rely on the semantic result of string concatenation rather than a specific bytecode shape.

`StringConcatFactory` is an important example demonstrating that `invokedynamic` does not serve only lambdas. It provides a mechanism for the compiler to hand an operation description to the runtime, giving the runtime opportunities to optimize based on types and execution context.

## 8. `invokedynamic` in Dynamic Languages and Frameworks

A dynamic language running on the JVM can allow methods to be chosen based on runtime types, flexible overload resolution, or object properties. A bootstrap method can create a general call site initially and later update the target as it learns more about frequently seen types.

Conceptual example: an `add` call site might accept two `Object` arguments. The bootstrap method selects a target capable of adding integers, adding floats, or concatenating strings depending on runtime types. Once a common type is observed, the runtime can install a specialized target to reduce dispatch overhead. If a different type appears, the target can switch to a general path or update an inline cache.

This is a useful mechanism for dynamic language runtimes, DSLs, scripting languages, interop systems, and frameworks requiring flexible invocation behavior. The bootstrap method can enforce source-language rules, check access permissions, choose overloads, or construct adapters.

However, `invokedynamic` does not automatically make every dynamic language fast. Performance still depends on bootstrap quality, call site management, runtime type stability, JIT optimization capability, and how polymorphic the call site is.

## 9. Comparing Linking with Other Invocation Mechanisms

| Mechanism | How Target Is Determined | Key Notes |
|---|---|---|
| `invokestatic` | Symbolic reference to a static method | No receiver object needed |
| `invokespecial` | Symbolic reference per special call semantics | Used for constructors, private methods, and certain `super` calls |
| `invokevirtual` | Symbolic reference combined with receiver's actual type | Dispatches along the class hierarchy |
| `invokeinterface` | Symbolic reference via interface and receiver type | Dispatches to interface implementation |
| `invokedynamic` | Bootstrap method establishes `CallSite` and target `MethodHandle` | Runtime can define custom linking strategies per call site |
| `MethodHandle.invokeExact()` | Invokes an existing method handle | Signature-polymorphic API; not the `invokedynamic` opcode |
| Reflection | Lookup and invocation via reflection API | Can inspect metadata and access; a different library mechanism |

`invokevirtual` is also dynamic dispatch, but it follows the JVM's method dispatch rules based on the receiver and class hierarchy. `invokedynamic` is broader: a bootstrap method decides how to construct the target for the call site. Both mechanisms can involve runtime selection, yet their origins and linking rules differ.

## 10. Reading `invokedynamic` with `javap`

`javap -c -v` displays bytecode, the constant pool, and attributes. This is a practical way to verify which call sites the compiler emitted and which bootstrap methods are used.

### 10.1. Compiling an Example

Save the following snippet to `LambdaExample.java`:

```java
import java.util.function.IntUnaryOperator;

public class LambdaExample {
    static int triple(int value) {
        return value * 3;
    }

    static IntUnaryOperator make(int offset) {
        return value -> value + offset;
    }

    static String label(int id, String name) {
        return "id=" + id + ", name=" + name;
    }
}
```

Compile with JDK 17 or later:

```bash
javac -d out LambdaExample.java
```

Then inspect the class file:

```bash
javap -classpath out -c -v LambdaExample
```

### 10.2. Markers to Look For

In the output, look for entries like:

```text
InvokeDynamic
invokedynamic
BootstrapMethods:
java/lang/invoke/LambdaMetafactory.metafactory
java/lang/invoke/StringConcatFactory.makeConcatWithConstants
```

Exact names, constant pool indices, instruction offsets, and bootstrap entry counts depend on the JDK version and compiler behavior. The lines above are markers to look for, not fixed output across all versions.

When reading an `InvokeDynamic` entry, trace:

1. Which constant pool index the `invokedynamic` instruction points to.
2. Which bootstrap method index that entry uses.
3. What call site name and descriptor `NameAndType` indicates.
4. Which method handle the corresponding entry in `BootstrapMethods` points to.
5. Which static bootstrap arguments are passed, such as an implementation method handle or string concatenation recipe.

An illustrative output snippet may look like:

```text
BootstrapMethods:
  0: #... REF_invokeStatic java/lang/invoke/LambdaMetafactory.metafactory
    Method arguments:
      #... (I)I
      #... REF_invokeStatic LambdaExample.lambda$make$0:(II)I
      #... (I)I
  1: #... REF_invokeStatic java/lang/invoke/StringConcatFactory.makeConcatWithConstants
    Method arguments:
      #... "id=\u0001, name=\u0001"
```

This is a simulated display example. Indices `#...`, synthetic lambda method names, and specific recipes can vary across JDKs.

### 10.3. Reading Descriptors of Capturing Lambdas

In the `make(int offset)` example, the lambda uses `offset` from the enclosing scope. The factory call site may have a descriptor like:

```text
(I)Ljava/util/function/IntUnaryOperator;
```

It accepts `offset` of type `int` and returns an `IntUnaryOperator`. The synthetic implementation method may have a descriptor accepting both `offset` and the input argument to `applyAsInt`. This is how the compiler represents captured data; do not confuse the factory call site descriptor with the descriptor of the functional interface's abstract method.

## 11. Linking Errors and Diagnostics

### 11.1. `BootstrapMethodError`

`BootstrapMethodError` indicates the JVM could not complete linking for a dynamic call site or dynamic constant. The cause typically lies inside the bootstrap method or the data it consumes.

Some scenarios:

- The bootstrap method throws an exception during execution.
- The bootstrap method returns `null` or an object not of type `CallSite`.
- The target method handle has a type incompatible with the call site descriptor.
- Bootstrap arguments have the wrong types or wrong order expected by the bootstrap method.
- The bootstrap method cannot find the implementation method or lacks permission to access a needed member.
- The class file has inconsistent linking metadata or was generated incorrectly by a bytecode generator.

When encountering this error, read both `BootstrapMethodError` and its `Caused by`. The nested exception typically points to which bootstrap method failed and whether it was a method-lookup error, access error, or type conversion error.

### 11.2. Method Handle Type Errors

A common mistake is when a call site requires one descriptor, yet the bootstrap method builds a target with a different type. For instance, the call site expects `(int)int`, whereas the target accepts `(String)String`. Check:

- The descriptor in `CONSTANT_InvokeDynamic`.
- The `MethodType` received by the bootstrap method.
- The actual type of the target `MethodHandle`.
- Type adaptations applied via `asType()` or combinators.

Ensure the target has the exact required type before creating a `ConstantCallSite` or updating a `MutableCallSite`. Do not expect the JVM to guess arbitrary conversions automatically.

### 11.3. Access Errors or Missing Methods

If a bootstrap method uses `Lookup.findStatic()`, `findVirtual()`, or similar APIs, errors can occur due to missing methods, wrong descriptors, or insufficient access permissions. Check class loaders, module boundaries, and the `Lookup` access context.

A runtime library built against a different API version can also prevent a bootstrap method from finding an expected method. In that case, verify the actual JAR loaded and the library version at runtime.

### 11.4. Malformed Class File Structure or Version

If a class file is hand-generated or transformed by an agent, verify:

- Whether `CONSTANT_InvokeDynamic` has the proper tag and complete fields.
- Whether `bootstrap_method_attr_index` lies within the `bootstrap_methods` array bounds.
- Whether `name_and_type_index` points to a valid entry.
- Whether `BootstrapMethods` has the correct length and valid bootstrap argument indices.
- Whether the instruction points to the right constant pool entry type and the two reserved bytes equal 0.
- Whether the major version is compatible with the runtime.

Structural errors can result in `ClassFormatError` or other verification/linkage errors depending on the violation. Do not assume every error containing the word "bootstrap" is a logic bug in a lambda.

### 11.5. Quick Investigation Workflow

1. Obtain the full stack trace and identify the failing call site or class.
2. Run `javap -c -v` on the exact class file loaded by the runtime.
3. Locate the `invokedynamic` instruction, constant pool entry, and corresponding `BootstrapMethods` item.
4. Inspect the bootstrap method handle, bootstrap arguments, descriptor, and access permissions.
5. Read the exception in `Caused by`; if the bootstrap method calls another library, verify JAR versions and class loaders.
6. If bytecode is automatically generated or transformed, inspect the artifact after transformation rather than looking only at the initial compiler output.
7. Reproduce using the exact JDK, classpath/module path, and runtime flags of the failing environment.

## 12. Performance and JIT Implications

`invokedynamic` creates a flexible linking point, yet it does not mean every call re-runs the bootstrap method. The bootstrap method runs to establish the call site during linking; subsequent executions use the call site's target.

The JIT can observe the target and runtime types at the call site to optimize. If a call site is stable, the runtime can inline the target or eliminate intermediate steps. If a call site frequently switches targets or encounters many distinct types, optimization becomes more complex and may require guards or generic paths.

When evaluating performance, measure under proper warm-up conditions and inspect with JFR or profiling tools. Do not conclude `invokedynamic` is slower than `invokevirtual` or reflection from the instruction name alone. Results depend on the target, call site stability, inlining capability, workload, and JVM version.

With `MutableCallSite`, changing the target can affect JIT optimization assumptions. The runtime must account for target publication and invalidation or deoptimization costs when linking strategies change. This is one reason to use mutable call sites only when runtime behavior genuinely needs to vary.

## 13. Connections to Other JVM Runtime Topics

- **Class loading and linking:** `invokedynamic` relies on the class file's constant pool and `BootstrapMethods`; the bootstrap method is resolved during call site linking.
- **Bytecode verification:** instructions and descriptors must conform to class file format and JVM type rules.
- **JIT compilation:** stable targets can be optimized, inlined, or specialized based on runtime profiles.
- **Memory:** capturing lambdas can retain references to objects; if a call site or lambda object is long-lived, those references can extend object lifetimes.
- **Class loaders:** bootstrap methods and method handles can hold references to classes or class loaders; pay attention when building plugin systems or dynamic class-loading runtimes.
- **Threads:** `MutableCallSite` and `VolatileCallSite` have different target publication semantics; target updates must adhere to the corresponding synchronization API.
- **JFR and diagnostics:** JFR can help observe class loading, compilation, and thread behavior around when call sites are used.

## 14. Self-Check After the Lesson

1. How does `invokedynamic` differ from `invokevirtual` in determining its target?
2. Which two indices does `CONSTANT_InvokeDynamic` store, and what does each index mean?
3. What information does `BootstrapMethods` hold? Why do static bootstrap arguments differ from arguments passed on the operand stack on each call?
4. What are the three foundational arguments the JVM passes to a bootstrap method?
5. Why must the target `MethodHandle` have a type matching the `CallSite` descriptor?
6. Distinguish `ConstantCallSite`, `MutableCallSite`, and `VolatileCallSite`.
7. How is a lambda capturing variable `offset` represented in the factory call site descriptor?
8. Why should `BootstrapMethodError` be read together with the exception in `Caused by`?
9. Use `javap -c -v` to find the bootstrap method of a lambda or string concatenation in your class file.
10. Why can you not conclude `invokedynamic` is always slower or always faster than other invocation instructions?

## Summary

`invokedynamic` enables the JVM to link an invocation through a bootstrap method. The class file describes the call site using `CONSTANT_InvokeDynamic` and `BootstrapMethods`; the bootstrap method receives `Lookup`, a name, a `MethodType`, and static arguments, then returns a `CallSite` holding a properly typed target `MethodHandle`. The JVM resolves the call site on demand and uses the target for subsequent calls. This mechanism underpins lambdas, method references, modern string concatenation, and many dynamic language runtimes. When diagnosing issues, trace the instruction, constant pool, bootstrap arguments, descriptor, and root cause inside `BootstrapMethodError` using `javap -c -v` and stack traces.
