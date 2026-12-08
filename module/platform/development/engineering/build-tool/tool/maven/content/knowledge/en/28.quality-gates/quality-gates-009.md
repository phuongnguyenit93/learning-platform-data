# Sharing Policies via a Parent POM and Managing Explicit Exceptions in Maven

## 1. The Problem: Quality Gates Must Be Consistent Without Being Rigid

A large Maven repository has many modules. Every team wants fast builds, while the organization needs a shared **quality gate**: every module must use a supported Java/Maven level, avoid banned dependencies, run tests, and satisfy appropriate style, coverage, or security checks.

If every module copies plugin configuration verbatim, **policy drift** inevitably occurs over time:

- Module A targets Java 17 while module B still permits Java 11.
- Module C disables Maven Enforcer to bypass an old dependency, accidentally dropping Maven/JDK checks too.
- Module D runs Checkstyle at `verify` while module E only generates a report without failing the build.
- Divergent plugin versions cause local builds and CI to enforce different checks.
- A module with generated code needs a Checkstyle exception, yet the team turns off Checkstyle for the whole Reactor.
- A rule changes in the parent, yet child POMs fail to inherit or activate that plugin.
- Exceptions appear without rationale, owners, tickets, or expiration dates.

The solution is to **define default policies in the parent POM** so most modules inherit them; whenever an exception is needed, open **the narrowest possible scope**, record clear justification, and verify that all remaining gates stay active.

This Knowledge lesson belongs to **Quality Gates**, with these goals:

1. Distinguish **parent POM**, **aggregator POM**, `pluginManagement`, `build/plugins`, and inherited configuration.
2. Know where to place plugin versions, executions, rules, and lifecycle phases so modules actually enforce the policy.
3. Understand the rule "strict by default, controlled exceptions," never treating `skip=true` as a shortcut.
4. Use Maven Enforcer Plugin to enforce Maven/JDK versions and banned dependencies.
5. Use `bannedDependencies` with `includes` to grant an **exact exception** for one dependency in one module.
6. Practice Maven 3 + Java 17 + JUnit Jupiter with a parent and two modules, creating both a passing case and an intentional failing case.
7. Understand how to extend the same approach to Surefire, Failsafe, Checkstyle, JaCoCo, and other quality gates.
8. Inspect effective POMs, plugin execution logs, Reactor Build Order, and reports in CI.
9. Design an exception record containing **scope, rationale, approver, ticket, expiration, evidence, and removal criteria**.

**Example scope:** Maven 3.8+ running on JDK 17+, Java source target 17. Plugin versions in the demo are fixed for reproducibility and are not claimed to be the latest.

## 2. Three Design Layers: Shared Policy, Enforcement, Exceptions

A well-governed quality gate system can be depicted as:

~~~text
                     parent POM
              (shared baseline policy)
                      │
          ┌───────────┴───────────┐
          ▼                       ▼
       core module           legacy-adapter module
          │                       │
     inherits gate           inherits gate
          │                       │
     no exceptions          permits exact legacy dep 1.2
          │                       │
          └───────────┬───────────┘
                      ▼
           CI runs Maven clean verify
                      │
        ┌─────────────┴─────────────┐
        ▼                           ▼
  Rule violation -> FAIL     Rules + tests PASS
~~~

There are three independent questions:

1. **Policy:** "Modules must run Maven >= 3.8 and JDK >= 17, and must not use `commons-logging:commons-logging` by default."
2. **Enforcement:** Which plugin checks this? In which phase does the goal run? Does it run automatically on `mvn verify`?
3. **Exception:** If a legacy module temporarily needs `commons-logging:commons-logging:1.2`, how do we allow **only that module and only that artifact/version** without losing Maven/JDK checks?

A proper exception does not merely turn the pipeline green. It must prove **everything else that remains banned stays blocked**.

### Least-Scope Principle

| Exception Level | Example | Risk |
| --- | --- | --- |
| Organization-wide | Removing Enforcer from the parent. | Every module loses the policy. |
| Build-wide | `mvn -Denforcer.skip=true verify`. | Bypasses every Enforcer check in the invocation. |
| Module-wide | `<skip>true</skip>` on Enforcer in one module. | That module also loses unrelated rules. |
| Single execution | Overriding just the `dependency-policy` execution. | More bounded, though every rule in that execution can be bypassed. |
| **Single rule / single artifact** | `bannedDependencies/includes` for `commons-logging:commons-logging:1.2` in the legacy module. | **Preferred** when the rule supports narrow exceptions. |
| Single file / single style rule | Checkstyle `SuppressionFilter` for a specific rule and file. | Minimal blast radius; requires tracking and expiration. |

Not every plugin supports the same exception granularity. When a rule lacks a narrow exception mechanism, consider splitting executions or configuring within a single module while documenting exactly what is exempted.

## 3. Parent POM vs. Aggregator POM

An **aggregator POM** declares `<modules>` so the Maven Reactor collects modules when invoked from the root.

A **parent POM** is referenced by child modules via `<parent>` to inherit Maven model settings: properties, `dependencyManagement`, `pluginManagement`, `build/plugins`, and inheritable executions/configurations.

One POM can serve both roles, though it is not required.

~~~xml
<!-- Root aggregator that is also the parent -->
<groupId>demo.quality</groupId>
<artifactId>quality-parent</artifactId>
<version>1.0.0-SNAPSHOT</version>
<packaging>pom</packaging>
<modules>
    <module>core</module>
    <module>legacy-adapter</module>
</modules>
~~~

Child module:

~~~xml
<parent>
    <groupId>demo.quality</groupId>
    <artifactId>quality-parent</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

**Being listed in `<modules>` does not automatically make a module inherit from the parent**: it must explicitly declare `<parent>`. Conversely, a module can inherit from a parent POM resolved from a repository without belonging to the current Reactor build.

To apply quality gates consistently, verify the actual **inheritance chain** of modules needing enforcement rather than assuming from directory layout.

## 4. `pluginManagement` vs. `build/plugins`: Configuration vs. Activation

This is the single most common mistake when trying to "share quality gates."

### `pluginManagement`: Managing Defaults

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

This manages plugin versions when a plugin is used or activated by lifecycle bindings; `pluginManagement` **does not guarantee an arbitrary execution will run across every module**.

For example, Surefire already has a default lifecycle binding for `jar` projects at `test`, so managing Surefire's version takes effect. By contrast, a custom quality plugin like Maven Enforcer placed **only** in `pluginManagement`, without an active plugin declaration where needed, may never run on `mvn verify`.

### `build/plugins`: Declaring Plugins Applied to the Build

~~~xml
<build>
    <plugins>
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
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

This is an **illustrative snippet**; when placed in a parent, plugin declarations and executions are inherited by children per Maven's model because plugins default to `<inherited>true</inherited>`. You can disable inheritance with `<inherited>false</inherited>` — think carefully before doing so, as it can strip quality gates from children.

