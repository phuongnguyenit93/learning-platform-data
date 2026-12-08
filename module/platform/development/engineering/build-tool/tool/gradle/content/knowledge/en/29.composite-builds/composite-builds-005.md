# Referencing Tasks Across Included Builds in Gradle Composite Builds

## Lesson Objectives

In Gradle, a **multi-project build** consists of multiple projects within one build, whereas a **composite build** combines multiple **independent Gradle builds** via **includeBuild(...)**. Each included build has its own settings.gradle(.kts), project hierarchy, task graph, repositories, and configuration logic. You may want a root build to orchestrate tasks in one or more included builds, for example:

- Run **:tools:validateStamp** in included build tools.
- Run **:product:app:run** in included build product.
- Define a root task **runProduct** so users only need to run ./gradlew runProduct.
- Aggregate multiple verification steps into one task in the orchestrating build without turning all included builds into subprojects.

Gradle provides the official API:

~~~groovy
tasks.register('runProduct') {
    dependsOn gradle.includedBuild('product').task(':app:run')
}
~~~

**gradle.includedBuild('product')** returns an **IncludedBuild**; **task(':app:run')** creates a **TaskReference** pointing to the task inside that build. **dependsOn** accepts a TaskReference, and Gradle places the corresponding task into the composite's task graph. This is not a **TaskProvider** of the current project, nor is it an accessor to directly mutate tasks in the other build.

After this lesson, you will be able to:

1. Distinguish **subproject** and **included build**, along with build path/task path namespaces.
2. Write **includeBuild(...)** in settings and understand paths relative to the settings directory.
3. Use **gradle.includedBuild(name).task(path)** and **gradle.includedBuilds** to create safe task dependencies.
4. Distinguish CLI invocation **:build-name:subproject:task** from internal path **:subproject:task**.
5. Understand how **TaskReference**, **TaskProvider**, **Task**, **ProjectDependency**, and **external module dependency** differ.
6. Use **dependsOn** to ensure a task executes, distinguishing it from **mustRunAfter/shouldRunAfter**, which only control ordering.
7. Build a runnable composite lab with **two included builds** and a **Java 17 application**.
8. Understand why a root task with two dependsOn entries does not guarantee ordering between those two dependencies.
9. Diagnose **unknown included build name**, **unknown task path**, **namespace collision**, and missing composite configuration errors.
10. Know when to use **dependency substitution**/artifact contracts instead of trying to pass task outputs via TaskReference.
11. Understand limitations around configuration isolation, command-line tasks, configuration cache, and CI.
12. Use both **Groovy DSL** and **Kotlin DSL**, plus a checklist for real projects.

The primary example uses **Gradle Groovy DSL** and **Java 17+**. The lab uses core Gradle plugins and has no external dependencies such as JUnit, so compiling Java sources does not require Maven Central. If the Gradle Wrapper is not cached yet, the machine may still need to download the Gradle distribution; a Gradle version compatible with Java 17 is required.

---

## 1. Distinguishing Multi-Project Builds and Composite Builds

### 1.1. Multi-Project Build

In a multi-project build:

~~~text
my-build/
├── settings.gradle
├── build.gradle
├── app/
│   └── build.gradle
└── library/
    └── build.gradle
~~~

settings.gradle:

~~~groovy
rootProject.name = 'my-build'
include 'app', 'library'
~~~

**:app** and **:library** are **subprojects** in the same build. From app, you can declare:

~~~groovy
dependencies {
    implementation project(':library')
}
~~~

because :library lives inside the current build's project hierarchy.

### 1.2. Composite Build

In a composite:

~~~text
composite-root/
├── settings.gradle
├── build.gradle
├── tools/
│   ├── settings.gradle
│   └── build.gradle
└── product/
    ├── settings.gradle
    ├── build.gradle
    └── app/
        └── build.gradle
~~~

Root settings.gradle:

~~~groovy
rootProject.name = 'composite-root'

includeBuild 'tools'
includeBuild 'product'
~~~

**tools** and **product** are **included builds**, not root subprojects **:tools** and **:product**. They have their own settings files. **product** in turn has subproject **:app** inside the product build.

**Wrong**: using **project(':product:app')** in the root as a Project object. Project paths resolve within the root build's hierarchy and do not cross included build boundaries.

**Right** when you need a task: use **gradle.includedBuild('product').task(':app:run')**.

**Right** when you need library code from an included build: use module coordinates and dependency substitution, explained in section 9.

### 1.3. Quick Comparison

| Criterion | Multi-project | Composite |
| --- | --- | --- |
| Included unit | Project via **include(...)** | Build via **includeBuild(...)** |
| Settings | Subprojects share one settings file | Each included build has its own settings |
| Project path in root | **project(':library')** valid if included | No **project(':product:app')** merely from includeBuild |
| Project dependency | **implementation project(':library')** | External coordinates + substitution when code is needed |
| Referencing task from root | **tasks.named(...)** or same-build project task path | **gradle.includedBuild(...).task(...)** |
| Configuring another project | APIs exist within the same build, though coupling should be avoided | Cannot directly configure Project/Task of an included build |
| Repositories and version catalogs | Per the build's settings/conventions | Not automatically shared across builds |
| CLI task | **:app:run** | **:product:app:run** from composite root |
| Best suited for | Modules sharing lifecycle/settings | Independently developed builds, build logic, or co-development |

### 1.4. An Included Build Can Still Be Multi-Project

Composite does not mean every included build has only one project. If **product/settings.gradle** contains:

~~~groovy
rootProject.name = 'product'
include 'app'
~~~

then **product** is both an independent Gradle build and contains a subproject **:app**. The command from the composite root:

~~~bash
./gradlew :product:app:run
~~~

is understood by Gradle by resolving the **build-tree path**, while **task(':app:run')** inside the IncludedBuild API takes the **task path internal to the product build**.

---

## 2. Declaring includeBuild Accurately

### 2.1. The includeBuild Path Is a Filesystem Directory

Root **settings.gradle**:

~~~groovy
rootProject.name = 'composite-root'
includeBuild 'tools'
includeBuild 'product'
~~~

**includeBuild('tools')** points to the tools/ directory relative to the directory containing the root settings.gradle. It is **not** a project path and does not read a JAR directly.

Paths outside the root are also valid:

~~~groovy
includeBuild '../shared-tools'
~~~

However, hardcoding absolute paths like **/home/alice/work/shared-tools** makes builds non-portable. In a monorepo, use clear relative paths and ensure directories are fully checked out.

### 2.2. Included Builds Have Separate Settings and Build Scripts

Example **tools/settings.gradle**:

~~~groovy
rootProject.name = 'tools'
~~~

Example **product/settings.gradle**:

~~~groovy
rootProject.name = 'product'
include 'app'
~~~

Root **composite-root/settings.gradle** does not use **include 'tools', 'product'** to declare them as subprojects. Use **includeBuild** when you truly want to preserve build boundaries.

### 2.3. Included Build Name and Namespace

Gradle uses a **build path/name** to distinguish included builds in the build tree. Modern Gradle docs note the build path is typically derived from the included build's directory, and you can rename it to avoid collisions:

~~~groovy
includeBuild('tools') {
    name = 'shared-tools'
}
~~~

Then from the including build use:

~~~groovy
gradle.includedBuild('shared-tools').task(':help')
~~~

and CLI build-tree path:

~~~bash
./gradlew :shared-tools:help
~~~

