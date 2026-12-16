# Differences Between Local Machine and CI Due to Versions, Classpath, or Properties

## 1. Symptom: same commit yet different outcomes

A contract test passing green on a developer's machine yet failing on CI is a common scenario in Java/Spring projects. Conversely, CI may report errors while local machines still run cleanly. Subtle differences in JDK, dependency resolution, classpath, plugins, system properties, or environment variables can cause both environments to execute code differently.

Examples:

- Developer machine uses JDK 21, CI uses JDK 17.
- Developer runs the Maven Wrapper, while CI invokes a globally pre-installed Maven on the agent.
- Developer resolves Spring Cloud Contract via the current BOM, while CI pulls an older dependency due to a version override.
- Generated contract tests run inside the IDE yet go undiscovered by Maven Surefire/Failsafe.
- Local sets `SPRING_PROFILES_ACTIVE=dev`, while CI lacks it and loads different config.
- Consumer tests read a newer stub artifact from the local Maven repository, while CI downloads a different version from the remote repository.
- Pact provider verification needs a Broker URL/token that CI has not configured or whose service account lacks permissions.

These differences do not necessarily stem from business-logic defects. Establish **how the two environments compiled, resolved dependencies, launched tests, and read configuration** before editing tests or modifying contracts.

This lesson belongs to the **Troubleshooting** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. The module practices automating contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, stub generation, versioning, and CI/CD. The focus is diagnosing local/CI discrepancies caused by versions, classpaths, and configuration properties across those workflows.

After this lesson, you will be able to:

1. Classify errors across JDK/build tool, dependencies, classpath, test discovery, and configuration.
2. Collect evidence comparing local and CI without exposing secrets.
3. Inspect dependency trees and the exact plugin versions used.
4. Detect failures caused by profiles, system properties, environment variables, or config precedence.
5. Reproduce the CI environment locally using appropriate wrappers and toolchains.
6. Make contract tests and stub resolution reproducible.
7. Distinguish environment issues from real incompatibilities between consumer and provider.

## 2. Investigation principle: compare evidence, do not guess causes

When local and CI diverge, do not start by bumping every version, clearing caches, or loosening matchers. Gather the same set of facts from both environments.

| Category | What to compare | Examples |
|---|---|---|
| Source | Commit, working tree, generated files | Commit SHA, uncommitted changes |
| Java | JDK vendor, version, runtime, and compiler | JDK 17 vs. 21 |
| Build tool | Maven/Gradle version, wrapper | `mvnw -v`, `gradlew --version` |
| Dependencies | Resolved versions and conflict mediation | Pact JVM, SCC, Spring Boot |
| Plugins | Compiler, Surefire/Failsafe, SCC plugin | Plugin versions and executions |
| Classpath | Compile/test/runtime classpaths | JUnit engine, duplicate libraries |
| Configuration | Profiles, env, system properties | `SPRING_PROFILES_ACTIVE`, `user.timezone` |
| Runtime | OS, architecture, locale, timezone | Linux CI vs. Windows local |
| External systems | Repositories, Broker, Broker credentials | Maven repositories, Pact Broker |
| Test execution | Task/goal, filters, parallelism | `mvn test` vs. `verify` |

A difference only matters if it connects to the failure. For example, CI running Linux while local runs Windows might not matter for pure Java unit tests, yet matters greatly when scripts rely on path separators or case-sensitive filenames.

### Minimum evidence

For each environment, record:

- Commit SHA and working tree state.
- JDK version/vendor.
- Actual Maven/Gradle version.
- Relevant dependency/plugin versions.
- Exact test command.
- Which tests were discovered and which actually ran.
- Spring profiles and relevant property names (never secret values).
- First meaningful error, full stack trace, and when it occurred.

Do not compare solely the final `BUILD SUCCESS` or `BUILD FAILURE` line; establish whether the exact same tests ran in both environments.

## 3. Different JDK, Java toolchain, and compiler

Java versions affect compilation, bytecode, reflection, test runtime, and certain libraries.

Local example:

~~~text
java version: 21
Maven Wrapper: 3.9.x
compiler release: 17
test runtime: JDK 21
~~~

CI:

~~~text
java version: 17
Maven Wrapper: 3.9.x
compiler release: 17
test runtime: JDK 17
~~~

Even though both emit Java 17 bytecode, test runtimes still differ. A dependency or plugin may require a newer runtime; a code path using newer APIs may work only on the developer's machine.

### 3.1. Checking the actual JDK

Useful commands:

~~~bash
java -version
javac -version
./mvnw -v
./gradlew --version
~~~

On Windows:

~~~powershell
.\mvnw.cmd -v
.\gradlew.bat --version
~~~

Do not check only `JAVA_HOME`. `PATH` can point to another `java`; IDEs can pick their own JDK; Maven/Gradle daemons may have started under an older runtime. Version output from the build tool itself is strong evidence.

### 3.2. Compiler release is not runtime version

