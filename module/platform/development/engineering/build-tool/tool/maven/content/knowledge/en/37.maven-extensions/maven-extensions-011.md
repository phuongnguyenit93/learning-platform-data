# Maintenance Cost, Compatibility, and Trust Scope of Maven Extensions

> **Maven Build Tool · Extending Maven**  
> Guide for build engineers, plugin/extension maintainers, and CI operators on **Maven 3.9.x and JDK 17**, while preparing compatibility testing for Maven 4. The objective is to evaluate an extension before adding it to a POM or `.mvn/extensions.xml`: **is it truly necessary, what is its ongoing maintenance cost, under which classloading/API mechanism does it run, what privileges does it receive, and how many projects can it impact if it breaks or is compromised?** Includes a decision table, a runnable Java 17 POM using a plugin instead of an extension where appropriate, a Java 17 tool that inspects extension configs without starting Maven, QA/rollback procedures, and real-world failure scenarios.

## 1. The Problem: "Just Adding One Extension" Can Alter the Entire Build Behavior

Maven is designed to be extended via **plugins** and **extensions**. However, not all extension mechanisms share the same load timing, classloader, blast radius, or operational cost.

One team may add an entry to `.mvn/extensions.xml` to improve CI observability; another uses a build extension for a new packaging type; a third only needs a goal running at `validate`. Looking casually at the POM, all three might be lumped together as "extending Maven," yet their **maintenance characteristics and trust boundaries differ sharply**.

When an extension fails:

- Builds may **fail to initialize the Maven session** before reporting project errors properly.
- A Maven Core/API compatibility bug can affect **every module** or every project sharing that configuration.
- If an extension alters dependency resolution or repository transport, artifact inputs can change too.
- Plugin/extension Java code runs inside the **Maven JVM with the privileges of the OS account running Maven**; separate classloaders **do not create a sandbox over filesystem, network, or secrets**.
- Local developer machines, IDE embedded Maven, CI runners, and release environments may run different Maven/JDK/extension inventories.
- Upgrading Maven Core/JDK or bumping an extension version can trigger `NoSuchMethodError`, `ClassNotFoundException`, `LinkageError`, or component lookup failures.

Thus the right engineering question is: **"Which _exact point_ of Maven do we need to extend, and is there a lower-privilege mechanism that achieves the same result?"**

### 1.1. Separating Two Risk Categories

| Category | Questions | Consequences if Ignored |
| --- | --- | --- |
| **Maintenance & compatibility** | Who upgrades versions, tests APIs, fixes bugs, and supports newer Maven/JDK releases? | Builds break after upgrades; CI and IDEs diverge |
| **Trust scope** | When does code load, what can it inspect/alter, and under what privileges does it run? | Secret leaks, altered artifacts, tampered inputs, overly broad project impact |

Never trade away major security posture just to save a few lines of configuration. Conversely, never write a complex core extension when a Maven plugin goal already meets the requirement.

## 2. Three Options to Distinguish: Plugin, Build Extension, Core Extension

Per Apache Maven's *Using Extensions* guide, **core extensions load early**, while **build extensions load later**. Ordinary plugins provide goals executed by Maven via CLI or lifecycle.

| Criterion | Ordinary Plugin | Build Extension | Core Extension |
| --- | --- | --- | --- |
| Used to | Run a task like compile, format, package, scan | Add components/mechanisms for project, packaging, lifecycle, or plugin | Add/alter Maven components at startup/core level |
| Common declaration | `<build><plugins><plugin>...` | `<build><extensions>...` or plugin `<extensions>true</extensions>` | `.mvn/extensions.xml`, `-Dmaven.ext.class.path`, appropriate JVM/Maven install config |
| Timing | Per goal/phase | While processing build model/project | Early in Maven startup/session |
| Classloader | Plugin realm with Maven API and plugin deps | Build extension realms/project realm | Core extension realm/API exposure tied to Maven Core |
| Impact capability | Goal + code executed by plugin | Can alter project behavior and plugin integrations | Can participate in/hook core-level behavior |
| Operational risk | Still has process privileges, yet narrower activation scope | Higher when affecting multiple goals/modules | Highest when breaking bootstrap or altering core behavior |
| Common rollback | Remove execution/change plugin version and rebuild | Remove `<extensions>` or `extensions=true` in a project copy | Remove `.mvn/extensions.xml`/global loading in test env, restart Maven |
| When justified | Existing goal fits within a phase | Genuinely must supply a build extension contract | Must provide an early component neither plugin nor build extension can satisfy |

**Do not read that table as an "OS privilege ladder" enforced by Maven.** Both plugins and extensions are **code executed inside the Maven process**, able to access files/network/credentials whenever the host environment permits. Classloader isolation primarily manages **class and API visibility**, not security sandboxing.

### 2.1. Cases Where a Plugin Suffices

- Generating configuration files from properties.
- Packaging, archiving, checksumming, or emitting reports.
- Registering source/resource roots via an appropriate plugin goal.
- Running code generation during the lifecycle.
- Analyzing dependencies, checking licenses, vulnerabilities, or formatting.
- Creating a build marker inside `target/`.

These actions can usually be handled by a plugin goal bound to the right phase, **without touching Maven bootstrap**.

### 2.2. When a Build Extension Is Justified

- A plugin must supply a **custom packaging/lifecycle mapping**, not merely run a goal after the model is built.
- The project needs deep integration with the Maven project class realm or Maven-supported extension points.
- Part of the build must be recognized by Maven **before ordinary goals are sufficient to do the work**.

Inspect the artifact's documentation, because a plugin may implement extension features even when users only need certain goals and do not need `<extensions>true</extensions>`.

### 2.3. When a Core Extension Is Justified

- Must intercept Maven execution **early**, e.g., core components, lifecycle participants, or special transport/resolver integrations.
- Organization-wide integration requirement across many projects with a clear owner.
- An API/extension point that ordinary plugins cannot reach at the required time.

**A "whole-build" change does not automatically require a core extension.** Sometimes a parent POM, settings/mirror, CI step, or Maven plugin suffices. The earlier a feature loads, the higher the review and rollback bar must be.

## 3. Three Non-Equivalent Ways Extensions Are Loaded

### 3.1. Core Extension via `.mvn/extensions.xml`

A project can declare a core extension using:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<extensions xmlns="http://maven.apache.org/EXTENSIONS/1.0.0">
    <extension>
        <groupId>org.example.internal</groupId>
        <artifactId>approved-core-extension</artifactId>
        <version>1.2.3</version>
    </extension>
</extensions>
```

**This is a syntax example only; coordinates `org.example.internal:approved-core-extension:1.2.3` are not claimed to exist** and must not be copied into an active lab. Adding this to `.mvn/extensions.xml` and running Maven will cause Maven to attempt resolving it **before executing goals** and fail immediately if absent.

The contents of `.mvn/extensions.xml` are **executable build input**: PRs modifying it require security review on par with PRs modifying CI scripts or critical parent POMs.

### 3.2. Core Extension via `maven.ext.class.path`

A Maven invocation can receive a JAR via:

```bash
mvn -Dmaven.ext.class.path=/path/to/approved-extension.jar validate
```

This command **only illustrates the interface**; no real JAR exists at that path. Files passed via `maven.ext.class.path` must have verified provenance, bytes, and compatibility; this is not a harmless "log level" option.

Because it can be supplied via command line or environment, inspecting a project's POM alone **is not enough** to know every extension loaded.

### 3.3. Core Extensions at Maven Installation or User Scope

Maven docs also describe:

```text
${maven.home}/lib/ext
```

and from Maven 3.10.0 onward, user/installation-level extension descriptors may exist:

```text
${user.home}/.m2/extensions.xml
${maven.home}/conf/extensions.xml
```

These paths and features depend on the **running Maven version**. On Maven 3.9.x, **do not rely on the new 3.10 user-level descriptor** as available. If running Maven 4, consult its version-specific docs.

**Risk:** extensions loaded outside the project repo can make developer machines behave differently from CI on the same commit/POM. When debugging "fails only on machine A," inspect the Maven installation, user scope, and CLI environment—not just `.mvn/extensions.xml`.

### 3.4. Build Extension at `<build><extensions>`

Illustrative POM snippet:

```xml
<build>
    <extensions>
        <extension>
            <groupId>org.example.internal</groupId>
            <artifactId>approved-build-extension</artifactId>
            <version>2.0.0</version>
        </extension>
    </extensions>
