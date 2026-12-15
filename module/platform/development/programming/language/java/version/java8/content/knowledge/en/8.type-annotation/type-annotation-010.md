# Testing Analysis Tools and Annotation Processors for Type Annotations in Java

## 1. Purpose and Scope

Java 8 introduced **type-use annotations**: annotations can sit on a use of a type, such as `List<@Checked String>`, `String @Checked []`, or `(@Checked String) value`. This syntax **remains current** on maintained JDKs. However, an annotation by itself does not make Java understand a business rule. For an annotation to enforce checks, you need an **analysis tool** and a **test suite for that tool itself**.

The goal of this lesson is to test the reliability of two categories of tools:

- **Annotation processors** using `javax.annotation.processing` and `javax.lang.model` (JSR 269) to inspect declarations, types, and annotation metadata, or to generate code across compiler processing rounds.
- **Static analysis/type checkers** that track constraints on type uses and, when needed, analyze expressions/control flow, such as casts, assignments, or potentially null paths. Tools may be implemented via compiler APIs, plugins, or suitable analysis frameworks.

You will learn how to build **positive tests** (valid input → compilation succeeds), **negative tests** (invalid input → compiler reports the right error), and **integration tests** (the processor actually runs in the build rather than being silently skipped). You will also distinguish **annotations on declarations, nested generic arguments, array dimensions, and casts**; how to use `TypeMirror`; and when AST analysis is needed instead of traversing `Element` alone.

This lesson uses only knowledge that still applies: `@Target(TYPE_USE)`, `AbstractProcessor`, `RoundEnvironment`, `Messager`, `TypeMirror`, `DeclaredType`, `ArrayType`, compiler diagnostics, and **explicit processing configuration on modern JDKs**. Hands-on code can be compiled with a currently updated JDK 17+; example APIs use Java 8 features for easy cross-reference.

## 2. Why Testing the Processor Matters as Much as Testing the Application

Suppose a team defines `@Verified` to mark types that tooling must check. The code:

~~~java
java.util.List<@Verified String> names;
~~~

only carries enforcement meaning if the compiler/plugin/processor knows **what `@Verified` means**, locates the annotation in the type tree, and emits a diagnostic when the rule is violated. There are many dangerous scenarios where a build still stays **green**:

- The processor is not enabled in the compiler invocation.
- `@Target` permits the placement, yet the processor only scans annotations on class/field declarations while ignoring generic type arguments.
- The processor sees `String[]` without distinguishing annotations on the **array reference** vs. the **element type**.
- The tool inspects only `Element`, while the annotation sits on a **cast expression** inside a method body.
- The processor compiles properly yet is not registered via `-processor` or service loader; the build runs no checks.
- Upgrading the compiler/plugin causes diagnostics to disappear or downgrade to warnings that do not fail CI.
- Incremental builds reuse stale results, hiding current errors; a clean build fails to match.

**Conclusion:** "Code has annotations" and "code is properly checked" are two different statements. The test suite must prove **the tool actually runs**, analyzes **the right positions**, and returns **verifiable results**.

## 3. Distinguishing Four Verification Layers

| Layer | Question | Example evidence |
| --- | --- | --- |
| **Java syntax** | Does the annotation have a valid target at the type-use site? | `javac` accepts `List<@Mark String>` when `@Mark` has `TYPE_USE` |
| **Metadata/processor** | Does the tool find the annotation at the **right type level**? | `TypeMirror.getAnnotationMirrors()` on a type argument/array type |
| **Semantic analysis** | Does the tool genuinely enforce the project's custom rule? | Negative test causes the compiler to report `Diagnostic.Kind.ERROR` |
| **Build integration** | Does CI enable the processor/checker with the right classpath/version? | Positive and negative tests run in a real build without cache dependence |

An arbitrary annotation named `@NonNull` does **not** make Java SE automatically block `null` or invalid casts. A simple annotation processor also **does not automatically become a flow-sensitive nullness checker**. Guaranteeing nullness across `if` branches, method calls, generics, casts, and overrides requires semantic analysis with a clear data model and rules, usually going beyond traversing `Element`.

