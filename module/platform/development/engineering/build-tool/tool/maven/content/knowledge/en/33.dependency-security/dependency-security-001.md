# Risks from Executable Code in Maven Plugins, Extensions, and Build Scripts

## 1. Why is "just running a build" also a security decision?

When receiving a Java repository from a colleague, an unreviewed pull request, or a project downloaded from the Internet, many people have the habit of immediately running:

~~~bash
mvn clean verify
~~~

This command does not simply "read XML and compile Java". Maven can **download and execute plugin code**, load **extensions**, invoke **external scripts or programs**, run **annotation processors**, start tests, or use logic configured in parent POMs and profiles. Some components run **even before the `validate` phase**.

Therefore, when inputs are untrusted, a build is a supply-chain risk activity: executable code in the build process may be granted the permissions of the running account to read files, access the network, modify the workspace, inspect environment variables, and affect caches or artifacts. The exact level of privilege depends on the operating system, container, runner, and isolation measures.

This Knowledge article belongs to the **Dependency Security** topic, focusing on **risks from executable code in Maven plugins, extensions, and build scripts** — that is, caring not only about application dependencies running in production, but also inspecting **the code permitted to run to produce the application**.

After this lesson, you will be able to:

1. Distinguish between runtime dependencies, Maven build plugins, plugin dependencies, core/build extensions, scripts, wrappers, and tests/annotation processors.
2. Identify points in the Maven workflow capable of executing code, especially those running very early.
3. Understand plugin resolution, `pluginRepositories`, parent inheritance, profile activation, and the Maven lifecycle.
4. Review a POM or pull request **statically before running Maven**.
5. Distinguish plugin version pinning, checksums, signatures, repository allowlists, sandboxing, and CI permissions.
6. Know how to restrict tokens, secrets, network, filesystem, and caches in CI for untrusted code.
7. Practice with Maven + Java 17 using a **plugin that only prints a harmless message** at the `validate` phase; observe what actually runs.
8. Write a policy for adding new plugins, extensions, wrappers, or build scripts.
9. Handle suspicious incidents without automatically test-running a suspect plugin on a high-privilege machine.
10. Know the limitations: Enforcer, `-o`, `-DskipTests`, or "BUILD SUCCESS" are **not** security sandboxes.

**Scope:** Maven 3.x, Java 17+, Java repositories using POM 4.0.0. Example plugin versions are pinned for illustration and are not assumed to be the latest or free of vulnerabilities. The lab section only performs harmless operations; it does not use payloads that steal information or call external servers.

## 2. Threat model: who controls the build inputs?

A Maven build can receive inputs from multiple trust boundaries:

~~~text
Git repository
 ├── pom.xml / parent POM / profiles
 ├── .mvn/extensions.xml
 ├── .mvn/maven.config / .mvn/jvm.config
 ├── mvnw / mvnw.cmd / wrapper properties
 ├── src/main / src/test / resources
 ├── build scripts / CI workflow
 │
 ▼
Maven executable + JVM + settings.xml
 │
 ├── repositories → Maven plugins + plugin dependencies
 ├── repositories → ordinary dependencies + annotation processors
 ├── core/build extensions → extend or alter the Maven runtime
 ├── lifecycle/goal executions → run build logic
 ├── tests / spawned tools → run other code
 │
 ▼
Build output (JAR/WAR/POM/SBOM/reports)
 │
 ▼
Cache / artifact repository / release pipeline
~~~

Not every component is dangerous; the issue is **the privilege level of the code**, its provenance, and whether an untrusted actor can alter what gets executed.

Some threat actors or error sources:

- Someone modifying a pull request to add an unapproved plugin execution.
- An account with permissions to modify a shared parent POM.
- A plugin/extension from a compromised repository or with a malicious version published.
- A plugin with a compromised transitive dependency.
- An uncontrolled repository mirror or a cache with substituted artifacts.
- Modified `mvnw` script, CI workflow, or JVM configuration file.
- A privileged pipeline checking out code from an untrusted pull request and providing secrets.
- A developer running an unfamiliar project on a machine containing SSH keys, cloud credentials, tokens, or release signing configurations.

**Typical risks:** reading secrets, making outbound network requests, replacing artifacts, writing to caches, modifying source or generated code, executing other processes, and producing a release that does not reflect the reviewed source. These capabilities stem from the general privileges of the process/build runner, not because "Maven has a built-in data-stealing feature" by default.

## 3. How does a plugin differ from an ordinary dependency?

### 3.1. Application dependency

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
~~~

This dependency is typically used on the compiler/runtime/test classpath according to its scope. Maven does not necessarily invoke methods of that library directly inside Maven's JVM just because it appears under `<dependencies>`. However, dependency code can be **executed when unit/integration tests use it**, or when other tools process it.

### 3.2. Maven build plugin

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.1.0</version>
        </plugin>
    </plugins>
</build>
~~~

This is a **configuration snippet**, without an execution yet. A Maven plugin contains Java classes/Mojos that execute build goals. When a goal is invoked directly or bound to the lifecycle, plugin code can run inside the Maven process or spawn a separate process, depending on the plugin.

**Security difference:** a plugin is not just a "library sitting inside the application JAR"; it is **build-tooling code**, typically carrying the filesystem/network permissions of the build process.

### 3.3. Plugin dependency

A plugin also has its own dependencies:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <dependencies>
        <dependency>
            <groupId>org.apache.ant</groupId>
            <artifactId>ant</artifactId>
            <version>1.10.15</version>
        </dependency>
    </dependencies>
</plugin>
~~~

This is a **snippet illustrating that a plugin has its own classpath dependencies**, not a change required in the runnable lab in section 10. Overriding plugin dependencies can alter the code a goal executes, even when the main plugin's `artifactId`/`version` remains unchanged.

Do not only review project-level `<dependencies>` and ignore `<build><plugins><plugin><dependencies>`. Scanners for runtime dependencies do not necessarily cover plugin dependencies; the build-time supply chain must be inventoried separately.

