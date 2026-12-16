# Stale Source Code and Bytecode Causing Wrong Locations or Conclusions

## Learning Objectives

A static analysis warning may point to a visible line in the IDE, yet when opening that line, the developer cannot find the described call. Another finding might disappear after editing code and then reappear on an unrelated line. A stack trace points to changed source, the analyzer mentions an overload that no longer exists, or two machines running the same commit produce different results.

These phenomena typically occur when **source code, bytecode, debug metadata, and classpath do not belong to the same build**. The Java compiler turns source into class files; the analyzer may read source, bytecode, or a combination of both. Locations in a report usually need to be mapped from internal analysis structures back to files and lines. If source changes after compilation, old classes remain in the output directory, dependencies have duplicate versions, or debug metadata is incomplete, locations and conclusions can become unreliable.

This lesson belongs to the **Troubleshooting** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. It focuses on diagnosing mismatches between source and bytecode, from control flow and data flow to warning locations; it also shows how to inspect the build, classpath, debug information, generated sources, and artifacts before concluding the analyzer is wrong.

After this lesson, you will be able to:

- Distinguish source-reading analyzers from bytecode-reading analyzers and understand why they can report different locations.
- Explain the roles of **LineNumberTable**, **SourceFile**, **SourceDebugExtension**, and debug information in class files.
- Recognize stale bytecode, leftover classes in output directories, wrong dependency versions, and duplicate class names.
- Diagnose mismatches caused by Java/JDK/compiler flags, multi-module builds, incremental compilation, and generated sources.
- Use **javap**, build logs, and dependency reports to inspect actual artifacts.
- Distinguish inaccurate source line mapping from semantically incorrect analysis conclusions.
- Handle modified sources, obfuscated code, bytecode without line tables, and source maps of generated code.
- Create a reproduction workflow, preserve evidence, and draw conclusions only after source, classes, tools, and classpath are synchronized.

## 1. Understand the Phenomenon Before Changing Configuration

When a static analysis report does not match the open code, do not immediately disable rules or suppress findings. First determine **at which layer the mismatch is occurring**.

There are four common symptom groups:

| Phenomenon | Example | Layer to Investigate |
| --- | --- | --- |
| **Wrong file or line** | Warning at line 80 while the call is at line 63 | Debug metadata, source mapping, stale class |
| **Wrong symbol/type** | Report cites calling an old overload while current source calls another | Bytecode or classpath from a different revision |
| **Wrong control/data flow path** | Analyzer says value is unchecked for null even though source has a guard | Stale class, compiler transformation, model/config |
| **Unstable results** | Local machine and CI report differently on the same commit | JDK, dependency resolution, build cache, generated output |

A finding can have both an **inaccurate location** and **analysis semantics that no longer correspond to current source**. These two issues must be investigated separately.

### 1.1. Initial Decision Tree

```mermaid
flowchart TD
    A["Finding does not match open source"] --> B{"Does analyzer read source or bytecode?"}
    B -->|"Source"| C["Check checkout, file path, generated source, and source set"]
    B -->|"Bytecode"| D["Check class artifact, timestamp/hash, and classpath"]
    B -->|"Both"| E["Verify source/class same revision and right module"]
    C --> F{"Do locations match yet?"}
    D --> F
    E --> F
    F -->|"No"| G["Check line table, SMAP, obfuscation mapping"]
    F -->|"Yes"| H["Check rule, model, CFG/dataflow, and assumptions"]
    G --> I["Reproduce from clean build and preserve evidence"]
    H --> I
```

Key point: **a wrong location does not by itself prove the rule is wrong**, and a right location does not prove the analysis conclusion is right. Verify each layer.

## 2. How Do Source Analysis and Bytecode Analysis Differ?

### 2.1. Source Analysis

Source analyzers typically read Java source and build models such as:

- Tokens and syntax.
- Abstract Syntax Tree (AST).
- Symbols, static types, and overload resolution.
- Control Flow Graph (CFG).
- Dataflow and nullness.
- Annotations, comments, or source-attached configurations.

The advantage is that findings attach directly to the lines and code structures the developer is editing. However, the analyzer needs a parser matching the Java language level, classpath, and framework models. A parser that does not understand new syntax or cannot resolve symbols may report analysis errors, skip rules, or produce unreliable conclusions.

### 2.2. Bytecode Analysis

Bytecode analyzers read compiled class files. They can inspect:

- Instructions inside methods.
- Field and method descriptors.
- Constant pool and class references.
- Inheritance/interfaces and call graphs.
- Exception tables.
- Stack map frames and certain class attributes.
- Debug metadata such as line numbers and source files.

Bytecode reflects what the compiler actually produced, making it useful for checking real dependencies, API usage, method invocations, and certain runtime errors. However, it does not retain all original source structures. One expression may become multiple instructions; one source method may generate multiple synthetic methods; the compiler may lower constructs according to Java semantics.

### 2.3. Analyzers Combining Source and Bytecode

Some tools use source to display locations while using class files to infer call graphs or type data. In that case, both inputs must be synchronized.

Example:
- Source revision A has a null guard.
- Bytecode in the target directory was still compiled from an earlier revision without the guard.
- The analyzer imports the old class file yet displays paths/lines from source revision A.

The result can look as if the analyzer ignored the guard, whereas in reality it is analyzing **a different program**.

### 2.4. Ask Which Inputs the Tool Uses

Before investigating a finding, determine:

1. Does the tool take source directories, class directories, or JARs?
2. Does it require compiling beforehand?
3. Does it build the project itself or only read existing artifacts?
4. From which Maven/Gradle/IDE does it obtain source roots and classpath?
5. Does it use debug line tables to map locations?
6. Does it analyze test/generated sources?
7. Does it use source archives or a decompiler when source is missing?

The tool name alone is not enough to infer all inputs. Read the configuration and logs of the exact running version.

## 3. Why Does Stale Bytecode Make Findings Wrong?

