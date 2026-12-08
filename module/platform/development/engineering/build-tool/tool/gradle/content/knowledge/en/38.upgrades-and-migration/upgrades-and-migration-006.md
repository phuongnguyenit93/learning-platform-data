# Migrating Ant or Maven Builds to Gradle with Verification

## 1. Goal: Preserve the Contract of the Old Build

A project migrating from Apache Maven or Apache Ant to Gradle can report `BUILD SUCCESSFUL` yet still **break critical things**: dropping integration tests, altering runtime dependencies, omitting generated sources, skipping resource filtering, changing the JAR manifest, dropping classifiers, publishing under different Maven coordinates, or letting CI bypass a quality gate.

Therefore, a “successful build migration” must be defined by **verified equivalence evidence**, not merely a Gradle exit code of 0.

After this lesson, you will be able to:

- Capture a baseline for Maven/Ant on a fixed commit and toolchain.
- Understand Maven lifecycles, Ant target graphs, Gradle task graphs, and where **1:1 mappings do not exist**.
- Use `gradle init` for initial Maven conversion and identify Maven plugins/goals not automatically converted.
- Use `ant.importBuild("build.xml")` as a bridge during staged Ant migration.
- Migrate dependency scopes, Maven BOMs/parents, Ant local JARs/Ivy, resources, code generation, profiles, and tests.
- Run **real Java 17 examples** with `javac`/`java` commands and expected stdout.
- Compare dependency graphs, test counts, JAR entries, output behavior, publication metadata, and CI gates.
- Distinguish byte-for-byte differences from differences that break the runtime contract.
- Execute the cutover with shadow CI, owner approvals, and a rollback policy.

A typical workflow:

~~~text
Inventory old build
  |
  v
Capture baseline: commands, versions, artifacts, tests
  |
  v
Build Gradle skeleton alongside Maven/Ant
  |
  v
Port dependencies + plugins + targets incrementally
  |
  v
Run both builds at same commit and toolchain
  |
  +--> tests / stdout / deps / JAR entries / publishing metadata
  |
  v
Record PASS, FAIL or accepted differences
  |
  v
CI Gradle required gates + controlled release cutover
  |
  v
Retain rollback capability until stable
~~~

Do not delete `pom.xml` or `build.xml` immediately. Official Gradle docs advise keeping both builds side by side until outputs and required tasks are verified. **Avoid changing source directory layouts, dependency versions, and the build tool in the same commit**; simultaneous changes make root-causing failures very hard.

## 2. Maven, Ant, and Gradle Do Not Share the Same Model

| Perspective | Maven | Ant | Gradle |
| --- | --- | --- | --- |
| Definition | `pom.xml`, project model, plugin goals. | `build.xml`, targets/tasks. | `settings.gradle.kts`/`build.gradle.kts`, plugins, task graph. |
| Execution | Fixed lifecycle phases. | Custom target graph built with `depends`/`antcall`. | Task dependencies, configuration and execution phases. |
| Compile | Compiler plugin in `compile`. | `<javac>`. | `compileJava` via the Java plugin. |
| Tests | Surefire, Failsafe when bound. | `<junit>`, custom targets. | `Test`/`test`, JVM Test Suites. |
| Packaging | `package` phase, jar/war/assembly. | `<jar>`/`<zip>`/`<copy>`. | `assemble`, `jar`, `war`, `distZip`, Zip/Jar tasks. |
| Dependencies | Scopes, BOM, `dependencyManagement`. | `lib` folder, Ivy, custom retrieval. | Configurations, `platform`, constraints/variants. |
| Release | Maven `install`/`deploy`. | Project-specific copy/upload tasks. | `maven-publish` / publishing tasks. |
| Multi-module | Reactor `<modules>` + parent inheritance. | Multiple Ant files, `<ant>`/`<antcall>`. | `include`, project dependencies. |

Four key notes:

1. Maven `verify` typically executes goals bound throughout the lifecycle up to `verify`; Gradle `check` runs only tasks wired into its graph.
2. Maven `package` is close to Gradle `assemble`, yet Maven Assembly descriptors do not automatically become Gradle distributions.
3. An Ant target named `build` is author-defined and **not** automatically equivalent to Gradle's lifecycle task `build`.
4. Gradle emphasizes explicit task inputs/outputs for incremental builds and caching; porting an Ant/Maven external command without declaring inputs can yield false cache hits.

## 3. Baseline Before Modifying the System

### 3.1. Mandatory Checklist to Record

Capture logs and artifact evidence from **a fixed Git SHA**:
- Versions: Maven/Ant, Gradle if already present, JDK vendor/release, OS, locale, encoding.
- Actual build commands/arguments: profiles, `-D` properties, CI environment.
- Modules, parent POM, Ant imports, extra tasks, dependencies, and repositories.
- Compiler options, annotation processors, generated sources, resource filtering.
- Test classes/counts, integration/functional suites, reports, ignored/skipped tests.
- Outputs: JAR/WAR/ZIP filenames, directories, manifests, resources, service descriptors.
- Maven `groupId`/`artifactId`/`version`, classifiers, POM publication, signing/deploy process.
- External effects: Docker images, codegen, DB migrations, uploads; identify what must **not** run on PRs.
- Release approval/secret scopes and rollback mechanisms.

