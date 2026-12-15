# Auditing Reflection, Annotation Processing, and Bytecode Generation

When upgrading an application to Java 21, three technology areas require thorough auditing: reflection, annotation processing, and bytecode generation. They commonly appear in frameworks, dependency injection/serialization libraries, ORMs, mappers, compiler plugins, testing tools, and runtime observability agents. Application code may not call these APIs directly and still be affected when a library attempts to access an internal package, run an annotation processor, or parse class files produced by the newer JDK.

Java 21 continues enforcing strong encapsulation under the Java Platform Module System (JPMS), uses class-file version 65, and supports standard annotation processing APIs. The safe upgrade path is to identify which packages must be opened for reflection, declare annotation processors explicitly in the build, update bytecode reading/writing libraries to understand Java 21 class files, and eliminate dependencies on JDK internal APIs.

## 1. Scoping What Needs Auditing

Before changing code, list all components that use reflection or generate/read bytecode:

| Component | Upgrade Risk | What to Check |
|---|---|---|
| DI and configuration frameworks | Accessing private constructors, fields, or methods | Module access, packages needing `opens` |
| JSON/XML serializers | Reading/writing non-public fields | Reflection access and module descriptors |
| ORMs or persistence frameworks | Generating proxies, accessing entity fields | Library version, reflection, and bytecode |
| Annotation processors | Generating source code during compilation | Processor path, JDK compatibility, source version |
| Compiler plugins | Relying on internal javac APIs | Replace with supported APIs or upgrade versions |
| Bytecode generators | Parsing or generating class files | Support for class-file version 65 |
| Java agents/profilers | Transforming or redefining classes | Instrumentation API, class loaders, and modules |
| Test frameworks/mocking libraries | Creating proxies or accessing private members | Java 21 and JPMS compatibility |

Audit both direct code and dependencies. An application may contain zero `setAccessible(true)` calls and still fail when an ORM or serializer reflects on application classes. Likewise, an annotation processor runs only at build time yet can break compilation after changing the JDK.

## 2. Strong Encapsulation and Reflection from Java 17 Onward

Java 21 continues enforcing strong encapsulation for internal JDK packages. Since JDK 17, legacy mechanisms for relaxing internal access are no longer supported compatibility paths. Consequently, code relying on reflection to access private members or internal JDK packages can throw `InaccessibleObjectException`.

Example legacy code attempting to access an internal field:

```java
Field field = SomeJdkClass.class.getDeclaredField("internalState");
field.setAccessible(true);
Object value = field.get(target);
```

If the package containing the field is not opened to the application's module, `setAccessible(true)` can fail. This usually indicates a dependency relies on JDK implementation details.

Do not resolve this by opening all JDK packages or relying on obsolete compatibility flags. Look for public replacement APIs, upgrade libraries, or open only the exact application module packages when deep reflection is a legitimate requirement.

### 2.1. Distinguishing exports and opens in JPMS

In a module descriptor, `exports` and `opens` serve two distinct purposes:

| Declaration | Purpose | Use Case |
|---|---|---|
| `exports package.name` | Allows other modules to access public types in the package per module rules | Public API of the module |
| `opens package.name` | Permits deep reflection into non-public members at runtime | Frameworks needing to read/write private fields |
| `opens package.name to module.name` | Opens the package only to the specified module | Limiting reflection permissions |
| `open module name` | Opens all packages of the module for deep reflection | Use only when the entire module truly requires it |

Example of an application module with a public API and an entity package needing to be opened to a serializer:

```java
module com.example.application {
    exports com.example.api;

    opens com.example.domain
            to com.example.json;
}
```

Module `com.example.json` can deep-reflect into `com.example.domain`, while other packages remain encapsulated by module defaults.

Prefer targeted opening with `opens package to module`. `open module` widens access across every package, weakening encapsulation, and should be used only when the architecture genuinely requires it.

### 2.2. Using --add-opens as a Controlled Compatibility Measure

If a dependency cannot yet be replaced, you can open a specific package at runtime:

