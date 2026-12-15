# Auditing Application Libraries Before Strong Encapsulation

> **Chapter:** Integrated Practice  
> **Scope:** Reviewing dependencies before running an application on Java 16 or later. This lesson combines dependency trees, jdeps, reflection checks, library compatibility evaluation, replacing internal APIs, and testing on the target JDK. The goal is to pinpoint components accessing JDK internals and build a verifiable migration plan.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why strong encapsulation affects legacy Java applications and libraries.
2. Inventory the dependencies actually present at runtime.
3. Use jdeps to detect bytecode references to JDK internals.
4. Locate dynamic reflection paths that static analysis cannot fully see.
5. Evaluate library release notes and JDK support matrices.
6. Distinguish between public access, deep reflection, and module readability.
7. Upgrade or replace dependencies with supported versions/APIs.
8. Verify results on the target JDK and remove temporary compatibility flags.

## 1. Context: What Does Strong Encapsulation Change?

Since Java 9, the JDK has been divided into modules. Each module only exports its public API packages to other modules. A class with the public modifier inside a non-exported package can still be blocked when another module tries to access it.

Java 16 changed the default under JEP 396: strong encapsulation is enforced more broadly for internal JDK packages. Java 17 continued under JEP 403 and removed the broad relaxation mechanism via the --illegal-access option.

This commonly exposes issues in legacy libraries:

- Libraries directly call classes in packages such as sun.* or jdk.internal.*.
- Frameworks use reflection to read private fields or invoke private methods on JDK classes.
- Bytecode, mocking, or instrumentation libraries rely on internal JVM structures.
- Outdated transitive dependencies are pulled into runtime by frameworks without the team realizing it.
- Plugins or agents only run when granted broad access to JDK packages.

Failures can surface at startup, when running a rarely used feature, during object serialization, or while generating proxies. Building successfully on a new JDK does not prove the entire application is compatible.

### Common Errors

| Message | Common Meaning | Investigation Direction |
| --- | --- | --- |
| InaccessibleObjectException | Reflection is denied access to the target member/package | Find the framework calling setAccessible or privateLookupIn |
| IllegalAccessError | Bytecode accesses a type/member not exported by the module or lacking permission | Identify caller, source module, and package |
| package is not visible | Compiler cannot access a package per the module graph | Check exports and requires |
| NoSuchMethodError / NoClassDefFoundError | Incompatible dependency or wrong version loaded at runtime | Inspect dependency resolution and classpath |
| JDK internals warning | Code or a library uses an internal API | Find the class and dependency emitting the warning |

Not every error above is caused by strong encapsulation. NoSuchMethodError may simply be a library version conflict. Preserve the full stack trace and identify the root cause before changing JVM options.

## 2. Preparing a Repeatable Baseline

Before modifying dependencies, record the exact environment used to reproduce failures:

- JDK vendor, feature version, update/build, and VM name.
- Operating system, CPU architecture, and application packaging format.
- Actual classpath or module path.
- Resolved runtime dependencies, including transitive dependencies.
- JVM options from scripts, service managers, containers, and environment variables.
- Stack traces, warning logs, and business actions triggering the failure.
- Test results on the JDK currently running production.

Run using the exact executable the application uses:

```bash
java -version
java -XshowSettings:properties -version
```

If the service uses a JDK outside PATH, invoke that binary by its absolute path. Results from a developer machine are invalid if production uses a different vendor or build.

Create a build that can be rolled back. Record artifact checksums and save the dependency tree before upgrading so before/after states can be compared.

## 3. Inspecting Runtime Dependencies

The goal is to find every library actually loaded when the application runs, not only directly declared dependencies.

### Maven

Export the dependency tree in runtime scope:

```bash
mvn dependency:tree -Dscope=runtime
```

Narrow down to a specific library:

```bash
mvn dependency:tree -Dscope=runtime -Dincludes=groupId:artifactId
```

Read the dependency path to see which library pulls in the older version. If a framework expects a newer version but dependency management or a BOM pins it to an older one, runtime can still end up with the incompatible version.

### Gradle

List the runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Find why a particular version was selected:

```bash
./gradlew dependencyInsight --dependency library-name --configuration runtimeClasspath
```

Check the configurations actually used to run services, workers, plugins, or integration tests. A dependency present only on the test classpath may not appear in production; conversely, runtime plugins may add libraries not fully reflected in the main compile configuration.

### Categorizing Dependencies