### 3.2. Maven Baseline

Example commands from Maven root:

~~~bash
mvn -version
mvn -B -ntp clean verify

# Display effective POM after parent POM, profiles, and plugin management inheritance.
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
mvn -B -ntp help:active-profiles

# Dependency graph and selected versions.
mvn -B -ntp dependency:tree -DoutputFile=maven-deps.txt

# Replace with your project's actual artifact path.
jar tf target/migration-demo-1.0.0.jar
~~~

Maven Help/Dependency plugins may need a first-time download. `mvn clean verify` **does not inherently run integration tests** unless Failsafe or custom plugin goals are bound to the lifecycle. `effective-pom.xml` is crucial: a project inheriting a parent POM or active profiles can execute plugins absent from the local POM.

### 3.3. Ant Baseline

~~~bash
ant -version
ant -p
ant -f build.xml clean package

# Example artifact path produced by the lab's Ant script:
jar tf target-ant/legacy-app.jar
~~~

Ant `-p` primarily displays targets that have descriptions. Read `build.xml`, imported files, and target dependencies to get the full picture. Ant has no standard lifecycle like Maven; a build's `package` target may **run no tests at all**.

### 3.4. Evidence to Retain

| Evidence | Purpose |
| --- | --- |
| Tool versions and Git SHA | Compare identical environment and source. |
| Test report XML + test counts | Catch silently skipped tests. |
| CLI stdout/exit codes | Behavioral parity. |
| Resolved dependency tree | Prevent missing runtime dependencies and version drift. |
| JAR entry list + `MANIFEST.MF` | Catch missing classes/resources/metadata. |
| Runtime smoke test / consumer test | Verify published APIs actually execute. |
| Publication POM/metadata | Preserve contract for Maven/Gradle consumers. |
| Artifact SHA-256 | Byte identity when contract demands it. |
| CI job/approval logs | Ensure no quality/security gates were dropped. |

**Different checksums do not prove a broken migration:** Maven and Gradle may produce different ZIP entry ordering, timestamps, or manifests with identical behavior. Conversely, matching checksums do not prove integration tests executed.

## 4. Maven → Gradle: Using `gradle init` as a Starting Point

Gradle's “Migrating Builds From Apache Maven” guide describes reading a POM to generate initial Gradle build files:

~~~bash
# Run on a dedicated branch after saving the baseline.
gradle init
~~~

Choose Kotlin DSL when prompted or pass the corresponding init option if your Gradle version supports it. Many versions also accept `--type pom`; run `gradle help --task init` for exact CLI flags.

Initial conversion can preserve:
- Repositories declared in the POM.
- External and inter-project dependencies.
- Settings for Maven multi-module layouts.
- Basic Gradle plugins such as Java, War, and Maven Publish.

**The tool does not automatically convert** Maven Shade, Assembly, Failsafe profiles, custom codegen, Antrun, Enforcer, specialized plugin executions, resource filtering, or signing/publish behavior.

After conversion:

~~~bash
gradle wrapper

./gradlew --version
./gradlew projects
./gradlew tasks --all
./gradlew clean check assemble
~~~

Commit a verified Gradle Wrapper, pin the distribution version, and verify `gradle-wrapper.jar`. Use `gradlew.bat` on CI/Windows rather than drifting system Gradle installations. Keep the Maven baseline working until parity tests pass.

## 5. Maven Dependency Scopes and Lifecycle Mapping

### 5.1. Dependency Scopes

| Maven | Typical Gradle Equivalent | What to Audit |
| --- | --- | --- |
| `compile` in an app | `implementation`. | Runtime/compile classpaths. |
| `compile` in a library's public API | `api` via `java-library`. | Public signatures exposing dependency types. |
| `runtime` | `runtimeOnly`. | Absent from compile classpath. |
| `test` | `testImplementation`/`testRuntimeOnly`. | Test compile/runtime distinction. |
| `provided` | Often `compileOnly`; tests may need `testImplementation`. | Does the target container/server truly provide the API? |
| `system` | File dependency bridge, preferably publish module to repo. | Local paths lack portability and POM transitive metadata. |
| `optional` | Gradle feature variants/capabilities when publishing optional features. | Do not assume `compileOnly` matches every optional contract. |
| `dependencyManagement` | `platform`, constraints, or platform project. | Version catalog aliases do not manage other dependencies' versions automatically. |
| Maven exclusions | `exclude(group=..., module=...)`/constraints. | Compare selected graphs rather than copying blindly. |

**`api` is not the default translation of Maven `compile`.** If a dependency is strictly an implementation detail, `implementation` prevents leaking it onto downstream compile classpaths.

### 5.2. Maven BOM

Maven example:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.junit</groupId>
      <artifactId>junit-bom</artifactId>
      <version>5.11.4</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Gradle Kotlin DSL:

~~~kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
}
~~~

`platform` imports dependency constraints into the graph. A BOM **does not add** the JUnit module itself; you still declare the dependency. `enforcedPlatform` forces versions and can propagate downstream in published libraries—do not apply it by default merely because Maven used `import` scope.

### 5.3. Lifecycle Phases