**Note:** the `enforce` goal needs concrete `<rules>`; an execution listing only the goal without rules is not a complete policy example. The runnable POM in Section 7 includes full rules.

### Difference Summary

| Concept | Purpose | Common Mistake |
| --- | --- | --- |
| `dependencyManagement` | Manages dependency attributes when a dependency is actually declared. | Thinking it automatically adds libraries to the classpath. |
| `dependencies` | Declares dependencies the project genuinely uses. | Duplicating arbitrary versions across many modules. |
| `pluginManagement` | Manages versions and default config for plugins. | Thinking it automatically activates quality goals lacking lifecycle bindings. |
| `build/plugins` | Activates plugins in the build, letting executions run and inherit per POM. | Placing a plugin in parent yet disabling inheritance accidentally. |
| `executions` | Binds a plugin goal to a phase and configuration. | Configuring a plugin without declaring goal/phase. |
| `profiles` | Modifies the model when a profile is active. | Enabling a gate only in a profile that CI forgets to activate. |

## 5. Selecting Quality Gates Across the Build Lifecycle

Common quality gates:

| Gate | Example Tool | Typical Phase | What to Verify |
| --- | --- | --- | --- |
| Maven/JDK runtime policy | Maven Enforcer | `validate` | Build halts if environment fails prerequisites. |
| Dependency policy | Enforcer `bannedDependencies`, `dependencyConvergence` | `validate` or matching phase | Banned dependencies or version conflicts are caught. |
| Source conventions | Maven Checkstyle Plugin | `validate` or `verify` per config | Rules execute and fail on violations when required. |
| Unit tests | Maven Surefire | `test` | Test discovery, exit status, reports. |
| Integration tests | Maven Failsafe | `integration-test` + `verify` | ITs execute, teardown runs, `failsafe:verify` evaluates failures. |
| Coverage threshold | JaCoCo `check` | Typically `verify` | Execution data exists and threshold rules execute. |
| Static analysis | SpotBugs/PMD | Per plugin execution | Tool runs on right modules and fails per policy, not report-only. |

Points to avoid confusing:

- `mvn validate` runs only goals bound to `validate`; it does not prove tests or coverage PASSed.
- `mvn test` has not run quality checks bound only to `verify`.
- `mvn verify` runs prior phases, yet **never runs an unbound goal**.
- Generating HTML/XML reports differs from configuring **build failure on missed thresholds**.
- A `packaging=pom` project is not a Java module; JDK/Maven rules apply, whereas bundle coverage requires different handling from JAR modules.

In our demo, we use Enforcer to define **two separate executions**: environment rules and dependency rules. Splitting executions creates clean exception boundaries.

## 6. Maven Enforcer: Baseline Policy and Dependency Rules

Maven Enforcer Plugin includes built-in rules:

- `requireJavaVersion`: checks the **Java version running Maven**, not compiled bytecode target.
- `requireMavenVersion`: checks the Maven runtime version.
- `bannedDependencies`: blocks dependencies matching `excludes`, permitting exceptions via `includes`.
- `dependencyConvergence`, `requireUpperBoundDeps`: validate version graph properties with distinct semantics and bounds.
- Additional rules depending on plugin version and governance needs.

Pin the plugin version, e.g., `3.6.2`, so the same POM does not unexpectedly change behavior between CI and local machines.

### Environment Rule

~~~xml
<rules>
    <requireMavenVersion>
        <version>[3.8,)</version>
    </requireMavenVersion>
    <requireJavaVersion>
        <version>[17,)</version>
    </requireJavaVersion>
</rules>
~~~

These are **version ranges**: Maven at least 3.8 and Java at least 17 per rule semantics. They do **not** restrict you to exact Maven 3.8.0 or only Java 17; newer versions are accepted. If an organization permits only a specific list, tighten the range/policy accordingly.

**Note:** `<maven.compiler.release>17</maven.compiler.release>` is a compiler target/API constraint when Compiler Plugin compiles sources; it does not mean Maven itself must run on JDK 17. Enforcer `requireJavaVersion` and Compiler `release` answer two separate questions.

### Banned Dependency Rule

~~~xml
<rules>
    <bannedDependencies>
        <excludes>
            <exclude>commons-logging:commons-logging</exclude>
        </excludes>
        <searchTransitive>true</searchTransitive>
    </bannedDependencies>
</rules>
~~~

This rule blocks `commons-logging:commons-logging` whenever it appears in the dependency graph within Enforcer's inspected scope. `searchTransitive=true` includes transitive dependencies (the rule's default; written explicitly in the demo).

**This is an illustrative demo policy**, not a claim that `commons-logging` or version 1.2 always has vulnerabilities or should be banned in practice. Organizations should only ban libraries based on documented licensing, security, maintenance, or architectural assessments.

### `includes` Is an Exception to `excludes`

With `bannedDependencies`:

~~~xml
<bannedDependencies>
    <excludes>
        <exclude>commons-logging:commons-logging</exclude>
    </excludes>
    <includes>
        <include>commons-logging:commons-logging:1.2</include>
    </includes>
    <searchTransitive>true</searchTransitive>
</bannedDependencies>
~~~

`includes` **is not a list of dependencies to download**. It is an **exception list**: only artifacts matching an exclude are evaluated against `includes`. Here, `commons-logging` **at version 1.2** is permitted; other versions remain blocked by the exclude rule.

If the goal is merely banning older versions while allowing newer ones, configure `excludes` with a version range rather than whitelisting one version, depending on policy. Never use overly broad patterns like `commons-logging:*` when only a single version requires an exception.

## 7. Multi-Module Java 17 Project: Parent Sharing Policy

The example contains three POMs and simple Java code:

~~~text
quality-parent-demo/
├── pom.xml
├── core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/demo/core/Greeting.java
│       └── test/java/demo/core/GreetingTest.java
└── legacy-adapter/
    ├── pom.xml
    └── src/
        ├── main/java/demo/legacy/LegacyBridge.java
        └── test/java/demo/legacy/LegacyBridgeTest.java
~~~

`core` uses only the JDK for production code. `legacy-adapter` depends on `core` plus `commons-logging:commons-logging:1.2`, simulating an adapter that still requires a legacy library.

The Enforcer policy lives in the parent and is **inherited by both modules**. Only `legacy-adapter` redeclares **the exact execution ID** of the banned dependency rule, adding an `include` exception for version 1.2. The environment rule remains active across both modules.

### 7.1. Complete Root `pom.xml`

