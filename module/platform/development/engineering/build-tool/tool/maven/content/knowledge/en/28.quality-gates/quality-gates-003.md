# Dependency Convergence, Banned Versions, and Duplicate Dependencies in Maven

## 1. Objective: Turning Dependency Risks into a Quality Gate

Maven automatically resolves direct and transitive dependencies to assemble the classpath for compiling, testing, and running an application. A successful build **does not mean** the project's dependency graph complies with version policies, security rules, or is free of duplicate classes.

Three distinct problems must be separated:

1. **Dependency convergence**: different dependency paths request the same artifact at **different versions**. Maven can pick a single version via dependency mediation, yet disagreement within the graph still exists.
2. **Banned versions/artifacts**: a dependency (direct or transitive) matches a disallowed rule, for example `org.slf4j:slf4j-simple:2.0.12` banned **by the project's illustrative policy**.
3. **Duplicate dependencies** have at least two meanings:
   - **Duplicate POM declaration**: the same `groupId:artifactId:type:classifier` is declared multiple times inside a POM's `<dependencies>`.
   - **Duplicate classes**: two **different** JARs contain the same class name, for example both containing `org/apache/commons/logging/Log.class`.

These phenomena **are not synonymous**, are not caught by the same Enforcer rule, and have different fixes.

This lesson focuses on the **Maven Enforcer Plugin** as an automated quality gate, using these rules:

- `dependencyConvergence`.
- `bannedDependencies`.
- `banDuplicatePomDependencyVersions`.
- `banDuplicateClasses` from **MojoHaus Extra Enforcer Rules** (not a built-in rule).
- Supplemental rules when needed: `requireUpperBoundDeps` and `banDynamicVersions`.

After this lesson, you will be able to design a quality gate at the `validate` phase, read Enforcer errors, inspect with `dependency:tree`, fix issues via version alignment, BOMs, exclusions, or removing invalid declarations, and integrate checks into CI.

Examples use **Java 17+**, Maven 3.9.x, Apache Maven Enforcer Plugin **3.6.3**, and MojoHaus Extra Enforcer Rules **1.12.1**. Versions are pinned for reproducibility; do not interpret them as claims about all future latest releases.

## 2. Why Is `BUILD SUCCESS` Not Always Enough?

An example dependency graph:

~~~text
my-app
├── framework-a:1.0
│   └── shared-api:1.0
└── framework-b:2.0
    └── shared-api:2.0
~~~

Maven does not simply put both versions of the same artifact on the classpath. **Dependency mediation** determines the winning version by proximity rules:

- The version on the dependency path **closer to the root project** usually wins (nearest definition).
- At equal depth, the **first declaration** usually wins.
- Direct dependency declarations and `dependencyManagement` can steer the outcome according to Maven rules.

Consequently, the app may compile against `shared-api:1.0` while one library was compiled against `shared-api:2.0`. Not every mismatch fails immediately; some surface only at runtime when executing a code path with binary incompatibility, such as `NoSuchMethodError`, `NoClassDefFoundError`, or resource/service provider failures.

**Enforcer does not replace the Maven Resolver.** It does not rewrite the dependency graph or upgrade versions automatically. It **evaluates the graph/policy** and fails the build so developers must decide how to resolve it.

## 3. Four Violation Types: Comparison Table

| Issue | Scenario | Appropriate Rule | Inspection Scope |
| --- | --- | --- | --- |
| Non-convergent versions | A -> C:1.0 and B -> C:2.0 | `dependencyConvergence` | Paths/versions in the dependency tree |
| Banned artifact or version | `legacy-lib:1.5` is disallowed | `bannedDependencies` | Dependencies matching include/exclude patterns, direct/transitive |
| Duplicate dependency declaration | Two entries with same GA/type/classifier in POM | `banDuplicatePomDependencyVersions` | Declarations in the project POM |
| Duplicate classes across JARs | JAR X and Y both contain `p/q/Service.class` | `banDuplicateClasses` (extra rule) | Class entries inside dependency JARs |

A **fully converged** dependency tree can still contain **two JARs with different coordinates carrying the same class**. Conversely, a POM with no duplicate declarations can still have version conflicts in transitive dependencies.

Never use one rule as a substitute for all the other checks.

## 4. How the Maven Enforcer Plugin Works

The Maven Enforcer Plugin runs the **rules** you configure. Its main goal is:

~~~text
org.apache.maven.plugins:maven-enforcer-plugin:enforce
~~~

The `enforce` goal is designed to bind to the Maven lifecycle; its **default phase is `validate`** per plugin metadata. When the plugin is declared with an execution and goal, the command:

~~~bash
mvn -B -ntp clean verify
~~~

typically runs Enforcer very early, **before compile/test/package**.

If a rule reports a violation and `fail=true`, Maven terminates with a nonzero exit code; CI should treat this as a **quality gate failure**.

Key options:

- `<fail>true</fail>`: fails the build on rule failure; this is the default.
- `<failFast>false</failFast>`: continues evaluating remaining rules to collect multiple errors instead of stopping at the first failure; defaults to `false` on the goal.
- `<skip>true</skip>` or CLI `-Denforcer.skip=true`: **bypasses the quality gate**; use only under controlled diagnostic conditions, never in official CI.
- `<rules>...</rules>`: the active set of rules.
- The plugin can execute **once per module** in a reactor rather than as a single repository-wide check.

**Important for parent POMs:** placing a plugin only in `<pluginManagement>` mainly supplies version/configuration **when the plugin is used**. To actually run the execution, declare the plugin in `<build><plugins>` of the parent or modules, with inheritance aligned to repository policy.

## 5. How Does Dependency Convergence Work?

The `dependencyConvergence` rule requires paths leading to the same dependency artifact to agree on a single version. It inspects the **declared/resolved paths in the graph**, not just which version Maven ultimately places on the classpath.

Example:

~~~text
policy-demo:1.0.0
├── org.slf4j:slf4j-api:2.0.13          (direct)
└── org.slf4j:slf4j-simple:2.0.12     (direct)
    └── org.slf4j:slf4j-api:2.0.12    (transitive)
~~~

By nearest definition, Maven typically chooses `slf4j-api:2.0.13` because it is a direct dependency. Yet the two paths still **request** 2.0.13 and 2.0.12. Enforcer `dependencyConvergence` detects this conflict even though Maven excluded version 2.0.12 from the effective classpath via mediation.

That is the core idea of **convergence**: not merely forcing a single JAR at runtime, but requiring **all relevant dependency paths to align**.

### Mismatches Do Not Always Cause Immediate Runtime Failures

With two nearby SLF4J versions, a simple app may still run even though Enforcer fails. Successfully executing one code path **does not prove** the libraries are completely compatible or that policy is met.