Maven example:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

This property tells the compiler to target Java 17 bytecode/APIs. It does not guarantee Maven, plugins, or the test JVM run on JDK 17.

Gradle toolchains can declare:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Toolchains help pick JDKs for compile/test tasks per configuration, yet you still must check Gradle version, toolchain provisioning, and the task's actual runtime.

### 3.3. Signs of JDK-related errors

| Symptom | Likely connection |
|---|---|
| `Unsupported class file major version` | Incompatible runtime or bytecode |
| `release version not supported` | Compiler JDK is older than target release |
| Plugin fails at startup on CI | Plugin requires a newer JDK |
| Test uses API present locally yet missing on CI | Different runtime JDK |
| Reflection/module access warnings or failures | Java runtime/module behavior differences |

Do not bump the Java target just to make CI green. Confirm the project's Java baseline, supported toolchains, and the version deployment environments run.

## 4. Maven/Gradle Wrapper and build tool versions

Developer machines may invoke system-wide Maven/Gradle; CI may use the wrapper or vice versa. Different versions can change dependency resolution, plugin behavior, test discovery, and task execution.

### Maven Wrapper

`mvnw`, `mvnw.cmd`, and `.mvn/wrapper/maven-wrapper.properties` determine how the project downloads and runs Maven Wrapper.

Run:

~~~bash
./mvnw -v
./mvnw test
./mvnw verify
~~~

On Windows:

~~~powershell
.\mvnw.cmd -v
.\mvnw.cmd test
.\mvnw.cmd verify
~~~

### Gradle Wrapper

`gradle/wrapper/gradle-wrapper.properties` determines the distribution downloaded by the wrapper.

Run:

~~~bash
./gradlew --version
./gradlew test
./gradlew check
~~~

Do not substitute a pre-installed tool for the wrapper just because the command is shorter. Wrappers ensure developers and CI share the exact build tool version, provided both actually invoke the wrapper.

### Signs of build tool mismatch

- Plugins behave differently despite identical source.
- A goal/task does not exist in one environment.
- Dependency metadata resolves differently.
- Gradle daemon holds an old JDK after `JAVA_HOME` changed.
- Local builds run an IDE task while CI runs a different lifecycle.

Record the exact command and wrapper version when filing issues. `mvn test` and `mvn verify` are not equivalent: `verify` traverses additional lifecycle phases and can trigger Failsafe or other plugin executions.

## 5. Dependency versions: declared vs. actually resolved

A `pom.xml` or `build.gradle` often omits final resolved versions directly. Dependency management, BOMs, transitive dependencies, constraints, exclusions, and conflict mediation decide the actual classpath.

For example, a project declares:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-wiremock</artifactId>
</dependency>
~~~

No version appears because the project relies on the Spring Cloud BOM. If local and CI import different BOMs or a property override activates on CI, the resolved SCC version can differ.

### 5.1. Maven dependency tree

~~~bash
./mvnw dependency:tree
./mvnw dependency:tree -Dincludes=org.springframework.cloud
./mvnw dependency:tree -Dincludes=au.com.dius.pact
~~~

Write trees to files to diff both environments:

~~~bash
./mvnw dependency:tree -DoutputFile=dependency-tree.txt
~~~

Inspect branches to spot:

- Multiple versions of the same library.
- A dependency evicted by conflict mediation.
- Versions overridden by dependency management.
- Exclusions removing needed modules.
- Pact/SCC modules from mismatched release lines.

### 5.2. Gradle dependency insight

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency spring-cloud-contract --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency pact-jvm --configuration testRuntimeClasspath
~~~

`dependencyInsight` explains why a version won—such as constraints, platforms/BOMs, or another transitive dependency pulling it in.

### 5.3. Dependencies to watch in contract testing

| Group | Example components | Why compare |
|---|---|---|
| Spring Boot | Test starters, auto-configuration | Test context and JUnit integration |
| Spring Cloud | Release train/BOM | SCC and Spring Cloud Stream compatibility |
| Spring Cloud Contract | Maven/Gradle plugins, verifier, stub runner | Generation, provider verification, stub resolution |
| Pact JVM | Consumer DSL, provider verifier, JUnit integration | Pact format/verification behavior |
| JUnit | Jupiter, Platform, Vintage engine | Test discovery and lifecycle |
| Mock server | WireMock or matching adapters | Stub mapping/runtime behavior |
| JSON | Jackson and converters | Serialization/deserialization |
| Messaging | Spring Cloud Stream, binders, test binder | Binding and message conversion |

Never upgrade one Pact/SCC module in isolation without checking compatibility across related modules.

## 6. BOMs, dependencyManagement, and version overrides

A BOM manages a coordinated set of versions. In Spring, the release train BOM keeps Spring Cloud modules compatible with the matching Spring Boot baseline.

Maven example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

If local sets property `spring-cloud.version` inside a profile that CI does not activate, the imported BOM differs.

Check:

