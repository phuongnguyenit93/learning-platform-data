# Using Maven Upgrade Tools and Inspecting Every Generated Change

## 1. Why Must "Tool-Assisted Upgrades" Still Be Verified?

A Java/Maven project typically spans multiple version layers: **Apache Maven runtime**, Maven Wrapper, JDK running Maven, Java target bytecode, parent POM, BOM, dependency versions, build/reporting plugins, extensions, and CI configuration. A tool may suggest or modify a few layers while **not fully understanding the application's contracts, environmental constraints, or release workflow**.

For example, bumping the `maven-compiler-plugin` version in `pom.xml` does not mean you upgraded the Apache Maven running in CI. Conversely, editing `.mvn/wrapper/maven-wrapper.properties` to use Maven 4 does not automatically update plugins compatible only with Maven 3. Even a library's newest version may not match your API, license, security policy, or current JDK.

**Goal of this lesson:** know how to select the right upgrade tool, distinguish **read-only/suggestion** commands from **file-modifying** commands, prepare a baseline, apply one narrowly scoped transformation at a time, read every `git diff`, verify effective POM/dependency graph, run tests, and preserve rollback. The final sections cover a dedicated path for migrating from Maven 3 to Maven 4.

This lesson uses Maven 3.9.x, Java 17, and a runnable project as examples. Versions in commands/POMs are pinned for illustration, not claimed to be the latest or security-patched at all times. Some tools like `mvnup` belong to Maven 4 and are **not** available in Maven 3.

## 2. Precisely Distinguish What Needs Upgrading

| Component | Usually Lives In? | Example Change | Who Must Verify? |
| --- | --- | --- | --- |
| Maven distribution | `mvn -version`, Wrapper `distributionUrl`, runner image | Maven 3.9.x → Maven 4.x | Build/CI owners, plugin compatibility. |
| JDK running Maven | `JAVA_HOME`, runner image, `java -version` | JDK 11 → 17 | Toolchain/CI/runtime owners. |
| Java release target | `maven.compiler.release`, Compiler Plugin | 11 → 17 | Java source/consumer compatibility. |
| Parent POM | `<parent>` | Platform parent version | Parent inheritance/effective model. |
| BOM | `<dependencyManagement><scope>import</scope>` | Platform library set | Resolved graph and full reactor. |
| Direct dependencies | `<dependencies>` | `commons-lang3` version | Source/API, runtime, security. |
| Build plugins | `<build><plugins>`, `<pluginManagement>` | Compiler/Surefire/JAR/Deploy | Goal parameters/lifecycle, minimum Maven. |
| Reporting plugins | `<reporting>` | Javadoc/Site | Report output, CI/docs. |
| Maven extensions | `.mvn/extensions.xml`, build extensions | Resolver/extension | Build startup, API/permissions. |
| Wrapper files | `mvnw`, `mvnw.cmd`, `.mvn/wrapper/*` | Distribution & wrapper script | Supply-chain, checksum, CI. |
| CI workflow | GitHub Actions/Jenkins/GitLab files | Matrix JDK/Maven, cache, secrets | Jobs/permissions/release gates. |

Never lump all these rows under "upgrade Maven version". Each has **different inputs, outputs, and completion criteria**. Open one ticket/PR per risk group; for instance, bump a low-impact dependency first, then parent/BOM, and finally the major Maven runtime.

## 3. Tool Categories and Each Tool's Scope

| Tool | Primary Role | Modifies Source Automatically? |
| --- | --- | --- |
| **MojoHaus Versions Maven Plugin** | Lists and updates versions in POM/parent/properties. | `display-*` no; `set-property`/`update-*`/`use-*` yes. |
| **Apache Maven Wrapper Plugin** | Generates/updates wrapper scripts/config to pin Maven runtime. | **Yes**, on `mvnw`, `mvnw.cmd`, `.mvn/wrapper/*`. |
| **Maven Upgrade Tool (`mvnup`)** | Checks and transforms POMs when upgrading to Maven 4. | `check` no; `apply` yes. |
| **OpenRewrite Maven Plugin** | Recipe-based refactoring of POM/Java/XML/source within recipe scope. | `dryRun` generates patch; `run` applies edits. |
| **Maven Dependency Plugin** | Inspects graph, resolved versions, transitive paths. | `dependency:tree` is diagnostic, does not edit POM. |
| **Maven Help Plugin** | Inspects `effective-pom`/`effective-settings`/profiles. | Does not edit source POM. |
| **Maven Enforcer Plugin** | Fails build when toolchain/dependency policies are unmet. | Checks/blocks, does not upgrade POM. |
| **Git** | Compares, reviews, splits commits, rolls back. | Inspect commands read-only; `restore`/`reset` can discard edits. |
| **CI/test/security scanners** | Verifies compile/test/runtime/security/compatibility. | Depends on tool; cannot replace human review conclusions. |

**Control principle:** upgrade tools only **propose and rewrite configuration**; judging correctness, compatibility contracts, and merge approval belong to the project maintainers.

## 4. Prepare a Clean Working Branch and Record Baseline

Before running any `update`/`apply` command:

~~~bash
git status --short
git branch --show-current
mvn -version
java -version
mvn -B -ntp clean verify
~~~

In a real project, record checkpoints: source commit, Maven/JDK versions, baseline test pass/fail, modules, profiles, active repositories, supported deployment platforms, and current dependency/security findings.

**If the baseline is already failing**, document the pre-existing failure rather than blaming the upgrade tool later. Never run a broad recipe on a working tree with uncommitted edits; first create a separate branch/commit or a dedicated working copy.

Proceed only when you know:

- What is the standard build command: `mvn verify` or `./mvnw verify`?
- Which CI/prod profiles matter?
- Are there private repositories or build plugins needing credentials?
- Does a parent/BOM control versions across multiple modules?
- Are there generated sources, shading, test fixtures, native dependencies, or special source compatibility constraints?
- Which Maven major is supported, and is the target version organization-approved?

**Never store credentials** in baseline records, debug dumps, or patch reviews. When inspecting effective settings, redact server details per security policy.

## 5. Separate Three Stages: Propose, Apply, Verify

A safe workflow:

~~~text
Baseline green on approved Maven/JDK
             |
             v
Discover candidates (display-*, release notes, advisories)
             |
             v
Choose ONE justified upgrade target
             |
             v
Apply ONE narrow transformation
             |
             v
git diff --check + review EVERY changed hunk
             |
       +-----+-----+
       |           |
Unexpected diff   Intended diff
       |           |
Revert just       Validate effective POM,
that change       resolved graph, tests, runtime
                   |
             +-----+-----+
             |           |
         Fails tests    Passes gates
             |           |
     Fix/rollback       Commit one reviewed change
             |
Repeat for next intentional upgrade
~~~

Critically, **never bundle 50 upgrades and look only at `BUILD SUCCESS`**. When a regression occurs, finding the culprit becomes hard; when a tool also edits parent, `pluginManagement`, or formatting, reviewers can miss broad-impact changes.

A "newer versions available" report is a list of **candidates**, not an order to install everything. Small PRs accelerate review, triage, and rollback.

## 6. Java 17 Example: Demo App with a Real Dependency

Structure:

~~~text
maven-upgrade-review/
├── pom.xml
└── src/
    ├── main/java/org/example/upgrade/
    │   ├── Greeting.java
    │   └── Main.java
    └── test/java/org/example/upgrade/
        └── GreetingTest.java
~~~

The code uses real `org.apache.commons:commons-lang3` so bumping a dependency version is meaningful. JUnit Jupiter is test-only. The POM targets **Maven 3.9.x and JDK 17**.

Use `commons-lang3.version=3.14.0` as the baseline to illustrate upgrading to another chosen version; **do not** claim 3.14.0 "has a CVE", nor claim a target version "is a fix" without a vendor advisory.

## 7. Complete Baseline `pom.xml`