### Choosing the right retention

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.CLASS)
public @interface Mark {
}
~~~

- `TYPE_USE` allows annotations on generic arguments, array dimensions, casts, type bounds, and other type uses.
- `CLASS` keeps corresponding metadata in class files while **core reflection does not guarantee exposing it as a runtime-visible annotation**. This is useful when processors/bytecode tools need metadata without the application needing to reflect annotations at runtime.
- `RUNTIME` is used only when a runtime component actually reads annotations via reflection or metadata.
- `SOURCE` suits information used solely during source processing.
- `@Target(FIELD)` alone **does not substitute** for `TYPE_USE` on `List<@Mark String>` or `(@Mark String) input`.

Do not default every annotation to `RUNTIME`. Base the choice on the **annotation consumer** and real testing at each layer.

## 4. Where Do Type-Use Annotations Reside in the Compiler Model?

Example:

~~~java
import java.util.List;
import java.util.Map;

class Inputs {
    List<@Mark String> names;
    Map<String, List<@Mark Integer>> counts;
    String @Mark [] references;
    @Mark String[] elements;

    String cast(Object input) {
        return (@Mark String) input;
    }
}
~~~

This is an illustrative excerpt requiring `@Mark` from the previous section.

- `names`: annotation on the **type argument `String`**, not a declaration annotation on field `names`.
- `counts`: annotation on the **deeply nested type argument `Integer`**, requiring traversal through two levels of `DeclaredType`.
- `references`: annotation on the **outer array `String[]`**.
- `elements`: annotation before `String` targets the **element type**, not the outer array.
- `cast`: annotation on the **target type of a cast expression** inside a method body, not a field or method signature.

Therefore, a processor calling only:

~~~java
roundEnv.getElementsAnnotatedWith(Mark.class);
~~~

is **not** a complete solution for finding every `@Mark` at type uses. This API returns **elements carrying matching annotations per processing rules**, without automatically traversing every node in generic trees, arrays, and expressions.

For annotations on types, a useful starting point is:

~~~java
// Inside a processor, given VariableElement field:
javax.lang.model.type.TypeMirror type = field.asType();
java.util.List<? extends javax.lang.model.element.AnnotationMirror> mirrors =
    type.getAnnotationMirrors();
~~~

However, `type.getAnnotationMirrors()` returns annotations **directly on the `TypeMirror` under inspection**. For `List<@Mark String>`, the root `List` usually has no `@Mark`: you must take `DeclaredType.getTypeArguments().get(0)` first. For `String @Mark []`, the annotation is on `ArrayType`; for `@Mark String[]`, you must step into `ArrayType.getComponentType()`.

## 5. Minimal Runnable Test: Annotation + Processor + Two Fixtures

This hands-on exercise builds a small processor to **verify annotation placement** on a generic argument and an array type. This test **does not claim** to prove null safety; it intentionally enforces only an observable contract: specific fields must carry `@Mark` at the right level.

Create **four files** in the same directory, named exactly:

~~~text
Mark.java
TypeUseProcessor.java
GoodSample.java
BadSample.java
~~~

Run on a modern JDK with `javac`; create two output directories `processor-out` and `classes` before compiling. The examples require no Maven, Gradle, or external dependencies.

### 5.1. File Mark.java

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.CLASS)
public @interface Mark {
}
~~~

This annotation has a defined runtime/classfile policy, and the Java compiler accepts it in generic arguments, arrays, and casts.

### 5.2. File TypeUseProcessor.java

~~~java
import java.util.List;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.AnnotationMirror;
import javax.lang.model.element.Element;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.TypeElement;
import javax.lang.model.type.DeclaredType;
import javax.lang.model.type.TypeKind;
import javax.lang.model.type.TypeMirror;
import javax.tools.Diagnostic;