| Maven | Gradle Candidate | Differences to Verify |
| --- | --- | --- |
| `clean` | `clean`. | Output path differs from Maven `target`. |
| `compile` | `compileJava`/`classes`. | Generated sources/resources. |
| `test` | `test`. | JUnit provider, test discovery. |
| `package` | `jar`/`war`/`assemble`. | Assembly, classifiers, manifest. |
| `verify` | `check` with extra verification task dependencies. | Failsafe/static analysis are not wired automatically. |
| `install` | `publishToMavenLocal` if interoperating with Maven. | Usually unnecessary between Gradle projects. |
| `deploy` | `publish...To<Repo>Repository` or `publish`. | Publishing credentials, repositories/gates. |

Never run `./gradlew :build` in a multi-project root assuming all subprojects get checked; `:build` is a root-only path. The task selector `./gradlew build` or explicit `:core:check :app:check` is appropriate when covering all modules.

## 6. Complete Maven → Gradle Lab: Java 17 and JUnit 5

This lab shares **the same source tree**, keeping `pom.xml` and `build.gradle.kts` side by side during the migration window. Maven outputs go to `target/`, while Gradle outputs go to `build/`.

### 6.1. File Tree

~~~text
migration-demo/
├── pom.xml
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew / gradlew.bat / gradle/wrapper/...
└── src/
    ├── main/java/demo/migrate/
    │   ├── HelloService.java
    │   └── App.java
    └── test/java/demo/migrate/HelloServiceTest.java
~~~

### 6.2. `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>dev.example</groupId>
  <artifactId>migration-demo</artifactId>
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
        <configuration>
          <release>17</release>
        </configuration>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.2.5</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

Maven Compiler Plugin uses `--release 17`, and Surefire 3.2.5 supports JUnit 5. Maven Central or a populated local Maven cache is required to resolve dependencies.

### 6.3. `src/main/java/demo/migrate/HelloService.java`

~~~java
package demo.migrate;

public final class HelloService {
    private HelloService() {
    }

    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                "Name must not be blank"
            );
        }
        return "Hello, " + name;
    }
}
~~~

### 6.4. `src/main/java/demo/migrate/App.java`

~~~java
package demo.migrate;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "World" : args[0];
        System.out.println(
            "MIGRATION_OK=" + HelloService.greet(name)
        );
        System.out.println("ARG_COUNT=" + args.length);
    }
}
~~~

### 6.5. `src/test/java/demo/migrate/HelloServiceTest.java`

~~~java
package demo.migrate;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class HelloServiceTest {
    @Test
    void greetsAName() {
        assertEquals("Hello, Ada", HelloService.greet("Ada"));
    }

    @Test
    void rejectsBlank() {
        assertThrows(
            IllegalArgumentException.class,
            () -> HelloService.greet(" ")
        );
    }
}
~~~

### 6.6. Running the Maven Baseline

~~~bash
mvn -B -ntp clean verify
java -cp target/classes demo.migrate.App Ada
jar tf target/migration-demo-1.0.0.jar
~~~

Java stdout (excluding Maven logs):

~~~text
MIGRATION_OK=Hello, Ada
ARG_COUNT=1
~~~

JUnit reports reside under `target/surefire-reports/`, showing two test methods. If a repository runs additional non-unit tests, capture their baselines too before migrating.

### 6.7. `settings.gradle.kts`

~~~kotlin
rootProject.name = "migration-demo"
~~~

### 6.8. `build.gradle.kts`

~~~kotlin
plugins {
    java
}

group = "dev.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Gradle's Java plugin uses `src/main/java` and `src/test/java` by convention. `tasks.test.useJUnitPlatform()` runs Jupiter tests; `junit-platform-launcher` supplies the JUnit Platform runtime. `group/version` and project name preserve artifact coordinates/naming in the lab.

### 6.9. Running Gradle and Comparing Behavior

~~~bash
./gradlew --version
./gradlew clean test jar
./gradlew check assemble

java -cp build/classes/java/main demo.migrate.App Ada
jar tf build/libs/migration-demo-1.0.0.jar
~~~

Java main stdout must match Maven:

~~~text
MIGRATION_OK=Hello, Ada
ARG_COUNT=1
~~~

PowerShell:

~~~powershell
.\gradlew.bat clean test jar
java -cp build/classes/java/main demo.migrate.App Ada
jar tf build/libs/migration-demo-1.0.0.jar
~~~

Default Gradle XML/HTML test reports reside in `build/test-results/test/` and `build/reports/tests/test/`. Verify **both test methods**—and all real project tests—actually ran rather than passing with `NO-SOURCE`.

### 6.10. Standalone `javac`/`java`

Linux/macOS:

~~~bash
mkdir -p build/manual
javac -encoding UTF-8 -d build/manual \
  src/main/java/demo/migrate/HelloService.java \
  src/main/java/demo/migrate/App.java

java -cp build/manual demo.migrate.App Ada
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/manual | Out-Null
javac -encoding UTF-8 -d build/manual src/main/java/demo/migrate/HelloService.java src/main/java/demo/migrate/App.java
java -cp build/manual demo.migrate.App Ada
~~~

Output:

~~~text
MIGRATION_OK=Hello, Ada
ARG_COUNT=1
~~~

This compares Java source behavior only and does not prove Maven plugin configs and Gradle tasks are equivalent.