### 3.4. What can plugin code do?

Depending on the plugin, goals can:

- Compile Java, generate code, create resources, and read/write files.
- Run Ant tasks, Groovy/other scripting engines, or operating system programs.
- Download tools/binaries to build frontend/native artifacts.
- Start containers, services, or integration test environments.
- Call APIs or repository servers.
- Sign or upload artifacts when granted permissions and configuration.

Do not infer a plugin is malicious simply because it can run processes or access the network; legitimate tools need those capabilities too. What must be reviewed are **source/publisher, version, rationale for use, execution, configuration, privilege scope, and observable behavior**.

## 4. Where can Maven load executable code?

### 4.1. Plugin goal bound to the lifecycle

~~~xml
<executions>
    <execution>
        <id>safe-task</id>
        <phase>validate</phase>
        <goals>
            <goal>run</goal>
        </goals>
    </execution>
</executions>
~~~

If the `run` goal belongs to a declared plugin and the execution has a valid configuration, invoking `mvn validate` **can execute that goal**. Later phases such as `test`, `package`, and `verify` also pass through `validate` in the default lifecycle.

Do not assume that only `mvn package` runs scripts. An execution in `validate` can run **before compile/test**.

### 4.2. Goal invoked directly, outside the default lifecycle

For example:

~~~bash
mvn org.apache.maven.plugins:maven-antrun-plugin:3.1.0:run
~~~

This is an example of direct goal syntax; it requires an appropriate configuration to perform a useful task. A plugin goal does not need to appear in `<executions>` to be invoked from the CLI, Maven Wrapper, CI pipeline, or scripts.

### 4.3. Plugins inherited from a parent

A child module might not show an unfamiliar plugin in its own POM, yet still **inherit `build/plugins` or executions** from a parent POM. If the parent is published by another team, changing the parent version can alter the code/plugin logic across many modules.

Note:

- `pluginManagement` typically manages versions/configurations and does not automatically trigger an unused execution.
- `build/plugins` contains plugins/executions and can be inherited by child modules.
- Default lifecycle plugins are also invoked based on `packaging`/phase bindings.
- Profiles from POMs or settings can change plugins and repositories when activated.

After **static review and setting up a safe environment**, use the effective POM to inspect inherited configuration. Do not run `mvn help:effective-pom` on an untrusted project simply because the command name contains the word "help".

## 5. Core extensions are a more dangerous boundary than ordinary plugins

According to Maven documentation, extensions provide the ability to add or replace components of the Maven runtime, classloader, transport, or lifecycle behavior.

**Core extensions** are loaded early, before most ordinary project build logic.

Common registration methods:

- The `.mvn/extensions.xml` file in the project.
- The CLI JVM/Maven property `maven.ext.class.path` pointing to an extension JAR.
- Extensions installed in the Maven distribution according to the corresponding version mechanism.

The `.mvn/extensions.xml` file uses a structure containing the GAVs of core extensions:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<extensions xmlns="http://maven.apache.org/EXTENSIONS/1.1.0">
</extensions>
~~~

This is a **valid empty file to illustrate the XML shape**, registering no extensions. An actual file contains `<extension>` elements holding the `groupId`, `artifactId`, and `version` of the extension artifact; each coordinate must be evaluated based on its publisher and execution privileges.

### Build extensions

In addition to core extensions, Maven has **build extensions** declared in the POM, such as `<build><extensions>` or a plugin with:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <extensions>true</extensions>
</plugin>
~~~

**This is a snippet illustrating the `<extensions>true</extensions>` field, NOT a lab configuration or a recommendation to turn AntRun into an extension.** To use a real build extension, choose a plugin designed to support extensions rather than enabling the flag arbitrarily.

Build extensions and core extensions differ in load timing/classloader mechanism; do not lump all cases together under "plugins will only run at `package`".

### Why can't Enforcer block all core extensions?

The Maven Enforcer Plugin is itself a plugin/goal that runs during the lifecycle. **If an extension has already been loaded before Enforcer starts**, Enforcer cannot be treated as a sandbox preventing the extension from executing code from the beginning. Therefore:

1. Statically review extension files first.
2. Ensure the repository/extension artifact is allowed and has provenance.
3. Run the build in an environment without secrets/privileges if untrusted.
4. Only then use Enforcer as an additional guardrail.

### Maven runtime and machine-wide configuration

An extension can also be installed via the Maven installation or user environment. Therefore, the trust boundary is not just the Git repository; you must know the Maven distribution, `MAVEN_HOME`, environment variables, user settings, and the CI runner image.

**Do not conclude "a clean POM guarantees a clean Maven run"** if the JVM/Maven runtime and user-level extensions are misgoverned.

## 6. `.mvn/maven.config`, `.mvn/jvm.config`, and Maven Wrapper

The project `.mvn` directory can contain configuration committed alongside source code:

- `.mvn/maven.config`: CLI options passed when running Maven.
- `.mvn/jvm.config`: JVM arguments when the Maven launcher starts.
- `.mvn/extensions.xml`: core extension declarations.
- `.mvn/wrapper/maven-wrapper.properties`: Maven Wrapper distribution/wrapper settings.
- `mvnw` and `mvnw.cmd`: shell/Windows scripts used to launch Maven.

### `maven.config` is not just notes

Example of a benign configuration:

~~~text
--batch-mode
--no-transfer-progress
~~~

Maven 3.9+ parses each argument per line. These flags only affect output/interaction. However, a commit can modify the file to add **properties, profiles, or other Maven command behavior choices**. Inspect the diff before trusting.

Do not assume identical parsing of comments/multiple args across all Maven 3 minor releases: according to Maven documentation, Maven 3.9.0 changed the argument-splitting requirement, and Maven 3.9.3 added support for comments in `maven.config`.

### `jvm.config` affects the JVM before the plugin lifecycle starts

