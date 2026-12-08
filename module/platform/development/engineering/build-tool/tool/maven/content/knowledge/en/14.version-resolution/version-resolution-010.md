# Re-Verifying Tests and Classpath After Resolving Version Conflicts in Maven

## 1. Why Is Fixing a Dependency Conflict Not the Finish Line?

In Maven, a library can enter a project via multiple dependency paths with different versions. Maven picks one version according to resolution rules (*dependency mediation*, `dependencyManagement`, direct dependencies, scopes, and other factors). Editing `pom.xml` so that a conflict no longer appears in `dependency:tree` is only **the first step**.

A version change can:

- Allow production code **to compile yet fail at runtime** because API or binary compatibility changed.
- Let unit tests pass while the deployed application loads a **different JAR** on the runtime classpath.
- Trigger `NoSuchMethodError`, `NoClassDefFoundError`, or `ClassCastException` only when a specific business branch executes.
- Alter the test classpath because test dependencies or plugins used a different version.
- Cause Module A and Module B in the same Maven Reactor to resolve **different graphs**.
- Build a new artifact while a launch script still points to an old JAR in `lib/` or an image/container.
- Work only on a developer's laptop due to stale local repository caches; a clean CI agent cannot reproduce it.

Therefore, the definition of done after resolving a conflict must cover **configuration, the dependency graph, the actual classpath, and test results**:

1. **Right selected version:** the expected artifact appears in the graph of the right module and scope.
2. **No unexplained conflict paths remain:** compare the full tree, especially omitted or managed branches.
3. **Compilation and tests actually execute:** perform a clean build and read test counts, failures, and errors.
4. **Runtime loads the right library:** inspect the JAR loaded by the classloader, not just artifact names in the POM.
5. **Deployment output matches:** inspect the JAR, `lib` directory, WAR, container, or actual launcher configuration.
6. **Reproducible results on CI:** same commit, Maven/JDK, profiles, repositories, and build command.

**Core message:** "Maven selected version X" and "the application/tests are loading version X's bytecode" are **two separate claims**, each requiring its own evidence.

## 2. Reviewing Version Selection Mechanisms to Know What to Verify

Suppose application `app` depends on module `api`, and both involve Apache Commons Lang:

```text
app
├── demo:api:1.0.0:compile
│   └── org.apache.commons:commons-lang3:3.14.0:compile
└── org.apache.commons:commons-lang3:3.12.0:compile  ← declared directly by app
```

This is a **diagram of two dependency request paths before Maven finalizes the effective graph**, not output from a specific Maven command. If app directly requests `commons-lang3:3.12.0` while api requests `3.14.0` via a transitive path, the direct path usually wins under Maven 3's **nearest definition** rule. That **does not mean 3.12.0 is compatible** with every API api was compiled against in 3.14.0.

Key mechanisms:

| Mechanism | What Does Maven Do? | What to Check After Fixing |
| --- | --- | --- |
| **Nearest definition** | Among competing versions, prefers the dependency path closer to the project; at equal depth, declaration order can decide | Does the path leading to the selected version match intent? |
| **Direct dependency** | A dependency in app's own POM normally has depth 1 | Is a direct declaration accidentally pinning an old version? |
| **`dependencyManagement`** | Can manage version/scope of matching dependencies, including effective info on transitive branches | Do child POMs inherit management? Is a direct version overriding it? |
| **`exclusions`** | Removes a transitive dependency along a specified edge | After excluding, do runtime/tests still have the classes they need? |
| **`optional=true`** | Optional dependencies do not propagate automatically to consuming projects | Have modules using the feature declared a direct dependency? |
| **Scope propagation** | Determines `compile`, `runtime`, `test`, etc. of a dependency across multiple edges | Is the JAR on the required classpath? |
| **Reactor** | Builds interdependent modules in a single Maven session | Are the right internal modules/artifacts built, or is a cached copy used? |

**Note:** the "nearest definition" rules and scope propagation rules answer different questions: **which version is chosen** and **in which scope that artifact appears**. The right version in the wrong scope can still cause compile or runtime errors.

## 3. Evidence Bundle to Capture Before and After Fixing

Save the state **before the change** and **after the change** using the same Maven/JDK and the same module set so they can be compared. Key tools:

| Evidence | Command/Inspection Method | Question Answered |
| --- | --- | --- |
| Maven/JDK versions | `mvn -version` or Maven Wrapper `./mvnw -version` | Which tools are running? |
| Effective configuration | `mvn help:effective-pom` | Which parent, dependencyManagement, plugins, and profiles apply? |
| Dependency graph | `mvn dependency:tree` | Which versions/scopes were selected? |
| Omitted branches | `dependency:tree -Dverbose` on supporting plugins | Which versions or branches were eliminated by conflict/duplicate? |
| Maven-resolved classpath | `dependency:build-classpath` or plugin output | Which JAR paths are resolved onto the expected classpath? |
| Maven tests | `mvn clean test` and `target/surefire-reports` | Did tests actually run and pass/fail? |
| Integration tests | `mvn verify` with configured Failsafe/plugins | Do integration flows pass after packaging? |
| Actually loaded JAR | `CodeSource`, class-loading logs, or launcher | Which file did the JVM actually load classes from? |
| Packaged artifact | `jar tf ...`, `target/lib`, image manifest/SBOM | Which dependencies does the deliverable contain/supply? |

Never shortcut the process to "change version → run `mvn package` → see `BUILD SUCCESS`". If Surefire was skipped or found no tests, the build can succeed without proving post-change behavior.

## 4. Reading dependency:tree for the Right Module and Plugin Version

### 4.1. Using Maven Dependency Plugin to Inspect the Graph

In a Maven project root:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

Invoking by full `groupId:artifactId:version:goal` ensures Maven Dependency Plugin `3.6.1` is used. If the POM already manages the version, you can use the short `mvn dependency:tree`.

In a multi-module Reactor, when inspecting `app` and the modules built alongside it:

```bash
mvn -pl :app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

`-pl :app` selects artifactId `app`; `-am` adds related projects per Reactor dependencies. The goal may print trees for multiple selected projects: read **app's tree section**, rather than taking scopes/versions from api's tree as evidence for app.

### 4.2. Displaying Omitted Branches

In version 3.6.1, the `verbose` parameter is documented on the goal to display nodes omitted from the rendered dependency tree:

```bash
mvn -pl :app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -Dverbose
```

Nodes may carry annotations such as `omitted for conflict with ...` or `omitted for duplicate`. **Do not assume every omitted node is an error**: some are validly omitted due to duplicates, scope, optional, exclusions, or mediation rules. Understand **why it was omitted** and **which final version was selected**.

You can filter by group and artifact after inspecting the full tree:

```bash
mvn -pl :app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -Dverbose -Dincludes=org.apache.commons:commons-lang3
```

The `includes` option only filters **the printed tree**, without adding or removing project dependencies. When debugging complex conflicts, do not rely solely on filtered output: the full tree reveals intermediate paths and other affected artifacts.

### 4.3. Saving a Safe Snapshot for Pull Requests

Maven Dependency Plugin 3.6.1 accepts `outputFile` or `outputType`, for example:

```bash
mvn -pl :app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -DoutputType=text -DoutputFile=target/dependency-tree.txt
```

In multi-module builds, a relative output file path may resolve relative to **each running project's basedir**. Identify the exact file corresponding to `app` when collecting evidence. Do not point multiple modules to **one shared absolute path** without controlling overwrites.

Note that dependency trees can expose internal artifact and repository names; review them before sharing outside the organization.

## 5. Java 17 Example: 3.12.0 ↔ 3.14.0 Conflict and Post-Fix Verification

We create a Maven repository with root, `api`, and `app`. Learning goals:

1. `api` uses Commons Lang version **3.14.0** via the parent.
2. `app` declares **Commons Lang 3.12.0 directly** to intentionally create a conflict.
3. Behavioral tests can still pass because the example calls only APIs present in both versions.
4. A **diagnostic test checking the loaded JAR version** detects 3.12.0 even though regular behavioral tests report no error.
5. We fix `app` to take the managed **3.14.0**, re-run all tests, and inspect the graph, runtime classpath, and actual loaded JAR file.

Versions in the example are chosen for concrete coordinates and clear outcomes, **not as a recommendation to always pick the newest release**. You need JDK 17+, Maven able to execute the listed plugins, and access to download artifacts from a valid repository.

### 5.1. Directory Tree

```text
version-conflict-lab/
├── pom.xml
├── api/
│   ├── pom.xml
│   └── src/main/java/demo/api/Greeter.java
└── app/
    ├── pom.xml
    ├── src/main/java/demo/app/Main.java
    └── src/test/java/demo/app/MainTest.java
```

### 5.2. Root pom.xml: Version Management and Module Aggregation

File `version-conflict-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>version-conflict-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>api</module>
        <module>app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <commons.version>3.14.0</commons.version>
        <junit.version>5.10.2</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>${commons.version}</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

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
                    <version>3.2.5</version>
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
```

The root serves two roles: parent POM for `api`/`app` and aggregator listing modules for the Maven Reactor. `dependencyManagement` sets default versions without automatically adding libraries. If a module declares a concrete version directly in `<dependencies>`, that version can override the managed default — which is the scenario we create in `app`.

### 5.3. Module api: Using Commons Lang 3.14.0

File `version-conflict-lab/api/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>demo</groupId>
        <artifactId>version-conflict-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>api</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
    </dependencies>