**Stop using 'tools'** in includedBuild(name) once you rename the build path in this configuration. Keep the name aligned across settings, build scripts, and CI.

### 2.4. Names Must Be Unique

Gradle requires **unique build paths** and does not allow an included build path to collide with a project path in the root build. For example, if the root already has project **:tools** and you add an included build with path **:tools**, a collision occurs.

Solutions:
- Rename the included build path via **name = 'aux-tools'**.
- Or rename the project path if architecture allows.
- Do not try to work around collisions using task abbreviations; abbreviations do not bypass the unique identity requirement.

### 2.5. CLI `--include-build` Option

Gradle offers a CLI flag:

~~~bash
./gradlew --include-build ../shared-tools help
~~~

This creates a composite **for the current invocation** and supports dependency substitution. However, if a build script statically references **gradle.includedBuild('shared-tools')**, CI needs that build name to always be present. In that case, putting includeBuild in settings is more reproducible and easier to review.

**Plugin builds** may need **includeBuild(...) inside pluginManagement** to supply plugins applied via the plugins DSL. That is a separate use case, not the default way to reference arbitrary Java tasks.

---

## 3. IncludedBuild and TaskReference API

### 3.1. Accessing an Included Build via the Gradle Object

In root build.gradle:

~~~groovy
def productBuild = gradle.includedBuild('product')
def runTaskRef = productBuild.task(':app:run')

tasks.register('runProduct') {
    dependsOn runTaskRef
}
~~~

Here:

- **gradle** is the Gradle instance of the build being configured.
- **includedBuild('product')** returns an **IncludedBuild**.
- **task(':app:run')** returns a **TaskReference**.
- **dependsOn** accepts TaskReference, so invoking runProduct makes Gradle execute the referenced task in the graph.

### 3.2. TaskReference Is Not TaskProvider

Different APIs:

| Object | Example | What does it represent? |
| --- | --- | --- |
| **Task** | A realized task in the current project | Task object with actions, properties, inputs/outputs |
| **TaskProvider** | tasks.named('build') | Provider of a task managed by Gradle in the current TaskContainer |
| **TaskReference** | gradle.includedBuild('product').task(':app:run') | Reference to a task in an included build |
| **ProjectDependency** | project(':library') | Dependency on a project within the same build |
| **ModuleDependency** | 'com.example:library:1.0' | Module coordinates subject to resolution/substitution |

**TaskReference** lets you create task dependencies without exposing the included build's Task object to the root. It **cannot be used as a TaskProvider to call configure/get/outputs** on the task in the other build.

### 3.3. Valid Syntax in Groovy DSL

~~~groovy
tasks.register('runProduct') {
    dependsOn gradle.includedBuild('product').task(':app:run')
}
~~~

Or explicit method-call style:

~~~groovy
tasks.register('runProduct') {
    dependsOn(
        gradle.includedBuild('product').task(':app:run')
    )
}
~~~

Both express the same meaning: task runProduct depends on task **:app:run** in included build product.

### 3.4. Valid Syntax in Kotlin DSL

~~~kotlin
tasks.register("runProduct") {
    dependsOn(gradle.includedBuild("product").task(":app:run"))
}
~~~

This directly mirrors Groovy. Pass the **TaskReference** as an argument to dependsOn without retrieving a Task object from the included build.

### 3.5. Main Properties of IncludedBuild

The **IncludedBuild** API provides:

- **name**: the included build's name.
- **projectDir**: the root directory of the included build.
- **task(path)**: reference to a task within that build.

**gradle.includedBuilds** returns the collection of included builds known to the current build. Do not confuse this list with **allprojects**, **subprojects**, or projects belonging to another included build.

### 3.6. When Names Do Not Match

If you write:

~~~groovy
gradle.includedBuild('unknown-build').task(':help')
~~~

without having included a build named unknown-build, Gradle may throw **UnknownDomainObjectException** from includedBuild(name). This error means **the build name does not exist**, not that Gradle's help task is missing.

Therefore, when debugging, check settings.gradle and the **includeBuild name** before checking the task path.

---

## 4. Two Layers of Task Paths: CLI and IncludedBuild.task

This is the most important rule to avoid referencing the wrong task.

Suppose composite root includes **product**, and product includes subproject **app**.

### 4.1. Path Used on the CLI from Composite Root

~~~bash
./gradlew :product:app:run
~~~

Meaning:

~~~text
:product   = build path/name of the included build
:app       = project path inside the product build
:run       = task name in project app
~~~

### 4.2. Path Passed to IncludedBuild.task

~~~groovy
gradle.includedBuild('product').task(':app:run')
~~~

Inside **task(':app:run')**, the path is already evaluated **relative to the root of included build product**, as an absolute project task path. **Do not add the product prefix a second time**.

Wrong:

~~~groovy
gradle.includedBuild('product').task(':product:app:run')
~~~

Because included build product does not have a child project **:product** inside its own hierarchy.

### 4.3. Root Task of an Included Build

Build **tools** has a root task named writeStamp.

CLI from composite root:

~~~bash
./gradlew :tools:writeStamp
~~~

API in root build script:

~~~groovy
gradle.includedBuild('tools').task(':writeStamp')
~~~

A mnemonic: **CLI needs the build prefix**, whereas **IncludedBuild.task() already knows the build prefix via includedBuild(name)**.

### 4.4. When an Included Build Has Multiple Subprojects

If **product/settings.gradle** has:

~~~groovy
rootProject.name = 'product'
include 'app', 'shared'
~~~

Task **:shared:compileJava** in the product build is referenced from root by:

~~~groovy
gradle.includedBuild('product').task(':shared:compileJava')
~~~

and on the CLI:

~~~bash
./gradlew :product:shared:compileJava
~~~

This example only runs if shared applies the Java plugin and task compileJava actually exists.

### 4.5. Do Not Grab Subprojects Across Builds with project()

Wrong:

~~~groovy
dependencies {
    implementation project(':product:app')
}
~~~

**:product:app** is a build-tree path for CLI, not a project path belonging to the root build. To consume a library from an included build, rely on **external module coordinates + dependency substitution**. To run one of its tasks, use **TaskReference**.

---

## 5. Runnable Lab: Composite Root + tools + product

The lab has three Gradle builds: **composite-root** (orchestrating build), **tools** (root-only included build with file write/verify tasks), and **product** (included build with a Java 17 app subproject).

The two included builds are **task-independent**. The product Java app does not read the file created by tools, so root can depend on both without imposing ordering between them. This is intentional to clarify **dependsOn** semantics.

### 5.1. Directory Structure

~~~text
composite-task-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── tools/
│   ├── settings.gradle
│   └── build.gradle
└── product/
    ├── settings.gradle
    ├── build.gradle
    └── app/
        ├── build.gradle
        └── src/main/java/lab/app/Main.java
~~~

The **Wrapper** must be generated by Gradle or taken from a trusted project; it is a real file required to run **./gradlew**. Do not fabricate gradle-wrapper.jar. JDK 17 must be available or toolchain auto-provisioning configured; the lab below assumes JDK 17 is present.

### 5.2. composite-task-lab/settings.gradle

~~~groovy
rootProject.name = 'composite-task-lab'

includeBuild 'tools'
includeBuild 'product'
~~~

Do not replace **includeBuild** with **include 'tools', 'product'**, as that creates a multi-project build with a different architecture.

### 5.3. tools/settings.gradle

~~~groovy
rootProject.name = 'tools'
~~~

