# Testing JDK Upgrades and Progressively Narrowing Access Exceptions

When upgrading an application from JDK 16 to JDK 17 or newer JDKs, a common failure is a library using reflection to read or modify internal JDK components. The application may compile cleanly yet stop at runtime with **InaccessibleObjectException** or **IllegalAccessError**. Errors sometimes appear only inside ORMs, serializers, dependency injection, bytecode libraries, monitoring agents, or test suites.

The primary cause is **strong encapsulation**. JDK 16 made strong encapsulation the default while still retaining a relaxation mechanism for certain legacy accesses. From JDK 17 onward, that global relaxation mechanism was removed. Therefore, upgrading the JDK requires auditing dependencies, testing on the target runtime, and progressively narrowing each remaining **--add-opens** or **--add-exports** exception.

Within the Java 16 module, this content prepares for upgrading to modern JDKs. The emphasis is on detecting internal dependencies, classifying the right access permission, replacing with supported APIs, and managing narrowly scoped exceptions with an owner and removal plan.

## 1. What does strong encapsulation change?

The module system was introduced in Java 9 to divide the JDK into modules and control which packages other modules can access. A package may exist in the JDK without being exposed as a public API. The fact that a class can be found on the classpath does not mean applications have permission to access every package, field, or method of that class.

JDK 16 and JDK 17 have an important difference:

| Version | Encapsulation-Related Behavior |
|---|---|
| JDK 9–15 | Had a relaxed strong encapsulation mechanism to preserve certain legacy reflective accesses, often accompanied by warnings. |
| JDK 16 | JEP 396 made strong encapsulation the default; relaxed mode could still be chosen for certain legacy packages via **--illegal-access=permit**. |
| JDK 17 onward | JEP 403 removed global relaxation capability. Internal accesses are blocked by default; **--illegal-access** has no effect. |

This affects code accessing non-public fields or methods of JDK APIs via reflection, as well as code referencing internal packages such as **sun.*** or **jdk.internal.***.

For example, a library might use reflection to access a private field inside a class belonging to **java.base**. Calling **setAccessible(true)** used to work in some older setups, yet on JDK 17+ it can throw **InaccessibleObjectException** if the package is not open to the library's module.

Strong encapsulation allows the JDK to change internal implementations without having to preserve compatibility with every unsupported dependency. Applications should rely on Java SE APIs or officially published JDK APIs.

## 2. Do not use --illegal-access in modern configurations

**--illegal-access** was a transitional mechanism during module system adoption. On JDK 17 and later, this option is obsolete and no longer alters access permissions. Whether passing **permit**, **warn**, **debug**, or **deny**, the JVM may merely emit a warning that the option is ignored.

Therefore:

- Remove **--illegal-access=permit** from launch scripts, services, containers, and deployment configurations.
- Do not add **--illegal-access=deny** as a substitute for testing on the new JDK; on JDK 17+ it also has no effect.
- Do not treat an application running on JDK 16 with relaxed configuration as proof of JDK 17+ compatibility.
- Run directly on the target JDK, without global opening options, to uncover accesses that need fixing.

JDK 16 can be kept in the test matrix as a comparison baseline when migrating legacy systems. Do not use JDK 16's relaxed access mode as a long-term operational configuration.

## 3. Distinguishing exports, opens, and reads

These three concepts solve three different problems in the module system:

| Mechanism | What Permission Does It Grant? | Use Case |
|---|---|---|
| **exports** | Allows other modules to access public types in the exported package. | A module's public API needs to be called directly by other modules. |
| **opens** | Permits deep reflection into types and members in the package. | Frameworks need to read private fields, constructors, or metadata via reflection. |
| **requires** / readability | Establishes a module-reading relationship to another module. | A module needs to use types exposed by a dependent module. |

Corresponding command-line options:

- **--add-exports**: supplements public access to an unexported package.
- **--add-opens**: opens a package for deep reflection at runtime.
- **--add-reads**: supplements a read relationship between modules.

Do not use **--add-opens** to fix a missing package on the module path, and do not use **--add-exports** to fix reflection errors on private fields.