</build>
```

This is a **fragment**, not a runnable POM, with a hypothetical artifact. It represents a **project build-model** extension, loaded later than core extensions in Maven's lifecycle.

### 3.5. Build Extension via Plugin `<extensions>true</extensions>`

Another illustrative snippet:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.example.internal</groupId>
            <artifactId>custom-packaging-plugin</artifactId>
            <version>2.0.0</version>
            <extensions>true</extensions>
        </plugin>
    </plugins>
</build>
```

`extensions=true` **does not simply mean "enable the plugin"**; it tells Maven the plugin supplies a build extension. Do not add this flag to fix a missing-goal error if the plugin is not actually an extension.

### 3.6. `pluginManagement` Does Not Activate Extensions

Declaring versions/configs inside:

```xml
<pluginManagement>...</pluginManagement>
```

merely **manages defaults for plugins**. It does not execute plugins in `pluginManagement` nor turn them into core extensions.

Similarly, having a JAR in `<dependencies>` **does not** make it a Maven extension. Project dependencies, plugin dependencies, build extensions, and core extensions follow **different loading paths**.

## 4. Load Timing Determines Blast Radius

Simplified model:

```text
mvn starts
    |
    +-- Maven distribution / bootstrap
    |
    +-- Core extensions (.mvn/extensions.xml, CLI, env/installation)
    |     Can add or replace components/behaviors early
    |
    +-- Read model/settings, parent POM, active profiles, project reactor
    |
    +-- Build extensions and plugin extension integrations
    |
    +-- Resolve plugins/goals, lifecycle executions
    |
    +-- Plugin goals: validate -> compile -> test -> package -> verify ...
    |
    +-- Final artifacts, tests, CI evidence
```

This diagram **intentionally simplifies** internal Resolver/model builder steps and does not replace Maven's source code. It highlights **early-boot semantics**: if a core extension fails, goals in `validate`, tests, or Maven Enforcer **may never even get a chance to run**.

### 4.1. Why Enforcer Alone Is Not a Gate for Core Extensions

Suppose a POM has an Enforcer rule banning a plugin. That rule runs **once Maven has initialized enough to execute a goal**. Yet a core extension from `.mvn/extensions.xml` may already have loaded **before** that phase.

Therefore, **never** claim "we have `maven-enforcer-plugin`, so all core extensions are vetted before execution." You need **pre-build policy scanning** executed by the CI runner **before invoking Maven**, paired with an approved extension inventory and repository policy.

### 4.2. Classloaders Are Not a Security Sandbox

The Maven Classloading Guide describes realms such as Maven Core, Core Extensions, Project/Build Extensions, and Plugins. They manage:

- Class visibility.
- Maven API imports and exported packages.
- Version conflicts among plugin/extension dependencies.
- Component/service injection inside the Maven runtime.

Yet once Java extension code runs in the JVM, it can use `java.nio.file.Files`, sockets, process APIs, and environment variables with the **OS/process/container permissions** of the job.

**Maven selecting a different realm does not change filesystem or network permissions.** Real containment requires runner isolation, egress policies, secret separation, repository access controls, and reviewing executed artifacts.

### 4.3. Plugins Are Also Trusted Code

A narrower scope than an extension does not make a plugin automatically safe. A plugin goal can:

- Execute external tools or shell commands.
- Read credentials present in the job.
- Create/modify files and artifacts.
- Fetch external files over HTTP.
- Alter sources or generated resources.
- Leak sensitive information to logs or the network.

Thus **plugin-first** reduces coupling to Maven core and limits operational blast radius—**it is not a cryptographic guarantee that a plugin cannot cause harm**.

## 5. Maintenance Cost Model: Beyond Counting Lines of Java

An extension should be evaluated by total lifecycle cost:

```text
TCO ~ design + initial testing + Maven/JDK upgrades
    + dependency graph maintenance + CI/platform compatibility
    + developer/IDE support + incident investigation
    + release/rollback + credential, repo, and supply-chain governance
```

This is a **planning model**, not an official Apache Maven cost formula.

### 5.1. Relative Cost Matrix

| Cost Dimension | Maintained Existing Plugin | Custom Plugin | Build Extension | Core Extension |
| --- | --- | --- | --- | --- |
| Code/lifecycle integration | Low if available | Medium | Medium–high | High |
| Coupling to Maven internals | Usually lower with stable APIs | API-dependent | Higher | Usually highest |
| Maven/JDK matrix testing | Needed | Needed | More | Most |
| IDE/CLI onboarding | Easier | Needs goal/phase setup | Needs extension model management | Needs early startup/global injection handling |
| Classloader debugging | Possible | Possible | More frequent | Most complex |
| Security/review bar | Mandatory | Mandatory | Strict | Strictest |
| Blast radius | Per goal/module | Per goal/module | Project/reactor | Core/session; potentially many projects |
| Rollback | Remove execution/bump version | Remove execution/bump version | Edit POM build extension | Edit `.mvn`/installation before invoking Maven |

"High/low" indicates **design preference ordering**, not a hard metric. A small, well-maintained core extension can be more reliable than a poorly written custom plugin. Require real test evidence and clear ownership.

### 5.2. Hidden Costs

- An extension is committed to a repo yet **nobody maintains its compatibility matrix**.
- Old docs only tested Maven 3.6 and JDK 8 while CI moved to Maven 3.9/JDK 17.
- The extension relies on a specific Maven Core/Resolver version, and a Maven upgrade breaks class linkage.
- Different projects pin different extension versions, creating "snowflake builds."
- Developers must manually tweak Maven installations; onboarding suffers and IDE embedded Maven diverges.
- Builds stall for minutes during bootstrap before the first phase log even appears.
- Release runner secrets are exposed earlier than the policy gate itself.
- The extension breaks build reproducibility via network fetches, embedded timestamps, or altered cache state.
- Missing removal docs force engineers to hot-patch live production runner images.

This is why **widely shared extensions require dedicated owners and a release lifecycle like an internal product**.

### 5.3. Cost-Reduction Priority Rules

1. Use built-in Maven or CI features first.
2. Use an **existing maintained Maven plugin** with a pinned version.
3. If custom logic is needed, consider a custom goal/Mojo using **public plugin APIs**.
4. Use a build extension only when a project extension hook is truly needed.
5. Use a core extension only when you can explain **why plugins and build extensions cannot act early enough**.
6. Periodically review retiring extensions; capabilities needed in older Maven releases may now be built-in.

## 6. Maven/JDK Compatibility Does Not Mean Java Source Compatibility

A Java extension/plugin touches three version layers:

| Layer | Example | Risk |
| --- | --- | --- |
| Java bytecode/runtime | Classes compiled with `--release 17` | If Maven JVM runs older Java, `UnsupportedClassVersionError` |
| Maven Core/Plugin APIs | `MavenProject`, Resolver, Plexus/Sisu, Plugin API | API/DI/classloading changes cause `NoSuchMethodError`/lookup failures |
| Plugin/extension dependencies | Guice, SLF4J, Wagon, Resolver, ASM... | Class realm/version conflicts; changed bridge APIs |

A Java class compiling cleanly **does not prove the extension works across all Maven versions**. Conversely, compiling a Maven application with `--release 17` does not imply the Maven extension itself targets Java 17; it is a **separate artifact/JVM concern**.

### 6.1. Maven 3.9.x and Maven 4

Apache Maven recommends a three-step migration from Maven 3 to Maven 4:

1. Standardize Maven 3/JDK/toolchains and upgrade plugins accordingly.
2. Run compatibility tests on Maven 4 per current migration docs.
3. Adopt Maven 4–only features only after dropping Maven 3 support.

Maven 4 requires **JDK 17 to run Maven** and changes core/plugin APIs, dependency injection, and lifecycle defaults. Extensions relying on internal APIs or Maven 2–era integrations may break.

**Never claim all Maven 3 plugins/extensions are 100% compatible with Maven 4.** Check maintainer docs, inspect warnings, and test on the exact Maven distribution you plan to run.

### 6.2. Why Can "Unchanged Package Names" Still Break?

The same FQCN can change:

- Constructor or method signatures.
- Method return types or default behavior.
- Component injection bindings.
- Lifecycle timing.
- Classloader isolation rules or module visibility.
- Resolver transport/cache API contracts.

