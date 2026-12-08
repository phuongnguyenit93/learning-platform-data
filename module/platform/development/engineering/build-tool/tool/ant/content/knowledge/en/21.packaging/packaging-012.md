# Verifying Packaged Artifacts with a Standalone Test Run

After Ant produces a JAR or distribution directory, you should verify the packaged artifact itself by executing it in a separate process. The goal is to confirm the artifact can start up and perform a representative function when invoked in a manner close to end users or the deployment environment.

A standalone test run differs from running tests against classes in `build/classes`. It must execute the built JAR or distribution, together with its manifest and distributed runtime dependencies. Run it in a dedicated working directory with clearly prepared test inputs, then inspect the exit code and output results.

Basic flow:

~~~text
Compile + process resources
             |
             v
      Package JAR/distribution
             |
             v
       Prepare test workspace
             |
             v
  Launch artifact in separate JVM
             |
             v
  Capture exit code / stdout / stderr
             |
             v
  Verify representative functional output
             |
       +-----+-----+
       |           |
      Pass        Fail
       |           |
       v           v
  Allow next    Halt pipeline and keep report
  step
~~~

## 1. Why Test the Packaged Artifact?

Unit tests typically run against a build-constructed classpath. They are great for verifying individual classes and internal logic, but they do not prove the final JAR contains everything needed to run independently.

A post-packaging test run can catch defects unit tests miss:

- Manifest missing `Main-Class` or declaring the wrong class name.
- Resources missing from the JAR or placed at the wrong path.
- Runtime dependencies not copied into the distribution.
- Manifest `Class-Path` referencing wrong JAR names or locations.
- Application inadvertently relying on files present on the developer machine but missing from the artifact.
- Code resolving relative paths against the working directory that breaks when launched from another directory.
- Bytecode or libraries incompatible with the target JDK.
- Incorrect startup configuration, command-line arguments, or file permissions.

Thus, a standalone test run serves as an artifact-level smoke test: it exercises the minimal end-to-end path from the distribution files to an observable result.

## 2. What Defines a Standalone Test Run?

A genuinely standalone test run should satisfy these conditions:

1. The artifact was produced by the package target.
2. The test process runs independently without sharing a JVM with Ant.
3. The launch command points to the actual JAR or distribution directory.
4. The runtime classpath comes from the artifact and distributed dependencies, not implicitly from `build/classes`.
5. The working directory is explicitly set and separated from source directories.
6. Test inputs are prepared separately with concrete expected outputs.
7. Ant captures the exit code, stdout/stderr, and verifies the output.
8. If verification fails, the smoke-test target fails the build.

For example, with an executable JAR, the launch command should mirror:

~~~bash
java -jar dist/application.jar --input input.txt --output result.txt
~~~

This command relies on the JAR's `Main-Class` and manifest `Class-Path`. Do not add `build/classes` to the classpath, as doing so can mask missing classes or resources inside the JAR.

If the application is not an executable JAR, invoke its entry point using the distribution classpath built strictly from actually distributed files. The objective remains testing the artifact as a complete deliverable.

## 3. Preparing the Distribution Before Running

Suppose the application has this layout:

~~~text
project/
├── build.xml
├── src/
│   └── main/
│       ├── java/
│       │   └── com/example/Main.java
│       └── resources/
│           └── app.properties
├── src/smoke/
│   └── input.txt
├── lib/runtime/
│   └── runtime-library.jar
└── dist/
    ├── application.jar
    └── lib/
        └── runtime-library.jar
~~~

The package target should create the JAR, copy runtime dependencies, and set an appropriate manifest. Example:

~~~xml
<property name="classes.dir" location="build/classes"/>
<property name="dist.dir" location="dist"/>
<property name="runtime.lib.dir" location="lib/runtime"/>
<property name="app.version" value="1.0.0"/>

<target name="copy-runtime-libs">
    <mkdir dir="${dist.dir}/lib"/>
    <copy todir="${dist.dir}/lib">
        <fileset dir="${runtime.lib.dir}">
            <include name="*.jar"/>
        </fileset>
    </copy>