Do not predict "this will definitely throw `NoSuchMethodError`" without evidence. Enforcer checks graph consistency; runtime errors depend on which APIs are actually invoked.

### Basic Configuration Syntax

~~~xml
<dependencyConvergence/>
~~~

Or when customization is needed:

~~~xml
<dependencyConvergence>
    <uniqueVersions>false</uniqueVersions>
</dependencyConvergence>
~~~

`uniqueVersions=false` is the default: for SNAPSHOTs, logical SNAPSHOT versions are compared rather than timestamped build identifiers. Set to `true` only when policy requires distinguishing timestamped SNAPSHOT artifacts.

### Default Scopes

According to rule documentation, `dependencyConvergence` **excludes `provided` and `test` from error calculations by default** via `excludedScopes`. If a project needs to block conflicts on the test classpath as well, configure scopes per documentation rather than assuming all test-only mismatches are caught.

Example focusing on specific groups:

~~~xml
<dependencyConvergence>
    <includes>
        <include>org.slf4j</include>
        <include>com.fasterxml.jackson.core</include>
    </includes>
</dependencyConvergence>
~~~

This is a **rule configuration snippet**, not a full POM. `includes` narrows the artifacts checked; `excludes` creates exceptions. Do not create overly broad exceptions just to make the pipeline green: you may hide a real conflict.

## 6. Banned Versions: `bannedDependencies`

The built-in `bannedDependencies` rule fails the build if a dependency matches `<excludes>`, minus exceptions defined in `<includes>`.

**Illustrative policy example (not a security advisory):**

~~~xml
<bannedDependencies>
    <excludes>
        <exclude>org.slf4j:slf4j-simple:[2.0.12]</exclude>
    </excludes>
    <message>
        Ban 2.0.12 by this lab's version-alignment policy.
    </message>
</bannedDependencies>
~~~

Meaning: no dependency with coordinates `org.slf4j:slf4j-simple` at **exact version 2.0.12** may appear in the graph scopes inspected by the rule.

**This does not assert version 2.0.12 has a CVE.** Here it is simply a version disallowed by **the lab's policy**. In real projects, banned version lists should rest on documented technical, security, licensing, organizational, or compatibility decisions.

### `searchTransitive`

Default:

~~~xml
<searchTransitive>true</searchTransitive>
~~~

Meaning both direct **and transitive** dependencies are checked. To check direct dependencies only:

~~~xml
<searchTransitive>false</searchTransitive>
~~~

Do not disable transitive checking if your policy is "keep this artifact off the runtime classpath," because a third-party library could bring it in.

### Banned Coordinate Format

Maven Enforcer documentation specifies:

~~~text
groupId[:artifactId][:version][:type][:scope][:classifier]
~~~

Segments after `groupId` are optional. Wildcards `*` can match partial or full segments.

Examples:

| Pattern | Primary Meaning |
| --- | --- |
| `org.legacy` | Ban every artifact in a specific `groupId` |
| `org.legacy:old-api` | Ban a specific `artifactId` regardless of version |
| `org.slf4j:slf4j-simple:[2.0.12]` | Ban exact version 2.0.12 |
| `org.example:lib:[1.0,2.0)` | Ban versions >= 1.0 and below 2.0 |
| `org.example:*:*:jar:test` | Ban JAR artifacts from the group in `test` scope |
| `org.example:*:[3.0,)` | Ban versions 3.0 and above, if that is the actual policy |

**Maven/Enforcer version range note:** a bare version like `2.0.12` in a pattern should not be assumed to mean "only exact 2.0.12." The `bannedDependencies` documentation explains that a bare version can mean **a minimum threshold**; to ban a single exact version, write **`[2.0.12]`**.

### `includes` Is an Exception List, Not a Standalone Allowlist

~~~xml
<bannedDependencies>
    <excludes>
        <exclude>org.example:*</exclude>
    </excludes>
    <includes>
        <include>org.example:approved-api</include>
    </includes>
</bannedDependencies>
~~~

Here `includes` exempts an artifact from the set matched by `excludes`. Without `excludes`, `includes` alone **does not** create an "allow only this exact list" policy.

To build a strict allowlist, design patterns/exceptions carefully and test against the actual resolved graph.

## 7. Duplicate Dependency Type 1: Duplicate POM Declarations

In the same POM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.13</version>
    </dependency>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.12</version>
    </dependency>
</dependencies>
~~~

These are **two declarations with the same GA/type/classifier**. They do not become "two distinct dependencies" merely because their versions differ.

The Maven model expects dependency declarations within a list to have a unique key based on:

~~~text
groupId : artifactId : type : classifier
~~~

`banDuplicatePomDependencyVersions` detects this duplicate declaration pattern and fails the build as configured. Maven 3 may emit a warning while reading the model, but **you should not rely on warnings** as a quality gate. Other Maven versions may handle invalid models more strictly.

**Common pitfall:** the rule name contains the word "Versions," yet the issue is **duplicate key declarations**, even when both declarations specify the exact same version. This rule is not a scanner for duplicate classes across JARs.

How to fix:

- Keep **a single declaration** inside `<dependencies>`.
- To centralize shared version management, declare the version in `<dependencyManagement>` of the appropriate parent/BOM.
- Never add the same dependency twice (once for compile and once for test); that is usually a modeling mistake.

## 8. Duplicate Dependency Type 2: Duplicate Classes Across JARs

Two artifacts can have different coordinates yet contain the exact same fully qualified class name:

~~~text
library-a.jar
  └── org/apache/commons/logging/Log.class

library-b.jar
  └── org/apache/commons/logging/Log.class
~~~

Java class loading may select an implementation based on classpath or module loader order, making behavior unpredictable; differing class bytecode can trigger `LinkageError`, `NoSuchMethodError`, or incompatible runtime behavior.

**Maven dependency mediation does not solve this completely**, because the two JARs have **different GAs**. Picking one version for the same GA does not detect class collisions with a differently named artifact.

Appropriate rule:

~~~xml
<banDuplicateClasses/>
~~~

However, it is **not a built-in Enforcer rule**. You must add a plugin dependency:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>extra-enforcer-rules</artifactId>
        <version>1.12.1</version>
    </dependency>
</dependencies>
~~~

Place this block **inside `<plugin>maven-enforcer-plugin</plugin>` itself**, not inside project `<dependencies>`. These are two separate classpaths: the Enforcer plugin needs to load the extra rule class, whereas your Java application does not need `extra-enforcer-rules` as a runtime dependency.

### Controlling the Rule

~~~xml
<banDuplicateClasses>
    <findAllDuplicates>true</findAllDuplicates>
    <ignoreWhenIdentical>false</ignoreWhenIdentical>