</project>
```

`api` does not declare a separate version for Commons Lang, so it inherits `3.14.0` from the parent. File `version-conflict-lab/api/src/main/java/demo/api/Greeter.java`:

```java
package demo.api;

import org.apache.commons.lang3.StringUtils;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        if (StringUtils.isBlank(name)) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        return "Hello, " + StringUtils.capitalize(name.trim()) + "!";
    }
}
```

The class uses `StringUtils.isBlank` and `StringUtils.capitalize`; these APIs exist in both 3.12.0 and 3.14.0. This is deliberate to emphasize: **passing a few functional tests does not prove the right artifact version is loaded**.

### 5.4. Module app — Pre-Fix State, Intentionally Conflicting

File `version-conflict-lab/app/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>demo</groupId>
        <artifactId>version-conflict-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>app</artifactId>

    <dependencies>
        <dependency>
            <groupId>demo</groupId>
            <artifactId>api</artifactId>
            <version>${project.version}</version>
        </dependency>

        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.12.0</version>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.6.1</version>
                <executions>
                    <execution>
                        <id>copy-runtime-dependencies</id>
                        <phase>prepare-package</phase>
                        <goals>
                            <goal>copy-dependencies</goal>
                        </goals>
                        <configuration>
                            <includeScope>runtime</includeScope>
                            <outputDirectory>${project.build.directory}/lib</outputDirectory>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

Four key points:

- App depends **directly** on `demo:api:1.0.0`.
- App also depends **directly** on Commons Lang `3.12.0`. This direct path can be chosen by Maven over the transitive `3.14.0` request from api. The parent manages 3.14.0, yet a version explicitly written on app's direct dependency still applies.
- JUnit Jupiter is declared with `scope=test` and inherits version 5.10.2 from the parent.
- The Dependency Plugin is configured so that **after tests pass**, in the `prepare-package` phase it copies required runtime and compile dependencies into `app/target/lib`. In `copy-dependencies`, `includeScope=runtime` **includes compile and runtime dependencies**, excluding test-only JUnit. This is a convenience for the classpath demo, **not building a fat JAR**.

### 5.5. Main.java Using Both api and Commons Lang

File `version-conflict-lab/app/src/main/java/demo/app/Main.java`:

```java
package demo.app;

import demo.api.Greeter;
import org.apache.commons.lang3.StringUtils;

import java.net.URISyntaxException;
import java.nio.file.Path;
import java.security.CodeSource;

public final class Main {
    private Main() {
    }

    public static String render(String input) {
        return Greeter.greet(StringUtils.trimToEmpty(input));
    }

    public static void main(String[] args) throws URISyntaxException {
        if (args.length == 1 && "--origin".equals(args[0])) {
            CodeSource origin =
                    StringUtils.class.getProtectionDomain().getCodeSource();
            if (origin == null || origin.getLocation() == null) {
                throw new IllegalStateException("Commons Lang CodeSource unavailable");
            }
            System.out.println(
                    Path.of(origin.getLocation().toURI()).getFileName());
            return;
        }
        System.out.println(render(" maven "));
    }
}
```

`Main.render` genuinely uses Commons Lang, so **app should declare a direct dependency on Commons Lang**. The `--origin` option is a diagnostic aid: instead of blindly trusting Maven picked the right version, Java reads the `CodeSource` of the `StringUtils` class **already loaded by the classloader** and prints its filename.

For a simple program running from original JARs in a local repository or `target/lib`, the filename reflects the exact version. **However, do not turn filename assertions like this into a universal production check**: shaded JARs, container classloaders, Java module layers, or repackaging can alter filenames or yield no CodeSource.

### 5.6. JUnit 5: Testing Behavior and the Actual Loaded JAR

File `version-conflict-lab/app/src/test/java/demo/app/MainTest.java`:

```java
package demo.app;

import org.apache.commons.lang3.StringUtils;
import org.junit.jupiter.api.Test;

import java.net.URISyntaxException;
import java.nio.file.Path;
import java.security.CodeSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MainTest {

    @Test
    void rendersValidInput() {
        assertEquals("Hello, Maven!", Main.render(" maven "));
    }

    @Test
    void rejectsBlankInput() {
        assertThrows(IllegalArgumentException.class,
                     () -> Main.render("   "));
    }

    @Test
    void loadsApprovedCommonsLangArtifact() throws URISyntaxException {
        CodeSource origin =
                StringUtils.class.getProtectionDomain().getCodeSource();
        assertNotNull(origin, "Commons Lang has no CodeSource");
        assertNotNull(origin.getLocation(), "Commons Lang has no origin URL");

        String actualJar =
                Path.of(origin.getLocation().toURI()).getFileName().toString();

        assertEquals("commons-lang3-3.14.0.jar", actualJar,
                     "Loaded Commons Lang from " + origin.getLocation());
    }
}
```

