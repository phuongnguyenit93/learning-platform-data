# Distinguishing IDE-Specific Builds from Actual Maven Builds

## 1. "Build Succeeded" According to Which Standard?

In a Java project with a `pom.xml`, developers often open the code in IntelliJ IDEA, Eclipse, or VS Code, click **Build Project**, **Run**, or **Debug**, and conclude: "The project builds." However, the IDE may be using its own compiler and project model, **not** executing the Maven lifecycle per the POM.

A Maven project can be built and run in several ways:

- **IDE native build:** compiles sources using the IDE's own classpath/caches, usually with incremental compilation.
- **IDE Run/Debug:** runs `main()` or a JUnit method directly via an IDE run configuration.
- **IDE Maven invocation:** the Maven tool window/extension invokes a selected phase or plugin goal.
- **Maven CLI:** `mvn` or `mvnw` executes specific phases/goals.
- **CI Maven build:** Maven runs from a Git checkout with pipeline-controlled toolchain, profile, settings, and quality gates.

**An IDE native builder is useful and not inherently wrong.** It offers fast feedback, code navigation, hot reload, and a debugger. However, "compiles cleanly" is different from "packages properly," "unit tests pass," "integration tests pass," or "the artifact runs in the target runtime."

This lesson belongs to the **IDE and CI** group. The goal is to know **how to determine which build actually executed**, rather than merely looking for a button to turn a red build green.

### Questions to Answer Before Drawing Conclusions

1. What was the actual command: `Build Project`, `Run main`, `mvn compile`, `mvn package`, or `mvn clean verify`?
2. Did the runtime actually invoke Maven? If so, which Maven version, Runner JDK, and goals?
3. Did dependencies come from the POM/effective POM or from IDE-only libraries?
4. Were resource filtering, generated sources, plugin executions, and profiles applied?
5. Which tests actually ran; are there Surefire/Failsafe reports and actual test counts?
6. Is the JAR/WAR properly packaged with the right manifest/resources, and has the final artifact been smoke-tested?
7. Does CI use the same Git SHA, Maven/JDK/profiles, and settings as local?

## 2. Comparison of Six Actions Often Loosely Called a "Build"

| Action | Typical mechanism | What it proves | What it does NOT prove |
| --- | --- | --- | --- |
| **IDE Build Project** | IntelliJ native builder / Eclipse JDT / Java language server | Sources compile under IDE model | Full Maven plugins/lifecycle |
| **IDE Run Main** | IDE builds needed classes and launches JVM | A main class runs on the IDE classpath | Packaged JAR runs standalone |
| **IDE Run JUnit** | JUnit runner on IDE classpath | Selected method/class/suite passes | All Maven integration/quality gates |
| **Maven goal in IDE** | IDE invokes Maven runtime for chosen goal | That goal/phase ran | Not guaranteed same JDK/settings/flags as CI |
| **`mvn clean verify`** | Maven CLI runs `clean` and default lifecycle to `verify` | Goals bound per POM executed | Does not automatically deploy or run unbound checks |
| **CI `./mvnw clean verify`** | Maven Wrapper in pipeline | Build passes per job definition | Not equivalent to local if environments differ |

**Merely seeing a `target/` directory, a Maven icon, or a "Build Successful" message does not tell you which tool actually created the files.**

A project can use the IDE to import Maven dependencies while still compiling with a separate Java compiler. Successfully importing a Maven project **does not force every IDE action to invoke Maven**.

## 3. The Maven Lifecycle Has Many Phases; IDE Compilers Usually Cover Only Part

Simplified default lifecycle:

~~~text
validate
  |
generate-sources / process-resources
  |
compile / test-compile
  |
test                        Surefire if bound
  |
package                     JAR / WAR / ...
  |
pre-integration-test
  |
integration-test             Failsafe if configured
  |
post-integration-test
  |
verify                      Failsafe verify / quality checks
  |
install                     local Maven repository
  |
deploy                      remote deployment repository
~~~

Other phases exist; this diagram shows the main sequence. `clean` is a **separate lifecycle** and does not run automatically when you invoke `verify`; `site` is also a separate lifecycle.

| Maven command | Runs up to | What is missing |
| --- | --- | --- |
| `mvn compile` | `compile` | Has not run tests or packaging |
| `mvn test` | `test` | Has not built the JAR and usually has not run Failsafe |
| `mvn package` | `package` | Has not evaluated integration tests at `verify` |
| `mvn verify` | `verify` | Does not automatically install or deploy |
| `mvn clean verify` | Clean, then default lifecycle to `verify` | Does not upload remotely or generate site automatically |
| `mvn install` | Up to `install` | Writes to local `.m2`; does not mean remote publish |
| `mvn deploy` | Up to `deploy` | May write remotely; use only with release authorization |

