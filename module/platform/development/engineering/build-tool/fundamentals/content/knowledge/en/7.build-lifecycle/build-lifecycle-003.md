# Quality Verification Before Treating an Artifact as Valid

A build command exiting with a success status indicates that the requested tasks completed according to the contract known to the build tool. That is not sufficient to conclude that the newly created JAR, WAR, or ZIP file can be safely released and used. An artifact may lack resources, contain incorrect configuration, omit generated classes, reference libraries absent in the runtime environment, or be incompatible with the target JDK.

Therefore, an **artifact verification** step is needed before treating a build product as valid. Verification confirms that the artifact meets defined criteria: built from the right source and configuration, containing the right contents, passing required tests, capable of running or being consumed as intended, and accompanied by information sufficient to establish integrity and provenance.

## 1. A Successful Build and a Valid Artifact Are Two Different Conclusions

Build tools execute tasks according to a task graph or lifecycle. If every task within the command's scope succeeds, the build tool can return a success status. That scope depends on the invoked command and the project's configuration.

For example:

- A compile-only command can succeed even without running tests.
- A packaging command can produce a JAR even without running integration tests.
- Tests may run against a classes directory and fail to catch a resource missing from the final JAR.
- An artifact may exist with a size greater than zero yet contain wrong environment configuration.
- A build may succeed on a developer machine while the artifact fails to run on the target environment's JRE/JDK or container.

Consequently, distinguish three states:

| State | Meaning |
|---|---|
| Build tasks succeeded | The requested tasks completed without reporting errors. |
| Artifact created | The output file exists at the expected location. |
| Artifact confirmed valid | The artifact passed defined verification criteria for its intended use or release. |

A valid artifact always needs an **acceptance contract**. This contract describes what the product must contain, which environments it must be compatible with, which tests it must pass, and what evidence must be preserved. No single checklist fits every artifact type: a library JAR, a Spring Boot application, a WAR deployed to an application server, and a source ZIP each have different requirements.

## 2. Define Acceptance Criteria Before Building

Before running a build, determine how the artifact will be used and what criteria prove it is ready.

For a Java application JAR, criteria may include:

- The build uses the exact requested commit, version, and configuration.
- Source code compiles cleanly with the appropriate JDK.
- Mandatory static checks and tests pass.
- The JAR has an appropriate manifest and entry point if it is a standalone runnable application.
- Required classes, resources, and metadata are present in the archive.
- The application starts up in an environment equivalent to the deployment environment.
- Runtime dependencies can be resolved.
- The artifact has a checksum, version, and provenance information for traceability.

For a Java library, criteria may differ: the JAR must contain the expected public API, must not accidentally package test classes, must include metadata needed by consumers, and an independent test project must compile or run using that library.

For a source ZIP, check the directory layout, required build files, target JDK version, bundled internal libraries, and ability to build standalone according to the package contract.

Acceptance criteria should be concrete and verifiable. "The build must be good" cannot be automated; "the JAR must contain `com/example/App.class`, have a manifest with `Main-Class`, and a smoke test must receive HTTP 200 on the health endpoint" can be translated into explicit checks.

## 3. Verification Layers in the Build Lifecycle

A verification pipeline typically consists of multiple layers. Each layer catches a different category of defects.

```text
Identify source, JDK, and configuration
             |
             v
       Compile source code
             |
             v
        Static checks
             |
             v
         Unit tests
             |
             v
   Integration / contract tests
             |
             v
       Package artifact
             |
             v
  Inspect structure and metadata
             |
             v
      Runtime smoke tests
             |
             v
 Integrity / provenance / policy
             |
             v
      Accept and release
```

Not every project requires every layer to the same degree. However, if a layer is a mandatory requirement, it must be wired into the verification process and be capable of failing the build when unmet.

### Environment and Input Verification

Record the commit, application version, JDK, build tool, dependency lock or dependency constraints, profiles, and parameters affecting the product. If the build depends on environment variables, specify which variables are mandatory and how missing values are handled.

