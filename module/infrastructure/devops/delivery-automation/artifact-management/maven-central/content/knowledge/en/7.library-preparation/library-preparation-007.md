# Running Tests and Reviewing the Public API of the Planned Version

## 1. Why test before releasing?

A JVM library can compile successfully on the development team's machines yet still cause failures for users after being downloaded from Maven Central. Development environments typically already contain dependencies, configurations, resource files, and testing tools that consumers lack. A JAR can also contain unexpected APIs, miss required classes, or change method signatures and break applications that integrated the previous version.

Before publishing a version, the publisher must verify two quality areas:

- **Library testing:** verify behavior, integration, error handling, environment compatibility, and packaged artifact contents.
- **Public API review:** identify precisely what consumers are allowed to use, inspect changes relative to the previous release, and evaluate compatibility levels.

Test results must be tied to the exact source code, version, dependencies, and artifacts planned for release. Publishers need to know which APIs the new version changes, whether those changes break consumers, and whether the POM/metadata accurately describe the dependencies consumers need.

After this lesson, learners can design a test plan for a library, review Java/Kotlin APIs, classify changes by compatibility level, compare a new JAR against the previously published version, and inspect actual artifacts before moving to signing and publishing.

## 2. Locking version scope and compatibility contract

Before running tests, the team must define the release being prepared and the commitments consumers can rely on.

### 2.1. Recording the baseline

A release preparation cycle should capture these details:

| Detail | Example | Why needed |
| --- | --- | --- |
| Planned GAV | `com.example:report-core:1.4.0` | Ties test results to the exact artifact to be released. |
| Latest published version | `1.3.2` | Serves as the baseline for comparing APIs and behavior. |
| Minimum supported JDK | Java 17 | Defines the compilation and runtime environments to verify. |
| Supported build tools | Maven and Gradle | Defines the consumer integration paths to test. |
| Relevant platforms or environments | Linux, Windows; database or container if applicable | Selects a realistic test matrix. |
| Compatibility policy | SemVer or the project's versioning policy | Evaluates change impact and how versions increment. |

The values above are examples only. The team must apply the library's published policy, never assuming every project supports the same JDK or follows SemVer.

### 2.2. Defining the public API

The public API is not just methods marked `public`. For a JVM library, the scope to review can include:

- `public` or `protected` classes, interfaces, enums, records, annotations, and members.
- Types appearing in parameters, return types, generic bounds, superclasses, or implemented interfaces.
- Exceptions that public methods may throw and error conditions committed in documentation.
- SPIs, extension points, callbacks, service providers, and resource names consumers are instructed to use.
- Exported packages in the Java Platform Module System (JPMS), if the library uses `module-info.java`.
- Public Kotlin types and functions, including effects of Kotlin metadata, nullability, extensions, coroutines, or JVM-generated APIs.
- Documented behaviors, data formats, configurations, and interaction rules that consumers depend on.

A class with a `public` modifier residing in an internal package is not necessarily treated by the team as a long-term supported API. Conversely, an SPI or a resource name configured by consumers as a string can be a critical contract even if it does not appear as an ordinary Java method signature. The team must clearly declare which parts are supported and which are internal, keeping that boundary consistent across source code and docs.

## 3. Building a multi-layered testing strategy

No single type of test proves a library is ready. An appropriate plan usually combines:

| Test layer | Goal | Example |
| --- | --- | --- |
| Unit test | Verify individual logic units with deterministic inputs and outputs | Parse valid data, reject malformed input |
| Integration test | Verify components working together | Repository calls database, adapter calls mock service |
| Contract/API test | Verify public contracts and how consumers invoke APIs | Instantiate objects via public factories, check exceptions and outputs |
| Compatibility test | Ensure changes do not break supported consumers or environments | Compare APIs against previous release JAR, run older consumer tests |
| Runtime/environment test | Test the library on supported JDKs, OSes, or runtimes | Run tests on minimum JDK and target JDKs |
| Packaging test | Verify packaged artifacts have the right classes, resources, and metadata | Open JAR, inspect `META-INF/services`, manifest, module descriptor |
| Documentation/example test | Verify examples and usage guides can run | Compile snippets, build sample consumer |

