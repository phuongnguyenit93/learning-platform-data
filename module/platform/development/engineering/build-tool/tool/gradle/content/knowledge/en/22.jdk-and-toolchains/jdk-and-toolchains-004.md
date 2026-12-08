# Toolchain Resolvers and Conditions for Automatic JDK Downloads in Gradle

## 1. The Problem: Why Does Declaring Java 17 Not Guarantee Automatic JDK 17 Download?

A Java project may require Java 17 to compile, while a developer uses JDK 21 to launch Gradle and CI only has JDK 17 or 25. Without clear configuration, two machines can end up using different compilers, failing with `invalid source release`, missing an API, or running tests on an unintended JVM version.

Gradle **Java toolchains** let you declare requirements for the JDK/JRE used by **compiler, test, JavaExec, and Javadoc** tasks, cleanly decoupled from the JVM launching Gradle itself. However:

> **Declaring `java.toolchain.languageVersion = JavaLanguageVersion.of(17)` does not guarantee JDK 17 will be downloaded.** Gradle prefers an existing matching installation first. Only when no match exists locally and **all auto-provisioning conditions are satisfied** can it invoke a resolver to fetch a JDK from a configured download source.

This lesson sits in the **JDK and toolchains** section and focuses on **Toolchain Resolvers**, **toolchain download repositories**, and **conditions for automatic JDK downloads**, distinct from Maven dependency resolution. You will:

1. Distinguish the JVM running Gradle from the JDK selected as a task's toolchain.
2. Understand the `JavaToolchainSpec` model, local auto-detection, precedence, and auto-provisioning.
3. Configure the **Foojay resolver convention plugin** properly in `settings.gradle`.
4. Understand how resolvers are registered, configured via `toolchainManagement.jvm.javaRepositories`, and how the convention plugin differs from the base plugin.
5. Identify the **mandatory conditions** for a JDK download to happen, as well as cases where it will never download.
6. Run a **Gradle Groovy DSL + Java 17** project with concrete output, inspecting the chosen JDK via `javaToolchains` and common errors.
7. Analyze behavior when offline, network-blocked, requesting an unavailable vendor/VM, disabling auto-download, or using an incompatible Gradle Wrapper/JVM.
8. Design a CI policy controlling vendors, versions, JDK sources, caching, and security.

Examples are based on modern Gradle mechanics (especially Gradle 8/9). The Foojay plugin version in the examples is pinned at **1.0.0**, not `latest.release`; the Java version required to run Gradle and load plugin 1.0.0 is **Java 17 or higher**. Builds using older Gradle versions must verify compatibility requirements before copying.

## 2. Distinguish Three Java Concepts Before Reading Logs

| Concept | Decided by what? | Directly changed by `java.toolchain`? |
| --- | --- | --- |
| **JVM running Gradle client/Daemon** | `JAVA_HOME`, `PATH`, `org.gradle.java.home`, or Daemon JVM criteria. | **No.** A project toolchain does not change the JVM running Gradle itself. |
| **JDK/JRE used by a Gradle task** | `java { toolchain { ... } }` or task-specific requests via `javaToolchains.compilerFor/launcherFor/javadocToolFor`. | **Yes**, for toolchain-aware tasks/plugins. |
| **Language/API level of emitted bytecode** | `options.release`, or source/target compatibility settings. | **Not identical.** A compiler from JDK 21 can be asked to emit Java 17 bytecode/API using `--release 17`. |

Example:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

This snippet requests a Java **major 17** toolchain for the Java plugin. It does not require the user to set `JAVA_HOME` to 17, does not configure source/target for arbitrary custom plugins, and does not upgrade/downgrade the Gradle Daemon JVM. A supporting Gradle version can be started on JDK 21 and still compile/test Java 17 if a matching toolchain is chosen.

**Important:** a JDK 17 with the right major version but a **different vendor or patch version** can still be selected if you only constrain `languageVersion=17`. A toolchain specification is not a mechanism for pinning an exact checksum or minor/patch release of an entire JDK distribution.

### 2.1. `--release` Does Not Download a JDK

```groovy
tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

`options.release=17` tells the compiler to check Java 17 language features and APIs; it **does not select or download JDK 17**. If Gradle uses a compiler from a JDK too old to support `--release 17`, compilation fails. Conversely, when using JDK 21 to compile targeting 17, `--release` prevents calling APIs exclusive to Java 21.

When you need an actual Java 17 compiler, configure the **toolchain**. When you need to guarantee Java 17 API/bytecode targets regardless of the compiler, consider adding `options.release=17`. The two mechanisms complement each other; do not substitute one for the other.

### 2.2. `JAVA_HOME` Is Not a Toolchain Resolver

`JAVA_HOME` usually influences how the Wrapper script launches Gradle or how Gradle selects a Daemon when no other override exists. It is also one path Gradle auto-detection can inspect when scanning installations.

Even so, if a task requires Java 17 while `JAVA_HOME` points to JDK 21, Gradle can still pick a JDK 17 **elsewhere** or download a valid 17. Changing `JAVA_HOME` without checking `java.toolchain` may treat the wrong symptom or prevent the current Gradle version from starting.

## 3. How Does a Toolchain Specification Decide What “Matches”?

In `build.gradle` (Groovy DSL):

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        // vendor = JvmVendorSpec.ADOPTIUM
        // implementation = JvmImplementation.J9
        // nativeImageCapable = true
    }
}
```

The commented lines are **optional constraints to be chosen deliberately**; they are not necessarily compatible with one another or backed by an available distribution in your environment.

| Property | Meaning | Impact on auto-provisioning |
| --- | --- | --- |
| `languageVersion` | Major Java version: 17, 21, etc. | Core condition. Gradle searches for a release with this major version. |
| `vendor` | Requested distributor, e.g., `JvmVendorSpec.ADOPTIUM`. | Filters installations and download eligibility; not every resolver provides every vendor. |
| `implementation` | E.g., `JvmImplementation.J9` to pick OpenJ9/IBM J9. | Narrows choices; an archive may not exist for the OS/arch/vendor. |
| `nativeImageCapable` | Requests a JDK with GraalVM Native Image capability. | Selects only capable builds; may not exist on the current platform. |

**Validity rule:** per Gradle 8+, a toolchain specification is valid only when it is **completely empty**, or when `languageVersion` is set before adding other constraints. Specifying only vendor/implementation without the major Java version creates an invalid specification.

