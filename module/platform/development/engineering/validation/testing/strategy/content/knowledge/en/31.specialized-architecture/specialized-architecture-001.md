# Specialized Architecture: Designing a Strategy for a Multi-Consumer Java Library

## 1. Why does a Java library need a dedicated testing strategy?

A Java library used by multiple applications has a wider quality boundary than a single application. When the library changes, defects can appear in the library itself, in how consumers compile or link against the library, in runtime behavior, or in interactions with the consumer's dependencies and environment.

The library development team usually controls its own source code and pipeline, but does not have full control over:

- The JDK version that each consumer is using.
- Maven, Gradle, or the consumer's custom build system.
- The classpath, module path, and how the application is packaged.
- The versions of dependencies already present in the application.
- How consumers invoke APIs, handle exceptions, and manage resources.
- The data, load, configuration, and compatibility requirements of each system.

Passing an internal unit test suite does not prove that the new JAR can replace the old JAR in every application. A library may compile successfully yet break previously compiled binaries, change the behavior of an API, pull in conflicting dependency versions, or significantly increase processing time.

Within **VALIDATION_TESTING_STRATEGY**, the strategy for a multi-consumer Java library needs to protect the public contract, verify compatibility across the supported scope, validate real-world usage, and produce clear enough evidence for consumers to make upgrade decisions.

## 2. Identifying who uses the library and what they depend on

### 2.1. Profiling consumer groups

Do not treat all consumers as a homogeneous group. Categorize them by characteristics that can affect how testing is performed:

| Consumer group | Characteristics to know | Common risks |
| --- | --- | --- |
| Internal applications | Can coordinate upgrades and share pipelines | Library changes break multiple services at once |
| External applications | No control over upgrade schedule or configuration | Consumers stay on old versions for a long time, hit errors when migrating |
| Consumers on older JDKs | Constrained by platform APIs | Library accidentally requires a newer JDK |
| Consumers using JPMS | Use module path and module descriptor | Changes to exports, requires, or opens cause errors |
| Consumers using classpath | Use traditional class loading mechanism | Class, service loader, or dependency conflicts |
| Framework/plugin host | Library runs inside a container or separate classloader | Classloader leaks, lifecycle issues, and version conflicts |
| High-load consumers | Call APIs with high concurrency or large data | Lock contention, increased allocation, or latency |

Consumer information should be gathered from dependency inventories, build metadata, structured surveys, support issues, and authorized usage telemetry. Do not infer that one consumer represents all of them.

### 2.2. Determining the criticality of each consumer

Evaluate:

- Business criticality of the consumer.
- Number of affected applications or users.
- Ability to upgrade and roll back.
- Frequency of public API usage.
- Degree of customization or reliance on undocumented behavior.
- Requirements for JDK, framework, module system, and dependencies.
- Time needed by the consumer to verify a new release.

A consumer with small usage volume that serves a critical business function may need higher testing priority than a high-traffic consumer that is easy to replace.

### 2.3. Building a consumer matrix

The matrix is an input for selecting test combinations, not a list to execute every possibility mechanically.

| Representative consumer | JDK | Build/packaging | Usage pattern | Risks to watch |
| --- | --- | --- | --- | --- |
| Internal Service A | Minimum supported version | Maven, classpath | Synchronous API | Source and binary compatibility |
| Internal Service B | Current LTS JDK | Gradle, JPMS | API and ServiceLoader | Module descriptor and provider discovery |
| Plugin Application C | Host-supported JDK | Plugin classloader | Lifecycle and reflection | Classloader, resource cleanup |
| Data Processing App D | Newer JDK within supported range | Gradle, container | Batch and concurrency | Memory, throughput, thread safety |
| External Consumer E | Supported JDK version | Maven, shaded dependencies | Public API | Dependency conflicts and migration |

Consumer names in the table can be anonymized. Only store details needed to build coverage and reproduce defects.

## 3. Defining the public contract to protect

### 3.1. Public API surface

Catalog the elements that consumers are expected to use:

- Public classes, interfaces, enums, records, and annotations.
- Constructors, methods, fields, and generic signatures.
- Exported packages or packages publicized in documentation.
- Exceptions that may be thrown.
- Callbacks, listeners, SPIs, and Service Providers.
- Configuration, system properties, environment variables, and file formats.
- Exchanged data types, schemas, or protocols.
- Resource management and lifecycle rules.

