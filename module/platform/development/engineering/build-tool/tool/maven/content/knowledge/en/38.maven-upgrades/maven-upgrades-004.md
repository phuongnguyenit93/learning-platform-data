# Distinguishing Maven Runtime Upgrades from POM Model Upgrades

## 1. Two Different Upgrades That Should Not Be Done Simultaneously by Reflex

When a team says "upgrade from Maven 3 to Maven 4", that sentence can refer to **two distinct pieces of work**:

1. **Upgrading the Maven runtime**: replacing the Maven executable/distribution from Maven 3 to Maven 4. Maven 4 reads the POM, constructs the effective model, resolves artifacts, and invokes plugins. During this stage, `pom.xml` **can still keep `modelVersion=4.0.0`**.
2. **Upgrading the POM model**: changing the Build POM in the repository from **model 4.0.0 to model 4.1.0** to use new declarative syntax: `root="true"`, `<subprojects>`, parent/subproject inference, `bom` packaging, and Maven 4-only features. **Maven 3 cannot build a source POM with model 4.1.0**.

Changing the runtime and changing the POM model are not the same transformation. They have different verification schedules, compatibility criteria, risks, and rollback paths. Apache Maven recommends a three-step progression: prepare the project on recent Maven 3; run Maven 3 and Maven 4 in parallel with minimal changes; only after dropping Maven 3 builds should you adopt Maven 4-specific POM features.

**Core principle:** do not change `<modelVersion>4.0.0</modelVersion>` to `4.1.0` just because `mvn --version` now shows Maven 4. And do not expect changing `modelVersion` in Git to automatically install Maven 4 on laptops, IDEs, and CI.

This lesson belongs to **Maven Upgrades** in Build Tool Maven; the goal is to understand the boundary between the Maven executable, Maven model, Java JDK, plugins, and the published artifact POM, and then organize an evidence-backed migration.

## 2. Six Version Axes to Distinguish

| Axis | Source of Truth | Example | Meaning |
| --- | --- | --- | --- |
| Maven runtime | `mvn --version` or Maven Wrapper distribution | Maven 3.x / Maven 4.x | Engine running lifecycle, Resolver, plugins, model validator |
| Maven POM model | `<modelVersion>` in `pom.xml` | `4.0.0` / `4.1.0` | Structure and semantics of the Build POM |
| Maven project version | `<version>` of project/parent | `1.0.0` / `1.1.0` | Version in artifact GAV |
| JVM running Maven | Java reported by `mvn --version` | JDK 17 / JDK 21 | JVM executing Maven core and plugin code |
| Product Java target | `maven.compiler.release` or `<release>` | 8, 11, 17, 21 | Java language/API/classfile compatibility |
| Plugin version | `<build><plugins>` / `pluginManagement` | Compiler Plugin 3.14.0 | Plugin implementation/API/runtime requirements |

A project can run **Maven 4 on JDK 17**, have **POM model 4.0.0**, publish **artifact version 1.0.0**, and compile code **targeting Java 11**. Those four numbers do not contradict each other.

### Example of Reading a POM Correctly

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example.maven</groupId>
    <artifactId>hello-service</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
</project>
~~~

- `modelVersion=4.0.0`: POM model, **not** Maven runtime 4.
- `version=1.0.0`: GAV, not JDK version.
- `maven.compiler.release=17`: Java target, does not require POM model 17.
- `mvn --version`: the Maven executable/JDK actually in use, **which cannot be fully inferred from this POM snippet**.

## 3. Basic Compatibility Matrix

| Maven Executable | Source Build POM Model | Building from Source Supported? |
| --- | --- | --- |
| Maven 3 | 4.0.0 | Yes, with plugins/JDK meeting requirements |
| Maven 4 | 4.0.0 | **Yes**, this is the runtime-first path |
| Maven 4 | 4.1.0 | Yes, using Maven 4-specific features |
| Maven 3 | 4.1.0 | **No**, Maven 3 does not support the new model |

"Supported by POM model" does not guarantee the build will always PASS. Maven 4 can change validation, plugin behavior, lifecycle/Resolver, and minimum Java runtime. A model 4.0.0 project that previously PASSED on Maven 3 still needs **full verification on Maven 4**.

If the organization still has Maven 3 CI or plugins/tools requiring Maven 3 as the build engine, keep model 4.0.0 until those systems migrate. Switch to model 4.1.0 only after deciding to **stop supporting Maven 3 builds from source**.

## 4. What Does Upgrading the Maven Runtime Actually Change?

The Maven runtime is the `mvn` program or Maven distribution invoked by Wrapper. Changing the runtime can affect:

- POM parsing, interpolation, inheritance, profile activation, and validation severity.
- Dependency, parent, BOM, and plugin resolution via Maven Resolver.
- CLI options, logs, root directory detection, and reactor ordering.
- Lifecycle phases, custom goal executions, and multi-project build behavior.
- Plugin API compatibility; an old plugin may rely on unsupported Maven 2/3 internals.
- Maven core extensions, class realms, and plugin/extension dependency boundaries.
- Default behavior of plugins or lifecycle in certain cases.
- Java running Maven: **Maven 4 requires Java 17+** per official documentation.

