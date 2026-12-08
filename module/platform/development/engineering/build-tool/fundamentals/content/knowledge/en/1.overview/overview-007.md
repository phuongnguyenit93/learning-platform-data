# Convention over Configuration and the Role of Project Structure

When building a Java application, the build tool needs to know where source code lives, which resources must be placed on the classpath, which test code needs compiling, and where build results will be stored. If every project had to explicitly declare all of this information, configuration would be long, repetitive, and difficult to keep consistent across teams.

Build tools solve that problem using **Convention over Configuration**. Instead of requiring developers to re-describe common setups, tools and plugins provide an agreed-upon set of defaults. The project's directory structure becomes part of how the build tool understands the project: placing source code in the conventional location is usually enough for the tool to automatically locate and process it.

## 1. Why Does a Build Tool Need Conventions?

A Java build process typically has to perform many jobs:

- Locate source files to compile.
- Distinguish application source code from test source code.
- Locate resources such as configuration files, HTML templates, images, or static data.
- Determine library dependencies that must be on the classpath.
- Run compilation, testing, and packaging steps in the proper order.
- Store compiled classes and final products in an output directory.

Without conventions, each project could choose a different layout. Project A puts source code in `source/`, project B puts it in `java/`, and project C splits source code according to a custom scheme. Each project would then have to declare its respective paths. New contributors would also have to learn each project's custom configuration before understanding its build workflow.

Conventions create common ground. When a project follows a structure supported by the tool, the build tool can infer most of the needed information from file locations and applied plugin types. Configuration only needs to focus on what genuinely differs.

## 2. What Is Convention over Configuration?

**Convention over Configuration** is a design approach in which a system provides sensible rules and default values for common cases. Users only need to add declarations when they want to override default behavior.

For example, for a typical Java project, Gradle's Java plugin searches by default for main source code in `src/main/java` and test source code in `src/test/java`. If the project uses these directories, you do not need to list each directory in the build script.

The workflow can be visualized as follows:

```text
Build file and plugins
        |
        v
Default conventions are applied
        |
        v
Build tool identifies source code, resources, and test code
        |
        v
Compile -> Test -> Package
        |
        v
Products are written to the output directory
```

This does not mean the project has no configuration left. The build tool still needs configuration for specific decisions like the Java version, library dependencies, artifact name, additional plugins, or custom paths. The difference is that common details already have defaults, so projects do not have to re-declare them.

### Benefits of Conventions

**Reducing repetitive configuration.** Many Java projects share the same source layout. Build scripts can be shorter because standard paths do not need to be re-declared.

**Creating consistency.** Team members can find source code, resources, and tests in familiar places. Reading other projects also becomes easier.

**Helping tools collaborate better.** Build tools, IDEs, CI systems, and plugins usually understand common layouts alike. When a project follows conventions, tools can recognize contents with minimal extra configuration.

**Lowering maintenance cost.** When a project uses a standard layout, changing development machines or onboarding the project onto CI relies less on custom paths invented by individuals.

### In Return, You Must Understand the Conventions

Conventions are only helpful when the team knows what the tool expects. If you place a file in a non-default location without re-declaring it, the build tool may ignore that file. Therefore, when a file is not compiled, not packaged, or missing from the classpath, check both the file's location and the source set/resource configuration before concluding that the source code is broken.

## 3. Common Java Directory Structure

A simple Java project can be organized as follows:

```text
my-app/
├── pom.xml                 # Maven project configuration
├── build.gradle            # Or build.gradle.kts if using Gradle
├── settings.gradle         # Gradle project configuration, especially for multi-module setups
└── src/
    ├── main/
    │   ├── java/           # Application source code
    │   └── resources/      # Application resources
    └── test/
        ├── java/           # Test source code
        └── resources/      # Resources for testing
```