Input verification helps prevent builds from succeeding off the wrong branch, wrong JDK, wrong profile, or stale workspace data. An artifact built from an unspecified environment is difficult to reproduce during an incident.

### Compilation

The compiler checks syntax, types, symbols, and language constraints. Successful compilation shows that source code within the compiler's scope can be turned into bytecode under current settings.

Compilation does not prove that runtime logic behaves correctly. Nor does it necessarily verify that all resources or runtime dependencies are present.

### Static Checks

Static analysis tools can detect code style violations, potential bugs, dangerous APIs, disallowed dependencies, or known vulnerabilities. Examples include Checkstyle, PMD, SpotBugs, Error Prone, and dependency vulnerability scanners.

Each tool has its own scope. Checkstyle focuses on formatting and style rules; SpotBugs analyzes bytecode for certain bug patterns; dependency scanners compare libraries against vulnerability databases. One tool's results do not replace other verification layers.

### Unit Tests

Unit tests verify small components under controlled conditions. They are useful for catching logic bugs quickly and pinpointing the exact fault location.

Unit tests generally do not prove that the application can connect to a real database, read configuration from the packaged artifact, or behave properly when running inside a deployment container.

### Integration and Contract Tests

Integration tests verify components working together, such as a service with a database, an application with a message broker, or a module with an external API. Contract tests check interface compatibility between consumers and providers.

These tests need an environment and data close to actual usage conditions. If a service depends on PostgreSQL, testing against H2 may miss differences in SQL, transactions, or data types. Choose the test environment based on the application's real risks.

### Post-Packaging Artifact Verification

This step is critical because what users receive is the final archive, not the compiled classes directory in the workspace. Inspect the JAR/WAR/ZIP directly after packaging.

### Runtime Testing

Launch the artifact in an environment equivalent to the deployment target and verify critical behavior. For an HTTP service, you can verify startup, the health endpoint, dependency connectivity, and a representative business flow.

## 4. Verification in Gradle: `check`, `assemble`, and `build`

For Java projects using Gradle, the Java plugin provides familiar lifecycle tasks:

| Task | Role |
|---|---|
| `compileJava` | Compiles main source code. |
| `processResources` | Processes main resources. |
| `test` | Runs unit tests via the configured test framework. |
| `check` | Lifecycle task grouping quality checks wired into it. |
| `jar` | Packages classes and resources into a JAR. |
| `assemble` | Lifecycle task dedicated to producing artifacts. |
| `build` | Combines verification and artifact creation steps. |

With the Java plugin, `check` depends on `test`. Additional checking plugins typically wire their tasks into `check`. `assemble` depends on product-producing tasks such as `jar`. The `build` task combines `check` and `assemble`.

This leads to practical differences:

```powershell
.\gradlew.bat assemble
```

This command creates configured artifacts without requesting the `check` lifecycle task to run. It is useful when you only want to produce deliverables, but insufficient as a quality gate if tests and static checks are mandatory.

```powershell
.\gradlew.bat check
```

This command runs checks wired into the `check` lifecycle, but does not necessarily create the final JAR.

```powershell
.\gradlew.bat clean build
```

This is usually the appropriate command for a basic verification gate on a Java project using standard plugins: clearing old outputs, running configured checks, and creating artifacts. However, it only checks tasks actually present in the task graph. If integration tests, archive inspections, or smoke tests have not been wired into `check`/`build`, they will not run automatically.

On Linux or macOS, use the corresponding wrapper:

```bash
./gradlew clean build
```

### Extending the `check` Task

Suppose a project has a separate integration test task. It can be wired into the `check` lifecycle:

```groovy
sourceSets {
    integrationTest {
        compileClasspath += sourceSets.main.output
        runtimeClasspath += sourceSets.main.output
    }
}

configurations {
    integrationTestImplementation.extendsFrom testImplementation
    integrationTestRuntimeOnly.extendsFrom testRuntimeOnly
}

tasks.register('integrationTest', Test) {
    description = 'Runs integration tests.'
    group = 'verification'
    useJUnitPlatform()
    testClassesDirs = sourceSets.integrationTest.output.classesDirs
    classpath = sourceSets.integrationTest.runtimeClasspath
    shouldRunAfter tasks.named('test')
}

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
```

