# Preventing Dependency Confusion with Repository Policies and Content Filters

**Topic:** Build Tool Gradle  
**Knowledge Group:** Build Security

## Learning Objectives

After this lesson, you will be able to:

1. Explain **dependency confusion**, **repository shadowing**, **namespace/package squatting**, and the risk of leaking internal module names to public repositories.
2. Understand how Gradle searches **group:artifact:version (GAV)** across repositories in order, which source it selects metadata/artifacts from, and why declaration order alone is not a sufficient safeguard.
3. Distinguish **project dependency repositories**, **pluginManagement repositories**, **buildscript classpath repositories**, **publishing repositories**, and repositories of **included builds**.
4. Use **dependencyResolutionManagement** in `settings.gradle` to centralize repository declarations; compare **PREFER_PROJECT**, **PREFER_SETTINGS**, and **FAIL_ON_PROJECT_REPOS**.
5. Use **content { includeGroup, includeGroupByRegex, includeModule, excludeGroup, excludeModule }** within its proper scope and understand why an include filter on one repository **does not forbid** another repository from serving the same namespace.
6. Use **exclusiveContent { forRepository {...}; filter {...} }** to keep an internal group exclusive to a trusted repository without falling back to a less-trusted repository.
7. Build a **Gradle Groovy DSL + Java 17 lab** with two local Maven repositories holding the same GAV whose JARs return different results; verify the difference between an unprotected configuration and a secure one without downloading or executing real malware.
8. Distinguish **mavenLocal()**, Maven Central, artifact proxies, private Maven registries, and remote plugin repositories in terms of trustworthiness; avoid letting Gradle accidentally pull local/public artifacts instead of internal releases.
9. Understand **repository stickiness** in the Gradle dependency cache and why changing repository order does not always immediately change the resolved artifact; know how to design clean experiments with separate Gradle User Homes.
10. Add **dependency locking**, **dependency verification (SHA-256/PGP)**, fixed versions, HTTPS, credential management, publish permissions, and CI controls for defense in depth.
11. Recognize that a repository filter is **not** a dependency vulnerability scanner, does not verify byte integrity, and does not stop someone with publish rights to a trusted repository from uploading the wrong artifact.
12. Create a runbook for when a private repository errors out or is missing an artifact: **fail closed**, never automatically fall back to a public repository with a colliding GAV.
13. Diagnose issues: module not found, wrong group regex, unresolved plugin marker, blocked project repository, transitive dependencies missing a repo, stale cached artifact, verification mismatch, and dependency locking conflict.
14. Design a checklist and CI tests proving internal groups cannot be fetched from public repositories in **each individual resolution scope**.

**Central principle:** Every **internal namespace** must have an **explicitly authorized source**. Simply declaring a trusted repository before a public repository is not enough: order and cache state can change, and an internal artifact temporarily missing from the trusted repo can be queried on the public one. Lock down sources using **repository content policy**, preferably **exclusive content** when ownership is truly exclusive; centralize policy in settings, audit plugin/buildscript scopes separately, and combine with verification/locking for defense in depth.

## 1. What Is Dependency Confusion?

A Maven/Gradle dependency is usually requested by coordinates:

~~~text
group:artifact:version

com.acme.internal:auth-client:2.4.0
~~~

Those coordinates **do not carry a certificate** proving who owns the namespace. If a build has multiple repositories, a less-trusted source may also host a module with that exact GAV, or a name that looks similar to a legitimate GAV. Scenario:

1. An organization has a private library **com.acme.internal:auth-client:2.4.0** in its private Maven registry.
2. The build inadvertently configures a public repository alongside the private registry without namespace filtering.
3. Internal artifact names leak through CI/logs, docs, metadata, or queries sent to the public repository.
4. An unauthorized source supplies an artifact at the same coordinates, or a version used in dynamic selection.
5. When lookup/routing is wrong, Gradle may resolve the wrong metadata/JAR, causing the build to consume untrusted content.

**Repository shadowing** is when an unwanted source provides the same module coordinates and takes precedence. **Name/package squatting** also includes variants that craft namespaces close to legitimate names to trick dependency authors. **Version confusion** can occur when dynamic selectors widen the candidate version set.

In this lesson, the "untrusted artifact" is merely a **harmless JAR printing the string SHADOW_PUBLIC**, used to demonstrate the risk of wrong source selection. No harmful payloads or real public-registry artifacts are used.

### 1.1. Three Assets to Protect

| Asset | Risk | Correct Response |
|---|---|---|
| **Private GAV names** | Public repo receives queries for internal module names | Filter so Gradle never asks public repos about internal groups |
| **Artifact bytes** | Receiving the wrong JAR despite matching GAV | Exclusive source, SHA-256/PGP verification, trusted publishing |
| **Dependency graph** | Wrong version/plugin/metadata or redirected transitive dependency | Pinned versions/locking, review changes, repository policy in every scope |

**Do not treat a package from a private repository as inherently safe.** If credentials leak or the registry is compromised, a content filter will still route you to that compromised source. Multiple layers of control are required.

### 1.2. What Distinguishes Dependency Confusion from Library Vulnerabilities?

- Dependency confusion: **did we fetch the package from the right source?**
- Integrity/provenance verification: **do the bytes and signature match a trusted release?**
- Vulnerability scanning: **does that legitimate author's library have known CVEs or risks?**
- License/compliance: **are we permitted to distribute/use the library?**

A JAR whose SHA-256 matches a whitelisted artifact can still contain a CVE. A JAR with no published CVE can still come from the wrong source. Repository policy solves **routing and ownership**, not the other concerns.

## 2. How Does Gradle Search Repositories for Dependencies?

Example:

~~~groovy
repositories {
    maven {
        url = uri('https://repo.internal.example.invalid/releases')
    }
    mavenCentral()
}
~~~

When Gradle needs a fixed module version, it checks allowed repositories in order. If it finds module metadata in the first repository, Gradle typically uses that repository as the source for artifacts belonging to that module, rather than arbitrarily fetching the JAR from a later repo. Repository order **affects the outcome**.

For dynamic versions, Gradle may need to inspect version metadata across multiple repositories before choosing a version, so you cannot assume the algorithm always stops at the first artifact found in all modes.

**Important:** If the trusted repo lacks the requested GAV, another unfiltered source can still be queried. That is why **"internal repo before Maven Central" is not a strong enough barrier**.

### 2.1. A Policy Failure Diagram

~~~text
Dependency request:
    com.acme.internal:auth-client:2.4.0
                |
                v
  PRIVATE REPO (listed first)
          module missing
                |
                v
  PUBLIC REPO (unfiltered)
          same GAV exists
                |
                v
  Artifact selected from PUBLIC  ← dependency confusion
~~~

If the public repository precedes the private one and holds the GAV, shadowing is even easier to picture. Changing order only reduces some cases without fixing the root cause.

### 2.2. Order Does Not Mean Absolute Version Preference

A common misconception is "Gradle always picks the highest version across all repositories" or "Gradle switches repos if the JAR is missing after finding a POM." For a fixed version with metadata, Gradle pins the source repository; the artifact is fetched from the source that supplied the metadata. Dynamic version selectors, repository metadata, and dependency conflict resolution are additional steps with their own rules.

**Do not use `resolutionStrategy.force` to fix wrong repository routing.** Force can lock a version, but does not ensure the GAV/version came from a trusted repository.

### 2.3. The Dependency Cache Remembers the Source

Gradle stores module metadata/caches **per repository origin**. Once an artifact is resolved from a repository, Gradle applies **repository stickiness** to prevent unintended source switching.

Consequences:
- Editing `settings.gradle` and still seeing the old state can be caused by caching.
- `--refresh-dependencies` refreshes metadata, but is not an "off switch for all repository provenance."
- To verify policies in a lab, use **two separate Gradle User Homes** or clean environments, and observe the actual artifact.
- Do not delete your entire `~/.gradle` on a working machine as a default workaround.

**A repository policy change is a supply-chain change** and must be reviewed and tested in a clean CI environment.

## 3. Repository Scopes: One Policy Does Not Cover Everything

Gradle uses distinct places to declare repositories:

| Scope | How it is declared | Used to resolve |
|---|---|---|
| **Project dependencies** | `dependencyResolutionManagement.repositories` in settings or `repositories` in `build.gradle` | Dependencies in `implementation`/`api`/`runtimeOnly`/`testImplementation`... |
| **Plugin DSL** | `pluginManagement.repositories` in settings | Plugin markers and plugin implementation dependencies during plugin resolution |
| **Legacy buildscript classpath** | `buildscript { repositories {...} dependencies { classpath ... } }` | Legacy buildscript/plugin classpath |
| **Publishing destination** | `publishing { repositories {...} }` | Where to **upload** artifacts, not where to resolve consumer dependencies |
| **Included build** | That build's `settings.gradle` | Dependencies/plugins belonging to the included build under its own structure |
| **Init scripts / enterprise policy** | Gradle initialization/enterprise configuration | Can add repositories or alter build behavior under separate rules |

**Dangerous mistake:** adding a content filter in `dependencyResolutionManagement` and declaring every plugin classpath and `buildSrc`/included build safe. Plugin management is a **separate resolution scope**; buildscript repositories and other builds must also be audited per Gradle version and organizational setup.

### 3.1. Repositories Declared in `build.gradle` Can Override Policy

By default, Gradle 9.9 uses the **PREFER_PROJECT** repository mode: repositories at the project level can override the repository policy set in settings. A developer or third-party plugin can add sources that someone reviewing settings never saw.

For clear control, **centralize repository policy in `settings.gradle`** and choose an appropriate mode.

## 4. Centralizing Repository Policy with dependencyResolutionManagement

**settings.gradle** (Groovy DSL) can declare:

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        mavenCentral()
    }
}
~~~

In production, `mavenCentral()` is only an example public source. If internal namespaces exist, you must add trusted repos and content rules before considering the policy safe.

### 4.1. Three Repository Management Modes

| Mode | Behavior | Best For |
|---|---|---|
| **PREFER_PROJECT** | Default: project repositories take precedence; settings policy can be overridden | Legacy builds or projects needing custom repos, poorly suited for central governance |
| **PREFER_SETTINGS** | Settings repositories take precedence; if a project/plugin declares another repo, Gradle warns | Migration phase with less build breakage |
| **FAIL_ON_PROJECT_REPOS** | A repository declared in a project or by a project plugin causes a configuration error | Strict policy enforcement for multi-project builds |

**Recommendation for governed internal builds:** **FAIL_ON_PROJECT_REPOS** with a reviewed list of sources/filters. Use `PREFER_SETTINGS` as a transitional step when you need to observe which plugins are injecting repositories before fixing them.

### 4.2. Why Failing Is Better Than Silent Override

If someone adds:

~~~groovy
// consumer/build.gradle — invalid when settings enforce repositories.
repositories {
    mavenCentral()
}
~~~

while settings enforce `FAIL_ON_PROJECT_REPOS`, Gradle reports an error about the project-added repository. That is a **signal the policy is working**, not a reason to immediately turn off the mode.

If a third-party plugin injects a Maven repository itself, you should:
- Upgrade/fix the plugin or remove the repo injection.
- Add valid sources to the settings policy.
- Check whether the plugin has the necessary private/public routing options.
- Never switch `FAIL_ON_PROJECT_REPOS` to `PREFER_PROJECT` just to get a green build by bypassing controls.

### 4.3. This Mode Does Not Automatically Allowlist Namespaces

**`FAIL_ON_PROJECT_REPOS` blocks projects from adding repositories**; it does not partition which namespace goes to which repo if `settings.repositories` still lists both public and private repos without filters. You need both **centralization** and **content policy**.

## 5. Content Filters: Controlling Which Repository Is Queried

Gradle allows a **repository-local content filter**:

~~~groovy
repositories {
    maven {
        url = uri('https://packages.example.invalid/maven')

        content {
            includeGroup('com.acme.internal')
        }
    }

    mavenCentral()
}
~~~

Meaning:
- `packages.example.invalid` **is only queried by Gradle** when a module belongs to group `com.acme.internal` (skipping other groups).
- **It does not mean Maven Central is forbidden from serving `com.acme.internal`.**
- If the internal repo lacks the module, Maven Central can still be queried because there is no exclusivity.
- The filter applies only to the repository it sits inside.

This is the most important distinction of the lesson.

### 5.1. includeGroup and includeGroupByRegex

~~~groovy
content {
    // Exact 100% group match; does not automatically include subgroups.
    includeGroup('com.acme.internal')
}
~~~

When matching multiple groups:

~~~groovy
content {
    includeGroup('com.acme.internal')
    includeGroup('com.acme.platform')
}
~~~

When hierarchical groups follow a clear naming convention:

~~~groovy
content {
    includeGroupByRegex('com\\.acme\\.internal(\\..+)?')
}
~~~

The regex above matches **com.acme.internal** and groups starting with **com.acme.internal.** on segment boundaries. Do not use overly broad regexes like **com\\.acme\\..*** if only certain namespaces are actually owned by your organization. **includeGroup** matches the exact group; Maven groups have no implicit parent-child inheritance.

### 5.2. includeModule and excludeModule

If you only want a specific artifact:

~~~groovy
content {
    includeModule('com.acme.internal', 'auth-client')
}
~~~

Conversely, a public repository can be configured with:

~~~groovy
mavenCentral {
    content {
        excludeGroup('com.acme.internal')
        excludeModule('com.acme.legacy', 'unsafe-module')
    }
}
~~~

The Maven Central example above is an **illustrative snippet** belonging inside a `repositories` block; full syntax:

~~~groovy
repositories {
    mavenCentral {
        content {
            excludeGroup('com.acme.internal')
        }
    }
}
~~~

**Do not rely on an unmaintained blacklist.** If the organization also has groups **com.acme.security**, **com.acme.build**, or other private namespaces, a rule excluding only one group will not protect them all.

### 5.3. Include vs. Exclude: Impact on Transitive Groups

An internal module may depend on:

~~~text
com.acme.internal:auth-client:2.4.0
  └── org.slf4j:slf4j-api:2.0.x
~~~

Filtering the internal repository to only `com.acme.internal` **does not exclude transitive `org.slf4j`**. Gradle still needs a public repository or trusted proxy for `org.slf4j`. Repository policy must allow every namespace in the entire dependency graph from an appropriate source.

If you accidentally include **all dependencies only on the internal repository**, resolving transitive public libraries may fail. The principle is **routing by ownership**, not banning all external modules.

## 6. exclusiveContent: Protecting Exclusive Namespaces

Gradle provides **exclusiveContent** to state clearly that a group may only be resolved from the specified repository **within the same `RepositoryHandler`**.

Example:

~~~groovy
repositories {
    mavenCentral()

    exclusiveContent {
        forRepository {
            maven {
                url = uri('https://packages.example.invalid/internal')
            }
        }
        filter {
            includeGroup('com.acme.internal')
        }
    }
}
~~~

**Effect:** Group `com.acme.internal` is reserved exclusively for the private repository declared in `forRepository`. Gradle automatically applies corresponding exclusions to all other repositories in the same handler. If the private repository does not contain an internal module, Gradle **fails to resolve** instead of silently pulling a colliding module from Maven Central.

**This is fail closed** — the right behavior for a namespace with a confirmed owner.

### 6.1. includeGroup Is One-Way; exclusiveContent Is Two-Way

~~~text
content { includeGroup('com.acme.internal') } on PRIVATE:
  PRIVATE: com.acme.internal allowed
  PUBLIC : com.acme.internal still allowed
  => CAN fall back / pick wrong source

exclusiveContent { forRepository PRIVATE; includeGroup(...) }:
  PRIVATE: com.acme.internal allowed
  PUBLIC : com.acme.internal excluded in the same scope
  => No fallback to PUBLIC for the internal group
~~~

If a build lacks `exclusiveContent` yet consistently applies:
- Private repo `includeGroup('com.acme.internal')`.
- **Every** public repo `excludeGroup('com.acme.internal')`.