In a real-world project, usually only the build file of the tool in use is present. `pom.xml` belongs to Maven; `build.gradle` or `build.gradle.kts` belongs to Gradle. `settings.gradle` is Gradle's root-level configuration file and is especially important in multi-project builds.

### `src/main/java`: Main Source Code

This is where the Java code that implements the application's functionality resides. Subdirectories usually mirror package names.

For example:

```text
src/main/java/com/example/shop/ProductService.java
```

File contents:

```java
package com.example.shop;

public class ProductService {
    public String getName() {
        return "Notebook";
    }
}
```

`src/main/java` is a **source root**. The path beneath the source root corresponds to the package `com.example.shop`; the package name does not include `src.main.java`. During a build, the tool finds `.java` files under the source root, compiles them, and generates `.class` files in the output directory.

### `src/main/resources`: Application Resources

This directory holds non-Java files needed when the application runs, such as:

```text
src/main/resources/
├── application.yml
├── messages.properties
└── templates/
    └── welcome.html
```

These files are usually copied into the resources area on the classpath during the build. Thus, if `application.yml` sits directly in `src/main/resources`, the application can access it by resource name `application.yml` rather than including `src/main/resources` in the resource path.

Separating resources from Java code helps the build tool handle two kinds of inputs properly: Java code that needs compiling and resources that need copying or packaging.

### `src/test/java`: Test Source Code

This is where test classes reside. For example:

```text
src/test/java/com/example/shop/ProductServiceTest.java
```

Test code typically uses a testing library such as JUnit. The build tool compiles test code with the appropriate classpath, then hands execution over to the test runner configured in the project.

Code in `src/test/java` is not treated as main source code to be packaged into a regular application artifact. Keeping it separate keeps test classes out of the main product and lets the build tool apply test dependencies within their proper scope.

### `src/test/resources`: Resources for Testing

This directory holds data needed only when running tests, such as sample JSON files, CSV data, test configuration, or mock data. These files are placed on the test classpath, not as main runtime application resources.

### Build Output Directory

The output directory stores files generated during the build process. The directory name depends on the tool:

| Tool | Common Default Output Directory | Example Contents |
|---|---|---|
| Maven | `target/` | `target/classes`, `target/test-classes`, JAR file |
| Gradle | `build/` | `build/classes`, `build/resources`, JAR file |

This is generated data, not a place for developer-maintained source code. When you need to inspect build outputs, look in the corresponding output directory. When editing source code, edit inside the project's source roots.

## 4. How Does a Build Tool Use Project Structure?

Directory structure only has meaning to a build tool when the tool or plugin applies the corresponding conventions. A directory named `src/main/java` does not compile anything by itself; Gradle's Java plugin or Maven's default rules are what interpret that location.

### With Maven

Maven uses `pom.xml` as the project descriptor. For a Java project with a standard layout, Maven recognizes source and resource directories according to its default structure. Build lifecycle steps are bound to appropriate plugin goals, such as compiling main source code, compiling test source code, running tests, and packaging the artifact.

A minimal POM can declare project identity as follows:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>my-app</artifactId>
    <version>1.0.0</version>
</project>
```

With the standard directory structure, there is no need to re-declare `src/main/java` and `src/test/java` in the POM. When running an appropriate build lifecycle, Maven uses the default directories to locate inputs and saves results in `target/`.

### With Gradle

Gradle can perform many kinds of builds. For Java projects, the `java` plugin adds source sets, tasks, and directory conventions for main code, test code, and resources.

Example Groovy build script:

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'
```

After applying the Java plugin, Gradle recognizes by default:

- `src/main/java` for main source code.
- `src/main/resources` for main resources.
- `src/test/java` for test source code.
- `src/test/resources` for test resources.

The plugin also creates familiar tasks such as `compileJava`, `processResources`, `compileTestJava`, `test`, and `jar`. Tasks have dependency relationships, so when requesting a downstream task, Gradle can run the necessary upstream input tasks beforehand.

With the Java plugin, some common output paths are:

```text
build/
├── classes/java/main/       # Compiled classes of the application
├── classes/java/test/       # Compiled classes of tests
├── resources/main/          # Processed main resources
└── libs/                    # Packaged artifacts, e.g., JAR
```

Remember that the Java directory convention here is provided by the Java plugin. If a Gradle project does not apply this plugin or uses a plugin with a different input model, do not assume every Java project convention exists automatically.

## 5. Project Structure Helps Organize Responsibilities

A good project structure does more than help the build tool find files. It also reflects how the team divides content and responsibilities.

**Separating runtime code and test code.** Readers can recognize which part belongs to the product and which part verifies behavior. The build tool can also apply the right classpath and dependencies to each part.

**Separating Java code and resources.** `.java` files are compiled; configuration files, templates, and data are processed as resources. Putting them in the right source roots keeps packaging and runtime access consistent.

**Creating boundaries between modules.** In a multi-project build, each module can own its own source code, resources, tests, and build file. This boundary makes dependency declarations between parts of the system clearer.

**Helping IDEs and CI understand the project.** IDEs typically recognize source roots, test source roots, and resource roots from the build model. CI running the same build tool can use those conventions to build on another machine without requiring the user to point to every file manually.

**Keeping inputs and outputs separate.** Human-maintained source code lives in the `src/` tree; intermediate products and build outputs live in `target/` or `build/`. This distinction prevents accidentally editing generated files and makes cleaning outputs safe and intentional.

## 6. Role of Structure in Multi-Project Builds

When an application grows, a build can consist of multiple projects or modules. Each module can represent a part with its own responsibility, such as `app`, `domain`, or `infrastructure`.

With Gradle, `settings.gradle` in the root directory declares which projects participate in the build. For example:

```groovy
rootProject.name = 'commerce'
include 'app', 'domain', 'infrastructure'
```

The directory structure typically matches the declaration above:

```text
commerce/
├── settings.gradle
├── build.gradle
├── app/
│   ├── build.gradle
│   └── src/main/java/
├── domain/
│   ├── build.gradle
│   └── src/main/java/
└── infrastructure/
    ├── build.gradle
    └── src/main/java/
```

Here, the root directory describes the overall build; each declared subdirectory is a Gradle subproject. The build tool can apply shared configuration at the root level and specific configuration per module. Modules can depend on each other according to relationships declared in build scripts.

Do not assume that simply having a subdirectory makes the build tool automatically treat it as a module. In Gradle, the list of projects belonging to the build is determined by `settings.gradle` and related rules. A directory may simply hold documentation, scripts, or resources without being an independent project.

Maven also supports multi-module builds. In that model, the root-level POM typically uses `pom` packaging and declares child modules in a `<modules>` section. Despite differing syntax, the goal remains clarifying the root project, member modules, and relationships between them.

## 7. When Should You Change Default Conventions?

Keep the standard structure whenever it meets the project's needs. However, there are cases requiring additional configuration:

- A legacy project already has a custom directory structure and moving source code would be too disruptive.
- Automatically generated source code resides in a separate directory.
- The project has an extra specialized test suite such as integration tests.
- A module requires multiple source directories or multiple resource types.
- A multi-project build has a physical layout that differs from the default mapping.

When making changes, explicitly tell the build tool about the new location. For example, to add automatically generated Java code to Gradle's `main` source set, you can add the directory as follows:

```groovy
sourceSets {
    main {
        java {
            srcDir 'src/generated/java'
        }
    }
}
```

`srcDir` appends a directory to the existing list of source directories. This approach keeps the default `src/main/java` directory and adds `src/generated/java`.

With Maven, you can change the main and test source directories inside the `build` section of the POM:

```xml
<build>
    <sourceDirectory>source/java</sourceDirectory>
    <testSourceDirectory>checks/java</testSourceDirectory>
</build>
```

