# Declaring `include` and Mapping `projectDir` in Gradle Settings

In a **multi-project build**, Gradle must know which projects belong to the same build, the logical name/path of each project, and the **physical directory** containing the build script and source code. All of this information is declared in **`settings.gradle`** (Groovy DSL) or **`settings.gradle.kts`** (Kotlin DSL) before Gradle evaluates any project build scripts.

In a simple layout, `include 'app'` both creates project `:app` and points to the `app/` directory by default. However, in a real monorepo, a team may want the project path to be `:services:api` even though the source lives at `components/backend/api-gateway/`, or project `:core` even though the source lives at `modules/domain-core/`. In such cases, it is important to distinguish clearly:

- **`include`** registers **project identity and logical hierarchy** within the same build.
- **`project(':path').projectDir = file('...')`** specifies the **actual directory** of an already included project.
- **`project(':path')` inside `dependencies {}`** requests a **project dependency**, not a filesystem path.
- **`includeBuild`** attaches an **independent build** into a composite build; it is not equivalent to `include`.

This lesson belongs to the **Multi-Project Builds** group of **Build Tool Gradle**, directly covering **“Declaring `include` and Mapping `projectDir` in Settings”**. It covers how Gradle builds the project graph, path mapping, parent projects, directory requirements in Gradle 9+, a complete Java 17 example with three modules whose directories differ from their project paths, Groovy/Kotlin DSL, verification via the Wrapper, and common pitfalls.

## 1. Concepts to Distinguish

| Concept | Example | Role |
| --- | --- | --- |
| **Build** | Root containing `settings.gradle` and Wrapper | Unit having settings, root project, and task graph. |
| **Root project** | `:` | Always-present top-level project; `rootProject.name` can give it a stable name. |
| **Subproject** | `:core`, `:services:api` | Project added via `Settings.include` within the same build. |
| **Project path** | `:services:api` | Logical address in the project tree; used when invoking tasks and project dependencies. |
| **Project name** | `api` | The final segment name of the logical path. |
| **Project descriptor** | `project(':services:api')` in settings | Project metadata before the `Project` object is instantiated. |
| **Project directory** | `components/api-gateway` | Physical directory for the build script, sources, resources, and default build output. |
| **Build directory** | `components/api-gateway/build` | Task output location; distinct from `projectDir`. |
| **Included build** | `includeBuild('build-logic')` | A separate build in a composite build, distinct from a subproject. |

A short example:

```groovy
rootProject.name = 'learning-platform'
include ':core', ':services:api'

project(':core').projectDir = file('modules/domain-core')
project(':services:api').projectDir = file('components/api-gateway')
```

Logical result:

```text
:
├── :core
└── :services
    └── :services:api
```

Filesystem result:

```text
learning-platform/
├── settings.gradle
├── modules/domain-core/
├── services/
└── components/api-gateway/
```

The logical path `:services:api` does not have to live at `services/api`. However, the parent project `:services` is created by the hierarchy and has its own directory, defaulting to `services/`, unless you map it to a different directory.

### Why does settings run before build scripts?

The process simplifies to:

```text
1. Gradle/Wrapper locates the root build and settings.
2. settings.gradle(.kts) registers project descriptors via include.
3. Settings updates projectDir and descriptor metadata.
4. Gradle constructs the corresponding Project tree.
5. Gradle configures the projects' build.gradle(.kts) scripts.
6. Gradle resolves the task request and dependency/task graph.
7. Gradle executes the required tasks.
```

Therefore, a statement in a module:

```groovy
dependencies {
    implementation project(':core')
}
```

**does not create project `:core` by itself**. It only uses `:core` if that project has already been registered in the same build (or a dependency substitution mechanism is explicitly defined for a composite build). Without `include`, Gradle can report **Project with path ':core' could not be found**.

## 2. `include` Syntax: Colons Represent Project Hierarchy

Groovy DSL:

```groovy
rootProject.name = 'many-projects'
include 'core', 'app'
include ':services:api'
include ':tools:generator'
```

Kotlin DSL:

```kotlin
rootProject.name = "many-projects"
include("core", "app")
include(":services:api")
include(":tools:generator")
```

`include` accepts **project paths** with segments separated by `:`, not paths like `services/api` or `services\\api`.

| Include | Project Path | Default Directory (relative to root) |
| --- | --- | --- |
| `include 'core'` | `:core` | `core/` |
| `include ':app'` | `:app` | `app/` |
| `include 'services:api'` | `:services:api` | `services/api/` |
| `include ':a:b:c'` | `:a:b:c` | `a/b/c/` |

A leading `:` emphasizes the path from root; in Settings, `'services:api'` and `':services:api'` normally represent the same path. To avoid confusion with filesystem paths, consistently use the leading `:` in project dependencies and task names.

**Do not write** `include 'services/api'` to request a nested project. That uses the wrong separator; when you want sources in `services/api` while naming the logical project `:api`, write:

```groovy
include ':api'
project(':api').projectDir = file('services/api')
```

That means **the project path can be flat while the directory is hierarchical**.

### `include` automatically creates parent descriptors

```groovy
include ':services:api'
```

also creates project `:services` as an ancestor. This has consequences:

- `:services` is also a project in the build, even if you did not write a separate `include ':services'`.
- Its default directory is `<root>/services`.
- `:services` does not automatically apply the Java plugin or depend on `:services:api`.
- You can place a `services/build.gradle` containing only a comment if you want the parent project purely for grouping.
- **Gradle 9.0+ requires the directory of an included project to exist and be writable**, so auto-generated parent descriptors must not be neglected.

An alternative configuration without creating parent `:services`:

```groovy
include ':api'
project(':api').projectDir = file('services/api')
```

The choice depends on whether you want a **hierarchical project path** or only a **hierarchically organized filesystem**.

## 3. `projectDir` Sets the Real Directory Without Changing Project Identity

```groovy
rootProject.name = 'example'
include ':api'
project(':api').projectDir = file('components/backend/api')
```

Read the semantics accurately:

1. `include ':api'` creates a **ProjectDescriptor** named/pathed `:api`.
2. `project(':api')` in settings looks up the **already included** descriptor.
3. `.projectDir` assigns a `File` pointing to the actual source folder.
4. Gradle looks for the corresponding `build.gradle(.kts)` inside that directory.
5. When the Java plugin is applied, the default main Java source root is `components/backend/api/src/main/java`.
6. Task commands still use **`./gradlew :api:build`**.
7. Project dependencies still use **`project(':api')`**.
8. Gradle does not automatically move or copy any files when you change `projectDir`.

**Correct order:** always `include` the project before configuring its descriptor. Calling `project(':api')` before `include` leaves Gradle without a descriptor to configure and can raise an error.

### Where is `file('...')` resolved from?

In `settings.gradle(.kts)`, `file('components/backend/api')` resolves relative to the **settings directory / root build** of the example, not relative to the `projectDir` you are about to assign.

In `components/backend/api/build.gradle`, `file('config/schema.json')` instead normally resolves relative to the **physical `projectDir`** of that project itself. These are two different contexts. Once a module is remapped, do not duplicate the root-relative path inside the child build script:

```groovy
// Inside build.gradle of physical projectDir components/backend/api:
def correct = file('config/schema.json')

// Easy mistake if you assume file() still starts from root:
def duplicated = file('components/backend/api/config/schema.json')
```

Both are just **path snippets**, not files guaranteed to exist. With sources at custom paths, you can use `rootProject.file('config/shared.json')` when you genuinely want a file from the root.

Do not hard-code `C:\\Users\\...` or `/home/alice/...` in shared settings: teammates, CI, and IDEs may not have those paths.

## 4. Gradle 9.0+: Directories Must Exist and Be Writable

According to Gradle documentation, starting in **Gradle 9.0.0**, directories of included projects **must exist and be writable**; otherwise, the build fails. Behavior prior to Gradle 9 was less strict and allowed/could easily create unintended empty projects.

Problematic example:

```groovy
include ':missing'
```

If `<root>/missing` does not exist, Gradle 9+ will report an error when constructing the project hierarchy. Similarly:

```groovy
include ':api'
project(':api').projectDir = file('components/not-created')
```

The mapping is syntactically valid, but the real folder is invalid.

Specifically, if:

```groovy
include ':services:api'
project(':services:api').projectDir = file('components/api')
```

and parent project `:services` still points to the default `services/` directory, **both** `services/` and `components/api/` must exist (and be writable) when using Gradle 9+.

Two good options:

- Create a real parent `services/` directory with a `services/build.gradle` file so Git tracks it.
- Map the parent descriptor explicitly to an existing grouping directory:
  ```groovy
  project(':services').projectDir = file('grouping/services')
  ```

Gradle docs also show `project(':missing').projectDir.mkdirs()` in settings to create directories, but **you should not use `mkdirs()` to mask typos in a source module**. In a production repository, build/source files should be version-controlled or generated by a proper process, not rely on empty directories appearing automatically.

Directory writability is a separate Gradle 9 requirement. Changing `layout.buildDirectory` to a writable directory may not solve the error if the **`projectDir` itself** is read-only.

## 5. Runnable Java 17 Lab: Logical Paths Different from Physical Folders

We will build a project with three Java projects:

```text
Logical Gradle project graph
:
├── :core
├── :services
│   └── :services:api
└── :apps
    └── :apps:cli
```

Dependency graph (distinct from hierarchy):

```text
:apps:cli
   -> implementation project(':services:api')
                                   -> implementation project(':core')
```

Physical files:

```text
project-dir-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── services/
│   └── build.gradle
├── apps/
│   └── build.gradle
├── modules/
│   └── domain-core/
│       ├── build.gradle
│       └── src/main/java/sample/core/Greeting.java
├── components/
│   └── api-gateway/
│       ├── build.gradle
│       └── src/main/java/sample/api/GreetingService.java
└── products/
    └── console/
        ├── build.gradle
        └── src/main/java/sample/cli/Main.java
```

The `services/` and `apps/` directories exist at the root because they are **logical parent projects using default paths**. They have comment-only `build.gradle` files so a Git checkout creates them too. `services/api/` and `apps/cli/` are unnecessary because the child projects are mapped to `components/api-gateway/` and `products/console/`.

Requirements:

- JDK 17 available or a Java 17 toolchain properly provisioned.
- Gradle Wrapper 8.10.2 or a compatible version.
- No Maven Central or external plugins needed: only `java-library` and `application`, which are Gradle core plugins.
- Run commands from the `project-dir-lab/` root.

### 5.1. `settings.gradle`: Declaring the Project Graph and Mapping

```groovy
rootProject.name = 'project-dir-lab'

include ':core', ':services:api', ':apps:cli'

project(':core').projectDir = file('modules/domain-core')
project(':services:api').projectDir = file('components/api-gateway')
project(':apps:cli').projectDir = file('products/console')
```

This can be understood as a table:

| Logical Path | Project Name | Physical Directory | Role |
| --- | --- | --- | --- |
| `:` | `project-dir-lab` | root | Root project. |
| `:core` | `core` | `modules/domain-core` | Java library. |
| `:services` | `services` | `services` | Ancestor/grouping project. |
| `:services:api` | `api` | `components/api-gateway` | Java library. |
| `:apps` | `apps` | `apps` | Ancestor/grouping project. |
| `:apps:cli` | `cli` | `products/console` | Java application. |

Do not pass physical paths to `include`. Nor do you need `include ':services'` and `include ':apps'` separately, since nested includes already create ancestors. Parent projects are not Java projects unless you apply plugins to them.

### 5.2. Root `build.gradle`

```groovy
// Root only coordinates the multi-project build.
// No Java plugin needed at root for the lab.
```

The root does not have to contain Java code. Do not blindly apply the Java plugin to all projects merely because they belong to the same build.

### 5.3. `services/build.gradle` and `apps/build.gradle`

The content of **both** can be:

```groovy
// Logical grouping project; do not apply Java plugin.
```

They are valid files. Because they are tracked in Git, the intermediate directories are genuinely created during CI checkouts.

### 5.4. `modules/domain-core/build.gradle`

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

### 5.5. `modules/domain-core/src/main/java/sample/core/Greeting.java`

```java
package sample.core;

public record Greeting(String name) {
    public String render() {
        return "Hello, " + name + "!";
    }
}
```

This is a **Java record**, valid in Java 17. It immediately reveals if an older compiler does not support the Java 17 language level.

### 5.6. `components/api-gateway/build.gradle`

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':core')
}
```

`implementation project(':core')` references the **project path**, not `modules/domain-core` on the filesystem.

### 5.7. `components/api-gateway/src/main/java/sample/api/GreetingService.java`

```java
package sample.api;

import sample.core.Greeting;

public final class GreetingService {
    public String messageFor(String name) {
        return new Greeting(name).render();
    }
}
```

Using `implementation` is appropriate because the public method returns only `String`; the `Greeting` type does not appear in the public method signature. If the library exposed the `Greeting` type publicly, you would consider `api project(':core')` for the consumer compile classpath.

### 5.8. `products/console/build.gradle`

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':services:api')
}

application {
    mainClass = 'sample.cli.Main'
}
```

The Application plugin provides the `run` task; the project dependency points to path `:services:api`, even though the API source resides in `components/api-gateway`.

### 5.9. `products/console/src/main/java/sample/cli/Main.java`

```java
package sample.cli;

import sample.api.GreetingService;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        GreetingService service = new GreetingService();
        System.out.println(service.messageFor("Gradle"));
        System.out.println("Modules=core,api,cli");
    }
}
```

The line `Modules=core,api,cli` is an illustrative string **explicitly printed by Java**, not project graph information automatically injected by Gradle into the main method.

### 5.10. Creating the Wrapper and Running Java

If this is a new project and your machine has a suitable Gradle installation, create the Wrapper once:

```bash
gradle wrapper --gradle-version 8.10.2 --distribution-type bin
```

`gradlew`, `gradlew.bat`, `gradle-wrapper.jar`, and `gradle-wrapper.properties` must be properly generated—never replace the jar with an empty file.

Linux/macOS:

```bash
./gradlew --version
./gradlew projects
./gradlew :core:build :services:api:build :apps:cli:build
./gradlew -q :apps:cli:run
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat :core:build :services:api:build :apps:cli:build
.\gradlew.bat -q :apps:cli:run
```

**Exact stdout from Java `Main.main`** when running `:apps:cli:run`:

```text
Hello, Gradle!
Modules=core,api,cli
```

This is not the entire Gradle log. `--version`, `projects`, and `build` print other output depending on Gradle/JDK/cache; `-q` helps focus on the Java program's stdout.

### 5.11. How does `run` know where to find the modules?

When running `./gradlew :apps:cli:run`:

1. Settings has registered `:apps:cli`, `:services:api`, and `:core`.
2. `:apps:cli` is evaluated at `products/console/build.gradle`.
3. The Application plugin creates task `:apps:cli:run`.
4. Dependency `project(':services:api')` is resolved by Gradle using its logical path.
5. The API project actually resides at `components/api-gateway`, which has `implementation project(':core')`.
6. `:core` has sources at `modules/domain-core`; Gradle prepares build outputs/classes per task dependencies.
7. Gradle constructs the runtime classpath for the app with the required project variants and runs `sample.cli.Main`.

The **project hierarchy** `:services → :services:api` is different from the **Java dependency graph** `:apps:cli → :services:api → :core`. A parent–child relationship does not automatically add a project to the classpath; `dependencies {}` determines that.

