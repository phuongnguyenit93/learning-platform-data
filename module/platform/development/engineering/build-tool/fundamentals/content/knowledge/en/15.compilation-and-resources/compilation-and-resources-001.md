# Configuring Source Sets and Resources to Process

A Java project typically has multiple types of inputs: main Java code, test code, configuration files, templates, images, sample data, and automatically generated source code. The build tool needs to know where each file type resides, which part of the project it belongs to, and how it must be processed.

Gradle and Maven provide default directory conventions to automatically recognize source code and resources. When a project follows the convention, you usually do not need to configure paths. When the structure differs from the default, has additional test suites, has resources requiring filtering, or has automatically generated code, explicitly declare the source roots and resource roots in the build configuration.

## 1. Distinguishing Source Code and Resources

**Source code** is input processed by the compiler to produce bytecode. In a Java project, these are typically `.java` files. The compiler checks syntax, data types, and class references, and generates `.class` files.

**Resources** are files that are not compiled into Java bytecode but need to be present when the application or tests run. For example:

- Configuration files such as `.properties`, `.yml`, `.yaml`, and `.xml`.
- HTML, email, or report templates.
- Images, fonts, icons, and static files.
- Sample JSON, CSV, XML, or SQL data used in tests.
- Schemas, mapping files, or metadata that the application reads at runtime.

Typically, the build tool copies resources to the corresponding output so that they are present on the classpath. When packaging a JAR, main code resources are placed into the archive at a path relative to the resource root.

For example:

```text
src/main/resources/
└── config/
    └── application.yml
```

After processing, the file typically resides in the output at:

```text
build/resources/main/config/application.yml
```

and inside the JAR at the path:

```text
config/application.yml
```

When reading from the classpath, the application typically requests `config/application.yml`, not the physical path `src/main/resources/config/application.yml`.

## 2. Default Java Source Set Structure

Both the Gradle Java plugin and Maven follow a common Java directory convention:

```text
my-project/
├── build.gradle                 # or build.gradle.kts
├── settings.gradle              # or settings.gradle.kts
└── src/
    ├── main/
    │   ├── java/                # Main Java code
    │   │   └── com/example/app/
    │   │       └── Application.java
    │   └── resources/            # Main resources
    │       └── application.yml
    └── test/
        ├── java/                # Test Java code
        │   └── com/example/app/
        │       └── ApplicationTest.java
        └── resources/            # Test resources
            └── test-data.json
```

| Source set | Java source root | Resource root | Purpose |
|---|---|---|---|
| `main` | `src/main/java` | `src/main/resources` | Code and resources that make up the main artifact. |
| `test` | `src/test/java` | `src/test/resources` | Code and resources used for testing. |

A source set is a logical group consisting of source code, resources, classpath, and outputs. It is not just a directory name. The Java plugin creates the `main` and `test` source sets by default; each source set has corresponding tasks and configurations.

Code in `src/test/java` is compiled separately and used when running tests. Resources in `src/test/resources` are present on the test runtime classpath and do not automatically become production resources in the main JAR.

### 2.1. Source Root and Java Packages

A source root is the starting directory of the package tree. For example:

```text
src/main/java/                 # Source root
└── com/
    └── example/
        └── order/
            └── OrderService.java
```

The `OrderService.java` file can declare:

```java
package com.example.order;

public class OrderService {
    public void createOrder() {
        // Order creation logic
    }
}
```

The `com/example/order` part corresponds to the `com.example.order` package. The `src/main/java` source root is not part of the package. If `src/main/java/com` is mistakenly declared as the source root, the package will be misaligned with the intended structure.

### 2.2. Default Output

With the Gradle Java plugin, outputs are typically placed in `build/`:

```text
build/
├── classes/java/
│   ├── main/             # Bytecode for main
│   └── test/             # Bytecode for test
├── resources/
│   ├── main/             # Resources for main
│   └── test/             # Resources for test
└── libs/
    └── my-project.jar
```

With Maven, default outputs typically reside in `target/`:

```text
target/
├── classes/              # Main bytecode and resources
├── test-classes/         # Test bytecode and resources
└── my-project-1.0.jar
```