</banDuplicateClasses>
~~~

- `findAllDuplicates=true`: reports multiple duplicate classes instead of stopping at the first error.
- `ignoreWhenIdentical=false`: treats even byte-for-byte identical class files as duplicates. This is strict and the default behavior.
- `ignoreWhenIdentical=true`: permits duplicates if bytecode is identical; enable only with clear justification and runtime/classloader review.
- `ignoreClasses`: exception list by class name/wildcard.
- `scopes`/`ignoredScopes`: controls which scopes are scanned.
- `searchTransitive`: per rule configuration/docs, controls scanning transitive dependencies.

This rule inspects **class entries inside dependency artifacts**; do not treat it as a general proof that a final application JAR/uber JAR or container classpath is completely free of duplicate classes. When shading, repackaging, or using custom framework loaders, add artifact/runtime checks.

## 9. Distinguishing Duplicate Declarations from Duplicate Classes

| Criterion | Duplicate POM Dependency | Duplicate Class |
| --- | --- | --- |
| Target | Dependency declarations in POM | Class files inside dependency JARs |
| Must share same GA? | Yes, by dependency uniqueness key | No |
| Requires two different versions? | No | No |
| May Maven model warn? | Yes | Not necessarily |
| Built-in Enforcer rule? | Yes | No, requires `extra-enforcer-rules` |
| Fix | Remove duplicate declaration | Remove/exclude colliding JAR, swap bridge, adjust packaging |
| Caught by `dependencyConvergence`? | Not that rule's purpose | Not that rule's purpose |

**A classic case:** `commons-logging:commons-logging` and `org.springframework:spring-jcl` can both provide classes in the `org.apache.commons.logging` namespace. These are **two distinct artifacts** and can trigger a duplicate-class policy if both exist in the scanned dependency set.

Do not try to fix a duplicate-class violation by putting only one of the two GAs in `dependencyManagement`: version management does not merge two differently named JARs into a single dependency.

## 10. A Runnable Java 17 POM to Test Enforcer

We will create a single project that clearly demonstrates **`dependencyConvergence` + `bannedDependencies`** and then fix it to make the build PASS. Afterward, we will add standalone tests to observe duplicate POM declarations and duplicate classes.

Structure:

~~~text
dependency-policy-lab/
├── pom.xml
└── src/
    ├── main/java/dev/example/policy/App.java
    └── test/java/dev/example/policy/AppTest.java
~~~

The demo intentionally selects:

- Direct `slf4j-api:2.0.13`.
- Direct `slf4j-simple:2.0.12`, which transitively requires `slf4j-api:2.0.12`.
- The lab policy bans `slf4j-simple:2.0.12`.

Thus **the initial state** contains two independent errors: a version conflict and a banned version. Upgrading `slf4j-simple` to 2.0.13 resolves both errors.

### 10.1. `pom.xml` — Version Intentionally Failing at `validate`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>dependency-policy-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.13</version>
        </dependency>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-simple</artifactId>
            <version>2.0.12</version>
            <scope>runtime</scope>
        </dependency>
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
                <version>3.2.5</version>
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
                        <id>dependency-quality-gate</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <fail>true</fail>
                            <failFast>false</failFast>
                            <rules>
                                <dependencyConvergence/>

                                <bannedDependencies>
                                    <excludes>
                                        <exclude>org.slf4j:slf4j-simple:[2.0.12]</exclude>
                                    </excludes>
                                    <searchTransitive>true</searchTransitive>
                                    <message>
                                        Lab policy: slf4j-simple 2.0.12 is banned.
                                    </message>
                                </bannedDependencies>

                                <banDuplicatePomDependencyVersions/>

                                <banDuplicateClasses>
                                    <findAllDuplicates>true</findAllDuplicates>
                                    <ignoreWhenIdentical>false</ignoreWhenIdentical>
                                </banDuplicateClasses>
                            </rules>
                        </configuration>
                    </execution>
                </executions>

                <dependencies>
                    <dependency>
                        <groupId>org.codehaus.mojo</groupId>
                        <artifactId>extra-enforcer-rules</artifactId>
                        <version>1.12.1</version>
                    </dependency>
                </dependencies>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**POM explanation:**

- `maven-enforcer-plugin` is in the project's `build/plugins`, so the execution is bound and **actually runs**.
- `<phase>validate</phase>` makes the quality gate fail early.
- `dependencyConvergence` compares versions across paths in the graph.
- `bannedDependencies` bans **exact** `slf4j-simple` 2.0.12; this is an illustrative policy.
- `banDuplicatePomDependencyVersions` rejects duplicate dependency declarations in the same POM.
- `banDuplicateClasses` checks overlapping class files across dependency JARs.
- `extra-enforcer-rules` is declared **as a dependency of the Enforcer plugin**, not as an application dependency.
- `slf4j-simple` uses `runtime` scope; `slf4j-api` uses `compile` scope. Having `slf4j-simple` in `runtime` scope **does not remove its transitive path to `slf4j-api`** in the dependency-resolution graph inspected; version alignment is still required.
- JUnit in `test` scope serves unit testing and is not packaged into the main JAR.
- This is an **intentionally FAILing POM**, so do not expect `mvn clean verify` to produce the app JAR in its initial state.

### 10.2. `App.java`

Path: `src/main/java/dev/example/policy/App.java`.

~~~java
package dev.example.policy;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class App {
    private static final Logger LOG = LoggerFactory.getLogger(App.class);

    private App() {
    }

    public static String message(String name) {
        return "Hello, " + name;
    }

    public static void main(String[] args) {
        LOG.debug("Starting dependency policy lab");
        System.out.println(message("Maven"));
    }
}
~~~

This Java 17 snippet uses the SLF4J API and has a valid `main` method. `LOG.debug` may not print under the default log level, so when referring to "the program's stdout" we look only at the `System.out.println` line.

**Stdout of `App.main`:**

~~~text
Hello, Maven
~~~

When executed via a Maven plugin, Maven may print additional logs; the line above is strictly **what the Java application prints**.

### 10.3. `AppTest.java`

Path: `src/test/java/dev/example/policy/AppTest.java`.

~~~java
package dev.example.policy;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void formatsMessage() {
        assertEquals("Hello, Maven", App.message("Maven"));
    }
}
~~~

The test is independent of stdout and asserts the return value; it does not need to run `main` or build a Spring context.

### 10.4. Command to Reproduce the Failure

From the `dependency-policy-lab` directory:

~~~bash
mvn -version
mvn -B -ntp clean verify
~~~

Expect Maven to finish with **BUILD FAILURE at validate**. Exact error formatting varies by plugin version and logging, but the key elements to look for are:

~~~text
Rule ... DependencyConvergence failed ...
... slf4j-api ... 2.0.13 ...
... slf4j-api ... 2.0.12 ...
Rule ... BannedDependencies failed ...
... slf4j-simple ... 2.0.12 ...
BUILD FAILURE
~~~

This is an **error content outline**, not verbatim stdout copied from a specific run.

Because the plugin fails at `validate`, Maven has not run compiler/test lifecycle goals yet; therefore `AppTest` cannot be evaluated yet. **Dependency policy QA** and **unit test QA** are separate gates.

## 11. Confirming the Root Cause with `dependency:tree`

Use the Maven Dependency Plugin with a pinned version:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dverbose
~~~

A filtered version looking only at SLF4J:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dverbose -Dincludes=org.slf4j
~~~

The `-Dverbose` flag on `dependency:tree` requests displaying dependency nodes omitted due to conflicts or duplicates, subject to plugin capabilities.

Expected output shape:

~~~text
dev.example:dependency-policy-lab:jar:1.0.0
+- org.slf4j:slf4j-api:jar:2.0.13:compile
+- org.slf4j:slf4j-simple:jar:2.0.12:runtime
|  \- (org.slf4j:slf4j-api:jar:2.0.12:runtime - omitted for conflict with 2.0.13)
\- org.junit.jupiter:junit-jupiter:jar:5.11.4:test
~~~

The diagram abbreviates the JUnit subtree to focus on the conflict; it does not guarantee exact spacing and ordering across every Maven version.

**Reading the graph accurately:**

- Direct `slf4j-api:2.0.13` is the version chosen by mediation.
- `slf4j-api:2.0.12` is a requirement introduced via `slf4j-simple:2.0.12`.
- The `omitted for conflict` line does not eliminate this requirement from causing the convergence rule to fail.
- `bannedDependencies` is an independent check: the `slf4j-simple:2.0.12` artifact itself is present and disallowed by policy.

To write the tree to a file:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dverbose -DoutputFile=target/dependency-tree.txt
~~~

Some plugin goals invoked directly may not run the project's `validate` phase beforehand. Do not infer that the Enforcer quality gate PASSes just because `dependency:tree` succeeded; the two goals serve different purposes.

## 12. Fixing Both Convergence and `bannedDependencies` to PASS

In the lab POM, change only the dependency:

**Before:**

~~~xml
<dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-simple</artifactId>
    <version>2.0.12</version>
    <scope>runtime</scope>
</dependency>
~~~

**After:**

~~~xml
<dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-simple</artifactId>
    <version>2.0.13</version>
    <scope>runtime</scope>
</dependency>
~~~

Keep direct `slf4j-api:2.0.13`. Now both paths requesting the API converge on version 2.0.13. At the same time, `slf4j-simple:2.0.12` is no longer present in the banned range.

Re-run:

~~~bash
mvn -B -ntp clean verify
~~~

When the project and repositories are valid:

- Enforcer rules PASS.
- Main classes compile with Java 17.
- `AppTest` PASSes.
- Main JAR is created at `target/dependency-policy-lab-1.0.0.jar`.
- Maven finishes with `BUILD SUCCESS`.

**Run the application class via Maven Exec Plugin** after packaging:

~~~bash
mvn -B -ntp -q org.codehaus.mojo:exec-maven-plugin:3.5.0:java -Dexec.mainClass=dev.example.policy.App
~~~

The application prints:

~~~text
Hello, Maven
~~~

This runs code directly from the Maven project classpath via the `exec` goal; **it does not prove the main JAR is a fat/executable JAR**. Distributing a standalone CLI requires manifest configuration and runtime dependency packaging, which is a separate concern.

### A Better Way to Coordinate Versions

In multi-module projects, use a property:

~~~xml
<properties>
    <slf4j.version>2.0.13</slf4j.version>
</properties>
~~~

and reference:

~~~xml
<version>${slf4j.version}</version>
~~~

for direct SLF4J artifacts. This works well for a small group of libraries needing version alignment; when an appropriate BOM or parent `dependencyManagement` exists, prefer a unified strategy to avoid multiple sources of version truth.

## 13. Fixing via `dependencyManagement` or a BOM

In large dependency graphs, conflicts can come from libraries you do not control. Maven allows a project to control the resolved version for transitive dependencies via `dependencyManagement`.

Illustrative POM snippet:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.13</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Meaning: whenever `slf4j-api` appears in the resolved project graph, version 2.0.13 is managed according to Maven rules.

**However:** pinning the API alone does not automatically make an older provider/adapter/library binary-compatible or permitted by policy. If `slf4j-simple:2.0.12` is a banned artifact, you must **remove or upgrade that artifact itself**, not just pin the API version.

With a **BOM**:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an **example of BOM import structure**, not an assertion that `org.example:platform-bom:1.0.0` is published. Use real BOM coordinates from your framework/platform, pin the version, and inspect the effective POM to confirm management took effect.

**Key principles:**

- A BOM manages compatible versions as an intentional set.
- `dependencyManagement` **does not add dependencies** to a project; it manages versions when dependencies are declared or pulled into the graph.
- BOM and parent management do not govern Maven plugin dependencies the same way they govern project dependencies.
- When multiple BOMs manage the same artifact, understand declaration/inheritance/import precedence and inspect the effective POM.
- If the convergence rule still FAILs after importing a BOM, inspect the real paths rather than rushing to add broad excludes to Enforcer.

## 14. Fixing via `exclusions` When a Transitive Dependency Is Unneeded

Suppose `library-a` pulls in `legacy-logging` while the application has already switched to another logging implementation. You can exclude that transitive dependency along that specific path:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>library-a</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.legacy</groupId>
            <artifactId>legacy-logging</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

This is an **illustrative POM fragment**, not coordinates guaranteed to exist on Maven Central.

An exclusion affects **a single dependency path**. If another library also brings `legacy-logging` into the graph, the artifact can still appear; check all other paths.

**Warning:** Indiscriminate exclusions can trigger runtime `ClassNotFoundException`, `NoClassDefFoundError`, or service provider errors if the library truly depends on that artifact. Always check the dependency tree, run tests, and provide a compatible replacement when needed.

Exclusions also cannot fix a **duplicate declaration** violation caused by listing the same dependency twice in the POM. In that case, fix the declarations themselves.

## 15. Testing Duplicate POM Declarations

After **fixing the lab to `slf4j-simple` 2.0.13** and confirming `mvn clean verify` PASSes, **temporarily** add a second declaration of `slf4j-api` inside the same `<dependencies>`:

~~~xml
<dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.13</version>
</dependency>
~~~

This is a **second extra declaration**, not a replacement for the existing one.

Run:

~~~bash
mvn -B -ntp validate
~~~

Maven 3 may print a warning about dependency uniqueness, and the Enforcer `banDuplicatePomDependencyVersions` rule fails the build. Exact error formatting depends on the Maven version, but you should see the duplicate key `org.slf4j:slf4j-api:jar` in the project context.

**Fix:** remove the extra declaration, keeping exactly one dependency entry. Never try to "fix" it by changing the version on the second declaration: **two declarations with the same key are still duplicates**.

After testing, re-run `mvn clean verify` to confirm the POM is back in a clean state.

## 16. Testing Duplicate Classes from Two Artifacts with Different GAs

A common logging-related example:

~~~xml
<dependency>
    <groupId>commons-logging</groupId>
    <artifactId>commons-logging</artifactId>
    <version>1.2</version>
</dependency>

<dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-jcl</artifactId>
    <version>6.1.13</version>
</dependency>
~~~

These are **two intentional extra declarations** used for a standalone test **after the baseline lab PASSes**.

Both libraries serve the Commons Logging API space; their specific JARs can contain overlapping classes in the `org.apache.commons.logging` namespace. When both are present in dependencies scanned by `banDuplicateClasses`, the rule can report duplicate class files. Do not confuse this error with two versions of the same `groupId:artifactId`: here **the GAs differ**, so version mediation does not automatically drop one of them.

Run:

~~~bash
mvn -B -ntp validate
~~~

If the rule prints duplicate class names, read both artifact paths in the message. You can inspect file bytes/entry names before drawing conclusions:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dincludes=commons-logging,org.springframework:spring-jcl
~~~

The tree command confirms both artifacts are present, though **it does not prove class names collide**. To inspect the archives themselves, run `jar tf` on the exact resolved JAR files:

~~~bash
jar tf path/to/commons-logging-1.2.jar
jar tf path/to/spring-jcl-6.1.13.jar
~~~

The paths in the example are **placeholders**: substitute the real files from your local Maven repository rather than running the command literally expecting `path/to/...` to exist.

**Fix:** if a project uses Spring, normally pick the appropriate logging bridge/implementation per your stack's dependency policy; remove redundant `commons-logging` from direct dependencies or exclude it on the specific transitive path. Do not blindly remove `spring-jcl` if Spring Framework requires it.

After the test, remove the two temporary declarations or keep only what is genuinely required, then run a full `clean verify`.

## 17. Ignoring Duplicate Classes: Use Very Sparingly

If an exceptional case has been thoroughly analyzed, the rule supports:

~~~xml
<banDuplicateClasses>
    <ignoreClasses>
        <ignoreClass>com.example.generated.SomeClass</ignoreClass>
    </ignoreClasses>
    <findAllDuplicates>true</findAllDuplicates>
    <ignoreWhenIdentical>false</ignoreWhenIdentical>
</banDuplicateClasses>
~~~

This is a rule sub-configuration snippet.

**Never use**:

~~~xml
<ignoreClass>*</ignoreClass>
~~~

just to get past the check, as that renders the rule nearly useless.

And:

~~~xml
<ignoreWhenIdentical>true</ignoreWhenIdentical>
~~~

does not mean "the two JARs are identical." It only lets class files with identical bytes pass **one kind of check**. Resources, services, signatures, provenance, licenses, or overall dependency versions can still differ.

### Ignoring per Dependency

MojoHaus also supports specifying dependency-specific ignored classes, though configuration is more complex and should reference the exact conflicting JAR/GA. In multi-module parent-child builds, when a child wants to **append** ignore entries rather than overwriting the parent's list, the docs describe using `combine.children="append"` on collection elements such as `ignoreClasses`.

**Practical policy:** prefer fixing the dependency graph. Exceptions should only be used with documented rationale, narrow scope, and extra runtime testing.

## 18. `requireUpperBoundDeps` Differs from `dependencyConvergence`

These two rules sound similar, but enforce different conditions:

**`dependencyConvergence`** requires every path leading to the same dependency to agree on the exact same version.

**`requireUpperBoundDeps`** requires the selected version to be **no lower than the highest version encountered across transitive paths** per rule logic. It does not require all path versions to match.

Example:

~~~text
app
├── api:2.0.13  (direct, selected)
└── helper:1.0
    └── api:2.0.12  (transitive requirement)
~~~

Under these conditions:

- `dependencyConvergence` **FAILs**, because 2.0.12 differs from 2.0.13.
- `requireUpperBoundDeps` can **PASS** if 2.0.13 is the highest upper bound selected and no higher version is requested.

Conversely:

~~~text
app
├── api:2.0.12  (direct, selected)
└── helper:1.0
    └── api:2.0.13  (transitive requirement)
~~~

Here the selected version is lower than the 2.0.13 requirement. `requireUpperBoundDeps` can FAIL, and `dependencyConvergence` also FAILs.

### Optional Configuration

~~~xml
<requireUpperBoundDeps/>
~~~

This rule serves well as a **guardrail against downgrading transitive dependencies**, though it does not replace a strict convergence policy. Which rule to choose depends on compatibility guarantees, reproducibility needs, and acceptable noise levels.

## 19. `banDynamicVersions` and Hard-to-Reproduce Versions

Beyond banning specific artifact lists, Maven Enforcer also provides `banDynamicVersions`. This rule can block version declarations that cause builds to shift with repository metadata, such as:

- Version ranges like `[1.0,2.0)` used as a **dependency version declaration**.
- Special placeholders `LATEST` or `RELEASE`.
- `-SNAPSHOT` under the rule's default configuration.

Example configuration:

~~~xml
<banDynamicVersions/>
~~~

**Do not confuse:** a version range inside a **`bannedDependencies` rule pattern** describes the set of **banned** versions; a version range inside a project `<dependency><version>...</version>` describes **how to select a dependency**. The two positions have different purposes and effects.

If an active project needs internal SNAPSHOTs, `banDynamicVersions` offers options like `allowSnapshots`; configure exceptions transparently per policy instead of dropping the whole quality gate.

## 20. Policy Regarding Scopes, Optional, and Transitive Dependencies

Maven dependency scope affects classpaths and the set of relevant dependencies:

- `compile`: compile and runtime classpaths per Maven rules.
- `runtime`: needed at runtime, not necessarily for compilation.
- `provided`: needed at compile time, expected to be supplied by the runtime environment.
- `test`: used only for test compilation and execution.
- `optional`: affects transitive propagation to consuming projects; does not mean the dependency is harmless.

Each rule has **its own default scope semantics**:

- `dependencyConvergence` excludes `provided` and `test` from convergence errors by default per docs.
- `bannedDependencies` defaults to `searchTransitive=true`, and patterns can specify scope.
- `banDuplicateClasses` provides `scopes`, `ignoredScopes`, `ignoreOptionals`, and `searchTransitive`.

