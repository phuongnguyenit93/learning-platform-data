# The Role of JDK, Language Versions, and Compiler Options

## 1. Why Does a Java Analyzer Need to Know How the Program Was Compiled?

Imagine the same Java repository opened in an IDE with a newer JDK, compiled on CI with a different JDK, and run on a server using an older JDK. A static analysis tool may encounter situations where an API call “does not exist” in one environment yet is valid in another, new syntax is not recognized by the parser, or a call is missed because the analyzer's classpath differs from the build classpath.

In **static analysis of Java source code and bytecode**, the following questions directly affect conclusions about control flow (CFG), data flow, call graphs, nullness, taint, and security warnings:

- **Which compiler** and **which JDK** were used to build the artifact?
- **Which Java language version (source level)** is permitted?
- **Which bytecode format version (classfile target)** is generated?
- **Which platform and library APIs** is the program permitted to reference?
- Is the **JDK running the analyzer** the same as the JDK used to build or deploy?
- How do options such as `--release`, `-source`, `-target`, `-classpath`, `--module-path`, `--enable-preview`, and annotation processing change what the analyzer sees?

This lesson, **The Role of JDK, Language Versions, and Compiler Options**, belongs to the **Analysis Scope** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The goal is not merely memorizing `javac` flag names, but understanding how they determine the **program universe scope (analysis scope)** and the quality of Java warnings across IDEs, builds, and CI.

**Learning Outcomes:** After this lesson, you can distinguish four commonly conflated concepts (the JDK running the tool, source level, bytecode target, and permitted APIs), choose `--release` when targeting compatibility with a destination JDK, identify the impact of classpath/module path and annotation processors, explain false positives/false negatives caused by a mismatched analysis environment, and build a checklist to reproduce a scan.

> **Convention:** CLI examples use `javac`, `java`, and `javap` in an environment with a corresponding JDK. Versions such as Java 8/11/17/21 are **stable examples** of language levels and classfile formats, and do not imply your system uses those exact versions. Specific supported options must be checked against `javac --help` and the documentation for the **JDK version in use**.

## 2. Four Independent Concepts to Distinguish

| Concept | Question answered | Example | If misconfigured |
| --- | --- | --- | --- |
| **Compiler JDK** | Which `javac` version is actually running? | `javac` from JDK 17 | Parser, API set, and supported options may differ from expectations. |
| **Source level** | Which Java version's syntax is allowed in source? | `--release 11`, or `-source 11` | New syntax may be rejected or accepted out of scope. |
| **Classfile target** | Which classfile version is output bytecode compatible with? | `--release 11`, or `-target 11` | Target JVM may reject loading classes because classfiles are too new. |
| **Available platform APIs** | Which Java SE API version may code link against? | `--release 11` restricts platform APIs to release 11 | Accidentally using newer-JDK-only APIs fails when deployed on an older JDK. |

Beyond these four concepts lies another key variable: **the JDK or JVM used to run the analysis tool itself**. A static analyzer may be a Java program requiring JDK 21 to launch, while being designed to **analyze a Java 8 project**. A tool's startup requirement **does not mean** the project's source level or target must be Java 21.

### 2.1. Three Places That Can Carry Three Different JDKs

```mermaid
flowchart TD
    S["Java source + dependencies"] --> B["Build: javac from compiler JDK"]
    B --> C["Classfiles / JAR per target + release"]
    S --> A["Static analyzer: tool JDK + parser + models"]
    C --> A
    C --> R["Runtime: deployment JVM/JDK"]
    A --> W["Diagnostics / proof / warnings"]
    R --> X["Actual runtime behavior + APIs + class loader"]
```

A workflow may intentionally use a **newer compiler JDK** to compile code for an **older runtime JDK**, provided source/API/target are chosen accurately and dependencies are also compatible. The analyzer must know both the **intended target** and the **actual environment**; otherwise it may use the wrong models.

### 2.2. Example of an Explicitly Stated Deployment Target

```text
Compiler JDK:       JDK 17
Source release:     Java 11
Classfile release:  Java 11
Platform APIs:      Java 11 (using --release 11)
Target runtime:     Java 11 compatible
Analyzer runtime:   May require a different JDK per analyzer requirements
Dependencies:       Must separately be compatible with target runtime
```

In this example, **running the tool on a newer JDK** does not permit application code to freely use APIs newer than Java 11. At the same time, `--release 11` **does not automatically verify** every third-party dependency or deployment environment characteristic (modules, native libraries, service providers).

## 3. Source Level: Language Version Directly Affects Parser and AST

**Source level** determines which Java syntactic constructs may appear. It governs **how the parser interprets tokens**, which in turn affects the **AST**, symbol resolution, CFG statement kinds, and the rules the analyzer can run.

### 3.1. Language Features Requiring Version Awareness

| Feature | Java version when standardized | Analysis impact |
| --- | --- | --- |
| Lambdas and method references | Java 8 | Call graph must model callbacks, functional interfaces, and lambda-linking bytecode. |
| `var` for local variables | Java 10 | Parser must understand local type inference; `var` does not make Java dynamically typed. |
| Switch expressions (`switch` returning a value) | Java 14 | CFG must represent branch outcomes and `yield` properly. |
| Text blocks (`"""..."""`) | Java 15 | Parser understands multi-line literals; taint analysis still must track string origin when used as SQL/HTML. |
| Records (`record`) | Java 16 | Have constructors, accessors, and members generated per record rules; these must be resolved. |
| Pattern matching for `instanceof` | Java 16 | Pattern variable has scope and type information conditional on branch outcomes. |
| Sealed classes/interfaces | Java 17 | `permits` information can help bound subtypes under appropriate conditions. |

These milestones refer to the **Java release when each feature became standard**, not earlier preview releases. A feature may be previewed before standardization; that does not imply stable syntax or compatibility across all compiler versions.

### 3.2. Code Valid on Newer Releases May Be Rejected on Older Releases

```java
public class SourceLevelDemo {
    static int countLetters(String input) {
        var cleaned = input.trim();
        return cleaned.length();
    }
}
```

`var` for local variables is a Java 10+ language feature. If the code above is compiled with **Java 8 source level**, the parser/compiler must reject this use of `var`. If the analyzer's parser is configured for Java 8 while the project uses Java 17, it may likewise report *syntax not supported* or skip analyzing part of the AST.

