# Centralizing Repositories with `dependencyResolutionManagement` in Gradle

## 1. Goal and Problem to Solve

A multi-module Java project often needs libraries from Maven Central, an internal Maven repository, or a corporate-managed mirror. If every **build.gradle** file declares **repositories { ... }** on its own, repository lists easily drift: module A downloads from Maven Central, module B uses a mirror, and module C accidentally accesses an unapproved repository. A plugin might also add a repository to a project without the module author realizing it. The result is builds that are hard to reproduce, slow, difficult to diagnose, and carry supply-chain risks.

**dependencyResolutionManagement** in **settings.gradle** or **settings.gradle.kts** lets you declare **the repositories used to resolve project dependencies across the build in one place**, combined with **repositoriesMode** to decide whether repositories placed in individual projects take precedence, are ignored, or cause an error.

After this lesson, you will be able to:

- Explain why dependency repositories should be centralized in settings for multi-project builds.
- Write **dependencyResolutionManagement { repositories { ... } }** configurations in Groovy DSL or Kotlin DSL.
- Distinguish the three modes **PREFER_PROJECT**, **PREFER_SETTINGS**, and **FAIL_ON_PROJECT_REPOS** and choose how to apply them appropriately.
- Know that repositories for **plugins**, **project dependencies**, **buildscript**, and **publishing** are separate scopes.
- Design internal Maven repositories/mirrors with **credentials**, **content filtering**, and **exclusiveContent** without leaking internal library names.
- Migrate legacy **allprojects { repositories { ... } }** configurations to settings and handle plugins that add repositories automatically.
- Run a multi-module Gradle example with Java 17 and JUnit; verify dependencies are downloaded, tests pass, and the application runs.
- Analyze **Could not resolve**, **401/403/407**, and **repository was added by...** errors along with offline/cache effects.

## 2. How Do Repositories Participate in the Build Process?

### 2.1. Dependencies, Repositories, and Module Coordinates

Gradle resolves an external dependency such as:

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
}
~~~

Into its components:

~~~text
group       : org.junit.jupiter
module/name : junit-jupiter
version     : 5.11.4
~~~

These are **library coordinates**. Gradle needs to know which repositories are allowed to be queried for the corresponding metadata and artifacts (POM, Gradle Module Metadata, JAR, etc.). Repositories determine **where to search/download from**, while **dependencies** determine **which libraries are needed**.

Overview diagram:

~~~text
settings.gradle
    |
    +-- dependencyResolutionManagement
    |      |
    |      +-- repositoriesMode
    |      +-- Maven Central / internal repo / mirror
    |      +-- content filters
    |
    v
Project :app (build.gradle)
    |
    +-- plugins: application
    +-- dependencies: JUnit 5.11.4
    |
    v
Gradle resolves configuration testRuntimeClasspath
    |
    +-- Determines repositories allowed to be queried
    +-- Downloads metadata and artifacts when needed
    +-- Uses cache as appropriate
    |
    v
Runs task :app:test
~~~

**Centralizing repositories does not mean all dependencies are downloaded the moment Gradle reads settings.** Gradle typically resolves each configuration when needed. For instance, running **help** does not necessarily download JUnit; running **:app:test** or a task/report requiring the test classpath triggers the corresponding resolution.

### 2.2. Why Is Duplicating Repositories a Problem?

Suppose the root has three modules:

~~~text
backend/
├── settings.gradle
├── build.gradle
├── api/build.gradle
├── service/build.gradle
└── cli/build.gradle
~~~

Legacy scripts might be written differently:

~~~groovy
// api/build.gradle
repositories {
    mavenCentral()
}
~~~

~~~groovy
// service/build.gradle
repositories {
    mavenLocal()
    mavenCentral()
}
~~~

~~~groovy
// cli/build.gradle
repositories {
    maven {
        url = uri('https://repo.example.invalid/maven')
    }
}
~~~

These are **three snippets illustrating the problem**, not a runnable example with a fake URL. Modules may download libraries from different sources, especially if the same coordinates appear in multiple repositories. **mavenLocal()** can also pick up an artifact left on a developer's machine that CI does not have. If a plugin quietly adds a repository, the effective list can differ from the lines visible in the script.

Moving the repository list into settings makes it easier to review trusted sources and enforce a unified policy across all subprojects.

## 3. Centralized Declaration in `settings.gradle`

### 3.1. Minimal Configuration — Groovy DSL

**settings.gradle**:

~~~groovy
dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = 'my-build'
include ':api', ':service'
~~~

There is no need to repeat **repositories { mavenCentral() }** in **api/build.gradle** and **service/build.gradle**. Gradle applies the repository list provided by settings to project dependency resolution according to the active mode.