</target>

<target name="package" depends="compile,copy-runtime-libs">
    <jar destfile="${dist.dir}/application-${app.version}.jar"
         basedir="${classes.dir}">
        <manifest>
            <attribute name="Main-Class" value="com.example.Main"/>
            <attribute name="Implementation-Version" value="${app.version}"/>
            <attribute name="Class-Path" value="lib/runtime-library.jar"/>
        </manifest>
    </jar>
</target>
~~~

The example assumes `runtime-library.jar` is the sole dependency and sits in `lib/runtime`. If there are multiple dependencies, manifest `Class-Path` must list the exact JARs copied into the distribution. In projects using a dependency resolver, derive both the compile classpath and runtime list from the same resolution result so the two lists never drift.

If the application has no external dependencies, omit `copy-runtime-libs` and `Class-Path`. If the application uses a different distribution layout, the smoke test must run against the exact layout end users receive.

## 4. Creating a Smoke Test Target with `<java>`

Ant's `<java>` task can launch a Java class or executable JAR. To test the artifact in a separate JVM, set `fork="true"`. For JARs with `Main-Class`, use the `jar` attribute.

The example below assumes the application accepts `--input` and `--output`, reads `input.txt`, writes output to `result.txt`, and returns exit code 0 on success:

~~~xml
<property name="smoke.work.dir" location="build/smoke/work"/>
<property name="smoke.report.dir" location="build/reports/smoke"/>
<property name="app.jar" location="dist/application-1.0.0.jar"/>

<target name="smoke-test" depends="package">
    <!-- Start each run with clean workspace and report directories. -->
    <delete dir="${smoke.work.dir}"/>
    <delete dir="${smoke.report.dir}"/>
    <mkdir dir="${smoke.work.dir}"/>
    <mkdir dir="${smoke.report.dir}"/>

    <!-- Stage input fixture. -->
    <copy file="src/smoke/input.txt"
          tofile="${smoke.work.dir}/input.txt"/>

    <!-- Run the packaged JAR itself in a separate JVM. -->
    <java jar="${app.jar}"
          fork="true"
          dir="${smoke.work.dir}"
          failonerror="false"
          resultproperty="smoke.exit"
          output="${smoke.report.dir}/stdout.log"
          error="${smoke.report.dir}/stderr.log"
          timeout="30000">
        <arg value="--input"/>
        <arg value="input.txt"/>
        <arg value="--output"/>
        <arg value="result.txt"/>
    </java>

    <!-- Check process exit code. -->
    <condition property="smoke.exit.ok">
        <equals arg1="${smoke.exit}" arg2="0"/>
    </condition>
    <fail unless="smoke.exit.ok"
          message="Packaged application failed; exit code=${smoke.exit}. See smoke reports."/>

    <!-- Check that expected output file was created by the application. -->
    <available file="${smoke.work.dir}/result.txt"
               type="file"
               property="smoke.result.exists"/>
    <fail unless="smoke.result.exists"
          message="Smoke test did not create result.txt"/>

    <!-- Check that output contents contain the expected success marker. -->
    <loadfile property="smoke.result"
              srcFile="${smoke.work.dir}/result.txt"/>
    <condition property="smoke.result.ok">
        <contains string="${smoke.result}"
                  substring="EXPECTED_RESULT"/>
    </condition>
    <fail unless="smoke.result.ok"
          message="Smoke test output does not contain the expected result"/>
</target>
~~~

In this example:

- `fork="true"` launches the application in a separate JVM process.
- `jar` points directly to the packaged artifact.
- `dir` sets the application's working directory to `build/smoke/work`.
- `resultproperty` captures the process exit code.
- `failonerror="false"` lets Ant proceed to inspect the exit code and emit a custom message.
- `output` and `error` capture stdout/stderr for failure diagnostics.
- `timeout` bounds execution time so a hung smoke test cannot block indefinitely.
- `<available>` verifies the output file exists.
- `<loadfile>` and `<contains>` verify the output contains the expected marker.