Once inferred, `cleaned` still has a static type (`String` in this example). Nullness analysis still needs to know `input.trim()` can throw an NPE when `input == null`; **using `var` does not turn the type into `Object` or `Unknown`**.

### 3.3. An AST That Misunderstands Newer Features Can Skew Warnings

```java
static int lengthIfString(Object value) {
    if (value instanceof String s) {
        return s.length();
    }
    return 0;
}
```

The pattern variable `s` is only in scope on the successful `instanceof String` branch, where `s` refers to a non-null `String` (since `null instanceof String` is `false`). An analyzer supporting those semantics can avoid a false NPE warning at `s.length()`. An older analyzer that **cannot parse the pattern** cannot be considered to have fully checked this logic.

**Rule:** A parser error is not proof of a security bug in the code. It may be a **source-level mismatch** or analyzer version issue; fix the configuration/software before trusting deeper rule results.

## 4. `javac --release`, `-source`, and `-target`: Three Non-Equivalent Flags

### 4.1. Purpose of Each Option

| Option | Primary function | What it **does not guarantee** by itself |
| --- | --- | --- |
| `-source N` / `--source N` | Uses Java `N` syntax/source-level rules. | Does not automatically restrict all platform APIs to Java `N`. |
| `-target N` / `--target N` | Generates classfiles for target version `N`. | Does not automatically prevent code from referencing APIs present only in the newer compiler JDK. |
| `--release N` | Selects source level, classfile target, **and supported Java SE platform APIs** at release `N`. | Does not automatically ensure external dependencies, native code, or runtime config are compatible. |

`--release` was introduced in JDK 9 to support compiling toward a specific Java SE version in a controlled way. Which releases `N` are supported depends on **the `javac` version running**; you cannot assume every newer JDK can target every ancient JDK.

### 4.2. Example: `String.isBlank()` Appeared in Java 11

```java
public class ReleaseApiDemo {
    static boolean isEmptyOrWhitespace(String input) {
        return input.isBlank();
    }
}
```

With a compiler JDK supporting compilation for both Java 8 and Java 11, the two options yield different outcomes:

```bash
# Targeting Java 11: isBlank() API exists in Java 11.
javac --release 11 ReleaseApiDemo.java

# Targeting Java 8: must reject isBlank() because this API did not exist in Java 8.
javac --release 8 ReleaseApiDemo.java
```

`--release 8` must report a resolution failure for `String.isBlank()` against the Java 8 API. Meanwhile, using **only** `-source 8 -target 8` with a newer compiler JDK may still see APIs from the compiler's JDK, producing an older classfile target that **references an API absent in Java 8**. That is why `--release` should be preferred when supporting an older Java SE runtime.

### 4.3. Why Source + Target Are Insufficient to Guarantee Runtime Compatibility

```text
Newer Compiler JDK
   ├─ -source 8  → disallows Java syntax newer than 8
   ├─ -target 8  → produces Java 8 classfile format
   └─ classpath/platform APIs may still expose newer JDK APIs

When running on Java 8:
   classfile may load
   but calling an absent API can cause a linkage error at runtime.
```

A typical error when linking a missing API can be `NoSuchMethodError` (or another linkage error depending on the case), **not necessarily** `UnsupportedClassVersionError`. Conversely, if the **classfile format** is newer than what the JVM supports, the error is typically `UnsupportedClassVersionError` as soon as the JVM needs to load the class. Distinguish **API errors** from **bytecode version errors**.

### 4.4. Do Not Combine Conflicting Configuration Approaches

In build configuration, choose one **consistent versioning policy**. If targeting Java 11, `--release 11` is usually better than combining separate `source`/`target` flags with manual platform library paths. In `javac`, `--release` is not meant to be freely mixed with independent `-source`/`-target` flags; unsupported or conflicting combinations are rejected. Consult documentation for **the compiler in use** for valid flag combinations.

Note that `--release` controls only the **Java SE platform APIs** the compiler treats as available. If the app depends on a third-party JAR compiled for a newer Java version, or a library reflectively calls an API absent on the target runtime, check **dependency compatibility** separately.

## 5. Classfile Version: A Bytecode Analyzer Can Be Constrained Independently of the Java Runtime

When `javac` compiles a Java class, it emits a **classfile** with a **major version** indicating the format version. The JVM and bytecode-reading libraries must understand that format. Common milestones:

| Java SE release | Typical classfile major version | Example scenario |
| --- | ---: | --- |
| Java 8 | 52 | Java 8 application or older library. |
| Java 11 | 55 | Application built targeting Java 11. |
| Java 17 | 61 | Bytecode targeting Java 17. |
| Java 21 | 65 | Bytecode targeting Java 21. |

This is the **mapping for standard classfiles of the listed releases**; preview features may carry special markers/handling conditions. You cannot read only the major version and conclude all program APIs or runtime behaviors are compatible.

### 5.1. Compiler, JVM, and Bytecode Parser Have Different Limits

```text
Java code → javac --release 17 → classfile major 61
                                │
                                ├── JVM supporting major 61 → can load class
                                ├── Older JVM → UnsupportedClassVersionError
                                └── analyzer using older bytecode library
                                    → may fail to read classfile
```

An analyzer **capable of running on a newer JDK** does not necessarily support reading every newer classfile if its **internal bytecode parser library** has not been updated. Conversely, an analyzer whose parser supports newer classfiles can read bytecode **without running the application** on a matching target JVM. These two capabilities are not identical.

### 5.2. Inspecting Bytecode with `javap`

After compiling a class in a lab directory, you can inspect metadata and instructions:

```bash
javac --release 11 -g ReleaseApiDemo.java
javap -verbose ReleaseApiDemo
javap -c -p ReleaseApiDemo
```

In `javap -verbose` output, the `major version` field shows the classfile format. `javap -c` shows bytecode instructions, such as API calls. **This is a local inspection technique for learning**, not a mandatory step when authoring lessons. Ensure the `javac` in use supports release 11 and the class compiles without errors.

### 5.3. Bytecode Can Differ Even When Source Looks Almost Identical

Certain language constructs are lowered by compilers into different bytecode/JVM features:

- Lambdas/method references commonly use **`invokedynamic`** and corresponding bootstrap methods.
- String concatenation in newer compilers/targets may use **`invokedynamic`**, rather than a chain of `StringBuilder` calls as in older compilations. **Do not assert a single opcode across all compilers and targets.**
- Switch expressions, pattern variables, and newer constructs lower to check/branch instructions that a bytecode analyzer must reconstruct into a sound CFG.
- Some members may be compiler-generated (such as bridge methods for generics/covariant returns), which must be distinguished from business methods in the call graph.