**Note:** If **repositoriesMode** is not specified, the default mode is **PREFER_PROJECT**. If a project or plugin adds a repository on its own, project-level repositories may take precedence over the repositories in settings. If the real goal is centralized source control, putting **mavenCentral()** in settings alone **is not enough to enforce it**.

### 3.2. Recommended Configuration When Strict Policy Is Needed

**settings.gradle**:

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
    }
}

rootProject.name = 'my-build'
include ':api', ':service'
~~~

Meaning:

1. **dependencyResolutionManagement** is a **Settings** configuration block, executed during the initialization phase.
2. **repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS** prevents any Project or plugin from adding repositories to the project dependency resolution list.
3. **repositories { mavenCentral() }** is the permitted dependency lookup source in the build.
4. **include** determines which subprojects belong to the build, independent of centralized repository configuration.

If a **repositories** block still remains in a subproject, the build may **fail right during configuration**. That is an intentional control mechanism, not a random Gradle bug.

### 3.3. Equivalent Configuration — Kotlin DSL

If the repository uses **settings.gradle.kts**:

~~~kotlin
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
    }
}

rootProject.name = "my-build"
include(":api", ":service")
~~~

Important difference: Kotlin DSL typically uses **repositoriesMode.set(...)** while Groovy DSL supports **repositoriesMode = ...**. Use the DSL consistent with the actual file; do not mix Groovy's **include ':api'** into Kotlin settings.

### 3.4. Complete Structure Including Plugin Repositories

A real settings file often needs both kinds of repositories:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
    }
}

rootProject.name = 'my-build'
include ':api', ':service'
~~~

**pluginManagement.repositories** serves plugin resolution for plugins declared via **plugins { ... }**; **dependencyResolutionManagement.repositories** serves external library dependencies such as JUnit, Jackson, or Apache Commons. They are not a single shared repository list.

With Kotlin DSL you can likewise write:

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "my-build"
include(":api", ":service")
~~~

If a plugin only exists in an internal repository, declare that repository inside **pluginManagement.repositories** separately. Adding an internal Maven repo only to **dependencyResolutionManagement** will not cause plugin markers to be found there automatically.

## 4. The Three `repositoriesMode` Options

The **RepositoriesMode** enum has three values:

| Mode | Repositories in Project `build.gradle` | Repositories in Settings | Usage |
| --- | --- | --- | --- |
| **PREFER_PROJECT** | Preferred if declared by the project | Applied if the project declares no overriding repo | Default, compatible with per-project config |
| **PREFER_SETTINGS** | Ignored; Gradle may log a warning | Preferred | Gradual migration to settings without breaking builds yet |
| **FAIL_ON_PROJECT_REPOS** | Fails the build if a project or plugin adds a repo | The accepted source | Enforces centralized repository policy |

### 4.1. `PREFER_PROJECT`: Default Does Not Enforce

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.PREFER_PROJECT
    repositories {
        mavenCentral()
    }
}
~~~

If **:service** has:

~~~groovy
repositories {
    mavenLocal()
}
~~~

then the project-level repository takes precedence and can **override the effect of the settings list for that project**. Do not read "centralized in settings" as automatically merging both lists in order.

**PREFER_PROJECT** can be useful when certain modules genuinely need separate sources, but it makes it hard to guarantee only approved repositories are used across the entire repository.

### 4.2. `PREFER_SETTINGS`: Warn, Do Not Block

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.PREFER_SETTINGS
    repositories {
        mavenCentral()
    }
}
~~~

If a project or plugin adds a repository, Gradle **ignores that repository** and may print a warning showing where the repository was added. This is a transitional choice during configuration migration when you want builds to keep working while auditing legacy declarations.

A dependency that only existed in the old repository will no longer be found automatically. Therefore, **PREFER_SETTINGS** does not guarantee a risk-free migration: you must move the appropriate repositories into settings or fix repository routing.

### 4.3. `FAIL_ON_PROJECT_REPOS`: Turn Policy Violations into Errors

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
    }
}
~~~

When a module still contains:

~~~groovy
repositories {
    mavenCentral()
}
~~~

Gradle may report a message like:

~~~text
Build was configured to prefer settings repositories over project repositories
but repository 'MavenRepo' was added by build file ...
~~~

Actual messages may vary depending on Gradle version, plugins, and repository location. Even when a subproject adds **the exact same Maven Central** as settings, this mode can still treat the **act of project-level declaration** as a violation. This is a good choice for detecting plugins or scripts that silently alter dependency sources.