### 5.12. Outputs live under physical directories

Default Java plugin outputs are placed inside `<projectDir>/build/`:

```text
modules/domain-core/build/classes/java/main/sample/core/Greeting.class
components/api-gateway/build/classes/java/main/sample/api/GreetingService.class
products/console/build/classes/java/main/sample/cli/Main.class
```

For instance, the JAR directory for `:services:api` is `components/api-gateway/build/libs/`, **not** `services/api/build/libs/`.

If a project customizes `layout.buildDirectory`, outputs may differ. Do not deduce physical output paths from logical `:services:api` when custom `projectDir` mappings are in place.

### 5.13. Running Java 17 with `javac`/`java` independently of Gradle

Because the lab has no external dependencies, all three source files can be compiled directly with JDK 17 on PATH.

Linux/macOS:

```bash
mkdir -p manual-classes
javac --release 17 -d manual-classes \
    modules/domain-core/src/main/java/sample/core/Greeting.java \
    components/api-gateway/src/main/java/sample/api/GreetingService.java \
    products/console/src/main/java/sample/cli/Main.java
java -cp manual-classes sample.cli.Main
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force manual-classes | Out-Null
javac --release 17 -d manual-classes modules/domain-core/src/main/java/sample/core/Greeting.java components/api-gateway/src/main/java/sample/api/GreetingService.java products/console/src/main/java/sample/cli/Main.java
java -cp manual-classes sample.cli.Main
```

Stdout:

```text
Hello, Gradle!
Modules=core,api,cli
```

These manual commands **do not read `settings.gradle`**, nor do they construct a Gradle project hierarchy or task graph; `javac` only sees the passed list of Java files. This illustrates that Gradle project identity and Java packages/classpaths are two distinct layers.

## 6. Complete Kotlin DSL for the Same Lab

You can switch to Kotlin DSL by using `settings.gradle.kts` and renaming `build.gradle` files to `build.gradle.kts`, keeping the Java sources unchanged.

### `settings.gradle.kts`

```kotlin
rootProject.name = "project-dir-lab"

include(":core", ":services:api", ":apps:cli")

project(":core").projectDir = file("modules/domain-core")
project(":services:api").projectDir = file("components/api-gateway")
project(":apps:cli").projectDir = file("products/console")
```

### Root and the two parent projects

The `build.gradle.kts` files at root, `services`, and `apps` can simply contain:

```kotlin
// Root/grouping project, no Java plugin needed.
```

### `modules/domain-core/build.gradle.kts`

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

### `components/api-gateway/build.gradle.kts`

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":core"))
}
```

### `products/console/build.gradle.kts`

```kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":services:api"))
}

