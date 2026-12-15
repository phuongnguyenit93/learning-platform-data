# Compiling Documentation Samples with Finalized Java 21 Syntax

A Java example in documentation is only trustworthy when readers can take the source code, compile it at the published Java level, and run it to verify the output. For documentation targeting Java 21, use `javac --release 21` to verify both the syntax and the Java 21 platform APIs.

This lesson focuses on finalized features in Java 21. Documentation samples should not mix in Preview syntax, incubator APIs, or APIs introduced only in newer JDKs under a generic "Java 21" label.

## 1. Identifying the JDK Used for Compilation

Before compiling samples, check the versions of both the compiler and runtime:

~~~bash
javac --version
java --version
~~~

If the target is Java 21, the CI environment should install JDK 21 and use that exact JDK to compile and run smoke tests. When an organization builds with multiple JDKs, you can use a newer JDK to compile with `--release 21`, while still running tests on JDK 21 to confirm behavior matches the target runtime.

Do not rely on `PATH` without checking: a developer's machine may accidentally invoke a different `javac` than the `java` used to run the application. Record tool versions in build logs so results are reproducible.

## 2. Using `--release 21` Instead of Setting Only Source and Target

Basic compile command:

~~~bash
javac --release 21 -encoding UTF-8 -d build/docs-classes docs/samples/Java21Examples.java
~~~

Meaning:

| Option | Effect |
|---|---|
| `--release 21` | Applies Java 21 language rules, emits Java 21 class files, and restricts APIs to the Java 21 platform |
| `-encoding UTF-8` | Reads source files as UTF-8, avoiding dependence on the machine's default encoding |
| `-d build/docs-classes` | Writes `.class` files to the specified output directory |
| `.java` path | Source file to compile |

`--release 21` covers all three requirements: source language, class-file target, and platform API. Using only `-source 21 -target 21` does not automatically restrict the APIs visible to the compiler; sources can still accidentally call APIs present only in the installed JDK.

Do not combine `--release` with `-source` or `-target` in the same command. When compiling for Java 21, set a single `--release 21` standard.

## 3. A Complete Example Using Finalized Java 21 Features

Record Patterns and Pattern Matching for `switch` are two language features finalized in Java 21. You can use them without enabling Preview.

Create `docs/samples/Java21Examples.java`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

sealed interface Shape permits Circle, Rectangle {
}

record Circle(double radius) implements Shape {
}

record Rectangle(double width, double height) implements Shape {
}

public class Java21Examples {

    static double area(Shape shape) {
        return switch (shape) {
            case Circle(double radius) ->
                Math.PI * radius * radius;
            case Rectangle(double width, double height) ->
                width * height;
        };
    }

