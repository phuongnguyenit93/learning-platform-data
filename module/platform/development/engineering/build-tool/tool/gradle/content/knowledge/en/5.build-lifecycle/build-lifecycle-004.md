# How Gradle Determines Which Projects Participate in a Build

## 1. Learning objectives

In a Java repository with many directories, the mere existence of a source directory or a **build.gradle** file does not mean that directory automatically becomes a Gradle project. Gradle needs to know **which build is being started**, **where the root project is**, and **which child projects are declared to participate**. This decision happens primarily during the **initialization phase**, before tasks are selected and run.

After this lesson, you will be able to:

- Describe the order in which Gradle locates settings, creates the **Settings** object, declares **ProjectDescriptor** instances, and then creates the corresponding **Project** objects.
- Distinguish **root project**, **subproject**, **project path**, **project directory**, **build script**, and **included build**.
- Use **settings.gradle** or **settings.gradle.kts** to declare projects accurately and locate directories when the physical layout does not match logical names.
- Explain why **include()** differs from **includeBuild()**, and why "being included in the build" does not mean "all tasks of that project run".
- Diagnose a project not appearing in **projects**, missing directories, wrong project paths, or running Gradle from the wrong starting point.

## 2. The big picture: what does Gradle decide and when?

Invoking **./gradlew** does not simply scan for every **build.gradle** file beneath the current directory. Gradle organizes its work into three fundamental phases:

~~~text
Command ./gradlew ...
       |
       v
INITIALIZATION
  - Identify active build and settings.gradle(.kts)
  - Create and run the Settings object
  - Identify root project, subprojects, included builds
  - Create descriptors/objects for participating projects
       |
       v
CONFIGURATION
  - Apply build scripts, plugins, and task configuration
  - Analyze task requests and dependency relationships
  - Build the task execution plan
       |
       v
EXECUTION
  - Execute necessary tasks according to the plan
  - Compile, test, package... if requested
~~~

**This lesson focuses on initialization.** The question of this step is **"Which projects exist in the structure of the running build?"**. Only at configuration/execution does the question become **"Which tasks need to be configured and executed?"**.

For example, a build has three projects **:**, **:core**, and **:cli**; when running **:cli:run**, Gradle does not automatically run every task of all three projects. It runs task **run** and the tasks/dependencies actually needed, which may include compiling **:core** when **:cli** depends on **:core**.

Gradle has optimizations like **configuration cache**; when the cache is valid, how configuration is re-processed can differ. What remains constant is that **the project structure of a build is declared by settings**, rather than decided by a random scan of all source directories.

## 3. Where it starts: Gradle finds the build and settings

### 3.1. The settings file defines the build structure

A root Java build typically looks like:

~~~text
my-workspace/
├── settings.gradle              # Groovy DSL
├── build.gradle                 # Root configuration (may be unnecessary)
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── library/
│   └── build.gradle
└── application/
    └── build.gradle
~~~

Projects using **Kotlin DSL** typically have **settings.gradle.kts** and **build.gradle.kts** instead of the two files with the **.gradle** extension. Choose the DSL used by the repository; do not create two settings files describing two competing build layouts in the same root.

In the standard model, Gradle identifies the build's settings file and evaluates its contents. **Settings** declares which projects will be created in the build. The **build.gradle** file at root or in subprojects focuses on **configuring plugins, dependencies, and tasks**, not as the standard mechanism for adding projects to the participation list.

### 3.2. A root project is always present

When constructing a build structure, Gradle always has a **root project**, with the special project path **:**. If settings writes:

~~~groovy
rootProject.name = 'my-workspace'
~~~

then the root project name is **my-workspace**. This **name** differs from the **project path**: the root still has path **:**, and does not become **:my-workspace**.

If **rootProject.name** is not set, Gradle usually infers the name from the root directory. Setting an explicit name keeps the build stable when CI checkout directories change. A simple single-module project can run without an explicit settings file, but multi-project builds should have **settings.gradle(.kts)** to express the structure accurately.

### 3.3. The command execution directory is not always the root project

You can run commands inside the root or inside a subproject. Gradle resolves the build/settings appropriate to the starting directory and CLI options; therefore, when investigating issues, always check the **working directory**, settings path, and task path. Use **-p** (or **--project-dir**) to select the starting project directory when needed:

~~~bash
./gradlew -p ./application tasks
~~~

This example command only makes sense when the path **./application** actually exists and fits the build structure. In CI scripts, the least ambiguous approach is to switch to the directory containing the build's Wrapper/settings and invoke tasks using absolute paths along the project hierarchy, such as **:application:build**.

If a subdirectory has its own **settings.gradle(.kts)**, it may be an independent build; distinguish it from a subproject belonging to the root build under consideration.

## 4. `Settings.include()`: the logical list of projects participating in the build

### 4.1. Simple declaration

Example physical structure:

~~~text
shop/
├── settings.gradle
├── build.gradle
├── catalog/
│   └── build.gradle
└── checkout/
    └── build.gradle
~~~

**settings.gradle** (Groovy DSL):

~~~groovy
rootProject.name = 'shop'
include 'catalog', 'checkout'
~~~

Equivalent in Kotlin DSL in **settings.gradle.kts**:

~~~kotlin
rootProject.name = "shop"
include("catalog", "checkout")
~~~

Logical build structure:

~~~text
:             root project "shop"
├── :catalog  subproject "catalog"
└── :checkout subproject "checkout"
~~~

To check instead of guessing:

~~~bash
./gradlew projects
~~~

The **projects** task prints the list of declared projects in the running build. This is a clearer signal than merely seeing folders in a file manager.

### 4.2. `include()` takes a project path, not a filesystem path

This is the easiest point to confuse. The argument to **include()** is a **project path** in the Gradle hierarchy, using colons **:** as hierarchy separators:

~~~groovy
include ':services:inventory'
~~~

Gradle understands that project **:services:inventory** has parent project **:services**. If the parent project was not declared separately, Gradle also creates the corresponding descriptor for the parent. By default convention:

~~~text
:services            -> <root>/services
:services:inventory  -> <root>/services/inventory
~~~

Do **not** write a path like **include 'services/inventory'** treating slashes as project hierarchy separators. The correct way to express the Gradle relationship is **:services:inventory**.

In Gradle 9.0 and later, an included project's directory must **exist and be writable** when checked; this is a stricter constraint than in older versions. When configuring include **:services:inventory**, ensure intermediate directories are also created under root when descriptors use default locations. Do not accidentally create empty projects by mistyping a project path.

### 4.3. A directory with `build.gradle` does not automatically become a project

Suppose a repository has:

~~~text
repo/
├── settings.gradle
├── core/build.gradle
├── demo/build.gradle
└── tools/build.gradle
~~~

With:

~~~groovy
rootProject.name = 'repo'
include ':core', ':demo'
~~~

The root/subproject list of the main build contains **:**, **:core**, **:demo**; the **tools/** directory is not automatically added just because **tools/build.gradle** exists. To make it participate, you must explicitly declare **include ':tools'** (if it truly belongs to the same build). If **tools** has independent settings and is linked via **includeBuild**, Gradle manages it completely differently: that is an included build, see Section 8.

Practical takeaway: when wanting to know which projects participate, **read the settings file first**, then verify with **projects**. Do not use the result of **find build.gradle** as Gradle's source of truth.

## 5. `ProjectDescriptor`: mapping logical names to directories and build scripts

When processing **include()**, Gradle creates a descriptor for each project. Through **ProjectDescriptor**, settings can specify **name**, **projectDir**, and **buildFileName**. Distinguish these concepts:

| Property / concept | Meaning | Example |
| --- | --- | --- |
| **Project path** | Logical address with **:** inside the build, used to select projects/tasks and declare dependencies. | **:cli**, **:services:api** |
| **Project name** | Short name of the project in the hierarchy. | **cli**, **api** |
| **projectDir** | Filesystem directory containing the project and serving as the base to find the build script. | **apps/console/** |
| **buildFileName** | Name of the project's build script, defaulting by DSL to **build.gradle** or **build.gradle.kts**. | **build.gradle** |
| **Root project path** | Always the **:** symbol for the corresponding build. | **:** |

### 5.1. Changing `projectDir` when the directory does not match the logical name

Suppose you want project path **:cli** while the source code lives at **apps/console/**:

~~~text
repo/
├── settings.gradle
├── build.gradle
└── apps/
    └── console/
        └── build.gradle
~~~

**settings.gradle**:

~~~groovy
rootProject.name = 'repo'
include ':cli'
project(':cli').projectDir = file('apps/console')
~~~

Now **:cli** is the logical project; its build file resides at **apps/console/build.gradle**. There is no need to create **repo/cli/** just because the project name is **:cli**, because the descriptor changed **projectDir**.

This is especially useful when repo layout is constrained by functional groups, historical directory names, or monorepo conventions, while Gradle project names need to remain stable.

### 5.2. Changing `buildFileName` when needed

For example, a project has a custom build script named **library.gradle**:

~~~groovy
include ':library'
project(':library').projectDir = file('components/library')
project(':library').buildFileName = 'library.gradle'
~~~

Gradle then looks for **components/library/library.gradle** for project **:library**. This is just a customization example; normally you should use the default filenames so IDEs, tools, and team members recognize them easily.

### 5.3. Name, path, and directory are not interchangeable

Within the same build, **:cli** is the logical path used in:

~~~groovy
dependencies {
    implementation project(':cli')
}
~~~

However, **project(':cli')** is only valid if **:cli** has actually been included. The path **apps/console/** is a filesystem location and cannot be substituted directly into **project(':...')** with **/** slashes. If a project changes its name or logical path, you must audit places referencing tasks and dependencies by path.