**Never extrapolate defaults from one rule to another.** If CI wants to check the test dependency graph too, configure it explicitly and verify with a test fixture introducing a `test`-scope violation.

For applications deployed into a servlet container, a `provided` dependency may be critical yet absent from the deployable artifact. A separate quality gate for the platform/runtime classpath may be needed.

## 21. A Note on `dependencyManagement` and Plugin Dependencies

A parent POM containing:

~~~xml
<dependencyManagement>
    <dependencies>
        <!-- project dependencies -->
    </dependencies>
</dependencyManagement>
~~~

manages **project dependencies**, and does not automatically apply those versions to libraries used by **Maven plugins**.

For example, `extra-enforcer-rules` belongs inside:

~~~xml
<plugin>
    <artifactId>maven-enforcer-plugin</artifactId>
    <dependencies>
        <dependency>
            <groupId>org.codehaus.mojo</groupId>
            <artifactId>extra-enforcer-rules</artifactId>
            <version>1.12.1</version>
        </dependency>
    </dependencies>
</plugin>
~~~

That is a **plugin dependency** so Maven loads the custom rule implementation. Do not declare it in application dependencies expecting Enforcer to pick up the extra rule from the app classpath.

To control plugin security and versions, use `pluginManagement`, explicit versions, and rules/plugins tailored specifically to plugins.

## 22. Multi-Module Reactor: Where to Place the Quality Gate?

A repository with a root parent/aggregator and multiple child modules:

~~~text
platform/
├── pom.xml                  (packaging pom)
├── core/
│   └── pom.xml              (packaging jar)
└── service/
    └── pom.xml              (packaging jar)
~~~

To ensure every module executes the rules, you can declare Enforcer in **root `<build><plugins>`** so child modules inherit the execution, or design per-module plugin configurations as needed.

Notes:

1. A root `pom`-packaging module still runs Enforcer at `validate`. If root has no project dependencies, root dependency rules may have little to inspect.
2. Parent `<pluginManagement>` **is not enough** to ensure child executions if neither child nor parent declares the plugin as active.
3. The `enforce` goal runs **once per module** per plugin docs; it is not a global cross-module rule scanning combined classpaths across all modules at once.
4. One module's graph PASSing does not prove another module PASSes.
5. `mvn -N validate` from the aggregator root **checks only the root project**, skipping Enforcer on each child module.
6. CI needs a full reactor build, or a `-pl ... -am` selection covering all required modules.
7. If a child overrides rule configuration, check Maven plugin inheritance/merging and the effective POM. Do not accidentally wipe out `bannedDependencies` when trying to add an exception for `banDuplicateClasses`.

### Parent POM Template — Plugin Section

The snippet below goes inside root `<build><plugins>`, not as a standalone POM:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.6.3</version>
    <executions>
        <execution>
            <id>enforce-shared-policy</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <dependencyConvergence/>
                    <banDuplicatePomDependencyVersions/>
                    <bannedDependencies>
                        <excludes>
                            <exclude>org.legacy:old-library</exclude>
                        </excludes>
                    </bannedDependencies>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

Here `org.legacy:old-library` is **an illustrative coordinate** for policy, not a claim that such an artifact exists. If adding `banDuplicateClasses`, include the corresponding plugin dependency inside the same Enforcer plugin declaration.

## 23. Integrating as a CI Quality Gate

A conceptual pipeline:

~~~text
Checkout source
       |
       v
Pin JDK 17 + Maven version (wrapper if present)
       |
       v
mvn -B -ntp clean verify
       |
       +-- validate
       |     └-- Maven Enforcer
       |         ├-- dependencyConvergence
       |         ├-- bannedDependencies
       |         ├-- banDuplicatePomDependencyVersions
       |         └-- banDuplicateClasses
       |
       +-- compile/test/package if validate PASSes
       |
       v
Publish artifact only if all quality gates PASS
~~~

### What Must Be Guaranteed

- CI actually runs `enforcer:enforce`; inspect the plugin goal/execution logs.
- `fail=true` in release environments.
- Never inject `-Denforcer.skip=true` into official build commands.
- Do not rely on Maven offline/local cache as sole proof of dependency health; previously resolved artifacts may be stale.
- Pin Maven Wrapper and JDK when reproducibility is required.
- Always run tests and packaging checks after policy PASSes.
- If a pipeline runs only `mvn -N validate` at root, run separate jobs checking all modules.
- Rule exceptions must be reviewed, justified, assigned an owner, and periodically audited.

**A dependency quality gate does not replace vulnerability scanning, SBOMs, license audits, or runtime integration testing.** Enforcer compares versions, coordinates, and classes against rules; CVEs and licensing require dedicated data feeds and processes.

## 24. How to Read and Classify an Enforcer Error

A Maven log line typically names the rule:

~~~text
Rule ... DependencyConvergence failed
Rule ... BannedDependencies failed
Rule ... BanDuplicatePomDependencyVersions failed
Rule ... BanDuplicateClasses failed
~~~

These are **abbreviated message patterns**, not verbatim stdout from a real run.

Recommended triage order:

1. Read the full **rule name**, module name, and error details.
2. For convergence: list all dependency paths, versions, and where versions are managed.
3. For banned dependencies: note the matched pattern, whether direct/transitive, and its scope.
4. For duplicate POMs: find the repeated declarations inside the failing module's POM.
5. For duplicate classes: identify the **two or more JARs** supplying the colliding class, then decide which library belongs.
6. Inspect the effective POM, BOM/parent, active profiles, and managed versions.
7. Fix the root cause in the right POM or dependency path.
8. Run `dependency:tree` to verify the updated graph.
9. Re-run `mvn clean verify` across the relevant module scope.
10. For significant changes, run application/integration tests to verify runtime behavior.

Do not screenshot only the final `BUILD FAILURE` line. The critical information lies in the few dozen lines above it, especially the paths listed by Enforcer.

## 25. When `dependency:tree` Is Not Enough

`dependency:tree` shows dependencies and version mediation; it **does not read every class file** inside JARs. Therefore:

- Convergence / banned artifacts: the tree is very helpful.
- Duplicate declarations: inspect the raw/effective POM and model warnings.
- Duplicate classes: read Enforcer duplicate-class output and optionally use `jar tf` or bytecode inspection.
- Runtime classpath differing from test/compile: inspect packaging, `java -cp`/`java -jar`, Boot loaders, or container distributions.
- Maven plugins using isolated classloaders: the project dependency tree does not fully reflect plugin dependencies.

For build reproducibility, capture the actual dependency report and Maven versions rather than debating a tree printed under a different profile or environment.