Thus, **the same source idea** with different source/target/compiler settings can yield **different bytecode patterns**. A defect rule built on overly rigid opcode patterns may miss a valid compilation; analyzers grounded in data-flow/call-graph semantics have a better chance of broad coverage.

## 6. Java SE Library Versions and Third-Party Dependencies Are Not One Set

### 6.1. `--release` Controls Platform APIs, Not All JARs Automatically

```java
class ApiBoundary {
    static boolean hasText(String input) {
        return input != null && !input.isBlank();
    }
}
```

With `--release 8`, `String.isBlank()` cannot be referenced even if the JDK running `javac` contains that API. This prevents **Java SE API mismatches**. However, if the application also depends on an `external-library.jar` supporting only Java 17, the compiler may catch some cases where it cannot read the library's classfiles, yet there is **no guarantee** that `--release 8` alone verifies all runtime characteristics and multi-layer dependencies.

### 6.2. Classfile Compatibility Differs from API and Behavioral Compatibility

A library with classfile major version 52 (Java 8) **can** still reference a native library, a service provider, or an optional API absent at runtime. Another library may have bytecode with the same major version yet use reflection to invoke an API added in a newer JDK; failures appear only along specific runtime paths.

Therefore, saying “a dependency is Java 8 compatible” requires considering **at least** classfile format, platform and external APIs, module/class loader behavior, native code, and actual runtime environment conditions. Resolving symbols at compile time is **necessary**, but not always **sufficient** to prove runtime success.

### 6.3. Polymorphic Calls Depend on the Set of Classes the Analyzer Sees

```java
interface Formatter {
    String format(String value);
}

class SafeFormatter implements Formatter {
    public String format(String value) {
        return value == null ? "" : value.trim();
    }
}

class NullableFormatter implements Formatter {
    public String format(String value) {
        return null;
    }
}

static int length(Formatter formatter, String value) {
    return formatter.format(value).length();
}
```

If the analyzer sees **only** `SafeFormatter` on the classpath and assumes a closed world, it may ignore the `NullableFormatter.format()` path returning `null`. If production deploys a plugin using `NullableFormatter`, **a missing class in analysis scope creates a false-negative risk**. If the deployment guarantees `NullableFormatter` is never instantiated yet the analyzer retains both targets, a conservative NPE warning may appear—a **false positive** for that deployment configuration.

Accurate conclusions require knowing **the class set, entry points, receiver creation, class loaders, and call graph assumptions**; knowing the JDK version alone does not define the full program space.

## 7. `-classpath` and `--module-path`: Determining What the Analyzer Can Resolve

The classpath and module path are not secondary details. They decide which types/methods are found, which overloads match, which implementations count as present, and sometimes which annotations or summaries apply.

### 7.1. Classpath for Traditional Libraries

```bash
# Example syntax on environments using ';' as classpath separator (such as Windows).
javac --release 17 -cp "libs/app-api.jar;libs/util.jar" App.java
```

On other operating systems, the classpath separator is often different (such as `:` on many Unix environments). When copying commands into CI, use the proper shell and OS syntax—**do not** copy Windows `;` verbatim without checking.

An analyzer lacking `app-api.jar` may not know whether `Processor.run` returns `@Nullable` or `@NonNull`, or may fail to resolve call targets. It may fall back to `Unknown`, over-warn, or **miss bugs** if its unresolved-call handling policy is non-conservative.

### 7.2. Module Path and the Java 9+ Module System

Since Java 9, the **Java Platform Module System (JPMS)** adds `module-info.java`, requiring module readability and `exports`, `opens`, and `requires` rules. When an application uses explicit modules, `--module-path` specifies where modules are located for the compiler/tool.

Example of an illustrative module declaration:

```java
module com.example.app {
    requires java.sql;
    exports com.example.api;
}
```

`requires java.sql` declares that the module needs to read `java.sql`; `exports com.example.api` grants normal access to public types in that package to modules that read it. `opens` governs **deep reflection** per module rules. If an analyzer **ignores the module graph or uses a module path different from the build**, it can misjudge accessibility or miss truly relevant code.

### 7.3. `--add-exports`, `--add-opens`, and `--patch-module` Have Different Scopes

| Option/configuration | Main idea | Assurance note |
| --- | --- | --- |
| `--add-exports` | Grants additional access to a module's package within the applied scope. | Does not mean code avoids reflection or is bug-free. |
| `--add-opens` | Opens a package for **deep reflection** at runtime within the applied scope. | Primarily a runtime option; must not be treated as a substitute for `--add-exports` when the compiler needs type access. |
| `--patch-module` | Augments/overrides contents of a module within the configured build/run scope. | Can alter **which classes count as belonging to a module**; must be recorded in reproducibility evidence. |

Some compiler/runtime options cannot be freely combined with `--release` or are constrained by release. For instance, you cannot arbitrarily add `--add-exports` to bypass `--release` platform API restrictions; if an incompatible-flag error occurs, consult documentation for the current `javac` version rather than ignoring the error and reporting analysis complete.

### 7.4. Reflection and `opens` Affect Runtime Paths

```java
Class<?> type = Class.forName(configuredClassName);
Object instance = type.getDeclaredConstructor().newInstance();
```

This call site depends not only on `configuredClassName`. **Class loaders, module accessibility, constructor visibility, and class initialization** govern the execution path. An analyzer that does not model accessibility conditions may treat an unfeasible target as feasible (over-warning) or drop a feasible target (missing bugs). Type/module/JDK data must match the **target runtime**, not just the compile classpath.

## 8. Multi-Release JARs: Same JAR, Different Effective Code Across JDKs

Since Java 9, a **multi-release JAR** can hold different class versions under paths like `META-INF/versions/9/`, `META-INF/versions/11/`, with the manifest marking `Multi-Release: true`. A capable runtime selects the matching class version according to the mechanism's rules.

```text
library.jar
├── META-INF/MANIFEST.MF          (Multi-Release: true)
├── com/example/Codec.class       (base version)
└── META-INF/versions/11/
    └── com/example/Codec.class   (Java 11+ version)
```

If `Codec.decode` in the base version returns `null` for an input while the Java 11 version fixes it to always return `NonNull` on normal paths, nullness conclusions **can differ** depending on which class the runtime selects. An analyzer reading only the **base version** may over-warn on Java 11; an analyzer reading only the **Java 11 version** may miss a bug when deployed on Java 8.