File `maven-upgrade-review/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>maven-upgrade-review</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <name>Maven Upgrade Review Demo</name>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <commons-lang3.version>3.14.0</commons-lang3.version>
        <junit-jupiter.version>5.11.4</junit-jupiter.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>${commons-lang3.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit-jupiter.version}</version>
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
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>toolchain-policy</id>
                        <phase>validate</phase>
                        <goals><goal>enforce</goal></goals>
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
~~~

**Why is this POM a useful baseline?**

- `commons-lang3.version` sits in a single property, making tool-based single-version bumps and review straightforward.
- `junit-jupiter.version` is independent, preventing accidental JUnit upgrades inside a Commons Lang PR.
- Build plugins are pinned rather than resolved dynamically from metadata on each build.
- Enforcer requires Maven **3.9.x** and JDK **17+**. When running a Maven 4 test, this rule **will block**, forcing deliberate review/update of the rule when changing toolchains.
- The POM adds no untrusted `repositories`; it relies on managed Maven Central/mirrors.
- JAR packaging produces `target/maven-upgrade-review-1.0.0-SNAPSHOT.jar` without an executable manifest/fat-JAR. Java execution passes an explicit classpath.

**Note:** `requireJavaVersion` checks the Maven runtime JDK version, whereas `maven.compiler.release` governs source/target APIs. Raising Java release in the POM does not install a newer JDK in CI.

## 8. Complete `Greeting.java` and `Main.java`

File `src/main/java/org/example/upgrade/Greeting.java`:

~~~java
package org.example.upgrade;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class Greeting {
    private Greeting() {
    }

    public static String greet(String rawName) {
        String value = StringUtils.isBlank(rawName) ? "guest" : rawName.strip();
        return "Hello, " + StringUtils.upperCase(value, Locale.ROOT) + "!";
    }
}
~~~

File `src/main/java/org/example/upgrade/Main.java`:

~~~java
package org.example.upgrade;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? " Maven " : args[0];
        System.out.println(Greeting.greet(name));
    }
}
~~~

Both classes belong to package `org.example.upgrade`, and directory paths must match the package. `StringUtils.isBlank` and `StringUtils.upperCase(String, Locale)` are APIs available on both the baseline and example target versions, though **this does not replace regression testing** where the library is used broadly in practice.

With no arguments passed, output from the Java program alone is:

~~~text
Hello, MAVEN!
~~~

This is stdout **from `Main`**, not full Maven logs.

## 9. `GreetingTest.java` and Baseline Verification Commands

File `src/test/java/org/example/upgrade/GreetingTest.java`:

~~~java
package org.example.upgrade;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void acceptsName() {
        assertEquals("Hello, MAVEN!", Greeting.greet(" Maven "));
    }

    @Test
    void defaultsWhenBlank() {
        assertEquals("Hello, GUEST!", Greeting.greet("   "));
        assertEquals("Hello, GUEST!", Greeting.greet(null));
    }
}
~~~

In the directory containing the POM:

~~~bash
mvn -B -ntp clean verify
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

The test class has two methods and three assertions. Baseline tests pass if Maven/JDK/repositories satisfy prerequisites. Never claim "tests actually passed" merely when authoring the lesson before running Maven on the reader's machine.

To run the program after building, copy runtime dependencies:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime
~~~

Linux/macOS:

~~~bash
java -cp "target/classes:target/dependency/*" org.example.upgrade.Main
~~~

Windows PowerShell/CMD:

~~~powershell
java -cp "target\classes;target\dependency\*" org.example.upgrade.Main
~~~

Exact stdout of the sample Java program with no arguments:

~~~text
Hello, MAVEN!
~~~

**Do not run `java -jar`** with the current POM: the JAR has no `Main-Class` configured, and the runtime classpath does not bundle Commons Lang inside the main JAR.

## 10. Start with Versions Plugin to Survey—Without Editing Yet

MojoHaus Versions Maven Plugin documents goals `display-dependency-updates`, `display-plugin-updates`, `display-property-updates`, and `display-parent-updates`. Using version `2.25.1` pinned in this lesson:

~~~bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.25.1:display-dependency-updates
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.25.1:display-property-updates
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.25.1:display-plugin-updates
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.25.1:display-parent-updates
~~~

These `display-*` goals **do not edit `pom.xml`**; they query repository metadata and report candidate updates. Output changes over time depending on mirrors, available versions, version rules, and selected profiles. Therefore, **never fabricate a "3.14.0 → latest X" list** in documentation.

In the demo project, `commons-lang3.version` controls the library and may appear in `display-property-updates`; `display-plugin-updates` inspects Maven Compiler/Surefire/JAR/Enforcer. Because the demo declares no parent, `display-parent-updates` will report no parent update.

**Separate concerns:** a latest version reported by a repository **does not prove** compatibility with your Maven/JDK or remediation of a CVE. Cross-check changelogs, release notes, Maven Plugin minimum requirements, licensing, and security advisories.

## 11. Choose the Upgrade Target Before Letting Tools Edit Files

An upgrade ticket should include:

~~~text
Scope:     org.apache.commons:commons-lang3
Before:    3.14.0
Candidate: 3.17.0
Reason:    Example: scheduled compatibility review
JDK:       17
Maven:     3.9.x
Affected:  Greeting.java, direct compile dependency
Checks:    compile, JUnit, dependency tree, runtime smoke, security scan
Rollback:  revert this isolated Git commit if regression occurs
~~~

**This is an illustrative scenario**, making no security claim that 3.14.0 is vulnerable or that 3.17.0 is the latest/fixed version. When an upgrade is triggered by a CVE, obtain **the affected/fixed range from a real advisory** rather than guessing version numbers from candidate tables.

Answer four questions before updating:

1. **What forces the change?** Security, Maven compatibility, EOL, performance, bugfix?
2. **Can a smaller bump work?** Patch/minor bumps usually have narrower scope than majors, though they still require testing.
3. **Who else is affected?** Parent POM/BOM, multi-module builds, transitive consumers, plugins?
4. **What defines success?** Effective resolved graph matches, tests, runtime smoke, and release artifacts have no unintended changes.

## 12. `versions:set-property` Updates One Specific Property

With the demo POM, use `versions:set-property` to update **one** property:

~~~bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.25.1:set-property -Dproperty=commons-lang3.version -DnewVersion=3.17.0
~~~

Per MojoHaus docs, `set-property` **sets a property value without sanity checks guaranteeing the build succeeds**. It does not prove Java code compatibility. Right after running the command:

~~~bash
git status --short
git diff --check
git diff -- pom.xml
~~~

When scoped properly, the expected semantic diff is solely:

~~~diff
-        <commons-lang3.version>3.14.0</commons-lang3.version>
+        <commons-lang3.version>3.17.0</commons-lang3.version>
~~~

This diff is an **expected illustration**, not real Git output. If the tool also edited parent, BOM, JUnit, other plugins, or encoding/formatting, explain every change or roll back out-of-scope hunks.

**Backup note:** Versions Plugin goals may create `pom.xml.versionsBackup` under the default `generateBackupPoms` option. This file is **not** a new source POM to commit; check `git status --short` and retain/discard per policy. Never run `git clean -fdx` indiscriminately just to delete a backup file.

## 13. Why Not Immediately Run `use-latest-releases` Across the Whole Project?

`versions:use-latest-releases` or `update-properties` can rewrite **many coordinates** simultaneously, including dependencies you have not evaluated. Some candidates may change APIs, minimum JDK, licenses, or transitive dependencies. Version range/SNAPSHOT rules can also behave differently than the team expects.

Safer workflow:

- Gather candidates with `display-*`.
- Select one GAV or one version set **that must move together** under a platform/BOM.
- Run `set-property`/the scoped goal, or hand-edit a minimal diff.
- Review and test before starting the next step.
- For large parent/BOMs, use **a dedicated PR** checking effective models of all child modules.

Do not chain a **POM-modifying goal** in the same Maven invocation as `clean verify` assuming the lifecycle reloads the newly written config. Versions Plugin documentation notes that POM-modifying goals should run **separately**, followed by **a new Maven invocation** to test the build.

## 14. Inspect Every Change via Git Diff: Order Matters

After each tool apply/update:

~~~bash
git status --short
git diff --stat
git diff --check
git diff -- pom.xml
~~~

In larger projects:

~~~bash
git diff -- .mvn/wrapper/maven-wrapper.properties
git diff -- .github/workflows
git diff -- '**/pom.xml'
~~~

These commands are **read-only**. Pattern quoting varies across shells/Git versions, so in real reviews specify exact project paths if globs behave unexpectedly.

Read every hunk and ask:

| Change | Review Question |
| --- | --- |
| Dependency version | Exact expected artifact/version, scope/type/classifier? |
| Parent/BOM version | Does it alter effective graphs across all modules? |
| Build plugin version | Did Maven/JDK minimum, goal params, or default behavior change? |
| `modelVersion` | Does it stop the POM from building on Maven 3? |
| `distributionManagement`/`repositories` | Did the tool alter deploy targets/mirrors/credential boundaries? |
| `.mvn/wrapper/*` | Are version, checksum, download URL, and script provenance trusted? |
| CI workflow | Did Java/Maven, permissions, triggers, secrets, or cache change? |
| Format-only changes | Do they obscure semantic changes? Should they be split into another commit? |
| Removed config | Was it truly redundant or a business requirement? |
| Added generated files | Do they contain secrets, binaries, or files that must not be committed? |

**Never accept "the tool changed it so it must be right".** An edit in unexpected files (e.g., `settings.xml` containing credentials) is a signal to stop and investigate.

## 15. Verify Effective Model and Resolved Dependency Graph

After bumping a property, reading the raw POM by eye is insufficient. In projects with parents/BOMs, resolved versions can be governed by `dependencyManagement`/dependency mediation. Run:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

Watch for these cases:

- Direct dependency uses the updated property, yet a BOM/parent manages another dependency at its own version.
- A **transitive** library shifts via a BOM without any diff line in the child POM.
- Plugin dependencies/classpaths are separate and **do not necessarily appear** in project `dependency:tree`.
- Source POM builds cleanly while the published consumer POM carries unintended config; verify the final published artifact.
- Classifiers/types/native artifacts may use platform-specific resolution; test across target platforms.

In the demo, after setting the property to `3.17.0`, `dependency:tree` must show direct `org.apache.commons:commons-lang3:jar:3.17.0:compile` unless overridden elsewhere. If the tree still shows `3.14.0`, **do not claim the upgrade succeeded**: check which project ran, active profiles/parent/BOM, effective version, and CLI options.

## 16. Build + Unit Tests + Runtime Smoke After EVERY Change

From project root:

~~~bash
mvn -B -ntp clean verify
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime
~~~

Then run the Java 17 app per OS:

~~~bash
java -cp "target/classes:target/dependency/*" org.example.upgrade.Main
~~~

Windows:

~~~powershell
java -cp "target\classes;target\dependency\*" org.example.upgrade.Main
~~~

Program-only stdout:

~~~text
Hello, MAVEN!
~~~

This is **expected output from Java code**, not an observed Maven log. If tests fail after an upgrade, compare against baseline, inspect stack traces and dependency graphs; for example, `NoSuchMethodError` may stem from binary incompatibility via transitive version mediation.

In production, add integration/contract tests, container smoke tests, serialization/database compatibility, license checks, SCA, performance, and deployment canaries per system; two demo unit tests cannot prove every production path compatible.

## 17. Security/License Checks Cannot Be Replaced by "Latest"

Versions Plugin queries repository versions; **it does not determine whether a CVE is resolved**. When upgrading for security:

1. Verify whether the CVE/advisory affects your real GAV/version.
2. Locate the fixed range from the vendor maintainer/GitHub Security Advisory/OSV/NVD or approved feed.
3. Inspect the dependency graph, scopes, and reachable code paths.
4. Check license, transitive dependencies, and API/Java compatibility of the candidate.
5. Run SCA/SBOM and tests on the release candidate.
6. Document risk acceptance if unpatchable yet; never label a real vulnerability a false positive.

A higher version number **is not necessarily** newer under every ecosystem's semantics, nor guaranteed regression-free. Security gates require **fresh data**, never relying on "last week's passing scan" as proof no CVE exists today.

As for Maven plugins, they execute on CI/dev machines with the Maven process's privileges; when upgrading, audit plugin dependencies/permissions as a supply-chain risk, not only runtime app dependencies.

## 18. Maven Wrapper Plugin: Controlled Maven Runtime Upgrades

Maven Wrapper standardizes Maven versions across developers and CI instead of relying on whatever `mvn` sits on `PATH`. Apache Maven Wrapper Plugin `3.3.4` provides goal `wrapper`. On a **dedicated branch**, if the target is pinning Maven **3.9.11** (an illustrative version, not claimed to be latest):

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper -Dmaven=3.9.11
~~~

This command **creates/edits** wrapper scripts/config such as `mvnw`, `mvnw.cmd`, `.mvn/wrapper/maven-wrapper.properties`. Therefore, inspect:

~~~bash
git status --short
git diff -- .mvn/wrapper/maven-wrapper.properties
git diff -- mvnw mvnw.cmd
~~~

Once the wrapper is generated and reviewed, run:

~~~bash
./mvnw -version
./mvnw -B -ntp clean verify
~~~

Windows:

~~~powershell
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean verify
~~~

**Do not assume `mvnw` exists prior to running the wrapper generation goal.** It can also download Maven distributions from `distributionUrl`; organizations must verify URL/HTTPS/provenance, SHA-256 checksums where applied, network allowlists, and version pins. **Never fabricate checksums** by guessing hashes.

Upgrading the Wrapper Plugin version **differs** from upgrading the Maven distribution version: one controls the script/downloader tooling, while the other determines the Maven CLI runtime fetched and executed by the wrapper.

## 19. Inspect `.mvn/wrapper/maven-wrapper.properties` Carefully

A common wrapper config sets `distributionUrl` pointing to a Maven binary distribution, e.g.:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.11/apache-maven-3.9.11-bin.zip
~~~

This is an **illustrative URL structure**, not asserting any project's file currently holds this value. Wrapper configs may also include `wrapperUrl`, `distributionSha256Sum`, or other properties depending on wrapper type/plugin version.

Review checklist:

- Is the host on the trusted list, using HTTPS, with a valid Maven release path?
- Does the version in the URL match the target and CI matrix?
- Is `distributionSha256Sum` obtained from an official/managed source?
- Do wrapper scripts have unexpected diffs adding remote commands?
- Are new files committed in Git with proper line endings/permissions?
- Are secrets embedded in the URL (`user:password@host`)? **Unacceptable.**
- Have both Windows and Linux been tested to verify the right Maven version runs?
- If the company uses an internal mirror for distributions, does that registry have proper access controls/trust?

If a tool modifies wrapper scripts too, **read diffs of all generated files**, not just properties. Per policy, pin wrapper actions or verify script/binary provenance before running in CI with secrets.

## 20. Upgrading Plugin Versions: Check Maven/JDK Compatibility

The highest plugin version may not work on your current Maven runtime. A plugin can raise minimum Maven/JDK, alter default behavior, deprecate parameters, or change lifecycle phases.

Run:

~~~bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.25.1:display-plugin-updates
~~~

Then, for each candidate plugin, read:

1. Plugin documentation, **System Requirements**, and release notes.
2. `mvn -version` Maven CLI version and JDK runtime across all CI jobs.
3. Plugin parameter names, goals, and lifecycle bindings; were parameters removed/renamed?
4. Parent `pluginManagement`/child inheritance; actual effective plugin version per module.
5. Plugin dependencies and security advisories.
6. Before/after output artifacts/bytecode/test discovery/report paths.
7. Maven 4 compatibility if planning a migration.

Special example: **newer Maven Compiler Plugin versions can require a newer Maven major**. Apache's Maven 4 migration guide advises upgrading plugins to **Maven 3-compatible versions** first rather than picking Maven 4-only plugin releases before upgrading the runtime.

Do not bundle Compiler/Surefire/Deploy/Release/Shade changes into one PR unless technically coupled; these plugins can alter artifact packaging or release workflows.

## 21. Parent POM and BOM: One Line Change Impacts Dozens of Modules

A multi-module project might look like:

~~~text
parent/
├── pom.xml                (parent, dependencyManagement, pluginManagement)
├── api/pom.xml
├── service/pom.xml
└── batch/pom.xml
~~~

Running `versions:update-parent` can bump the parent version and alter **all inherited configuration**: versions, plugins, profiles, repositories, Enforcer rules, property defaults, and release metadata.

When using a BOM import:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an **illustrative snippet with a placeholder artifact**, not part of the runnable POM. Changing only BOM `2.0.0` → `2.1.0` (hypothetical) can upgrade dozens of libraries transitively with zero diff lines in child POMs.

Verify the full reactor:

~~~bash
mvn -B -ntp -pl :api -am verify
mvn -B -ntp -pl :service -am verify
mvn -B -ntp -pl :batch -am verify
mvn -B -ntp verify
~~~

`-pl` commands assume a real project with matching module artifactIds; they **do not run on Section 7's single-module demo**. For multi-module repos, maintain an automated test matrix, per-module dependency trees, and effective CI/prod profiles.

Never equate a "one-line XML" parent/BOM change with a small-impact change; **blast radius is measured across all consuming modules**.

## 22. Using Maven Enforcer to Prevent Accidental Runtime Bumps

The demo POM currently includes:

~~~xml
<requireMavenVersion>
    <version>[3.9,4.0)</version>
</requireMavenVersion>
<requireJavaVersion>
    <version>[17,)</version>
</requireJavaVersion>
~~~

When building with Maven 4, the first rule fails. That is **intentional policy**, not necessarily a Maven 4 bug. Before adjusting the rule, inspect real Maven 4 compatibility issues.

Upgrade steps:

1. Keep the Maven 3 baseline green.
2. Verify plugins have Maven 3-compatible versions.
3. Set up a Maven 4 test lane on a **trusted branch**, temporarily adjusting the rule or using a dedicated test profile per policy.
4. Only after tests are green, update the Enforcer range to reflect supported Maven versions.
5. If dropping Maven 3 support, document clearly in README/CI/release notes; never open `[3.9,)` without verification.

Enforcer config can follow plugin `3.6.3` as in the demo, though plugin versions may change under newer guidelines. Never disable Enforcer altogether just for a "green build"; it may enforce other rules on dependencies, Java, or duplicate classes.

## 23. Migrating Maven 3 to Maven 4 in Three Phases

Per Apache Maven's "Starting with Maven 4" guide:

**Phase 1 — Prepare:** run a supported Maven 3.9 release, satisfy JDK 17, upgrade plugins to Maven 3-compatible versions, and fix warnings/duplicates/broken configs.

**Phase 2 — Test in parallel:** run Maven 4 in a separate CI lane on the same project with **minimal POM edits that remain Maven 3-compatible** while preserving both runtimes. Compare effective configurations, tests, and artifacts.

**Phase 3 — Migrate optional features:** once ready to drop Maven 3, evaluate `modelVersion` `4.1.0`, `<subprojects>`/new lifecycle structures, and Maven 4-only features. This changes **POM readability/buildability**: Maven 3 cannot parse the full new model.

Maven 4 requires JDK 17 to run. **Do not bump `<modelVersion>4.1.0</modelVersion>` while still obligated to support Maven 3** just because a tool suggests it. When adopting Maven 4, check changed defaults such as `installAtEnd`/`deployAtEnd`, lifecycle phase names, plugin compatibility, and metadata publishing.

Do not bundle a Maven 3→4 migration with upgrading all application dependencies at once. Those are two separate failure classes with different test matrices.

## 24. Maven Upgrade Tool (`mvnup`): Check First, Apply Later

Apache Maven 4 (starting in `4.0.0-rc-4`) ships `mvnup`. **It is not available in Maven 3.9.x** and does not replace human review.

In a **clean** project checkout with an installed Maven 4 distribution, inspect possible conversions without editing POMs:

~~~bash
mvnup check --model-version 4.0.0 --all
~~~

`--model-version 4.0.0` keeps the POM model readable by Maven 3 (other changes still require inspection). Once the team agrees to drop Maven 3, inspect:

~~~bash
mvnup check --model-version 4.1.0 --all
~~~

Once ready and the plan is reviewed, the tool provides the **actual edit** command:

~~~bash
mvnup apply --model-version 4.1.0 --all
~~~

**Never run `apply` on a project with uncommitted changes**. After applying:

~~~bash
git status --short
git diff --check
git diff -- '**/pom.xml'
~~~