the routing outcome can still be right. However, `exclusiveContent` expresses **the ownership rule in one place**, reducing the risk of adding a new repository and forgetting to exclude the group. In the Gradle user guide, exclusive content filtering is recommended as a best practice.

### 6.2. Multiple Private Repositories Sharing Ownership of a Namespace

If release and snapshot repositories genuinely share **the same trust boundary**, you may need to list both as allowed sources in an exclusive group, along with Maven content rules distinguishing releases/snapshots. **Do not make only one repository exclusive and expect releases from the other repository to still resolve.**

Architecture recommendations:
- Use a single vetted internal Maven proxy/virtual repository if possible.
- Or explicitly list authorized repositories in an exclusive content policy.
- Separate publish permissions and ACLs between snapshots and releases.
- Test which dependencies actually resolve, including parent POMs and transitive metadata.

### 6.3. Caveat: pluginManagement exclusiveContent

Gradle documentation warns: when using **exclusive content filtering in `pluginManagement.repositories`** of `settings.gradle`, adding repositories later in a project's **`buildscript.repositories`** may become invalid and fail the build.

This must be planned for when migrating legacy plugins that use the buildscript classpath. Do not copy an `exclusiveContent` block from `dependencyResolutionManagement` into `pluginManagement` without checking legacy `buildscript.repositories` and the actual Gradle version.

### 6.4. There Is No Cross-Build-Tree Exclusivity

An `exclusiveContent` block **does not automatically apply system-wide**:
- `dependencyResolutionManagement.repositories`: project dependency resolution scope.
- `pluginManagement.repositories`: plugin DSL resolution scope.
- `buildscript.repositories`: separate.
- Included build: has its own settings and policy.
- Maven Local, if added in another scope, remains a source requiring review.
- Publishing destinations: belong to a different kind of operation.

**Test source ownership in every scope** rather than extrapolating from a single secured settings block.

## 7. Offline Lab: Two Maven Repositories with the Same GAV

The lab uses **Java 17 + Gradle Groovy DSL** and two Maven repositories on the filesystem:
- **repos/trusted-internal** is the authorized internal source.
- **repos/public-simulated** acts as a less-trusted public source.
- Both hold the same GAV **com.example.internal:greeting-api:1.0.0**.
- The JAR from trusted prints **TRUSTED_INTERNAL**.
- The JAR from simulated public prints **SHADOW_PUBLIC**.
- The "shadow" copy does nothing except return a string, with zero malicious code.

Use **repoMode=unsafe** for the **intentionally insecure** configuration and **repoMode=safe** for the policy with content filters/`exclusiveContent`. **Use `unsafe` only in this lab**; never run that policy in a real project.

### 7.1. Requirements and Structure

Required:
- JDK 17 (with `javac` and the `JavaCompiler` API).
- A Gradle Wrapper compatible with Java 17 (e.g., Gradle 9.x) or installed Gradle to generate the Wrapper.
- No Maven Central or internet access needed for artifact resolution in this lab once the Wrapper is available.
- No private credentials or external servers needed.
- Bash/Git Bash/WSL for Linux/macOS commands; corresponding PowerShell commands are provided.

~~~text
repository-defense-lab/
├── settings.gradle
├── gradlew                    # if Wrapper is present
├── gradlew.bat
├── gradle/wrapper/...
├── consumer/
│   ├── build.gradle
│   └── src/main/java/demo/consumer/Main.java
├── tools/
│   └── SeedRepositories.java
└── repos/                     # will be generated by the Java seed tool
    ├── trusted-internal/
    │   └── com/example/internal/greeting-api/1.0.0/
    │       ├── greeting-api-1.0.0.pom
    │       └── greeting-api-1.0.0.jar
    └── public-simulated/
        └── com/example/internal/greeting-api/1.0.0/
            ├── greeting-api-1.0.0.pom
            └── greeting-api-1.0.0.jar
~~~

**The `repos/` files** are generated in a later step. You do not need to download dependencies or push real artifacts to Maven Central. The GAV **com.example.internal** exists only within this lab.

### 7.2. settings.gradle — Repository Policy Controlled via -P

**settings.gradle** (Groovy DSL):

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = 'repository-defense-lab'
include 'consumer'

// Use repoMode=unsafe only to demonstrate risk in the lab.
def mode = gradle.startParameter.projectProperties.get('repoMode') ?: 'safe'

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        if (mode == 'unsafe') {
            // Intentionally wrong: shadow source comes before trusted.
            maven {
                name = 'SimulatedPublic'
                url = uri(new File(settingsDir, 'repos/public-simulated'))
            }
            maven {
                name = 'TrustedInternal'
                url = uri(new File(settingsDir, 'repos/trusted-internal'))
            }
        } else if (mode == 'safe') {
            maven {
                name = 'SimulatedPublic'
                url = uri(new File(settingsDir, 'repos/public-simulated'))

                // Defense in depth; exclusiveContent below
                // also excludes this group from other repositories.
                content {
                    excludeGroup('com.example.internal')
                }
            }

            exclusiveContent {
                forRepository {
                    maven {
                        name = 'TrustedInternal'
                        url = uri(new File(
                            settingsDir, 'repos/trusted-internal'
                        ))
                    }
                }
                filter {
                    includeGroup('com.example.internal')
                }
            }
        } else {
            throw new GradleException(
                'repoMode must be safe or unsafe'
            )
        }
    }
}
~~~

**Part-by-part explanation:**
1. **-PrepoMode=...** is read in settings via Gradle start parameters. In other examples, a Gradle property `Provider` may also be used if the scope supports it; here a fixed mode is easy to observe.
2. **FAIL_ON_PROJECT_REPOS** ensures `consumer` cannot add its own repos later.
3. The `unsafe` branch **intentionally** puts `public-simulated` first. Both repositories have the same module metadata, so Gradle favors the first source.
4. The `safe` branch excludes the private group from public and reserves the private group exclusively for `TrustedInternal`.
5. **settingsDir** uses local paths to the repository directories; no HTTP and no secrets passed.
6. Same GAV/version in two sources, yet **repository ownership** is the distinguishing factor.
7. There is no `pluginManagement` because `consumer` only applies **application**, a Gradle core plugin; in production, audit the plugin DSL separately.

**Note:** This is a lab switching modes via `-P` to simulate a mistake. In production, **never allow a security policy to be turned off with an arbitrary `-P` flag**; use a fixed, reviewed settings policy protected by repo/CI write permissions.

### 7.3. consumer/build.gradle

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
    mainClass = 'demo.consumer.Main'
}

dependencies {
    implementation 'com.example.internal:greeting-api:1.0.0'
}
~~~

**No `repositories` block** in `consumer`. Gradle takes sources from the policy in `settings.gradle`. Putting `repositories { mavenCentral() }` here causes **FAIL_ON_PROJECT_REPOS** to reject the repository injection.

### 7.4. consumer/src/main/java/demo/consumer/Main.java

~~~java
package demo.consumer;

import com.example.internal.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.origin());
    }
}
~~~

**`Main.java` cannot run on its own** without the `greeting-api` JAR on the classpath. After seeding the two Maven repositories, Gradle will resolve either the right or wrong JAR depending on policy. The public API of both JARs is identical; the difference lies in **the method body returning a string**.

### 7.5. tools/SeedRepositories.java — Creating Two Completely Harmless Artifacts

The Java 17 program below generates **source files, class bytecode, JARs, and Maven POMs** for both repositories. It uses the JDK's **JavaCompiler**, without invoking a shell or network.

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;

import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

public final class SeedRepositories {
    private SeedRepositories() {
    }