Distinguish officially supported APIs from internal implementation details. However, if consumers already depend on an undocumented behavior, changing it can still create real-world impact. Evaluate usage data and feedback before concluding a change is harmless.

### 3.2. Dimensions of compatibility

| Compatibility dimension | Question to answer | Examples of potentially breaking changes |
| --- | --- | --- |
| Source compatibility | Does old consumer source code compile with the new library? | Removing a method, changing a generic signature, adding a checked exception |
| Binary compatibility | Do pre-compiled consumer binaries run with the new library? | Removing/changing a method descriptor, changing class/interface or constructor |
| Behavioral compatibility | Do the same calls still produce the promised behavior and results? | Changing processing order, default values, exceptions, or semantics |
| Serialization/protocol compatibility | Can old and new data be read/exchanged properly? | Renaming fields, enum values, or schema changes |
| Configuration compatibility | Is old configuration still recognized and interpreted correctly? | Changing properties, defaults, or precedence |
| Dependency compatibility | Can consumers resolve dependencies and avoid conflicts? | Upgrading a major dependency or changing transitive dependency scope |
| Performance compatibility | Are load and resource usage within acceptable bounds? | Increased allocation, lock contention, or latency |
| Operational compatibility | Do lifecycle, logging, and resource usage fit the host environment? | Failing to shut down executors, retaining threads or classloaders |

A change can be compatible in one dimension yet incompatible in another. For example, consumer source code may recompile successfully while previously compiled binaries fail to link.

### 3.3. Writing a compatibility policy

A compatibility policy should specify:

- Packages and APIs committed as supported.
- Minimum JDK and tested versions.
- Source and binary compatibility rules.
- How behavioral changes are handled.
- Deprecation policy and transition periods.
- Support for legacy data, configuration, and serialization.
- Scope of managed dependencies versus consumer-selected dependencies.
- Notification process for breaking changes and security fixes.

If a compatibility dimension is not guaranteed, state the limitation explicitly. Do not leave consumers to guess from version numbers or build success.

## 4. Selecting a layered testing strategy

### 4.1. Unit tests for internal logic

Unit tests verify rules and logic branches that can be isolated:

- Data validation and transformation.
- Calculation rules.
- Null handling, boundary values, and error cases.
- Retry, timeout, or state transition logic.
- Processing branches within adapters.

Unit tests should verify meaningful behavior, but they cannot replace testing through the public API or consumer environments.

### 4.2. Public API tests

Public API tests use the library like an independent consumer:

- Import only public packages and types.
- Instantiate objects via supported constructors or factories.
- Call APIs in the manner described in documentation.
- Verify results, exceptions, and lifecycle.
- Compile in a separate project against the packaged dependency.

The test project should reference the JAR artifact produced by the pipeline, not just internal source sets. This helps detect packaging issues, missing classes, or missing resources.

### 4.3. Integration tests with dependencies

Verify how the library interacts with:

- Database drivers and connection pools.
- HTTP clients or messaging clients.
- Logging frameworks.
- JSON/XML serializers.
- Service providers and plugin APIs.
- File system, network, or clock.

Prioritize testing officially supported dependency versions and high-risk boundaries. For external dependencies, use reproducible containers or sandboxes; avoid relying on live production services in regular pipelines.

### 4.4. Consumer contract tests

Consumer contract tests verify the specific assumptions consumers rely on:

- Names and signatures of used APIs.
- Input/output data types.
- Behavior on errors or invalid data.
- Callbacks, events, and interaction ordering.
- Configuration rules.
- Thread-safety or lifecycle if guaranteed.

Contract tests need an owner and versioning. Do not let a single consumer impose custom behavior as a universal contract if it is not a supported API.

### 4.5. Compatibility tests against previous versions

Consider maintaining:

- Sample consumer source compiled against the new library.
- Consumer binaries pre-compiled against an older version and executed with the new library.
- API diff checks between old and new artifacts.
- Verification of saved configuration and data from previous versions.
- Verification of deprecations and migration paths.

API diff tools can help detect signature and visibility changes, but they must be combined with behavioral tests and the compatibility policy. Tools cannot automatically determine whether every change breaks the business contract.

### 4.6. End-to-end tests using sample applications

Sample applications simulate how real consumers integrate the library:

- Declare the dependency like an external project.
- Use public configuration and entry points.
- Initialize, use, and close the library according to its lifecycle.
- Execute a representative business flow.
- Verify results and resources after completion.