- Parent POM version.
- Imported BOM versions.
- Active Maven profiles.
- Gradle platforms/BOMs.
- Dependency constraints.
- Explicit versions overriding BOMs.
- Plugin dependency versions.

### Never confuse dependency versions with plugin versions

Maven plugins are configured under `build/plugins` and maintain their own dependency graphs. A project may resolve the right SCC library version while using a different SCC Maven plugin version across configs or inherited from a different parent POM.

Check both `spring-cloud-contract-maven-plugin` and its version. Plugin generation and runtime verifier dependencies must stay compatible. Do not inspect only the `spring-cloud-contract` dependency in the tree and conclude plugins match.

## 7. Classpath: compile, test, and runtime are not identical

The classpath dictates which classes the JVM loads. Identical source code behaves differently if local and CI resolve different classpaths.

A Java project typically has these classpaths:

- Compile classpath: dependencies to compile main sources.
- Runtime classpath: dependencies when running the app.
- Test compile classpath: dependencies to compile test sources.
- Test runtime classpath: dependencies when running tests.

Contract tests rely heavily on the test runtime classpath: JUnit engine, Spring Test, generated test classes, WireMock, Pact verifier, SCC verifier, and message/broker adapters.

### 7.1. Duplicate classes and version collisions

Common failures:

- `NoSuchMethodError`: code compiled against one API version yet runtime loaded a class from another version.
- `NoClassDefFoundError`: class absent from runtime classpath or static initialization failed.
- `ClassNotFoundException`: code attempted to load a class by name yet the classloader could not locate it.
- `LinkageError`: binary/API incompatibilities.
- `ClassCastException` between two classes sharing a name from different classloaders.

Never fix these by adding random dependencies. Find which class loaded and which dependency supplied it.

### 7.2. Inspecting the test runtime classpath

Maven:

~~~bash
./mvnw dependency:build-classpath -Dmdep.outputFile=test-classpath.txt
~~~

This goal generates classpaths per configured scope; pick the scope/test classpath matching your Maven Dependency Plugin version. Treat the output as supporting evidence—not always an exact replica of the classpath Surefire constructs.

Gradle:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
~~~

For deep investigations, enable JVM class-loading logs appropriate for your Java version in a single targeted run. Output can be huge; never leave it enabled across all CI runs.

## 8. JUnit engines and test discovery

A test can run inside an IDE yet skip on CI because test engines or test providers differ.

Examples:

- Tests use JUnit 5 yet CI has only a JUnit 4 provider.
- JUnit Platform engine is missing from test runtime classpath.
- Older Surefire version lacks support for the discovery/configuration used.
- Failsafe runs integration tests in `integration-test`/`verify`, while CI invokes only `test`.
- Generated SCC test class names miss include/exclude patterns.

### Maven Surefire and Failsafe

Surefire usually runs unit tests in the `test` phase. Failsafe usually runs integration tests in `integration-test` and `verify` phases per convention/plugin configuration.

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>...</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

If generated provider verification tests are wired to Failsafe, `mvn test` will skip them; `mvn verify` traverses the required phases.

### Check executed test counts

Compare:

- Total tests discovered.
- Tests run, skipped, failures, and errors.
- Surefire/Failsafe reports.
- Test class names.
- Resolved JUnit engine.
- Include/exclude patterns and tags/groups.

A green build with `Tests run: 0` is not proof that contract verification passed.

## 9. Generated Spring Cloud Contract tests fail to generate or run

SCC generates provider tests from the contract DSL during the build lifecycle. Local/CI divergence can arise from:

- Contract files uncommitted or git-ignored.
- Different contract source directory.
- Plugin goal skipped in CI.
- Profile holding plugin execution enabled only locally.
- Generated source directory not added to test compilation.
- Generated test naming excluded by Surefire/Failsafe patterns.
- Base test class missing from module/test classpath.
- Test filters excluding generated tests.

### Signs

| Observation | What to inspect |
|---|---|
| Generated tests exist locally, absent on CI | Plugin execution, source path, build profile |
| Generated files exist yet fail to compile | Generated source registration, dependencies/classpath |
| Compilation passes yet zero tests run | Test discovery, naming, engine, filters |
| Test class cannot find base class | Package/name/configuration and test compile classpath |
| CI runs stale tests | Clean lifecycle, stale generated outputs, caches |

Never edit generated test output manually. Fix contract sources, plugin configuration, or base classes at the root cause and let the build regenerate.

## 10. Pact JVM version and provider verification runtime

Pact JVM ships multiple modules by test type and JUnit integration. A project may use consumer DSL, provider verifier, and JUnit support. If their versions are not managed consistently, compile/runtime mismatches or behavioral differences occur.

Compare:

- Pact JVM release line and matching module versions.
- JUnit 4/JUnit 5 integration module.
- Java runtime baseline.
- Pact specification version generated/read.
- Provider verifier configuration.
- Pact Broker client/plugin versions if used.

