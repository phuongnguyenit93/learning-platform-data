# Configuring Annotation Processors and Static Analysis Plugins

In Java builds, annotation processors and code analysis plugins serve two distinct purposes. Annotation processors run during compilation to read annotations, inspect the type model, or generate additional source code. Code analysis plugins inspect source code or bytecode to detect style, structural, potential bug, and code quality issues.

With Java 21, you should explicitly configure annotation processors instead of relying on the compiler automatically discovering processors on the classpath. JDK 21 still enables implicit discovery and emits a warning note; starting in JDK 23, this mechanism is disabled by default for security reasons. Explicit processor declarations keep builds stable across JDKs and control what code is allowed to execute in CI environments.

## 1. Distinguishing Annotation Processors and Static Analysis Plugins

| Component | When it runs | Input | Output |
|---|---|---|---|
| Annotation processor | During compile or test-compile | Annotations, element model, source/type information | Generated sources, resources, or metadata; may report compile errors |
| Checkstyle | Usually before or during verify/check | Java source | Formatting and coding style rule violations |
| PMD | During verify/check | Java source and type info if configured | Code rule violations, complexity, structural issues, and duplicate code via CPD |
| SpotBugs | After compile | `.class` bytecode | Bug pattern, API misuse, concurrency, and certain security warnings |
| Error Prone | During compile | Java source and compiler model | Diagnostics for bugs or dangerous code patterns |

Common annotation processor examples:

- MapStruct generates mapper implementations from interfaces annotated with `@Mapper`.
- Hibernate Processor generates the JPA metamodel from entities.
- Lombok hooks into compilation to provide members generated from annotations.

Static analysis examples:

- Checkstyle checks naming conventions, imports, formatting, and source structure.
- PMD detects complex code, redundant branches, API misuse patterns, and duplicate code via CPD.
- SpotBugs analyzes bytecode to find bug patterns that ordinary syntax checks miss.

Do not place an annotation processor on the runtime classpath simply because the compiler needs it. A processor is a program executed at build time; application dependencies and compiler dependencies should be declared in their proper scopes.

## 2. Annotation Processing Changes to Know When Using JDK 21

In JDK 21, `javac` still automatically searches for processors on the classpath unless annotation processing is disabled. When it detects a processor running via this implicit mechanism, the compiler prints a note warning that default behavior may change in a future JDK release.

Related options:

| Option | Meaning |
|---|---|
| `-processor A,B` | Specifies the processor names to run, bypassing default discovery |
| `--processor-path` | Specifies the classpath used to locate processors |
| `--processor-module-path` | Specifies the module path used to locate modular processors |
| `-proc:full` | Runs annotation processing and then proceeds with compilation |
| `-proc:only` | Runs annotation processing only, without compiling sources |
| `-proc:none` | Disables annotation processing |
| `-Akey=value` | Passes a custom option to a processor |

Starting in JDK 23, `javac` does not automatically discover and run annotation processors unless the build explicitly requests it. For builds to continue generating code, you must specify processors, the processor path/module path, or enable processing with `-proc:full`/`-proc:only`.

Therefore, when building with Java 21 while potentially running on newer JDKs, explicitly declare specific processors and the processor path. Use `-proc:full` only when you intentionally want to allow discovering all processors on the classpath. That approach can execute hidden processors pulled in via transitive dependencies, so it is not a safe default.

If a module does not use annotation processors, disable processing with `-proc:none`. This prevents accidentally running a processor simply because a dependency brings a service provider file onto the classpath.

## 3. Configuring Annotation Processors Directly with `javac`

Example using MapStruct: the annotation API is on the compile classpath, while the processor is placed separately on the processor path:

~~~shell
javac --release 21 \
  -classpath mapstruct-1.6.3.jar \
  --processor-path mapstruct-processor-1.6.3.jar \
  -processor org.mapstruct.ap.MappingProcessor \
  -Amapstruct.defaultComponentModel=spring \
  -s target/generated-sources \
  -d target/classes \
  src/main/java/com/example/OrderMapper.java
~~~

Key parts:

- `--release 21` selects Java 21 language rules, Java SE APIs, and bytecode.
- `-classpath` provides the annotation API and dependencies required by the source.
- `--processor-path` provides the processor along with its runtime dependencies.
- `-processor` specifies which processors are permitted to run.
- `-A...` passes MapStruct-specific options.
- `-s` selects the directory where generated sources are written.
- `-d` selects the class output directory.