Compiling against version A and running against version B can throw binary linkage errors **even if the source compiles** on another classpath.

### 6.3. Plugin Validation Warnings

On supporting Maven versions, run:

```bash
mvn -Dmaven.plugin.validation=verbose -B verify
```

to inspect diagnostics for plugins using deprecated APIs or validation warnings for your Maven version. This **is not a cryptographic verification scanner**, and warnings do not cover all core extension compatibility issues.

If a POM's extension breaks bootstrap, Maven may never reach the stage that prints plugin validation warnings; inspect extensions independently.

### 6.4. `requireMavenVersion` Is Useful Yet Cannot Guard Early Bootstrap

A rule like:

```xml
<requireMavenVersion>
    <version>[3.9,4.0)</version>
</requireMavenVersion>
```

rejects Maven outside 3.9.x during the project lifecycle. It **cannot inspect extensions before they load**, so security reviewers still need preflight checks outside Maven.

### 6.5. Minimum Matrix Before Releasing an Extension

| Test Row | Maven | JDK | What to Verify |
| --- | --- | --- | --- |
| Primary dev | Org-standardized 3.9.x | 17 | Bootstrap, compile/tests, plugin outputs |
| Build without extension | Same version | 17 | Baseline/rollback comparison |
| Newer supported JDK | 3.9.x per support policy | 21 if org uses it | API/classfile/runtime compatibility |
| Candidate Maven major | Maven 4 release under evaluation | 17+ | Startup, APIs, DI, dependencies, lifecycle |
| Minimal network/cache | Maven 3.9/JDK 17 | 17 | Resolves extension from approved repository |
| Prefetched offline | Maven 3.9/JDK 17 | 17 | No unexpected external downloads |
| Multi-module reactor | Maven 3.9/JDK 17 | 17 | Shared state, threading/goal order |
| IDE delegate/embedded | IDE's Maven distribution | Per IDE setup | Model import + early extension behavior |

**Do not force every project onto JDK 21/Maven 4 immediately.** Align the matrix with your **supported environments policy**, and gather test evidence before enabling extensions on release runners.

## 7. Trust Scope: What Can an Extension See and Affect?

A qualitative threat matrix:

| Asset / Privilege | Plugin Goal | Build Extension | Core Extension |
| --- | --- | --- | --- |
| Project source/output | Accessible with Maven process permissions | Accessible | Accessible |
| Network egress | Possible if runner permits | Possible | Possible |
| Maven settings/credentials | Readable unless isolated | Readable | Readable |
| Repository resolution | Can affect via goal/config | Can integrate with project resolution | Can affect core/resolver very early |
| Plugin/component classloading | Via plugin realm/APIs | Via build extension realm | Via core extension realm/APIs |
| Impact before `validate` | Usually not needed for normal goals | Possible during model/build setup | **Yes, due to early loading** |
| Cross-project scope | If shared plugin or global CI logic | If applied broadly | Very broad if user/global extension |
| OS-sandboxed by Maven itself? | **No** | **No** | **No** |

**Do not interpret "accessible" as Maven endorsing private API hooks.** Exact interception capabilities depend on extension points, Maven version, and how realms expose components. From a security design standpoint, **any Java code loaded into the Maven process must be treated as execution-capable**.

### 7.1. Why Secret Injection Timing Matters

If a protected release job exposes a publishing token and signing key **at the start of the job**, a core extension loaded before Enforcer/QA runs can **potentially access environment secrets**. This is a structural risk regardless of whether a specific extension is malicious.

**Improved pattern:**

```text
Untrusted PR/build:
  - Maven clean verify
  - approved read-only dependencies
  - no signing keys or publishing tokens
        |
        v
Protected QA + artifact digest
        |
        v
Isolated signer:
  - receives only approved final bytes
  - does not launch project Maven with arbitrary extensions
        |
        v
Publisher:
  - scoped write token + approved repository
  - does not run untrusted extensions
```

Executing code from source/POM must always be treated as risky when secrets are present. **Separating jobs, runners, and credentials** matters far more than labeling an artifact a "plugin" vs. an "extension."

### 7.2. `.mvn/extensions.xml` Is Executable Build Input, Not Harmless Metadata

In code review, changes to this file can change:

- Which artifacts Maven resolves and executes.
- Maven Core components/behavior.
- Repository transports or model participants.
- Build startup failures and logs.
- Final outputs if the extension alters inputs/lifecycle.

Therefore `.mvn/extensions.xml` requires **authorized CODEOWNERS/reviewers** or equivalent policy enforcement, with approval rigor matching release workflow edits.

### 7.3. Repository Supply Chain

For Maven extension coordinates:

```text
groupId:artifactId:version
```

**Pinning a version is necessary but insufficient**. If upstream permits overwriting the same coordinates, bytes can still change. Enforce:

- Fetching only from approved repositories/mirrors.
- Recording actual SHA-256 and verifying trusted expected digests where required.
- Disallowing mutable release overwrites.
- Disallowing dynamic versions/SNAPSHOTs per release policy.
- Restricting upload permissions to extension namespaces.
- Maintaining SBOM/dependency inventories and vulnerability/license reviews.
- Monitoring maintenance/release cadence and security advisories for third-party extensions.

A SHA-256 fetched from the very same attacker-controlled repository **does not establish trust on its own**; expected digests/provenance must be anchored independently according to risk level.

### 7.4. Environment-Level Extension Injection

Beyond project `.mvn/extensions.xml`, audit:

```text
MAVEN_OPTS
JAVA_TOOL_OPTIONS
.mvn/jvm.config
.mvn/maven.config
-Dmaven.ext.class.path
${maven.home}/lib/ext
```

along with user/installation descriptors where supported by the Maven version. These items **are not all identical**: some are JVM args/agents while others configure Maven core extensions. Yet all are environment inputs that can alter builds.

**Never inspect only a single POM and claim to know all executable build code.**

## 8. Lab: Solving a Custom Build Step with a Plugin Instead of an Extension

Practical scenario: a team wants to print or write a marker so CI knows a standardized check ran. Because this runs at `validate`, it **does not need to alter Maven core**.

The lab below uses **Maven AntRun Plugin 3.2.0**, an existing plugin documented by Apache Maven. It writes `target/plugin-step.txt` with marker `plugin-step=ok`. The purpose is to illustrate a **plugin-first choice** separate from core extensions, not to recommend AntRun as the sole tool for every custom build step. AntRun can run Ant tasks, so **its code still requires review**.

### 8.1. Directory Tree

```text
extension-boundary-lab/
├── pom.xml
├── audit/
│   └── ExtensionAudit.java
└── src/
    ├── main/java/org/example/extcost/PolicyApp.java
    └── test/java/org/example/extcost/PolicyAppTest.java
```

**No `.mvn/extensions.xml` in the baseline**, no `<build><extensions>`, and no plugin `<extensions>true</extensions>`. The Java tool in `audit/` inspects config files and is not packaged into the JAR.

### 8.2. Complete Runnable `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>extension-boundary-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Extension Boundary Lab</name>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.5.1</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>org.example.extcost.PolicyApp</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.2.0</version>
                <executions>
                    <execution>
                        <id>write-build-policy-marker</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <mkdir dir="${project.build.directory}"/>
                                <echo file="${project.build.directory}/plugin-step.txt"
                                      message="plugin-step=ok"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>validate-local-toolchain</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9,4.0)</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                </requireJavaVersion>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

**Explanation:**

- `maven-antrun-plugin` is an **ordinary plugin goal** with execution ID and phase `validate`; no `<extensions>true</extensions>`.
- `<mkdir>` ensures `target` exists and `<echo>` writes the marker file. This is an illustrative action invoking no external shell commands.
- Maven Enforcer Plugin sets Maven 3.9.x and JDK 17+ bounds for the **lab**. When testing Maven 4, this rule intentionally rejects versions outside `[3.9,4.0)`; migration tests must use a **separate approved test fixture/policy** rather than relaxing release policy casually.
- `project.build.outputTimestamp` pins archive timestamps where plugins support it, though it does not by itself verify all build inputs.
- The release/runtime target is a JAR with the right main class; the AntRun marker at `target/plugin-step.txt` **is not automatically packaged into the application JAR**.
- A plugin goal can still fail if Maven cannot download the plugin from approved repositories, just like any plugin; that **does not** make it a core extension.

### 8.3. `src/main/java/org/example/extcost/PolicyApp.java`