**Fix:** delete/move project-level repositories to **dependencyResolutionManagement.repositories**, or change plugin configuration so it stops adding repositories automatically. Do not immediately switch to **PREFER_PROJECT** just to make the error disappear without reviewing policy.

### 4.4. Adopting Modes in Phases

When migrating a large repository, you can proceed in a controlled manner:

1. Inventory required repositories from existing configurations and mirror policies.
2. Add the appropriate repositories to settings.
3. Use **PREFER_SETTINGS** to detect duplicate/redundant declarations and verify dependencies still resolve properly.
4. Fix plugins/modules that add unwanted repositories.
5. Switch to **FAIL_ON_PROJECT_REPOS** so CI prevents regressions.

If the organization requires enforcement from the start, you can adopt **FAIL_ON_PROJECT_REPOS** right after auditing. The phased path is an operational recommendation, not a mandatory sequence of Gradle modes.

## 5. Different Repository Types Have Different Scopes

| Configuration Location | Purpose | Controlled by `dependencyResolutionManagement`? |
| --- | --- | --- |
| **settings.gradle: `dependencyResolutionManagement.repositories`** | External dependencies of projects in the build | This is the primary control point |
| **settings.gradle: `pluginManagement.repositories`** | Plugin markers/artifacts when using **plugins { ... }** | **No**, this is a separate mechanism |
| **build.gradle: `buildscript.repositories`** | Dependencies on the legacy build script's classpath | Do not treat as an automatic mirror of project repos |
| **build.gradle: `publishing.repositories`** | Artifact **upload/publish** destination | **No**; opposite direction from downloading dependencies |
| **Included build's settings** | Dependencies of an independent build in a composite | Must be configured for that build separately |
| **`buildSrc`** | Dependencies serving build logic | **`buildSrc`** is a separate build and may need repositories in its own settings |
| **Gradle Wrapper `distributionUrl`** | Downloading the Gradle runtime ZIP | Completely separate from Maven/plugin repositories |

### 5.1. Plugin Resolution Is a Separate Matter

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
~~~

This snippet allows looking up plugins in the specified sources; order and plugin marker availability affect the outcome. It **does not** automatically make Maven Central a repository for the project's **implementation 'group:artifact:version'**.

If a plugin is used via the legacy **buildscript { dependencies { classpath ... } }** mechanism, check how the buildscript classpath is resolved; do not assume settings `dependencyResolutionManagement` covers it.

### 5.2. Publishing Is Unaffected

Example publishing destination:

~~~groovy
plugins {
    id 'maven-publish'
}

publishing {
    repositories {
        maven {
            name = 'releases'
            url = uri('https://publish.example.invalid/releases')
        }
    }
}
~~~

This is an **illustrative example that cannot run successfully yet** because the URL is fake and credentials/publications are not configured. However, it shows that **publishing.repositories** is a **publishing destination**, not a library download source. Enabling **FAIL_ON_PROJECT_REPOS** for project dependency repositories does not mean deleting or replacing publishing configurations.

### 5.3. Composite Builds, `buildSrc`, and Convention Plugins

With:

~~~groovy
includeBuild 'build-logic'
~~~

**build-logic** is a standalone build with its own settings/dependency-resolution scope. Do not infer that the repository list in the main build automatically applies in full to the included build. Similarly, **buildSrc** is specialized build logic and can have its own settings; if `buildSrc` fails to resolve plugins/dependencies, inspect `buildSrc`'s own scope.

In a large monorepo, enforcing a uniform policy across multiple builds usually requires convention settings/init logic or appropriate governance tooling, rather than copying a block into the main settings and assuming all other builds inherit it automatically.

## 6. Complete Hands-On Example: Java 17, Two Modules, and JUnit from Maven Central

This hands-on exercise creates a multi-project build with a library **:api** and an application **:app**. **All repositories for project dependencies are declared only in settings**. Module **:app** uses **JUnit Jupiter 5.11.4** and **JUnit Platform Launcher 1.11.4** as test dependencies fetched from Maven Central; application source code uses only the Java standard library so you can verify with **javac** as well.

### 6.1. Directory Structure

~~~text
central-repositories-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── api/
│   ├── build.gradle
│   └── src/main/java/demo/api/Greeting.java
└── app/
    ├── build.gradle
    ├── src/main/java/demo/app/Main.java
    └── src/test/java/demo/app/GreetingTest.java
~~~

Wrapper files are generated with **gradle wrapper** if a compatible Gradle CLI is installed, then should be committed and used for subsequent runs. A JDK matching the chosen Gradle version and a Java 17 toolchain (installed or configured for provisioning) are required.

### 6.2. settings.gradle

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
    }
}