Example requesting **Adoptium JDK 17**:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
```

This is a **replacement configuration for `java.toolchain` in the lab**; do not add both blocks redundantly. If the machine has Oracle JDK 17 while `ADOPTIUM` is requested, the Oracle build **fails the vendor condition**; Gradle will need an Adoptium build or fail if none can be downloaded. Restricting vendors should only be done when the project genuinely needs it.

### 3.1. Matching Is Not “Newer Is Always Better”

When requesting Java 17, JDK 21 is not a valid upgrade substitute despite its higher number. Gradle requires **major version 17**. When multiple installations satisfy the request, Gradle applies **installation precedence** rather than always picking the highest patch version across all vendors.

Per Gradle documentation, among matching JDKs/JREs, Gradle prefers:

1. The installation currently running Gradle (if it matches).
2. A **JDK** over a **JRE**.
3. Gradle's defined vendor preference order.
4. Among remaining candidates, higher versions according to sorting rules.
5. Secondary attributes such as path for a deterministic selection order.

Hence, running `java -version` in a terminal is never enough to confirm which compiler `compileJava` uses. Use `./gradlew -q javaToolchains` and task logs.

### 3.2. JRE or JDK Toolchain?

To compile, `JavaCompile` needs **`javac`**, typically found in a **JDK**. `Test` and `JavaExec` primarily need a **`java` launcher**. Gradle can detect both JREs and JDKs, but auto-provisioning is documented as downloading a **JDK distribution**, rather than treating any JRE as sufficient for all compiler needs.

In CI environments, pre-install or permit downloading a **full JDK** if tasks will compile Java.

## 4. Selection Flow: Local First, Resolver Second

```text
JavaCompile/Test/JavaExec requests a toolchain
                |
                v
     Is JavaToolchainSpec valid?
           /           \
         No            Yes
          |             |
       BUILD FAIL        v
                 Scan installed JDK/JREs
                  (auto-detection,
                  paths, fromEnv,
                  Gradle User Home/jdks)
                         |
                  Match found?
                 /         \
               Yes          No
                |             |
            PICK LOCAL        v
                         Is auto-download enabled?
                           /             \
                         No              Yes
                          |               |
                        FAIL              v
                                Is a download repository
                                 & resolver configured?
                                    /             \
                                  No              Yes
                                   |               |
                                  FAIL             v
                                      Can resolver find a
                                      JDK matching spec+OS/arch?
                                         /          \
                                       No           Yes
                                        |            |
                                       FAIL          v
                                         Network/TLS/permissions,
                                          download & extract OK?
                                              /           \
                                            No            Yes
                                             |             |
                                            FAIL           v
                                                   JDK installed in
                                                   Gradle User Home
                                                       |
                                                       v
                                                 Task uses JDK
```

A resolver never intervenes when Gradle already has a matching local JDK on the machine. While a local installation satisfies the spec, Gradle **does not automatically download a newer patch** just because a repository has a more recent security release. Auto-provisioning is a **fallback mechanism for missing installations**, not an updater for installed JDKs.

### 4.1. Checklist of Conditions for Automatic JDK Downloads

| Condition | What happens if missing? |
| --- | --- |
| A valid toolchain request exists and a task actually resolves the tool. | Merely writing a `toolchain` block without running a task needing the JDK will not trigger a download. |
| No local installation satisfies the **entire spec**. | Gradle uses the existing JDK and skips downloading. |
| `org.gradle.java.installations.auto-download` is not set to `false`. | Gradle will not provision a new JDK. |
| At least one **toolchain download repository** is configured by a settings plugin. | Gradle has nowhere to ask for a JDK download URL even with `auto-download=true`. |
| The resolver finds a **GA JDK release** matching Java major, vendor, implementation, and OS/arch. | Without a compatible build, the resolver returns no match and the build fails. |
| The plugin/resolver is compatible with Gradle and the running JVM, and the plugin repo is reachable. | The build can fail **during settings plugin resolution** before JDK selection even starts. |
| Network access is available or the JDK archive/endpoint is reachable with valid TLS/credentials/proxy. | Downloading, extracting, or verifying the installation fails. |
| The machine/CI has write permission to Gradle User Home and is not running `--offline` without cached tools. | Cannot provision a new JDK missing from the cache. |

**Important default:** Gradle documentation states `org.gradle.java.installations.auto-download=true` is the default. **However, defaulting to true does not mean Gradle has a built-in download source.** Under the modern resolver plugin mechanism, you must **configure a download repository**, typically via a settings plugin. Many users miss this detail.

### 4.2. Not Every Java Version Can Be Auto-Downloaded

Gradle only auto-provisions **GA (general availability) JDK releases**; it does not download **early access** builds via this mechanism. Furthermore, even though Java 17/21 GA are common, the resolver must find a distribution supporting the specific **operating system, CPU architecture, vendor/implementation**, and release.

A non-GA Java major request, an impossible combination like `GraalVM + J9`, or a vendor without a Foojay mapping for that platform may yield no download. Do not blame the plugin when no valid distribution exists for the request.

## 5. What Is a Resolver, and How Does It Differ from a Maven Repository?

**`JavaToolchainResolver`** is a Gradle API for **settings plugins** that maps a toolchain request (version/vendor/implementation/platform) to a valid **download URI**. When it cannot satisfy the request, the resolver returns an empty result. Gradle handles downloading, extracting, and registering the installation from that URI.

Do not confuse three types of repositories:

| Type | Where is it declared? | What does it provide? |
| --- | --- | --- |
| **Plugin repositories** | `pluginManagement { repositories { ... } }` in `settings.gradle`. | The Foojay plugin and other Gradle plugins when Gradle resolves `plugins { }`. |
| **Project dependency repositories** | `repositories { mavenCentral() }` in `build.gradle`, or `dependencyResolutionManagement` in settings. | JARs, POMs, Gradle Module Metadata, and runtime/test libraries. |
| **Toolchain download repositories** | `toolchainManagement { jvm { javaRepositories { ... } } }` in `settings.gradle`, usually configured by a settings plugin. | Resolvers/endpoints locating **JDK archives** when needed. |

**Adding `mavenCentral()` does not create a toolchain resolver.** A JDK archive is not a Maven `group:name:version` module; download pipelines and source policies differ. Likewise, adding `gradlePluginPortal()` does not replace registering a JDK download repository.

### 5.1. Why Do Resolvers Run in Settings?

Gradle needs to know which tools can be provisioned for the **entire build** before project tasks request toolchains. Therefore, resolver plugins are applied in **`settings.gradle`**, not in a subproject's `build.gradle`.

Natural flow:

```text
settings.gradle
    |
    +-- plugins { toolchain resolver settings plugin }
    |
    +-- toolchainManagement.jvm.javaRepositories
             |
             v
      Resolver(s) for the whole build
             |
      projects / tasks request
      JavaCompiler / JavaLauncher / JavadocTool