    private static void seed(Path repository, String marker)
            throws Exception {

        Path temporary = Files.createTempDirectory("repo-policy-lab-");
        Path source = temporary.resolve(
                "src/com/example/internal/Greeting.java"
        );
        Path classes = temporary.resolve("classes");

        Files.createDirectories(source.getParent());
        Files.createDirectories(classes);

        // No network, exec, or side effects outside lab files.
        String javaSource =
                "package com.example.internal;\n"
                + "public final class Greeting {\n"
                + "    private Greeting() {}\n"
                + "    public static String origin() {\n"
                + "        return \"" + marker + "\";\n"
                + "    }\n"
                + "}\n";

        Files.writeString(
                source, javaSource, StandardCharsets.UTF_8
        );

        JavaCompiler compiler =
                ToolProvider.getSystemJavaCompiler();

        if (compiler == null) {
            throw new IllegalStateException(
                    "Use JDK 17, not a runtime without javac"
            );
        }

        int exit = compiler.run(
                null, null, null,
                "--release", "17",
                "-encoding", "UTF-8",
                "-d", classes.toString(),
                source.toString()
        );

        if (exit != 0) {
            throw new IllegalStateException(
                    "javac failed with exit code " + exit
            );
        }

        Path versionDir = repository.resolve(
                "com/example/internal/greeting-api/1.0.0"
        );
        Files.createDirectories(versionDir);

        Path jar = versionDir.resolve(
                "greeting-api-1.0.0.jar"
        );
        Path bytecode = classes.resolve(
                "com/example/internal/Greeting.class"
        );

        try (JarOutputStream out = new JarOutputStream(
                Files.newOutputStream(jar)
        )) {
            JarEntry entry = new JarEntry(
                    "com/example/internal/Greeting.class"
            );
            entry.setTime(0L);
            out.putNextEntry(entry);
            Files.copy(bytecode, out);
            out.closeEntry();
        }

        String pom = """
                <?xml version="1.0" encoding="UTF-8"?>
                <project xmlns="http://maven.apache.org/POM/4.0.0">
                  <modelVersion>4.0.0</modelVersion>
                  <groupId>com.example.internal</groupId>
                  <artifactId>greeting-api</artifactId>
                  <version>1.0.0</version>
                  <packaging>jar</packaging>
                </project>
                """;

        Files.writeString(
                versionDir.resolve("greeting-api-1.0.0.pom"),
                pom,
                StandardCharsets.UTF_8
        );
    }

    public static void main(String[] args) throws Exception {
        seed(Path.of("repos/trusted-internal"),
                "TRUSTED_INTERNAL");
        seed(Path.of("repos/public-simulated"),
                "SHADOW_PUBLIC");
        System.out.println("seed=complete");
    }
}
~~~

**Java review:**
- **ToolProvider.getSystemJavaCompiler()** requires a JDK, not just a JRE.
- The compiler uses **--release 17**, compiling the exact class in the same package.
- Both JARs have **the same class name and public API**, while `origin` returns two different markers.
- **JarOutputStream** creates the entry `com/example/internal/Greeting.class`.
- The **POM** has complete `modelVersion`/`groupId`/`artifactId`/`version`/`packaging`.
- Artifacts follow the exact Maven layout: dotted group converted to path slashes, artifact/version, and matching JAR/POM names.
- **No malicious code**: the class only returns a constant `String`. This tool is for a local lab, not publishing to a remote repo.
- Temporary compilation dirs are created via the JDK temporary-directory API. Production code might add cleanup; in this small lab they do not affect the output.

### 7.6. Compile and Seed with javac/java (Linux/macOS)

From the `repository-defense-lab` root:

~~~bash
mkdir -p tools/classes

javac --release 17 -encoding UTF-8 \
    -d tools/classes \
    tools/SeedRepositories.java

java -cp tools/classes SeedRepositories
~~~

**Exact stdout of `SeedRepositories.main`:**

~~~text
seed=complete
~~~

The contents of both local Maven repositories are created once the command completes.

### 7.7. Compile and Seed on Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force tools\classes | Out-Null
javac --release 17 -encoding UTF-8 -d tools\classes tools\SeedRepositories.java
java -cp tools\classes SeedRepositories
~~~

**Exact stdout:**

~~~text
seed=complete
~~~

The JAR and POM files in both repositories share the same GAV while having different class contents, created completely offline.

### 7.8. Testing Unsafe Mode — Demonstrating Repository Shadowing

Run on Linux/macOS:

~~~bash
./gradlew \
    --gradle-user-home .gradle-home-unsafe \
    -PrepoMode=unsafe \
    :consumer:run \
    --rerun-tasks --no-build-cache --quiet
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --gradle-user-home .gradle-home-unsafe -PrepoMode=unsafe :consumer:run --rerun-tasks --no-build-cache --quiet
~~~

**Stdout printed by Java `Main.main`:**

~~~text
SHADOW_PUBLIC
~~~

In unsafe mode, `public-simulated` comes first and has a POM/JAR at the exact GAV, so Gradle resolves the module from that repository in the fresh environment. This is an **observable routing failure**, not an exploit.

**Flag explanations:**
- **--gradle-user-home .gradle-home-unsafe** creates a dedicated dependency cache for the experiment; avoids a cache already pinned to another source.
- **--rerun-tasks** forces task execution rather than relying on an up-to-date outcome.
- **--no-build-cache** disables the task output cache for the experiment.
- **--quiet** reduces logs, while Java application stdout still appears.
- If the Wrapper has not yet downloaded the distribution into this Gradle User Home, the first run may download the Gradle distribution from the Wrapper source; this is not querying external Maven for the lab artifact.

**Why is the result different even though the version is still 1.0.0?** Because the repository policy allowed **another source to serve the same GAV** and the shadow source appeared first.

### 7.9. Testing Safe Mode — Blocking Confusion with exclusiveContent

Linux/macOS:

~~~bash
./gradlew \
    --gradle-user-home .gradle-home-safe \
    -PrepoMode=safe \
    :consumer:run \
    --rerun-tasks --no-build-cache --quiet
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --gradle-user-home .gradle-home-safe -PrepoMode=safe :consumer:run --rerun-tasks --no-build-cache --quiet
~~~

**Stdout printed by Java `Main.main`:**

~~~text
TRUSTED_INTERNAL
~~~

Gradle is only permitted to fetch `com.example.internal` from `TrustedInternal` under the safe policy. `public-simulated` has the same GAV **but is excluded from candidates by the filter and exclusivity**.

**Important:** The two experiments use separate Gradle User Homes to make source selection clear. Reusing one cache and switching policies can be affected by repository stickiness and previously resolved entries; therefore, do not treat an old log as evidence that a new configuration failed.

### 7.10. Inspecting the Generated Artifacts

Linux/macOS:

~~~bash
jar --list --file \
  repos/trusted-internal/com/example/internal/greeting-api/1.0.0/greeting-api-1.0.0.jar

jar --list --file \
  repos/public-simulated/com/example/internal/greeting-api/1.0.0/greeting-api-1.0.0.jar
~~~

Windows PowerShell:

~~~powershell
jar --list --file repos\trusted-internal\com\example\internal\greeting-api\1.0.0\greeting-api-1.0.0.jar
jar --list --file repos\public-simulated\com\example\internal\greeting-api\1.0.0\greeting-api-1.0.0.jar
~~~

Both must contain the entry:

~~~text
com/example/internal/Greeting.class
~~~

Listing JAR entries alone does not distinguish method bodies. Use execution stdout or inspect the JAR/Class hashes to prove the bytes differ.

### 7.11. Negative Test: Private Repository Missing the Artifact

In safe mode, if `TrustedInternal` does not have **com.example.internal:greeting-api:1.0.0**:
- Even though `public-simulated` has that artifact, Gradle **must not fall back**.
- Dependency resolution must fail with module not found / no matching source.
- That is the correct outcome of a fail-closed policy.

You can run this test **in a separate copy of the lab** by renaming the version directory under `TrustedInternal` and using a fresh Gradle User Home for safe mode. Afterward, restore the directory and do not commit that deletion to a real repo. Never wipe a user's `~/.gradle` and never disable content filters just to force CI green.

### 7.12. Negative Test: Blocking a `repositories` Block in `consumer`

Temporarily add to **consumer/build.gradle**:

~~~groovy
repositories {
    mavenCentral()
}
~~~

When running any task requiring configuration, Gradle must fail due to **RepositoriesMode.FAIL_ON_PROJECT_REPOS**. This is an isolated check; do not leave this block in the main lab.

**Test summary:**
- Unsafe mode: shadow artifact selected → **SHADOW_PUBLIC**.
- Safe mode: trusted artifact selected → **TRUSTED_INTERNAL**.
- Safe + missing trusted artifact: **resolution fails**, no fallback.
- Safe + `consumer` repositories injection: **configuration fails**.