    public static void main(String[] args) throws Exception {
        System.out.printf("Area: %.2f%n", area(new Circle(2)));

        List<String> names =
            new ArrayList<>(List.of("Lan", "Minh"));

        names.addFirst("An");
        System.out.println("Forward: " + names);
        System.out.println("Reverse: " + names.reversed());

        try (var executor =
                 Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> result =
                executor.submit(() -> "Java 21 virtual thread");

            System.out.println(result.get());
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 21 -encoding UTF-8 -Xlint:all -d build/docs-classes docs/samples/Java21Examples.java
java -cp build/docs-classes Java21Examples
~~~

Expected output:

~~~text
Area: 12.57
Forward: [An, Lan, Minh]
Reverse: [Minh, Lan, An]
Java 21 virtual thread
~~~

This example uses:

- A sealed interface and records to model a finite set of `Shape` types.
- Record patterns in each `switch` branch.
- An exhaustive `switch` expression made possible because the compiler knows the permitted subtypes of the sealed hierarchy.
- Sequenced Collections via `addFirst` and `reversed`.
- Virtual threads via `Executors.newVirtualThreadPerTaskExecutor()`.

All of these are finalized syntax or APIs in Java 21. `--release 21` verifies the example does not accidentally depend on APIs from a newer JDK.

## 4. Distinguishing Final, Preview, and Incubator Features in Java 21

Not every feature introduced in JDK 21 has the same status. Before putting an example in documentation, check the JEP and Java SE 21 documentation to verify whether the feature is finalized or still experimental.

| Feature in Java 21 | Status in Java 21 | Use in stable Java 21 examples? |
|---|---|---|
| Record Patterns (JEP 440) | Final | Yes |
| Pattern Matching for switch (JEP 441) | Final | Yes |
| Virtual Threads (JEP 444) | Final API | Yes |
| Sequenced Collections (JEP 431) | Final API | Yes |
| Key Encapsulation Mechanism API (JEP 452) | Final API | Yes |
| String Templates (JEP 430) | Preview | No |
| Unnamed Patterns and Variables (JEP 443) | Preview | No |
| Unnamed Classes and Instance Main Methods (JEP 445) | Preview | No |
| Foreign Function & Memory API (JEP 442) | Third Preview | No |
| Scoped Values (JEP 446) | Preview | No |
| Structured Concurrency (JEP 453) | Preview | No |
| Vector API (JEP 448) | Incubator | No |

For example, in Java 21, Record Patterns and Pattern Matching for `switch` syntax are finalized:

~~~java
return switch (value) {
    case Circle(double radius) -> radius * radius * Math.PI;
    case Rectangle(double width, double height) -> width * height;
};
~~~

Meanwhile, String Templates, unnamed patterns, and unnamed variables remain Preview in Java 21. Do not put them into examples described as finalized Java 21 syntax.

Preview status is tied to each specific release. A feature that was Preview may later be finalized, remain Preview, or be withdrawn in a subsequent JDK release. Therefore, do not copy a Preview example from another JDK and assume it is stable Java 21 syntax.

## 5. Preview Requires Matching Compiler and Runtime Releases

For dedicated Preview learning or testing purposes, Java 21 requires compiling with JDK 21 using `--enable-preview` and running on a JDK 21 runtime also with that flag.

~~~bash
javac --enable-preview --release 21 PreviewExample.java
java --enable-preview PreviewExample
~~~

Do not use these commands for the source set containing finalized Java 21 examples. Preview features can change between releases, and classes compiled with Preview in one release are not guaranteed to run on another release.

If documentation includes a section explaining Preview history, put those examples in a separate directory or profile, clearly noting the release and status. The pipeline compiling finalized examples should run without `--enable-preview` so the compiler immediately catches any Preview syntax accidentally introduced.

## 6. Compiling Multiple Source Files and Dependencies

Documentation examples may consist of multiple classes. Pass all required sources in the same command:

~~~bash
javac --release 21 -encoding UTF-8 -d build/docs-classes docs/samples/Order.java docs/samples/OrderService.java docs/samples/OrderExample.java
~~~

If sources use external libraries, supply dependencies via the classpath:

~~~bash
javac --release 21 --class-path "lib/dependency.jar" -d build/docs-classes docs/samples/ExternalApiExample.java
~~~

The classpath uses the OS-specific separator: semicolon on Windows, colon on Linux/macOS. With multiple dependencies, use the project's actual runtime/compile classpath rather than adding one JAR at a time until the compiler stops complaining.

For modular applications, use module path and module source path:

~~~bash
javac --release 21 --module-path lib --module-source-path src -d build/modules -m com.example.app
~~~

Do not place modular JARs on the classpath merely to silence module resolution errors. Compile using the same classpath or module path model that the real application uses.

## 7. Managing Sample Lists with a `javac` Argument File

When there are many examples, store the list of source files in an argument file:

`docs/samples/sources.txt`:

~~~text
docs/samples/Java21Examples.java
docs/samples/SequencedCollectionExample.java
docs/samples/VirtualThreadExample.java
~~~

Compile the entire list:

~~~bash
javac --release 21 -encoding UTF-8 -Xlint:all -d build/docs-classes @docs/samples/sources.txt
~~~

An argument file keeps build commands short and stable as the sample list grows. Commit this file to the repository so reviewers know exactly which sources are checked.

If paths contain spaces, follow `javac` argument file quoting rules. Avoid generating the source list via shell commands tied specifically to PowerShell, Bash, or glob expansion when the pipeline must run across multiple operating systems.

## 8. Organizing Examples for Automated Compilation

A code block in Markdown is often a snippet rather than a complete compilation unit. It may lack imports, enclosing class declarations, interfaces, records, or methods. Therefore, the compiler cannot verify every code fence merely by feeding Markdown to `javac`.

Organize separate source fixtures instead:

~~~text
docs/
  samples/
    Java21Examples.java
    SequencedCollectionExample.java
    VirtualThreadExample.java
    sources.txt
  guide/
    java21-language.md
    java21-concurrency.md
~~~

Organization principles:

- Each standalone example has a complete source file whose filename matches its public class.
- If one example depends on another, document the dependency and compile them together.
- Code blocks in documentation must stay synchronized with compiled source fixtures.
- For snippets showing only part of a method, create a small wrapper in the fixture so the compiler validates syntax and types.
- Do not put many unrelated examples into one giant fixture class; when an error occurs, it becomes difficult to tell which snippet caused it.
- Do not place examples with identical class names in the same package if they are compiled in a single pass.

You can use Javadoc `{@snippet}` to display code excerpts from source files or marked regions. However, Javadoc rendering a snippet does not replace compiling the source fixture. Have CI compile the source files that snippets reference.

## 9. Enabling Compiler Diagnostics for Documentation Samples

To catch bugs and warnings early, add diagnostic options:

~~~bash
javac --release 21 -encoding UTF-8 -Xlint:all -d build/docs-classes @docs/samples/sources.txt
~~~

`-Xlint:all` enables multiple compiler warning categories, helping detect raw types, unchecked operations, deprecations, and other issues depending on the source.

Once the sample suite has resolved intentional warnings, add `-Werror` to turn warnings into build failures:

~~~bash
javac --release 21 -encoding UTF-8 -Xlint:all -Werror -d build/docs-classes @docs/samples/sources.txt
~~~

If documentation intentionally illustrates a deprecated API or a specific warning, put that example in a separate fixture and clearly explain why. Do not disable lint globally across all examples because of one warning-bearing snippet.

## 10. Configuring Gradle for Sources and Documentation Examples

If the project uses Gradle, declare a Java 21 toolchain so the compiler and Java tasks use the right JDK:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
    options.encoding = 'UTF-8'
    options.compilerArgs += ['-Xlint:all']
}
~~~

Place examples to be compiled automatically in `src/test/java` or a dedicated source set. If placed in `src/test/java`, the `compileTestJava` task compiles them alongside test sources; CI can run this task without executing tests.

The toolchain selects the JDK running the compiler. `options.release = 21` defines the target source/API/bytecode. Both settings complement each other and decouple the build from the developer's default machine JDK.

Do not set only `sourceCompatibility` and `targetCompatibility` and assume APIs are locked to Java 21. With Gradle, prefer `options.release` for Java SE targets.

## 11. Configuring Maven for Documentation Examples

With Maven Compiler Plugin supporting `maven.compiler.release`, set release and encoding consistently in the POM:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Place compilable examples in `src/test/java` or a dedicated source root/profile. You can verify compilation of main and test sources without running tests yet:

~~~bash
mvn test-compile
~~~

Pin the project-supported Maven Compiler Plugin version in `pluginManagement` or `plugins` so CI and developer environments share identical compiler behavior. Ensure Maven runs on an appropriate JDK or configure Maven Toolchains to select JDK 21.

You do not need to run the entire integration test suite on every documentation edit if the goal is only syntax verification; however, examples with runtime behavior still need smoke tests on a schedule or in an appropriate pipeline.

## 12. Running Smoke Tests After Compilation

Successful compilation only proves sources are valid according to the compiler and target APIs. It does not prove runtime results are correct—for example, code may produce wrong data, wrong ordering, throw exceptions, or leak resources.

After compiling, run executable examples:

~~~bash
java -cp build/docs-classes Java21Examples
~~~

For examples with deterministic output, compare actual output against the output documented in the text. For examples involving timing, networking, or concurrency, assert invariants and termination conditions rather than absolute thread ordering or wall-clock timing.

If an example requires a database, HTTP server, or special filesystem setup, use local test fixtures and reproducible mock/stub data. Never make compiling documentation depend on production services or developer credentials.

You can check the bytecode target with `javap`:

~~~bash
javap -verbose build/docs-classes/Java21Examples.class
~~~

Java 21 class files have major version 65. This check is useful to confirm artifacts were not accidentally built targeting the installed JDK instead.

## 13. Recommended CI Pipeline

A job verifying documentation examples can consist of these steps:

~~~text
Checkout source
      |
      v
Select JDK 21 toolchain
      |
      v
Compile documentation fixtures
      |
      v
Fail on compiler warnings (if baseline is clean)
      |
      v
Run deterministic smoke examples
      |
      v
Compare expected output / assertions
      |
      v
Publish compile and test report
~~~

Verification steps should be kept distinct:

1. **Compile:** every fixture is compiled with `--release 21`, without Preview enabled.
2. **Lint:** record warnings; enable `-Werror` once the baseline is clean.
3. **Smoke test:** run examples that have verifiable output or invariants.
4. **Review:** confirm code blocks in documentation match the fixtures.
5. **Report:** archive JDK version, commands, logs, and results so reviewers can reproduce them.

When documentation changes, CI should recompile affected fixtures. When dependencies change, re-run all fixtures that depend on those dependencies.

## 14. Common Errors When Compiling Java 21 Examples

| Error | Cause | Resolution |
|---|---|---|
| `invalid source release: 21` | Compiler is too old and does not support release 21 | Select JDK 21 or later |
| `class file has wrong version` | Using classes compiled for a JDK newer than the target runtime | Compile compatible dependencies or upgrade runtime |
| `cannot find symbol` | Missing source or dependency on classpath/module path | Supply the right source/dependency |
| `package ... does not exist` | Dependency not on compiler path or module not resolved | Check classpath/module path |
| Preview feature disabled | Source uses Preview syntax | Replace with finalized syntax or separate Preview examples |
| API does not exist in `--release 21` | Code uses an API added after Java 21 | Use a Java 21 API or update target if the goal changed |
| Public class must be in a file of the same name | Fixture contains a public class whose name mismatches the filename | Split file or rename class |
| Example fails to run despite compiling | Missing resource/runtime dependency or logic bug | Add smoke tests and required fixtures |

Do not fix errors by removing `--release 21` or switching to the latest JDK compiler without API restrictions. That can make examples compile on the author's machine while failing on Java 21.

## 15. Checklist for Compiling Java 21 Documentation Samples

- [ ] Confirm the target compiler and runtime are JDK 21.
- [ ] Use `javac --release 21` for all finalized Java 21 fixtures.
- [ ] Set UTF-8 encoding explicitly.
- [ ] Do not mix `--release` with `-source` or `-target`.
- [ ] Use Record Patterns and Pattern Matching for `switch` with Java 21 finalized syntax.
- [ ] Use only finalized APIs available in Java 21 such as Virtual Threads, Sequenced Collections, and KEM API.
- [ ] Keep String Templates, unnamed patterns, and other Preview APIs out of finalized examples.
- [ ] Separate Preview/incubator examples from the stable source set and mark their release if documented separately.
- [ ] Keep complete source fixtures for code blocks requiring compilation.
- [ ] Provide full classpath or module path.
- [ ] Enable `-Xlint:all` and consider `-Werror` when the baseline is clean.
- [ ] Run smoke tests for examples with verifiable output or behavior.
- [ ] Inspect bytecode targets with `javap -verbose` when needed.
- [ ] Re-run fixture compilation in CI whenever related sources or dependencies change.

## Official References

- [Java SE 21 Tool Specifications — javac](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html)
- [Java SE 21 — Java Language Changes](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html)
- [Java SE 21 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-summary.html)
- [Java SE 21 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/21/language/preview-language-and-vm-features.html)
- [Java SE 21 — Preview API List](https://docs.oracle.com/en/java/javase/21/docs/api/preview-list.html)
- [Oracle Java 21 — Significant Changes in JDK 21](https://docs.oracle.com/en/java/javase/21/migrate/significant-changes-jdk-release.html)
- [Oracle Java 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Oracle Java 21 — Sequenced Collections](https://docs.oracle.com/en/java/javase/21/core/creating-sequenced-collections-sets-and-maps.html)
- [Gradle — Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html)
- [Maven Compiler Plugin — Setting the --release of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