```

If a plugin is written as `Plugin<Project>` rather than `Plugin<Settings>`, it does not fit this toolchain download repository registration mechanism. Foojay provides a proper **settings plugin** using the right API.

## 6. Foojay Toolchains Resolver: Two Ways to Configure

Foojay is a plugin provided by Gradle that uses the **Foojay Disco API** to locate matching JDK distributions. Two related plugin IDs exist:

- `org.gradle.toolchains.foojay-resolver-convention`: **recommended default** for standard projects. It applies the resolver plugin and automatically configures the `foojay` repository.
- `org.gradle.toolchains.foojay-resolver`: **base plugin**. It registers the resolver, but you must manually declare `toolchainManagement.jvm.javaRepositories`.

Version **1.0.0** of both plugins is a pinned illustrative version documented by Gradle and the official plugin portal; this version requires **Java 17+ to run the plugin** and **Gradle 7.6+** per the plugin README. In real projects, check compatibility with your pinned Wrapper rather than picking an arbitrary version just because it is “latest”.

### 6.1. Approach A — Foojay Convention: Minimal Config, Recommended for Labs

**`settings.gradle` file**:

```groovy
plugins {
    id 'org.gradle.toolchains.foojay-resolver-convention' version '1.0.0'
}

rootProject.name = 'toolchain-resolver-lab'
```

That alone configures the Foojay download resolver by convention. You **do not need** to add another `toolchainManagement` block underneath for default Foojay behavior.

**`build.gradle` file** declares the toolchain requirement for the Java plugin:

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'example.ToolchainHello'
}
```

Notes:

- `settings.gradle` decides **whether a resolver exists**.
- `build.gradle` decides **which Java version the project/task needs**.
- The `application` plugin includes `java`, creating `compileJava` and `run`.
- The sample declares no external Maven libraries because it uses standard Java only; however, Gradle still needs to **fetch the Foojay settings plugin** from the plugin repository if not already cached locally.
- If the machine already has a matching JDK 17, **no JDK download occurs**, even though the resolver is configured.
- If the machine only has JDK 21 (enough to run Gradle) while the task requests 17, the Foojay resolver can locate JDK 17 via the Disco API when all other conditions are met.

**Key distinction:** downloading the plugin from the Gradle Plugin Portal is **plugin resolution**. Using it to fetch a new JDK via Foojay is **toolchain provisioning**. These two network operations are independent; a build can fail on the first step before ever checking for Java 17.

### 6.2. Approach B — Base Foojay Resolver with Manual Repository Declaration

**This replaces the entire `settings.gradle` from section 6.1**; do not stack it on top of the convention plugin:

```groovy
plugins {
    id 'org.gradle.toolchains.foojay-resolver' version '1.0.0'
}

toolchainManagement {
    jvm {
        javaRepositories {
            repository('foojay') {
                resolverClass =
                    org.gradle.toolchains.foojay.FoojayToolchainResolver
            }
        }
    }
}

rootProject.name = 'toolchain-resolver-lab'
```

`resolverClass` binds the logical repository name `foojay` to the implementation provided by the settings plugin. `toolchainManagement.jvm.javaRepositories` is a **settings** DSL, not `repositories` for finding library JARs.

Approach B is useful when a build needs to order multiple resolvers, add private repositories, or configure credentials/source policies. For most standard Java projects, Approach A is simpler and less error-prone.

### 6.3. Resolver Ordering and Repository Naming

When multiple toolchain repositories exist:

```text
repository('approvedCorporateJdks') -> CorporateToolchainResolver
repository('foojay')               -> FoojayToolchainResolver
```

This is a **logical diagram**, not runnable Groovy code (`CorporateToolchainResolver` is only an example name). Gradle evaluates resolvers in configuration order and uses the first repository capable of satisfying the request.

In enterprises, it is best practice to **prioritize approved JDK sources**, restrict vendors and mirrors with verified signatures/checksums/policies, and decide explicitly whether public fallback is allowed. **Never** use raw HTTP download URIs just for testing; the resolver API accepts secure protocols such as **HTTPS** only.

## 7. Runnable Lab: Java 17, Foojay Resolver, Commands, and Stdout

This is a **runnable single-project lab** using a compatible Gradle Wrapper, a Java 17+ JVM launching Gradle, and access to the Plugin Portal; if no local JDK 17 exists, access to the Foojay API/download endpoint is also required.

### 7.1. Directory Tree

```text
toolchain-resolver-lab/
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/...
├── settings.gradle
├── build.gradle
├── gradle.properties        (optional)
└── src/
    └── main/
        └── java/
            └── example/
                └── ToolchainHello.java
```

The Wrapper is generated with `gradle wrapper` on a machine with a compatible Gradle installed or added during project scaffolding; it **does not appear automatically** just from creating the two Gradle files. All commands below run from the lab's root directory.

### 7.2. `settings.gradle`

```groovy
plugins {
    id 'org.gradle.toolchains.foojay-resolver-convention' version '1.0.0'
}

rootProject.name = 'toolchain-resolver-lab'
```

Do not place this plugin inside `build.gradle`. It is a **settings plugin** and must be applied during settings evaluation.

### 7.3. `build.gradle`

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'example.ToolchainHello'
}
```

`repositories { mavenCentral() }` is unnecessary for this example because the Java source **has no external libraries**. If you add JUnit or Commons Lang, you must then configure repositories for those dependencies; Maven Central still **does not replace** the Foojay resolver.

### 7.4. `src/main/java/example/ToolchainHello.java`

```java
package example;

public final class ToolchainHello {
    private ToolchainHello() {
    }

    record Pair(int left, int right) {
        int sum() {
            return left + right;
        }
    }

    public static void main(String[] args) {
        Pair numbers = new Pair(20, 22);
        System.out.println(
                "java-feature=" + Runtime.version().feature());
        System.out.println("sum=" + numbers.sum());
    }
}
```

The code uses **`record`** (standardized in Java 16) and `Runtime.version().feature()`, both valid on Java 17. When `run` uses the Java 17 toolchain as configured, the stdout **printed by the Java program** is:

```text
java-feature=17
sum=42
```

Do not claim the entire Gradle log consists solely of these two lines; Gradle may print task, daemon, and timing details. `-q` trims Gradle's logs without changing the application's output.

### 7.5. Running the Lab on Linux/macOS

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew clean run --console=plain
```

On Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
.\gradlew.bat clean run --console=plain
```

**Role of each command:**

- `--version` shows the Gradle version and JVM running Gradle; it **does not prove** which JDK `compileJava` selected.
- `javaToolchains` reports the installations Gradle **currently detects**: path, language version, vendor, architecture, `Is JDK`, detection source, and auto-detect/auto-download flags. It mainly **lists what is currently present** without simulating a missing JDK.
- `clean run` compiles and runs the program. This is what actually requires resolving a compiler/launcher and can therefore **trigger auto-provisioning** if no matching toolchain exists.
- If the machine already has JDK 17, no new JDK download occurs; this is proper behavior, not a broken resolver.

### 7.6. Checking Stdout Without Guessing Vendor/Path

Expected output from the Java program itself:

```text
java-feature=17
sum=42
```

We do not predict an `Installation path: ...` line because the chosen JDK path depends on the machine, Gradle User Home, daemon JVM, vendor/OS, and installed JDKs. If the Java output prints `java-feature=21` when `run` was expected to use 17, check whether another plugin overrode `javaLauncher`, whether the task is truly this project's `application.run`, and whether the configuration was applied to the right project.

### 7.7. Independent Check with `javac`/`java` (Not Replacing Gradle Toolchains)

If JDK 17 is on `PATH`, you can verify the Java logic independently:

```bash
javac --release 17 -d out src/main/java/example/ToolchainHello.java
java -cp out example.ToolchainHello
```

Program output matches the above. However, **this does not test the resolver**: `javac` and `java` in the shell use the terminal's tools rather than invoking Gradle's `JavaToolchainResolver`. Use it to test code standalone, not as proof of JDK auto-provisioning.

## 8. Controlled Experiment: Machine With JDK 17 vs. Without JDK 17

This section describes **two conditional scenarios** and does not require deleting system JDKs or putting your workstation at risk.

### 8.1. Scenario A: Local JDK 17 Already Installed

State:

```text
Gradle Daemon: JDK 21
Toolchain requested by app: Java 17
Local installations: JDK 17 + JDK 21
Auto-download: true
Foojay resolver: configured
```

When `compileJava` needs compiler 17, Gradle chooses the **existing JDK 17** and does not download another JDK 17 just because Foojay lists a newer patch. Run `./gradlew -q javaToolchains` to inspect the path, while `run` uses launcher 17 and prints `java-feature=17`.

### 8.2. Scenario B: Missing Local JDK 17

State:

```text
Gradle Daemon: JDK 21
Toolchain requested by app: Java 17
Local installations: only JDK 21
Auto-download: true
Foojay resolver: configured
Network: available
Foojay returns: compatible GA JDK 17 for OS/architecture
```

When the task resolves `JavaCompiler`/`JavaLauncher`, Gradle can download, extract, and use the matching JDK 17. On subsequent builds, the provisioned installation appears in Gradle User Home and is reused whenever it still matches the spec; **it does not auto-re-download merely for minor security updates**.

**Do not “delete your system JDK 17” just to simulate Scenario B.** To prove provisioning in CI, use an isolated test container/runner image with JDK 21 to run Gradle, a clean Gradle User Home, and an explicit network policy; or test inside an isolated VM. Changing `JAVA_HOME` does not stop Gradle from detecting a JDK 17 installed in standard locations.

### 8.3. Outcome Matrix by Condition

| Local match | Resolver | Auto-download | Network when download needed | Expected outcome |
| --- | --- | --- | --- | --- |
| Yes | No | true/false | Any | Uses local JDK; no new provisioning. |
| Yes | Yes | true | Offline | Uses local JDK if required plugins/build logic are already cached. |
| No | No | true | Online | FAIL: no toolchain download repository configured. |
| No | Yes | false | Online | FAIL: auto-provisioning is disabled. |
| No | Yes | true | Offline, JDK missing | FAIL: cannot download new JDK. |
| No | Yes | true | Online, no build matching spec/OS | FAIL: resolver cannot provide a matching JDK. |
| No | Yes | true | Online, endpoints/proxy/TLS/permissions OK | Downloads/extracts JDK and uses it for the task. |

**Outside the table scope:** even when a local JDK exists, if **the Foojay settings plugin is not yet cached** and you run offline, **settings plugin resolution** can still fail before Gradle reaches the local JDK. Distinguish these two network steps.

## 9. Auto-Download and Auto-Detection Are Two Separate Switches

### 9.1. Disabling Auto-Download While Keeping Pre-Installed JDKs

In root `gradle.properties` or Gradle User Home:

```properties
org.gradle.java.installations.auto-download=false
```

Or on the command line for testing:

```bash
./gradlew -Dorg.gradle.java.installations.auto-download=false compileJava
```

Behavior:

- Gradle still **detects local JDKs** if auto-detection is enabled.
- If no local match exists, the task fails even if `settings.gradle` configures Foojay.
- `auto-download=false` **does not disable** resolving the Foojay plugin if settings applies that plugin.
- Changing flags may require restarting the daemon via `./gradlew --stop` so toolchain detection and config are re-evaluated as recommended by Gradle docs.

On PowerShell, keep the argument as a single token:

```powershell
.\gradlew.bat -Dorg.gradle.java.installations.auto-download=false compileJava
```

This is a **temporary** check; do not advise developers to disable auto-download globally if the team relies on provisioning. On CI requiring controlled installation sources, disabling it and pre-installing JDKs can be the right policy.

### 9.2. Disabling Auto-Detection Does Not Toggle Downloading

```properties
org.gradle.java.installations.auto-detect=false
```

When false, Gradle does not actively scan standard JVM auto-detection locations. However, you can still declare **custom JDK paths**, and provisioning follows its own rules. Avoid confusing `auto-detect=false` with `auto-download=false`.

You can use:

```properties
org.gradle.java.installations.fromEnv=JDK17_HOME,JDK21_HOME
```

The `JDK17_HOME`/`JDK21_HOME` environment variables must point to **valid JDK installations**. This specifies local candidate sources without hardcoding paths in the build script.

Or:

```properties
org.gradle.java.installations.paths=/opt/jdks/jdk-17,/opt/jdks/jdk-21
```

Illustrative Linux paths. On Windows, use valid paths with proper Gradle properties syntax/escaping. The list must point **directly to each JDK home**, not a parent directory for Gradle to traverse.

### 9.3. Installation Selection Order

Gradle documentation specifies that installations are ordered by precedence, not simply by declaration order in `paths`/`fromEnv`. Additional discovery sources are **additive**. When a local installation meets the request, it can be chosen instead of provisioning a new JDK; do not try to “force a download” merely by adding a nonexistent path.

If an organization-approved distribution is required, standardize the runner/image JDKs or set a `vendor` filter, and verify with `javaToolchains`. Gradle is under no obligation to download a new distribution if an existing installation already satisfies **the spec you actually declared**.

## 10. Offline Builds, Plugin Caches, and JDK Caches

Gradle maintains multiple distinct caches. For this topic, separate at least three layers:

1. **Gradle Wrapper distribution**: the Gradle binary/version per `gradle/wrapper/gradle-wrapper.properties`. If not yet downloaded, the Wrapper may require network access before the build starts.
2. **Settings plugin dependencies**: the Foojay resolver plugin and its dependencies are resolved from plugin repositories/caches. If uncached, `--offline` prevents resolving the plugin.
3. **Provisioned JDK installations**: Gradle downloads and extracts them under `<GRADLE_USER_HOME>/jdks`, after which auto-detection finds them in future builds.

Typically, Gradle User Home is `~/.gradle` on Linux/macOS and the user's Gradle folder on Windows; it can be overridden via `GRADLE_USER_HOME`. Never hardcode a specific user path in a README as if every machine shares the same home.

**`--offline` never materializes a missing JDK**; if a matching local JDK or previously auto-provisioned installation already exists, tasks can still run offline provided **all other Gradle/plugin/dependency inputs** are also cached.

### 10.1. Stopping the Daemon After Toolchain Changes

The Gradle Daemon caches build state and Java installation information. After editing `gradle.properties`, changing JDK paths, installing new JDKs, or removing a provisioned JDK, documentation recommends:

```bash
./gradlew --stop
./gradlew -q javaToolchains
./gradlew compileJava --info --console=plain
```

**Do not delete `Gradle User Home/jdks` while a daemon is actively using that installation.** If an organization needs to prune old toolchains, stop the daemon, identify the specific managed JDK archive under `jdks`, delete it safely, and re-verify. Do not wipe the entire Gradle User Home or system JDKs as a default troubleshooting step.

### 10.2. Auto-Provisioning Does Not Auto-Update Patch Versions

Once Gradle downloads a Java 17 build, it can reuse that installation across many builds. **This mechanism does not automatically upgrade a provisioned JDK to a newer patch** even when the vendor releases CVE fixes. This contrasts sharply with assuming “leaving auto-download on keeps the JDK patched”.

Teams must proactively manage JDK runtime/patch levels, especially on CI. Common practices include choosing approved CI base images, pre-installing patched builds, managing installation cache lifecycles, or running an internal JDK mirror with clear verification/checksum/promotion workflows.

## 11. Gradle Daemon JVM Criteria: Same Discovery Foundation, Different Purpose

Gradle supports **Daemon JVM criteria** to control the JVM running the Daemon, separate from `java.toolchain` for tasks. The relevant file can be:

```text
gradle/gradle-daemon-jvm.properties
```

It can hold daemon JVM criteria and per-platform JDK download URLs managed by the `updateDaemonJvm` task. This mechanism **does not turn `java.toolchain` into a daemon JVM setting**, nor does it require using both mechanisms together.

**Special note:** to generate URLs for different OS/architectures, `updateDaemonJvm` may require configured toolchain download repositories; if URL generation is needed without a resolver, the task can fail. Still, Daemon criteria JDK URLs have their own lifecycle. When debugging, ask clearly: **Did Gradle fail to start the Daemon**, or **is Gradle running but unable to find a Java 17 compiler**?

If the current Gradle version cannot even boot on the JDK in `JAVA_HOME`, the resolver **cannot run yet**. Start Gradle with a compatible JDK first, then let toolchains pick the compiler/task JDKs you need.

## 12. Custom Toolchain Resolvers: When a Company Runs Its Own JDK Registry

For enterprises running a signed/curated internal JDK mirror or registry, a custom resolver can replace public Foojay or take precedence before it. The mechanism has **two parts**:

**Part 1: `JavaToolchainResolver` implementation** receives a `JavaToolchainRequest` containing the spec and platform, maps it to an approved JDK archive, and returns `Optional<JavaToolchainDownload>`. If no match exists, it returns `Optional.empty()` so subsequent resolvers in the list can be tried.

Abbreviated API sketch (illustrating the **contract** only, not a complete runnable plugin):

```java
public abstract class CorporateResolver
        implements JavaToolchainResolver {

    @Override
    public Optional<JavaToolchainDownload> resolve(
            JavaToolchainRequest request) {
        // Must inspect languageVersion, vendor, platform...
        // Must map to a company-approved HTTPS archive.
        return Optional.empty();
    }
}
```

Compiling this requires imports for Gradle APIs and `java.util.Optional` inside a full plugin project; **do not** copy it into an application's `src/main/java`. It is a resolver contract sketch, not a Java application with `main`.

**Part 2: a `Plugin<Settings>` settings plugin** registers the implementation via `JavaToolchainResolverRegistry` and applies the base `jvm-toolchain-management` plugin. Once registered, configure it in `settings.gradle`:

```groovy
toolchainManagement {
    jvm {
        javaRepositories {
            repository('approvedJdks') {
                resolverClass = CorporateResolver
                // credentials, authentication if required by the resolver.
            }
        }
    }
}
```

`CorporateResolver` is a hypothetical class **that must be provided by your company's settings plugin**. This snippet is not standalone runnable. Do not replace it with `maven { url 'https://...' }` expecting Gradle to treat it as a JDK resolver: the organization must provide the implementation mapping toolchain requests to download URIs.

Gradle documentation requires download URLs to use a secure protocol such as HTTPS. Resolvers should enforce OS/arch, Java release/vendor, integrity checks, and approval policies rather than serving an arbitrary binary to every host. Internal systems must also handle authenticated endpoints without hardcoding tokens in Git.

### 12.1. Ordering Resolvers and Fallbacks

If an enterprise **forbids downloading JDKs from public sources**, register only the internal repository; **do not add a Foojay fallback** that quietly bypasses policy. If public fallback is allowed in dev environments while CI must use only the approved mirror, model the profile/policy explicitly and verify repository order.

When a resolver returns “no match”, Gradle can try the next resolver. However, if a TLS/auth/download error happens on a chosen repository, do not assume Gradle will safely fall back to the next one as a rescue; read the exact logs and fix the failing source.

## 13. Supply-Chain Security When Auto-Downloading JDKs

A JDK is **an executable code toolchain** in your build, not merely a library dependency. Downloading and executing a JDK from an untrusted source carries greater risk than pulling a normal JAR. An auditable policy should examine:

- **Approved publishers/vendors** (e.g., Adoptium/Temurin, Azul, Amazon Corretto, Microsoft, per requirements).
- **Licensing and redistribution/usage terms** of the distribution, especially for Oracle and enterprise builds.
- **OS/arch** and trusted package types: Linux x86_64 differs from Windows AArch64; never assume one ZIP works everywhere.
- **HTTPS, proxies, certificate trust chains**—never disable TLS verification.
- **Checksums/signatures of JDK archives** via publisher release processes or internal mirrors; do not treat a hash read from an untrusted response as approval.
- **Patch/update policy**, since Gradle auto-provisioning does not auto-upgrade installations.
- **Write permissions and JDK caching** on CI; caches must not be shared with untrusted workloads that could tamper with binaries.
- **Network egress controls**, especially on CI jobs holding secrets; a resolver may query the Disco API and then download from a separate distribution host.
- **Version policy** for resolver plugins and the Gradle Wrapper, reviewing upgrades to both.

**Do not assume** Foojay plugin 1.0.0 guarantees a bit-for-bit identical JDK across all machines. It finds a **conditionally compatible distribution**, which can depend on vendor, OS, arch, timing, patch availability, pre-installed JDKs, and precedence logic. When strict reproducibility is required, pin CI image digests and manage verified JDK archives beyond relying solely on major `JavaLanguageVersion`.

### 13.1. JDK Auto-Provisioning Differs from Dependency Verification

`gradle/verification-metadata.xml` verifies **Gradle external dependency artifacts**. Do not assume having this file means a JDK auto-downloaded by Foojay has been vetted by your organization's artifact policy. Audit **JDK distribution archives** through a dedicated supply-chain policy.

Likewise, the Gradle Wrapper version should be pinned and fetched from a trusted source, normally accompanied by a distribution SHA-256 per organizational process. A resolver will not fix a tampered or wrong Gradle Wrapper distribution.

## 14. Debugging: Pinpoint the Exact Failure Phase

### 14.1. Four Foundational Commands

At the root directory with a valid Wrapper:

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew compileJava --info --stacktrace --console=plain
./gradlew run --console=plain
```