This is a condensed example of lifecycle wiring. Real projects typically declare a separate `integrationTest` source set to isolate the classpath, dependencies, and source directory of integration tests from unit tests. What matters is that additional test tasks must be brought into `check`'s graph if they are mandatory acceptance criteria.

### Adding an Artifact Inspection Step

You can create a task verifying that the JAR exists, is non-empty, and contains a required class. Groovy DSL example:

```groovy
def jarTask = tasks.named('jar', Jar)

tasks.register('verifyJarContents') {
    dependsOn jarTask
    inputs.file(jarTask.flatMap { it.archiveFile })

    doLast {
        def archive = jarTask.get().archiveFile.get().asFile
        if (!archive.isFile() || archive.length() == 0) {
            throw new GradleException("JAR is missing or empty: ${archive}")
        }

        new java.util.jar.JarFile(archive).withCloseable { jarFile ->
            if (jarFile.getEntry('com/example/App.class') == null) {
                throw new GradleException('Required application class is missing')
            }
        }
    }
}

tasks.named('check') {
    dependsOn tasks.named('verifyJarContents')
}
```

This task checks a simple structural condition. It does not replace smoke tests or behavioral checks. In a larger project, put the logic into a strongly typed custom task, declare inputs/outputs with appropriate properties, and verify the exact entries required by the artifact contract.

Do not create a verification task and forget to wire it into the lifecycle. Without `dependsOn` or an equivalent task relationship from the invoked task, that task will not run automatically when calling `build`.

## 5. Verification in Maven: `package` and `verify`

Maven organizes builds by lifecycle phases. For the default lifecycle, relevant phases include:

```text
validate
   |
compile
   |
test
   |
package
   |
integration-test
   |
verify
   |
install
   |
deploy
```

When requesting a phase, Maven executes preceding phases in the same lifecycle. Thus, `mvn verify` passes through compile, test, package, integration-test, and verify according to configured plugin executions.

```powershell
mvn clean package
```

This command runs up to the `package` phase. It creates the artifact and executes goals bound to preceding phases, including unit tests under default Surefire configuration. Integration tests configured in the `integration-test` and `verify` phases of Maven Failsafe occur after `package`, so they are not guaranteed to run merely by calling `package`.

```powershell
mvn clean verify
```

This is generally a more suitable verification gate before release. It runs up to the `verify` phase, thus including goals configured in `integration-test` and `verify`.

```powershell
mvn clean install
```

This command proceeds past `verify` and installs the artifact into the local Maven repository. `install` is useful when another module on the machine needs to consume the newly built artifact. Installing into the local repository does not by itself prove the artifact qualifies for release to a shared repository.

### Surefire and Failsafe

Maven Surefire typically runs unit tests during the `test` phase. Maven Failsafe is typically used for integration tests and has the `integration-test` and `verify` goals.

Example Failsafe configuration:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Failsafe is designed to record integration test failures during the `integration-test` phase and report the failure status during the `verify` phase, giving teardown steps a chance to run. Therefore, if integration tests are a release condition, invoke `mvn verify` or a later phase rather than only `mvn package`.

Note: `verify` only runs checks that plugins or the project have bound to the lifecycle. If a project has not configured integration tests, static analysis, or artifact validation, `mvn verify` does not invent those checks on its own.

## 6. Inspecting Archive Contents Directly

A packaged artifact is an inspectable structure. With a JAR, you can use `jar` to list contents:

```powershell
jar tf build\libs\application.jar
```

On Linux/macOS:

```bash
jar tf build/libs/application.jar
```

Items worth checking:

- Entry point class or mandatory packages are present in the archive.
- Resources such as `application.yml`, templates, schemas, or metadata are in the right locations.
- Manifest contains required attributes.
- No test classes, temporary files, or unauthorized development environment data are present.
- Auto-generated files have the right version or content.
- Dependencies are packaged properly according to artifact type.

To read the manifest inside a JAR:

```powershell
jar xf build\libs\application.jar META-INF\MANIFEST.MF
Get-Content META-INF\MANIFEST.MF
```

