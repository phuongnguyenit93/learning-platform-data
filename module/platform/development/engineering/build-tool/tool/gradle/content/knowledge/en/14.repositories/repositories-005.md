# Repository Order and Its Impact on Resolution Results in Gradle

## Learning Objectives

When a project declares multiple **repositories**, the order of declaration affects more than download speed. It can determine **where Gradle fetches metadata and JARs from**, cause failures when one repository holds metadata without the artifact, or make the same dependency yield different results between a developer machine and CI. These effects matter even more when combining **Maven Central**, internal repositories, mirrors, **mavenLocal()**, plugin repositories, and the dependency cache.

After this lesson, you will be able to:

1. Accurately explain how Gradle searches for **fixed-version modules** according to repository order.
2. Distinguish **metadata** (POM, Ivy descriptor, Gradle Module Metadata) from **artifacts** (JAR, ZIP, AAR, etc.) and understand the rule of fetching artifacts from the metadata-providing repository.
3. Know why **dynamic versions** such as **1.+** behave differently from fixed versions; do not mechanically apply "first repo always wins" to the version selection step.
4. Distinguish **dependency repositories**, **pluginManagement.repositories**, **buildscript.repositories**, and repository policies in **settings.gradle**.
5. Organize mirrors/internal repos and public repos using **content filters**, **exclusiveContent**, and **RepositoriesMode** rather than merely reordering repositories.
6. Explain repository stickiness, dependency caching, **--offline**, and **--refresh-dependencies** when order changes.
7. Build two local Maven repositories with the same **group:name:version** but different JARs to verify which source is selected without relying on the Internet for dependency resolution.
8. Diagnose missing module, missing artifact, network error, dependency confusion, and local/CI divergence issues.

**Audience:** readers familiar with **build.gradle**, **settings.gradle**, **dependencies { ... }**, and Maven **group:name:version** coordinates. Primary examples use **Gradle Groovy DSL**, with **Kotlin DSL** equivalents. All **.invalid** endpoints are illustrative placeholders, not real repositories.

## 1. Repositories Are Where Gradle Looks Up Modules, Not Where Versions Are Declared

Example **build.gradle**:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()

    maven {
        name = 'companyReleases'
        url = uri('https://repo.company.example.invalid/releases')
    }
}

dependencies {
    implementation 'org.example:library:1.2.3'
}
~~~

In this context:

- **dependencies** states **which module is needed**: group **org.example**, name **library**, version **1.2.3**.
- **repositories** states **where Gradle is allowed to look for those modules**, in declared order.
- **mavenCentral()** declares the Maven Central repository; **maven { url = ... }** declares a custom Maven repository.
- **repositories** does not immediately download every library. Gradle resolves a configuration when work requires it, such as **compileClasspath** during Java compilation.
- **Version catalogs**, if present, only provide aliases for coordinates and versions; a catalog itself does not specify where artifacts are downloaded from.

**Note:** the URL **repo.company.example.invalid** is hypothetical. If copied verbatim into a build, resolution against this URL will fail. In production, replace it with a real HTTPS URL, proper account/credentials, and organizational security policies.

This lesson focuses on **dependency repositories**. **Plugin repositories** are an independent set and are not inferred from **repositories { ... }** in a Project.

## 2. Algorithm for Finding Fixed-Version Modules: Order Matters

Suppose the configuration uses:

~~~groovy
repositories {
    maven {
        name = 'first'
        url = uri('https://first.example.invalid/maven')
    }
    maven {
        name = 'second'
        url = uri('https://second.example.invalid/maven')
    }
}

dependencies {
    implementation 'com.acme:shared:1.0'
}
~~~

When resolving module **com.acme:shared:1.0** with a specific version **1.0**, Gradle's basic model is:

1. Determine which repositories are **eligible** after applying content filters and active policies.
2. Check module **metadata** across repositories in declared order.
3. If the first repository lacks matching metadata/module, try the next repository, provided the response received permits continuing the search.
4. Once module metadata is found in a repository, select that repository as the **artifact source** for the module.
5. Fetch the module's corresponding artifacts **from that same repository**, instead of arbitrarily pairing repo A's metadata with repo B's JAR.
6. Cache the metadata, lookup result (including not-found results), and source repository info in the dependency cache.

This logic applies per **specific module/version**; it does not mean Gradle always uses the first repository for *every dependency in the graph*. Dependency A may come from repo A, while dependency B exists only in repo B and is fetched from repo B.

### 2.1. Example: Same Coordinates, Two Different Contents

Two repositories contain:

| Repository | Metadata | JAR for **com.acme:shared:1.0** |
| --- | --- | --- |
| **first** | POM for version 1.0 | JAR returning **FIRST** |
| **second** | POM for version 1.0 | JAR returning **SECOND** |

In a fresh resolution where both repositories are valid and **first** is declared first, Gradle typically selects metadata from **first**, then the JAR from **first**. Reversing the order in a fresh resolution environment can switch the result to **second** even though the **dependency coordinates did not change**.

**Do not treat this as a mechanism that prefers the "newer", "more correct", or "more trustworthy" artifact.** For the same fixed version, repository order is only part of source selection policy. If two repositories publish different bytes under the same GAV, that is a reproducibility and supply-chain risk.

### 2.2. Lookup Flowchart

~~~text
Request com.acme:shared:1.0
           |
           v
   Is Repository A eligible?
           |
      metadata exists?
      /           \
    yes            no
    |                |
    v                v
Select A       Try Repository B
    |                |
    v           metadata exists?
Fetch artifacts     /     \
from A           yes      no
                  |        |
                  v        v
             Select B    Continue /
             fetch JAR B  not found
~~~

The diagram above depicts only the **fixed-version module** path when sources are reachable and responding normally. Server errors/timeouts, caching, metadata formats, module rules, and repository policies make real-world resolution more complex.

### 2.3. When Can It Proceed, and When Does It Stop?