@SupportedAnnotationTypes("*")
public final class TypeUseProcessor extends AbstractProcessor {
    @Override
    public SourceVersion getSupportedSourceVersion() {
        // Do not restrict the tool to RELEASE_8 when running on newer compilers.
        return SourceVersion.latestSupported();
    }

    private boolean hasMark(TypeMirror type) {
        for (AnnotationMirror annotation : type.getAnnotationMirrors()) {
            if (annotation.getAnnotationType().toString().equals("Mark")) {
                return true;
            }
        }
        return false;
    }

    private void report(Element field, String message) {
        processingEnv.getMessager().printMessage(
            Diagnostic.Kind.ERROR, message, field);
    }

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        if (roundEnv.processingOver()) {
            return false;
        }

        for (Element root : roundEnv.getRootElements()) {
            // Fixtures intentionally use only classes ending with "Sample".
            if (!root.getSimpleName().toString().endsWith("Sample")) {
                continue;
            }

            boolean sawValues = false;
            boolean sawNames = false;

            for (Element member : root.getEnclosedElements()) {
                if (member.getKind() != ElementKind.FIELD) {
                    continue;
                }

                if (member.getSimpleName().contentEquals("values")) {
                    sawValues = true;
                    TypeMirror listType = member.asType();
                    boolean marked = false;

                    if (listType.getKind() == TypeKind.DECLARED) {
                        List<? extends TypeMirror> args =
                            ((DeclaredType) listType).getTypeArguments();
                        marked = args.size() == 1 && hasMark(args.get(0));
                    }

                    if (!marked) {
                        report(member,
                            "values: missing @Mark on generic argument");
                    }
                }

                if (member.getSimpleName().contentEquals("names")) {
                    sawNames = true;
                    // ArrayType root = the outer array type itself.
                    if (!hasMark(member.asType())) {
                        report(member,
                            "names: missing @Mark on outer array type");
                    }
                }
            }

            if (!sawValues || !sawNames) {
                processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR,
                    "Sample must declare fields values and names",
                    root);
            }
        }

        // Do not claim every annotation across the entire compilation.
        return false;
    }
}
~~~

**Mechanism:**

- `@SupportedAnnotationTypes("*")` is an illustrative choice for a processor **inspecting root elements** even when annotations reside solely on type uses. It does not mean every annotation is automatically examined properly; you must traverse structures explicitly.
- `RoundEnvironment.getRootElements()` provides the roots in the processing round. The code checks only classes ending with `Sample` so the exercise produces clear output; **do not use this naming convention as a production design**.
- For `values`, the processor requires `List` to have **exactly one** type argument and annotation `@Mark` directly on that argument. For instance, `List<@Mark String>` passes; `@Mark List<String>` does **not** pass because the label is on the root list rather than on the argument.
- For `names`, the processor requires the annotation directly on the **root array type**. `String @Mark []` passes; `@Mark String[]` fails because the label sits on the element type.
- `Messager.printMessage(ERROR, ..., field)` fails compilation and points to the corresponding source position; line numbers and diagnostic formatting are chosen by the compiler.
- `getSupportedSourceVersion()` uses `SourceVersion.latestSupported()` to avoid warnings that the processor supports too old a source version on newer JDKs.
- `return false` suits a checker supporting `"*"` because it does not claim ownership of all annotations, allowing other processors to continue running per contract.

This processor performs no dataflow analysis and **does not check cast expressions**. That is an intentional boundary tested separately in Section 8.

### 5.3. GoodSample.java — positive test

~~~java
import java.util.List;

public final class GoodSample {
    List<@Mark String> values;
    String @Mark [] names;

    String cast(Object input) {
        return (@Mark String) input;
    }
}
~~~

`GoodSample` is valid under `TypeUseProcessor`'s contract: `values` has the tag on the generic argument; `names` has the tag on the outer array. The cast is checked by `javac` for Java syntax/types, yet this processor **does not attempt to interpret** it.

### 5.4. BadSample.java — negative test

~~~java
import java.util.List;

