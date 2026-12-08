# Integrating Ivy to Resolve and Prepare Test Libraries in Apache Ant

In a project using **Apache Ant**, the `<javac>` task can compile Java code without a separate dependency management system. However, as soon as automated testing is added, a project typically requires external libraries such as JUnit, Hamcrest, Mockito, or test helper frameworks. Downloading each JAR manually, copying it into `lib/`, and writing fixed classpaths forces maintainers to track versions, transitive dependencies, and synchronization between local machines and CI by hand.

**Apache Ivy** adds **dependency resolution** capabilities to Ant: describing required libraries, locating artifacts from configured repositories, handling dependency relationships, and preparing classpaths for compiling and running tests. This practical exercise progresses from a small Java project to a complete `ant ci-test` command, while explaining how to keep test libraries separate from the application deliverable.

Lesson objectives:

- Distinguish the roles of Ant, Ivy, repositories, and test JARs.
- Declare a `test` configuration in `ivy.xml` and select a repository in `ivysettings.xml`.
- Load Ivy tasks into Ant, resolve JUnit and transitive dependencies, and create a test classpath.
- Compile main code and test code with two clearly scoped classpaths.
- Execute JUnit so that resolution, compilation, or test errors fail the build command.
- Identify the difference between the Ivy cache and a JAR directory copied via `retrieve`.
- Apply principles for versioning, artifact sources, CI environments, and troubleshooting.

## 1. Ant and Ivy Have Different Responsibilities

Ant is a tool for organizing builds around **projects, targets, tasks, and target dependencies**. Ant knows how to invoke `<javac>`, `<java>`, `<jar>`, and other tasks; Ant does not natively know what libraries JUnit needs from Maven coordinates.

Ivy is an extension that provides its own tasks and dependency model:

| Component | Responsibility |
| --- | --- |
| Ant `build.xml` | Orchestrates order: fetching libraries, compiling sources, compiling tests, running tests, packaging |
| `ivy.xml` | Describes the current module, configurations, and dependencies to resolve |
| `ivysettings.xml` | Selects resolvers, repositories, cache configuration, and artifact lookup policies |
| Repository | Hosts module metadata such as POM/Ivy descriptors and JAR artifacts |
| Ivy cache | Stores downloaded metadata and artifacts to avoid re-downloading and support later resolves |
| `ivy:cachepath` | Creates an Ant path from resolved artifacts for use as a classpath |
| `ivy:retrieve` | Copies resolved artifacts into a directory named according to a pattern |
| `javac` / `java` | Uses classpaths to compile test code and run tests |

Basic data flow:

```text
             ivysettings.xml                ivy.xml
                |                              |
                | resolver                     | dependency + conf
                +--------------+---------------+
                               |
                               v
                         ivy:resolve
                               |
                               v
                  Repository (Maven/Ivy)
                               |
                               v
                    Ivy cache (JAR + metadata)
                               |
                   +-----------+-----------+
                   |                       |
                   v                       v
              ivy:cachepath           ivy:retrieve
                   |                       |
                   v                       v
              Ant path ID          Physical JAR directory
                   |
                   v
           javac test + JUnitCore
```

**Two kinds of dependencies should not be confused:**

1. **Dependencies of Ivy itself:** Ant must have the Ivy JAR to recognize tasks like `ivy:resolve` and `ivy:cachepath`. This is a dependency of the *build system*.
2. **Dependencies of test code:** such as `junit:junit:4.13.2`. Ivy resolves these so `<javac>` and the test runner can use them. This is a dependency of the *project being built*.

You cannot expect Ivy to download its own JAR via `ivy:resolve` when Ant has not yet loaded the Ivy tasks.

## 2. Preparing the Environment Before Declaring Dependencies

Requirements:

- An installed JDK and Ant working via `ant -version`.
- An Apache Ivy JAR compatible with the project's Ant/JDK versions.
- Read access to the chosen repository, or a cache/mirror containing the required artifacts.
- Two separate source areas: `src/main/java` and `src/test/java`.

Common ways to load Ivy:

| Approach | How Ant Sees Ivy | When to Use |
| --- | --- | --- |
| Copy Ivy JAR to `ANT_HOME/lib` | Tasks load from Ant's classloader | Team-managed machines/build images with shared Ant setup |
| Copy Ivy JAR to `~/.ant/lib` | Ant loads user-level JARs | Personal machines; note different users may have different versions |
| Run `ant -lib /path/to/ivy.jar ...` | Adds Ivy JAR for a specific invocation | CI or projects wanting an explicit Ivy version |
| `<taskdef ... classpath="...">` | Loads tasks from a JAR at a specific path | Project configs bundling or pinning a dedicated JAR path |

For reproducibility, this exercise assumes the Ivy JAR is named `tools/ivy-2.5.3.jar` (the version **only illustrates version pinning; choose a version verified for compatibility**) and is supplied from an official source or trusted mirror. Ant can be invoked with `-lib`:

```bash
ant -lib tools/ivy-2.5.3.jar ci-test
```

On PowerShell:

```powershell
ant -lib 'tools/ivy-2.5.3.jar' ci-test
```

You can download and store the Ivy JAR according to your organization's toolchain policy. Never instruct a script to download `latest` from an untrusted source and execute it immediately without verifying its version and integrity.

**Checkpoint:** `ant -version` verifies Ant, **not that Ivy is loaded**. Ivy will be registered via `<taskdef>` in `build.xml`. If the Ivy JAR cannot be found, Ant will fail to load the resource/task before resolving JUnit.

## 3. Practice Project Structure

Create the files:

```text
ant-ivy-test-demo/
├── build.xml
├── ivy.xml
├── ivysettings.xml
├── tools/
│   └── ivy-2.5.3.jar
├── src/
│   ├── main/
│   │   └── java/
│   │       └── example/
│   │           └── Calculator.java
│   └── test/
│       └── java/
│           └── example/
│               └── CalculatorTest.java
├── build/                   # Created by Ant during compile/test
└── dist/                    # Created by Ant during packaging
```

Both `build/` and `dist/` are **automatically generated outputs**. They do not need to be created beforehand, nor should they serve as permanent dependency storage. The default Ivy cache typically lives in the user's cache area (e.g., `~/.ivy2/cache`), **outside `build/`**. Thus, a standard `ant clean` deletes project outputs without wiping the entire Ivy cache.

**File `src/main/java/example/Calculator.java`:**

```java
package example;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return left + right;
    }
}
```

**File `src/test/java/example/CalculatorTest.java`:**

```java
package example;

import org.junit.Test;

import static org.junit.Assert.assertEquals;

public class CalculatorTest {

    @Test
    public void addsTwoIntegers() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    public void handlesNegativeNumbers() {
        assertEquals(-1, Calculator.add(2, -3));
    }
}
```

The main code `Calculator` does not depend on JUnit. Only sources in `src/test/java` use `org.junit`, so the JUnit library only needs to be on the **test compilation and execution classpath**, not inside the application JAR.

## 4. Declaring Dependencies with `ivy.xml`

`ivy.xml` is the module's dependency descriptor. For this example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivy-module version="2.0">
    <info organisation="example"
          module="ant-ivy-test-demo"
          revision="1.0.0"/>

    <configurations>
        <conf name="compile" visibility="public"/>
        <conf name="test"
              visibility="public"
              extends="compile"/>
    </configurations>

    <dependencies>
        <dependency org="junit"
                    name="junit"
                    rev="4.13.2"
                    conf="test->default"
                    transitive="true"/>
    </dependencies>
</ivy-module>
```

### 4.1. Reading Ivy Coordinates

A dependency is identified by its components:

| Field | Example | Meaning |
| --- | --- | --- |
| `org` | `junit` | Organisation (corresponding to `groupId` in Maven) |
| `name` | `junit` | Module/artifact name (corresponding to `artifactId`) |
| `rev` | `4.13.2` | Revision/version to use |
| `conf` | `test->default` | Configuration mapping from our module to the dependency module |
| `transitive` | `true` | Allows Ivy to resolve transitive dependencies from available metadata |

`junit:junit:4.13.2` is published on Maven Central. The POM for JUnit 4.13.2 declares a dependency on Hamcrest for assertions/matchers. Using a resolver that reads POMs with transitive resolution enabled allows Ivy to fetch the additional required artifacts instead of forcing users to guess every JAR to download.

### 4.2. The `compile` and `test` Configurations

A configuration in Ivy is a **purpose-based dependency group**:

- `compile`: libraries needed to compile production code.
- `test`: libraries needed for testing; declares `extends="compile"` to inherit dependencies assigned to `compile` when present.

In this example, JUnit belongs **only to the `test` configuration**:

```xml
<dependency org="junit"
            name="junit"
            rev="4.13.2"
            conf="test->default"/>