### 6.11. Automated Stdout Comparison

~~~bash
mvn -B -ntp clean verify
java -cp target/classes demo.migrate.App Ada > old-output.txt

./gradlew clean check assemble
java -cp build/classes/java/main demo.migrate.App Ada > new-output.txt

diff -u old-output.txt new-output.txt
~~~

`diff -u` prints nothing and exits `0` when contents match. If real applications depend on external libraries, `java -cp target/classes` / `java -cp build/classes/java/main` is **insufficient**: run with the full runtime classpath or distribution launcher.

Do not force identical JAR SHA-256 hashes unless there is a byte-identity contract: Gradle and Maven may differ in manifest attributes, ZIP entry order, or timestamps. Compare `jar tf`, service descriptors, resources, and consumer behavior. If byte-for-byte parity is required, pin JDK/compiler/options, reproducible ZIP settings, and metadata before comparing SHAs.

## 7. Ant → Gradle Lab: Import to Preserve Behavior, Then Move to Native Tasks

Ant has no standardized build layout. This lab uses `src/legacy` and `target-ant` to demonstrate Gradle preserving an old layout during the migration window.

### 7.1. File Tree

~~~text
ant-lab/
├── build.xml
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew / gradlew.bat / gradle/wrapper/...
└── src/legacy/demo/legacy/LegacyHello.java
~~~

### 7.2. `src/legacy/demo/legacy/LegacyHello.java`

~~~java
package demo.legacy;

public final class LegacyHello {
    private LegacyHello() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "World" : args[0];
        System.out.println("ANT_MIGRATION_OK=" + name);
        System.out.println("ARG_COUNT=" + args.length);
    }
}
~~~

### 7.3. `build.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-lab" default="package" basedir=".">
    <property name="src.dir" value="src/legacy"/>
    <property name="out.dir" value="target-ant"/>
    <property name="classes.dir" value="target-ant/classes"/>

    <target name="clean" description="Clean legacy outputs">
        <delete dir="${out.dir}"/>
    </target>

    <target name="compile" description="Compile Java 17">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               release="17"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile"
            description="Package Java classes">
        <jar destfile="${out.dir}/legacy-app.jar"
             basedir="${classes.dir}"/>
    </target>
</project>
~~~

The Ant version must support `<javac>`'s `release` attribute, and `JAVA_HOME` must point to JDK 17. `includeantruntime="false"` prevents Ant's own runtime from leaking onto the compilation classpath.

### 7.4. Ant Baseline

~~~bash
ant -f build.xml clean package
java -cp target-ant/classes demo.legacy.LegacyHello Ada
jar tf target-ant/legacy-app.jar
~~~

Expected Java stdout:

~~~text
ANT_MIGRATION_OK=Ada
ARG_COUNT=1
~~~

### 7.5. Bridge: `ant.importBuild`

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "ant-lab"
~~~

`build.gradle.kts` — **bridge version for the initial stage only**:

~~~kotlin
ant.importBuild("build.xml")

tasks.register("verifyLegacy") {
    dependsOn("package")
}
~~~

Run:

~~~bash
./gradlew package
./gradlew verifyLegacy
~~~

Ant targets `clean`/`compile`/`package` become Gradle tasks while preserving target dependencies (`package -> compile`). Outputs remain in `target-ant/`, and Java stdout is unchanged.

**Important limitation:** Gradle docs note `ant.importBuild` **does not support the Configuration Cache**. It is a transitional bridge, not an end state if you want Gradle caching/performance. Do not evaluate it as a native Gradle implementation.

### 7.6. Task Name Collisions

If you apply `java`/`java-library` alongside importing Ant, names like `build`/`clean`/`jar` can collide with Gradle tasks. You can pass a rename transformer:

~~~kotlin
plugins {
    `java-library`
}

ant.importBuild("build.xml") { oldName ->
    if (oldName == "build") "ant_build" else oldName
}
~~~

This is an **explanatory snippet** showing renaming for an Ant `build` target; the Ant lab above also defines `clean`, so **do not** paste this verbatim into the lab expecting zero collisions. For a native replacement in this simple sample, **remove the import entirely** and use the script below.

### 7.7. Replace `build.gradle.kts` with the Native Version

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

