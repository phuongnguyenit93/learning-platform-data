# Transformation Limits for Frameworks and Bytecode Generators

> Updated 29-11-2026. The Class-File API (`java.lang.classfile`) has been stable since JDK 24 under JEP 484. This article uses the current Java SE 27 API. Distinguish transforming class file bytes before loading from altering the definition of a class already loaded by the JVM; those two tasks have different mechanisms and limits.

Frameworks, agents, and bytecode generation tools often need to modify class files to add timing code, permission checks, proxies, call weaving, or runtime-generated classes. The Class-File API provides a high-level model for reading, generating, and transforming class files without manually manipulating individual bytes, constant pool indices, or instruction offsets.

Even so, a class file written successfully to bytes is not guaranteed to load, link, or work properly in an application. Tools must account for class file versions, the JVM verifier, extended attributes, class loaders, modules, dependent classes, and instrumentation rules. These are constraints that must be designed for from the start when building a framework or bytecode generator.

## 1. Distinguishing Three Transformation Scopes

Before choosing an API, determine when and what you need to transform:

| Scope | Mechanism | Key Limitations |
| --- | --- | --- |
| Transforming standalone `.class` files before execution | `ClassFile.parse(...)`, `ClassFile.transformClass(...)`, `ClassFile.build(...)` | The tool is responsible for writing new files, updating dependent classes, and testing transformed artifacts |
| Transforming classes while the JVM is loading them | `java.lang.instrument.ClassFileTransformer` combined with `Instrumentation.addTransformer(...)` | The transformer must return a valid class file before the JVM defines the class; transformer ordering and class loaders affect the outcome |
| Modifying already-loaded classes | `Instrumentation.retransformClasses(...)` or `redefineClasses(...)` | The JVM restricts structural class changes; you cannot arbitrarily add/remove fields, methods, or change inheritance relationships |

The Class-File API operates on the byte structure of class files and produces new bytes. It does not define classes into a class loader itself, does not replace already-loaded classes in the JVM, and does not manage the lifecycle of a Java agent. When you need load-time transformation or modification of running classes, combine the Class-File API with the appropriate mechanisms from `java.instrument` or application-managed class loaders.

## 2. Stable Class-File API and Support Scope

The Class-File API resides in the `java.lang.classfile` package of the `java.base` module. It is a public Java SE API as of JDK 24, not a preview API, and requires no `--enable-preview`.