### 3.1. exports is for public API access

When module A needs to use public types in a package of module B, that package must be exported by B and A must read B.

~~~java
module com.example.library {
    exports com.example.library.api;
}
~~~

The application module declares:

~~~java
module com.example.application {
    requires com.example.library;
}
~~~

If the package is not exported, code can encounter access errors at compile time or linkage time. **--add-exports** can temporarily supplement permission at compile time or runtime, but if it is an internal JDK package, seek a replacement API.

### 3.2. opens is for deep reflection

Frameworks such as serializers, ORMs, or dependency injection containers may need to access private fields in application packages. If the package belongs to a module controlled by the development team, declare opening the exact package to the exact framework:

~~~java
module com.example.application {
    requires org.example.json;
    exports com.example.application.api;
    opens com.example.application.model to org.example.json;
}
~~~

In this example, the public API is exported separately, while model is opened solely to the module needing reflection. There is no need to open the entire module if the framework reads only one package.

**open module** opens all packages for deep reflection. Use it only when that behavior is genuinely needed across the entire module; for new applications, prefer package-scoped **opens**.

### 3.3. reads only adjusts the module graph

If module A needs to read module B yet the module descriptor lacks an appropriate declaration, **--add-reads** can add a read edge:

~~~bash
java --add-reads com.example.application=ALL-UNNAMED \
  --module-path mods \
  -m com.example.application/com.example.application.Main
~~~

This option does not export packages and does not open private fields. Use it only after confirming the error lies in the readability relationship. For applications you develop, prefer fixing **requires** in **module-info.java**.

## 4. Classifying errors before adding exceptions

Not every error appearing after a JDK upgrade is caused by strong encapsulation. Read the exception type, package/module in the message, and stack trace before changing JVM options.

| Symptom | Common Cause | Resolution |
|---|---|---|
| **InaccessibleObjectException** | Reflection attempts to access a non-public member in an unopened package. | Upgrade library or open the exact package to the exact module using **opens** or temporary **--add-opens**. |
| **IllegalAccessError** | Bytecode accesses an unexported type/member or lacks module permission. | Check package exports, module readability, and dependencies; consider **--add-exports** only when the API used is understood. |
| Compile error reporting package not visible | Source references an unexported package or unread module. | Fix module descriptor or dependencies; do not blindly add **--add-opens**. |
| **ClassNotFoundException** / **NoClassDefFoundError** | Missing dependency, unresolved module, or wrong classpath/module path. | Check packaging, module path, and dependency graph. |
| **NoSuchMethodError** / **NoSuchFieldError** | Binary compiled against a different library version than runtime or API changed. | Synchronize dependency versions and rebuild. |
| **NoSuchMethodException** / **NoSuchFieldException** | Reflection looks for a nonexistent member or member name changed. | Check framework version and code; opening a package does not create missing members. |

**InaccessibleObjectException** is a direct indicator of blocked reflective access. For other errors, verify the cause before adding flags.

## 5. Auditing dependencies with jdeps

**jdeps** is the dependency analysis tool in the JDK. The **--jdk-internals** option finds bytecode references to internal JDK APIs.

Example checking an application JAR and bundled libraries:

~~~bash
jdeps --jdk-internals \
  --class-path 'lib/*' \
  build/inventory-application.jar
~~~

If the application has multiple JARs, run it on each product JAR and critical dependency:

~~~bash
jdeps --jdk-internals --class-path 'lib/*' lib/framework-adapter.jar
jdeps --jdk-internals --class-path 'lib/*' lib/vendor-client.jar
~~~

For modular applications, specify the module path and module to analyze:

~~~bash
jdeps --jdk-internals \
  --module-path 'mods:lib' \
  --module com.example.application
~~~

For multi-release JARs, you can specify the release to analyze:

~~~bash
jdeps --jdk-internals \
  --multi-release 25 \
  --class-path 'lib/*' \
  build/inventory-application.jar
~~~

