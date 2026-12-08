# Directory Layout Conventions and When to Configure Non-Default Layouts

Build tools need to know where a project's source code, resources, and test code are located. For a Java project, both Gradle and Maven have standard directory conventions to detect these inputs automatically. When a project follows convention, you often only need to declare plugins and dependencies; the build tool can find the right files without configuring every path individually.

Conventions make a project easier to read, easier to open in an IDE, and easier to run on CI. However, legacy projects, automatically generated code, integration test suites, or special repository layouts may require different paths. In those cases, configure the build tool so it accurately understands the project's source roots and resource roots.

## 1. Standard Java Directory Structure

A simple Java project using Gradle with the Java plugin typically looks like:

```text
my-project/
├── gradlew
├── gradlew.bat
├── settings.gradle
├── build.gradle
├── gradle.properties
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/
    │   ├── java/
    │   │   └── com/example/app/
    │   │       └── Application.java
    │   └── resources/
    │       └── application.yml
    └── test/
        ├── java/
        │   └── com/example/app/
        │       └── ApplicationTest.java
        └── resources/
            └── test-data.json
```

In this example, `my-project` is the root directory of the Gradle project. The `src/main` and `src/test` directories separate runtime application code from code used only for testing.

| Path | Role |
|---|---|
| `src/main/java` | Main Java source code, compiled to produce the application or library artifact. |
| `src/main/resources` | Resources used when running the application, such as YAML, properties, templates, images, or data files. |
| `src/test/java` | Test source code, compiled in the `test` source set. |
| `src/test/resources` | Resources for tests, such as sample data or test configurations. |
| `build.gradle` | Project build configuration, plugins, dependencies, and tasks. |
| `settings.gradle` | Declares the root project name and subprojects belonging to the build. |
| `gradle/wrapper` | Files supporting the Gradle Wrapper to select and download the Gradle version declared by the project. |
| `gradle.properties` | Gradle configuration properties at the appropriate scope, such as JVM options or build properties. |

The filenames `settings.gradle.kts` and `build.gradle.kts` are used when writing build scripts in Kotlin DSL. The corresponding `.gradle` files use Groovy DSL.

## 2. Source Roots and Java Packages

The build tool needs to know the **source root** directory. With Gradle's default Java plugin, the main code source root is `src/main/java`. Package directories live beneath the source root.

Example:

```text
src/main/java/
└── com/
    └── example/
        └── order/
            └── OrderService.java
```

The class contents might declare:

```java
package com.example.order;

public class OrderService {
    public void createOrder() {
        // Handle order creation
    }
}
```

Package paths are resolved relative to the source root. `src/main/java` is not part of the package name. Therefore, the class above belongs to package `com.example.order`, not `src.main.java.com.example.order`.

This is a source-organization convention that enables compilers, IDEs, and build tools to share the same understanding of project structure. If the source root is moved to another directory, packages can remain unchanged; what needs updating is the configuration so the build tool recognizes the new root directory.

## 3. How Do Source Roots Differ from Resource Roots?

Source code and resources serve different purposes and are placed in separate source roots.

**Java source code** is processed by the compiler to produce bytecode. For instance, `OrderService.java` compiles into one or more `.class` files.

**Resources** are typically copied into the source set's output for the application or tests to read at runtime. For example, `src/main/resources/application.yml` is placed into the main code's resource output. When packaged into a JAR, this file normally appears at the path `application.yml` inside the JAR and can be read from the classpath.

Test resources in `src/test/resources` belong to the test classpath. They serve tests and do not automatically become production resources inside the application JAR.

With Gradle's Java plugin, default outputs typically look like:

```text
build/
├── classes/
│   └── java/
│       ├── main/       # Bytecode of main code
│       └── test/       # Bytecode of test code
├── resources/
│   ├── main/           # Resources of main code
│   └── test/           # Resources of tests
└── libs/
    └── my-project.jar
```

Output names and contents can vary by plugin or configuration. `build/` is where generated results live; normally, developer-written source code should not be placed directly here because the `clean` task can delete it.

## 4. Roles of Project-Level Configuration Files

In a Gradle build, configuration files at the root directory have different responsibilities:

- `settings.gradle` or `settings.gradle.kts` defines the build structure: root project name, subprojects included in the build, and certain build-level settings.
- `build.gradle` or `build.gradle.kts` configures plugins, dependencies, source sets, and tasks for the corresponding project.
- `gradle.properties` supplies Gradle configuration properties, such as `org.gradle.jvmargs` or properties used by build scripts.
- `gradle/wrapper/gradle-wrapper.properties` specifies the Gradle version the Wrapper will use.
- `gradlew` and `gradlew.bat` are scripts to run builds with the Wrapper on their respective operating systems.