This build has root project tools and requires no subprojects.

### 5.4. tools/build.gradle

~~~groovy
plugins {
    id 'base'
}

def stampFile = layout.buildDirectory.file(
    'generated/stamp.txt'
)

tasks.register('writeStamp') {
    group = 'verification'
    description = 'Create a deterministic text stamp'

    outputs.file(stampFile)

    doLast {
        def file = stampFile.get().asFile
        file.parentFile.mkdirs()
        file.setText('STAMP_OK', 'UTF-8')
        println 'Tools: stamp created'
    }
}

tasks.register('validateStamp') {
    group = 'verification'
    description = 'Verify the generated stamp'

    dependsOn tasks.named('writeStamp')
    inputs.file(stampFile)

    doLast {
        def actual = stampFile.get().asFile.getText('UTF-8')
        if (actual != 'STAMP_OK') {
            throw new GradleException('Unexpected stamp content')
        }
        println 'Tools: stamp verified'
    }
}
~~~

Explanation:
- **writeStamp** is a root task of included build tools, using Gradle **layout.buildDirectory.file** rather than hardcoding an output path from the root.
- **outputs.file** declares the output so Gradle applies proper up-to-date checks.
- **validateStamp** depends on writeStamp **within the same tools build**, establishing clear internal ordering.
- **inputs.file** declares the data validateStamp reads.
- No project in the composite root directly accesses the Task object of tools.

File generated inside the tools build:

~~~text
tools/build/generated/stamp.txt
~~~

Exact contents:

~~~text
STAMP_OK
~~~

On a clean run with no prior output, writeStamp prints:

~~~text
Tools: stamp created
~~~

On subsequent runs, **writeStamp may be UP-TO-DATE** and no longer print that line. **validateStamp** can still print:

~~~text
Tools: stamp verified
~~~

Do not compare the entire Gradle console output byte-for-byte because UP-TO-DATE states and task order can vary by environment.

### 5.5. product/settings.gradle

~~~groovy
rootProject.name = 'product'

include 'app'
~~~

**app** is a subproject belonging to included build product. This build can be opened/run standalone via a locally installed Gradle or its own Wrapper if provided; the composite root wrapper does not automatically generate Wrapper files inside product.

### 5.6. product/build.gradle

~~~groovy
plugins {
    id 'base'
}
~~~

This is a minimal root build script for product. Subproject app applies the application plugin itself.

### 5.7. product/app/build.gradle

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}

application {
    mainClass = 'lab.app.Main'
}
~~~

The **application plugin** creates **:app:run** inside included build product. **options.release=17** ensures a Java 17 target. Core plugins require no Maven Central access.

### 5.8. product/app/src/main/java/lab/app/Main.java

~~~java
package lab.app;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("App: composite build OK");
    }
}
~~~

Valid Java 17 class with no imports outside the JDK. Filename, package, and mainClass match.

### 5.9. composite-task-lab/build.gradle

~~~groovy
plugins {
    id 'base'
}

def stampValidation = gradle.includedBuild('tools')
        .task(':validateStamp')

def appClasses = gradle.includedBuild('product')
        .task(':app:classes')

def appRun = gradle.includedBuild('product')
        .task(':app:run')

tasks.register('runProduct') {
    group = 'verification'
    description = 'Run the Java app in included build product'

    dependsOn appRun

    doLast {
        println 'Root: product run complete'
    }
}

tasks.register('verifyIncludedBuilds') {
    group = 'verification'
    description = 'Verify tools stamp and compile product app'

    dependsOn stampValidation, appClasses

    doLast {
        println 'Root: verification complete'
    }
}

tasks.register('fullDemo') {
    group = 'verification'
    description = 'Run both composite orchestration tasks'

    dependsOn tasks.named('verifyIncludedBuilds'),
              tasks.named('runProduct')

    doLast {
        println 'Root: full demo complete'
    }
}
~~~

Key takeaways:
- **appRun, appClasses, stampValidation** are TaskReferences, not Project/Task objects.
- **runProduct** depends on product's :app:run task.
- **verifyIncludedBuilds** depends on tools' :validateStamp task **and** product's :app:classes task.
- **fullDemo** depends on two root tasks; it never attempts to configure internal tasks of product or tools.
- The product app does not depend on the file created by tools, so there is no data race when the two branches run in parallel.

### 5.10. Running an Included Build Task Directly from Root

From composite-task-lab:

~~~bash
./gradlew :tools:writeStamp
~~~

When output does not yet exist, task stdout:

~~~text
Tools: stamp created
~~~

Creates tools/build/generated/stamp.txt containing **STAMP_OK**.

Run:

~~~bash
./gradlew :tools:validateStamp
~~~

Task stdout on successful verification:

~~~text
Tools: stamp verified
~~~

Run the application:

~~~bash
./gradlew :product:app:run
~~~

Exact Java main stdout:

~~~text
App: composite build OK
~~~

Gradle also prints task logs and BUILD SUCCESSFUL; the three stdout blocks above show only lines printed by the lab's code.

### 5.11. Running a Root Task Referencing an Included Build

~~~bash
./gradlew runProduct
~~~

Meaningful output lines:

~~~text
App: composite build OK
Root: product run complete
~~~

Because runProduct **dependsOn appRun**, the Java app runs before the root doLast. Gradle task name logs will also appear, omitted from the two illustrative lines.

### 5.12. Running a Root Task Depending on Two Included Builds

~~~bash
./gradlew verifyIncludedBuilds
~~~

Observed output includes (with no ordering guarantee between the product compile branch and stamp validation):

~~~text
Tools: stamp verified
Root: verification complete
~~~

**Root: verification complete** is printed after both dependencies succeed. Task **:product:app:classes** prints no Main stdout because it only compiles classes rather than running the app.

From a clean state, tools writeStamp will also print **Tools: stamp created**, and Gradle displays compilation task logs.

### 5.13. Running the Full Demo

~~~bash
./gradlew fullDemo
~~~

Lines from root/app/tools code can include:

~~~text
Tools: stamp verified
App: composite build OK
Root: verification complete
Root: product run complete
Root: full demo complete
~~~

**Do not treat the snippet above as a mandatory stdout order**: the two root prerequisite tasks of fullDemo and their dependencies may be scheduled by Gradle in a different order, especially if parallel execution is enabled. What is guaranteed is that **Root: full demo complete** prints only after both dependent root tasks have succeeded.

### 5.14. Windows PowerShell

From composite-task-lab:

~~~powershell
.\gradlew.bat :tools:writeStamp
.\gradlew.bat :tools:validateStamp
.\gradlew.bat :product:app:run
.\gradlew.bat runProduct
.\gradlew.bat verifyIncludedBuilds
.\gradlew.bat fullDemo
~~~

Java sources and Groovy build scripts are identical on Windows. If the machine reports no JDK 17 toolchain found, run **.\gradlew.bat -q javaToolchains** to inspect installations; do not alter task paths to fix a JDK issue.

### 5.15. Compiling Main.java Standalone with javac

To confirm the Java code does not depend on Gradle, from the lab root:

Linux/macOS:

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 \
    -d out product/app/src/main/java/lab/app/Main.java
java -cp out lab.app.Main
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out product\app\src\main\java\lab\app\Main.java
java -cp out lab.app.Main
~~~

Exact stdout:

~~~text
App: composite build OK
~~~