Run **jdeps** from the target JDK or a newer JDK corresponding to the release under test. Read the entire output and record which dependency references which internal API, which class calls it, and the library version.

### 5.1. jdeps cannot detect all reflection

**jdeps** analyzes static bytecode. It cannot guarantee detecting all dynamic accesses, especially when code:

- Constructs class, field, or method names from configuration strings.
- Calls **Class.forName**, **getDeclaredField**, **getDeclaredMethod**, or **setAccessible** along runtime branches.
- Uses **MethodHandles.privateLookupIn** for deep access.
- Loads plugins or classes via custom class loaders.
- Performs access from native code or agents.

Therefore, clean **jdeps** results do not replace integration testing. You must run real flows, including serialization, ORM, dependency injection, mocking, instrumentation, logging, and native integration if used by the application.

### 5.2. Checking a library's module name

When needing to open a package to a specific module, you must know the library's exact module name. Inspect it with:

~~~bash
jar --describe-module --file lib/example-framework.jar
~~~

A library may be an explicit module, an automatic module, or reside on the classpath in the unnamed module. Do not infer the module name solely from the JAR filename.

## 6. Auditing source code and libraries using reflection

After **jdeps**, audit source code and configuration for dynamic accesses. Keywords to search include:

~~~text
setAccessible
trySetAccessible
getDeclaredField
getDeclaredMethod
getDeclaredConstructor
privateLookupIn
sun.
jdk.internal.
com.sun.
~~~

This is a starting checklist, not a conclusion that every match is wrong. Some **com.sun.*** packages are published in specific APIs; check API documentation rather than relying solely on package names.

Inspect transitive dependencies and test-only tools as well:

- ORMs and persistence providers.
- JSON/XML serializers.
- Dependency injection and proxy frameworks.
- Mocking, bytecode generation, and test runners.
- APM agents, profilers, coverage, and monitoring tools.
- Native access or memory management libraries.
- Plugins, extensions, and custom class loaders.

A library may run well on an older JDK yet use internal reflection in a rare code path. Upgrade a library version only after checking release notes, minimum JDK requirements, and compatibility with remaining frameworks.

## 7. Building a test matrix for JDK upgrades

Select JDKs according to product and runtime vendor support policies. When migrating from JDK 16, test at least the JDK 17 milestone because that is the boundary where global relaxed encapsulation is removed. Then test on every JDK the product will support, such as chosen LTS releases and feature releases if committed.

| Test Dimension | Cases |
|---|---|
| JDK | JDK 16 as comparison baseline; JDK 17; each supported target JDK. |
| Code loading | Classpath and module path if the product supports both. |
| Components | Application, direct dependencies, transitive dependencies, agents, and plugins. |
| Business flows | Startup, data processing, serialize/deserialize, persistence, shutdown. |
| Execution mode | Running from IDE, script/service, container, and packaged application image. |
| Access permissions | Running with no exceptions; running with documented temporary exceptions. |
| Data | New data, legacy data, large data, and boundary data. |

Do not test only a `java -jar` command. Packaged applications may run with a custom runtime image, dedicated launcher, or different JVM options than development environments. Test the exact artifact users will install.

## 8. Iterative JDK upgrade workflow

### Round 1: establish a baseline on the old runtime

Record:

- JDK vendor, version, and build number.
- Current JVM arguments.
- Framework and dependency versions.
- Unit test, integration test, and smoke test results.
- List of reflective access or internal API warnings.
- Output of **jdeps --jdk-internals**.

Archive logs and artifacts so you can compare against the new runtime. Do not save only the final PASS/FAIL summary.

### Round 2: update dependencies before adding exceptions

Check newer releases of frameworks and libraries that already support the target JDK. Update components using reflection or JDK internals before adding JVM options yourself.

Prioritize:

1. Upgrading frameworks to versions supporting the target JDK.
2. Replacing unmaintained libraries with actively supported ones.
3. Replacing internal JDK code with public APIs.
4. Keeping exceptions only when dependencies cannot yet be changed and a clear technical reason exists.

### Round 3: run on the target JDK with a clean configuration