**Maven `verify` only runs checks that are configured/bound.** For example, if a project contains `*IT.java` without binding the Maven Failsafe Plugin, `mvn verify` can still PASS even though those integration tests never ran.

### Phase vs. Plugin Goal

`mvn verify` invokes the entire phase chain up to `verify`. Conversely:
- `mvn compiler:compile` invokes the Compiler Plugin goal directly and does not run the full test/package lifecycle.
- `mvn surefire:test` may use `target/test-classes` from a previous build if you haven't recompiled.
- `mvn clean` only runs the clean lifecycle.
- `mvn clean verify` runs both the clean lifecycle and the default lifecycle up to `verify`.

**A real Maven goal run in the IDE still does not prove a full build** if the user only invoked `compiler:compile` instead of `clean verify`.

## 4. IntelliJ IDEA: Importing the POM Differs from Delegating Builds to Maven

IntelliJ IDEA provides the Maven Tool Window to import/reload POMs, manage modules, inspect dependencies, and run Maven goals. However, **Build → Build Project** by default may use the **native IntelliJ builder**, which provides faster incremental Java compilation.

Actions that are not equivalent:

- **Build Project:** compiles the project with the IDE builder unless delegation is enabled.
- **Run/Debug Main:** uses an IDE Run Configuration, possibly with a Before Launch build step.
- **Maven Tool Window → Lifecycle → verify:** runs the Maven lifecycle up to phase `verify`.
- **Maven Tool Window → Plugins → plugin goal:** runs a specific goal, not the full lifecycle.
- **Sync/Reload Maven Project:** synchronizes classpath/source roots from the POM; does not run full tests.
- **Delegate IDE build/run actions to Maven:** uses Maven for the corresponding actions; inspect the exact goals invoked by the IDE.

Typical configuration path:

~~~text
Settings / Preferences
  -> Build, Execution, Deployment
  -> Build Tools
  -> Maven -> Runner
  -> Delegate IDE build/run actions to Maven
~~~

Even with delegation enabled, **do not assume Build Project = `mvn clean verify`**. Each IDE action maps to specific goals; when you need an official verification gate, create an explicit Maven Run Configuration for **`clean verify`**.

According to IntelliJ IDEA documentation, **Rebuild Project under delegated settings does not always add the `clean` goal automatically**. If the goal is to wipe stale Maven outputs, invoke `clean verify` explicitly.

### Syncing the POM Is Not a Maven Build

When editing a dependency/plugin/parent in `pom.xml`, run Sync Maven Changes so the IDE updates its project model. Dependencies added manually in IntelliJ Project Structure **do not automatically appear in the POM** and may be removed on re-sync.

If the IntelliJ editor sees a package while the Maven CLI reports missing symbols, check for IDE-only libraries before assuming Maven or the compiler is broken.

## 5. IntelliJ Project SDK, Maven Runner JDK, and Terminal Java Can Differ

Different configurations can point to different JDKs:

1. IDE Project SDK and Module SDK.
2. Maven Importer JDK when syncing the POM.
3. Maven Runner JRE/JDK when the IDE runs Maven goals.
4. Terminal `JAVA_HOME` and `PATH`.
5. Maven Toolchains JDK when used by the project.
6. CI JDK inside the build container/runner.

**Hypothetical** example:

~~~text
IntelliJ Project SDK        JDK 21
IntelliJ Maven Runner JDK   JDK 17
Terminal JAVA_HOME          JDK 21
CI JVM                      JDK 17
POM maven.compiler.release  17
~~~

If the IDE compiler actually compiles against Java 21 APIs, the editor may accept code that Maven compiling with `--release 17` rejects. **`maven.compiler.release=17` is the target Java language/API level, not confirmation that Maven itself is running on JDK 17.**

Check with:

~~~bash
mvn --version
java -version
javac -version
mvn -B -ntp help:effective-pom -Doutput=target/effective-pom.xml
~~~

Do not infer the Maven Runner JDK merely by looking at Project SDK in the UI.

## 6. Eclipse and m2e: Workspace Builds Differ from CLI Reactor Builds

Eclipse JDT has an incremental builder. **M2Eclipse (m2e)** integrates Maven to import POMs, resolve dependencies, run Maven goals, and handle certain plugin lifecycle mappings.

Key points:

- **Build Automatically** is primarily an IDE workspace build, not automatically `mvn clean verify`.
- m2e includes a Maven-aware resource builder and can run certain plugin executions. Saying "Eclipse always ignores Maven plugins" is **incorrect**.
- m2e can resolve dependencies from **open workspace projects** that have not yet been installed into the local Maven repository.
- The embedded Maven runtime used during import may differ from the external Maven configured under **Run As → Maven build**.
- **Update Maven Project** synchronizes the Eclipse project model; it does not replace `clean verify`.