| Category | Examples | What to Check |
| --- | --- | --- |
| Core framework | Dependency injection, web framework | JDK matrix, module support, reflection |
| Persistence | ORM, JDBC driver | Proxies, entity mapping, native drivers |
| Serialization | JSON/XML mapper | Constructor binding, private field access |
| Bytecode | Proxy, mocking, instrumentation | JDK internals, class definition, agents |
| Logging | Logging API and provider | Resolved provider version |
| Plugins | Plugin engine, script engine | Class loaders, SPI, and lifecycle |
| Native | JNI, native libraries | OS/CPU support and library loading mechanism |

Record the actual resolved version, dependency origin, runtime scope, and owner. Do not evaluate a library solely from the artifact name or version written in a build file.

## 4. Using jdeps to Find JDK Internals

jdeps analyzes dependencies at the class/package/module level. The --jdk-internals option detects bytecode references to internal JDK APIs and often suggests public replacements if available.

Scan the application along with its runtime classpath:

```bash
jdeps --jdk-internals --recursive --class-path "lib/*" app.jar
```

Scan a specific suspect dependency directly:

```bash
jdeps --jdk-internals --recursive lib/legacy-library.jar
```

For multi-release JARs, select the bytecode version matching the runtime under inspection:

```bash
jdeps --multi-release 17 --jdk-internals --recursive lib/library.jar
```

Check the exact syntax and options of the JDK in use:

```bash
jdeps --help
```

### Reading the Output

For each reported reference, record:

- The class owning the reference.
- The internal package or class being called.
- The dependency containing that class.
- The suggested public API, if any.
- The library version that removes the reference.
- Tests needed after upgrading or replacing the library.

Do not treat a warning as proof that the library will definitely crash on every JDK. Some internal APIs remain exported for compatibility, yet they carry no Java SE API stability guarantees. Evaluate against the target JDK and vendor support policy.

### Limitations of jdeps

jdeps analyzes references statically observable in bytecode. It does not reliably detect:

- Reflection using class/field/method names loaded from strings or configuration.
- Classes dynamically loaded by plugins.
- Bytecode generated at runtime.
- Native code or JNI accessing JVM internals.
- Execution paths triggered only when a rare feature is called.

Therefore, zero warnings does not guarantee the application uses no JDK internals. Combine jdeps with source/configuration reviews and integration tests.

### Artifacts with Nested Dependencies

Some executable JARs package libraries inside nested directories such as BOOT-INF/lib or WEB-INF/lib. Do not assume a single scan command analyzed every nested JAR. Use your build tool's dependency tree or extract runtime libraries into a temporary inspection directory, then run jdeps on each JAR needing review.

Do not modify release artifacts during inspection; save reports separately for comparison.

## 5. Auditing Reflection and Dynamic Class Loading

Strong encapsulation often exposes reflection errors later than bytecode reference errors. Audit source code and configuration of both the application and its frameworks.

APIs and patterns to search for:

```java
setAccessible(true)
trySetAccessible()
getDeclaredField(...)
getDeclaredMethod(...)
getDeclaredConstructor(...)
MethodHandles.privateLookupIn(...)
Class.forName(...)
```

These calls are not automatically bugs. Reflection into application classes or properly opened APIs can still be valid. Identify the target package and the module that owns it.

### Searching Source Code

Use text search to build a review list:

```bash
rg -n "setAccessible|trySetAccessible|privateLookupIn|getDeclaredField|getDeclaredMethod|Class\.forName" src
```

Search for internal package names in source:

```bash
rg -n "sun\.|jdk\.internal\.|com\.sun\." src
```

Matches must be reviewed in context. A string appearing in documentation or test fixtures does not necessarily indicate actual runtime access.

### Auditing Configuration and Extension Points

Check:

- Plugin class names in configuration files.
- Provider lists and service descriptors.
- Framework scanning of private fields/constructors.
- Agents passed via -javaagent.
- Startup scripts adding module options.
- Thread context class loaders and global caches.
- Tests that only run in development environments.

If plugins are discovered by arbitrary class names, evaluate using ServiceLoader and a public SPI to establish a more stable extension contract.

## 6. Distinguishing Access Types Before Fixing

Not every module issue requires the same flag or change.

| Case | Mechanism Involved | Resolution |
| --- | --- | --- |
| Accessing public type in unexported package | exports or --add-exports | Prefer public APIs; if an application package, export the right package |
| Deep reflection into private members | opens or --add-opens | Upgrade the framework or open specific application packages |
| Calling module does not read source module | requires or --add-reads | Fix the module graph when genuinely needed |
| Calling internal API without contract | JDK internal API | Replace with Java SE API or documented vendor API |
| Loading plugins | ServiceLoader/SPI | Use interfaces and provider contracts |