public final class BadSample {
    List<String> values;
    String[] names;
}
~~~

The Java code is syntactically valid at the language level, yet violates the **custom rule enforced by the processor**. When the processor is enabled, compilation must **exit with a non-zero status** and emit diagnostics corresponding to `values` and `names`. This provides different evidence from an invalid `@Target` syntax test.

## 6. Commands to Run, Verifying Output, and Verifying the Processor Actually Ran

In the directory containing the four files, create the output directories using commands appropriate for your shell (each command below uses relative paths; on Windows the path separator is `\\`, though these paths contain no classpath delimiter `:` so they can stay simple).

~~~text
mkdir processor-out
mkdir classes

javac -encoding UTF-8 -d processor-out Mark.java TypeUseProcessor.java

javac -encoding UTF-8 -cp processor-out -processorpath processor-out -processor TypeUseProcessor -d classes GoodSample.java
~~~

**Expected:** The last command **succeeds (exit code 0)**. If the compiler prints nothing, that is still a valid outcome; the example processor intentionally emits no NOTE message on pass.

Then run the negative test **separately**:

~~~text
javac -encoding UTF-8 -cp processor-out -processorpath processor-out -processor TypeUseProcessor -d classes BadSample.java
~~~

**Expected:** Exit code **non-zero**, with two ERROR diagnostics emitted by `TypeUseProcessor`:

~~~text
values: missing @Mark on generic argument
names: missing @Mark on outer array type
~~~

These two lines are the **message text substrings** to look for, **not full stdout/stderr**. `javac` may also add filenames, line numbers, caret pointers, total error counts, or environment-specific formatting. Do not write tests coupled to column numbers or compiler decorative wording.

**Mandatory control step:** run the same `BadSample.java` with processing disabled:

~~~text
javac -proc:none -encoding UTF-8 -cp processor-out -d classes BadSample.java
~~~

This time the standard Java compiler can **compile successfully**, because `List<String>` and `String[]` are valid Java types. That proves violation detection comes from the **processor**, not automatically from the Java language.

### JDK 23+ changes default annotation processing

Starting in **JDK 23**, `javac` no longer automatically enables annotation processing solely because a processor happens to be on the classpath. Explicit configuration such as `-processor`, `-processorpath`/`--processor-path`, `--processor-module-path`, `-proc:only`, or `-proc:full` is required as needed. The command sequence above intentionally uses **`-processor TypeUseProcessor`**, avoiding reliance on implicit discovery; this testing style remains valid on newer JDKs.

**Do not misunderstand:** `-proc:only` runs processing without emitting classes as in a full compile; `-proc:full` runs both processing and compilation. For tests needing output class files, use a full compile configuration; for tests checking only diagnostics, `-proc:only` can work. `-proc:none` is a clear control tool proving the negative test genuinely depends on the processor.

When using Maven/Gradle, configure annotation processors **explicitly** through the supported build tool mechanism. Inspect actual compile task output; do not claim a processor ran merely because its dependency sits on the classpath.

## 7. Extending Tests to Nested Generics and Multidimensional Arrays

### Nested generic arguments

With:

~~~java
java.util.Map<String, java.util.List<@Mark Integer>> table;
~~~

`Map` is the root `DeclaredType`. To read `@Mark` on `Integer`:

1. Retrieve type arguments of `Map` via `((DeclaredType) type).getTypeArguments()`.
2. Select the second argument (typed `List<@Mark Integer>`).
3. Cast that argument to `DeclaredType` if `getKind()==DECLARED`.
4. Select the first argument of `List` (typed `@Mark Integer`).
5. Call `TypeMirror.getAnnotationMirrors()` **at the `Integer` node**.

Do not call `getAnnotationMirrors()` on the root `Map` and conclude there are no type annotations. A general checker should walk the tree with `TypeVisitor` or explicit `TypeKind` branches so arrays, wildcard bounds, type variables, and nested types are not missed.

### Multidimensional arrays

With:

~~~java
@Mark String @Mark [] @Mark [] matrix;
~~~

There are three type-use positions: **outer array**, **component array**, and **`String` element**. Tooling must walk through:

~~~text
ArrayType String[][]  → hasMark(root array)
  ArrayType String[]  → hasMark(component array)
    DeclaredType String → hasMark(element type)
~~~

In a Java processor, use `ArrayType.getComponentType()` to step from outer array to component array and then to the element type. **`String @Mark []` differs from `@Mark String[]`**, even though both compile. A unit test should deliberately move the tag between positions and verify that the analyzer's result changes accordingly.

To cover type variables and wildcard bounds, add fixtures like `List<? extends @Mark Number>`, then use `WildcardType.getExtendsBound()`. For generic type parameter declarations, `TYPE_PARAMETER` annotations differ from annotations on actual type arguments; do not conflate them with a single "find annotations" method.

### Tests should compare structure, not arbitrary strings

Avoid regex-parsing `TypeMirror.toString()` to decide which level holds an annotation; that string is for display, not a stable structure across compilers. Instead, inspect `TypeKind`, `DeclaredType`, `ArrayType`, `WildcardType`, and `AnnotationMirror` on the **exact node**.

## 8. Cast Expressions Require AST/Bytecode Analysis, Not Just Field Element/TypeMirror

This is where many processors miss `TYPE_USE`. With:

~~~java
Object input = "OK";
String result = (@Mark String) input;
~~~

The annotation sits on the **target type of a cast expression**, inside a method body. `RoundEnvironment.getElementsAnnotatedWith(Mark.class)` is not an API that traverses all cast expressions. `VariableElement.asType()` on a field also does not contain the entire AST of a method containing casts.

When needing to verify annotations on casts in source with `javac`, tools can use the **JDK Compiler Tree API**: `com.sun.source.util.Trees`, `TreePathScanner`, `com.sun.source.tree.TypeCastTree`, and `AnnotatedTypeTree`. The following is an **illustration integrated inside a processor/plugin running with `javac`**, not a standalone file:

~~~java
// Given: Trees trees = Trees.instance(processingEnv);
// Given: TreePath path = trees.getPath(rootElement);
// And imports com.sun.source.tree.*, com.sun.source.util.*;

new TreePathScanner<Void, Void>() {
    @Override
    public Void visitTypeCast(TypeCastTree node, Void unused) {
        Tree castType = node.getType();
        if (castType instanceof AnnotatedTypeTree) {
            AnnotatedTypeTree annotated = (AnnotatedTypeTree) castType;
            if (!annotated.getAnnotations().isEmpty()) {
                // Check annotation name/type and project rules.
            }
        }
        return super.visitTypeCast(node, unused);
    }
}.scan(path, null);
~~~

Explanation:

- `TypeCastTree` represents cast syntax; `AnnotatedTypeTree` represents a type with annotations in the AST.
- This API is **tied to compilers supporting the Tree API**, not a portable `javax.lang.model` API available in every annotation processor implementation. Verify specific toolchain compatibility.
- Counting whether annotations exist is not enough: when multiple annotation types exist, verify the **exact type** and semantics; you can use `Trees` and `TreePath`/element/type resolution to link the AST to the model.
- If a tool checks post-compilation, it can read type annotation metadata in classfiles, including cast targets when retention and compiler output apply. `javap -v` helps inspect `RuntimeInvisibleTypeAnnotations` or `RuntimeVisibleTypeAnnotations`, though it does not replace a dedicated checker.
- Core reflection such as `Field.getAnnotatedType()` reads metadata of field declarations/field types; **there is no general API to list every cast expression** in a method body by calling reflection on `Field`.

**Minimal cast test:** one fixture with `(@Mark String) source`, one fixture without an annotation, and one fixture with an actually invalid type cast causing `ClassCastException` at runtime. The compiler/checker should distinguish annotation placement; JVM casts still obey normal type rules, and annotations do not make casts safer.