Per Maven docs, the tool supports `--plugins`, `--model`, `--infer`, and `--directory`. If the goal is checking/updating plugin compatibility only, pick a **narrow scope**:

~~~bash
mvnup check --plugins
~~~

Consider `mvnup apply --plugins` only after review. Generated edits may include plugin versions, duplicate config cleanup, parent `relativePath` fixes, deprecated phases, and Maven 4-specific model features.

**Important:** `mvnup check` tells you *what the tool can change*, not whether build/tests/runtime/CI will pass; `apply` does not preserve Maven 3 support if target model is 4.1.0. Every hunk needs an owner and a rationale.

## 25. OpenRewrite: Use `dryRun` to Preview Recipes Before Editing

OpenRewrite's Maven plugin supports goals:

~~~text
rewrite:dryRun    -> analyzes and generates patch/warnings without editing sources
rewrite:run       -> applies recipes and modifies source files/POMs
rewrite:runNoFork -> non-forking lifecycle variant
~~~

An official Maven recipe is:

~~~text
org.openrewrite.maven.MigrateToMaven4
~~~

This recipe bundles many transformations, such as updating expressions/lifecycle phases, cleaning duplicate dependencies/plugins, HTTPS repositories, and upgrading Maven 4-incompatible plugins. **It can modify many files/hunks**, so never run it before reviewing the recipe and committing baseline source.