That is a **hypothetical example of two implementations** to illustrate the concept, not a claim that a real `Codec` API exists or behaves this way. When analyzing a multi-release JAR, verify whether the tool understands the metadata and **which runtime/JDK target** is used to pick the effective class.

### 8.1. Identical Signatures Do Not Guarantee Identical Transfer Functions

For a data-flow rule, the model of `Codec.decode(String)` may have to state:

```text
Target JDK A: result may be null
Target JDK B: result is non-null on normal return paths
```

If a model applies version B to runtime A, the analyzer may drop a real NPE path. In the opposite direction, it may generate false warnings. This is why **versioning of library models** matters just as much as `javac --release` and the classfile parser.

## 9. Annotation Processing and Code Generation

In Java, an **annotation processor** can run during compilation, emit diagnostics, or generate additional **sources, classes, and resources**. Furthermore, code generators, compiler plugins, or bytecode transformers can create/modify code through their own mechanisms. Consequently, **the pre-build source tree does not necessarily contain all code actually present in the artifact** used by CI and production.

### 9.1. Generated Code Can Reside Outside the Source Tree

Suppose a tool reads a schema and generates a DTO:

```text
src/main/java/OrderService.java      (developer-written source)
generated-sources/OrderDto.java      (source created during build)
build/classes/OrderService.class
build/classes/OrderDto.class
```

An analyzer reading only `src/main/java` may not see `OrderDto`, failing to resolve accessors, fields, or annotations on that class. A bytecode analyzer running **post-build** can see `OrderDto.class` if the class was generated and compiled successfully. However, if code also passes through transformers/instrumentation, classfile contents and source mappings can differ from developer-written files.

### 9.2. Annotation Processing Options Must Be Understood by Version

| `javac` option | Role | Impact on analyzer |
| --- | --- | --- |
| `-processor` | Specifies selected processors. | Diagnostics or generated code may change. |
| `-processorpath` / `--processor-path` | Path for locating processors. | Missing processors or dependencies can alter the build unexpectedly. |
| `-proc:only` | Runs annotation processing without completing normal classfile compilation. | Output must not be treated as a complete artifact. |
| `-proc:none` | Disables annotation processing. | Code/diagnostics depending on processors are absent from that build. |
| Build tool processor configuration | Explicitly specifies processors and options. | Determines what code is actually generated and which rules apply. |

**JDK note:** Default **automatic discovery and execution of annotation processors** has changed across JDK generations. Do not infer that merely placing a processor on the classpath guarantees it **will run**. When analysis results depend on generated code, explicitly configure and verify that processors actually ran in the target pipeline.

### 9.3. Presence of an Annotation Does Not Equal a Runtime Guard

Example illustrating **specification intent**, not a built-in JDK API:

```java
// Hypothetical project annotation @NonNullHint.
@NonNullHint
String getName() {
    return name;
}
```

If a checker recognizes the annotation, it may use `NonNull` as an **assumption** or **verify the method body**. If a plugin/code generator inserts null-check code, that is an **effect of the plugin** when enabled. If the annotation is metadata only, the JVM does not insert guards automatically. The analyzer must distinguish **promises** from **runtime defensive code actually present in the artifact**.

### 9.4. Do Not Equate Annotation Processors with All Code Generators

A processor may only emit build errors without **generating classes**. A schema-based generator may run **before `javac`** and have nothing to do with annotation processing. A compiler plugin can also transform ASTs or classfiles differently. When analyzing results, state **which build step generated what**, rather than saying vaguely “annotations generated the code.”

## 10. Debug Information, Parameter Names, and Compiler Warnings

Some options primarily alter **classfile metadata** rather than algorithmic security properties. Yet metadata helps bytecode analyzers map warnings back to source and build framework models.

### 10.1. `-g` and `-g:none` Affect Source Location Reporting

`-g` requests broader debug info (such as source lines and local variables), while `-g:none` omits corresponding debug info. You can inspect the output on a test program:

```bash
javac --release 11 -g ReleaseApiDemo.java
javap -verbose ReleaseApiDemo

javac --release 11 -g:none ReleaseApiDemo.java
javap -verbose ReleaseApiDemo
```

Inside a classfile, attributes like `LineNumberTable` and `LocalVariableTable` help anchor warnings to **source lines/variables**. Missing them can make location messages less helpful. Still, an analyzer can analyze the **operand stack, local slots, and CFG** to find many bug types; **missing local variable names do not make all taint analysis impossible**.

### 10.2. `-parameters` and Reflection on Parameter Names

```java
public class ParamDemo {
    public void search(String queryText, int limit) {}
}
```

Compiling with `-parameters` stores parameter-name metadata in the classfile so reflection (`java.lang.reflect.Parameter`) can query declared names. Without that metadata, reflection may show synthetic names such as `arg0`/`arg1`. **The method descriptor still retains parameter types and order** even without source names.

A framework binding model may rely on parameter names. However, many frameworks allow passing names explicitly via annotations or other metadata; thus **missing `-parameters` does not mean all calls and all input bindings break**. Verify the specific framework/version in use.

### 10.3. `-Xlint` and `-Werror` Do Not Replace Deep SAST

```bash
javac -Xlint:all Demo.java
javac -Xlint:all -Werror Demo.java
```

`-Xlint` enables compiler warning categories supported by the `javac` version; `-Werror` turns compiler warnings into build failures. They are useful for code quality, **not equivalent to running symbolic execution, taint analysis, or all nullness rules**.

```java
static int risky(String input) {
    return input.length();
}
```

This snippet can throw an NPE when `input == null`, yet standard `javac` **is not required to prove nullness of every parameter**. Absence of `javac` warnings does not prove code is safe; a specialized analyzer may need entry points and contracts to evaluate it.

## 11. Preview Features Must Match the Release and Have Analyzer Support

Some Java features go through a **preview** phase before becoming standard. Using preview features may require corresponding flags during both **compilation** and **execution**, and the analyzer must understand the syntax, AST, and generated classfile specifics.

### 11.1. Principle Command Pattern

```bash
# With javac from JDK N and preview features of release N itself:
javac --enable-preview --release N PreviewDemo.java

# Run with a runtime supporting that preview classfile:
java --enable-preview PreviewDemo
```

`N` is a placeholder, **not a literal flag value**. When using it, substitute a release **for which the current `javac` allows enabling preview**. You cannot arbitrarily take a much newer compiler and tell it to compile preview syntax from any past release.