sourceSets {
    main {
        java.srcDirs("src/legacy")
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}

tasks.jar {
    archiveFileName.set("legacy-app.jar")
}

tasks.register<JavaExec>("runLegacy") {
    group = "verification"
    description = "Run the old Java entry point"
    dependsOn(tasks.named("classes"))
    classpath = sourceSets.main.get().runtimeClasspath
    mainClass.set("demo.legacy.LegacyHello")
    args("Ada")
}
~~~

Gradle's native Java plugin creates `compileJava`, `classes`, `jar`, `check`, `assemble`, and `build`. `sourceSets.main.java.srcDirs("src/legacy")` points Gradle at the legacy Java folder without moving files immediately. `archiveFileName` preserves the **filename** `legacy-app.jar`, though its output path becomes `build/libs/legacy-app.jar` instead of `target-ant/legacy-app.jar`.

### 7.8. Running Native Gradle and Verifying

~~~bash
./gradlew clean classes jar runLegacy

java -cp build/classes/java/main demo.legacy.LegacyHello Ada
jar tf build/libs/legacy-app.jar
~~~

Expected Java stdout:

~~~text
ANT_MIGRATION_OK=Ada
ARG_COUNT=1
~~~

PowerShell:

~~~powershell
.\gradlew.bat clean classes jar runLegacy
java -cp build/classes/java/main demo.legacy.LegacyHello Ada
jar tf build/libs/legacy-app.jar
~~~

`runLegacy` **does not run automatically during `check`**; if a smoke test must act as a quality gate, add an explicit dependency or CI step. Ant's `target-ant/` and Gradle's `build/` differ; if downstream shell scripts require the legacy path, add a compatibility copy task with declared outputs or update consumers explicitly.

## 8. Maven Multi-Module, Profiles, and Dependencies

### 8.1. Reactor Modules Differ from Parent POMs

Maven aggregator:

~~~xml
<packaging>pom</packaging>
<modules>
    <module>core</module>
    <module>service</module>
</modules>
~~~

Gradle `settings.gradle.kts`:

~~~kotlin
rootProject.name = "multi-gradle"
include("core", "service")
~~~

Gradle `service/build.gradle.kts` (fragment):

~~~kotlin
plugins {
    java
}

dependencies {
    implementation(project(":core"))
}
~~~

Do not equate Maven `<modules>` with `<parent>`. A Maven parent can propagate `dependencyManagement`, properties, and plugin configurations; Gradle has no identical built-in inheritance model. Choose convention plugins, platforms/constraints, version catalogs, or verified shared build logic.

### 8.2. Maven Profiles

Maven `-Pprod` and `<profiles>` have activation rules based on OS/JDK/env/properties. Gradle has no native Maven profiles: use Gradle Providers and project properties to model each decision explicitly, **without allowing a production profile to auto-enable credentials on PR jobs**.

Gradle Kotlin DSL fragment example:

~~~kotlin
val environmentName = providers
    .gradleProperty("environmentName")
    .orElse("dev")

tasks.register("showEnvironment") {
    val captured = environmentName
    doLast {
        println("ENV=" + captured.get())
    }
}
~~~

Run:

~~~bash
./gradlew showEnvironment -PenvironmentName=staging
~~~

Task prints:

~~~text
ENV=staging
~~~

In real projects, inspect settings across repositories, Java toolchains, and publishing per profile rather than simply mapping `-Pprod` to a single Gradle property.

### 8.3. Resource Filtering

The Maven Resources Plugin substitutes template variables; Gradle's Java plugin **does not apply Maven filtering rules automatically**. Example:

`src/main/resources/build-info.properties`:

~~~properties
releaseVersion=${releaseVersion}
~~~

Gradle fragment:

~~~kotlin
tasks.processResources {
    val releaseVersion = providers
        .gradleProperty("releaseVersion")
        .orElse(project.version.toString())

    inputs.property("releaseVersion", releaseVersion)

    filesMatching("build-info.properties") {
        expand("releaseVersion" to releaseVersion.get())
    }
}
~~~

Verify **actual bytes** inside `build/resources/main/build-info.properties` or the packaged JAR, as filter syntax, escaping, and encoding can differ from Maven. Never inject secrets or current timestamps into filtered resources by default.

### 8.4. Generated Sources

Maven build-helper, protobuf, OpenAPI, JAXB, Ant custom codegen, or annotation processors can generate Java code before compilation. Gradle requires a **producer task** with declared inputs/outputs, wiring its output directory Provider into `sourceSets`. Never let Gradle rely on leftover `target/generated-sources` from an earlier Maven build: clean CI will lack it.

~~~text
generateSources (tracked inputs -> output dir)
         |
         v
sourceSets.main.java.srcDir(generatedOutputProvider)
         |
         v
compileJava -> classes -> jar
~~~

### 8.5. Integration Tests / Failsafe

Maven Surefire usually runs unit tests in `test`; Maven Failsafe binds to `integration-test`/`verify` and can manage server setup/teardown. In Gradle:
- Default `test` does not automatically include separate integration suites.
- Add a JVM Test Suite or separate source set + `Test` task.
- Additional suites typically need `implementation(project())` to test production code.
- Wire `integrationTest` into `check` via `dependsOn`.
- When teardown must run even if tests fail, use `finalizedBy(cleanupTask)`.
- `shouldRunAfter` applies ordering only when both tasks are selected; it does **not** pull a task into the run.

Kotlin DSL fragment (in a project with Java/JVM Test Suite support):

~~~kotlin
testing {
    suites {
        register<JvmTestSuite>("integrationTest") {
            useJUnitJupiter("5.11.4")
            dependencies {
                implementation(project())
            }
        }
    }
}

tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
~~~

Inspect XML reports and test counts; `BUILD SUCCESSFUL` with `NO-SOURCE` does **not** prove integration test migration succeeded.

## 9. Ant Local Dependencies, Ivy, Targets, and File Operations

### Temporary Ant JARs

Ant XML:

~~~xml
<path id="compile.classpath">
    <fileset dir="lib" includes="*.jar"/>
</path>
~~~

Gradle bridge:

~~~kotlin
dependencies {
    implementation(fileTree("lib") {
        include("*.jar")
    })
}
~~~

File dependencies lack Maven POM/transitive metadata and are fragile at runtime, so treat this as transitional. The end goal is `implementation("group:artifact:version")` from controlled repositories with dependency locking/verification as needed.

### Ant Ivy

Map Ivy configurations and repository patterns to Gradle dependency configurations and Ivy repositories. Ant `retrieve` often copies JARs into a local `lib` folder; Gradle resolves directly from its dependency cache without copying. If external compilers/tools demand a specific directory layout, write a `Copy` task with declared inputs/outputs and review dependency paths.

### Ant Tasks

| Ant Element | Common Gradle Equivalent |
| --- | --- |
| `<javac>` | `JavaCompile` / Java plugin. |
| `<copy>` | `Copy` / `processResources`. |
| `<delete>` | `Delete` / `clean`. |
| `<jar>`, `<zip>`, `<tar>` | `Jar` / `Zip` / `Tar`. |
| `<unzip>` | `Copy` + `zipTree(...)`. |
| `<junit>` | `Test` task. |
| `<exec>` | `Exec`, `JavaExec`, or custom task type. |
| `<checksum>` | Custom verifier / Java API or Gradle plugin. |
| `<ant>`/`<antcall>` | Project/task dependencies or bridge import. |

When porting, inspect globs, relative paths, encodings, line endings, file modes, duplicate handling, Ant properties, and environment variables. A task using `doLast { ant.copy(...) }` may run yet declares no file inputs/outputs, breaking incremental builds and caching. Native task types + Providers are usually the best destination.

## 10. Packaging and Publication: What Does “Same Artifact” Mean?

Maven/Ant and Gradle may produce slightly different JAR/WAR/ZIP files. Verify across multiple layers:

1. **Public API & runtime behavior:** all classes present, app runs, external consumers link cleanly.
2. **Archive structure:** `META-INF/MANIFEST.MF`, service loaders, launch scripts, properties, resource paths.
3. **Dependency distribution:** runtime libraries complete, fat-JAR relocations/service descriptors intact if using Shade/Shadow.
4. **Publication contract:** `group:artifactId:version`, POM scopes, Gradle Module Metadata, `sources`/`javadoc` classifiers, signatures.
5. **Byte reproducibility:** SHA-256 if release policy strictly requires bit-for-bit identity.

Maven Assembly descriptors and Shade relocation configs are not converted automatically by `gradle init`. With the Application plugin, `distZip` packages launch scripts and runtime libs; a plain app `jar` **does not bundle runtime dependencies**. If legacy Maven produced an executable fat JAR, design the corresponding Gradle artifact explicitly.

### Maven Publish When Needed

Gradle Kotlin DSL fragment for a Java library (merge into the right build file; never have two `plugins` blocks):

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "dev.example"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            artifactId = "migration-demo"
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "staging"
            url = uri(layout.buildDirectory.dir("maven-staging"))
        }
    }
}
~~~