Launch the application directly on the target JDK without old opening options. Record the first stack trace for each blocked package/module.

Do not add broad **--add-opens** lists immediately upon seeing the first error. One broad flag can mask multiple independent errors and make identifying which library actually needs permission harder.

### Round 4: classify and address each error

For each error:

1. Identify the blocked source module and package.
2. Identify the target module or library calling reflection.
3. Identify the operation requiring permission: public type access, deep reflection, or readability.
4. Check if a newer library version already fixed it.
5. Check whether a public API can replace it.
6. If an exception must be kept, pick the right mechanism and narrowest target.

### Round 5: eliminate exceptions step by step

Once the application runs:

1. Re-run the test suite without exception flags.
2. If errors remain, add back one smallest exception to isolate the dependency.
3. Upgrade or replace the dependency, or update the module descriptor.
4. Remove the trial exception and re-run regression tests.
5. Repeat until no unneeded exceptions remain.

If an exception must remain during transition, document the reason, owner, package/module scope, proving tests, and target review/removal date. Do not let temporary exceptions turn into unmanaged permanent configuration.

## 9. Choosing --add-opens when deep reflection is genuinely required

**--add-opens** opens a source module's package to a target module for deep reflection into non-public members.

Syntax:

~~~text
--add-opens source.module/source.package=target.module
~~~

Illustrative example of a legacy library needing reflection into a JDK package:

~~~bash
java \
  --add-opens java.base/java.lang=org.example.legacyframework \
  --module-path mods:lib \
  -m com.example.application/com.example.application.Main
~~~

In this example:

- **java.base** is the source module.
- **java.lang** is the package to open.
- **org.example.legacyframework** is the target module identified from dependencies.

The target module name in the example must be replaced with the library's actual module name. This flag grants the framework deep access into the named package; it does not open solely a single field. Therefore, do not open additional packages without concrete errors and evidence.

### 9.1. Applications running on the classpath

Code on the classpath belongs to the unnamed module. When a library cannot be moved to a named module, **ALL-UNNAMED** can be used:

~~~bash
java \
  --add-opens java.base/java.lang=ALL-UNNAMED \
  -cp 'lib/*:inventory-application.jar' \
  com.example.application.Main
~~~

**ALL-UNNAMED** opens the package to all unnamed modules, not just a specific JAR. This is a broad scope; use it temporarily only when a specific target module cannot be named, with a removal plan.

### 9.2. Preferring opens in the application's module-info

If a framework needs reflection into models belonging to a module managed by the development team, declare limited package opening:

~~~java
module com.example.application {
    requires org.example.json;
    opens com.example.application.model to org.example.json;
}
~~~

This explicitly states in the module descriptor which package is opened and to which module. No **--add-opens** needs to be added to the launcher when the module descriptor already expresses the required permission.

## 10. Choosing --add-exports when accessing public types in an unexported package

**--add-exports** allows a target module to access public types and public members in a source package that is not exported.

Syntax:

~~~text
--add-exports source.module/source.package=target.module
~~~

Illustrative example:

~~~bash
java \
  --add-exports java.management/sun.management=org.example.monitor \
  --module-path mods:lib \
  -m com.example.application/com.example.application.Main
~~~

This grants public access in the specified package; it does not open private fields for deep reflection. If the error is **InaccessibleObjectException** due to **setAccessible**, **--add-exports** does not solve the underlying issue.

This option can also be used at compile time when source references that package. However, accessing internal JDK packages remains implementation-dependent and may change or be removed in another release. Treat it as a transitional bridge, not a stable API for new products.

## 11. Using --add-reads only when readability is missing

**--add-reads** adds a relationship allowing the source module to read the target module:

~~~text
--add-reads source.module=target.module
~~~

Example:

~~~bash
java \
  --add-reads com.example.application=org.example.extension \
  --module-path mods:lib \
  -m com.example.application/com.example.application.Main
~~~

It neither exports packages nor opens reflection. For modules you develop, declare **requires** in **module-info.java** so dependency relationships are controlled and reviewed alongside source code.