### Useful Diagnostic Commands

~~~bash
mvn -version

mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml

mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dverbose

mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dincludes=org.slf4j

mvn -B -ntp clean verify
~~~

Read the output per module in multi-module projects. Do not take the dependency tree of a `pom`-packaging parent and assume it represents every child module's tree.

## 26. Common Wrong "Fixes"

| Wrong Fix | Why It Is Dangerous | Better Alternative |
| --- | --- | --- |
| Setting `-Denforcer.skip=true` permanently | Disables the quality gate | Fix the dependency graph and re-enable Enforcer |
| Setting `<fail>false</fail>` in CI | Turns errors into mere warnings | Let the build fail under controlled rules |
| Excluding every artifact in `dependencyConvergence` | Hides real conflicts | Align versions or add very narrow exceptions |
| Pinning `slf4j-api` while keeping old banned `slf4j-simple` | The banned artifact remains present | Upgrade/remove the banned provider |
| Changing version on duplicate POM declaration | Duplicate POM key remains duplicate | Delete one declaration |
| Editing `dependencyManagement` when 2 different GAs share a class | Does not remove one of the two distinct JARs | Exclude or replace one dependency |
| Setting `ignoreWhenIdentical=true` without rationale | Masks duplicate-class policy | Keep strict default or document controlled exception |
| Using exclusion to remove a needed dependency | Can cause runtime errors | Verify replacement/compatibility |
| Assuming compile success means convergence PASSes | Maven mediation can mask conflicts | Run Enforcer `validate` |
| Assuming Enforcer is a CVE scanner | Rules do not track new advisories | Run dedicated SBOM/vulnerability scans |
| Checking only root POM in multi-module repo | Children have different graphs | Run full reactor `verify` |
| Inspecting tree with wrong profile | Resolved graph differs from production | Run with exact profiles/settings |
| Misreading version range in a banned rule | Bans broader/narrower range than intended | Use `[exact]` or explicit range syntax |
| Blanket-excluding logging bridge libraries | Breaks logging/service providers | Choose a consistent logging stack |
| Putting `extra-enforcer-rules` in project dependencies | Enforcer plugin may fail to load the rule | Place under Maven Enforcer plugin dependencies |

## 27. Step-by-Step Policy Verification Practice

To prevent overlapping errors from obscuring the learning path, follow this sequence:

1. Create the POM/Java/test files per Section 10, with `slf4j-simple` **2.0.12**.
2. Run `mvn clean verify`. Confirm **BUILD FAILURE at validate**, reading convergence and `bannedDependencies` messages.
3. Run `dependency:tree -Dverbose` using the pinned plugin version to observe both `slf4j-api` paths.
4. Update `slf4j-simple` to **2.0.13**. Run `mvn clean verify` and confirm PASS.
5. Run the application with Exec Plugin and verify `Hello, Maven`.
6. Add a duplicate `slf4j-api` declaration (Section 15), run `mvn validate`, and observe the duplicate POM rule. Remove the extra declaration.
7. Add `commons-logging` and `spring-jcl` (Section 16), run `mvn validate`, inspect the duplicate-class error; verify JAR entries and remove the extra dependencies.
8. After each negative test, restore a clean POM; finally `mvn clean verify` must PASS.
9. To observe how `requireUpperBoundDeps` differs, add it temporarily on a separate branch and compare version-path scenarios without mixing them into the baseline.
10. Integrate the rules into a CI gate and keep exceptions narrow.

**Note:** This lab uses real artifacts/versions on Maven Central for illustration. Exact log text depends on Maven/plugin versions, repository mirrors, active profiles, platforms, and caches. Avoid hard-coding full error strings in tests; verify **rule + coordinates + cause**.

## 28. Exercises with Answers

1. **How does `dependencyConvergence` differ from Maven mediation?**  
   **Answer:** Mediation picks a version to use; convergence requires all paths to agree on the version.

2. **What does "nearest definition" mean?**  
   **Answer:** The version whose dependency path is closer to the root usually wins.

3. **When two paths have equal depth, which version wins in mediation?**  
   **Answer:** By the first-declaration rule, the dependency declared first usually wins.

4. **Can direct `slf4j-api` 2.0.13 and transitive 2.0.12 compile?**  
   **Answer:** Yes, though `dependencyConvergence` will still FAIL.

5. **What pattern bans exact version 2.0.12?**  
   **Answer:** Use `org.slf4j:slf4j-simple:[2.0.12]`.

6. **Should bare pattern version `2.0.12` be assumed to mean an exact version?**  
   **Answer:** No; use bracket syntax to avoid unintended range/minimum thresholds.

7. **Does `bannedDependencies` check transitive deps by default?**  
   **Answer:** Yes, `searchTransitive=true`.

8. **Does `includes` without `excludes` form an allowlist?**  
   **Answer:** No; `includes` carves exceptions out of `excludes`.

9. **Which rule blocks declaring the same GA/type/classifier twice?**  
   **Answer:** `banDuplicatePomDependencyVersions`.

10. **If two declarations have the same version, are they still duplicates?**  
    **Answer:** Yes, whenever they share the same dependency uniqueness key.

11. **Which rule checks whether two JARs contain the same class?**  
    **Answer:** `banDuplicateClasses` from MojoHaus Extra Enforcer Rules.

12. **Is `banDuplicateClasses` a built-in Enforcer rule?**  
    **Answer:** No, you must add the `extra-enforcer-rules` plugin dependency.

13. **Where should `extra-enforcer-rules` be placed in dependencies?**  
    **Answer:** Under `maven-enforcer-plugin/<dependencies>`, not under application dependencies.

14. **Can `banDuplicateClasses` only detect collisions within the same GA?**  
    **Answer:** No, duplicate classes can come from JARs with different groups/artifacts.

15. **What does `ignoreWhenIdentical=true` mean?**  
    **Answer:** Allows duplicate classes if class bytes match identically; it does not prove the JARs are completely identical.

16. **Why doesn't pinning `slf4j-api` fix a banned `slf4j-simple`?**  
    **Answer:** The banned rule matches the `slf4j-simple` artifact/version itself.

17. **Does `dependencyManagement` automatically add libraries to a project?**  
    **Answer:** No, it manages versions when dependencies participate in the graph.

18. **What `type` and `scope` does a BOM import typically require?**  
    **Answer:** `<type>pom</type>` and `<scope>import</scope>` inside `dependencyManagement`.

19. **Where does an exclusion remove a dependency?**  
    **Answer:** Along the path of the dependency declaring the exclusion; other paths can still introduce the artifact.

20. **How does `requireUpperBoundDeps` differ from convergence?**  
    **Answer:** Upper-bound requires the resolved version not to be lower than the highest requirement, whereas convergence wants paths to share the exact same version.

