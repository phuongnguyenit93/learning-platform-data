# Comparing the Official API with Java 22 Preview Examples and Bytecode Libraries in Use

## Background and current status

Java 22 introduced the **Class-File API** as a preview via JEP 457. The API was further refined in JDK 23 via JEP 466 and became an official API starting in JDK 24 via JEP 484. As of 25/11/2026, JDK 27 is the latest feature release and JDK 25 is the latest LTS; the Class-File API remains a stable API in the `java.lang.classfile` package of the `java.base` module.

| JDK | JEP | Status | Usage |
|---|---|---|---|
| 22 | [JEP 457](https://openjdk.org/jeps/457) | First preview | Preview must be enabled when compiling and running. |
| 23 | [JEP 466](https://openjdk.org/jeps/466) | Second preview | Preview of the exact JDK 23 must be enabled; API may still change. |
| 24 | [JEP 484](https://openjdk.org/jeps/484) | Final, official | `--enable-preview` is not required. |
| 25–27 | Same final API | Stable | Use the API in `java.lang.classfile`; JDK 27 supports class-file version 71. |

Therefore, preview source code from JDK 22 should only be treated as historical material or input for migration. When writing new tools, use the final API of JDK 24 or later. Do not use internal packages such as `jdk.internal.org.objectweb.asm`: that is not a supported Java SE API for applications.

## What problem does the Class-File API solve?

`.class` files store the structure that the JVM loads and executes: classes, fields, methods, the constant pool, attributes, instructions, exception tables, and related metadata. Tools such as compilers, proxy frameworks, agents, instrumenters, security checkers, and dependency analyzers often need to read or transform this structure.

Before the standard JDK API, many projects used libraries such as ASM, Byte Buddy, or Javassist. The JDK also had an internal copy of ASM to serve the platform itself, but application code should not depend on that internal copy.

The Class-File API introduces a standard model into Java SE consisting of:

- **Models and Elements:** immutable representations of class files, methods, fields, attributes, and instructions.
- **Builders:** create classes, methods, code, and class-file components.
- **Transforms:** read a model, keep, drop, or replace elements, and generate a new class file.
- **Symbolic descriptors:** use `ClassDesc`, `MethodTypeDesc`, and types in `java.lang.constant` instead of many raw name or descriptor strings.

The API supports both tree-structured access and sequential traversal. Models are parsed lazily; sections of data are only processed when accessed. This is useful for tools that only need to read a subset of class-file components.

## Differences between the Java 22 preview and the final API

### How preview is enabled

When trying JEP 457 on JDK 22, you must compile and run with preview for that exact version:

```shell
javac --enable-preview --release 22 PreviewClassTool.java
java --enable-preview PreviewClassTool
```

JDK 23 had its own preview round. Preview source code must be checked and recompiled with JDK 23; do not treat class files compiled in the JDK 22 preview as stable binaries for subsequent JDKs.

With the final API from JDK 24, no preview flag is needed:

```shell
javac --release 24 ClassTool.java
java ClassTool
```

If building with JDK 27 while needing to target JDK 24, `--release 24` can be used when compiling. Selecting a target class-file version does not automatically make newer APIs compatible with older runtimes; source code must still stay within APIs available in the target JDK.

### API name and invocation changes

The core ideas of the API were preserved across preview rounds: parse into models, build via builders, and transform via elements. However, preview does not guarantee source compatibility. JEP 466 continued adjusting the design and JEP 484 finalized the API; re-check signatures in the Java SE API rather than just changing compiler flags.

One noticeable change in the final API is that the operation for transforming an entire class is named `transformClass(...)`. This name clearly distinguishes it from transform methods on builders and from the more general `ClassFileBuilder.transform(...)`.

Example migrating the transform call from JDK 22 preview to the final API:

```java
// JDK 22 preview — illustrates code from the first preview round
byte[] updated = classFile.transform(model, transform);

// JDK 24+ final
byte[] updated = classFile.transformClass(model, transform);
```

This is a method-name difference directly visible in the final API. Do not extrapolate that merely renaming `transform` to `transformClass` completes migrating all preview code; also check parameter types, options, elements, and builder methods in the target JDK.

A larger difference lies in auxiliary packages. The JDK 22/23 previews included the `java.lang.classfile.components` package with utilities such as `ClassRemapper`, `ClassPrinter`, `CodeStackTracker`, and `CodeRelabeler`. That preview package is not in the package list of the final Class-File API from JDK 24. Therefore, do not keep `java.lang.classfile.components.*` imports assuming they are stable APIs. For remapping or instrumentation needs, write `ClassTransform`/`CodeTransform` on the final API or continue using a bytecode library with the corresponding abstractions; for printing class structures, you can use `javap -c -v` or build a custom model reader.

| Need | How to write in the final API from JDK 24 |
|---|---|
| Create context | `ClassFile.of()` |
| Parse byte array | `classFile.parse(bytes)` |
| Parse from path | `classFile.parse(path)` |
| Generate class file | `classFile.build(classDesc, classBuilder -> ...)` |
| Transform class | `classFile.transformClass(model, classTransform)` |
| Verify class file | `classFile.verify(bytes)` or `classFile.verify(model)` |

### Example parsing and transforming with the final API

The following example drops methods whose names start with `debug_`, then verifies the new class file:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.classfile.ClassTransform;
import java.lang.classfile.MethodModel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class ClassTool {
    public static void main(String[] args) throws IOException {
        Path input = Path.of(args[0]);
        Path output = Path.of(args[1]);

        ClassFile classFile = ClassFile.of();
        ClassModel model = classFile.parse(input);

        ClassTransform removeDebugMethods = ClassTransform.dropping(
                element -> element instanceof MethodModel method
                        && method.methodName().stringValue().startsWith("debug_"));

        byte[] transformed = classFile.transformClass(model, removeDebugMethods);
        List<VerifyError> errors = classFile.verify(transformed);

        if (!errors.isEmpty()) {
            throw new IllegalArgumentException("Invalid class file: " + errors);
        }

        Files.createDirectories(output.toAbsolutePath().getParent());
        Files.write(output, transformed);
    }
}
```

Compile and run with JDK 24 or later:

```shell
javac --release 24 ClassTool.java
java ClassTool input/Example.class output/Example.class
```

`ClassTransform.dropping(...)` expresses element-removal rules cleanly. When you do not want to modify an element in a custom transform, forward it using `builder.with(element)`; omitting an element from the builder drops it. After transformation, `verify` checks structural errors detected by the API's verifier, but does not prove application logic remains correct. Deleting methods can break calls from other classes, reflection, frameworks, or serialization.

### Process for migrating preview code to the final API

1. **Locate preview usage.** Find `java.lang.classfile` imports, build/transform calls, and any preview flags in compiler configurations.
2. **Switch to JDK 24+ for compilation.** Remove preview flags after updating source code to the final API.
3. **Verify names and signatures.** Pay particular attention to transform APIs, builder methods, options, and element types that changed across previews.
4. **Recompile the entire tool.** Do not reuse JDK 22 or 23 preview binaries as though they were stable binaries.
5. **Check input class files.** JDK 27 supports class-file versions up to Java 27; an older runtime does not automatically understand newer class-file versions just because the program calls the standard API.
6. **Verify transformed output.** Use `ClassFile.verify`, load the class in a test environment, run tests, and check attributes/metadata that the tool needs to preserve.

## Comparing the Class-File API with popular bytecode libraries

There is no dependency list for a specific project in this article's metadata. Therefore, the section below compares popular options in the Java ecosystem without claiming which library a project currently uses.

### Overview

| Criterion | Class-File API | ASM | Byte Buddy | Javassist |
|---|---|---|---|---|
| Provider | Java SE, `java.lang.classfile` package in `java.base`. | Standalone library by OW2. | Standalone library built on ASM. | Standalone library. |
| Abstraction level | Class-file models, elements, builders, and transforms. | Low, close to instructions and class-file structure. | High, focused on type generation, proxies, Advice, and instrumentation. | Has both source-level and bytecode-level APIs. |
| Reading class files | `ClassModel`, accessors, and element traversal. | `ClassReader`, visitor or tree API. | Via Byte Buddy abstractions and underlying ASM. | `ClassPool`, `CtClass`, `CtMethod`, and `javassist.bytecode`. |
| Generating bytecode | `ClassBuilder`, `MethodBuilder`, `CodeBuilder`. | `ClassWriter`, `MethodVisitor`, `Label`. | APIs describing types, methods, matchers, delegation, and Advice. | Can inject Java code as strings or manipulate instructions directly. |
| Transformation | `ClassTransform`, `MethodTransform`, `CodeTransform`. | Visitors, adapters, and tree nodes. | `AgentBuilder`, `redefine`, `rebase`, `Advice`, and transformers. | Modify `CtClass`, `CtMethod`, bytecode attributes. |
| External dependencies | No bytecode dependency outside the JDK. | Requires the corresponding ASM dependency. | Requires Byte Buddy; ASM is the underlying foundation. | Requires Javassist dependency. |
| Strengths | Standard JDK API, clear model, keeps up with class-file formats on JDK upgrades. | Fine-grained instruction control, good performance, mature ecosystem. | High-level class generation and instrumentation, well-suited for agents/proxies. | Easy to start with source-like operations while still having a low-level bytecode API. |
| Trade-offs | Requires a JDK with this API; low-level code still requires understanding class-file format and verifier. | Requires deeper knowledge of bytecode/stack/frames; dependency updates needed for new class-file versions. | Less direct instruction writing, but requires understanding abstractions and managing ASM dependencies. | Source snippets require type resolution and internal compilation; complex operations may require dropping to the bytecode API. |

### ASM: when low-level control is needed

ASM is a bytecode analysis and manipulation framework focused on performance. Its visitor API processes classes in a streaming fashion; its tree API represents structures as nodes for easier traversal and transformation.

Skeleton example reading a class with a visitor (the `main` method declaration is omitted or abbreviated):

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassVisitor;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;

public class AsmReadMethods {
  public static void main(String[] args) throws IOException {
    byte[] classBytes = Files.readAllBytes(Path.of(args[0]));
ClassReader reader = new ClassReader(classBytes);

reader.accept(new ClassVisitor(Opcodes.ASM9) {
    @Override
    public MethodVisitor visitMethod(
            int access,
            String name,
            String descriptor,
            String signature,
            String[] exceptions) {

        System.out.println(name + descriptor);
        return super.visitMethod(access, name, descriptor, signature, exceptions);
    }
}, 0);
  }
}
```

When generating or modifying classes, `ClassWriter`, `MethodVisitor`, `Label`, and instruction visitors are commonly combined. ASM fits when exact control over instruction order, frames, labels, and exception tables is required, or when an existing framework is already built on ASM.

ASM remains an actively maintained library. According to its official release page, ASM 9.11.1 was released on 17/10/2026; ASM 9.11 added the `Opcodes.V28` constant and explicitly noted that preview features are not yet supported. Therefore, choose an ASM version based on the class-file version and bytecode kinds to process, not merely the JDK version installed on the machine.

### Byte Buddy: when high-level type generation and instrumentation are needed

Byte Buddy helps create runtime classes, build proxies, modify classes, or inject logic into methods without writing individual opcodes. APIs such as `Advice`, method matchers, delegation, and agent builders allow expressing intent at a level close to Java constructs.

Illustrative example attaching Advice to the `run` method (assuming `Target` is the class to instrument):

```java
import net.bytebuddy.ByteBuddy;
import net.bytebuddy.asm.Advice;

import static net.bytebuddy.matcher.ElementMatchers.named;

new ByteBuddy()
        .redefine(Target.class)
        .visit(Advice.to(TraceAdvice.class).on(named("run")))
        .make();
```

`TraceAdvice` is an application-defined class with methods annotated with `@Advice.OnMethodEnter` or `@Advice.OnMethodExit`. This snippet only creates a `DynamicType.Unloaded`; the application still has to save the byte array or load the class via an appropriate mechanism.

Byte Buddy continues using ASM as its bytecode foundation. Byte Buddy 1.18.16 release notes record updating ASM to 9.11.1 and updating the ASM-to-Class-File API bridge; version 1.18.17 was released on 01/11/2026. This shows the Class-File API can coexist and integrate with high-level libraries rather than forcing every application to abandon Byte Buddy.

Choose Byte Buddy when the problem involves proxies, mocking, runtime code generation, agents, or Advice. If you only need to read a class file or replace a small attribute, the Class-File API or ASM can be more direct with fewer abstraction layers.

### Javassist: when modifying classes with code close to Java source

Javassist provides two API levels. `CtClass` and `CtMethod` allow working close to Java structures; `javassist.bytecode` provides a lower-level way to work with the constant pool and instructions.

Example inserting a statement at the start of a method:

```java
import javassist.ClassPool;
import javassist.CtClass;
import javassist.CtMethod;

ClassPool pool = ClassPool.getDefault();
CtClass type = pool.get("com.example.Target");
CtMethod method = type.getDeclaredMethod("run");

method.insertBefore("{ System.out.println(\"enter run\"); }");

byte[] transformed = type.toBytecode();
type.detach();
```

The source-level API reduces the amount of bytecode that must be written, but inserted source snippets must still compile and resolve types. With complex class loaders, modules, or runtime environments, inspect how Javassist defines classes and handles loader access permissions.

Javassist continues to be released; version 3.33.0-GA was published on 23/08/2026. Therefore, do not call this library legacy just because the JDK now has a standard API. Evaluate based on needs, maintenance level, class-file version compatibility, and existing integration.

## Does the Class-File API replace ASM, Byte Buddy, or Javassist?

There is no single option suited to every layer of work:

- The Class-File API is a natural choice when a tool needs a Java SE API, directly reads/writes/transforms class files, and runs on JDK 24 or later.
- ASM remains useful when needing an instruction-level API, performance, the visitor/tree ecosystem, or maintaining compatibility with frameworks built on ASM.
- Byte Buddy is a better fit when needing proxies, subclasses, Advice, mocking, or agents at a high abstraction level.
- Javassist is useful when wanting to modify classes with source-like snippets or needing its low-level bytecode API.

The Class-File API also does not automatically replace all runtime features of these libraries. It reads, generates, and transforms class-file byte arrays; defining classes, installing agents, instrumenting running classes, managing class loaders, or orchestrating lifecycles remain the responsibility of other APIs/runtimes.

## Strategy for selection and migration in a project

Before replacing a library, list the bytecode tasks actually needed:

1. Reading metadata or checking dependencies.
2. Generating new classes or new methods.
3. Injecting instrumentation into existing methods.
4. Creating proxies, subclasses, mocks, or Advice.
5. Supporting new class-file versions and compiler/framework-specific attributes.
6. Integrating with Java agents, class loaders, or build plugins.

Then choose by scope:

| Need | Selection guidance |
|---|---|
| Only parse, inspect, or transform class files using a JDK API | Try `java.lang.classfile`. |
| Fine-grained modification of opcodes, labels, stack frames, or exception tables | Compare the Class-File API and ASM using a tested prototype. |
| Generating proxies, mocks, runtime subclasses, or method Advice | Keep Byte Buddy's abstractions if they are working well. |
| Inserting small Java code snippets into methods | Consider Javassist; additionally evaluate type resolution and class loaders. |
| Tools that must run on JDKs below 24 | Use an external library compatible with the target runtime; the Class-File API is not present in those JDKs. |

When migrating from an external library to the Class-File API, migrate one independent task at a time and measure performance, output size, attribute preservation, stack-map generation, class loading, and agent behavior. Do not replace all dependencies merely because the new API has become part of the JDK.

## Key takeaways

- JEP 457 in JDK 22 and JEP 466 in JDK 23 were preview releases; JEP 484 made the Class-File API a final API starting in JDK 24.
- Previews require `--enable-preview` and must be tested against the exact preview JDK; the final API from JDK 24 does not require this flag.
- One clear difference in the final API is `ClassFile.transformClass(...)`; do not assume preview code will compile unchanged.
- JDK 27 includes stable `java.lang.classfile` and supports Java 27 class-file versions; older runtimes do not automatically support newer class formats.
- ASM, Byte Buddy, and Javassist remain actively maintained options. The Class-File API is a new standard API in the ecosystem, not a declaration that external bytecode libraries are obsolete.
- Choose tools based on abstraction level and runtime requirements; test transformed classes and verify metadata required by frameworks.

## References

### JEPs and JDK documentation

- [JEP 457 — Class-File API (Preview, JDK 22)](https://openjdk.org/jeps/457)
- [JEP 466 — Class-File API (Second Preview, JDK 23)](https://openjdk.org/jeps/466)
- [JEP 484 — Class-File API (JDK 24)](https://openjdk.org/jeps/484)
- [Java SE 22 Preview API — `ClassFile.transform`](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/classfile/ClassFile.html)
- [Java SE 22 Preview API — `java.lang.classfile.components`](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/classfile/components/package-summary.html)
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Java SE 27 API — Package `java.lang.classfile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html)
- [Java SE 27 API — `ClassFile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html)

### Bytecode libraries

- [ASM — Official Project Site](https://asm.ow2.io/)
- [ASM — Versions and Release Notes](https://asm.ow2.io/versions.html)
- [Byte Buddy — Official Project Site](https://bytebuddy.net/)
- [Byte Buddy — Release Notes](https://github.com/raphw/byte-buddy/blob/master/release-notes.md)
- [Javassist — Official Project Site](https://www.javassist.org/)
- [Javassist — Releases](https://github.com/jboss-javassist/javassist/releases)