Create `quality-parent-demo/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.quality</groupId>
    <artifactId>quality-parent</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>legacy-adapter</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
    </properties>

    <build>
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
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>

        <plugins>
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
                            <fail>true</fail>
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
                    <execution>
                        <id>dependency-policy</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <fail>true</fail>
                            <rules>
                                <bannedDependencies>
                                    <excludes>
                                        <exclude>commons-logging:commons-logging</exclude>
                                    </excludes>
                                    <searchTransitive>true</searchTransitive>
                                </bannedDependencies>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Exact explanation:**

- Root is an aggregator because of `<modules>` and a parent because child POMs declare `<parent>`.
- `pluginManagement` pins Compiler, Surefire, and JAR Plugin versions for modules.
- Enforcer sits in **`build/plugins`**, not solely in management.
- Two executions carry distinct IDs: `environment-baseline` and `dependency-policy`.
- Both bind `enforce` to `validate`, triggering whenever `mvn validate`, `mvn test`, or `mvn verify` crosses this phase.
- They are inherited by child POMs by default.
- Environment rules are kept separate from dependency rules rather than merged into one execution, letting a child module override a specific scope cleanly.
- `fail=true` fails the build when rules fail rather than turning them into default warnings.
- `bannedDependencies` inspects each project's dependency graph; Java code does not even have to import the library for the rule to apply.

### 7.2. Complete `core/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>demo.quality</groupId>
        <artifactId>quality-parent</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

`core` does not declare Enforcer itself, yet inherits both executions declared in the parent's `build/plugins`. Test dependency `junit-jupiter` is in `test` scope and creates no exception for `bannedDependencies`.

### 7.3. `core/src/main/java/demo/core/Greeting.java`

~~~java
package demo.core;

public final class Greeting {
    private Greeting() {
    }

    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name is blank");
        }
        return "Hello " + name + " from core";
    }

    public static void main(String[] args) {
        System.out.println(greet("Maven"));
    }
}
~~~

This is valid Java 17 code. `String.isBlank()` has been available since Java 11, so it works with target 17.

### 7.4. `core/src/test/java/demo/core/GreetingTest.java`

~~~java
package demo.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingTest {
    @Test
    void buildsGreeting() {
        assertEquals("Hello Maven from core", Greeting.greet("Maven"));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
                IllegalArgumentException.class,
                () -> Greeting.greet("   "));
    }
}
~~~

Two standalone JUnit Jupiter tests requiring no external services. The filename follows the `*Test.java` convention for Maven Surefire.

### 7.5. Complete `legacy-adapter/pom.xml`, with Exception

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>demo.quality</groupId>
        <artifactId>quality-parent</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>legacy-adapter</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>demo.quality</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>commons-logging</groupId>
            <artifactId>commons-logging</artifactId>
            <version>1.2</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <executions>
                    <execution>
                        <id>dependency-policy</id>
                        <configuration>
                            <rules>
                                <bannedDependencies>
                                    <excludes>
                                        <exclude>commons-logging:commons-logging</exclude>
                                    </excludes>
                                    <includes>
                                        <!-- Temporary: allow only version 1.2 in legacy-adapter.
                                             Approval/ref/expiry must be tracked by team. -->
                                        <include>commons-logging:commons-logging:1.2</include>
                                    </includes>
                                    <searchTransitive>true</searchTransitive>
                                </bannedDependencies>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Key points:

1. The child POM redeclares **the exact plugin coordinates** and **the exact execution ID `dependency-policy`** from the parent.
2. Maven merges/inherits configuration on matching execution IDs; parent `validate` phase and `enforce` goal are preserved when unchanged.
3. The child repeats `excludes` and adds the exact `includes` for `commons-logging:commons-logging:1.2`. Repeating the exclude lets reviewers see **both the banned scope and the exception** without guessing merge behavior.
4. The child **does not** override `environment-baseline`, so Maven/JDK constraints remain intact.
5. The child does not set `<skip>true</skip>` or pass `enforcer.skip`.
6. Any other dependency outside `includes` must still follow policy. If another transitive dependency pulls a `commons-logging` version other than 1.2, it remains blocked.
7. XML comments serve only as documentation; they **do not enforce deadlines or approval workflows**. In real projects, record real issue/ticket IDs, owners, and expiration dates managed by CI/policy checks.

**Note on merging:** Maven's XML merge behavior between parent and child can be affected by `combine.self`/`combine.children` in real POMs. Always **run `help:effective-pom`** on the module after writing an exception rather than trusting source POMs by eye.

### 7.6. `legacy-adapter/src/main/java/demo/legacy/LegacyBridge.java`

~~~java
package demo.legacy;

import demo.core.Greeting;
import org.apache.commons.logging.Log;
import org.apache.commons.logging.LogFactory;

public final class LegacyBridge {
    private LegacyBridge() {
    }

    public static String createMessage(String name) {
        Log logger = LogFactory.getLog(LegacyBridge.class);
        if (logger.isDebugEnabled()) {
            logger.debug("Creating greeting");
        }
        return Greeting.greet(name) + " via legacy-adapter";
    }
}
~~~

This class uses both internal dependency `core` and `commons-logging`. Logging simply illustrates why the legacy module still relies on the library; it is **not advice** to keep using dependencies banned by real policies indefinitely.

### 7.7. `legacy-adapter/src/test/java/demo/legacy/LegacyBridgeTest.java`

~~~java
package demo.legacy;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LegacyBridgeTest {
    @Test
    void usesCoreAndLegacyLoggingDependency() {
        assertEquals(
                "Hello Maven from core via legacy-adapter",
                LegacyBridge.createMessage("Maven"));
    }
}
~~~

Under normal logging setups, the return value does not depend on logger output. The JUnit assertion checks **the return value**, avoiding dependence on Maven log stdout or variable logger formatting.

## 8. Running the Project and Verifying Both Quality Gate Layers

### 8.1. Checking the Environment

From the root `quality-parent-demo`:

~~~bash
mvn --version
java -version
~~~

Ensure Maven satisfies `[3.8,)` and the JVM running Maven satisfies `[17,)`. Otherwise `environment-baseline` blocks the build at `validate`. Compiler release 17 also requires a compatible JDK/toolchain to compile Java 17 code.

### 8.2. Running Only the `validate` Phase

~~~bash
mvn -B -ntp validate
~~~

Maven runs the inherited Enforcer executions on each project in the Reactor. Root and `core` have no banned dependencies; `legacy-adapter` uses `commons-logging:commons-logging:1.2`, which is covered by its include exception.

With a valid JDK/Maven and resolvable dependencies, quality checks finish with `BUILD SUCCESS`. **This does not mean unit tests ran**, because `validate` precedes `test`.

Actual logs may contain lines like:

~~~text
maven-enforcer-plugin:3.6.2:enforce (environment-baseline)
maven-enforcer-plugin:3.6.2:enforce (dependency-policy)
...
BUILD SUCCESS
~~~

This is an **illustrative snippet of goals/executions**, not full stdout. Inspect logs across all modules and never confuse plugin log lines with test counts.

### 8.3. Building, Running Unit Tests, and Packaging