Safe workflow:

1. Pin **`rewrite-maven-plugin` version** and recipe artifact/version per docs/approved build tool policy.
2. Configure the chosen recipe **on a dedicated branch**.
3. Run `mvn rewrite:dryRun`, inspecting patches under `target/rewrite` and warning logs.
4. Review which recipes touch which files, and whether model/lifecycle or repository URLs change.
5. Only then run `mvn rewrite:run` to apply edits, followed by `git diff --check` and hunk-by-hunk inspection.
6. Run the Maven/JDK/CI compatibility matrix after applying, cross-checking artifacts and dependency graphs.
7. If the patch contains unexplained edits, **do not merge**; refine the recipe or split into smaller recipes.

**The short commands above work only when the OpenRewrite plugin and recipes are configured/installed.** They do not run out-of-the-box on any POM without dependencies. Never use `LATEST` wildcards for plugin recipes on unreviewed release pipelines.

Dry runs may also write patch files under `target/rewrite`, so **"does not edit source" is not the same as "produces zero temporary/report files"**.

## 26. Comparing `mvnup` vs OpenRewrite for Maven 4

| Criterion | `mvnup` | OpenRewrite |
| --- | --- | --- |
| Availability | Bundled with Maven 4 from rc-4. | Maven plugin + recipe dependencies. |
| Inputs | Maven POMs/subprojects. | Java/XML/POM, any files supported by recipes. |
| Inspection | `mvnup check`. | `rewrite:dryRun`. |
| Application | `mvnup apply`. | `rewrite:run`/`runNoFork`. |
| Scope selection | `--model`, `--plugins`, `--infer`. | One or more named recipes. |
| Risk | Alters POM model/plugins/inference. | Broad batch refactoring across code/POMs. |
| Limits | Does not replace tests/business logic review. | Recipes cannot understand every custom build flow. |
| Follow-up | Git diff, full builds, CI matrix. | Git diff, full builds, CI matrix. |