rootProject.name = 'central-repositories-lab'
include ':api', ':app'
~~~

**This is the only place in the demo declaring repositories for external project dependencies.** The core plugins **java-library** and **application** do not require an external plugin repository; the `pluginManagement` block is kept to illustrate the boundary clearly.

### 6.3. Root `build.gradle`

~~~groovy
plugins {
    id 'base'
}
~~~

The root is not a Java module and adds no **repositories { ... }**.

### 6.4. api/build.gradle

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

**api/src/main/java/demo/api/Greeting.java**

~~~java
package demo.api;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        return "Xin chào, " + name + "!";
    }
}
~~~

No external dependency is needed for the `api` module; it only exposes an internal API for `app` to reference via a project dependency.

### 6.5. app/build.gradle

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
    implementation project(':api')

    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

application {
    mainClass = 'demo.app.Main'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

There is no **repositories** block in `app`. **implementation project(':api')** is an intra-build project dependency, whereas **testImplementation** and **testRuntimeOnly** request external modules from the repository declared in settings.

**testImplementation** provides the JUnit API for compiling tests; **testRuntimeOnly** provides the launcher at test runtime. The tests create a genuine artifact download need, so the exercise does not add an unused dependency just to "show up in a report".

### 6.6. app/src/main/java/demo/app/Main.java

~~~java
package demo.app;

import demo.api.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message("Gradle"));
    }
}
~~~

### 6.7. app/src/test/java/demo/app/GreetingTest.java

~~~java
package demo.app;

import demo.api.Greeting;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingTest {
    @Test
    void rendersGreeting() {
        assertEquals("Xin chào, Gradle!", Greeting.message("Gradle"));
    }
}
~~~

The test uses external JUnit from Maven Central via `app`'s **testRuntimeClasspath**. When running tests, Gradle must resolve these modules. If the environment blocks network access, fix the connection/official mirror instead of adding arbitrary repositories into `app`.

### 6.8. Running with the Gradle Wrapper

**Linux/macOS:**

~~~bash
./gradlew --version
./gradlew projects
./gradlew :app:dependencies --configuration testRuntimeClasspath
./gradlew :app:test
./gradlew :app:run
./gradlew :app:build
~~~

**Windows PowerShell:**

~~~powershell
.\gradlew.bat --version
.\gradlew.bat projects
.\gradlew.bat :app:dependencies --configuration testRuntimeClasspath
.\gradlew.bat :app:test
.\gradlew.bat :app:run
.\gradlew.bat :app:build
~~~

Expected results:

- **projects** lists root **:**, subproject **:api**, and **:app**.
- **:app:dependencies --configuration testRuntimeClasspath** displays the dependency tree containing JUnit Jupiter and related components. Exact tree output may differ due to metadata and version resolution; do not assume fixed indentation or branches.
- **:app:test** finishes successfully when the test assertion passes; task logs may vary depending on cache and Gradle version.
- **:app:run** runs the Java application and the **exact** program stdout line is:

~~~text
Xin chào, Gradle!
~~~

Gradle may also print task logs or **BUILD SUCCESSFUL**. The line above is stdout from the Java source, not the entire Gradle log.

### 6.9. Running Java 17 Directly as a Control Check

Because production code in this demo does not use JUnit, you can compile the two classes separately with the JDK:

**Linux/macOS:**

~~~bash
mkdir -p out
javac --release 17 -d out api/src/main/java/demo/api/Greeting.java app/src/main/java/demo/app/Main.java
java -cp out demo.app.Main
~~~

**Windows PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force out
javac --release 17 -d out api\src\main\java\demo\api\Greeting.java app\src\main\java\demo\app\Main.java
java -cp out demo.app.Main
~~~

Stdout:

~~~text
Xin chào, Gradle!
~~~

**`javac`/`java` do not test the `dependencyResolutionManagement` configuration.** Only Gradle tasks that need to resolve JUnit (such as **:app:test**, **dependencies**) verify that repositories are set up properly. If **javac** works fine but **:app:test** fails to reach Maven Central, the cause lies in Gradle dependency resolution or the network environment, not the Java logic.

## 7. Testing Mode Enforcement on a Real Project

Perform each experiment separately, then revert before moving to the next case.

### Experiment A — Project Declares a Repository Violating Policy

Keep the mode:

~~~groovy
repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
~~~

In **app/build.gradle**, intentionally add:

~~~groovy
repositories {
    mavenCentral()
}
~~~

Run **./gradlew help**. The build must report an error regarding project-level repositories. The message may mention **repository 'MavenRepo' was added** or the script/plugin location adding the repository. Remove this block again to restore a working build.