This is a **standalone runnable** Java 17 program. It verifies source code and output, but **does not prove composite task references are configured properly**; that must be verified using the Gradle commands.

---

## 6. How Do dependsOn, mustRunAfter, and shouldRunAfter Differ?

### 6.1. dependsOn Creates a Task Dependency

~~~groovy
tasks.register('runProduct') {
    dependsOn gradle.includedBuild('product').task(':app:run')
}
~~~

When requesting runProduct, Gradle must include :app:run in the graph. If :app:run depends on compileJava/classes, those prerequisites are also executed.

### 6.2. mustRunAfter Is Only an Ordering Constraint

Gradle's Task API accepts a **TaskReference** for task ordering:

~~~groovy
tasks.register('announce') {
    mustRunAfter gradle.includedBuild('product').task(':app:run')

    doLast {
        println 'Announcement task completed'
    }
}
~~~

If **announce** and **product :app:run** are both present in the task graph, Gradle forces announce to run after appRun. However, running:

~~~bash
./gradlew announce
~~~

does not pull appRun into the graph merely because of mustRunAfter. To ensure the app necessarily runs before announce, use **dependsOn**.

### 6.3. shouldRunAfter Is Softer

~~~groovy
tasks.register('announce') {
    shouldRunAfter gradle.includedBuild('product').task(':app:run')
}
~~~

It indicates an ordering preference when both tasks are scheduled; Gradle can ignore this preference in some scheduling situations, e.g., to avoid a deadlock/cycle when a soft constraint cannot be satisfied.

**shouldRunAfter does not pull another task into the graph**. Never use it to ensure a producer file exists.

### 6.4. Two Dependencies Have No Ordering Between Each Other

~~~groovy
tasks.register('verifyIncludedBuilds') {
    dependsOn(
        gradle.includedBuild('tools').task(':validateStamp'),
        gradle.includedBuild('product').task(':app:classes')
    )
}
~~~

Gradle guarantees verifyIncludedBuilds only runs after both tasks. **It does not guarantee the tools task runs before the product task or vice versa.**

That is why the lab designed the two branches not to share data. If product truly needed output generated first by tools, merely listing both in dependsOn of a root task **is not sufficient to model a direct input→output dependency between them**.

### 6.5. When Task B Needs Output from Task A in Another Build

Do not build a chain of dependsOn at the root and treat it as an artifact dependency. Better options:

- Package the output as a **module/artifact published or exposed by the included build via dependency substitution**, when it is a library or component with coordinates.
- Place tool generation and consumer in the same build, using **TaskProvider/Provider<File>** or a consumable configuration with producer provenance.
- Create a well-managed contract artifact/repository with version, hash, inputs, and lifecycle, rather than pointing arbitrarily into the other build's build/ directory.
- If two-stage orchestration is truly required, use a CI workflow with explicit stage dependencies while still defining output artifacts and consumer fetch locations; **do not invoke two Gradle commands sequentially inside an Exec task and assume you have full task dependencies**.

Important: **IncludedBuild.task(path) is a reference for scheduling, not an API to export file outputs** to consumers.

### 6.6. finalizedBy and Cleanup

Gradle provides Task.finalizedBy to attach cleanup/finisher tasks. However, with an included build, do not treat a TaskReference like a Task object where you can attach arbitrary finalizers inside the included build. If tools itself needs cleanup, define and configure cleanup **inside tools/build.gradle**. Root can invoke a valid entrypoint task of tools; the included build manages its internal lifecycle.

---

## 7. Using gradle.includedBuilds When Multiple Builds Are Needed

### 7.1. Listing Included Builds

Gradle API:

~~~groovy
def builds = gradle.includedBuilds
~~~

Returns the collection of **IncludedBuild** instances known to the current build. Do not confuse with **subprojects** or the entire nested project hierarchy.

### 7.2. Referencing the Same Task Path Across All Included Builds

Gradle docs show the Groovy spread operator example. In the lab, every Gradle build has the core **help** task:

~~~groovy
tasks.register('helpIncluded') {
    group = 'help'
    dependsOn gradle.includedBuilds*.task(':help')
}
~~~

Kotlin DSL:

~~~kotlin
tasks.register("helpIncluded") {
    dependsOn(gradle.includedBuilds.map { it.task(":help") })
}
~~~

Run:

~~~bash
./gradlew helpIncluded
~~~

The purpose is to demonstrate **mapping IncludedBuild → TaskReference**. Included builds' help tasks may print multiple blocks of help output; that is normal.

### 7.3. Do Not Use a Task Name Existing Only in One Build for All Builds

Design error:

~~~groovy
tasks.register('runEverything') {
    dependsOn gradle.includedBuilds*.task(':app:run')
}
~~~

In the lab, **tools** has no :app subproject and no :app:run. When Gradle resolves/executes task references, the tools build will report **task path not found**. To run :app:run, select only **gradle.includedBuild('product')**.

### 7.4. When Task Names Differ

~~~groovy
tasks.register('verifyExplicit') {
    dependsOn(
        gradle.includedBuild('tools').task(':validateStamp'),
        gradle.includedBuild('product').task(':app:classes')
    )
}
~~~

Explicit declarations are better when builds have different structures. Do not rely on wildcard task names expecting builds lacking the task to silently skip them.

### 7.5. Do Not Use gradle.includedBuilds as a Filesystem Scanner

This collection reflects only builds included in the invocation/settings. It **does not scan all subdirectories** or discover undeclared Gradle projects. If a new repository needs orchestration, include it properly in settings and ensure a unique build path.

---

## 8. Task Paths, Build Paths, and Namespace Collisions

### 8.1. Task Paths Have Two Frames of Reference

| Purpose | Example | Interpretation |
| --- | --- | --- |
| Include directory | includeBuild 'product' | Directory path from settings |
| Build path/name | product | Identity of included build in the build tree |
| Internal project path | :app | Subproject of product |
| Internal task path | :app:run | Task of project :app inside product |
| Build-tree CLI path | :product:app:run | Full path from composite root |
| IncludedBuild API | includedBuild('product').task(':app:run') | Name + internal task path, no repeated prefix |

### 8.2. Root Tasks and Included Root Tasks Can Share the Same Name

Root has **:help**, and tools also has **:help**. They are two separate task identities:

~~~bash
./gradlew :help
./gradlew :tools:help
~~~

In the API:

~~~groovy
gradle.includedBuild('tools').task(':help')
~~~

does not return the root help task. This is intentional: task paths are scoped by build identity.

### 8.3. Collision When Included Build Name Matches a Root Subproject

Example root:

~~~groovy
include 'tools'
includeBuild 'tools-build'
~~~

If tools-build were given build name tools, its namespace would collide with root project :tools. Use:

~~~groovy
includeBuild('tools-build') {
    name = 'aux-tools'
}
~~~

and then reference **gradle.includedBuild('aux-tools')**.

### 8.4. CLI Abbreviations Do Not Replace Identity

Gradle supports abbreviating build/project/task paths in some situations when unambiguous. However, in scripts/CI, use **fully qualified paths** and **exact names** so automation stays stable as repositories add new tasks.

Preferred example:

~~~bash
./gradlew :product:app:run
~~~

rather than abbreviated names in automation.

---

## 9. Task Reference vs. Dependency Substitution

Composite builds are often introduced alongside **dependency substitution**: the consumer build declares a dependency by **group:name:version**, and Gradle automatically uses the project from an included build instead of a published artifact when coordinates match.