21. **Which rule blocks dynamic ranges/SNAPSHOTs per policy?**  
    **Answer:** `banDynamicVersions`, with options to allow exceptions when needed.

22. **Which phase is appropriate for early enforcement failure?**  
    **Answer:** `validate`.

23. **Does placing a plugin only in `pluginManagement` guarantee the goal runs?**  
    **Answer:** No, the plugin must be used/bound in an execution.

24. **Does a root multi-module PASS guarantee every child dependency graph was checked?**  
    **Answer:** Only if Enforcer is actually bound and executed on the children per reactor selection.

25. **Which command displays omitted dependency conflict nodes?**  
    **Answer:** `dependency:tree -Dverbose` with a supporting Maven Dependency Plugin.

26. **Does Maven Enforcer automatically patch CVEs?**  
    **Answer:** No; rules enforce policy, not replacing scanners and remediation.

27. **Why can the test classpath and runtime classpath differ?**  
    **Answer:** Maven scopes, packaging, optionals/exclusions, and environments yield different dependency sets.

28. **If two JARs share a class while API versions converge, will convergence catch it?**  
    **Answer:** Not necessarily; use duplicate-class detection.

29. **Should `-Denforcer.skip=true` stay in official CI?**  
    **Answer:** No, unless under a controlled exception decision; normally the gate must be restored.

30. **What is the most important aspect of a dependency quality gate?**  
    **Answer:** Inspecting the real resolved graph, catching violations early, fixing the root cause, and re-running the full build/tests.

## 29. Real-Project Adoption Checklist

- [ ] Pin Maven/JDK versions or use an appropriate Maven Wrapper.
- [ ] Clearly define the organization's dependency quality policy: convergence, banned, duplicate declarations, duplicate classes.
- [ ] Place Enforcer Plugin in `build/plugins` and bind the goal to `validate`.
- [ ] Use an Enforcer version verified against the running Maven version.
- [ ] Add `extra-enforcer-rules` as a plugin dependency if using `banDuplicateClasses`.
- [ ] Prefer `fail=true` and disallow skipping in release CI.
- [ ] Run `dependency:tree -Dverbose` to diagnose version conflicts.
- [ ] Use `dependencyManagement`/BOMs when aligning versions under a unified policy.
- [ ] Avoid arbitrary exclusions that strip required transitive dependencies.
- [ ] Use brackets for **exact versions** in `bannedDependencies` patterns.
- [ ] Set `searchTransitive` appropriately for the policy goal.
- [ ] Do not confuse duplicate POM declarations with duplicate classes.
- [ ] Verify class collisions via artifact paths/entry names when the rule fails.
- [ ] Use `ignoreClasses` or `ignoreWhenIdentical` only with documented evaluation and narrow exceptions.
- [ ] Check each rule's specific Scope/Optional/`test`/`provided` semantics.
- [ ] In multi-module builds, ensure Enforcer actually runs in every module needing checks.
- [ ] Prevent `-N` or `-pl` from omitting modules in full CI quality jobs.
- [ ] Monitor effective POMs, BOM import order, and active profiles.
- [ ] Run unit/integration tests after Enforcer PASSes.
- [ ] Verify artifact/runtime classpaths when using Shade, Spring Boot, or container packaging.
- [ ] Supplement with SBOMs, vulnerability scanning, and license checks; Enforcer does not replace them.
- [ ] Require owner, rationale, and review date for exceptions during code review.
- [ ] Never treat `BUILD SUCCESS` with Enforcer skipped as a passing quality gate.
- [ ] Document violated coordinates, dependency paths, and fixes in the PR.
- [ ] Keep policy versions consistent across local, PR CI, and release pipelines.

## 30. Official References

- [Apache Maven — Dependency Convergence Rule](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html): paths, version consistency, SNAPSHOT uniqueness, includes/excludes/scopes.
- [Apache Maven — Banned Dependencies Rule](https://maven.apache.org/enforcer/enforcer-rules/bannedDependencies.html): excludes/includes, pattern matching, version ranges, transitive checks.
- [Apache Maven — Ban Duplicate POM Dependency Versions](https://maven.apache.org/enforcer/enforcer-rules/banDuplicatePomDependencyVersions.html): duplicate declarations by GA/type/classifier.
- [Apache Maven — Require Upper Bound Dependencies](https://maven.apache.org/enforcer/enforcer-rules/requireUpperBoundDeps.html): highest-version constraint.
- [Apache Maven — Ban Dynamic Versions](https://maven.apache.org/enforcer/enforcer-rules/banDynamicVersions.html): avoiding ranges/latest/release/SNAPSHOT per policy.
- [Apache Maven — Enforcer Plugin Usage](https://maven.apache.org/enforcer/maven-enforcer-plugin/usage.html): binding goals, fail/failFast/skip.
- [Apache Maven — Enforcer Enforce Goal](https://maven.apache.org/enforcer/maven-enforcer-plugin/enforce-mojo.html): default `validate` phase and goal config.
- [MojoHaus — Extra Enforcer Rules Usage](https://www.mojohaus.org/extra-enforcer-rules/usage.html): declaring `extra-enforcer-rules` as a plugin dependency.
- [MojoHaus — Ban Duplicate Classes](https://www.mojohaus.org/extra-enforcer-rules/banDuplicateClasses.html): detection, `ignoreClasses`, scopes, `ignoreWhenIdentical`, inheritance.
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive dependencies, nearest definition, `dependencyManagement`, and BOMs.
- [Apache Maven — Dependency Plugin: dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): tree, verbose, includes, output formats.
- [Apache Maven — Introduction to POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): POM model, dependencies, and inheritance.
- [SLF4J FAQ](https://www.slf4j.org/faq.html): API/provider version compatibility and logging provider guidance.
- [Maven Central — slf4j-simple 2.0.12](https://central.sonatype.com/artifact/org.slf4j/slf4j-simple/2.0.12): dependency POM of the version used in the lab.
- [Maven Central — slf4j-simple 2.0.13](https://central.sonatype.com/artifact/org.slf4j/slf4j-simple/2.0.13): POM after version alignment.

**Conclusion:** An effective dependency quality gate addresses **three independent axes**: consistent versions across all paths (`dependencyConvergence`), compliance with version/artifact policies (`bannedDependencies`), and avoiding duplicate declarations/classes (`banDuplicatePomDependencyVersions`, `banDuplicateClasses`). Maven Enforcer **catches violations early at validate**, but genuine quality is achieved only when you inspect the dependency graph, fix root causes, keep exceptions narrow, and re-verify compilation, tests, and runtime behavior of the artifact.