### 11.2. Compiler Support Does Not Mean Analyzer Support

Two questions must be separated:

1. **Does the compiler accept the source syntax with the chosen release/preview flags?**
2. **Can the analyzer parse the relevant syntax and bytecode and model semantics accurately?**

If an older analyzer skips classes or reports `unsupported syntax`, do not treat results on the remaining files as a **comprehensive analysis**. Record the unexamined portion or choose a compatible analyzer version.

### 11.3. Preview Language Features Are Not Incubator APIs

Java **incubator** APIs/modules have different configuration mechanisms from **preview** syntax features. Do not apply a single flag or assumption to both. What they share for static analysis is that **you must verify the exact release, API surface, and models actually supported by the tool**.

## 12. Comparison Table of Options and Impact on Analysis Scope

| Setting | Information altered | Risk when analyzer uses a different setting |
| --- | --- | --- |
| `--release N` | Syntax, classfile target, Java SE APIs of release N. | Platform API model or bytecode version mismatches target. |
| `-source N` | Source level/parser. | Cannot read newer syntax; wrong pattern variable scope. |
| `-target N` | Classfile version. | Bytecode reader/target JVM does not support it. |
| `-cp` | Available types, overloads, annotations, libraries. | Missing call-graph edges or wrong nullness/taint summaries. |
| `--module-path` | Module resolution/readability. | Misjudged class scope, exports, or reflection targets. |
| `-processorpath` and processor config | Generated code and checker diagnostics. | Missing generated classes or skipped annotation checks. |
| `-g`/`-g:none` | Debug/source mapping. | Cannot pinpoint source lines/variables clearly. |
| `-parameters` | Parameter name metadata. | Framework models/bindings lack names needed for inference. |
| `--enable-preview` | Enables preview features for the matching release. | Older analyzer fails to parse or misunderstands bytecode. |
| `-Xlint`, `-Werror` | Compiler warnings and build-fail policy. | Mistaking “compiler passed” for “SAST passed.” |

When debugging differences between an IDE and CI, compare the **actual compiler and analyzer invocations** rather than looking only at “Language Level” in the IDE UI. Settings shown in the IDE are not necessarily the settings used to build artifacts on CI.

## 13. Source Analysis Scope and Bytecode Analysis Scope Are Not Always Identical

A **source** scanner typically starts by parsing ASTs and resolving symbols, whereas a **bytecode** scanner starts from classfiles and builds CFGs/data flow from opcodes. Both still need JDK and dependency models, yet what counts as the “input program” can differ.

| Aspect | Source analyzer | Bytecode analyzer |
| --- | --- | --- |
| Supported language | Needs a parser compatible with source level. | Needs a classfile parser supporting major version and newer structures. |
| Build-time generated code | May miss it if scanning source tree before generation. | Can see generated classes after the build. |
| Generic/type syntax | Usually sees declarations and source structure clearly. | Many generic types undergo **erasure**; may rely on remaining signature metadata. |
| Debug/source locations | AST and source lines are directly available if source is supplied. | Needs matching metadata/source to report accurate locations. |
| JDK platform APIs | Must have symbols/APIs matching target. | Must model called methods and runtime/API target accurately. |
| Runtime-only code | Does not automatically see later-loaded classes. | Does not automatically see plugins/native code unless artifacts are supplied. |

### 13.1. Two Analyzers Can Differ Without Either One “Lying”

For example, a source analyzer may warn at `OrderDto.getId()` because it has not seen the processor-generated source yet. A bytecode analyzer running post-build has `OrderDto.class`, knows the getter returns primitive `long`, and emits no warning there.

Conversely, a compiler-integrated source analyzer may understand type-use annotations and specific contracts, while a bytecode analyzer lacks annotation metadata or library models and therefore cannot draw the same inference. When comparing them, ask about **input scope and evidence type** instead of just counting total warnings.

### 13.2. Do Not Equate Compiler Bytecode with JIT-Executed Machine Code

`javac` emits classfiles; the **JVM** can perform JIT compilation and runtime optimizations. The `-target` option controls classfile version; it **does not** fix every optimization or runtime machine-code path.

Conventional static analysis reasons over **Java/bytecode semantics**, without needing to guess every machine instruction JIT might emit. However, native behavior, reflection, concurrency, I/O, and dynamically loaded classes can still affect model soundness.

## 14. Case Study: Same Source, Three Configurations, Three Conclusions

Consider a minimal Java example:

```java
public class VersionedSearch {
    static boolean hasText(String input) {
        return input != null && !input.isBlank();
    }
}
```

### 14.1. Three Hypothetical Configurations

| Configuration | Expected compiler outcome | Meaning for analysis |
| --- | --- | --- |
| **A:** `javac --release 8` | Fails to compile because `String.isBlank()` is absent from Java 8 APIs. | No valid Java 8 artifact exists from the source as written. |
| **B:** `javac --release 11` | Can compile successfully with a compiler supporting release 11. | Analyzer should use Java 11 semantics/APIs and corresponding classfiles. |
| **C:** Newer compiler, only `-source 8 -target 8` | May allow referencing newer JDK APIs despite the older classfile target. | Artifact risks failing on Java 8 due to missing methods. |

**Analysis note:** B does not prove all inputs are safe for all properties. It only states that the source and API in the example are compile-compatible with Java 11. A nullness analyzer can infer via short-circuiting that at `input.isBlank()`, `input != null` holds. That is a separate **data-flow** conclusion, distinct from **version compatibility**.

### 14.2. Do Not Use an Environment Discrepancy to Mask a Program Bug

Suppose CI uses `--release 8` and fails the build on `isBlank()`, while the IDE uses JDK 17 and reports no API error. The right fix is to choose the target Java SE version, align configurations **consistently**, or update the source to use compatible APIs. Never disable static analysis because “the IDE is green,” nor switch CI's target without checking production runtime.

If the real runtime is Java 8 and the project must support Java 8, you can write code without Java 11 APIs:

```java
public class VersionedSearch {
    static boolean hasText(String input) {
        return input != null && !input.trim().isEmpty();
    }
}
```

The alternative uses an API available in Java 8, yet has **not completely identical semantics** to `isBlank()` across all Unicode cases: `trim()` and `isBlank()` define whitespace differently. Therefore, changing APIs for version compatibility **also requires checking business requirements and behavioral tests**, not merely compiling cleanly.