--add-exports does not grant deep reflection. --add-opens does not turn a package into a Java SE API and does not let source code import public types at compile time if the package remains unexported.

On JDK 16, --illegal-access=permit served as a temporary compatibility bridge for certain packages carried over from JDK 8. JDK 17 under JEP 403 removed this relaxation mechanism; its values no longer reopen access. Do not include --illegal-access in configurations for modern JDKs.

## 7. Evaluating Compatibility of Each Library

For each at-risk dependency, check the following sources:

1. Release notes for the current version and the planned upgrade version.
2. The maintainer's JDK support matrix.
3. Migration guides when crossing major versions.
4. Issue trackers regarding InaccessibleObjectException, IllegalAccessError, or JDK internals.
5. Module descriptors, automatic module names, and classpath/module path support.
6. Upgrade requirements for related dependencies.
7. Native libraries, agents, or separately released plugins.

### Sample Evaluation Table

| Dependency | Current Version | Target Version | Compatibility Evidence | Decision |
| --- | --- | --- | --- | --- |
| Core framework | Record resolved version | Record planned version | Release notes and JDK matrix | Upgrade / replace / investigate |
| ORM | Record resolved version | Record planned version | Mapping tests and module support | Upgrade / replace / investigate |
| JSON mapper | Record resolved version | Record planned version | Serialization/reflection tests | Upgrade / replace / investigate |
| Bytecode/agent | Record resolved version | Record planned version | JDK support and agent tests | Upgrade / replace / investigate |
| Plugin | Record resolved version | Record planned version | SPI and class loader tests | Upgrade / replace / investigate |

Do not mark a dependency compatible just because the application compiles. Test the features the library performs at runtime.

## 8. Choosing Supported Replacement APIs

When application code directly uses an internal API, state the requirement first, then find a public API providing the right semantics.

| Need | Public API to Evaluate |
| --- | --- |
| Base64 encoding/decoding | java.util.Base64 |
| Atomic counters/references | AtomicInteger, AtomicLong, AtomicReference |
| Variable access with memory semantics | VarHandle |
| Binary buffers and I/O | ByteBuffer, channel APIs |
| Date and time | java.time |
| XML parsing/transformation | JAXP |
| Extensions/plugins | ServiceLoader and SPI |
| Java compilation/analysis | javax.tools and javax.lang.model |
| Native interop on modern JDKs | Foreign Function & Memory API standardized in JDK 22 |

These are need-based alternatives, not one-to-one mappings for every internal API. Verify the API's introduction version and runtime baseline before adopting it.

### Example: Replacing Internal Base64

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

String input = "strong encapsulation";
byte[] bytes = input.getBytes(StandardCharsets.UTF_8);

String encoded = Base64.getEncoder().encodeToString(bytes);
byte[] decoded = Base64.getDecoder().decode(encoded);
String output = new String(decoded, StandardCharsets.UTF_8);
```

java.util.Base64 has been a Java SE API since Java 8. There is no need to access the JDK's internal encoder.

### Example: Plugins via ServiceLoader

```java
import java.util.ServiceLoader;

ServiceLoader<PaymentProvider> providers =
        ServiceLoader.load(PaymentProvider.class);