If a processor is packaged as a module, use `--processor-module-path` matching its module structure. Do not place the same processor on multiple paths simultaneously without a clear reason.

Note: annotation processors execute in the JVM running the compiler, not in the API environment selected by `--release` for the sources. Therefore, `--release 21` does not make a processor compiled with a newer JDK automatically run on JDK 21. Verify the bytecode version and minimum JDK requirements of the processor and its dependencies.

When compiler diagnostics are needed, you can add:

~~~shell
javac -XprintRounds -XprintProcessorInfo ...
~~~

These two options let you observe annotation processing rounds and which processors are invoked. They are useful when generated code fails to appear, a processor does not recognize annotations, or multiple processors interact.

## 4. Configuring Maven 3 with Maven Compiler Plugin 3.x

With Maven 3 and Maven Compiler Plugin 3.x, use `annotationProcessorPaths` to restrict which processors are discovered. The following example uses MapStruct:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.mapstruct</groupId>
        <artifactId>mapstruct</artifactId>
        <version>1.6.3</version>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
            <configuration>
                <release>21</release>
                <annotationProcessorPaths>
                    <path>
                        <groupId>org.mapstruct</groupId>
                        <artifactId>mapstruct-processor</artifactId>
                        <version>1.6.3</version>
                    </path>
                </annotationProcessorPaths>
                <compilerArgs>
                    <arg>-Amapstruct.defaultComponentModel=spring</arg>
                </compilerArgs>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

`mapstruct` is the API referenced by application source code; `mapstruct-processor` runs only during compilation. The Compiler Plugin only discovers processors within `annotationProcessorPaths`, so other runtime dependencies cannot inadvertently act as processors.

If you want to specify the processor class even more explicitly, you can configure `annotationProcessors`:

~~~xml
<annotationProcessors>
    <annotationProcessor>org.mapstruct.ap.MappingProcessor</annotationProcessor>
</annotationProcessors>
~~~

Add this section only when you know the exact processor name and want to lock down the list of invoked processors. When using multiple processors, list all corresponding names.

With Maven Compiler Plugin 3.x, `annotationProcessorPaths` is supported starting from version 3.5. Use a plugin version that supports JDK 21 and handles the `proc` options properly. Avoid relying on default classpath scanning just to suppress the JDK 21 note.

## 5. Maven 4 and Maven Compiler Plugin 4.x

Maven Compiler Plugin 4.x moves to declaring processors as dependencies with dedicated types. This separates processors from application dependencies and lets you choose classpath or module path:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.mapstruct</groupId>
        <artifactId>mapstruct</artifactId>
        <version>1.6.3</version>
    </dependency>

    <dependency>
        <groupId>org.mapstruct</groupId>
        <artifactId>mapstruct-processor</artifactId>
        <version>1.6.3</version>
        <type>classpath-processor</type>
    </dependency>
</dependencies>
~~~

Supported types:

- `processor`: the plugin infers whether to place the processor on the classpath or module path.
- `classpath-processor`: places the processor on the classpath.
- `modular-processor`: places the processor on the module path.

Once you know whether a processor is designed for the classpath or module path, declaring the explicit type makes the build predictable. In Maven Compiler Plugin 4.x, the 3.x `annotationProcessorPaths` configuration is deprecated in favor of the new dependency types. Do not mix both declaration styles unnecessarily.

## 6. Configuring Processors in Gradle

Gradle provides a dedicated configuration named `annotationProcessor`. Processors placed in this configuration go onto the Java compile task's processor path and do not automatically become application runtime dependencies.

Example with Gradle Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation 'org.mapstruct:mapstruct:1.6.3'
    annotationProcessor 'org.mapstruct:mapstruct-processor:1.6.3'

    // Declare only if test sources also use annotations requiring the processor.
    testAnnotationProcessor 'org.mapstruct:mapstruct-processor:1.6.3'
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
    options.compilerArgs += [
        '-Amapstruct.defaultComponentModel=spring'
    ]
}
~~~

With processors like Lombok, the annotation API is normally needed at compile time while the processor also needs to run during compilation:

~~~groovy
dependencies {
    compileOnly 'org.projectlombok:lombok:1.18.42'
    annotationProcessor 'org.projectlombok:lombok:1.18.42'

    testCompileOnly 'org.projectlombok:lombok:1.18.42'
    testAnnotationProcessor 'org.projectlombok:lombok:1.18.42'
}
~~~