```bash
java \
  --add-opens com.example.application/com.example.domain=com.example.json \
  -jar application.jar
```

For an application running on the classpath (unnamed module), the target can be `ALL-UNNAMED`:

```bash
java \
  --add-opens java.base/java.lang=ALL-UNNAMED \
  -jar application.jar
```

This flag opens only the specified package to the target module. It does not turn an internal API into a stable supported API and does not guarantee compatibility with future JDKs.

When using `--add-opens` transitionally:

1. Record the source module, package, and target module.
2. Identify which library requires the access.
3. File an issue to upgrade or replace the library.
4. Add tests confirming when the flag is no longer needed.
5. Remove the flag once the dependency uses supported APIs.

Do not use `--illegal-access` as a solution for Java 21. This mechanism stopped reopening internal access in JDK 17; relying on it will not fix strong encapsulation errors.

## 3. Using Supported Reflection APIs

Standard reflection APIs remain in `java.lang.reflect`. When checking accessibility, prefer `canAccess` and `trySetAccessible` instead of assuming every member can be opened.

Example:

```java
import java.lang.reflect.Field;

class User {
    private String email = "dev@example.com";
}

class ReflectionExample {
    static Object readEmail(User user) throws ReflectiveOperationException {
        Field field = User.class.getDeclaredField("email");

        if (!field.trySetAccessible()) {
            throw new IllegalAccessException(
                    "Module has not opened the package containing User");
        }

        return field.get(user);
    }
}
```

`trySetAccessible()` returns `false` if access cannot be enabled. It helps code handle unopened modules explicitly. Whether invocation succeeds still depends on access rules and the module containing the class.

For methods or constructors, perform a similar check:

```java
Method method = User.class.getDeclaredMethod("normalize");
if (!method.trySetAccessible()) {
    throw new IllegalAccessException("Cannot access method");
}
method.invoke(user);
```

Do not enable private access by default for every member. If only public APIs are needed, call public methods or interfaces; deep reflection should be reserved for frameworks or components that truly require it.

### 3.1. When to Use MethodHandles

`MethodHandles` and `VarHandle` are supported APIs for dynamic invocation or variable access with explicit semantics. They are not a way to bypass module access: `MethodHandles.privateLookupIn` still obeys JPMS readability and package openness.

Example obtaining a `VarHandle` for a private field in an opened package:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

class Counter {
    private int value;
}

class HandleExample {
    static VarHandle counterValue() throws ReflectiveOperationException {
        MethodHandles.Lookup lookup = MethodHandles.privateLookupIn(
                Counter.class,
                MethodHandles.lookup()
        );

        return lookup.findVarHandle(
                Counter.class,
                "value",
                int.class
        );
    }
}
```

If `Counter` resides in a different named module from the lookup's module, the target module must open the corresponding package to the module calling `privateLookupIn`. Otherwise, obtaining the private lookup fails with an access error. When both classes belong to the same module, no extra `opens` directive is needed for this call.

Use `MethodHandles` when representing calls or field accesses as handles, when measured performance warrants it, or for operations like atomic access via `VarHandle`. Do not replace all reflection with `MethodHandles` under the mistaken belief that they bypass JPMS.

## 4. Auditing Reflection in Frameworks and Dependencies

Frameworks commonly rely on reflection to instantiate objects, inject dependencies, map JSON, or manage entities. When upgrading to Java 21, verify:

- Does the framework version declare Java 21 support?
- Does the framework use internal JDK packages?
- Are `--add-opens` or `--add-exports` flags required in launch scripts?
- Do model/entity packages need `opens` in module descriptors?
- Does reflection assume default constructors or specific fields exist?
- Do classpath tests mask errors that appear when running with named modules?

If the application runs on the classpath, classes normally belong to the unnamed module. This can make module-access tests behave differently from a deployment configured with named modules. If production uses JPMS, include at least one integration test running on the actual module path.

Inventory all module-opening flags currently in use:

```bash
# Example: search for flags in scripts or deployment configs
rg -- '--add-opens|--add-exports|--illegal-access' .
```

Classify findings by purpose. `--illegal-access` indicates legacy configuration to remove; `--add-opens` and `--add-exports` require an owner and specific justification.

## 5. Annotation Processing in Java 21

Annotation processing runs processors during compilation to inspect annotations and optionally generate source files, resources, or supporting code. Standard APIs live in the `java.compiler` module, primarily in `javax.annotation.processing`, `javax.lang.model`, and `javax.tools`.

Processors are commonly used to generate mappers, metamodels, builders, adapters, or registration code. They run in the build environment rather than as runtime reflection.

A typical processor:

```java
import java.util.Set;
import javax.annotation.processing.*;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.TypeElement;