Focus dependency trees on group `au.com.dius.pact`:

~~~bash
./mvnw dependency:tree -Dincludes=au.com.dius.pact
~~~

With Gradle:

~~~bash
./gradlew dependencyInsight --dependency au.com.dius.pact --configuration testRuntimeClasspath
~~~

If local uses Pact JVM 4.x while CI resolves an older transitive module, provider verification behavior can diverge. Use dependency management to align all modules on the same release line and verify Java/JUnit compatibility for that version.

### Pact Broker configuration

Some bugs appear only on CI because Broker URLs/tokens differ:

- Local reads Pacts from files or dev environment.
- CI pulls Pacts from the Broker.
- Local uses developer tokens while CI uses a service token lacking permissions.
- CI lacks network routing to the Broker.
- CI uses different consumer/provider versions or branch/tag selectors.

Never print tokens or full authorization headers into logs. Log only URL hosts, profile/credential reference names, and safe HTTP statuses.

## 11. Spring Cloud Contract version and Stub Runner resolution

With SCC, distinguish:

- SCC DSL/runtime library version.
- Maven/Gradle plugin version.
- Stub Runner version.
- Bundled WireMock version or matching adapter.
- Spring Boot/Spring Cloud release train.
- Message verifier and binder integration versions.

An incompatible combination can break compilation, generated tests, stub mappings, or test context startup.

### Stub Runner fetching different artifacts

Example consumer config:

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:stubs:8085
  stubs-mode: REMOTE
  repository-root: https://artifacts.example.invalid/repository/releases
~~~

Local may run `LOCAL` and pick an older stub JAR from `~/.m2/repository`; CI runs `REMOTE` and downloads a different JAR from the artifact repository. Even with identical IDs, stub contents differ if repositories allow overwrites or snapshots updated.

To diagnose:

1. Record full group, artifact, version, and classifier.
2. Record `LOCAL`/`REMOTE` mode and repository root (never credentials).
3. Verify the resolved artifact file/version.
4. Compare checksums/build metadata if available.
5. Confirm which provider build published the stub.
6. Confirm the test actually starts the stub on the right port.

Never assume `1.8.0-SNAPSHOT` is immutable. For reproducible regression gates, prefer immutable release artifacts and pin versions.

## 12. Spring profiles and config precedence

Spring Boot reads configuration from many sources. One environment may activate profiles or property overrides absent in the other.

Example:

~~~yaml
spring:
  profiles:
    active: contract-test
stubrunner:
  stubs-mode: LOCAL
~~~

In CI:

~~~text
SPRING_PROFILES_ACTIVE=ci
STUBRUNNER_STUBS_MODE=REMOTE
~~~

Properties from command lines, system properties, environment variables, config files, and other sources follow precedence rules varying by Spring Boot version. A value inside `application.yml` is not necessarily the final value.

### Common configuration sources

- `application.yml` / `application.properties`.
- `application-{profile}.yml`.
- Environment variables.
- JVM system properties (`-D...`).
- Command-line arguments (`--...`).
- External configs or config servers.
- Test annotations and `@DynamicPropertySource`.
- Test property sources.

### How to investigate

1. Confirm active profiles in both local and CI.
2. Record key property names and their supplying sources.
3. Check command-line or environment overrides.
4. Check test annotations overriding properties.
5. Never dump the entire `Environment` when secrets exist.

Example properties to compare:

| Property | Local | CI |
|---|---|---|
| `spring.profiles.active` | `contract-test` | `ci` |
| `stubrunner.stubs-mode` | `LOCAL` | `REMOTE` |
| `server.port` | `random` | `random` |
| `spring.jackson.time-zone` | `UTC` | unset |
| `pactbroker.url` | dev broker | CI broker |

Values above are illustrative examples. When building real comparison tables, omit tokens and passwords.

## 13. Environment variables and system properties

Certain properties directly affect contract tests:

- `JAVA_HOME`, `PATH`.
- `SPRING_PROFILES_ACTIVE`.
- `SPRING_CONFIG_LOCATION` or `SPRING_CONFIG_ADDITIONAL_LOCATION`.
- `TZ`, locale-related variables.
- `MAVEN_OPTS`, `GRADLE_OPTS`.
- `JAVA_TOOL_OPTIONS`.
- Pact Broker URL or credential references.
- Artifact repository configuration.

`JAVA_TOOL_OPTIONS` or `MAVEN_OPTS` can inject `-D` properties invisible on the project command line. Gradle daemons can also preserve runtime/environment state from when they first started.

### Never dump raw environment variables

Environment variables can hold secrets. When debugging, read only explicitly safe keys; for credential keys, report presence (yes/no) or secret reference names only.

Example safe report:

~~~text
Pact Broker URL configured: yes
Pact Broker token configured: yes
Pact Broker token value: [REDACTED]
SPRING_PROFILES_ACTIVE: ci
JAVA_HOME version: 21
~~~