These four outcomes verify both **repository ownership** and **policy enforcement**.

## 8. Analyzing Common Mistakes When Using Content Filters

### 8.1. Only Including the Group on the Private Repo

~~~groovy
repositories {
    maven {
        url = uri('https://internal.example.invalid/maven')
        content {
            includeGroup('com.acme.internal')
        }
    }
    mavenCentral()
}
~~~

**Problem:** Maven Central is still not prohibited from serving `com.acme.internal`. When the private repo lacks an artifact, the public one can be queried.

**Fix:** `exclusiveContent` or exclude that group on **every** public repo in the same resolution scope.

### 8.2. Using `excludeGroup` on One Public Repo, Then Adding Another Public Repo

~~~groovy
repositories {
    mavenCentral {
        content {
            excludeGroup('com.acme.internal')
        }
    }

    maven {
        url = uri('https://mirror.example.invalid/public')
    }
}
~~~

**Problem:** The unfiltered mirror can still supply the internal GAV. Every source must belong to a clear policy. `exclusiveContent` automatically applies exclusions when new repos are added to the same handler.

### 8.3. Overly Broad Regex

~~~groovy
content {
    includeGroupByRegex('com\\..*')
}
~~~

This regex allows far too many packages from different organizations/publishers. When defining ownership, use exact groups or regexes reflecting only the namespaces you control.

### 8.4. Overly Narrow Regex

~~~groovy
content {
    includeGroup('com.acme.internal')
}
~~~

This does not include **com.acme.internal.auth**, because a Maven group is an exact string. If child groups exist, add each group or use a properly anchored regex.

### 8.5. Treating Group Names as Maven Directory Paths

Gradle matches the **group** in the GAV, such as `com.acme.internal`, not the filesystem path `com/acme/internal`. Paths are only how Maven repositories store artifacts. Do not write `includeGroup('com/acme/internal')`.

### 8.6. Filtering the Source While Forgetting Transitive Modules

An internal POM may reference `org.slf4j`, Jackson, Guava, or a platform BOM. Those need corresponding authorized repositories; do not route all transitive dependencies exclusively to a private repo if that source does not proxy public dependencies.

### 8.7. Ignoring POM/Gradle Metadata

An artifact is not just a JAR. POMs, parent POMs, BOMs, and Gradle Module Metadata can carry dependency constraints/transitive edges. If metadata arrives from the wrong source, the build graph can be affected before any class is loaded.

Therefore, **repository source and metadata integrity** also belong to supply-chain policy.

### 8.8. Using `mavenLocal()` Indiscriminately

~~~groovy
repositories {
    mavenLocal()
    mavenCentral()
}
~~~

Maven Local can hold artifacts published by an earlier local build/dev install, with the same GAV/version but different bytes. It is a local filesystem cache/repository, **not a trusted corporate release registry**.

In CI/releases:
- Avoid adding `mavenLocal()` by default without a clear reason.
- Do not use `mavenLocal()` to bypass strict repository policies.
- If local publishing needs testing, use a dedicated environment/test source and never treat it as production provenance.
- Be mindful of repository stickiness when JAR/POM files are missing or wrong.

## 9. PluginManagement: Plugin Markers Can Also Resolve from the Wrong Source

The Plugins DSL uses a plugin ID and version:

~~~groovy
plugins {
    id 'com.acme.build.quality' version '1.2.0'
}
~~~

Gradle typically resolves a plugin marker module based on the plugin ID and then resolves the implementation module/transitives. This is a **different resolution domain** from an application's `dependencies { implementation ... }`.

Production settings may have a dedicated plugin policy:

~~~groovy
pluginManagement {
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    url = uri(
                        'https://plugins.example.invalid/internal'
                    )
                }
            }
            filter {
                includeGroupByRegex(
                    'com\\.acme\\.build(\\..+)?'
                )
            }
        }
        gradlePluginPortal()
    }
}
~~~

**This is an architectural snippet, not a lab with a real server.** The `.invalid` domain is not a live endpoint. In real usage:
- Check the **plugin marker group** (usually related to the plugin ID).
- Check the **implementation module group**, which may **differ** from the marker group.
- Map all genuinely internal groups to allowed sources.
- Do not leave internal implementation modules exposed to public repositories just because the marker was filtered.
- Audit transitive plugin dependencies and compatible repositories.
- Note the `exclusiveContent` caveat with legacy **`buildscript.repositories`** in Section 6.3.
- When using Gradle core plugins like `java`/`application`, markers do not need to be downloaded from the Plugin Portal.

**`FAIL_ON_PROJECT_REPOS` does not replace `pluginManagement` repository policy.**

## 10. Legacy Buildscript and Included Builds

### 10.1. `buildscript` Repositories

Legacy plugin application:

~~~groovy
buildscript {
    repositories {
        maven {
            url = uri(
                'https://build-tools.example.invalid/repository'
            )
        }
    }

    dependencies {
        classpath 'com.acme.build:legacy-plugin:1.2.0'
    }
}
~~~

This is an illustrative example without a real plugin endpoint. Buildscript classpath resolution should not be assumed protected just because project `dependencyResolutionManagement` has `exclusiveContent` for a namespace.

**What to do:** while legacy classpaths remain:
- Inventory plugin artifacts and sources.
- Migrate to the `plugins` DSL or convention plugins where appropriate.
- Govern `buildscript.repositories` and dependencies in their proper scope.
- Test compatibility with `pluginManagement` `exclusiveContent`.
- Never add a public fallback for internal plugins.

### 10.2. Included Builds and `build-logic`

An included build such as **`build-logic`** has its own settings/build scripts. It can resolve dependencies/plugins independently where the root project policy does not apply identically.

Be sure to:
- Maintain standard repository policies for **each `settings.gradle`** if included builds are autonomous.
- Align ownership mappings via appropriate conventions/policies, without assuming one settings block automatically propagates to every included build.
- Test plugin markers, `build-logic` dependencies, and root application dependencies.
- Avoid reading credentials from hardcoded text in shared build logic.

### 10.3. Publishing Repositories Differ from Resolution Repositories

Pattern:

~~~groovy
publishing {
    repositories {
        maven {
            url = uri(
                'https://publish.example.invalid/internal'
            )
        }
    }
}
~~~

This is an **upload destination**; it does not help consumers resolve from the right place. An organization must have both:
- Publish path ACLs/checksums/signatures.
- Consumer repository routing/exclusivity.
- Artifact version policy.
- Audit/review/rollback procedures.

Do not confuse **`maven-publish`** with `dependencyResolutionManagement`.

## 11. Credential Management, HTTPS, and Repository Permissions

A production configuration for a trusted Maven repository might look like:

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'InternalReleases'
                    url = uri(
                        'https://maven.example.invalid/releases'
                    )
                    credentials {
                        username = providers.gradleProperty(
                            'internalRepoUser'
                        ).get()
                        password = providers.gradleProperty(
                            'internalRepoPassword'
                        ).get()
                    }
                }
            }
            filter {
                includeGroupByRegex(
                    'com\\.acme\\.internal(\\..+)?'
                )
            }
        }

        mavenCentral()
    }
}
~~~

**Illustrative pattern:** replace the `.invalid` URL with the official server and provide properties via a CI secret manager or a developer's private Gradle User Home. If credentials are missing, `.get()` will **fail**, fitting a policy requiring an authenticated source. For repos supporting trusted read-only anonymous access, a clearly conditioned credentials block can be designed.

**Never commit passwords to the repo.** Never log secrets, never bypass certificate verification, and never enable `allowInsecureProtocol` as a temporary TLS workaround. Never put credentials in a public artifact report.

### 11.1. Least-Privilege Access

- **Developer builds:** read artifacts; cannot arbitrarily publish releases.
- **CI release job:** publish under a service identity scoped to namespace/repository/version policy.
- **Untrusted pull requests:** receive neither write credentials nor the ability to alter repo policy on a trusted pipeline.
- **Repository administrators:** review group ownership, retention, immutability, and access logs.
- **Artifact consumers:** granted read access only to the appropriate scope; do not use write-capable publish tokens.
- **Signers:** keep signing keys separate; never place them in public build logs/Gradle cache.