For example, `service` uses `api` inside the same Eclipse workspace so the IDE build PASSES; yet running `mvn verify` **alone** inside `service` before `api` has been installed to the local repo causes Maven resolution to FAIL. Use the root reactor or `-pl`/`-am` instead of borrowing an old JAR.

The M2Eclipse FAQ also explains why resource folders may be marked excluded by JDT: the Maven Builder needs to perform resource filtering, and JDT copying files directly could **overwrite filtered resources**.

## 7. VS Code: Java Run/Debug vs. Maven Explorer

Visual Studio Code with Java extensions provides a Language Server and Debugger. The Maven for Java extension adds **Maven Explorer**, allowing you to run Maven Lifecycle/Plugin goals.

- **Run Java/Debug Java:** launches using the Java debugger and the IDE-resolved classpath.
- **Maven Explorer → verify:** invokes the corresponding Maven goal/phase.
- **Terminal → `./mvnw clean verify`:** runs the Maven Wrapper shell command when the wrapper exists.
- **Java workspace compilation:** does not automatically run Maven `verify`.

Check the extension's **terminal/output panel** to see the actual goal, POM, module, and Maven runtime being used. Do not rely solely on Run/Build button labels, as extensions and IDE versions vary.

Maven plugins in a project can execute arbitrary code during a build; only run Maven extension tasks on trusted workspaces with appropriate permissions.

## 8. Java 17 Demo: Why Can Compile PASS While Test/Build FAILS?

A single-module project containing:
- `pom.xml` pinning Maven Clean, Enforcer, Resources, Compiler, Surefire, Jar, and Failsafe Plugins.
- `app.properties` containing `@project.version@` for Maven filtering.
- `GreetingApp` reading metadata from the resource and printing a message.
- **Two JUnit 5 unit tests** verifying behavior and version.
- **One Failsafe integration test** opening the packaged JAR, checking `Main-Class`/resource, and running `java -jar`.
- A scenario modifying a completely valid Java string that causes assertions to FAIL.

Structure:

~~~text
ide-vs-maven-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/vn/example/build/GreetingApp.java
    │   └── resources/app.properties
    └── test/
        └── java/vn/example/build/
            ├── GreetingAppTest.java
            └── GreetingJarIT.java
~~~

**Practice requirements:** Maven 3.9+, JDK 17+, and reachable Maven repositories for dependencies/plugins. No database, Docker, Git remote, or deploy server required.

### 8.1. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.build</groupId>
    <artifactId>ide-vs-maven-demo</artifactId>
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
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>app.properties</include>
                </includes>
            </resource>
        </resources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.5.0</version>
                <executions>
                    <execution>
                        <id>require-platform</id>
                        <phase>validate</phase>
                        <goals><goal>enforce</goal></goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9,)</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                </requireJavaVersion>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <delimiters>
                        <delimiter>@</delimiter>
                    </delimiters>
                    <useDefaultDelimiters>false</useDefaultDelimiters>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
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
                            <mainClass>vn.example.build.GreetingApp</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.2.5</version>
                <executions>
                    <execution>
                        <id>check-actual-jar</id>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <demo.jar>${project.build.directory}/${project.build.finalName}.jar</demo.jar>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### Notes on the POM

1. Enforcer at **`validate`** checks Maven/JDK; it does not run during native IDE compilation alone.
2. Resources Plugin filters the version when Maven processes resources.
3. Compiler Plugin targets Java 17; Surefire runs `*Test` tests.
4. Jar Plugin configures **`Main-Class`**, producing a JAR runnable via `java -jar`.
5. Failsafe requires explicit `integration-test` and `verify` executions for `*IT`.
6. JUnit Jupiter is in `test` scope; the main JAR does not bundle this dependency at runtime.
7. The POM **has no `distributionManagement`**, because the demo does not publish remotely.
8. Pinned versions are for the exercise, **not a claim that they are the latest versions**.

A real project may inherit plugin versions from a parent or `pluginManagement`; when diagnosing issues, inspect the **effective POM**, not just the source POM.

## 9. `src/main/resources/app.properties` and Resource Filtering

~~~properties
app.name=@project.artifactId@
app.version=@project.version@
~~~

The Maven Resources Plugin produces the filtered file, expected at `target/classes/app.properties`:

~~~properties
app.name=ide-vs-maven-demo
app.version=1.0.0
~~~

This is the actual resource packaged into the JAR if Maven `process-resources` and `package` run properly. **An IDE builder may or may not handle filtering differently**, depending on the IDE/extension/config; do not assume every IDE copies raw resources.

If an IDE Run encounters the literal token `@project.version@`, check the IDE's **classloader/resource output path** and Maven delegation settings before modifying code or hardcoding the version in the source resource.

## 10. `src/main/java/vn/example/build/GreetingApp.java`