~~~bash
mvn -B -ntp clean verify
~~~

From root, the Maven Reactor builds `core` before `legacy-adapter` because the latter depends on the former. For this sample project:

- Parent POM builds and runs Enforcer rules; produces no Java JAR.
- `core` runs `environment-baseline` and `dependency-policy`, compiles, and gets **2 JUnit tests PASS**.
- `legacy-adapter` runs **both Enforcer executions**, is permitted `commons-logging:1.2` within its exception scope, compiles, and gets **1 JUnit test PASS**.
- Both modules package their main JARs.
- Under valid environment settings, Maven ends with `BUILD SUCCESS`.

Expected summary table:

| Module | Enforcer Environment | Enforcer Dependency | Unit Tests | Build |
| --- | --- | --- | ---: | --- |
| `quality-parent` | PASS | PASS | No Java tests | PASS |
| `core` | PASS | PASS | 2 PASS | PASS |
| `legacy-adapter` | PASS | PASS, exact exception | 1 PASS | PASS |

These are **demo expectations**, not live logs from a production repo. Surefire reports for each module live in `core/target/surefire-reports` and `legacy-adapter/target/surefire-reports`. Never assume root `target` holds all test reports.

### 8.4. Running the Java Program with Verifiable Stdout

`Greeting` in `core` provides a `main` using only the JDK and its own code, so it can run directly:

**Linux/macOS:**

~~~bash
java -cp core/target/classes demo.core.Greeting
~~~

**Windows PowerShell:**

~~~powershell
java -cp "core\target\classes" demo.core.Greeting
~~~

**Exact stdout of the program itself:**

~~~text
Hello Maven from core
~~~

Do not run `java -jar core/target/core-1.0.0-SNAPSHOT.jar` in this example because the JAR Plugin does not configure `Main-Class`. Nor is `commons-logging` needed on the classpath to run `Greeting`, as this class does not use it.

### 8.5. Selective Single-Module Build

~~~bash
mvn -pl :legacy-adapter -am -B -ntp clean verify
~~~

`-pl` selects `legacy-adapter`; `-am` adds `core` as an upstream module in the Reactor, and the parent participates per Reactor relationships. This tests the legacy module **against current `core` source** instead of relying on a stale `core` JAR installed in the local repository.

**Never claim `-am` is a quality exemption**: it only changes the active module subset; each selected module still runs all inherited/bound quality gates.

## 9. Proving the Exception Is Truly Narrow with a Negative Test

A quality gate is trustworthy only if we know **a wrong change makes the build FAIL**.

### 9.1. Experiment A — Removing `includes` from the Legacy Module

On a temporary branch/checkout, remove:

~~~xml
<includes>
    <include>commons-logging:commons-logging:1.2</include>
</includes>
~~~

from `legacy-adapter/pom.xml`. Keep the `commons-logging:1.2` dependency and leave other POMs unchanged.

Run:

~~~bash
mvn -B -ntp validate
~~~

Expected result:

- Parent and `core` still pass environment and dependency rules if the runtime is valid.
- `legacy-adapter` violates `bannedDependencies` because the dependency is excluded without an include exception.
- Maven reports **BUILD FAILURE** at `dependency-policy`, without waiting for compile/test.

This proves the parent policy governs the legacy module. Do not use `-Denforcer.skip=true` to "fix" this failure, as that defeats the proof that the quality gate works.

### 9.2. Experiment B — Restoring the Exception

Restore the exact `includes` for version 1.2 and run:

~~~bash
mvn -B -ntp clean verify
~~~

The build is expected to PASS in a valid environment. This is an intentional, targeted variant, not a default relaxation for the whole repository.

### 9.3. Experiment C — Verifying the Baseline Gate Remains Active

Inspect the child module's effective POM to verify both Enforcer executions still exist. To run a negative test on the version gate, **in a temporary copy/branch** you can temporarily change the required Java range to an unsupported one like `[99,)`, run `mvn validate` to observe the failure, and revert the test change immediately.

Never modify parent quality policies on the main branch solely to induce errors. Never let an intentionally failing test configuration slip into a real pull request.

### 9.4. Do Not Write Tests Coupled to Exact Log Wording

Enforcer wording can change across versions, and Maven runtimes vary. In CI verification, assert **exit codes, rule/execution identity, and artifact status**; treat log text as supporting evidence.

## 10. Inspecting the Effective POM to Verify Inheritance

After editing parent and child POMs, **never just read source POMs** to conclude inheritance worked. Use Maven Help Plugin:

~~~bash
mvn -pl :core help:effective-pom -Doutput=core-effective.xml
mvn -pl :legacy-adapter help:effective-pom -Doutput=legacy-effective.xml
~~~

These commands may download Maven Help Plugin if not cached. Actual output file paths may be relative to each module's base directory; read logs to find where files were written. These are **generated diagnostic reports**, not source POMs to edit directly.

In **`core`'s effective POM**, verify:

- Plugin `maven-enforcer-plugin:3.6.2` appears under build plugins.
- Execution `environment-baseline` binds `validate` and checks Java/Maven versions.
- Execution `dependency-policy` binds `validate` and blocks `commons-logging:commons-logging`.
- No include exception leaked in from the legacy module.
- Surefire/Compiler plugin versions are managed by the parent.

In **`legacy-adapter`'s effective POM**, verify:

- Execution `environment-baseline` still exists and is not disabled.
- Execution `dependency-policy` still binds `validate` with `bannedDependencies`.
- `excludes` still contains `commons-logging:commons-logging`.
- `includes` contains **only** `commons-logging:commons-logging:1.2`.
- `fail=true` was not flipped to `false`.
- Neither `skip=true` nor `enforcer.skip` disables the rules.
- `commons-logging` exists only in the legacy module, never leaking into `core` via parent `dependencies`.

### Effective Config vs. Execution

- **Effective POM** proves the Maven model contains the expected configuration.
- **Maven execution log** proves the goal actually ran in the lifecycle phase.
- **Negative test** proves the rule can FAIL a build.
- **Surefire reports** prove test methods actually ran and report their outcomes.

A `BUILD SUCCESS` build where quality gates never ran **is not evidence** that policies are enforced.

## 11. Exceptions at Plugin Level, Execution Level, and Rule Level

### 11.1. Rule-Level Exception (Preferred)

For instance, `bannedDependencies/includes` in a specific module. It permits one artifact/version while keeping all other banned dependencies blocked. This is the strategy used in the demo.

### 11.2. Execution-Level Exception (Only When Necessary)

Sometimes a plugin lacks a sufficiently narrow `includes` or suppression mechanism. When the parent separates `environment-baseline` and `dependency-policy` executions, a child can adjust just `dependency-policy`. For example:

~~~xml
<execution>
    <id>dependency-policy</id>
    <configuration>
        <skip>true</skip>
    </configuration>