### 11.2. "Internal First" Requires Additional Conditions

Even when the private repo comes first:
- A missing artifact can fall back.
- Another public repo may exist in the plugin scope.
- A plugin can add a project repo without `FAIL_ON_PROJECT_REPOS`.
- Local repository caches may retain an old origin.
- Bad credentials/TLS errors must not be resolved via public fallback.

True defensive policy is **approved namespace ownership + enforced repo declaration + independent integrity validation**.

## 12. Defense in Depth: Locking, Verification, and Version Policy

### 12.1. Dependency Locking

Dependency locking fixes resolved versions for locked configurations, reducing the risk of dynamic version drift.

Example project declaration:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

When initializing/updating locks under a controlled workflow:

~~~bash
./gradlew dependencies --write-locks
~~~

**Note:** Lockfiles do not prove an artifact came from a trusted repository or has valid bytes. The same GAV/version can exist in two repos. Locking protects **version selection**, whereas `exclusiveContent` protects **source routing**.

In CI, do not arbitrarily delete lockfiles or auto-regenerate locks after every resolution error just to turn a build green.

### 12.2. Dependency Verification

Gradle supports **SHA-256 checksums** and **PGP signature verification**, via:

~~~text
gradle/verification-metadata.xml
~~~

Metadata can be bootstrapped with:

~~~bash
./gradlew --write-verification-metadata sha256,pgp
~~~

**Important warning:** Bootstrapping records hashes/signatures from **currently resolved artifacts**. If a shadow artifact was resolved before the policy was fixed, the metadata may record the checksum of the **wrong artifact**. You must review origins, PGP keys, and hashes from independent sources; never treat an auto-generated file as proof of trust.

Verification can detect altered byte contents at the same coordinates once trusted checksums are established, but it does not determine ownership routing in place of `exclusiveContent`.

### 12.3. Division of Responsibilities

| Tool | What It Protects | What It Does Not Protect Alone |
|---|---|---|
| **exclusiveContent/content filters** | Which repository may serve a group/module | Whether artifact bytes/signatures are trustworthy |
| **Dependency locking** | Pinned resolved versions | Repository origin or integrity of the same GAV |
| **Dependency verification** | Checksums/signatures against reviewed trust metadata | Namespace owner selection and CVEs |
| **Vulnerability scanning** | Known public vulnerabilities in libraries | Whether the GAV came from the right producer |
| **HTTPS + credentials + ACL** | Transport channel, authentication, and permissions | Whether an artifact published by a trusted account is legitimate |
| **Fixed versions + review** | Reduces unexpected dynamic/version selection | Shadowing of the same fixed GAV if source policy is wrong |

**There is no single magic switch.** These tools complement one another.

### 12.4. Dynamic Versions and Changing Modules

Avoid high-risk runtime dependencies by preferring:

~~~groovy
dependencies {
    // Prefer reviewed versions:
    implementation 'com.acme.internal:auth-client:2.4.0'
}
~~~

over:

~~~groovy
dependencies {
    // Anti-pattern for supply-chain critical dependencies:
    implementation 'com.acme.internal:auth-client:2.+'
}
~~~

Dynamic selectors can widen candidate versions across repositories; snapshots/changing modules have bytes that vary over time. Version locking + repository policy + verification must be evaluated together.

## 13. A Clean and Clear Production Repository Policy

Suppose an organization has:
- **com.acme.internal** and subgroups owned by a private registry.
- Public libraries from Maven Central.
- Organizational Gradle plugins under a dedicated plugin namespace.

**settings.gradle** in the main build:

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

pluginManagement {
    repositories {
        // Must classify plugin marker/implementation to the proper groups.
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = 'InternalReleases'
                    url = uri(
                        'https://maven.example.invalid/releases'
                    )
                }
            }
            filter {
                includeGroupByRegex(
                    'com\\.acme\\.internal(\\..+)?'
                )
            }
        }

        mavenCentral()
    }
}

rootProject.name = 'secure-multi-module'
include 'app'
~~~

**This is an architectural example and cannot run without an internal Maven server.** In particular, `pluginManagement` above only configures the Gradle Plugin Portal; if the organization has **internal plugins**, add approved plugin repositories/filters directly in `pluginManagement` as in Section 9—do not assume this snippet protects internal plugins.

Do not add **`mavenLocal()`** or an unreviewed "public fallback mirror." Do not let child projects add repositories on their own.

### 13.1. Ownership Audit Table

Maintain a concise table for the repository policy:

| Namespace | Owner | Authorized Source | Enforcement Mechanism |
|---|---|---|---|
| `com.acme.internal.*` | Internal platform team | Corporate releases registry | `exclusiveContent` |
| `com.acme.build.*` | Build platform team | Internal plugin registry | `pluginManagement` exclusive/filter |
| `org.slf4j.*` | Public upstream | Maven Central/trusted mirror | Public policy; can allowlist if required |
| `org.junit.*` | Public upstream | Maven Central/trusted mirror | Public policy |
| Unknown private group | Unidentified | **No automatic fallback** | Full audit and fail closed |

In environments allowing only an internal proxy, **all** public dependencies can go through **a single vetted repository manager**, while still separating namespace ownership via routing/permissions at the proxy and Gradle if policy requires.

### 13.2. CI Contract Tests

A production pipeline should:
1. Run with a clean Gradle User Home to test source policy.
2. Use a fixture with a duplicate harmless GAV in simulated trusted/public repos.
3. Assert safe mode does not select the public copy.
4. Assert missing trusted artifact → resolution failure, no fallback.
5. Assert project repository injection → configuration failure.
6. Test that internal-group plugin markers do not fall back to the Plugin Portal.
7. Test that transitive public modules still resolve from an allowed public source.
8. Test that dependency verification still PASSES with approved artifacts.
9. Test that included builds/`build-logic` have equivalent policies.
10. Report Gradle Wrapper/version, selected graph, cache state, and verified artifacts.

**Never build tests by publishing a fake GAV to real Maven Central.** Use isolated local fixture Maven directories/servers.

## 14. Inspecting Sources and Diagnosing Dependency Resolution

Useful Gradle commands:

~~~bash
./gradlew :consumer:dependencies \
    --configuration runtimeClasspath --console=plain

./gradlew :consumer:dependencyInsight \
    --dependency greeting-api \
    --configuration runtimeClasspath \
    --console=plain

./gradlew :consumer:run --info --console=plain

./gradlew :consumer:run --refresh-dependencies \
    --info --console=plain
~~~

**Limitations:**
- **`dependencies`** displays the graph, resolved versions, and dependency relationships; it is not a complete provenance certificate of repository origin.
- **`dependencyInsight`** shows why a version/variant was chosen; it does not replace inspecting JAR bytes/sources.
- **`--info`** can provide useful logs on repository fetches/caches, but log formats vary by Gradle version and cache hits may make no network queries.
- **`--refresh-dependencies`** refreshes the resolution cache; it does not bypass content filters or replace dependency verification.
- **`--offline`** can succeed using an old cached artifact; offline success **does not prove a new repository policy was enforced with a fresh lookup**.

### 14.1. Determining Which Actual Artifact Was Used

In the lab:
- The two JARs have an **`origin()`** method returning different markers.
- Run the application and check stdout.
- Use two isolated Gradle User Homes to keep repository stickiness from masking source selection.
- Compare JAR SHA-256 hashes in the repositories to prove the bytes differ.
- Run the negative missing-trusted-artifact test to verify **no fallback**.

In production:
- Use checksum/signature verification and approved provenance.
- Inspect repository access logs when in doubt.
- Retain dependency graphs/lockfiles/build scans per policy.
- Do not just check whether a coordinate exists under `~/.gradle`.

### 14.2. Protecting Against a "Previously Poisoned Repo"

If a build ever resolved a GAV from the wrong repo:
1. Temporarily isolate the suspected CI agent/Gradle User Home.
2. Verify repository policies are enforced in the right scopes.
3. Verify checksums/signatures from an independent source.
4. Test in a clean environment against trusted sources.
5. If signs of compromise exist, report an incident to security/repository owners.
6. Never generate a SHA-256 allowlist from a suspect artifact.
7. Review tokens/ACLs and whether caches or downstream binaries were affected.