```

The arrow `->` is a **configuration mapping**: the left side is the configuration in the module being built, and the right side is the configuration of the external module. `default` is typically a configuration provided by Ivy or derived from Maven/POM metadata. When integrating a library with a custom configuration model, inspect its actual descriptor to pick the right mapping rather than blindly applying `default`.

Summary table:

| Resolve Configuration | Includes JUnit Directly Here? | Used For |
| --- | --- | --- |
| `compile` | No | Compiling sources in `src/main/java` |
| `test` | Yes | Compiling and running `src/test/java` |

If the production artifact later depends on a dedicated runtime library, declare that dependency in `compile` or create an appropriate `runtime` configuration. Never dump all test dependencies into every configuration just for initial convenience.

### 4.3. Fixed Revisions vs. Dynamic Revisions

`rev="4.13.2"` is an explicitly pinned revision. Dynamic declarations such as `latest.release` or version ranges can cause the exact same source code to resolve against different libraries whenever the repository updates.

For CI/releases, pin:

1. Direct dependency versions.
2. Transitive dependency and version-conflict resolution rules.
3. Repositories/mirrors and integrity policies.
4. Ivy, Ant, and JDK versions.

**Pinning only direct dependencies does not automatically freeze the entire dependency tree.** If transitive libraries declare dynamic revisions or a repository allows artifact contents to be mutated, results can still drift. Projects need a graph/lock review process or an approved version list suited to their reproducibility requirements.

## 5. Configuring Repositories in `ivysettings.xml`

Ivy cannot resolve modules unless it knows **where to look**. For artifacts on Maven Central, you can use the `ibiblio` resolver with Maven layout:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivysettings>
    <settings defaultResolver="central"/>

    <resolvers>
        <ibiblio name="central"
                 m2compatible="true"
                 usepoms="true"
                 root="https://repo.maven.apache.org/maven2/"/>
    </resolvers>
</ivysettings>
```

Meaning:

- `defaultResolver="central"` picks the default resolver.
- `ibiblio` is an Ivy resolver supporting Maven-style repository lookups.
- `m2compatible="true"` maps `org/name/rev` coordinates to `groupId/artifactId/version` layout.
- `usepoms="true"` allows Ivy to read POM files for dependency metadata.
- `root` is the repository URL. The example uses Maven Central over HTTPS.

In enterprise environments, many systems use Artifactory/Nexus or an internal repository mirror. In that case, replace `root` with the official endpoint provided by your build engineering team, along with CI-appropriate authentication.

**Never store repository access tokens in plaintext inside a committed `ivysettings.xml`.** Use pipeline credential mechanisms, secure properties, or repository infrastructure, and make sure logs do not print passwords. If proxies, internal certificates, or network restrictions exist, configure the JVM's networking and repository settings before concluding a dependency does not exist.

### 5.1. Single Resolver Source or Multiple Sources?

A chain resolver can try an internal repository first and then fall back to a public source. While convenient, this changes artifact provenance whenever the mirror lacks an artifact. For tightly controlled builds, specify:

- Which repository is the **primary source** for each dependency group.
- Whether fallback to the public internet is permitted.
- Whether missing artifacts on a mirror should **fail** the build or switch sources.
- How artifact integrity and provenance traceability are verified.

The resolver determines **data sources and resolution paths**, making it part of the build contract rather than merely a performance tweak.

## 6. Writing `build.xml`: Loading Ivy, Resolving, Creating Classpaths, Compiling, and Running Tests

The example below invokes JUnit 4 via `org.junit.runner.JUnitCore` in a forked JVM. This avoids requiring Ant's optional `<junit>` task on Ant's own classpath; JUnit only needs to be on the test classpath supplied by Ivy.

**Complete `build.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-ivy-test-demo"
         default="ci-test"
         basedir="."
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <!-- ivy-*.jar is loaded into Ant via the -lib argument. -->
    <taskdef resource="org/apache/ivy/ant/antlib.xml"
             uri="antlib:org.apache.ivy.ant"/>

    <property name="src.main" value="src/main/java"/>
    <property name="src.test" value="src/test/java"/>

    <property name="build.dir" value="build"/>
    <property name="classes.main"
              value="${build.dir}/classes/main"/>
    <property name="classes.test"
              value="${build.dir}/classes/test"/>
    <property name="dist.dir" value="dist"/>

    <!-- Delete only outputs generated by this project. -->
    <target name="clean">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="prepare">
        <mkdir dir="${classes.main}"/>
        <mkdir dir="${classes.test}"/>
    </target>

    <!-- Load project settings before each resolve. -->
    <target name="resolve-test" depends="prepare">
        <ivy:settings file="ivysettings.xml"/>
        <ivy:resolve file="ivy.xml"
                     conf="test"
                     transitive="true"/>

        <!-- Convert resolve results into an Ant path.
             No need to copy JARs into a lib/ folder yet. -->
        <ivy:cachepath pathid="ivy.test.path"
                       conf="test"/>
    </target>

    <!-- Production code does not need JUnit libraries. -->
    <target name="compile-main" depends="prepare">
        <javac srcdir="${src.main}"
               destdir="${classes.main}"
               encoding="UTF-8"
               release="17"
               includeantruntime="false"
               failonerror="true"/>
    </target>

    <!-- Tests need production classes and Ivy dependencies. -->
    <target name="compile-test"
            depends="compile-main,resolve-test">

        <javac srcdir="${src.test}"
               destdir="${classes.test}"
               encoding="UTF-8"
               release="17"
               includeantruntime="false"
               failonerror="true">
            <classpath>
                <pathelement location="${classes.main}"/>
                <path refid="ivy.test.path"/>
            </classpath>
        </javac>
    </target>

    <!-- Run the compiled test class. -->
    <target name="test" depends="compile-test">
        <java classname="org.junit.runner.JUnitCore"
              fork="true"
              failonerror="true"
              output="${build.dir}/junit-console.txt">
            <classpath>
                <pathelement location="${classes.main}"/>
                <pathelement location="${classes.test}"/>
                <path refid="ivy.test.path"/>
            </classpath>
            <arg value="example.CalculatorTest"/>
        </java>

        <echo message="JUnit completed; see build/junit-console.txt"/>
    </target>

    <!-- Package only main classes; do not include test classes or JUnit. -->
    <target name="package" depends="compile-main">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/calculator.jar"
             basedir="${classes.main}"
             duplicate="fail"/>
    </target>

    <!-- CI starts from clean outputs and fails if tests fail. -->
    <target name="ci-test" depends="clean,test"/>

    <!-- Package only after tests succeed. -->
    <target name="release" depends="ci-test,package"/>
</project>
```

