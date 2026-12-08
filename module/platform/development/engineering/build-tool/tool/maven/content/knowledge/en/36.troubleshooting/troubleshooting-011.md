# Build Works in Maven Reactor Yet Fails When Building a Single Module

## 1. Scenario: Root `verify` Is Green, Running from a Module Folder Turns Red

A repository holds multiple Maven modules:

~~~text
catalog-workspace/
├── pom.xml                  (aggregator and parent)
├── catalog-api/
│   └── pom.xml              (internal library)
└── catalog-app/
    └── pom.xml              (application using catalog-api)
~~~

At root, running:

~~~bash
mvn -B -ntp clean verify
~~~

succeeds. Yet when trying:

~~~bash
mvn -B -ntp -f catalog-app/pom.xml clean verify
~~~

Maven 3 can report:

~~~text
Could not find artifact com.example.catalog:catalog-api:jar:1.0.0
~~~

This **does not prove** `catalog-app`'s source code is broken. `catalog-app` likely depends on **a sibling module's artifact** that the Maven Reactor supplied during the full build, whereas when built alone, Maven no longer has that module in the active build set and must resolve it from local/remote repositories.

This is a classic failure in **Maven Troubleshooting**. This lesson teaches how to distinguish:

1. **Reactor resolution:** Maven knows and builds dependent modules together within a single invocation.
2. **Repository resolution:** Maven locates an artifact by GAV from local/remote Maven repositories.
3. **Parent inheritance:** a child needs a parent POM to build its effective model, which is separate from finding a sibling JAR.
4. **Reactor aggregation:** `<modules>` lists aggregated projects; it does not turn every module into a Java dependency automatically.
5. **Other failure layers:** wrong GAV/version, plugin/code generation, profiles, reactor CLI selection, test-jar/classifiers, JDK, or CI environment.

**Scope and versions:** the runnable examples below use **Maven 3.9+, JDK 17+, Maven Compiler Plugin 3.13.0, Surefire Plugin 3.5.2, JUnit Jupiter 5.11.4**. Maven 4 differs from Maven 3 in root discovery and project-local repositories; a dedicated section covers those differences so Maven 3 reproduction behavior is not misapplied to Maven 4.

## 2. What Is the Reactor and When Does It Apply?

Per Apache Maven documentation, the **Reactor** is the mechanism Maven uses to:

- Collect projects/modules belonging to a multi-module build.
- Determine build order based on actual dependency relationships.
- Build the selected projects in the right order for the requested goals/lifecycle.

Given the graph:

~~~text
catalog-parent (packaging=pom)
       |
       +-- catalog-api (jar)
       |
       +-- catalog-app (jar)
                |
                +-- depends on catalog-api:1.0.0
~~~

A root reactor build builds `catalog-api` before `catalog-app`, even if app precedes API in `<modules>` (Maven performs dependency ordering). `catalog-app` consumes `catalog-api`'s output from **that same invocation's reactor**.

However, running:

~~~bash
mvn -f catalog-app/pom.xml verify
~~~

on Maven 3 normally builds only starting from that child POM (and its own submodules, if any). The parent POM is read to inherit configuration, yet **reading the parent does not mean Maven has assembled all sibling modules into the reactor**.

Therefore, dependency `catalog-api:jar:1.0.0` may be absent from the build set. Maven falls back to repository resolution per the active graph and settings.

### 2.1. Having `<modules>` does not mean modules automatically depend on each other

For instance, root has:

~~~xml
<modules>
    <module>catalog-api</module>
    <module>catalog-app</module>
</modules>
~~~

yet if app's POM **does not declare** a dependency on API, Maven does not automatically put `catalog-api.jar` on `catalog-app`'s compile/runtime classpath. `<modules>` expresses aggregation. `<dependencies>` expresses library relationships.

For app to use API classes, it needs a matching GAV declaration:

~~~xml
<dependency>
    <groupId>com.example.catalog</groupId>
    <artifactId>catalog-api</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

Directory names like `catalog-api` and Java package names never substitute for GAV.

## 3. Diagnostic Basis: Three Distinct Graphs

### 3.1. Directory tree

~~~text
root/
├── pom.xml
├── catalog-api/pom.xml
└── catalog-app/pom.xml
~~~

A directory tree only tells you where files live. It **does not prove** child POMs point to the right parent or app dependencies use the right GAV.

### 3.2. Parent relationship

~~~text
catalog-parent:1.0.0
    |
    +-- parent of catalog-api
    +-- parent of catalog-app
~~~

Parent relationships pass down properties, plugin configurations, dependencyManagement, and other inheritable items. They **do not create a classpath dependency from app to API**.

### 3.3. Dependency relationship

~~~text
catalog-app:jar:1.0.0
    |
    +-- com.example.catalog:catalog-api:jar:1.0.0
~~~

This graph dictates that `catalog-api` must be supplied to app. Inside a reactor containing all modules, Maven obtains it from the reactor; outside the reactor, Maven needs the artifact from a repository. **The difference lies in resolution scope**, not necessarily in Java source.

## 4. Four Commands with Different Meanings

| Command run from root | Selected projects on Maven 3 | Notes |
| --- | --- | --- |
| `mvn clean verify` | Root + all aggregated modules | Full reactor build |
| `mvn -pl :catalog-app verify` | Selects app, does not pull API into build | Requires API in repo, or may fail |
| `mvn -pl :catalog-app -am verify` | App **and** reactor modules app depends on | Primary way to build selectively with upstreams |
| `mvn -f catalog-app/pom.xml verify` | Builds starting from child POM | Maven 3 does not automatically include siblings in reactor |
| `mvn -pl :catalog-api -amd verify` | API and downstream modules depending on API | `-amd` differs from `-am` |
| `mvn -N verify` | Only current project, does not recurse modules | Does not verify multi-module builds |
| `mvn -rf :catalog-app verify` | Resumes from app in selected reactor | May skip API unless paired with `-am`/repository |
| `mvn -fn verify` | Tries to continue and may exit 0 despite errors | **Never use** as a green CI gate |

Important CLI options:

- `-pl` / `--projects`: select projects by path or coordinates.
- `-pl :catalog-app`: selector by `artifactId`; avoids typing paths wrong.
- `-am` / `--also-make`: include required **reactor dependencies**.
- `-amd` / `--also-make-dependents`: include projects **depending on** the selected project.
- `-rf` / `--resume-from`: start from a module; **does not guarantee upstream modules were rebuilt**.
- `-N` / `--non-recursive`: build current project without recursing into child modules.

**Do not fix “missing `catalog-api`” with `-amd`** when your goal is building app. App **depends on** API, so use `-am` from the reactor root.

## 5. Java 17 Lab: Reproducible Multi-Module Project

Let us build a Maven multi-module project with:
- Root `catalog-parent` acting as **aggregator + parent**.
- `catalog-api` as a JAR providing `MoneyMath`.
- `catalog-app` as a JAR using `MoneyMath`.
- JUnit 5 tests in both modules.
- No database, no private repository, no external runtime services.

**Expected scenario:** the root reactor build passes from a local Maven repository that does not yet contain `catalog-api:1.0.0`; building `catalog-app` standalone with Maven 3 fails if the artifact is neither installed/deployed nor cached. Afterward, `-pl ... -am` passes without installing the sibling artifact into the repository.

### 5.1. Complete layout

~~~text
catalog-workspace/
├── pom.xml
├── catalog-api/
│   ├── pom.xml
│   └── src/
│       ├── main/java/com/example/catalog/api/MoneyMath.java
│       └── test/java/com/example/catalog/api/MoneyMathTest.java
└── catalog-app/
    ├── pom.xml
    └── src/
        ├── main/java/com/example/catalog/app/App.java
        └── test/java/com/example/catalog/app/AppTest.java
~~~

Java filenames **must match package declarations and public classes** in source. The layout below is a complete project; no `third-party` module or manual `lib/` JAR folder is needed.

## 6. Root `pom.xml` — Parent and Aggregator