Specific directory names may vary depending on plugins and configuration. Treat `build/` or `target/` as the place where the build tool manages results. Do not place human-maintained source code there because the `clean` task can delete all outputs.

## 3. Gradle: Configuring Source Sets and Source Directories

With the Gradle Java plugin, `sourceSets` is where source code groups are configured. Each source set has Java source directories, resource directories, a compile classpath, a runtime classpath, and outputs.

### 3.1. Adding a Source Directory to the Default Configuration

Suppose a project keeps `src/main/java` but has additional shared Java code in `src/shared/java`:

```groovy
plugins {
    id 'java'
}

sourceSets {
    main {
        java {
            srcDir 'src/shared/java'
        }
    }
}
```

`srcDir` appends a directory to the existing set of source directories. After configuration, Gradle compiles main code from both `src/main/java` and `src/shared/java`.

Multiple directories can be added:

```groovy
sourceSets {
    main {
        java {
            srcDirs = ['src/main/java', 'src/shared/java', 'generated/java']
        }
    }
}
```

Note: `srcDirs = [...]` replaces the current list of source roots. If you only want to add a directory while keeping the default convention, use `srcDir`.

### 3.2. Replacing the Default Source Directory

A legacy project might place main code in `legacy/java` and tests in `legacy/test`. It can be configured as:

```groovy
sourceSets {
    main {
        java {
            srcDirs = ['legacy/java']
        }
    }
    test {
        java {
            srcDirs = ['legacy/test']
        }
    }
}
```

When assigning `srcDirs`, the default directories are no longer in that source set's list unless explicitly added back. Verify that all code to be compiled is included in the new list.

### 3.3. Kotlin DSL

If the project uses `build.gradle.kts`, the corresponding syntax can be written as:

```kotlin
plugins {
    java
}

sourceSets {
    named("main") {
        java {
            srcDir("src/shared/java")
        }
    }
}
```

Or to replace the list of source roots:

```kotlin
sourceSets {
    named("main") {
        java {
            setSrcDirs(listOf("legacy/java", "generated/java"))
        }
    }
}
```

Groovy DSL and Kotlin DSL express the same source set model, though the syntax and API calls differ. Use the appropriate DSL of the current build script.

## 4. Gradle: Configuring Resource Directories

Resource directories are configured separately from Java source directories. Suppose a project needs to add `config/resources` to main code resources:

```groovy
sourceSets {
    main {
        resources {
            srcDir 'config/resources'
        }
    }
}
```

After configuration, Gradle processes resources from both `src/main/resources` and `config/resources`. The relative directory structure inside each resource root is preserved when copied to the output.

For example:

```text
config/resources/
└── templates/
    └── invoice.html
```

The resource can be placed in the output at:

```text
build/resources/main/templates/invoice.html
```

### 4.1. Replacing Resource Roots

If the project uses completely different resource directories:

```groovy
sourceSets {
    main {
        resources {
            srcDirs = ['legacy/config', 'legacy/templates']
        }
    }
    test {
        resources {
            srcDirs = ['legacy/test-data']
        }
    }
}
```

Replacing the resource roots of `main` does not alter the resource roots of `test`. The two source sets are configured independently.

### 4.2. Resources with the Same Path

If two resource roots contain files with the same relative path, such as both having `config/application.yml`, copying them into a single output can cause a conflict or duplicate entry. Decide which file is the authoritative source, restructure the directories, or configure an appropriate duplicate-handling strategy.

Do not rely on arbitrary copy order to decide which resource wins. For copy tasks, you can consider `duplicatesStrategy`, though an option such as `EXCLUDE` only skips duplicates according to task rules; it does not resolve the root cause of two different configuration sources producing the same path.

## 5. Selecting Files with Include and Exclude

Sometimes a source root contains more files than the task needs to process. Gradle allows filtering by pattern.

### 5.1. Filtering Java Sources

For example, including only Java files belonging to a specific area in the source set:

```groovy
sourceSets {
    main {
        java {
            include '**/*.java'
            exclude '**/experimental/**'
        }
    }
}
```