### 6.1. How Does Ant Determine Execution Order?

The command:

```bash
ant -lib tools/ivy-2.5.3.jar ci-test
```

Traverses the target graph:

```text
                   ci-test
                  /       \
               clean      test
                           |
                      compile-test
                       /        \
               compile-main   resolve-test
                     |             |
                  prepare       prepare
```

Targets sharing a common dependency such as `prepare` are normally executed by Ant **once per invocation**. When calling `ci-test`, `clean` runs before `test` according to the order in `depends`. Ant then creates directories, resolves dependencies, compiles, and runs tests.

When calling `release`, the `ci-test` dependency finishes before `package`; that is, **tests must pass before creating `dist/calculator.jar`**. Functionally, `compile-main` does not add JUnit to the deliverable. Ivy only participates in the test classpath.

### 6.2. Why Is `<taskdef>` Needed at the Top of the File?

```xml
<taskdef resource="org/apache/ivy/ant/antlib.xml"
         uri="antlib:org.apache.ivy.ant"/>
```

`xmlns:ivy="antlib:org.apache.ivy.ant"` binds the `ivy` prefix to the Antlib namespace; `taskdef` looks up Ivy task definitions inside the JAR loaded by Ant. Without the Ivy JAR present, tags like `ivy:settings`, `ivy:resolve`, and `ivy:cachepath` cannot run.

An Ivy loading error differs from a JUnit resolution error:

- Ivy not loaded: fails at `taskdef`/Antlib namespace before resolution starts.
- Ivy loaded, JUnit fails to download: **resolve** error, logging resolver, URL, revision, or metadata details.
- JUnit resolved, missing from test classpath: error compiling or running `JUnitCore`.

Separating these three layers helps diagnose issues at the right level.

### 6.3. Relationship Between `resolve` and `cachepath`

`<ivy:resolve>` reads `ivy.xml`, locates matching revisions, fetches metadata and artifacts using settings, and stores the resolved dependency graph in Ivy.

`<ivy:cachepath pathid="ivy.test.path" conf="test"/>` creates an **Ant Path**. Entries in that path point directly to artifacts cached by Ivy, such as the JUnit JAR and transitive JARs.

It does not automatically turn JARs into `lib/junit.jar` inside the project. Ant references the path by ID:

```xml
<classpath>
    <pathelement location="${classes.main}"/>
    <path refid="ivy.test.path"/>
</classpath>
```

`pathid` must match between creation and usage. Use `<path refid="..."/>` inside nested classpaths, and do not confuse `refid` with a filename on disk.

### 6.4. Why Doesn't `compile-main` Resolve Ivy Test Dependencies?

`Calculator.java` only uses JDK APIs. Putting JUnit on the main compile classpath could allow production sources to accidentally depend on test APIs and mask module separation bugs. The sample build restricts test JARs to `compile-test` and `test`.

In real projects, if production code uses external libraries, add a resolve/path for the `compile` configuration. Treat that as an intentional extension; never reuse the entire test classpath to compile production code just for convenience.

### 6.5. Why Use `JUnitCore`?

JUnit 4 provides the `org.junit.runner.JUnitCore` runner. For simple tests:

```bash
java -cp "build/classes/main:build/classes/test:<junit-and-hamcrest-jars>" \
     org.junit.runner.JUnitCore example.CalculatorTest
```

The `:` classpath syntax above illustrates Unix; Windows uses `;` and different paths. Ant's `<classpath>` handles these OS differences automatically during execution.

`<java classname="org.junit.runner.JUnitCore" fork="true" failonerror="true">` runs JUnit in a child JVM. When JUnit reports test failures with a non-zero exit code, Ant halts instead of proceeding to `package`.