Do not confuse the `src` directory with a subproject directory. `src/main/java` is normally a source root inside a project; a Gradle subproject is a separate build unit that can have its own build script, dependencies, and tasks.

## 5. Multi-Module Project Structure

As an application grows, you can split the build into multiple Gradle projects, such as `app`, `domain`, and `infrastructure`:

```text
shop/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradle/
│   └── wrapper/
├── app/
│   ├── build.gradle
│   └── src/
│       ├── main/java/
│       └── test/java/
├── domain/
│   ├── build.gradle
│   └── src/
│       ├── main/java/
│       └── test/java/
└── infrastructure/
    ├── build.gradle
    └── src/
        ├── main/java/
        └── test/java/
```

The `settings.gradle` file can declare:

```groovy
rootProject.name = 'shop'

include 'app', 'domain', 'infrastructure'
```

Gradle recognizes three subprojects with paths `:app`, `:domain`, and `:infrastructure`. Each project can apply its own plugins, declare its own dependencies, and have its own source sets.

### 5.1. A Project Is Not the Same as a Package or Source Set

These three concepts solve three different problems:

| Concept | Scope | Example |
|---|---|---|
| Gradle project | A unit of configuration and execution in the build; has a project path, plugins, dependencies, and tasks. | `:app`, `:domain` |
| Java package | A namespace for Java classes, usually mirroring the directory structure beneath a source root. | `com.example.order` |
| Source set | A group of source code, resources, classpaths, and outputs inside a Gradle project. | `main`, `test` |

One Gradle project can contain many packages and many source sets. One build can contain many projects, each with its own packages and source sets.

### 5.2. Relocating a Subproject Directory

By default, `include 'domain'` maps the `:domain` project to the `domain` directory beneath the root project. If the repository needs to keep the project in another location, you can map it explicitly in `settings.gradle`:

```groovy
rootProject.name = 'shop'
include 'domain'

project(':domain').projectDir = file('components/domain-core')
```

In this example, the project path remains `:domain`, while the physical directory containing its build script and source is `components/domain-core`. The project path name and directory name therefore do not have to be identical.

Only use this mapping when the repository layout genuinely needs it. Configuring a subproject's directory does not replace configuring source roots inside that project.

## 6. Default Conventions of Gradle and Maven

Both the Gradle Java plugin and Maven follow standard Java conventions. The table below compares common default paths:

| Item | Gradle Java Plugin | Maven |
|---|---|---|
| Main Java code | `src/main/java` | `src/main/java` |
| Main resources | `src/main/resources` | `src/main/resources` |
| Test Java code | `src/test/java` | `src/test/java` |
| Test resources | `src/test/resources` | `src/test/resources` |
| Build output | Usually in `build/` | Usually in `target/` |
| Main config files | `build.gradle` / `build.gradle.kts`, `settings.gradle` | `pom.xml` |

Maven typically uses phases in a build lifecycle and plugin configurations in `pom.xml`. The Gradle Java plugin provides corresponding source sets and tasks. Sharing the same standard directory layout makes it easier for developers to switch between the two tools, though their configuration syntax and execution models differ.

## 7. When Should You Configure Non-Default Layouts?

Keeping the default layout is the right choice for new projects without special requirements. Changing directories can make sense in several scenarios.

### 7.1. Legacy Projects with an Existing Structure

A long-lived repository might place source code in `source/`, `java/`, or `legacy/src/`. Moving all source code can affect scripts, IDEs, external tools, or release pipelines. When directories cannot yet be standardized, configuring source roots to match the actual locations allows the build tool to keep compiling.

### 7.2. Automatically Generated Source Code

Some projects generate Java code from schemas, OpenAPI, protobuf, or other code generators. Generated code is usually placed in a directory inside `build/`, such as `build/generated/`, to distinguish it from human-maintained code.

When integrating generated code, connect the generating task's output to the corresponding source set and ensure the compile task depends on that output. Specialized plugins usually establish this relationship automatically. If configuring manually, declare inputs, outputs, and task relationships explicitly so the build runs cleanly both on a fresh machine and in CI.

Do not manually edit generated files if the next build may overwrite them. Edit the schema or input source consumed by the generator.