`include` and `exclude` use patterns relative to the source directory. If you exclude a directory containing classes referenced by the rest of the code, the compiler will report missing classes or symbols. Source filtering should reflect intentional module structure, not serve as a temporary workaround to hide compilation errors.

### 5.2. Filtering Resources for the processResources Task

The `processResources` task processes resources for the `main` source set. You can restrict which files are copied:

```groovy
tasks.named('processResources') {
    include '**/*.yml', '**/*.properties', '**/*.html'
    exclude '**/*.secret', '**/local-only/**'
}
```

This configuration affects the main resource processing task. If you need to filter test resources, configure `processTestResources` separately:

```groovy
tasks.named('processTestResources') {
    include '**/*.json', '**/*.xml', '**/*.properties'
}
```

Be careful with overly narrow includes: a required configuration file or schema may be omitted from the artifact without causing a compiler error, because resources are not checked by the Java compiler.

### 5.3. Renaming or Processing Resources

Copy tasks can rename files or apply processing to a specific group of files:

```groovy
tasks.named('processResources') {
    filesMatching('config/default.properties') {
        name = 'application.properties'
    }
}
```

When renaming, confirm the path the application uses to read the resource. If the Java code still looks for `config/default.properties` while the build renames the file to `application.properties`, the application will not find the file at the old path.

## 6. Resource Filtering and Property Substitution

Some projects need to replace placeholders in resources with build configuration values, such as the application version or environment name. Gradle supports `expand` for template files:

```groovy
version = '1.4.0'

tasks.named('processResources') {
    filesMatching('application-template.yml') {
        expand(
            appVersion: project.version,
            buildName: providers.gradleProperty('buildName').orElse('local').get()
        )
        name = 'application.yml'
    }
}
```

The input file can contain Groovy template placeholders:

```yaml
app:
  version: '${appVersion}'
  build: '${buildName}'
```

`expand` replaces placeholders with the provided values. Do not apply filtering indiscriminately to all resources. JavaScript, CSS, JSON, or framework template files may have their own `${...}` syntax; expanding them can accidentally substitute content or corrupt the file.

Do not put secrets such as passwords, tokens, or private keys into packaged resources. Environment values and credentials should generally be supplied at deployment time via a secret store or runtime environment rather than hardcoded into a JAR.

## 7. Tasks Created from Source Sets

The Java plugin creates tasks based on source sets. For the `main` and `test` source sets, common tasks include:

| Task | Role |
|---|---|
| `compileJava` | Compiles Java sources of `main`. |
| `processResources` | Processes resources of `main`. |
| `classes` | Prepares code and resource outputs of `main`. |
| `compileTestJava` | Compiles Java sources of `test`. |
| `processTestResources` | Processes resources of `test`. |
| `testClasses` | Prepares code and resource outputs of `test`. |
| `test` | Runs tests on the outputs and test runtime classpath. |
| `jar` | Packages outputs of `main` into a JAR. |

General relationships:

```text
classes
├── compileJava
└── processResources

testClasses
├── compileTestJava
└── processTestResources

test
└── testClasses

jar
└── classes
```

Test code is typically compiled with the `main` outputs and test dependencies on the compile classpath. When running tests, the test runtime classpath contains main outputs, test outputs, and required runtime dependencies. The actual task graph may also include other tasks added by plugins or additional configuration.

## 8. Configuring a Separate Source Set for Integration Tests

Unit tests and integration tests may require different directories, dependencies, and execution environments. In that case, a project can create an `integrationTest` source set.

Groovy DSL example:

```groovy
plugins {
    id 'java'
}

sourceSets {
    integrationTest {
        java.srcDir 'src/integrationTest/java'
        resources.srcDir 'src/integrationTest/resources'

        compileClasspath += sourceSets.main.output + configurations.testRuntimeClasspath
        runtimeClasspath += output + compileClasspath
    }
}

configurations {
    integrationTestImplementation.extendsFrom testImplementation
    integrationTestRuntimeOnly.extendsFrom testRuntimeOnly
}

tasks.register('integrationTest', Test) {
    description = 'Runs integration tests.'
    group = 'verification'
    testClassesDirs = sourceSets.integrationTest.output.classesDirs
    classpath = sourceSets.integrationTest.runtimeClasspath
    shouldRunAfter tasks.named('test')
}
```