**Explanation:**

1. `--version` checks the Gradle/JVM runtime; confirms the Wrapper actually runs and Java is compatible to start Gradle.
2. `javaToolchains` inspects local/provisioned installations, Java majors, vendors, detection sources, and the auto-download flag.
3. `compileJava --info --stacktrace` investigates the compiler and exceptions if no toolchain is found.
4. `run` verifies the corresponding launcher; Java output in the lab should print `java-feature=17`.

Running `java -version` alone in a terminal is insufficient; it may report `PATH`'s JVM while the Gradle Daemon and `JavaCompile` pick different installations.

### 14.2. Common Error Messages

The lines below are **illustrative patterns**, not guaranteed exact wording across every Gradle version:

```text
No matching toolchains found for requested specification ...
No locally installed toolchains match and toolchain download
repositories have not been configured.

Toolchain download failed ...
Could not find a Java installation matching ...
Plugin [id: 'org.gradle.toolchains.foojay-resolver-convention'] was not found ...
```

Classify by **phase**:

| Symptom | Failure phase | Action to take |
| --- | --- | --- |
| Wrapper fails to launch due to wrong `JAVA_HOME` or overly old JVM. | Before settings/toolchain resolver. | Install/select a JDK capable of running Gradle; check `./gradlew --version`. |
| Foojay plugin fails to resolve from Plugin Portal. | Settings plugin resolution. | Check plugin ID/version, `pluginManagement.repositories`, network, proxy, offline/plugin cache. |
| Gradle cannot find the `javaToolchains` task. | Missing JVM toolchains plugin / Java plugin not applied, or wrong project/version. | Apply `id 'java'` or `application`; for non-JVM-plugin projects, consider `jvm-toolchains`. |
| `No matching toolchains`, no repositories configured. | Toolchain selection/provisioning. | Add a settings resolver plugin in the right place; do not add `mavenCentral()` as a fix. |
| Matching JDK missing, `auto-download` false. | Provisioning blocked by policy. | Pre-install a matching JDK or enable the flag if allowed. |
| Toolchain spec has vendor only without `languageVersion`. | `JavaToolchainSpec` validation. | Add the right major Java `languageVersion`. |
| Requested vendor/J9/native-image/architecture lacks a distribution. | Resolver returned no match. | Check criteria, distro matrix, and OS/architecture; relax constraints only if project allows. |
| Download fails with `401/403`, proxy, or TLS handshake error. | Download/network policy. | Check credentials/CA/proxy/egress; never hardcode secrets or disable TLS. |
| Gradle runs `--offline` while JDK is missing. | Provisioning requires network. | Pre-install JDKs on the runner or pre-populate cache online under control. |
| Downloaded JDK lacks `bin/javac` or archive is broken. | Install/validation. | Verify JDK matches OS/arch, integrity, permissions; safely clean broken installation. |
| Changed `JAVA_HOME` yet toolchain picks another installation. | Toolchain precedence. | Inspect `javaToolchains` and `java.toolchain` spec, not only env vars. |
| JDK 17 exists but a different vendor is requested. | Spec does not match local JDK. | Check `JvmVendorSpec`, plugin mapping, and permission to download that vendor. |
| Added `java.toolchain` yet app still runs Java 21. | Another custom `JavaExec/Test` task does not use the toolchain launcher. | Configure `javaLauncher` on that task/plugin; verify which task actually runs. |
| Sees `auto-download: Enabled` yet nothing downloads. | Local match already exists, no task requested it yet, or no repository configured. | Check all conditions; do not treat missing download logs as an error by itself. |
| Patched JDK updated yet Gradle keeps using older build in `jdks`. | Auto-provision does not auto-upgrade installations. | Roll out JDK patches by policy, stop daemon, and check precedence. |