JVM flags can adjust memory, system properties, and **the ability to load additional JVM components**. If a change adds a JVM agent or custom classpath behavior, that is a security boundary change, not mere tuning.

Maven Enforcer at `validate` runs **after the JVM has already started**; it does not control code loaded from JVM startup configuration.

### Maven Wrapper is also repository code

The command:

~~~bash
./mvnw clean verify
~~~

on Linux/macOS, or:

~~~powershell
.\mvnw.cmd clean verify
~~~

on Windows can execute **repository-owned scripts** before the main Maven runtime operates. The wrapper can download a Maven distribution and, depending on the wrapper distribution type, wrapper JAR/source code.

Therefore, before running an unreviewed project, check:

- The diff of `mvnw`, `mvnw.cmd`, and wrapper properties.
- That `distributionUrl` points to a Maven source approved by the organization.
- When supported, `distributionSha256Sum` to verify the integrity of the Maven distribution.
- `wrapperSha256Sum` when the project uses the corresponding wrapper JAR type.
- That there are no unapproved download URL/redirect/script changes.
- That the CI image uses an official wrapper rather than blindly running a shell script from an unknown source.

**A checksum is only meaningful when the expected digest comes from a trusted channel.** If an attacker alters both the distribution URL and the checksum in the same PR, the two values matching does not prove the publisher is trusted.

## 7. Build scripts and external tools

Not every task that executes code belongs to a JVM plugin managed by Maven.

Some legitimate plugins perform functions such as:

- Maven AntRun Plugin executing Ant tasks.
- Exec Maven Plugin running a Java class or executable as configured.
- Frontend build plugins invoking Node/npm/yarn/pnpm.
- Docker/container build plugins starting external processes.
- Code generation plugins or annotation processors generating Java sources.
- Maven Invoker Plugin launching other builds for integration testing.
- Test runners running JUnit/test fixtures and auxiliary binaries/containers.

A POM change from "a plugin that generates files" to "a plugin that invokes an external tool" can significantly expand the privilege scope. Review should examine:

- Executable path/command and source of the binary.
- Whether arguments are concatenated from properties, branch names, PR titles, or environment variables.
- Working directory and files that can be modified.
- Environment variables passed to child processes.
- Network egress and build runner credentials.
- Process lifetime/cleanup when a build fails.
- Whether it runs on a dev machine, shared CI, or release runner.

**Plugins named `exec` are not the only dangerous ones.** Any plugin running Java inside the build process must be trusted; the plugin/goal name does not replace provenance checking.

### Scripts outside the POM

Files such as `build.sh`, `build.ps1`, pipeline YAML, and scripts invoked by CI can run before/after `mvn`. They can add flags, swap `settings.xml`, supply env secrets, change plugin repositories, or call upload tools.

You must review **the entire call chain**:

~~~text
CI workflow
  -> checkout action
  -> setup JDK/Maven
  -> build script
  -> mvnw / Maven
  -> extensions/plugins/tests
  -> publish/cleanup scripts
~~~

Pinning versions in `pom.xml` alone is insufficient if an external script downloads and executes a binary from an unpinned URL.

## 8. Distinguishing three execution stages

| Stage | Examples | Why it matters |
| --- | --- | --- |
| **Before Maven lifecycle** | Wrapper scripts, JVM options/agents, core extensions. | Enforcer and test gates have not run yet. |
| **During lifecycle** | Plugin goals at `validate`, `generate-sources`, `compile`, `test`, `package`, `verify`, `deploy`. | "Just building" still executes code, potentially with filesystem/network access. |
| **After or outside Maven** | CI scripts, artifact upload hooks, container promotion, report parsers. | Can use credentials or alter artifacts post-build. |

The Maven lifecycle is a task-orchestration mechanism, **not** a sandbox boundary protecting the machine.

### Is `help:effective-pom` a safe command for unfamiliar code?

Do not consider it guaranteed safe. To construct the effective model, Maven may still need to bootstrap the project, load extensions, or execute the Help Plugin itself. Operations related to dependency/plugin resolution may also touch untrusted code/metadata.

**The right order for untrusted projects: static diff/review first; run Maven commands only after an appropriate isolated environment is in place.**

### Does `mvn -o` help?

`-o`/`--offline` restricts Maven's resolver from accessing remote repositories, but it **does not prevent already-cached plugins/extensions from executing**, nor does it act as a firewall for any external process a plugin spawns itself. Offline mode does not replace network isolation and does not protect filesystem secrets.

### What about `-DskipTests`?

Skipping unit tests does not block plugin goals before `test`, extensions, build scripts, or annotation processors. It can also make the build less reliable in quality. Do not use skipping tests as a security boundary.

## 9. Supply-chain attacks from plugin artifacts and repositories

Maven downloads plugin binaries by GAV coordinates. For plugins, the important sources are `pluginRepositories` and the corresponding mirrors/settings; project library dependencies normally use `repositories`. Do not rely on `<repositories>` as the sole mechanism to govern where plugins are downloaded from.

A change might:

1. Add a new plugin.
2. Upgrade a plugin to a different version.
3. Change a plugin's groupId/artifactId to a less controlled source.
4. Add `pluginRepositories` pointing to an endpoint outside the allowlist.
5. Add a plugin dependency override.
6. Put a plugin version in a property easily overridden by a profile/CI.
7. Switch a plugin to a SNAPSHOT/dynamic version.
8. Alter repository mirrors or CI settings.
9. Replace the Maven distribution in the Wrapper.
10. Add a core/build extension from an unapproved source.

This can happen even when the project-level `<dependencies>` section is **unchanged**.

### Why is pinning plugin versions important?

If a plugin's version is not explicitly declared, Maven may use a version from default bindings/Super POM or resolver metadata depending on configuration. This makes reproducible builds and security update reviews difficult. Pinning versions in `<build><plugins>` or a parent's `<pluginManagement>` stabilizes inputs.

For example:

~~~xml
<pluginManagement>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.4</version>
        </plugin>
    </plugins>
</pluginManagement>
~~~