Never paste unfiltered outputs of `env`, `set`, `Get-ChildItem Env:`, or `printenv` into tickets.

## 14. Timezone, locale, encoding, and OS differences

Contract tests can be sensitive to formatting and environment settings:

### Timezone

A service formatting timestamps with the system default timezone can emit different values locally and in CI. Use `Instant`/UTC for absolute instants, or specify explicit timezones when business contracts require local time.

### Locale

Number/currency/date formatting can vary by locale:

- `1,234.50` vs. `1.234,50`.
- Localized month/day names.
- Decimal and grouping separators.

Never compare locale-formatted currency strings when the API contract specifies JSON numbers or dedicated decimal representations.

### Encoding and line endings

Windows, Linux, and editors can differ in newlines or default charsets. If tests read resources using the default charset, results diverge. Prefer explicit UTF-8 everywhere.

### Filesystem

Linux normally treats filenames as case-sensitive; Windows normally does not. `Contracts/Inventory.groovy` may resolve locally yet fail on CI when the actual file is `contracts/inventory.groovy`.

### Path separators

Never hardcode Windows paths or assume OS-specific slashes in filesystem code. Use Java `Path`/`Paths` or build tool APIs.

## 15. Test parallelism and shared state

Local runs may execute sequentially while CI runs in parallel for speed. Contract tests can fail from:

- Two tests binding the same stub port.
- Multiple tests writing the same database record.
- Message queues retaining events from other tests.
- Pact files written concurrently into the same folder.
- Provider state handlers sharing mutable state.
- Hidden test-order dependencies exposed under parallelism.

Check:

- Surefire/Failsafe fork counts and parallel settings.
- Gradle `maxParallelForks`.
- JUnit parallel execution properties.
- Port allocation.
- Database schema/fixture isolation.
- Broker topic/queue/group isolation.
- Pact output directories and file naming.

If failures occur only in parallel, reproduce locally with identical parallel settings. Disable parallelism only temporarily to isolate; then fix shared state or resource collisions instead of leaving suites sequential indefinitely.

## 16. Clean builds, caches, and generated artifacts

A local build may pass because of stale outputs:

- Generated tests left from a previous build.
- Stale stub JARs in the local Maven repository.
- Gradle build cache.
- IDE output folders.
- Stale test reports misread as current.

CI usually starts from cleaner workspaces, exposing dependencies on stale artifacts.

### Distinguishing valid caches from caches hiding bugs

Dependency/build caches are optimizations, not bugs by themselves. Identify which artifact was used and whether contents can vary outside the source revision.

Controlled checks:

1. Run a clean build in a fresh worktree/checkout.
2. Confirm generated sources were created in that exact build.
3. Confirm the actual resolved stub artifact.
4. Run tests under dependency/cache policies matching CI.
5. Delete a specific cache entry only when evidence shows it holds corrupt or stale artifacts.

Do not wipe all of `~/.m2` or Gradle caches as a knee-jerk reaction. That slows builds and destroys forensic evidence of what resolved.

## 17. Comparing local and CI layer by layer

An investigation matrix narrows scope quickly:

| Step | Local | CI | Conclusion to draw |
|---|---|---|---|
| Checkout | Commit A | Commit A? | Same source? |
| JDK | 21 | 17 | Same runtime/compiler? |
| Wrapper | Maven 3.9.x | Maven 3.9.x? | Same build tool? |
| Dependency | SCC 4.x | SCC 4.y | Version drift? |
| Test discovery | 24 tests | 0 tests | Did same tests run? |
| Profile | `contract-test` | `ci` | Which properties changed? |
| Stub | `LOCAL` artifact X | `REMOTE` artifact Y | Same stub contents? |
| Broker | local/dev | CI endpoint | Credentials/network/permissions? |
| OS | Windows | Linux | Path/case/encoding? |
| Parallelism | 1 fork | 4 forks | Shared resources? |

Never change multiple layers simultaneously. Changing JDK, BOM, plugins, profiles, and test parallelism at once hides which change fixed the bug.

## 18. Example 1: local passes, CI fails due to Pact/JUnit classpath

**Symptom:** Developer runs provider verification cleanly in IDE. CI reports no tests found or 0 tests run.

Local:

~~~text
JDK: 21
JUnit Jupiter engine: present
IDE runner: JUnit Platform
Provider verification: discovered
~~~

CI:

~~~text
JDK: 17
Surefire: older configured version
JUnit Platform engine: missing or not selected
Provider verification: 0 tests
~~~

### How to investigate

1. Read Surefire/Failsafe reports to confirm executed test counts.
2. Check dependency trees for JUnit API, engine, and Pact JUnit integration.
3. Compare Surefire/Failsafe versions.
4. Check whether CI runs `test`, `integration-test`, or `verify`.
5. Confirm provider verification tests actually generated/compiled.

### Remediation