### 7.3. Dedicated Integration or Functional Test Suites

Some projects separate unit tests and integration tests into distinct groups because they differ in runtime duration, dependencies, or environments. In that case, you can create a separate source set like `integrationTest` with its own source code and resources.

Creating an extra source set requires configuring additional classpaths, dependencies, and test-running tasks. If you only need a few special tests, first check whether your existing test configuration or project plugins already support test categorization. Create a new source set only when it represents a meaningfully distinct code group and execution workflow.

### 7.4. Resources in Different Locations

A project may store runtime configurations or templates in `config/`, `templates/`, or a shared directory. If those files must be present on the runtime classpath, declare them as resource roots. Merely placing files in the repository is not enough to guarantee the build tool packages them into the artifact.

### 7.5. Using Plugins or Languages with Their Own Conventions

Kotlin, Scala, Android, or framework plugins can add their own source sets, source roots, and packaging rules. When using specialized plugins, follow the documentation and configuration provided by those plugins. Do not assume that configuring Java source sets will automatically control every language in the project.

## 8. Configuring Source Sets in Gradle

With Gradle's Java plugin, `sourceSets` is where source code groups are configured. The two commonly used default source sets are `main` and `test`.

### 8.1. Adding a Directory While Keeping Defaults

Suppose a project still uses `src/main/java` but needs to compile additional Java code from `src/shared/java`, while also loading additional resources from `config/resources`.

With Groovy DSL in `build.gradle`:

```groovy
plugins {
    id 'java'
}

sourceSets {
    main {
        java {
            srcDir 'src/shared/java'
        }
        resources {
            srcDir 'config/resources'
        }
    }
}
```

`srcDir` appends a directory to the existing set of source directories. Default directories are preserved. The build tool will examine Java code in both source roots and process resources in all declared resource roots.

### 8.2. Replacing All Default Directories

If a project genuinely uses a legacy layout and wants to replace default source roots, you can assign a new list of directories:

```groovy
sourceSets {
    main {
        java {
            srcDirs = ['legacy/java']
        }
        resources {
            srcDirs = ['legacy/resources']
        }
    }
    test {
        java {
            srcDirs = ['legacy/test']
        }
        resources {
            srcDirs = ['legacy/test-resources']
        }
    }
}
```

In this configuration, the default source root lists are replaced by the new lists. If you still need to use a default directory, include it in the list or use the `srcDir` append approach from the previous section.

### 8.3. Kotlin DSL

If the build script uses `build.gradle.kts`, the equivalent syntax can be written as:

```kotlin
plugins {
    java
}

sourceSets {
    named("main") {
        java {
            srcDir("src/shared/java")
        }
        resources {
            srcDir("config/resources")
        }
    }
}
```

Both the Groovy DSL and Kotlin DSL examples express the same idea: adding source roots for the `main` source set. Use the syntax matching your project's build script type.

### 8.4. Separate Configuration for Test Code

If test code resides in an additional directory, you can add that directory to the `test` source set:

```groovy
sourceSets {
    test {
        java {
            srcDir 'src/test-support/java'
        }
        resources {
            srcDir 'src/test-data'
        }
    }
}
```

Code in these directories still belongs to the test source set. It is compiled and placed on the test classpath according to the Java plugin configuration, rather than becoming main code in the production artifact.

## 9. Configuring Source Directories in Maven

Maven has similar default paths. If a project uses a different main source directory, it can be configured in `pom.xml`:

```xml
<build>
    <sourceDirectory>legacy/java</sourceDirectory>
    <testSourceDirectory>legacy/test</testSourceDirectory>

    <resources>
        <resource>
            <directory>legacy/resources</directory>
        </resource>
    </resources>

    <testResources>
        <testResource>
            <directory>legacy/test-resources</directory>
        </testResource>
    </testResources>
</build>
```

This example replaces the default source and resource paths with the specified directories. If multiple source directories are needed, Maven typically uses a plugin that supports adding extra source roots, such as `build-helper-maven-plugin`, configured to bind to the appropriate lifecycle phase.

Inspect the effective Maven configuration when a parent POM or plugins also alter the build. You can use the command:

```bash
./mvnw help:effective-pom
```

This command displays the POM after Maven merges inherited configuration and related settings.

## 10. How to Verify the Build Tool Recognized the Right Directories

After changing source roots, verify the result using the project's own build tasks.

With Gradle:

```bash
./gradlew tasks
./gradlew clean compileJava --info
./gradlew test
./gradlew clean build
```