```java
package org.example.extcost;

import java.util.Locale;

public final class PolicyApp {
    private PolicyApp() {
    }

    public static String normalize(String value) {
        return value == null ? ""
                : value.strip().toUpperCase(Locale.ROOT);
    }

    public static String message(String value) {
        return "EXTENSION POLICY: " + normalize(value);
    }

    public static void main(String[] args) {
        System.out.println(message(" plugin first "));
    }
}
```

The program uses only JDK 17, so the main JAR **needs no third-party runtime dependencies**. `String.strip()` exists since Java 11; `Locale.ROOT` avoids user-locale dependence during uppercasing.

### 8.4. `src/test/java/org/example/extcost/PolicyAppTest.java`

```java
package org.example.extcost;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class PolicyAppTest {
    @Test
    void normalizesWhitespace() {
        assertEquals("PLUGIN FIRST",
                PolicyApp.normalize(" plugin first "));
    }

    @Test
    void normalizesNull() {
        assertEquals("", PolicyApp.normalize(null));
    }

    @Test
    void buildsMessage() {
        assertEquals("EXTENSION POLICY: PLUGIN FIRST",
                PolicyApp.message("plugin first"));
    }
}
```

JUnit Jupiter is only in `test` scope. Surefire 3.6.1 discovers `PolicyAppTest` by convention and runs three test methods once dependencies/plugins resolve.

### 8.5. Running the Build

Inside `extension-boundary-lab/`:

```bash
java -version
mvn -version
mvn -B -ntp clean verify
```

Expected artifacts include:

```text
target/plugin-step.txt
target/classes/org/example/extcost/PolicyApp.class
target/test-classes/org/example/extcost/PolicyAppTest.class
target/surefire-reports/TEST-org.example.extcost.PolicyAppTest.xml
target/extension-boundary-lab-1.0.0.jar
```

Expected test summary line:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
```

These are **expectations derived from source**, not an observed execution log. Full Maven stdout varies by environment and versions.

### 8.6. Verifying the Plugin Ran

Linux/macOS:

```bash
cat target/plugin-step.txt
```

Windows PowerShell:

```powershell
Get-Content .\target\plugin-step.txt
```

Content includes the line:

```text
plugin-step=ok
```

Ant Echo may write line endings per runtime/plugin behavior, so check the **marker content** rather than guessing an exact checksum for the text file.

### 8.7. Running the Actual JAR

```bash
java -jar target/extension-boundary-lab-1.0.0.jar
```

**Exact stdout printed by Java main:**

```text
EXTENSION POLICY: PLUGIN FIRST
```

Maven JAR Plugin configures the right `Main-Class`, and the app needs only the Java runtime. Running this JAR **does not prove extensions are sandboxed**; this lab **loads no extensions** and solely contrasts plugin-based extensibility.

### 8.8. Why Is This Example Compelling?

Suppose the real requirement is "every build must emit a marker before compilation." A plugin goal at `validate` suffices. Replacing it with a core extension would mean:

- Maintainers must handle Maven bootstrap/classloader/extension lifecycles.
- A startup bug can stop the entire Maven session from launching.
- Security review must audit early-executing code running with CI process privileges.
- Larger compatibility matrix across Maven/JDK/IDE/repository transports.
- More complex rollback than dropping a single plugin execution.

**There is no commensurate return** when an ordinary goal solves the requirement.

## 9. Java 17 Tool Reading Extension Configs Without Starting Maven

When you need to inspect `.mvn/extensions.xml` **before** Maven has a chance to load extensions, use a standalone XML-reading tool built on JDK 17.

Below is the complete `audit/ExtensionAudit.java`. It:

1. Reads `pom.xml` directly using the JDK XML parser.
2. Counts `<build><extensions><extension>`.
3. Counts plugins with `<extensions>true</extensions>` directly under `<build><plugins>`.
4. If `.mvn/extensions.xml` exists, counts core extension entries.
5. Reports **no direct extension declarations** or **security review required**.
6. Exits with code `3` if any declaration requires review; usable as a preflight gate in a small lab.

### 9.1. `audit/ExtensionAudit.java`

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;

import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;

public final class ExtensionAudit {
    private ExtensionAudit() {
    }

    private static Document load(Path path) throws Exception {
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);
        factory.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false);
        factory.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        try (InputStream input = Files.newInputStream(path)) {
            return factory.newDocumentBuilder().parse(input);
        }
    }

    private static String local(Node node) {
        String name = node.getLocalName();
        return name == null ? node.getNodeName() : name;
    }

    private static List<Element> children(
            Element parent, String wanted) {
        List<Element> found = new ArrayList<>();
        if (parent == null) {
            return found;
        }

        for (Node node = parent.getFirstChild();
                node != null; node = node.getNextSibling()) {
            if (node instanceof Element element
                    && wanted.equals(local(element))) {
                found.add(element);
            }
        }
        return found;
    }

    private static Element child(Element parent, String wanted) {
        List<Element> matches = children(parent, wanted);
        return matches.isEmpty() ? null : matches.get(0);
    }

    private static String content(Element parent, String wanted) {
        Element match = child(parent, wanted);
        return match == null ? ""
                : match.getTextContent().trim();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java audit/ExtensionAudit.java PROJECT_DIR");
        }

        Path root = Path.of(args[0]);
        Document pom = load(root.resolve("pom.xml"));
        Element build = child(pom.getDocumentElement(), "build");

        int buildExtensions = children(
                child(build, "extensions"), "extension").size();

        int pluginExtensionFlags = 0;
        for (Element plugin :
                children(child(build, "plugins"), "plugin")) {
            if ("true".equalsIgnoreCase(
                    content(plugin, "extensions"))) {
                pluginExtensionFlags++;
            }
        }

        Path coreFile = root.resolve(".mvn/extensions.xml");
        int coreExtensions = Files.exists(coreFile)
                ? children(load(coreFile).getDocumentElement(),
                        "extension").size()
                : 0;

        System.out.println(
                "core-extension-entries=" + coreExtensions);
        System.out.println(
                "build-extension-entries=" + buildExtensions);
        System.out.println(
                "plugin-extension-flags=" + pluginExtensionFlags);

        boolean review = coreExtensions + buildExtensions
                + pluginExtensionFlags > 0;

        System.out.println(review
                ? "policy=REVIEW_REQUIRED"
                : "policy=NO_EXTENSION_DECLARATIONS");

        if (review) {
            System.exit(3);
        }
    }
}
```

**Intentional limitations:**

- The tool only counts **direct** declarations in the root POM and `.mvn/extensions.xml` at the given path.
- It **does not** resolve parent POMs, BOMs, active profiles, imported plugins, Maven user/global extensions, `maven.ext.class.path`, or Java agents.
- It does not verify versions, signatures, provenance, repository origins, or Java code inside artifacts.
- `NO_EXTENSION_DECLARATIONS` means **none of the three scanned declaration forms were found**, **not** "the Maven build is safe" or "no extensions exist anywhere."
- `REVIEW_REQUIRED` does not imply maliciousness; it simply raises a gate for an authorized reviewer.
- Disabling DOCTYPE/external entities in the XML parser prevents arbitrary XML expansion; this is defensive parsing, not a substitute for filesystem/CI trust isolation.

### 9.2. Running the Tool on the Baseline Project

Before creating `.mvn/extensions.xml`:

```bash
java audit/ExtensionAudit.java .
```

**Exact stdout:**

```text
core-extension-entries=0
build-extension-entries=0
plugin-extension-flags=0
policy=NO_EXTENSION_DECLARATIONS
```

Process exit code `0`. The baseline POM has `maven-antrun-plugin` and `maven-enforcer-plugin`, **yet both are ordinary plugins**, so `plugin-extension-flags=0`.

### 9.3. With an Extension in a Project Copy

If in a **review-only copy** you add `.mvn/extensions.xml` per section 3.1, running the standalone tool:

```bash
java audit/ExtensionAudit.java .
```

detects one core entry and prints:

```text
core-extension-entries=1
build-extension-entries=0
plugin-extension-flags=0
policy=REVIEW_REQUIRED
```

Process exit code **3**. **Do not run `mvn` on a copy containing hypothetical extension coordinates**, and never treat a passing POM scan as proof the runtime successfully loaded that extension.

### 9.4. Run the Preflight Scanner Before Maven, Never After

A simple CI workflow:

```bash
set -euo pipefail
java audit/ExtensionAudit.java .
mvn -B -ntp clean verify
java -jar target/extension-boundary-lab-1.0.0.jar
```

If the project contains an extension declaration, the tool exits non-zero and halts the shell **before invoking Maven**. This is a **simulated gate**; for projects using approved extensions, evolve from "deny all" to a **signed allowlist checking exact versions/digests/sources** rather than removing the gate.

If CI uses `mvn` itself to invoke the scanner, core extensions may already have loaded; **the whole point is running an independent JDK tool before Maven startup**.

### 9.5. Avoid Running the Scanner with Unnecessary Privileges and Secrets

The tool only reads files; it needs no access tokens or signing keys. Run it in a job **without release secrets** on a checkout with controlled trust boundaries. If the scanner code itself sits inside an untrusted PR, an attacker could edit the scanner or workflow to bypass the gate; in production, **supply the policy scanner from a trusted source independent** of the code under review.

## 10. An Extension's Compatibility Contract Should Be Documented Explicitly

An internal extension should publish:

```text
Extension identity:
  groupId / artifactId / exact version
  Source repository / release commit / source digest
  Artifact SHA-256 / signing identity
Supported Maven:
  tested 3.9.x distributions; candidate Maven 4 separately
Supported JDK:
  runtime Java 17; optional JDK 21 tests if supported
Extension loading:
  core via .mvn/extensions.xml OR build via POM
Required permissions:
  read-only repositories, no signer/publisher token
  network egress policy
Owner:
  team / backup maintainer / escalation path
Rollback:
  remove exact declaration in a controlled copy
  revert Maven runner image/config
Tests:
  unit, integration, multi-module, parallel, cold-cache, offline
```

This is a **schema template to fill in for a real artifact**, not claims about an existing extension.

### 10.1. Pinning the Maven Distribution Is Another Input

Maven Wrapper standardizes the Maven version used by a project. Yet because extensions load **before the Maven model runs**, they still depend on the Wrapper/CI's Maven distribution and Java runtime. When moving to Maven 4, Maven 3–compatible plugins do not guarantee core extension internals remain compatible.

Retain sufficient evidence:

```text
mvn -version
java -version
Project Git commit
extension GAV + digest
active .mvn descriptors
runner image / Maven distribution
repository origin / CI run
```

Do not record merely "Maven 3", because minor/patch versions can affect APIs and Maven Resolver behavior.

### 10.2. Extension Dependency Drift

An extension has its own transitive dependencies, such as loggers, JSON libraries, or transport clients. When:

- The extension version is unpinned.
- The repository manager allows artifact overwrites.
- Plugin/extension dependency graphs shift.
- A Maven upgrade changes Maven API/SLF4J/Resolver versions.

classloading or runtime behavior can change.

**Never try adding the same library to the project's `<dependencies>` to "patch" an extension's classloader.** Project dependencies and core/plugin/extension realms are separate; fix the extension artifact/dependency declaration or version compatibility per docs instead.

### 10.3. IDE Support Is a Separate Contract

An IDE may use embedded Maven, external Maven, import the Maven model via bespoke tooling, or delegate builds to Maven CLI. An extension that works on the CLI yet breaks IDE import requires checking:

- Which Maven distribution/JDK the IDE uses.
- Whether the IDE reads `.mvn/extensions.xml`/settings properly.
- Whether global extensions exist under user HOME.
- Whether classloading/Resolver APIs in embedded Maven differ.
- Whether switching the IDE to compatible external Maven solves it without altering internal extension code.

Never edit application code to work around an IDE Maven importer lacking extension support.

## 11. Testing Extensions: Unit Tests Are Insufficient

Because extensions hook into Maven classloading and lifecycle, unit-testing a Java class **does not prove it works inside a real Maven invocation**.

### 11.1. Four Testing Layers

| Layer | What It Checks | Example |
| --- | --- | --- |
| Java unit | Standalone logic, validation, parser/helpers | JUnit assertions |
| Mojo/component unit | Component behavior with injected deps/mocks | Maven Plugin Testing Harness |
| Maven integration | Launches real Maven against fixture projects/goals | Maven Invoker Plugin |
| Environment/CI E2E | Exact JDK/Maven, mirror, secrets boundary, multi-module, deploy | Isolated runner + artifact digest |

Apache Maven Plugin Testing Harness works for unit-testing Mojos; **Maven Invoker Plugin** executes real Maven projects for integration verification. For **core extensions**, tests must exercise **bootstrapping the extension itself**: mocking logic cannot reproduce startup failures accurately.

### 11.2. Positive Tests

- Baseline project with the extension works on the supported Maven version.
- Goals execute in order with accurate outputs and test counts.
- `mvn help:effective-pom` works if the extension interacts with model access.
- Multi-module builds produce expected per-module outputs.
- Offline builds succeed with prefetched cache and approved inputs.
- CI plugin/ext logs leak no secrets.
- Artifact SHA-256/reproducibility checks are not unexpectedly altered by the extension.

### 11.3. Negative Tests

- Non-existent extension or invalid version.
- JDK too old for classfile target.
- Maven major version outside supported range.
- Incompatible transitive library/classloader realm.
- Repository returns wrong artifact/checksum.
- Extension throws an error during startup or lifecycle hook.
- Running with `-T` when the extension holds non-thread-safe state.
- Extension declared in the wrong location (POM vs. `.mvn`).
- CI lacks network access yet the extension tries calling unapproved remote endpoints.

Negative tests must run in an **isolated fixture/runner**, never mutating production repositories or user-global Maven installations.

### 11.4. Do Not Assume Extensions Are Thread-Safe

Maven Reactor can run in parallel:

```bash
mvn -T 2 -B verify
```

An extension holding mutable static/singleton state or improper component scope can race, especially when multiple modules share it.

**Never claim Maven automatically isolates extension state per module.** Test concurrency, synchronize shared state properly, or restrict parallel builds by policy if the extension does not support it.

### 11.5. Never Use Snapshot/Test-Only Artifacts for Releases

If an extension version is `1.2.3-SNAPSHOT`, the same coordinates can resolve different binaries over time via metadata. Critical release pipelines must use exact approved release coordinates and verify bytes/origin. Any SNAPSHOT exception in development requires explicit retention and attestation controls.

## 12. Design Decision: When Is Writing an Extension Justified?

Complete this table in design reviews:

| Question | Required Answer |
| --- | --- |
| What behavior is desired? | Measurable behavior backed by tests |
| Can a plugin goal do it? | Which APIs/goals were evaluated and why they fall short |
| Why is that exact load timing required? | Before model? Before goals? Or only within a phase? |
| Is a public Maven extension point supported? | Explicit docs and Maven version |
| Who owns it? | Primary maintainer + backup + on-call path |
| Usage scope? | Single module, reactor, company-wide, or installation |
| Assets potentially affected? | Source, POM, artifacts, repo, CI secrets |
| How will it be tested? | Unit + Maven integration + matrix + negative tests |
| How to roll back if Maven fails to start? | Script/runner image/descriptor revert |
| How is dependency trust proven? | Approved repo, exact version, checksum/signature |
| Operational cost? | API upgrades, releases, CI latency, onboarding |
| Success criteria? | Zero regressions; measured build time and outputs |

If there is no solid answer for **"why a plugin is not enough"**, a core extension proposal **is not yet justified**.

### 12.1. Quick Decision Guide by Need

```text
Need a task at a build phase?
  -> Plugin goal; do not use an extension if sufficient.

Need new packaging or Maven-supported lifecycle mapping?
  -> Consider build extension / plugin extensions=true.

Need to alter core components before model/goals?
  -> Consider core extension only after architecture/security review.

Need convention sharing across repos?
  -> Check parent POM, settings, Maven Wrapper, CI policy first.

Need extra data in reports?
  -> Check plugin/reporting/CI steps first.

Need access control on secrets/repository ACLs?
  -> Use CI/IAM/repository manager; extensions do not replace authorization.
```

Never build fake authorization inside the Maven layer via an extension while real write/exec privileges remain exposed on the runner or registry.

## 13. Qualitative Risk Scorecard

Use this **qualitative** scale to prepare review discussions—never turn it into an automated "safety certification":