### 14.3. When the Static Analyzer Says “Unknown Target”

If an analyzer uses a different classpath from CI, it may fail to find an overload, provider, or JDK API. Some tools report `UNKNOWN`, some use conservative approximations, and some skip the call. Each outcome has **different consequences**:

- **Conservatively approximated unknown:** can increase false positives by assuming many possible returns/heap effects.
- **Unknown treated as a no-effect call:** can create false negatives, such as missing taint passing through a library.
- **Unknown reported as incomplete:** incomplete results cannot be turned into proof of “no bugs.”

Do not jump to calling every difference between an IDE and CI a “tool bug” before comparing JDK, bytecode, API, dependency, and processor configurations.

## 15. Build and CI Configuration: Toolchain Differs from Source/Target

Build systems often have a **toolchain** concept specifying the JDK used to run tools like the compiler. A toolchain does not automatically substitute for source/API/bytecode target policy.

### 15.1. Maven Compiler Plugin Illustration

```xml
<!-- Sample property declaration in pom.xml -->
<properties>
    <maven.compiler.release>11</maven.compiler.release>
</properties>
```

When using a **suitable Maven Compiler Plugin version** and a compiler JDK supporting `--release 11`, this property is a common way to pass the release target. However, it **does not automatically select JDK 11** as the compiler, set the production runtime JDK, or guarantee compatibility of other plugins or dependencies. If a specific build JDK must be enforced, use appropriate toolchain configuration and verify the actual Maven/plugin versions.

### 15.2. Gradle Java Toolchain and Release Illustration

```groovy
// Groovy DSL example, dependent on compatible Gradle/Java plugin versions.
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 11
}
```

In this setup, **JDK 17** is chosen for the **Java compiler toolchain**, while `options.release = 11` targets Java 11 source/APIs/classfiles as supported by the compiler. This **does not automatically determine the JVM running every Gradle task/plugin or the JVM running the production application**. If CI runs a separate bytecode analyzer step, verify that the analyzer reads the artifact from the right step with the right classpath.

Build examples illustrate **configuration intent**; do not copy them verbatim into a system with different build tool versions without verifying syntax and version support.

### 15.3. Three Environment Check Commands That Must Not Be Conflated

```bash
java -version
javac -version
javac --help
```

- `java -version` shows the runtime invoked by `java` on the current search path.
- `javac -version` shows the compiler invoked by `javac` in that environment.
- `javac --help` shows options advertised by the current compiler, including potentially supported releases.

Together, all three **do not automatically confirm** the build tool used those exact binaries if toolchains or environment overrides are configured. Check the **actual build invocation** and final artifacts. Similarly, an IDE may use a different JDK for editor indexing than the JDK used by build tasks.

### 15.4. A Minimal Reproducibility Configuration Table

```text
Project revision:       <commit / source snapshot>
Compiler JDK:          <version + vendor + invoked path>
Source / target:       <--release N or exact flag pair>
Runtime target:        <JDK/JRE, OS, architecture>
Classpath/module path: <resolved dependency versions>
Annotation processing: <processors, versions, options, generated output>
Build tool:            <name + version + toolchain config>
Analyzer:              <version, JDK running analyzer, parser/bytecode support>
Rules/models:          <rule set, nullness/taint models, suppressions>
Limits:                <time/depth/memory budget, incomplete policies>
```

These fields allow comparing two scan runs. Saving only finding counts without these conditions can cause **environment differences** to be mistaken for code-quality differences.

## 16. Java Security: Versions and Library Scope Affect Taint Flows

Consider this JDBC code:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

class SearchService {
    static void unsafe(Statement statement, String userInput)
            throws SQLException {
        statement.executeQuery(
                "SELECT id FROM users WHERE name = '" + userInput + "'");
    }

    static void safer(Connection connection, String userInput)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement query = connection.prepareStatement(sql)) {
            query.setString(1, userInput);
            query.executeQuery();
        }
    }
}
```

Suppose `userInput` can originate from an untrusted HTTP source. A **taint analyzer** must accurately model `java.sql.Statement.executeQuery(String)` as a sink consuming **SQL text**, distinguishing it from `PreparedStatement.setString(...)` which binds **values**. If the tool lacks a JDBC model, do not trust `0 SQL findings` as proof of no injection.

Configuring the right Java release is necessary but insufficient: the application may use **third-party JDBC drivers**, proxies/generated classes, and framework data-binding. These can affect source/propagator/sink paths and call graph precision.

### 16.1. Language Version Is Not a Sanitizer

Using `--release 17` instead of `--release 11` does not make the SQL string concatenation in `unsafe` safe. Likewise, `-parameters` or `-g` does not remove taint. **Version compatibility** and **security data flow** are two independent properties requiring corresponding rules and evidence.

### 16.2. JDK Changes Can Alter API Models

A newer version can add APIs, alter standard library implementations, or change how the compiler lowers source to bytecode. An older analyzer that does not recognize new calls, multi-release JARs, or generated code may **miss** taint flows. Conversely, overly broad conservative models can create false positives when a newer API actually protects data properly.

Do not assert that a specific JDK/analyzer pair suffers from these issues without checking **the exact versions and rules**. The principle is that **models must match the code actually compiled and deployed**.

## 17. Diagnosing Discrepancies: Read Symptoms Instead of Guessing Causes

When warnings differ between a developer's machine and CI, **do not rush to label them false positives**. First pinpoint exactly which step is mismatched.

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| IDE accepts syntax, CI reports parser error | Source level, compiler JDK, or analyzer parser differs. | Compare source release and parser version. |
| Compilation emits classfiles, analyzer cannot read them | Bytecode reader does not support classfile major version. | Check `javap -verbose` and analyzer version support. |
| Build succeeds, older JVM throws `UnsupportedClassVersionError` | Classfiles generated for a Java version newer than target JVM. | Check major version and actual runtime version. |
| Built on newer JDK, older JDK throws `NoSuchMethodError` | May reference an API absent in older runtime or a mismatched dependency version. | Compare `--release`/compile APIs and runtime classpath. |
| NPE rule triggers only on CI | CI has different callers/dependencies/annotation models than IDE. | Compare entry points, rule set, classpath, and summaries. |
| Analyzer loses SQL taint through a library | Missing propagator or missing relevant JAR/bytecode. | Trace data flow through receiver, return, fields, and calls. |
| Source analyzer says “cannot resolve symbol” on generated classes | Processor/generator did not run or generated sources were not loaded. | Check build order and generated sources paths. |
| Report shows `arg0` or lacks source lines | Parameter-name/debug metadata absent or transformed. | Check `-parameters`, `-g`, and source–class mapping. |
| Reflection to plugins is unresolved | Missing runtime artifact, module access, or loader model. | Verify classpath/module path, class loaders, and actual plugins. |
| CI is green, no security rules visible | Analyzer did not run, rules disabled, timed out, or analysis incomplete. | Check invocation, exit status, coverage report, and diagnostics. |
| Many new findings after upgrading JDK | API/model/bytecode changed or parser precision shifted. | Compare per rule and scan conditions, not just total finding counts. |

### 17.1. Two Serious Kinds of Discrepancy

**False positive from overly broad scope or imprecise models.** For instance, an analyzer keeps every interface implementation on the classpath even though production deploys only one that returns non-null. It may report an NPE along a path impossible in that runtime.

**False negative from overly narrow scope or wrong assumptions.** For instance, an analyzer fails to resolve a dynamically loaded class, missing a call to a method constructing SQL from untrusted input. Having zero warnings may reflect **an unconstructed path**, not safety.

Both involve **analysis scope**, not merely rule quality.

### 17.2. Questions to Ask Before Suppressing

1. Which **rule** emitted the warning, and does it explain source→sink/CFG/path conditions?
2. Was the source file **actually parsed**, or skipped due to source level?
3. Were classfiles/libraries **readable**, or rejected due to major version?
4. Are the **right Java SE APIs, overloads, modules, and class loaders** in play?
5. Are generated code, annotation processors, and framework entry points covered?
6. Which calls were treated as `Unknown`, lacked summaries, or stopped at resource limits?
7. Is there an executable witness or an `UNSAT` path proof?
8. If “no findings” was reported, did the tool actually **finish** across the target scope?

An explanation grounded in **configuration and evidence** makes triage far more reliable than “works on my machine.”

## 18. Self-Runnable Java Experiment: Checking Source, APIs, and Classfiles

This experiment uses only **the JDK** and one source file; no third-party libraries are required. The goal is to observe three things: **whether compilation accepts the API**, **what the classfile major version is**, and **what else SAST conclusions require**.

### 18.1. Test Source

Save as `ReleaseApiDemo.java`:

```java
public class ReleaseApiDemo {
    static boolean hasVisibleText(String input) {
        return input != null && !input.isBlank();
    }