This is **completely different** from a root task depending on a task of an included build.

### 9.1. When You Need to Execute Work

~~~groovy
tasks.register('runProduct') {
    dependsOn gradle.includedBuild('product').task(':app:run')
}
~~~

The goal is to **execute a task**, not place product classes onto the root's compiler classpath.

### 9.2. When You Need Code from an Included Build

In a root consumer build with the Java plugin, e.g.:

~~~groovy
dependencies {
    implementation 'org.example:shared-utils:1.0'
}
~~~

If settings includes a build whose project has **group='org.example'** and **project.name='shared-utils'**, Gradle can replace the module dependency with the local project via default substitution.

**Do not use**:

~~~groovy
dependencies {
    implementation project(':shared-utils')
}
~~~

if shared-utils is only an **included build**, not a subproject in the same build. That generally throws **UnknownProjectException**.

### 9.3. Minimal Substitution Example (Separate Scenario)

Conceptual layout:

~~~text
consumer/
├── settings.gradle
└── build.gradle
shared-utils/
├── settings.gradle
└── build.gradle
~~~

**shared-utils/settings.gradle**:

~~~groovy
rootProject.name = 'shared-utils'
~~~

**shared-utils/build.gradle**:

~~~groovy
plugins {
    id 'java-library'
}

group = 'org.example'
version = '1.0'
~~~

**consumer/settings.gradle**:

~~~groovy
rootProject.name = 'consumer'
includeBuild '../shared-utils'
~~~

**consumer/build.gradle**:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation 'org.example:shared-utils:1.0'
}
~~~

This is a **dependency substitution fragment**, lacking source files and therefore not a standalone runnable app. It illustrates that **module coordinates** are used for code dependencies. For real use, the producer must have class code, the consumer must have Java source needing the dependency, and both builds must have compatible plugins.

### 9.4. Explicit Dependency Substitution When Coordinates Differ

Gradle usually infers substitution from **project.group:project.name**. If published coordinates do not match, you can declare in **consumer settings.gradle**:

~~~groovy
includeBuild('../shared-utils') {
    dependencySubstitution {
        substitute module('org.example:shared-api') using project(':')
    }
}
~~~

This is an alternative fragment; do not use it concurrently alongside another includeBuild for the same path from the previous example. **project(':')** here belongs to the included build configured inside the substitution block, not the root consumer.

### 9.5. TaskReference Is Not an Artifact Dependency

There is no valid syntax such as:

~~~groovy
dependencies {
    implementation gradle.includedBuild('shared-utils').task(':jar')
}
~~~

to replace a full Java library dependency. TaskReference has no group/name/version, API/runtime variants, or transitive dependency metadata. For library code, use module coordinates or same-build project dependencies; to run a task, use TaskReference inside dependsOn.

### 9.6. Build Logic Plugins Also Have Their Own Boundary

For instance, to use a convention plugin defined in an included build, declare in **settings.gradle**:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}
~~~

Then a project applies the plugin via **plugins { id 'org.example.conventions' }** if the included plugin build exposes that plugin id. This is **plugin resolution**, not the root invoking an arbitrary task in build-logic.

Do not manually add a task dependency on build-logic:jar just for the plugins DSL to find the plugin; Gradle has its own plugin resolution mechanism.

---

## 10. How to Inspect the Task Graph Properly

### 10.1. Verify Included Builds Were Recognized

From the composite root:

~~~bash
./gradlew projects
~~~

Gradle documentation/console shows builds/projects included according to version. If unsure of task names, invoke help or tasks on the included build directly via the CLI build-tree path.

~~~bash
./gradlew :tools:tasks --all
./gradlew :product:app:tasks --all
~~~

In the lab, you should see **writeStamp** and **validateStamp** in tools, and **run**, **classes**, and **compileJava** in product app.

### 10.2. Verify Task Existence Before Assuming Order

~~~bash
./gradlew :tools:help
./gradlew :product:app:help
~~~

These two commands verify build-tree path resolution succeeds; they do not prove :app:run executes or that the stamp is created.

### 10.3. Inspect the Graph with `--dry-run`

~~~bash
./gradlew runProduct --dry-run
./gradlew verifyIncludedBuilds --dry-run
./gradlew fullDemo --dry-run
~~~

**--dry-run does not execute actions**: it only displays tasks that will be scheduled. No new stamp.txt is written, no real Java Main stdout appears, and no new bytecode is emitted.

### 10.4. Run for Real with `--info`

~~~bash
./gradlew runProduct --info
./gradlew verifyIncludedBuilds --info
~~~

**--info** lets you inspect task scheduling, up-to-date checks, and Java toolchain selection. When sharing logs externally, scrub sensitive information if real builds contain internal repository credentials/paths.

### 10.5. Verify Independence of Included Builds

Command:

~~~bash
./gradlew :tools:validateStamp
~~~

does not need to run the product app. Command:

~~~bash
./gradlew :product:app:run
~~~

does not need to run tools writeStamp. This is by design in the lab: both included builds are orchestrated by root when needed, yet are not coupled together by unnecessary artifact data graph edges.

### 10.6. Use `--exclude-task` with Full Path

Gradle docs note that when excluding an included build task from the CLI, use the **fully qualified task path**. For example:

~~~bash
./gradlew fullDemo --exclude-task :product:app:run
~~~

**This is purely an investigative experiment**, not a way to verify fullDemo works properly; when excluding an essential task, the run no longer meets the goal of running the application. Do not put --exclude-task into CI to hide a failing task.

---

## 11. Independent Configuration: Which Properties Are Not Shared?

Gradle docs emphasize that included builds **are configured independently**. A root build does not implicitly push repositories, pluginManagement, dependency versions, or custom build properties from root gradle.properties into included builds.

### 11.1. Repositories and Plugin Management

If tools/product need external dependencies, each build needs appropriate repositories/configuration. For instance, putting **repositories { mavenCentral() }** only in root does not automatically give an included build Maven Central.

Similarly, plugin IDs/version catalogs in root do not automatically become the version catalog of another included build. To share policies, use convention plugins or explicitly governed configuration.

### 11.2. gradle.properties

Custom properties in **root gradle.properties** do not automatically appear in included builds. Properties passed via **-P** on the command line can propagate down the composite per Gradle semantics; special Gradle runtime properties apply invocation-wide under their own rules.

Do not make an included build implicitly depend on a variable that only one developer has in root gradle.properties. Document each build or use approved shared environment/plugin mechanisms.

### 11.3. TaskReference Does Not Break Configuration Boundaries

An expression like:

~~~groovy
gradle.includedBuild('product').task(':app:run')
~~~

does not grant root permission to modify:

- product's application.mainClass.
- compileJava.options.release inside product.
- product.repositories.
- Test task maxHeapSize of the included build.
- Output directory of task app:run.

To change those, edit **product**'s build script/plugins or design an extension/convention/plugin applied on that side. Respecting configuration boundaries keeps composite builds independent and preserves opportunities for caching/parallelism.

### 11.4. Composite Root Does Not Always Need Source Code

A root build that only orchestrates tasks may apply only the **base** plugin, like in the lab. It does not need compileJava, an implementation configuration, or application.mainClass. Avoid applying the Java plugin to the root solely to create orchestration tasks for included builds.

### 11.5. Security Boundaries

If included builds fetch plugins from plugin repositories or run arbitrary Gradle tasks, they execute build logic with the current environment's permissions. **includeBuild is not a security sandbox**. Verify trust in included build repositories and avoid passing unnecessary credentials.