## 6. Runnable Java 17 example: one root and two subprojects

The following example creates a build named **discovery-lab**, with library **:engine** and application **:cli**. The application files live in **apps/console/** while the project path is declared as **:cli**.

### 6.1. Project structure

~~~text
discovery-lab/
├── settings.gradle
├── build.gradle
├── gradlew                         # Generated by Gradle Wrapper
├── gradlew.bat                     # Generated by Gradle Wrapper
├── gradle/wrapper/...              # Generated by Gradle Wrapper
├── engine/
│   ├── build.gradle
│   └── src/main/java/demo/engine/Greeting.java
└── apps/
    └── console/
        ├── build.gradle
        └── src/main/java/demo/cli/Main.java
~~~

Wrapper files can be generated with the **gradle wrapper** command when Gradle CLI is installed on the machine, then committed to the repository. Once the Wrapper exists, use **./gradlew** on Unix or **.\gradlew.bat** on Windows instead of relying on a global Gradle installation.

### 6.2. `settings.gradle` decides which projects exist

~~~groovy
rootProject.name = 'discovery-lab'

include ':engine', ':cli'
project(':cli').projectDir = file('apps/console')
~~~

After initialization, Gradle has **three projects** in the main build:

- **:** is the root project, directory **discovery-lab/**.
- **:engine** has directory **engine/**.
- **:cli** has directory **apps/console/**.

If you remove the line **include ':engine', ':cli'**, the two source folders can still exist on disk, but they will not automatically become subprojects of the main build.

### 6.3. Root `build.gradle`

~~~groovy
plugins {
    id 'base'
}
~~~

The **base** plugin provides some common lifecycle tasks at root; the demo does not apply the Java plugin to root because root only coordinates the two modules. Each module declares its appropriate plugin.

### 6.4. Library module `:engine`

**engine/build.gradle**:

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

**engine/src/main/java/demo/engine/Greeting.java**:

~~~java
package demo.engine;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        return "Xin chào, " + name + " từ engine!";
    }
}
~~~

The library exposes the **Greeting.message** method. This module does not need **main**; it is packaged into a JAR for other projects to use.

### 6.5. Application module `:cli` in `apps/console`

**apps/console/build.gradle**:

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':engine')
}

application {
    mainClass = 'demo.cli.Main'
}
~~~

**apps/console/src/main/java/demo/cli/Main.java**:

~~~java
package demo.cli;

import demo.engine.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message("Gradle"));
    }
}
~~~

**implementation project(':engine')** is a **project dependency**. It relies on the logical path **:engine**, allowing Gradle to place the library's appropriate outputs onto the application's classpath and schedule the related compilation steps. It **does not** add a new project to the build; adding projects was already done in settings.

### 6.6. Run and observe with Gradle

In the **discovery-lab/** directory, once the Wrapper and suitable JDK are ready:

**Linux/macOS:**

~~~bash
./gradlew projects
./gradlew :engine:tasks --all
./gradlew :cli:dependencies --configuration runtimeClasspath
./gradlew :cli:run
./gradlew :cli:build
~~~

**Windows PowerShell:**

~~~powershell
.\gradlew.bat projects
.\gradlew.bat :engine:tasks --all
.\gradlew.bat :cli:dependencies --configuration runtimeClasspath
.\gradlew.bat :cli:run
.\gradlew.bat :cli:build
~~~

Observations:

1. **projects** lists root **discovery-lab**, **:engine**, and **:cli**. Even though **:cli**'s files are in **apps/console/**, the task path is still **:cli:run**.
2. **:engine:tasks --all** lists tasks of the library; it does not automatically include other projects.
3. **:cli:dependencies** shows that **:cli** depends on project **:engine** in the runtime classpath.
4. **:cli:run** runs Java main; the stdout printed by the program itself is:

~~~text
Xin chào, Gradle từ engine!
~~~

Gradle logs may contain extra lines about tasks, versions, execution time, or caches; those are not fixed stdout of the program itself.

5. **:cli:build** runs the tasks needed to build the application module and its related dependencies. If there are no errors, Gradle reports **BUILD SUCCESSFUL**. That does not mean every task of every project was run.

### 6.7. Cross-checking Java independently of Gradle

The Java code above uses only the Java standard library. You can compile and run it directly with **javac/java** to verify that the output is not Gradle-specific behavior:

~~~bash
mkdir -p out
javac --release 17 -d out engine/src/main/java/demo/engine/Greeting.java apps/console/src/main/java/demo/cli/Main.java
java -cp out demo.cli.Main
~~~

The exact printed line remains:

~~~text
Xin chào, Gradle từ engine!
~~~

On Windows PowerShell, you can create the folder with **New-Item -ItemType Directory -Force out** and run the two **javac/java** commands with the same arguments using **/** or **\** in paths. Manual compilation confirms the Java code is valid; however, to verify **Gradle discovers the right projects**, you must use **projects** and the declared task paths.