Do not necessarily run **both** on the same checkout and merge everything together. Each tool can touch the same POM and yield different diffs; run them **on separate branches** to compare, choose a strategy, or sequence them only when you understand the incremental transformations.

For Maven 3.9.x when bumping a single library, `mvnup` is **inappropriate**: use Versions Plugin and tests. For Maven 4 migration, `mvnup` is Apache Maven's native tool; OpenRewrite helps when broader recipes or standardized multi-repo transformations are needed.

## 27. Reviewing `modelVersion` and Maven 4-Only Edits

Two POM model versions:

~~~xml
<modelVersion>4.0.0</modelVersion>
~~~

and:

~~~xml
<modelVersion>4.1.0</modelVersion>
~~~

**It is more than bumping a number.** Apache Maven 4 introduces model version `4.1.0` for new POM features like root/subprojects/BOM packaging/inference. Maven 3 does not support the new model like Maven 4.

Inspect these hunks after upgrade tools run:

- `<modelVersion>`, XML namespace/schema location.
- `<modules>`/`<subprojects>` and root project markers.
- Parent `groupId`/`version` inference; omitted dependency versions.
- Cleaned-up duplicate plugin/dependency declarations: did the effective model change?
- Removed/deprecated phase names and execution bindings.
- Plugin versions/parameters and Maven 4 minimum versions.
- Lifecycle defaults `installAtEnd`/`deployAtEnd`, affecting artifact promotion.
- Repository URLs/HTTPS, `relativePath`, and profile activation.
- CI Wrapper runtime/JDK Enforcer ranges and published consumer POMs.

For each hunk, note "Maven 4 required compatibility fix" or "optional cleanup", then verify the diff with tests. **Omitting a POM version** can allow internal modules to build while breaking external consumers if no valid consumer POM is emitted; verify the published artifact.

## 28. CI Matrix: Testing Old and New Runtimes While Supporting Both

A Maven runtime migration should have at least two lanes:

~~~text
Lane A: approved Maven 3.9.x + JDK17 -> clean verify, report/test artifacts
Lane B: chosen Maven 4.x + JDK17    -> clean verify, report/test artifacts
                                    |
                                    v
                         compare tests, dependency trees,
                         build plugin behavior, resulting JAR/POM
~~~

**Demo note:** the Enforcer POM currently sets `[3.9,4.0)`, so the Maven 4 lane **will fail** unless the range is updated. That is a **policy to review** on the migration branch, never an excuse to disable validation.

CI can use separate Maven installations or Wrapper distributions across jobs, yet verify real `mvn -version`/`./mvnw -version`; a matrix changing only a `MAVEN_VERSION` variable name does not prove the runtime actually changed.

Additional checks: Java compiler output, Surefire test discovery, Failsafe/integration, Shade/Assembly packaging, source/Javadoc/manifest, installed POM, deployment repository metadata, signing/certificates, and runtime container smoke tests. In multi-module builds, check reactor ordering, parent/BOM inheritance, and artifacts per module.

Never publish releases straight from a trial lane; move production pipelines only after compatibility verification and approvals complete.

## 29. Inspect Every Tool Hunk, Including Unexpected Edits

Example plugin version bumped automatically by a tool:

~~~diff
 <plugin>
     <artifactId>maven-surefire-plugin</artifactId>
-    <version>3.5.2</version>
+    <version>3.5.3</version>
 </plugin>
~~~

This is a **simulated diff**, not claiming 3.5.3 is appropriate or present in your project. Reviewers must check:

- Does this release exist in a trusted repository, meeting Maven/JDK requirements?
- Did JUnit engine/test discovery behavior change?
- Are any parameters deprecated or defaults changed?
- Did unit/integration tests drop to "0 tests run" while returning exit 0?
- Are test reports in `target/surefire-reports` valid?
- Did licenses/security advisories for plugin dependencies change?

A tiny `<version>` diff can carry **major runtime impact**. After updating, compare before/after test counts—never just look at `BUILD SUCCESS`.

**For configs auto-deleted by tools:** document proof of redundancy from effective POM/official migration docs. If unsure why a line was removed, revert that hunk or split it into a separate ticket. A tool cannot know every custom CI release contract in an organization.

## 30. Recording a Change Ledger for Auditable Review

Create a change ledger in the PR description (no extra file required):

| # | File/Hunk | Tool | Why Needed | Validation | Decision |
| --- | --- | --- | --- | --- | --- |
| 1 | `pom.xml` commons prop 3.14→3.17 | Versions `set-property` | Scheduled upgrade demo | tree, JUnit, smoke | Keep if pass. |
| 2 | `pom.xml` Enforcer Maven range | Manual/review | Allow Maven 4 lane | Maven 3/4 matrix | Keep after approve. |
| 3 | `.mvn/wrapper/*` | Wrapper Plugin | Pin distribution | SHA, Unix/Windows wrapper | Keep if trusted. |
| 4 | POM duplicate plugin removal | `mvnup` or Rewrite | Maven 4 compatibility | effective POM diff, full tests | Keep only if equivalent. |