application {
    mainClass.set("sample.cli.Main")
}
```

The differences lie solely in DSL syntax:

- Groovy `include ':core'`, Kotlin `include(":core")`.
- Groovy `project(':core').projectDir = file('...')`, Kotlin `project(":core").projectDir = file("...")`.
- Groovy `implementation project(':core')`, Kotlin `implementation(project(":core"))`.
- Groovy `mainClass = 'sample.cli.Main'`, Kotlin `mainClass.set("sample.cli.Main")`.

**Do not keep both sets of build scripts in the same location expecting Gradle to merge them.** Choose one consistent DSL per project.

## 7. How to Verify Mapping Objectively

### 7.1. The `projects` task

```bash
./gradlew projects
```

You expect Gradle to list the project paths:

```text
:core
:services
:services:api
:apps
:apps:cli
```

This is the **expected list**, not the complete stdout of `projects`, because Gradle outputs a banner, tree view, and version-dependent details.

### 7.2. The `properties` task

```bash
./gradlew :core:properties
./gradlew :services:api:properties
./gradlew :apps:cli:properties
```

In the output, look for `path`, `name`, and `projectDir`:

- `:core` has `projectDir` ending in `modules/domain-core`.
- `:services:api` has `projectDir` ending in `components/api-gateway`.
- `:apps:cli` has `projectDir` ending in `products/console`.

Full paths vary by machine/OS. Do not share entire `properties` logs if they contain sensitive values from Gradle project/user properties.

### 7.3. A diagnostic task for name and directory

Add the **following snippet** to `products/console/build.gradle` if you want to verify the mapping right inside `:apps:cli`:

```groovy
tasks.register('showIdentity') {
    def logicalPath = project.path
    def logicalName = project.name
    def directoryName = project.projectDir.name

    doLast {
        println "path=" + logicalPath
        println "name=" + logicalName
        println "dirName=" + directoryName
    }
}
```

Run:

```bash
./gradlew -q :apps:cli:showIdentity
```

Stdout:

```text
path=:apps:cli
name=cli
dirName=console
```

Here `name=cli` is the **logical project** name, while `dirName=console` is the final **physical directory** name. These values are captured at configuration time, and the action only prints the pre-captured strings; it does not require accessing the `Project` model from the task action.

### 7.4. Check task paths instead of guessing from folder names

```bash
./gradlew :core:tasks
./gradlew :services:api:build
./gradlew :apps:cli:run --dry-run
```

`--dry-run` only shows the planned task graph; **it does not prove Java runs**. To run for real, use `./gradlew -q :apps:cli:run`.

An invalid command in the lab:

```bash
./gradlew :components:api-gateway:build
```

because no such logical project path exists; only the physical directory `components/api-gateway` exists.

## 8. Distinguishing `projectDir`, `layout.buildDirectory`, and `sourceSets`

| Level | Typical Value | Effect |
| --- | --- | --- |
| `projectDir` | `components/api-gateway/` | Where Gradle looks for the build script and project-relative files. |
| `layout.buildDirectory` | `components/api-gateway/build/` | Default output location for tasks. |
| `sourceSets.main.java` | `components/api-gateway/src/main/java` | Where the Java plugin looks for Java sources. |
| `rootDir` | `project-dir-lab/` | Filesystem root of the build. |
| `project.path` | `:services:api` | Project identity/task path; not a filesystem path. |

When mapping `:services:api` to `components/api-gateway`, you **do not need** to reconfigure `sourceSets.main.java.srcDirs` if the code follows the standard `src/main/java` layout **inside the physical `projectDir`**.

A common mistake is putting this in `components/api-gateway/build.gradle`:

```groovy
sourceSets {
    main {
        java.srcDir 'components/api-gateway/src/main/java'
    }
}
```

This can misresolve to `components/api-gateway/components/api-gateway/src/main/java`, because paths inside a module build script are calculated from **`projectDir`**.

Only configure `sourceSets` when actual sources reside outside project conventions, and state the path scope clearly. Do not change `projectDir` merely to relocate outputs; `layout.buildDirectory` is a separate concept.

## 9. How Do `includeFlat`, `includeBuild`, and `include` Differ?

| Settings API | Meaning | Default Directory |
| --- | --- | --- |
| `include(':api')` | Adds subproject `:api` in the same build | Root `api/`. |
| `include(':services:api')` | Adds nested subproject and ancestors | Root `services/api/`. |
| `includeFlat('shared')` | Adds sibling project in a flat layout | Typically `../shared/`. |
| `includeBuild('build-logic')` | Adds an independent build into a composite | The specified build directory. |

### includeFlat

```groovy
includeFlat 'shared-library'
```

is useful when an older workspace has:

```text
workspace/
├── application-root/       # settings.gradle is here
└── shared-library/         # sibling folder
```

It uses a sibling directory convention relative to root, unlike `include ':shared-library'` which looks for `application-root/shared-library/` by default.

**Drawback:** it depends on a checkout structure outside the root; CI or teammates might not have the same sibling version. For new monorepos, prefer keeping sources inside the repository with `include`/`projectDir`. If using `includeFlat`, clearly document the sibling's origin and location.

### includeBuild

```groovy
includeBuild('build-logic')
```

creates a **composite build** relationship with an independent build, not a `:build-logic` subproject of the root. An included build can have its own settings, plugins, dependencies, and version catalogs. One use case is isolated build logic providing Gradle convention plugins.

Do not replace `include(':api')` with `includeBuild('components/api-gateway')` just because you want to change its location. If a source project should be a **subproject of the same build**, use `projectDir` mapping. If it is genuinely an **independent build**, use composite or published dependencies according to your architecture.

### `ProjectDescriptor` in settings vs. `Project` in `build.gradle`

In `settings.gradle`:

```groovy
include ':core'
project(':core').projectDir = file('modules/domain-core')
```

`project(':core')` returns a **ProjectDescriptor** to alter path/directory metadata before build projects are instantiated.

In `build.gradle`:

```groovy
dependencies {
    implementation project(':core')
}
```

`project(':core')` participates in the DSL to create a **project dependency**. The method name looks similar, but scope and responsibility differ.

## 10. `buildFileName` and Project Names Differing from `projectDir`

Beyond `projectDir`, `ProjectDescriptor` also allows changing `buildFileName`:

```groovy
// Alternative snippet only; not used in the full lab.
include ':core'
project(':core').projectDir = file('modules/domain-core')
project(':core').buildFileName = 'core.gradle'
```

In that case, you must actually have `modules/domain-core/core.gradle`. This configuration **does not automatically rename** an old `build.gradle`.

Kotlin DSL:

```kotlin
include(":core")
project(":core").projectDir = file("modules/domain-core")
project(":core").buildFileName = "core.gradle.kts"
```

For new projects, it is usually best to keep the default `build.gradle(.kts)` name for readability and IDE integration. Customize `buildFileName` only when there is a real reason.

**Project name is not directory name:** in the lab, `:apps:cli` has logical `name='cli'` while the real folder is named `console`. If packaged into a JAR, the default archive base name may derive from the project name `cli`, whereas the output directory lies under `products/console/build/`. Maven artifact coordinates follow their own `group`/`version`/`publication` policy and are not automatically filesystem paths.

## 11. Moving Sources While Keeping the Project Path Stable

Suppose initially:

```text
repo/
├── settings.gradle       # include ':api'
└── api/
    ├── build.gradle
    └── src/main/java/...
```

You want to relocate the sources to:

```text
repo/
├── settings.gradle
└── components/backend/api-service/
    ├── build.gradle
    └── src/main/java/...