It is unnecessary to create a sample application for every consumer. Choose a representative subset based on usage level, architecture, and risk.

## 5. Testing source and binary compatibility

### 5.1. Source compatibility

Source compatibility answers whether consumer source code can recompile against the new library version.

Changes to inspect:

- Removing or renaming public classes, methods, fields, or constructors.
- Reducing visibility.
- Changing parameter types or return types.
- Modifying generic bounds or type parameters.
- Adding checked exceptions to a method.
- Adding overloads that create ambiguity for existing calls.
- Changing interfaces that consumers implement.
- Changing annotations that affect code generation or frameworks.

Some changes may still compile in simple cases yet fail for consumers using overloads, lambdas, method references, or specific generic types. Therefore, compile tests should use representative consumer code rather than only testing a minimal call.

### 5.2. Binary compatibility

Binary compatibility checks whether consumer binaries compiled against an older library continue to link and run with the new library.

Risks include:

- Removed methods or constructors.
- Changed method descriptors.
- Changing a class to an interface or vice versa.
- Fields or methods no longer accessible.
- Hierarchy changes causing linkage errors.
- SPI changes preventing older providers from being discovered.

A useful check is to compile a consumer fixture once against the old library version, then run that binary on a classpath/module path containing the new library version. Do not recompile the fixture in this step, because recompiling only tests source compatibility.

### 5.3. Example two-way verification workflow

~~~text
Source compatibility:
1. Take a consumer-source fixture that uses the public API.
2. Point the dependency to the new library artifact.
3. Compile the fixture with each supported JDK/build mode.
4. Record compile errors and identify the related API changes.

Binary compatibility:
1. Compile the consumer fixture against the old library artifact.
2. Save the bytecode and dependencies of the fixture.
3. Swap only the library artifact to the new version.
4. Run the fixture without recompiling.
5. Record linkage errors, runtime errors, and observed behavior.
~~~

### 5.4. Do not equate API diff with complete compatibility

API diff can warn about removed methods or visibility changes. However, it is insufficient to confirm whether:

- Behavior preserves the exact semantics.
- Default configuration has changed.
- Dependencies conflict when consumers resolve them.
- Serialization or protocols remain compatible.
- Performance and resource lifecycle have degraded.

Diff results are one source of evidence in a compatibility review, not the final conclusion.

## 6. JDK, build tool, and module system matrix

### 6.1. JDK support matrix

The support policy should define:

- Minimum JDK to compile the library.
- Minimum JDK to run the library.
- JDKs tested in CI.
- JDKs supported on a best-effort basis, if any.
- End-of-support dates for a version.

Testing on the minimum JDK catches accidental use of newer APIs or inappropriate bytecode targets. Testing on newer JDKs catches runtime, reflection, security, and deprecation warning changes.

Do not just change `JAVA_HOME` and assume the matrix has been tested. Verify the compiler toolchain, execution runtime, target bytecode, and compatible dependencies.

### 6.2. Build tool matrix

If consumers are supported on Maven and Gradle, maintain minimal fixtures for each usage mode:

- Dependency declaration.
- Repository resolution.
- Transitive dependencies.
- Test/runtime classpath.
- Annotation processors or generated sources, if applicable.
- Packaging and shading, if within the supported scope.

You do not need to test every build tool version. Pick versions within the support policy and a high-risk representative combination.

### 6.3. Classpath and JPMS

If the library supports both classpath and the Java Platform Module System (JPMS), test both execution modes:

- The module descriptor has the correct module name.
- `exports` exposes only the intended packages.
- `requires` reflects actual dependencies.
- `opens` is used only when intentional reflection is required.
- Service providers are declared and discovered properly.
- The module path does not create split packages or module name conflicts.
- Consumers can access the APIs promised in documentation.

A library that runs on the classpath is not guaranteed to work on the module path. Testing needs a modular consumer fixture and a classpath fixture if both are supported.

### 6.4. Framework and runtime host compatibility

For libraries used inside frameworks or plugin hosts, consider:

- Supported framework versions.
- Startup and teardown lifecycle.
- Dependency injection and reflection.
- Context classloader.
- Thread pools and schedulers.
- Logging bridges.
- Plugin reload or unload mechanisms.

In particular, verify whether the library retains threads, classloaders, or resources after the consumer closes its context.

## 7. Testing dependencies and packaging