For a standalone runnable JAR, verify `Main-Class` or the corresponding launcher mechanism. For a Spring Boot executable JAR, structure and manifest may be generated by the Spring Boot Gradle/Maven plugin, so inspect according to the archive format prescribed by that plugin. A library JAR does not necessarily require `Main-Class`.

Do not inspect filenames alone. If a resource must contain specific values, read its contents after extraction and compare against expected values. Inspecting the artifact directly catches mistakes in copying, filtering, relocation, or packaging that unit tests running against a classes directory can miss.

## 7. Smoke Testing: Running the Packaged Artifact Itself

A smoke test is a brief runtime check confirming that the product can start and perform essential behaviors. It is an additional verification layer after the artifact is created.

For a simple executable JAR:

```powershell
java -jar build\libs\application.jar
```

If the application is an HTTP service, the workflow may:

1. Start the JAR with a test profile and required dependencies.
2. Wait for the application to report readiness.
3. Call a health endpoint or a representative business endpoint.
4. Check the HTTP status and a meaningful portion of the response.
5. Collect logs on failure and stop the process after testing.

Example HTTP check in PowerShell:

```powershell
$response = Invoke-WebRequest -Uri 'http://localhost:8080/actuator/health' -UseBasicParsing
if ($response.StatusCode -ne 200) {
    throw "Health check failed: $($response.StatusCode)"
}
```

For services requiring a database or message broker, smoke tests need an appropriate test environment or explicitly managed test dependencies. Checking a health endpoint alone may be insufficient if the health endpoint does not verify mandatory dependencies.

If the artifact is a library, do not use `java -jar` as the criterion. Create an independent consumer fixture, add the artifact to a test classpath or dependency repository, then compile and run a snippet using the public API. This confirms the product can be consumed the way library users will use it.

## 8. Checking Dependencies and Runtime Compatibility

An artifact can compile successfully yet fail at runtime due to missing dependencies or using APIs absent in the target runtime.

Questions to verify:

- Should the artifact bundle required dependencies or require the consumer to provide them?
- Are dependency versions compatible with other libraries in the application?
- Are the Java bytecode and used APIs suitable for the minimum runtime JDK?
- Are there native libraries or OS-level configurations dependent on the environment?
- Was any dependency accidentally excluded or given the wrong scope?