This is an **extension fragment**, not part of the simple Maven lab earlier. Include sources/javadoc only if baseline publications require them; avoid adding extra classifiers before parity policy is settled.

~~~bash
./gradlew publishMavenJavaPublicationToStagingRepository
~~~

After publishing, have an **external consumer** resolve the artifact from the staging file repo and inspect the Maven POM / Gradle Module Metadata—an internal `project(":core")` dependency does not test published metadata. A Gradle-generated POM may differ textually from Maven's original POM; compare consumer semantics rather than assuming byte equality.

Never let both Maven deploy and Gradle publish **push two byte-different JARs under the same release version** to a production repository during shadow CI. Each release has **one publisher**.

## 11. Pre-Cutover Verification Matrix

| Item | Maven/Ant Baseline | Gradle Candidate | PASS When |
| --- | --- | --- | --- |
| Tools | Maven/Ant/JDK versions. | Wrapper/JDK versions. | Pinned; every difference understood. |
| Source/codegen | Java/resources/generated source paths. | `sourceSets`/task graph. | No lost files or generators. |
| Unit tests | Test counts, pass/fail/skip. | Test reports. | Counts and contract equivalent. |
| Integration tests | Failsafe/custom targets. | Gradle suites/`Test` tasks. | Setup/teardown and gates intact. |
| Dependency tree | Compile/runtime selected versions. | Gradle configurations. | No missing or unexpected transitive drift. |
| Behavior | Expected CLI stdout/exit codes. | Expected CLI stdout/exit codes. | Golden tests match. |
| Artifact structure | JAR/WAR/ZIP entry lists/manifests. | Gradle archives. | Required entries and metadata complete. |
| Publishing | GAV, POM, signatures/classifiers. | `MavenPublication`. | Consumers resolve properly. |
| CI/CD | Commands/approvals/secrets. | Tasks/jobs/release scopes. | No lost gates or leaked permissions. |
| Clean build | No hidden local prerequisites. | Fresh Gradle workspace. | No reliance on stale `target/`/Ant outputs. |
| Cache | Legacy behavior. | Up-to-date/Build Cache. | Correctness preserved on cache reuse. |

Mark each row `PASS`, `FAIL`, or `ACCEPTED DIFFERENCE` with evidence and owner. Do not require identical JAR SHAs if the baseline has no byte-reproducibility policy, yet never accept missing critical classes or resources.