| JDK | JEP | Status |
| --- | --- | --- |
| 22 | [JEP 457](https://openjdk.org/jeps/457) | Preview 1 |
| 23 | [JEP 466](https://openjdk.org/jeps/466) | Preview 2 |
| 24 | [JEP 484](https://openjdk.org/jeps/484) | Stable API, included in Java SE |
| 25–27 | — | API remains stable |

Core components of the API include:

- `ClassFile`: context for reading, transforming, building, and verifying class files.
- `ClassModel`: immutable model representing a parsed class file.
- `ClassElement`, `MethodModel`, `FieldModel`, `CodeModel`: elements making up classes, methods, fields, and code instructions.
- `ClassBuilder`, `MethodBuilder`, `CodeBuilder`: builders for creating classes, methods, and method bodies.
- `ClassTransform`, `MethodTransform`, `CodeTransform`: rules for transforming the corresponding elements.

The API uses models, builders, and transforms to retain unchanged parts while regenerating modified parts. It manages many format details such as the constant pool, instruction labels, offsets, and stack maps in supported cases. Tools still must determine the exact changes to perform and ensure the resulting output makes sense for the program.

## 3. Limits of a Single Transformation

`ClassFile.transformClass(model, transform)` transforms a `ClassModel` into the bytes of a new class file. The transform is invoked on the elements of the class and can retain, drop, or replace them.

The following example removes methods whose names start with `debug` from a standalone class file:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;

public class RemoveDebugMethods {
    public static void main(String[] args) throws IOException {
        Path input = Path.of(args[0]);
        Path output = Path.of(args[1]);

        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(input);

        ClassTransform transform = ClassTransform.dropping(element ->
                element instanceof MethodModel method
                        && method.methodName().stringValue().startsWith("debug"));

        byte[] transformed = classFile.transformClass(model, transform);
        var errors = classFile.verify(transformed);
        if (!errors.isEmpty()) {
            throw new IllegalStateException("Class file has verifier errors: " + errors);
        }

        Files.write(output, transformed);
    }
}
```

This example transforms only a single class file. It does not locate and update other classes that call the removed methods. If `ServiceImpl` calls `Target.debugTrace()`, removing the method from `Target` can cause `ServiceImpl` to fail with `NoSuchMethodError` at link time or runtime. `ClassFile.verify(...)` on `Target` does not prove that the rest of the application has no remaining references to that method.

Therefore, frameworks must distinguish:

- **Local changes:** modifying a method body or adding metadata without altering the contract seen by callers.
- **Contract changes:** renaming classes, methods, descriptors, access flags, superclasses, or interfaces, or removing members. Calling classes, reflection, annotation processors, framework configurations, service descriptors, and serialized data may depend on that contract.
- **Cross-class changes:** renaming or moving a class usually requires updating many class files, module descriptors, resources, and related metadata. A single `ClassTransform` does not automatically search and update the entire dependency graph.

## 4. Structural Changes to Loaded Classes Are Restricted

The Class-File API can produce a new class file with a different structure. However, when using `Instrumentation.redefineClasses(...)` or `retransformClasses(...)` to modify already-loaded classes, the JVM enforces strict rules for hot swapping.

By the instrumentation contract, redefining an already-loaded class cannot:

- Add, remove, or rename fields.
- Add, remove, or rename methods.
- Change method signatures.
- Change modifiers of classes, fields, or methods in ways restricted by the JVM.
- Change inheritance relationships.
- Modify `NestHost`, `NestMembers`, `Record`, or `PermittedSubclasses` attributes.

Changes typically permitted by instrumentation include modifying method bodies, the constant pool, or attributes within JVM-allowed limits. If a framework needs to add state fields or helper methods to a running class, `redefineClasses` is not the mechanism for doing so.

Depending on the goal, you can choose another approach:

- Transform class files before the classes are loaded.
- Use a custom class loader to define a new class from transformed bytes.
- Generate a subclass, proxy, or decorator when extension is possible via a public contract.
- Move additional state into an external table such as `ClassValue` or an instance-keyed structure, if the design permits.
- Plan for a restart or redeploy if the schema of a running class must change.

## 5. Class Loaders and Modules Are Part of the Contract

Two classes with the same binary name defined by two different class loaders are two distinct runtime types. Bytecode can be structurally valid yet still fail to link if it references a class defined in a loader that is not visible.

A framework must explicitly establish:

- Which loader will define the generated class and whether that class loader can see all referenced types.
- Whether the new class's package matches the expected package and module.
- Whether referenced types are accessible under access control and module boundaries.
- Whether nestmate relationships, sealed hierarchies, record components, or module metadata remain consistent after transformation.
- Whether the generated class carries the appropriate protection domain (`ProtectionDomain`) and security policy for the application.

These issues cannot be resolved merely by replacing class name strings in the constant pool. Frameworks must coordinate bytecode, class loaders, the module graph, and the class definition mechanism. For Java agents, `Instrumentation.redefineModule(...)` can adjust certain module reads, exports, or opens when permitted by the JVM; it does not automatically fix every linkage error caused by class loaders.

## 6. The Verifier, Stack Maps, and Bytecode Validity

The JVM verifies bytecode before allowing execution. Transforming a method body can alter operand stack depth, stack types, local variables, branch targets, exception handlers, and control-flow merge points.

The Class-File API helps regenerate many dependent structures:

- Constant pool entries and their corresponding references.
- Labels and instruction positions when the code array changes.
- Branch offsets and short-jump expansion when necessary.
- `max_stack`, local variable information, and stack maps according to builder rules.
- Exception handler structures attached to the code.

However, the builder producing bytes does not mean the transform's logic is valid. For example, if a transform inserts an `invokevirtual` instruction when the operand stack lacks the receiver and properly typed arguments, the class may fail at the verifier stage or at runtime.

### Checking Results with `ClassFile.verify`

The API provides `ClassFile.verify(byte[])` and `ClassFile.verify(ClassModel)` to return a list of any `VerifyError` instances found:

```java
import java.lang.classfile.ClassFile;
import java.util.List;

static void verifyTransformedClass(byte[] bytes) {
    List<VerifyError> errors = ClassFile.of().verify(bytes);
    if (!errors.isEmpty()) {
        throw new IllegalStateException("Bytecode failed verifier: " + errors);
    }
}
```

This check should run in the framework's pipeline after every transformation. It still does not replace testing class loading on the target JVM, testing linkage against real dependencies, or testing business behavior.

### Stack Maps and the Class Hierarchy Resolver

`StackMapTable` assists the verifier in checking types at basic blocks. By default, `StackMapsOption.STACK_MAPS_WHEN_REQUIRED` attempts to reuse compatible stack maps or regenerate them when needed. Generation can fail if the code contains unreachable regions or legacy `jsr`/`ret` jump instructions.

The default `DeadCodeOption.PATCH_DEAD_CODE` can replace unreachable code regions with dummy code to produce valid stack maps. If a tool needs to keep dead code intact, it must deliberately choose how to handle stack maps and provide valid frames when required. Do not switch arbitrarily to `DROP_STACK_MAPS`: for class versions requiring stack maps, bytecode with branches or exception handlers lacking valid frames will fail the verifier.

When generating code referencing classes outside the system class loader, the default resolver may lack sufficient information. Frameworks running in application servers, plugin hosts, or agents should supply a `ClassHierarchyResolver` matching the actual class loader so the API can compute common superclasses/interfaces and generate accurate stack maps.

## 7. Attributes Can Contain References Invisible to the Framework

Class files contain many attributes beyond bytecode, such as annotations, generic signatures, nest metadata, record components, module metadata, line numbers, and debug info. Some attributes reference the constant pool or positions in the code array. When those positions shift, the API can update references it understands.

Not every attribute has dependencies managed by the API. `AttributeMapper.AttributeStability` describes the level of dependency:

| Level | Meaning During Transformation |
| --- | --- |
| `STATELESS` | Contains only self-contained data; can be copied verbatim |
| `CP_REFS` | Has constant pool references; requires index translation if the constant pool changes |
| `LABELS` | Has references to code array positions; requires updating if the code changes |
| `UNSTABLE` | References structures that the API does not fully manage; rewriting may no longer be accurate |
| `UNKNOWN` | The API does not know the structure or dependencies of the attribute |

The default `AttributesProcessingOption.PASS_ALL_ATTRIBUTES` retains original attributes. This helps preserve metadata, but does not guarantee `UNKNOWN` or `UNSTABLE` attributes remain accurate if a transform changes the structures those attributes reference.

Frameworks can choose `DROP_UNKNOWN_ATTRIBUTES` or `DROP_UNSTABLE_ATTRIBUTES` to drop attributes that cannot be guaranteed. This is a compatibility trade-off, not a harmless optimization: annotations or metadata used by other frameworks may disappear. If you need to preserve custom attributes, register an appropriate `AttributeMapper` accurately describing read/write behavior and the `AttributeStability` level; mark an attribute as stable only when you fully understand its data dependencies.

## 8. Compatibility with Class Files from Other JDKs

A runtime supports only the class file versions it understands. `ClassFile.latestMajorVersion()` reports the highest major version supported by the current runtime. JDK 27 has major version 71. If `ClassFile.parse(...)` encounters a malformed class file or a version newer than the runtime, it may throw `IllegalArgumentException`.

Parsing is also lazy: `parse(...)` can return a `ClassModel` before all nested structures have been analyzed. An accessor reading invalid data may throw `IllegalArgumentException` later. Therefore, frameworks should not simply wrap the `parse` call and consider the entire class file validated.

For tools that must run across multiple JDK versions:

- Check major/minor versions before applying rules that make assumptions about instructions or attributes.
- Define a clear range of supported class file versions; if a newer version is encountered, skip it safely or reject it with an informative message rather than guessing its structure.
- When building class files for older runtimes, explicitly set the target version with `ClassBuilder.withVersion(...)`; also emit only instructions and attributes supported by the target runtime.
- Do not merely lower the major version of a newer class and expect it to run on an older JDK. New opcodes, constant pool entries, attributes, and verifier rules may still be unsupported by that runtime.
- Recognize preview class files carrying minor version `65535`. The JVM loads preview classes only on the exact matching Java version with preview enabled; transformations do not automatically strip preview dependencies.

Transforms that process every `ClassElement` or `CodeElement` should define a policy for new element kinds introduced in later JDKs. If the logic must understand every element kind, fail when encountering an unknown element or an unsupported class version. If it modifies only one specific element kind, forward other elements via `builder.with(element)` when they are unaffected by the change. Omitting an element in a transform removes it from the output class file.

## 9. Limits of Java Instrumentation

`ClassFileTransformer` is the hook for transforming class files while the JVM defines, redefines, or retransforms classes. Agents register transformers using `Instrumentation.addTransformer(...)`.

When a transformer does not need to modify a class, it should return `null`. When making changes, the transformer must create and return a new `byte[]`; do not mutate the input `classfileBuffer` in place. When multiple transformers are present, the output bytes of the preceding transformer become the input to the next transformer.

Key limitations:

- Transformers run before the JVM verifies and applies the class file. The JVM can still reject output bytes if they violate format, verifier, or redefinition rules.
- Retransformation capability is optional. An agent must declare `Can-Retransform-Classes: true` in its manifest, register the transformer with `canRetransform = true`, and check `Instrumentation.isRetransformClassesSupported()`.
- Transformers must properly support retransformation semantics. For non-retransform-capable transformers, the JVM reuses previous transformation output; for retransform-capable transformers, `transform` is invoked again.
- During retransformation, transformer invocation order is determined by capable/incapable grouping and registration order. Do not assume a transformer always receives the raw original bytes untouched by any transformation.
- If a transformer throws an exception, the JVM continues calling other transformers and proceeds with the load/redefine/retransform request; throwing an exception is not a reliable way to abort the entire operation. Log the issue and return `null` when you want to skip a problematic class in a controlled manner.
- Transforming core JDK classes that the transformer itself needs to load or resolve at runtime can cause class circularity or `LinkageError`. Avoid circular dependencies and constrain which classes an agent is allowed to transform.

In production agents, filter by module, class loader, class name, and required conditions before parsing. Do not parse every class in the JVM if you only need to instrument one application package.

## 10. A Valid Class File Is Not Automatically Framework-Compatible

Bytecode can pass the verifier and still break a framework's contract. For example:

- Spring or dependency injection frameworks may rely on constructors, annotations, modifiers, generic signatures, or method names to create beans and proxies.
- ORMs may rely on constructors, field access, getters/setters, annotations, and record metadata.
- Serialization frameworks may rely on field names, `serialVersionUID`, special constructors, or custom serialization methods.
- Coverage, profiling, and monitoring agents may rely on line numbers, local variable tables, method identities, and transformer ordering.
- Proxy frameworks may require non-`final` classes, overridable methods, and accessible constructors.

When editing a method body, preserve unrelated annotations, exception declarations, generic signatures, access flags, and metadata. When adding or removing members during an offline build, re-verify every tool consuming metadata and every class referencing those members.

If multiple agents instrument the same class, test transformer ordering and interoperability. A non-idempotent transform can inject the same code multiple times during retransformation. Design rules to detect already-instrumented state or adhere strictly to JVM semantics to prevent repeated transformations.

## 11. Safe Workflow for Frameworks and Bytecode Generators

A practical pipeline can be structured in the following order:

1. **Define the goal:** offline artifact, load-time transformation, or live redefinition.
2. **Define the support scope:** JDK runtime, class file version, preview markers, class loaders, modules, and allowed classes for transformation.
3. **Analyze dependencies:** identify modified methods/fields/classes along with callers, reflection lookups, annotations, resources, and dependent metadata.
4. **Pick the narrowest transform:** use `ClassTransform`, `MethodTransform`, or `CodeTransform` at the smallest scope; forward unmodified elements with `builder.with(...)`.
5. **Handle attributes:** decide whether to retain, map, or drop custom/unknown/unstable attributes; do not assume metadata remains valid after code changes.
6. **Rebuild and check:** run `ClassFile.verify(...)`, inspect the version, load the class on the target JVM, and verify linkage against real dependencies.
7. **Test behavior:** run tests covering branches, exceptions, reflection, proxies, serialization, and frameworks consuming the transformed class.
8. **Control runtime execution:** for agents, verify manifest attributes, retransformation support, transformer ordering, logging, idempotency, and rollback capability.

Retain the original bytes, transformed bytes, and transform version metadata so you can compare differences, reproduce bugs, and roll back. For frameworks running in multi-plugin or multi-agent environments, provide allowlist/denylist configuration rather than transforming every visible class.

## 12. When to Use the Class-File API vs. Other Libraries?

The Class-File API is a strong default when a framework can require JDK 24 or later and wants to rely on a public Java API for reading, generating, or transforming class files. It avoids depending on internal JDK implementations and offers a model aligned with the class file format of the running JDK.

External bytecode libraries such as ASM remain valuable. Frameworks that must support JDKs older than Java 24, rely on an established ASM plugin ecosystem, or need specialized utilities can continue using those libraries. Do not use internal packages such as `jdk.internal.org.objectweb.asm` as an application dependency: they are not public APIs with compatibility guarantees.

Choose your tooling based on your product's minimum supported JDK, required level of class file control, custom attribute needs, runtime instrumentation requirements, and ability to test on real class loaders. Switching bytecode libraries does not by itself eliminate the limits of the verifier, class loaders, or JVM redefinition.

## References

- [JEP 457 — Class-File API (Preview), JDK 22](https://openjdk.org/jeps/457)
- [JEP 466 — Class-File API (Second Preview), JDK 23](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API, JDK 24](https://openjdk.org/jeps/484)
- [Class-File API — Java SE 27, `ClassFile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [ClassFileTransform — Java SE 26 API and transform guide](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/classfile/ClassFileTransform.html)
- [ClassFile.AttributesProcessingOption — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.AttributesProcessingOption.html)
- [AttributeMapper.AttributeStability — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/AttributeMapper.AttributeStability.html)
- [ClassFile.StackMapsOption — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.StackMapsOption.html)
- [Instrumentation — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [ClassFileTransformer — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