### 3.1. Unit tests: verifying small, repeatable behaviors

Unit tests should focus on behaviors the library commits to, including:

- Normal cases, boundary cases, and empty inputs.
- Invalid inputs, exceptions, and meaningful error messages.
- Normalization, comparison, sorting, encoding, or time-handling rules.
- Immutability, thread-safety, or concurrency if the library promises support.
- Compatible behavior with formats or protocols declared by the API.

Example of a simple formatter test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ReportFormatterTest {
    @Test
    void removesSurroundingWhitespace() {
        ReportFormatter formatter = new DefaultReportFormatter();
        assertEquals("monthly report", formatter.format("  monthly report  "));
    }
}
```

This is an illustrative example; class names and APIs must match the actual library. Tests should verify observable behavior through contracts, avoiding reliance on uncommitted implementation details.

### 3.2. Integration tests: verifying real boundaries

Integration tests verify multiple components working together. Depending on the library type, the team can verify:

- Connecting to test databases and managing transactions.
- Reading/writing files across different encodings, permissions, and paths.
- Calling simulated HTTP endpoints, handling timeouts, retries, and server errors.
- Integrating with frameworks or runtimes expected to be used by consumers.
- Loading implementations via `ServiceLoader` or plugin mechanisms.

Tests should not depend on production services or personal secrets. If containers or external services are needed, use isolated test environments, reproducible data, and bounded timeouts.

With Maven, Surefire usually runs unit tests in the `test` phase; Failsafe is used to run integration tests across the `integration-test` and `verify` phases. Abbreviated configuration:

```xml
<build>
  <plugins>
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
  </plugins>
</build>
```

Test names usually follow Failsafe's configured pattern, e.g., `*IT.java`. Inspect actual Surefire/Failsafe configs because plugins, versions, and file naming conventions may be customized.

With Gradle, `test` is the standard test task created by the Java plugin. If separate integration test source sets or tasks exist, the team must wire those tasks into the verification lifecycle, usually via `check`. Do not assume simply creating a `src/integrationTest` directory makes Gradle run all integration tests automatically.

### 3.3. Contract tests: verifying how consumers see the library

Contract tests take the integrator's perspective:

1. Construct objects via public constructors, factories, or builders.
2. Invoke public methods using types published in documentation.
3. Verify outputs, exceptions, and observable state.
4. Verify extension points, callbacks, and service providers honor their contracts.
5. Test with dependencies and environments within the supported scope.

An internal test can call package-private classes directly and still pass even when consumers cannot instantiate objects through the public API. Therefore, contract tests should live in a separate consumer module/project or at least use only the API surface accessible to external users.

### 3.4. Testing the JDK and build-tool matrix

If the library commits to supporting multiple JDKs, test on the minimum JDK and target versions. Java toolchains in Gradle or Maven Toolchains help pick matching JDKs, though the pipeline must still ensure the right JDKs are installed and configured.

| Job | JDK | Build tool | Goal |
| --- | --- | --- | --- |
| Compatibility minimum | Minimum supported JDK | Maven | Verify bytecode/APIs and build at the lowest level |
| Main verification | Project's primary JDK | Maven | Run full test suite and packaging checks |
| Consumer Gradle | Supported JDK | Gradle Wrapper | Verify how Gradle resolves and uses the artifact |
| Additional platform | Other target JDK | Maven or Gradle | Spot environment differences if the library commits to supporting them |

You do not need to run every possible combination. Choose the matrix based on support commitments and library risk; if the release alters native code, filesystem, or networking logic, include the relevant environments.

## 4. Reviewing the public API before bumping the version

### 4.1. Comparing against the published version

Before releasing, take the JAR of the most recent version as the baseline and compare it with the candidate JAR. Detect:

- Removed, renamed, or re-signatured methods or constructors.
- Changed parameter types, return types, generic bounds, or hierarchies.
- Reduced visibility on public/protected members.
- Interfaces, abstract classes, or enums altered in consumer-incompatible ways.
- Changed package exports, module names, or service providers.
- Changed annotations, nullability, checked exceptions, or behavioral contracts.

You can use API analysis tools such as **japicmp** to compare binary APIs of two JARs, or **Revapi** to detect API changes and enforce compatibility rules. Pin plugin/tool versions in the build, configure the exact baseline artifact, and read the change list; tools do not automatically decide whether every change is acceptable from a product perspective.

Conceptual comparison example:

```text
Baseline: report-core-1.3.2.jar
Candidate: report-core-1.4.0.jar