**This sample ledger** is not a record of executed changes. Every edit should link to its exact hunk and test evidence rather than a vague "upgraded dependencies" summary.

When a tool produces hundreds of hunks, group them by category: API compatibility, repository/security, plugin migration, formatting. If any change cannot be explained, the PR **is not ready for review**, even if the build is green.

## 31. Safe Rollback Without Disrupting Others' Work

When a freshly applied edit causes failures, the safest rollback is **reverting the dedicated upgrade commit** or restoring **only the upgrade's files/hunks** after confirming no unrelated edits exist.

Commands to inspect commits/working tree:

~~~bash
git status --short
git diff -- pom.xml
git log --oneline -5
~~~

If a file on a dedicated demo branch **holds no unrelated edits to preserve**, you can roll back just that file:

~~~bash
git restore -- pom.xml
~~~

**Warning:** `git restore` discards **all uncommitted edits in the specified file**, including unrelated work. Use only deliberately after preserving anything needed. For already-merged commits, standard review practice is `git revert <commit-sha>` or a rollback PR rather than rewriting shared history.

MojoHaus Versions Plugin provides `versions:revert` and `versions:commit` to manage its own backup files, yet **`versions:commit` does not create a Git commit**. Once following a Git-managed commit workflow, never run `versions:revert` blindly after other edits or when backups are left over from an earlier run.

Never run `git reset --hard`, `git clean -fdx`, or wipe `target`/backups across a shared workspace just to "undo a tool upgrade".

## 32. Common Errors When Using Upgrade Tools

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| `display-*` shows no new versions | Repo metadata, mirror, filter, profile, version rules | Verify real releases and tool config. |
| `set-property` edits version but build fails | API/binary incompatibility or JDK minimum | Read changelog, test, roll back target. |
| `-DnewVersion` misses intended property | Wrong property name or POM in another module | Check effective POM and `git diff`. |
| Tool edits unexpected POMs | Parent/aggregator/reactor behavior | Inspect per hunk, narrow scope. |
| `pom.xml.versionsBackup` appears | Default Versions Plugin backup | Review, never commit backup as source. |
| `mvnup` command not found | Running Maven 3 or distribution lacks tool | Use compatible Maven 4, don't invoke as Maven 3 goal. |
| Maven 4 POM 4.1 fails on Maven 3 | Model 4.1 is Maven 4-only | Keep 4.0.0 during dual-support. |
| Maven 4 lane fails Enforcer | Maven 3-only rule still active | Review and adjust version policy. |
| Plugin goal disappears | Changed version/plugin API/lifecycle | Check plugin release notes and effective bindings. |
| CI tests pass yet fewer tests run | Surefire/Failsafe discovery/config changed | Compare test counts and reports, not just exit code. |
| Wrapper has unfamiliar URL | Scripts/URL modified outside policy | Stop, verify SCM source and checksums. |
| CI runs old Maven despite Wrapper edit | Job invokes `mvn` instead of `./mvnw` or stale cache | Check command and Maven version log. |
| OpenRewrite `dryRun` only prints patch | Goal does not edit source | Review patch, run `rewrite:run` only after approval. |
| Recipe rewrites HTTP→HTTPS repos | Security/migration fix alters endpoints | Verify internal TLS/proxy/mirror policy. |
| One-line parent/BOM edit shifts many artifacts | Managed versions changed | Compare dependency trees across full reactor. |
| "Latest plugin" requires Maven 4 | Minimum Maven raised | Pick a Maven 3-compatible release first. |
| Native/image smoke test fails | JDK/native lib/container mismatch | Test actual target image/runtime. |
| Security scan passed earlier yet CVE appears later | Advisory feed updates over time | Scan periodically and on release SBOM. |
| Generated Java source unseen by compiler | Changed plugins/phase/source roots | Check `generate-sources` and compile inputs. |
| Output JAR changed while tests pass | Packaging/plugins/manifest changed | Compare artifact contents/checksums/provenance. |
| Too many unrelated formatting diffs | Formatter/recipe reflow | Split formatting commit so semantics are reviewable. |

## 33. What Evidence Should a Good Upgrade PR Include?

A pull request should contain:

~~~text
Purpose: [specific dependency/plugin/Maven runtime change]
Baseline: Maven X + JDK Y, tests N passing
Scope: list of Maven modules and files changed
Tool/command: exact version-pinned command, check vs apply
Generated changes: git diff/stat, reviewed hunk explanations
Resolved graph: before vs after, direct/transitive changes
Compatibility: Maven/JDK matrix, plugin minimum requirements
Quality gates: compile, JUnit, integration, runtime smoke, SCA/license
Artifacts: POM/JAR/manifest/release metadata comparison as relevant
Security: repo URLs/credentials unchanged or approved
Rollback: revert isolated commit/restore approved artifact
Approval: owners for affected platform/modules
~~~

This is a **PR description template**, never a license to fabricate evidence logs without running commands. Link to **actual** CI runs and artifacts after execution—never mark "PASS" from memory.

Only when you can explain **every file/hunk**, have executed the right tests, and have a rollback path should an upgrade be considered safe to merge.

## 34. Step-by-Step Operational Checklist