Suppose the initial source is:

```java
static int length(String value) {
    return value.length();
}
```

Later the developer edits it to:

```java
static int length(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

If the class file has not been recompiled, the bytecode still contains the unguarded call path to `String.length()`. A bytecode analyzer can continue reporting null dereference even though the current source is already fixed.

Similarly, a finding about a method call may mention an old overload because the `.class` file still references the old descriptor. Current source no longer makes that call, yet the analyzer has never read new bytecode.

### 3.1. Common Causes of Stale Bytecode

- Running the analyzer directly on `target/classes` or `build/classes` after editing source without compiling.
- Manually copying class files from a previous build.
- Incremental build failing to recognize changed inputs due to wrong task/input declarations.
- Interrupted build leaving the output directory with a mix of new and old classes.
- Renaming packages or deleting source while old classes remain in the output directory.
- Module depending on a stale local JAR instead of fresh output from an upstream module.
- IDE compiling to one output directory while the CLI analyzer reads another directory.
- CI cache or artifact reuse not tied to the right source revision.

### 3.2. Old Classes Can Still Be Loaded After Source Is Deleted

If `OldService.java` is deleted while `OldService.class` remains in the output directory, the old class can still appear on the classpath. An analyzer scanning the entire class directory may report findings in a class with no corresponding source.

This can also cause runtime behavior to differ from the source checkout: the application packages an artifact containing the old class, or a classpath directory preceding a new JAR causes the JVM to load an unexpected class.

### 3.3. Do Not Use Timestamps as Sole Proof

Timestamps help spot anomalies, yet they are insufficient to prove a class corresponds to source:

- Copying artifacts can preserve old timestamps or create new ones.
- Filesystems and build caches follow different timestamp rules.
- Two different sources can share the same timestamp.
- The compiler may skip rebuilding because input tracking differs from timestamps.

When reliability matters, use **revisions, artifact hashes, build logs, and classpath sources**. Timestamps are only an investigative signal.

## 4. Synchronizing Source and Classes by Revision

Each analysis run should identify a traceable set of inputs:

```text
SOURCE_REVISION:
  commit:
  working_tree_clean:
  submodules_or_generated_inputs:

BUILD:
  command:
  JDK_VENDOR_AND_VERSION:
  compiler_version:
  language_level:
  target_or_release:
  build_profile:

ARTIFACT:
  module:
  output_directory_or_jar:
  artifact_hash:
  build_timestamp:
  source_revision_metadata:

ANALYZER:
  name_and_version:
  input_mode:
  rule_profile:
  classpath_origin:
  analysis_status:
```

This is an evidence template, not a mandatory format for any specific analyzer.

### 4.1. The “Single Snapshot” Principle

Sources, class files, dependency JARs, generated sources, and analyzer configuration must be created or resolved from the same build snapshot. If any component comes from a prior build, document it explicitly and prove it remains compatible.

### 4.2. Clean Builds to Eliminate Stale Output

With Maven, an example workflow:

```bash
mvn -B -ntp clean verify
```

`clean` instructs Maven to delete standard build outputs before running the lifecycle. However, it does not automatically delete custom directories outside the build directory, manually copied class files, or outputs written by a plugin to an undeclared location.

With Gradle:

```bash
./gradlew clean build
```

On Windows, `gradlew.bat` can be used. Confirm that the `clean` task actually deletes the output the analyzer is reading. If the analyzer reads an external directory or custom cache, inspect and handle it separately per the build design.

**Do not arbitrarily delete outputs while a build is running.** First identify the paths and artifact owners; avoid deleting shared build data or caches outside the module under investigation.

### 4.3. Rebuilding the Right Modules and Upstream Dependencies

In multi-module Maven builds, if the analyzer runs on the `orders` module while an internal dependency comes from a stale local JAR, building a single module may not reflect current upstream code. When appropriate, build the module with its reactor dependencies:

```bash
mvn -B -ntp -pl orders -am clean verify
```

`-pl` selects the project, and `-am` builds the projects that the selected project depends on. Use the exact module paths/artifact IDs matching the actual structure.

In Gradle multi-project builds, run tasks on the right project and verify the dependency graph. Do not assume upstream module outputs are fresh just because a downstream module task succeeded.

## 5. Inspecting Class Files with `javap`

`javap` comes with the JDK to display class file information. It helps verify the actual class the analyzer/JVM is seeing.

### 5.1. Viewing Bytecode and Line Number Tables

```bash
javap -classpath target/classes -c -l -p com.example.orders.OrderService
```

Options:
- `-classpath`: specifies where to find classes.
- `-c`: displays bytecode instructions.
- `-l`: displays line number tables and local variable tables if present.
- `-p`: displays non-public members as well.

Output may resemble:

```text
LineNumberTable:
  line 18: 0
  line 19: 8
  line 20: 16