### 7.1. Dependency graph

A library can pull in transitive dependencies for which consumers already use a different version. Check:

- Direct and transitive dependencies.
- Compile/runtime/optional scopes.
- Version conflicts and dependency mediation.
- Dependencies excluded or overridden by consumers.
- CVEs and security update policies.
- Licenses and distribution requirements if part of the process.

Testing on a consumer fixture that includes common dependencies helps uncover conflicts that do not appear in the isolated library project.

### 7.2. Inspecting the published artifact

Verify JAR contents:

- Required classes and resources are present.
- Test classes or internal files are not packaged by mistake.
- Metadata, manifest, and module descriptor are accurate.
- Service provider metadata is preserved during packaging.
- License, notice, and version information are present per policy.
- Shading/relocation does not alter APIs or names used by consumers.

If publishing multiple artifacts such as main JAR, sources JAR, Javadoc JAR, or multi-release JAR, check consistency across them.

### 7.3. Dependency convergence and conflicts

Consumers may use a dependency version different from the one the library was tested against. Create a fixture with a representative dependency graph and verify:

- No linkage or class loading errors caused by class conflicts.
- Resolved versions meet minimum requirements.
- Optional dependencies are truly optional if declared as such.
- Logging and service providers are not duplicated or lost.

Do not force consumers onto a specific dependency version unless the library genuinely needs to control it. If there are version constraints, state them clearly and test those boundaries.

## 8. Testing behavior, exceptions, and lifecycle

### 8.1. Behavioral contract

The public contract needs to define:

- Valid and invalid inputs.
- Default values.
- Outcomes and side effects.
- Callback or event ordering, if promised.
- Idempotency rules.
- Retry and timeout conditions.
- Exceptions that may occur and how consumers should handle them.

Do not let tests depend on internal details like private method names unless required by the public contract.

### 8.2. Exception compatibility

Verify:

- Exception types under documented conditions.
- Checked exceptions versus unchecked exceptions.
- Cause chain and error codes, if part of the contract.
- No secrets or sensitive data leaked in messages.
- Whether exceptions are thrown synchronously or propagated via callbacks/futures.

Changing from a specific exception to a general exception can break consumer branch-based handling. Conversely, adding a checked exception can prevent existing consumer source code from compiling.

### 8.3. Resource lifecycle

For APIs that open files, sockets, connections, executors, or streams, check:

- Resources are created and released at the proper time.
- `close` can be called multiple times if the contract permits.
- Exceptions during close are handled appropriately.
- No threads or connections are retained after the consumer finishes.
- Consumer-owned resources are not closed if the library does not own them.
- Shutdown behavior is defined when tasks are in flight.

For example, if the library creates an internal executor, documentation should specify who closes the executor and which method triggers shutdown. Integration tests should confirm threads are no longer active after lifecycle completion.

### 8.4. Thread safety and concurrency

If the library claims to be thread-safe or is used in multi-threaded environments, test:

- Multiple threads calling the same instance.
- Multiple instances sharing dependencies.
- Concurrent state updates.
- Callbacks arriving in varying orders.
- Cancellation, timeout, and shutdown.
- Data visibility and consistency.

Document thread safety only within its verified scope. A class may be thread-safe for read methods while not supporting concurrent configuration alongside write methods.

## 9. Serialization, configuration, and persisted data

### 9.1. Serialization compatibility

If the library reads/writes data, check:

- JSON/XML field names and types.
- Enum values.
- Nulls, missing fields, and defaults.
- Date/time, timezone, and precision.
- Encoding and Unicode.
- Schema versions.
- Unknown fields and forward/backward compatibility.

Keep data fixtures from older versions to verify the new version can still read them when required by the contract. If formats change, test both old and new data.

### 9.2. Java native serialization

If the public API supports Java serialization, consider:

- `serialVersionUID`.
- Field and class hierarchy changes.
- Custom `readObject`/`writeObject`.
- Invariants after deserialization.
- Compatibility between object streams created by old and new versions.

Java native serialization carries specific security and lifecycle risks. Do not add it to new APIs without a clear reason; if already supported, test it and enforce safe deserialization policies.

### 9.3. Configuration

Verify:

- Property names and environment variables.
- Default values.
- Precedence among constructor, file, system properties, and environment variables.
- Handling of unknown properties or wrong types.
- Behavior when configuration is missing.
- Deprecation warnings and migration.