Upgrading the runtime **does not automatically change**:
- Project `<version>` or GAV.
- Product `maven.compiler.release`.
- Java source code to JPMS.
- POM schema to 4.1.0.
- Pinned dependency/plugin versions, unless still relying on defaults/inheritance or changed build behavior.

### Check Runtime Instead of Guessing

~~~bash
mvn --version
java -version
javac -version
~~~

`mvn --version` is most important because it reports Maven and the **Maven process's** JVM. `java -version` or Project SDK in an IDE can differ when `JAVA_HOME`, PATH, Maven Runner JDK, or Toolchains differ.

## 5. Changing the POM Model Changes Source Syntax and Constraints

Maven 3 supports model 4.0.0. Maven 4 continues supporting 4.0.0 and adds model 4.1.0 for Build POMs.

Notable features in model 4.1.0:

1. `root="true"` attribute marking the root project.
2. `<subprojects>` and `<subproject>` replacing `<modules>` and `<module>`.
3. Automatic inference of parent `groupId`/`artifactId`/`version` from parent/project relationships.
4. Inference of dependency versions onto sibling subprojects when conditions are met.
5. New `bom` packaging distinguishing a Bill of Materials from a parent `pom`.
6. Maven 4 model and profile extensions.
7. New source directory declarations and build layout options.

**Not every Maven 4 runtime feature requires model 4.1.0.** Apache Maven explicitly notes that Maven 4.0.x can use model 4.0.0 when model-specific features are not needed.

Illustrative model 4.1.0 root POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.1.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.1.0 https://maven.apache.org/xsd/maven-4.1.0.xsd"
         root="true">
    <modelVersion>4.1.0</modelVersion>
    <groupId>vn.example.platform</groupId>
    <artifactId>platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <subprojects>
        <subproject>api</subproject>
        <subproject>service</subproject>
    </subprojects>
</project>
~~~

This is a **Maven 4-only structural example**, assuming `api/pom.xml` and `service/pom.xml` exist. Do not use it verbatim as the single-module runnable Java project later in this lesson.

### Do Not Edit with Global Find/Replace

A naive PR replacing every `4.0.0` string with `4.1.0` can:
- Accidentally alter unrelated artifact/plugin versions or URLs.
- Make namespace/`schemaLocation` inconsistent.
- Lose Maven 3 build compatibility unnecessarily.
- Mask unresolved plugin/JDK errors.
- Fail to verify the Maven 4-specific features actually used.

Change the model only after verifying the runtime migration, identifying needed features, and having a test matrix/rollback plan.

## 6. Maven 4 Needs JDK 17 to Run, Not to Force Apps to Target Java 17

Per Maven 4 documentation, **Java 17 is the minimum runtime to run Maven 4**. That is **different** from the Java level targeted by Compiler Plugin.

For example, you run Maven 4 with JDK 17, while the project has:

~~~xml
<properties>
    <maven.compiler.release>11</maven.compiler.release>
</properties>
~~~

With an appropriate compiler/JDK, Java sources compile to the Java 11 language/API platform. The Maven 4 runtime still executes on JDK 17.

Do not confuse:
- **Maven JVM JDK 17**: the build tool executes on Java 17.
- **Compiler `--release 11`**: the artifact targets Java 11 APIs/bytecode.
- **Runtime test on Java 11**: a separate required step if the app must run on Java 11.

`--release 11` does not automatically guarantee dependencies all contain Java 11-compatible bytecode. Use Toolchains and integration tests on the target runtime when needed.

**Never write `<modelVersion>17</modelVersion>`** to target Java 17. `modelVersion` has no Java language level meaning.

## 7. Three-Stage Upgrade Process

~~~text
A. PREPARE — Maven 3 and model 4.0.0
   Baseline PASS, pin plugin versions, eliminate warnings
                 |
                 v
B. RUNTIME TRIAL — Maven 4 and model still 4.0.0
   Same Git commit, POM, JDK, goals; test in parallel
                 |
                 v
C. POM MODEL MIGRATION — model 4.1.0 (optional)
   Only after agreeing to drop Maven 3 as builder
   Update POM features, review consumer compatibility
~~~

These three steps are officially guided in **Starting with Maven 4**. Specifically, you do not have to do C immediately after B completes.

Benefits of separation:
- Know whether a failure comes from **Maven 4 runtime** or **model 4.1.0**.
- Easy to roll back one change at a time.
- Easy to review plugin/JDK updates.
- Keeps Maven 3 CI working during the transition.
- Verifies Maven 3 consumers independently of Maven 3 build capability.

## 8. Stage A: Maven 3 Baseline and Inventory

On an approved checkout:

~~~bash
git rev-parse --verify HEAD
git status --porcelain=v1 --untracked-files=all
mvn --version
mvn -B -ntp clean verify
~~~

Record:
- Git SHA, working directory, dirty/untracked state.
- Maven 3 executable and JVM.
- Root POM, child modules, parents, imported BOMs, profiles/settings.
- Plugins and extensions; plugin versions/requirements.
- Actual test count run by Surefire/Failsafe, skipped/failed counts.
- Official CI Maven command and bound quality gates.
- JAR/WAR output, runtime smoke test, and artifact checksum when needed.
- Maven Wrapper version/config and IDE Maven Runner JDK.