- Manage JUnit API/engine and Pact integration versions consistently.
- Use the Maven Wrapper.
- Configure Surefire/Failsafe for JUnit Platform and the intended lifecycle.
- Ensure CI runs the phase containing generated provider tests.
- Add guards so builds never stay green when mandatory contract verification discovers zero tests.

Never conclude provider behavior is valid just because CI had zero test failures; 0 tests means missing evidence.

## 19. Example 2: consumer uses different stubs due to LOCAL vs. REMOTE

**Symptom:** Local consumer test passes; CI gets 404 from the stub on one request.

Local:

~~~text
ids: com.example.platform:inventory-service:1.8.0:stubs:8085
mode: LOCAL
resolved: ~/.m2/.../inventory-service-1.8.0-stubs.jar
~~~

CI:

~~~text
ids: com.example.platform:inventory-service:1.8.0:stubs:8085
mode: REMOTE
resolved: corporate artifact repository
~~~

Two JARs sharing the same name can hold different contents if release artifacts were overwritten or local caches retained stale files.

### How to investigate

1. Record resolved artifact paths, repositories, and checksums.
2. Confirm which provider build published that artifact version.
3. Diff mapping contents between local and CI artifacts.
4. Check whether the actual request matches any mapping.
5. Check consumer client port/base URL.

### Remediation

- Never overwrite release versions.
- Use immutable versions for regression tests.
- Publish stubs after provider verification.
- Attach provider build/commit metadata with artifacts.
- Clarify when developers use `LOCAL` vs. CI using `REMOTE`.

Never loosen request matchers when the real cause is CI pulling a different artifact.

## 20. Example 3: Spring profile changes Pact Broker or provider URL

**Symptom:** Local fetches Pacts from dev Broker and verifies cleanly; CI reports 401/403 or connection errors.

Possibilities:

- Profile `contract-test` enabled locally, CI uses `ci`.
- Different Broker URL.
- CI secret missing or service account lacks permissions.
- CI network cannot reach the Broker.
- Different consumer/provider versions or branch/tag selectors.

### How to investigate

Safe comparison:

| Property | Local | CI |
|---|---|---|
| Active profile | `contract-test` | `ci` |
| Broker host | `broker-dev` | `broker-ci` |
| Token configured | yes | yes/no |
| Token value | redacted | redacted |
| Provider version | local build id | CI build id |
| Consumer branch | feature branch | CI branch |

Classify:

- DNS/timeout: network or host.
- 401: missing/invalid credentials.
- 403: identity authenticated yet lacks permissions.
- Pact not found: selector/version/branch/tag or publication.
- Verification mismatch: provider response/message fails Pact.

Never put a developer's personal token into CI. Use least-privilege service credentials stored in the secret store.

## 21. Example 4: timezone and decimals cause contract mismatch

Provider response:

~~~json
{
  "createdAt": "2026-12-12T10:15:30+07:00",
  "amount": "1.234,50"
}
~~~

Consumer contract expects:

~~~json
{
  "createdAt": "2026-12-12T03:15:30Z",
  "amount": "1234.50"
}
~~~

Local profile has a different timezone/locale than CI. If the provider relies on system defaults to format strings, outputs diverge.

### Remediation

- Use `Instant`/UTC for absolute timestamps.
- Use `BigDecimal` for money and specify serialization/scale rules.
- Never format numbers by default locale in API payloads.
- Set timezone/locale explicitly when behavior requires them.
- Add boundary test cases checking both types and values.

Do not broaden matchers to accept arbitrary formats when the API contract requires one stable format.

## 22. Reproducing CI locally

The goal is running the exact commit, toolchain, command, and safe configuration.

Workflow:

1. Check out the exact commit SHA.
2. Use the repository wrapper.
3. Use the same JDK/toolchain as CI.
4. Apply the same profiles and non-secret properties as CI.
5. Use the same dependency repositories and resolution policy.
6. Run the exact Maven goal/Gradle task.
7. Run with matching test filters and parallel settings.
8. Resolve identical stub/Pact artifact versions.
9. If necessary, run inside a container matching CI's OS.

Example:

~~~bash
git rev-parse HEAD
java -version
./mvnw -v
./mvnw -Pci -DskipTests=false verify
~~~

Profile `ci` is just an example. Never pass secrets directly on command lines where shell history or process listings expose them. Use secret managers or protected config files per organizational security policies.

### Containerizing the environment

A Docker build image locks JDK, OS libraries, and build tools. However:

- Pin images by version or digest.
- Still invoke Maven/Gradle Wrappers.
- Never bake credentials into image layers.
- Account for network/repository access.
- Mounted volume caches can alter behavior if holding stale artifacts.

Containers reduce OS/toolchain drift yet do not automatically solve dependency drift or external service configuration.

## 23. Dependency locking and reproducible builds

To minimize drift across runs:

- Use Maven/Gradle Wrappers.
- Use explicit versioned BOMs/platforms.
- Pin plugin versions.
- Use dependency lockfiles where applicable.
- Use immutable release artifacts.
- Enable dependency verification/checksums where appropriate.
- Never rely on dynamic versions or floating snapshots in release gates.
- Archive resolved dependency reports in CI.