## 9. Testing Code-Generating Processors, Multiple Processing Rounds, and Generated Sources

An annotation processor can **generate source files** using `Filer`. When it does, `javac` can open a **new processing round** for newly generated sources. A proper test does not just ask "was an output file created?" — it also checks:

1. The processor receives the right annotated elements in the first round.
2. Generated sources have **valid package/class names**, compile cleanly, and do not create duplicate types.
3. The same file is not written repeatedly via `Filer.createSourceFile` across rounds, which easily throws `FilerException`.
4. `roundEnv.processingOver()` is respected; the processor stops generating sources in the final round.
5. Generated files contain no invalid markers, placeholders, or code sensitive to unguaranteed element iteration order.
6. Output flags `-s` (generated sources) and `-d` (classes) are checked in the build tool; stale generated outputs do not leak during clean builds.
7. In incremental builds, changing an input properly updates corresponding generated outputs; stale files do not hide errors.
8. Error diagnostics attach to the right `Element` or annotation value when possible so users can find the error site.

A good test design has one fixture generating a uniquely named class, followed by a clean build verifying that class compiles. Another fixture causing a duplicate name or missing input must **intentionally fail** with an understandable diagnostic. These tests verify **processor behavior**, separate from testing application code that uses generated classes.

**Do not depend on processor order** when multiple processors participate: if dependencies exist between processors, specify the mechanism and test compiler rounds rather than assuming service discovery yields a filesystem-like order.

## 10. Automated Testing with the JavaCompiler API or JUnit

In real projects, you need not rely solely on reading logs. You can build a test harness with `javax.tools.JavaCompiler` and `DiagnosticCollector<JavaFileObject>`:

~~~java
// Idea inside a test method, not a standalone program:
javax.tools.JavaCompiler compiler =
    javax.tools.ToolProvider.getSystemJavaCompiler();

javax.tools.DiagnosticCollector<javax.tools.JavaFileObject> diagnostics =
    new javax.tools.DiagnosticCollector<javax.tools.JavaFileObject>();

// Call compiler.getTask(...) with source fixtures,
// options including -processor TypeUseProcessor and -processorpath,
// then call task.call() to get the boolean compile result.
~~~

Run tests on a JDK rather than a runtime-only environment lacking compiler tooling. With the harness, configure the file manager, classpath, processor path, and output directory properly. Tests should verify:

- **GoodSample:** compilation succeeds with no `Diagnostic.Kind.ERROR` from the processor's rules.
- **BadSample:** compilation fails containing diagnostics about `values` and `names`; avoid matching exact paths/line numbers needlessly.
- **Disabled processor:** `-proc:none` yields a different outcome as expected; this is a **canary** against the processor being turned off in CI.
- **Version matrix:** supported compilers/toolchains still recognize type annotations properly.
- **Determinism:** identical inputs, configuration, and dependencies yield identical diagnostics and generated outputs (excluding unstable metadata if any).

JUnit can organize tests into clearly named cases, though the test framework does not automatically enable processors or defeat caches. What matters is that the harness **actually invokes the compiler** and asserts exit status/diagnostics/generated files.

## 11. Organizing CI: An Unskippable "Canary"

Suggested pipeline split:

~~~text
1. compile-processor
   - build annotation API + annotation processor with a supported JDK
   - ensure the processor genuinely sits on the processor path

2. positive-type-use
   - compile GoodSample with explicit -processor
   - verify exit code 0 and expected output classes

3. negative-type-use
   - compile BadSample with explicit -processor
   - verify non-zero exit code and two meaningful diagnostics

4. disabled-processing-canary
   - compile BadSample with -proc:none
   - confirm behavior differs from negative-type-use

5. nested-and-cast
   - fixtures for nested generics, wildcards, multidimensional arrays
   - separate AST/bytecode tests for cast annotations if the analyzer supports them

6. clean-and-incremental
   - clear outputs in test workspace and run a clean compile
   - test generated file updates when modifying inputs
   - compare against incremental results in the project's build tool