The Java plugin creates basic configurations and tasks for the new source set. The configuration above adds main outputs and test dependencies to the integration test classpath, and creates a `Test`-type task to execute that source set's test classes.

If integration tests require a database, container, or external service, the task also needs appropriate environment setup and teardown. `shouldRunAfter` only orders tasks when both are scheduled; it does not automatically make `check` run integration tests. To include integration tests in `check`, you can declare:

```groovy
tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
```

Only wire integration tests into `check` if that is the intended build policy, as it can make everyday builds require more services and run slower.

## 9. Automatically Generated Source Code

Some projects generate Java sources from OpenAPI, Protocol Buffers, schemas, annotation processors, or internal tools. Generated code should be placed in an output directory managed by the build tool, for example:

```text
build/generated/sources/
```

Do not place generator output into `src/main/java` if it is regenerated on every build. The `src/` directory typically holds inputs tracked by Git; the `build/` directory holds reproducible outputs.

### 9.1. Registering a Generated Source Directory

General example:

```groovy
def generatedSourcesDir = layout.buildDirectory.dir('generated/sources/example/main')

tasks.register('generateExampleSources') {
    outputs.dir(generatedSourcesDir)

    doLast {
        def outputDir = generatedSourcesDir.get().asFile
        def packageDir = new File(outputDir, 'com/example/generated')
        packageDir.mkdirs()
        new File(packageDir, 'GeneratedInfo.java').text = '''
package com.example.generated;

public class GeneratedInfo {
    public static String value() { return "generated"; }
}
'''
    }
}

sourceSets {
    main {
        java.srcDir(generatedSourcesDir)
    }
}

tasks.named('compileJava') {
    dependsOn tasks.named('generateExampleSources')
}
```

This example illustrates the relationship between a generator and the compiler. In a real project, prefer a dedicated generator plugin or a task type with explicit input/output declarations so Gradle can accurately track incremental builds and caching.

The key point is that `compileJava` must run after sources are generated. Simply adding an output directory to a source set without declaring the proper task relationship may cause the compiler to run before the generator or miss required data dependencies.

### 9.2. Generated Resources

Generators can also produce resources such as JSON, YAML, or schemas. In that case, register the output directory into the corresponding source set's resource roots and wire the generator task before the resource processing task.

General example:

```groovy
def generatedResourcesDir = layout.buildDirectory.dir('generated/resources/main')

sourceSets {
    main {
        resources.srcDir(generatedResourcesDir)
    }
}
```

The resource-generating task must declare its output directory and be wired before `processResources`. If using a generator plugin, prefer the plugin's built-in API because it usually sets up task dependencies and output providers automatically.

## 10. Maven: Configuring Source and Resource Roots

Maven uses `pom.xml` to configure source directories and resource directories. The default paths are:

```text
src/main/java
src/main/resources
src/test/java
src/test/resources
```

### 10.1. Replacing Default Source Directories

If a legacy project uses different directories, you can configure:

```xml
<build>
    <sourceDirectory>legacy/java</sourceDirectory>
    <testSourceDirectory>legacy/test</testSourceDirectory>
</build>
```

Paths are resolved relative to the project directory containing the POM. This configuration replaces the default main source directory and test source directory.

Maven core has only one standard main source directory and one standard test source directory in its basic configuration. If additional source roots are needed, plugins such as `build-helper-maven-plugin` or a dedicated generator plugin are typically used.

### 10.2. Configuring Resource Directories

In the POM:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
        </resource>
        <resource>
            <directory>config/resources</directory>
        </resource>
    </resources>

    <testResources>
        <testResource>
            <directory>src/test/resources</directory>
        </testResource>
        <testResource>
            <directory>test-data</directory>
        </testResource>
    </testResources>