### Maven

Maven typically relies on `dependencyManagement` and explicit versions; export `dependency:tree` to record resolution outcomes. Enforce repository policies prohibiting overwriting release artifacts.

### Gradle

Gradle supports dependency locking and dependency verification. When locking is enabled, update lock state intentionally and review changes in pull requests. Never regenerate lockfiles silently inside CI.

Reproducibility goes beyond pinning versions. It also requires controlling JDK, wrappers, plugins, environment properties, generated inputs, and external artifact immutability.

## 24. Collecting safe diagnostic reports

A CI diagnostic artifact can contain:

~~~text
Build metadata:
  commit: <sha>
  branch: <branch>
  java: <vendor + version>
  maven/gradle: <wrapper version>

Resolved dependencies:
  spring-boot: <version>
  spring-cloud: <version>
  spring-cloud-contract: <version>
  pact-jvm: <version>
  junit-platform: <version>

Test execution:
  command/task: <exact command>
  discovered: <count>
  passed/failed/skipped: <counts>

Configuration:
  active profiles: <names>
  broker configured: <yes/no>
  broker token configured: <yes/no; value redacted>
  stub mode: <LOCAL/REMOTE>
  stub coordinates: <GAVC>

Environment:
  OS: <name/version>
  timezone: <zone>
  locale: <locale>
  encoding: <charset>
~~~

Never include in reports:

- Passwords/tokens/API keys.
- Authorization headers.
- Private keys/certificate contents.
- Full environment dumps.
- Production payloads containing PII or sensitive data.
- Repository URLs containing embedded credentials.

Retain stack traces and dependency reports per retention policies and share only with authorized personnel.

## 25. Step-by-step triage when local passes yet CI fails

Follow this order to narrow scope:

### Step 1: confirm identical source and tests

- Do commit SHAs match?
- Does the local working tree have uncommitted changes affecting tests?
- Did identical test classes/methods execute?
- Did CI run the exact same goal/task?

### Step 2: compare toolchains

- JDK vendor/version.
- Compiler release/toolchain.
- Maven/Gradle Wrapper.
- OS/architecture where relevant.

### Step 3: compare resolved dependencies and plugins

- Spring Boot/Cloud BOM.
- SCC plugin/verifier/Stub Runner.
- Pact JVM modules.
- JUnit API/engine/platform.
- Surefire/Failsafe or Gradle test configuration.

### Step 4: compare configuration

- Active profiles.
- Environment/system properties.
- Config locations.
- Broker/repository URLs and access permissions.
- Stub mode and GAVC.

### Step 5: compare runtime and external dependencies

- Timezone/locale/encoding.
- Ports/network.
- Broker readiness and repository availability.
- Parallelism/shared state.

### Step 6: reproduce and fix one cause

- Run locally with CI-like configuration.
- Make a small, targeted fix.
- Re-run affected tests.
- Confirm diagnostic evidence changed as expected.
- Then re-run the appropriate pipeline.

Never edit contract expectations before confirming actual provider behavior and resolved contract/stub versions.

## 26. Symptom-to-layer quick lookup table

| Symptom | First layer to inspect |
|---|---|
| `Unsupported class file major version` | JDK/runtime and plugin bytecode compatibility |
| `NoSuchMethodError` | Resolved dependencies/classpath |
| `ClassNotFoundException` | Test runtime classpath or classloader |
| CI runs 0 tests | JUnit engine, Surefire/Failsafe, filters, lifecycle |
| SCC generated tests missing | Plugin execution, contract source path, profile |
| Pact verification finds no Pacts | Broker URL, branch/version/tag selectors, publication |
| Pact verifier 401/403 | CI credentials and Broker permissions |
| Stub Runner cannot find artifact | GAVC, repository root, credentials, mode |
| Stub returns stale response | Artifact immutability, cache, resolved version |
| Local passes, CI mismatches JSON | Config/profile, serialization, timezone/locale |
| Fails only on Linux | File case, paths, permissions, shell behavior |
| Fails only in parallel | Shared state, ports, queues, test isolation |
| `mvn test` green, `mvn verify` fails | Failsafe or plugins running in later phases |
| CI compiles yet fails at runtime | Runtime classpath, test JVM, environment properties |

## 27. Anti-patterns when fixing environment errors

| Anti-pattern | Why harmful | Alternative |
|---|---|---|
| Upgrading every dependency at once | Hides which version caused or fixed it | Compare dependency trees and upgrade selectively |
| Immediately wiping Maven/Gradle caches | Destroys evidence and slows builds | Inspect the specific artifact/cache entry |
| Running IDE tests instead of CI commands | May use different runners/classpaths | Run wrapper and exact CI task |
| Loosening Pact/SCC matchers to pass | Hides real behavioral differences | Inspect actual responses and contract versions |
| Using dynamic versions in regression gates | Every run can resolve different artifacts | Pin immutable versions |
| Printing entire environment | Risks leaking secrets | Allowlist safe keys and redact |
| Disabling provider verification on CI failure | Loses release evidence | Fix toolchain/config/test setup |
| Permanently disabling parallelism | Hides shared-state bugs | Isolate resources and test data |
| Hardcoding local paths/ports | Non-portable | Use test config and dynamic allocation |
| Ignoring test count equal to zero | False-green pipelines | Enforce expected test discovery |