A change in defaults can preserve binary compatibility while drastically altering consumer behavior. This is why configuration and behavioral compatibility tests are needed.

## 10. Performance and resource testing in a multi-consumer context

### 10.1. Choosing representative workloads

Benchmarks should represent how consumers use the library:

- Input sizes and distributions.
- API call frequency.
- Concurrency and instance count.
- Read/write operation ratios.
- Warm-up and measurement duration.
- Allocated resources.
- Dependencies and network calls.

Do not extrapolate from a single-method microbenchmark to full-application performance. Use small benchmarks to spot local changes and integration/performance tests to measure costs in realistic usage flows.

### 10.2. Metrics to track

- Latency p50, p95, and p99.
- Throughput.
- Allocation rate and garbage collection.
- Heap usage and retained objects.
- Thread count, lock contention, and context switching.
- Connection usage and queue depth.
- CPU and I/O.

Compare on the same JDK, hardware, workload, and configuration, or document differences explicitly. Run repeated iterations and use baselines to avoid conclusions from a noisy single measurement.

### 10.3. Avoiding regressions from shared behavior

A library used by multiple applications can create aggregate impacts through:

- Shared thread pools.
- Static caches or singletons.
- Global system properties.
- Logging handlers.
- Shutdown hooks.
- Shared mutable state.

Test initializing multiple instances, running multiple consumers within the same JVM, and closing one consumer without affecting others if the library promises to support that model.

## 11. Managing changes, deprecation, and migration

### 11.1. Classifying changes

Each change should be evaluated on:

- Does the public API change?
- Is source/binary compatibility affected?
- Do semantics or defaults change?
- Do dependency and JDK requirements change?
- Can legacy data/configuration still be read?
- Do performance or resource usage change?
- Which consumers need to take action?

Review outcomes should be tied to release notes and the corresponding test plan.

### 11.2. Phased deprecation

When an API must be replaced:

1. Introduce the replacement API.
2. Mark the old API deprecated with migration details.
3. Retain the old API for the announced period if required by policy.
4. Provide migration examples.
5. Monitor usage of the old API if appropriate telemetry exists.
6. Remove it only per major release policy or announced timeline.

Do not rely on deprecation annotations as the sole notice if consumers need to know how to migrate. Release notes should describe impact and migration steps.

### 11.3. Migration tests

Maintain one or more consumer fixtures at older versions to verify:

- Upgrading the dependency completes cleanly.
- Legacy configuration is recognized.
- Legacy data is readable.
- The replacement API produces equivalent results as required.
- Deprecation warnings appear appropriately.
- No obsolete dependencies or classes remain after migration if required.

Migration tests should simulate how consumers actually upgrade, including updating build files and configuration.

## 12. Controlling the breadth of the test matrix

### 12.1. Avoid running every combination mechanically

The number of combinations can grow rapidly:

- Multiple JDKs.
- Multiple build tools.
- Classpath and module path.
- Multiple dependency versions.
- Multiple frameworks.
- Multiple operating systems.
- Multiple consumer patterns.

Not every combination carries risk or falls under the support policy. Select the matrix based on official support levels, consumer data, and change impact.

### 12.2. Combination selection strategies

You can combine:

- **Mandatory:** minimum JDK, current JDK, build modes, and module modes declared as supported.
- **Representative:** consumers with distinct architectures or dependencies.
- **Change-driven:** add combinations related to modified packages, SPIs, serializers, or dependencies.
- **Risk-based:** prioritize critical consumers and areas with past incidents.
- **Scheduled:** run a broader matrix nightly or before major releases.

Pairwise testing can reduce combinations when factors are relatively independent, but it does not replace testing known high-risk combinations or dependencies with complex interactions.

### 12.3. Sample test matrix

| Check | Minimum JDK | Current LTS JDK | Classpath | JPMS | Frequency |
| --- | --- | --- | --- | --- | --- |
| Unit tests | Yes | Yes | N/A | N/A | Every change |
| Public API compile fixture | Yes | Yes | Yes | Yes if supported | Every pull request |
| Consumer binary fixture | Key supported combinations | Yes | Yes | Yes if supported | Every release candidate |
| Integration dependencies | Representative combinations | Yes | Per consumer | Per consumer | Related PRs / periodic |
| Application samples | Representative combinations | Yes | Per sample | Per sample | Release candidate |
| Performance benchmarks | Standard environment | Standard environment | Per packaging | Per packaging | When changes affect performance |