### 14.3. 8-Step Root-Cause Workflow

1. **Identify the task** requesting Java: `compileJava`, `test`, `javadoc`, `run`, a custom task, or the daemon.
2. **Verify Gradle/JVM startup** via `./gradlew --version`. If Gradle cannot even reach settings, Foojay cannot help.
3. **Read the toolchain spec** in the right project: `languageVersion`, `vendor`, `implementation`, `nativeImageCapable`; watch for overrides on other tasks/plugins.
4. **List installations** via `./gradlew -q javaToolchains`. Note local, provisioned, and `Detected by` entries.
5. **Check both flags** `auto-detect` / `auto-download`, plus `paths`/`fromEnv`.
6. **Inspect `settings.gradle`**: is Foojay convention applied, or does the base plugin configure `toolchainManagement.jvm.javaRepositories`? Verify plugin resolution succeeds.
7. **Verify connectivity and availability**: GA version, vendor/OS/architecture, TLS/HTTP status/credentials/proxy, offline mode.
8. **Change one variable at a time**, stop the daemon if needed, re-run `javaToolchains` and the failing task; verify compile/run outcomes rather than trusting a “download started” log line alone.

## 15. CI Workflow: Pre-Install vs. Auto-Provision?

### 15.1. CI With Standard Pre-Installed JDKs

A controlled runner with a JDK 17 vetted by the security team:

```text
CI image:
  Gradle-compatible runtime JVM: JDK 17 or newer
  Project JDK 17: pre-installed and detected by Gradle
  Auto-download: can be disabled to enforce policy
  Build.gradle toolchain: languageVersion=17
```