Choose a processor version with declared JDK 21 support. The Lombok example only illustrates scope separation; concrete versions should be centrally managed and updated according to the library's compatibility matrix.

Gradle provides separate configurations for each source set. `annotationProcessor` serves main sources; `testAnnotationProcessor` serves test sources. If a processor is only used in tests, there is no need to add it to main compilation's processor path.

## 7. Annotation Processing and Incremental Builds

Annotation processors can affect incremental compilation speed. Gradle supports incremental annotation processing for processors that declare their processing kind metadata in:

`META-INF/gradle/incremental.annotation.processors`

Example metadata for an isolating processor:

~~~text
com.example.processor.MapperProcessor,isolating
~~~

The processor name must be the exact fully qualified class name of the implementation. A processor that generates output from multiple input types may need to declare `aggregating`. If a processor falls into neither category or does not publish metadata, let Gradle treat it as non-incremental.

Primary categories:

| Processor kind | Meaning | Behavior example |
|---|---|---|
| Isolating | Output is generated from a single specific input | Generating one mapper implementation from one mapper interface |
| Aggregating | Output depends on multiple inputs | Generating a registry or aggregate index from multiple annotated types |
| Non-incremental (undeclared) | Gradle cannot determine safe output scope | May force full recompilation |

Only mark a processor as `isolating` or `aggregating` if its implementation strictly obeys that contract. Incorrect declarations can cause the build cache or incremental compilation to retain stale outputs.

When builds become unusually slow, run Gradle with `--info` to see which processor is breaking incremental compilation. Consult the processor's documentation before authoring metadata yourself for a third-party library.

With Maven, the compiler plugin manages the generated sources directory, defaulting typically to `target/generated-sources/annotations`. Do not manually add the same directory as a source root multiple times if the plugin already registers it. Generated sources should generally not be committed to the repository unless the project has a dedicated reproducible generation policy.

## 8. Managing Processor Options and Output

Each processor may define custom options, typically passed via `-Akey=value`. Manage options alongside the processor version so developers, local builds, and CI produce identical output.

Example:

~~~xml
<compilerArgs>
    <arg>-Amapstruct.defaultComponentModel=spring</arg>
    <arg>-Amapstruct.suppressGeneratorTimestamp=true</arg>
</compilerArgs>
~~~

Principles:

- Put options in shared build files rather than requiring developers to pass them manually.
- Never place secrets, tokens, or credentials in compiler options because build logs may display them.
- Put generated source output in a build directory cleaned by `clean`.
- Ensure generated code is compiled in the same build and recognized by IDEs.
- When a processor creates resources, verify the resources are packaged into the right artifact.
- Never allow two processors to generate the same filename or the same type.

If a processor fails to run, check in order: whether the dependency resolves, whether the processor path is right, whether the processor supports the annotation, whether options are valid, and whether the compiler reports errors during processing rounds.

## 9. What Do Static Analysis Plugins Check?

Code analysis tools have different scopes:

| Tool | Scope | When to use |
|---|---|---|
| Checkstyle | Source and style rules | Standardizing formatting, naming, imports, headers, and structure |
| PMD | Source, design, and code smell rules | Detecting complex logic, dead code, pattern errors, and duplicate code via CPD |
| SpotBugs | Post-compile bytecode | Finding bug patterns, nullness issues, concurrency bugs, and API misuse |
| Error Prone | Compile-time source analysis | Catching Java bugs directly in compiler diagnostics |

Do not enable all rules at strict enforcement in one shot if the repository already has significant legacy violations. Agree on a ruleset, run a baseline report, address debt incrementally, and enforce CI thresholds on new violations or severe bug categories.

## 10. Configuring Checkstyle, PMD, and SpotBugs in Maven