Distinguish the three tests' purposes:

1. `rendersValidInput` tests normal business behavior.
2. `rejectsBlankInput` tests the error path and exception.
3. `loadsApprovedCommonsLangArtifact` is an **intentional diagnostic test for this example**; it checks the name of the Commons Lang JAR loaded when Surefire runs. If app currently loads `commons-lang3-3.12.0.jar`, the third test fails even though both functional tests pass.

In production systems, do not unconditionally keep an assertion coupled to JAR filenames like this: adapt to your actual packaging, or enforce versions via **dependency policy + artifact/SBOM reports + appropriate class-loading checks**. The goal of this test is illustrating the difference between "business tests pass" and "the right artifact was loaded".

## 6. Pre-Fix Practice: Proving the Problem Instead of Guessing

From `version-conflict-lab/`, run:

```bash
mvn -version
mvn -pl :app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -Dverbose
```

If the POMs were created as above, `app` directly requests Commons Lang **3.12.0**, while `api` requests **3.14.0**. Looking at app's section of the tree, inspect the direct and transitive paths; one branch may appear omitted for conflict. Do not copy a fake log snippet as expected stdout because node ordering, verbosity, and Reactor logs can vary by environment.

Next:

```bash
mvn -B -pl :app -am clean test
```

Expected behavior in a typical Maven/Surefire environment before fixing:

- `api` compiles against Commons Lang 3.14.0.
- `app` compiles against Commons Lang 3.12.0; both APIs used in the example exist.
- The two behavioral tests can **PASS**.
- The intentional `loadsApprovedCommonsLangArtifact` test will **FAIL** if the class was loaded from `commons-lang3-3.12.0.jar`, because the assertion expects 3.14.0.
- Maven reports `BUILD FAILURE` because of this assertion; this is the **expected pre-fix outcome**, not an error in the lab.

Check the reports in:

```text
app/target/surefire-reports/
```

Read `MainTest`'s summary to confirm which test failed and **the exact JAR filename observed**. If a custom classloader or cache makes the result differ, do not force conclusions from the example's JAR name: open the dependency tree and check actual class loading.

## 7. Proper Fix: Removing the Stale Pin on the Direct Dependency

In `app/pom.xml`, **remove only the `<version>3.12.0</version>` line** from the Commons Lang dependency:

**Before:**

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.12.0</version>
</dependency>
```

**After:**

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
</dependency>
```

Now the parent's `dependencyManagement` sets `commons.version=3.14.0` for this dependency. `app` retains its **direct dependency** because `Main.java` calls `StringUtils`. Do not delete the entire dependency just because `api` also uses Commons Lang; doing so makes `app` rely on a transitive path to compile an API that `app` itself directly imports.

In real projects, pick the remediation version after evaluating **Java requirements, API/ABI compatibility, behavioral changes, security, licenses, and other libraries' requirements**. Never assume picking the highest version number is sufficient.

### 7.1. Why Not Fix by Adding an Arbitrary Exclusion?

If you add an exclusion for Commons Lang on `demo:api` while app still uses 3.12.0, Maven may stop showing a conflict path from api, yet **you have no proof api is compatible with 3.12.0**. Making the tree "look cleaner" with exclusions does not mean compatibility is solved.

If 3.14.0 were genuinely incompatible with some library, you would need an architectural/version decision and post-change testing, rather than hiding dependency paths so the tree shows no conflicts.

## 8. Post-Fix Verification: An Ordered Verification Sequence

### 8.1. Clean Build Through verify

From the project root:

```bash
mvn -B clean verify
```

For the fixed example, expectations are:

- `api` builds before `app` per Reactor dependencies.
- `Main` and `Greeter` compile targeting Java release 17.
- Surefire in `app` runs **3 tests, 0 failures, 0 errors** in a normal example environment.
- Dependency Plugin in `app` executes `copy-dependencies` at `prepare-package`, placing runtime dependencies into `app/target/lib`.
- App is packaged as `app/target/app-1.0.0.jar`. API is packaged as `api/target/api-1.0.0.jar`.

These are **expectations based on the configuration**; inspect the actual logs and reports on your machine. If your environment has profiles/flags skipping tests, `BUILD SUCCESS` does not prove 3 tests ran.

Outputs to verify:

```text
api/target/api-1.0.0.jar
app/target/app-1.0.0.jar
app/target/surefire-reports/...
app/target/lib/api-1.0.0.jar
app/target/lib/commons-lang3-3.14.0.jar
```

In this example, `clean` before copying is especially important: if `target/lib` contains both 3.12.0 and 3.14.0 JARs from two runs, a Java wildcard classpath can load an unexpected version. **Do not check only that the new file is present; check that the old copy is gone from the runtime library set.**