TaskReference is merely a scheduling mechanism and does not audit the contents of the source build.

---

## 12. When Multiple Included Builds Have Tasks with the Same Name

### 12.1. Same Task Name, Different Builds

Suppose tools and product root both have task **:help**. Use:

~~~groovy
tasks.register('allHelp') {
    dependsOn(
        gradle.includedBuild('tools').task(':help'),
        gradle.includedBuild('product').task(':help')
    )
}
~~~

Gradle distinguishes them by each IncludedBuild's identity. Identical task names cause no collision when build paths are unique.

### 12.2. Pattern for a Common Task

~~~groovy
tasks.register('helpIncluded') {
    dependsOn gradle.includedBuilds*.task(':help')
}
~~~

Only appropriate when all included builds have task path **:help**. For custom tasks like **:validateStamp**, do not fan out across all builds if some builds do not define that task.

### 12.3. Using map/filter to Select Builds by Name

Example in root Groovy DSL:

~~~groovy
def selected = gradle.includedBuilds.findAll {
    it.name in ['tools', 'product']
}

tasks.register('selectedHelp') {
    dependsOn selected.collect { it.task(':help') }
}
~~~

This is a lab fragment using the IncludedBuild.name API; every selected build has help. This pattern helps when a monorepo has many included builds and root only wants to orchestrate a subset following a declared policy.

**Do not use build directory globs** to guess names of un-included builds; that is not Gradle included-build discovery.

---

## 13. Orchestrating Publishing, Verification, and Release Tasks

### 13.1. Creating a Root Verification Entrypoint

Root can depend on Test/check tasks of included builds:

~~~groovy
tasks.register('checkComposite') {
    group = 'verification'

    dependsOn(
        gradle.includedBuild('tools').task(':validateStamp'),
        gradle.includedBuild('product').task(':app:check')
    )
}
~~~

In the lab, **:app:check** is a lifecycle task from the application project's Java plugin. **It may run no tests** because the lab has no src/test/java. Thus checkComposite succeeding does not prove unit test coverage exists; it only confirms existing tasks completed as configured.

### 13.2. Do Not Assume Every Included Build Has :check

An included build might apply only a custom plugin and lack the :check task you expect. Writing **gradle.includedBuilds*.task(':check')** when one build lacks :check will fail the build. List explicit paths for each included build per its known verification contract.

### 13.3. CI Can Invoke the Root Entrypoint

For example:

~~~bash
./gradlew verifyIncludedBuilds
./gradlew runProduct
~~~

CI does not have to cd into each included directory when root tasks declare dependencies clearly. However, root tasks must be reviewed to ensure they pull in the intended tests/builds/artifacts; an orchestration task missing a dependency can report green while skipping a build.

### 13.4. Publishing from Multiple Builds

Gradle docs show a pattern where a root task depends on the same publish task path across all included builds:

~~~groovy
tasks.register('publishDeps') {
    dependsOn gradle.includedBuilds*.task(
        ':publishMavenPublicationToMavenRepository'
    )
}
~~~

**This is an illustrative example from the docs**, not runnable in the lab because tools and product do not apply maven-publish or define publications/repositories. In real usage, each included build must have the right task path, credentials, and release policy.

**Publishing multiple builds is not an atomic transaction**. If one included build publishes successfully and another fails, you can end up in a partially released state. You need versioning, repository staging/promotion, checksums, rollback/cleanup strategies, and CI controls.

### 13.5. Task Reference Does Not Transfer Output Files

Even though root does:

~~~groovy
dependsOn gradle.includedBuild('tools').task(':writeStamp')
~~~

that only guarantees the task executes before the dependent root task. If root wants to read the stamp file, there must still be a properly declared **input contract/path or artifact mechanism**. Do not assume TaskReference exposes an **outputFile** or **archiveFile** property through the IncludedBuild API.

A durable output-sharing solution is having the producer publish a versioned library/artifact with the consumer using a module dependency/substitution, or placing producer/consumer tasks in the same build using the Provider API. Do not rely on raw paths into the other build's directory as a stable API.

---

## 14. Performance, Caching, and Configuration

### 14.1. Included Builds Maintain Independence

Each included build keeps its own settings/repositories/build logic, and Gradle can configure/execute the task graphs of multiple builds within one invocation. This lets you organize a monorepo by domain/ownership, though including too many builds unnecessarily adds overhead.

### 14.2. TaskReference Does Not Force Eager Task Realization

**IncludedBuild.task(path)** gives a TaskReference for Gradle to wire a task dependency. It is not equivalent to the root calling **otherProject.tasks.getByName(...)** and eagerly realizing Task objects. This is the right pattern when root only orchestrates.

### 14.3. Configuration Cache

When configuration cache is enabled, avoid unsupported patterns like arbitrarily reading mutable Gradle/Project models inside **doLast** or performing cross-project configuration. Creating TaskReferences during the configuration phase as in the lab and passing them to **dependsOn** is the cleaner design.

Example of what NOT to do:

~~~groovy
tasks.register('runProduct') {
    doLast {
        // Not the right way to run a task in an included build.
        gradle.includedBuild('product').task(':app:run')
    }
}
~~~

That line inside doLast merely requests a reference; **it does not schedule or execute the task** because by the time a task action runs, the task graph is already fixed. The right way is **dependsOn reference** during configuration.

### 14.4. Incremental and UP-TO-DATE

In the tools task, **outputs.file(stampFile)** gives Gradle output metadata for up-to-date checking. Running writeStamp multiple times will not necessarily reprint “stamp created”. Therefore, when verifying the lab, inspect task states and file contents, not just doLast stdout.

### 14.5. Parallel Execution and Ordering

If a root task depends on two independent included builds, Gradle can execute those branches in varying order or in parallel when possible. Never treat log order as an API and never rely on “Gradle happened to run tools before product” for correctness.

### 14.6. One Included Build Appearing in Multiple Composite Invocations

Gradle documentation warns that multiple composite invocations running concurrently while including the same build can cause project locking issues; do not assume Gradle shares a global lock for a shared included build across separate invocations. CI should coordinate workspaces and state to prevent multiple independent jobs/processes from writing to the same included build directory simultaneously.

### 14.7. Do Not Run Gradle Inside Gradle When an API Exists

Antipattern:

~~~groovy
tasks.register('runProduct') {
    doLast {
        exec {
            commandLine './gradlew', ':product:app:run'
        }
    }
}
~~~

This creates a nested Gradle invocation, adds overhead, complicates caching/parallel scheduling/error propagation, and fails to express a real task dependency. For composite tasks, an official API exists: use **dependsOn gradle.includedBuild(...).task(...)**.

The antipattern is also OS-dependent and may fail on Windows. Never use it in the lab scripts.

---

## 15. Complete Kotlin DSL for Root and Settings

To switch the lab to Kotlin DSL, the build structure stays the same while each settings.gradle/build.gradle is replaced with settings.gradle.kts/build.gradle.kts. **Never leave both Groovy and Kotlin settings files in the same directory with conflicting contents**.

### 15.1. Root settings.gradle.kts

~~~kotlin
rootProject.name = "composite-task-lab"

includeBuild("tools")
includeBuild("product")
~~~

### 15.2. Root build.gradle.kts

~~~kotlin
plugins {
    base
}

val stampValidation =
    gradle.includedBuild("tools").task(":validateStamp")