The example above changes the locations Maven uses to look for main source code and test source code. When configuring custom paths, ensure team members, IDEs, and CI all use the same build model. If you only rename directories on disk without updating configuration, the tool will keep looking in the default locations.

Do not re-declare every standard path just to make a build script look more complete. Redundant configuration forces readers to distinguish what is default from what is a project-specific decision, while increasing the number of places to update when changing layout.

## 8. Common Confusions

| Confusion | Accurate Understanding |
|---|---|
| `src/main/java` is the root package of all classes | It is a source root; packages begin from subdirectories beneath it. |
| Putting a file anywhere means the build tool will find it automatically | Tools only scan source directories and resource directories that are configured or supported by convention. |
| `src/test/java` is part of the main runtime source code | It is the test source set, compiled and run under test configuration. |
| `target/` or `build/` is where source code is stored | These are output directories created by the build. |
| Gradle always treats every subdirectory as a module automatically | Member projects are declared in settings configuration or mapped according to corresponding rules. |
| Convention over Configuration means no build script is needed | Build scripts still declare plugins, dependencies, and custom choices; conventions only reduce repetitive configuration. |

A common practical mistake is moving `ProductService.java` from `src/main/java` to `source/java` without updating the source set. The file still exists and its Java content is still valid, yet the build tool excludes the file from compilation. Similarly, putting `application.yml` in a directory not declared as a resource directory can cause the application to fail to find its configuration at runtime.

When encountering this type of error, check in order: whether the build root is right, whether the required plugin is applied, where source sets/resource directories point, and whether the file actually resides inside those directories.

## 9. How to Read the Structure of a New Project

When opening an unfamiliar Java project, you can sequentially identify the following points:

1. **Locate the build file in the root directory.** `pom.xml` usually indicates the project uses Maven; `build.gradle` or `build.gradle.kts` indicates the project uses Gradle.
2. **Identify plugins or project type.** With Gradle, inspect applied plugins to see which conventions are active. With Maven, inspect packaging and configuration in the POM.
3. **Locate source roots and resource roots.** Start from standard directories like `src/main/java`, `src/main/resources`, `src/test/java`, and `src/test/resources`.
4. **Check for overriding configuration.** Look for declarations of source sets, source directories, resource directories, or module configuration to see if the project alters defaults.
5. **Identify the output directory.** Maven usually uses `target/`; Gradle usually uses `build/`. This is where to inspect compiled classes and artifacts.
6. **If it is a multi-project build, check root-level configuration.** With Gradle, inspect `settings.gradle` to see which projects are included in the build; with Maven, inspect module declarations in the root POM.

For example, if you see a Java class at `app/src/main/java/com/example/App.java`, read the path layer by layer: `app` may be the module, `src/main/java` is the source root by Java convention, and `com.example` is the class's package. Reading this way separates build structure, directory structure, and package structure instead of treating them as a single concept.

## 10. Practical Scenario

Suppose you receive a Gradle project with the layout:

```text
sample/
├── build.gradle
└── src/
    ├── main/
    │   ├── java/com/example/Hello.java
    │   └── resources/greeting.txt
    └── test/
        └── java/com/example/HelloTest.java
```

The build script applies the Java plugin:

```groovy
plugins {
    id 'java'
}
```

No separate path declarations are needed in the layout above. The Java plugin recognizes `Hello.java` as main source code, `greeting.txt` as a main resource, and `HelloTest.java` as test code. When running the `test` task, Gradle gathers the needed inputs, compiles main and test code, and runs tests per project configuration.

Suppose the team moves `Hello.java` to `source/com/example/Hello.java` while keeping the build script unchanged. The Java plugin does not automatically infer that `source/` is the new directory. For the build to continue recognizing this class, the team must either move the file back to `src/main/java` or configure the source set to add `source` to the main source list.

This scenario shows how directory structure and build configuration connect: conventions enable projects to work with minimal configuration; when a project departs from conventions, configuration must describe the change so the build tool continues processing the right inputs.