The following example binds checks to the `verify` phase. CI must run `mvn verify` or a later lifecycle phase for these goals to execute:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-checkstyle-plugin</artifactId>
            <version>3.6.0</version>
            <configuration>
                <configLocation>config/checkstyle/checkstyle.xml</configLocation>
                <encoding>UTF-8</encoding>
                <consoleOutput>true</consoleOutput>
                <failOnViolation>true</failOnViolation>
            </configuration>
            <executions>
                <execution>
                    <id>checkstyle-verify</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>check</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-pmd-plugin</artifactId>
            <version>3.28.0</version>
            <configuration>
                <rulesets>
                    <ruleset>config/pmd/ruleset.xml</ruleset>
                </rulesets>
                <failOnViolation>true</failOnViolation>
            </configuration>
            <executions>
                <execution>
                    <id>pmd-verify</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>check</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>com.github.spotbugs</groupId>
            <artifactId>spotbugs-maven-plugin</artifactId>
            <version>4.10.5.0</version>
            <configuration>
                <effort>Max</effort>
                <threshold>Medium</threshold>
            </configuration>
            <executions>
                <execution>
                    <id>spotbugs-verify</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>check</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

The versions in the example are documented illustrative versions. Pin plugin versions according to your organization's dependency policy and update in a controlled manner. `checkstyle.xml` and `ruleset.xml` are project-managed files; review changes to rulesets just like code reviews.

Role of the goals:

- `checkstyle:check` reports violations and can fail the build.
- `pmd:check` runs PMD and fails the build when violation thresholds are exceeded.
- `spotbugs:check` runs bytecode analysis and fails the build when configured bug patterns are found.

Placing plugins only in `<reporting>` makes Maven generate site reports without adding the goals as build gates. To make CI fail on findings, configure `<executions>` in `<build>` as shown.

## 11. Configuring Static Analysis Plugins in Gradle

Gradle provides built-in Checkstyle and PMD plugins. SpotBugs is added via a third-party plugin:

~~~groovy
plugins {
    id 'java'
    id 'checkstyle'
    id 'pmd'
    id 'com.github.spotbugs' version '6.5.13'
}

checkstyle {
    toolVersion = '10.24.0'
    configFile = file('config/checkstyle/checkstyle.xml')
    maxWarnings = 0
}

pmd {
    toolVersion = '7.24.0'
    ruleSetFiles = files('config/pmd/ruleset.xml')
    consoleOutput = true
}

spotbugs {
    toolVersion = '4.10.5'
}
~~~

Checkstyle and PMD tasks are wired into the `check` task; the SpotBugs Gradle plugin also creates per-source-set tasks and wires them into `check`. Run:

~~~shell
./gradlew --no-daemon clean check
~~~

For reproducible builds, keep plugin versions, tool versions, and rulesets in source control. Check the compatibility matrix across Gradle wrapper, plugins, and the JDK running Gradle; `options.release = 21` for Java compilation does not guarantee every external plugin supports the Gradle runtime.

## 12. Separating Generated Sources from Developer-Written Sources

Generated code generally does not need to satisfy every style rule written for human-authored code. Without exclusions, Checkstyle or PMD may flood reports with violations in auto-generated files, making reports hard to use.

A practical policy:

- Distinguish `src/main/java`, `src/test/java`, and generated source directories.
- Run Checkstyle on developer-maintained sources; exclude generated sources if rulesets do not apply to generated code.
- Explicitly decide whether PMD analyzes generated sources, based on whether that code is packaged and maintained like production code.
- SpotBugs analyzes compiled bytecode; consider excluding generated packages only after confirming false positives and documenting the rationale.
- Never exclude entire packages or modules merely to make the build green.

If generated code contains a bug or API misuse, fix the template, annotation, or processor producing it. Editing generated files directly will usually be overwritten on the next compile.

## 13. Designing Phased CI Gates

An effective pipeline can be broken into stages:

1. **Resolve and compile:** use pinned JDK/toolchain, run declared annotation processors, compile with `--release 21`.
2. **Unit and integration tests:** confirm generated code is present; test sources also run processors if needed.
3. **Source analysis:** run Checkstyle and PMD on selected sources.
4. **Bytecode analysis:** run SpotBugs after compilation.
5. **Report and gate:** archive reports as CI artifacts and fail the build according to agreed severity/thresholds.

Sample CI command:

~~~shell
mvn -B clean verify
~~~

Or:

~~~shell
./gradlew --no-daemon clean check
~~~

If the repository has preexisting technical debt, record a baseline before turning on strict gates. You can start with non-failing reporting, then fail on high-priority errors or new violations. Once a stable baseline is established, do not silently raise the allowed error count; every exception needs an owner, justification, and expiration date.

## 14. Build Security and Reproducibility

Annotation processors are code executing inside the build process. Processors can read sources, access files, and inspect environment data accessible to the CI account. Therefore:

- Declare only processors that are genuinely required.
- Pin versions and verify dependency provenance.
- Avoid allowing implicit processor discovery across the entire compile classpath.
- Never grant production credentials to build jobs executing processors.
- Use dependency verification/checksums and lockfiles where supported by the build system.
- Isolate build caches across branches or environments when policy requires it.
- Keep generated sources and analysis reports in reproducible build directories.

Static analysis plugins are also executable dependencies. Plugin and engine versions must be reviewed, pinned, and updated like any other dependency.

## 15. Common Mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| JDK 21 prints a note about implicit annotation processing | Processors are discovered from compile classpath without explicit config | Declare `annotationProcessorPaths`, `--processor-path`, or processor names |
| Build works on JDK 21 but loses generated sources on newer JDKs | JDK 23+ disables implicit processor discovery | Declare processors explicitly; do not rely on old defaults |
| Processor does not find annotations | Missing processor path or API dependency | Separate API dependency from processor dependency; check the right source set |
| Processor runs but generates no code | Mismatched annotations, wrong options, or processor error | Use `-XprintRounds`, `-XprintProcessorInfo`, and check compiler output |
| Test compile misses generated classes | Processor configured only for main source set | Add test processor configuration if test sources use annotations |
| Gradle build is not incremental | Processor lacks incremental metadata or declares invalid metadata | Check processor documentation and `--info` logs |
| CI reports numerous errors from generated sources | Static analysis is scanning auto-generated output | Configure include/exclude per source set while keeping checks on real sources |
| Build passes locally but fails in CI | Different plugin/tool versions, JDKs, or rulesets | Pin JDK, wrapper, plugins, engines, and configurations |

## 16. Configuration Checklist

- [ ] Identify which processors are truly required for main and test sources.
- [ ] Separate annotation APIs from processor artifacts and runtime dependencies.
- [ ] Explicitly declare processor path/module path or processor names.
- [ ] Do not rely on implicit classpath scanning when builds may run on JDK 23+.
- [ ] Use `-proc:none` for modules not needing annotation processing.
- [ ] Use `-Akey=value` to manage processor options centrally.
- [ ] Choose generated source output directories managed by the build tool.
- [ ] Verify incremental metadata if using Gradle.
- [ ] Pin Maven/Gradle plugins, analyzer engines, and rulesets.
- [ ] Separate Checkstyle, PMD, and SpotBugs by analysis purpose.
- [ ] Exclude generated sources from inapplicable rules without hiding bugs in production code.
- [ ] Run `mvn verify` or `gradle check` in CI to enforce build gates.
- [ ] Archive reports, track baselines, and manage exceptions with owners.
- [ ] Never grant unnecessary permissions or production secrets to build processors/plugins.

Good configuration ensures the compiler runs only project-approved annotation processors, while static analysis plugins establish repeatable quality gates across developer machines and CI. With Java 21, declare processors explicitly up front to avoid relying on implicit discovery that changed in JDK 23, and pin plugins, tool versions, and rulesets so builds maintain identical behavior across upgrades.

## References

- [Oracle JDK 21 Release Notes — Implicit Annotation Processing](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html)
- [Oracle Java SE 21 — javac Command and Annotation Processing](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html)
- [Oracle JDK 23 Release Notes — Annotation Processing Disabled by Default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)
- [Apache Maven Compiler Plugin 3.14.1 — Annotation Processor Paths](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.14.1/compile-mojo.html)
- [Apache Maven Compiler Plugin 4.x — Annotation Processors](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html)
- [Gradle Java Plugin — Annotation Processor Configuration](https://docs.gradle.org/current/userguide/java_plugin.html)
- [Gradle Checkstyle Plugin](https://docs.gradle.org/current/userguide/checkstyle_plugin.html)
- [Gradle PMD Plugin](https://docs.gradle.org/current/userguide/pmd_plugin.html)
- [SpotBugs Maven Plugin](https://spotbugs.github.io/spotbugs-maven-plugin/usage.html)
- [SpotBugs Gradle Plugin](https://spotbugs.readthedocs.io/en/stable/gradle.html)
- [Apache Maven Checkstyle Plugin](https://maven.apache.org/plugins/maven-checkstyle-plugin/usage.html)
- [Apache Maven PMD Plugin](https://maven.apache.org/plugins/maven-pmd-plugin/usage.html)