API changes:
- Added: ReportFormatter.format(FormatOptions)
- Deprecated: ReportFormatter.format(String)
- Removed: ReportFormatter.legacyFormat(String)
```

This is an illustrative result, not actual output from japicmp or Revapi. For each change, the team must determine whether it belongs to the supported API, whether a migration plan exists, and whether the planned version reflects the compatibility level.

### 4.2. Source compatibility and binary compatibility

These two concepts are related yet not synonymous:

- **Source compatibility:** consumer source code can recompile against the new version without edits or only with documented edits.
- **Binary compatibility:** consumer bytecode already compiled against the old version can link and run against the new version without linkage errors caused by API changes.

For example, removing a public method:

```java
public class ReportFormatter {
    public String format(String input) {
        return input.trim();
    }
}
```

If the new version removes `format(String)`, already-compiled consumers may encounter `NoSuchMethodError` when running with the new JAR. Recompiled consumers also fail if they still call that method.

Change patterns requiring careful evaluation:

| Change | Common compatibility risk |
| --- | --- |
| Removing or changing a public method signature | Breaks source and binary compatibility |
| Reducing visibility from public to protected/package-private | Breaks accessibility and can break binary linkage |
| Changing return type or parameter types | Can alter JVM method descriptor, breaking binary linkage |
| Adding an abstract method to an interface | Consumers implementing the interface may fail to recompile; at runtime `AbstractMethodError` can occur if calls reach an implementation lacking the method |
| Adding an overload that makes prior calls ambiguous | Can break source compatibility even though old binaries still link |
| Adding a checked exception to a method declaration | Can break source compatibility; does not necessarily change bytecode descriptor |
| Changing behavior, ordering, defaults, or exceptions | Can break behavioral compatibility even with unchanged signatures |
| Adding non-conflicting new methods or types | Usually compatible, though overloads, default methods, and name collisions still need checking |

These are guiding rules, not substitutes for case-by-case analysis under the Java/JVM specification. Changes to generics, bridge methods, Kotlin metadata, annotations, or module descriptors can also affect consumers in ways simple binary comparison tools do not fully capture.

### 4.3. Public API is not just bytecode signatures

Some commitments are not fully expressed in JVM signatures:

- Whether `null` is accepted and whether results can be null.
- Whether a method is thread-safe, blocking, or idempotent.
- Element ordering, comparison rules, precision, or data normalization.
- Exception types that may be thrown and conditions triggering errors.
- Who closes resources; whether returned objects must be released.
- Config files, property names, service providers, and serialized formats.

Changing these behaviors can break applications even when an API checker reports zero breaking changes. Therefore, API review must combine **tool diffs**, **documentation reading**, **contract tests**, and **behavioral evaluation**.

### 4.4. Deprecation and API removal roadmap

When replacing an old API, a widely accepted transition path is:

1. Add the new API and migration guide documentation.
2. Mark the old API deprecated, stating the replacement and planned removal timeframe if known.
3. Keep the old API for the compatibility period defined by project policy.
4. Remove it only in a version level permitting breaking changes and provide a migration guide.

Example:

```java
/**
 * @deprecated Use {@link #format(FormatOptions)} instead.
 */
