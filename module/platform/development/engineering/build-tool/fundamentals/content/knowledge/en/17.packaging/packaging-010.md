# Inspecting Artifact Contents and Smoke-Testing Packaged Products

A Java project compiling cleanly does not guarantee the release product is ready. Source code may run fine in an IDE or on Gradle/Maven's classpath while the final artifact still lacks classes, resources, dependencies, a manifest, or launch configuration. A JAR may be built yet fail to run with `java -jar`; a WAR may lack needed libraries; a distribution ZIP may have the wrong directory layout or scripts without execute permissions.

Therefore, packaging workflows need two checks: **inspecting artifact contents** and **smoke-testing the packaged product itself**. These two activities verify different things:

- Content inspection verifies the archive has the right files, metadata, classes, resources, and dependencies.
- Smoke testing verifies the artifact can start up and perform a core behavior in an environment close to how users will run it.

Builds that only check source sets or run tests on the development classpath can miss packaging bugs. Testing the generated artifact catches defects that appear specifically at the boundary between build and runtime.

## 1. Why Inspect Artifacts After Packaging?

During development, applications are often launched from an IDE or via a task like `run`. Those tools construct a full classpath directly from class directories, resources, and resolved dependencies. During packaging, plugins follow different rules: which files enter the archive, how the manifest is written, whether dependencies are included, and how resources are merged.

Some bugs only surface inside the packaged artifact:

- JAR lacks `Main-Class` or declares the wrong main class name.
- JAR contains the main class but lacks a required resource.
- A dependency present on the IDE's runtime classpath is missing from the distribution.
- `META-INF/services` files were overwritten while building a fat JAR.
- WAR lacks required libraries or configuration in `WEB-INF`.
- Archive has the right filename yet contains the wrong version or classifier.
- Launch script hard-codes an absolute path from the build machine.
- Configuration files or certificates were omitted from the product.
- Artifact was corrupted during upload, copy, or publish.

General verification flow:

```text
Source + dependencies + build configuration
                  |
                  v
             Compile / test
                  |
                  v
               Package
                  |
                  v
           JAR / WAR / ZIP
                  |
          +-------+-------+
          |               |
          v               v
   Inspect contents   Run smoke test
          |               |
          +-------+-------+
                  |
                  v
        Artifact acceptance gate
                  |
                  v
            Publish / deploy
```

Only publish or deploy after product-appropriate checks succeed.

## 2. Identify the Artifact to Inspect

Before writing inspection commands, know exactly what product the build creates and where it lives.

| Product Type | Format | Contents Usually Verified |
|---|---|---|
| Library JAR | `.jar` | Public classes, resources, metadata, version, and dependency declarations |
| Executable JAR | `.jar` | `Main-Class`, entry-point class, resources, and runtime dependencies |
| Fat/uber JAR | `.jar` | Application and dependency classes, service descriptors, merged resources, licenses/notices |
| WAR | `.war` | `WEB-INF/classes`, `WEB-INF/lib`, web config, and static resources |
| Distribution ZIP/TAR | `.zip`, `.tar`, `.tar.gz` | Directory tree, launch scripts, dependency JARs, config, and file permissions |
| Container image | OCI/Docker image | Entrypoint, runtime, copied JAR, user, ports, and required config |

Common output locations:

```text
Gradle: build/libs/
Maven:  target/
```

Exact filenames depend on `group`, `artifactId`/project name, version, classifier, extension, and archive configuration. Avoid hard-coding filenames in pipelines when the build tool can expose an output provider or property.

## 3. Verifying Archive Integrity

Before inspecting contents, confirm the file exists, has a reasonable size, and can be read by archive tools.

### 3.1. Checking File Existence and Size

Linux/macOS:

```bash
ls -lh build/libs/application.jar
```

Windows PowerShell:

```powershell
Get-Item .\build\libs\application.jar |
    Select-Object FullName, Length, LastWriteTime
```

If the file is missing, check the packaging task, archive name, and output directory. If the file has zero size or is unusually small, the task may have failed mid-way or the artifact was not fully written.

### 3.2. Checking ZIP/JAR/WAR Structure