Create `catalog-workspace/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.catalog</groupId>
    <artifactId>catalog-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>catalog-app</module>
        <module>catalog-api</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.catalog</groupId>
                <artifactId>catalog-api</artifactId>
                <version>1.0.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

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
                    <version>3.5.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

### 6.1. Why `packaging=pom`?

Root only aggregates and manages configuration. It holds no Java source to produce a JAR; `pom` packaging fits a parent/aggregator. Both children default to `jar` packaging.

### 6.2. Why intentionally list `catalog-app` before `catalog-api`?

This is a **Reactor sorting experiment**. Even though `<modules>` lists app before API, Maven must build API before app because app declares a dependency on API in its POM. **Do not rely on `<modules>` order instead of declaring dependencies**.

Maven uses `<modules>` order only as a tie-breaker when no other constraints enforce ordering. A module missing explicit dependencies can get sorted by declaration order without the right classpath.

### 6.3. Does `dependencyManagement` download JARs?

No. Root `dependencyManagement` manages only `catalog-api`'s version for child POMs that declare the dependency. **It neither puts API on app's classpath nor triggers building API**.

App must declare an actual `<dependencies>` entry. And version `1.0.0` chosen by dependencyManagement must still resolve from the Reactor or a repository.

### 6.4. Does `pluginManagement` run plugins automatically?

Not in the sense of triggering arbitrary new goals. It manages versions/configurations for plugins when used (including plugins from default `jar` lifecycle bindings). Compiler/Surefire/JAR Plugins still run per lifecycle with pinned versions.

If a module needs a custom goal such as `generate-sources` or `maven-dependency-plugin:copy`, do not put the execution in `pluginManagement` assuming every child will run it. Verify actual plugin declarations/executions and inheritance.

### 6.5. JUnit in parent

JUnit Jupiter is declared in root `<dependencies>` with `test` scope, so children inherit the test dependency. **It is not added to the application JAR's runtime dependencies**. This is a demo convenience; real projects may manage the version in `dependencyManagement` and let each module declare JUnit as needed.

## 7. `catalog-api/pom.xml` — Library Used by App

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.catalog</groupId>
        <artifactId>catalog-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>catalog-api</artifactId>
    <packaging>jar</packaging>
</project>
~~~

API's `groupId` and `version` are inherited from parent, giving GAV:

~~~text
com.example.catalog:catalog-api:jar:1.0.0
~~~

**`<relativePath>../pom.xml</relativePath>` points to the parent POM**, not to `catalog-app`'s JAR. Maven locates the parent POM via filesystem path when parent coordinates match. Parent lookup and sibling artifact lookup are two separate operations.

If you move `catalog-api` standalone into a repository without `../pom.xml`, Maven may require the parent POM to be installed/deployed in a repository or adjusted parent config. See section 17.

## 8. `catalog-app/pom.xml` — Child Depending on `catalog-api`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.catalog</groupId>
        <artifactId>catalog-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>catalog-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.catalog</groupId>
            <artifactId>catalog-api</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

Notice `<dependency>` omits `<version>` in the child: the root parent **manages the version** of `catalog-api` in `dependencyManagement`, so app's effective POM resolves `1.0.0`.

This is still **a real dependency**, distinct from merely listing API in root `<modules>` or `dependencyManagement`.

### 8.1. What if `<dependency>` is removed from app?

The compiler reports missing API classes/packages (if app imports API). The Reactor **does not add classpaths just because two directories share a root**. Do not try to fix this with `-am` when Maven sees no dependency edge in the model.

### 8.2. What if the version mismatches?

If app requests:

~~~xml
<version>1.0.1</version>
~~~

while the reactor only builds `catalog-api:1.0.0`, Maven does not treat those two coordinates as the same artifact. It searches repositories for `1.0.1` and fails if absent. Fix GAV/version per release contract; do not add `-U` expecting it to turn one version into another.

## 9. `MoneyMath.java` — Java 17 API Module

Create `catalog-api/src/main/java/com/example/catalog/api/MoneyMath.java`:

~~~java
package com.example.catalog.api;

public final class MoneyMath {

    private MoneyMath() {
    }

    public static long totalCents(
            long subtotalCents, int taxPercent) {

        if (subtotalCents < 0) {
            throw new IllegalArgumentException(
                    "subtotal must be non-negative");
        }

        if (taxPercent < 0 || taxPercent > 100) {
            throw new IllegalArgumentException(
                    "taxPercent must be in 0..100");
        }

        long tax = Math.multiplyExact(
                subtotalCents, taxPercent) / 100;

        return Math.addExact(subtotalCents, tax);
    }
}
~~~

The example uses integer cents to avoid floating-point imprecision with money. `Math.multiplyExact` and `Math.addExact` catch arithmetic overflow in the demo. This is not a full tax library: when rates yield fractional cents, integer division here **truncates**; real financial systems need explicit rounding, tax jurisdiction, and currency rules.

At `subtotalCents=10_000` and `taxPercent=10`, the result is:

~~~text
11000
~~~

`MoneyMath` has no Java `main` because it is an API class. Lacking `main` causes no compile or JAR packaging errors.

## 10. `MoneyMathTest.java` — Tests in the API Module

Create `catalog-api/src/test/java/com/example/catalog/api/MoneyMathTest.java`:

~~~java
package com.example.catalog.api;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MoneyMathTest {

    @Test
    void calculatesTax() {
        assertEquals(11_000L,
                MoneyMath.totalCents(10_000L, 10));
    }

    @Test
    void rejectsInvalidValues() {
        assertThrows(IllegalArgumentException.class,
                () -> MoneyMath.totalCents(-1L, 10));

        assertThrows(IllegalArgumentException.class,
                () -> MoneyMath.totalCents(10_000L, -1));

        assertThrows(IllegalArgumentException.class,
                () -> MoneyMath.totalCents(10_000L, 101));
    }
}
~~~

The API module has **2 JUnit 5 test methods**. The second checks multiple invalid inputs in one test rather than creating three separate methods. JUnit is inherited with `test` scope from the root parent POM.

In `catalog-api`'s Surefire report, expect `Tests run: 2, Failures: 0, Errors: 0` when configured cleanly.

## 11. `App.java` — Consuming a Class from a Sibling Module

Create `catalog-app/src/main/java/com/example/catalog/app/App.java`:

~~~java
package com.example.catalog.app;

import com.example.catalog.api.MoneyMath;

public final class App {

    private App() {
    }

    public static String quote() {
        return "total-cents="
                + MoneyMath.totalCents(10_000L, 10);
    }

    public static void main(String[] args) {
        System.out.println(quote());
    }
}
~~~

`App` imports the API class from **a Maven dependency**, not manually via path from `../catalog-api/src/main/java`. That dependency creates the scenario where the reactor passes while standalone resolution fails.

**Exact stdout of `App.main`:**

~~~text
total-cents=11000
~~~

This is the Java program's output, excluding Maven logs. Do not run `java -jar catalog-app/target/catalog-app-1.0.0.jar` in the demo: the POM has no `Main-Class` manifest and the app JAR is not a fat JAR. Running with the right classpath is covered in section 14.

## 12. `AppTest.java` — Testing App and API Dependency

Create `catalog-app/src/test/java/com/example/catalog/app/AppTest.java`:

~~~java
package com.example.catalog.app;

import com.example.catalog.api.MoneyMath;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {

    @Test
    void rendersQuoteFromSiblingDependency() {
        assertEquals("total-cents=11000",
                App.quote());
    }

    @Test
    void callsApiAtZeroTax() {
        assertEquals(10_000L,
                MoneyMath.totalCents(10_000L, 0));
    }
}
~~~

The app module has **2 test methods**. Across both modules, the total is **4 JUnit methods**. Root `packaging=pom` has no Java test classes, so do not add imaginary tests for parent.

If API fails to resolve, Maven fails at **dependency resolution or compilation** before reaching `test`; “no JUnit report” does not prove the test suite is empty, simply that the build never reached Surefire.

## 13. Run the Root Reactor Build

From `catalog-workspace/`, using Maven 3.9+ and JDK 17+:

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
~~~

A reactor summary **in terms of meaning**:

~~~text
catalog-parent ........................ SUCCESS
catalog-api ........................... SUCCESS
catalog-app ........................... SUCCESS
BUILD SUCCESS
~~~

Exact lines, timings, and project names vary by Maven version, CLI, and log formatting. The key fact is **API builds before app**, despite `<modules>` listing app before API.

What happens:
1. Maven reads the root POM and collects both modules.
2. Maven computes effective models and the dependency graph.
3. Maven sorts API ahead of app based on dependencies.
4. Compiler produces `MoneyMath.class` and `catalog-api-1.0.0.jar`.
5. App receives API's artifact from the reactor.
6. Compiler resolves the `MoneyMath` import; Surefire runs 2 tests in app.
7. `catalog-api` runs its 2 tests.
8. `verify` passes when all bound phases/plugin goals succeed.

A **root `verify` does not automatically install** the API JAR into the local Maven repository. Step 5 succeeds via the reactor, not because Maven copied the JAR into `~/.m2/repository`.

### 13.1. Three notable outputs

~~~text
catalog-api/target/catalog-api-1.0.0.jar
catalog-app/target/catalog-app-1.0.0.jar
catalog-app/target/surefire-reports/TEST-com.example.catalog.app.AppTest.xml
~~~

The JAR artifacts are packaged inside `target`. **Having a file in `target` differs from having an artifact in the Maven local repository** under the corresponding GAV.

## 14. Run `App` with the Right Classpath on Java 17+

After a successful reactor build, from root:

POSIX/Linux/macOS:

~~~bash
java -cp catalog-app/target/classes:catalog-api/target/classes com.example.catalog.app.App
~~~

Windows PowerShell or `cmd.exe`:

~~~powershell
java -cp "catalog-app/target/classes;catalog-api/target/classes" com.example.catalog.app.App
~~~

**Exact stdout:**

~~~text
total-cents=11000
~~~

The classpath separator is `:` on POSIX and `;` on Windows. This command demonstrates runtime execution using both module outputs; JUnit is unnecessary on App's runtime classpath.

**Another failure you can trigger:** running:

~~~bash
java -cp catalog-app/target/classes com.example.catalog.app.App
~~~

omitting `catalog-api/target/classes`, causes the JVM to fail finding `MoneyMath` at runtime with `NoClassDefFoundError`. That is a **runtime classpath error**, distinct from Maven dependency resolution failing when building a single module.

## 15. Reproducing the Single-Module Build Error on Maven 3

To observe the difference, after root `verify` passes, run:

~~~bash
mvn -B -ntp -f catalog-app/pom.xml clean verify
~~~

If `com.example.catalog:catalog-api:1.0.0` has not been installed into the local repository and no remote repository serves it, Maven 3 fails with a message like:

~~~text
Could not resolve dependencies for project
com.example.catalog:catalog-app:jar:1.0.0
...
Could not find artifact
com.example.catalog:catalog-api:jar:1.0.0
~~~

This is an **illustrative log**, not a guarantee of verbatim Maven output lines. At the point of failure, the parent POM may still resolve via `../pom.xml`, yet Maven **does not build sibling API** because API is outside that invocation's selected reactor.

**Reproduction precondition must be clear:** if `mvn install` was run from root earlier, or API version `1.0.0` already exists in the local/remote repository, building the child alone **can pass**. Thus “standalone fails” is not universal across every multi-module project; it depends on repository state and Maven version.

### 15.1. Why wasn't root `mvn package` enough?

~~~text
mvn clean package
  -> target/catalog-api-1.0.0.jar
  -> reactor uses artifact within invocation
  -> does not place com/.../catalog-api/1.0.0 into ~/.m2/repository
~~~

Running `mvn -f catalog-app/pom.xml` afterward in Maven 3 starts a new invocation with a narrower scope; having the API JAR sitting in sibling `target/` **does not make Maven attach it to the classpath**.

### 15.2. Local cache can hide the bug

A developer who previously ran `mvn install` for that API version sees standalone app pass, whereas teammates and clean CI agents fail. That is **local repository contamination / a hidden precondition**.

Never claim “it's fixed” just because it ran on a laptop already populated with internal dependencies. Test workflows in a clean environment and verify where artifacts actually come from.

## 16. Fix 1: Select App Plus Upstream Modules via `-pl` and `-am`

From the **aggregator root**:

~~~bash
mvn -B -ntp -pl :catalog-app -am clean verify
~~~

Meaning:
- `-pl :catalog-app`: targets the app module.
- `-am`: pulls in reactor projects that app depends on, including `catalog-api` and required parents.
- `clean verify`: runs lifecycle through compile, tests, and package.
- No prior repository install of the API JAR is needed, because API builds inside the **same reactor invocation**.

This is the preferred approach for **monorepos / multi-module sources developed together**.

### 16.1. Using `-f` properly

If standing in a different working directory while still wanting the reactor from root, point `-f` to the **root POM**:

~~~bash
mvn -B -ntp -f /path/to/catalog-workspace/pom.xml -pl :catalog-app -am clean verify
~~~

`/path/to/catalog-workspace` is a path placeholder; substitute your real path. The key point is that **the specified entrypoint POM must be the aggregator root**, not a child POM, in this Maven 3 scenario.

If using Maven Wrapper, invoke the wrapper from the proper location in the repository and ensure `.mvn/wrapper` actually exists. Do not run a non-existent `./mvnw` and blame Maven for failing.

### 16.2. Why can `-pl` alone still fail?

~~~bash
mvn -B -ntp -pl :catalog-app clean verify
~~~

`-pl` **only selects** app; it does not build API by default. App still needs the `catalog-api` JAR in a local/remote repo without `-am`. On a laptop with API installed, it passes; on a clean agent, it fails.

Rule of thumb: **`-pl` selects, `-am` brings upstreams**.

## 17. Fix 2: Publish Upstream Artifacts and Parent POM to a Repository

When `catalog-app` genuinely needs to build as an **independent project** without checking out sibling sources in CI, make its dependencies resolvable from a repository.

Local workstation test:

~~~bash
mvn -B -ntp -f pom.xml clean install
mvn -B -ntp -f catalog-app/pom.xml clean verify
~~~

`install` places built artifacts/POMs into the local Maven repository. Standalone app can then resolve `catalog-api:jar:1.0.0` and the parent POM from local state.

**However, this is not a clean long-term CI solution.** Local `~/.m2/repository` belongs only to the current machine/job. Clean CI agents without prior install/provisioning or internal repositories still fail.

Reproducible solution for independent projects:
1. Build/test `catalog-api` in its own pipeline.
2. Publish **POM and JAR** with immutable GAV/version to an authorized hosted Maven repository.
3. If parents/BOMs are outside the checked-out source, publish the **required parent/BOM POMs**.
4. Configure consumer repositories/mirrors in Maven settings per policy.
5. Pin dependency versions; never overwrite the same release GAV with new bytes.
6. Test consumers against a clean local repo rather than accidental installed artifacts.
7. Follow version alignment/release processes so app knows exactly which API binary is tested.

For monorepos evolving together, `-pl -am` is usually cleaner and simpler than publishing snapshots on every edit just to compile locally.

### 17.1. `install` vs. `package`

| Command | Action | Makes artifact available to other invocations via local repo? |
| --- | --- | --- |
| `mvn package` | Creates JAR in module `target/` | Not by default |
| `mvn install` | Runs through package then installs artifact to local Maven repo | Yes, on that local environment |
| `mvn deploy` | Publishes artifact to configured remote repo per lifecycle | Yes, for authorized consumers |
| `mvn -pl :catalog-app -am verify` | Builds selected reactor upstreams + app in one invocation | No install needed for reactor consumption |
| `mvn -f catalog-app/pom.xml verify` | Builds child with repository resolution outside reactor | Requires resolvable artifacts |

Never hack around this with `system` scope or `systemPath` pointing at `../catalog-api/target/catalog-api.jar`; that couples the POM to filesystem paths and breaks CI reproducibility.

## 18. Another Failure: Parent POM Resolution Fails

Not every standalone child failure comes from a sibling JAR. If the log reads:

~~~text
Non-resolvable parent POM for ...
Could not find artifact com.example.catalog:catalog-parent:pom:1.0.0
and 'parent.relativePath' points at wrong local POM
~~~

then the **parent model** failed to resolve; Maven cannot even compute the effective POM to discover dependencies/plugin rules.

Check:

~~~xml
<parent>
    <groupId>com.example.catalog</groupId>
    <artifactId>catalog-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

`relativePath` must point to the right parent POM **and that POM's GAV must match** `<parent>`. Maven defaults to `../pom.xml` if `<relativePath>` is omitted; writing it explicitly makes intent clear in the lab.

### 18.1. What if the child is split into its own repo?

If only `catalog-app` is checked out into a folder lacking `../pom.xml`, standalone building requires the **parent POM** in a Maven repository or changing the parent relationship under the new architecture. Once the parent is published, use:

~~~xml
<relativePath/>
~~~

to tell Maven 3 to search repositories instead of the filesystem. **This is a POM distribution decision**, not a trick for sibling JARs.

If the parent POM is not yet in any repository, `<relativePath/>` simply skips local lookup and fails sooner. Verify the parent POM exists with the right GAV in an active repository.

### 18.2. Do not confuse parent with aggregator

A POM can be:
- An aggregator only (`<modules>`) without serving as parent.
- A parent only (`<parent>` from children) without aggregating.
- Both, as in our demo root.

Many projects separate the two roles for distinct governance. **`-am` only resolves the selected reactor graph**; it does not turn a missing external parent POM outside root into a classpath artifact.

## 19. Wrong GAV and Version Prevent Reactor Module Matching

A dependency matches a project artifact only when coordinates align:

~~~text
groupId        com.example.catalog
artifactId     catalog-api
version        1.0.0
type           jar (default)
classifier     none
~~~

If app declares:

~~~xml
<dependency>
    <groupId>com.example.catalog</groupId>
    <artifactId>catalog-api</artifactId>
    <version>1.0.1</version>
</dependency>
~~~

while the Reactor builds API `1.0.0`, Maven must look up **a different artifact**. Similarly:
- Group `com.example` differs from `com.example.catalog`.
- Artifact `catalog-api-test` differs from `catalog-api`.
- `jar:tests` classifier differs from main `jar`.
- One module changes version under a profile while the consumer still pins the old version.

**`-am` does not automatically rewrite a wrong GAV.** Fix model/dependency declarations, profiles, and release version alignment; inspect the effective POM to see versions after interpolation/management.

### 19.1. `dependencyManagement` does not supply artifacts

In root:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.catalog</groupId>
            <artifactId>catalog-api</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

this is strictly **version policy**. App still needs `<dependency>`. If the dependency exists yet the API module is outside the reactor, POM version management **will not** install the JAR for you.

### 19.2. Imported BOM can be another missing artifact

A module may need:

~~~xml
<dependency>
    <groupId>com.example.catalog</groupId>
    <artifactId>catalog-bom</artifactId>
    <version>1.0.0</version>
    <type>pom</type>
    <scope>import</scope>
</dependency>
~~~

**This fragment sits inside `<dependencyManagement><dependencies>`**, not ordinary runtime dependencies. If `catalog-bom` is only available via the root reactor or local repo, standalone model building fails when the BOM cannot resolve.

Publish BOMs/parent POMs to the right repo or build from the aggregator. Never strip out a BOM and hardcode random versions just to turn one machine green.

## 20. `pluginManagement` and In-Reactor Custom Plugins

Some multi-module projects include a module producing a **Maven plugin**, annotation processor, or build extension consumed by sibling modules.

Reactor sorting considers:
- Actual dependencies between modules.
- **Plugin declarations** in a module pointing to a plugin artifact built by another module.
- Plugin dependencies or build extensions.
- Parent relationships.
- `<modules>` order when no other constraint applies.

However, **only actually instantiated references** create Reactor sorting edges. Entries sitting solely in `dependencyManagement` or `pluginManagement` **do not create ordering edges**.

When building a child standalone, the missing artifact may be:

~~~text
Plugin org.example:internal-codegen-plugin:1.0.0
or one of its dependencies could not be resolved
~~~

This is **plugin resolution**, distinct from API `jar` dependency resolution. If the custom plugin exists only in the Reactor, building the child alone requires installing/deploying the plugin first or building from the right root reactor.

### 20.1. Which phase a plugin runs in also matters

For example, generated sources are produced in `generate-sources`, yet a separate build invokes a goal that skips that phase. Compilation can fail with `cannot find symbol` even though the main dependency artifact is present.

Check lifecycle/plugin executions: `mvn test` runs `generate-sources`, `compile`, `test-compile`, `test` via bindings; invoking `mvn compiler:compile` directly **does not run goals bound before compile** in the POM. Before assuming reactor vs. standalone differs purely by module selection, compare **commands/phases/profiles executed**.

## 21. Test JARs and Classifiers: Harder Than Main JARs

Some projects share test helpers via a module with a Maven JAR Plugin `test-jar` execution. Consumers declare:

~~~xml
<dependency>
    <groupId>com.example.catalog</groupId>
    <artifactId>catalog-api</artifactId>
    <version>1.0.0</version>
    <type>test-jar</type>
    <scope>test</scope>
</dependency>
~~~

This is an illustrative fragment only; our runnable demo **does not** use `test-jar`. This artifact carries classifier `tests` and is typically attached during `package` per plugin config.

If consumer test compilation needs the classified test JAR **before the producer has attached it**, having the module in the Reactor alone may not guarantee availability in the needed phase. Some multi-module setups face lifecycle timing issues even with `-am`.

Analyze:
1. Is the artifact a **main jar** or a `test-jar` classifier?
2. Does the producer have an execution generating that classifier?
3. Which phase attaches the artifact?
4. Does the consumer need it at `test-compile` or `integration-test`?
5. Does the target build phase go far enough for the producer to build the artifact?
6. Could shared test helpers live in a dedicated `test-support` main JAR module to avoid phase coupling?

Never change `type=test-jar` to default `jar` if you genuinely need test helpers absent from the main JAR.

## 22. Testing Against a Clean Maven Local Repository

Even when standalone app passes on your workstation, you may not know where the artifact came from. An isolated local repository exposes internal dependencies masked by cache.

POSIX example:

~~~bash
mvn -B -ntp -Dmaven.repo.local=/tmp/catalog-isolated-m2 -pl :catalog-app -am clean verify
~~~

Run from root. A fresh local repo must download Maven plugins and JUnit from the internet/internal mirror. **If network is unavailable, plugin download errors do not prove a sibling artifact is missing**.

To test the corresponding standalone build (Maven 3):

~~~bash
mvn -B -ntp -Dmaven.repo.local=/tmp/catalog-isolated-m2 -f catalog-app/pom.xml clean verify
~~~

Running `-pl -am` first **does not install API** into the isolated local repo, so standalone still fails due to the absent API JAR. Conversely, if a remote repo serves API (or someone ran `install`), standalone passes. That is the test's goal: separate **reactor availability** from **repository availability**.

**Do not use `/tmp/...` paths verbatim on Windows.** In PowerShell, use an isolated writable directory like `C:\temp\catalog-isolated-m2` in `-Dmaven.repo.local=...`.

### 22.1. Do not delete `~/.m2/repository` recklessly

The local Maven repository can be huge and shared across projects. You do not need to wipe it to debug. Use a dedicated temporary repo path for testing, or inspect artifact coordinates/provenance first. If cleaning up afterward, delete only the exact verified temporary test folder.

## 23. `mvn dependency:tree` and Effective POM

To verify app's dependency is modeled properly, from root run:

~~~bash
mvn -B -ntp -pl :catalog-app -am dependency:tree
~~~

Look in app's dependency tree for:

~~~text
com.example.catalog:catalog-app:jar:1.0.0
  com.example.catalog:catalog-api:jar:1.0.0:compile
~~~

This is a **meaningful excerpt**; actual logs also include JUnit test dependencies and other lines. `dependency:tree` does not replace runtime tests.

To inspect app's effective POM from root:

~~~bash
mvn -B -ntp -pl :catalog-app help:effective-pom
~~~

Check:
- Was the parent POM inherited?
- `groupId`, `artifactId`, `version`, `packaging` after interpolation.
- Does `catalog-api` resolve to version `1.0.0`?
- Compiler/Surefire/JAR plugin versions, executions, and profiles.
- Repository/mirror settings (note diagnostics may include internal info).

**Never print secrets when debugging `settings.xml`.** `mvn -X` or `help:effective-settings` can print sensitive details in authenticated environments. Keep diagnostics narrow and redact before sharing logs.

### 23.1. A negative caching case

If Maven previously queried `catalog-api:1.0.0` in a remote repo and received “not found”, it may cache the resolution failure in `.lastUpdated` metadata. People sometimes try:

~~~bash
mvn -U -B -ntp -f catalog-app/pom.xml verify
~~~

`-U` forces checking snapshots/metadata updates and helps retry once published remotely. **It does not conjure up non-existent artifacts** and does not replace `-am`, `install`, or `deploy`.

If a release artifact exists in no repository, the command still fails even with `-U`.

## 24. CI: Do Not Build Child POMs Directly When Sibling Sources Share the Checkout

Suboptimal CI step:

~~~yaml
- name: Build only catalog app from child POM
  run: mvn -B -ntp -f catalog-app/pom.xml clean verify
~~~

If Jenkins/GitHub Actions/GitLab CI checks out the entire monorepo yet runs Maven 3 from the child POM, it can fail on unpublished sibling API artifacts.

Recommended monorepo step:

~~~yaml
- name: Verify app and required reactor modules
  run: mvn -B -ntp -pl :catalog-app -am clean verify
~~~

Condition: the CI working directory must be the **aggregator root**. If a script runs `cd catalog-app`, the same `-pl :catalog-app -am` flags will not discover the root reactor as intended in Maven 3.

### 24.1. Example GitHub Actions workflow for Maven 3/JDK 17

~~~yaml
name: Catalog Maven reactor verification

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify-app:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven

      - name: Record Maven environment
        run: |
          mvn -version
          java -version

      - name: Verify selected module with upstream
        run: mvn -B -ntp -pl :catalog-app -am clean verify
~~~

This workflow uses whatever Maven the CI runner provides. **To pin an exact Maven version**, commit and use Maven Wrapper or explicit toolchain setup. The example targets Maven 3 semantics; on Maven 4 runners, root discovery differs and requires checking compatibility docs.

`setup-java`'s `cache: maven` mainly caches dependencies in the local Maven repository; it **does not enable reactor builds or bring sibling API sources into the graph**. `-pl ... -am` is what resolves in-flight upstream modules.

### 24.2. What if CI intentionally checks out only the app module?

When `catalog-api` source is not checked out, no root aggregator exists, and app must build standalone, **the right solution is publishing the API artifact + parent POM** to an authorized repository; `-am` cannot build a module whose source isn't there.

That is a release/dependency-management architectural choice, not a CLI typo.

## 25. Maven 4: Do Not Mechanically Apply Maven 3 Explanations

**Critical version note:** official Maven 4 documentation describes **project root discovery** walking upward from the current POM until finding a root POM with `.mvn` or a matching `root` attribute. This allows Maven 4 to locate sibling subprojects even when invoked from a child module.

Maven 4 also introduces a **project-local repository** at a path like:

~~~text
.mvn/target/project-local-repo
~~~

in the root project. Per Maven 4 documentation, once a reactor build reaches `package` or later phases, subproject artifacts can be stored in the project-local repository and reused by subsequent invocations within the same multi-project workspace.

Therefore, on Maven 4, assuming:

~~~bash
mvn -f catalog-app/pom.xml verify
~~~

will inevitably fail is **incorrect**. Maven 4 can locate the root, compute selections differently, or resolve siblings from an earlier build's project-local repo.

Verify:
1. `mvn -version` shows Maven major 3 or 4.
2. Whether Maven 4 located a root project (`.mvn`/root marker).
3. Whether the project-local repo holds the exact GAV artifact from a `package` run.
4. Which phase ran previously (`compile` may not store artifacts; `package` may have).
5. Whether `mvn clean` wiped relevant project-local outputs/caches.
6. Which POM the invocation started from and which subprojects were selected.
7. Whether dependency graphs and GAVs match.

**The lab and standalone failure reproduction above focus on Maven 3.9+**; do not call Maven 4 “broken” when its behavior differs. When upgrading Maven majors, re-test scripts, workflows, and local/CI reproducibility.

## 26. Debugging Should Start from the First Error, Not the Last Log Line

When building a single module fails:

**Step 1 — record the two contrasting commands verbatim:**

~~~bash
mvn -B -ntp -f pom.xml clean verify
mvn -B -ntp -f catalog-app/pom.xml clean verify
~~~

**Step 2 — check Maven/JDK versions and working directory:**

~~~bash
mvn -version
java -version
~~~

**Step 3 — classify the failed artifact:**
- Parent POM?
- Sibling `jar` dependency?
- BOM `pom` import?
- Maven plugin/extension?
- Attached `test-jar` classifier?
- Generated sources/resources?

**Step 4 — verify effective GAV**, rather than guessing from folder names.

**Step 5 — choose the remediation matching your goal:**
- Monorepo: use root reactor with `-pl ... -am`.
- Independent repo/CI checkout: publish upstream/parent/BOM to the right repository.
- Version mismatch: fix GAV, profiles, dependencyManagement.
- Plugin execution/codegen: fix phase/goal/configuration.
- Maven 4: account for root discovery/project-local-repo specifics.

**Step 6 — verify from a clean environment** and run tests, not just compile.

“Could not resolve dependencies” normally precedes compilation/tests. Never debug Java source before Maven even has the JAR needed for the compile classpath.

## 27. Quick Error Table

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Root Reactor passes, standalone child fails missing API JAR | API exists only in Reactor, not installed/deployed | `-pl :app -am` or artifact repo |
| `Non-resolvable parent POM` | Wrong parent path/GAV/repo | `<parent>`, `<relativePath>`, parent availability |
| `Could not find artifact ...:pom` | Missing parent/BOM descriptor | Effective POM, BOM import, repositories |
| `Could not find artifact ...:jar` | Dependency absent from repo or GAV mismatch | GAV, reactor module list, `-am` |
| Root `package` passes yet child fails | `package` doesn't install to local repo (Maven 3) | `install` vs. `package` |
| Laptop child passes yet CI fails | Local repo holds stale artifact from prior `install` | Isolated local repo, provenance |
| `-pl :app` fails, `-pl :app -am` passes | Upstream modules omitted from selection | Use `-am` from root |
| `-amd` fails to fix app missing API | `-amd` selects downstream modules | Distinguish from `-am` |
| `-rf :app` after failure fails to resolve API | Resume skips earlier prereqs | Re-select root + upstream |
| Package import missing despite API folder | App POM lacks `<dependency>` | Dependencies vs. modules |
| Plugin not found | Internal plugin exists only in Reactor or unpublished | Plugin artifacts, plugin repo |
| `cannot find symbol` generated class | `generate-sources` plugin skipped/profile mismatch | Lifecycle, executions, generated-sources |
| JUnit `test-jar` missing | Classifier/phase/attachment mismatch | `type=test-jar`, producer package |
| `UnsupportedClassVersionError` | Runtime JDK older than classfile | `mvn -version`, compiler release, `javap` |
| HTTP 401/403 repo | Credentials/repository permissions | Server id/settings/secret scopes |
| `-o` build fails | Offline repo lacks artifact/plugin | Offline mode vs. actual repo |
| `-U` still fails | Artifact genuinely does not exist | Publish GAV or reactor build |
| Maven 4 child differs from Maven 3 | Root discovery/project-local-repo | Maven 4 docs and root marker |
| `-fn` false green CI | Fail-never drops failure exit code | Never use on protected checks |
| Root POM `packaging=jar` with modules fails | Wrong aggregator packaging | Set aggregator to `pom` |
| Reactor cycle detected | Circular dependency graph | Break module cycle architecturally; `-am` won't fix |
| `Could not find artifact` different version | POM dependency version mismatches module | Compare exact GAV/effective model |
| POM only has `dependencyManagement` | No actual dependency edge created | Add `<dependency>` in consumer |

## 28. Watch Out for Non-Equivalent Commands Across Phases/Plugins

To compare root vs. child fairly, both invocations must:
- Use the same Maven major/version, Java/JDK, profiles, and properties.
- Both run `clean verify` or at least the same target lifecycle phase.
- Not pass `-DskipTests` on one side while running tests on the other.
- Use the same repositories/mirrors/credentials/flags.
- Record working directory and selected modules.
- Inspect modules listed in the reactor summary.
- Check whether the local repository held each artifact beforehand.

`mvn -f root/pom.xml package` and `mvn -f app/pom.xml test` are not equivalent tests; target phases differ. If root activates a profile generating sources while child does not, the root cause is **profile activation**, not Reactor artifact availability.

### 28.1. Environment-dependent profiles

A POM may activate profiles based on JDK, OS, property, or file presence. When running root vs. child from different working directories, file-based activations or relative paths can trigger different profiles, altering plugin configuration.

Check:

~~~bash
mvn -B -ntp help:active-profiles
mvn -B -ntp -f catalog-app/pom.xml help:active-profiles
~~~

Do not look solely at identical Java source while ignoring differences in effective models/profiles.

### 28.2. Maven Wrapper and version drift

If root CI uses `./mvnw` on Maven 3 while your local child test invokes system `mvn` on Maven 4, you are comparing two different engines. Pin the Maven distribution and print `mvn -version` in each environment. Artifacts cached in a Maven 4 project-local repo can mislead Maven 3 conclusions if unchecked.

## 29. Choose the Fix Based on Your Workflow Goal

| Goal | Suitable solution | Why |
| --- | --- | --- |
| Quickly build app inside monorepo | Root `-pl :catalog-app -am verify` | Builds needed upstreams inside the Reactor |
| Build entire source tree | Root `mvn clean verify` | Full Reactor verification |
| Make API independent, app in another repo | Publish API JAR + POM and needed parent/BOMs | Consumer resolves reproducibly from repository |
| Debug version mismatch | Compare exact GAV, effective POM, profiles | Reactor never maps mismatched versions |
| Standalone child fails on parent | Fix `relativePath` or publish parent POM | Parent model resolution is a separate issue |
| Build on clean agent | Use Reactor or approved repository | No reliance on laptop local installs |
| Test one class in a module | Reactor `-pl :catalog-app -am -Dtest=...` per upstream test policy | Avoid silently skipping needed upstreams/tests |
| Resume after Reactor error | Review `-rf` combined with selection/upstreams | Resume is not a build-from-scratch |
| Upgrade Maven 3 to 4 | Check root marker/project-local-repo semantics | Child invocations behave differently |
| Speed up CI | `-pl -am` + measured cache policy | Never fix dependency bugs with `-DskipTests` |

**No single flag cures all failure modes.** Identify whether the missing artifact is a parent, sibling JAR, BOM, plugin, or classified attachment first; then apply the Reactor or repository model fitting how your team ships code.

## 30. Self-Check Questions

**Q1.** Does a passing root Reactor `mvn verify` guarantee every child builds cleanly standalone?

**Answer:** No. The Reactor supplies internal modules within the same invocation; standalone builds resolve dependencies/parents per their own context.

**Q2.** What does `-pl :catalog-app` do?

**Answer:** Selects `catalog-app` by artifactId; does not pull upstream dependencies automatically.

**Q3.** How do `-am` and `-amd` differ?

**Answer:** `-am` builds reactor dependencies of the selected project; `-amd` builds projects that depend on the selected project.

**Q4.** Why does Maven build API before app even when `<modules>` lists app first?

**Answer:** Reactor sorting prioritizes actual project dependencies over declaration order.

**Q5.** Does `dependencyManagement` automatically put API on app's classpath?

**Answer:** No. App must declare `<dependency>`.

**Q6.** Does `mvn package` install API into `~/.m2`?

**Answer:** Not in the default Maven 3 lifecycle. `install` places it in the local repository.

**Q7.** If standalone passes on a laptop yet fails on clean CI, what should you inspect?

**Answer:** Whether API/parent/BOM artifacts sit in the laptop's local repo from prior builds, and where CI resolves dependencies.

**Q8.** Can `-U` create an unpublished JAR?

**Answer:** No. It only affects retry/update resolution within normal rules.

**Q9.** What does `relativePath` resolve?

**Answer:** Finds the parent POM on the filesystem for inheritance; it does not produce sibling JARs.

**Q10.** If only `catalog-app` is checked out, can `-am` build API from source?

**Answer:** No. The source module must exist in the reactor; otherwise a published repository artifact is needed.

**Q11.** Does `pluginManagement` affect Reactor ordering like an active plugin dependency?

**Answer:** No. Only instantiated references affect Maven Reactor sorting.

**Q12.** How does `NoClassDefFoundError` during `java -cp` differ from `Could not find artifact`?

**Answer:** The former is a runtime classpath failure; the latter occurs during Maven artifact resolution.

**Q13.** Why might Maven 4 behave differently from Maven 3 when run from a child?

**Answer:** Maven 4 has root discovery and a project-local repository, allowing it to locate/reuse siblings beyond Maven 3 patterns.

**Q14.** Does `mvn -rf :catalog-app` always rebuild API?

**Answer:** No. Resuming can skip earlier modules; verify upstream availability and select from root appropriately.

**Q15.** Does API JAR `1.0.0` satisfy an app requesting `1.0.1`?

**Answer:** No. Version is part of the artifact coordinates.

**Q16.** If Maven logs `Non-resolvable parent POM`, should you just add the API dependency?

**Answer:** No. Resolve the parent POM first.

**Q17.** Should you fix this with `systemPath=../catalog-api/target/...`?

**Answer:** No. It couples the build to local filesystem paths and breaks reproducibility.

**Q18.** Why inspect `test-jar` classifiers?

**Answer:** Classified artifacts differ from main JARs and may only be created/attached during `package`.

**Q19.** Is `mvn -fn` suitable for required CI checks?

**Answer:** No. It can return a success exit code even when modules fail.

**Q20.** How do you verify app in a monorepo without installing API locally first?

**Answer:** From the aggregator root: `mvn -B -ntp -pl :catalog-app -am clean verify`.

## 31. Comprehensive Resolution Checklist

1. Record the two contrasting root and child commands.
2. Run `mvn -version` to distinguish Maven 3 vs. Maven 4.
3. Record Java/JDK/OS/profiles/working directory and effective CLI flags.
4. Verify the root aggregator has `packaging=pom`.
5. Verify `<modules>` lists the sibling source modules.
6. Verify exact parent, child, and dependency GAVs.
7. Never infer dependencies purely from folder names.
8. Check `<dependencies>` in the consumer, not just `dependencyManagement`.
9. Read the reactor summary to confirm built modules and order.
10. Inside a monorepo, try `-pl :catalog-app -am`.
11. Do not confuse `-am` with `-amd`.
12. Avoid `-N` when siblings are required.
13. Be careful with `-rf` resumes and missing upstreams.
14. Check parent `<relativePath>` against parent coordinates.
15. For standalone checkouts, publish the parent POM if needed.
16. For standalone dependencies, publish the API JAR/POM at the exact GAV.
17. If using a BOM, ensure the imported BOM POM resolves.
18. For internal plugins, check plugin artifacts/`pluginRepositories`.
19. Check `generate-sources` goals and active profiles.
20. Check classified `test-jar` artifacts and phase attachment.
21. Separate runtime classpath errors from Maven resolution errors.
22. Never use `systemPath` to mask missing repository artifacts.
23. Never use `-DskipTests` in place of QA.
24. Never use `-fn` on protected CI checks.
25. Use an isolated local repo to detect cache masking bugs.
26. Do not wipe the entire Maven local repository indiscriminately.
27. Use `dependency:tree` and `help:effective-pom`.
28. If `-U` does not help, check whether the artifact actually exists.
29. For Maven 4, check root discovery and the project-local repository.
30. Run Maven from the right aggregator root in CI.
31. Pin Java/Maven/plugin versions when reproducibility matters.
32. Check API classpath and run a smoke test after compilation.
33. Verify Surefire reports for both API and app (demo total: 4 tests).
34. When splitting modules into separate repos, design publication/versioning properly.
35. Confirm the final result on a clean CI agent, not just a laptop.

## Official Documentation

- [Apache Maven 3 — Guide to Working with Multiple Modules (Reactor)](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven 4 — Guide to Working with Multiple Subprojects](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html)
- [Apache Maven — Introduction to the POM (Aggregation and Inheritance)](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference (`parent.relativePath`, dependencies, dependencyManagement)](https://maven.apache.org/pom.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Reactor Build Order](https://maven.apache.org/guides/mini/guide-multiple-modules.html#the-reactor)
- [Apache Maven — Build Lifecycle: package, install, deploy](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Maven CLI Options](https://maven.apache.org/ref/current/maven-embedder/cli.html)
- [Apache Maven — Local Repository](https://maven.apache.org/repositories/local.html)
- [Apache Maven Compiler Plugin — Set --release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Apache Maven Surefire Plugin — Usage](https://maven.apache.org/surefire/maven-surefire-plugin/usage.html)
- [Apache Maven Dependency Plugin — Dependency Tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Help Plugin — Effective POM](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [JUnit Jupiter — User Guide](https://docs.junit.org/5.11.4/user-guide/)