Cells marked “Yes” should be concretely mapped to actual JDKs, build tools, and configurations in the project pipeline.

## 13. Organizing the pipeline for a library

### 13.1. Pull request pipeline

May include:

- Compiling with the minimum JDK.
- Unit tests and static checks.
- Public API compile fixture.
- API diff or compatibility check.
- Dependency and packaging checks.
- Fast integration tests for changed boundaries.

The goal is early feedback at a reasonable cost.

### 13.2. Nightly or scheduled pipeline

May run:

- A broader JDK/build tool matrix.
- JPMS and classpath fixtures.
- Representative dependency combinations.
- Consumer contract suite.
- Concurrency and resource lifecycle tests.
- Baseline-compared benchmarks.

### 13.3. Release candidate pipeline

Before publishing:

- Test the exact artifact as it will be published.
- Source and binary compatibility.
- End-to-end consumer samples.
- Migration and serialization fixtures.
- Release notes, deprecations, and dependency metadata.
- Security scans and license reviews per policy.
- Confirm all mandatory criteria and exceptions.

Do not merely test the source tree and publish an unverified artifact. Candidates must be verified using the exact JAR or package that consumers will download.

### 13.4. Preserving evidence

Each run should record:

- Version, commit, and artifact digest.
- JDK, build tool, OS, and module mode.
- Resolved dependency graph.
- Test suite/version and results.
- API diff report.
- Logs, traces, and benchmark results.
- Combinations not executed and why.
- Quality gate decisions.

That way, when a consumer reports an issue, the team can cross-reference it against the tested combinations.

## 14. Consumer feedback and handling compatibility incidents

### 14.1. Gathering reports with sufficient context

When a consumer reports an issue after upgrading, ask for or collect:

- Old and new library versions.
- JDK and build tool.
- Dependency tree or relevant dependencies.
- Classpath/module path and packaging method.
- Minimal reproduction steps.
- Expected/actual behavior.
- Sanitized exceptions and stack traces.
- Necessary configuration and data.
- Upgrade timing and other accompanying changes.

Do not require consumers to send source code or sensitive data beyond what is necessary. A small sanitized reproducer can be used.

### 14.2. Categorizing failures

| Failure type | Symptoms | Investigation direction |
| --- | --- | --- |
| Compile/source break | Consumer fails to compile | API signatures, generics, overloads, checked exceptions |
| Linkage/binary break | Linkage error or missing class/method | Descriptors, hierarchy, class loading, and dependencies |
| Behavioral regression | Runs but produces different results | Semantics, defaults, ordering, exceptions, and state |
| Dependency conflict | Class/version error at resolution or runtime | Dependency graph, mediation, shading |
| Environment incompatibility | Fails only on one JDK/OS/framework | Runtime APIs, reflection, module access |
| Resource/performance issue | Increased threads, memory, latency, or connections | Lifecycle, allocation, locks, and workload |

### 14.3. Turning incidents into test coverage

After identifying the root cause:

1. Create a minimal reproducer.
2. Identify the violated compatibility dimension.
3. Choose the appropriate testing layer.
4. Confirm the test fails on the defective artifact if possible.
5. Apply the fix and confirm the test passes.
6. Add the consumer/JDK/dependency combination if it represents a distinct risk.
7. Update the compatibility policy or documentation if the contract was unclear.

Do not just add a test for the first consumer if the root cause could affect all consumers using that API or dependency.

## 15. Comprehensive example: changing an API used by multiple applications

### 15.1. Context

The library provides the interface:

~~~java
public interface TokenProvider {
    Token createToken(UserContext context);
}
~~~

Multiple applications implement `TokenProvider` to issue tokens under custom policies. The library team wants to add audience information.

### 15.2. Assessing the change

Adding a new abstract method to the interface may cause consumers implementing the interface to fail compilation or encounter compatibility errors when running old binaries. Adding a default method may offer better compatibility, but requires checking method conflicts, default semantics, and how consumers override it.

The team needs to determine:

- Can an overload or new API be added while preserving the existing interface?
- What is the default audience value?
- Do legacy consumers need the old behavior?
- Does the old API need deprecation?
- Will pre-compiled consumer binaries continue to run?
- Are Javadoc and migration guides clear enough?

### 15.3. Required test suite