A "rebuild succeeded" result does not by itself prove a binary is unaffected.

## 15. Common Troubleshooting

### Error 1 — `includeGroup` Only on the Private Repo, Yet the Wrong GAV Is Still Fetched

**Cause:** `includeGroup` only restricts the private repo; the public repo can still provide the same group.

**Fix:** `exclusiveContent` for the private namespace or matching excludes on every public repo.

### Error 2 — Internal Repo Listed First, Yet a Public Shadow Artifact Is Still Chosen

**Cause:** The internal repo lacked the expected metadata/version, or another source was chosen due to order, cache/metadata, or dynamic resolution.

**Fix:** Check routing, fixed versions, and repository origin; do not rely on order. Use `exclusiveContent` and a negative missing-module test.

### Error 3 — Internal Artifact Is Missing So Gradle Reports Module Not Found

**Cause:** The exclusive policy is working properly, but the trusted repo has not published that module/version.

**Fix:** Fix publication/mirroring/credentials in the trusted repo. **Do not** temporarily enable public fallback for an internal namespace.

### Error 4 — A Transitive Public Module Fails to Resolve

**Cause:** A filter accidentally blocked a public group or only an internal repo exists without a trusted public mirror.

**Fix:** Route transitive public namespaces to an approved public/proxy source; do not expose private groups to public repos.

### Error 5 — `FAIL_ON_PROJECT_REPOS` Breaks a Third-Party Plugin

**Cause:** The plugin declares a project repository itself.

**Fix:** Migrate/upgrade the plugin, move the repo into the settings policy, or fix the plugin; do not disable enforcement without review.

### Error 6 — `PREFER_SETTINGS` Is Enabled, Yet Repo Injection Warnings Remain

**Cause:** A project/plugin declares a repo; Gradle warns and prefers settings.

**Fix:** Clean up declarations so you can move to `FAIL_ON_PROJECT_REPOS`; do not treat warnings as harmless forever.

### Error 7 — Plugin Fails to Resolve Although Application Dependencies Work Normally

**Cause:** `pluginManagement.repositories` is a separate scope requiring appropriate plugin marker/implementation sources.

**Fix:** Check the plugin ID/version/marker GAV/group and exclusive filters in the plugin scope.

### Error 8 — `pluginManagement` `exclusiveContent` Breaks Legacy `buildscript.repositories`

**Cause:** Caveat documented by Gradle docs: an exclusive filter in `pluginManagement` can render subsequent `buildscript` repository additions invalid.

**Fix:** Centralize repositories and migrate legacy plugins, or design non-exclusive content filtering where mandatory; evaluate security trade-offs.

### Error 9 — An Included Build Still Queries Public Registries for an Internal GAV

**Cause:** Included builds have their own settings/repositories; the main settings policy does not automatically cover every scope.

**Fix:** Audit each build and apply equivalent or vetted enterprise policies.

### Error 10 — Changed Repositories Yet Still Seeing the Old Artifact Origin

**Cause:** Dependency metadata caching and repository stickiness.

**Fix:** Test in a clean Gradle User Home; use `--refresh-dependencies` deliberately instead of blindly deleting machine-wide caches.

### Error 11 — `mavenLocal()` Causes Different Results Between CI and a Personal Machine

**Cause:** Maven Local holds artifacts from previous local publishes with bytes/metadata differing from official sources.

**Fix:** Do not include `mavenLocal()` in production resolution policies without clear justification; isolate local publishing labs.

### Error 12 — Dependency Locking Passes Yet Artifact Bytes Are Still Wrong

**Cause:** Locks only pin resolved versions; they do not verify that the GAV came from a trusted source.

**Fix:** Exclusive source + reviewed SHA-256/PGP verification.

### Error 13 — Dependency Verification Mismatch

**Cause:** Actual artifact does not match trusted checksum due to different repository metadata, tampering, proxy rewrite, or local cache corruption.

**Fix:** Investigate the source, verify independently, and never update the checksum from a suspect artifact just to "fix" the error.

### Error 14 — `--write-verification-metadata` Makes the Build Pass After a Shadow Artifact Was Resolved

**Cause:** Bootstrapping records checksums of currently resolved dependencies, including copies from the wrong source.

**Fix:** Stop, check artifact sources and signers, review generated metadata against independent sources before committing.

### Error 15 — `excludeGroupByRegex` Accidentally Blocks a Public Library

**Cause:** Overly broad/unanchored regex or mistaken namespace ownership.

**Fix:** Use exact `includeGroup` where possible; for regexes, review with unit-like tests for accepted/rejected groups.

### Error 16 — Internal Group Has Subgroups, Yet `includeGroup` Only Matches the Parent Group

**Cause:** Maven groups are strings with no implicit hierarchy.

**Fix:** Add each group or use `includeGroupByRegex` explicitly expressing subgroups.

### Error 17 — Offline Build Passes So the Team Thinks the Policy Is Safe

**Cause:** Cached artifacts already exist; offline resolution does not perform a fresh network lookup.

**Fix:** Run clean acceptance tests with isolated caches/fixture repos and test missing private artifacts.

### Error 18 — HTTP Repository Works While Downgrading Build Security

**Cause:** Accepting insecure protocols or skipping TLS verification when encountering configuration errors.

**Fix:** Use HTTPS/valid certificates and fix the CA/proxy/cert chain per policy; never accept insecure transport for critical dependencies.

### Error 19 — Plugin Implementation Group Lies Outside the Marker Regex

**Cause:** A Gradle plugin marker and its implementation artifact can live under different GAV groups.

**Fix:** Inventory and filter **both marker and implementation/transitives** according to ownership.

### Error 20 — A New Repository Is Added to Settings and Internal Sources Leak

**Cause:** Policy only excluded an old public repo; the new source was unfiltered.

**Fix:** Use `exclusiveContent` for internal groups; test namespace querying whenever adding a repository.

### Error 21 — A Release Artifact Is Overwritten at the Same GAV/Version

**Cause:** The internal registry allows overwriting immutable releases or credential misuse occurred.

**Fix:** Enforce immutability and publish ACLs on the server; use verification and incident response on mismatch.

### Error 22 — Dynamic Version `2.+` Unexpectedly Selects Another Release

**Cause:** Dynamic selectors can see new version metadata, affecting the resolution graph/behavior.

**Fix:** Pin approved versions and use dependency locking; keep internal namespaces off public sources.

### Error 23 — CI Reports a "Green Build" While Using an Artifact from the Wrong Scope

**Cause:** Tests did not differentiate behavior by source, plugin scope, or caches hid the change.

**Fix:** Add policy acceptance tests, negative fallback tests, verification metadata, and provenance reporting.

### Error 24 — Repository Policy Controls Resolution but Not Publishing

**Cause:** `publishing.repositories` is independent and the server has separate write permissions.

**Fix:** Enforce publishing ACLs/signing/immutability and review upload destinations separately.

### Error 25 — Dependency Confusion Test Does Not Reproduce When Toggling Unsafe/Safe Consecutively

**Cause:** Gradle cache/repository stickiness or task output caching retains prior state.

**Fix:** Use separate isolated Gradle User Homes and `--rerun-tasks --no-build-cache` in the lab while keeping seed artifacts identical.

## 16. Checklist Before Taking Policy to Production