You can export the effective model and active profiles:

~~~bash
mvn -B -ntp help:effective-pom -Doutput=target/effective-pom.xml
mvn -B -ntp help:active-profiles
~~~

If the parent POM fails to resolve, `help:effective-pom` can also fail; resolve parent/mirror issues first.

### Why Clean Up Warnings While Still on Maven 3?

Maven 4 has **stricter model validation**, and configurations that previously only warned may now be rejected. Examples:
- Duplicate plugin declarations in `<build><plugins>`.
- Invalid POM/plugin configuration.
- Legacy internal property references.
- Custom lifecycle phase bindings no longer supported the same way.

Fix the configuration properly rather than disabling validation to get a green build. Maven 3-compatible fixes should be completed before switching runtimes to reduce noise.

## 9. Stage B: Running Maven 3 and Maven 4 with POM 4.0.0

The goal is to change **only the Maven executable** where feasible.

Run A (terminal/workspace configured for Maven 3):

~~~bash
mvn --version
mvn -B -ntp clean verify
~~~

Run B (separate terminal/workspace configured for Maven 4):

~~~bash
mvn --version
mvn -B -ntp clean verify
~~~

**Two identical-looking `mvn` commands do not prove two different runtimes.** Verify `mvn --version` output in each environment. If using absolute paths, macOS/Linux typically uses `bin/mvn` and Windows uses `bin/mvn.cmd`; use real paths rather than assumed aliases.

Hold constant:
- Git commit and POM file content.
- JDK major/vendor when feasible.
- Active profiles, settings/mirrors, repositories.
- Maven goals, module selection (`-pl`, `-am`), and skip flags.
- Test environments and network policies.

Use a **separate workspace per Maven run** to prevent `target/`/generated outputs from overwriting each other. Separate local Maven repositories can isolate caches if disk/network budgets and policy allow, but record that clearly as an additional variable and evaluate its impact.

### Cross-Checking Evidence

| Metric | Maven 3 | Maven 4 | Interpretation |
| --- | --- | --- | --- |
| `mvn --version` | Actual Maven 3 | Actual Maven 4 | Runtime properly swapped |
| Git SHA + POM SHA | Original value | Original value | Identical source and model |
| `clean verify` | Exit code/log | Exit code/log | Compare lifecycle result |
| Surefire/Failsafe | Tests/skips/fails | Tests/skips/fails | Prevent passing via skip |
| Plugins | Goals/version | Goals/version | Spot compatibility differences |
| JAR/WAR | Manifest/runtime | Manifest/runtime | Final artifact behavior |
| Dependency graph | Resolved versions | Resolved versions | Check upstream divergence |
| SHA-256 | Digest | Digest | Not required to match by default |
| CI reports | Archived | Archived | Review/rollback evidence |

**JAR hashes do not automatically match** if the build is not configured for reproducibility or if Maven/plugins emit different timestamps, ordering, or metadata. Compare contents/API/runtime tests, and require exact digest equality only when reproducible builds are explicitly designed.

## 10. Maven Wrapper: Runtime Version Also Lives in CI and IDE

If the project has Maven Wrapper, it typically contains:

~~~text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
~~~

`distributionUrl` in wrapper properties determines which Maven distribution is downloaded/run. Changing that URL is a **runtime cutover**, not changing `modelVersion`.

Linux/macOS:

~~~bash
./mvnw --version
./mvnw -B -ntp clean verify
~~~

Windows PowerShell:

~~~powershell
.\mvnw.cmd --version
.\mvnw.cmd -B -ntp clean verify
~~~

These commands apply only when the project **already has a valid Wrapper**. When upgrading:
- Pin the Maven distribution per approved release/policy.
- Verify Wrapper scripts/config integrity.
- CI must invoke the Wrapper, not accidentally call a preinstalled `mvn` binary.
- IDE Maven Runner may use a bundled/external Maven; check it.
- Java JDK for Maven 4 must be 17+.
- Parent/BOM/plugin versions and repositories remain separate inputs.

**Maven Wrapper does not automatically pin the JDK.** Changing only Maven Wrapper while the CI image still has Java 11 will prevent Maven 4 from starting; changing to model 4.1.0 will not fix that either.

## 11. Plugin Migration Is Independent of the POM Model

A POM can remain model `4.0.0` yet still fail under Maven 4 because a plugin is incompatible with Maven core/API.

Apache Maven Compiler Plugin has a **3.x line compatible with Maven 3**, along with **4.x beta** requiring specific Maven 4 runtimes. For instance, Compiler Plugin 3.14.0 is a 3.x release usable during the Maven 3/Maven 4 trial stage; do not jump straight to Compiler Plugin 4.x beta while the project still needs Maven 3.

Example plugin fragment:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.0</version>
</plugin>
~~~

This snippet must be placed under `<build><plugins>` in a full POM. Other plugin versions have their own minimum Maven/JDK requirements; check **Plugin Details → System Requirements** and changelogs.

Distinguish:
- **Plugin version upgrade**: changes how compiler/tests/packaging execute.
- **Maven runtime upgrade**: changes Maven core/execution engine.
- **POM model upgrade**: changes the Build POM schema.
- **Java target upgrade**: changes language/API/classfile target.