### 8.2. Inspect the Dependency Graph After Fixing

```bash
mvn -pl :app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -Dverbose
```

From `app`'s perspective, the selected Commons Lang must be **3.14.0** in the appropriate scope. Version 3.12.0 is no longer requested directly by the fixed POM. A 3.14.0 branch may be marked duplicate, which is not inherently an error.

Run the filtered version to focus:

```bash
mvn -pl :app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -Dincludes=org.apache.commons:commons-lang3
```

**Verify in both api and app**: scopes/versions in api's tree can differ from app's tree in large systems. With this aligned two-module demo, both are expected to receive Commons Lang 3.14.0.

### 8.3. Inspect Real Test Reports

Do not just look at `BUILD SUCCESS`. Inside `app/target/surefire-reports`, open the JUnit report for `demo.app.MainTest`:

- Did `rendersValidInput` run and pass?
- Did `rejectsBlankInput` run and pass?
- Did `loadsApprovedCommonsLangArtifact` run and pass?
- Is the total **3 tests** (for the example) with 0 skipped/errors/failures?
- Were any profiles or `-DskipTests` / `-Dmaven.test.skip=true` flags accidentally active?

In a real project, re-run **all relevant test suites**, not only newly added tests, to catch regressions across modules sharing the library.

## 9. Runtime Classpath: Proving the JVM Loads the Right JAR

### 9.1. Running the Program with Copied Runtime Dependencies

The `copy-dependencies` goal in `app` prepared `app/target/lib`. From the example root:

**Linux/macOS:**

```bash
java -cp "app/target/classes:app/target/lib/*" demo.app.Main
```

**Windows PowerShell:**

```powershell
java -cp "app\target\classes;app\target\lib\*" demo.app.Main
```

After fixing and building cleanly, stdout of the Java run is:

```text
Hello, Maven!
```

`:` separates classpath entries on Unix/Linux/macOS; Windows uses `;`. `lib/*` is the Java launcher wildcard loading JARs directly inside `lib`, not a copy command.

**This checks behavior in a separate JVM runtime**, not the JVM running Maven Surefire. A passing Surefire test does not guarantee the JVM launched by deployment scripts loads the exact same libraries.

### 9.2. Printing the JAR Name of the Actually Loaded Class

Using the `--origin` option coded in `Main.java`, run:

Linux/macOS:

```bash
java -cp "app/target/classes:app/target/lib/*" demo.app.Main --origin
```

Windows PowerShell:

```powershell
java -cp "app\target\classes;app\target\lib\*" demo.app.Main --origin
```

In the post-fix example (with the original JAR layout), stdout is:

```text
commons-lang3-3.14.0.jar
```

This command inspects `StringUtils.class.getProtectionDomain().getCodeSource()` of the **class actually loaded by the JVM**. It is closer to runtime truth than reading the POM alone, though note its limits: filenames can differ with shade/uber JARs, Java agents, custom classloaders, or containers. The valid conclusion in the demo is that `StringUtils` came from the displayed JAR on that Java command's classpath.

To view Java 17 class-loading logs instead of adding diagnostic code:

```bash
java -Xlog:class+load=info -cp "app/target/classes:app/target/lib/*" demo.app.Main
```

This prints **many lines**. In the logs, find `org.apache.commons.lang3.StringUtils` and its load source; do not assert against a fixed log line since format and order vary by JVM/launcher. Run this only in controlled environments, and do not publish debug logs containing internal paths without review.

### 9.3. Verify No Two Conflicting JARs Remain on the Runtime Path

In the demo's `target/lib`, normally **only one version of Commons Lang is selected**. If both exist:

```text
app/target/lib/commons-lang3-3.12.0.jar
app/target/lib/commons-lang3-3.14.0.jar
```

then stop before concluding the classpath is healthy. One JAR may be stale output from an earlier build or added by another script. Java wildcards are not Maven version-priority rules, and JAR ordering in wildcard classpaths must not be relied on to resolve conflicts.

Clean `target` and repackage via the official workflow; inspect copy sources and runtime scripts. In real applications, also check libraries supplied by **application servers, Docker images, or plugin frameworks**, as they can place another JAR into a parent classloader.

### 9.4. Be Careful with Plain JARs vs. Executable JARs

Command:

```bash
jar tf app/target/app-1.0.0.jar
```

lists entries inside the app JAR. With this POM, `app` is a **plain JAR** and does not embed classes from `api`/Commons Lang; the plugin copied dependencies into `target/lib` so `java -cp` can be used. Neither is `Main-Class` configured in the manifest, so `java -jar app/target/app-1.0.0.jar` is not the right command to run this demo.

With Shade Plugin, Spring Boot repackaging, WARs, or containers, inspect the output **after the corresponding packaging step**, rather than drawing conclusions from `target/classes` alone.