| Factor | Low | Medium | High |
| --- | --- | --- | --- |
| Load timing | Single goal | Build extension | Core startup |
| Blast radius | Single module | Reactor/project | Multi-repo / global runner |
| API coupling | Public stable Plugin API | Some component internals | Internal Maven Core/Resolver |
| Secrets exposure | No secrets | Read-only token | Publish/sign/admin tokens |
| Network scope | Offline/allowlist | Approved repositories | Unrestricted outbound egress |
| Provenance | Signed/verified immutable artifact | Pinned version, no digest | Dynamic/mutable/unknown upstream |
| Test coverage | Matrix + negative E2E | Unit + happy path | No integration tests |
| Rollback | Rehearsed one-file revert | Manual runner rebuild | Untested rollback |
| Ownership | Clear maintainer, SLA | Single person | Unowned |

**A single "High" rating in secrets or global injection warrants deep security review**, regardless of how small the extension is or how low other factors score. For example, a core extension running alongside a publishing token requires isolating secret boundaries first.

### 13.1. Cost-Analysis Example

A team wants to emit a `CI build marker` on every build:

- **Plugin:** POM binds a goal at `validate`, output is a clear file/console line, rollback is removing one execution.
- **Build extension:** must justify needing class realms and extension lifecycle; otherwise unnecessary.
- **Core extension:** early loading, high startup and security risk with no matching benefit.

**Choice:** plugin-first, as shown in section 8's lab.

Conversely, if you genuinely need a transport integration used by Maven core **before plugin resolution even begins**, a plugin goal **acts too late**. In that case a core extension has justification, yet still needs code/repository approvals, a compatibility matrix, and a tested rollback before rollout.

## 14. Version Changes and Rolling Upgrades in Practice

A safe operational process for organizations using extensions:

1. **Inventory:** catalog core/build/plugin extensions across repos and Maven installations.
2. **Assign owners:** designate who can approve versions/digests.
3. **Baseline:** capture Maven/JDK versions, artifact hashes, build durations, dependency graphs, and test counts.
4. **Isolate fixture:** test the new extension on a sample project without release tokens.
5. **Run integration matrix:** Maven/JDK/IDE/multi-module/cold-cache/parallel.
6. **Compare artifact behavior:** outputs/digests, logs, and repository requests.
7. **Canary:** deploy to a single repo/runner with easy revert.
8. **Progressive rollout:** expand by project group rather than enabling everywhere at once.
9. **Observe:** startup failures, build times, changed outputs, and unexpected egress.
10. **Rollback rehearsal:** remove the extension from runner/project config and confirm Maven starts again.
11. **Release:** only after policies/QA PASS and approval records exist.
12. **Retrospective:** update support matrix, docs, and owners whenever issues arise.

### 14.1. Why Must Core Extension Rollbacks Be Rehearsed First?

If Maven cannot start, even:

```bash
mvn help:effective-pom
```

can fail before printing the POM. You need a way to fix `.mvn/extensions.xml` or external runner config **that does not depend on Maven running**.

In editable repositories, land a rollback commit/PR removing the broken declaration. In CI, switch back to the prior runner image rather than manually hot-fixing Maven installations on live production runners.

### 14.2. Does "Disabling via Profile" Always Work?

**No** for `.mvn/extensions.xml` core extensions: they load early during startup, not inside a POM `<profile>` that can be toggled off after Maven starts.

Build extensions can be affected by effective POM/profile mechanics depending on configuration; test against your actual Maven version. Never rely on a conditional profile as your sole safety net for a broken core extension.

### 14.3. Use Test Branches Instead of Mutating Global Installations

When testing an extension upgrade, use:

```text
isolated CI runner
dedicated Maven distribution
temporary user home/settings
sample project checkout
approved artifact repository
```

instead of dropping experimental JARs into a shared `${maven.home}/lib/ext` used by developers or release agents. This limits blast radius and produces reproducible results.

## 15. Maven Repositories, Caching, and Supply-Chain Risk

### 15.1. Core Extensions Must Resolve Before Goals

If `.mvn/extensions.xml` points to an unresolvable artifact, Maven fails during bootstrap. When running:

```bash
mvn -o validate
```

Maven offline mode succeeds only if required extension artifacts and dependencies already exist in the local repository under valid resolution metadata. **Offline mode does not conjure missing JARs**.

### 15.2. `-U` Does Not Fix Compatibility

```bash
mvn -U validate
```

forces Maven to check metadata/SNAPSHOTs per rules, yet **cannot turn an extension compiled for Maven API A into one binary-compatible with Maven API B**. You need a compatible release or a rebuild against supported APIs.

### 15.3. Repository Managers Still Need Policy

An approved Maven repository manager handles upstreams, retention, immutability, credentials, and auditing. Yet a mirror alone does not prove extension bytes are trustworthy if overwrites are allowed or upstream artifacts go unreviewed.

**Especially for core extensions:** isolate approved namespaces/repositories and run review/digest verification **before Maven startup** when security policy requires it.

### 15.4. Where to Record Fingerprints/Digests?

Store a release approval record outside arbitrary caches:

```text
extension = org.example.internal:approved-core-extension:1.2.3
sha256 = <trusted digest of exact JAR bytes>
sourceCommit = <approved source commit>
maven = 3.9.x tested distribution
jdk = 17 tested runtime
signer = <verified identity if required>
ciRun = <trusted CI run ID>
approval = <record reference>
```

Values in angle brackets are **schema placeholders** that must come from real artifacts; never copy placeholders as evidence.

### 15.5. Do Not "Fix" Classloader Conflicts by Wiping All of `.m2`

A `NoSuchMethodError` can occur when an extension depends on a library/API version conflicting with Maven Core. Deleting the local cache may simply re-download **the exact same broken version**, or temporarily mask the bug if metadata differs. Investigate:

- Maven version and classloader realms.
- Exact extension GAV + dependencies and JAR digest.
- Stack trace and class origin.
- Minimal reproducible fixture.
- Involved versions of Maven Core, Resolver, SLF4J, and Sisu.

Use an isolated local repository for experiments instead of wiping shared caches.

## 16. Debugging Extension Errors Without Increasing Risk

### 16.1. `ClassNotFoundException` During Bootstrap

Possible causes:

- Extension artifact lacks a class required by its descriptor.
- Transitive dependency failed to resolve.
- Maven version changed class visibility/APIs.
- Maven class realm isolation or wrong package export.
- JDK/classfile version mismatch.

Identify **which class is missing, which code requests it, and which realm loads it**. Do not solve it by copying random JARs into `${maven.home}/lib/ext`.

### 16.2. `NoSuchMethodError`, `ClassCastException`, `LinkageError`

Linkage errors often stem from binary-incompatible Maven APIs or dependencies. For example, compiling against an API version with a method missing in an older Maven runtime; even when class names match, bytecode invokes an incompatible signature.

Checklist:

```text
first failing stack-trace frame
extension GAV/version/digest
Maven distribution version
JDK runtime version
extension dependency/tree/release notes
realm/classloading diagnostics if available
maintainer compatibility matrix
```

Do not pass `-DskipTests` to fix a core extension bootstrap failure; tests haven't even started running yet.

### 16.3. Component Lookup/Injection Failures

Core/build extensions add components to the DI container/model. If component names or annotations/DI integration change across Maven versions, an extension may fail to instantiate components.

Cross-check Maven extension authoring APIs and migration notes—especially Plexus/Sisu/JSR-330 changes when preparing for Maven 4.

### 16.4. Maven Passes on CLI Yet Fails on IDE Import

Check:

```bash
mvn -version
```

and IDE toolchain/settings. If the IDE uses a different embedded Maven or JDK, classloading can diverge. Never change application business code to fix an IDE extension startup mismatch. Test pointing the IDE to the external Maven distribution supported by the plugin/extension.

### 16.5. Maven `-X` Is Helpful Yet Logs Sensitive Data

```bash
mvn -B -X validate
```

prints bootstrap, classloader, and repository diagnostics. However, debug output can expose internal paths, repository URLs, and environment metadata. Always **redact** before sharing. Never enable `-X` in release CI and publish logs openly when secrets are present.

### 16.6. Multi-Module Fails Only Under `-T`

An extension sharing mutable state via singletons or static fields can race during parallel reactor execution:

```bash
mvn -B -T 2 verify
```

Compare single-threaded baselines against parallel runs to isolate it. Do not treat raising thread counts as "free speed" when extensions lack a verified concurrency contract.

## 17. Recording Performance Trade-Offs