JAR and WAR files are based on the ZIP format. Check them with JDK `jar`:

```bash
jar --list --file build/libs/application.jar
```

or with `unzip`:

```bash
unzip -t build/libs/application.jar
```

`jar --list` displays entries; `unzip -t` tests archive structure and entry CRCs. A readable archive can still hold wrong contents, so this step only verifies structural integrity at the archive level.

For ZIP distributions:

```bash
unzip -l build/distributions/application.zip
unzip -t build/distributions/application.zip
```

On Windows, you can use `tar -tf` if supported by your system version, or an appropriate ZIP utility.

## 4. Inspecting JAR Contents

### 4.1. Listing Classes and Resources

```bash
jar tf build/libs/application.jar
```

An example minimal application JAR might contain:

```text
META-INF/
META-INF/MANIFEST.MF
com/example/Application.class
com/example/service/OrderService.class
application.properties
```

Check key entries:

- Is the entry-point class present under the right package?
- Are required classes inside the archive?
- Were config resources and templates packaged?
- Were test files, `.java` sources, local files, or sensitive data accidentally included?
- Are there unexpected duplicate filenames or suspicious packages?

You can filter listings on Linux/macOS:

```bash
jar tf build/libs/application.jar | grep 'com/example/Application.class'
```

PowerShell:

```powershell
jar tf .\build\libs\application.jar |
    Select-String 'com/example/Application.class'
```

Do not infer valid contents solely from the JAR filename. Verify essential entries against the project's packaging contract.

### 4.2. Inspecting the Manifest

The manifest resides at:

```text
META-INF/MANIFEST.MF
```

Read its contents with:

```bash
unzip -p build/libs/application.jar META-INF/MANIFEST.MF
```

For traditional executable JARs, verify:

```text
Main-Class: com.example.Application
```

If `Class-Path` is present, verify every referenced URL points to a file distributed at the matching relative location. If the JAR was produced by a framework like Spring Boot, the manifest may specify a custom loader class and `Start-Class` attribute; understand that framework's executable archive format rather than expecting a minimal manifest.

### 4.3. Checking Version and Metadata

The manifest may contain:

```text
Implementation-Title: Example Application
Implementation-Version: 2.4.0
Implementation-Vendor: Example Team
```

If the project relies on these attributes to report versions or diagnose runtime issues, confirm they reflect the exact build version. Never put tokens, passwords, private keys, or sensitive internal data in the manifest, since artifact recipients can read it.

### 4.4. Inspecting Classes with `javap`

The JDK provides `javap` to inspect class file structure:

```bash
javap -classpath build/libs/application.jar -public com.example.Application
```

You can confirm the class exists and view its public methods. If deeper bytecode or signature inspection is needed, use options such as `-c`, `-p`, or `-verbose` as appropriate.

`javap` verifies packaged classes. It does not verify all runtime dependencies, system configuration, or application behavior.

## 5. Checking Dependencies and Fat JAR Layout

A standard Java plugin JAR usually contains only project outputs and resources; external dependencies are not copied into the JAR automatically. Understand the artifact type before inspecting it.

### 5.1. Standard JAR

A library JAR normally contains only its own module's classes and resources. Dependencies are described in POM or Gradle Module Metadata when published. Consumer build tools resolve dependencies separately.

When inspecting a standard JAR, do not conclude dependencies are missing merely because no dependency JARs appear inside the archive. Inspect publication metadata and the consumer's runtime classpath.

### 5.2. Fat/Uber JAR

A Fat JAR contains the application's classes/resources alongside dependency contents merged or nested per plugin convention. Check:

- Classes of required libraries are present.
- No duplicate classes cause shadowing or linkage errors.
- `META-INF/services` files were merged properly when multiple libraries register providers.
- Colliding resources are handled under an appropriate strategy.
- Old signatures in `META-INF` were handled when the archive was repackaged.
- Dependency licenses and notices are preserved per distribution requirements.
- Native libraries or external files are packaged/supplied appropriately.

Example entry checks:

```bash
jar tf build/libs/application-all.jar | grep 'META-INF/services'
jar tf build/libs/application-all.jar | grep 'com/example/Application.class'
```