With Gradle, you can inspect the dependency graph of the relevant configuration:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
```

Or inspect why a dependency version was chosen:

```powershell
.\gradlew.bat dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
```

With Maven:

```powershell
mvn dependency:tree
```

The dependency tree helps explain which libraries are pulled in and via which dependency paths. It does not prove all dependencies are secure or compatible; it must be combined with runtime checks, dependency policies, and relevant vulnerability data.

For standalone JARs, `jdeps` can assist with bytecode-level dependency analysis:

```powershell
jdeps build\libs\application.jar
```

Output can indicate referenced modules or packages. This is static analysis evidence and does not substitute for running the application in the target runtime.

## 9. Verifying Checksums, Signatures, and Artifact Provenance

Content inspection and runtime testing answer "does the artifact work as required?" Another group of checks answers "has the artifact been altered and does it come from the declared source?"

### Checksums

A checksum is a hash value computed from a file's bytes. For example, SHA-256:

On Windows PowerShell:

```powershell
Get-FileHash build\libs\application.jar -Algorithm SHA256
```

On Linux:

```bash
sha256sum build/libs/application.jar
```

If two copies share the same SHA-256, there is strong evidence that their byte contents are identical. Checksums are useful for detecting file corruption during upload, download, or copying.

However, a checksum **does not prove the artifact is safe, functionally correct, or produced by the right releasing organization**. If an attacker replaces both the artifact and the checksum file in the same untrusted location, comparing those two files does not verify origin.

### Digital Signatures

A digital signature attached to an artifact or checksum helps confirm that the data was signed by the entity holding the corresponding private key and has not been altered since signing. Verifiers still need to trust the right public key/certificate and check key status, scope, expiration, and policy.

A signature proves origin under a trusted key and integrity; it does not by itself prove the source code has no bugs or vulnerabilities.

### Provenance and SBOM

Provenance describes which source, commit, tool, and workflow produced the artifact, under which parameters or environment. It enables tracing from source revision to released product.

An SBOM (*Software Bill of Materials*) lists software components used in or packaged within the artifact. SBOMs support dependency inventory and cross-referencing when new vulnerability advisories emerge. Having an SBOM does not mean all dependencies are safe; the data must be analyzed by version and impact.

## 10. Reproducible Builds and Artifact Consistency

A build can produce different artifacts even when source code does not change, due to timestamps, archive entry ordering, unpinned dependency versions, environment variables, or data generated from execution time.

A **reproducible build** aims to produce identical bytes from identical inputs and defined environments. To achieve this, projects typically need to:

- Lock or pin dependency and plugin versions.
- Specify JDK and build tool versions.
- Sort data in a deterministic order.
- Normalize timestamps inside archives if supported by the tool.
- Avoid embedding personal machine paths or random data in artifacts.
- Declare all inputs that affect task outputs.

If two independent builds from the same source revision and conditions yield the same SHA-256, that is strong evidence of reproducibility. If hashes differ, investigate the byte-level differences; one cannot immediately conclude the product is broken, because timestamps or metadata might differ while logical contents are equivalent.

Reproducibility helps uncover hidden environment dependencies in builds and supports software supply chain verification. It is a property of the build process, not a functional test replacing unit or integration tests.

## 11. Security Checks Before Release

Quality verification typically needs security checks commensurate with product risk:

- Scan dependencies to detect versions with known vulnerabilities.
- Check licenses against organizational usage policies.
- Scan for secrets to prevent packaging tokens, passwords, or private keys.
- Check configuration files to avoid releasing internal environment details.
- Check permissions and contents of packaged scripts or binaries.
- Scan container images if the artifact is released as an image.

A scan finding zero vulnerabilities is not absolute proof that software is secure. Databases may not yet know about a new vulnerability, a tool may fail to analyze a dependency, or scan configuration may miss a scope.

Define a clear policy: which severity levels block release, which exceptions are permitted, who approves exceptions, and when they must be reviewed again. Do not merely print warnings and still release as if all checks passed.

## 12. Quality Gates in CI/CD

CI/CD enables executing the same verification process in a controlled environment. A pipeline can be organized as follows:

```text
Commit / Pull Request
        |
        v
   Compile + Static checks
        |
        v
      Unit tests
        |
        v
   Integration tests
        |
        v
  Package artifact once
        |
        v
 Inspect archive + Smoke test
        |
        v
 Dependency / Security / Policy
        |
        v
 Hash + Provenance + Store
        |
        v
  Approval / Release gate
        |
        v
 Publish the verified bytes
