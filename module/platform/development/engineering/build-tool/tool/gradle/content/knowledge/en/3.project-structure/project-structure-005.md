# Root Project, Subproject, Directory Path, and Gradle Project Path

## 1. Objectives and Big Picture

In Gradle, a *build* can manage a single project or multiple subprojects (*multi-project build*). To understand and configure it properly, distinguish four concepts:

1. **Root project:** the top-level project of a build, serving as the root node of the project tree.
2. **Subproject:** a project declared as a child element within the same build, with its own configuration and tasks.
3. **Directory path (filesystem path):** physical location on disk, such as `/work/shop/app` or `C:\work\shop\app`.
4. **Gradle project path:** logical identifier of a project in the Gradle tree, such as `:`, `:app`, or `:services:billing`; `:` is the hierarchy separator, not a directory separator.

**Core rule:** `settings.gradle` (Groovy DSL) or `settings.gradle.kts` (Kotlin DSL) determines which projects participate in the build and their parent–child relationships. Directory locations normally correspond to project paths by convention, but can be configured differently.

Understanding these distinctions helps you read project layouts in an IDE, write `implementation project(':...')`, run the right tasks, and diagnose `Project with path '...' could not be found` errors.

## 2. One Build, Many Projects: Who Is Root, Who Is Child?

Consider the example project layout:

~~~text
shop/
├── settings.gradle
├── build.gradle
├── app/
│   └── build.gradle
└── catalog/
    └── build.gradle
~~~

Contents of `shop/settings.gradle`:

~~~groovy
rootProject.name = 'shop'
include(':app', ':catalog')
~~~

Gradle constructs the logical project tree:

~~~text
:                    root project, name = shop
├── :app             subproject app
└── :catalog         subproject catalog
~~~

- **Build** is the entire configuration and execution lifecycle encompassing settings, one or more projects, plugins, and tasks.
- **Root project** is still a regular `Project`, capable of having its own plugins, dependencies, tasks, and `build.gradle`. It does not automatically contain all source code of its subprojects.
- **Subproject** is also a `Project`, not merely a "subdirectory". Simply adding a `reports/` directory without declaring it in `settings.gradle` will not create `:reports`.
- In the example above, `:app` and `:catalog` are sibling projects (*siblings*) because both are direct children of `:`. They do not automatically depend on each other's source code or tasks.
- `rootProject.name = 'shop'` sets the **name** of the root project; the root's **project path** is always `:`, never `:shop`.

The root `build.gradle` does not have to exist if the root plays only a coordinating role; `settings.gradle` is what defines the members of a multi-project build. Each subproject can have its own `build.gradle`; plugins applied in one subproject do not automatically apply to the remaining projects.

## 3. Distinguishing Project Name, Project Path, `projectDir`, and Task Path

| Concept | Example | Meaning |
| --- | --- | --- |
| `rootProject.name` | `shop` | Display name and identity of the root build |
| `project.name` of `:app` | `app` | Project name at the current node |
| `project.path` | `:app` or `:services:billing` | Logical address in the Gradle project tree |
| `project.projectDir` | `/work/shop/app` | Physical directory of the project |
| `rootProject.projectDir` / `rootDir` | `/work/shop` | Physical directory of the root project |
| `layout.projectDirectory` | Project's directory | Gradle API providing the project's location for constructing file paths |
| `build.gradle` | `app/build.gradle` | Project configuration script (Groovy DSL) |
| `settings.gradle` | `shop/settings.gradle` | Script declaring the build structure and participating projects |
| Task name | `compileJava` | Name of a task inside a project |
| Task path | `:app:compileJava` | Task identifier: project path + task name |

`:` is the root project path; `:app` is the application project path; `:app:run` is a **task path**, pointing to task `run` in project `:app`. Do not confuse `:app:run` with a subproject named `run` when discussing task execution commands.

**Directory paths and project paths may resemble each other, but they are not identical:**

~~~text
Physical path:       /work/shop/services/billing
Gradle project path: :services:billing
Task path:           :services:billing:build
~~~