</build>
```

Each `<resource>` or `<testResource>` element declares a resource root. Maven copies main resources into `target/classes` and test resources into `target/test-classes` according to the respective configuration.

If you declare `<resources>` or `<testResources>`, list every directory you want to keep. Do not accidentally omit the default directory when you only intend to add an extra resource root.

### 10.3. Include and Exclude in Maven Resources

Maven allows restricting copied files:

```xml
<resources>
    <resource>
        <directory>src/main/resources</directory>
        <includes>
            <include>**/*.yml</include>
            <include>**/*.properties</include>
        </includes>
        <excludes>
            <exclude>**/*.local.yml</exclude>
        </excludes>
    </resource>
</resources>
```

Similarly, `<includes>` and `<excludes>` can be configured inside `<testResource>`. Ensure that files required at runtime are not filtered out. Because resources are not checked by the compiler, missing files may only surface when the application starts or tests run.

### 10.4. Resource Filtering in Maven

Maven supports filtering to substitute properties in resources:

```xml
<properties>
    <app.version>${project.version}</app.version>
</properties>

<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
        </resource>
        <resource>
            <directory>src/main/filtered-resources</directory>
            <filtering>true</filtering>
            <includes>
                <include>**/application.properties</include>
            </includes>
        </resource>
    </resources>
</build>
```

A filtered file can contain:

```properties
application.version=${app.version}
```

Maven replaces the placeholder with the corresponding property. Enable filtering only for intentional template files. Binary files such as images, fonts, or archives must not be processed as text. Be careful with framework or script placeholder syntax, as Maven filtering can substitute content unintentionally.

Do not use resource filtering to package passwords or tokens into a JAR. Credentials must be provided at runtime or through the deployment environment's secret management.

### 10.5. Adding a Source Root with build-helper-maven-plugin

If a Maven project needs an additional Java source directory, you can use the Build Helper Maven Plugin:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.codehaus.mojo</groupId>
            <artifactId>build-helper-maven-plugin</artifactId>
            <version>3.6.0</version>
            <executions>
                <execution>
                    <id>add-extra-source</id>
                    <phase>generate-sources</phase>
                    <goals>
                        <goal>add-source</goal>
                    </goals>
                    <configuration>
                        <sources>
                            <source>src/shared/java</source>
                        </sources>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

The `add-source` goal registers an additional source root in the Maven project model for subsequent phases. For test sources, the plugin also provides the corresponding `add-test-source` goal, typically bound to `generate-test-sources`.

If source code is produced by a generator, use an appropriate generator plugin or Maven task to produce the output before `compile`, and then register the generated source root. Avoid manually editing generated files because the next build may overwrite them.

## 11. Comparing Gradle and Maven Configuration

| Need | Gradle Java plugin | Maven |
|---|---|---|
| Default main sources | `src/main/java` | `src/main/java` |
| Default main resources | `src/main/resources` | `src/main/resources` |
| Default test sources | `src/test/java` | `src/test/java` |
| Default test resources | `src/test/resources` | `src/test/resources` |
| Add Java source root | `sourceSets.main.java.srcDir(...)` | `build-helper-maven-plugin:add-source` |
| Add resource root | `sourceSets.main.resources.srcDir(...)` | Add `<resource><directory>...` |
| Filter sources/resources | `include`, `exclude`, copy task configuration | `<includes>`, `<excludes>`, resource filtering |
| Main output | Typically `build/classes`, `build/resources` | Typically `target/classes` |
| Test output | Typically `build/classes/java/test`, `build/resources/test` | Typically `target/test-classes` |

Both tools share similar directory conventions, but their extension mechanisms differ. Gradle models code and resources using source sets and tasks; Maven uses standard directories in the project model and plugins bound to lifecycle phases.

## 12. Organizing Source Sets in Multi-Module Projects

In a Gradle multi-project build, each subproject has its own source sets. For example:

```text
shop/
├── settings.gradle
├── app/
│   ├── build.gradle
│   └── src/
│       ├── main/java/
│       └── main/resources/
├── domain/
│   ├── build.gradle
│   └── src/
│       ├── main/java/
│       └── test/java/
└── infrastructure/
    ├── build.gradle
    └── src/
        ├── main/java/
        └── main/resources/