Output is saved to `build/junit-console.txt` so CI can archive it. If you prefer seeing output on the console immediately, use `outputproperty` or omit `output` so output flows into Ant's log; choose according to reporting requirements.

## 7. Running the Practice End to End

### 7.1. Baseline Commands

From the project directory:

```bash
java -version
ant -version
ant -lib tools/ivy-2.5.3.jar ci-test
```

On the first run, Ivy may connect to Maven Central, download POMs/JARs, and store them in the cache. On subsequent runs, cached artifacts can be reused depending on Ivy's configuration and metadata expiration settings.

Steps observable in the log:

```text
clean:
prepare:
compile-main:
resolve-test:
    [ivy:resolve] ...
    [ivy:cachepath] ...
compile-test:
test:
    [java] ...
BUILD SUCCESSFUL
```

This is an **illustrative log format**, not fixed stdout across all Ant/Ivy versions. JUnit's output resides in `build/junit-console.txt` because `build.xml` configured the `output` attribute.

### 7.2. Inspecting Outputs and Running `release`

Once tests pass:

```bash
ant -lib tools/ivy-2.5.3.jar release
```

`release` runs clean + test and then packages. Expected outputs:

```text
build/
├── classes/
│   ├── main/example/Calculator.class
│   └── test/example/CalculatorTest.class
└── junit-console.txt

dist/
└── calculator.jar
```

Inspect JAR entries:

```bash
jar tf dist/calculator.jar
```

The JAR should contain only `example/Calculator.class` plus standard ZIP/JAR metadata; **it should not contain `example/CalculatorTest.class` or `org/junit/...`** because `package` uses `basedir="${classes.main}"`. This illustrates the benefit of separating configurations and output directories.

### 7.3. Intentionally Failing a Test

In a practice copy, modify one assertion:

```java
@Test
public void addsTwoIntegers() {
    assertEquals(99, Calculator.add(2, 3));
}
```

Run:

```bash
ant -lib tools/ivy-2.5.3.jar ci-test
```

JUnit must report a failure. Because Ant specifies `failonerror="true"`, `ci-test` must exit non-zero. If calling `release` with a failing test, `package` should not run; `clean` already deleted `dist/` at the start of the invocation.

This case verifies that **JUnit actually executes and test failures block releases**, rather than merely checking that JUnit is on the classpath.

### 7.4. Intentionally Failing Dependency Resolution

Change the JUnit revision in a copy of `ivy.xml`:

```xml
<dependency org="junit"
            name="junit"
            rev="9999.0-invalid"
            conf="test->default"/>
```

Since the repository does not contain that revision, `ivy:resolve` must report that the dependency cannot be resolved, and Ant stops before compiling tests. Restore `4.13.2` after observing.

Resolution failure from a **non-existent revision** differs from failure due to **network loss or misconfigured repositories**. Inspect resolver logs before diagnosing.

## 8. When to Use `ivy:retrieve` Instead of `ivy:cachepath`?

`ivy:cachepath` suffices for many projects: JARs are referenced directly from the cache without copying into the workspace. However, some projects need a **physical directory containing all test JARs** to pass to an external script, package a test bundle, build a classpath from a directory, or prepare an environment where Ivy will not run later.

In that case, use `ivy:retrieve`:

```xml
<target name="retrieve-test-libs" depends="resolve-test">
    <ivy:retrieve conf="test"
                  pattern="${build.dir}/test-libs/[artifact]-[revision].[ext]"
                  sync="true"/>
</target>
```

After resolution, Ivy copies matching artifacts into the path defined by the pattern:

```text
build/test-libs/
├── junit-4.13.2.jar
└── hamcrest-core-1.3.jar
```

This is the **typical result** for JUnit 4.13.2's graph on Maven Central. Exact artifact counts and names depend on metadata/configuration and resolution results, so check Ivy logs when using a different repository.

Pattern tokens:

| Token | Meaning |
| --- | --- |
| `[artifact]` | Artifact name |
| `[revision]` | Resolved version |
| `[ext]` | File extension such as `jar` |
| `[conf]` | Configuration name when the pattern needs to separate groups |
| `[organisation]` | Module organisation, useful for avoiding artifact name collisions |

**Important pitfall:** Two modules from different organisations can share the same `[artifact]` and `[revision]`. If all are copied into a single directory with an overly short pattern, files risk overwriting each other or colliding. For large dependency graphs, consider including `[organisation]` or a per-module directory layout.

`sync="true"` removes artifacts that no longer match the retrieved set inside the pattern area managed by Ivy. Use a **dedicated output directory owned by the build**; never point `sync` at a directory holding manually added JARs or other data.

The retrieved directory can be used as a classpath:

```xml
<path id="test.libs.from.dir">
    <fileset dir="${build.dir}/test-libs">
        <include name="*.jar"/>
    </fileset>
</path>
```