On Windows, physical paths use `\`; Gradle project paths still use `:` on every operating system.

## 4. When Does Gradle Construct the Project Tree?

Broadly speaking, Gradle has three phases:

1. **Initialization:** locates/reads `settings.gradle(.kts)`, sets up the root project and `include(...)`d subprojects; creates descriptors and corresponding `Project` objects.
2. **Configuration:** evaluates the relevant `build.gradle(.kts)` files, applies plugins, registers/configures tasks, and prepares the task graph.
3. **Execution:** runs the requested tasks along with required dependent tasks.

This division explains why **placing a `build.gradle` in a directory is not enough to make that directory a subproject**: Gradle must learn about the project through settings before configuring its build script.

For example, in `settings.gradle`:

~~~groovy
rootProject.name = 'shop'
include(':app')
~~~

Even if `catalog/build.gradle` exists, `:catalog` will not participate in the build unless `include(':catalog')` is declared. Conversely, if a project is included without its directory `catalog/` existing yet, Gradle 9.0 and later enforce stricter checks: the project directory must exist and be writable; avoid accidentally creating empty phantom projects.

### Different Roles of the Two Configuration Files

- `settings.gradle` determines *which projects*, the root name, how project paths map to directories, and build-level settings such as plugin management or dependency resolution management.
- Each project's `build.gradle` describes *what that project does*: plugins, dependencies, tasks, compiler/toolchain settings, artifacts, tests, and build options.
- `settings.gradle.kts`/`build.gradle.kts` are the Kotlin DSL variants. The hands-on example below consistently uses Groovy DSL; converting to Kotlin DSL requires adjusting syntax accordingly.

## 5. Java 17 Hands-On Example: Root with App and Library

This example is self-contained and runnable with **JDK 17** and a compatible Gradle installation or Gradle Wrapper. Create this exact structure:

~~~text
structure-demo/
├── settings.gradle
├── build.gradle
├── app/
│   ├── build.gradle
│   └── src/
│       └── main/
│           └── java/
│               └── example/
│                   └── app/
│                       └── Main.java
└── library/
    ├── build.gradle
    └── src/
        └── main/
            └── java/
                └── example/
                    └── library/
                        └── Greeter.java
~~~

### 5.1. Declaring Build Members at the Root

`structure-demo/settings.gradle`:

~~~groovy
rootProject.name = 'structure-demo'
include(':app', ':library')
~~~

The two statements have distinct meanings: `rootProject.name` names the root; `include` declares two subprojects. Both `app/` and `library/` directories must physically exist before running the build.

`structure-demo/build.gradle`:

~~~groovy
plugins {
    id 'base'
}
~~~

Here, the root applies only the `base` plugin for foundational lifecycle tasks; the root **contains no** Java code to compile and does not automatically become a Java project just because child projects contain Java code. This root file can also be omitted for simple examples, but keeping it highlights that root configuration and subproject configuration are separate scopes.

### 5.2. Declaring the Library Project

`structure-demo/library/build.gradle`:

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

`structure-demo/library/src/main/java/example/library/Greeter.java`:

~~~java
package example.library;

public final class Greeter {
    private Greeter() {
    }

    public static String message() {
        return "Hello from library";
    }
}
~~~

The `java-library` plugin provides tasks and configurations tailored for Java libraries. Class `Greeter` is `public`, so the application project can use it when placed on the compile classpath.

### 5.3. Declaring the Application Project

`structure-demo/app/build.gradle`:

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'example.app.Main'
}

dependencies {
    implementation project(':library')
}
~~~

`structure-demo/app/src/main/java/example/app/Main.java`:

~~~java
package example.app;

import example.library.Greeter;

public final class Main {
    public static void main(String[] args) {
        System.out.println(Greeter.message());
    }
}
~~~

The line `implementation project(':library')` declares a **project dependency**: `:app` consumes code/artifacts from `:library`. It does not locate a directory named `library` via manual file opening; Gradle resolves the project path within the build's graph.

Gradle schedules the necessary tasks to compile `:library` before the parts of `:app` that require it. The Java package path `example.library` is **not** a project path: packages use dots and define namespaces in Java code, whereas project paths use colons and define addresses in Gradle.

### 5.4. Running and Verifying

In `structure-demo/`, with a compatible Gradle installed, run:

~~~bash
gradle projects
gradle :app:run --quiet
gradle :library:jar
gradle :app:dependencies --configuration runtimeClasspath
~~~

`stdout` of `gradle :app:run --quiet` alone in this example:

~~~text
Hello from library
~~~

The remaining commands print Gradle information, project lists, tasks, or dependency graphs, so exact log output varies by version and environment.

To use the **Gradle Wrapper**, generate the Wrapper first using an installed Gradle:

~~~bash
gradle wrapper
~~~

Once Wrapper files are generated and saved with the project, use the command matching your OS:

~~~bash
# macOS/Linux
./gradlew :app:run --quiet
./gradlew projects

# Windows (PowerShell or cmd)
gradlew.bat :app:run --quiet
gradlew.bat projects
~~~

The Wrapper ensures teammates and CI run the project's designated Gradle version. It **does not replace a suitable JDK** to run Gradle and compile sources; the Java toolchain configuration above requires JDK 17 to be available or provisioned.

### 5.5. Why Can a Library Task Be Run from the Root?

`gradle :library:jar` uses an absolute task path: it locates project `:library` and executes its `jar` task. `gradle :app:run` locates `:app` and executes the `run` task provided by `application`. You do not need to `cd library` or `cd app` to run each task.

If you run `gradle build` from the root, Gradle applies the task selector `build` across relevant projects in the tree, usually including subprojects that have a task with that name. When you want a specific target, write a **fully qualified task path** such as `:app:build` or `:library:build`. Note that the selected task can still pull in tasks from another project via the dependency graph.

## 6. Deeply Nested Project Paths: Reading Them Like a Tree

Suppose a system has the following directory layout:

~~~text
commerce/
├── settings.gradle
├── apps/
│   └── storefront/
│       └── build.gradle
└── services/
    ├── billing/
    │   └── build.gradle
    └── shipping/
        └── build.gradle
~~~

In `commerce/settings.gradle`:

~~~groovy
rootProject.name = 'commerce'
include(':apps:storefront')
include(':services:billing', ':services:shipping')
~~~

Now the logical project tree is:

~~~text
:
├── :apps
│   └── :apps:storefront
└── :services
    ├── :services:billing
    └── :services:shipping
~~~

Intermediate nodes `:apps` and `:services` are projects in the tree even without their own `build.gradle`. Starting in Gradle 9+, every declared project's directory—including intermediate levels—must exist and be writable. Intermediate projects do not automatically have Java tasks unless a Java plugin is applied to them.

Read `:services:billing` as: from root `:`, go into project `services`, then into child project `billing`. The leading `:` identifies an absolute project path. Some `include` APIs/declarations accept paths without a leading `:`; in task commands and dependency declarations, write `:services:billing` in full for clarity.

Task path examples:

~~~bash
gradle :services:billing:tasks
gradle :services:billing:build
~~~

The second command can succeed only if `:services:billing` has a `build` task (such as one created by `java`, `java-library`, `application`, or `base`). Simply naming a project in settings does not automatically create tasks.

**Parent–child relationship is not a code dependency relationship.** `:services` is a structural parent in the Gradle tree; `:services:billing` does not automatically depend on `:services`'s outputs, nor does `:services:shipping` automatically depend on `:services:billing`. To use another project's library, declare an explicit dependency.

## 7. Project Paths Do Not Have to Match Directory Paths

By default, Gradle maps each segment of a project path to a matching directory segment (relative to the settings/root directory). Sometimes, however, the physical layout differs from the logical name.

For example, suppose you want to keep project path `:library` while storing its sources at `components/shared-library`:

~~~text
structure-demo/
├── settings.gradle
├── app/
│   └── build.gradle
└── components/
    └── shared-library/
        └── build.gradle
~~~

Replace `settings.gradle` from Section 5 with:

~~~groovy
rootProject.name = 'structure-demo'
include(':app', ':library')

project(':library').projectDir = file('components/shared-library')
~~~

Here:

| Item to Look Up | Result |
| --- | --- |
| Library project path | `:library` |
| Project name | `library` |
| Physical project directory | `components/shared-library` |
| Default build script | `components/shared-library/build.gradle` |
| Dependency from app | `implementation project(':library')` |
| Library task path | `:library:jar` |

Crucially, **only where Gradle finds the project contents changes**; you do not need to edit `implementation project(':library')` in `app/build.gradle` if the project path stays the same.

For this example, you must actually **move the entire library directory contents** from `library/` to `components/shared-library/`, including the build script and source code. If you change `projectDir` without the target directory existing, Gradle fails because it cannot find a valid project directory.

You can configure this project descriptor in settings because that is when Gradle determines build membership and locations. Do not attempt to "change `projectDir`" inside arbitrary task code at runtime: project directories are structural metadata established during initialization.

### Renaming Directories vs. Renaming Projects

- Move `library/` to `components/shared-library/` and set `projectDir`: the project path can remain `:library`.
- Change `include(':library')` to `include(':shared')`: the logical project path becomes `:shared`; references to `project(':library')` must be updated accordingly.
- Change `rootProject.name`: the root's name changes, yet the root path remains `:`; project path `:app` does not automatically become `:new-root-name:app`.

Directory names, project names, and artifact names (such as JAR names) can be configured independently. Do not deduce a project path merely by looking at folder names in File Explorer.

## 8. Paths in Build Scripts: Relative to What?

Confusion often arises when build scripts use relative file paths.

| Situation | Example | Base Location to Think Of |
| --- | --- | --- |
| File belonging to current project | `file('src/main/resources')` in `app/build.gradle` | Project directory of `:app` |
| File belonging to root project | `rootProject.file('config/checkstyle.xml')` | Root project directory |
| File via project layout API | `layout.projectDirectory.file('src/main/resources/app.yml')` | Current project's directory |
| Path in settings configuring descriptor | `project(':app').projectDir = file('modules/app')` | Resolved relative to where settings resides |
| Project dependency | `project(':library')` | Project in the Gradle graph, **not** a file on disk |
| Task invoked from CLI | `:app:compileJava` | Task in project `:app`, **not** a directory path |

Relative paths in `app/build.gradle` are typically resolved relative to `:app`'s **project directory**, not the shell working directory where you invoked the command. In settings, paths used to map descriptors should be understood relative to the settings directory.

For instance, when the library is remapped to `components/shared-library`, inside `components/shared-library/build.gradle`, `file('src/main/java')` still points to `components/shared-library/src/main/java`. Writing code that depends on the shell's current working directory, such as `new File('src/main/java')`, leads to unpredictable behavior; prefer `layout.projectDirectory` or `project.file(...)`.

To inspect paths, you can run:

~~~bash
gradle projects
gradle :app:properties
gradle :library:properties
~~~

In the `properties` task output, look for attributes such as `name`, `path`, and `projectDir`. On large projects this prints extensive output, so filter in the terminal if needed.

## 9. Task Paths Differ from Project Paths and Working Directory Effects

At the root of `structure-demo`:

~~~bash
gradle :app:compileJava
gradle :app:build
gradle :library:jar
gradle :app:run --quiet
~~~

These are **fully qualified task paths**, so task selection does not depend on task name abbreviations. For example, `:app:compileJava` consists of project `:app` and task `compileJava`; `:app` alone is just a project path.

By contrast:

~~~bash
gradle build
~~~

is an **unqualified task selector**. When run from the root, Gradle may execute `build` across multiple projects in the tree. Scope also depends on where you invoke Gradle. Special helper tasks like `help` or `dependencies` have narrower selection/display rules, so do not generalize from one command to every command.

A safe tip for automation and CI: use fully qualified task paths, such as `:app:build`, whenever you want an explicit target. Still, running `:app:build` can trigger `:library` tasks because `:app` depends on `:library`; that is a valid execution dependency.

**An easy-to-confuse case:** Java package `example.app`, project path `:app`, class `example.app.Main`, and task path `:app:run` are four identifiers across four different layers. They may share the word "app", but Gradle does not automatically translate between them.

## 10. Project Relationships, Dependencies, and Independent Directories

In `settings.gradle`:

~~~groovy
rootProject.name = 'structure-demo'
include(':app', ':library')
~~~

The `include` call **only establishes membership and paths**. It does not say `:app` uses `:library`'s code. The block:

~~~groovy
dependencies {
    implementation project(':library')
}
~~~

in `app/build.gradle` is what creates the actual dependency between the two projects. Gradle relies on that relationship to resolve published components from the library (such as Java classes) and schedule the needed build tasks.

Do not manually copy JAR files as the default way for two subprojects to exchange code when a project dependency can be used. Project dependencies preserve variant metadata, classpaths, and clean build relationships.

If you have many subprojects, avoid putting a huge `allprojects { ... }` block at the root just for convenience. Consider sharing conventions via dedicated plugins or separate build logic, keeping each project's responsibilities clear and avoiding unnecessary cross-configuration. This keeps builds maintainable, especially when enabling parallel execution, build cache, or configuration cache.

## 11. Multi-Project Builds and Composite Builds Are Not the Same

- **Multi-project build:** a single settings file declares the root and subprojects with `include(':app', ':library')`. Projects share one Gradle tree for that build.
- **Composite build:** a build can incorporate another independent build via `includeBuild('build-logic')` or a similar mechanism. The included build has its own settings, root project, and project tree; it **does not simply become subproject `:build-logic`** of the current root.
- **`buildSrc`:** a special directory Gradle builds automatically to supply build logic to the main build; do not confuse it with an application subproject declared via `include(...)`.

Conceptual example in settings:

~~~groovy
rootProject.name = 'structure-demo'
include(':app', ':library')
includeBuild('build-logic')
~~~

This snippet illustrates structure only: `build-logic/` must be a **valid, separately created and configured Gradle build**. It is not a third sibling project in the sense of `include(':build-logic')`. A composite build has its own naming, dependency substitution, and cross-build task execution semantics; avoid deriving an included build's address from multi-project path rules.

## 12. Common Errors and Diagnostic Checks

### 12.1. `Project with path ':library' could not be found`

**Common causes:** `:library` is not declared with `include` in the current build's settings, or the project was renamed/moved in settings while the dependency still references the old path.

**How to check:**
1. Open the build's actual `settings.gradle(.kts)`.
2. Run `gradle projects` to see the real project paths.
3. Compare against `project(':library')` in `dependencies`.
4. When using composite builds, verify which build owns the relevant project/coordinates.

Do not try to fix this by merely creating an empty `library/` directory while settings still omits the declaration.

### 12.2. Project Is Included, but Gradle Cannot Find Its Directory

**Cause:** The default mapping from `:services:billing` to `services/billing` does not match the actual layout, or the directory does not exist or lacks appropriate permissions. From Gradle 9.0, project directories must exist and be writable.

**Fix:** Create the required directories (including intermediate project directories), or set `project(':services:billing').projectDir = file('actual/path')` in settings. Do not guess directory paths from task paths or Java packages.

### 12.3. Directory and `build.gradle` Exist, Yet `gradle projects` Does Not List It

**Cause:** The project was not `include`d in settings, or you are invoking Gradle from a different build.

**Fix:** Identify the real root/settings, declare the project in settings, and re-run `gradle projects`. Having a build script on disk does not mean Gradle has added it to the project tree.

### 12.4. `Task 'build' not found in project ':x'`

**Cause:** Project `:x` exists, but no plugin creating the `build` task has been applied, or the task name is misspelled.

**Fix:** Run `gradle :x:tasks --all` to inspect available tasks; check plugins in `x/build.gradle`. Do not equate a project's existence with task availability.

### 12.5. Running `gradle build` Builds Multiple Subprojects Together

**Cause:** An unqualified command without a project path is interpreted as a task selector across the relevant project tree.

**Fix:** Use `gradle :app:build` when targeting a specific project. If dependencies require building parts of another project, Gradle will still run those valid dependent tasks.

### 12.6. Inter-Project Dependency Cannot Find Classes

**Possible causes:** missing `implementation project(':library')`, wrong project path, Java class not `public`, incorrect source set structure, wrong package/import, or compilation errors.

**Fix:** Verify `gradle projects`, `gradle :app:dependencies --configuration compileClasspath`, and `gradle :app:compileJava`; inspect Java files and packages. Placing two directories side by side does not automatically wire Java classpaths.

### 12.7. Moving a Directory Breaks CI or IDE

**Cause:** Physical location changed while settings, `projectDir`, file-reading paths, or task scripts still assume the old location.

**Fix:** Update mappings in settings, use `project.file(...)`/`layout.projectDirectory` for project-owned files, run `gradle projects`, and build with the Wrapper in a clean environment. Update project path references only if the logical identifier itself actually changed.

## 13. Applied Exercises with Answers

**Exercise 1 — Distinguishing path types**

A root is named `warehouse`, project `:services:stock`, with default physical directory `/repo/warehouse/services/stock`. Identify the root's project path, stock's project path, and the task path to build stock.

**Answer:** root is `:`, stock is `:services:stock`, and the task path is `:services:stock:build` (assuming `build` exists). The name `warehouse` does not appear in project paths.

**Exercise 2 — Does a new directory automatically become a project?**

You create `reporting/` and `reporting/build.gradle` without editing settings. Is `gradle projects` guaranteed to show `:reporting`?

**Answer:** No. You must add `include(':reporting')` to the build's settings. Also verify the physical directory exists and is writable.

**Exercise 3 — Moving a library while preserving dependency API**

Initially `:library` lives at `library/`. You want to move it to `modules/common-lib/` while keeping `implementation project(':library')`. What do you change?

**Answer:** move the directory contents and add to `settings.gradle` after `include(':library')`:

~~~groovy
project(':library').projectDir = file('modules/common-lib')
~~~

The logical project path stays unchanged, so dependencies referencing `:library` remain valid.

**Exercise 4 — Does a parent project imply a Java dependency?**

You have `:services` and `:services:billing`. Does billing automatically receive Java classes from services on its classpath?

**Answer:** No. Parent–child relationships in the project tree and project dependencies are separate relationships. You must declare an explicit dependency if you genuinely need another project's artifact.

**Exercise 5 — Targeting the right task**

To tell Gradle to run tests only for `:app` instead of using a selector across multiple projects, how should you invoke it?

**Answer:** `gradle :app:test`. It selects `:app`'s `test` task; any genuine task dependencies still run according to the graph.

## 14. Summary of Rules to Remember

1. **The root project path is `:`, regardless of the root's name.**
2. **A subproject is a node declared in settings**; a plain directory is not enough.
3. **Project paths use `:`; filesystem paths use OS separators.**
4. **Project paths map to matching directories by default, but can be remapped via `projectDir`** without changing the logical identifier.
5. **Task path = project path + task name**; `:app:build` is a task, whereas `:app` is a project.
6. **Parent–child hierarchy does not create artifact dependencies**; use `implementation project(':...')` or the appropriate configuration.
7. **Use `gradle projects` to inspect the tree and fully qualified task paths when targeting specific builds.**
8. **On Gradle 9+, verify project directories exist and are writable**, especially with nested or remapped paths.

Official documentation for further reading:
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html)
- [Gradle — Structuring Multi-Project Builds](https://docs.gradle.org/current/userguide/intro_multi_project_builds.html)
- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html)