    public static void main(String[] args) {
        String input = args.length == 0 ? " example " : args[0];
        System.out.println(hasVisibleText(input));
    }
}
```

`String.isBlank()` exists in Java SE 11 but not in Java SE 8. The `&&` expression uses **short-circuit evaluation**, so when `input == null`, the right-hand side does not execute. That is a **control-flow and nullness** conclusion independent of API compatibility.

### 18.2. Step 1: Select a Compiler and Inspect Support

```bash
javac -version
javac --help
```

A `javac` recent enough to support releases 8 and 11 can be used for the next two checks. If the compiler does not support the target release, use a suitable compiler—**do not** misinterpret an “unsupported release” error as a bug in the Java source.

### 18.3. Step 2: Constrain to Java 8 and Java 11 APIs

```bash
# Expected to fail because isBlank() is absent in Java 8 APIs.
javac --release 8 ReleaseApiDemo.java

# Expected to succeed with a compiler supporting Java 11.
javac --release 11 ReleaseApiDemo.java
```

There is no need to run commands inside a production repository: this is an experiment in an isolated directory. To avoid stale artifacts, inspect the classfile only after a **successful compilation**, or use a separate output directory per run.

### 18.4. Step 3: Inspect the Classfile and Run on a Suitable Runtime

```bash
javap -verbose ReleaseApiDemo
java ReleaseApiDemo
```

If the final build was compiled with `--release 11`, the standard classfile `major version` will be **55**. Running it requires a runtime supporting Java 11 classfiles and the invoked APIs. With `main` using the default input, the expected output is:

```text
true
```

If the runtime is older than the target, the program may be rejected for classfile/API incompatibility. You do not need to run the program to deduce the **null-safe path** of `&&`; that is a source-level static analysis problem, yet proving the code runs on a server still requires verifying target runtime and dependencies.

### 18.5. Step 4: Distinguish Three Types of Conclusions

| Conclusion | Evidence | What must not be inferred |
| --- | --- | --- |
| `--release 11` compiles cleanly | Source and platform APIs are valid for that compiler-supported release. | Entire app has no runtime or security bugs. |
| `javap` reports major 55 | Classfile was emitted at Java 11 level. | All third-party libraries run on Java 11. |
| `&&` analysis rules out NPE at `isBlank()` | Right-hand side evaluates only when `input != null`. | All other NPEs in the system are ruled out. |
| Analyzer returns “incomplete” | Part of the code, calls, or paths was not analyzed. | `0 findings` cannot serve as proof of safety. |

## 19. Practice Exercises

Try answering before opening the solutions. Each question asks you to distinguish **source, API, bytecode, analysis-environment issues, or real program bugs**.

### Exercise 1 — Must the Analyzer JDK Match the Application JDK?

An analyzer launches only on JDK 21, while the application compiles with `--release 11` and runs on Java 11. Is there a mandatory conflict? Which conditions must be confirmed?

### Exercise 2 — How Does `--release` Differ from `-target`?

A project wants to run on Java 8, yet CI uses a JDK 17 compiler. Why might `-source 8 -target 8` be insufficient, and what additional property does `--release 8` control?

### Exercise 3 — Missing API on an Older Runtime

```java
static boolean present(String value) {
    return value != null && !value.isBlank();
}
```

If the target is Java 8, does the main issue lie in **syntax**, **API**, **classfile**, or **nullness**? Explain why.

### Exercise 4 — Source Release Syntax

```java
static int length(String text) {
    var local = text.trim();
    return local.length();
}
```

Is this valid under Java 8 source level? Does `var` make `local` dynamically typed? Which path can still throw an NPE?

### Exercise 5 — Identifying Classfile Major Version

A class is compiled targeting Java 17 and has major version 61. If the runtime only understands Java 11 classfiles, what category of error do you expect? Would changing `-g` fix it?

### Exercise 6 — Missing Classpath in the Analyzer

```java
interface Engine { String result(); }