Do not use both `cachepath` and `retrieve` for the exact same purpose if the project only needs one classpath approach. Choose one primary approach:

- **`cachepath`:** fewer file copies, ideal when Ant runs tests directly inside the project.
- **`retrieve`:** needed when an external tool or downstream pipeline expects a concrete directory of JARs.

Some projects keep both for distinct needs; when doing so, clearly document which classpath serves compilation/testing and which output serves distribution.

## 9. Ivy Caching Mechanics and CI Impact

Caching speeds up dependency downloads, yet it can also mask missing repository configurations or cause differences between fresh machines and machines that have built many times.

### 9.1. Three Environments to Distinguish

| Scenario | Common Issue | Control Measure |
| --- | --- | --- |
| Dev machine with warm cache | Fast resolve; may still succeed when network is down | Do not treat a local cache as proof that all machines can resolve |
| Fresh CI runner | Must download metadata and artifacts from repository | Ensure HTTPS/proxy/certificates and pinned versions are configured |
| CI runner with restored cache | Faster, but may hold artifacts from other runs | Key caches by toolchain/policy; prevent untrusted writes |

`ant clean` in this example **does not delete the Ivy cache**. That is intentional: a clean build clears intermediate project outputs, while dependency caches are managed separately. To prove a project does not rely on a personal machine's cache, test on a fresh runner/checkout with an explicit cache policy.

### 9.2. Resolving Dependencies Does Not Mean Arbitrary Artifacts Are Safe

Dependencies from repositories are **external inputs**; if a library is used in tests, its classes execute inside the test runner's JVM. Consider:

- Repository sources and who can publish or update artifacts.
- Direct and transitive dependency versions.
- Checksum, signature, or trusted-proxy verification policies.
- Whether dynamic or `SNAPSHOT` revisions are allowed.
- Permissions granted to the test job (files, network, secrets).

Never grant release credentials to a test step executing unapproved code or dependencies. Maven Central is a common distribution source, but a successful resolve **is not proof that a library is secure or compliant with project policy**.

### 9.3. Should the `lib` Directory Be Committed?

When using Ivy, you normally **do not need to commit copies of every JAR retrieved by Ivy**. Commit the dependency descriptors and settings, and let CI resolve/retrieve them.

Exceptions may apply to projects operating in fully air-gapped networks or maintaining internal artifact storage policies. In such cases, document **the trusted source of each JAR, its digest, version, and update process**. Avoid both committing manual JARs to `lib/` and having Ivy retrieve overwrite them without clear file-ownership rules.

## 10. Improving Reproducibility of Test Builds

A practice project can pass today yet lack long-term reproducibility. To ensure the same revision produces consistent dependency results when re-run, control the following points.

### 10.1. Avoid Dynamic Versions for Releases

Do not use `rev="latest.integration"` or patterns that automatically pull the newest release for release-branch tests if repeatability is required. When the repository updates, tests may pull a different library even though source code did not change.

Prefer explicit versions and a dedicated dependency upgrade workflow. When upgrading, review API changes, dependency trees, and test behavior.

### 10.2. Controlling Transitive Dependencies

A single direct dependency can pull in many others. Ivy has **conflict management** and resolution rules for duplicate modules at differing versions; if two branches require two versions, check which one gets selected.

You can generate a report with an Ivy task after resolving:

```xml
<target name="report-dependencies" depends="resolve-test">
    <mkdir dir="${build.dir}/ivy-report"/>
    <ivy:report conf="test"
                todir="${build.dir}/ivy-report"/>
</target>
```

Reports show selected versions, transitive dependencies, and revisions evicted due to conflicts. Depending on desired reproducibility, projects can maintain an approved version list, override rules, or dedicated lock/validation policies. Ivy models the graph, but **do not assume every Ivy setup provides an immutable lockfile by default like some other build tools**.

### 10.3. Pinning Resolvers and Toolchains

A reliable CI setup typically pins:

```text
Git revision
  + build.xml
  + ivy.xml
  + ivysettings.xml
  + Ant version
  + Ivy version
  + JDK version
  + repository policy
  + artifact versions/checksums
  = controlled dependency + test environment
```

Changing the JDK, Ivy, resolver, or repository-served POM can alter resolution or test behavior even without touching Java sources. Recording environment metadata in CI logs helps diagnose differences between runs.

### 10.4. Keeping Test Libraries Out of the Product

Never bundle the entire test classpath into the application JAR. In our example, `package` packages only `classes.main`. When packaging larger applications, explicitly classify:

- Which runtime dependencies must ship alongside the application.
- Which compile-only dependencies are already provided by the deployment environment.
- Which test-only dependencies must never appear in releases.

Ivy configurations help model dependency groups; accurate packaging still depends on configuring `fileset`, `basedir`, and JAR/archive creation in Ant.

## 11. Common Errors and Root-Cause Analysis