~~~java
package vn.example.build;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class GreetingApp {
    private GreetingApp() {
    }

    public static String greeting() {
        return "HELLO FROM MAVEN";
    }

    public static String version() throws IOException {
        Properties properties = new Properties();
        try (InputStream input =
                GreetingApp.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IOException("Missing app.properties");
            }
            properties.load(input);
        }

        String value = properties.getProperty("app.version");
        if (value == null || value.isBlank()
                || value.contains("@")) {
            throw new IllegalStateException("Unfiltered app.version");
        }
        return value;
    }

    public static String message() throws IOException {
        return greeting() + " | version=" + version();
    }

    public static void main(String[] args) throws IOException {
        System.out.println(message());
    }
}
~~~

The application uses the **Java standard library** to read the resource; no JUnit JAR is needed at runtime. Maven's `project.version` is a build-time property and is not automatically available to a Java process as a system property—explicit resource filtering or packaged metadata is needed.

## 11. `src/test/java/vn/example/build/GreetingAppTest.java`

~~~java
package vn.example.build;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class GreetingAppTest {
    @Test
    void greetingMeetsContract() {
        assertEquals("HELLO FROM MAVEN", GreetingApp.greeting());
    }

    @Test
    void versionWasFiltered() throws Exception {
        String version = GreetingApp.version();
        assertFalse(version.contains("@"));
        assertTrue(version.matches(
                "\\d+\\.\\d+\\.\\d+(?:-SNAPSHOT)?"));
        assertEquals("HELLO FROM MAVEN | version=" + version,
                GreetingApp.message());
    }
}
~~~

Tests verify **behavior** and **actual resource metadata**, not just Java syntax. The test does not hardcode project version `1.0.0` so the version can be bumped per policy.