@Deprecated(since = "1.4", forRemoval = false)
public String format(String input) {
    return format(FormatOptions.defaults().withInput(input));
}
```

This illustrates Javadoc and Java annotation usage; the `since` version must match actual release history. `forRemoval=false` signals that removal is not yet scheduled at this point.

## 5. Tying API changes to versioning policy

If the project publishes under Semantic Versioning (SemVer), the `MAJOR.MINOR.PATCH` version format means:

- **MAJOR:** incompatible changes to the published API.
- **MINOR:** backward-compatible functionality additions.
- **PATCH:** backward-compatible bug fixes.

| Change | Example version if project follows SemVer |
| --- | --- |
| Fixing an input handling bug without changing contract | `1.3.2 → 1.3.3` |
| Adding a new public API while keeping existing APIs | `1.3.2 → 1.4.0` |
| Removing a supported public method | `1.3.2 → 2.0.0` |

SemVer is only meaningful when the project clearly defines its public API and adheres to the policy. For `0.y.z` versions, SemVer permits more frequent API changes; consumers should not assume `1.0.0+` stability unless the publisher explicitly commits otherwise.

Do not use a PATCH bump to hide breaking changes, or bump MAJOR for every tiny change without reason. Release notes must describe actual impact, upgrade instructions, and related dependency changes.

## 6. Inspecting packaged artifacts, not just source code

Passing tests on the source tree does not prove the releasable JAR contains the right contents. Before a release candidate, check:

1. Main JAR contains the required classes and resources.
2. No test classes, local config files, tokens, or environment data were accidentally packaged.
3. Manifest, module descriptor, and service provider files are valid.
4. Sources JAR and Javadoc JAR match the same version and are accessible.
5. POM contains accurate GAV, dependencies, scopes, license, SCM, and project info.
6. If Gradle Module Metadata exists, verify published variants and dependency constraints.

With the Java Gradle plugin, you can request generating sources and Javadoc JARs:

```kotlin
java {
    withSourcesJar()
    withJavadocJar()
}
```

With Maven, teams usually use Maven Source Plugin and Maven Javadoc Plugin to build attached artifacts. Exact configuration must follow plugin versions and current publishing requirements. Javadoc must reflect the public API; do not ignore documentation errors if the project commits to supplying Javadoc to consumers.

Useful JAR inspection commands:

```bash
# List JAR contents
jar tf target/report-core-1.4.0.jar