- [ ] Target precisely defined: Maven runtime, JDK, wrapper, BOM, dependency, plugin, or CI.
- [ ] Official migration guide/changelog read for the target version.
- [ ] Clean baseline on a dedicated branch, with source commit recorded.
- [ ] Actual Maven/JDK versions and baseline tests recorded.
- [ ] `versions:display-*` run prior to POM-modifying goals where appropriate.
- [ ] One target version chosen with rationale, not blindly "latest everything".
- [ ] Write commands use pinned tool versions and run separately from lifecycle `verify`.
- [ ] `git status --short` and `git diff --check` run after every write.
- [ ] Every changed hunk read, including unexpected POM/CI/wrapper edits.
- [ ] No unapproved changes to URLs/secrets/permissions.
- [ ] `help:effective-pom`, resolved dependency tree, and required profiles verified.
- [ ] Transitive changes from parent/BOM checked across all affected modules.
- [ ] Compile/unit/integration/contract/runtime tests run per risk.
- [ ] Test counts, test reports, and artifact outputs compared before/after.
- [ ] Maven 3→4 has its own compatibility lane, JDK 17, and Enforcer rule review.
- [ ] `mvnup check` or `rewrite:dryRun` patches reviewed before `apply`/`run`.
- [ ] POM model 4.1.0 adopted only once Maven 4-only builds are accepted.
- [ ] Wrapper distribution URL and checksum verified against trusted sources.
- [ ] No `pom.xml.versionsBackup`/temp patches or generated caches committed outside policy.
- [ ] CVE/license/security alerts verified against current feeds.
- [ ] Owner/approval/isolated commit/rollback plan in place.
- [ ] CI does not accept untrusted build inputs in privileged release jobs.
- [ ] README/CI/release notes document minimum Maven/JDK post-migration.

## 35. Self-Check Questions

1. **Does Versions Plugin `display-dependency-updates` edit the POM?** No; it reports candidates.
2. **Does `set-property` verify the new version is compatible?** No; it sets the property and requires testing.
3. **Does `versions:commit` create a Git commit?** No; it manages Versions Plugin backup files.
4. **Why inspect `git status --short` after an update?** To spot backup, newly created, and edited files.
5. **Can a one-line BOM upgrade pull in many dependencies?** Yes; compare the effective graph.
6. **Does bumping Compiler Plugin upgrade the Maven distribution?** No.
7. **Does changing `maven.compiler.release` install a new JDK?** No.
8. **Is `mvnup` available in Maven 3.9.x?** No; it ships in Maven 4 starting with `4.0.0-rc-4`.
9. **How do `mvnup check` and `apply` differ?** `check` inspects; `apply` edits POMs.
10. **Can `modelVersion 4.1.0` still build with Maven 3?** No, per Maven 4 guidance.
11. **Does OpenRewrite `dryRun` modify source?** No, it produces reports/patches; `run` applies edits.
12. **Should you run OpenRewrite and `mvnup` together on a dirty checkout?** No; isolate branches/changes.
13. **Can Maven Wrapper Plugin generate multiple files?** Yes; read diffs for both scripts and config.
14. **Does the latest plugin version always run on Maven 3?** No; verify minimum requirements.
15. **Does `BUILD SUCCESS` guarantee Surefire ran the intended test suite?** No; compare test counts and reports.
16. **Can you always roll back using `git restore -- pom.xml`?** No; it discards all uncommitted edits in the file.
17. **Why compare JAR/POM artifacts after bumping a build plugin?** Packaging/metadata outputs can change even when tests pass.
18. **Can "latest dependency" replace full security review?** No.
19. **Is a Maven 4 CI lane failing a Maven 3-only Enforcer rule a Maven 4 bug?** Not necessarily; it is enforced policy.
20. **When should automated tool changes be accepted?** When every hunk is understood, tests and compatibility pass, and rollback exists.

## 36. Official Documentation and Guidance Sources

- [Apache Maven — Starting with Maven 4](https://maven.apache.org/guides/mini/guide-migration-to-mvn4): prepare → test → migrate sequence, JDK 17, plugin compatibility, and model 4.1.0.
- [Apache Maven — Maven Upgrade Tool (`mvnup`)](https://maven.apache.org/tools/mvnup.html): `check`/`apply`, `--model-version`, `--model`/`--plugins`/`--infer`.
- [Apache Maven — What's new in Maven 4](https://maven.apache.org/whatsnewinmaven4.html): Maven 4 features and compatibility changes.
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/wrapper/): `mvnw`, `mvnw.cmd`, and distribution pinning.
- [Apache Maven Wrapper Plugin — `wrapper:wrapper`](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/wrapper-mojo.html): parameters, generated files, and checksum support.
- [MojoHaus — Versions Maven Plugin](https://www.mojohaus.org/versions/versions-maven-plugin/): goals and version management.
- [MojoHaus — Versions Maven Plugin usage](https://www.mojohaus.org/versions/versions-maven-plugin/usage.html): read-only vs write goals, backup/commit/revert.
- [MojoHaus — `versions:set-property`](https://www.mojohaus.org/versions/versions-maven-plugin/set-property-mojo.html): `property`, `newVersion`, and absence of sanity checks.
- [MojoHaus — `display-plugin-updates`](https://www.mojohaus.org/versions/versions-maven-plugin/display-plugin-updates-mojo.html): available plugin versions and Maven version requirements.
- [OpenRewrite — Maven Plugin Configuration](https://docs.openrewrite.org/reference/rewrite-maven-plugin): `dryRun`/`run` and plugin setup.
- [OpenRewrite — Migrate to Maven 4 recipe](https://docs.openrewrite.org/recipes/maven/migratetomaven4): named recipe and POM transformations.
- [Apache Maven — Enforcer `requireMavenVersion`](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html): version range gating.
- [Apache Maven — Enforcer `requireJavaVersion`](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html): checks JDK running Maven.
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive dependencies, BOM, and management.
- [Apache Maven Dependency Plugin — `dependency:tree`](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): resolved graph.
- [Apache Maven Help Plugin — `effective-pom`](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): effective configuration.
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases and plugin executions.
- [Apache Maven — Maven POM Reference](https://maven.apache.org/pom.html): model/repositories/plugins/properties.
- [Git — `git diff` documentation](https://git-scm.com/docs/git-diff): diff options and patch review.
- [Git — `git restore` documentation](https://git-scm.com/docs/git-restore): when restore discards uncommitted changes.

**Conclusion:** Upgrade tools reduce manual toil, **yet never assume responsibility for review**. Start from a green baseline, use Versions Plugin to inspect candidates, bump one justified target, review every Git hunk, verify effective POM/resolved graph/tests/artifacts, and only then commit. When migrating Maven 3→4, prepare JDK 17 and plugin compatibility, test in parallel, and apply `mvnup check/apply` or OpenRewrite recipes with control; adopt model 4.1.0 only when accepting Maven 4-only builds. **Never merge any auto-generated change that you cannot explain and verify.**