val appClasses =
    gradle.includedBuild("product").task(":app:classes")

val appRun =
    gradle.includedBuild("product").task(":app:run")

tasks.register("runProduct") {
    group = "verification"
    description = "Run the Java app in product included build"

    dependsOn(appRun)

    doLast {
        println("Root: product run complete")
    }
}

val verifyIncludedBuilds = tasks.register(
    "verifyIncludedBuilds"
) {
    group = "verification"
    dependsOn(stampValidation, appClasses)

    doLast {
        println("Root: verification complete")
    }
}

val runProduct = tasks.named("runProduct")

tasks.register("fullDemo") {
    dependsOn(verifyIncludedBuilds, runProduct)

    doLast {
        println("Root: full demo complete")
    }
}

tasks.register("helpIncluded") {
    dependsOn(
        gradle.includedBuilds.map { it.task(":help") }
    )
}
~~~

**TaskReferences** in Kotlin DSL can be passed directly into dependsOn without casting to TaskProvider.

### 15.3. tools/build.gradle.kts

~~~kotlin
plugins {
    base
}

val stampFile = layout.buildDirectory.file(
    "generated/stamp.txt"
)

val writeStamp = tasks.register("writeStamp") {
    group = "verification"
    outputs.file(stampFile)

    doLast {
        val file = stampFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText("STAMP_OK", Charsets.UTF_8)
        println("Tools: stamp created")
    }
}

tasks.register("validateStamp") {
    group = "verification"
    dependsOn(writeStamp)
    inputs.file(stampFile)

    doLast {
        val actual = stampFile.get().asFile.readText(
            Charsets.UTF_8
        )
        if (actual != "STAMP_OK") {
            throw GradleException("Unexpected stamp content")
        }
        println("Tools: stamp verified")
    }
}
~~~

### 15.4. product/settings.gradle.kts

~~~kotlin
rootProject.name = "product"

include("app")
~~~

### 15.5. product/app/build.gradle.kts

~~~kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
    options.encoding = "UTF-8"
}

application {
    mainClass = "lab.app.Main"
}
~~~

product/build.gradle.kts can simply be:

~~~kotlin
plugins {
    base
}
~~~

The Java source **product/app/src/main/java/lab/app/Main.java** does not change; run **./gradlew runProduct** and **./gradlew fullDemo** just as with Groovy DSL.

### 15.6. Renaming an Included Build in Kotlin DSL

~~~kotlin
includeBuild("tools") {
    name = "aux-tools"
}
~~~

Then root build.gradle.kts uses **gradle.includedBuild("aux-tools")** instead of "tools", and CLI uses **:aux-tools:writeStamp**.

---

## 16. Troubleshooting by Error Message and Symptom

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| **Included build not found** | Wrong name or missing includeBuild | Check settings and included build name |
| **UnknownDomainObjectException** at includedBuild(name) | No IncludedBuild with that name | Use exact build path/name or configure includeBuild |
| **Task not found** in product | task(':product:app:run') repeated build prefix | Change to task(':app:run') |
| **Task not found :app:run** | product did not include app or lacks application plugin | Check product/settings.gradle, app/build.gradle |
| **project(':product:app') does not exist** | Confusing composite with multi-project | Use IncludedBuild task reference or module coords/substitution |
| **Cannot resolve implementation project(':tools')** | tools is an included build, not a subproject | Use external coordinates if code is needed |
| Root task runs yet included task does not | Used shouldRunAfter instead of dependsOn or called reference in doLast | Put dependsOn in task configuration |
| TaskReference lacks configure() | It is not a TaskProvider | Configure the task inside its own included build |
| TaskReference lacks outputs.files | Does not expose Task object/outputs | Use an artifact contract or project dependency |
| FullDemo outputs appear in different order | Two independent dependencies | Never rely on log order; model true data dependencies |
| Stamp does not print “created” second time | Task UP-TO-DATE | Check file contents or clean outputs purposefully |
| Missing Main stdout when running :app:classes | classes only compiles | Run :app:run |
| App JDK/toolchain not found | Missing JDK 17 or resolver | Install toolchain or configure provisioning |
| CLI :product:app:run fails | Wrong build path or project/task path | Run :product:app:tasks --all |
| Build name collision | Included path collides with root project or another included build | Rename includeBuild name |
| `--include-build` on CLI yet script cannot find name | Included build not configured as expected | Use stable settings includeBuild with proper name |
| Plugin in build-logic does not resolve | Plugin build not included in pluginManagement phase | Put pluginManagement.includeBuild in settings |
| CI root has Maven Central yet included lacks it | Builds have independent configs | Configure repositories in each build |
| Root project property invisible in included | Custom gradle.properties not shared | CLI -P / environment / convention plugin per policy |
| gradle.includedBuilds*.task(':publish') fails | One included build lacks that task name | Select explicit known task paths |
| Build accidentally runs two included builds sequentially | No real dependency edge between them | Do not rely on observed order; model artifact dependency |
| Output file does not appear in root | TaskReference only schedules, does not expose outputs | Publish artifact or define clear contract |
| Nested Gradle invocation causes cache/lock issues | Exec running Gradle inside Gradle | Use TaskReference in a single invocation |
| Composite jobs overwrite same output directory | Shared included build across parallel invocations | CI workspace isolation / controlled locks |
| Included build code missing from compile classpath | Task dependency is not a module dependency | Use group:name:version and substitution |
| Renaming build breaks CLI | Hardcoded old path | Update includedBuild(name) and CI references |
| gradle.tasks.named(':product:app:run') not found | Local TaskContainer does not manage included tasks | gradle.includedBuild('product').task(':app:run') |

### 16.1. Effective Debugging Sequence

1. Check composite root **settings.gradle** has includeBuild pointing to the right directory.
2. Confirm the included build has its own **settings.gradle** and desired project path.
3. Run **./gradlew :product:app:tasks --all** to verify the task exists.
4. Use the fully qualified CLI path to run the task directly.
5. Translate the task path to **includedBuild(name).task(':internal:path')**.
6. Verify root uses **dependsOn** rather than mustRunAfter/shouldRunAfter.
7. Run **--dry-run** to inspect the graph, then run for real to verify stdout/artifacts.
8. If the error involves classpath/dependencies, use dependency substitution instead of adding a task reference.
9. If the error involves task output/data dependencies, design a producer/consumer contract rather than adding two independent prerequisites.
10. Check build name collisions, toolchains, and configuration isolation if issues persist.

---

## 17. Practice Exercises with Answers

### Exercise 1 — Included Build vs. Subproject

Root settings:

~~~groovy
includeBuild 'product'
~~~

Can you write **implementation project(':product')**?

**Answer:** No, unless the root also happens to have a real subproject named :product. includeBuild does not add product to the root Project hierarchy. For code dependencies use external coordinates/substitution; for tasks use IncludedBuild.task.

### Exercise 2 — Exact Path

CLI from root is **:product:app:run**. What must you write in the API?

**Answer:** **gradle.includedBuild('product').task(':app:run')**, without repeating the product prefix.

### Exercise 3 — Included Root Task

CLI is **:tools:writeStamp**. API?

**Answer:** **gradle.includedBuild('tools').task(':writeStamp')**.

### Exercise 4 — Can TaskReference Configure JavaExec?

**Answer:** No. It is not a TaskProvider or Task object; configure **app:run** inside product/app/build.gradle or a convention plugin applied there.