**Key point:** in FAIL mode, Gradle rejects duplicate declarations even when the URL in `app` is the same Maven Central.

### Experiment B — `PREFER_SETTINGS`

Change the mode to:

~~~groovy
repositoriesMode = RepositoriesMode.PREFER_SETTINGS
~~~

Keep the extra repository in `app` and run again. Gradle may warn that the project-level repository was ignored while still using the settings repository. This can serve as a temporary migration step. Afterwards, remove the redundant block from `app`.

### Experiment C — `PREFER_PROJECT`

Change the mode to:

~~~groovy
repositoriesMode = RepositoriesMode.PREFER_PROJECT
~~~

When `app` declares a project-level repository, the per-project policy can take precedence. If that repository lacks JUnit or is unreachable, **:app:test** can fail even when settings has Maven Central. This is why the default mode should not be chosen when strict enforcement is desired.

After the experiment, restore **FAIL_ON_PROJECT_REPOS**.

### Experiment D — Without Maven Central

Remove **mavenCentral()** from settings repositories and run:

~~~bash
./gradlew :app:dependencies --configuration testRuntimeClasspath
~~~

In a clean environment, Gradle has no suitable source to resolve JUnit. If partial data still appears from cache, do not treat that result as proof every machine can build; inspect the cache environment and test in an appropriate CI/runnable environment. Restore **mavenCentral()** before continuing.

### Experiment E — Settings Does Not Govern Plugin Sources

If an external plugin is not found when using **plugins { ... }**, simply adding Maven Central to **dependencyResolutionManagement** may not fix it. Check **pluginManagement.repositories**, plugin markers, versions, and the actual plugin repository.

## 8. Internal Maven Repositories and Secure Credentials

### 8.1. Declaring a Clearly Named Repository

When an organization has an internal Maven repository, you can configure:

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        maven {
            name = 'internal'
            url = uri('https://repo.example.invalid/maven')
            credentials(PasswordCredentials)
        }

        mavenCentral()
    }
}
~~~

**This is an illustrative snippet, not a working configuration:** **repo.example.invalid** is an intentionally non-existent address. Replace it with the HTTPS URL provided by your organization. With a repository named **internal**, Gradle supports reading credentials from the corresponding Gradle properties **internalUsername** and **internalPassword** when using **PasswordCredentials**.

Do not place username/password inside committed settings:

~~~groovy
// DO NOT use in committed source
credentials {
    username = 'my-user'
    password = 'hard-coded-secret'
}
~~~

In developer/CI environments, credentials can be supplied via **~/.gradle/gradle.properties**, environment variables supported by Gradle mapping, or a pipeline secret manager. This example only illustrates **key names**, not real data:

~~~properties
internalUsername=USERNAME_FROM_APPROVED_SECRET_SOURCE
internalPassword=PASSWORD_FROM_APPROVED_SECRET_SOURCE
~~~

The uppercase values here **are only illustrative placeholders**, not valid credentials. Do not commit files containing secrets. On CI, configure secrets using the platform's credential management tool. Grant only the minimum required read permissions and ensure proxy/TLS truststores are properly configured.

**401 Unauthorized** usually relates to Maven server authentication; **403 Forbidden** relates to access permissions; **407 Proxy Authentication Required** relates to a proxy. They differ from **Could not find module** caused by an artifact/version not existing in permitted repositories.

### 8.2. Repository Order and Trusted Sources

Gradle searches configured repositories and metadata can influence source selection. When the same coordinates exist in multiple repositories, order or routing policy can determine the source. Do not expect "Gradle will always automatically prefer the internal version" if both internal Maven and Maven Central are present without content filters.

For internal artifacts, prevent private dependency name leakage and **dependency confusion** risks. Do not declare both repositories and let every group be freely queried in both.

## 9. Content Filtering and `exclusiveContent`

### 9.1. Content Filters on Individual Repositories

Suppose an organization owns the **com.example.internal** group and its subgroups:

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral {
            content {
                excludeGroupAndSubgroups('com.example.internal')
            }
        }

        maven {
            name = 'internal'
            url = uri('https://repo.example.invalid/maven')
            credentials(PasswordCredentials)
            content {
                includeGroupAndSubgroups('com.example.internal')
            }
        }
    }
}
~~~

**Reference configuration only**; URLs and credentials are not real. Rules:

- Do not query Maven Central for **com.example.internal** or its subgroups.
- The internal repository is queried only for the matching group coordinates.
- Other dependencies are looked up on Maven Central per filter rules.

**includeGroup('com.example.internal')** matches only that exact group; **includeGroupAndSubgroups(...)** also covers child groups like **com.example.internal.web**, useful when the organization uses multi-level namespaces.