A plugin error cannot be "cured" merely by changing `modelVersion`. And changing Compiler Plugin to 4.x does not install a Maven 4 binary.

## 12. Maven 4 Differences That Can Affect Builds Even with POM 4.0.0

| Item | What to Check |
| --- | --- |
| Duplicate plugin declarations | Maven 4 may fail where Maven 3 previously warned |
| Plugin API/internals | Old plugins or core extensions may fail to run |
| Root directory detection | Maven 4 encourages `.mvn` root marker or model root attribute |
| Lifecycle phase bindings | `pre-integration-test`/`post-integration-test` have execution-model changes |
| Multi-project reactor | Dependency order, failure recovery, custom build goals |
| Maven Resolver | Mirrors, repository metadata, negative cache/validation |
| Install/Deploy Plugin | Default `installAtEnd`/`deployAtEnd` changes in Maven 4 |
| Maven properties | Certain legacy internal properties deprecated/removed |

Per the migration guide, the old `pre-integration-test`/`post-integration-test` phases are replaced by **`before:integration-test`** and **`after:integration-test`** in Maven 4. If the project still builds with Maven 3, **do not mechanically write the new syntax into every 4.0.0 POM** before cutover; verify which phases/goals each runtime version understands.

Maven 4 documentation also notes defaults `installAtEnd=true` and `deployAtEnd=true` instead of prior behavior in some Maven Install/Deploy Plugin versions. **This does not make `mvn verify` automatically install/deploy.** It matters only when running phases/goals that write artifacts locally/remotely. Do not test `deploy` against a production repository without authorization.

## 13. Java 17 Example: Keeping One `4.0.0` POM for Both Runtimes

Build a single-module project to avoid confusion with POM 4.1.0:

~~~text
maven-runtime-compat-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/maven/RuntimeModelDemo.java
    └── test/java/vn/example/maven/RuntimeModelDemoTest.java
~~~

Requirements: JDK 17+, one Maven 3.9+ environment, one authorized Maven 4 environment, Maven repositories resolving plugin/JUnit dependencies. No Docker, database, or deploy repository.

### 13.1. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.maven</groupId>
    <artifactId>maven-runtime-compat-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.maven.RuntimeModelDemo</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Key points:
- XML namespace and `modelVersion` are both **4.0.0**, using no Maven 4-specific schema.
- Project GAV is `vn.example.maven:maven-runtime-compat-demo:1.0.0`.
- `maven.compiler.release=17` is the Java target.
- JUnit Jupiter is used only in test scope.
- Compiler/Surefire/Jar/Clean Plugin versions are pinned as a baseline.
- Jar Plugin sets `Main-Class` so `java -jar` runs.
- No `<distributionManagement>` and no `mvn deploy` needed.

This is a lesson POM; **it does not claim the versions are the latest**. If a Maven 4 RC/plugin combination in your test environment has an incompatibility, read the logs and pick a documented compatible plugin version. Do not change `modelVersion` to dodge a plugin failure.

### 13.2. `RuntimeModelDemo.java`

Create `src/main/java/vn/example/maven/RuntimeModelDemo.java`:

~~~java
package vn.example.maven;

public final class RuntimeModelDemo {
    private RuntimeModelDemo() {
    }

    public static int addExactly(int left, int right) {
        return Math.addExact(left, right);
    }

    public static String banner() {
        return "MODEL=4.0.0; TARGET_JAVA=17; RESULT=OK";
    }

    public static void main(String[] args) {
        System.out.println(banner());
        System.out.println("SUM=" + addExactly(5, 7));
    }
}
~~~

The banner is an **illustrative string constant**, not a measurement of the running Maven runtime. To know whether Maven 3 or 4 ran, check `mvn --version`.

### 13.3. `RuntimeModelDemoTest.java`

Create `src/test/java/vn/example/maven/RuntimeModelDemoTest.java`:

~~~java
package vn.example.maven;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class RuntimeModelDemoTest {
    @Test
    void bannerDeclaresModelAndJavaTarget() {
        assertEquals(
                "MODEL=4.0.0; TARGET_JAVA=17; RESULT=OK",
                RuntimeModelDemo.banner());
    }

    @Test
    void additionIsExact() {
        assertEquals(12, RuntimeModelDemo.addExactly(5, 7));
    }

    @Test
    void overflowFailsInsteadOfWrapping() {
        assertThrows(ArithmeticException.class,
                () -> RuntimeModelDemo.addExactly(
                        Integer.MAX_VALUE, 1));
    }
}
~~~

These are **three test methods**: banner message, addition, and overflow. `Math.addExact` throws `ArithmeticException` on int overflow. Surefire is configured to discover `*Test` classes; the `junit-jupiter` dependency provides the matching Jupiter engine.

### 13.4. Running the Baseline

In the Maven 3 terminal:

~~~bash
mvn --version
mvn -B -ntp clean verify
java -jar target/maven-runtime-compat-demo-1.0.0.jar
~~~

**Exact stdout of the `java -jar` command alone:**

~~~text
MODEL=4.0.0; TARGET_JAVA=17; RESULT=OK
SUM=12
~~~