### Exercise 5 — Root dependsOn Two Included Tasks

Is A guaranteed to run before B?

**Answer:** No. What is guaranteed is that the root dependent task runs after both once both succeed. Independent dependencies have no ordering guarantee relative to each other.

### Exercise 6 — Does mustRunAfter Pull a Task into the Graph?

**Answer:** No. It only enforces ordering when both tasks are present in the graph. dependsOn is what creates a task dependency.

### Exercise 7 — Is shouldRunAfter a Hard Guarantee?

**Answer:** No. It is softer than mustRunAfter and can be ignored when needed.

### Exercise 8 — One Build Lacks :publish

Can you invoke **gradle.includedBuilds*.task(':publish')**?

**Answer:** Only if every included build actually defines :publish. Never assume a custom task exists in all builds.

### Exercise 9 — Does TaskReference Provide Output Files to Consumers?

**Answer:** No. IncludedBuild.task returns a scheduling reference. If artifacts must cross a build boundary, use a proper dependency/artifact contract or restructure.

### Exercise 10 — Does CLI `--dry-run` Create the Stamp File?

**Answer:** No. Dry-run only displays task scheduling. You must run for real to produce outputs.

### Exercise 11 — What Does Java Class Main Print?

With unchanged lab sources, run **./gradlew :product:app:run**.

**Answer:** Java stdout prints **App: composite build OK**.

### Exercise 12 — Why Does :product:app:classes Not Print Java Main?

**Answer:** classes/compileJava only compiles sources without executing the main method. Run :app:run.

### Exercise 13 — How Does includeBuild Differ from include?

**Answer:** includeBuild adds a separate Gradle build; include adds a project to the current build. They have distinct project/task namespaces and configurations.

### Exercise 14 — Build Name Rename

Root settings sets **includeBuild('tools') { name = 'aux-tools' }**. API?

**Answer:** **gradle.includedBuild('aux-tools').task(':writeStamp')**. CLI path **:aux-tools:writeStamp**.

### Exercise 15 — Shared Repository Config?

If root declares Maven Central, does product automatically get Maven Central?

**Answer:** No. Included builds are configured independently; product needs its own repositories if it uses external modules.

### Exercise 16 — How Should a Plugin Build Be Included?

**Answer:** If using a plugin from an included build in the plugins DSL, Gradle docs recommend including the plugin build inside **pluginManagement** in settings; no need to manually depend on a plugin jar task.

### Exercise 17 — Code Dependency vs. Task Dependency

Root wants to use a class from an included build in compileJava.

**Answer:** Declare a dependency by **group:name:version** with composite substitution; not a standalone **dependsOn includedBuild.task(':jar')**.

### Exercise 18 — Can Another Build's Configuration Be Mutated?

Can root calling a TaskReference to product:run change product's JDK to 21?

**Answer:** No. TaskReference does not expose configuration. Product manages its own toolchains and tasks.

### Exercise 19 — Included Build Outside Root

**includeBuild('../shared-tools')** is resolved relative to what?

**Answer:** The directory containing root settings.gradle(.kts).

### Exercise 20 — Multiple Composite CI Jobs Using One Included Build Directory

Anything to watch out for?

**Answer:** Yes. Gradle docs warn that shared included builds across parallel Gradle invocations can experience locking conflicts. Use workspace isolation or appropriate CI synchronization.

### Exercise 21 — Composite Task Succeeds Without Running Tests

**Answer:** Check whether the root task dependsOn actual test/check tasks. Calling only :app:classes as in the lab proves compilation, not that unit/integration tests exist or pass.

### Exercise 22 — When Not to Use Cross-Build TaskReference?

**Answer:** When the goal is consuming a versioned artifact/module, needing transitive metadata/variants, or modeling input/output properties. Use a dependency model/production contract instead of overusing task scheduling.

---

## 18. Pre-Merge CI Checklist

- [ ] Included build is properly declared with **includeBuild** in settings.
- [ ] Included build has its own settings file and valid project/task hierarchy.
- [ ] Build name/path does not collide with root project paths or other included builds.
- [ ] Task reference uses **gradle.includedBuild(name).task(':internal:path')**.
- [ ] Build prefix is not duplicated in the path passed to task(...).
- [ ] CLI invocations from root use fully qualified build-tree paths.
- [ ] **TaskReference** is not confused with Task/TaskProvider.
- [ ] Root tasks use **dependsOn** for mandatory work.
- [ ] **mustRunAfter/shouldRunAfter** are not used in place of dependsOn.
- [ ] Two independent prerequisite tasks are not assumed to run in a fixed order.
- [ ] Cross-build task outputs use an artifact/data contract rather than raw paths.
- [ ] Cross-build code consumption uses coordinates/substitution.
- [ ] **project(':included-build:module')** is not used across build boundaries.
- [ ] **otherProject.tasks** is not accessed to configure included builds.
- [ ] Nested Gradle invocations via Exec are avoided when TaskReference suffices.
- [ ] Root repositories/gradle.properties are not assumed to be shared.
- [ ] Plugin builds are included in pluginManagement when needed.
- [ ] Every task path in gradle.includedBuilds mapping exists in the selected builds.
- [ ] Task graph was inspected with dry-run, then actually executed.
- [ ] Java toolchains and Gradle Wrapper are compatible with the CI runner.
- [ ] Tests actually execute if a root task is named verify/check.
- [ ] Tasks declare inputs/outputs for incremental/up-to-date behavior.
- [ ] CI does not use the same included build directory across uncoordinated concurrent jobs.
- [ ] Build name/settings changes are reflected in scripts/CI.
- [ ] Task orchestration is not treated as proof that dependency substitution worked.
- [ ] BUILD SUCCESSFUL with no tests is not treated as quality sign-off.

## Official Gradle Documentation

- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): includeBuild, task CLI, gradle.includedBuild(...).task(...), gradle.includedBuilds, dependency substitution, build identity, and limitations.
- [Gradle — IncludedBuild API](https://docs.gradle.org/current/javadoc/org/gradle/api/initialization/IncludedBuild.html): name, projectDir, and task(path) returning TaskReference.
- [Gradle — Gradle API](https://docs.gradle.org/current/javadoc/org/gradle/api/invocation/Gradle.html): includedBuild(String), getIncludedBuilds(), build identity.
- [Gradle — Task API](https://docs.gradle.org/current/javadoc/org/gradle/api/Task.html): dependsOn, mustRunAfter, shouldRunAfter, TaskReference in dependencies/ordering.
- [Gradle — Structuring Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds_intermediate.html): comparing multi-project and included builds/build-logic.
- [Gradle — Dependency Substitution](https://docs.gradle.org/current/userguide/resolution_rules.html): module coordinates, project substitution, and variant-aware resolution.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): JavaExec task run and mainClass.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Java version selection via toolchains.
- [Gradle — Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): JDK and Gradle Wrapper versions.

**Conclusion:** For one build to orchestrate a task in another included build, use **gradle.includedBuild('build-name').task(':internal-path')** and pass the **TaskReference** to **dependsOn**. Clearly distinguish **build-tree paths on the CLI** from **internal task paths**, and never treat TaskReference like a TaskProvider to read outputs or mutate configuration in the other build. When you need **code/artifact dependencies**, use dependency substitution or an appropriate artifact contract; when you need to **execute work**, use a task reference. A well-structured composite build keeps builds independently configured and expresses proper relationships in the graph rather than relying on command order or directory placement.