Replace `EXPECTED_RESULT` with a stable string actually produced by the application. A smoke test should verify a meaningful outcome, not merely that the process launched.

A forked `<java>` task uses the Java executable matching Ant's environment by default. To test against a different JDK than the one running Ant, specify the executable via the task's `jvm` attribute and ensure that JDK is installed on the agent.

## 5. Why Use a Dedicated Working Directory?

An application may read or write files via relative paths. If a smoke test runs from the repository root, it might inadvertently pick up local config files or data present on the developer machine, yielding results different from when users run the distribution.

Setting `dir` on `<java>` simulates an isolated execution environment:

~~~text
project/
├── src/
├── build/
│   ├── classes/
│   ├── reports/
│   └── smoke/
│       └── work/
│           ├── input.txt
│           └── result.txt
└── dist/
    ├── application.jar
    └── lib/
~~~

Here, the application sees only the smoke working directory and the distribution via the provided paths. It does not execute out of `build/classes` and does not depend on source folders.

Clean the old smoke workspace before every run. Otherwise, leftover output files from a previous run could trick a new test into thinking the application succeeded. Input fixtures should also be copied from a fixed location so every run gets identical inputs.

## 6. Verifying Resources Inside the Artifact

A standalone run should actually exercise packaged resources. For example, the application might read `/app.properties` from the classpath for default settings.

Java code:

~~~java
import java.io.InputStream;
import java.util.Properties;

public final class Main {
    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        try (InputStream input = Main.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IllegalStateException("app.properties is missing from the JAR");
            }
            properties.load(input);
        }

        System.out.println("APP_NAME=" + properties.getProperty("app.name"));
        // Continue with the application's command-line operation.
    }
}
~~~

If the resource is missing from the JAR or at the wrong path, the application fails at runtime. This is precisely the kind of defect that running classes from `build/classes` can hide if the resource exists in the compiler output folder yet was omitted during packaging.

You can add an assertion checking stdout:

~~~xml
<loadfile property="smoke.stdout"
          srcFile="${smoke.report.dir}/stdout.log"/>
<condition property="smoke.stdout.ok">
    <contains string="${smoke.stdout}"
              substring="APP_NAME=Sample"/>
</condition>
<fail unless="smoke.stdout.ok"
      message="Packaged resource was not loaded as expected"/>
~~~

If stdout is large or contains variable data, assert a stable marker or have the application write structured output to a dedicated file. Avoid full-log comparisons if timestamps, paths, or host info vary across runs.

## 7. Verifying Runtime Dependencies of the Distribution

A JAR may declare `Main-Class` and still fail to run if external dependencies are missing. There are two common distribution approaches:

1. Copy runtime JARs into a folder alongside the application JAR and declare manifest `Class-Path`.
2. Build a dependency-bundled archive (fat/uber JAR) using a packaging workflow designed for that purpose.

With the first approach:

~~~text
dist/
├── application.jar
└── lib/
    ├── logging-api.jar
    └── json-core.jar
~~~

The application JAR's manifest must reference those exact files, e.g.:

~~~text
Class-Path: lib/logging-api.jar lib/json-core.jar
~~~

Running the smoke test with `java -jar dist/application.jar` tests whether the launcher reads the manifest and locates the dependencies. If a JAR is missing or a name in `Class-Path` is wrong, the application fails when loading classes.

If a test uses an Ant `classpath` combining `build/classes` and every library in `lib`, it might pass even when the distribution is missing a JAR. Therefore, when testing packaged deliverables, run the JAR strictly via its manifest or the installed distribution classpath—never borrow internal build classpaths.

## 8. Inspecting JAR Structure Before or After Running

You can use the JDK `jar` tool to list entries:

~~~bash
jar tf dist/application.jar
~~~

Minimal checks:

- Entry-point class resides at the expected path, e.g., `com/example/Main.class`.
- Required resources appear at expected paths.
- Manifest exists at `META-INF/MANIFEST.MF`.
- No test classes, logs, temp files, or unintended secrets are included.