```

The source root `domain/src/main/java` belongs to the `main` source set of project `:domain`. It does not automatically become a source root of project `:app`. If `app` depends on `domain`, Gradle uses a project dependency to put domain's output onto the classpath according to the appropriate variant.

In a Maven multi-module project, each module has its own POM and `src` directory. Resource/source paths in a POM are typically resolved relative to the module directory containing that POM.

## 13. Annotation Processors Are Not Resource Directories

An annotation processor is a program that runs during compilation to analyze annotations and optionally generate source code or resources. It is configured on the processor path; for example, Gradle uses the `annotationProcessor` or `testAnnotationProcessor` configuration.

```groovy
dependencies {
    compileOnly 'org.projectlombok:lombok:1.18.34'
    annotationProcessor 'org.projectlombok:lombok:1.18.34'

    testCompileOnly 'org.projectlombok:lombok:1.18.34'
    testAnnotationProcessor 'org.projectlombok:lombok:1.18.34'
}
```

An annotation processor is not added to `src/main/resources`, nor is it a Gradle plugin just because it runs during the build. It is a separate dependency of the compiler process. If a processor generates code, the build tool and compiler should integrate its output directory into the compilation process via their respective mechanisms.

## 14. IDE and Build Tool Must Share the Same Understanding of Source Roots

IDEs typically read the Gradle/Maven project model to determine:

- Which directories are main code, test code, or generated sources.
- Which directories are resources.
- Which dependencies are on the compile or runtime classpath.
- Which outputs belong to each source set/module.

If you change `sourceSets` or the POM, re-sync the project in the IDE. Manually marking a directory as a source root in the IDE does not mean Gradle or Maven will automatically compile that directory on the terminal or in CI.

When IDE and command-line results differ, run the project's wrapper command to verify the build model:

```bash
./gradlew clean build
```

or:

```bash
./mvnw clean verify
```

The IDE should reflect the configuration stored in the build script or POM so that every team member and CI uses a single set of rules.

## 15. Common Errors When Configuring Sources and Resources

| Symptom | Possible cause | How to check or fix |
|---|---|---|
| `.java` files exist in the repository but are not compiled | Directory is not declared as a source root or is `exclude`d. | Check `sourceSets`/Maven source directory and include/exclude rules. |
| Java package does not match directory | Source root is set at the wrong directory level. | Re-verify the root package and the `package` declaration location. |
| Application cannot find YAML/properties | Resource root is not declared or resource was filtered out. | Check `processResources`, `<resources>`, and classpath paths inside the JAR. |
| Resource exists locally but is missing from the JAR | File lies outside resource roots or is excluded. | Check output contents and use `jar tf` to inspect the archive. |
| Tests cannot read JSON data | File is in the main resource root or directory is not part of test resources. | Place it in `src/test/resources` or configure a test resource root. |
| Test resources appear in the production JAR | Resource was placed in the `main` source set. | Move to the `test` resource root and check packaging tasks. |
| Generated code is not recognized by the compiler | Generator did not run or output directory is not registered/wired with task dependencies. | Wire the generator to `compileJava`/`processResources` and declare outputs. |
| Build fails after `clean` | Project depends on stale generated files or outputs were mistakenly treated as input sources. | Ensure generators can regenerate all outputs from tracked inputs. |
| Resource filtering corrupts JavaScript/templates | Filtering was applied to files with their own placeholder syntax. | Filter only text files requiring substitution; separate filtered and unfiltered resources. |
| IDE recognizes source root but CI does not | Source root marking exists only in local IDE settings. | Declare it in the build script/POM and re-sync the IDE. |

An easily overlooked mistake is confusing the physical file path with the classpath path. For example, `src/main/resources/config/app.yml` is typically copied to `config/app.yml` inside the JAR. When the application reads it via a classloader, it must use the path relative to the classpath root.

## 16. How to Verify Source and Resource Configuration

### 16.1. Verifying with Gradle

The following commands help inspect tasks and build results:

```bash
# View tasks available in the project
./gradlew tasks --all