A Fat JAR may store dependencies in a flat layout or as nested archives depending on the plugin. For instance, Spring Boot executable JARs typically put app classes under `BOOT-INF/classes/` and dependency JARs under `BOOT-INF/lib/`; do not apply flat-JAR inspection rules to every archive.

### 5.3. Checking Static Dependencies with `jdeps`

The JDK includes `jdeps` to analyze dependencies at class/package/module level:

```bash
jdeps --summary build/libs/application.jar
```

or:

```bash
jdeps --recursive build/libs/application.jar
```

`jdeps` inspects dependencies referenced by bytecode and can spot unresolved references during static analysis. Output depends on the supplied classpath/module path and does not replace smoke testing. Reflection, service loading, resource lookups, and runtime-determined dependencies may not be fully detected.

## 6. Inspecting a WAR and Web Application Archive

A WAR typically has the layout:

```text
application.war
├── META-INF/
│   └── MANIFEST.MF
├── WEB-INF/
│   ├── classes/
│   │   └── com/example/...
│   ├── lib/
│   │   ├── dependency-a.jar
│   │   └── dependency-b.jar
│   └── web.xml              # May be omitted with modern Servlet configuration
└── index.html               # Example static web resource
```

Check:

- Application classes sit in `WEB-INF/classes/`.
- Bundled dependencies sit in `WEB-INF/lib/`.
- Static resources sit in the proper locations and can be served by the server.
- `web.xml` is present if required by the app; many modern apps use annotations/programmatic configuration and omit this file.
- Container-provided dependencies are not mistakenly packaged under the chosen deployment model.

List the WAR:

```bash
jar tf target/application.war
```

A structurally valid WAR does not prove it deploys cleanly onto a servlet container. Test deployment on a compatible container/version or run an integration test verifying deployment.

## 7. Inspecting a ZIP/TAR Distribution

A distribution typically contains multiple components:

```text
application-2.4.0/
├── bin/
│   ├── application
│   └── application.bat
├── lib/
│   ├── application.jar
│   ├── dependency-a.jar
│   └── dependency-b.jar
├── conf/
│   └── application.yml
└── README.txt
```

Check:

- Are the root directory name and version accurate?
- Are both Unix and Windows scripts present if both platforms are supported?
- Do Unix scripts have the executable bit inside the archive or get installed with appropriate permissions?
- Do scripts point to the JAR and config directory at accurate relative paths?
- Were all runtime dependencies copied?
- Do sample config files contain zero secrets?
- Are temporary files, caches, or unintended test outputs absent?
- Does the README document accurate launch commands and JDK requirements?

A ZIP file can store Unix permissions in external attributes, yet preserving permissions depends on the tools creating and extracting the archive. Test the distribution after extracting it on the target OS.

## 8. Verifying Artifact Checksums and Signatures

When an artifact is copied or published across multiple systems, confirm the received file matches the original built file.

Linux:

```bash
sha256sum build/libs/application.jar
```

macOS:

```bash
shasum -a 256 build/libs/application.jar
```

Windows PowerShell:

```powershell
Get-FileHash .\build\libs\application.jar -Algorithm SHA256
```

Compare SHA-256 hashes of the source file and downloaded file. Checksums detect content modification, though if the checksum comes from the same untrusted source it does not prove provenance. Where publisher authenticity is required, use signing and signature verification workflows.

For signed JARs, verify using:

```bash
jarsigner -verify -verbose -certs application.jar
```

Evaluate the result against certificates, trust policy, timestamps, and JDK warnings. A successful signature verification message does not prove the publisher is the organization users expect if the certificate chain is untrusted or identity has not been verified.

If an archive is shaded or altered after signing, old signatures may become invalid. The right workflow is completing packaging first, then signing the final artifact.

## 9. What Is Smoke-Testing a Packaged Artifact?

A smoke test is a brief check confirming the product can start and perform core behaviors. For Java artifacts, smoke tests should run the exact JAR/WAR/distribution file the pipeline intends to release.

Smoke tests typically verify:

- The JVM can load the entry point.
- The manifest or launch script works.
- Required runtime dependencies are present.
- Resources and configuration are found.
- The application starts cleanly.
- A health endpoint or check command returns the expected result.
- The application shuts down cleanly after testing.

Smoke tests do not replace unit/integration tests. They have a narrow scope focused on the artifact and critical startup paths.

## 10. Running an Executable JAR Directly

For a JAR with manifest `Main-Class` and handled runtime dependencies, run:

```bash
java -jar build/libs/application.jar
```

If the application supports a quick-check mode, pass an argument:

```bash
java -jar build/libs/application.jar --self-test
```

`--self-test` is only an example; the application itself must implement this feature. A good self-test verifies critical startup conditions without mutating production data or causing irreversible side effects.

If the application runs as a server, a smoke test can start the process, wait for the health endpoint to become ready, send a probe request, and stop the process. Enforce timeouts, check exit codes, and clean up the process even when requests fail.

### 10.1. Checking Endpoints After Startup

Example command running a server with a configured health endpoint:

```bash
java -jar build/libs/application.jar --server.port=18080
```

Once the server is ready:

```bash
curl --fail --silent --show-error http://localhost:18080/actuator/health
```

Validate the response against the application's contract, such as a successful HTTP status and a body indicating healthy state. Do not check only whether the process is alive, since the app might still be starting up or unable to serve requests.

After testing, stop the server using a supported shutdown mechanism. Never leave smoke-test processes running and holding ports for subsequent jobs.

## 11. Testing an Extracted Distribution

If the product is released as a ZIP/TAR, the smoke test should extract the archive into a temporary directory and invoke the launch script inside. Running from the project root directory can accidentally pick up files or dependencies absent from the distribution.

Example on Linux/macOS:

```bash
tmp_dir="$(mktemp -d)"
unzip -q build/distributions/application.zip -d "$tmp_dir"
find "$tmp_dir" -maxdepth 3 -type f
```

Then execute the script inside the extracted distribution's `bin/` directory. In CI, use `trap` or equivalent cleanup to delete temporary directories and stop processes when the job exits.

In PowerShell:

```powershell
$tempDir = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
Expand-Archive -LiteralPath '.\build\distributions\application.zip' -DestinationPath $tempDir
Get-ChildItem -LiteralPath $tempDir -Recurse -File
```

Smoke tests must run the exact packaged script and layout. If the script only works when invoked from the project root, it may have an unintended dependency on the working directory.

## 12. Testing a WAR on a Servlet Container

For a WAR, identify which servlet container or application server the product supports, such as Tomcat or a compatible Jakarta EE server. Different container versions can support different namespaces/APIs, so check the version matrix.

A smoke-test sequence usually includes:

1. Starting a test container.
2. Deploying the exact newly built WAR file.
3. Waiting for deployment completion and checking logs.
4. Calling a health endpoint or key HTTP flow.
5. Verifying status/body and expected interactions.
6. Undeploying or stopping the container.

Do not test a WAR solely by running classes in `build/classes` or `target/classes`; doing so bypasses deployment descriptors, `WEB-INF/lib`, container classloading, and runtime differences.

## 13. Creating a JAR Content Verification Task in Gradle

Gradle can wire archive verification into the task graph. The following example defines a task confirming the JAR has a manifest and main class.

```groovy
import org.gradle.api.tasks.bundling.Jar

def applicationJar = tasks.named('jar', Jar)

tasks.register('verifyJarLayout') {
    group = 'verification'
    description = 'Checks the packaged JAR manifest and entry point.'

    dependsOn(applicationJar)
    inputs.file(applicationJar.flatMap { it.archiveFile })

    doLast {
        def jarFile = applicationJar.get().archiveFile.get().asFile

        if (!jarFile.isFile() || jarFile.length() == 0) {
            throw new GradleException("JAR is missing or empty: ${jarFile}")
        }

        def zip = new java.util.zip.ZipFile(jarFile)
        try {
            def manifestEntry = zip.getEntry('META-INF/MANIFEST.MF')
            if (manifestEntry == null) {
                throw new GradleException('JAR has no META-INF/MANIFEST.MF')
            }

            def manifest
            zip.getInputStream(manifestEntry).withCloseable { stream ->
                manifest = new java.util.jar.Manifest(stream)
            }

            def mainClass = manifest.mainAttributes.getValue('Main-Class')
            if (mainClass != 'com.example.Application') {
                throw new GradleException("Unexpected Main-Class: ${mainClass}")
            }

            def mainEntry = mainClass.replace('.', '/') + '.class'
            if (zip.getEntry(mainEntry) == null) {
                throw new GradleException("Main class entry is missing: ${mainEntry}")
            }
        } finally {
            zip.close()
        }
    }
}

tasks.named('check') {
    dependsOn(tasks.named('verifyJarLayout'))
}
```

