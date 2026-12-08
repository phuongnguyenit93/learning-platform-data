# Distinguishing Multi-Project Builds from Composite Builds in Gradle

## 1. Context and Goals

When a Java application grows to have multiple components, you typically want to split the code into modules such as **app**, **domain**, **api**, **storage**, and **test-support**. Gradle supports several ways to organize them, but the two most commonly confused approaches are:

- **Multi-project build**: a single **Gradle build** consisting of one root project and multiple **subprojects**, declared using **include(...)** in a single settings file.
- **Composite build**: a **build tree** consisting of multiple **independent Gradle builds**, connected via **includeBuild(...)** or the **--include-build** option; these builds can coordinate compilation, task execution, and dependency substitution with local projects.

The names are not merely a matter of wording. They determine the **unit of configuration**, the **scope of project(':...')**, **how dependencies are resolved**, **how tasks are run**, **how convention plugins are shared**, **how builds run independently**, and the ability to work together on an unpublished library.

This lesson belongs to the **Composite build** section in Gradle Build Tool, focusing specifically on **“Distinguishing Multi-Project Builds from Composite Builds”**.

After this lesson, you will be able to:

1. Read a build structure and identify whether it is single-project, multi-project, composite, or a combination of both.
2. Distinguish between **project**, **subproject**, **root build**, **included build**, and **build tree**.
3. Understand the difference between **include('lib')** and **includeBuild('../lib')**.
4. Know when to use **implementation project(':lib')** and when to use **implementation 'org.example:greeting-lib:1.0.0'**.
5. Explain the **automatic dependency substitution** mechanism based on **group + project.name** of an included build.
6. Write **two runnable Java 17 examples** — one multi-project, one composite — producing the same stdout output.
7. Run tasks using **:app:run** in a multi-project build and using **run** or a build-tree task path in a composite build.
8. Create explicit dependency substitution when publication coordinates do not match project identity.
9. Distinguish an included build containing a library from an included build containing Gradle convention/plugin logic.
10. Avoid confusing task dependency **gradle.includedBuild('...').task(':...')** with a Java dependency.
11. Understand the limitations regarding configuration isolation, repositories, properties, variants, publication, build paths, and concurrency.
12. Choose the right architecture for a monorepo, multiple repositories, independent releases, CI, and local co-development.

## 2. Brief Definitions

**Multi-project build:** A single Gradle invocation with one root settings file declaring the root project and subprojects. For example:

~~~groovy
rootProject.name = 'my-system'
include 'app', 'lib', 'shared'
~~~

This is **one build** with project paths **:**, **:app**, **:lib**, **:shared**. Project **:app** references project **:lib** using:

~~~groovy
dependencies {
    implementation project(':lib')
}
~~~

**Composite build:** A build that includes or links to **other builds**, where each build can have its own settings and project hierarchy. For example:

~~~groovy
rootProject.name = 'my-app'
includeBuild('../my-library')
~~~

If **my-library** provides the module **org.example:my-library**, the app can declare a normal dependency:

~~~groovy
dependencies {
    implementation 'org.example:my-library:1.0.0'
}
~~~

Gradle can automatically substitute the dependency on the published module with a **local project belonging to the included build**, without needing to publish the library first.

**Key takeaway:** Multi-project builds use **project dependencies within the same build**; composite builds use **build inclusion and module dependency substitution across builds**. Do not treat **includeBuild** as an alternative syntax for **include**.

## 3. Quick Comparison Table

| Aspect | Multi-project build | Composite build |
| --- | --- | --- |
| Components | Root project + subprojects | One build + independent **included builds** |
| Declaration in settings | **include('app', 'lib')** | **includeBuild('../lib')** |
| Number of settings files | Typically one settings file for the build | Each included build has its own settings file and project hierarchy |
| Internal Java dependency | **project(':lib')** | Module coordinates such as **org.example:lib:1.0.0**, substituted |
| Scope of project(':...') | Projects within the same build | Does not cross build boundaries |
| Plugins/repos configuration | Can be configured centrally from the root build, though intentional conventions are preferred | Each build configures independently; does not automatically inherit repos/plugins/catalogs |
| Version catalog | Often shared from the settings of the same build | Not automatically shared across builds |
| Running tasks | **:app:run**, **:lib:test** | **:included-build-name:task** or IncludedBuild task reference |
| Building library independently | Module tasks can be run; however, the module lives inside the shared build | Included library can be opened/run with its own settings |
| Unpublished co-development | **project dependency** | **Automatic/explicit substitution** |
| Sharing build logic | Convention plugins/subprojects, buildSrc/build-logic | **includeBuild** / **pluginManagement.includeBuild** |
| Release/versioning | Easy to coordinate a single release train, though modules can still be published separately | Suitable for builds with independent lifecycles/versions |
| Configuration boundary | Multiple projects belonging to the same Gradle build | Separately configured builds |
| Configuring/acting from root | Root can configure subprojects (should not be overused) | Root cannot use **subprojects{}** to modify included builds |
| Upgrading Gradle | Typically one Wrapper for the build | Each build can have its own Wrapper when run standalone |
| When to choose | Modules within one product, developed/released together | Integrating autonomous builds, testing unpublished libraries, build-logic |

This table represents the **default model**, not a rigid rule. A **multi-project build can also participate in a composite**, and **an included build can itself be a multi-project build**.

## 4. Understanding Root Project, Subproject, Included Build, and Build Tree

### 4.1. Multi-project

~~~text
multi-demo/
├── settings.gradle          <-- one Gradle build
├── build.gradle             <-- optional root configuration
├── app/
│   ├── build.gradle         <-- :app
│   └── src/...
└── lib/
    ├── build.gradle         <-- :lib
    └── src/...
~~~

**settings.gradle** declares:

~~~groovy
rootProject.name = 'multi-demo'
include 'app', 'lib'
~~~

The project paths are:

~~~text
:
:app
:lib
~~~

Example task paths:

~~~text
:app:compileJava
:app:run
:lib:jar
:lib:test
~~~

When running from the root directory, **./gradlew :app:run** selects the **run** task in project **:app**.

### 4.2. Composite with Two Separate Builds

~~~text
workspace/
├── greeting-app/
│   ├── settings.gradle      <-- build A: app
│   ├── build.gradle
│   └── src/...
└── greeting-lib/
    ├── settings.gradle      <-- build B: library
    ├── build.gradle
    └── src/...
~~~

**greeting-app/settings.gradle**:

~~~groovy
rootProject.name = 'greeting-app'
includeBuild('../greeting-lib')
~~~

**greeting-lib/settings.gradle**:

~~~groovy
rootProject.name = 'greeting-lib'
~~~

Build A and build B **do not become two subprojects in a single build**. Each build has its own root project; if the library has additional modules, the library's own settings determine its subprojects.

### 4.3. Build Tree

When Gradle creates a composite, the **build tree** consists of:

~~~text
build tree
  |
  +-- root build (greeting-app)
  |     +-- project :
  |
  +-- included build (greeting-lib)
        +-- project :
~~~

Task paths displayed across the entire build tree can carry the included build prefix:

~~~text
:greeting-lib:compileJava
:greeting-lib:jar
:greeting-app:run   # display depends on build tree/CLI context
~~~

When invoking a task from **greeting-app root**, the app's task is **:run**. When you need to invoke a task of the included library from the app, use a build-tree task path like **:greeting-lib:jar**, or a task dependency provided via the IncludedBuild API.

**Do not equate a task path with project dependency notation**: a build-tree task path can reach an included build's task, but **project(':greeting-lib')** is still not a Java project dependency from the app to the library.

### 4.4. Composite and Multi-Project Can Be Combined

An included build can contain:

~~~groovy
rootProject.name = 'sdk'
include 'api', 'implementation'
~~~

When another root build uses **includeBuild('../sdk')**, the **sdk** build still has its own two subprojects **:api** and **:implementation**. The task paths can be:

~~~text
:sdk:api:compileJava
:sdk:implementation:test
~~~

Java consumers in other builds do not use **project(':sdk:api')**. They use the published module coordinates of the projects belonging to **sdk**, or declare explicit substitution.

## 5. Exact Meaning of include and includeBuild

### 5.1. include Creates ProjectDescriptors in the Same Settings Hierarchy

~~~groovy
include 'app', 'lib'
~~~