@SupportedAnnotationTypes("com.example.GenerateAdapter")
@SupportedSourceVersion(SourceVersion.RELEASE_21)
public class AdapterProcessor extends AbstractProcessor {
    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        for (TypeElement annotation : annotations) {
            for (Element element : roundEnv.getElementsAnnotatedWith(annotation)) {
                // Analyze elements and accumulate data needed to generate sources.
            }
        }

        return false;
    }
}
```

Processors may be discovered via service providers or specified directly with compiler options. When upgrading the JDK, check both the APIs the processor uses and how the build discovers and invokes the processor.

### 5.1. Declaring Processors Explicitly in the Build

For reproducible builds compatible with newer JDKs, configure processors separately from the application's compile classpath. With `javac`, use:

```bash
javac --release 21 \
  --processor-path build/annotation-processors:build/processor-deps \
  -processor com.example.AdapterProcessor \
  -d build/classes \
  src/main/java/com/example/Customer.java
```

On Windows, the path separator for classpath/processor path entries is a semicolon instead of a colon. In Maven or Gradle, use the build tool's dedicated annotation processor configuration and pin the processor version and its dependencies.

If the processor is packaged as a named module, `--processor-module-path` can be used. Do not place processors on the runtime classpath simply because the compiler needs them; separating processor dependencies prevents pulling build tools into production applications.

### 5.2. Note on javac Default Behavior Changes Since JDK 23

On JDK 21, `javac` can automatically discover processors on the classpath by default if found. Starting in JDK 23, running annotation processing must be explicitly requested—for example, by specifying a processor, processor path/module path, or `-proc:only`/`-proc:full`.

Consequently, a build that works on JDK 21 by relying on automatic processor discovery may fail to generate code on a newer JDK if processors are not explicitly declared.

To make the build explicit:

```bash
javac --release 21 \
  -proc:full \
  --processor-path build/annotation-processors \
  -processor com.example.AdapterProcessor \
  -d build/classes \
  src/main/java/com/example/Customer.java
```

If a build does not use annotation processing, disable it explicitly with `-proc:none`. Avoid relying on the compiler accidentally discovering a processor on the compile classpath.

This is the distinction between **source/target release** and **compiler behavior**: `--release 21` sets the target language, bytecode, and Java APIs, but does not restore another JDK's default processor discovery behavior.

## 6. Auditing Processors and Generated Code

When upgrading processors to Java 21, check:

- Does the processor support the Java 21 source model and new annotations in the codebase?
- Does the processor declare an appropriate `@SupportedSourceVersion`?
- Does it use internal `com.sun.tools.javac.*` APIs or compiler implementation classes?
- Does it write files directly into the build directory instead of using `Filer`?
- Does it handle multiple processing rounds properly?
- Does it generate stable file names and avoid duplicate file generation across rounds?
- Does the processor depend on unguaranteed annotation processing order or element iteration order?
- Does the generated source compile with `--release 21`?

Use `Filer` to create sources or resources instead of writing directly to build directories:

```java
import java.io.IOException;
import java.io.Writer;
import javax.tools.JavaFileObject;