Do not add **--add-reads**, **--add-exports**, and **--add-opens** simultaneously by trial and error. Pick the exact mechanism matching the identified error.

## 12. Narrowing targets and exception scope

A well-documented exception should specify:

| Attribute | Example to Record |
|---|---|
| Source module | **java.base** |
| Source package | **java.lang** |
| Target module | Framework's module name |
| Mechanism | **--add-opens** |
| Dependency | Library name and version needing reflection |
| Reason | Framework accesses metadata in a specific flow |
| Test scope | Which tests fail if the flag is removed |
| Responsible owner | Team owning the dependency or integration |
| Removal plan | Library version or release milestone to remove it |

Priority order when narrowing:

1. Grant no exception if the library can be upgraded or replaced.
2. Open application packages with targeted **opens** if a framework needs access to application models.
3. For JDK packages, open the exact module/package to the exact named module if no other choice exists.
4. Use **ALL-UNNAMED** only when code runs on the classpath and a narrower target cannot be specified.
5. Do not open an entire module or multiple packages just to make tests pass.

A flag such as **--add-opens java.base/java.lang=ALL-UNNAMED** lets every library on the classpath deeply access that package. This expands the access surface and hides incompatible dependencies.

## 13. Replacing JDK internals with supported APIs

If **jdeps** detects internal references, find standard APIs or maintained libraries to replace them.

| Legacy Dependency | Current Replacement Direction |
|---|---|
| **sun.misc.BASE64Encoder** / **BASE64Decoder** | **java.util.Base64** |
| **sun.misc.Cleaner** | **java.lang.ref.Cleaner** |
| Accessing private fields/methods of JDK classes | Public APIs designed for that functionality; avoid relying on internal layouts. |
| Certain memory operations via **sun.misc.Unsafe** | **VarHandle** or Foreign Function & Memory API depending on the case. |
| Reading JDK implementation metadata directly | Java SE APIs or officially published management APIs. |

There is no single universal replacement API for every internal API usage. Before replacing, determine what operation the code needs and pick an API matching those semantics. For instance, **VarHandle** is not an automatic replacement for every native memory operation or every **Unsafe** call.

Some packages such as **sun.misc** and **sun.reflect** still have exceptions in the encapsulation mechanism, yet that does not turn them into stable public APIs. Methods of **sun.misc.Unsafe** are unsupported; many operations already have standard replacement APIs and the corresponding methods have been deprecated for removal in recent JDKs. Do not build long-term dependencies simply because a class still exists.

## 14. Checking JVM configurations across all launch points

An application can run through multiple configuration layers. Look for old exceptions in:

- Launch scripts (**.sh**, **.bat**, **.ps1**).
- Service units or daemon configurations.
- Container images and deployment environment variables.
- **JAVA_TOOL_OPTIONS**, **JDK_JAVA_OPTIONS**, and application-specific config variables.
- Launcher configurations generated by jpackage.
- IDE, test runner, build tool, and CI configurations.
- APM agent, profiler, coverage, or monitoring tool configurations.

Do not place **--add-opens** globally in a shared environment if only one application needs that permission. Exception configurations should belong to the exact application's launcher or service, with comments noting the dependency and reason.

For applications packaged with jpackage, inspect the actual Java options stored in the launcher configuration. If using **--java-options** to pass JVM options when building the package, add only verified exceptions and keep them scoped to the right application.

## 15. Testing module path and classpath

Module path and classpath have different permission scopes:

- Modules on the module path have their own module names; permissions can be granted to specific modules.
- Code on the classpath belongs to unnamed modules; **ALL-UNNAMED** applies to all unnamed modules.
- A library moving from classpath to module path may have a module name differing from its artifact name.

If the product supports both deployment modes, test both. Use:

~~~bash
java --show-module-resolution \
  --module-path mods:lib \
  -m com.example.application/com.example.application.Main
~~~

to observe which modules are resolved at startup. Check library module names with **jar --describe-module**, then verify module descriptors have proper **requires**, **exports**, or **opens**.