- **Module not found in repo A (e.g., a not-found response):** Gradle can continue checking repo B if repo B is permitted.
- **Module metadata found in repo A, but required JAR is missing in A:** Gradle does not fall back by default to grabbing the same module's JAR from repo B. Resolution may fail.
- **Repo A returns a network error, 5xx, or is marked unavailable:** this is not treated as "not found". Gradle has retry/repository-disabling logic; resolution typically fails rather than silently skipping the failing repository for another source.
- **Repo A is excluded by a content filter:** Gradle skips querying A for those coordinates; ordering applies only to the remaining permitted repositories.

Therefore, the statement "Gradle always tries the next repo whenever the previous repo fails to return a dependency" is **oversimplified and potentially false**.

## 3. Metadata Is Not the JAR: Why Finding the POM First Matters

A Maven module typically has:

~~~text
com/acme/shared/1.0/
├── shared-1.0.pom       # describes module, dependencies, packaging
└── shared-1.0.jar       # binary artifact
~~~

Gradle also supports metadata such as **.module** (Gradle Module Metadata) or **ivy.xml** (Ivy descriptor). Metadata can declare the module's **transitive dependencies**, variants, capabilities, attributes, artifact lists, and other information.

### 3.1. Case Where POM Exists but JAR Is Missing

Suppose:

| Repository | `shared-1.0.pom` | `shared-1.0.jar` |
| --- | --- | --- |
| **A (declared first)** | Yes | **No** |
| **B (declared second)** | Yes | Yes |

Gradle sees the metadata in A, decides A is the module's source, and then attempts to fetch the JAR from A. The fact that B has the JAR does not automatically turn B into a fallback source. The build may fail with **artifact not found**.

**Proper fix:** complete the publication in A, or adjust policy so these coordinates resolve only from B. Do not fix it by randomly adding **mavenCentral()** or **mavenLocal()** expecting Gradle to "fill in the missing JAR".

### 3.2. What If Repo A Has Only the JAR and No POM?

In Maven repositories, Gradle prioritizes **module metadata** by default. Using a bare JAR without a POM does not automatically behave identically to a module with metadata.

You can enable **artifact()** in **metadataSources** if an artifact-only repository is genuinely required:

~~~groovy
repositories {
    maven {
        url = uri('https://legacy.example.invalid/maven')
        metadataSources {
            mavenPom()
            artifact()
        }
    }
}
~~~

The **artifact()** option lets Gradle treat the artifact itself as a source of module information when other metadata formats are absent. However, it **cannot reconstruct missing dependency/variant details**. Do not enable it to mask broken publications with missing or invalid POMs.

**Metadata source ordering** within a single repository and **ordering across different repositories** are two separate concerns. Gradle supports different metadata source orders and formats depending on repository type.

### 3.3. Transitive Dependencies Go Through Their Own Resolution Step

If **com.acme:shared:1.0** declares a dependency on **org.libs:utility:2.0**, Gradle must resolve **utility** as another module. Consequently:

- `shared` may get its metadata and JAR from an internal repository.
- `utility` may come from Maven Central if the internal repository lacks it and policy allows.
- However, **POM of `shared` from repo A + JAR of `shared` from repo B** is not normal expected behavior.

Distinguish **module source stickiness** from **the entire graph having to come from one repository**. A graph can legitimately span multiple repositories, with each module retaining a consistent source.

## 4. Important Exception: Dynamic Versions Must Query Multiple Repositories

A dependency with a **specific** version differs from a **dynamic version**:

~~~groovy
dependencies {
    implementation 'com.acme:shared:1.0'   // Fixed
    // implementation 'com.acme:shared:1.+'  // Dynamic, illustrative only
}
~~~

With **1.+**, Gradle must determine which versions actually exist. To do so, it may inspect **version listings across all eligible repositories**, rather than stopping at the first repository that returns metadata for some version.

Example:

| Repository | Available Versions |
| --- | --- |
| **A** | 1.1, 1.2 |
| **B** | 1.3 |

When using **1.+**, Gradle can select **1.3** based on observed versions and version selection rules, even though **1.3** exists only in B and B comes after A. Once the **specific version 1.3** is chosen, the metadata/artifact repository selection rule for that version applies.

This is why **"first repo always wins" is incorrect for dynamic version selection**. Two steps must be separated:

1. **Select the version** from candidates across repositories.
2. **Select the source repository** for the resolved module/version and fetch its artifacts.

Other factors such as **conflict resolution**, dependency constraints, strictly/prefer/reject, version ranges, and variant selection also affect results. **Repository order is not a substitute for version constraints or dependency locking.**

### 4.1. TTL of Dynamic and Changing Dependencies

Gradle caches dynamic version results and changing modules, defaulting typically to around **24 hours**. If repository B just published version 1.4, an environment with cached older listings may not see it yet.

Cache duration can be configured per configuration:

~~~groovy
configurations.configureEach {
    resolutionStrategy.cacheDynamicVersionsFor 10, 'minutes'
    resolutionStrategy.cacheChangingModulesFor 4, 'hours'
}
~~~

This is an example of a policy affecting configured configurations, **not advice to always lower TTLs in production**: short TTLs increase lookup traffic and can hurt reproducibility. For releases, prefer **fixed versions**, dependency locking/verification, and explicit repository policies.

## 5. Which Repository Is Effective? Do Not Inspect the Wrong `repositories` Block

Gradle has **multiple repository scopes**. A project can simultaneously use plugins, script dependencies, and application/library dependencies.

| Where Configured | Primary Purpose | Examples |
| --- | --- | --- |
| **settings.gradle: `pluginManagement { repositories { ... } }`** | Resolving plugins via the **plugins DSL** and plugin markers | Plugin Portal, plugin Maven repo |
| **settings.gradle: `dependencyResolutionManagement { repositories { ... } }`** | Repositories used for project dependencies per `repositoriesMode` | Internal repo, Maven Central |
| **build.gradle: `repositories { ... }`** | Project dependencies when policy permits | **implementation**, **testImplementation**, runtime |
| **build.gradle: `buildscript { repositories { ... } }`** | Dependencies on the build script's own classpath via **buildscript.dependencies** | Legacy build tools/plugins |
| **Init scripts, convention plugins, included builds** | Can configure repositories in their own scope | Organization-wide repo policies or build logic |