The `*Test` naming matches Surefire. `mvn test` runs these tests (provided plugins/dependencies resolve and aren't skipped); `mvn verify` includes the `test` phase.

## 12. `src/test/java/vn/example/build/GreetingJarIT.java`

~~~java
package vn.example.build;

import org.junit.jupiter.api.Test;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Properties;
import java.util.concurrent.TimeUnit;
import java.util.jar.Attributes;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

class GreetingJarIT {
    @Test
    void packagedJarRuns() throws Exception {
        String configured = System.getProperty("demo.jar");
        assertNotNull(configured, "Missing demo.jar property");
        Path jarPath = Path.of(configured).toAbsolutePath();
        assertTrue(Files.isRegularFile(jarPath));

        String version;
        try (JarFile jar = new JarFile(jarPath.toFile())) {
            assertNotNull(jar.getManifest());
            assertEquals("vn.example.build.GreetingApp",
                    jar.getManifest().getMainAttributes()
                            .getValue(Attributes.Name.MAIN_CLASS));
            assertNotNull(jar.getEntry(
                    "vn/example/build/GreetingApp.class"));
            JarEntry metadata = jar.getJarEntry("app.properties");
            assertNotNull(metadata);

            Properties properties = new Properties();
            try (InputStream input = jar.getInputStream(metadata)) {
                properties.load(input);
            }
            version = properties.getProperty("app.version");
            assertNotNull(version);
            assertTrue(version.matches(
                    "\\d+\\.\\d+\\.\\d+(?:-SNAPSHOT)?"));
        }

        String executable = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win")
                ? "java.exe" : "java";
        Path java = Path.of(System.getProperty("java.home"),
                "bin", executable);

        Process process = new ProcessBuilder(
                java.toString(), "-jar", jarPath.toString())
                .redirectErrorStream(true)
                .start();

        if (!process.waitFor(15, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor(5, TimeUnit.SECONDS);
            fail("Packaged JVM timed out");
        }

        String output = new String(
                process.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8).strip();

        assertEquals(0, process.exitValue(),
                "Child output: " + output);
        assertEquals("HELLO FROM MAVEN | version=" + version,
                output);
    }
}
~~~

**Why is an integration test necessary?** IDE Run can launch `main` from `target/classes` or IDE output with a classpath very different from the packaged JAR. `GreetingJarIT` opens the real JAR, checks the manifest, resource, and main class, and then runs `java -jar` in a fresh JVM.

Because the test prints a single short line, reading process output after `waitFor` is appropriate. Real applications producing lots of logs must consume stdout/stderr concurrently or redirect them to avoid deadlocks. This test does not verify databases or networks since the demo has none.

## 13. Baseline: Actual Maven Build and Stdout

From the directory containing `pom.xml`:

~~~bash
mvn --version
mvn -B -ntp clean verify
java -jar target/ide-vs-maven-demo-1.0.0.jar
~~~

When the project is set up properly, Maven will:
1. Clean old outputs.
2. Have Enforcer check Maven 3.9+/JDK 17+.
3. Filter the `app.properties` resource.
4. Compile Java sources and tests.
5. Have Surefire run **two unit test methods**.
6. Package `ide-vs-maven-demo-1.0.0.jar`.
7. Have Failsafe run **one integration test** against the final JAR.
8. Have Failsafe `verify` validate the result.
9. Stop at `verify`, **without installing or deploying**.

**Exact stdout of the final `java -jar` command alone**:

~~~text
HELLO FROM MAVEN | version=1.0.0
~~~

Do not rely on a fixed verbatim Maven console transcript: plugin logs, timestamps, and cache messages vary by environment.

Inspect outputs:

~~~text
target/classes/vn/example/build/GreetingApp.class
target/classes/app.properties
target/test-classes/vn/example/build/GreetingAppTest.class
target/test-classes/vn/example/build/GreetingJarIT.class
target/surefire-reports/...
target/failsafe-reports/...
target/ide-vs-maven-demo-1.0.0.jar
~~~

The `...` represents report groups, not literal filenames. **The mere existence of `target/` is not enough to prove Maven just ran**—outputs could remain from an earlier build or from the IDE sharing the directory.

## 14. Experiment: Compiler PASSES While Maven Test FAILS

Only in **your exercise copy**, edit the method:

~~~java
public static String greeting() {
    return "HELLO FROM IDE";
}
~~~

This is an **intentional contract-breaking edit**, not valid code to keep.

- Java remains **syntactically and type-valid**, so the IDE native **Build Project can PASS**.
- IDE Run may print `HELLO FROM IDE | version=1.0.0` if the resource was properly filtered; if the IDE left the resource unfiltered, it may throw a different error.
- Running **`mvn -B -ntp clean verify`**: Surefire unit test `greetingMeetsContract` FAILS, expecting `"HELLO FROM MAVEN"` but getting `"HELLO FROM IDE"`.

This proves **compilation success is not behavior pass**. Read `target/surefire-reports/` to confirm the failure rather than vaguely blaming a plugin difference between Maven and the IDE.

After the experiment, **restore that exact line** to `return "HELLO FROM MAVEN";` in your copy and re-run `mvn clean verify` to confirm the baseline PASSES. Do not run `git reset --hard`/`git clean -fdx` on a shared workspace to discard changes.

## 15. IDE Run PASSES While Final JAR Fails: Packaging Errors

The IDE can launch `main` using pre-compiled classes and already-loaded dependencies. However, a packaged JAR may:
- Lack `Main-Class` in the manifest.
- Lack filtered resources or place resources at the wrong path.
- Omit required runtime dependencies (thin JAR vs. shaded/assembly).
- Contain class files compiled for a newer Java than the target runtime.
- Omit generated files or binary assets packaged by Maven plugins.

Therefore, run:

~~~bash
jar tf target/ide-vs-maven-demo-1.0.0.jar
java -jar target/ide-vs-maven-demo-1.0.0.jar
~~~

Entries to look for:

~~~text
META-INF/MANIFEST.MF
vn/example/build/GreetingApp.class
app.properties
~~~

The demo uses an executable JAR because this application needs no external runtime libraries. For a library JAR, a `Main-Class` is not required; the appropriate check is a **consumer compile/runtime or API/ABI test**, not always `java -jar`.

## 16. When the IDE Classpath and Maven Classpath Diverge

An IDE may have a JAR added manually via Project Structure/Build Path that is undeclared in the POM. In that case:

~~~text
IDE model:
  project classes
  + manually-added-library.jar

Maven effective POM:
  project dependencies
  - missing manually-added-library
~~~

IDE compilation PASSES, while Maven compilation from a clean checkout may report:

~~~text
package example.external does not exist
cannot find symbol
~~~

This is an **illustrative error**, not part of the runnable demo. Fix it by adding a valid dependency GAV/version/scope in the POM, not by using `systemPath` pointing to a personal directory.

In the opposite direction: the POM declares a dependency, yet the IDE has not synced, so the IDE is red while `mvn verify` PASSES. Verify with:

~~~bash
mvn -B -ntp help:effective-pom -Doutput=target/effective-pom.xml
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
~~~

The full goal above is a pinned **Maven Dependency Plugin `dependency:tree`** invocation. `dependencyManagement` only manages versions/metadata when a dependency is used; **it does not automatically add the dependency to the classpath**.

## 17. Generated Sources and Annotation Processing

A POM may invoke Protobuf/OpenAPI/ANTLR/JAXB/jOOQ/annotation processors during `generate-sources` or `compile`. Common discrepancies:

- The IDE retains old generated code in its project model so compilation PASSES; `mvn clean verify` from a fresh checkout fails to regenerate it due to missing inputs or plugin config.
- Maven configures an annotation processor, while the IDE has annotation processing disabled → Maven PASSES, IDE editor reports missing generated methods.
- An IDE extension/plugin uses a different generator version than the POM → codegen behavior differs.
- The IDE marks the wrong source roots or holds stale import caches.
- CI lacks a schema file, license config, or environment variable that only existed on the developer's machine.

Fix **generator goals/source inputs/processor paths in the POM or configure IDE sync** per policy. Do not arbitrarily copy generated files into the source tree just to turn Build Project green.

## 18. Profiles, Settings, and Flags Create Two Different Maven Builds

Even when both the IDE and terminal invoke Maven, results can differ due to:

| Factor | Example |
| --- | --- |
| Maven version | bundled vs. external vs. Maven Wrapper |
| Maven JDK | IntelliJ Runner JRE vs. CLI `JAVA_HOME` vs. CI JDK |
| Maven profiles | `-Pdev`, `-Pci`, automatic profile activation |
| Settings | `~/.m2/settings.xml`, `-s`, proxies, mirrors |
| Local repository | Different `.m2` cache or `-Dmaven.repo.local` |
| Dependency policy | SNAPSHOT updates, offline `-o`, forced updates `-U` |
| Test skipping | `-DskipTests`, `-Dmaven.test.skip=true`, `-DskipITs` |
| Modules | root reactor vs. single child, `-pl`, `-am` |
| OS/variables | timezone, locale, JDK vendor, resource paths |
| Workspace | dirty files, untracked resources, stale `target` |

Two non-equivalent commands:

~~~bash
mvn -Pdev -DskipTests package
mvn -Pci clean verify
~~~

The first command **skips tests**, stops at `package`, and activates the `dev` profile. The second cleans outputs and runs through `verify` with the `ci` profile. **You cannot use a green result from the first command as full evidence for the second.**

To inspect active profiles:

~~~bash
mvn -B -ntp help:active-profiles
~~~

To inspect the effective POM:

~~~bash
mvn -B -ntp help:effective-pom -Doutput=target/effective-pom.xml
~~~

The effective POM file is for analysis; **never edit it in place of the source POM**.

## 19. Maven Wrapper: Helpful, but Does Not Pin the JDK

A project using the Maven Wrapper typically has:

~~~text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
~~~

After setting up the wrapper in the project and thoroughly reviewing/committing it, run:

**Linux/macOS:**

~~~bash
./mvnw --version
./mvnw -B -ntp clean verify
~~~

**Windows PowerShell:**

~~~powershell
.\mvnw.cmd --version
.\mvnw.cmd -B -ntp clean verify
~~~

The Wrapper ensures everyone uses the Maven distribution version per project policy and can download Maven when needed. However, it **does not automatically pin the JDK, parent/BOM, plugins, dependencies, settings, or environment variables**. Maven Enforcer/JDK Toolchains and CI setup are still required.

Do not add Maven Wrapper files to someone else's repository casually just to experiment. Adding Wrapper scripts and properties is a version-controlled change that requires review.

## 20. Multi-Module Reactor: IDE Workspace Can Mask Resolution Errors

Another illustrative project:

~~~text
platform/
├── pom.xml            packaging=pom, modules=api,service
├── api/pom.xml        jar
└── service/pom.xml    jar, depends on api
~~~

In an IDE, the `service` module may compile against `api` classes open in the workspace. Yet running Maven **inside the `service` directory alone** may fail to resolve `api` if it has not been published or installed locally.

From the root:

~~~bash
mvn -B -ntp clean verify
~~~

Or to check `service` and its reactor dependencies:

~~~bash
mvn -B -ntp -pl :service -am verify
~~~

`-pl` selects the module, and `-am` builds related upstream modules from the reactor. Still, this **does not replace a full root build** if other modules have required checks.

**`<modules>` only declares aggregation; it does not make `service` depend on `api`.** A real `<dependency>` is needed for Maven to understand the reactor graph; a `dependencyManagement` entry alone creates no dependency.

## 21. Clean, Caches, and Stale Outputs

IDEs commonly retain:
- Incremental compiler caches.
- Workspace-resolved module libraries.
- Generated sources from a previous build.
- Filtered resources left over in `target/classes`.
- IDE-specific output directories, possibly shared with Maven.

When you want to know whether a checkout builds cleanly on its own, **a Maven clean build in a safe workspace** is better than clicking IDE Rebuild and assuming equivalence.

However, the Maven Clean Plugin can be configured with filesets to delete paths outside `target`. Do not run a destructive `clean` on an uninspected workspace or `git reset --hard`/`git clean -fdx` on a shared directory. It is better to use a fresh checkout or dedicated CI runner.

**An existing `target/` directory does not prove the output belongs to the current Git commit or build run.** Verify the command, run logs, test reports, file digests, and source.

## 22. Checklist of Evidence That "Maven Actually Ran"

Do not rely solely on a `BUILD SUCCESS` line. Collect:

1. **Full command** `mvn -B -ntp clean verify` or its Wrapper equivalent.
2. **Maven/JDK version** from that exact Maven invocation.
3. **Working directory and Git SHA** of the built source.
4. **Active profiles/flags/settings** and project GAV.
5. **Plugin goals actually executed**: Enforcer, Resources, Compiler, Surefire, Jar, Failsafe.
6. **Number of tests discovered and executed**, with no unauthorized skips.
7. **`target/surefire-reports` and `target/failsafe-reports`** from the current build.
8. **Packaged artifact** with the right GAV/classifier/type, manifest, and resources.
9. **Artifact smoke test** executed independently of the IDE classpath.
10. **Checksums/evidence** if required by CI or release policy.

Maven logs typically show goal lines like:

~~~text
--- maven-resources-plugin:...:resources ...
--- maven-compiler-plugin:...:compile ...
--- maven-surefire-plugin:...:test ...
--- maven-jar-plugin:...:jar ...
--- maven-failsafe-plugin:...:integration-test ...
--- maven-failsafe-plugin:...:verify ...
~~~

These are **example goal patterns**, not an exact transcript or guaranteed output for every project. `BUILD SUCCESS` only says **the selected goals** succeeded; it does not tell you how many checks were never configured.

## 23. Creating Parity Across IDE, CLI, and CI

A provider-neutral pipeline:

~~~text
Checkout approved source SHA
          |
          v
Setup JDK 17+ / selected Maven or Maven Wrapper
          |
          v
Resolve dependencies from approved repositories
          |
          v
mvn -B -ntp clean verify
          |
          +-- Surefire unit reports
          +-- Failsafe integration reports
          +-- packaged JAR
          |
          v
Run java -jar on final JAR
          |
          v
Record commit, Maven/JDK, profiles, artifact digest
          |
          v
Store CI reports/artifacts, no remote deploy in PR job
~~~

When Maven Wrapper is committed in Git on a Linux CI runner:

~~~bash
./mvnw --version
./mvnw -B -ntp clean verify
java -jar target/ide-vs-maven-demo-1.0.0.jar
sha256sum target/ide-vs-maven-demo-1.0.0.jar
~~~

If there is no Wrapper, use the pipeline-pinned Maven version. **CI must stop when `verify` returns a non-zero exit code**, rather than continuing to compute checksums and reporting a green job. Untrusted PR sources must not receive deploy credentials because Maven plugins can execute arbitrary code during a build.

## 24. When IDE PASSES but Maven FAILS: Phase-by-Phase Diagnosis

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| IDE Build PASSES, Maven compile FAILS | IDE-only library, source/API level, or different dependency | IDE Build Path, effective POM, Maven dependency tree |
| IDE Build PASSES, Maven Surefire FAILS | Behavior fails assertion | `target/surefire-reports` |
| IDE Run PASSES, `java -jar` FAILS | Missing `Main-Class`, resource, or runtime dependency | Jar entries and Failsafe artifact test |
| IDE PASSES, Maven Enforcer FAILS | Maven/JDK Runner violates policy | `mvn --version`, Maven Runner JRE |
| IDE PASSES, Maven codegen FAILS | Stale generated sources/cache | Clean checkout and generator inputs/plugin |
| Maven PASSES, IDE editor red | Unsynced POM or different IDE SDK/cache | Reload Maven Project, source roots |
| Maven CLI PASSES, Maven IDE FAILS | Different Maven version/JDK/settings/profiles | Runner config and effective POM |
| CI PASSES yet IT never ran | Failsafe unbound or `-DskipITs` | `target/failsafe-reports` |
| `mvn package` PASSES, `verify` FAILS | Failure in `integration-test`/`verify` | Plugin executions, reports |
| IDE Rebuild PASSES, Maven `clean` FAILS | Rebuild action didn't run Maven `clean` | Logs and actual command |

**Effective debugging flow:** (1) reproduce with `mvn clean verify`; (2) read the failing phase; (3) compare Maven/JDK/settings/profiles; (4) inspect effective POM/dependency tree; (5) read test reports/JAR; (6) fix at the proper layer; (7) re-run `clean verify` and CI.

Use `mvn -e -B -ntp clean verify` to see stack traces when needed. `mvn -X` can expose sensitive URLs/settings and environment details; redact before sharing logs externally.

## 25. Misconceptions to Avoid

1. **POM has a Maven icon → every IDE Build button runs Maven.** False.
2. **Maven Sync/Reload → Surefire and Failsafe ran.** False.
3. **`mvn compile` PASSES → `mvn verify` also PASSES.** Not guaranteed.
4. **IDE Run PASSES → the packaged JAR runs.** Not guaranteed.
5. **Adding a JAR to IDE libraries → the dependency is in Maven.** False.
6. **Build Project is delegated → definitely runs `mvn clean verify`.** Not automatically.
7. **Project SDK → definitely the Maven runner JDK.** False.
8. **Maven Wrapper → automatically locks the JDK and transitive dependencies.** False.
9. **`target/` exists → Maven just ran.** Insufficient evidence.
10. **Running one test in the IDE → full test suite passed.** False.
11. **`-DskipTests` still proves tests PASS.** False.
12. **Wiping an entire shared workspace to fix a cache issue.** Risks losing data.
13. **`mvn deploy` just to test a build.** Deploy can write remotely; never run it without authorization.

## 26. Hands-On Exercises

**Exercise 1:** Create the complete POM and the four source/resource files from sections 8–12. Run `mvn -B -ntp clean verify` and check the unit and integration test counts.

**Exercise 2:** Run `java -jar target/ide-vs-maven-demo-1.0.0.jar`; stdout must be **`HELLO FROM MAVEN | version=1.0.0`**.

**Exercise 3:** Compare source `app.properties` against the filtered copy under `target/classes` and inside the JAR.

**Exercise 4:** Change `greeting()` to `"HELLO FROM IDE"` in your copy. Explain why native IDE compile PASSES while Maven Surefire FAILS. Restore the code and verify again.

**Exercise 5:** Compare `mvn compile`, `mvn test`, `mvn package`, `mvn verify`, and `mvn clean verify`; pinpoint when Surefire and Failsafe execute.

**Exercise 6:** Inspect the manifest with `jar tf`/archive tools; explain why IDE Run cannot substitute for a packaged artifact smoke test.

**Exercise 7:** Compare Project SDK, Maven Runner JDK, terminal `mvn --version`, and CI JVM; distinguish Java SDK from `maven.compiler.release`.

**Exercise 8:** Describe an IDE-only library vs. a POM dependency. Why must the long-term fix reside in the Maven POM/effective model?

**Exercise 9:** Use `help:active-profiles`, `help:effective-pom`, and `maven-dependency-plugin:tree` to determine the effective environment of a Maven run.

**Exercise 10:** Design a CI workflow running Wrapper `clean verify`, archiving test reports and the artifact digest. Write a failure condition when Surefire/Failsafe is skipped or the JAR smoke test fails.

## 27. Checklist to Confirm a Maven Build Actually PASSED

1. Exact command goals/phases are recorded.
2. POM, module, and working directory are correct.
3. Source Git commit and workspace state are verifiable.
4. Maven/JDK/toolchain versions comply with policy.
5. Active profiles, settings, and repositories are identified.
6. No IDE-only classpaths/libraries are relied upon.
7. Generated sources and resources are processed per the POM.
8. Compiler Java release/API target is right.
9. Surefire ran all expected unit tests.
10. Failsafe ran all required integration tests.
11. Enforcer/static/quality gates are actually bound.
12. No tests or quality checks were skipped outside policy.
13. JAR/WAR artifact is properly packaged.
14. Manifest/resources/runtime dependencies are verified.
15. Runtime smoke test runs against the actual final artifact.
16. Test reports belong to the current build and source.
17. CI executes the same goals in an approved environment.
18. Artifact digest and CI logs are retained when traceability is needed.
19. IDE Build/Run/Sync is not confused with full Maven verification.
20. **`verify` PASSING does not mean `install` or `deploy` occurred.**

### Summary

**IDE Build and Maven Build can both report success while checking completely different things.** The IDE prioritizes fast incremental compilation and debugging ergonomics. Maven executes the POM, lifecycle phases, and plugin goals—including resource filtering, tests, packaging, and verification **when properly configured**.

To prove a project can build in CI, run **`clean verify` via the Maven CLI or Maven Wrapper** with agreed-upon JDK, profiles, and settings. If the IDE is green while Maven is red, inspect **the failing phase, classpath, resource filtering, generated sources, test reports, packaging, and Maven runner JDK**. If Maven is green while the IDE is red, run Sync Maven Project and inspect the IDE model. **Official build proof consists of the command/goals and actual outputs**, not just a green icon.

### Official References

- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/mavenwrapper.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Apache Maven Resources Plugin](https://maven.apache.org/plugins/maven-resources-plugin/)
- [Apache Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Apache Maven Enforcer Plugin](https://maven.apache.org/enforcer/maven-enforcer-plugin/)
- [IntelliJ IDEA — Delegate Build and Run Actions to Maven](https://www.jetbrains.com/help/idea/delegate-build-and-run-actions-to-maven.html)
- [IntelliJ IDEA — Compile and Build Applications](https://www.jetbrains.com/help/idea/compiling-applications.html)
- [IntelliJ IDEA — Maven Support](https://www.jetbrains.com/help/idea/maven-support.html)
- [Eclipse m2e — Documentation](https://eclipse.dev/m2e/documentation/m2e-documentation.html)
- [Eclipse m2e — FAQ](https://eclipse.dev/m2e/documentation/m2e-faq.html)
- [VS Code — Java Build Tools](https://code.visualstudio.com/docs/java/java-build)