</execution>
~~~

This is an **anti-pattern for analysis** (do not add to the runnable demo): it disables **the entire dependency-policy execution** in that module. The environment execution still runs due to its distinct ID, yet the quality risk is much higher than a single include exception.

If forced to use it, require a tracked issue, approval, module scope limits, expiration date, and CI verification that other executions still run. Whenever a single-rule exception is possible, never skip the whole execution.

### 11.3. Plugin-Level / Global Skip (Most Dangerous)

~~~bash
mvn -Denforcer.skip=true verify
~~~

Per Enforcer usage docs, this user property skips checks. It bypasses all Enforcer executions across the build, including Java/Maven requirements and dependency policies. **Never use it in official pipelines merely to work around a legacy exception.**

Similarly:

~~~xml
<configuration>
    <skip>true</skip>
</configuration>
~~~

placed at the plugin level of a module disables more rules than intended. Placing it in the parent is even worse, disabling checks across every child module.

### 11.4. `fail=false` Is Not a Genuine PASS

Enforcer supports `fail=false`: rule violations are logged as warnings instead of failing the build. That does not mean the policy passed; keep **whether a violation exists** distinct from **whether the build gate fails**.

Individual rules support `level=WARN`, though warnings still do not replace time-bounded exceptions. If an organization is phasing in enforcement, the warning period should be monitored and tracked before promoting to `ERROR`.

## 12. Exception Governance Template: More Than an XML Comment

Treat an exception as **managed technical debt**, not a silent config tweak.

Sample record (a **process example**, not metadata parsed by Maven):

| Field | Content |
| --- | --- |
| Exception ID | `QG-017` |
| Module | `legacy-adapter` |
| Gate/rule | Enforcer `dependency-policy` / `bannedDependencies` |
| Exact allowance | `commons-logging:commons-logging:1.2` |
| Rationale | Module integrates a legacy system whose adapter cannot yet be replaced. |
| Risk | Relies on a library outside standard policy. |
| Owner | Legacy module owner. |
| Approver | Quality/security policy owner. |
| Ticket | Traceable issue in the team's tracker. |
| Review deadline | Specific date set by the team, never open-ended indefinitely. |
| Removal plan | Migrate adapter/logging API, remove `includes`, re-run tests. |
| Evidence | CI run, dependency tree, effective POM, negative test. |

Values like `QG-017`, owner, and ticket are **examples**, not real records. In production, substitute approved data rather than inventing approvals.

### Why Require an Expiration Date?

An exception added "during migration" can linger in a POM for years. Without expiration, periodic reviews, and clear ownership, quality gates degrade into an unbounded exception list.

POM XML comments **never expire on their own**. Use:

- PRs/issues with explicit due dates and owners.
- CI scripts validating an exception registry (e.g., separately managed YAML/JSON).
- Periodic audits of policies, exception counts, and severity.
- Controlled automation reminding owners ahead of expiration.

Whenever a policy changes, re-audit all exceptions: an exception valid under old rules may exceed safe bounds once new rules take effect.

## 13. Managing Checkstyle Exceptions for One File and One Rule

Another common scenario: the parent enforces Checkstyle across modules, yet one generated or legacy source file cannot yet comply with **one** specific rule.

Do not use:

~~~xml
<skip>true</skip>
~~~

to silence Checkstyle for the whole module when only one file violates a rule.

Checkstyle supports **`SuppressionFilter`**. Illustrative setup in `checkstyle.xml`:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <module name="SuppressionFilter">
        <property name="file" value="${checkstyle.suppressions.file}"/>
    </module>
    <module name="TreeWalker">
        <module name="AvoidStarImport"/>
    </module>
</module>
~~~

Dedicated suppression file, e.g., `checkstyle-suppressions.xml`:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE suppressions PUBLIC
    "-//Checkstyle//DTD SuppressionFilter Configuration 1.0//EN"
    "https://checkstyle.org/dtds/suppressions_1_0.dtd">
<suppressions>
    <suppress checks="AvoidStarImport"
              files="LegacyAdapter[.]java"/>
</suppressions>
~~~

These are **illustrative files for a separate Checkstyle setup**, not files needed in the runnable Enforcer project in Section 7. The `files` attribute is a regular expression; verify how your Checkstyle version formats file paths and check names in reports.

In Maven Checkstyle Plugin, a configuration snippet might look like:

~~~xml
<configuration>
    <configLocation>checkstyle.xml</configLocation>
    <suppressionsLocation>checkstyle-suppressions.xml</suppressionsLocation>
</configuration>
~~~

**Key difference:** Enforcer `bannedDependencies/includes` exempts an artifact from a denylist; Checkstyle `SuppressionFilter` suppresses a **violation type** on matching files/paths. Both follow the least-scope exception philosophy, yet their syntax and semantics belong to **two different plugins**.

Never set `suppressionsLocation` while forgetting to declare `SuppressionFilter` in the ruleset, or assume Maven applies suppressions globally across plugins. In real rollouts, write a negative test proving the style rule still blocks unexempted files.

## 14. JaCoCo Coverage Gates: Exceptions Must Rest on Accurate Data

For coverage, an organization can set parent thresholds while respecting module differences:

- Java libraries with unit tests can enforce `LINE COVEREDRATIO`.
- Generated DTOs or specialized mapping modules may need dedicated policies for generated artifacts.
- Integration-test modules may need combined Failsafe data rather than Surefire alone.
- `packaging=pom` parent aggregators have no bytecode bundle like JAR modules.
- Tiny new modules or testless modules need **explicit rules**, rather than defaulting to 100% coverage just because a report is missing.

JaCoCo Maven Plugin provides `prepare-agent` to attach the agent, `report` to generate reports, and `check` to enforce rule thresholds (usually bound to `verify`). For a gate to work, **execution data must actually be generated**, `report`/`check` must run, and rules must target the right modules.

Example **check configuration snippet**:

~~~xml
<execution>
    <id>verify-coverage</id>
    <phase>verify</phase>
    <goals>
        <goal>check</goal>
    </goals>
    <configuration>
        <rules>
            <rule>
                <element>BUNDLE</element>
                <limits>
                    <limit>
                        <counter>LINE</counter>
                        <value>COVEREDRATIO</value>
                        <minimum>0.80</minimum>
                    </limit>
                </limits>
            </rule>
        </rules>
    </configuration>
</execution>
~~~

This snippet **is not a complete runnable JaCoCo POM**: it still requires plugin declaration/version, agent setup, and matching lifecycle bindings. With Surefire/Failsafe, never use `forkCount=0` when attaching the JaCoCo agent via `argLine` on forked JVMs. If Surefire customizes `argLine`, preserve JaCoCo's agent options.

A proper coverage exception should:

1. Identify the exact **module/bundle/package** needing a special policy.
2. Specify explicit thresholds, rules, or generated-file lists.
3. Avoid disabling `jacoco:check` in the parent just to "rescue" one module.
4. Carry a ticket, owner, and review date.
5. Be verified with reports, the `check` goal, and negative tests where appropriate.

Never set `jacoco.skip=true` across CI to dodge one module below threshold. If modules need different thresholds, override configuration/inheritance per child and verify the effective POM.

## 15. Surefire and Failsafe: Never Turn "Zero Tests" into PASS

In quality policies, a test gate is more than `mvn test`.

### Surefire

Surefire typically runs unit tests at `test` and writes `target/surefire-reports`. A `BUILD SUCCESS` status does not prove **every module ran enough tests** if tests were skipped or discovery patterns missed them.

You can set `failIfNoTests` on Java modules **required to have unit tests**:

~~~xml
<configuration>
    <failIfNoTests>true</failIfNoTests>
</configuration>
~~~

However, if applied rigidly to a `pom` parent or test-free modules, consider execution/lifecycle placement carefully. In the demo, both `core` and `legacy-adapter` have JUnit tests, so reports can be inspected without forcing that property indiscriminately on every module type.

### Failsafe

Failsafe runs integration tests at `integration-test` and checks results at `verify`. If a module has no ITs and policy does not require them there, avoid applying a blanket `failIfNoTests=true` across all modules that causes false build failures.

Where ITs are mandatory, policy should verify actual executed test counts and that `failsafe:verify` ran, rather than merely checking whether the report directory exists.

### Test Policy Exceptions Must Be Targeted

Instead of global `-DskipTests`:

- Exempt a module lacking ITs by configuring **only Failsafe in that module**, keeping unit tests active.
- Document why: missing external environment or integration suite?
- Record a deadline and owner for adding tests.
- Verify in CI: does the module still pass Enforcer and JUnit unit gates?
- Prohibit test bypasses on critical modules without formal approval.

A shared policy works only when the pipeline explicitly reports **which gates ran, which were exempted, and which did not apply**.

## 16. Do Not Confuse Maven Profiles with Safe Exception Mechanisms

Some teams create profiles like:

~~~xml
<profile>
    <id>skip-quality</id>
    <properties>
        <enforcer.skip>true</enforcer.skip>
        <checkstyle.skip>true</checkstyle.skip>
    </properties>
</profile>
~~~

This is an **anti-pattern for analysis** (do not add to the runnable demo). Such a profile turns off multiple gates at once, risks accidental activation in CI, and invites habitual developer shortcuts.

Profiles can suit **environment-dependent** checks (e.g., platform-specific modules, integration environments), provided they:

- Carry names reflecting specific scope rather than "skip everything."
- Are activated/locked appropriately per pipeline.
- Keep unrelated baseline gates active.
- Log clearly which profiles were active.
- Have negative tests or guards so release builds never skip checks silently.

Running `mvn help:active-profiles` and inspecting effective POMs under active profiles catches policies altered by profile activation conditions.

### Never Use "Skip" Properties as Long-Term Exception Contracts

Parameters like `-Denforcer.skip=true`, `-Dcheckstyle.skip=true`, or `-DskipTests` help for short-term debugging, yet their scope is **far too broad**. Real exceptions belong in reviewed, source-controlled configuration or a dedicated registry, not hidden behind unmonitored environment flags.

## 17. Test Quality Gates Like Software

Quality configurations can have bugs too. Run both **positive tests** and **negative tests**.

| Verification | Action | Expected Result |
| --- | --- | --- |
| Positive baseline | Build clean source/POM on compliant Maven/JDK. | Enforcer executions + JUnit tests PASS. |
| Negative environment | In a copy, set an unattainable required Java range. | Build FAILs at `environment-baseline`. |
| Negative dependency | In a copy, remove `include` in the legacy module. | Build FAILs at `dependency-policy`. |
| Exception scope | Keep `include` only in the legacy module. | `core` remains barred from the banned dependency. |
| Effective model | Inspect effective POMs of both `core` and `legacy-adapter`. | Rules inherit and `include` appears only where intended. |
| CI test gate | `mvn clean verify`, read Surefire reports. | 2 `core` tests and 1 legacy test execute. |
| Profile test | Activate the real CI/release profile. | Mandatory gates still execute. |
| Regression cleanup | Remove exception once legacy dep is gone. | All modules PASS without `include`. |

**Every negative test breaking configuration must run on a temporary branch/checkout or be cleanly reverted.** Never inject fake breaks directly on a release branch hoping someone remembers to undo them.

### Why Check Execution Placement and IDs?

Maven plugin executions have an `id`; when parent and child share the same execution ID, Maven merges/inherits configuration. If a child creates a new ID (such as `dependency-policy-legacy` instead of `dependency-policy`), it **adds a second execution** rather than overriding the parent policy. The original ban rule still executes and the legacy module still FAILs.

Thus when customizing executions: match exact plugin coordinates, match exact execution IDs, and verify with effective POMs and logs. Never guess from filenames.

### Why Not Look Only at `BUILD SUCCESS`?

A selective build missing `-am` can consume stale binaries; a plugin in `pluginManagement` might never execute; a profile might disable gates; a suite might discover zero tests. Quality gate QA requires **evidence that rules executed and can fail**, not merely exit code `0`.

## 18. Deploying in CI/CD with Auditable Evidence

A multi-module Maven pipeline can start with:

~~~bash
mvn -B -ntp clean verify
~~~

When testing only the legacy module plus upstream dependencies:

~~~bash
mvn -B -ntp -pl :legacy-adapter -am clean verify
~~~

CI steps should:

1. Use clearly declared Maven/JDK versions.
2. Check out the exact commit and build from the root aggregator POM.
3. Log active profiles and exact Maven commands.
4. Execute bound Enforcer executions, Surefire, and all other quality plugins.
5. Collect/archive Surefire, Failsafe, Checkstyle, and JaCoCo reports when present, even when jobs fail.
6. Distinguish **FAIL**, **PASS**, **NOT RUN**, and **APPROVED EXCEPTION** per gate.
7. Surface active exceptions (module, rule, artifact/file, owner, expiration).
8. Validate exception scopes against approved policy; require code review for exception changes.
9. Reject unauthorized global skip flags.
10. Record build ID, commit SHA, Maven/JDK/plugin versions, and exception deadlines.

**Never leak secrets into logs:** effective POMs and debug output can reveal repository URLs, properties, or sensitive config. Restrict artifact access appropriately.

### Example CI Quality Gate Table

| Module | JDK/Maven | Dependency Rule | Unit Tests | Exception | Verdict |
| --- | --- | --- | --- | --- | --- |
| `core` | PASS | PASS | 2 PASS | None | PASS |
| `legacy-adapter` | PASS | PASS after narrow include | 1 PASS | JCL 1.2, approved | PASS with exception |
| Unbuilt module | NOT RUN | NOT RUN | NOT RUN | No conclusion | UNKNOWN |