## 7. A project being in the build differs from a task being selected

Two decisions that are easily merged into one:

- **Project discovery:** projects are brought into the build hierarchy via settings, such as **:engine** and **:cli**.
- **Task selection:** after configuration, Gradle decides which tasks execute based on the user-invoked task, plugins, and dependency relationships.

Example:

~~~bash
./gradlew projects
./gradlew :engine:compileJava
./gradlew :cli:run
./gradlew :cli:build --dry-run
~~~

**projects** shows the structure; **:engine:compileJava** targets only the engine task and its mandatory prerequisites; **:cli:run** needs engine's output; **--dry-run** shows planned tasks without executing task actions.

In a multi-project build, short names like **build**, **test**, and **tasks** follow task selection rules relative to the current project and its subtree. Therefore, in CI or long-lived documentation, explicit paths like **:cli:build** or **:engine:test** usually avoid confusion compared to bare names.

A project present in the build does not necessarily have a **test** task: it only has the tasks provided/registered by its plugins and build script. The root build with the **base** plugin in the example does not automatically become a Java module.

**Task dependencies** should not be used to sneakily replace project declarations. Gradle must know a project exists from settings before **project(':engine')** in the application's dependencies can reference it successfully.

## 8. `include()` and `includeBuild()`: two different structures

### 8.1. Multi-project build: `include()`

~~~groovy
rootProject.name = 'customer-service'
include ':api', ':domain', ':storage'
~~~

Three subprojects belong to **the same build** under root **customer-service**. They share one settings model, can reference one another via **project(':domain')**, and have project paths in the same hierarchy.

### 8.2. Composite build: `includeBuild()`

~~~groovy
rootProject.name = 'customer-service'
include ':api', ':domain'

includeBuild '../shared-build'
~~~

This is an **illustrative snippet**, only valid if **../shared-build** actually contains an independent Gradle build with suitable settings/root. The **includeBuild** call takes **the root directory path of another build**, not a project path like **:domain**.

An **included build** has its own settings, root project, and subprojects. It participates in a **composite build** to share build logic or allow dependency substitution across builds. It **does not automatically turn into a subproject of root customer-service**, so you cannot by default use **project(':shared-build')** in the main build merely because you called **includeBuild**.

Comparison:

| Perspective | **include(':module')** | **includeBuild('directory')** |
| --- | --- | --- |
| Added entity | Subproject belonging to the same root build | An independent Gradle build |
| Argument | Project path using **:** | Filesystem path to the included build root |
| Settings source | Same settings file as the main build | Included build has its own settings/model |
| Dependency addressing | Usually uses **project(':module')** | Uses composite dependency substitution or build-logic integration mechanisms |
| How to inspect | **./gradlew projects** of the main build | Composite configuration, included builds, and corresponding task paths |
| Common use case | Multiple modules of the same product/repo | Testing a library under active development, using dedicated build logic |

**includeBuild('build-logic')** often appears in projects using convention plugins; while **pluginManagement { includeBuild('build-logic') }** is a pattern using an included build to provide plugins during plugin resolution. These cases serve to organize build logic and must be distinguished from **include(':build-logic')**, which turns it into a normal subproject.

The **buildSrc/** directory also receives special handling for build logic in Gradle. Do not assume that every **buildSrc/** or **build-logic/** directory is an application subproject; check settings and the corresponding Gradle mechanism.

### 8.3. What about `pluginManagement` and `dependencyResolutionManagement`?

The settings file often also contains:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = 'example'
include ':api', ':domain'
~~~

**pluginManagement** controls how plugins are resolved, while **dependencyResolutionManagement** controls how repositories/dependency policies are provided. These two blocks **do not declare additional projects by themselves**. It is the calls to **include** and **includeBuild** (or equivalent logic in settings) that determine the structural members of the build.

Do not confuse **includeBuild** inside plugin management with automatically adding a Java project to run tests or publish artifacts.

## 9. Structure can depend on settings logic, but must be predictable

The settings file is a Groovy/Kotlin script, so conditions or logic can be used to decide inclusion. The following Groovy DSL example only includes the **optional-tools** module when the directory exists:

~~~groovy
rootProject.name = 'conditional-lab'

if (file('optional-tools').isDirectory()) {
    include ':optional-tools'
}
~~~

This example **does not automatically scan all modules**; the settings logic explicitly specifies the condition for adding one module. However, a build structure varying by filesystem state can result in local and CI having different project lists. Use dynamic logic only if the product truly requires it; when a build is used by CI and multiple developers, an **intentional, verifiable include list** is generally easier to maintain.

If an inclusion decision depends on environment variables, Gradle parameters, or generated files, ensure that source is controlled and documented. The presence or absence of Java source files under a folder is not a signal Gradle automatically uses to identify projects.

## 10. Common errors and how to diagnose them properly

| Symptom | Most immediate cause to check | Resolution |
| --- | --- | --- |
| Folder **payment/build.gradle** exists, but **projects** does not show **:payment** | Missing **include ':payment'** or running a different build | Check the actual build's **settings.gradle(.kts)** and run **./gradlew projects** |
| **Project with path ':engine' could not be found** | Wrong project path, missing include, or renamed project | Check names/paths via **projects**, fix **include** or **project(':engine')** reference |
| **The project directory ... does not exist or is not writable** | Descriptor points to a missing/unwritable directory, especially Gradle 9+ | Check **projectDir**, create the proper directory or fix mapping, resolve permissions |
| **:cli:run** has no **run** task | Project is included but **application** plugin is not applied or task has a different name | Read **apps/console/build.gradle**, run **:cli:tasks --all** |
| Task runs on a "different" module than expected | Used bare task name or invoked from another project | Use full task path like **:cli:build** |
| **:services:api** also introduces **:services** | Including a hierarchical project path creates a parent project descriptor | Check both parent directory and layout organization |
| Files live in **apps/console/** while project path is **:cli** | **projectDir** was mapped away from default | This can be intentional; use **:cli** when invoking tasks/dependencies |
| **includeBuild('../tools')** yet **project(':tools')** does not exist | Included build differs from subproject | Connect via composite build mechanisms or use **include** if wanting the same project hierarchy |
| Plugin fails to download while project structure is fine | Plugin repository/credentials/network error during configuration | Check **pluginManagement**, proxy, plugin version; do not blindly edit include |
| Different machines see different projects | Settings has conditions based on files, env, or parameters | Document settings inputs, unify structure, and test on CI |
| Running in a subdirectory shows an unfamiliar root | Selected another build with its own settings or wrong **-p** | Check starting directory, Wrapper, and settings of the right root |

### 10.1. Practical troubleshooting sequence

~~~text
Missing project or wrong task call?
             |
             v
1. Confirm the directory running the Wrapper and build root
             |
             v
2. Open settings.gradle(.kts) of that build
             |
             v
3. Find rootProject.name, include, includeBuild
             |
             v
4. Match project paths against projectDir/buildFileName
             |
             v
5. Verify actual directories exist and are writable
             |
             v
6. Run ./gradlew projects
             |
             v
7. Run ./gradlew :project-path:tasks --all
             |
             v
8. Inspect the project's tasks, plugins, and dependencies
~~~

For example, **:project-path:tasks** in step 7 is a placeholder notation; in real usage replace it with a path from **projects** such as **:cli:tasks**. Do not rely on the presence of a **build.gradle** file to conclude that a project has been registered.

### 10.2. Do not "fix" errors by adding `include` indiscriminately

Repositories may contain multiple independent builds, code-generation-only modules, test fixture folders, or convention plugins. Adding all of them with **include** can produce misconfigured projects, conflicting tasks, or dependency cycles. When a folder does not appear in **projects**, first determine whether that folder **should be a subproject of the current build or an included build / external tool**.

Editing settings affects the shared project hierarchy: when changing paths, do not forget to update **project(':...')** references, task paths in CI, and IDE/build publication configurations that rely on project names.

## 11. Observation exercises and self-check questions

### Exercise A: An ignored folder

Create a root with **settings.gradle**, folders **alpha/** and **beta/**, both containing **build.gradle**. Initially, settings only contains:

~~~groovy
rootProject.name = 'lab'
include ':alpha'
~~~

Run **./gradlew projects**. Then add **include ':beta'** and run again. Note the difference in the project list. You will see that **the existence of a build script alone is not enough to become a subproject**.

### Exercise B: Decoupling project path from directory

In the **discovery-lab** practice project, replace **:cli**'s `projectDir` with a path to a different real directory, move the sources and build script there, and re-run **:cli:run**. As long as the project path is kept and configured accurately, the task invocation remains **:cli:run**. Explain in your own words why the source path changed while the project path did not.

### Exercise C: Reading the task graph

Use:

~~~bash
./gradlew :cli:build --dry-run
~~~

Identify which tasks from **:engine** appear when building **:cli**. Compare with **./gradlew projects** to demonstrate that the list of **participating projects** and the list of **tasks to run** are two different layers of information.

### Self-check questions

1. Primarily in which phase does Gradle determine root/subprojects?
2. If **settings.gradle** has **include ':service:api'**, what are the project path and default directory of API?
3. What does **project(':cli').projectDir = file('apps/console')** change, and what stays the same?
4. What is the fundamental difference between **include(':lib')** and **includeBuild('lib-build')**?
5. Why can an existing folder with **build.gradle** still fail to appear in **projects**?
6. If **:cli:run** runs successfully while **:engine:test** does not run, does that mean **:engine** is not participating in the build?
7. When changing a project path, which references should be checked?

**Suggested answers:** (1) **initialization**; (2) path **:service:api**, default directory **service/api** under root, parent project **:service** is also described; (3) changes the physical directory, while path **:cli** stays the same; (4) adding a subproject in the same build versus adding an independent build in a composite build; (5) not included yet or running a different build; (6) no, a project can participate without its test task needing to run; (7) project dependencies, task paths, CI scripts, plugin configurations, and related IDE settings.

## 12. Key takeaways

**Settings defines structure**, **build scripts configure projects**, and **the task graph decides what work runs**. The root project always has path **:**; subprojects must be explicitly declared via **include()** (or equivalent settings logic). **Project path** uses **:** to identify nodes in the logical tree; **projectDir** indicates the physical location and can be mapped away from the default. **includeBuild()** attaches an independent build into a composite build, rather than turning it into a subproject of the root.

When a module "disappears" in Gradle, the three highest-value actions are **reading settings of the right build**, **running ./gradlew projects**, and **comparing ProjectDescriptor/paths against real directories**. Only after confirming the project exists should you investigate specific plugins, dependencies, and tasks.

### Official reference documentation

- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html)
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html)
- [Gradle — Intro to Multi-Project Builds](https://docs.gradle.org/current/userguide/intro_multi_project_builds.html)
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html)
- [Gradle — Settings API](https://docs.gradle.org/current/javadoc/org/gradle/api/initialization/Settings.html)
- [Gradle — Settings File](https://docs.gradle.org/current/userguide/part4_settings_file.html)