## 10. Verifying How Compile, Runtime, and Test Classpaths Differ

A dependency's scope determines whether it appears on **compile**, **runtime**, and **test** classpaths. General table for normal dependencies:

| Effective Scope | Main Compile | Production Runtime | Test |
| --- | --- | --- | --- |
| `compile` | Yes | Yes | Yes |
| `provided` | Yes | No (usually supplied by container) | Yes |
| `runtime` | No | Yes | Yes |
| `test` | No | No | Yes |

What to check after resolving a conflict:

- **Compile classpath:** does main code still compile after the new version/scope change? Are you importing an API that a runtime-only dependency does not supply to the compiler?
- **Test classpath:** are JUnit/Mockito/test helpers and their transitive branches at the right versions? Are tests loading a different version of a library than the application?
- **Runtime classpath:** does the product launched via the real launcher have all needed JARs and only the right versions of critical classes?
- **Plugin classpath:** Maven plugins run in separate classloaders/configurations; plugin dependencies do not become application dependencies.

Per Maven Surefire documentation, the test classpath typically contains **`target/test-classes`, `target/classes`, project dependencies in applicable scopes, and valid additional elements**. Passing tests might rely on a test-only dependency providing a class absent in production runtime. Always add runtime checks if the conflict affects deployed execution paths.

### 10.1. Exporting Dependency Classpaths with the Plugin

Maven Dependency Plugin 3.6.1 has `dependency:build-classpath`, supporting `includeScope` and `mdep.outputFile`. Because this goal resolves artifact paths from the local repository, in a multi-module example first **install the relevant artifacts into the test environment's local repository**:

```bash
mvn -B clean install
```

After all tests pass, from the root, target `app`'s POM to output the runtime dependency path:

```bash
mvn -B -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.6.1:build-classpath -DincludeScope=runtime -Dmdep.outputFile=target/runtime.classpath
```

In this goal, `includeScope=runtime` means **collect compile and runtime dependencies**, not solely dependencies declared literally `<scope>runtime</scope>`. The output file lands at `app/target/runtime.classpath` as relative paths resolve from app's basedir. It contains local JAR paths; if using `-f` in another environment or custom project layout, verify the actual file path in the logs.

To inspect the compile classpath:

```bash
mvn -B -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.6.1:build-classpath -DincludeScope=compile -Dmdep.outputFile=target/compile.classpath
```

In Dependency Plugin 3.6.1, `includeScope=compile` filters for compile, provided, and system where appropriate. Do not mistake it for "only dependencies declared `compile`".

For tests:

```bash
mvn -B -f app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.6.1:build-classpath -DincludeScope=test -Dmdep.outputFile=target/test.classpath
```

`includeScope=test` includes dependencies across scopes serving tests. **Files generated by `build-classpath` list only dependency JARs**; they do not automatically include output directories like `target/classes`, `target/test-classes`, or special classloaders used by Surefire/app servers. Therefore, do not equate them directly with every exact runtime launch command.

### 10.2. Why Can Tests and the Application Load Two Different Versions?

For instance, a test plugin has `additionalClasspathElements` or a test runner puts a different JAR on the test classpath, while deployment scripts load libraries from a container/image. Or a `test`-scoped dependency gives tests a JAR that runtime lacks.

To verify:

1. Inspect graphs/scopes of `app` and related modules.
2. Inspect Surefire configuration, forking/class loading, and actual test reports.
3. Run the program through **the product's real execution path**.
4. When needed, log `CodeSource` of conflicting classes and compare artifacts/manifests/SBOMs against the release.

Do not tweak `surefire.additionalClasspathElements` or classloader flags just to "force tests to pass" when the issue is an unmanaged dependency version/scope.

## 11. Regression Testing: What to Test After Resolving a Conflict?

A sound strategy covers multiple verification layers:

| Test Group | Purpose | Examples |
| --- | --- | --- |
| **Clean compile** | Catch missing APIs/classes at compile time | `mvn clean compile` |
| **Unit tests** | Verify module-level logic and exceptions | JUnit tests for `Greeter`/`Main` |
| **Classpath origin check** | Verify which JAR/class version was loaded in the test environment | `CodeSource` of `StringUtils` |
| **Integration tests** | Catch failures across collaborating modules/services/systems | HTTP clients, database drivers, serialization |
| **Runtime smoke test** | Run packaged artifact/launcher close to production | `java -cp`, container, application server |
| **Contract/API compatibility** | Detect changes to types, methods, reflection, SPI | Tests calling APIs prone to breaking on upgrades |
| **Security/license checks** | Validate policy on new library versions | SBOM, vulnerability scanner, license policy |
| **Reproducibility/CI** | Catch reliance on local caches/profiles/JDK quirks | Clean checkout, build on standard CI agent |