On Windows, use `gradlew.bat` instead of `./gradlew`.

These steps help you inspect available tasks, view compilation logs, run tests, and execute a full build. Confirm that:

- Source code in each source root is included in the intended compile task.
- Resources needed at runtime appear in the output or artifact.
- Test code is compiled in the test source set and tests can read test resources.
- Output directories are generated in the expected build locations.
- The build still succeeds after clearing old outputs with `clean`.

If an IDE has the project open while you change configuration, re-sync the Gradle or Maven project so the IDE updates source roots and dependencies. An unsynced IDE may temporarily show folder trees or code suggestions that do not reflect the new build configuration.

## 11. Common Mistakes in Directory Layout

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| `.java` file exists but is not compiled | Directory containing the file is not declared as a Java source root. | Check `sourceSets` or Maven source directory configuration. |
| Main code compiles, but application cannot find config file | File lies outside resource roots, or path inside JAR differs from the path the app searches. | Declare the proper resource root and inspect paths inside the artifact. |
| Tests cannot find sample JSON or YAML | Resource lies outside `src/test/resources` and was not added to test resources. | Add the test resource root. |
| Test code gets packaged into production artifact | Test code was placed in the `main` source set or configured as main code. | Move code into the test source set and check packaging configuration. |
| Build succeeds locally, but CI misses generated code | Code generation task is not wired to compile task, or CI lacks generation inputs. | Declare outputs and task dependencies; ensure generator runs from tracked inputs. |
| IDE marks folder as source, but Gradle does not compile it | IDE may store separate markings or has not synced the build model. | Check build configuration and run the wrapper task from the terminal. |
| `clean` deletes needed files | Human-maintained source or data was mistakenly placed inside the `build/` output directory. | Move inputs into tracked source directories; reserve `build/` for generated outputs. |

One notable mistake is confusing **disk file paths** with **classpath resource paths**. For example, `src/main/resources/config/app.yml` is typically placed inside the JAR at `config/app.yml`. When reading from the classpath, the application must use the path `config/app.yml`, not the physical path `src/main/resources/config/app.yml`.

## 12. Principles for Choosing Directory Structure

When designing or adjusting a project, consider these principles:

1. **Prefer standard conventions for new projects.** `src/main/java`, `src/main/resources`, `src/test/java`, and `src/test/resources` help new team members recognize the layout immediately.
2. **Separate main code from test code.** This keeps classpaths, dependencies, and artifacts managed for their intended purposes.
3. **Separate source code from resources.** The compiler and resource processing steps have clear, distinct inputs.
4. **Keep outputs in directories managed by the build tool.** Manually maintained source code should reside outside `build/` or `target/`.
5. **Configure exceptions explicitly.** When a non-default structure is required, declare it in the build script or POM so IDE, terminal, and CI all share the same rules.
6. **Wire tasks when using generated code.** Generator outputs must be declared and properly ordered before compilation.
7. **Create subprojects only when separate build boundaries are needed.** Do not create a new Gradle project just to split a package or a Java folder.
8. **Verify in a clean environment.** Run builds after `clean` to catch cases where a local machine accidentally relies on stale generated files or custom IDE configuration.

## 13. Comprehensive Example

Suppose a retail application keeps main code in the default structure, but needs an extra shared folder and a dedicated configuration resource directory:

```text
shop-app/
├── build.gradle
├── settings.gradle
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/example/shop/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
├── src-shared/
│   └── java/
└── config/
    └── resources/
```

The build script can append these two directories:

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
```

With this configuration, Gradle compiles main code from `src/main/java` and `src-shared/java`; main resources are taken from `src/main/resources` and `config/resources`. Tests continue using the default directories. An IDE importing the Gradle project receives source roots from the build model, while CI invoking the Gradle Wrapper uses the exact same configuration saved in the repository.

## 14. Conclusion

Directory conventions allow build tools to automatically locate source code, resources, and test code using a familiar layout. With Gradle's Java plugin and Maven, the common paths are `src/main/java`, `src/main/resources`, `src/test/java`, and `src/test/resources`. In Gradle, `settings.gradle` describes the projects in the build, while `sourceSets` describes source code groups inside each project.

When a project's layout differs from default conventions for valid reasons—such as legacy code, generated sources, integration tests, or custom resource locations—configure source roots in the build script or POM. That configuration should be stored with the project and verified with the Gradle/Maven Wrapper so the IDE, terminal, and CI all agree on the same build structure.