Pros: no runtime dependency on the Foojay API/download endpoints on every build, easy to govern JDK patches/digests. Cons: requires maintaining the CI image/JDKs. With auto-download disabled, if a project demands a different toolchain, the build fails loudly rather than silently pulling an unapproved distribution.

### 15.2. CI Permitting Auto-Provisioning

A runner has a JDK sufficient to boot Gradle, while other toolchains are absent. Requirements:

- The resolver/settings plugin **is resolvable** and permitted.
- JDK download endpoints, authentication, and HTTPS egress are allowed.
- Sufficient disk space and write permissions exist for Gradle User Home.
- JDK caches are managed, isolated from untrusted builds, and scheduled for patch updates.
- Selected JDK installations are logged in build metadata rather than recording only “build success”.
- Plugin versions and Wrapper compatibility are verified rather than blindly floating to latest.
- Licensing/vulnerability details of the JDK distribution and download source are approved.

**Do not** assume every CI runner has Internet access. For air-gapped runners, pre-install JDKs or use an internal mirror via a custom resolver instead of disabling TLS against an ad-hoc URL.

### 15.3. Local vs. CI Scenario: Build Reproducibility

| Factor | Developer machine | CI |
| --- | --- | --- |
| Gradle Wrapper | Same `gradle-wrapper.properties` | Same committed file. |
| JVM running Gradle | May be Java 21 | May be Java 17/21 per policy. |
| Requested toolchain | `languageVersion=17` | Same requirement. |
| Selected JDK | Local or provisioned JDK 17 | Pre-installed or provisioned JDK 17. |
| Vendor/patch | Depends on constraints/local availability | Should be controlled and recorded. |
| Download | Only when missing and permitted | Per network/JDK policy. |
| Java compile target | `options.release` per requirements | Same target/API level. |

Toolchains stabilize the **major Java version**, but bit-for-bit reproducible artifacts also require controlling Gradle version, environment variables, locale/timezone, dependencies, build logic, annotation processors, timestamps, compiler settings, and output normalization. Do not attribute full build reproducibility solely to a settings resolver plugin.

## 16. Pitfalls and Misconceptions to Remember

1. **Assuming `languageVersion=17` guarantees a JDK download:** provisioning only happens when a matching local JDK is missing and a resolver repository is configured.
2. **Putting the Foojay resolver plugin in `build.gradle`:** it is a settings plugin; place it in `settings.gradle`.
3. **Enabling `org.gradle.java.installations.auto-download=true` without a resolver:** the flag does not create a download endpoint by itself.
4. **Adding `mavenCentral()` to fix missing JDK errors:** Maven dependency repositories and toolchain download repositories are completely different.
5. **Equating plugin download with JDK download:** these are two separate phases with separate network and cache requirements.
6. **Using `JAVA_HOME` as proof of which JDK compile tasks choose:** check `javaToolchains` and task toolchain settings instead.
7. **Using shell `java -version` in place of Gradle diagnostics:** it shows the terminal's Java, not necessarily Gradle's toolchain.
8. **Believing `--release 17` downloads JDK 17:** it only constrains compilation targets/APIs.
9. **Requesting Java 17 with a vendor/implementation unavailable in the repository:** a resolver cannot invent a nonexistent distribution.
10. **Confusing early access with GA releases:** official Gradle auto-provisioning does not fetch EA JDKs.
11. **Thinking Gradle always downloads the latest Java patch:** auto-provisioned installations do not self-update.
12. **Disabling auto-detect to “force a download” without understanding precedence:** can make builds unpredictable; use explicit specs and runner policies.
13. **Using `--offline` when JDKs/plugins are uncached:** offline mode cannot download missing binaries.
14. **Deleting all of `~/.gradle` to cure mismatch errors:** wipes valuable caches without fixing specs/credentials/TLS.
15. **Hardcoding JDK paths in custom tasks:** non-portable; use `JavaLauncher`/`JavaCompiler` Providers when plugins support them.
16. **Calling `.get()` on compiler/launcher providers eagerly at configuration time:** can force eager toolchain resolution/downloads and hurt laziness/configuration caching.
17. **Assuming a newly downloaded JDK is safe just because HTTPS was used:** you must also govern source trust, licensing, checksums/signatures, and patch cycles.
18. **Mixing Foojay convention and duplicate base resolver config:** risks duplicate repositories or wrong ordering; pick one pattern.
19. **Trying to use a JDK resolver to fix Java API compile errors caused by code:** separate code using too-new APIs, `options.release`, compiler JDK, and module dependencies.
20. **Forgetting to stop the daemon after changing JDK paths or disabling provisioning:** Gradle may retain stale metadata; run `./gradlew --stop` before re-verifying when needed.

## 17. Practice Exercises and Guided Answers

### Exercise 1 — Reading Three JVM Layers

On a machine where Gradle runs on JDK 21 while the project declares toolchain 17, `./gradlew --version` shows version 21 in Gradle's JVM info, while `run` in the lab prints `java-feature=17`. Is there a contradiction? **No**: those are two distinct JVM roles.

### Exercise 2 — Missing Resolver

In an **isolated** environment with only JDK 21, the lab requests Java 17. Remove the Foojay settings plugin while leaving auto-download true. `compileJava` fails even though `auto-download` is enabled. Why? **No toolchain download repositories** are configured, so Gradle has no source to fetch the JDK from.

### Exercise 3 — Convention vs. Base Plugin

Write two versions of `settings.gradle`: (A) applying `org.gradle.toolchains.foojay-resolver-convention` directly; (B) using `org.gradle.toolchains.foojay-resolver` with `toolchainManagement.jvm.javaRepositories.repository('foojay')` and `resolverClass`. Why does the lab only need **one** of them?

### Exercise 4 — Disabling Auto-Download

Set `org.gradle.java.installations.auto-download=false` and request a JDK absent locally. Predict the outcome. If the machine already has a matching JDK, does the outcome change? **Yes:** a matching local JDK can still be chosen because disabling provisioning does not disable auto-detection.

### Exercise 5 — Vendor Filter

Request `languageVersion=17`, `vendor=JvmVendorSpec.ADOPTIUM`. The machine has Oracle JDK 17 and no Adoptium. Why won't Gradle silently pick Oracle? Resolution paths: provision Adoptium if allowed, pre-install a matching build, or relax the constraint **if policy permits**.

### Exercise 6 — GA and Early Access

A project requests a non-GA early-access JDK. With Foojay configured and online access active, why might the resolver fail to supply it? **Official Gradle auto-provisioning downloads GA releases only.** Do not assume every missing download is a proxy failure.

### Exercise 7 — Java Compile vs. Runtime