In real projects, not every case needs every single tool, yet **verification effort must match change risk**. For instance, bumping a major version of Jackson, Hibernate, or a database driver requires checking serialization, mappings, database interactions, or cross-module behavior; testing only getters/setters will miss major defects.

### 11.1. Surefire and Failsafe Do Not Replace Each Other

In typical Java projects, **Surefire** runs unit tests in the `test` phase, whereas **Failsafe** is usually configured to run integration tests in `integration-test` and check results in `verify`. If a POM binds neither Failsafe nor another integration tool, `mvn verify` **does not automatically run integration tests**.

After resolving a conflict affecting a service, run at least one smoke/integration test against the actual packaged/deployed classpath if the project workflow permits. Never rely solely on unit tests backed by broader test-scoped dependencies than runtime.

### 11.2. Test Error Paths, Not Just Happy Paths

A binary incompatibility may surface only when an API is called on a rare branch, when an SPI provider is chosen, or when a class is loaded via reflection. Depending on the library, add tests covering:

- Happy paths as well as null/boundary inputs.
- Exceptions and class/method resolution paths.
- Serialization/deserialization if the library processes data.
- SPI/ServiceLoader, JDBC drivers, or plugin classloaders if used.
- Concurrency/transactions/timezones if the library change affects them.

These tests do not appear in our minimal Commons Lang demo, yet they are central when fixing dependency conflicts in production systems.

## 12. Dependency Convergence and Automated Guardrails in CI

If a project frequently suffers from conflicts, you can add the Maven Enforcer Plugin as a guardrail. Example **plugin snippet to place inside `<build><plugins>` of the target POM**:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.4.1</version>
    <executions>
        <execution>
            <id>enforce-dependency-convergence</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <dependencyConvergence/>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