### 11.1. Ivy Tasks Not Recognized

Example log:

```text
Problem: failed to create task or type ivy:resolve
```

Common causes: Ivy JAR is missing from Ant's classpath, `<taskdef>` specifies the wrong resource/URI, or the Ant command lacks `-lib`.

Checklist: inspect the Ivy JAR path, the `ant -lib ...` command, and the registration:

```xml
<taskdef resource="org/apache/ivy/ant/antlib.xml"
         uri="antlib:org.apache.ivy.ant"/>
```

If relying on `~/.ant/lib`, remember that a fresh CI runner might not have that file. Explicit configuration via `-lib` or a pinned container image is usually easier to maintain.

### 11.2. Unable to Resolve JUnit

Example error content:

```text
unresolved dependency: junit#junit;4.13.2
```

Checklist:

1. Are the revision and coordinates in `ivy.xml` accurate?
2. Does `ivysettings.xml` select the intended resolver?
3. Is Maven Central or the mirror reachable from Ant's JVM?
4. Are there proxies, internal TLS certificates, or firewall rules blocking traffic?
5. Does the chosen repository host both the POM and JAR at the expected paths?

Distinguish **missing artifact** from **unreachable repository**. Do not blindly wipe the cache before reading resolver logs; that can worsen symptoms without fixing the root cause.

### 11.3. Test Compilation Cannot Find `org.junit`

```text
package org.junit does not exist
```

Ivy may have resolved successfully, yet the test `<javac>` fails to reference `ivy.test.path`. Check that `<classpath>` in `compile-test` includes:

```xml
<classpath>
    <pathelement location="${classes.main}"/>
    <path refid="ivy.test.path"/>
</classpath>
```

Also verify that the resolved configuration is `test` rather than accidentally resolving `compile`, which does not include JUnit.

### 11.4. `JUnitCore` Missing When Running Tests

```text
Could not find or load main class org.junit.runner.JUnitCore
```

Usually caused by `<java>`'s classpath omitting the JUnit JAR even if compilation used a different classpath. Do not fix only the compile classpath. The JVM **executing tests** needs `classes.main`, `classes.test`, and `ivy.test.path`.

### 11.5. `NoClassDefFoundError` for Hamcrest

With JUnit 4, an error referencing `org/hamcrest/...` indicates a missing transitive dependency at runtime, an incomplete classpath, disabled transitivity, or mismatched JARs.

Inspect `ivy:report` or the actual artifact list in `ivy:cachepath`, and check `transitive`, configuration mappings, and POMs. Do not work around this by dropping a random Hamcrest JAR into a personal directory while ignoring the dependency graph descriptor.

### 11.6. Tests Run, Yet Failures Do Not Fail Ant

If `<java>` omits `failonerror="true"`, Ant may ignore non-zero exit codes instead of halting the build. Correct pattern for mandatory steps:

```xml
<java classname="org.junit.runner.JUnitCore"
      fork="true"
      failonerror="true">
    <!-- classpath + test class arg -->
</java>
```

Run a test with an intentionally failing assertion to prove CI actually fails when tests fail. Never assume a log line saying "FAILURES" is enough if the orchestrating process still exits `0`.

### 11.7. Application JAR Contains Test Libraries

If `package` uses `<fileset dir=".">` or copies all of `build/`, test files can leak into the archive. The fix is choosing a **packaging root containing only production code** and inspecting release entries:

```bash
jar tf dist/calculator.jar
```

Separating main and test class outputs from the start reduces the risk of shipping tests or JUnit into production artifacts.

### 11.8. `ivy:retrieve` Causes Collisions or Retains Stale JARs

If filenames come from `[artifact]-[revision].[ext]` and multiple organisations share identical artifact names, collisions occur. Without `sync` into an isolated directory, old JARs can linger and enter the classpath.

Add `[organisation]` to the pattern or use `ivy:cachepath` so Ivy builds the classpath directly from the resolved graph. When using `retrieve`, manage the destination directory as generated output and establish clear cleanup rules.

## 12. Comparing Ivy, Maven, and Manual JAR Copying

| Criterion | Manual JAR Copy | Ivy + Ant | Maven / Gradle |
| --- | --- | --- | --- |
| Dependency descriptor | Filenames in `lib` | `ivy.xml` | POM / build script |
| Transitive resolution | Handled manually by user | Handled by Ivy via metadata | Built into build tool |
| Custom Ant target orchestration | Yes, with manual libraries | **Keeps existing `build.xml`** | Requires adopting another tool's build model |
| Maven repositories | Download/copy separately | Ivy resolvers like `ibiblio` | Built-in resolvers |
| Test classpath | List JARs manually | `ivy:cachepath` or `retrieve` | Generated per configuration |
| Migration cost for Ant projects | Low initially, grows costly to maintain | Add descriptors/settings | May require restructuring the build |
| Version/transitivity governance | Manual | Ivy policies | Tool-specific mechanisms |