A Maven core extension can load and prepare components at startup, whereas plugin executions normally incur cost only on invoked goals. Actual speed depends on implementation, network, caching, module counts, plugin executions, and toolchain.

**Measure empirically:**

- Maven startup time.
- Time to first lifecycle goal.
- Total `clean verify` wall-clock time.
- Extension/plugin artifact resolution time.
- Count of remote repository calls.
- CPU/memory allocation and GC pressure.
- Parallel reactor behavior.
- Cold-cache failure frequency.
- Artifact digests/sizes if the extension affects generated outputs.

### 17.1. Testing Baseline vs. Candidate

On the same clean runner:

```text
A: Maven 3.9.x/JDK 17 without extension
B: Maven 3.9.x/JDK 17 with candidate extension
```

Hold constant:

```text
same Git commit
same settings/repositories
same Maven/JDK
same goals/profiles
same warm/cold cache policy
same build/test targets
```

Run multiple trials, compare medians/distributions rather than a single sample. If the candidate builds faster yet alters artifact hashes outside spec, it **is not an acceptable optimization**.

### 17.2. Avoid Hiding Network Latency in Startup

An extension calling a remote API at startup can slow down or hang every `mvn validate` when the network fails. Unless genuinely required at early startup, move the work to a plugin goal or CI step with explicit retries, timeouts, and exit policies.

When early remote calls are unavoidable, enforce:

- Bounded timeouts.
- Explicit fail policies; never swallow errors.
- Approved endpoints/egress rules.
- Never log secrets.
- Proper caching/invalidation and reproducible inputs.
- Observability and a rollback path.

## 18. Two Easily Confused Uses of "Global"

### 18.1. Parent POM Applying Plugins Across Projects

A parent POM can centralize:

```xml
<build>
    <pluginManagement>
        <plugins>
            <!-- shared versions/config -->
        </plugins>
    </pluginManagement>
</build>
```

This establishes **shared version/configuration conventions** without turning code into a core extension. It still requires security review since multiple projects inherit from it, though it does not automatically hook Maven bootstrap.

### 18.2. Global Core Extensions Across Builds

An extension installed at the Maven installation or user scope (where supported) can affect **many projects that never declared it** in their source repos. This creates a major reproducibility risk:

```text
Project source A + Maven env X -> build result A
Project source A + Maven env Y -> build result B
```

Identical commits/POMs under different Maven environments can produce different builds. Keep **build images, Maven distributions, user-home configs, and extension inventories** consistent across CI and developers when reproducibility matters.

## 19. Operational Lifecycle of an Internal Extension

### 19.1. Before Writing

- Confirm the use case cannot be solved with plugins, CI steps, or settings.
- Review Maven API docs, extension points, and maintainer release notes.
- Define the Maven/JDK support matrix.
- Security-review the privileges the code will have on runners.
- Define outputs/provenance and expected test behavior.

### 19.2. During Development

- Rely on public/stable APIs whenever possible.
- Pin dependencies and check licenses/vulnerabilities.
- Write unit tests + Maven integration fixtures.
- Avoid global mutable state, especially for multi-module and `-T`.
- Do not read release secrets inside extensions unless strictly required.
- Avoid unbounded network I/O at Maven startup.
- Do not modify the Maven installation or default user HOME while testing.

### 19.3. Before Release

- Build extension artifacts on trusted CI.
- Record exact GAV, source commit, and SHA-256.
- Run the committed Maven/JDK/IDE matrix.
- Test failure and rollback cases.
- Review runtime permissions and repository write scope.
- Publish release notes covering binary compatibility and config migration.
- Canary on a small subset of projects.

### 19.4. After Release

- Track Maven releases and major migrations.
- Patch vulnerabilities in transitive dependencies.
- Maintain bootstrap/triage documentation.
- Keep an owner/backup and incident support rotation.
- Retire extensions that are no longer needed or maintained.
- Periodically audit installed/global extension inventories on runners.

## 20. Runbook When Maven Suddenly Fails to Start

1. **Confirm blast radius:** all projects or one repo? Developer laptops, CI, or IDEs?
2. **Record Maven/JDK versions** and when failures started.
3. **Cut off secrets** to failing jobs until extension behavior is understood.
4. **Inspect `.mvn/extensions.xml`** via Git diff on a trusted runner/checkout, without running Maven to "read" it.
5. **Check Maven installation/user/global extension scopes** for the actual Maven version.
6. **Identify extension GAV/digest** and repository source.
7. **Reproduce in a minimal isolated fixture** without release tokens.
8. **Test a controlled rollback:** remove/revert the declaration or runner image in a copy and run baseline Maven.
9. **Compare stack traces, classloaders, and API versions** to locate incompatibilities.
10. **Recover** using an approved version or by removing the extension.
11. **Re-run `clean verify`, checking outputs, tests, and SHA-256** on fresh artifacts.
12. **Update regression integration tests** and the release support matrix.

Never edit project source, wipe all of `.m2`, or loosen CI registry permissions to "work around" an unexplained core extension failure.

## 21. Symptom-Based Troubleshooting

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Maven fails before `validate` | Core extension bootstrap/resolution error | Inspect `.mvn/extensions.xml`, startup stack |
| "Unresolveable extension" | GAV/version/repository/offline cache | Check approved mirror, exact GAV |
| `ClassNotFoundException` in extension | Missing class/dependency/realm export | JAR contents, classloader docs |
| `NoSuchMethodError` after Maven upgrade | API/runtime version mismatch | Matrix + Maven release notes |
| `ClassCastException` between Maven components | Class realm/API incompatibility | First failing stack frame |
| Plexus/Sisu component fails to instantiate | DI integration changed | Extension authoring API/migration |
| CLI passes yet IDE import fails | Different Maven/JDK/embedded version | Align IDE external Maven |
| Fails only in CI | Different runner image/settings/global ext | Compare extension inventories |
| Build uses different artifact for same POM | Global core ext/repo override | Capture env, resolved graph, SHA |
| `-o` fails before compile | Extension uncached locally | Prefetch approved extension artifacts |
| `-U` does not fix error | Binary incompatibility | Upgrade/rebuild extension for right API |
| Maven 4 fails while Maven 3 passes | Changed APIs/DI/lifecycle | Migration matrix |
| Enforcer misses malicious ext | Ext runs before Enforcer | Pre-Maven scanner/approval |
| Extension contacts unknown host | Network code/compromise | Block egress, audit, revoke creds |
| Token leaked in logs | Extension/plugin logging bug | Revoke/rotate, review runner boundaries |
| `-T 2` fails while `-T 1` passes | Shared state/race | Thread-safety tests |
| Sudden startup slowdown | Ext fetches remote/waits on service | Measure bootstrap/timeouts |
| Artifact hash changes after adding ext | Codegen/resolution/packaging changed | Compare JAR/dependency inputs |
| Plugin does not run | Goal unbound/wrong phase | Effective POM/lifecycle |
| Plugin mistaken for build extension | Unneeded `<extensions>true` | Remove flag after review |
| Build extension does not activate | Wrong core vs. build descriptor | Check docs on loading path |
| Lost parent POM when loading ext | Different repository/POM resolution | Check repo origin/settings |
| Extension "pinned" yet bytes differ | Remote overwrite/cache | Trusted digest + immutable repo |
| Cannot roll back because Maven won't start | Using Maven goal to remove ext | Revert descriptor outside Maven |
| CI scan of `pom.xml` reports no extensions | Global injection/profile/parent unscanned | Full inventory + independent checks |

## 22. Self-Check Q&A

**1.** What is the primary difference between a plugin and a core extension?  
**Answer:** Plugins run goals during the lifecycle/CLI; core extensions load early and can integrate into core behavior.

**2.** Does `<extensions>true</extensions>` on a plugin merely enable execution?  
**Answer:** No; it declares the plugin as providing a build extension.

**3.** Which type uses `.mvn/extensions.xml`?  
**Answer:** Core extensions under Maven's corresponding mechanism.

**4.** Does `<build><extensions>` differ from `.mvn/extensions.xml`?  
**Answer:** Yes; build extensions come from the project model, distinct from early-loaded core extensions.

**5.** Does Maven's classloader isolation block OS-level file/network reads?  
**Answer:** No.

**6.** Can Maven Enforcer at `validate` block a core extension before it loads?  
**Answer:** Not guaranteed; pre-Maven policy scanning is needed.