When dependencies/plugin versions resolve, Maven `clean verify` compiles Java 17, runs three unit tests, and packages the JAR. `verify` **does not automatically install/deploy**.

In a **separate** Maven 4 terminal/workspace with the exact same source/POM, rerun the **exact same three commands**, recording `mvn --version` and results. Ideally both report 3 unit tests and identical runtime stdout. **Do not require identical line-by-line Maven console output or identical JAR SHA-256 hashes unless reproducible-build settings have been finalized.**

## 14. Verifying the Artifact and Java Runtime After Build

For the demo:

~~~bash
jar tf target/maven-runtime-compat-demo-1.0.0.jar
java -jar target/maven-runtime-compat-demo-1.0.0.jar
~~~

Look for entries:

~~~text
META-INF/MANIFEST.MF
vn/example/maven/RuntimeModelDemo.class
~~~

The JAR can run on a compatible Java 17+ runtime thanks to the main class and bytecode target 17. This **Java runtime test** is independent of the POM parser version: once the JAR is built, `java -jar` does not read the project's source `pom.xml`.

Do not confuse **resolving a dependency** with **executing bytecode**. A Maven 3 consumer can resolve a JAR published by Maven 4 yet fail at runtime if the JAR was compiled for a higher Java version than the consumer runtime.

### Comparing Checksums When Tracing Is Needed

Linux/macOS has `sha256sum` or `shasum -a 256` depending on OS:

~~~bash
sha256sum target/maven-runtime-compat-demo-1.0.0.jar
~~~

Checksums must be computed from real artifacts; there is no fixed hash in the documentation. Differing hashes between Maven 3 and Maven 4 **do not automatically indicate an error** if timestamps, archive order, manifest, or plugin metadata differ. When binary reproducibility is needed, configure and test that objective independently.

## 15. Build POM and Consumer POM Serve Two Different Roles

This is essential before migrating to model 4.1.0.

**Build POM** in Git contains:
- Build plugins, executions, source directories.
- Parent, properties/profiles, dependencies.
- Project-specific configuration needed for Maven to build the artifact.

**Consumer POM** is published/installed for downstream tools to resolve:
- GAV, dependencies, and relevant dependency management.
- Parent/BOM metadata required by publishing policy.
- Model parts needed by consumers, not necessarily all build details.

Maven 4 includes a mechanism to generate a consumer POM. Thus a **model 4.1.0 Build POM** can use Maven 4-only syntax, while **metadata for Maven 3 consumers** is converted back to model 4.0.0 when features allow.

### Distinguish Two Statements

- "A Maven 3 project can consume a dependency JAR built by Maven 4." → **Possible**, if artifact POM/bytecode/dependency graph are compatible.
- "Maven 3 checks out the source containing model 4.1.0 and builds that project." → **No**, Maven 3 does not understand model 4.1.0 Build POMs.

This is the difference between **consumer compatibility** and **builder compatibility**.

### Consumer POM Is Not Always Fully Flattened by Default

Per Maven 4 documentation, the POM seen by consumers is not necessarily fully flattened across all versions and packagings. Flattening is a separate policy/option; for example, the user property:

~~~text
-Dmaven.consumer.pom.flatten=true
~~~

When flatten is enabled, parent/build-only metadata may be processed/removed differently, though actual behavior still depends on Maven version, scopes, and packaging. For certain model-specific profiles, Maven may warn if it cannot safely convert down to consumer model 4.0.0.

**Do not claim Maven 3 consumers will definitely work just because a Maven 4 build PASSED.** Inspect the published artifact POM and test an independent Maven 3 consumer.

## 16. Root Detection: `.mvn` Is More Compatible Than `root="true"`

Maven 4 needs to locate the project root/top directory to support multi-project behavior and certain properties.

Two main approaches:
- Place a **`.mvn`** directory at the repository root. This is already supported by Maven 3.
- Add **`root="true"`** on a model 4.1.0 `<project>`. This is a Maven 4-only model feature.

During Stage B while maintaining compatibility, use the `.mvn` marker where appropriate instead of switching to model 4.1.0 just to silence a root directory warning.

The `.mvn` directory can contain Maven-specific config such as `maven.config`, `jvm.config`, or Wrapper files; **do not commit secrets**. If the team uses new directory properties like `${project.rootDirectory}` or `${session.rootDirectory}`, evaluate whether the project still needs to run under Maven 3.

Some legacy internal properties like `${executionRootDirectory}` and `${multiModuleProjectDirectory}` are listed in Maven 4 docs as deprecated/removed; check POMs/plugins using them before cutover.

## 17. `<modules>` and `<subprojects>` Are Not Java JPMS

Maven 3 typically uses:

~~~xml
<modules>
    <module>api</module>
    <module>service</module>
</modules>
~~~

Maven 4 model 4.1.0 has:

~~~xml
<subprojects>
    <subproject>api</subproject>
    <subproject>service</subproject>
</subprojects>
~~~

Both are **POM fragments** and must be placed inside a root `<project>` of the matching model. Maven 4 still supports `<modules>` for compatibility; `<subprojects>` is the new construct and `<modules>` is deprecated in model 4.1.0.

**Do not confuse a Maven subproject with Java 9 `module-info.java`/JPMS.** Changing the Maven XML tag does not turn an application into a named Java module or switch the classpath to the module path.