7. supported-jdk-matrix
   - run on toolchains actually supported by the project
   - verify build tool, JDK compiler API, and processor dependencies
~~~

**An extremely useful rule:** CI must include at least **one intentionally broken test that only fails when the processor runs**. If compilation passes when this test is expected to fail, that indicates the processor/checker was not enabled or is scanning the wrong positions. This test prevents the failure mode where "the processor is skipped yet the entire pipeline stays green".

### Which outcomes should be reported?

| Status | Sound conclusion |
| --- | --- |
| Good passes, Bad fails with expected diagnostics | Processor works for the tested fixtures |
| Good passes, Bad passes without `-proc:none` | Processor may not have run or is scanning the wrong positions; **do not** report as passing |
| Good fails | Tooling/compiler config or rule has a bug; investigate diagnostics |
| Bad fails only due to another syntax error | Has not proven the processor catches the intended violation |
| Cast test passes by compiling syntax alone | Has not proven the analyzer actually reads cast annotations |
| Clean passes, incremental fails | Risk of stale cache/generated sources or broken invalidation |

Do not use an aggregate metric like "100% tests passed" to mask missing **negative fixtures** or wrong compiler invocations.

## 12. Notes on Modules, Build Tools, and Safety

**Processor path differs from application classpath.** A processor is code executing **during the build**, not necessarily a runtime application dependency. If using modules, verify processor discovery separately via `--processor-module-path` (when applicable) versus classpath `-processorpath`. Do not accidentally ship processor code in runtime deployments just so the compiler can see it.

**Processors can execute arbitrary code during the build.** Only use trusted/vetted processors and plugins, pin versions per project policy, and verify provenance/dependencies in the pipeline. This is also why removing implicit processor discovery in JDK 23 is noteworthy.

**Do not silence warnings/errors to get a "green build".** If a processor emits error diagnostics, investigate the fixture or annotation contract. Use `Diagnostic.Kind.ERROR` for mandatory violations; warnings suit advisory rules only and require clear CI policy.

**Do not overuse annotation processors to analyze everything.** JSR 269 excels at traversing declarations/type models and generating code. Analyses requiring control flow, dataflow, path sensitivity, alias tracking, ASTs, or bytecode should use matching tools with deeper test suites. Do not present this example processor as a complete nullness analyzer.

**Java 8 and modern Java:** Package `javax.annotation.processing` is a standard Java compiler API still in use, **not** a Jakarta library requiring package namespace migration. APIs like `com.sun.mirror.apt` (a very old Java annotation processing system) are not used here. Check the exact JDK/compiler version your project supports and avoid obsolete annotation-processing configurations.

## 13. Common Mistakes and Fixes

| Error | Cause | How to check/fix |
| --- | --- | --- |
| `@Mark` emits no error on BadSample | Processor did not run or only scans declarations | Force `-processor` and check negative canary |
| Processor sees field but misses annotation | Label sits on nested type argument or component | Traverse `DeclaredType.getTypeArguments()`/`ArrayType.getComponentType()` |
| Cast annotation is ignored | Cast belongs to expression AST, not field element | Use Tree API or bytecode analysis with dedicated fixtures |
| Type annotation read as field declaration | Calling `Element.getAnnotationMirrors()` on wrong node | Use `TypeMirror.getAnnotationMirrors()` at the right level |
| Processor runs on older JDK but not newer JDK | Relying on implicit discovery | Configure processing explicitly; test JDK 23+ |
| Processor code warns on source version | Hardcoding `@SupportedSourceVersion(RELEASE_8)` on newer compilers | Choose a source-version policy matching the toolchain |
| Diagnostics hard to assert across locales/JDKs | Matching entire stderr verbatim | Assert exit code, `Kind.ERROR`, and stable message substrings |
| Build passes with stale generated files | Unclean cache/incremental state | Add clean/incremental parity tests |
| CLASS retention unreadable via reflection | Metadata is not runtime-visible | Inspect bytecode/processor or use RUNTIME when truly needed |
| Processor breaks other parts of build | Claiming `"*"` or generating unwanted files | Do not claim all annotations arbitrarily; scope narrowly and check rounds |