## 28. Hands-on exercise: diagnosing a CI failure

**Context:** `order-service` has consumer tests using Pact JVM and SCC Stub Runner. The developer reports all tests pass on laptop yet fail on CI.

Initial facts:

| Property | Local | CI |
|---|---|---|
| Commit | `a1b2c3d` | `a1b2c3d` |
| JDK | 21 | 17 |
| Build | Maven Wrapper 3.9.x | Maven Wrapper 3.9.x |
| Spring profile | `contract-test` | `ci` |
| Stub mode | `LOCAL` | `REMOTE` |
| Stub version | `1.8.0-SNAPSHOT` | `1.8.0-SNAPSHOT` |
| Pact Broker token | configured | configured |
| Test result | 42 passed | 38 passed, 4 errors |

First CI error:

~~~text
NoSuchMethodError:
  org.springframework.cloud.contract....
~~~

### Prompts

1. Why can the same commit produce different results?
2. Why is the JDK difference unlikely to be the direct cause of `NoSuchMethodError`?
3. Which dependency tree should you export to inspect SCC versions?
4. Why can the same `1.8.0-SNAPSHOT` load different contents in `LOCAL` vs. `REMOTE`?
5. Which properties should be compared between profiles `ci` and `contract-test`?
6. How do you verify both environments ran the exact same test set?
7. Why must you never print the Pact Broker token when debugging?
8. Propose an investigation order before upgrading dependencies.
9. Once the dependency conflict is found, how do you lock versions for CI reproducibility?
10. Which tests need to run against a real broker instead of solely Test Binder/Stub Runner?

### Method hint

Do not pick a single cause solely from the initial table. `NoSuchMethodError` prioritizes checking classpath/versions; JDK, profiles, and stub sources are differences to record and rule out with evidence.

## 29. Checklist before concluding an environment issue

- [ ] Local and CI run the exact same commit SHA.
- [ ] Local working tree has no uncommitted changes affecting tests.
- [ ] Same JDK vendor/version or controlled toolchain.
- [ ] Compiler release and test runtime explicitly distinguished.
- [ ] Both use Maven/Gradle Wrappers.
- [ ] Same build goal/task and test filters.
- [ ] Surefire/Failsafe or Gradle test task versions/configs are compatible.
- [ ] Identical JUnit API/engine/platform dependencies.
- [ ] Identical Spring Boot/Cloud BOM and resolved SCC versions.
- [ ] Pact JVM modules share compatible versions.
- [ ] Test runtime classpath contains no duplicate/conflicting libraries.
- [ ] Generated SCC tests are generated, compiled, and executed.
- [ ] Discovered/passed/failed test counts compared.
- [ ] Active Spring profiles confirmed.
- [ ] Relevant system properties and environment variables compared safely.
- [ ] Stub mode, GAVC, repository, and resolved artifact recorded.
- [ ] Pact Broker URL/permissions checked without leaking tokens.
- [ ] Timezone, locale, encoding, and filesystem behavior considered.
- [ ] Parallelism, ports, queues, and shared state inspected.
- [ ] Caches cleared only with specific evidence.
- [ ] Release tests use immutable versions/artifacts when repeatability matters.
- [ ] Safe diagnostic report captured for follow-up.

## 30. Summary

Discrepancies between local machines and CI usually stem from one or more layers: JDK/toolchain, Maven/Gradle Wrapper, dependencies/BOMs, plugins, test runtime classpath, test discovery, Spring profiles, system properties, environment variables, OS, or external artifacts. In Java/Spring contract testing, those differences can stop SCC generated tests from running, make Pact verifiers use different dependencies, cause Stub Runner to fetch the wrong stub, or make message tests load different configs.

Effective troubleshooting starts by confirming identical sources and tests, then comparing toolchains, resolved dependencies/plugins, classpaths, configurations, and runtimes. Use dependency trees/dependency insights, test reports, wrapper versions, and secret-redacted diagnostic reports to locate root causes. Change only one evidence-backed factor at a time; never relax contract matchers or upgrade dependencies blindly to paper over differences.

By pinning JDKs/build tools, managing BOMs and plugin versions, locking dependencies where appropriate, using immutable release artifacts, logging resolved Pact/stub versions, and reproducing CI commands locally, contract tests become diagnosable and trustworthy. A green build only means something when the exact intended tests were discovered and executed against the exact contracts, dependencies, and configuration the pipeline meant to verify.