Maven 4 also supports subproject auto-discovery under certain conditions, such as parent `pom` packaging with no declared modules/subprojects list and direct subdirectories containing POMs. Do not assume every directory with a POM joins the reactor; verify via Maven output and the effective project graph.

## 18. Parent Inference and Sibling Dependency Versions

In model 4.0.0 with Maven 3, a child parent is typically declared as:

~~~xml
<parent>
    <groupId>vn.example.platform</groupId>
    <artifactId>platform</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
<artifactId>service</artifactId>
~~~

This is a **fragment inside a child POM**, not a standalone POM. For a sibling dependency `api`, Maven 3 generally needs a version from `dependencyManagement` or an explicit `<version>`.

In Maven 4 model 4.1.0, parent details can be inferred from the project structure, for example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.1.0">
    <modelVersion>4.1.0</modelVersion>
    <artifactId>service</artifactId>
    <parent/>
    <dependencies>
        <dependency>
            <groupId>vn.example.platform</groupId>
            <artifactId>api</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

**This is a Maven 4-only example inside an appropriate multi-project build**, not a standalone runnable POM. `api` must be a sibling project recognized by Maven 4 so its version can be inferred.

Do not copy `<parent/>` and versionless dependencies from model 4.1.0 into model 4.0.0 while CI still runs Maven 3. Even if Maven 4 release candidates accept some shorthand forms in model 4.0.0, **Maven 3 compatibility remains an independent verification criterion**.

## 19. BOM Packaging: Where Model 4.1.0 Provides Real Value

Maven 3 normally publishes a BOM as a POM artifact with `<packaging>pom</packaging>` and `<dependencyManagement>`. Maven 4 model 4.1.0 provides dedicated **`bom`** packaging.

Example Maven 4 BOM Build POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.1.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.1.0 https://maven.apache.org/xsd/maven-4.1.0.xsd">
    <modelVersion>4.1.0</modelVersion>
    <groupId>vn.example.platform</groupId>
    <artifactId>company-bom</artifactId>
    <version>1.0.0</version>
    <packaging>bom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

This is a **Maven 4-only example** and will not build under Maven 3. Maven 4 can generate a Maven 3-compatible consumer POM when installing/deploying the BOM via its POM conversion mechanism.

Notes:
- `packaging=bom` applies only to Build POM model 4.1.0 and later.
- Maven 3 consumers normally import a BOM via a dependency with `type=pom`, `scope=import` in `<dependencyManagement>`.
- `dependencyManagement` **does not automatically add** dependencies to the project classpath.
- If importing a BOM within the same reactor emits warnings or fails to resolve as expected, read Maven 4 docs on external BOM resolution.
- Only run publish steps to a staging/test repository if permissions and policy allow; never deploy to production from an exercise.

## 20. Using the Maven Upgrade Tool to Preview Recommendations Before Editing

Maven 4 release candidates include **`mvnup`** (bundled starting in RC builds), supporting `check` and `apply`. This is a **Maven 4** tool, not a command available in Maven 3.

Once you confirm your installation includes the tool:

~~~bash
mvnup --help
mvnup check --model-version 4.0.0
~~~

Target `4.0.0` assesses migration while staying on a Maven 3-compatible model.

Only after the team decides to adopt Maven 4-only features, inspect proposals:

~~~bash
mvnup check --model-version 4.1.0 --all
~~~

And **only in a branch/worktree authorized for file edits**:

~~~bash
mvnup apply --model-version 4.1.0 --all
git diff -- pom.xml
~~~

`apply` **can edit multiple POMs** across the reactor. Review the entire diff, preserve backup/version control, and do not run blindly on a shared workspace. `check` does not replace `mvn clean verify`; it is a migration analysis tool and does not verify plugin/test behavior.

**Maven Upgrade Tool does not install the Maven runtime for developers/CI**, nor does it prove consumer POMs are Maven 3-compatible. Those are two separate verifications.

## 21. Standard CI Matrix for Dual-Support Phase

~~~text
Reviewed Git SHA + POM model 4.0.0
                 |
       +---------+---------+
       |                   |
       v                   v
  Maven 3 runtime      Maven 4 runtime
  JDK 17+              JDK 17+
  clean verify         clean verify
       |                   |
       +---------+---------+
                 |
                 v
Compare test counts, plugin goals,
dependency tree, JAR behavior and CI logs
                 |
          +------+------+
          |             |
         PASS          FAIL
          |             |
          v             v
  Plan runtime cutover  Diagnose one difference
                 |
                 v
After Maven 3 retirement:
  Separate POM 4.1.0 PR + consumer tests
~~~

Each matrix job needs:
- Separate workspace, never cleaning the same `target/` concurrently.
- Real Maven/JDK logged.
- Same Git SHA/POM during the runtime comparison phase.
- Same profiles/settings/goals, or any difference documented and explained.
- Surefire/Failsafe reports, test counts executed, and skips.
- Packaged artifacts and smoke tests on the exact final artifact.
- No `-DskipTests`/`-DskipITs` used to pass a release gate.
- No deployment to production repositories in trial jobs.

**A passing `mvn validate` is not enough to claim Maven 4 compatibility**: code must compile, tests must run, resources/packaging must be valid, and required integrations must complete.