This table is illustrative; no tool generates full statuses, approvals, and expirations from a POM XML alone. CI and quality governance must collect and verify those states.

## 19. Tricky Scenarios and Trade-Offs

### 19.1. Parent POMs Serving Non-Java Modules

If frontend, documentation, BOM, or `packaging=pom` modules inherit from a shared parent, not every plugin applies uniformly. Enforcer runtime/version rules work at root; JaCoCo coverage on POM-only modules usually needs skipping or targeted execution scoping by design.

Place **universal baselines** in the top parent, and **language/module-type-specific gates** in intermediate parents or targeted module groups.

### 19.2. Multi-Tier Parents

An organization might structure parents as:

~~~text
organization-parent
   │
   ├── java-library-parent
   │      └── core
   │
   └── java-service-parent
          └── service
~~~

The organization parent sets Maven/JDK/security baselines; library/service parents set Checkstyle, Surefire, Failsafe, and JaCoCo thresholds. Child modules declare only minimal exceptions.

Always verify the exact `<parent>` chain instead of assuming modules in the same Git repo share the same policy. If a child pulls a parent from a remote Maven repository, its parent policy version may lag behind sibling modules; audit effective POMs and parent release workflows.

### 19.3. Exceptions for Transitive Dependencies

`bannedDependencies` inspects transitive dependencies by default. When a violation arrives indirectly, you can:

- Upgrade the direct dependency to pick up a compliant transitive version.
- Use Maven `<exclusions>` on that specific dependency edge if the banned library is unneeded.
- Replace the library or adjust dependency architecture.
- If genuinely unavoidable, declare a narrow include exception with an owner and expiration.

Never disable `searchTransitive` parent-wide just to hide the problem: that lets other banned dependencies slip in undetected.

### 19.4. When an Exempted Version Is Upgraded

The demo includes exact `commons-logging:commons-logging:1.2`. If the dependency changes to another version while the ban remains, the build **should fail** until policy/approval is reviewed. That is the benefit of version-exact exceptions.

If policy approves a safe range of versions, encode the exact range instead of handing out piecemeal patch exceptions. Base the choice on threat models and compatibility, not convenience.

### 19.5. Exceptions Masking Real Risks

A module may PASS thanks to an `include`, yet that does not certify the library is safe. Build gates only enforce **configured policies**, never replacing vulnerability scanning or threat analysis. Exception records must document accepted risks and compensating controls.

### 19.6. Broad Impact of Parent Policy Updates

Widening an Enforcer exclude from a single artifact to a group wildcard impacts every child; existing includes may inadvertently permit more than intended or stop working. After any policy change, run the full Reactor, inspect effective POMs on modules with exceptions, and run negative tests.

## 20. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| Parent defines Enforcer yet child never runs the goal | Plugin only in `pluginManagement` or child doesn't inherit parent | Check parent chain, `build/plugins`, effective POM, phase binding |
| Child has rule yet `mvn verify` PASSes on violation | Unbound execution, `skip`, or `fail=false` | Inspect effective POM and run negative test |
| Overriding execution in child runs Enforcer twice | Child used a different execution ID | Use matching `<id>` to override, check merged model |
| Exempted dependency is still banned | `includes` misses exact GAV/version or merge dropped `includes` | Inspect effective rule, dependency tree, actual version |
| Exception leaks across every module | `include` placed in parent instead of child | Move exception to child POM and audit inherited settings |
| `enforcer.skip=true` disables JDK gate too | Skipped all of Enforcer | Remove skip, use `includes`/rule-level exception |
| Maven/JDK check still fails despite `include` | `include` applies only to `bannedDependencies` | Fix environment or valid policy, never bypass baseline |
| `core` fails resolving legacy dependency | Missing repo or Reactor/POM version mismatch | Check repositories, coordinates, parent/module deps |
| Empty JaCoCo report on CI | Agent didn't run, Surefire forks disabled, tests undiscovered | Check `prepare-agent`, `argLine`, `forkCount`, test logs |
| Checkstyle suppression has no effect | `SuppressionFilter` missing, regex mismatch, wrong path | Check `configLocation`, `suppressionsLocation`, report |
| Checkstyle passes despite source violations | Ran `checkstyle:checkstyle` report only, no fail gate | Bind `checkstyle:check` with fail policy |
| `mvn validate` PASSes yet coverage went unchecked | JaCoCo check is in `verify` | Run `mvn verify` |
| IT-less module fails on `failIfNoTests=true` | Uniform IT policy applied regardless of module type | Split parent/activation, require ITs only where applicable |
| Green CI reports with 0 tests | Skipped tests, naming mismatch, provider config | Check test counts, per-module `failIfNoTests` policy |
| Parent policy changed yet child runs old version | Child inherits an older released parent | Audit parent coordinates and effective POM |
| `BUILD SUCCESS` yet gate never executed | Missing execution or inactive profile | Check execution logs + negative tests, not just exit code |
| Exceptions linger forever unremoved | Missing owner/expiry/issue | Maintain registry, periodic audits, CI expiry guards |
| Selective build uses stale `core` binary | `-pl` omitted `-am` | Run `-pl :legacy-adapter -am clean verify` |
| Rule blocks an unexpected dependency | Transitive dependency matched exclude wildcard | Run `dependency:tree`, update dep/exclusion or approved exception |

## 21. Quality Policy Design and Review Checklist

### 21.1. Parent Policy

- [ ] Parent POM serves as the shared configuration source with clear versioning and ownership.
- [ ] Modules explicitly declare `<parent>`; aggregation is not confused with inheritance.
- [ ] Plugin versions are pinned/managed rather than relying on environment-dependent defaults.
- [ ] Quality goals are activated via `build/plugins` and proper executions/lifecycles.
- [ ] Enforcer Maven/JDK baselines cannot be skipped by child modules.
- [ ] Source/test/coverage gates match module types without forcing Java coverage on POM-only modules.
- [ ] CI provides ways to verify effective POMs and execution logs.

### 21.2. Exception Scope

- [ ] Backed by concrete technical/business justification, never just "to turn the build green."
- [ ] Scoped to **the exact module** rather than placed globally in the parent.
- [ ] Uses the narrowest scope possible: rule, artifact version, file, package, threshold, or execution.
- [ ] Leaves unrelated gates enabled.
- [ ] Has owner, approver, ticket, expiration, and removal plan.
- [ ] Verified in the merged parent/child effective POM.
- [ ] Covered by positive and negative tests proving policy enforcement.
- [ ] CI distinguishes PASS-with-exception from exception-free PASS.
- [ ] Dependency tree checked whenever transitive dependencies are involved.
- [ ] Rejects blind pipeline-wide `enforcer.skip`/`skipTests`/`checkstyle.skip`.