For repositories that do not contain Maven artifacts and instead use Ivy format or single-file layouts, configure the corresponding repository type; do not assume all repositories are Maven.

### 9.2. `exclusiveContent` to Lock a Namespace to One Repository

When an entire internal group must only resolve from one repository:

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'internal'
                    url = uri('https://repo.example.invalid/maven')
                    credentials(PasswordCredentials)
                }
            }

            filter {
                includeGroupAndSubgroups('com.example.internal')
            }
        }

        mavenCentral()
    }
}
~~~

**exclusiveContent** ensures that artifacts matching the filter only come from the designated repository; remaining repositories are never queried for those coordinates. This is a stronger guarantee than putting an include filter on the internal repository while forgetting to exclude on all other repositories.

Transitive dependencies of internal libraries that belong to public groups still need a place to resolve, such as Maven Central. Do not make `exclusiveContent` overly broad such that valid transitive dependencies have nowhere to resolve.

In **pluginManagement**, using exclusive content filters also carries specific constraints when plugins/buildscripts try to add repositories; read the official documentation before applying this rule broadly to plugin resolution.

### 9.3. Maven Releases and Snapshots

When an organization's repositories separate releases and snapshots, you can filter by version type:

~~~groovy
repositories {
    maven {
        url = uri('https://repo.example.invalid/releases')
        mavenContent {
            releasesOnly()
        }
    }

    maven {
        url = uri('https://repo.example.invalid/snapshots')
        mavenContent {
            snapshotsOnly()
        }
    }
}
~~~

This is an **illustrative snippet meaningful only inside the settings repositories block**; the URLs are not real. In builds with the **FAIL_ON_PROJECT_REPOS** policy, this snippet must go into **dependencyResolutionManagement.repositories**, not into a module `build.gradle`.

The purpose is to query only the appropriate repository, reduce unnecessary requests, and avoid accidentally pulling snapshots from a release source. Do not attempt to access unauthorized repositories; use proper credentials and HTTPS.

## 10. Migrating a Repository from the Legacy `allprojects` Model

A legacy build might use:

~~~groovy
// root build.gradle: legacy configuration
allprojects {
    repositories {
        mavenCentral()
    }
}
~~~

This is still **project repository** configuration. It duplicates logic across projects and will collide with **FAIL_ON_PROJECT_REPOS**. Migrate following this process:

1. **Inventory known code:** identify all **repositories** blocks, including those from subprojects, `buildSrc`/convention plugins, and plugins that add repositories automatically.
2. **Determine purpose:** is each repository for external dependencies, plugin resolution, buildscript classpath, or publishing? Do not move the wrong type.
3. **Centralize project dependency repositories:** place Maven Central/internal Maven/mirrors and content filters in **settings.gradle: `dependencyResolutionManagement.repositories`**.
4. **Choose a transitional mode:** **PREFER_SETTINGS** can help spot remaining declarations without blocking everything; inspect warnings.
5. **Remove unneeded project-level configuration:** remove **repositories** from modules and **allprojects**; update any plugins that add repositories against policy if present.
6. **Enable `FAIL_ON_PROJECT_REPOS`:** turn any future arbitrary repository additions into errors visible in CI.
7. **Run tests/builds on a clean environment or CI:** verify runtime artifacts, tests, plugin resolution, internal sources, and credentials.
8. **Document exceptions:** if a project genuinely must use an external repository, extend the policy in settings or split it into an appropriate standalone build rather than quietly resetting the mode.

Avoid changing repositories, plugins, Gradle version, and dependency versions all in a single commit if unnecessary; separating changes makes errors easier to trace.

### 10.1. When a Plugin Adds a Repository

A plugin may execute code equivalent to:

~~~groovy
project.repositories.maven {
    url = uri('https://repo.example.invalid/extra')
}
~~~

This snippet illustrates plugin behavior, **not a command to put into a real project**. With `FAIL_ON_PROJECT_REPOS`, Gradle can report an error even when your `build.gradle` contains no `repositories` block.

When encountering this:

- Read the error message to see which script/plugin added the repository.
- Check the plugin's documentation for an option to **disable automatic repository registration**.
- Place the appropriate repository in settings per policy and content filters.
- If the plugin does not support centralized mode, consider upgrading the plugin, replacing it, or isolating that work into another build as an architectural decision.
- Do not blindly switch to **PREFER_PROJECT** to hide unwanted behavior.

## 11. Version Catalogs Are Not Repositories

Within the same **dependencyResolutionManagement**, Gradle also supports **version catalogs**; for instance, a repo may have a **gradle/libs.versions.toml** file. Catalogs help manage dependency **coordinates and versions**, but **do not specify where artifacts are downloaded from**.