Do not switch an application to the module path just to mask a reflection error. Modularization requires separate dependency planning and testing; classpath remains usable if libraries are compatible with the target JDK.

## 16. Testing in application images and packaged runtimes

An application running smoothly when invoking **java** from a JDK installed on a developer machine may not run well when packaged. An application image or custom runtime may differ in:

- JDK vendor and build.
- Modules included in the runtime image.
- Launcher options.
- Classpath/module path and dependency ordering.
- Agents, native libraries, and plugins.
- How the service or operating system launches the application.

For applications using jpackage or jlink, rebuild the artifact with the target JDK and run smoke tests on a clean machine. Confirm you are not accidentally using a system JDK outside the packaged runtime.

Test the launcher, service, background tasks, and application shutdown flows. Reflection may occur only when a framework initializes a component or reads specific data, not necessarily at startup.

## 17. Example workflow for handling a reflection error

Suppose when upgrading to JDK 17, the application stops with:

~~~text
java.lang.reflect.InaccessibleObjectException:
Unable to make field private final ... accessible:
module java.base does not "opens java.lang" to module org.example.legacyframework
~~~

Do not immediately add a list of multiple packages to JVM options. Proceed in sequence:

1. Read the stack trace to identify the library calling **setAccessible**.
2. Identify the library version and check whether a newer release supports the target JDK.
3. Upgrade the library and re-run tests.
4. If access is still needed, verify whether the framework genuinely must read private members in **java.lang** or relies on unsupported implementation details.
5. If it cannot be eliminated in the current release, add one temporary flag for the target module:

~~~bash
--add-opens java.base/java.lang=org.example.legacyframework
~~~

6. Run tests proving the flag resolves only that exact flow.
7. Record the dependency, owner, reason, and planned version to remove the flag.
8. In the next release, upgrade the framework or change the approach to delete the flag, then re-run full regression tests.

If the framework runs on the classpath, the target may have to be **ALL-UNNAMED**. In that case, clearly document the broader scope and prioritize plans to move the library to a named module or eliminate the reflection need.

## 18. Automating checks in CI

A JDK upgrade pipeline should include these steps:

1. Run **jdeps --jdk-internals** on the application and packaged dependencies.
2. Save results and compare against the baseline; prevent new internal dependencies from entering unreviewed.
3. Run compile and tests with the target JDK.
4. Run integration tests without access exceptions.
5. Run packaging tests with the actual runtime.
6. Audit the JVM flags list in launchers/services.
7. Run an additional test suite with transitional exceptions if the product is still progressively narrowing them.
8. Accept exceptions only when they have an owner, reason, and review date.

Example CI policy:

~~~text
if jdeps_reports_new_jdk_internal_dependency:
    require_review

if target_jdk_tests_fail_without_access_flags:
    fail_migration_gate

if an_access_exception_has_no_owner_or_removal_plan:
    fail_release_review

if packaged_runtime_tests_fail:
    fail_release
~~~

Static analysis cannot catch all reflection. Therefore, CI must still run business tests, integration tests, and smoke tests on the target runtime.

## 19. Criteria for completing a JDK upgrade

A JDK upgrade can be considered ready when:

- The application runs on all officially supported target JDKs.
- Direct and transitive dependencies have been audited.
- No new internal API references remain outside approved lists.
- **--illegal-access** is absent from configurations.
- Every **--add-opens**, **--add-exports**, and **--add-reads** has a reason, target, and owner.
- Packages are opened to the narrowest possible scope.
- Tests pass on classpath/module path per committed product scope.
- Packaged application images/runtimes run properly on clean machines.
- Migration, startup, shutdown, and reflection-using flows have been tested.
- There is a plan to remove remaining exceptions and re-verify in CI.

The goal is not reaching zero flags in one day at all costs. The goal is understanding every granted permission, narrowing its scope, and removing unsupported dependencies along a verifiable roadmap.

## 20. Common errors during JDK upgrades