static int calculate(Engine engine) {
    return engine.result().length();
}
```

The analyzer lacks the JAR containing `Engine` implementations. Can it be sure `result()` is always non-null? Why must either a warning or no warning be read alongside its assumptions?

### Exercise 7 — Module Model and Reflection

The application runs successfully when module flags open a package for deep reflection. The analyzer uses a module graph without those settings. What discrepancy can arise? Why is `--add-opens` not equivalent to `--add-exports` in every context?

### Exercise 8 — Annotation Processing Disabled

The normal build generates `GeneratedMapper.class` from a processor, yet a separate SAST job accidentally passes `-proc:none`, fails to load generated sources, and scans source pre-build. What can go wrong in the call graph or symbol resolution? How should the workflow be fixed?

### Exercise 9 — `-parameters` and `-g:none`

A bytecode report shows `arg0` and fails to map an error to a source line. Which two compiler options might be involved? Do they make an SQL injection bug disappear at runtime?

### Exercise 10 — Preview Features and Parser Capability

`javac` compiles preview code with the appropriate flags, yet the analyzer reports “unsupported syntax” and skips a package. Should “zero warnings in that package” be interpreted as safe?

### Exercise 11 — Multi-Release JAR

A single JAR has base classes and classes in `META-INF/versions/11`. The analyzer reads only base classes, while production deploys on Java 11. How might behavioral analysis diverge? What information must be supplied to the analyzer?

### Exercise 12 — Compiler Warnings Differ from SAST Findings

CI runs `javac -Xlint:all -Werror` successfully without a taint analysis step. Can we conclude the program was thoroughly checked for SQL injection? Why?

### Exercise 13 — Comparing Two Build Tool Configurations

The build toolchain uses JDK 17 with target release 11; production runs Java 11. The IDE uses JDK 21 to index source. Identify at least **three configuration values** to align/record when comparing IDE and CI warnings.

### Exercise 14 — `String.isBlank()` Experiment

On a supporting compiler, `javac --release 8 ReleaseApiDemo.java` fails while `javac --release 11 ...` succeeds. What does that prove? What does it **not** prove about runtime or dependencies?

### Exercise 15 — Does Changing the JDK Alone Patch SQL Injection?

```java
statement.executeQuery(
    "SELECT id FROM users WHERE name = '" + userInput + "'");
```

If source/target is upgraded from Java 11 to Java 17, is this snippet protected from SQL injection? What technique is more appropriate for query values?

<details>
<summary>Answers and Explanations</summary>

1. **No mandatory conflict.** The JDK running the analyzer is a tool requirement; the application can still set Java 11 source/API/classfile targets. Verify that the analyzer **supports analyzing** Java 11 source/bytecode and uses the right models/classpath.

2. `-source 8` limits syntax and `-target 8` emits Java 8 classfiles, yet neither necessarily restricts platform APIs to Java 8 when using a newer compiler. `--release 8` adds restriction to the corresponding Java SE API set alongside source and classfile targets.

3. The crux is **API**: `String.isBlank()` exists only from Java 11 onward. The `&&` operator guards the dereference when `value == null`; method call syntax itself is not new. `--release 8` must reject that API call.

4. `var` for local variables exists only from Java 10 onward and is invalid under Java 8 source. `local` still has the **inferred static type** `String`. If `text == null`, `text.trim()` can throw an NPE before assigning `local`.

5. An older runtime can throw `UnsupportedClassVersionError` when loading newer classfiles. `-g` affects only debug metadata; it does not change major version to a compatible one.

6. **No.** Implementations may return `null`. Missing the JAR leaves the target set incomplete, so a safe-looking result may rest on too narrow an assumption; conservative warnings also require checking runtime feasibility.

7. Reflection may succeed at runtime while the analyzer treats it as invalid/unresolved due to missing `opens`. `--add-opens` enables deep reflection within its scope, whereas `--add-exports` grants package access under different module rules; the two flags should not be equated.

8. The analyzer can miss symbols, miss generated classes/methods, or build an incomplete call graph. Run generation/processing properly, analyze generated sources appropriately or scan post-build artifacts, and load the right classpath.

9. `-parameters` relates to reflective parameter-name metadata; `-g` and `-g:none` relate to debug/source mapping. Neither fixes an SQL injection vulnerability; they affect analysis metadata and report quality.

10. **No.** The package was dropped from scan scope. Upgrade the analyzer/parser to support the preview release or record `INCOMPLETE`; zero warnings is not proof of safety.

11. The Java 11 runtime can pick versioned classes, while the analyzer reads base classes with different behavior/summaries. Inform the analyzer of the **runtime target, multi-release metadata, and actual artifacts**, and verify the effective class version.

12. **No.** `-Xlint` and `-Werror` handle compiler warnings; they do not prove a source–sink taint analysis step ran. Verify the analyzer and SQL injection rules are actually enabled.

13. At minimum: **compiler JDK 17**, **release target 11**, **runtime target 11**. Also record IDE/analyzer JDK/parser, classpath/module path, processors, rules/models, and tool versions. The IDE using JDK 21 does not change the product's release target.

14. It proves `isBlank()` is absent from Java SE 8 APIs yet present in Java SE 11 within the compiler's supported scope; source containing that call fits release 11. It does **not** prove third-party JARs run on Java 11 or that the app has no runtime/security bugs.

15. **No.** Upgrading JDK/source target does not separate data from SQL structure. For user values, use `PreparedStatement` with a parameterized SQL template and appropriate setters; dynamic SQL parts like column names still require an allowlist.

</details>

## 20. Summary: The Analysis Environment Is Part of the Evidence

**Compiler JDK, analyzer JDK, source level, classfile target, permitted Java SE APIs, and production runtime are interrelated yet distinct factors.** `--release` is an important tool when compiling for a target Java SE release; `-source` and `-target` alone do not fully replace restricting platform APIs. Classfile major versions help catch bytecode mismatches, yet do not automatically guarantee all dependencies or runtime behaviors are compatible.

**Classpath/module path, generated code, annotation processors, debug metadata, preview features, and multi-release JARs** can all change the code set and semantics the analyzer sees. If the analyzer lacks artifacts, syntax support, or library models, warnings can be skewed; most dangerous is treating an **unanalyzed path** as a **proven-safe path**.

When reading results across **IDEs, builds, and CI**, record **exact versions, compiler options, dependencies, entry points, rule sets, and uninspected scope**. Only then evaluate whether a finding is a real bug, a false positive, or an analysis limitation. A trustworthy result requires not only good algorithms, but also **accurately modeling the exact Java program to be deployed**.