void generateAdapter() throws IOException {
    JavaFileObject generated = processingEnv.getFiler()
            .createSourceFile("com.example.generated.CustomerAdapter");

    try (Writer writer = generated.openWriter()) {
        writer.write("""
                package com.example.generated;

                public final class CustomerAdapter {
                    private CustomerAdapter() {}
                }
                """);
    }
}
```

`Filer` informs the compiler which files are created in each processing round and detects attempts by a processor to recreate the same file. If a processor must aggregate information across multiple types, accumulate data per round and emit files only once all inputs are available.

### 6.1. Avoid Depending on Internal javac APIs

Packages like `com.sun.tools.javac.*` are compiler implementation details, not stable APIs for processors. Code depending on them can break when switching JDKs or compiler versions.

Prefer supported APIs:

- `javax.annotation.processing` for processor lifecycle.
- `javax.lang.model` to inspect elements, types, and annotations.
- `javax.tools` and `Filer` for working with sources/resources.
- `com.sun.source.tree` and `com.sun.source.util` when needing published compiler tree APIs in module `jdk.compiler`, after verifying API and module scope.

If an existing processor depends heavily on javac internals, upgrade the library or migrate to supported compiler APIs before changing the JDK. Do not add broad `--add-exports` flags to internal javac packages to keep a legacy processor running long-term.

## 7. Java 21 and Class-File Version 65

Java 21 uses class-file major version **65**. Tools that read, analyze, modify, or generate bytecode must understand this class-file version and the structures Java 21 emits.

Inspect class files with `javap`:

```bash
javap -verbose -classpath build/classes com.example.Customer
```

Near the top of the output, look for:

```text
major version: 65
```

If an older bytecode tool understands only earlier JDK class files, it may fail with messages like "unsupported class file major version 65", skip attributes, or emit invalid bytecode.

Audit every component that handles class files, not just the compiler:

- Bytecode generators or proxy generators.
- Code coverage and mocking libraries.
- Static analyzers and obfuscators.
- Frameworks creating subclasses/runtime proxies.
- Agents using `ClassFileTransformer`.
- Build plugins analyzing bytecode dependencies.
- Class-file packaging or optimization tools.

Upgrade libraries to versions declaring Java 21 support, then test both reading class files and generating/loading produced classes.

## 8. Updating Bytecode Libraries and Generators

Libraries such as ASM or Byte Buddy provide APIs for reading and generating bytecode. When upgrading to Java 21:

1. Check the library version's release notes to confirm support for class-file version 65.
2. Update plugins or frameworks bundling older bytecode library versions.
3. Avoid forcing a newer dependency to reuse an older ASM version via dependency mediation.
4. Verify code generators properly handle records, sealed classes, nest-based access, and class-file attributes used by the application.
5. Run tests loading generated classes with production class loaders and modules.
6. If agents exist, test both transformation and retransformation on JDK 21 classes.

Do not rely only on compilation succeeding. A generator may produce class files the compiler never sees directly; failures appear only when the JVM defines the class or a framework accesses generated members.

### 8.1. Verify Compatibility in Both Directions

A bytecode tool may need to:

- **Read Java 21 class files:** parsers must accept major version 65 and understand relevant constant pool entries and attributes.
- **Emit Java 21 class files:** writers must emit valid class files with appropriate versions and stack map frames.
- **Preserve metadata:** annotations, generic signatures, record components, nest hosts/members, permitted subclasses, and debug info must not be inadvertently stripped.
- **Runtime compatibility:** generated classes must load and link on the target JDK.

If a library only reads class files without writing, or only writes a subset of bytecode, verify those limits explicitly. Do not assume "Java 21 support" implies support for every transformation operation.

## 9. Watch Out for Preview Class Files

If an application uses Java 21 preview features, the compiler requires `--enable-preview --release 21`, and the Java 21 runtime must also be launched with `--enable-preview`.

Class files produced from preview features carry a special minor version and are tied to that exact release. Preview class files should not be treated as long-lived artifacts to run across different JDK releases. For libraries or bytecode generators, avoid emitting preview class files unless the product maintains a strict deployment policy pinned to the same JDK release.

If preview features are unnecessary, build with `--release 21` without `--enable-preview`. This makes artifacts easier to deploy and test across Java 21-compatible runtimes.

## 10. Using --release 21 Appropriately

When using a newer JDK to build an application targeting Java 21, prefer:

```bash
javac --release 21 -d build/classes @sources.txt
```

`--release 21` combines the source level, target class-file version, and allowed Java SE API set for release 21. It catches code accidentally calling APIs introduced only in newer JDKs.

Avoid using only:

```bash
javac -source 21 -target 21 ...
```

This pair of options does not fully restrict platform APIs to Java 21 the way `--release` does. When building directly on JDK 21, normal builds work, but `--release` is especially valuable when building on a newer JDK to produce Java 21 artifacts.

Note that `--release 21` does not verify the bytecode of third-party dependencies and does not guarantee annotation processor compatibility. Verify processors, plugins, and bytecode tools in the build environment separately.

## 11. Auditing Java Agents and Instrumentation

Tools that generate or modify bytecode via `java.lang.instrument` include profilers, coverage agents, tracing agents, and mocking tools. When upgrading to Java 21, verify:

- Does the agent support class-file version 65?
- Does `ClassFileTransformer` handle different class loaders and modules properly?
- Does transformation preserve required attributes?
- Does the agent work for both early-loaded and dynamically loaded classes?
- Do retransformation and redefinition comply with JVM constraints?
- Does the startup configuration use `-javaagent` with the proper manifest and agent ordering?

Java 21 emits warnings in certain dynamic agent loading scenarios in preparation for tightening this behavior in future releases. If the system requires an agent, prefer configuring it at JVM startup via `-javaagent` whenever possible and check the deployment JDK runtime's guidance. Do not assume dynamic attach behavior remains unchanged across all versions.

## 12. Tools Supporting Migration Audits

Several tools can uncover dependencies on internal or deprecated APIs:

### 12.1. jdeps

`jdeps` analyzes dependencies at class/package granularity and can flag references to JDK internal APIs:

```bash
jdeps --jdk-internals --multi-release 21 application.jar
```

The output locates direct bytecode references to internal APIs. However, `jdeps` cannot detect all reflection constructed from string class/field names, JNI, or dynamic runtime behavior. Combine it with source searches, logs, and integration tests.

### 12.2. jdeprscan

`jdeprscan` scans for deprecated API usage in classes or JARs:

```bash
jdeprscan --release 21 application.jar
```

Deprecated does not mean removed, but results help schedule replacements before the next JDK upgrade. Check release notes and API docs for severity, deprecation version, and suggested alternatives.

### 12.3. Inspecting Bytecode and Modules

```bash
javap -verbose -classpath application.jar com.example.Customer
jar --describe-module --file application.jar
```

`javap` confirms class-file versions and class structure; `jar --describe-module` displays module descriptors or automatic module status. This output is helpful when investigating reflection or module resolution errors.

## 13. Practical Migration Workflow

Proceed in the following order:

1. **Build an inventory:** locate reflection, annotation processors, compiler plugins, bytecode libraries, and agents in both source and dependencies.
2. **Scan JDK internals:** run `jdeps --jdk-internals`, search for `--add-opens`/`--add-exports` flags, and inspect `InaccessibleObjectException` logs.
3. **Upgrade dependencies:** select framework, processor, and bytecode tool versions declaring Java 21 support.
4. **Fix module access:** use public APIs; declare targeted `opens` for application packages when deep reflection is a genuine requirement.
5. **Make annotation processing explicit:** configure processor paths/module paths and specify processors; ensure builds newer than JDK 21 still execute processors explicitly.
6. **Verify generated sources:** run clean builds, verify generated files are accurate without duplicates, and compile with `--release 21`.
7. **Verify bytecode:** confirm major version 65 and test reading/generating/loading classes on JDK 21.
8. **Test modules and class loaders:** run integration tests matching production configurations, including named modules if using JPMS.
9. **Test runtime agents:** verify transformation, startup flags, and agent compatibility.
10. **Remove workarounds:** remove module-opening flags or internal dependencies that are no longer needed once dependencies are upgraded.

## 14. Post-Migration Testing Matrix

| Area | Tests to Run | Passing Criteria |
|---|---|---|
| Reflection public APIs | Instantiate objects, invoke methods, and read properties | No access exceptions raised |
| Deep reflection | Serializers/ORMs access opened packages | Only permitted packages succeed |
| JPMS | Launch via module path | Modules resolve and access matches design |
| Annotation processors | Clean build with explicit processor path | Processors run and generated sources are complete |
| Newer JDKs | Build same processor config on newer JDKs | Does not depend on automatic processor scanning |
| Bytecode parsers | Read major version 65 class files | No unsupported version errors or lost metadata |
| Bytecode generators | Generate classes and load on Java 21 JVM | Classes verify, link, and execute cleanly |
| Agents | Run with `-javaagent` on JDK 21 | Transformers do not corrupt classes |
| Dependency scans | Run `jdeps`/`jdeprscan` | Warnings are triaged with a remediation plan |

Testing on JDK 21 is mandatory if Java 21 is the target runtime. If builds must also support newer JDKs, add a build job on those JDKs to catch compiler behavior changes, especially around annotation processing.

## 15. Common Pitfalls

| Error | Cause | Resolution |
|---|---|---|
| Calling `setAccessible(true)` on an unopened package | JPMS strong encapsulation | Use public APIs or open the exact application package |
| Adding `--add-opens` for the whole JDK | Masks dependencies on implementation details | Open only specific packages as time-boxed workarounds |
| Using `--illegal-access` | No longer restores internal access since JDK 17 | Remove flag and fix dependencies |
| Processor runs on JDK 21 but stops on JDK 23+ | Relied on legacy default automatic discovery | Explicitly declare processors/paths or `-proc:full` |
| Processor uses `com.sun.tools.javac.*` | Relies on internal implementation | Switch to supported annotation processing/language model APIs |
| Bytecode tool reports unsupported major version 65 | Parser/generator does not understand Java 21 class files | Upgrade bytecode libraries and plugins |
| Using only `-source 21 -target 21` on a newer JDK | Platform APIs are not fully restricted | Use `--release 21` |
| Testing only on classpath when production uses module path | Module access errors go undetected | Add integration tests running with named modules |
| Agent only attached dynamically after startup | Dynamic loading behavior changes across JDKs and emits warnings | Prefer configuring `-javaagent` at startup |

## 16. Guiding Principles When Upgrading to Java 21

When auditing reflection, annotation processing, and bytecode generation, focus on API stability and build reproducibility:

1. Use standard reflection and open only application packages that genuinely need deep access.
2. Replace JDK internal access with supported public APIs.
3. Declare annotation processors and build dependencies explicitly.
4. Do not rely on automatic processor discovery because `javac` behavior changed in newer JDKs.
5. Upgrade parsers, generators, and agents to support class-file version 65.
6. Use `--release 21` when building Java 21 artifacts on a newer JDK.
7. Test both classpath and module path if the application supports both deployment modes.
8. Gradually remove `--add-opens` workarounds and internal API references as dependencies are upgraded.
9. Re-verify when changing JDK vendors, builds, or major versions; never assume compiler and module behavior remain identical.

A complete migration goes beyond getting the application to start on Java 21. Frameworks must access the right packages, processors must generate code consistently, bytecode tools must read and emit valid classes, and builds must remain reproducible on both the target JDK and newer JDKs supported by the project.

## References

- [Oracle Java SE 21 — Java Platform Module System](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Module.html)
- [Oracle Java SE 21 — AccessibleObject](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [Oracle Java SE 21 — MethodHandles](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/MethodHandles.html)
- [Oracle Java SE 21 — Annotation Processing](https://docs.oracle.com/en/java/javase/21/docs/api/java.compiler/javax/annotation/processing/package-summary.html)
- [Oracle Java SE 21 — javac](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html)
- [Oracle Java SE 23 — javac](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html)
- [Oracle Java SE 21 — jdeps](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html)
- [Oracle Java SE 21 — jdeprscan](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeprscan.html)
- [Java Virtual Machine Specification, Java SE 21 — Class File Format](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-4.html)
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
- [JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451)