# View public signatures of a class inside the JAR
javap -classpath target/report-core-1.4.0.jar -public com.example.report.ReportFormatter
```

In Gradle, adjust the JAR path to the project's output directory, typically under `build/libs/`. `javap` prints bytecode details readable by the JVM toolchain; it does not replace API reviews, Javadoc reviews, or behavioral tests.

### Testing the actual artifact in a separate consumer

After building the artifact, test it as an external user would:

- Install to the local repository or publish to an isolated test repository.
- Create a new consumer project declaring only the GAV and required repositories.
- Compile code calling public APIs.
- Run tests exercising runtime dependencies and service providers.
- Test with both Maven and Gradle if the library commits to supporting both.

With Maven, `mvn install` installs the artifact to the local repository for testing; with Gradle Maven Publish, `publishToMavenLocal` serves a similar purpose. These local operations do not replace re-downloading the published release from Maven Central.

## 7. Integrating testing and API review into CI/CD

A release pipeline can be structured into quality gates:

| Stage | Check | Pass condition |
| --- | --- | --- |
| Compile | Compile with supported JDK/toolchain | Zero compile errors, matching target bytecode level |
| Unit tests | Run full unit test suite | No failed tests or out-of-policy skips |
| Integration tests | Verify database, network, service providers, or frameworks | Stable test environment, reproducible tests |
| API review | Compare against baseline release, inspect public/protected APIs and module exports | Every change classified, breaking changes approved and version-planned |
| Compatibility | Run consumer tests, verify source/binary compatibility | Sample consumer works within supported scope |
| Packaging | Inspect JAR, POM, sources, Javadoc, metadata | Artifacts and metadata match version, zero unintended files |
| Release candidate | Test artifact from test repository or local staging | Independent consumer resolves and uses it successfully |

With Maven, a typical combined verification command is:

```bash
mvn clean verify
```

The command runs the lifecycle through the `verify` phase; which tests and plugins actually run depends on POM configuration. If integration tests use Failsafe, configure executions properly so `verify` aggregates results and reports failures.

With Gradle:

```bash
./gradlew clean check
```

`check` depends on verification tasks wired into the lifecycle by plugins and the project. If integration tests are a separate task, wire it explicitly to `check` or the pipeline.

### Separating build verification from publishing

CI can automatically run compile, tests, API diff, packaging, and consumer tests on every pull request. The publish step should run only once a release is confirmed, credentials are supplied in a protected CI environment, and the artifact has cleared all quality gates. Never place signing keys or publishing tokens in source repositories or test logs.

Results of each job must be traceable to the commit, planned GAV, JDK, build tool, dependency graph, and artifact checksums. When post-release issues arise, this information reveals which source and configuration produced the release.

## 8. Real-world scenario: preparing version 2.0.0

Suppose a team maintains `com.example:report-core:1.8.4` and plans to release `2.0.0`. The team wants to change `ReportFormatter.format(String)` to `format(FormatRequest)` and remove an old deprecated class.

A sound workflow:

1. Confirm `ReportFormatter` and the old class belong to the supported public API; check published release notes regarding deprecation.
2. Run unit and integration tests to verify the new API, error cases, and related dependencies.
3. Compare the `1.8.4` JAR against the `2.0.0` candidate using japicmp/Revapi; confirm breaking changes were expected.
4. Update Javadoc, usage examples, and a migration guide for consumers.
5. Run consumer tests in an independent project, compiling code against the new API and verifying runtime behavior.
6. Inspect the release candidate's JAR/POM/metadata, and only then proceed to signing and publishing.

If the new API was merely added while keeping the old API intact, evaluate whether this is a MINOR rather than a MAJOR release. If a supported method is removed, that is an incompatible change under SemVer; release `2.0.0` may be more appropriate. The final decision must follow the project's actual contract.

## 9. Release candidate preparation checklist

Before moving to signing and publishing, publishers can review:

- [ ] Candidate GAV and version match the planned commit/release.
- [ ] Minimum JDK and committed environments have been tested.
- [ ] Unit tests, integration tests, and contract tests pass.
- [ ] Public API has been compared against the latest published version.
- [ ] Source/binary/behavioral compatibility changes have been classified.
- [ ] MAJOR/MINOR/PATCH increment aligns with versioning policy.
- [ ] New, deprecated, and removed APIs have appropriate docs/migration guidance.
- [ ] JAR contains no test artifacts, local config files, or secrets.
- [ ] POM/Gradle metadata declare accurate dependencies and scopes.
- [ ] Sources/Javadoc JARs and required resources are generated with the right version.
- [ ] An independent consumer resolved and used the candidate artifact successfully.
- [ ] Build results, API diff, and checksums are traceable.

This checklist is a pre-release technical gate; it does not replace namespace verification, signing key management, the Maven Central publishing workflow, or final verification after artifacts are published.

## 10. Practice exercises and self-assessment questions

### Exercise 1 — designing a library test suite

A JVM library reads configuration, connects to an HTTP endpoint, and provides a public interface for consumers. Design a test suite covering unit tests, integration tests, contract tests, and a JDK matrix. For each group, specify inputs, pass conditions, and errors to catch.

### Exercise 2 — classifying API changes

Compare the old release and candidate:

- Add a new overload while keeping the old method intact.
- Remove a documented, supported public method.
- Add an abstract method to an interface that consumers may implement themselves.
- Mark an old method deprecated and provide a replacement API.
- Change null-handling behavior without changing the signature.

For each change, evaluate source compatibility, binary compatibility, and behavioral compatibility. State the appropriate version if the project applies SemVer.

### Exercise 3 — inspecting a candidate artifact

Publish a release candidate to a local repository or test repository. Use `jar tf` to list the JAR, `javap -public` to inspect an API class, read the generated POM, and create a new consumer project to compile/run. Record what differs between the publisher's build environment and the consumer's environment.

### Self-assessment questions

1. Why do passing unit tests not prove an artifact is ready for release?
2. Which contracts can a JVM library's public API include beyond method signatures?
3. How do source compatibility and binary compatibility differ?
4. Why does adding an abstract method to an interface require careful evaluation of consumers that implement the interface?
5. Which behavioral changes might an API checker miss?
6. Why should a packaged JAR be tested in an independent consumer project?
7. What conditions must be met before advancing a release candidate to signing and publishing?

A good release honors the commitments consumers rely on: controlled APIs, tested behavior, accurately described dependencies, and verified packaged artifacts. This is the foundation for distributing JVM libraries on Maven Central in a verifiable and long-term maintainable manner.