| Symptom | Possible Cause | Fix |
|---|---|---|
| App runs on JDK 16 yet fails on JDK 17 | Relied on JDK 16 relaxed encapsulation | Run directly on JDK 17+, upgrade dependencies, and fix errors one by one. |
| **--illegal-access=permit** remains in service | Legacy JVM configuration not cleaned up | Delete option; it no longer takes effect on JDK 17+. |
| Added **--add-exports** yet **setAccessible** still fails | Deep reflection needed, not public type access | Verify need; use **opens** or temporary **--add-opens**. |
| Added **--add-opens** yet **IllegalAccessError** persists | Error lies in package export or readability | Check module graph and pick the right **exports**/**--add-exports** or **requires**. |
| Opened **ALL-UNNAMED** without knowing which library needs it | App has many dependencies on classpath | Use stack traces, upgrade dependencies, and narrow module path/targets. |
| **jdeps** reports no errors yet runtime still fails | Dynamically constructed access via reflection or plugins | Add integration tests and audit reflection APIs. |
| Only unit tests pass | Framework or agent activates only during integration/runtime | Run tests on packaged runtime and real flows. |
| Adding many flags makes app run without knowing which are needed | Bulk error suppression without classification | Remove all trial flags, add back one by one based on stack traces and tests. |
| Upgraded JDK yet packaged runtime still uses old modules | Artifact not rebuilt or launcher points to wrong runtime | Rebuild application image and verify actual runtime. |

## 21. Recommended practical workflow

1. Choose target JDKs per support policy and record exact vendor/build.
2. Save baseline on JDK 16 for comparison.
3. Run **jdeps --jdk-internals** on the application and all packaged libraries.
4. Audit source and configs for reflection or internal package access.
5. Upgrade dependencies before adding JVM options.
6. Run on the target JDK with no access exceptions.
7. Classify errors into reflection, export, readability, or dependency mismatch.
8. Replace internal APIs with supported APIs.
9. If exceptions remain, open only exact packages to exact modules and record a removal plan.
10. Remove exceptions one by one and re-run regression tests.
11. Build new application image/runtime and test on a clean machine.
12. Add **jdeps**, test matrix, and exception inventory into CI.

## 22. How to apply in modern Java

- Treat JDK 17 as a key milestone when migrating from JDK 16 because global relaxed strong encapsulation is gone.
- Use **jdeps --jdk-internals** to detect bytecode references to JDK internals; combine with testing to detect dynamic reflection.
- Prioritize updating frameworks and libraries over maintaining access to JDK implementations.
- Use **exports** for public APIs, **opens** for deep reflection, and **requires** for module relationships.
- Use **--add-exports**, **--add-opens**, or **--add-reads** only as specifically scoped exceptions with a removal plan.
- Avoid **ALL-UNNAMED** if a target module can be identified.
- Remove **--illegal-access** from new JDK configurations.
- Test on the target JDK, module path/classpath, and packaged runtime.
- Track exceptions in CI so no extra internal dependencies slip in.

Safe JDK upgrades require proving the application no longer unknowingly relies on internal access permissions. When every exception has a cause, target module, scope, and removal plan, the development team can upgrade JDKs step by step while keeping compatibility risks under control.

## References

- [Oracle JDK 16 Release Notes — JEP 396: Strongly Encapsulate JDK Internals by Default](https://www.oracle.com/java/technologies/javase/16-relnote-issues.html)
- [Oracle JDK 17 Release Notes — Strong Encapsulation](https://www.oracle.com/java/technologies/javase/17-relnote-issues.html)
- [OpenJDK JEP 396 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396)
- [OpenJDK JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
- [OpenJDK JEP 261 — Module System](https://openjdk.org/jeps/261)
- [Oracle JDK 26 Migration Guide — Strong Encapsulation in the JDK](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html)
- [Oracle JDK 26 — jdeps Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)
- [Oracle JDK 26 — jar Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html)
- [Oracle JDK 26 API — java.lang.Module](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html)
- [Oracle JDK 26 Migration Guide — Run jdeps on Your Code](https://docs.oracle.com/en/java/javase/26/migrate/preparing-migration.html)