```

This is illustrative only. Each entry maps a bytecode offset to a source line number recorded by the compiler. It is not a one-to-one map between individual instructions and lines.

### 5.2. Viewing Descriptors and Method Invocations

```bash
javap -classpath target/classes -c -p -s com.example.orders.OrderService
```

`-s` prints internal type signatures/descriptors. You can cross-check:
- The method descriptor invoked by bytecode.
- Return types.
- Field descriptors.
- The actual compiled overload.

If the report cites method `find(Ljava/lang/String;)...` while current source calls an overload taking `UUID`, determine where the analyzer is reading the class file from before drawing conclusions.

### 5.3. Viewing Detailed Metadata

```bash
javap -classpath target/classes -v com.example.orders.OrderService
```

`-v` prints the constant pool and more detailed class attributes, where you can inspect:
- `SourceFile`.
- `LineNumberTable`.
- `LocalVariableTable`.
- `SourceDebugExtension`.
- `RuntimeVisibleAnnotations`.
- `RuntimeInvisibleAnnotations`.
- `BootstrapMethods`.
- `InnerClasses`, `EnclosingMethod`, `NestHost`/`NestMembers` depending on class version.

Not every class contains every attribute. Absence may be due to compiler flags, toolchain, or class kind.

### 5.4. Viewing Class File Version

In verbose output, `major version` indicates the class file version. If the analyzer or runtime reports an unsupported class version, check the JDK/compiler that built the artifact and whether the analyzer version supports that format.

For example, a class compiled by a newer JDK may be unreadable by an older tool. Do not resolve this by arbitrarily changing the target before verifying toolchain and product Java runtime requirements.

### 5.5. Checking Where a Class Is Loaded From

When multiple classes share the same name, determine classpath order and the resolved artifact. `javap` can pick the wrong class if the classpath contains another copy earlier. Use explicit paths/classpaths and inspect JARs containing the class.

Example listing JAR contents:

```bash
jar tf libs/orders-model.jar
```

To verify a specific class entry:

```bash
jar tf libs/orders-model.jar | findstr OrderService.class
```

`findstr` is a Windows command. On Unix-like shells, `grep` can be used. Finding a class name in a JAR only proves the entry exists; you must still verify version/hash and actual build dependencies.

## 6. LineNumberTable: Why Can Warning Lines Shift?

Class files do not preserve source like plain text documents. The compiler can emit a `LineNumberTable` mapping bytecode offsets to source line numbers.

### 6.1. One Source Line Can Generate Many Instructions

Example:

```java
int total = calculatePrice(item) + calculateTax(item);
```

A single source line can generate many bytecode instructions: loading variables, invoking methods, adding numbers, storing results. An analyzer may detect an issue at an instruction in the middle of the expression yet only have one line number for the whole source line.

### 6.2. Multiple Source Lines Can Map to the Same Bytecode Region

The compiler may merge or arrange instructions such that a group of bytecode offsets is tagged with the same line number. You cannot always infer exact columns or sub-expressions from a line table.

### 6.3. Source Lines Can Shift After Compilation

If a class file was compiled from older source, the line table retains the line numbers of the old source. Current source adds comments, imports, annotations, or code above; the same old bytecode still points to old line numbers, while the editor displays different content.

This is why **source revision and class revision must match** before evaluating a finding.

### 6.4. Debug Information Can Be Stripped

The compiler can produce classes without line number or local variable debug data. When that happens:
- Stack traces may display `Unknown Source` or only filenames depending on metadata.
- Analyzers may report at method/class level instead of a specific line.
- Local variable names may be absent from the class file.
- Decompilers cannot accurately reconstruct original variable names or source structure.

Missing debug metadata does not necessarily prevent a bytecode analyzer from analyzing; it primarily affects mapping and explanation capabilities.

### 6.5. Debug Info Configuration in `javac`

`javac` supports the `-g` option to generate debug information; parts such as source lines, local variables, and source files can be selected. Build tools may use different compiler configurations between local and CI.

If line number tables are missing, check compiler args/effective build config. Do not add debug data just to “fix a rule” if the analyzer is analyzing properly and only lacks locations; decide based on debugging needs, artifact size, and release policy.

## 7. Source File Metadata Is Not Full Source Mapping

### 7.1. SourceFile

Class files may contain a `SourceFile` attribute, usually recording only the source filename without guaranteeing full paths or matching source contents. Two modules may have files with the same name such as `User.java`; a filename alone is not enough to identify the right source root.

### 7.2. SourceDebugExtension and SMAP

Generated code or JVM languages may use `SourceDebugExtension` containing source mapping information, typically in SMAP format. The mapping can map bytecode lines back to another source file, for example:
- Java source generated from templates.
- JSP/generated servlets.
- Certain JVM language compilers.
- Code generated by frameworks or annotation processors with custom mapping mechanisms.

Not every Java compiler or analyzer reads and uses SMAP identically. When a finding lies in a generated class, determine whether the tool understands `SourceDebugExtension` and whether the mapping was produced at the right build step.

### 7.3. Generated Sources and Annotation Processors

An annotation processor can create Java sources or class files during the build. When the original source does not contain a method cited by the analyzer, that method may have been generated.

Check:
- The module's generated source directory.
- Processor and version.
- When the processor runs.
- Compiler options and processor path.
- Whether generated output is stale between two builds.
- Whether the analyzer reads generated sources or class outputs.

Do not delete generated sources before preserving evidence if trying to reproduce a mapping error. You can rebuild to regenerate them, yet first record the paths and revisions of processors/inputs.

## 8. Obfuscated or Instrumented Code

Some pipelines transform classes after compilation:
- Obfuscation/renaming.
- Shading/relocation.
- Bytecode instrumentation.
- Coverage instrumentation.
- Aspect weaving.
- ORM or framework enhancement.
- Runtime agent instrumentation.

If the analyzer reads **post-transformation classes** while source mapping belongs to **pre-transformation classes**, findings may point to wrong methods/lines or renamed classes.

### 8.1. Distinguishing Pre- and Post-Transformation Artifacts

Pipeline example:

```mermaid
flowchart LR
    S["Java source"] --> C["Compiler"]
    C --> B["Original class files"]
    B --> I["Instrumentation / weaving"]
    I --> O["Transformed class files"]
    O --> P["Packaged artifact"]
    B -. "Analyzer can read" .-> A["Static analyzer"]
    O -. "Analyzer can also read" .-> A