**7.** Why do core extensions require strict security review?  
**Answer:** They execute early, can affect core/session behavior, and run with Maven process privileges.

**8.** Is an ordinary plugin goal inherently safe?  
**Answer:** No; plugins also hold process privileges and require source/permission checks.

**9.** When should you pick a plugin over an extension?  
**Answer:** When the task can run in a lifecycle phase/goal without touching bootstrap.

**10.** When is a build extension justified?  
**Answer:** When a project extension hook, custom packaging, or lifecycle integration is needed that ordinary goals cannot supply.

**11.** When is a core extension justified?  
**Answer:** When very early core integration is required and backed by design, security, and compatibility evidence.

**12.** What minimum runtime JDK does Maven 4 require?  
**Answer:** JDK 17 per current migration guidance.

**13.** Does compiling a plugin on Java 17 guarantee compatibility with every Maven version?  
**Answer:** No; Maven APIs/dependencies and runtime behavior matter too.

**14.** What does `NoSuchMethodError` after a Maven upgrade usually indicate?  
**Answer:** Binary/API incompatibility between compile and runtime versions.

**15.** Why might an IDE fail while Maven CLI passes?  
**Answer:** The IDE may use a different Maven distribution, JDK, classloading, or settings.

**16.** Can Maven 3.9.x be assumed to use user `.m2/extensions.xml` from Maven 3.10?  
**Answer:** Never assume; verify against the installed Maven version.

**17.** Can a single core extension alter behavior across multiple projects?  
**Answer:** Yes, if installed at user/installation scope or enabled across projects.

**18.** Does `pluginManagement` run plugin goals automatically?  
**Answer:** No; it manages default versions/configs.

**19.** Is a fixed GAV enough to guarantee trustworthy artifact bytes?  
**Answer:** Not if the repository permits overwrites; provenance, digests, and immutability are required.

**20.** Does `-o` guarantee an extension works?  
**Answer:** No; the extension and its dependencies must already exist in the local repo.

**21.** Can `-U` fix a `ClassCastException` caused by an API change?  
**Answer:** No; update versions/compatibility instead.

**22.** Why test with `-T`?  
**Answer:** To uncover shared-state and thread-safety bugs.

**23.** How is Maven Invoker Plugin helpful?  
**Answer:** It runs real Maven projects as integration test fixtures.

**24.** Are Plugin Testing Harness unit tests enough for a core extension?  
**Answer:** No; bootstrap, integration, and E2E tests are required.

**25.** Why must you have a rollback path that does not run Maven?  
**Answer:** Because a broken core extension can prevent Maven from starting at all.

**26.** Does a Java scanner reading `.mvn/extensions.xml` prove extension code is safe?  
**Answer:** No; it detects only a subset of declarations and does not replace trust review.

**27.** Why keep publishing/signing secrets out of PR builds?  
**Answer:** Plugins, extensions, and code from PRs run in the job process and could access those secrets.

**28.** What is the most common alternative to writing an extension?  
**Answer:** Built-in Maven/CI capabilities, existing plugins, or a custom Mojo using public APIs.

**29.** What if an extension has no supporting owner?  
**Answer:** Do not expand its adoption; find a replacement or establish ownership prior to rollout.

**30.** What summarizes an extension evaluation?  
**Answer:** Whether early loading is truly needed, who owns it, which Maven/JDK versions it supports, what privileges it receives, and whether tests, rollback, and digests are verified.

## 23. Decision and Operations Checklist

- [ ] Documented the target behavior and why plugins/CI alone fall short.
- [ ] Selected the right mechanism: plugin, build extension, or core extension.
- [ ] Avoided adding `<extensions>true</extensions>` just to "enable" a plugin.
- [ ] `.mvn/extensions.xml` covered by code review with an appropriate owner.
- [ ] Extension GAV and transitive dependencies pinned and approved.
- [ ] Maven/JDK runtime support matrix published.
- [ ] Maven 4 compatibility tested separately if migration is planned.
- [ ] Avoided internal Maven APIs when public extension points exist.
- [ ] Integration fixtures launch real Maven processes.
- [ ] Tested both multi-module and parallel builds if supported.
- [ ] Unit tests cover standalone logic and expected failure cases.
- [ ] Source repository policy, immutability, and SHA-256 verification defined.
- [ ] Signer/publisher tokens excluded from untrusted builds.
- [ ] Runner network egress and artifact read scopes restricted.
- [ ] Pre-Maven scanner inspects extension changes on trusted CI.
- [ ] Inventory maintained for project, user, and installation-level extensions.
- [ ] IDE and CI aligned on Maven distributions.
- [ ] `MAVEN_OPTS`, `jvm.config`, and `maven.ext.class.path` audited.
- [ ] Log redaction and auditing for extension-origin changes in place.
- [ ] Never advertise "classloader = sandbox."
- [ ] Timeouts and fail policies defined when extensions make remote calls.
- [ ] Measured baseline vs. candidate performance under identical conditions.
- [ ] Canary/progressive rollout used instead of company-wide flip.
- [ ] Rehearsed rollback works **without needing Maven**.
- [ ] CI records commit, Maven, JDK, and extension digest evidence.
- [ ] Verified real outputs and test counts after extension changes.
- [ ] Avoided manually editing Maven installations/global HOME on shared runners.
- [ ] Retired unneeded extensions through a formal process.
- [ ] Clear owner, backup, and incident-response SLA established.

## 24. References

1. [Apache Maven — Using Extensions](https://maven.apache.org/guides/mini/guide-using-extensions.html) — core/build extensions and declarations.
2. [Apache Maven — Configuring Maven](https://maven.apache.org/configure.html) — `.mvn/extensions.xml`, `maven.ext.class.path`, and user/installation scope by Maven version.
3. [Apache Maven — Maven Classloading](https://maven.apache.org/reference/maven-classloading.html) — Core, Core Extensions, Build Extensions, and Plugin class realms.
4. [Apache Maven — Guide to Maven Classloading](https://maven.apache.org/guides/mini/guide-maven-classloading.html) — export/visibility boundaries.
5. [Apache Maven — Starting with Maven 4](https://maven.apache.org/guides/mini/guide-migration-to-mvn4) — Java 17, upgrade path, and compatibility.
6. [Apache Maven — What's New in Maven 4](https://maven.apache.org/whatsnewinmaven4.html) — Maven API/plugin validation and notable changes.
7. [Apache Maven — Plugins Compatibility Plan](https://maven.apache.org/developers/compatibility-plan.html) — minimum Maven/JDK requirements for plugin versions.
8. [Apache Maven AntRun Plugin 3.2.0 — Usage](https://maven.apache.org/plugins/maven-antrun-plugin/usage.html) — `antrun:run` goal and `<target>` Ant tasks.
9. [Apache Maven Enforcer Plugin 3.6.3 — `enforcer:enforce`](https://maven.apache.org/enforcer/maven-enforcer-plugin/enforce-mojo.html) — `validate` lifecycle.
10. [Apache Maven Enforcer — Require Maven Version](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html) — version range toolchain policies.
11. [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html) — goals, plugin version pinning, executions.
12. [Apache Maven Invoker Plugin](https://maven.apache.org/plugins/maven-invoker-plugin/) — Maven integration test projects.
13. [Apache Maven Plugin Testing Mechanism](https://maven.apache.org/plugin-testing/maven-plugin-testing-harness/faq.html) — Mojo unit tests vs. Maven Invoker integration.
14. [Apache Maven Plugin Tools — Java Annotations](https://maven.apache.org/plugin-tools/maven-plugin-plugin/examples/using-annotations.html) — custom Mojo authoring APIs.
15. [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html) — output reproducibility/binary evidence.
16. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html) — repositories/mirrors/credentials.
17. [Java SE 17 — Java Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html) — Java 17 source-file execution.
18. [Java SE 17 — XMLConstants](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/XMLConstants.html) — external XML resource access restrictions.

**Conclusion:** Maven extensions expand what builds can do, yet also increase **coupling, maintenance cost, compatibility matrices, and trust scope**. **Prefer a plugin goal when behavior only needs to run at a specific phase**; choose a build or core extension only when technically justified by extension points or load timing. Classloaders are not security sandboxes. Before rollout, **pin and verify artifacts, test across the Maven/JDK matrix, keep secrets out of untrusted builds, run pre-Maven scanners, and keep a rollback path independent of Maven startup**.