```

The `dependencyConvergence` rule can fail the build whenever paths in the tree request different versions of the same artifact. It uncovers conflicts otherwise masked by nearest definition.

**Understand the distinctions:**

- `dependencyConvergence` checks **consistency of requested versions across relevant paths**, per the rule's scope/exclusion settings. It can be stricter than what Maven requires to build successfully.
- `requireUpperBoundDeps` is a different rule: checking whether the selected version is lower than a version requested on another path, per the rule's semantics. It **does not replace compatibility tests**.
- Neither rule proves "every library at the same version is safe". API behavior can still change even after the graph converges.
- Some projects have valid exceptions by scope, BOM, or library ecosystem; if an exception is needed, document the reason, dependency path, and remediation plan.

In the demo, add this rule only **after observing the pre-fix diagnostic test** if you want to experience both detection mechanisms. Enabling Enforcer from the start causes `validate` to fail before Surefire runs any tests; that is the expected behavior of an early gate, not a Maven bug.

## 13. Reasons Why "Fixed Conflict and Green Build" Still Is Not Healthy

| Symptom | Cause to Investigate | How to Verify |
| --- | --- | --- |
| Tree shows new version, yet `NoSuchMethodError` at runtime | Runtime loads old JAR from lib/container; binary incompatibility | `CodeSource`, runtime launcher, class-loading logs |
| Tests pass, yet app cannot find class | Test classpath has a test-only library missing at runtime | Scopes, Surefire config, runtime smoke test |
| Both JAR versions exist in `target/lib` | Stale output or copy task did not delete old version | `mvn clean verify` and inspect `lib` folder post-build |
| CI fails while laptop passes | Different cache, profiles/settings/mirrors, or JDK | Maven/JDK versions, effective POM, clean agent |
| One module passes, another fails | Edited `dependencyManagement` in only one POM/module | Tree per module, effective POM per module |
| `mvn package -DskipTests` is green | Tests were not executed | Read Surefire reports, re-run without skipping |
| `dependency:tree` shows one version, yet enforcer fails | Requested versions across branches do not converge, even though mediation chose one | `-Dverbose` and exact Enforcer rule output |
| API-related `ClassCastException` | Same class name loaded by multiple classloaders or changed API type | Classloader identity, CodeSource, plugin/container realms |
| `ServiceConfigurationError` or SPI misses provider | Resource/provider JAR missing in runtime package | `META-INF/services`, runtime JARs, and integration tests |
| `java -jar` fails while `mvn test` passes | Missing manifest, missing dependency JARs, or different launcher | `jar tf`, manifest, packaging/plugins, and deployment command |
| Root tree differs from app tree | Root/aggregator project has its own POM and dependencies | Target the exact module with `-pl`/`-f` |
| Conflict "fixed" via exclusion, yet runtime fails | Excluded a library still needed by a feature | Run business tests, inspect dependency graph and classpath |
| New version requires higher JDK | Bytecode or API requires a different runtime JDK | `mvn -version`, compiler release, and actual runtime |
| Maven plugin fails after upgrading dependency | Confused project dependency with plugin dependency | POM `build/plugins`, plugin realms, plugin versions |

Not every error originates from Maven mediation. Some stem from source code itself, container classloaders, package layouts, reflection, or packaging. Use **observed evidence** to classify the root cause before making further edits.

## 14. Workflow for Pull Requests and CI Pipelines

A version change can be reviewed and verified in this sequence:

1. **Document the cause:** which artifact conflicted, which paths requested which versions, which version was being chosen, and the risk of leaving it unchanged.
2. **Choose the remediation strategy:** direct dependency at right version, parent/BOM `dependencyManagement`, upgrading related libraries, or justified exclusions; explain why.
3. **Keep the POM diff minimal:** avoid changing too many unrelated library groups at once without reason; make regressions easy to isolate.
4. **Compare before/after trees:** use the same Dependency Plugin version, on the right module, checking `verbose` and scope.
5. **Clean build + unit tests:** `mvn -B clean verify`; confirm actual test, failure, and skipped counts.
6. **Verify runtime classpath:** runtime JARs/packaged outputs, no stale copies in launcher, class origin for conflict-prone APIs.
7. **Run integration/smoke tests:** in an environment close to production, especially for APIs involving serialization, SPI, or drivers.
8. **Cross-check Maven/JDK/settings and caches:** reproduce on a clean CI agent, without relying on personal local caches.
9. **Attach review evidence:** scope of change, approved version, sanitized dependency tree, test summary, and artifact/`CodeSource` evidence where relevant.
10. **Enforce preventive policies:** centralized version management, Enforcer/baseline dependency checks, and post-release update tracking.

A simple pipeline can use the Maven Wrapper if configured securely in the project:

```bash
./mvnw -B -ntp clean verify
```

`-ntp` suppresses download progress output on supporting Maven versions; `-B` enables batch mode. **This command runs only the goals configured in the POM.** If the project has separate integration tests, container smoke tests, or SBOM scans, add corresponding stages/goals; never claim unexecuted steps passed.

For critical builds, never accept "PASS with `-DskipTests`" as proof of regression testing. Skipping may be used in a deliberate temporary stage only if another stage **actually executes the tests** before approving the change.

## 15. Checklist to Close Out a Resolved Conflict

Before closing the issue, answer with evidence:

- [ ] Identified the exact **`groupId:artifactId`, version, type/classifier, and scope** of the dependency to fix?
- [ ] Understood which **direct and transitive paths** caused Maven to pick the old version?
- [ ] Post-fix, does `dependency:tree` on **the right module** show the expected version?
- [ ] Are nodes omitted in `-Dverbose` understood and not hiding an unhandled critical path?
- [ ] Is `dependencyManagement`/BOM applied consistently, with no unintended module-level version overrides?
- [ ] Does a clean build succeed with the right JDK/Maven and **without skipping required tests**?
- [ ] Do test reports prove **tests actually ran**, beyond just a `BUILD SUCCESS` log?
- [ ] Do functional, error-path, and integration tests touching the updated library pass?
- [ ] Does the runtime launcher or deployed artifact actually load **the expected JAR/class version**?
- [ ] Are no stale JAR copies sitting alongside in `lib`, container images, or classloader-visible paths?
- [ ] Were plugin versions, profiles, and caches compared between local and CI if outcomes differed?
- [ ] Is evidence recorded in the PR/ticket along with rules preventing the conflict from recurring?

**Conclusion:** Maven is a tool for selecting versions and assembling classpaths; it cannot prove that every program using those libraries is behaviorally compatible. After resolving a conflict, verify **the resolved dependency graph**, **test classpath**, **runtime classpath**, **actual loaded JARs**, and **regression test results** together. Only when all of these layers of evidence align is the change ready for CI and release.

### Official Documentation for Reference

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Working with Multiple Modules / Reactor](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Maven Dependency Plugin 3.6.1 — dependency:tree](https://maven.apache.org/plugins-archives/maven-dependency-plugin-3.6.1/tree-mojo.html)
- [Maven Dependency Plugin 3.6.1 — dependency:build-classpath](https://maven.apache.org/plugins-archives/maven-dependency-plugin-3.6.1/build-classpath-mojo.html)
- [Maven Dependency Plugin 3.6.1 — dependency:copy-dependencies](https://maven.apache.org/plugins-archives/maven-dependency-plugin-3.6.1/copy-dependencies-mojo.html)
- [Maven Surefire Plugin — Configuring the Classpath](https://maven.apache.org/surefire/maven-surefire-plugin/examples/configuring-classpath.html)
- [Maven Surefire Plugin — Class Loading and Forking](https://maven.apache.org/surefire/maven-surefire-plugin/examples/class-loading.html)
- [Maven Enforcer Rules — dependencyConvergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html)