**Do not confuse:** adding **mavenCentral()** to **project.repositories** does not automatically let Gradle find plugins in **plugins { id 'some.plugin' version '...' }**. Plugin resolution requires configuring **pluginManagement.repositories** accordingly.

### 5.1. Plugin Repository Order Is a Separate List

In **settings.gradle**:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
~~~

This example specifies plugin sources. The plugins DSL resolves **plugin marker artifacts** and corresponding plugin dependencies; ordering and filters in this scope have their own effect. If your organization has private plugins, declare the appropriate repository here, not just in **dependency repositories**.

Note that **pluginManagement { ... }** usually must be placed in the position permitted by Gradle in the settings script; it cannot be placed arbitrarily after many other configuration statements.

### 5.2. `buildscript.repositories` Differs from `project.repositories`

Legacy style example:

~~~groovy
buildscript {
    repositories {
        mavenCentral()
    }
    dependencies {
        classpath 'com.example:build-helper:1.0'
    }
}
~~~

This is a script classpath dependency. It is **not** equivalent to:

~~~groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.example:build-helper:1.0'
}
~~~

When analyzing a "could not resolve buildscript classpath" error, inspect **buildscript.repositories**, not just the repositories for **implementation**.

### 5.3. Multi-Project and Included Builds

Each Project may have its own repositories if the organization has not centralized them. A plugin can also add repositories. For **included builds**, inspect their own settings/build logic rather than assuming every included build automatically shares the exact same repository policy.

When debugging, identify **which configuration is being resolved** and **which project/build owns that configuration** before looking for which repository declaration is actually active.

## 6. Centralizing Repositories in `settings.gradle`

In multi-module projects, letting every **build.gradle** add its own repositories can lead to module A using order A->B while module B uses B->A.

Gradle provides **dependencyResolutionManagement** in **settings.gradle**:

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
        maven {
            name = 'companyMirror'
            url = uri('https://repo.company.example.invalid/maven')
        }
    }
}

rootProject.name = 'my-build'
include('app', 'core')
~~~

**This is a policy template** with a fake URL; replace it with a valid mirror. When choosing **FAIL_ON_PROJECT_REPOS**, repositories declared directly on a Project or added by a project plugin can fail the build. The benefit is that CI and all modules apply the exact same settings-defined list.

### 6.1. Three `RepositoriesMode` Values

| Mode | Handling | Consequence |
| --- | --- | --- |
| **PREFER_PROJECT** | If a project has repositories, project repositories take precedence over settings | **Default**; settings configuration does not necessarily win |
| **PREFER_SETTINGS** | Uses repositories from settings; project repositories are ignored/warned | Good for standardizing while addressing plugin-added repositories |
| **FAIL_ON_PROJECT_REPOS** | Declaring project-level repositories causes an error | Strict policy so nothing sneaks in other sources |

Specifically: **PREFER_PROJECT does not mean Gradle always concatenates settings repositories and project repositories into one list** and then applies order. When a project declares repositories, the selected mode decides which scope is actually used.

### 6.2. Corresponding Kotlin DSL

**settings.gradle.kts**:

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        mavenCentral()
        maven {
            name = "companyMirror"
            url = uri("https://repo.company.example.invalid/maven")
        }
    }
}

rootProject.name = "my-build"
include("app", "core")
~~~

Kotlin DSL uses **.set(...)**, double quotes, and Kotlin syntax; do not paste raw Groovy DSL into **.gradle.kts** files. Both express the same centralization goal.

## 7. Content Filtering: Clearer Source Policy Than Ordering

Changing repository order **is not enough** if a dependency group **must only** originate from one source. For example, internal **com.company.\*** must never be queried on public repositories, even if the internal repository experiences a temporary outage.

### 7.1. Filtering Repositories by Group

~~~groovy
repositories {
    maven {
        name = 'privateRepo'
        url = uri('https://repo.company.example.invalid/maven')

        content {
            includeGroup('com.company.internal')
        }
    }

    mavenCentral {
        content {
            excludeGroup('com.company.internal')
        }
    }
}
~~~

In this example:

- The private repo receives requests only for **the exact group `com.company.internal`**.
- Maven Central receives no requests for that exact group.
- Other modules can be fetched from Maven Central per policy.

These are **two independent filters**, not an automatic command telling "public to know about private groups". **includeGroup** matches an exact group; if artifacts live under **com.company.internal.util** or multiple subgroups, add the appropriate groups or use the **includeGroupAndSubgroups** API on Gradle 8.1+.

Available filter options include:

- **includeGroup**, **excludeGroup**.
- **includeGroupByRegex**, **excludeGroupByRegex**.
- **includeModule(group, name)** and **excludeModule(...)**.
- **includeGroupAndSubgroups** / **excludeGroupAndSubgroups** on supported Gradle versions.

**An `include` on one repository does not stop another repository from serving the same module.** If you put an include only on the private repo while leaving Maven Central unfiltered, the module may still be queried on Central depending on order and circumstances. For mandatory source exclusivity, use **exclusiveContent**.

### 7.2. `exclusiveContent`: Exclusive Source for Selected Coordinates

In **settings.gradle**, for example:

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'privateRepo'
                    url = uri('https://repo.company.example.invalid/maven')
                }
            }
            filter {
                includeGroup('com.company.internal')
            }
        }

        mavenCentral()
    }
}
~~~

Meaning:

1. Modules in **com.company.internal** are searched **only** in **privateRepo**.
2. Maven Central is never queried for modules in this exclusive group, regardless of whether the public repo comes before or after in the list.
3. `privateRepo` does not become a general source for all other groups.
4. If a required module is missing from `privateRepo`, Gradle **does not fall back** to Central; this is intentional protective behavior.

**This is usually far better than placing a private repo before `mavenCentral` and hoping the source never shifts.** Internally, different groups can be placed in multiple repositories, provided group/module ownership is defined clearly.

### 7.3. Transitive Dependencies with `exclusiveContent`

Suppose **com.company.internal:engine:1.0** in `privateRepo` depends on **org.slf4j:slf4j-api:2.x**. That transitive dependency has a **different group**; it can be fetched from Maven Central if policy allows. Exclusive content **does not force all transitives of `engine` to come from `privateRepo`**. It restricts **the coordinates matching the filter**.

### 7.4. Caution with `exclusiveContent` in `pluginManagement`

When using **exclusiveContent** in **pluginManagement**, Gradle imposes an extra constraint: adding **buildscript.repositories** from a project can become invalid and fail configuration. Before deploying in a large repository, ensure all plugin/buildscript dependency repositories are declared in the appropriate place.

This is why you should not blindly copy an exclusive block from `dependencyResolutionManagement` into `pluginManagement` without reading the documentation.

## 8. Maven Local, `flatDir`, Mirrors, and Internal Repositories

### 8.1. `mavenLocal()` Can Cause "Works on My Machine, Fails on CI"

Maven Local typically resides at **~/.m2/repository** and can hold libraries a developer just published from another build:

~~~groovy
repositories {
    mavenLocal()
    mavenCentral()
}
~~~

If Maven Local contains metadata for **com.acme:shared:1.0**, Gradle may select that metadata first. If the JAR in Local is missing, do not assume Gradle will fetch the artifact from Maven Central even when Central has a complete copy. If Local holds a JAR differing from Central under the same GAV, the developer may compile against different bytes than CI.

**Recommendation:** add **mavenLocal()** only for necessary development/integration scenarios, understanding ordering effects and limiting its usage window. Do not place Maven Local ahead of controlled repositories in release pipelines just because it is "convenient to test a new build".

### 8.2. `flatDir` Is Not a Full Maven Repository

~~~groovy
repositories {
    flatDir {
        dirs 'libs'
    }
}
~~~

**flatDir** only looks up artifacts in a folder using flat repository rules and lacks transitive/variant metadata like Maven/Ivy/Gradle Module Metadata. It should not be the first choice for serious versioned dependency management.

A library present in a Maven repository with real metadata can rightly be prioritized by Gradle over an artifact-only repository even if you expected "putting `flatDir` first will always win". Use repositories with complete metadata or project dependencies when source is available.

### 8.3. Mirrors Need Clear Policy

Internal repositories often act as **mirrors/proxies** of Maven Central or the Plugin Portal. Two distinct models:

| Model | Intent | Policy |
| --- | --- | --- |
| **Single mirror** | All dependencies go through a controlled proxy | Declare only the mirror; ensure it holds all required modules and metadata |
| **Private repo + Maven Central** | Private hosts internal, Central hosts public | Content filtering or `exclusiveContent` for internal groups |
| **Mirror + Central fallback** | When mirror lacks a module, try Central | Only when policy permits; do not confuse with network outages/missing artifacts |
| **Snapshot repo + release repo** | Separate changing modules from releases | Use `mavenContent` and appropriate filters/versions |

Placing a mirror before Central **does not mean** "if the mirror hits any error, Central will automatically rescue it". An unavailable mirror or one returning metadata without artifacts can fail resolution. Mirrors require health checks, sync policies, access controls, and consistent metadata/artifact serving.

### 8.4. Declaring `mavenContent` by Version Kind

Gradle provides dedicated filters for Maven repositories:

~~~groovy
repositories {
    maven {
        name = 'snapshots'
        url = uri('https://repo.company.example.invalid/snapshots')
        mavenContent {
            snapshotsOnly()
        }
    }

    maven {
        name = 'releases'
        url = uri('https://repo.company.example.invalid/releases')
        mavenContent {
            releasesOnly()
        }
    }
}
~~~

These filters cut unnecessary queries when backends separate snapshots and releases. They **do not replace** group ownership rules: sensitive internal modules still need group-level restriction on where they may be queried.

## 9. Dependency Cache, Repository Stickiness, and Effects of Reordering

A resolution outcome does not depend solely on the **current repository list**. Gradle caches:

- downloaded module metadata and artifacts,
- dynamic version selection results,
- negative lookups (module/artifact not found in a repository),
- source repository origin info per module,
- entry timestamps/TTLs.