for (PaymentProvider provider : providers) {
    provider.process();
}
```

With named modules, the consuming module declares uses and the provider module declares provides ... with ... in its module descriptor. This establishes an extension point with an explicit contract, reducing the need to probe class loaders or invoke internal constructors.

## 9. Planning Dependency Upgrades or Replacements

Once the report is ready, classify each finding:

| Priority | Criterion | Action |
| --- | --- | --- |
| High | Library calls internal API and fails on target JDK | Upgrade or replace immediately; block release if critical features fail |
| Medium | Internal API present but failure not yet reproduced | File an issue, inspect release notes, and add targeted tests |
| Monitor | Reference is not on the runtime path or belongs only to build tools | Document scope and verify production artifacts |
| Unacceptable | No supported release, no tests, and requires uncontrolled broad permissions | Replace library or defer runtime upgrade with a plan |

Typical order of preference:

1. Upgrade the library to a version officially supported on the target JDK.
2. Upgrade transitive dependencies according to the compatibility matrix.
3. Replace unmaintained libraries if no suitable fix exists.
4. Update application code to use Java SE APIs.
5. Use narrow, temporary, time-boxed module permissions only if needed to maintain service during migration.

Do not upgrade all dependencies at once if it makes isolating regressions hard. Group related dependencies, then build and test after each batch.

## 10. Using Controlled Temporary Module Flags

If a dependency cannot be upgraded immediately, a narrow flag may be required to keep the service running during transition. Before adding one, identify the source module, package, and target module.

Example where a library on the classpath needs deep reflection into a JDK package:

```bash
java --add-opens=java.base/java.lang=ALL-UNNAMED -jar application.jar
```

Example where code needs access to a public type in an unexported package:

```bash
java --add-exports=java.base/sun.nio.ch=ALL-UNNAMED -jar application.jar
```

The two flags serve different purposes. Only add packages proven necessary and grant them only to the appropriate target module. ALL-UNNAMED is broad because it applies to every unnamed module in the process.

Every temporary flag must document:

- The dependency and version requiring the permission.
- Source module/package/target module.
- Reproducible error when the flag is removed.
- Planned library version or code change that eliminates the flag.
- Owner and review/removal date.
- Test confirming the application runs without the flag after migration.

Do not use --illegal-access on JDK 17 or later. Do not turn --add-opens or --add-exports into permanent configuration without an owner and justification.

## 11. Integrated Practice: Auditing an Application

Suppose a Java application has a web framework, ORM, JSON mapper, bytecode library, and a plugin built by another team. The application runs on an older JDK and needs to move to JDK 17 or newer.

### Step 1: Capture the Current State

- Record java -version, vendor, OS, and architecture.
- Save the startup command along with all JVM options.
- Export the Maven dependency tree or Gradle runtimeClasspath.
- Save stack traces and module access logs.
- Save artifacts and checksums.

### Step 2: Scan for JDK Internals

Run:

```bash
jdeps --jdk-internals --recursive --class-path "lib/*" app.jar
```

Run individually on suspect JARs if dependencies are not fully analyzed from the main artifact. Record the class, package, and owning library for each reference.

### Step 3: Audit Reflection

Search for setAccessible, trySetAccessible, privateLookupIn, getDeclaredField, and Class.forName across sources and configuration. For third-party libraries, inspect release notes, module docs, and issue trackers.

### Step 4: Create a Decision Table

| Finding | Owner | Evidence | Action |
| --- | --- | --- | --- |
| Framework accesses JDK private member | Framework | InaccessibleObjectException | Upgrade framework |
| Bytecode library references internal package | Direct dependency | jdeps report | Upgrade to version supporting target JDK |
| Plugin uses class name in config | Plugin team | Reflection/config review | Evaluate ServiceLoader/SPI |
| Application code calls internal class | Application | Source search and jdeps | Replace with Java SE API |

Replace placeholders with the actual dependency names, versions, and classes from the application under review. Do not treat the sample table as a verdict on any specific library.

### Step 5: Upgrade in Batches

- Upgrade the core framework and foundational dependencies.
- Upgrade ORM/drivers and JSON mappers.
- Upgrade bytecode libraries, mocking libraries, and agents.
- Update plugins or replace extension contracts.
- Refactor application code still calling internal APIs.

After each batch, save the new dependency tree, build the artifact, and run the corresponding tests.

### Step 6: Run Tests on the Target JDK

Minimum tests:

- Application startup.
- Authentication and core requests.
- Persistence, transactions, and lazy loading.
- Serializing/deserializing legacy data.
- Proxies, dependency injection, and reflection.
- Plugin discovery and class loading.
- Background jobs, schedulers, and shutdown.
- Production-like packaging/containers.

Test both classpath and module path if the product supports both deployment modes. Do not treat classpath tests as proof that the module path works properly.

### Step 7: Remove Temporary Flags

Remove each --add-opens or --add-exports one by one. Re-run relevant tests and verify no errors remain. If an error returns, that dependency or reflection path has not been resolved.

### Step 8: Automate Checks in CI

Keep the dependency tree, jdeps report, and runtime tests in the pipeline. When dependencies change, review newly introduced internal APIs. When upgrading the JDK, re-run the compatibility matrix instead of reusing results from the previous JDK.

## 12. Post-Migration Verification

A completed migration needs evidence across three layers:

| Layer | Evidence |
| --- | --- |
| Dependency | Runtime tree no longer contains unsupported legacy versions; release notes confirm target JDK |
| Bytecode/module | jdeps reports no unapproved internal references; module graph and access permissions are accounted for |
| Runtime | Integration tests, reflection paths, plugins, and packaging run on the target JDK without unjustified open flags |

Re-run jdeps:

```bash
jdeps --jdk-internals --recursive --class-path "lib/*" app.jar
```

Compare before and after reports. If findings remain, document the reason and owner clearly; do not hide findings by adding broader JVM flags.

### Limitations to Document

- jdeps does not fully detect dynamic reflection or native code.
- Tests cannot cover every plugin or configuration loadable in production.
- An internal API that still works in one JDK is not guaranteed in the next JDK.
- A library claiming support for a new JDK still requires testing with the exact version and features the application uses.
- Zero warnings does not replace behavioral, security, and performance testing.

## 13. Workflow Diagram

```mermaid
flowchart TD
    A["Select target JDK"] --> B["Record runtime and JVM options"]
    B --> C["Export runtime dependency tree"]
    C --> D["Run jdeps --jdk-internals scan"]
    D --> E["Audit reflection, plugins, and agents"]
    E --> F["Map each finding to a dependency"]
    F --> G{"Version supporting target JDK available?"}
    G -->|Yes| H["Upgrade dependency"]
    G -->|No| I["Find replacement API or swap library"]
    H --> J["Build and run tests"]
    I --> J
    J --> K{"Tests and jdeps pass?"}
    K -->|No| F
    K -->|Yes| L["Remove temporary module flags"]
    L --> M["Re-run tests on target JDK"]
    M --> N["Archive reports and add CI checks"]