Gradle creates project descriptors with conventional paths **app/** and **lib/** (or paths customized via **project(...).projectDir**).

For example:

~~~groovy
include 'services:api'
~~~

corresponds to project path **:services:api** and default directory **services/api**. Colons in a project path represent the hierarchy of **a single build**.

Starting from Gradle 9, included project directories must exist and have appropriate write permissions; do not rely on older versions' behavior that allowed missing directories without failing early.

### 5.2. includeBuild Points to the Root Directory of Another Build

~~~groovy
includeBuild('../greeting-lib')
~~~

Relative paths are resolved from the directory containing the calling settings file. It points to the **build root**, where the library's **settings.gradle** or **settings.gradle.kts** resides, rather than pointing directly to an arbitrary subproject inside the library.

Incorrect example:

~~~groovy
includeBuild('../greeting-lib/src/main/java')
~~~

That is not a root Gradle build directory.

### 5.3. CLI --include-build

You can temporarily include another build for an invocation:

~~~bash
./gradlew run --include-build ../greeting-lib
~~~

This is suitable for temporary co-development when you do not want to edit the settings file. However, when an application needs to resolve unpublished **plugins { id '...' }**, Gradle recommends declaring the included plugin build in **settings.gradle** via **pluginManagement.includeBuild** so plugin resolution works reliably.

Do not use **--include-build** as a mechanism to share configuration between two builds. It creates a composite for the invocation; it does not merge Gradle projects into the same hierarchy.

### 5.4. Do Not Declare the Same Directory as Both Subproject and Included Build

Misleading pattern:

~~~groovy
include 'greeting-lib'
includeBuild('greeting-lib')
~~~

If the same Gradle build is included in both roles, you can encounter name/build path collisions, output contention, or unpredictable configuration. You must decide whether the library is a **subproject of the root** or an **independent included build**, unless there is a special, carefully controlled design.

## 6. Complete Example A: Multi-Project Java 17

We create **one Gradle build** containing subprojects **:greeting-lib** and **:app**. The app calls the library class via **project(':greeting-lib')**.

### 6.1. Directory Tree

~~~text
multi-project-lab/
├── settings.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── greeting-lib/
│   ├── build.gradle
│   └── src/main/java/org/example/greeting/Greeting.java
└── app/
    ├── build.gradle
    └── src/main/java/org/example/app/Main.java
~~~

**A root build.gradle is not required** in this lab. The subprojects declare their own plugins/Java configuration, and the root settings file is sufficient to define the build.

If the workspace does not have a Wrapper yet, use an installed Gradle CLI once to generate it via **gradle wrapper**, then commit **gradlew**, **gradlew.bat**, and **gradle/wrapper/**. Use a Gradle version compatible with Java 17 and the APIs being used.

### 6.2. multi-project-lab/settings.gradle

~~~groovy
rootProject.name = 'multi-project-lab'
include 'greeting-lib', 'app'
~~~

Declare **include**, not **includeBuild**. Both modules reside in a single build with project paths **:greeting-lib** and **:app**.

### 6.3. multi-project-lab/greeting-lib/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

group = 'org.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

The Java library plugin creates main/test source sets, compile/packaging tasks, and outgoing Java variants. **group/version** are declared so the library has a clear identity when published, though the app **does not need a Maven module coordinate** because it uses a direct **project dependency**.

### 6.4. multi-project-lab/app/build.gradle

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
    mainClass = 'org.example.app.Main'
}

dependencies {
    implementation project(':greeting-lib')
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

The line **implementation project(':greeting-lib')** is the centerpiece of a multi-project build:

- **project(...)** looks up a Project within the **same settings hierarchy**.
- Gradle uses the outgoing project's metadata/variants to place the required classes/artifacts/dependencies on the compile/runtime classpath.
- When **:app:compileJava** needs the library's output, Gradle schedules the appropriate producer tasks.
- There is no need to publish **greeting-lib** to Maven Local or Maven Central beforehand.

### 6.5. greeting-lib/src/main/java/org/example/greeting/Greeting.java

~~~java
package org.example.greeting;

public final class Greeting {
    private Greeting() {
    }

    public static String hello(String name) {
        return "Xin chào, " + name + "!";
    }
}
~~~

The code uses the Java standard library with no external dependencies.

### 6.6. app/src/main/java/org/example/app/Main.java

~~~java
package org.example.app;

import org.example.greeting.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
                "OUTPUT=" + Greeting.hello("Gradle"));
    }
}
~~~

**Exact stdout:**

~~~text
OUTPUT=Xin chào, Gradle!
~~~

### 6.7. Run Commands A — Linux/macOS

Run from **multi-project-lab/**:

~~~bash
./gradlew --version
./gradlew projects
./gradlew :greeting-lib:compileJava
./gradlew :app:compileJava
./gradlew :app:run
./gradlew :app:build
./gradlew :greeting-lib:jar
~~~

Task **:app:run** uses the resolved runtimeClasspath, which includes the compiled library output; the console prints the line:

~~~text
OUTPUT=Xin chào, Gradle!
~~~

Gradle may print task status lines, daemon logs, and warnings. The block above shows only the **stdout of Java Main**.

### 6.8. Run Commands A — Windows PowerShell

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat :app:compileJava
.\gradlew.bat :app:run
.\gradlew.bat :app:build
~~~

Maven does not need to be installed to run this application; both Java projects are already in the same Gradle build.

### 6.9. Inspecting the Task Graph and Dependencies

~~~bash
./gradlew :app:compileJava --dry-run
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight \
  --configuration runtimeClasspath \
  --dependency greeting-lib
~~~

In the task graph, you should see the steps needed to compile the library before the app consumes its output. **--dry-run only previews selected tasks**; it does not compile Java and does not guarantee output files exist.

In the dependency report, **:greeting-lib** is a **project dependency**, not an external JAR downloaded from a repository.

### 6.10. One Root, Multiple Project Paths

Run:

~~~bash
./gradlew projects
~~~

The Gradle report will list the root project and subprojects **:app** and **:greeting-lib**. This makes sense because both modules are defined by **a single settings.gradle**.

## 7. Complete Example B: Composite Build Java 17

We build **two independent Gradle builds** side-by-side in a workspace, using a local library **greeting-lib** **without publishing** it beforehand. The Java code remains identical to Example A so that we isolate **build topology** without noise from application logic.

### 7.1. Directory Tree

~~~text
composite-workspace/
├── greeting-app/
│   ├── settings.gradle
│   ├── build.gradle
│   ├── gradlew
│   ├── gradlew.bat
│   ├── gradle/wrapper/...
│   └── src/main/java/org/example/app/Main.java
└── greeting-lib/
    ├── settings.gradle
    ├── build.gradle
    ├── gradlew                 # optional for standalone builds
    ├── gradlew.bat             # optional
    ├── gradle/wrapper/...      # optional
    └── src/main/java/org/example/greeting/Greeting.java
~~~

Each build has its own **settings.gradle**. The Wrapper in **greeting-app/** is used when running the composite from the app. The library can have its own Wrapper for standalone CI; there is no need to run two wrappers simultaneously in the same invocation.

### 7.2. greeting-lib/settings.gradle

~~~groovy
rootProject.name = 'greeting-lib'
~~~

The library's root project name is **greeting-lib**. This is also the **project.name** used for default dependency substitution of a single-project included build.

### 7.3. greeting-lib/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

group = 'org.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

Two key values:

- **group = 'org.example'**
- **project.name = 'greeting-lib'** (from settings)

The auto-substitution mechanism can treat this included build as providing module coordinate **org.example:greeting-lib**. **Version** still matters for publishing, but default auto-substitution primarily matches by **group + name**, without requiring an existing published JAR.

### 7.4. greeting-app/settings.gradle

~~~groovy
rootProject.name = 'greeting-app'
includeBuild('../greeting-lib')
~~~

**includeBuild** is placed in the app settings, with path **../greeting-lib** pointing to the library's build root. There is no **include 'greeting-lib'** here; the library does not become a **:greeting-lib** subproject of the app.

### 7.5. greeting-app/build.gradle

~~~groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'org.example.app.Main'
}

dependencies {
    implementation 'org.example:greeting-lib:1.0.0'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

**This is the central difference in Example B.**

The application declares a dependency in the form **group:name:version**, just as it would when consuming a library from a Maven repository. However, Gradle knows that included build **greeting-lib** has a local project with matching **group + name**, so it automatically replaces the external module dependency with the local project dependency during resolution.

As a result, the application can compile and run without ever publishing **org.example:greeting-lib:1.0.0** to Maven Central or Maven Local.

**repositories { mavenCentral() }** is declared in the app so other external dependencies have a place to resolve; it is **not where the local library is published**. When substitution works, Gradle selects the local project without needing a published version of greeting-lib itself on Maven Central.

### 7.6. Java Files

**composite-workspace/greeting-lib/src/main/java/org/example/greeting/Greeting.java**:

~~~java
package org.example.greeting;

public final class Greeting {
    private Greeting() {
    }

    public static String hello(String name) {
        return "Xin chào, " + name + "!";
    }
}
~~~

**composite-workspace/greeting-app/src/main/java/org/example/app/Main.java**:

~~~java
package org.example.app;

import org.example.greeting.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
                "OUTPUT=" + Greeting.hello("Gradle"));
    }
}
~~~

This is all the Java source needed to compile with the Gradle demo. No extra bootstrap class is needed.

### 7.7. Run Commands B — Linux/macOS

From **composite-workspace/greeting-app/**:

~~~bash
./gradlew --version
./gradlew projects
./gradlew :compileJava --dry-run
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency greeting-lib
./gradlew run
./gradlew build
~~~

**Exact stdout from Java Main:**

~~~text
OUTPUT=Xin chào, Gradle!
~~~

Gradle may print task names from the included build before running the app; that is the task graph constructed due to dependency substitution.

### 7.8. Run Commands B — Windows PowerShell

From **composite-workspace\greeting-app**:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat :compileJava --dry-run
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat run
.\gradlew.bat build
~~~

There is **no** need to turn **greeting-lib** into a subproject. The Gradle composite builds the local library when the app requests its classes/artifacts via the resolved dependency.

### 7.9. Running the Library Independently

From **composite-workspace/greeting-lib/**:

~~~bash
./gradlew build
./gradlew jar
~~~

If the library does not have its own Wrapper yet, you can use an installed Gradle CLI to run **gradle build** or generate a Wrapper once and commit it. The library does not require **greeting-app/settings.gradle** to build its own classes.

**This is the architectural capability of composite builds:** each build keeps its own settings/plugins/repos and can be opened/tested/published independently; the composite merely connects them when they need to be developed/verified together.

### 7.10. Why Is project(':greeting-lib') Wrong in Example B?

If you change:

~~~groovy
dependencies {
    implementation project(':greeting-lib')
}
~~~

in **greeting-app/build.gradle**, Gradle will look for a subproject path **:greeting-lib** in **greeting-app's settings**. However, settings only contains:

~~~groovy
rootProject.name = 'greeting-app'
includeBuild('../greeting-lib')
~~~

So that subproject does not exist; you will get an **UnknownProjectException** or a message stating the Project could not be found.

Use:

~~~groovy
dependencies {
    implementation 'org.example:greeting-lib:1.0.0'
}
~~~

so Gradle automatically substitutes the local included project via the composite mechanism.

## 8. Comparing Java 17 at the Standalone Compiler Level

To see that the difference lies in **Gradle topology** rather than Java logic, you can compile the same two classes with JDK 17 without Gradle dependency resolution.

### 8.1. Using Sources from Multi-Project

From **multi-project-lab/** on Linux/macOS:

~~~bash
mkdir -p out

javac --release 17 -encoding UTF-8 -d out \
  greeting-lib/src/main/java/org/example/greeting/Greeting.java \
  app/src/main/java/org/example/app/Main.java

java -cp out org.example.app.Main
~~~

Stdout:

~~~text
OUTPUT=Xin chào, Gradle!
~~~

### 8.2. Using Sources from Composite

From **composite-workspace/**:

~~~bash
mkdir -p out

javac --release 17 -encoding UTF-8 -d out \
  greeting-lib/src/main/java/org/example/greeting/Greeting.java \
  greeting-app/src/main/java/org/example/app/Main.java

java -cp out org.example.app.Main
~~~

Identical stdout:

~~~text
OUTPUT=Xin chào, Gradle!
~~~

### 8.3. Windows PowerShell

Multi-project:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out greeting-lib\src\main\java\org\example\greeting\Greeting.java app\src\main\java\org\example\app\Main.java
java -cp out org.example.app.Main
~~~

Composite, from **composite-workspace**:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out greeting-lib\src\main\java\org\example\greeting\Greeting.java greeting-app\src\main\java\org\example\app\Main.java
java -cp out org.example.app.Main
~~~

**Verification boundary:** manual javac/java only proves that the two Java classes have valid syntax/logic. The **Gradle commands** in sections 6 and 7 are what verify multi-project task wiring, project dependencies, included builds, and dependency substitution.

## 9. Comparison Table of the Two Examples

| Item | Multi-project A | Composite B |
| --- | --- | --- |
| Root settings | multi-project-lab/settings.gradle | greeting-app/settings.gradle |
| Does the library have its own settings? | No | Yes, greeting-lib/settings.gradle |
| Settings declaration | **include 'greeting-lib', 'app'** | **includeBuild('../greeting-lib')** |
| App project path | **:app** | **:** of greeting-app |
| Library identity in app build | **project(':greeting-lib')** | **org.example:greeting-lib:1.0.0** |
| How Gradle finds the library | Project descriptor in the same build | Included build substitution by group/name |
| Command to run app | **./gradlew :app:run** | **./gradlew run** |
| Must library be published first? | No | No |
| Does library run standalone outside app? | Depends on the same settings when using project paths | Has its own build root/settings |
| Dependency report | Project dependency :greeting-lib | Module dependency substituted by included project |
| Java stdout | OUTPUT=Xin chào, Gradle! | OUTPUT=Xin chào, Gradle! |
| When switching to Maven artifact? | Usually replace project dependency with module coordinate | Remove includeBuild, keep module coordinate and add repository containing artifact |

**A composite can use a multi-project build as an included build**. Therefore, the question should not be “which is stronger, composite or multi-project?”, but rather “where should the autonomy boundaries of the builds be?”.

## 10. How Does Automatic Dependency Substitution Work?

When adding:

~~~groovy
includeBuild('../greeting-lib')
~~~

Gradle analyzes the projects in the included build to identify which module coordinates they can provide.

Under the default mechanism:

~~~text
module identity = project.group : project.name
~~~

For example:

~~~text
included build:
  project.group = org.example
  project.name  = greeting-lib

consumer request:
  org.example:greeting-lib:1.0.0

Gradle resolves to:
  included project greeting-lib
~~~

Important points:

- Default substitution uses **group + project.name** of the included project to match a module.
- **Version** in the dependency notation is still part of the requested module coordinate, but default substitution does not require that exact JAR version to have been published.
- Once substituted, Gradle resolves against local project/variants instead of downloading the remote version of that module.
- The local project's producer tasks are added to the graph when the consumer needs its outputs.
- This supports the **edit library → run app** loop without continuously running publishToMavenLocal.

### 10.1. Verifying Substitution from the Dependency Report

In the composite app:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency greeting-lib
~~~

In the dependency graph, an entry can show that module request **org.example:greeting-lib:1.0.0** is converted into a local project via composite. How Gradle displays the arrow, project path, or selection reason may vary by version/graph; do not compare console text as an immutable API.

### 10.2. Why Does Name Matter?

If the library build has:

~~~groovy
rootProject.name = 'greeting-implementation'
~~~

but the app requests:

~~~groovy
implementation 'org.example:greeting-lib:1.0.0'
~~~

then **project.name** is **greeting-implementation**, which does not match **greeting-lib**. Default substitution may not happen; Gradle will try to resolve the external module via repositories. If the artifact has not been published, the build fails.

**Fix:** rename the project to match the public coordinate, or declare the appropriate explicit substitution.

### 10.3. When Publication artifactId Differs from project.name

A library may publish a custom Maven artifact ID like **greeting-api**, while the Gradle project name is **greeting-lib**. Default auto-substitution looks at **project.group/project.name**, and does not necessarily understand a custom artifactId on MavenPublication.

You need explicit mapping or to align identity between the project and the published artifact. Do not assume **maven-publish** automatically provides every mapping needed for composite builds.

### 10.4. Version Conflicts and Divergence from the Published Module

In a composite, Gradle can select the local included project instead of the published coordinate, and it does not check the remote published JAR in the same way. This means:

- A consumer can build successfully against local source that is **newer** than the released artifact.
- When removing includeBuild and returning to the published artifact, tests may fail.
- A custom publication with POM/variants/capabilities differing from the local project can lead to two different dependency graphs.
- Substituting a transitive dependency module can change resolution compared to production.

Therefore, before releasing, you should have a CI job testing **actual published artifacts** or a staging repository, not only composite builds from source.

## 11. Explicit Dependency Substitution

### 11.1. When Is It Needed?

- **project.name** differs from Maven **artifactId**.
- The included build does not set **group** to match the published module.
- A build has multiple publications from the same project.
- The publication uses variants/configurations different from the default project model.
- You need to map an old module to a new project during refactoring.
- You want to explicitly specify which module is substituted in the composite.

### 11.2. Example of a Library Named Differently from Its Module Coordinate

Suppose the library build root is still named **greeting-lib**, but the consumer uses public module **org.example:greeting-api:1.0.0**.

Replace the contents of **greeting-app/settings.gradle** with:

~~~groovy
rootProject.name = 'greeting-app'

includeBuild('../greeting-lib') {
    dependencySubstitution {
        substitute module('org.example:greeting-api') using project(':')
    }
}
~~~

And in **greeting-app/build.gradle**:

~~~groovy
dependencies {
    implementation 'org.example:greeting-api:1.0.0'
}
~~~

**This is an alternative variant**; do not apply it simultaneously with the **org.example:greeting-lib** dependency of Lab B if you want to observe a single mapping cleanly. **project(':')** inside the **dependencySubstitution block of includeBuild** refers to the **root project of the included build greeting-lib**, not the root app. This is a special DSL context; do not copy it into **dependencies { implementation project(':') }**.

### 11.3. Mapping a Subproject in an Included Multi-Project Build

If included build **sdk** has subproject **:api**:

~~~groovy
includeBuild('../sdk') {
    dependencySubstitution {
        substitute module('org.example:sdk-api') using project(':api')
    }
}
~~~

Condition: **../sdk/settings.gradle** actually includes **api**, and that project has an appropriate Java/library component. This mapping belongs to the consumer's app settings and applies only within that composite.

### 11.4. Substitution May Not “Propagate Back” to Standalone Builds

Explicit substitution rules declared in **greeting-app** do not automatically exist when running a standalone invocation inside **greeting-lib**. The library still uses its own settings/configuration and has no knowledge of every consumer's mappings.

If you want two-way consistency, design group/project.name to match published coordinates so auto-substitution works naturally. When that is not possible, declare mappings in the right build contexts or use appropriate release/testing tools.

## 12. Project Dependency vs. Module Dependency: Do Not Confuse the Two Forms

### 12.1. Multi-Project Direct Dependency

~~~groovy
dependencies {
    implementation project(':greeting-lib')
}
~~~

Gradle does not need to know the Maven group/artifactId of :greeting-lib to locate the project: **:greeting-lib** is a project path within the **current settings hierarchy**.

### 12.2. Composite Dependency

~~~groovy
dependencies {
    implementation 'org.example:greeting-lib:1.0.0'
}
~~~

Gradle sees the module coordinate and applies substitution rules across the build tree when an included build provides the matching module.

### 12.3. Do Not Write project(':included-build-name:subproject') to Cross Boundaries

Wrong:

~~~groovy
dependencies {
    implementation project(':greeting-lib')
}
~~~

if **greeting-lib** was only added via **includeBuild**, not **include**. The project(...) syntax uses a project path **within the same build**; it is not an API to reach any arbitrary build-tree node.

### 12.4. Do Not Use dependsOn in Place of a Java Dependency

Another wrong choice:

~~~groovy
tasks.named('compileJava') {
    dependsOn gradle.includedBuild('greeting-lib').task(':jar')
}
~~~

This line can ensure a task runs beforehand, but it **does not automatically add the library JAR/classes to the Java compiler classpath**. Java requires declaring **implementation 'org.example:greeting-lib:1.0.0'** or a dependency model with appropriate variants/artifacts.

A **task dependency** only describes execution order / producer tasks. A **Java module dependency** describes the classes/artifacts/dependency graph needed for compile/runtime.

## 13. Invoking Tasks of an Included Build

### 13.1. CLI Task Path

From **greeting-app/**, you can run:

~~~bash
./gradlew :greeting-lib:jar
./gradlew :greeting-lib:compileJava
./gradlew run
~~~

Here **:greeting-lib** is the name/build-tree path of the included build. The library itself has root project **:** when standalone. With an included multi-project build, the path can include the subproject name, such as **:sdk:api:test**.

### 13.2. IncludedBuild API

In **greeting-app/build.gradle**, you can add a task:

~~~groovy
tasks.register('verifyIncludedLibrary') {
    group = 'verification'
    description = 'Runs check in the included library build'

    dependsOn gradle.includedBuild('greeting-lib').task(':check')
}
~~~

Then:

~~~bash
./gradlew verifyIncludedLibrary
~~~

Gradle will run task **:check** of included build **greeting-lib** per the declared dependency. Do not use **tasks.named(':greeting-lib:check')** pretending it belongs to the app project itself; **IncludedBuild.task(...)** is the right API to reference a task in another build.

### 13.3. Cross-Build Tasks Do Not Mean Cross-Build Projects

A composite allows a root orchestration task to depend on included tasks, such as running library and app tests/verification in a single CI invocation. However, **the included build does not appear in the app's subprojects{}** and the root cannot arbitrarily use **project(':greeting-lib')**.

### 13.4. Running Tasks in a Root Orchestration Build

Another monorepo layout:

~~~text
workspace/
├── orchestration/
│   ├── settings.gradle
│   └── build.gradle
├── application-build/
│   ├── settings.gradle
│   └── build.gradle
└── library-build/
    ├── settings.gradle
    └── build.gradle
~~~

**orchestration/settings.gradle**:

~~~groovy
rootProject.name = 'orchestration'
includeBuild('../application-build')
includeBuild('../library-build')
~~~

**orchestration/build.gradle**:

~~~groovy
tasks.register('verifyAll') {
    dependsOn gradle.includedBuild('application-build').task(':check')
    dependsOn gradle.includedBuild('library-build').task(':check')
}
~~~

This is an **alternative architecture** with a dedicated root orchestrator, requiring both included builds to have **:check** tasks at their roots; do not copy it verbatim into Lab A or B since the names/directories differ. Running **./gradlew verifyAll** from the orchestration root instructs Gradle to invoke checks in both builds.

### 13.5. Colliding Build-Tree Path Names

An included build's name is usually derived from its directory name. If two builds share the same build path or a build path collides with a root project path, Gradle requires resolving the collision.

For example:

~~~groovy
includeBuild('../library-build') {
    name = 'external-library-build'
}
~~~

This is an illustrative configuration to change the **build path name** in the composite; it **does not automatically change** the group/name of the published Java module. Build-tree path uniqueness is a task/project identification concern; Maven module identity is a dependency substitution concern.

## 14. Configuration Boundaries: Same Build vs. Different Builds

### 14.1. Multi-Project: Root Can Manage Subprojects

A root build script can use:

~~~groovy
subprojects {
    repositories {
        mavenCentral()
    }
}
~~~

This syntax is valid in a multi-project build, though many modern projects prefer **dependencyResolutionManagement**, convention plugins, and per-module configuration to avoid coupling and eager cross-project configuration.

In multi-project builds, root settings can declare:

~~~groovy
dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

and subprojects in the build use the corresponding repositories policy. Do not default to broad **allprojects/subprojects** blocks when convention plugins and lazy configuration are a better fit.

### 14.2. Composite: Included Builds Have Their Own Settings

If **greeting-app** declares:

~~~groovy
repositories {
    mavenCentral()
}
~~~

that **does not automatically apply** to **greeting-lib**. Similarly:

- Root **pluginManagement.repositories** are not automatically shared with included builds.
- Root **dependencyResolutionManagement.repositories** do not automatically apply to included builds.
- Root **version catalogs** do not automatically become the catalog of an included build.
- Root **buildSrc** is not automatically used by included builds.
- Root **gradle.properties** user-defined values are not automatically inherited by included builds via file configuration; properties passed via CLI/system properties follow their own rules.
- Root **subprojects {}** only operates within the root build's project hierarchy.

For the library to resolve external dependencies, it must declare repositories or apply an appropriate organization convention/plugin/setup **within the library's own build**.

### 14.3. Use Proper Plugins to Share Conventions

If two builds must standardize on Java 17, compiler flags, repositories/security rules, or dependency version constraints, do not copy a **subprojects{}** block from the app and expect Gradle to apply it to the included library.

Options:

1. Create an independent convention plugin in **build-logic** and include it appropriately in each build.
2. Publish an internal Gradle plugin to a trusted plugin repository.
3. Use organization init scripts or enterprise policies with clear scope.
4. Use version catalogs in each settings file or publish a shared catalog, without assuming automatic sharing.
5. Configure CI/toolchain/repository credentials via managed shared mechanisms while respecting build isolation.

### 14.4. Properties and CI Variables

In a composite build, the main build's **gradle.properties** does not automatically become the properties file of every included build. Meanwhile, **-P** on the Gradle CLI or **-D** JVM system properties propagate across the invocation/build tree as documented by Gradle.

To configure credentials safely:

- Provide secrets via properly scoped CI environment/secret managers.
- Avoid printing resolved property values in build logs.
- Do not commit private repository tokens into individual builds.
- Do not rely on absolute paths to a developer's **~/.gradle/**.
- Verify using the Gradle Wrapper in CI on a clean workspace.

## 15. Composite Builds for Convention Plugins and Build Logic

A very important use case is not Java libraries, but **build logic**.

### 15.1. buildSrc and build-logic

**buildSrc** is an automatically discovered Gradle mechanism for build logic. In large codebases, many teams extract custom plugins into an independent **build-logic** build for clearer boundaries and independent code/test management.

For example:

~~~text
product/
├── settings.gradle
├── build.gradle
├── app/build.gradle
└── build-logic/
    ├── settings.gradle
    ├── build.gradle
    └── src/main/java/... plugin implementation ...
~~~

In settings:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}
~~~

Then a project build script can apply the plugin ID published by build-logic.

### 15.2. pluginManagement.includeBuild for Plugins

Example in **settings.gradle**:

~~~groovy
pluginManagement {
    includeBuild('build-logic')

    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
~~~

If the included plugin build registers plugin ID **org.example.java-conventions**, a project build script can do:

~~~groovy
plugins {
    id 'org.example.java-conventions'
}
~~~

**Note:** This is an illustrative snippet; plugin ID **org.example.java-conventions** must actually be exposed by build-logic via **java-gradle-plugin** or an appropriate mechanism. A plugin does not exist automatically just because a directory named build-logic exists.

### 15.3. Settings Plugins and Plugin Resolution Timing

If you want to apply a **settings plugin** from an included build inside the settings script itself, Gradle instructs placing **includeBuild** inside the **pluginManagement** block before the **plugins** block that uses it. Calling **includeBuild(...)** arbitrarily after the settings plugin needs to be resolved can be too late or invalid for the plugins DSL.

### 15.4. Regular includeBuild vs. pluginManagement.includeBuild

- **includeBuild('library')** at settings level: typically used to bring a library/producer build into the composite, enabling module dependency substitution.
- **pluginManagement { includeBuild('build-logic') }**: registers a plugin-producing build for plugin resolution in **plugins {}**.
- Both involve included builds, but their goals differ. When plugins are used in build scripts, prefer the documented approach aligned with the plugin resolution lifecycle.

Do not declare a fake plugin ID and then use **implementation project(':build-logic')** in a Java application; build logic belongs to the Gradle plugin classpath, not a production Java library.

## 16. When to Choose Multi-Project?

Multi-project is appropriate when:

- Modules are components of **a single product**.
- You want one settings hierarchy for the entire system.
- Dependencies between modules are mostly **project(...)**.
- The team accepts fairly synchronized release/dependency governance.
- You want simple task orchestration and IDE import for modules in the same repository.
- You want centralized, transparent management of toolchains, repositories, and conventions.
- Boundaries between modules are primarily **code architecture**, without needing **independent build configuration** boundaries.

For example:

~~~text
ecommerce/
  settings.gradle
  domain/
  persistence/
  api/
  web/
  tests/
~~~

Modules **domain → persistence → web** are usually edited and tested together; direct project dependencies work naturally.

### 16.1. Advantages

- Single hierarchy with readable project paths.
- No need for exact module coordinates to depend on internal modules.
- Leverages variant-aware project dependencies.
- Shared settings help maintain repository/plugin/version catalog rules.
- Gradle builds the task graph with cross-project dependency relationships inside the same build.
- Easy to run **./gradlew build** across the build under shared policies.
- Easier for newcomers to learn Gradle projects/subprojects.

### 16.2. Costs/Limitations

- The root build can grow large if there are too many subprojects and coupled build logic.
- Broad root **subprojects{}** configuration can hurt configuration time and Isolated Projects compatibility.
- A single dependency graph spanning many projects across teams/domains can lead to hard-to-control cross-dependencies.
- Per-module version/release independence requires separate governance despite living in the same build.
- Extracting a module into a standalone library may require refactoring settings, publication, and CI.

Do not assume multi-project is always slow; with configuration cache, build cache, lazy configuration, and task configuration avoidance, a large multi-project build can perform very well.

## 17. When to Choose Composite?

Composite is appropriate when:

- An app consumes an **independent library** being co-developed but not yet published.
- Repositories/builds have independent CI, releases, groups/versions, or ownership.
- A monorepo has multiple self-contained Gradle builds and needs an orchestration root.
- You want to separate **build-logic/convention plugins** from application projects.
- You need to test a local version of a module instead of a Maven-published artifact in the short term.
- You want integration testing across builds without forcing them to share all settings.
- Library developers need to open/test their build independently in an IDE.

### 17.1. Advantages

- Substitutes external dependencies with local source without continuously publishing snapshots.
- Included builds retain their own settings, scripts, and repository policies.
- Independent boundaries help large codebases divide responsibilities.
- Can coordinate one library and multiple consumers in the same build tree.
- Lets you test library/API changes directly with the consuming application.
- Cleanly isolates build logic into an included plugin build.

### 17.2. Costs/Limitations

- Requires understanding dependency substitution, group/name/project identity.
- Included builds do not automatically share repositories/plugins/version catalogs.
- Custom publications/variants can differ from project substitution.
- CI must test both local-substitution mode and published-artifact mode when it matters.
- Build tree paths must be unique.
- Multiple concurrent Gradle invocations including the same build can hit file/project locking conflicts.
- Auto-discovery of substitutions incurs configuration cost when included builds are very large.
- Not every plugin ecosystem handles composite/cross-build tasks identically.

### 17.3. Deciding by Questions

Ask in order:

1. Do the two pieces of code genuinely need **independent settings/build lifecycles**?
2. Are they usually edited/released together or versioned separately?
3. Does the app consume the library as **published module coordinates**?
4. Must the library run standalone with no knowledge of the app?
5. Do you need to substitute local source for repository artifacts during development?
6. Is there build-logic/convention plugin work needing its own boundary?
7. Can CI verify the published artifact contract?
8. Can the team manage group/name, substitution, repository policies, and build paths?

If most answers point to “one product, shared configuration, direct linking,” start with multi-project. If you need “autonomous builds, local substitution, and integration at release boundaries,” composite is a better fit.

## 18. Publication and Dependency Substitution Are Not Identical

### 18.1. Project Output Can Differ from Published Artifacts

A **java-library** project has API/runtime variants under the Gradle model. When published via **maven-publish**, POM/Gradle Module Metadata can be customized:

- Renamed artifact IDs.
- Manually modified dependency declarations.
- One publication producing multiple artifacts.
- Capabilities/variants declared only at the publication layer.
- Additional classifiers/sources/Javadoc/shadowed artifacts attached separately.
- A custom configuration published instead of the default Java component.

Composite **default project substitution** does not necessarily reproduce every behavior of a **published module** in a repository. Gradle docs warn that builds with custom publications may not be fully compatible with default substitution.

### 18.2. “Using Local” Is Not “Running the Exact Published Version”

Suppose the app requests:

~~~groovy
implementation 'org.example:greeting-lib:1.0.0'
~~~

and uses includeBuild pointing to a working tree with uncommitted changes. The app may run with new source code rather than the **1.0.0** JAR published last week. This is very useful for testing APIs, but it can also mask regressions upon deployment.

Therefore, release verification should include:

1. Building/testing the library.
2. Publishing the library to a staging repository (or local test Maven repository).
3. In a consumer verification job, resolving the published/staging artifact by exact coordinate.
4. Running unit/integration tests against **published metadata**, not only local project substitution.
5. Comparing dependency graphs/runtime behavior when discrepancies occur.
6. Releasing/promoting based on verified checksums/versions.

### 18.3. Disabling Global Substitutions When You Truly Want the Published Module

Gradle allows disabling rules on a specific configuration:

~~~groovy
configurations.named('runtimeClasspath') {
    resolutionStrategy.useGlobalDependencySubstitutionRules = false
}
~~~

**This is an illustrative diagnostic/alternative policy snippet; do not paste it into Lab B**, because it will force runtimeClasspath to look for published **org.example:greeting-lib:1.0.0** in repositories, and the lab has not published it so resolution would fail.

When testing an actual published build, you must configure a repository containing the real artifact and review **all configurations that need resolution** (compile/runtime/test/runtime variants), not just runtimeClasspath. Do not let one classpath pull local source while another pulls a published binary without clear intent.

### 18.4. A Local Composite Does Not Publish as a Single Artifact

**includeBuild** does not automatically produce a “composite JAR”. Each project in each build retains its own **jar/publish** tasks and publications. A composite root can orchestrate tasks, but it does not automatically publish multiple builds as a single Maven coordinate.

When releasing multiple modules, clearly define artifact coordinates, versions, repositories, and release order for each build. **Task dependencies** do not replace **publication/dependency metadata**.

## 19. Configuration-on-Demand, Build Performance, and Isolation

### 19.1. Composite Auto-Discovery Has a Cost

To discover module identities automatically, Gradle must inspect projects belonging to included builds. With a very large included build, auto-discovery may force many projects to be configured to determine group/name, even if the invocation only needs one small library.

According to Gradle documentation, when **configuration-on-demand** is enabled, **explicit dependency substitutions** can help avoid configuring unnecessary included builds; conversely, relying solely on default discovery can incur significant startup cost.

Do not assume “composite is always faster than multi-project.” Actual performance depends on:

- Number of projects/configuration scripts.
- How plugins are applied.
- Lazy task registration and configuration avoidance.
- Configuration cache.
- Dependency metadata/variant resolution.
- Output reuse/build cache.
- Number of configured included builds.
- CI parallelism and workspace layout.

### 19.2. Configuration Cache Does Not Merge Two Builds into One

**Configuration cache** stores/reuses configuration results when compatible. It does not cause included builds to share root settings, repositories, or source sets. A build plugin that relies on mutable global state, eager file reads, or improper task graph APIs can break caching even with a valid composite structure.

Measure it:

~~~bash
./gradlew help --configuration-cache
./gradlew run --configuration-cache
./gradlew run --configuration-cache
~~~

The third command can reuse the cache entry if inputs/configuration are compatible. Do not assume cache output is always reused across every Gradle version/plugin; inspect actual logs and the configuration-cache report.

### 19.3. Build Cache and Project Outputs

A **build cache** can help reuse task outputs across invocations—whether standalone or composite—if tasks are cacheable and inputs/toolchains match. However, caching does not replace dependency substitution or publication versioning.

### 19.4. Running Multiple Composite Invocations Concurrently

One included build can be used concurrently by two Gradle invocations from two different workspace roots. Gradle docs warn that multiple composite builds can conflict when they include **the same physical build** simultaneously, because project locks are not shared in a way that guarantees safety across invocations.

In CI, you should:

- Provide separate workspaces for parallel jobs rather than writing to shared output directories.
- Avoid running multiple invocations writing build outputs to the same location.
- Consider serialized access or isolated checkouts when sharing a physical included library.
- Never delete an included project's build/ directory while another invocation is using it.
- Verify Gradle daemon/cache concurrency in practice.

## 20. Build Naming and Namespace Collisions

### 20.1. Task Identity Across the Build Tree

Gradle must uniquely identify tasks/projects across the build tree. If the root has subproject **:greeting-lib** and an included build is also named/pathed **greeting-lib**, a naming collision can occur.

For example:

~~~groovy
includeBuild('../greeting-lib') {
    name = 'local-greeting-source'
}
~~~

After renaming the build path, tasks can be selected via:

~~~bash
./gradlew :local-greeting-source:jar
~~~

**However, the Java dependency coordinate may still be org.example:greeting-lib**, because changing the build path name does not automatically change **project.group/project.name**.

### 20.2. Nested Composites Are Flattened

An included build can itself include another build. Modern Gradle describes the build tree as flattened for nested composites so that included builds have unique build paths. Thus, nested build names must still avoid collisions across the entire tree.

Do not use ambiguous relative task paths or project(...) to cross boundaries; check **./gradlew projects** and the Build Tree/IncludedBuild API documentation when in doubt.

### 20.3. Do Not Rename Directories Arbitrarily

The default included build path name can come from the directory name. Renaming a directory in a monorepo can affect task paths, settings inclusions, and CI scripts referencing it, even if the Java module coordinate stays unchanged.

Solution: use **includeBuild('path') { name = 'stable-build-name' }** when you need a stable task/build-tree identifier while managing module identity separately.

## 21. CI and Local Development: Verification Strategies

### 21.1. Multi-Project CI

A simple pipeline:

~~~bash
./gradlew --no-daemon clean build
./gradlew :app:run
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

From a multi-project root, **build** can run lifecycle tasks across subprojects when selected by conventions. For explicit policies, specify exact tasks (**:app:check**, **:greeting-lib:check**, **:app:assemble**) and collect per-module JUnit reports.

### 21.2. Composite Co-Development CI

From **greeting-app**:

~~~bash
./gradlew --no-daemon run
./gradlew :greeting-lib:check
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency greeting-lib
~~~

This confirms the local library is used when compiling/running the app. To test the API contract as a published artifact, add a separate job without substitution.

### 21.3. Two-Mode CI

A reliable strategy for an independently released library:

| Mode | How the library is resolved | What it verifies |
| --- | --- | --- |
| **Co-development** | includeBuild → local source | Editing library/app together and catching breakages early |
| **Published contract** | module dependency from staging/release repo | POM/metadata/variants, transitive dependencies, and actual artifact |

The first mode **does not replace** the second. Especially with custom publications, relocated/shadowed variants, or platform metadata, discrepancies may only surface when consuming the published artifact.

### 21.4. Do Not Run publishToMavenLocal Just to Make Composite Work

A common antipattern:

~~~bash
cd greeting-lib
./gradlew publishToMavenLocal

cd ../greeting-app
./gradlew run
~~~

With a proper composite and auto-substitution, you generally do not need this publish/copy-JAR loop. Running publishToMavenLocal before every source edit sacrifices immediate feedback and can leave stale artifacts behind.

However, **publishToMavenLocal/staging** still serves a purpose when you intentionally want to test the **published artifact contract**. Do not eliminate those tests just because the composite runs.

## 22. Migrating from Multi-Project to Composite

### 22.1. Step 1 — Identify the Real Boundary

Before extracting :greeting-lib:

- Does the library have separate consumers or versioning?
- Does it need to be built/tested/published independently?
- Are there shared libraries that the library implicitly inherits from the root build script?
- Are there plugins/repositories/version catalogs supplied only by root settings?
- Is there cross-project task wiring using **project(':...')**, **tasks.getByPath**, or **subprojects{}**?

These are couplings that must be untangled or re-expressed when changing the build boundary.

### 22.2. Step 2 — Make the Library Autonomous

Add to the library directory:

~~~text
greeting-lib/settings.gradle
greeting-lib/build.gradle
~~~

And ensure:

- Plugins/toolchains/repos/dependency constraints are defined inside the library's build.
- **group** and **project.name** match the intended published module coordinate.
- Appropriate Wrapper/test tasks/CI exist for standalone execution.
- There are no **project(':some-root-module')** references back to the old build.
- Sufficient publication metadata is configured if the library will be released.

### 22.3. Step 3 — Replace include with includeBuild

From:

~~~groovy
rootProject.name = 'multi-project-lab'
include 'app', 'greeting-lib'
~~~

to an app root settings:

~~~groovy
rootProject.name = 'greeting-app'
includeBuild('../greeting-lib')
~~~

These are **two different architectures**, not necessarily a two-line edit in the same directory if the directory layout has not been separated yet.

### 22.4. Step 4 — Replace Project Dependency with Module Coordinate

From:

~~~groovy
implementation project(':greeting-lib')
~~~

to:

~~~groovy
implementation 'org.example:greeting-lib:1.0.0'
~~~

And verify the included build's group/name. If the publication artifactId differs, declare explicit substitution.

### 22.5. Step 5 — Review Task References

References like:

~~~groovy
tasks.named(':greeting-lib:test')
~~~

in the root project are not a safe way to access an included build's task. Use:

~~~groovy
gradle.includedBuild('greeting-lib').task(':test')
~~~

to declare cross-build task dependencies when truly needed. Java compile/runtime dependencies must still go through module coordinates.

### 22.6. Step 6 — Test Both Modes

- Library runs standalone.
- App runs in composite with no published artifact.
- App runs against published/staging module with no includeBuild.
- Dependency graph/classpath is not missing libraries.
- CI reports/versions/artifact coordinates are stable.
- Gradle Wrapper/toolchain and IDE import work properly.

If a step is missed, the migration “looks separated in directories” while the actual build still depends on old root configuration.

## 23. Migrating from Composite Back to Multi-Project

If previously separate builds become a single product on a shared release train and always change together, you can merge them into a multi-project build.

Approach:

1. Choose one root settings file.
2. Move modules into appropriate project directories.
3. **include(...)** the required modules in a single build.
4. Convert module coordinate dependencies to **project(...)** where appropriate.
5. Move conventions/plugins/repositories into an intentional shared policy.
6. Fix project path names and build scripts that still rely on standalone settings.
7. Verify publication coordinates/versioning (changing project.name can alter artifactId).
8. Run full compile/test/assemble and inspect the dependency report.

**It is not mandatory** to remove the ability to publish a library separately just because it becomes a subproject. Multi-project builds and independent Maven publications are not mutually exclusive.

## 24. Common Errors and Fixes

| Error or Symptom | Common Cause | Fix |
| --- | --- | --- |
| **UnknownProjectException** on project(':greeting-lib') | Library is only an included build | Use module coordinate and auto/explicit substitution |
| Gradle tries to download module from Maven Central | group/name does not match included project | Check group, rootProject.name, explicit substitution |
| Included build missing repositories | Root repositories do not auto-apply | Declare repositories inside the included build |
| Included build missing plugin version | Independent pluginManagement/version catalogs | Declare separately or use a shared convention plugin |
| **:greeting-lib:run** does not exist | Library lacks application/run task | Select :greeting-lib:jar/check or register an appropriate task |
| Task path collision | Included build name collides with root project path | Rename build path via includeBuild { name = '...' } |
| App compileJava runs before library? | Java module dependency not declared properly | Use implementation GAV/project instead of bare dependsOn |
| App picks up old library after edits | Resolving remote module, auto-substitution did not match | Check dependencyInsight and settings.includeBuild |
| Build passes in composite but fails on deploy | Local project model differs from published artifact | Test staging/published dependency graph |
| buildSrc plugin unavailable in included build | buildSrc belongs to a single build | Move logic into a shared plugin/included build |
| **project(':sdk:api')** fails | Crossing build boundary with project notation | Use published module coordinate or substitution |
| Included library settings.gradle not found | includeBuild points to wrong root directory | Fix relative path from consumer's settings file |
| Composite configures too many modules | Auto-discovery substitutions on large included multi-project | Consider explicit mappings, lazy config, profile configuration time |
| SNAPSHOT does not update when app runs | Actual dependency is still a published snapshot/cache | Verify substitution and build-tree tasks |
| Multiple CI jobs cause lock/output conflicts | Same physical included build used by two invocations | Use isolated checkouts/workspaces |
| Root subprojects{} does not affect library | Included build is not in root subprojects | Move policy to convention plugin / build's own config |
| Root gradle.properties unavailable in library | User-defined properties not shared via file | Define in the target build or pass via CLI/env per policy |
| App has Gradle wrapper, library wrapper differs | Standalone builds have different toolchains/versions | Standardize CI compatibility, verify composite |
| **:app:run** fails in composite sample | App root project is **:**, no :app subproject | Run **./gradlew run** from greeting-app |
| **./gradlew run** fails at multi-project root | run task is on :app, not root | Run **./gradlew :app:run** |
| Composite does not auto-publish library | includeBuild only integrates local builds | Use maven-publish/separate release workflow |
| CLI --include-build does not provide plugin | Plugin DSL resolution needs settings/pluginManagement | Use pluginManagement.includeBuild |
| Published variant differs from local project | Custom publication/metadata does not map to default configuration | Explicit mappings + published-contract tests; review Gradle limitations |
| Project directory missing (Gradle 9+) | include(...) points to a nonexistent directory | Create/map projectDir accurately before build |
| Module name matches but group is wrong | Auto-substitution matches group + name | Fix group or add explicit mapping |
| Conventions change but included build does not update | Build logic lives in app's settings/root | Apply plugin in the included build itself or shared build logic |

### 24.1. Short Debugging Workflow

~~~text
Composite not resolving the local library properly?
             |
             v
1. Does consumer settings have includeBuild with the right path?
             |
             v
2. Does the included build have its own settings.gradle?
             |
             v
3. Do project.group and project.name match the module GAV?
             |
             v
4. Is the dependency declaration a module coordinate?
             |
             v
5. Does dependencyInsight report project substitution?
             |
             v
6. Does a publication artifactId/variant differ from project default?
             |
             v
7. Is explicit substitution needed in settings?
             |
             v
8. Does the library run standalone and the app run in composite?
             |
             v
9. Do published-contract tests run against the real artifact?
~~~

### 24.2. Diagnostic Commands

Multi-project:

~~~bash
./gradlew projects
./gradlew :app:compileJava --dry-run
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:run
~~~

Composite from greeting-app:

~~~bash
./gradlew projects
./gradlew :compileJava --dry-run
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency greeting-lib
./gradlew :greeting-lib:jar
./gradlew run
~~~

**--dry-run** only constructs the task graph; it does not prove classes compile or runtime substitution works end-to-end. Run **run** for real and inspect the dependency report to conclude.

## 25. Misconceptions to Avoid

| Misconception | Reality |
| --- | --- |
| “includeBuild is just like include with Build added.” | includeBuild adds an **independent build**, not a subproject. |
| “Every project in the build tree uses project(':...').” | project() only finds projects within the **same build hierarchy**. |
| “Composite requires publishing the library first.” | Dependency substitution lets you use local source directly. |
| “Composite automatically shares plugins/repositories/version catalogs.” | Each included build configures independently. |
| “The build path name is the Maven artifactId.” | Those are two different identities. |
| “A build-tree task path is a Java dependency coordinate.” | Task selection and dependency resolution are separate mechanisms. |
| “Adding dependsOn on the included jar puts the JAR on the compile classpath.” | You need a proper module/project dependency. |
| “Composite local source is guaranteed to match the published binary.” | Custom publications/metadata may differ. |
| “Multi-project is always faster than composite.” | Performance depends on build logic and caches. |
| “Composite is always faster than multi-project.” | Auto-discovery may configure many included projects. |
| “includeBuild lets the root configure all library subprojects.” | Included builds do not belong to root subprojects{}. |
| “Without remote artifacts, composite cannot run.” | Auto-substitution can use local projects without publishing. |
| “Each included build can only have one project.” | An included build can be a multi-project build. |
| “A composite root automatically publishes all included builds.” | Publications are separate responsibilities requiring intentional orchestration. |
| “Kotlin/Android/Gradle plugin builds all work identically to the Java lab.” | Plugin ecosystems have different DSLs/variants/lifecycles; consult corresponding docs. |

## 26. Hands-On Exercises

### Exercise 1 — Reading Structure

Given:

~~~groovy
rootProject.name = 'platform'
include 'api', 'service'
includeBuild('build-logic')
~~~

Identify what type **api**, **service**, and **build-logic** are. Why cannot you call **project(':build-logic')** as a project dependency from :api if build-logic is an included build?

### Exercise 2 — Running Multi-Project

Create Lab A, run **./gradlew :app:run**, verify **OUTPUT=Xin chào, Gradle!**. Rename **:greeting-lib** in settings without updating :app's dependency: what happens?

### Exercise 3 — Running Composite Without Publishing

Create Lab B, ensuring the library has no published artifact in Maven Local. Run **./gradlew run** in greeting-app and check stdout. Explain why Gradle still compiles the library.

### Exercise 4 — Triggering Cross-Build project() Error

Change B's dependency to:

~~~groovy
implementation project(':greeting-lib')
~~~

Run the app and read the error. Restore module coordinate **org.example:greeting-lib:1.0.0**.

### Exercise 5 — Changing Group

Change the library group to **org.other** while keeping the app dependency **org.example:greeting-lib:1.0.0**. Observe dependencyInsight and the resolution failure if the artifact is not in a repository. Fix it by aligning group or adding explicit substitution.

### Exercise 6 — Explicit Substitution

Keep the library named **greeting-lib** while the app requests **org.example:greeting-api**. Add dependencySubstitution inside includeBuild and verify **./gradlew run** still prints the right stdout.

### Exercise 7 — Task Dependency via IncludedBuild

Register **verifyIncludedLibrary** as in section 13. Run:

~~~bash
./gradlew verifyIncludedLibrary
~~~

Observe Gradle invoking **:check** in the included build. Why does this not replace the **implementation module coordinate** on the app's compile/runtime classpath?

### Exercise 8 — Testing Published Contract

Publish the library to Maven Local or staging via the Maven Publish Plugin, remove includeBuild, and add the repository containing the real artifact. Run the app from the published JAR. Compare the dependency report and runtime output with composite mode.

### Exercise 9 — Monorepo Orchestration

Create three builds: orchestration, app, and lib. Run **verifyAll** to invoke checks on both included builds. Explain why a root orchestrator can have no Java classes yet still help CI coordinate builds.

### Exercise 10 — Plugin Build Logic

Create a plugin-producing build-logic, include it via **pluginManagement.includeBuild**, and apply the custom plugin ID to a project. Contrast plugin resolution with application module dependency substitution.

### Exercise 11 — Configuration Isolation

Add a custom repository to greeting-app's settings and try using it in greeting-lib without declaring it there. Why does it not work? Configure each build in a controlled way.

### Exercise 12 — Build Path Collisions

Create a root subproject with the same name as an included build path, observe the Gradle error, and fix it with **includeBuild { name = '...' }**. Why does changing the build path not necessarily change the Maven coordinate?

### Exercise 13 — Standalone Java 17

Compile sources from Lab A and B using **javac --release 17 -encoding UTF-8**, and run **java -cp out ...**. If both print the same stdout, does that prove Gradle composite substitution is configured correctly? Why are Gradle run/dependencyInsight needed?

### Exercise 14 — Two-Mode CI

Write two CI jobs: one running local composite, one running the consumer against the published library. Identify a failure that only occurs in one mode and its potential cause: custom publication, version mismatch, transitive dependency, or variant metadata.

## 27. Self-Check Questions

1. Which method primarily declares a multi-project build?
2. Which method primarily declares a composite build?
3. Is an included build a subproject?
4. Does each included build have its own settings?
5. Does project(':lib') cross build boundaries?
6. In what form is a composite consumer's Java dependency typically written?
7. Which identity elements does auto-substitution match?
8. Does the version in a module coordinate necessarily force Gradle to download the published JAR when includeBuild is configured properly?
9. Which CLI option can temporarily add a build?
10. By what path can a task of an included build be invoked?
11. Which API allows depending on a task of an included build?
12. Does dependsOn on an included jar replace a Java implementation dependency?
13. Can multi-project and composite builds be combined?
14. Do root repositories automatically apply to included builds?
15. Does the root version catalog automatically apply to included builds?
16. Does the main build's buildSrc automatically become the build logic of an included build?
17. When is explicit dependencySubstitution needed?
18. What error can occur when project.name differs from Maven artifactId?
19. When should pluginManagement.includeBuild be used?
20. Does a composite build automatically publish the local library's artifact?
21. Why might a local composite build differ from a published release?
22. When must a consumer be tested against the published artifact?
23. What are the risks when two Gradle invocations simultaneously include the same physical build?
24. Does renaming an included build automatically change the Java module coordinate?
25. What factors affect multi-project/composite build speed?
26. Why can the exact same Java 17 source run in both layouts?
27. Why should you not copy subprojects{} from root to a composite build?
28. Can an included build be a multi-project build?
29. When migrating from multi-project to composite, what dependency notation must change?
30. What is the single most important factor when choosing between multi-project and composite?

**Suggested Answers:** (1) include(...); (2) includeBuild(...); (3) no; (4) yes; (5) no; (6) group:name:version; (7) project.group + project.name; (8) no; (9) --include-build; (10) :build-name:task or :build-name:subproject:task; (11) gradle.includedBuild(...).task(...); (12) no; (13) yes; (14) no; (15) no; (16) no; (17) coordinate mismatch / custom publication; (18) substitution fails to match; (19) when including a plugin-producing build to resolve plugins DSL; (20) no; (21) project model differs from published metadata/working tree; (22) release/staging verification; (23) workspace/output locking conflicts; (24) no; (25) number of modules/config/scripts/caches/plugins; (26) build topology differs while Java source is the same; (27) build isolation; (28) yes; (29) project(':lib') becomes module coordinate plus includeBuild; (30) level of build autonomy and dependency/version/release workflows.

## 28. Gradle Architecture Design Checklist

- [ ] Does each module need a project path within the same build or an independent build?
- [ ] Do we really need **include** or **includeBuild**?
- [ ] Build roots/settings files and project directories are accurately defined.
- [ ] Project paths are not confused with build-tree task paths.
- [ ] Multi-project dependencies use **project(':...')** matching the project hierarchy.
- [ ] Composite dependencies use **module coordinates** and proper substitution.
- [ ] Included project **group/project.name** matches consumer coordinates.
- [ ] Custom Maven artifactId/variant/publication checked to see if explicit mapping is required.
- [ ] No root **subprojects{}** configured expecting it to affect included builds.
- [ ] Each build has appropriate repositories/plugins/version catalogs/credentials.
- [ ] No secrets leaked when sharing configuration via CLI/env/CI.
- [ ] Convention plugins placed in build-logic using the proper pluginManagement API.
- [ ] Cross-build task dependencies use IncludedBuild.task instead of fake project(...).
- [ ] Build-tree names are unique and do not collide with root project paths.
- [ ] Java toolchain/Gradle Wrapper versions are compatible across all included builds.
- [ ] Standalone included builds can run without relying on the consumer root.
- [ ] Composite mode runs when the library is unpublished.
- [ ] Published-contract mode verifies real metadata/artifacts before release.
- [ ] CI captures reports/evidence for each required build/test suite.
- [ ] Multiple invocations do not write to the same output directory in parallel CI.
- [ ] Configuration cache/build cache/performance measured empirically rather than assumed.
- [ ] When moving build boundaries, publishing, root config, and dependency graphs are reviewed.
- [ ] Two builds are not merged merely for sharing a Git directory; Gradle boundaries should serve architecture.

## 29. Official Documentation

- [Gradle — Composite Builds (Included Builds)](https://docs.gradle.org/current/userguide/composite_builds.html)
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html)
- [Gradle — Structuring and Organizing Gradle Projects](https://docs.gradle.org/current/userguide/organizing_gradle_projects.html)
- [Gradle — Structuring Multi-Project Builds](https://docs.gradle.org/current/userguide/intro_multi_project_builds.html)
- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html)
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — Dependency Substitution](https://docs.gradle.org/current/userguide/resolution_rules.html)
- [Gradle — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html)
- [Gradle — Sharing Build Logic with Convention Plugins](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html)
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html)
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)

**Conclusion:** A **multi-project build** organizes multiple subprojects inside **a single Gradle build** and uses **project(':...')** to model internal dependencies. A **composite build** organizes **multiple independent Gradle builds** and uses **includeBuild(...)** together with **dependency substitution** to replace external modules with local source without publishing beforehand. The two models can be combined, yet they do not share the same project/configuration boundaries. Choose based on build autonomy, versioning/release workflows, local co-development needs, and the ability to verify published artifacts — not merely the number of directories in a repository.