Ivy fits well when a project **already builds with Ant** and wants to preserve existing targets while managing test libraries by coordinates and repositories. If a system already uses Maven/Gradle as its primary dependency source, introducing Ivy separately could create **two competing dependency definitions** and should be evaluated carefully before adoption.

## 13. Extension Exercises

### Exercise 1 — Running Tests from a Fresh Workspace

Set up the sample project layout, supply a verified Ivy JAR, and run:

```bash
ant -lib tools/ivy-2.5.3.jar ci-test
```

Observe the resolve target, test classpath, and `build/junit-console.txt`. Answer: if you delete `build/` while keeping the Ivy cache, does Ivy need to re-download the JUnit JAR? Under what conditions would it re-read metadata or contact the repository?

### Exercise 2 — Identifying Transitive Dependencies

After resolving `test`, generate the report:

```bash
ant -lib tools/ivy-2.5.3.jar report-dependencies
```

To run this command, add the `report-dependencies` target from Section 10.2 to `build.xml`. Open the report and identify the direct JUnit dependency alongside selected transitive modules. Set `transitive="false"` on the JUnit dependency in a test copy, and explain why tests can fail with missing classes even though the JUnit JAR is present.

### Exercise 3 — Using `retrieve` Instead of `cachepath`

Add the `retrieve-test-libs` target from Section 8 and invoke:

```bash
ant -lib tools/ivy-2.5.3.jar retrieve-test-libs
```

Inspect `build/test-libs`. Update the pattern to include `[organisation]`, and explain its benefit when two artifacts share the same name and revision. Discuss the pros and cons of `cachepath` versus `retrieve` in CI.

### Exercise 4 — Catching Failures at the Right Stage

Change JUnit's `rev` to a non-existent revision in a copy of the configuration. Run `ci-test` and verify Ant stops at the resolve step before running JUnit. Restore the valid revision and introduce a failing assertion. At which two distinct stages of the pipeline do these two errors occur?

### Exercise 5 — Keeping JUnit Out of the Release JAR

Run:

```bash
ant -lib tools/ivy-2.5.3.jar release
jar tf dist/calculator.jar
```

Verify that `Calculator.class` is present while `CalculatorTest.class` and `org/junit` classes are absent from the JAR. If you later need to package runtime dependencies for the application, what new configuration should you design and how would the `package` step change?

### Exercise 6 — Designing a Real-World Pipeline

For an Ant project with many test classes running on a CI server without public internet access, design:

- A resolver pointing to an approved internal mirror.
- How the Ivy JAR is provisioned and pinned for runners.
- Direct dependency versions and transitive rules.
- A caching or `retrieve` strategy suited for the runner.
- Clean/test commands and failure handling when dependencies are unavailable.
- Verification that the release JAR carries no test dependencies.

The goal is not merely "it works on my laptop," but a **build pipeline with explainable inputs and outputs** that stays maintainable across team members and runners.

## References

- Apache Ivy — [Official documentation](https://ant.apache.org/ivy/history/latest-milestone/index.html): Ivy guide, module descriptors, settings, resolvers, and Ant tasks.
- Apache Ivy — [Ivy file](https://ant.apache.org/ivy/history/latest-milestone/ivyfile.html): `info`, `configurations`, `dependencies`, and configuration mappings.
- Apache Ivy — [Ivy settings](https://ant.apache.org/ivy/history/latest-milestone/settings.html): resolver selection and resolution configuration.
- Apache Ivy — [resolve task](https://ant.apache.org/ivy/history/latest-milestone/use/resolve.html), [cachepath task](https://ant.apache.org/ivy/history/latest-milestone/use/cachepath.html), and [retrieve task](https://ant.apache.org/ivy/history/latest-milestone/use/retrieve.html): core Ant tasks used here.
- Apache Ivy — [ibiblio resolver](https://ant.apache.org/ivy/history/latest-milestone/resolver/ibiblio.html): accessing Maven-layout repositories.
- Apache Ant — [Taskdef task](https://ant.apache.org/manual/Tasks/taskdef.html), [Javac task](https://ant.apache.org/manual/Tasks/javac.html), [Java task](https://ant.apache.org/manual/Tasks/java.html): loading custom tasks, compiling, and running JUnit in a forked JVM.
- JUnit 4 — [Documentation](https://junit.org/junit4/): `@Test`, assertions, and the `JUnitCore` runner.

**Key takeaway:** Ivy adds **library declaration and resolution** to existing Ant builds. A maintainable test chain is: **load Ivy → choose resolver → resolve `test` → build classpath → compile main and test separately → run JUnit and fail on errors → package only production code after tests pass**. When versions, repositories, caches, and toolchains are controlled, this workflow behaves consistently across developer machines and CI.