## 22. When Maven 4 Fails with POM 4.0.0: Read the True Cause

| Symptom | Cause Worth Checking | Do Not Do |
| --- | --- | --- |
| Maven 4 does not start | JDK below Java 17 | Arbitrarily change `modelVersion` |
| Duplicate plugin declaration fails | Duplicate POM structure | Disable validation |
| Plugin goal fails to load | Plugin/API/version incompatibility | Upgrade every plugin major at once |
| Lifecycle phase mismatch | Old pre/post phase bindings | Switch schema immediately without analysis |
| Parent/BOM fails to resolve | GAV/`relativePath`/repository/mirror | Delete all of `.m2` |
| Compiler `release` unsupported | JDK/Compiler Plugin | Skip unit tests |
| Surefire fails | Test assertions/fixtures/JDK | `-DskipTests` and call it PASS |
| Failsafe integration fails | Runtime service, packaged artifact | `-DskipITs` in release |
| Maven 3 fails on POM 4.1.0 | Maven 3 does not understand new model | Blame corrupted cache |
| Maven 3 consumer fails | Published POM metadata, parent/BOM, bytecode | Conclude no Maven 4 JAR can ever be consumed |

Every failure must reference the Maven goal, logs, effective POM, test reports, or related GAVs. Do not blame cache corruption simply because changing runtimes changed behavior.

## 23. Builder Compatibility Differs from Consumer Compatibility

A Maven 4 producer project can build with model 4.1.0 and emit a **model 4.0.0 Consumer POM** for downstream users. That does not allow Maven 3 to build the producer's own source Build POM 4.1.0.

How to verify consumer compatibility:
1. Maven 4 builds the producer from source model 4.1.0.
2. Install/publish to an **authorized test local repository or staging repository**.
3. Inspect the actual POM metadata received by consumers, not just source `pom.xml`.
4. Create a Maven 3 consumer depending on the exact GAV; run `mvn clean verify`.
5. Compare dependency graph, parent/BOM resolution, scopes, and runtime tests.
6. Verify Java bytecode target against the consumer's JDK.
7. Document whether the Consumer POM uses flattening, per Maven version/policy.

**Maven 3 resolving a dependency does not mean a Java 8 runtime can execute classes targeted for Java 17.** POM/build compatibility and Java binary compatibility are independent constraints.

## 24. Rollback: Different When Only Changing Runtime vs Already Changing Model

### If Only the Runtime Changed

While the POM remains model 4.0.0:
- Restore the approved Maven Wrapper/CI distribution.
- Keep XML model 4.0.0.
- Revert any Maven 3-incompatible plugin changes if present.
- Rerun Maven 3 `clean verify` and compare against baseline.

This is an engine rollback and typically has a smaller blast radius than a schema migration.

### If Model 4.1.0 Was Already Adopted

You cannot simply change the number `4.1.0` back to `4.0.0` if the POM uses:
- `root="true"`.
- `<subprojects>`.
- `<parent/>` and sibling version inference.
- `bom` packaging.
- Maven 4-only phase syntax/properties.

Returning to Maven 3 requires **restructuring/restoring explicit coordinates and versions**, reviewing parent/subprojects, and running Maven 3 tests. Use reviewed branch/commit rollback rather than global find/replace in a shared workspace.

## 25. Pitfalls to Avoid

1. **Maven 4 executable requires `modelVersion` 4.1.0.** False: model 4.0.0 remains supported.
2. **Changing `modelVersion` installs Maven 4.** False: you must update the binary/Wrapper/CI.
3. **`modelVersion` is the Java version.** False: Java target uses `release`.
4. **Maven 4 requires JDK 17 so all libraries must target Java 17.** False.
5. **Maven 4 reads model 4.0.0 so all old plugins will run.** Not guaranteed.
6. **Upgrading Compiler Plugin 4.x turns Maven 3 into Maven 4.** False, and causes incompatibility.
7. **POM 4.1.0 still builds with Maven 3.** False.
8. **Consumer POM is always fully flattened.** No, depends on policy/version.
9. **Maven 3 can never consume artifacts built by Maven 4.** False; check consumer metadata and Java target.
10. **Running `mvn install`/`deploy` is a harmless test.** They have local/remote side effects.
11. **Checking only `mvn clean verify` text without `mvn --version`.** You don't know the real runtime.
12. **Having a JAR file means all tests ran.** No, inspect Surefire/Failsafe reports.
13. **Changing parent, plugins, JDK, runtime, and model in one PR to save time.** Makes diagnosis much harder.
14. **Changing `<modules>` to `<subprojects>` means Java JPMS migration.** No.
15. **Identical SHA-256 is mandatory for every runtime comparison.** Only true when builds are designed to be byte-for-byte reproducible.
16. **Maven 4 source POM 4.1.0 is automatically compatible with every consumer.** Test the real published POM.

## 26. Self-Practice Exercises

**Exercise 1:** From the sample POM, identify `modelVersion`, GAV, Java target, Compiler Plugin version, and Maven executable version. Why does only the last item require `mvn --version`?

**Exercise 2:** Build the Java 17/JUnit 5 project in Section 13. Run Maven 3 `clean verify`, record the three test methods and exact `java -jar` stdout.