```

Simply preserve the logical path and remap it:

```groovy
include ':api'
project(':api').projectDir = file('components/backend/api-service')
```

Then:

- The Gradle task remains `./gradlew :api:build`.
- Other modules still use `implementation project(':api')`.
- Default physical outputs move to `components/backend/api-service/build`.
- Java packages do not change unless you modify `package` declarations.
- CI scripts that run `cd api` or fetch artifacts from `api/build/libs` **must be updated**, because they use filesystem paths.
- The IDE must reload the Gradle project model.

**Do not confuse “keeping the project path” with “needing no changes anywhere”.** Mapping does not automatically move sources/build scripts, fix relative file references, or update build artifact paths in CI.

### Safe migration process

1. Record `./gradlew :api:build` on the previous commit.
2. Move the build script, sources, resources, and test fixtures via version control.
3. Add the `projectDir` mapping in settings.
4. Ensure the new directory exists and is writable on a clean checkout, including under Gradle 9.
5. Verify with `./gradlew projects` and `:api:properties`.
6. Run `:api:build` and consumer/integration tests.
7. Update CI artifact paths, working directories, codeowners, and formatter configs.
8. Reload the Gradle model in IntelliJ IDEA/Eclipse/VS Code.
9. Commit the move and settings/CI updates in the same PR.
10. Test on a clean checkout, without relying on untracked files in the old folder.

## 12. Auto-Discovering Projects from Directories: Proceed with Caution

Gradle Settings can scan directories and include them:

```groovy
// Snippet only for when modules/ exists and every subdirectory is a project.
file('modules').eachDir { directory ->
    def logicalName = directory.name
    include ':' + logicalName
    project(':' + logicalName).projectDir = directory
}
```

This snippet contains no placeholder code, yet it is only valid if the repository's `modules/` directory genuinely consists of valid Gradle projects.

Risks of dynamic includes:

- An unexpected `build`, `.gradle`, cache, or generated output directory may be included as a project.
- The project list may differ between local and CI if a machine has an untracked folder.
- Directory names with uppercase letters, spaces, or duplicate identifiers may violate conventions.
- Filesystem iteration order should not dictate build logic policy.
- A folder without a `build.gradle` can accidentally become an empty project.
- Real projects outside that single `modules/` directory are easily missed.

A clearer way to map multiple modules is an intentional list:

```groovy
def moduleLocations = [
    core: 'modules/domain-core',
    api:  'components/api-gateway',
    cli:  'products/console'
]

moduleLocations.each { key, location ->
    include ':' + key
    project(':' + key).projectDir = file(location)
}
```

**This is a different design from the lab**, because it creates flat paths `:core`, `:api`, `:cli`, rather than `:services:api` and `:apps:cli`. An explicit list is easier to review than scanning every folder, though you should pick the path structure that fits your real architecture.

Kotlin DSL can use:

```kotlin
// Snippet, only use when modules/ truly exists.
file("modules").listFiles()
    ?.filter { it.isDirectory }
    ?.sortedBy { it.name }
    ?.forEach { directory ->
        val name = directory.name
        include(":" + name)
        project(":" + name).projectDir = directory
    }
```

Sorting makes reading/registration predictable, but does not prevent unexpected changes in the folder list. Do not equate dynamic discovery with a source of truth for module architecture.

## 13. Paths Outside the Root and Security

`projectDir` can be set to a `File` outside the root, but doing so introduces extra responsibilities:

- CI checkouts might not create directories outside the root.
- Two developers might have **two different source versions** in sibling folders.
- The build might execute unreviewed code outside the repository.
- Plugins/Gradle tasks gain filesystem access under the user's permissions.
- IDE/CI portability suffers due to differing absolute paths/permissions.
- Tracing provenance from a Git commit becomes harder.

If you truly need sources from an independent build, consider `includeBuild` or a published artifact with a pinned version. Do not point `projectDir` to an uncontrolled personal folder just to make the build pass on a laptop.

Similarly, **do not map two `ProjectDescriptor`s to the same physical directory** without an explicit reason and thorough testing: they could share the same `build.gradle` and overwrite outputs under `build/`, making task/cache state hard to control.

## 14. Settings Also Manages Repositories and Plugin Resolution

A settings file can be extended with:

```groovy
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

rootProject.name = 'project-dir-lab'
include ':core', ':services:api', ':apps:cli'