### 21.3. Before Merging a PR

- [ ] `mvn -B -ntp clean verify` passes on the real Reactor.
- [ ] Reviewed Surefire/Failsafe test counts and quality reports.
- [ ] No extraneous changes outside the intended POM/rules/exception scope.
- [ ] Ran negative tests on a temporary branch/checkout.
- [ ] Plugin and JDK/Maven versions in CI comply with policy.
- [ ] Reviewed security/licensing impact of exempted dependencies.
- [ ] Exception approved with a realistic review deadline.
- [ ] Plan exists to bring the module back into standard policy.

## 22. Practical Exercises

### Exercise A — Identifying Inheritance

Given a root POM containing:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

Questions:

1. Does this guarantee `enforcer:enforce` runs at `validate` in every child?
2. If not, where must the plugin/execution be declared?
3. If a child omits `<parent>` pointing to root, does it inherit automatically just by appearing in `<modules>`?
4. If a child defines a new execution ID, does Maven add an execution or override the parent's?

**Answer hints:** `pluginManagement` only manages configuration when a plugin is used and does not create phase executions; declare the plugin and goal binding in parent `build` or wherever activated; aggregation differs from inheritance; execution IDs must match to override.

### Exercise B — Running the Demo

1. Create all three POMs and four Java files from Section 7.
2. Run `mvn --version` and `java -version` to confirm Maven/JDK.
3. Run `mvn -B -ntp validate` and confirm both Enforcer executions run across modules.
4. Run `mvn -B -ntp clean verify`, checking `core` runs 2 unit tests and `legacy-adapter` runs 1 unit test.
5. Run `java -cp core/target/classes demo.core.Greeting` and verify stdout `Hello Maven from core`.
6. Run `mvn -pl :legacy-adapter -am -B -ntp clean verify` to verify selective Reactor execution.
7. Inspect effective POMs of both modules and verify `dependency-policy` and `environment-baseline`.
8. In a test copy, remove `include` in legacy and confirm the build fails on the banned dependency.
9. Restore `include` and confirm PASS while keeping the baseline gate intact.
10. Draft an exception record with owner, ticket, expiry, and removal criteria (using real details if applying to an actual project).

### Exercise C — Choosing the Right Exception Approach

Scenario 1: Checkstyle flags one rule in one generated file; all other files pass.

Scenario 2: A legacy module needs one exact version of a banned dependency; all other modules do not use it.

Scenario 3: A module requires integration tests, yet the CI environment is not ready yet.

Scenario 4: Parent requires Maven >= 3.8 and Java >= 17; a developer plans to pass `-Denforcer.skip=true` to build on an older Java.

For each case, propose:

- Which gates must remain active?
- Can the exception be narrowed to file/rule/artifact/module?
- Who approves it and when does it expire?
- How will you write positive and negative tests?
- Should the CI environment change instead of altering policy?

**Hints:** (1) file/rule-specific suppression; (2) exact artifact/version `include` in that child; (3) review test/environment policy and document a temporary IT-only execution exemption if valid; (4) upgrade JDK/Maven or follow policy rather than skipping all of Enforcer.

### Self-Assessment Questions

- How do aggregator and parent POMs differ?
- Does `pluginManagement` automatically bind a new goal to a phase?
- When should Enforcer live in `build/plugins`?
- Why are stable execution IDs essential?
- What does `bannedDependencies/includes` do?
- Does listing an artifact in `includes` add it to the classpath?
- Why is `enforcer.skip=true` too broad for a single exception?
- Does a module passing `validate` prove unit tests ran?
- Does `mvn verify` run an unbound plugin goal?
- How do you verify a child POM actually inherited the environment gate?
- Why does a coverage gate need agent execution data before running `check`?
- How should Checkstyle suppressions be scoped by file and rule?
- Why do XML comments fail to enforce exception expiration?
- Why are negative tests critical for quality policies?
- When upgrading an exempted dependency from 1.2 to another version, how should the rule react?

## 23. Conclusion

**Shared policies belong in the parent; intentional exceptions belong in the specific module and specific rule.** Maven supports this architecture via inheritance, plugin executions, managed configuration, and parent/child POM merging.

Key takeaways:

- `pluginManagement` manages defaults, **which is not the same as binding/executing every quality goal**.
- `build/plugins` with explicit executions and phases makes gates like Enforcer execute and inherit cleanly.
- Separating baseline environment rules from dependency policies across stable execution IDs keeps exception boundaries clear.
- `bannedDependencies/includes` permits a specific artifact/version while keeping all other violations blocked.
- `enforcer.skip`, `skipTests`, and `checkstyle.skip` are broad bypasses; never use them as long-term exception mechanisms when only one module or file needs an exemption.
- Effective POMs + execution logs + positive/negative tests prove a policy **is both active and capable of catching violations**.
- Exceptions require owners, approvals, tickets, expirations, and removal plans; Maven XML does not enforce governance on its own.

The goal is not turning every pipeline green by lowering standards. The goal is **a maintainable baseline, transparent exceptions, and verifiable proof that the rest of the system upholds the same minimum quality bar**.

## Official Documentation

- Apache Maven — POM Reference (inheritance, `pluginManagement`, plugin configuration): https://maven.apache.org/pom.html
- Apache Maven — Guide to Configuring Plugins: https://maven.apache.org/guides/mini/guide-configuring-plugins.html
- Apache Maven — Guide to Working with Multiple Modules: https://maven.apache.org/guides/mini/guide-multiple-modules.html
- Apache Maven — Build Lifecycle: https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html
- Maven Enforcer Plugin — Usage: https://maven.apache.org/enforcer/maven-enforcer-plugin/usage.html
- Maven Enforcer Built-In Rules — Banned Dependencies: https://maven.apache.org/enforcer/enforcer-rules/bannedDependencies.html
- Maven Enforcer Built-In Rules — Require Java Version: https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html
- Maven Enforcer Built-In Rules — Require Maven Version: https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html
- Maven Enforcer Plugin — `enforcer:enforce`: https://maven.apache.org/enforcer/maven-enforcer-plugin/enforce-mojo.html
- Apache Maven Checkstyle Plugin — Suppressions Filter: https://maven.apache.org/plugins/maven-checkstyle-plugin/examples/suppressions-filter.html
- Apache Maven Checkstyle Plugin — `checkstyle:check`: https://maven.apache.org/plugins/maven-checkstyle-plugin/check-mojo.html
- JaCoCo — Maven Plugin and `check`: https://www.jacoco.org/jacoco/trunk/doc/maven.html
- JaCoCo — `jacoco:check`: https://www.jacoco.org/jacoco/trunk/doc/check-mojo.html
- Maven Surefire Plugin: https://maven.apache.org/surefire/maven-surefire-plugin/
- Maven Failsafe Plugin: https://maven.apache.org/surefire/maven-failsafe-plugin/