This is a **parent POM snippet**, not a standalone runnable POM. It keeps versions explicit, **but does not prove the plugin code has been audited**.

### Enforcer `requirePluginVersions`

Maven Enforcer has the `requirePluginVersions` rule, which fails builds if plugins require explicit versions per policy. It can ban `LATEST`, `RELEASE`, and SNAPSHOT plugin versions; depending on the `banMavenDefaults` parameter, the rule checks all default lifecycle plugins as well.

**Security limitation:** Enforcer itself is a plugin, running once the lifecycle has started. It can catch misconfigured versions during the check phase, but it does not sandbox already-loaded extensions, verify the trustworthiness of a plugin author, or eliminate the risk of a pinned version being compromised.

### Why avoid `LATEST` or arbitrary version ranges?

A build can pull different plugin code on different days even when the source commit has not changed. For build tools executed with CI privileges, that is a greater risk than merely auto-upgrading a runtime dependency. Pin versions, review upgrades via PRs, and test on restricted-privilege runners before using them in a release pipeline.

## 10. Runnable, harmless example: plugin executing right at `validate`

We will build a Java 17 project containing a **legitimate AntRun plugin**. The goal in the `safe-execution-demo` profile only prints a message. It does not read secrets, make network connections, invoke dangerous processes, or modify system files.

The goal is to directly observe that **a plugin can execute before compile/test, purely via POM configuration**.

Directory tree:

~~~text
maven-build-execution-lab/
├── pom.xml
└── src/
    ├── main/java/demo/supplychain/App.java
    └── test/java/demo/supplychain/AppTest.java
~~~

Prerequisites: Maven 3.8+, JDK 17+, dependencies/plugins resolvable from approved repositories. Run this demo only **in a learning environment you control**; do not treat the example as proof that every AntRun plugin or every unfamiliar repository is safe.

### 10.1. Complete root `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.supplychain</groupId>
    <artifactId>maven-build-execution-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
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
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.2</version>
                <executions>
                    <execution>
                        <id>environment-baseline</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.8,)</version>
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

    <profiles>
        <profile>
            <id>safe-execution-demo</id>
            <build>
                <plugins>
                    <plugin>
                        <groupId>org.apache.maven.plugins</groupId>
                        <artifactId>maven-antrun-plugin</artifactId>
                        <version>3.1.0</version>
                        <executions>
                            <execution>
                                <id>safe-echo</id>
                                <phase>validate</phase>
                                <goals>
                                    <goal>run</goal>
                                </goals>
                                <configuration>
                                    <target>
                                        <echo message="SAFE-LAB: AntRun plugin executed during validate"/>
                                    </target>
                                </configuration>
                            </execution>
                        </executions>
                    </plugin>
                </plugins>
            </build>
        </profile>
    </profiles>
</project>
~~~

**Security analysis of the demo:**

- Compiler/Surefire/JAR Plugin versions are pinned.
- Enforcer is bound to `validate` and requires a Maven runtime of at least 3.8 and a Java runtime of at least 17. It verifies an environment baseline, **not a sandbox**.
- AntRun Plugin is executable code; it exists only inside a **profile that is inactive by default**.
- `<target><echo .../></target>` is an Ant task that **only prints a message**, doing nothing dangerous.
- When enabling `-Psafe-execution-demo`, Maven runs AntRun goal `run` at the `validate` phase before compile/test.
- Without the profile enabled, Maven **does not run this AntRun execution**, though the default lifecycle plugins and Enforcer still run.
- An attacker could abuse a similar execution mechanism if allowed to edit POMs/scripts without review. This lesson does not instruct how to create exploit payloads.

### 10.2. Complete `App.java`

Create `src/main/java/demo/supplychain/App.java`:

~~~java
package demo.supplychain;

public final class App {
    private App() {
    }