## 12. Shadow CI Build: Running Both Tools on the Same Git SHA

GitHub Actions example for the **Maven lab**:

~~~yaml
name: Maven to Gradle parity

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify-both:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - uses: gradle/actions/setup-gradle@v6

      - name: Verify toolchain
        run: |
          java -version
          mvn -version
          ./gradlew --version

      - name: Old Maven verification
        run: |
          mvn -B -ntp clean verify
          java -cp target/classes demo.migrate.App Ada > old-output.txt

      - name: New Gradle verification
        run: |
          ./gradlew clean check assemble --console=plain --stacktrace
          java -cp build/classes/java/main demo.migrate.App Ada > new-output.txt

      - name: Fail if behavior differs
        run: diff -u old-output.txt new-output.txt

      - name: Collect JAR structure evidence
        run: |
          jar tf target/migration-demo-1.0.0.jar | sort > old-jar.txt
          jar tf build/libs/migration-demo-1.0.0.jar | sort > new-jar.txt

      - name: Store parity evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: migration-parity
          path: |
            old-output.txt
            new-output.txt
            old-jar.txt
            new-jar.txt
            target/surefire-reports/**
            build/test-results/test/**
          if-no-files-found: ignore
~~~

Here:
- Maven and Gradle operate on the exact same checked-out commit using separate output directories.
- `diff -u` acts as a **hard gate on Java stdout**.
- Sorted JAR entry lists are archived for review without forcing 100% byte equality since manifests/metadata can validly differ.
- The runner must provide Maven (GitHub-hosted Ubuntu typically includes it; pin/validate or use Maven Wrapper in production).
- `setup-gradle@v6` handles setup, caching, and wrapper validation; it does not create a Gradle build itself.
- `mvn clean verify` runs before `./gradlew clean check assemble`, yet still inspect JUnit reports to confirm tests executed.
- Never supply publishing credentials to PR parity workflows.
- For Ant, swap the Maven step for `ant -f build.xml clean package` and compare `ANT_MIGRATION_OK=Ada`; do not copy Maven commands verbatim.
- In production, pin actions to reviewed commit SHAs and protect `main`/workflows with required checks and reviews.

## 13. Controlled Cutover, Rollback, and Accountability

### Module-by-Module Strategy

1. Start with a leaf module with few dependencies; confirm its baseline.
2. Port Java compile/resources/tests; run Gradle and Maven/Ant in parallel.
3. Map dependencies, BOMs, exclusions, and publication metadata.
4. Port code generators, integration suites, and custom build goals.
5. Compare parity in CI and add regression tests for any observed drift.
6. Promote Gradle to a required verification gate.
7. Designate a single publisher for every release tag/version.
8. Retain Maven/Ant as fallback during the migration window.
9. Remove old build files and scripts only after enough successful releases/CI runs.
10. Document rollback triggers and commands.

### When Rollback Is Necessary

- Halt Gradle publication/deployment.
- Preserve the Git SHA, logs, test reports, artifacts, and dependency graphs.
- Run the Maven/Ant baseline from the exact source revision to pinpoint the regression.
- Restore the old CI job via review/approval without exposing secrets to PRs.
- If a new version was already published to an immutable Maven repo, do not overwrite the same GAV with different bytes; bump to a new version or follow incident policy.
- Add a parity regression test before attempting cutover again.

Rollback is **risk mitigation**, not failure: maintaining an actionable rollback path is a hallmark of a verified migration.

## 14. Troubleshooting

| Failure | Cause | Solution |
| --- | --- | --- |
| `gradle init` generates files but omits assembly | Maven Assembly is not auto-converted. | Choose Application/Distribution/Zip/Jar tasks per artifact contract. |
| Maven `verify` ran integration tests, Gradle `check` didn't | Test suite wasn't declared/wired into graph. | Add integration suite + `dependsOn` `check`. |
| Gradle JUnit task reports `NO-SOURCE` | Wrong source dirs or JUnit setup. | Check `src/test/java`, reports, task inputs. |
| Gradle JUnit 5 fails to run | Missing Jupiter / runtime launcher / `useJUnitPlatform`. | Configure dependencies and `Test` task properly. |
| Build passes yet runtime throws `ClassNotFoundException` | Maven compile/runtime scopes mis-mapped. | Check `dependencies`/`dependencyInsight` and `runtimeClasspath`. |
| BOM versions drifted | `dependencyManagement` not converted. | Use `platform` + verify selected versions. |
| `api`/`implementation` breaks client compile | Published compile API differs from Maven. | Use `java-library`; inspect POM/Module Metadata. |
| Missing Maven parent properties | Parent inheritance not ported. | Use convention plugins, constraints/platforms. |
| Maven profiles missing in Gradle | Gradle uses project properties, not native Maven profiles. | Model build flavors with Providers and CI flags. |
| Resources still contain template tokens | Missing Gradle filtering or syntax mismatch. | Configure `processResources` + byte-level tests. |
| Codegen runs in Maven, missing in Gradle | Producer task not defined/wired. | Declare inputs/outputs and generated-source Provider. |
| `ant.importBuild` incompatible with Configuration Cache | Ant import currently lacks CC support. | Use as temporary bridge; move to native Gradle tasks. |
| Ant `clean` collides with Gradle task | Native plugin applied alongside Ant import. | Rename target or drop import when going native. |
| Gradle `lib` folder missing JARs | `FileTree`/Ivy dependency migration mistake. | Migrate metadata and inspect resolved graph. |
| `target/` differs from `build/` | Output convention changed. | Update consumers or add a compatibility copy task. |
| JAR SHA differs, Java behavior identical | Manifest/entry order/timestamps differ. | Compare structural/consumer contracts; configure reproducibility if needed. |
| CI Gradle finishes fast without running tests | `SKIPPED`/`NO-SOURCE`/wrong task selection. | Check test reports and required tasks. |
| Gradle publication Maven GAV wrong | `project.name`, `group`/`version`, or `artifactId` differs. | Set `MavenPublication` explicitly and run consumer tests. |
| Maven Local hides production repo bugs | Stale artifacts in `~/.m2`. | Test with a clean external consumer and staging repo. |
| CI uploads from two builds for one release version | Shadow pipeline still has two publishers. | Make shadow verification-only; keep one publisher. |
| Wrong cache output | Missing input/output tracking or nondeterminism. | Run `--no-build-cache` control; fix task model. |
| CI Java toolchain fails | Gradle/JDK compatibility/version mismatch. | Pin Wrapper and Java 17 toolchain. |

## 15. Checklist and Self-Check Questions

Checklist before declaring `MIGRATION=PASS`:

- [ ] Baseline captured with exact Git commit, Maven/Ant/JDK versions.
- [ ] Effective POM / Ant targets, active profiles, and dependencies listed.
- [ ] Source/test/resource/generated paths preserved or intentionally changed.
- [ ] Maven scopes/BOMs/exclusions and Ant local JARs/Ivy mapped.
- [ ] Java 17 toolchain, encoding, and annotation processors verified.
- [ ] Unit and integration tests discovered and run completely.
- [ ] `check` covers all required quality gates.
- [ ] Java stdout and exit codes compared automatically.
- [ ] JAR/WAR/ZIP entries, manifests, and runtime dependencies inspected.
- [ ] POM / Gradle Module Metadata and external consumer resolution tested.
- [ ] Clean Gradle CI has no hidden reliance on old Maven `target/` outputs.
- [ ] Ant bridge is not mistaken for completed native migration.
- [ ] Shadow CI only verifies and never double-publishes the same GAV.
- [ ] Accepted differences have explicit owner approval.
- [ ] Rollback plan and protected release credentials are clear.

Questions:
1. Why doesn't a green Gradle build alone prove a migration is correct?
2. How do Maven `verify` and Gradle `check` differ?
3. Which Maven plugin behaviors does `gradle init` not convert automatically?
4. Why read `effective-pom` when a project uses parents/profiles?
5. When does Maven `compile` map to `api` vs `implementation`?
6. How do `platform` and `enforcedPlatform` differ?
7. Do Maven reactor `<modules>` mean the same thing as a parent POM?
8. What is `ant.importBuild` used for, and does it support Configuration Cache?
9. Why can Ant `build`/`clean` collide with Gradle task names?
10. Why keep `src/legacy` initially before changing directory layout?
11. Does Gradle `test` automatically run Maven Failsafe integration tests?
12. Why do generated sources need a producer task?
13. How does a byte-identical JAR differ from behavioral parity?
14. Is a `jar tf` diff enough to prove a published Maven POM is right?
15. Why test an external consumer against a staging repo?
16. Why forbid both Maven and Gradle from deploying the same immutable GAV?
17. Which conditions prevent cutover even when Gradle `build` succeeds?
18. When a Gradle release artifact was published wrongly, what must rollback protect?

## 16. Official Documentation

- [Gradle — Migrating Builds From Apache Maven](https://docs.gradle.org/current/userguide/migrating_from_maven.html): Maven lifecycles, dependencies/BOMs, profiles, integration tests, plugins.
- [Gradle — Migrating Builds From Apache Ant](https://docs.gradle.org/current/userguide/migrating_from_ant.html): Ant import, staged migration, Ivy, file tasks, Configuration Cache limitation.
- [Gradle — Using Ant from Gradle](https://docs.gradle.org/current/userguide/ant.html): `ant.importBuild` and task dependencies.
- [Gradle — Build Init Plugin](https://docs.gradle.org/current/userguide/build_init_plugin.html): `gradle init` Maven conversion.
- [Gradle — Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): `sourceSets`, Java compilation, lifecycle tasks.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): Gradle `Test` / JUnit.
- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): additional integration suites.
- [Gradle — Dependency Management](https://docs.gradle.org/current/userguide/dependency_management.html): configurations/version resolution.
- [Gradle — Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html): `Copy`/`Zip`, filtering, file model.
- [Gradle — Maven Publish](https://docs.gradle.org/current/userguide/publishing_maven.html): publications/POM/metadata.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinned distributions/checksums.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksum/signature policies.
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): task input/output correctness.
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): Maven phases/goals.
- [Apache Maven — Surefire](https://maven.apache.org/surefire/maven-surefire-plugin/): JUnit provider/reports.
- [Apache Ant — Manual](https://ant.apache.org/manual/): Ant targets, `javac`, `jar`, filesets.