This task:

- Waits for the `jar` task to produce the archive.
- Declares the JAR file as an input.
- Opens the archive as a ZIP and locates the manifest.
- Reads `Main-Class` and verifies the corresponding class entry exists.
- Fails the build if the structure is invalid.

The example assumes the main class is `com.example.Application`. Replace this name per application. For non-executable JARs, omit the `Main-Class` check and verify entries matching the library contract.

This task checks only basic structure. It does not validate external dependencies, startup, databases, endpoints, or application behavior. Those require dedicated smoke/integration tests.

## 14. Creating a JAR Smoke-Test Task in Gradle

If the application has a `--self-test` mode returning exit code `0` on success and non-zero on failure, you can invoke the packaged artifact with an `Exec` task.

```groovy
import org.gradle.api.tasks.bundling.Jar

def applicationJar = tasks.named('jar', Jar)

tasks.register('smokeTestJar', Exec) {
    group = 'verification'
    description = 'Runs the packaged application self-test.'
    dependsOn(applicationJar)

    doFirst {
        def jarFile = applicationJar.get().archiveFile.get().asFile
        commandLine 'java', '-jar', jarFile.absolutePath, '--self-test'
    }
}

tasks.named('check') {
    dependsOn(tasks.named('smokeTestJar'))
}
```

Gradle executes `java -jar` against the created archive file. If the application exits non-zero, the `Exec` task fails and `check` fails.

Notes:

- `java` must be on the Gradle process's `PATH`. When specific JDK versions are required, configure the corresponding toolchain/Java launcher rather than relying on the shell's default JDK.
- The application must implement `--self-test`; otherwise use a smoke-test command suitable for your app, such as starting the server and calling a health endpoint.
- An `Exec` task runs a process and normally should not be cached like a pure output-producing task.
- Never run smoke tests with production side effects during `check` across arbitrary environments. Use mock endpoints, ephemeral databases, or test environments.

## 15. Maven: Inspecting and Smoke-Testing Artifacts

Maven can inspect artifacts via plugin goals bound to lifecycle phases. Unit tests normally run via Surefire in the `test` phase; integration tests normally use Failsafe in `integration-test` and `verify`.

For checking packaged artifacts, ensure verification runs after `package` builds the JAR/WAR. An integration test can launch the JAR or deploy the WAR into a test container and assert behavior.

Example Failsafe configuration:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>3.2.5</version>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

When running:

```bash
mvn clean verify
```

Maven runs preceding phases up through `verify`; the artifact is created at `package`, and then integration tests can inspect the product. Failsafe does not automatically know how to start every JAR/WAR; test code or supporting plugins must implement startup, readiness polling, checks, and cleanup.

### 15.1. Integration Test Launching the JAR

A test can use `ProcessBuilder` to run the artifact created in `target/`, then verify its exit code or output. Pass the artifact path via a system property/plugin configuration or resolve it deterministically from Maven build output.

Java example illustrating launching a process:

```java
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public class PackagedApplicationSmokeTest {
    public static void main(String[] args) throws Exception {
        Path jar = Path.of("target", "application-1.0.0.jar").toAbsolutePath();

        Process process = new ProcessBuilder(
            "java", "-jar", jar.toString(), "--self-test"
        )
            .redirectErrorStream(true)
            .inheritIO()
            .start();

        boolean completed = process.waitFor(30, TimeUnit.SECONDS);
        if (!completed) {
            process.destroyForcibly();
            throw new IllegalStateException("Smoke test timed out");
        }

        if (process.exitValue() != 0) {
            throw new IllegalStateException(
                "Packaged application failed with exit code " + process.exitValue()
            );
        }
    }
}
```