project(':core').projectDir = file('modules/domain-core')
project(':services:api').projectDir = file('components/api-gateway')
project(':apps:cli').projectDir = file('products/console')
```

This is an **extension snippet**, not a mandatory change for the lab using core plugins. Distinguish:

- `pluginManagement.repositories` resolves **plugin dependencies** for the plugins DSL.
- `dependencyResolutionManagement.repositories` resolves **external library dependencies**.
- `include` determines the **project graph**.
- `projectDir` determines **project locations**.

These are distinct responsibilities even though they coexist in settings. Do not fix `Project path not found` by adding `mavenCentral()`, and do not fix `Plugin was not found` by changing `projectDir` when the mapping is already right.

`pluginManagement {}` is a special block in settings that must appear in a valid position (typically at the top of the script) per the Gradle DSL; avoid pasting it at a random spot.

## 15. IDE and CI: Both Need the Same Project Graph to Compare Builds

IntelliJ IDEA, Eclipse Buildship, and VS Code Gradle for Java normally import the Gradle model. A directory named `components/api-gateway` does not mean the IDE will create a project named `:components:api-gateway`; the IDE should read settings to discover `:services:api`.

When changing mappings:

1. Open the **root containing settings** in the IDE.
2. Select the repository's **Gradle Wrapper**.
3. Reload/Sync the Gradle model.
4. Verify `:core`, `:services:api`, and `:apps:cli` are properly detected.
5. Use the Gradle task `:apps:cli:run` to match terminal behavior; an IDE native Java Run configuration may have a different classpath, JDK, or working directory.
6. Verify CI commands use **logical task paths**, while artifact uploads read from **physical output paths**.
7. Confirm CI checkouts materialize every real project directory, especially ancestors in Gradle 9+.

Example CI commands:

```bash
./gradlew --version
./gradlew :core:build :services:api:build :apps:cli:build
```

The command does not depend on the shell running `cd` into `products/console`. To run a specific task:

```bash
./gradlew :apps:cli:run
```

Do not use a machine's global `gradle build` instead of the Wrapper if the team wants a consistent Gradle distribution version.

## 16. Common Errors and How to Handle Them

| Symptom | Common Cause | Evidence-Based Fix |
| --- | --- | --- |
| `Project with path ':api' could not be found` | Forgot `include`, or included `:services:api` while calling `:api` | Use the exact registered path. |
| `Project with path ':components:api-gateway' could not be found` | Confused physical folder with logical path | Invoke `:services:api`. |
| `Project directory ... does not exist` | Mapping points to an uncreated/uncommitted directory, or missing ancestor | Create/remap an existing directory; check Gradle 9 rules. |
| `project(':api')` in settings errors out | Configured descriptor before `include` | Include first. |
| Build script is not read | Wrong `projectDir` or wrong custom `buildFileName` | Check the actual directory and file name. |
| Gradle sees module but `compileJava` is missing | Module lacks Java plugin or points to the wrong folder | Check the build script inside the physical `projectDir`. |
| `:apps:cli:run` does not exist | Application plugin not applied to `:apps:cli` | Apply `application`, check `:apps:cli:tasks`. |
| `NoClassDefFoundError` | Missing project dependency or broken runtime classpath | Check `implementation project(':path')` and Java packages. |
| Output does not appear under `services/api/build` | Build output is under the mapped `projectDir` | Check `components/api-gateway/build`. |
| Works locally, CI misses module | Absolute path or sibling folder missing on runner | Use repo-relative paths and test on a clean checkout. |
| IDE import misses modules | Opened physical folder instead of root settings | Open the root Gradle build and Reload Gradle Project. |
| Java sources in wrong `src/main/java` | Relative path resolved from new `projectDir` | Place under the right source root or configure `sourceSets` intentionally. |
| Dynamic include adds odd projects | Scanned temp/cache directories | Use an explicit list or whitelist. |
| Missing grouping parent in Gradle 9 | Nested include auto-generated ancestor descriptor | Create/remap parent project directory. |
| `includeBuild` does not give `:foo` path as expected | Included build is an independent build | Distinguish composite vs. subproject. |
| Duplicate `projectDir` across two projects | Reading same build script, output collision | Separate physical directories. |
| Works on Windows, fails on Linux | Case sensitivity or path separator differences | Normalize case and use File APIs. |
| Changed `projectDir` and Maven artifactId differs from expected | Confused project name with publication coordinates | Configure `group`/`artifactId`/publishing explicitly. |

### Step-by-step debugging workflow

```bash
./gradlew --version
./gradlew projects
./gradlew :services:api:properties
./gradlew :apps:cli:tasks --all
./gradlew :apps:cli:run --dry-run
./gradlew -q :apps:cli:run
```

Check:

1. Are you using the right Wrapper and build root?
2. Does `:services:api` appear in `projects`?
3. Is its `projectDir` pointing to the real directory?
4. Does the `build.gradle(.kts)` there apply the appropriate plugin?
5. Does task `run` exist on `:apps:cli`?
6. Does the Java 17 source compile?
7. Does the `:apps:cli → :services:api → :core` dependency exist?
8. Is there a JDK/toolchain or environment-specific issue?

Avoid deleting all of `~/.gradle` to fix a pure `include`/`projectDir` mistake: the cache does not invent an undeclared project descriptor or fix a mistyped relative path.

## 17. Self-Check Exercises and Answers

**Q1.** How do `include ':core'` and `project(':core').projectDir=file('modules/domain-core')` differ?

**Answer:** `include` creates the logical project `:core`; `projectDir` specifies where that project's actual sources and build script reside.

**Q2.** To include nested `:services:api`, is `include 'services/api'` correct?

**Answer:** No. `Settings.include` uses `:`: `include ':services:api'`.

**Q3.** Does project path `:apps:cli` require the real folder to be named `apps/cli`?

**Answer:** No, if `project(':apps:cli').projectDir` maps to another valid directory.

**Q4.** In the lab, what is the physical folder of `:services:api`?

**Answer:** `components/api-gateway`.

**Q5.** Can `include ':services:api'` also create project `:services`?

**Answer:** Yes. It is a logical ancestor; Gradle 9+ also requires its real directory to be valid.

**Q6.** Is the `services/api` directory needed in the lab?

**Answer:** No, because child `:services:api` is remapped. However, parent `:services`'s `services/` directory exists and is the default directory.

**Q7.** In `products/console/build.gradle`, how is the dependency on API written?

**Answer:** `implementation project(':services:api')`, not `project('components/api-gateway')`.

**Q8.** Where does `./gradlew :apps:cli:run` run the Java program from?

**Answer:** It runs the Application plugin task of logical project `:apps:cli`, whose sources reside at `products/console` per the mapping.

**Q9.** In the lab, what is the exact Java stdout?

**Answer:**

```text
Hello, Gradle!
Modules=core,api,cli
```

**Q10.** Are `project(':apps:cli').name` and `projectDir.name` the same?

**Answer:** No: `name=cli`, while the physical directory name is `console`.

**Q11.** Why can Gradle 9+ fail when only parent `services/` is missing?

**Answer:** A nested include creates descriptor `:services`; its corresponding directory must exist and be writable.

**Q12.** Does `projectDir` automatically move `src/main/java` or `build.gradle` into the new folder?

**Answer:** No. It only updates descriptor metadata; the user must move the actual files.

**Q13.** Is `includeFlat` the same solution as `includeBuild`?

**Answer:** No. `includeFlat` creates a sibling project within the same build by directory convention; `includeBuild` attaches an independent build.

**Q14.** Where is the default `buildDir` located after remapping `:core` to `modules/domain-core`?

**Answer:** Typically at `modules/domain-core/build/`, unless the project changes `layout.buildDirectory`.

**Q15.** Does Java package `sample.api` depend on the `projectDir` name `api-gateway`?

**Answer:** No. Java package names, Gradle project paths, and physical directory names can all differ.

**Q16.** Does changing `buildFileName='core.gradle'` automatically rename `build.gradle`?

**Answer:** No. A file with the new name must be present in the physical `projectDir`.

**Q17.** Why is dynamically including every folder unsafe in a large monorepo?

**Answer:** Cache/temp/untracked folders can appear and get registered as projects, making the graph differ between local and CI.

**Q18.** Which command inspects the actual `projectDir` of `:services:api`?

**Answer:** `./gradlew :services:api:properties` and check `projectDir`, combined with `./gradlew projects`.

**Q19.** Do `project(':services:api')` in settings and in `dependencies {}` play the same role?

**Answer:** No. In settings it is a `ProjectDescriptor` for configuring location; in dependencies it creates a project dependency.

**Q20.** Does a child project automatically depend on its parent solely because of the project hierarchy?

**Answer:** No. The project dependency graph must be declared inside `dependencies {}`.

**Q21.** When moving `:api` to `components/api` while keeping logical path `:api`, what needs to change?

**Answer:** Move the actual sources/build script, update `projectDir`, update file paths/CI artifact paths, and reload the IDE; dependency paths `project(':api')` can stay the same.

**Q22.** Does `includeBuild('build-logic')` automatically create subproject `:build-logic` under root?

**Answer:** No. It creates a composite relationship with a build that has its own settings scope.

**Q23.** If both `:core` and `:api` use the same `projectDir`, what are the risks?

**Answer:** Collisions in build scripts, source roots, output directories, and task/cache state; normally each project must have a separate directory.

**Q24.** Why does running `javac` manually on the three Java files not prove the settings mapping is right?

**Answer:** `javac` does not read Gradle settings; it only compiles the passed files. You also need `./gradlew projects` and Gradle CLI tasks to verify project descriptors.

**Q25.** Does `include ':api'` automatically add an `api` dependency to every other project?

**Answer:** No. `include` registers the project in the build; it does not add libraries to classpaths.

## 18. Official Documentation

- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): `include` syntax, default paths, project descriptors, `projectDir` mapping, Gradle 9 directory existence requirement.
- [Gradle — Structuring Multi-Project Builds](https://docs.gradle.org/current/userguide/intro_multi_project_builds.html): root/subproject hierarchy, paths, and organization.
- [Gradle — Settings DSL](https://docs.gradle.org/current/dsl/org.gradle.api.initialization.Settings.html): `include`, `includeFlat`, `includeBuild`, `project(path)`.
- [Gradle — ProjectDescriptor API](https://docs.gradle.org/current/javadoc/org/gradle/api/initialization/ProjectDescriptor.html): `projectDir`, `buildFileName`, and project name.
- [Gradle — Best Practices for Structuring Builds](https://docs.gradle.org/current/userguide/best_practices_structuring_builds.html): avoiding unintended empty projects, project naming, and hierarchy.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): distinguishing included builds from subprojects.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `implementation`, `api`, and project dependency variants.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run` task, `mainClass`.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): compiling Java 17.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): using the same Gradle version across terminal, IDE, and CI.

**Remember:** `include` creates the **logical project graph** (such as `:services:api`), while `project(':services:api').projectDir` points to the **physical directory** (such as `components/api-gateway/`). Dependencies and task paths still use logical paths; output file paths normally follow the physical `projectDir`. With nested includes, Gradle auto-creates parent projects; starting in Gradle 9, **every included project directory must exist and be writable**. Use the Wrapper, `projects`, `properties`, and real Java tasks to verify rather than guessing from folder names in the IDE.