```

## 14. Completion Checklist

| Item | Verification Question |
| --- | --- |
| Runtime | Recorded exact JDK vendor/build, OS, architecture, and production JVM options? |
| Dependency tree | Exported runtime dependencies and identified transitive dependencies? |
| jdeps | Scanned the application and runtime JARs with --jdk-internals? |
| Nested JARs | Verified dependencies packaged inside nested archives? |
| Reflection | Audited setAccessible, privateLookupIn, Class.forName, and plugin configurations? |
| Compatibility | Reviewed library release notes and JDK support matrices? |
| Modules | Distinguished exports, opens, readability, and internal APIs? |
| Migration | Upgraded/replaced dependencies or updated code in a controlled sequence? |
| Testing | Tested startup, persistence, serialization, plugins, and shutdown on target JDK? |
| Flags | Removed --illegal-access and unnecessary open flags? |
| Evidence | Archived dependency trees, jdeps reports, test results, and artifact checksums? |
| CI | Automated checks to detect dependency regressions? |

## 15. Practice Exercises

### Exercise 1 — Dependency Tree

Use Maven or Gradle to export the runtime dependency tree. Pick a transitive dependency, trace which dependency pulls it in, and document how the build tool resolves the final version.

### Exercise 2 — jdeps Scan

Run jdeps --jdk-internals on an application and a runtime library. Record the owning class, internal package, owning dependency, and suggested replacement API.

### Exercise 3 — Finding Reflection

Search for calls to setAccessible, trySetAccessible, privateLookupIn, and Class.forName in source code. Classify valid cases, cases needing module opens, and cases depending on JDK internals.

### Exercise 4 — Evaluating Release Notes

Choose a framework in use. Compare the current version with the version supporting the target JDK; document dependency upgrade requirements and changes that may affect the application.

### Exercise 5 — Distinguishing Permission Types

Create two scenarios: calling a public type in an unexported package and performing deep reflection on a private field. Choose exports/add-exports or opens/add-opens and explain why the two mechanisms are not interchangeable.

### Exercise 6 — Evidence-Based Migration

Upgrade a dependency that uses an internal API, run tests before and after, re-scan with jdeps, and try removing module open flags. Save the results and explain what still requires monitoring.

### Exercise 7 — Adding to CI

Design a CI job that runs the dependency tree, jdeps, and integration tests on the target JDK. Define a failure condition when a new dependency introduces a JDK internal API into runtime.

## Official Documentation

- [JEP 396 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396) — default strong encapsulation changes in Java 16.
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403) — strong encapsulation in Java 17 and removal of the --illegal-access mechanism.
- [Java SE 25 — jdeps](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html) — dependency analysis and the --jdk-internals option.
- [Java SE 25 — javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — module options and compile-time exports.
- [Java SE 25 — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — runtime module options.
- [Java SE 25 — Module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html) — exports, opens, and module relationships.
- [Java SE 25 — ServiceLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html) — SPI for provider loading.

**Guiding Principle:** Inspect runtime dependencies first, use jdeps to find bytecode references, and separately audit dynamic reflection. Upgrade or replace libraries based on compatibility evidence, run tests on the exact target JDK, and then remove transitional flags. Strong encapsulation is a boundary to respect in long-term design; an open flag should exist only with a clear justification, narrow scope, and expiration date.