## 14. Practice Exercises and Guided Answers

**Exercise 1 — Processor canary.** Run `GoodSample`, `BadSample`, and `BadSample` with `-proc:none` in sequence. Expect **pass / fail / pass**. Explain why the third run proves enforcement comes from the processor.

**Exercise 2 — Wrong generic argument level.** Change `List<@Mark String>` to `@Mark List<String>`. `javac` still accepts the syntax, yet the processor in Section 5 must report an error because the annotation is not on the **argument**. Explain via `DeclaredType.getTypeArguments()`.

**Exercise 3 — Wrong array level.** Change `String @Mark [] names;` to `@Mark String[] names;`. The processor must report a missing tag on the **outer array**, even though the element type has a tag. Re-check with `ArrayType.getComponentType()`.

**Exercise 4 — Nested generics.** Create `Map<String,List<@Mark Integer>>`. Write a helper traversing two `DeclaredType` levels and verify it finds `@Mark` on `Integer`.

**Exercise 5 — Cast AST.** Create one fixture with `(@Mark String) raw` and one without the tag. Using the JDK Tree API, inspect `TypeCastTree.getType()` and `AnnotatedTypeTree`. Explain why `Field.getAnnotatedType()` cannot substitute.

**Exercise 6 — Retention.** Change `@Retention(CLASS)` to `@Retention(RUNTIME)`. Read annotations on field declarations/types via reflection where appropriate and compare with processor info. Why does changing retention not make the checker run automatically?

**Exercise 7 — Two-round generation.** Design a processor generating a Java class in the first round via `Filer`. Verify the next round sees the new class and the final round creates no new files; verify no `FilerException` occurs.

**Exercise 8 — Multi-processor.** Add another processor running in the same build. Ensure the `"*"` processor does not claim all annotations with `return true` and does not depend on discovery order.

**Exercise 9 — Build matrix.** Use JDKs/toolchains supported by your project to run 4 tests: positive, negative, disabled, clean. Explain why a processor on the classpath without explicit processing configuration is a risk on JDK 23+.

**Exercise 10 — Reviewer checklist.** Write a checklist covering target, retention, compiler/toolchain, processor activation, correct nested type path, cast AST, diagnostic kind, generated files, cache, and negative tests. Define the evidence CI must archive when regressions occur.

**Pass criteria:** you can run positive/negative tests, know why `RoundEnvironment` does not automatically cover all type-uses, traverse `TypeMirror` properly in generics/arrays, explain why casts need AST/bytecode analysis, and never equate "annotation present" with "check executed".

## 15. Official Technical References Still Applicable

- **Oracle Java SE 25 — javac:** https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html
- **Oracle Java SE 25 — javax.annotation.processing.Processor:** https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/Processor.html
- **Oracle Java SE 25 — javax.annotation.processing.AbstractProcessor:** https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html
- **Oracle Java SE 25 — javax.lang.model.type.TypeMirror:** https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/type/TypeMirror.html
- **Oracle Java SE 25 — javax.lang.model.type.DeclaredType:** https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/lang/model/type/DeclaredType.html
- **Oracle Java SE 25 — com.sun.source.util.Trees:** https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/Trees.html
- **Oracle Java SE 25 — com.sun.source.tree.TypeCastTree:** https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/TypeCastTree.html
- **OpenJDK/JDK 23 — announcement of default annotation processing policy change:** https://inside.java/2024/06/18/quality-heads-up/
- **Java Language Specification — annotation locations, `9.7.4:** https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7.4

**Remember:** A satisfactory annotation processor test suite does more than "compile valid source". It must prove the tool is **actually enabled**, reads **the right `TYPE_USE` positions**, emits **negative diagnostics** on invalid fixtures, and behaves reliably in clean/incremental builds on still-supported JDKs.