Try switching the lab's toolchain to Java 21 and setting `options.release = 17` on `JavaCompile`. Will `run` still print `java-feature=17`? **Not necessarily**: the `run` task may use Java 21 while compiled classes target Java 17 APIs/bytecode. Distinguish the compiler, output target, and launcher.

### Exercise 8 — Offline Build

A machine has the Foojay plugin cached and JDK 17 inside `GRADLE_USER_HOME/jdks`. Does running `--offline` require downloading a JDK? No, if the installation remains valid. However, if the settings plugin or Gradle distribution is not cached, the build can still fail before running tasks. Explain both cases.

### Exercise 9 — Production CI Setup

Design a pipeline for a Java 17 project under two strategies: (A) pre-installed approved JDK 17 + `auto-download=false`; (B) internal resolver with an HTTPS mirror, clear cache/patch policy, and restricted egress. Compare security, reproducibility, speed, and operational overhead.

### Exercise 10 — Error Diagnosis

The log reports “No matching toolchains found ... download repositories have not been configured”. A developer added `mavenCentral()` in `build.gradle`. Why does it still fail? You need to fix the **settings resolver configuration**, not the project library repository.

### Exercise 11 — Daemon JVM

If the Wrapper requires JDK 17+ to boot while `JAVA_HOME` points to an overly old JDK, can Foojay rescue the build? **No**: the settings plugin has not executed yet. Fix Gradle JVM startup first, then let the resolver select project toolchains.

### Exercise 12 — Patch Updates

CI provisioned JDK 17 two months ago. A new patch fixes a vulnerability. Why does `auto-download=true` not auto-update the installation? Outline how to use CI image/cache policies, vendor/patch verification, and controlled rollouts.

### Quick Questions

1. **Does the resolver belong in `build.gradle` or `settings.gradle`?** In a settings plugin.
2. **Does Foojay convention configure the download repository automatically?** Yes.
3. **Is the Foojay base plugin sufficient by itself to configure the repository?** No, you must add `toolchainManagement.jvm.javaRepositories`.
4. **Does `auto-download` enabled by default guarantee downloads work?** No.
5. **If a matching local JDK exists, will Gradle download a new one?** No.
6. **What is `javaToolchains` used for?** Inspecting installations, vendors, major versions, detection sources, and flag states.
7. **How does `JAVA_HOME` differ from `java.toolchain`?** Startup/default Gradle JVM vs. task-selected compiler/launcher.
8. **Does `options.release=17` trigger JDK 17 auto-provisioning?** No.
9. **Does Gradle auto-download early access JDKs?** Not under the documented auto-provisioning mechanism.
10. **Where are downloaded JDKs stored?** In the `jdks` directory inside Gradle User Home.
11. **Do provisioned toolchains auto-upgrade patches?** No.
12. **Why can `--offline` fail before selecting a JDK?** The Foojay settings plugin or Wrapper distribution might not be cached yet.
13. **Can Gradle running on JDK 21 compile using JDK 17?** Yes, if the Gradle version/toolchain supports it and JDK 17 is selected.
14. **What protocol must a custom resolver's Gradle download URI use?** A secure protocol such as HTTPS.
15. **What should you do when a resolver finds no matching distribution?** Check the request/spec and policy; do not silently substitute a different major version or wrong vendor.
16. **In strict security environments, should you fall back to public Foojay automatically?** Only if approved by policy.
17. **What tools confirm which Java actually runs a task?** `javaToolchains` combined with task logs and runtime output.
18. **Should you call `.get()` on a `JavaCompiler` provider eagerly during configuration?** Avoid it; keep configuration lazy and wire Providers to tasks.
19. **Does a toolchain resolver guarantee provisioned JDKs remain CVE-free?** No; a patch update policy is required.
20. **What happens if a custom task bypasses the toolchain API?** The task may run on a different JVM; configure `JavaLauncher`/`JavaCompiler` properly.

## 18. References and Reading Path

The following are **official sources**; the Groovy code in this lesson applies Gradle 8/9 mechanics, specifically Foojay 1.0.0 as published on the Gradle Plugin Portal:

1. **Gradle — Toolchains for JVM projects:** Java version configuration, specs, local detection, auto-provisioning, download repositories, precedence, `javaToolchains`, `auto-download`: https://docs.gradle.org/current/userguide/toolchains.html
2. **Gradle — Toolchain Resolver Plugins:** `JavaToolchainResolver`, `JavaToolchainRequest`, `JavaToolchainDownload`, `JavaToolchainResolverRegistry`, and Settings plugins: https://docs.gradle.org/current/userguide/toolchain_plugins.html
3. **Gradle — JVM Toolchains Plugins:** `jvm-toolchain-management`, `jvm-toolchains`, and settings DSL: https://docs.gradle.org/current/userguide/jvm_toolchains_plugins.html
4. **Gradle Plugin Portal — Foojay resolver convention 1.0.0:** plugin ID, version, description, and usage: https://plugins.gradle.org/plugin/org.gradle.toolchains.foojay-resolver-convention
5. **Gradle Foojay Toolchains Plugin (official Gradle GitHub):** convention vs. base plugin, vendor/implementation mapping, and limitations: https://github.com/gradle/foojay-toolchains
6. **Gradle — Build Environment Configuration:** `org.gradle.java.installations.auto-detect`, `auto-download`, `paths`, `fromEnv` properties: https://docs.gradle.org/current/userguide/build_environment.html
7. **Gradle — Gradle Daemon and Daemon JVM criteria:** the JVM running Gradle and Daemon JVM provisioning vs. project toolchains: https://docs.gradle.org/current/userguide/gradle_daemon.html
8. **Gradle — Declaring Repositories:** plugin repositories vs. project repositories: https://docs.gradle.org/current/userguide/declaring_repositories_basics.html
9. **Gradle — Java Plugin:** `JavaCompile`/`Test`/`Javadoc` tasks and toolchain integration: https://docs.gradle.org/current/userguide/java_plugin.html
10. **Gradle — Java Toolchain DSL:** public API for specs/compilers/launchers: https://docs.gradle.org/current/dsl/org.gradle.jvm.toolchain.JavaToolchainSpec.html

**Conclusion:** A toolchain resolver is a **settings** component that maps Java version/vendor/platform requests to **JDK download sources**. Auto-download occurs only when **a task needs a matching JDK and lacks a local match**, the feature is enabled, a repository/resolver is declared, and a GA distribution exists for the OS/arch/vendor with valid network/permissions. `JAVA_HOME`, `options.release`, Maven repositories, and Gradle Daemon JVM criteria are separate mechanisms. A solid configuration selects the right JDK per task while governing download sources, security, patch updates, and CI reproducibility.