To inspect the manifest, run:

~~~bash
jar xf dist/application.jar META-INF/MANIFEST.MF
cat META-INF/MANIFEST.MF
~~~

Inspecting the archive is a supporting step. Running the artifact remains essential because only execution verifies the launcher, class loading, resource loading, and minimal runtime behavior.

## 9. Verifying Library JARs Without `Main-Class`

Not every JAR is an application executable via `java -jar`. A library JAR typically omits `Main-Class`; its purpose is to be consumed by another application.

For a library, build a small smoke-test consumer inside test sources or a dedicated directory. Compile the consumer using a classpath consisting solely of the packaged JAR and distributed dependencies:

~~~text
build/smoke/
├── consumer-src/
│   └── LibrarySmoke.java
├── consumer-classes/
└── lib/
    └── library-under-test.jar
~~~

Example consumer:

~~~java
import com.example.library.PublicApi;

public class LibrarySmoke {
    public static void main(String[] args) {
        String result = new PublicApi().greet("Ant");
        if (!"Hello, Ant".equals(result)) {
            throw new AssertionError("Unexpected library result: " + result);
        }
        System.out.println("LIBRARY_SMOKE_OK");
    }
}
~~~

An Ant target can compile the consumer and run it with a classpath referencing the distribution JARs:

~~~xml
<target name="smoke-library" depends="package">
    <mkdir dir="build/smoke/consumer-classes"/>
    <javac srcdir="build/smoke/consumer-src"
           destdir="build/smoke/consumer-classes"
           includeantruntime="false">
        <classpath>
            <pathelement location="dist/library-under-test.jar"/>
            <fileset dir="dist/lib">
                <include name="*.jar"/>
            </fileset>
        </classpath>
    </javac>

    <java classname="LibrarySmoke"
          fork="true"
          failonerror="true">
        <classpath>
            <pathelement location="build/smoke/consumer-classes"/>
            <pathelement location="dist/library-under-test.jar"/>
            <fileset dir="dist/lib">
                <include name="*.jar"/>
            </fileset>
        </classpath>
    </java>
</target>
~~~

In this case, the consumer class serves as the test driver; the library is loaded from the packaged JAR in `dist`, not directly from production classes in `build/classes`. When testing public APIs and runtime dependencies, keep the consumer classpath identical to how users consume the library.

## 10. Checking Results via Exit Code and Output

A reliable smoke test checks multiple outcome signals:

| Signal | What to Confirm |
|---|---|
| Process startup | JVM locates the executable JAR or entry point |
| Exit code | 0 when the test operation succeeds per CLI contract |
| Stdout/stderr | Diagnostic logs present, free of unexpected errors |
| Output file or response | Representative action produced real output |
| Result content | Output matches expected marker or value |
| Execution time | Completes within timeout limit |

Do not merely check that the process did not crash immediately. An application may exit with 0 without performing the expected work; hence output verification is essential. Conversely, if a CLI is designed to return non-zero for a valid business condition, the smoke test must use a scenario with an explicit exit-code contract.

For server applications, a smoke run may need to launch the server in a separate process, wait for a port or endpoint to become ready, send a request, and verify the response before shutting down the server. Do not rely solely on the process staying alive, since a server may hang or fail to bind a port. Use an isolated test port and explicit process cleanup after the test to avoid leaking processes on CI agents.

## 11. Integrating the Smoke Test into the Build Flow

Once the `smoke-test` target works independently, wire it into package validation/verify targets:

~~~xml
<target name="verify-package" depends="smoke-test"/>

<target name="release-ready" depends="verify-package">
    <echo message="Packaged application passed the smoke test"/>
</target>
~~~

The CI pipeline can invoke:

~~~bash
ant clean release-ready
~~~

The dependency graph ensures compilation, packaging, and smoke testing complete before `release-ready` runs. If the smoke test fails, Ant stops dependent targets and CI reports failure.