1. Have you **inventoried** all internal group/module namespaces?
2. Does every namespace have a documented **owner** and trusted source?
3. Have you distinguished exact groups from subgroups requiring regex?
4. Are project repositories centralized in `settings.gradle`?
5. Is `repositoriesMode` set to `FAIL_ON_PROJECT_REPOS` where compatible?
6. Have you audited projects/plugins that inject repositories?
7. Do internal groups use `exclusiveContent` or comprehensive exclusions?
8. Is there a test ensuring a missing private artifact fails without public fallback?
9. Are public repos prevented from receiving queries for internal coordinates?
10. Do transitive public dependencies still resolve from the right sources?
11. Are both plugin marker and implementation groups mapped?
12. Does `pluginManagement` repositories have an independent policy?
13. Have legacy `buildscript` repositories been inventoried?
14. Have included builds/`build-logic` been evaluated separately?
15. Is `mavenLocal` excluded from CI/releases unless strictly justified?
16. Are you avoiding treating repository precedence as the sole barrier?
17. Are HTTPS/certificates/hostnames verified?
18. Are credentials kept out of repos and logs?
19. Do publish identities and read identities follow least privilege?
20. Does the registry enforce release immutability and audit logs?
21. Are fixed versions/locking used for critical dependencies?
22. Is SHA-256/PGP dependency verification metadata reviewed?
23. Does verification bootstrapping avoid trusting bytes from an unverified source?
24. Are vulnerability scanning and license policies run separately?
25. Do tests verifying sources run in an isolated cache environment?
26. Is there a negative test blocking project repository injection?
27. Is there a negative test for plugin source shadowing?
28. Is there a runbook for handling dependency verification mismatches?
29. Are baseline repo/Gradle Wrapper versions and logs preserved for incidents?
30. Is every settings/repository policy change gated by code review/CI before merge?

## 17. Exercises

**Exercise 1.** When does dependency confusion happen even when `group:artifact:version` is identical?

**Exercise 2.** Why is placing a private repository before Maven Central not safe enough?

**Exercise 3.** Does `content { includeGroup('com.acme.internal') }` on a private repo automatically forbid Maven Central from serving that same group?

**Exercise 4.** How does `exclusiveContent` help differently from an ordinary content filter?

**Exercise 5.** In the lab's safe mode, `public-simulated` has the same GAV; what must `Main.main` print?

**Exercise 6.** In the lab's unsafe mode, `public-simulated` comes first with POM/JAR; what does `Main.main` print?

**Exercise 7.** `TrustedInternal` lacks the artifact while `public-simulated` has it; should safe mode fail or fall back?

**Exercise 8.** If `project/build.gradle` declares `repositories` under `FAIL_ON_PROJECT_REPOS`, what is the outcome?

**Exercise 9.** Compare `PREFER_PROJECT`, `PREFER_SETTINGS`, and `FAIL_ON_PROJECT_REPOS`.

**Exercise 10.** Does `includeGroup('com.acme.internal')` automatically include `com.acme.internal.auth`?

**Exercise 11.** If only the `auth-client` module is allowed from a test repo, which filter should be used?

**Exercise 12.** Why does a private repo holding only internal JARs still need a public repo/proxy for transitive `org.slf4j`?

**Exercise 13.** Does dependency locking guarantee that JAR bytes/origin for a GAV are trustworthy?

**Exercise 14.** Does dependency verification automatically block public repo queries for internal groups?

**Exercise 15.** Why is running `--write-verification-metadata` on a machine that already resolved a shadow artifact dangerous?

**Exercise 16.** A dependency has a CVE while its checksum/signature is valid: does verification detect the CVE?

**Exercise 17.** Why does `pluginManagement` need its own repository policy?

**Exercise 18.** Should you assume `buildSrc`/included builds automatically inherit all main build repositories?

**Exercise 19.** Why can `mavenLocal` cause two developers on the same checkout to get different results?

**Exercise 20.** What is repository stickiness, and how should source selection be verified?

**Exercise 21.** Why can an overly broad group include regex create risk?

**Exercise 22.** When an HTTPS private repo hits a cert error, should you enable `allowInsecureProtocol`?

**Exercise 23.** Why must publish credentials be separated from consumer read credentials?

**Exercise 24.** If policy allows public fallback when the internal repo is temporarily down, what is the risk?

**Exercise 25.** Name at least four CI acceptance tests for repository policy.

**Exercise 26.** On an artifact verification mismatch, what is the first thing NOT to do?

### Suggested Answers

1. When the build receives metadata/artifacts at the same coordinates from an unauthorized source.
2. When the internal module is missing or lookup order/cache differs, public repos can still be queried.
3. **No.** That filter applies only to the private repo.
4. **`exclusiveContent`** also automatically excludes the reserved namespace from other repositories in the same scope.
5. **TRUSTED_INTERNAL**.
6. **SHADOW_PUBLIC**.
7. **Fail closed**; do not fetch the public copy.
8. A configuration error due to repository injection.
9. `PREFER_PROJECT` favors project repos; `PREFER_SETTINGS` favors settings and warns; `FAIL_ON_PROJECT_REPOS` rejects project repos.
10. **No.** `includeGroup` matches the exact group string.
11. **`includeModule('com.acme.internal','auth-client')`**.
12. Transitive dependencies have different groups and must come from an approved source.
13. **No.** Locking pins versions; it does not prove artifact origin or bytes.
14. **No.** Verification checks integrity/provenance against metadata; it does not perform namespace routing.
15. It can accidentally allowlist the checksum of the wrong artifact.
16. **No.** Dedicated vulnerability scanning is needed.
17. Plugin marker/implementation resolution is separate from project dependencies.
18. **No.** Audit the settings/repositories of each scope/build.
19. Maven Local holds local publishes with bytes/metadata different from the official registry.
20. Gradle remembers the source of resolved artifacts; test using a clean or separate Gradle User Home.
21. It grants unwanted sources the right to supply groups outside your ownership.
22. **No.** Fix the certificate/TLS and authentication.
23. Least privilege; consumers do not need permission to publish artifacts.
24. When the trusted repo is down, a public repo can shadow the GAV, causing confusion.
25. Shadow GAV safe test, private missing fail test, project injection fail, plugin marker routing, transitive public resolution, included build audit.
26. Do not regenerate or update the hash from the suspect artifact to force a PASS.

## 18. Official Documentation

- [Gradle User Manual — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): dependency confusion, name leakage, central repository policy, and content filters.
- [Gradle User Manual — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html): include/exclude groups/modules, `exclusiveContent`, and `pluginManagement` caveat.
- [Gradle User Manual — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `repositoriesMode` `PREFER_PROJECT`/`PREFER_SETTINGS`/`FAIL_ON_PROJECT_REPOS`.
- [Gradle User Manual — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html): Maven, Ivy, local/custom repositories.
- [Gradle User Manual — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_adv.html): search order and metadata/artifact sourcing.
- [Gradle User Manual — Dependency Graph Resolution](https://docs.gradle.org/current/userguide/dependency_graph_resolution.html): fixed/dynamic version metadata lookup.
- [Gradle User Manual — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): repository stickiness, source metadata cache, and `--refresh-dependencies`.
- [Gradle User Manual — Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html): SHA-256/PGP verification, bootstrap limitations, and trust review.
- [Gradle User Manual — Locking Dependency Versions](https://docs.gradle.org/current/userguide/dependency_locking.html): version locking and lockfile workflows.
- [Gradle User Manual — Declaring Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): `pluginManagement` and plugin resolution scopes.
- [Gradle User Manual — Maven Repositories](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): repository declaration, Maven/local/artifact formats.
- [Gradle API — RepositoryContentDescriptor](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/repositories/RepositoryContentDescriptor.html): `includeGroup`/`excludeGroup`/`includeModule` filters.
- [Gradle API — InclusiveRepositoryContentDescriptor](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/repositories/InclusiveRepositoryContentDescriptor.html): exclusive content group/module patterns.
- [Gradle API — RepositoriesMode](https://docs.gradle.org/current/javadoc/org/gradle/api/initialization/resolve/RepositoriesMode.html): enforcement modes.

**Remember:** **Repository order alone is not enough to prevent dependency confusion.** `content.includeGroup` only restricts one repo, whereas **`exclusiveContent`** expresses ownership and excludes the internal group from other repos in the same resolution scope. Place project repositories in **`dependencyResolutionManagement`** with **`FAIL_ON_PROJECT_REPOS`**, and audit **`pluginManagement`**, legacy `buildscript`, and included builds separately. When a trusted artifact is missing, **fail closed**; do not fall back to public. Combine version locking, reviewed checksum/PGP verification, HTTPS, minimal credentials, and CI acceptance tests. A secure build is one that uses **the right module, from the right source, with the right bytes**, not merely a build that completes.