```

Determine whether the analyzer needs to inspect:
- Team-written code before transformation.
- Bytecode actually packaged.
- Bytecode after weaving/instrumentation.
- The final deployed artifact.

Each goal answers a different question. Do not switch inputs to post-transformation artifacts while expecting original source line mappings to work flawlessly.

### 8.2. Obfuscation Mapping

Obfuscators usually produce a mapping file linking renamed class/member names back to original names. If you need to explain stack traces or findings:
- Store the mapping matching the exact artifact/release.
- Do not use mappings from other builds.
- Check whether the tool supports that mapping format.
- Keep artifact and mapping together as a versioned/hashed pair.

A wrong-version mapping can produce wrong source locations and names even if the mapping file appears valid.

### 8.3. Do Not Mistakenly Analyze Coverage Artifacts

Coverage tools can instrument classes to insert probes. If the analyzer reads instrumented classes, it may see instructions or branches that do not exist in original source. Use pre-instrumentation classes for source-level reasoning if that is the goal; use post-instrumentation classes if inspecting the real artifact, while accounting for noise and mapping.

## 9. Mismatched Java Version, Compiler, and Bytecode Target

Java compiler versions and bytecode targets affect class files, available APIs, and certain transformations.

### 9.1. Distinguishing `source`, `target`, and `--release`

- `-source` selects the accepted Java syntax/language level.
- `-target` selects the target class file version.
- `--release` (JDK 9+) combines the language level, target class file, and platform APIs appropriate for the chosen release.

Setting `target` alone does not guarantee the code only uses APIs present in the target Java version. For example, code can compile on a new JDK while referencing APIs absent on an older runtime if `--release`/API checking is not used properly.

### 9.2. The Analyzer May Not Understand the Class Version

If class files are built by a JDK newer than the analyzer parser's capability, the following may happen:
- Parse/unsupported version errors.
- Skipping classes.
- Incomplete call graph generation.
- Incomplete or skewed results due to fallbacks.

Upgrade the analyzer to a supporting version or compile to a project-supported target. Do not downgrade the bytecode target solely to hide tool errors if doing so conflicts with runtime/dependency requirements.

### 9.3. Local Build and CI Use Different JDKs

A developer may use JDK 21 in the IDE while CI uses JDK 17; Maven toolchains or Gradle toolchains may select a JDK different from `java` on `PATH`.

Check:
- `java -version`.
- `javac -version`.
- Declared toolchains.
- Maven compiler configuration or Gradle Java toolchain.
- CI image and setup actions.
- The JDK actually running the analyzer, not just the compile JDK.

### 9.4. Checking Bytecode Major Version

Command:

```bash
javap -verbose target/classes/com/example/Service.class
```

Find `major version`. Compare it with the class reader version supported by the analyzer. Do not infer from the machine's JDK version without checking the actual class file: a toolchain might compile using a different JDK.

## 10. Multi-Module Builds and Duplicate Classes on Classpath

A Maven/Gradle project can have multiple modules, each producing its own classes/JARs. If the analyzer picks up the wrong classpath, it may analyze the wrong class with the same fully qualified name.

### 10.1. Two JARs Containing the Same Class

Suppose:
- `orders-api-1.4.jar` contains `com.example.Order`.
- `orders-api-1.5.jar` also contains `com.example.Order`.
- The current module compiles against 1.5, yet the analyzer classpath prioritizes 1.4.

The analyzer may resolve methods/fields against the old API, generating false warnings or missing call paths. The JVM can also load the first class per classpath order, so this is not solely an analyzer issue.

### 10.2. Checking the Maven Dependency Tree

```bash
mvn -pl orders dependency:tree
```

Use the output to check resolved versions, transitive dependencies, and conflicts. For a specific dependency, filter by group/artifact or use options of the exact Maven Dependency Plugin version.

### 10.3. Checking Gradle Dependency Insight

```bash
./gradlew :orders:dependencyInsight --dependency orders-api --configuration runtimeClasspath
```

Configuration names must match the project (e.g., `compileClasspath` or `runtimeClasspath`). Not every module has the same configurations.

### 10.4. Determining the Classpath Actually Used by the Analyzer

The build's dependency tree does not necessarily match the classpath constructed by the IDE or analyzer. Inspect:
- Plugin debug logs.
- Generated classpath files/arguments.
- Module output directories.
- JAR versions and ordering.
- Test vs main classpath.
- Annotation processor path if required by the tool.
- Excluded or added dependency scopes.

### 10.5. Duplicate Classes Can Come from Shaded JARs

A shaded library may contain copies of classes under an old package or a relocated package. If duplicate FQNs exist, determine actual class loader/build resolution. Do not arbitrarily remove a dependency by intuition; check who needs it and what the final artifact contains.

## 11. Incremental Compilation and Build Cache

Incremental builds save time by compiling only changed parts. However, if task inputs/outputs are misdeclared or cache keys miss components, outputs may not correspond to current source/config.

### 11.1. Suspicious Signs

- Running a clean build makes the finding disappear.
- Running an incremental build brings the finding back.
- Deleting a source leaves the corresponding class in output.
- Changing an annotation processor leaves generated source unchanged.
- Changing compiler args does not re-execute the task.
- Local and CI have different caches.
- Downstream modules analyze upstream classes from a stale cache.

### 11.2. Comparing Clean Build and Incremental Build

Using the same revision, toolchain, and dependencies:

1. Save the report from the incremental build.
2. Run a clean build.
3. Run the analyzer on the newly produced inputs.
4. Compare class inventories, hashes, and findings.
5. If they differ, identify which task/output/cache caused the divergence.

This is a diagnostic check; do not assume clean build is always right if generated inputs or environments still differ.

### 11.3. Gradle Build Cache

Gradle caching relies on task input/output declarations and task determinism. If a custom task fails to declare sufficient inputs, the cache can return stale outputs. Inspect task implementations/plugins and build scans/logs when needed. Avoid permanently disabling all caching before identifying which task has misdeclared inputs.

### 11.4. Maven Incremental/Compiler Plugin

The Maven compiler plugin, annotation processors, and bytecode-generating plugins can have differing incremental configurations. Check versions, execution phases, generated source directories, and compile logs. `clean` is a good isolation step, yet confirm all outputs read by the analyzer are regenerated.

## 12. Source Modified After Compilation: An Investigation Example

Suppose the analyzer reports `NullPointerException` at `OrderService.java:42`. Current source:

```java
static String displayName(Customer customer) {
    if (customer == null) {
        return "unknown";
    }
    return customer.name().trim();
}
```

The developer believes the guard handled null. Investigate:

1. Check whether the analyzer reads source or classes.
2. Record commit and working tree status.
3. Locate the module's class output path.
4. Run `javap -c -l` on the corresponding class.
5. Check whether bytecode has a null-check branch before the call.
6. Check if another `OrderService` exists on the classpath.
7. Run a clean build and re-analyze.
8. If the finding persists, check whether `customer.name()` can return null; guarding `customer` does not guarantee `name()` is non-null.
9. If the finding disappears, compare hashes and build logs to confirm stale classes.

This example shows at least two distinct hypotheses:
- **Stale bytecode:** the class lacks the new guard.
- **Real nullness path:** the receiver `customer` is non-null, yet the return value from `name()` can still be null before `trim()`.

Do not stop at the first hypothesis simply because the source contains a null guard.

## 13. Distinguishing Wrong Line Mapping from Wrong Dataflow Conclusions

When a finding lands on an unexpected line, check whether the analyzer is describing the right instruction/path yet mapping the line wrongly.

### 13.1. Example Where Line Mapping Is Wrong Yet Conclusion May Be Right

Source:

```java
String normalized = input.trim();
String result = normalized.toLowerCase();
return result;
```

The bytecode analyzer detects `input` may be null at `trim()`, yet the line table is incomplete or source has shifted. The report may attach the finding to line 2 instead of line 1. The nullness conclusion can still be right; the location must be verified via bytecode offset and mapping.

### 13.2. Right Location Yet Conclusion May Be Wrong

The analyzer points right at `input.trim()`, yet uses a classpath with an old annotation model, or lacks a summary for a method guaranteeing non-null. Then line mapping is right while the dataflow assumption may be wrong.

### 13.3. Classifying Investigation Results

| Location | Conclusion | Action |
| --- | --- | --- |
| Wrong | Possibly right | Fix source mapping/debug metadata; keep finding during investigation |
| Wrong | Wrong | Synchronize source/classpath, then revisit rule/model |
| Right | Possibly right | Review path and conditions |
| Right | Wrong | Create minimal reproducer, inspect models/contracts and rule |
| Undetermined | Undetermined | Mark incomplete/inconclusive; do not suppress as false positive |

Separating these two questions prevents modifying the wrong rule to fix a display issue.

## 14. Generated Code, Lombok, and Annotation Processors

Generated code complicates the source/bytecode relationship because classes can contain methods invisible in handwritten Java files.

### 14.1. Annotation Processors Generating Source

A processor can generate:
- New Java sources.
- Class files directly.
- Metadata or resources used at compile/runtime.

Inspect output directories configured by the compiler/build plugins, such as `target/generated-sources/annotations` in some Maven setups or the corresponding Gradle generated directory. Do not assume every project uses the same path.

### 14.2. Lombok and AST Transformations

Lombok can add getters, constructors, builders, or methods during compilation without explicit declarations in the source file. A source-only analyzer may not see those methods the way a bytecode analyzer does. IDE plugins may show an expanded AST different from external parsers.

When a finding cites a generated method:
- Determine whether the analyzer reads source or classes.
- Check Lombok version and annotation processor setup.
- Inspect delombok output if appropriate.
- Compare method bytecode and annotation/source metadata.
- Do not edit generated classes directly; fix source annotations/config and rebuild.

### 14.3. Stale Generated Source

If schemas/templates/annotations change without regenerating sources, new bytecode may still contain old methods. Check task dependencies and input tracking, not only timestamps of handwritten Java files.

### 14.4. When to Exclude Generated Code from Scans?

Some generated sources can be excluded if:
- The code is generated entirely from vetted inputs.
- The rule only applies to developer-owned code.
- Findings in generated code create non-actionable noise.

However, document exclusions explicitly and still assess risk in generators/templates/inputs. Generated code is not safe by default; a buggy generator can replicate bugs across every module.

## 15. Obfuscation, Shading, and Source Archives

### 15.1. Obfuscation

If an artifact is obfuscated:
- Class/method names may no longer match source.
- Control flow may be transformed.
- Line mapping may require a mapping file.
- Decompiler output is not original source.

Do not use line numbers from obfuscated classes to edit source before decoding with the exact release mapping.

### 15.2. Shading/Relocation

Shading can rename packages/classes inside a packaged JAR. Analyzers running before shading and analyzers running on the shaded artifact can produce findings with different FQNs. Decide whether the goal is checking team-written code or the final artifact.

### 15.3. Source Archives Are Not Guaranteed to Match Classes

JARs may have separate source JARs or IDE source attachments. A source archive can belong to a different version than the binary JAR. When opening source from the IDE, verify version and checksum, not just artifact name.

### 15.4. Decompilers Are Only Observation Aids

Decompilers reconstruct Java syntax from bytecode, potentially inventing synthetic variable names, changing loop/condition structures, or failing to recover annotations/comments. Use a decompiler to understand bytecode; do not treat its output as original source or exact evidence of intent.

## 16. Stack Traces and Runtime Locations Can Also Shift

Java stack traces normally use line number metadata in class files. Therefore, source and bytecode mismatches also affect runtime debugging.

Causes:
- Deploying an artifact from a different commit than the source checkout.
- Instrumented/obfuscated classes.
- Missing line tables.
- Wrong-version IDE source attachment.
- Multiple JARs containing the same class and runtime loading the wrong copy.
- Container image holding an old JAR despite a new CI build.

### 16.1. Verifying the Running Artifact

Record:
- Image digest or artifact checksum.
- Build revision.
- JAR name/version.
- Runtime JDK.
- Dependency list.
- Build metadata in manifest if present.
- Mapping file if obfuscation is used.

Do not use current `git HEAD` to infer that an artifact running in production was built from that revision.

### 16.2. Inspecting Class Loading When Necessary

In permitted debug environments, you can enable class loading logs per JDK version or use classloader observation tools to locate class origins. Logging syntax varies across JDKs; read documentation for the exact version before using in production.

Do not leave verbose class loading enabled long-term on high-traffic systems without assessing log volume and operational cost.

## 17. Checking Classpath and Resolution Order

A correct source root with a wrong classpath can still cause the analyzer to misunderstand symbols.

### 17.1. Classpath Containing Duplicate Class Names

For example, two libraries contain `com.example.util.Strings`. If the analyzer chooses a different copy than the compiler, overloads and method summaries may not match.

### 17.2. Compile Classpath and Runtime Classpath

These two classpaths can differ:
- Compile dependencies may not be packaged at runtime.
- Runtime dependencies may come from a container/application server.
- Test classpath may contain mocks or test fixtures.
- Annotation processors have a separate path.

Rules must analyze according to the specific goal: source compilation, tests, runtime behavior, or packaged artifact.

### 17.3. Checking Dependency Mediation

Maven and Gradle use resolution rules to choose versions when multiple dependencies request different versions. Inspect actual resolved results rather than reading individual declarations in POM/build scripts.

### 17.4. Do Not Manually Add All JARs to Classpath

Adding every JAR found in a `libs` directory can create duplicate classes and unintended non-deterministic resolution. Use the classpath resolved by the build tool and record it accurately.

## 18. When Source and Bytecode Cannot Map One-to-One

Certain transformations make exact location mapping inherently imprecise:

- Lambdas compiled into synthetic methods or `invokedynamic`.
- Inner/anonymous classes having separate class files.
- Bridge methods generated for generic/covariant overrides.
- Switch expressions, string concatenation, or pattern matching lowered to bytecode.
- Compiler generating synthetic accessors or helpers.
- Aspect weaving or instrumentation injecting instructions.
- Compiler optimizations altering internal structure while preserving semantics.

### 18.1. Synthetic and Bridge Methods

The compiler can generate methods not written directly in source to implement generic bridging or access semantics. An analyzer might report on a synthetic method; the developer must trace back to the relevant declaration/override.

Inspect method flags/metadata with `javap -v`. Do not assume every method visible in a class file has a same-named declaration in source.

### 18.2. Lambdas and Method References

Lambdas can be represented using `invokedynamic` and bootstrap metadata, not necessarily as anonymous classes as with older compilers. The analyzer must understand bytecode patterns matching the class version. If a report points to a synthetic method, locate the lambda expression in source via line tables and class metadata.

### 18.3. Switch and String Concatenation

Bytecode structures for `switch` or string concatenation can vary across Java/compiler versions. Analyzers relying on specific bytecode patterns may need updates to recognize new class files. Before editing source, verify tool support and class version.

## 19. Step-by-Step Diagnostic Workflow

When a finding does not match source, follow this order to avoid changing multiple variables at once.

### Step 1 — Record Initial State

Save:
- Finding ID, rule ID, path, line, message.
- Commit, branch, and working tree status.
- Tool/analyzer version and profile.
- Build command, JDK, module.
- Full report and analysis status.

Do not suppress or delete outputs before saving a copy.

### Step 2 — Identify Analyzer Type and Inputs

Answer:
- Source, bytecode, or mixed?
- Which input directories/JARs?
- Where does the classpath come from?
- Does the analyzer compile itself?
- Are there generated sources/obfuscation?

### Step 3 — Check the Right Source Root

- Does the path in the report point to the right module?
- Does a file with the same name exist in another source set?
- Is the IDE opening the file from the working tree or a dependency source attachment?
- Is the file generated or transformed?

### Step 4 — Check Class Output

- Locate the corresponding class file.
- Run `javap -c -l -p`.
- Inspect the line table, descriptors, and bytecode at the suspected location.
- Check class version and source metadata.
- Check whether the classpath has duplicate FQNs.

### Step 5 — Controlled Clean Build

- Run the declared build tool/JDK.
- Build the right modules and upstream dependencies.
- Confirm generated sources are regenerated.
- Confirm the output the analyzer reads is the freshly built output.
- Do not use caches/artifacts of unknown origin.

### Step 6 — Re-Run Analyzer on the Same Snapshot

Use the same:
- Source revision.
- Class artifacts.
- Dependency graph.
- Analyzer version.
- Rule profile.
- Analysis options.

If results change, compare input hashes and logs to find the cause.

### Step 7 — If the Finding Persists, Check Semantics

- Does the rule match the property under consideration?
- Are nullness contracts complete?
- Is exceptional CFG accounted for?
- Are source/sink models accurate?
- Did the call graph miss reflection/framework entry points?
- Is there a sanitizer/guard or alias the analyzer does not understand?
- Is the finding a may-path or definite-path?

### Step 8 — Conclude and Preserve Evidence

Choose one status:
- Stale artifact.
- Wrong classpath/version.
- Source mapping/debug metadata issue.
- Generated/obfuscated mapping issue.
- Analyzer limitation/unsupported bytecode.
- Rule/model false positive.
- Confirmed finding.
- Inconclusive/incomplete.

Only label as false positive or fixed when backed by evidence.

## 20. Reference Diagnostic Commands

Commands below are examples; adjust paths, modules, and tool versions to the project.

### 20.1. Checking JDK

```bash
java -version
javac -version
```

If Maven/Gradle uses a separate toolchain, results from `PATH` are insufficient; check build logs/toolchain configuration.

### 20.2. Checking Class Metadata and Line Table

```bash
javap -classpath target/classes -v -l com.example.Service
```

Look for `SourceFile`, `LineNumberTable`, `SourceDebugExtension`, `major version`, and method attributes.

### 20.3. Checking Method Bytecode

```bash
javap -classpath target/classes -c -p com.example.Service
```

Cross-check branches and invocations around where the analyzer reports.

### 20.4. Building a Maven Module with Dependencies

```bash
mvn -B -ntp -pl orders -am clean verify
```

Verify the project selector matches the reactor structure and active profile.

### 20.5. Viewing Dependency Tree

```bash
mvn -pl orders dependency:tree
```

Determine actual versions, conflicts, and transitive dependencies.

### 20.6. Gradle Dependency Insight

```bash
./gradlew :orders:dependencyInsight --dependency orders-api --configuration compileClasspath
```

Change configuration if the analyzer needs runtime/test classpath.

### 20.7. Checking Whether a JAR Contains a Class

```bash
jar tf libs/orders-api.jar
```

To check duplicate classes, compare multiple JARs and classpath resolution; listing one JAR alone does not prove it is the copy chosen by the JVM/analyzer.

## 21. Remediation Mistakes That Make Things Worse

| Rushed Fix | Risk | Better Approach |
| --- | --- | --- |
| Suppress finding because reported line is wrong | Hides a bug that may still be real | Verify bytecode and source mapping first |
| Rebuild only the edited class | Upstream dependencies stay stale | Build the right modules and dependency graph |
| Delete all cache directories | Destroys evidence, wastes time, affects other projects | Identify stale outputs and handle in scope |
| Upgrade JDK while keeping old analyzer | Parser may not support new class version | Check compatibility matrix/versions |
| Add all JARs to classpath | Creates duplicate classes and different resolution | Use build-tool resolved classpath |
| Open decompiler and fix per output | Decompiler does not reconstruct original source | Use source revision and bytecode as evidence |
| Exclude all generated code | May miss generator/input bugs | Identify generator, scope, and risk |
| Run analyzer on post-obfuscation artifact without mapping | Names/locations no longer match source | Use pre-transform artifact or exact release mapping |
| Treat clean build as always complete proof | Caches/custom outputs can still drift | Verify actual outputs and hashes |
| Conclude FP when line number is missing | Missing metadata does not invalidate finding | Verify path/bytecode and mark location uncertain |

## 22. Evidence to Retain to Prevent Recurrence

A good investigation report should record:

```text
INCIDENT_OR_FINDING_ID:
REPOSITORY_AND_MODULE:
SOURCE_REVISION:
WORKING_TREE_STATE:
SOURCE_FILE_AND_HASH:
BUILD_COMMAND_AND_PROFILE:
JDK_AND_COMPILER_VERSION:
LANGUAGE_AND_RELEASE_LEVEL:
ANALYZER_NAME_AND_VERSION:
RULE_PROFILE:
ANALYZER_INPUT_MODE:
CLASS_OUTPUT_OR_JAR:
CLASS_HASH_AND_MAJOR_VERSION:
DEBUG_ATTRIBUTES_PRESENT:
CLASSPATH_OR_DEPENDENCY_REPORT:
GENERATED_SOURCE_OR_TRANSFORM:
FINDING_BEFORE:
FINDING_AFTER_CLEAN_BUILD:
ROOT_CAUSE:
REMEDIATION:
REGRESSION_CHECK:
LIMITATIONS:
OWNER:
```

Do not guess hashes or revisions. If an artifact cannot be saved, document which evidence is missing and why.

### 22.1. Artifact Provenance

If possible, attach build metadata to artifacts:
- Commit/revision.
- Build ID.
- JDK/compiler.
- Build profile.
- Toolchain version.
- Dependency lock/resolution record.
- Build timestamp and artifact checksum.

A manifest/provenance record helps identify which build produced a class file. Do not put secrets or sensitive data in public artifact metadata.

### 22.2. Saving Reports and Input Snapshots

When needing to reproduce a difficult finding:
- Save the raw report.
- Save analyzer config/rule profile.
- Save corresponding class artifacts or JARs per retention policy.
- Save source revision.
- Save dependency graph and build logs.
- Record tool versions.

This lets another team reproduce without guessing old sources/classpaths.

## 23. Practice Exercises with Solutions

### Exercise 1 — Source Has Null Guard Yet Analyzer Still Reports

Current source has `if value == null return ...`, yet the bytecode report shows a path to `String.length()` without the guard branch.

**Prompt:** List the first three checks.

**Suggested Answer:** Identify which class the analyzer reads; run `javap -c -l` on the right module's output; check class timestamp/hash/revision and clean rebuild. If bytecode after clean build has the guard and the finding persists, inspect dataflow/models.

### Exercise 2 — Finding Points to Wrong Line After Adding Comments

A developer adds 20 lines of comments at the top of a file. The bytecode finding still points to the old line.

**Prompt:** What could be the cause?

**Suggested Answer:** The class file was not recompiled from the new source, so `LineNumberTable` still holds old line numbers. Rebuild the right module and confirm mapping; do not suppress the rule just because the line shifted.

### Exercise 3 — Reported Method Does Not Exist in Source

The report mentions a `getCode()` method, yet current source does not declare it.

**Prompt:** List possibilities.

**Suggested Answer:** Method generated by Lombok/annotation processor, stale class file, bridge/synthetic method, wrong-version source attachment, or analyzer reading another dependency JAR. Check `javap -p -v`, generated sources, classpath, and artifact provenance.

### Exercise 4 — Local Passes, CI Fails with Unsupported Class Version

Local compiles with JDK 17, CI compiles with JDK 21; the analyzer on CI cannot read the classes.

**Prompt:** Remediation direction.

**Suggested Answer:** Verify class major version and analyzer support. Upgrade the analyzer or align toolchain/target to match runtime requirements. Do not modify source code to dodge parser errors.

### Exercise 5 — Finding Appears After Deleting Old Class

A source class was deleted, yet the analyzer still reports a finding in the corresponding class.

**Prompt:** Where to investigate?

**Suggested Answer:** Check output directory for stale `.class` files, custom copy tasks, build cache, and classpath. Clean output within scope, rebuild, list class inventory, and confirm the analyzer reads fresh artifacts.

### Exercise 6 — Dependency Tree Is Right Yet Analyzer Resolves Wrong API

Maven dependency tree shows the new version, yet the finding cites a method that only existed in the old version.

**Prompt:** Why is the dependency tree insufficient?

**Suggested Answer:** The analyzer may use a separate classpath, IDE model, local output, or another JAR. Check plugin debug logs, classpath arguments, duplicate FQNs, and resolution order.

### Exercise 7 — No Line Number Table

`javap -l` does not display `LineNumberTable`.

**Prompt:** What to conclude and do next?

**Suggested Answer:** The class may have been compiled without line debug info. The finding may still be valid while the location is undetermined. Check compiler debug flags, build config, and need to rebuild with line info; do not treat missing lines as a false positive.

### Exercise 8 — Lombok Getter Flagged

The bytecode analyzer flags a getter absent from source.

**Prompt:** What needs verification?

**Suggested Answer:** Identify Lombok and annotation processor versions, delombok/generated output if applicable, `javap` on the class, and source mapping. Fix source annotations/config rather than editing generated classes directly.

### Exercise 9 — Finding on Obfuscated Class

A class in the artifact has a short name like `a.b.c`, whereas source is `OrderService`.

**Prompt:** What file is needed for mapping?

**Suggested Answer:** The mapping file matching that exact artifact/release and a tool supporting that format. Verify hash/version; a mapping from another build is unreliable.

### Exercise 10 — Clean Build Differs from Incremental Build

On the same commit, incremental build has 12 findings, clean build has 7.

**Prompt:** What is a reasonable initial conclusion?

**Suggested Answer:** Signs of out-of-sync outputs/caches/task inputs. Compare class inventories/hashes, generated sources, compiler args, and analyzer inputs; do not yet conclude the other 5 findings are false positives.

### Exercise 11 — Finding at Right Line Yet Wrong Conclusion?

The analyzer points right at `input.trim()`, while source has a null guard on a parent object.

**Prompt:** Why might the guard be insufficient?

**Suggested Answer:** The guard only proves the parent object is non-null. `name()` can return null; check return contract and dataflow of the return value. A right location does not automatically mean the finding is wrong.

### Exercise 12 — Analyzer Runs on Post-Instrumentation Classes

The report cites instructions not present in source.

**Prompt:** What analysis target must be determined before fixing anything?

**Suggested Answer:** Whether the analyzer is reading pre- or post-instrumentation/weaving classes. If checking team-written code, analyze pre-transform classes; if checking the final artifact, keep post-transform while needing mappings and understanding synthetic instructions.

### Exercise 13 — Two JARs Containing Same FQN Class

The classpath has two versions of `Order.class`.

**Prompt:** Why can this cause unstable results?

**Suggested Answer:** Compiler, analyzer, and runtime may resolve different copies depending on classpath/module loader order. Identify which dependency is selected and eliminate version conflicts/duplicates per build policy.

### Exercise 14 — Should a Finding Be Suppressed When Line Mapping Is Uncertain?

**Prompt:** Provide a workflow.

**Suggested Answer:** Save the finding; identify source/bytecode inputs; check line metadata and classpath; reproduce with a clean build; evaluate the semantic path; only suppress if there is evidence of a false positive or clear exception policy. If data is insufficient, mark inconclusive.

## 24. Source/Bytecode Mismatch Diagnostic Checklist

- [ ] Record finding ID, rule, path, line, commit, and tool version.
- [ ] Determine whether the analyzer reads source, bytecode, or both.
- [ ] Identify exact source root and class output/JAR.
- [ ] Confirm source and bytecode belong to the same revision/build.
- [ ] Check working tree and generated inputs.
- [ ] Run `javap -c -l -p` to inspect instructions and line table.
- [ ] Run `javap -v` to inspect source/debug attributes and class major version.
- [ ] Determine the classpath the analyzer actually uses.
- [ ] Check duplicate FQNs and dependency version conflicts.
- [ ] Check Java/JDK/compiler/toolchain and release level.
- [ ] Check annotation processors, Lombok, and generated sources.
- [ ] Check obfuscation, shading, instrumentation, and mapping files.
- [ ] Compare incremental build against controlled clean build.
- [ ] Confirm the scanner completed without dropping modules/classes.
- [ ] Separate line mapping issues from semantic/dataflow issues.
- [ ] Do not suppress before having evidence.
- [ ] Save report, artifact hash, config, and dependency evidence.
- [ ] Re-run the analyzer on the same snapshot after fixing the root cause.

## 25. Summary

1. **A finding not matching source can result from source/class revision mismatch**, not necessarily a wrong analysis rule.
2. **Source analyzers and bytecode analyzers view different representations.** Some tools combine both, requiring source, classes, and classpath to stay synchronized.
3. **LineNumberTable only maps bytecode offsets to line numbers**, not a one-to-one map for individual expressions. Missing debug info reduces location precision without invalidating findings.
4. **Stale classes, incremental outputs, generated sources, and duplicate-version classpaths** can produce conclusions based on a different program than the open source.
5. **Java/JDK/compiler versions must be compatible with the analyzer.** Check class major versions and actual toolchains, not just versions on `PATH`.
6. **Obfuscation, shading, and instrumentation** can alter names, structure, and locations; exact release artifacts/mappings are required.
7. **`javap` is a key tool for verifying actual classes**: bytecode, descriptors, line tables, source metadata, and class versions.
8. **Clean build is a useful isolation step yet not sole proof.** Confirm exact outputs and dependencies read by the analyzer.
9. **Separate wrong locations from wrong semantics.** Once mapping is right, still verify CFG, dataflow, nullness contracts, source/sink models, and analyzer limits.
10. **Only conclude false positive with evidence.** If source/classpath or analysis is incomplete, mark incomplete/inconclusive and reproduce before suppressing.

When a finding points to a mismatched line or describes a method that no longer exists, ask: **“Which exact source, class files, and dependencies is the analyzer reading; from which revision and toolchain were they created; and via what metadata are locations mapped?”**. Establishing that input chain is the most important step to resolving wrong conclusions without accidentally hiding a real bug.