| Tool | Manages |
| --- | --- |
| **`dependencies { implementation(...) }`** | Which project module needs which library |
| **Version catalogs** | Shared aliases, groups, modules, versions |
| **`dependencyResolutionManagement.repositories`** | Repositories allowed to supply artifacts |
| **`repositoriesMode`** | Policy regarding project-level repositories |
| **Dependency constraints/platforms** | Version selection rules and constraints |
| **Dependency verification** | Verifying artifact integrity, signatures/checksums per configuration |
| **Dependency locking** | Locking resolution results to aid reproducibility |

A build can use both a version catalog and centralized repositories; do not assume listing JUnit in **libs.versions.toml** locks JUnit's download source to Maven Central. For supply-chain security, combine **repository policy + content filters + dependency verification/locking** as needed.

## 12. Diagnosing Errors When `dependencyResolutionManagement` Is Enabled

| Error / Symptom | Possible Cause | Check and Remediation |
| --- | --- | --- |
| **repository ... was added by ...** in FAIL mode | Project or plugin added a repository | Move valid repository to settings, delete project declaration, or fix plugin |
| Similar warning in `PREFER_SETTINGS` | Project repo was ignored | Audit plugins/scripts; ensure settings has an alternative source |
| **Could not find group:module:version** | Artifact missing from allowed repos; wrong version/group; excluded by content filter | Check coordinates, repos, filters, metadata, and order |
| **Could not resolve all files for configuration ...** | General resolution failure; inspect deeper cause | Run task with **--info/--stacktrace**; check URLs and HTTP status codes |
| **401 Unauthorized** | Wrong/missing credentials for Maven server | Check repository name, Gradle properties, and secret injection |
| **403 Forbidden** | Account lacks permission for artifact or repo | Check ACL and token scope with repository admins |
| **407 Proxy Authentication Required** | Missing/wrong proxy auth | Configure JVM HTTP/HTTPS proxy; do not confuse with Maven credentials |
| **PKIX path building failed** | JVM does not trust proxy/server CA | Check JDK truststore/certificate chain; do not disable TLS |
| **UnknownHostException / Connect timed out** | DNS/firewall/proxy/offline mirror | Verify exact host, port, network, and policy |
| Maven dependencies work, but plugins fail to download | Plugin repos differ from project dependency repos | Check **pluginManagement.repositories** |
| Publish fails even though compile succeeds | `publishing.repositories`/credentials differ | Check publish destination; do not edit `dependencyResolutionManagement` in the wrong place |
| Developer machine builds, CI lacks dependency | `mavenLocal`, cached artifacts, or environment credentials | Test on clean runner; standardize sources and secrets |
| `buildSrc` or `build-logic` missing dependency | Has its own separate build scope | Check build logic's settings instead of only main settings |
| **--offline** fails | Artifact not in cache | Allow online fetch or use mirror; offline does not create artifacts |
| Internal repo queried on Maven Central | Missing content filter or exclusive routing | Apply exclude/`includeGroupAndSubgroups` or `exclusiveContent` |

### 12.1. Systematic Investigation Flow

~~~text
Cannot resolve a dependency?
             |
             v
1. Is it a plugin, external library, buildscript, or publishing?
             |
             v
2. Identify the right build/settings scope (main, buildSrc, included build)
             |
             v
3. Read dependencyResolutionManagement and repositoriesMode
             |
             v
4. Identify actually permitted repos and content/exclusive filters
             |
             v
5. Check coordinates, version, transitive dependencies, metadata
             |
             v
6. Check DNS, proxy, TLS, 401/403/407, and credentials
             |
             v
7. Test resolution via report task / clean CI, do not arbitrarily relax policy
~~~

Useful commands:

~~~bash
./gradlew --version
./gradlew projects
./gradlew :app:dependencies --configuration testRuntimeClasspath
./gradlew :app:dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath
./gradlew :app:test --info
./gradlew :app:test --stacktrace
~~~

**:app** is only the example module name; substitute the actual project path and configuration in your real repository. **dependencyInsight** helps determine why a dependency was chosen by which request/version, while **--info** logs help investigate repositories and caches. Never share logs containing credentials/tokens publicly.

### 12.2. Do Not Equate Cache with Repository Policy

If Maven Central is temporarily unreachable, a machine with sufficient cached artifacts can still build successfully. That **does not prove the repository is configured correctly**. Conversely, **--refresh-dependencies** requests re-checking metadata/artifacts per Gradle rules but does not wipe all caches or fix URLs/credentials. **--offline** only uses data already in cache and may fail if artifacts are missing.