**Exercise 3:** Run the same model 4.0.0 POM on a Maven 4 runtime and compare outputs. Why was `modelVersion` not changed in this experiment?

**Exercise 4:** Compare Maven JVM JDK 17 with Compiler `release=11`. Must integration tests run on Java 11 if the product guarantees Java 11 compatibility?

**Exercise 5:** Write a Maven 3 `<modules>` fragment and a Maven 4 `<subprojects>` fragment; explain why this does not touch Java `module-info.java`.

**Exercise 6:** When Maven 4 reports a duplicate plugin declaration, explain why fixing the plugin declaration is better than switching to POM schema 4.1.0.

**Exercise 7:** Construct a model 4.1 parent/child fragment using `<parent/>`; what fields must Maven 3 declare explicitly if rolling back?

**Exercise 8:** Distinguish BOM packaging `pom` vs `bom`. Which POM artifact shape does a Maven 3 consumer need to import a BOM?

**Exercise 9:** Run `mvnup check --model-version 4.1.0 --all` in a test checkout. Why should `apply` only be considered after review?

**Exercise 10:** Design a Maven 3/4 CI matrix holding SHA/JDK/POM constant, storing test reports, plugin versions, artifact digests, and the first error.

**Exercise 11:** A Maven 3 consumer resolves a JAR built by Maven 4, yet Java 11 runtime fails. Could this be a `modelVersion` error or a bytecode target mismatch?

**Exercise 12:** Design different rollbacks for (A) changing only Maven Wrapper, and (B) having already adopted model 4.1 subprojects/inference.

## 27. Upgrade Decision Checklist

1. Distinguish Maven executable, POM model, project version, JDK, and plugin versions.
2. Record real `mvn --version` from each environment.
3. Maven 3 baseline `clean verify` passes on a specific Git SHA.
4. Plugin/core-extension inventory and compatibility assessment exist.
5. JDK running Maven 4 meets Java 17+.
6. Product Java target and runtime preserved per contract.
7. POM model 4.0.0 retained on the initial Maven 4 runtime trial.
8. Maven 3/Maven 4 runs use identical POM/source/goals/profiles.
9. Test counts, failures/skips, and artifact behavior cross-checked.
10. Duplicate plugins/warnings/legacy properties evaluated.
11. Custom lifecycle bindings inspected via logs.
12. Maven Wrapper, CI image, and IDE Maven Runner aligned.
13. `-DskipTests` not inadvertently used to turn the build green.
14. No `install`/`deploy` to unauthorized repositories.
15. Runtime rollback plan ready when only upgrading the Maven executable.
16. Team formally decides to drop the Maven 3 builder before switching to model 4.1.0.
17. Model 4.1 XML namespace and schema declared consistently.
18. Root/subproject/parent inference reviewed against real layout.
19. BOM packaging used only with consumer POM compatibility tests.
20. `mvnup check` precedes `apply`; source diff reviewed.
21. Published Consumer POM tested on downstream Maven 3 if needed.
22. Artifact Java classfile/API compatibility tested independently.
23. CI preserves logs, Git SHA, report counts, and provenance/digests when needed.
24. Maven 4 RC/GA release status checked via Apache Maven release history at deployment time, not inferred from examples.
25. Migration goal explicitly stated: **runtime cutover**, **POM model features**, or both in separate phases.

### Summary

**Upgrading the Maven runtime swaps the build engine; upgrading the POM model changes the syntax and expressiveness of the Build POM.** Maven 4 continues reading model 4.0.0, so you can upgrade the runtime and verify compatibility before adopting model 4.1.0. Change the Build POM schema only when Maven 4-only model features are needed and you are ready to retire the Maven 3 builder.

A third dimension is the **Consumer POM**: Maven 4 can publish metadata so Maven 3 can consume dependencies, yet that does not allow Maven 3 to build a 4.1.0 source Build POM. Verify consumer metadata, dependency graphs, and Java runtime behavior against real downstream projects.

Reliable roadmap: **Maven 3 baseline → Maven 4 running POM 4.0.0 → resolve runtime/plugin differences → cutover → optional POM 4.1.0 → downstream consumer tests**. Keep environments controlled, report exact tests run, and maintain a rollback path. Never use `modelVersion` find/replace or skipped tests as an upgrade method.

### Official References

- [Apache Maven — Starting with Maven 4](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html)
- [Apache Maven — What's New in Maven 4?](https://maven.apache.org/whatsnewinmaven4.html)
- [Apache Maven — Maven Releases History](https://maven.apache.org/docs/history)
- [Apache Maven — POM 4.0.0 Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Maven 4 Model Reference](https://maven.apache.org/ref/4-LATEST/api/maven-api-model/maven.html)
- [Apache Maven — Maven Upgrade Tool](https://maven.apache.org/tools/mvnup.html)
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/mavenwrapper.html)
- [Apache Maven — Maven Plugins Compatibility Plan](https://maven.apache.org/developers/compatibility-plan.html)
- [Maven Compiler Plugin — System Requirements](https://maven.apache.org/plugins/maven-compiler-plugin/plugin-info.html)
- [Maven Compiler Plugin — Java release target](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