This is a minimal timeout and exit-code illustration, not a complete test framework. With JUnit/Failsafe, use assertions, output capture, and cleanup in `finally`, and obtain the artifact path from Maven configuration instead of hard-coding a version.

## 16. Verifying Artifacts in CI

CI should validate the exact artifact that will be published or deployed. Do not run tests only on the source tree and then upload a different file from the build directory unverified.

A pipeline might consist of:

1. Clean build with selected toolchain/version.
2. Run unit tests and integration tests.
3. Package JAR/WAR/distribution.
4. Inspect archive structure and metadata.
5. Compute checksums or verify signatures if required by policy.
6. Extract/smoke-test the artifact in a temporary environment.
7. Archive artifact and reports.
8. Publish/deploy the exact verified file.

Gradle example:

```bash
./gradlew clean check build
```

If `check` already depends on layout verification and smoke tests, `build` uses the same task graph via the Java plugin's standard dependencies. In CI, pick a standard entry point like `build` and ensure mandatory checks are wired into the lifecycle.

Maven example:

```bash
mvn clean verify
```

If artifact integration tests are configured via Failsafe, `verify` is the key phase confirming results after `package` and `integration-test`.

### 16.1. Verifying the Exact File Being Published

A common pipeline bug is verifying `build/libs/application.jar` while publishing a different file, such as one with a different classifier or version. Use the exact same output provider/property to:

- Inspect the artifact.
- Compute checksums.
- Save CI artifacts.
- Upload/publish the artifact.

When publishing to a repository, you can re-download the artifact after upload and compare its checksum with the checked file. This confirms the upload/download path did not alter contents.

## 17. Artifact Reproducibility

Reproducibility means controlled identical inputs produce equivalent or byte-for-byte identical artifacts per project criteria.

Influencing factors:

- JDK and build tool versions.
- Dependency versions and repository metadata.
- File modification times, archive timestamps, or entry ordering.
- Encoding, line endings, and file permission handling.
- Environment variables, hostnames, build numbers, or absolute paths embedded in artifacts.
- Generators producing non-deterministic output.
- Resources pulled from directories with state outside the project.

Gradle archive tasks provide options such as `preserveFileTimestamps` and `reproducibleFileOrder` to support reproducible archives. Exact configuration must fit Gradle version and project needs.

Example:

```groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

When an artifact must be reproducible, build twice in clean environments and compare SHA-256 digests. If checksums differ, identify which component introduces variance; differing checksums do not automatically mean an artifact is broken, yet they are a signal to investigate when byte-for-byte reproducibility is committed.

## 18. Checking for Unwanted Contents and Sensitive Data

Artifacts may be shipped to customers or deployed publicly. Beyond verifying required files, confirm you did not accidentally bundle:

- `.env`, credential files, tokens, private keys, or passwords.
- Personal configuration files and local paths.
- Source maps or debug dumps not cleared for distribution.
- Test fixtures containing personal or production data.
- Logs, dumps, caches, and temporary files.
- Dependencies or libraries not licensed for redistribution.

Do not search only by filename. Secrets can reside inside properties, YAML, JSON, manifests, or arbitrary resources. Projects with security requirements should run appropriate scanners against artifacts and audit licenses/dependencies per organizational policy.

## 19. Common Errors When Verifying Artifacts

| Symptom | Common Cause | Resolution |
|---|---|---|
| Runs in IDE but `java -jar` fails | JAR lacks dependencies or manifest is wrong | Check manifest, runtime dependencies, and packaging strategy |
| `no main manifest attribute` | `Main-Class` not declared for executable JAR | Configure Gradle/Maven manifest or use Application distribution |
| `NoClassDefFoundError` after packaging | Dependency present on IDE classpath yet absent from distribution | Create distribution with `lib/`, declare `Class-Path`, or use fat JAR |
| JAR missing resources | Resource not added to source set or `processResources` task | Inspect resource outputs and archive entries |
| WAR deploy fails | Invalid `WEB-INF` structure, missing dependency, or container incompatibility | Inspect WAR and test on matching container version |
| Fat JAR loses service providers | `META-INF/services` overwritten during merge | Configure service descriptor merging and test `ServiceLoader` |
| Archive is readable yet app fails | ZIP structure valid yet contents or runtime dependencies wrong | Inspect entries, manifest, and run smoke tests |
| Published artifact differs from tested artifact | Pipeline used a different path/file during upload | Use the same output provider and compare checksums after upload |
| Distribution script fails on Linux | Missing executable bit, wrong line endings, or invalid shebang | Check permissions, LF endings, and test after extraction |
| Smoke test hangs | Server never becomes ready, missing timeout, or missing cleanup | Add timeouts, readiness probes, and process cleanup |
| Artifact contains secrets | Sensitive config or metadata packaged | Scan artifacts and move secrets to runtime/secret store |
| Checksums differ between two builds | Timestamps, entry ordering, or environment data changed | Check reproducible archive settings and non-deterministic inputs |

## 20. End-to-End Artifact Verification Workflow

You can follow this sequence for a release build:

1. **Identify the product:** JAR, WAR, ZIP/TAR, or container image; record output path and version.
2. **Confirm file creation:** verify existence, size, and timestamp.
3. **Check archive:** verify ZIP/JAR/WAR structure is readable and uncorrupted.
4. **Inspect contents:** classes, resources, manifest, dependency layout, and required files.
5. **Inspect metadata:** `Main-Class`, version, classifier, POM/module metadata, and launch settings.
6. **Verify integrity/provenance:** checksums, signatures, and dependency verification per policy.
7. **Check for unwanted files:** secrets, local data, test fixtures, and temporary files.
8. **Smoke-test the artifact:** launch the exact packaged JAR/script/WAR/container.
9. **Verify behavior:** health endpoint, self-test command, or minimal business flow.
10. **Clean up:** stop processes, undeploy, remove temporary directories, and reclaim test resources.
11. **Store evidence:** logs, reports, checksums, and the verified artifact.
12. **Publish/deploy:** promote the exact file that passed all checks.

## 21. Verification Depth by Product Type

Not every artifact requires the same smoke test suite. Select check depth based on purpose:

| Product | Minimum Structure Check | Appropriate Smoke Test |
|---|---|---|
| Library JAR | Public classes/APIs, resources, POM/module metadata, sources/Javadoc if released | Sample consumer project compiles and executes a representative API |
| Executable JAR | Manifest, `Main-Class`, dependency/runtime layout | `java -jar` with self-test or launch and query health endpoint |
| Fat JAR | Merged classes/resources, service descriptors, licenses, manifest | Run artifact standalone in a clean environment |
| WAR | `WEB-INF/classes`, `WEB-INF/lib`, resources, and descriptors | Deploy to compatible servlet container and call endpoint |
| Distribution ZIP/TAR | Directory tree, scripts, `lib`, config, permissions | Extract to temporary directory and run script as a user would |
| Container image | Entrypoint, command, user, port, JAR/config | Run container and verify health/readiness |

For libraries, compiling a sample consumer is especially valuable because it validates publication metadata and the dependency graph as consumers experience them. For applications, running the actual artifact file is typically more telling than inspecting class outputs alone.

## 22. Conclusion

Artifact inspection confirms that a packaged product matches its release contract in structure, contents, and metadata. Smoke testing confirms that the product starts up and performs a core behavior in an environment resembling real usage.

JAR/WAR/ZIP files should be checked using archive tools, manifest inspection, class/resource checks, and suitable analyzers. Afterward, smoke tests must run the exact generated file or distribution without accidentally falling back on an IDE's full classpath or another build directory. With Gradle, layout checks and smoke tests can wire into `check`; with Maven, post-package verification can run via Failsafe or dedicated plugins.

An artifact should be published or deployed only after required checks pass. Retaining checksums, reports, logs, and the exact verified file gives pipelines traceability over released products and reduces discrepancies between development, CI, and production.