In CI, test on a clean environment or with managed caching, recording artifact origins explicitly; do not indiscriminately delete **~/.gradle** during diagnosis as you may lose needed caches and obscure the original cause.

## 13. Team and CI Review Checklist

- [ ] **dependencyResolutionManagement** is in the build's proper **settings.gradle(.kts)**.
- [ ] **repositoriesMode** is chosen deliberately; for strict enforcement, use **FAIL_ON_PROJECT_REPOS**.
- [ ] Module build scripts do not declare repositories when policy forbids it.
- [ ] Plugins that add repositories automatically have been audited; warnings/errors are not ignored.
- [ ] **pluginManagement.repositories** is configured separately when external plugins are needed.
- [ ] Internal Maven/mirrors use HTTPS, have clear content filters, and do not commit credentials.
- [ ] Internal coordinates are never sent to public repositories; consider **exclusiveContent**.
- [ ] `buildSrc` and included builds are handled in their own scope without assuming settings inheritance.
- [ ] Publishing destinations are kept separate and never mixed with dependency downloads.
- [ ] Required dependencies resolve successfully on CI; tests/builds still pass after migration.
- [ ] Source quality and reproducibility are further protected via verification/locking where needed.

## 14. Questions and Practice Exercises

**Q1.** If Maven Central is declared in settings without setting `repositoriesMode`, can a project use its own repository instead?

**Q2.** What is the difference between **PREFER_SETTINGS** and **FAIL_ON_PROJECT_REPOS** when a plugin adds a Maven repository?

**Q3.** Why might an external plugin still fail to download even after Maven Central is declared in **dependencyResolutionManagement**?

**Q4.** In the example in Section 6, where is JUnit resolved from and which task actually needs JUnit?

**Q5.** Why shouldn't you rely solely on **mavenLocal()** on a developer's machine as the reference source for CI?

**Q6.** Distinguish **content { includeGroup(...) }** from **exclusiveContent**. Why should a public repository know as few internal library names as possible?

**Q7.** If an included build needs its own dependencies, does the repository list in main settings automatically apply to it?

**Q8.** If a build downloads external dependencies successfully but fails to upload artifacts, which block should you inspect first?

**Q9.** When encountering HTTP 407 instead of HTTP 401, why shouldn't you just change your internal Maven username/password?

**Q10.** Version catalogs help manage libraries, but do they guarantee those libraries are only downloaded from an approved mirror?

**Suggested Answers:** (1) Yes, default is `PREFER_PROJECT`; (2) `PREFER_SETTINGS` ignores and warns, `FAIL` errors out; (3) plugins use `pluginManagement.repositories`; (4) from settings Maven Central, needed by `test`/`testRuntimeClasspath`; (5) local cache may have different artifacts from CI; (6) `content` filters restrict per-repo, `exclusiveContent` forces a namespace to only one repo; (7) no, separate build scope; (8) `publishing.repositories`; (9) 407 relates to proxy, 401 usually relates to server; (10) no, catalogs manage coordinates/versions, repository policy determines sources.

### Practical Exercises

1. Create the multi-project **central-repositories-lab** as in Section 6; run **:app:test**, **:app:run**, and **:app:dependencies**.
2. Add **repositories { mavenCentral() }** to **app/build.gradle** while in `FAIL` mode and observe the error; revert it.
3. Switch to `PREFER_SETTINGS` and observe the warning; compare, then switch back to `FAIL`.
4. Design a hypothetical internal repository scenario using group **com.example.internal**; write **content filters** so Maven Central receives no requests for this group.
5. Classify these hypothetical errors: JUnit resolution failure, plugin marker not found, publishing HTTP 403, proxy HTTP 407, `buildSrc` missing repository. For each error, identify the **settings/build script scope** to inspect first.

## 15. Official Documentation

- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html)
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html)
- [Gradle — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html)
- [Gradle — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html)
- [Gradle — RepositoriesMode API](https://docs.gradle.org/current/javadoc/org/gradle/api/initialization/resolve/RepositoriesMode.html)
- [Gradle — Best Practices for Dependencies](https://docs.gradle.org/current/userguide/best_practices_dependencies.html)
- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies.html)
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html)
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html)

**Key takeaway:** **dependencyResolutionManagement.repositories** centralizes **where external project dependencies are downloaded from in a build**, while **repositoriesMode** governs enforcement strictness. A solid policy combines strict mode, trusted Maven mirrors, content filtering, secure credentials, and CI testing. Always distinguish it from plugin, buildscript, and publishing repositories; doing so ensures you fix the right source when Gradle cannot find a dependency and keeps multi-module builds consistent.