You can keep `package` separate from `smoke-test` so developers can build a JAR quickly when needed. Official release or CI targets should invoke the composite target with smoke testing so artifacts are verified before publishing.

A sound rule is to build the artifact once, test that exact artifact, and promote the same artifact to publish/deploy. Avoid rebuilding another JAR after a passing smoke test, as the newly rebuilt output would go untested.

## 12. Testing in a Production-Like Environment

A standalone test run yields greater value when the test environment resembles the target environment:

- Use a supported JDK/runtime.
- Use the exact distribution directory layout.
- Provide required environment variables and system properties.
- Use test configuration instead of production configuration with secrets.
- Grant minimal required file/network permissions.
- Do not depend on files outside the distribution unless explicitly specified as environmental dependencies.
- Log the artifact version, JDK, and test configuration.

If the application supports multiple Java versions, you can run the same artifact across each supported runtime. This differs from recompiling per JDK: the goal is to verify one specific artifact operates across runtimes covered by your release policy.

For production settings, never use real credentials or live endpoints in smoke tests. Use fixtures, sandboxes, or controlled test services so testing cannot impact live systems.

## 13. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `no main manifest attribute` | JAR lacks `Main-Class` | Check nested `<manifest>` or input manifest file |
| `Could not find or load main class` | Wrong `Main-Class` name or missing class entry | Compare manifest against `jar tf` entries |
| `NoClassDefFoundError` | Missing runtime dependency or wrong manifest `Class-Path` | Check `dist/lib` and manifest paths |
| Resource not found | Resource omitted from package or wrong path | Check entries in JAR and resource API calls |
| Works locally but smoke test fails | Local run used files/classpath outside distribution | Run the exact JAR in a separate working directory and check dependencies |
| Non-zero exit code | Application returned error or lacked config/input | Inspect stderr/stdout and check fixtures, args, and environment |
| Exit code 0 but wrong output | Only checked process status, not functional output | Add assertions on output file/response/marker |
| Test reads stale file | Workspace not cleaned before run | Delete and recreate smoke workspace before copying fixtures |
| Test hangs | Application waits for input or server does not exit | Configure timeout and define clear termination criteria |
| Build agent retains process after test | Application spawned background process | Use synchronous process execution or explicit process cleanup |
| Artifact fails on Java version | Smoke-test runtime differs from target Java | Run with target JDK/runtime and log version |
| No report on failure | Report directory missing or process wrote no output | Create directory beforehand, capture stdout/stderr, and archive CI artifacts |

On failure, check in order: does the JAR exist, is the manifest right, are dependencies present, did the process launch, what is the exit code, what errors appear in logs, and was expected output generated. Never ignore failures just to let the pipeline proceed.

## 14. Procedure for Performing a Standalone Test Run

A practical workflow may include:

1. Run a clean build and produce the JAR/distribution.
2. Perform a quick check of the archive and manifest.
3. Create an isolated working directory for the smoke test.
4. Copy input fixtures and test configuration into the workspace.
5. Launch the artifact in a separate JVM the way end users run it.
6. Configure a timeout and capture stdout/stderr.
7. Verify the exit code.
8. Verify output exists and contains expected contents.
9. Archive logs/reports as CI artifacts.
10. Allow publish/deploy only when the smoke test passes.

Smoke tests should be small, deterministic, and fast. Pick one critical representative path of the product—for instance, reading config, processing sample input, and writing output. Deeper checks belong in unit tests, integration tests, or acceptance tests; avoid turning a smoke test into a slow, hard-to-maintain test suite.

## Conclusion

Verifying a packaged artifact with a standalone test run means executing the built JAR or distribution in a separate JVM process with a controlled working directory and inputs, then asserting both exit code and real output. For executable JARs, Ant's `<java jar="..." fork="true">` simulates `java -jar`; for library JARs, compile and run a small consumer using only the distribution artifacts. Avoid using `build/classes` as the runtime classpath, verify dependencies and resources from the actual distribution bundle, capture logs/reports, enforce a timeout, and wire the smoke test into the gate before publish/deploy to catch packaging defects early.