```

Steps can run across multiple jobs or runners, but the artifact should be passed via a controlled artifact storage mechanism with explicit version identification. If a test job builds one JAR and a release job rebuilds the JAR from another workspace, the released product might not be the product that was tested.

A key principle is to **test and release the exact same artifact**. Once an artifact has passed verification steps, compute its digest and release those exact bytes. If a rebuild is required, re-run the corresponding checks and confirm the new digest.

### Release-Blocking Conditions

The pipeline should stop if a mandatory condition is not met, for example:

- Compiler fails.
- Unit or integration tests fail.
- Artifact is missing required files or has an invalid manifest.
- Smoke test fails to start the product.
- Dependencies violate security or license policies.
- Checksum/provenance does not match the artifact being prepared for release.

Optional checks can be reported separately, but `PASS`, `FAIL`, `SKIPPED`, and `NOT CONFIGURED` must be clearly distinguished. A skipped step must not be presented as a passed step.

## 13. Example of a Minimal Verification Gate for a JAR

Suppose a Gradle project produces an application JAR. A minimal process may consist of:

```powershell
.\gradlew.bat clean build
jar tf build\libs\application.jar
Get-FileHash build\libs\application.jar -Algorithm SHA256
```

The three commands answer different questions:

1. `clean build`: did the build tasks and checks wired into `build` succeed?
2. `jar tf`: is the archive readable and which entries does it contain?
3. `Get-FileHash`: what is the digest of the exact artifact file for storage or comparison?

Next, an appropriate smoke test is needed for the application type. If the application is a Spring Boot executable JAR, it can be started with `java -jar` under a test profile, wait for the health endpoint to become ready, verify the response, and stop the process. If it is a library JAR, replace the smoke test with an independent consumer test.

For Maven:

```powershell
mvn clean verify
jar tf target\application-1.0.0.jar
Get-FileHash target\application-1.0.0.jar -Algorithm SHA256
```

Artifact paths and filenames must be taken from the project's actual configuration. If different classifiers, profiles, or packagings are used, filenames will change.

The commands above are verification examples, not a guarantee that every Java artifact lives at the same path or shares the same name. Obtain paths from the build tool's archive configuration or from outputs published by tasks.

## 14. Distinguishing Passed Checks from Skipped Checks

A pipeline can return a success exit code even when some tests did not run, for example due to skip parameters, tasks excluded from the task graph, unsatisfied `onlyIf` conditions, or no test sources found. Thus, looking solely at `BUILD SUCCESSFUL` or `BUILD SUCCESS` is not enough to know that every condition was executed.

In Gradle, the following command excludes the `test` task from the run:

```powershell
.\gradlew.bat build -x test
```

In Maven, `-DskipTests` skips running tests while typically still compiling test code; `-Dmaven.test.skip=true` skips both compiling and running tests. These options can be useful for certain development tasks, but should not silently be used at release gates if testing is mandatory.

Inspect test reports and individual task/phase statuses. A report should distinguish at least:

- `PASSED`: check executed and passed.
- `FAILED`: check executed and did not pass.
- `SKIPPED`: check was recognized but skipped.
- `NO-SOURCE` or no tests: no test inputs to execute.
- `NOT CONFIGURED`: project has not configured that check type.

If acceptance criteria require integration tests, statuses of `SKIPPED`, `NO-SOURCE`, or `NOT CONFIGURED` cannot be treated as `PASSED`. Check test counts or report contents against project expectations to avoid a situation where a test task completes successfully while zero tests actually ran.

## 15. What Evidence Should a Verification Report Store?

A useful verification result should tell readers which artifact was checked and which conditions actually ran.

Information that should typically be stored:

| Category | Evidence |
|---|---|
| Source identity | Repository, commit SHA, branch/tag, application version |
| Environment | JDK/vendor/version, Gradle or Maven version, OS/container image |
| Configuration | Profiles, build parameters, dependency lock or dependency resolution info |
| Checks | Executed tasks/phases, results of unit/integration/static/security checks |
| Artifact | Name, type, size, path, or artifact identifier |
| Contents | Results of archive inspection, manifest, and mandatory entries |
| Runtime | Smoke test environment, verified endpoints or behaviors |
| Integrity | SHA-256, signatures, and verification status if applicable |
| Provenance | Build run, workflow, provenance, or links to logs |

It is not necessary to dump every log line into a single report. Individual tool reports can be saved alongside a summary linking to them. What matters is traceability from the released artifact back to its specific build run and verification evidence.

## 16. Handling Verification Failures

When a verification step fails, retain sufficient evidence to reproduce and identify the failing layer.

For example:

- **Compile fail:** save compiler output, JDK, and source/target/release configuration.
- **Unit test fail:** save test reports, test names, logs, and relevant input data.
- **Integration test fail:** save application logs, dependency logs, and test environment details.
- **Archive invalid:** save the entry list, manifest, and artifact path.
- **Smoke test fail:** save startup logs, responses, exit code, and runtime configuration.
- **Checksum mismatch:** preserve the trusted original, the received copy, and digests to investigate transfer or storage.
- **Security policy fail:** document the dependency, version, advisory, severity, and remediation decision.

Do not flip a status to `PASS` simply because a retry succeeded without understanding why the first run failed. If the failure was due to a transient environment issue, record the root cause and the evidence from the subsequent passing run. If the failure reflects a defective artifact, fix the source or configuration, rebuild, and verify the new artifact.

When an artifact fails mandatory criteria, do not let it enter the release flow. If the organization has an exception mechanism, exceptions must have a clear scope, owner, rationale, and expiration date.

## 17. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `assemble` succeeding means all tests ran | `assemble` focuses on artifact creation; verification tasks belong to the `check` lifecycle. |
| `mvn package` is equivalent to `mvn verify` | `verify` runs additional phases after `package`, including configured integration-test and verify goals. |
| Green unit tests prove the final JAR is correct | Unit tests can run from a classes directory; inspect the archive and runtime directly when required by criteria. |
| The JAR file existing means the artifact is valid | The file could be empty, missing entries, have a wrong manifest, or fail to start. |
| A matching checksum proves the software is safe | A checksum confirms bytes match the compared digest; it does not prove functionality or trusted origin if the digest itself is unauthenticated. |
| Having an SBOM means zero vulnerabilities | An SBOM lists components; it must be cross-referenced against advisories, versions, and security policy. |
| Rebuilding at the release step is always safe | A newly built artifact can differ from the tested artifact; release the exact verified bytes. |
| `verify` automatically runs every kind of check | Only goals/tasks configured and wired into the lifecycle run. |
| Smoke tests replace integration tests | Smoke tests verify minimal essential behaviors; integration tests check broader multi-component coordination. |
| Build success means all tests ran | Tests could be skipped, excluded from the task graph, or lack sources; inspect statuses and reports. |

## 18. Designing Quality Gates Suited to Each Artifact Type

Not every product needs the same pipeline. Choose checks based on how the artifact will be used.

### Standalone Application JAR

- Compilation and static checks.
- Required unit tests and integration tests.
- Check manifest, main class, and mandatory resources.
- Launch with the target JDK/runtime.
- Smoke test key endpoints or behaviors.
- Scan dependencies, check for secrets, and store digest/provenance.

### Spring Boot Executable JAR

- Confirm the packaging plugin creates the right executable archive format.
- Inspect `BOOT-INF/classes`, `BOOT-INF/lib`, and manifest per Spring Boot layout.
- Start the JAR with test configuration.
- Confirm the application can read resources, resolve dependencies, and connect to required services.
- Run a health check and a representative HTTP flow.

### Library JAR

- Inspect API and archive contents.
- Check dependency metadata and publication descriptors if publishing for Maven/Gradle consumers.
- Run an independent consumer fixture with a classpath resembling library users.
- Check binary/API compatibility if the library must maintain backward compatibility.
- Verify checksums and version metadata.

### WAR or Container Image

- Inspect archive/image structure and runtime configuration.
- Run on an application server or container runtime equivalent to deployment.
- Check ports, health endpoints, filesystem permissions, and environment variables.
- Scan dependencies and image layers against policy.
- Record the image digest or artifact digest, not merely a mutable tag.

## 19. Checklist Before Accepting an Artifact

Before marking an artifact as valid, confirm:

1. The right source revision, version, and build configuration were used.
2. JDK and build tool meet project requirements.
3. Compilation and mandatory static checks passed.
4. Mandatory unit tests and integration/contract tests ran and passed.
5. The artifact was produced with the right type and at the expected location.
6. The archive contains required classes, resources, manifest, and metadata.
7. No test data, secrets, or unauthorized configuration were accidentally packaged.
8. The artifact runs or is consumed successfully according to its intended purpose.
9. Dependencies and security policies were checked per release requirements.
10. Digest, provenance, and verification evidence are stored alongside the artifact.
11. The exact tested artifact is the artifact passed to the release step.

The `VALID` status should only be assigned when every mandatory condition of the acceptance contract has passing evidence. If a check was skipped, unconfigured, or lacks data, the report must reflect that exact status so decision-makers do not confuse "not checked" with "passed."

When acceptance criteria are clearly defined, the build lifecycle becomes a controllable workflow: each step produces evidence for one aspect of quality, the artifact is inspected directly after packaging, and only bytes that have cleared mandatory gates are released.