The dependency cache typically lives in **GRADLE_USER_HOME/caches/modules-2/**. It is distinct from **build/** and distinct from the **build cache** that stores task outputs.

### 9.1. Why Didn't Changing Order Change the JAR?

Gradle records which source resolved a module. **Repository stickiness** means Gradle avoids arbitrarily switching the same module to another repository when cached metadata already binds it to a specific source, helping prevent silent binary swaps.

Hence, suppose:

1. Yesterday repo A was first, so the module downloaded from A.
2. Today you move repo B first.
3. The old machine still has A's cached origin, while a fresh CI runner has a cold cache.

Results can differ even though the build script displays the exact same new order. **Do not use this discrepancy to conclude Gradle "ignores repository order"**. Inspect **cache state and recorded origins**.

### 9.2. What Does `--refresh-dependencies` Do?

~~~bash
./gradlew dependencies --configuration runtimeClasspath --refresh-dependencies
~~~

**--refresh-dependencies** tells Gradle to re-verify metadata/artifacts per policy, though **it does not mean every JAR is necessarily re-downloaded**. Gradle can check checksums or server headers and reuse valid cached bytes. It also does not fix policy issues if the selected repository holds metadata without the JAR.

**Do not rush to wipe all of ~/.gradle/caches** to debug one dependency. Check repository order, filters, origins, and TTLs, and run targeted refreshes first. Wiping the global cache forces re-downloading everything, hurts reproducibility, and affects unrelated projects.

### 9.3. What Does `--offline` Do?

~~~bash
./gradlew dependencies --configuration runtimeClasspath --offline
~~~

**--offline** restricts resolution to cached data; if a module is missing from cache, the build may fail even when repositories are up. It does not turn Gradle into a "no-repository-needed" resolver. When debugging order, **offline mode does not prove which repository will be queried on a fresh network resolution**.

### 9.4. Testing with Two Independent Caches

To fairly compare **repo A first** versus **repo B first**, use **two independent dependency cache environments** or controlled clean CI runs. Gradle supports:

~~~bash
./gradlew --gradle-user-home .gradle-home-a clean run
~~~

and after reversing order:

~~~bash
./gradlew --gradle-user-home .gradle-home-b clean run
~~~

Note: the Gradle Wrapper may have to download/initialize the distribution into each new Gradle User Home if not yet cached; Wrapper preparation may require network access even when project dependencies reside in local repositories. This technique primarily isolates the **dependency cache origin**.

## 10. Complete Hands-On Lab: Two Maven Repositories, Same GAV, Different JARs

This section is a **runnable lab using Java 17+ and a valid Gradle Wrapper**, demonstrating what happens when repository order changes. No external libraries are used; the Maven repositories are **local folders** generated by a Java program.

### 10.1. Project Tree

Create a new directory:

~~~text
repository-order-lab/
├── settings.gradle
├── build.gradle
├── FixtureRepositories.java
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── src/main/java/demo/App.java
└── lab-repos/                     # generated by the Java program
    ├── first/demo/origin/1.0/
    │   ├── origin-1.0.pom
    │   └── origin-1.0.jar
    └── second/demo/origin/1.0/
        ├── origin-1.0.pom
        └── origin-1.0.jar
~~~

**gradlew/gradlew.bat and gradle/wrapper** must come from a valid Wrapper; do not craft the JAR manually. Use an installed Gradle or an existing project with a Wrapper to initialize if needed.

Both repositories supply the **same Maven coordinates `demo:origin:1.0`**, but the **demo.Origin** class has **repository()** returning two different values: **FIRST** and **SECOND**. This is an **intentional conflict lab**, not how production releases are published.

### 10.2. settings.gradle

~~~groovy
rootProject.name = 'repository-order-lab'
~~~

### 10.3. Program to Generate Local Maven Repositories

Create **FixtureRepositories.java** in the root:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

public final class FixtureRepositories {
    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Run with JDK 17+, not a JRE");
        }

        createRepository(compiler, "first", "FIRST");
        createRepository(compiler, "second", "SECOND");
        System.out.println("Generated: first and second");
    }

    private static void createRepository(
            JavaCompiler compiler, String name, String label
    ) throws IOException {
        Path temp = Path.of("lab-fixtures", name);
        Path source = temp.resolve("src/demo/Origin.java");
        Path classes = temp.resolve("classes");
        Files.createDirectories(source.getParent());
        Files.createDirectories(classes);

        String javaSource =
                "package demo;\n" +
                "public final class Origin {\n" +
                "  public static String repository() { return \"" + label + "\"; }\n" +
                "}\n";
        Files.writeString(source, javaSource, StandardCharsets.UTF_8);

        int exit = compiler.run(
                null, null, null,
                "--release", "17",
                "-d", classes.toString(),
                source.toString()
        );
        if (exit != 0) {
            throw new IOException("javac failed for " + name);
        }

        Path destination = Path.of(
                "lab-repos", name, "demo", "origin", "1.0"
        );
        Files.createDirectories(destination);

        String pom = """
                <project xmlns="http://maven.apache.org/POM/4.0.0">
                  <modelVersion>4.0.0</modelVersion>
                  <groupId>demo</groupId>
                  <artifactId>origin</artifactId>
                  <version>1.0</version>
                  <packaging>jar</packaging>
                </project>
                """;
        Files.writeString(
                destination.resolve("origin-1.0.pom"),
                pom,
                StandardCharsets.UTF_8
        );

        Path jarFile = destination.resolve("origin-1.0.jar");
        try (JarOutputStream jar =
                     new JarOutputStream(Files.newOutputStream(jarFile))) {
            JarEntry entry = new JarEntry("demo/Origin.class");
            jar.putNextEntry(entry);
            Files.copy(classes.resolve("demo/Origin.class"), jar);
            jar.closeEntry();
        }
    }
}
~~~

Program explanation:

- Uses **JavaCompiler** from JDK 17+ to compile **demo.Origin**; no external build libraries needed.
- For **first**, compiled code returns **FIRST**; for **second**, it returns **SECOND**.
- Generates a minimal POM at the standard Maven path **demo/origin/1.0/origin-1.0.pom**.
- Packages the class into **origin-1.0.jar** using **JarOutputStream**.
- Both POMs describe the same module/version; both JARs contain the same class name with different bytecode.

Run at the root using commands valid on Linux/macOS/Windows with JDK 17+:

~~~bash
javac FixtureRepositories.java
java FixtureRepositories
~~~

Final stdout line:

~~~text
Generated: first and second
~~~

Compiler errors may appear if the wrong JDK is used or the directory is read-only; when successful, the command creates the two **lab-repos/** trees.

### 10.4. `build.gradle` Declaring `first` Before `second`

~~~groovy
plugins {
    id 'application'
}

repositories {
    maven {
        name = 'firstLocal'
        url = uri('lab-repos/first')
    }
    maven {
        name = 'secondLocal'
        url = uri('lab-repos/second')
    }
}

dependencies {
    implementation 'demo:origin:1.0'
}

application {
    mainClass = 'demo.App'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

**application** is a Gradle core plugin, needing no external plugin. Dependencies resolve from **Maven repositories on the filesystem**; Wrapper or JDK toolchain setup may have environment requirements as noted.

Both Maven folders hold metadata and the JAR for **demo:origin:1.0**. When the cache has no prior origin and **firstLocal** comes first, Gradle picks this module from **firstLocal**.

### 10.5. src/main/java/demo/App.java

~~~java
package demo;

public final class App {
    public static void main(String[] args) {
        System.out.println("Loaded: " + Origin.repository());
    }
}
~~~

**App.java** is compiled by the Java plugin, while **Origin** comes from the **demo:origin:1.0** dependency.

### 10.6. First Run

Linux/macOS:

~~~bash
./gradlew clean run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean run
~~~

In a fresh resolution environment where **firstLocal** is selected, **App**'s stdout is:

~~~text
Loaded: FIRST
~~~

Gradle also prints task names and build messages; the line above is the only stdout explicitly printed by **App**.

**Interpretation:** even though **secondLocal** also contains `demo.Origin`, Gradle does not compare both JARs to pick a "better one". It reads `firstLocal`'s metadata according to order, then fetches the module's JAR from the same repository.

### 10.7. Reversing Order and Testing with a Different Cache

Change only the order in **build.gradle**:

~~~groovy
repositories {
    maven {
        name = 'secondLocal'
        url = uri('lab-repos/second')
    }
    maven {
        name = 'firstLocal'
        url = uri('lab-repos/first')
    }
}
~~~

**Keep** the dependency **implementation 'demo:origin:1.0'**; no change to `App` is needed.

With a fresh/independent resolution cache, expected stdout:

~~~text
Loaded: SECOND
~~~

If changing the order on your current machine still prints `FIRST`, inspect the **dependency cache origin**, try **--refresh-dependencies** intentionally, or use an **independent Gradle User Home**. **Do not conclude Gradle always switches repositories automatically when reordering on an existing cache.**

**The lab requires two stages**:
- First case: `firstLocal` before `secondLocal`, run in a fresh resolution environment -> **Loaded: FIRST**.
- Second case: `secondLocal` before `firstLocal`, run in a different fresh resolution environment -> **Loaded: SECOND**.

A **clean** command alone does not wipe the dependency cache origin, so it is insufficient to reliably reproduce ordering effects.

### 10.8. Verifying "POM in A, Missing JAR"

This is a variation on the **private lab fixture**—never perform this on a production repository:

1. Use the order **firstLocal** before `secondLocal`.
2. Keep **lab-repos/first/demo/origin/1.0/origin-1.0.pom**.
3. Temporarily move `first`'s **origin-1.0.jar** outside the repository folder, while keeping `second`'s JAR.
4. Run resolution in a **fresh cache environment**.

**Expected outcome**: Gradle obtains the module metadata from `first` but cannot find the JAR there, so resolution fails; it does not take `second`'s JAR to "patch" it. After the exercise, **restore the fixture JAR** or re-run **java FixtureRepositories**.

**Why emphasize a fresh cache?** If the cache already holds a valid JAR from `first`, Gradle may reuse the cached entry and you will not actually test the missing-artifact condition. Do not rely on deleting a repository file while the cache is still warm.

### 10.9. `exclusiveContent` Variant on Local Repositories

You can intentionally lock the **demo** module group to `secondLocal`, even when `firstLocal` comes first:

~~~groovy
repositories {
    maven {
        name = 'firstLocal'
        url = uri('lab-repos/first')
    }

    exclusiveContent {
        forRepository {
            maven {
                name = 'secondLocal'
                url = uri('lab-repos/second')
            }
        }
        filter {
            includeGroup('demo')
        }
    }
}
~~~

With a fresh cache, **demo:origin:1.0** is fetched from **secondLocal** because **group `demo`** belongs exclusively to that repository. This proves that **content policy can override the ordering of remaining repositories**.

Do not add **mavenCentral()** to make the lab run: both repositories are already local with complete metadata and artifacts.

## 11. Inspecting Resolution Results with Gradle Tools

### 11.1. Viewing a Configuration's Dependency Graph

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

In the lab example, the graph should show **demo:origin:1.0**. The **dependencies** report primarily shows **which modules/versions were selected**; it does not always print the repository URL that supplied the JAR. To confirm the source, check **--info/--debug**, lab outputs, or controlled request observation.

### 11.2. `dependencyInsight` Explains Why a Version Was Selected

~~~bash
./gradlew dependencyInsight \
    --configuration runtimeClasspath \
    --dependency demo:origin
~~~

In Windows PowerShell, write it on a single line to avoid line continuation differences:

~~~powershell
.\gradlew.bat dependencyInsight --configuration runtimeClasspath --dependency demo:origin
~~~

**dependencyInsight** is useful for version conflicts, constraints, and variant/module selection reasons. It does not replace verifying **repository provenance** when two repositories hold identical coordinates and versions with different bytes.

### 11.3. `--info` and `--debug`

~~~bash
./gradlew compileJava --info --refresh-dependencies
~~~

For difficult cases, you can use:

~~~bash
./gradlew compileJava --debug
~~~

**--debug** produces massive logs that may include URLs and environment details. Do not share raw logs if they contain internal endpoints, headers, or credentials. Extract only lines relevant to the specific dependency and redact sensitive data before seeking support.

### 11.4. Testing in a Clean Environment or CI

To verify ordering without old caches masking results:

- Run with a dedicated fresh **GRADLE_USER_HOME** for the lab (which may trigger downloading the Gradle distribution).
- Keep the Wrapper, JDK, settings, `repositoriesMode`, and dependency declarations identical between runs.
- Use the same **fixed version** and the same fixture POM/JAR files.
- Identify which JAR was selected via **Origin.repository()** behavior, not just filename (both JARs share the same name).
- In production, additionally check SHA-256 or dependency verification metadata rather than relying solely on console output.

### 11.5. Do Not Rely on Build Scans Alone When Privacy Matters

Some build reporting tools can capture dependency graphs, repositories, or endpoints. If using Build Scans/DPE per organizational policy, verify data-sharing settings and avoid uploading internal URLs/private coordinates to unapproved services.

## 12. Security: Repository Order and Dependency Confusion

Suppose you have an internal module **com.company.internal:payments-sdk:1.0**, yet the build declares:

~~~groovy
repositories {
    mavenCentral()
    maven {
        url = uri('https://repo.company.example.invalid/maven')
    }
}
~~~

If coordinates meant to exist only in a private repo appear on an unfiltered public repo placed earlier, Gradle risks picking the module from the unintended source. Furthermore, querying public repos for internal module names can leak **coordinates**.

Risks to distinguish:

1. **Repository shadowing:** a module with matching GAV from an earlier repository supersedes the intended source.
2. **Dependency confusion:** a package bearing an internal name/coordinates is published in a public or untrusted environment and gets selected accidentally.
3. **Metadata/artifact mismatch:** metadata exists in the selected repo, but artifacts are incomplete or mismatched.
4. **Credential leakage:** logging/URL/script config exposes repository tokens.
5. **Non-reproducible dependencies:** same version, different bytes across local, mirror, cache, and CI.

**Mitigations in priority order**:

- **exclusiveContent** for groups/modules requiring an exclusive source.
- **content filters** across all repositories when multiple sources exist.
- **repositoriesMode = FAIL_ON_PROJECT_REPOS** to prevent plugins/subprojects from quietly adding other sources.
- **HTTPS and credential providers**; never hardcode usernames/passwords/tokens in Git.
- **Dependency verification** using checksums/signatures reviewed from trusted sources.
- **Fixed versions**, dependency locking/constraints for reproducibility; avoid dynamic versions in releases.
- Restrict **mavenLocal()** in CI and avoid using test repositories as production sources.
- Monitor private repo/mirror availability rather than relying on uncontrolled fallbacks.

### 12.1. Credentials and URLs: Keep Secrets Out of the DSL

Mental model for an authenticated repository:

~~~groovy
repositories {
    maven {
        name = 'company'
        url = uri('https://repo.company.example.invalid/maven')
        credentials(PasswordCredentials)
    }
}
~~~

This snippet is an **API illustration**; supply credential properties via environment/secret store matching Gradle's mechanism and the real repository name. **Never put passwords in URLs** or commit them into the repository's **gradle.properties**.

Setting HTTPS and protecting credentials does not guarantee modules come from the right repository if uncontrolled public fallbacks remain open; authentication and **content routing** solve two separate layers.

### 12.2. Dependency Verification Differs from Repository Locking

Gradle uses **gradle/verification-metadata.xml** to store expected checksums/signatures. Combined with immutable versions and proper authentication policies, verification detects unexpected bytes.

However:

- **exclusiveContent** governs **where a module is allowed to be fetched from**.
- **dependency locking** controls **which versions are selected**.
- **dependency verification** checks **the received artifacts/metadata**.
- They are **complementary** measures, not substitutes for one another.

When bootstrapping verification metadata, review checksums and provenance: blindly recording checksums of a compromised binary does not make it trustworthy.

## 13. Typical Failure Cases

| Symptom | Possible Cause | Proper Action |
| --- | --- | --- |
| **Could not find group:name:version** | No eligible repo holds the module; overly strict group filter; `repositoriesMode` ignored expected repo | Identify configuration/scope, check effective sources, coordinates, policy, and metadata |
| POM exists in repo A, JAR only in repo B | Gradle bound to A upon finding metadata | Fix A's publication or route the module to the right repo; do not expect cross-repo mixing |
| Reordered repos, yet dependency still uses old copy | Origin stickiness/metadata cache, build outputs, or another policy | Test with an independent cache, check `--refresh-dependencies` and filters |
| Maven Local causes dev to differ from CI | Local has different GAV copy or missing POM/JAR | Remove `mavenLocal` from releases, test cleanly, compare artifact checksums |
| Maven Central queried for internal group | Public repo is queried or prioritized | Use `exclusiveContent` for internal group; block public repo from querying it |
| Plugin not found, while `implementation` resolves | Plugin repos differ from project repos | Check **pluginManagement.repositories** |
| `buildscript` dependency fails to resolve | **buildscript.repositories** missing repo | Inspect the `buildscript` block and plugin policy |
| Repo A returns 500/timeout so Gradle does not use B | Network errors are not treated as not-found | Check availability/auth/proxy; do not rely on silent fallback |
| Gradle misses new version already published to repo | Dynamic/changing cache TTL | Verify version request; check TTL and `--refresh-dependencies` |
| Only `mavenLocal` has JAR, missing transitive deps | Artifact-only / missing metadata | Use a proper Maven repo with complete POM/module metadata |
| Repo filter includes group, yet public still queried | Filter on one repo does not affect other repos | Add matching exclude or use `exclusiveContent` |
| Settings declares Central, yet project uses another repo | **PREFER_PROJECT** lets project repos win | Check `repositoriesMode`; consider `PREFER_SETTINGS`/`FAIL_ON_PROJECT_REPOS` |
| Build passes with warm cache but fails on CI | Local cache masks missing module/artifact | Reproduce in a clean environment; check repository origin/publishing |
| Multiple versions exist and dependency upgraded unexpectedly | Dynamic version or conflict resolution | Use fixed versions, dependency locking, `dependencyInsight` |
| 401/403 on private repository | Wrong credentials/permissions | Check secret store, URL, identity, and access policy; never log secrets |

### 13.1. Ordered Debugging Workflow

1. **Classify the dependency**: plugin, buildscript, or project dependency?
2. **Identify the configuration**: `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, or another classpath?
3. **Read effective policy**: settings **dependencyResolutionManagement**, `repositoriesMode`, project repositories, filters/exclusive rules.
4. **Identify the GAV** and whether it is **fixed** or **dynamic/changing**.
5. **Check metadata and artifacts in the selected repository**; do not just look at JARs in another repo.
6. **Check network errors**: distinguish 404 from 401/403/5xx, timeouts, and proxies.
7. **Check cache origin**: local/CI, TTL, offline, refresh.
8. **Run `dependencyInsight`** for version/variant issues; compare bytes/checksums if shadowing is suspected.
9. **Fix policy at the source**: group->repo mapping, access rights, publication, locks/verification; use a fresh cache only for controlled testing.

## 14. Best Practices for Multi-Module Java Projects

A good policy clearly expresses **who owns the repository list** and **which group comes from which source**.

### 14.1. Recommended Repository Architecture Pattern

~~~text
settings.gradle
├── pluginManagement.repositories
│   ├── controlled plugin mirror
│   └── plugin portal (if policy allows)
└── dependencyResolutionManagement
    ├── repositoriesMode = FAIL_ON_PROJECT_REPOS
    └── repositories
        ├── exclusiveContent: internal groups -> private repo
        └── mavenCentral(): public modules
build.gradle / modules
└── dependencies { implementation ... }
    (never add repositories here)
~~~

This architecture reduces divergence between modules. When a new internal artifact is added, you usually only publish it to the repository assigned to its group; individual modules never need to add repository URLs themselves.

### 14.2. Checklist Before Merging Repository Changes

- Is repository order intentional and reviewed?
- Is any public repository receiving requests containing internal module names?
- Are **`mavenLocal()`**, `flatDir`, or test repositories accidentally in the release path?
- If repo A has metadata without an artifact, does the build fail with an actionable error?
- Are **content filters/`exclusiveContent`** declared for groups requiring fixed sources?
- Do dependencies use **fixed versions** and version locking if needed?
- Has verification metadata been generated and reviewed properly?
- Does `repositoriesMode` prevent plugins/subprojects from adding extra repositories?
- Are plugin repositories and buildscript repositories kept separate from project dependencies?
- Has it been tested with a **cold cache** so stale hits do not mask new policy?
- Are mirrors/private repos monitored? Are 5xx/401/403 errors distinguished from missing modules?
- Do CI and local use the same Wrapper, settings, policy, and properly scoped credentials?

## 15. Self-Check Exercises with Answers

### Exercise 1 — One Module, Two Repositories

A and B both have metadata and JARs for **demo:origin:1.0**. A is before B, fresh cache environment, no filters.

**Answer:** Gradle finds metadata in A first and fetches the module's artifact from A. B is not consulted to "compare JAR contents". In the Section 10 lab, the app prints **Loaded: FIRST**.

### Exercise 2 — POM in A, JAR Only in B

A is before B; both have the POM, only B has the JAR.

**Answer:** resolution can fail when fetching the artifact from A, without automatically falling back to the same module's JAR in B. Fix the publication or route to the proper repository before resolving.

### Exercise 3 — Dynamic `1.+`

A has version 1.2, B has version 1.3; dependency **1.+**.

**Answer:** Gradle can inspect versions across multiple repositories to select the matching candidate, so do not assume 1.2 wins just because A is first. Once the specific version is selected, module/metadata repository rules apply.

### Exercise 4 — Private Group Present, `mavenCentral` First

**Question:** Is it safe to simply move the private repo first while leaving the public repo accepting every group?

**Answer:** No, that is insufficient. The public repo can still be queried for internal modules in certain situations. Use **exclusiveContent** or coordinated filters and restrict access.

### Exercise 5 — Project and Settings Declare Different Repositories

Settings has Central; Project has private repo; default mode.

**Answer:** the default **PREFER_PROJECT** mode lets project repositories override settings wherever a project declaration exists. To ensure all modules use unified sources, configure **FAIL_ON_PROJECT_REPOS** and move valid repositories to settings.

### Exercise 6 — Does `--refresh-dependencies` Delete All JARs?

**Answer:** No. Gradle can verify checksums and reuse valid bytes; the flag forces re-checking resolution, not necessarily re-downloading every artifact.

### Exercise 7 — Distinguishing Error Types

Repo A returns **404 module not found**; repo B has the module. How does that differ from A returning **HTTP 500**?

**Answer:** module-not-found in A generally permits trying B; server errors cause Gradle to potentially disable/fail the repository via retry logic rather than silently falling back. Investigate availability rather than treating the two responses identically.

### Exercise 8 — Why Can Running the Lab in the Same `GRADLE_USER_HOME` Mislead?

**Answer:** the dependency cache records origin/repository stickiness and resolved module data. Reordering while reusing the same cache may not immediately show the other JAR. Use independent resolution environments while keeping all other conditions identical.

## Official Gradle Documentation

- [Declaring Repositories — Advanced](https://docs.gradle.org/current/userguide/declaring_repositories_adv.html): repository ordering and picking where to fetch artifacts once metadata is found.
- [Dependency Graph Resolution](https://docs.gradle.org/current/userguide/dependency_graph_resolution.html): metadata retrieval, dynamic versions scanning multiple repos, specific module versions, and repository errors.
- [Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): separating plugin repositories from dependency repositories.
- [Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement` and `RepositoriesMode`.
- [Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html): include/exclude, `exclusiveContent`, Maven-specific filters.
- [Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): group ownership, dependency confusion, reducing internal coordinate leakage.
- [Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): sticky repository source, caching, offline, refresh, and TTLs.
- [Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): artifact checksums and signatures.
- [Maven Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html): repository types, `mavenLocal`, `flatDir`, and local repositories.

**Conclusion:** repository order determines where Gradle finds **metadata for a fixed-version module**, and once a source is chosen, the module's artifacts come from **that source**. However, order alone is insufficient for safety: dynamic versions scan multiple repos, caches preserve source history, and each scope has separate repositories. For results that are **verifiable, consistent between local and CI, and resistant to dependency confusion**, combine **centralized repository policies + content/exclusive filters + version locking/verification + cold-cache testing**.