- Unit tests for audience generation rules.
- Public API compile fixture calling the new API.
- Consumer fixture implementing the legacy interface.
- Binary compatibility fixture compiled against the previous artifact.
- Behavioral tests for default audience.
- Tests when consumers override the method.
- Tests on minimum and current JDKs.
- Sample applications running on classpath and JPMS if supported.

### 15.4. Release conditions

Release only when:

- The API change is reviewed against the compatibility policy.
- Mandatory fixtures pass.
- No unaccepted binary/source breaks exist.
- Default behavior is documented.
- Migration/deprecation is announced.
- Release notes describe which consumers must take action.

If a breaking change is necessary, classify the version appropriately and provide a migration path per the library's policy.

## 16. Test plan template for a multi-consumer library

~~~text
Library name:
Current version / candidate:
Artifact coordinates:
Owner:
Compatibility policy version:

1. Consumer profile
- Consumer group:
- Business criticality:
- JDK:
- Build tool:
- Classpath / JPMS:
- Framework / runtime:
- Special dependencies:
- APIs/SPIs in use:

2. Public contract
- Public packages/types:
- Committed APIs and semantics:
- Exceptions:
- Configuration:
- Serialization/protocol:
- Lifecycle/thread-safety:

3. Compatibility scope
- Source compatibility:
- Binary compatibility:
- Behavioral compatibility:
- Dependency compatibility:
- JDK/build/module compatibility:
- Performance/operational compatibility:

4. Test matrix
- Unit/public API:
- Consumer compile fixture:
- Consumer binary fixture:
- Contract/integration:
- Application samples:
- Migration/serialization:
- Performance/concurrency:
- JDK/build/module combinations:

5. Release evidence
- Artifact digest:
- Test reports:
- API diff:
- Dependency report:
- Benchmarks:
- Known limitations:
- Breaking changes/deprecations:
- Consumer action required:
- Approval / exception:
~~~

## 17. Compatibility quality tracking metrics

You can track:

| Metric | Meaning |
| --- | --- |
| Compatibility test pass rate | Pass level across mandatory combinations |
| Consumer upgrade success | Rate of consumers upgrading successfully within observed scope |
| Consumer-reported regression | Compatibility bugs reported post-release |
| Binary/source break count | Number of breaking changes caught before release |
| Time to reproduce | Time needed to build a reliable reproducer |
| Dependency conflict rate | Frequency of dependency conflicts in consumer fixtures |
| Migration completion | Progress completing transition off deprecated APIs |
| Performance delta | Changes in latency, throughput, and resource usage on standard workloads |

Do not use a single overall percentage as a proxy for all consumers. Report by JDK group, build mode, framework, or criticality when data permits. Silence from consumers does not automatically mean an upgrade succeeded.

## 18. Checklist for designing a multi-consumer Java library strategy

- [ ] Identified consumer groups and key environment characteristics.
- [ ] Maintained an inventory of JDKs, build tools, module modes, and dependencies.
- [ ] Identified public APIs, SPIs, configuration, and protocols.
- [ ] Compatibility policy explicitly states source, binary, and behavioral compatibility.
- [ ] Minimum JDK and supported versions are tested.
- [ ] Public API compile fixture runs as an independent consumer.
- [ ] Binary fixture compiled against previous versions exists.
- [ ] Contract/integration tests cover critical boundaries.
- [ ] Representative consumer samples exist and test the actual published artifact.
- [ ] Classpath and JPMS are tested if both are supported.
- [ ] Dependency graph, transitive dependencies, and packaging are verified.
- [ ] Serialization, legacy configuration, and migration are tested where applicable.
- [ ] Exceptions, lifecycle, resource cleanup, and thread-safety are tested per contract.
- [ ] Performance benchmarks use comparable workloads and baselines.
- [ ] Matrix is selected by support policy and risk, not run across all combinations unconditionally.
- [ ] Pipeline preserves artifacts, environment versions, and evidence.
- [ ] Breaking changes and deprecations include migration guides and release notes.
- [ ] Process exists to intake, reproduce, and convert consumer incidents into regression tests.
- [ ] Quality gate specifies mandatory combinations, exceptions, and approvers.

The testing strategy for a multi-consumer Java library must prove more than that library source code compiles and unit tests pass. When the public contract, consumer environments, source/binary/behavioral compatibility, dependencies, lifecycle, and performance are tested against an intentional matrix, the release team gains more trustworthy evidence and consumers can upgrade with well-understood risks.