# Run compilation and resource processing steps separately
./gradlew compileJava processResources

# Check test sources and test resources
./gradlew testClasses

# Clean build to detect dependencies on stale outputs
./gradlew clean build
```

You can inspect the JAR:

```bash
jar tf build/libs/my-project.jar
```

Verify that the expected `.class` files and resources appear at the right paths. The actual JAR filename depends on the project name, version, and archive configuration.

### 16.2. Verifying with Maven

```bash
# Run through the main code compile phase
./mvnw compile

# Compile and run tests
./mvnw test

# Create the artifact after running preceding phases
./mvnw package

# Build from clean output through the verify phase
./mvnw clean verify
```

Inspect JAR contents:

```bash
jar tf target/my-project-1.0.jar
```

If resources are missing, check `<resources>`, `<includes>`, `<excludes>`, and `filtering`. If sources are not compiled, check `<sourceDirectory>`, `<testSourceDirectory>`, and plugins that add source roots.

## 17. Design Principles for Source and Resource Configuration

When creating or adjusting a project, apply the following principles:

1. **Prefer the default structure.** Use `src/main/java`, `src/main/resources`, `src/test/java`, and `src/test/resources` when there are no special requirements.
2. **Separate main and test.** Test code and test data should not end up in the production artifact.
3. **Separate sources and resources.** The Java compiler processes sources; resource copy tasks handle files needed on the classpath.
4. **Add directories with explicit APIs.** Use `srcDir` when adding; assign `srcDirs` only when replacing the entire list.
5. **Filter intentionally.** Overly broad includes/excludes can omit code or resources without the compiler detecting it.
6. **Place generated outputs in the build directory.** Keep human-maintained sources in source control and let generators recreate outputs.
7. **Declare task relationships.** Compiler and resource processing must wait for generators to finish when consuming generator outputs.
8. **Never package secrets.** Filtering should only substitute non-sensitive values needed for the artifact; credentials must be provided securely at runtime.
9. **Sync IDE from the build model.** The authoritative configuration lives in Gradle/Maven so terminal and CI share the same understanding.
10. **Verify after clean.** A clean build helps catch stale generated files, wrong source roots, and machine-dependent outputs.

## 18. Comprehensive Example

Suppose a Java application has the following structure:

```text
shop-app/
├── build.gradle
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
├── src-shared/
│   └── java/
├── config/
│   └── resources/
└── generated-input/
```

The project needs to additionally compile `src-shared/java`, load resources from `config/resources`, and include only YAML and properties configuration files in the artifact. The build script can be written as:

```groovy
plugins {
    id 'java'
}

sourceSets {
    main {
        java {
            srcDir 'src-shared/java'
        }
        resources {
            srcDir 'config/resources'
        }
    }
}

tasks.named('processResources') {
    include '**/*.yml', '**/*.yaml', '**/*.properties'
}
```

After configuration, Gradle compiles Java from `src/main/java` and `src-shared/java`. Main resources are taken from `src/main/resources` and `config/resources`, and only the included file types are processed. Tests continue to use the default source roots and resource roots.

Run `./gradlew clean build`, inspect the output, and list the JAR contents. If a resource file does not appear, check which root it resides in and whether it matches the include pattern. If a Java class is not compiled, check its source root and corresponding package.

## 19. Conclusion

Source sets define the groups of source code, resources, classpaths, and outputs that the build tool processes. With Gradle's Java plugin, `main` and `test` have default Java source roots and resource roots; they can be appended to or replaced via `sourceSets`. Gradle creates tasks such as `compileJava`, `processResources`, `testClasses`, and `jar` to turn those inputs into outputs.

Maven uses similar default directories, allows configuring source/resource directories in the POM, and uses plugins to add source roots or generate code. When custom layouts, resource filtering, or generated sources are required, explicitly declare inputs, outputs, and task/phase ordering. Verify using the wrapper after `clean` to ensure IDE, terminal, and CI all process the project's sources and resources accurately.