    public static String message() {
        return "Hello from reviewed Maven build";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

This class does not read environment variables, files, or the network. With JDK 17, it compiles and runs via `java -cp`.

### 10.3. Complete `AppTest.java`

Create `src/test/java/demo/supplychain/AppTest.java`:

~~~java
package demo.supplychain;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void returnsReviewedMessage() {
        assertEquals(
                "Hello from reviewed Maven build",
                App.message());
    }
}
~~~

Surefire `3.5.4` detects classes named `*Test` and runs the JUnit Jupiter test. Expected result: **1 test, 0 failures, 0 errors, 0 skipped** if the environment and plugin repositories are valid.

### 10.4. Practice 1 — normal build

In the directory containing the `pom.xml` of **the demo you created**, run:

~~~bash
mvn --version
java -version
mvn -B -ntp clean verify
~~~

Expected:

- Enforcer runs `environment-baseline` at `validate`.
- No `safe-echo` execution runs because the profile is inactive.
- Compiler compiles `App.java`, Surefire runs `AppTest`.
- JAR Plugin produces `target/maven-build-execution-lab-1.0.0-SNAPSHOT.jar`.
- Build ends with `BUILD SUCCESS` if toolchain and dependencies are valid.

This is the **expected result according to the configuration**, not a transcript from an actual build on the learner's machine.

Check Java stdout:

~~~bash
java -cp target/classes demo.supplychain.App
~~~

**Exact program stdout:**

~~~text
Hello from reviewed Maven build
~~~

On Windows PowerShell, `java -cp target/classes demo.supplychain.App` also works because there is only one classpath entry; `target\classes` can be used equivalently.

### 10.5. Practice 2 — enable the plugin and run only `validate`

~~~bash
mvn -B -ntp -Psafe-execution-demo validate
~~~

In the Maven log, look for output equivalent to:

~~~text
maven-antrun-plugin:3.1.0:run (safe-echo)
[echo] SAFE-LAB: AntRun plugin executed during validate
BUILD SUCCESS
~~~

Log lines may vary in prefixes, spacing, timing, and Maven version. **The message defined in the Ant task** is:

~~~text
SAFE-LAB: AntRun plugin executed during validate
~~~

This is an important demonstration: Maven did not even need to run `compile` or `test` before a plugin executed during `validate`.

### 10.6. Practice 3 — full build with profile

~~~bash
mvn -B -ntp -Psafe-execution-demo clean verify
~~~

Expected in the same run:

1. Enforcer environment baseline at `validate`.
2. AntRun `safe-echo` prints the message.
3. Compiler and Surefire build/test the Java code.
4. JAR is created.
5. Build succeeds.

Afterward, omit `-Psafe-execution-demo` and run `mvn validate` on the same demo: this AntRun execution will not appear. **Do not infer that the build has no other plugins:** Enforcer and the default bindings are still present.

### 10.7. Significance of the demonstration

A single Ant `echo` line is acceptable because you understand its content and control the configuration. However, if another plugin/script has permissions to read the filesystem or network, it can perform actions far beyond printing logs. In practice, you must inspect **the plugin code, source repository, version, configuration, and runner privileges**, not just an execution name like `safe-echo`.

**Do not experiment with exploitation by adding commands that read tokens/SSH keys** to AntRun. You can learn the execution mechanism thoroughly using only the harmless message above.

## 11. Static review before running an untrusted repository

**A safe workflow starts by reading files and diffs**, not by running Maven goals.

A set of Git inspection commands, run in a checkout to spot files worth reviewing:

~~~bash
git status --short
git diff --name-status -- pom.xml .mvn mvnw mvnw.cmd .github/workflows
git diff -- pom.xml .mvn mvnw mvnw.cmd .github/workflows
git ls-files -- pom.xml .mvn mvnw mvnw.cmd .github/workflows
~~~

If changes are already staged:

~~~bash
git diff --cached -- pom.xml .mvn mvnw mvnw.cmd .github/workflows
~~~

If reviewing against a base branch, identify the proper baseline commit/branch per your team's Git workflow. The commands above do not run Maven themselves; nevertheless, Git configuration and the tools you invoke around Git are also part of the machine's trust boundary — in high-risk environments, use a viewer or a read-only isolated environment.

**Listing files does not replace reviewing their contents.** If child/parent POMs reside in module directories, each of those POMs must be inspected as well; for instance, `git diff -- pom.xml` at the root does **not** automatically cover all `**/pom.xml` files.

### 11.1. Points in the POM to review

| Area | Security questions |
| --- | --- |
| `build/plugins` | Which plugins, GAV/versions, and which goals/executions/phases run? |
| `build/pluginManagement` | Which plugin defaults/versions changed? |
| `build/extensions` | Is new extension code being loaded? |
| `plugin><extensions>true</extensions>` | Which plugins have extension behavior enabled? |
| `plugin><dependencies>` | Which artifacts are added to or overriding the plugin classpath? |
| `pluginRepositories` | Where are plugin binaries fetched from; are any outside the allowlist? |
| `repositories` | Where are runtime/test dependencies fetched from; are there unfamiliar mirrors? |
| `parent` | Did the parent version/repository change, pulling in executable plugins? |
| `profiles` | Which profiles activate by default/property/JDK/OS/file; are scripts hidden inside? |
| `properties` | Do properties alter command paths, plugin versions, URLs, or skip flags? |
| `distributionManagement` | Was the publish destination changed? |
| `modules` | Was a new module added containing unfamiliar plugins/executions? |

### 11.2. Files outside the POM to review

- `.mvn/extensions.xml` and user/Maven-installation extensions where applicable.
- `.mvn/maven.config`, `.mvn/jvm.config`.
- `mvnw`, `mvnw.cmd`, and `.mvn/wrapper/*`.
- CI workflow YAML, shell/PowerShell/batch build scripts.
- Dockerfiles, container entrypoint scripts, and package manager scripts invoked by Maven.
- Test setup, test resources, annotation processors, and code generation configuration.

A small change in `.mvn/jvm.config` can run earlier than all plugins. A change in a CI workflow can grant a token to code that a reviewer does not see in `pom.xml`.

### 11.3. Three layers of review

1. **Source of change:** which actor proposed it, which files changed, and is there review approval?
2. **Code that will run:** which extension/plugin/script, and what are its version/digest/trust/behavior?
3. **Privileges when running:** does the process have secrets, network, host filesystem, cloud metadata, Docker socket, or publish rights?

Only when all three layers have been appropriately reviewed should you move on to running the build or testing the plugin in a controlled environment.

## 12. Controlling repositories and dependency provenance

A plugin can be resolved from `pluginRepositories`, Maven Central, or a mirror/repository manager. Repository configurations in POMs, parents, and `settings.xml` affect binary download paths.

### Recommended policies

- Prefer fixed plugin versions approved via an allowlist.
- Use only repository managers/mirrors controlled by the organization.
- Separate read proxy repositories from hosted publish repositories.
- Require HTTPS/TLS, checksum policies, and download auditing.
- Restrict direct access to unfamiliar plugin repositories in CI.
- Do not let pull requests add repository endpoints and then run with high-privilege credentials.
- Record plugins + plugin dependencies + core/build extensions in the build process inventory/SBOM if tooling supports it.
- Separate caches of untrusted builds from caches used for privileged releases.
- Monitor security advisories/changelogs of build tool plugins and critical runtimes.

### What are the limitations of checksums/signatures?

A matching SHA-256 checksum verifies bytes against an expected digest. However, if an attacker controls **both the artifact and the digest at the same source**, a checksum alone does not prove authorship. OpenPGP signatures also provide trust value only when the public key/fingerprint is verified through an independent channel.

Do not assume Maven 3 **automatically verifies publisher signatures in full for every plugin** simply because a repository provides `.asc` files. Dedicated verification/provenance policies or tooling are needed to enforce that guarantee.

### Wrapper checksum

For Maven Wrapper, the official documentation describes `distributionSha256Sum` and, for applicable wrapper JARs, `wrapperSha256Sum` in `.mvn/wrapper/maven-wrapper.properties`. These values help detect whether a binary has been altered compared to the expected digest, provided the digest comes from a trusted source.

### Cache poisoning

A local Maven repository cache or CI dependency cache can hold artifacts from previous builds. A pipeline sharing a cache with untrusted jobs can compromise the independence of privileged jobs.

Countermeasures:

- Use ephemeral runners/containers for untrusted jobs.
- Isolate cache keys/scopes/permissions; prevent untrusted jobs from modifying privileged caches.
- Enforce repository artifact immutability.
- Restrict uploading artifacts/caches from unapproved pull requests.
- Rebuild releases from approved commits using a trusted toolchain and plugin resolution.

`mvn -U` checks for updates within Maven's scope; it **does not prove an artifact is trustworthy**. `mvn -o` also does not sandbox a binary already present in the cache.

## 13. CI running untrusted pull requests: privilege separation

A CI workflow running Maven on a pull request from an external contributor is a high-risk scenario. They can alter POMs, extension declarations, or source tests. If the runner simultaneously holds repository upload tokens, cloud credentials, or GPG signing keys, those privileges can be abused by **any executed build code**.

### Architectural rules

**PR validation (untrusted):**

- Read-only tokens where the CI system supports them.
- Do not provide release/signing/cloud production secrets.
- Use ephemeral runners or isolated containers.
- Restrict network egress and filesystem mounts as needed.
- Do not allow PRs to modify CI reusable workflows run with elevated privileges without review.
- Do not publish releases or upload writes to critical hosted repositories.
- Audit logs and destroy the ephemeral environment after the job.

**Release/publish (trusted):**

- Run from protected branches/tags or approved commits.
- Use reviewed toolchain and plugin versions.
- Supply secrets only to jobs that genuinely need them.
- Enforce environment approvals/staging where appropriate.
- Separate signing keys from repository publish credentials.
- Verify GAVs, artifacts, checksums, provenance, and test results.
- Do not use build outputs/caches from untrusted PRs as privileged inputs without verification.

### GitHub Actions permission snippet example

~~~yaml
permissions:
  contents: read
~~~

This is a **YAML snippet illustrating the read-only token principle**, not a standalone runnable workflow. In GitHub Actions, different events/permissions have different rules for supplying secrets; check your specific organization and repository settings.

GitHub specifically warns about `pull_request_target`: **do not check out and run code from an untrusted pull request in a job that has secrets or high-privilege tokens**. For workflows needing elevated privileges, separate reading metadata (trusted workflow) from running PR code (untrusted job), without directly bridging the two trust boundaries.

### Why is `pull_request_target` dangerous in this case?

A workflow may be defined on a trusted base branch yet check out the PR head and invoke `./mvnw verify`. From that point, the PR's POM/extensions/scripts **execute** in a privileged context. This is a risky path even if the step is simply named "Build and test".

Do not claim every `pull_request_target` workflow is exploited; the dangerous condition is **executing untrusted content alongside inappropriate privileges/secrets**.

### Self-hosted runners

Self-hosted runners may retain state, tool caches, a Docker socket, SSH keys, service accounts, or internal network access. For untrusted PRs, prefer ephemeral/isolated runners; never allow untrusted containers to mount the host's Docker socket or secret directories.

**A container alone does not guarantee safety** if the runner grants host networking, privileged mode, or shared volumes containing secrets.

## 14. Enforcer and policy guardrails: useful but not a "firewall"

Maven Enforcer Plugin offers useful rules:

- `requireMavenVersion` and `requireJavaVersion`: runtime baselines.
- `requirePluginVersions`: controls declared plugin versions, optionally banning dynamic/snapshot versions.
- `bannedDependencies`: blocks dependencies per policy within the graph processed by the rule.
- Other rules for dependency convergence and architecture depending on plugins.

### Three mandatory limitations to remember

1. Enforcer is a **plugin**: if an extension already ran during Maven bootstrap, Enforcer cannot undo that history.
2. Version pinning is a necessary condition for reproducibility, **not proof that a binary is safe**.
3. Rules only take effect if the execution is bound/active and not skipped; running `mvn validate` is only meaningful **after static review and environment isolation**.

For example, a project can pass Enforcer while still running a version-pinned plugin that contains a bug or has been compromised. Defense in depth is required: reviews, repository controls, signatures/provenance, runner isolation, least privilege, and auditing.

### Prohibit bypasses in releases

Flags like `-Denforcer.skip=true` or `-DskipTests` can bypass quality checks without making code execution any safer. Release jobs should not allow untrusted actors to arbitrarily alter profiles/skip flags to circumvent policy.

`-D...skip` is a plugin-specific property; there is no "global secure mode" protecting all Maven plugins and extensions.

## 15. Review plugin version changes like changes to code running with CI privileges

A PR bumping a plugin version from A to B should be treated like **changing an executable component**:

- Who maintains the plugin? Are its source/repository and release history clear?
- Does the GAV match the official groupId/artifactId?
- Does the new plugin version require a different minimum Java/Maven version?
- Which plugin dependencies changed?
- Does the changelog fix security issues or alter network/process behavior?
- Does the plugin add new default goals or executions?
- Which phase is the goal bound to, and does it load extensions?
- Did configuration values, env, command paths, or repo URLs change?
- Does the build use the same version locally and in CI?
- Has it been run on a runner without secrets before being used in releases?

### Plugin names are not guarantees

A name like `maven-something-plugin`, a groupId similar to a popular plugin, or high download counts are not sufficient to verify provenance. **Namespace lookalikes** can mislead; review full coordinates and distribution sources.

### Testing in an isolated environment

After static review, CI validation can be run in an environment with no secrets, an allowlisted network, a disposable filesystem, and an isolated cache. Observe process/network/file changes to assess plugin behavior against policy. **Do not grant publish permissions just to see if an unfamiliar plugin runs**.

## 16. Illustrative scenarios: changing one file, unexpectedly expanding privileges

### Scenario A — adding a plugin to the parent

The parent `pom.xml` gets a new plugin execution in `validate`. Every child module inheriting the parent can execute this goal during `mvn verify`, even modules whose source code did not change.

**Investigation:** compare the parent diff, `dependencyManagement`/`pluginManagement` vs. `build/plugins`, execution IDs, profiles, active modules, and the effective POM after isolation.

### Scenario B — adding a core extension

A PR adds `.mvn/extensions.xml`. Even if the root `pom.xml` is unchanged, Maven can load the extension **early**. Evaluate the GAV/plugin repository and runner privileges before running `mvn validate`.

**Investigation:** cross-check the extension publisher/coordinate/version, artifact provenance, changes to `.mvn/jvm.config`, Maven runtime, and settings.

### Scenario C — wrapper changing its URL

A PR modifies only `.mvn/wrapper/maven-wrapper.properties` so the wrapper downloads the Maven distribution from a different URL. If you only review `pom.xml`, you will miss a change affecting the Maven executable.

**Investigation:** is the URL in the allowlist? Where was the digest obtained? Did the `mvnw` script change? Does CI enforce a trusted wrapper?

### Scenario D — build script needing a new secret

A CI step adds an environment variable containing a publish token to a job running `./mvnw test` on PRs. Even if the POM did not change, build logic/tests from the PR can now access the secret.

**Investigation:** who requested the new privilege, is the privileged publish job separated from PR validation, what is the token scope, and is there runner isolation?

### Scenario E — plugin dependency override

The main plugin version stays the same, but a child POM adds `<plugin><dependencies>` with a different version. The plugin classpath changes; a report saying "no plugin upgrade" can mask an actual change in executed code.

**Investigation:** plugin dependency graph, GAV source, changelog, and the plugin's commands and permissions.

### Scenario F — running `help:effective-pom` too early

A developer checks out an unfamiliar repo and runs `mvn help:effective-pom` to "just inspect the config". However, Maven can load extensions/project context and run Help Plugin code. That is not the starting point for a static audit.

**Investigation:** use a text viewer/Git diff first. If the effective POM is needed, run it only after isolating and controlling the repo/plugin sources.

## 17. When suspicious changes are detected, how should you respond?

A safe response workflow:

1. **Do not run** unreviewed builds/extensions/scripts on a developer workstation or a release runner holding secrets.
2. Record the commit/PR, changed files, full plugin/extension GAVs, commands/pipelines that would invoke them, and repository URLs.
3. Isolate the suspicious content for static review; do not try to "test-trigger" it on a privileged machine.
4. If it already ran on a high-privilege runner, report an incident per team process; treat exposed credentials as at risk and needing rotation/revocation.
5. Check audit logs of the repository manager, CI, secret manager, and downstream artifacts published during the relevant timeframe.
6. Quarantine caches/artifacts or halt promotion of the suspect build per policy.
7. Create a fresh build from an approved commit on a clean ephemeral runner with pinned toolchain/repositories.
8. Verify artifacts/provenance/signatures and consumer behavior before re-releasing.
9. Document the root cause and strengthen CI review gates (plugin allowlists, PR restrictions, wrapper checksums).
10. Do not delete audit evidence or run unreviewed "cleanup" scripts.

**Simply seeing an unfamiliar plugin name** does not automatically mean an incident; first identify its source, function, and reason for appearing. But until trusted, never grant secrets just to save review time.

## 18. Practice exercises

### Exercise A — identify execution order

Using the lab from section 10, predict:

1. `mvn clean verify` without a profile: is there a `SAFE-LAB` log?
2. `mvn -Psafe-execution-demo validate`: does Java compile?
3. `mvn -Psafe-execution-demo clean verify`: in which phase does the AntRun plugin run?
4. In which phase does `AppTest` run?
5. When invoking `mvn package` without a profile, does Enforcer run?
6. If Enforcer PASSES, does that prove all core extensions are safe?

**Answers:**

- (1) No message from the profile's AntRun execution.
- (2) AntRun can run at `validate`, but the `compile` phase has not been invoked yet.
- (3) `safe-echo` runs at `validate`, before compile/test.
- (4) Surefire runs at `test`.
- (5) Yes, because `package` passes through `validate` where the baseline execution is bound.
- (6) No. Enforcer runs after Maven bootstrap and is not a sandbox.

### Exercise B — static review without running Maven

Given a PR making the following changes:

~~~text
M pom.xml
A .mvn/extensions.xml
M .mvn/wrapper/maven-wrapper.properties
M .github/workflows/build.yml
M src/test/java/demo/supplychain/AppTest.java
~~~

Do the following:

1. Rank the changes to inspect **before running Maven**.
2. Point out where code can be loaded earliest.
3. Specify which plugin/extension GAVs/versions/repos need verification.
4. Check whether the build workflow grants secrets to untrusted PRs.
5. Identify cache and runner privileges.
6. Choose where to perform safe dynamic verification.

**Hints:** all five files can be relevant. `extensions.xml` and wrapper properties affect bootstrap, the CI workflow affects privileges, the POM affects plugins/lifecycle, and test source runs at `test`. Do not read only the test source and skip the build infrastructure.

### Exercise C — distinguish mitigations

Is each proposal below sufficient to make an unfamiliar repo safe?

- Running `mvn -o verify`.
- Running `mvn -DskipTests verify`.
- Only pinning plugin versions.
- Running Enforcer at `validate`.
- Running in a container with a mounted Docker socket and cloud credentials.
- Running in an ephemeral runner with no secrets, restricted network, and isolated cache **after** static review.

**Answers:** the first five proposals are **not sufficient** as security boundaries. The last proposal is a much stronger layer of defense, though still not an absolute guarantee; you must verify the isolation configuration and whether the artifacts/repositories are trusted.

### Exercise D — design a two-tier CI

An organization has a job checking pull requests from forks and a job publishing artifacts to a private Maven repository.

Define:

1. Which job receives the repository write token?
2. Which job is allowed to load the private signing key?
3. When is checking out and running PR code permitted?
4. Which runners/caches can be reused, and which cannot?
5. How are plugin sources and the Maven Wrapper distribution verified?
6. Which reviewed branch/tag/commit does the release job build from?
7. Why should `pull_request_target` not be used with untrusted PR checkout and privileged secrets?

**Hints:** the PR job has no publish secrets; the release job is trusted and approved; publishing runs from a protected commit; plugin allowlists/repository proxies and digest verification are additional layers.

### Exercise E — handling an unfamiliar extension discovery

A developer notices an unapproved core extension was added, while the contributor claims it is just a "build optimization".

Create a checklist:

- Read the description/changelog/source/publisher and rationale for needing the extension.
- Inspect the entire Git diff, not just `pom.xml`.
- Check whether the scope is a core extension or a build extension.
- Verify exact coordinates, repository URL, and version.
- Use an ephemeral no-secret runner to observe behavior after static review.
- Do not test-run on a machine with SSH/cloud/signing credentials.
- Require code-owner/security review if needed; decide allowlist/denylist.
- Record and track the decision in the PR/issue.

## 19. Review checklist before accepting a new plugin/extension/script

**Origin and versions:**

- [ ] Full GAV/plugin version/extension version specified, without arbitrary `LATEST`/`RELEASE`.
- [ ] Publisher and source/release history are trustworthy enough for the requested privilege level.
- [ ] Plugin dependency overrides have been reviewed.
- [ ] Repository/mirror URLs are on the allowlist.
- [ ] Maven Wrapper distribution URL and checksums are reviewed.
- [ ] A process exists for applying patches and tracking advisories.

**Execution and configuration:**

- [ ] Goal/execution ID/phase and inherited parent behavior are understood.
- [ ] Core/build extensions and JVM startup options are reviewed.
- [ ] `.mvn/maven.config` and active profiles are checked.
- [ ] External executable/script paths are verified.
- [ ] Test, annotation processing, and generated source stages are evaluated.
- [ ] No process/network/file side effects outside the approved scope.

**CI and secret protection:**

- [ ] Untrusted PRs are not granted publish/signing/cloud production secrets.
- [ ] Token permissions follow least privilege.
- [ ] Runners are ephemeral/isolated, with no mounted Docker socket or host secrets.
- [ ] Network egress is restricted as needed.
- [ ] Privileged caches are separated from untrusted jobs; artifact provenance is checked.
- [ ] Releases run only from reviewed/approved commits/tags.
- [ ] Pipeline retains audit trails and has an anomaly response procedure.

**Verification:**

- [ ] Static review completed **before** running Maven on untrusted code.
- [ ] Dynamic tests run in an appropriately isolated environment.
- [ ] Plugin versions and effective model are checked after trust boundaries are established.
- [ ] Build/test outputs are reviewed alongside process/network behavior when needed.
- [ ] Do not mistake Enforcer/`-o`/`skipTests` for a sandbox.
- [ ] Do not treat BUILD SUCCESS as proof that build code has no unintended behavior.

## 20. Conclusion

**Maven dependency security is not only about application JAR versions; it encompasses all code permitted to run to produce the artifact.** Maven plugins, plugin dependencies, core/build extensions, wrappers, JVM/Maven configs, tests, and scripts can all carry supply-chain risks.

A reliable workflow:

~~~text
Untrusted repo/PR
        │
        ▼
Static review: POM + .mvn + wrapper + CI scripts
        │
        ▼
Verify full GAV, version, publisher, repository, digest
        │
        ▼
Evaluate execution phase + capabilities + permissions
        │
        ▼
Sandbox/ephemeral runner with no secrets + restricted network/cache
        │
        ▼
Maven verify + Enforcer + tests + observe side effects
        │
        ▼
Approval, release toolchain, and artifact provenance
~~~

Key takeaways:

- **Plugins/extensions are executable build inputs**, not passive metadata.
- **Core extensions/Wrappers/JVM configs can run before `validate`**, so Enforcer is not the sole defense mechanism.
- `mvn help:effective-pom`, `mvn validate`, `mvn -o`, and `-DskipTests` **must not be assumed safe** for untrusted repositories.
- **Pinning versions** aids reproducibility but does not verify provenance or prevent malicious code inside a pinned version.
- **Isolating privileges and secrets** is as important as source review: untrusted code must never run alongside publish tokens, signing keys, Docker sockets, or privileged caches.
- **Inspect everything from CI workflows to plugin dependencies** before accepting a build-tool change.
- The lesson and lab demonstrate the mechanism using a harmless Ant `echo`; intrusive behavior is unnecessary to learn how to defend.

## Official documentation

- Apache Maven — Using Extensions: https://maven.apache.org/guides/mini/guide-using-extensions.html
- Apache Maven — Configuring Apache Maven (`.mvn/extensions.xml`, `maven.config`, `jvm.config`): https://maven.apache.org/configure
- Apache Maven — Introduction to the Build Lifecycle: https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html
- Apache Maven — POM Reference (plugins, pluginRepositories, profiles): https://maven.apache.org/pom.html
- Apache Maven — Guide to Configuring Plug-ins: https://maven.apache.org/guides/mini/guide-configuring-plugins.html
- Apache Maven — Guide to Using Multiple Repositories: https://maven.apache.org/guides/mini/guide-multiple-repositories.html
- Apache Maven AntRun Plugin `3.1.0` — Usage: https://maven.apache.org/plugins-archives/maven-antrun-plugin-3.1.0/usage.html
- Apache Maven Enforcer Rule — Require Plugin Versions: https://maven.apache.org/components/enforcer/enforcer-rules/requirePluginVersions.html
- Apache Maven Wrapper — binary checksum verification: https://maven.apache.org/tools/wrapper/
- GitHub Docs — Secure use of GitHub Actions: https://docs.github.com/en/actions/reference/security/secure-use
- GitHub Docs — Securely using `pull_request_target`: https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target
