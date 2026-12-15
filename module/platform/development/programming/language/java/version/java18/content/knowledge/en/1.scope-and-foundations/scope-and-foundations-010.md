# Limiting Content to Still-Applicable APIs; Identifying Preview, Incubator, and Legacy Internal Mechanisms to Avoid Misuse

> **Chapter:** Scope and Foundations  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Goal:** Distinguish stable APIs from JDK-specific APIs/tools, preview features, incubator APIs, deprecated APIs, and internal mechanisms. Know how to verify a feature's status on your target JDK, choose supported APIs, and eliminate dependencies on legacy flags or implementations. Apply these practices to the Java 18 changes that remain useful on modern JDKs.

## 1. Why Check API Status Before Learning or Using It?

An example found online may compile on some JDK yet still be unsuitable for a current project. That feature might:

- Have become a stable API that continues to be supported.
- Be a public JDK API that is not part of the portable Java SE API.
- Only be shipped as a preview feature for one specific release.
- Reside in an incubator module with no long-term compatibility promise.
- Be marked deprecated, potentially scheduled for removal.
- Be an internal API or implementation mechanism with no support contract for applications.

These statuses are distinct. You cannot merely see a package in a JDK or watch code compile and run successfully and conclude it is a recommended API.

For the Java 18 module, pay special attention to distinguishing:

- JEP 400's default UTF-8 and `Charset.defaultCharset()` are still-applicable platform behavior/APIs.
- JEP 408's Simple Web Server is a documented JDK tool residing in module `jdk.httpserver`.
- JEP 413's `{@snippet}` is a feature of Javadoc's standard doclet.
- JEP 418's `InetAddressResolverProvider` is a Java SE API introduced in Java 18.
- JEP 416 changed how core reflection is implemented inside the JDK; it did not create a new reflection API for applications to depend on.

The goal of this lesson is not to memorize a historical catalog of preview/incubator features. The goal is knowing how to **check an API's current status on the JDK you are using**, so you choose valid contracts and keep experimental or internal mechanisms out of application code.

## 2. Distinguishing Common Statuses

### 2.1. Stable Java SE APIs

Java SE APIs are published in the Java SE API Specification. Conforming Java SE implementations must honor those API contracts.

Examples:

- `java.nio.charset.Charset`
- `java.net.InetAddress`
- `java.net.spi.InetAddressResolverProvider` (since Java 18)
- `java.lang.reflect.Method`
- `java.lang.invoke.MethodHandle`
- `java.lang.invoke.MethodHandles`
- `java.nio.file.Files`

This is the preferred group when building libraries or applications needing portability across compatible Java implementations.

However, a stable API does not mean every output value is fixed. A contract may guarantee result types and exception kinds while DNS addresses, filesystem state, or the default charset still depend on documented runtime conditions.

### 2.2. Public Yet JDK-Specific APIs or Tools

Certain modules and tools are published in official JDK documentation yet do not belong to portable Java SE APIs.

Examples:

- Module `jdk.httpserver`.
- Package `com.sun.net.httpserver`.
- API `SimpleFileServer`.
- Tool `jwebserver`.
- Tools `jlink`, `jdeps`, `jdeprscan`, `javadoc`.

These components can be used when a project deliberately targets a JDK providing them and accepts the corresponding dependency scope.

**Package names alone do not identify internal APIs.** `com.sun.net.httpserver` sounds like an internal package, yet it is a documented JDK API in module `jdk.httpserver`. Conversely, `jdk.internal.*` packages are internal areas and are not contracts for applications.

Likewise, not every package starting with `jdk.` is internal. Check the module summary, Javadoc, and package export status.

### 2.3. Preview Features

A preview feature is a feature shipped for user evaluation in a specific release before deciding whether to finalize, revise, or remove it.

Key characteristics:

- Tied to one specific Java release.
- May change in the next release.
- Requires enabling preview at both compile time and runtime where required.
- Carries no compatibility promise like a stable API.
- Class files using preview have a special minor version and are bound to that corresponding release.

Preview can apply to language, JVM, or API features. Do not conflate preview features with incubator modules; the two mechanisms have different purposes and activation rules.

Examples of features that passed through preview before becoming stable:

| Feature | Representative preview releases | Status after finalization |
|---|---|---|
| Records | Java 14, 15 | Final since Java 16 |
| Sealed classes | Java 15, 16 | Final since Java 17 |
| Pattern matching for `switch` | Java 17, 18, 19, 20 | Final since Java 21 |
| Text blocks | Java 13, 14 | Final since Java 15 |

These are historical examples to illustrate the lifecycle. When using a modern JDK, check the release in which a feature became final; do not enable preview flags just because an older article once required them.

### 2.4. Incubator APIs/Modules

An incubator API is an experimental API placed in a module whose name typically begins with `jdk.incubator.`.

Characteristics:

- The API lacks compatibility guarantees of finalized Java SE APIs.
- Signatures, structure, or behavior may change across releases.
- It may graduate to a stable API, continue incubating, or be removed.
- Normally requires adding the module explicitly when compiling/running.
- The module being present in a JDK does not make the API stable.

A common example is `jdk.incubator.vector`. Verify the module and docs of your exact target JDK before use; do not infer its status in a newer release from an older blog post.

Incubator does not mean preview:

| Criterion | Preview | Incubator |
|---|---|---|
| Scope | Can be language, JVM, or API feature | Incubating API/module |
| Identification | Docs/JEP marked Preview | Usually module `jdk.incubator.*` and Incubator notes |
| Enabling | Use `--enable-preview` for the applicable release | Usually resolve module with `--add-modules` |
| Compatibility promise | Unstable across preview releases | No compatibility promise like final APIs |
| Runtime requirement | Compile/run preview must match the exact release | Depends on module/API presence in JDK and module resolution |

A project can encounter both mechanisms in the same JDK, yet must never substitute one activation flag for the other.

### 2.5. Deprecated APIs and APIs Deprecated for Removal

`@Deprecated` means an API is no longer recommended for new code. The API may still exist and carry a contract in the current release.

Distinguish:

- `@Deprecated`: API is marked discouraged.
- `@Deprecated(since = "...")`: states the release when deprecation began.
- `@Deprecated(forRemoval = true)`: API is marked for planned future removal.
- Removed API: no longer available in the target JDK.

Deprecated does not mean already deleted. Conversely, that an API still compiles does not mean you should keep using it.

When encountering a deprecated API:

1. Read the Javadoc of your exact target JDK.
2. Check `since` and `forRemoval` attributes.
3. Find the replacement API recommended by the documentation.
4. Check whether third-party libraries and dependencies still call it.
5. Plan migration before upgrading JDKs if the API is marked for removal.

### 2.6. Internal APIs and Implementation Details

Internal APIs are packages/classes not published as supported contracts for applications. Common signs:

- Packages `jdk.internal.*`.
- Many `sun.*` packages.
- Classes absent from Java SE/JDK public API documentation.
- Packages not exported to application modules.
- Mechanisms relying on reflection to access private JDK fields/methods.

Not every `com.sun.*` API is internal; check docs and modules. For `sun.*` and `jdk.internal.*`, however, default to not using them in application code unless official documentation proves otherwise.

Implementation details may change across vendors, patches, or releases without maintaining application compatibility. Being able to reach an internal class via reflection does not make it a public API.

An example to watch during JDK upgrades is the memory-access methods of `sun.misc.Unsafe`. JEP 471 marked those memory-access methods deprecated for removal starting in JDK 23. For controlled variable access, look at `VarHandle`; for off-heap/native memory interaction, evaluate the Foreign Function & Memory API finalized in JDK 22. Choose replacements according to required semantics rather than substituting another API merely because its name looks similar.

## 3. How to Check an API's Status on Your Target JDK

### 3.1. Consult Java SE API and JDK API Documentation

Start with the question: does the API appear in Java SE API docs or only in JDK API documentation?

For example:

- `InetAddressResolverProvider` is in the Java SE API of `java.base`.
- `Method.invoke` is in the Java SE API of `java.base`.
- `com.sun.net.httpserver.SimpleFileServer` is in the JDK API of `jdk.httpserver`.
- `jwebserver` is documented in the JDK tool specification.

When opening Javadoc, check:

- Module containing the API.
- Package and class summaries.
- `Since`.
- `Deprecated`.
- `Preview` or incubator notices if present.
- `Throws`, `Returns`, `Implementation Requirements`, and API notes.
- Package export status and module dependencies.

Do not use a single blog post or Stack Overflow snippet as your sole basis to conclude an API is still supported.

### 3.2. Check Modules Present in the JDK

On Linux/macOS:

~~~shell
java --list-modules | grep -E '^(java.base|jdk.httpserver|jdk.incubator)'
~~~

On Windows PowerShell:

~~~powershell
java --list-modules |
    Select-String '^(java\.base|jdk\.httpserver|jdk\.incubator)'
~~~

This command shows modules present in the invoked runtime image. To describe a module:

~~~shell
java --describe-module jdk.httpserver
~~~

For an incubator module, substitute its specific name:

~~~shell
java --describe-module jdk.incubator.vector
~~~

If a module is missing, your JDK or custom runtime image may not include it. Do not drop in an arbitrary third-party JAR of the same name to replace a JDK module.

### 3.3. Distinguish Present Modules From Resolved Modules

`java --list-modules` lists observable modules in the runtime image. It does not prove a module was resolved into a specific application's module graph.

To observe the module graph when running an application:

~~~shell
java --show-module-resolution -m com.example.app/com.example.app.Main
~~~

Replace module and main class names with your actual project. If your application uses an API from a specific JDK module, verify that module is both present and resolved under your launch configuration.

### 3.4. Determine Exported Packages

Run:

~~~shell
java --describe-module java.base
java --describe-module jdk.httpserver
~~~

The output describes the module, exported/open packages, services, and dependencies. This is how you distinguish a published JDK package from an internal package.

For example, `com.sun.net.httpserver` is exported by `jdk.httpserver`. That allows applications to use the module's documented APIs once resolved; it does not turn that module into a portable Java SE API.

### 3.5. Use Dependency Inspection Tools

`jdeps` can detect static references to JDK internal APIs:

~~~shell
jdeps --jdk-internals --recursive app.jar
~~~

Output flags internal classes/packages referenced by bytecode. However, static analysis can miss reflective access, class names loaded from config, JNI, or dynamically loaded code. Combine it with source search, config inspection, dependency audits, and runtime tests.

`jdeprscan` scans for deprecated API usage:

~~~shell
jdeprscan --release 27 app.jar
~~~

Replace `27` with your target JDK release. The tool reports deprecated references it can recognize; do not treat an empty report as proof every API is portable or that no internal reflective access exists.

## 4. Using Preview Features for the Right Release

### 4.1. Enabling Preview at Compile Time

If testing a preview feature of JDK 27 itself, the general command is:

~~~shell
javac --enable-preview --release 27 PreviewExample.java
~~~

`--enable-preview` instructs the compiler to allow preview features of the matching release. Do not use `--enable-preview` as a catch-all flag to enable incubator features or open internal packages.

With a JDK 27 compiler, you cannot use this flag to compile a Java 25 preview feature as if it were a current preview feature. Use the matching JDK to test that release's preview, or wait until the feature is finalized.

### 4.2. Enabling Preview at Runtime

If a class was compiled with Java 27 preview, run it on the matching release runtime with preview enabled:

~~~shell
java --enable-preview PreviewExample
~~~

Do not assume a newer JVM release will run preview class files from an older release. Preview class files carry minor version `65535` and are bound to the release that created them.

### 4.3. Do Not Use Preview as a Stable Library Baseline

Preview is suitable for:

- Intentional experimentation in a project.
- Evaluating design before a feature is finalized.
- Internal experiments with a release-pinned toolchain/runtime.
- Providing feedback during the preview period.

Preview is unsuitable as a default baseline for libraries needing broad compatibility or long-lived artifacts. Once a preview feature becomes final, use the finalized syntax/API per that release and drop `--enable-preview` if no other preview features remain.

## 5. Using Incubator Modules in a Controlled Manner

### 5.1. Identifying Incubator Modules

Look for modules named `jdk.incubator.*`:

~~~shell
java --list-modules | grep incubator
~~~

On PowerShell:

~~~powershell
java --list-modules | Select-String 'incubator'
~~~

Then consult the module summary and release notes of the exact JDK. The module name is only an initial hint; official documentation confirms status and API scope.

### 5.2. Resolving Modules at Compile/Run Time

A general example when the target JDK includes an incubator module:

~~~shell
javac --add-modules jdk.incubator.vector Example.java
java --add-modules jdk.incubator.vector Example
~~~

The module name is illustrative only; use the module name actually present in your installed JDK. Some APIs may require module paths or other dependencies per documentation.

`--add-modules` merely asks the module resolver to add the module to the graph. It does not turn an incubator API into a final API, suppress incubator warnings, or create cross-release compatibility guarantees.

### 5.3. Assessing Risk Before Depending on It

Before introducing an incubator API into an application:

1. Determine whether the capability is truly needed.
2. Read the module summary and Javadoc of the target release.
3. Document the JDK vendor/version and module dependency.
4. Put an abstraction layer in your app to isolate experimental API scope.
5. Keep a fallback implementation if the project must run on JDKs lacking the module.
6. Track release notes/JEPs when upgrading JDKs.
7. Run compatibility tests after every release change.

Do not expose incubator APIs in a public library's public signature unless you accept that consumers must depend on that matching JDK/module.

## 6. Avoiding Internal APIs and Legacy Module-Opening Flags

### 6.1. Why Do Internal APIs Create Risk?

For example, an application accessing `jdk.internal.*` or `sun.*` can:

- Fail to compile on another JDK.
- Fail to run under stronger module encapsulation.
- Hit access-check or reflection errors.
- Depend on internal fields/methods that get renamed or deleted.
- Lack support across vendor changes or patch upgrades.

Internal APIs lack the compatibility guarantees of Java SE or documented JDK public APIs. Do not adopt them in new designs merely because a benchmark looked faster or an old library used them.

### 6.2. Strong Encapsulation and `--illegal-access`

Since Java 9, JPMS has governed package exports/opens. JDK 16 enabled strong encapsulation by default for many internal packages; starting in JDK 17, bulk relaxation via `--illegal-access` ceased to work.

Therefore:

- Do not tell learners to add `--illegal-access=permit` to fix apps on modern JDKs.
- Do not treat the `java` command still accepting an old flag as proof the flag still grants access.
- Locate old dependencies or libraries accessing internals and upgrade/replace them.

### 6.3. Distinguishing `--add-exports` and `--add-opens`

These two flags serve different purposes and should only be used as deliberate transitional measures.

| Flag | Purpose | Scope |
|---|---|---|
| `--add-exports module/package=target` | Grants the target module access to public types in an unexported package | Public type access at compile/runtime depending on where applied |
| `--add-opens module/package=target` | Opens a package for deep reflection on non-public members | Runtime reflection |

General syntax example:

~~~shell
java --add-opens java.base/java.lang=ALL-UNNAMED App
~~~

This opens package `java.lang` of module `java.base` for code on the classpath (unnamed module) to perform deep reflection. It does not make private members public APIs and provides no guarantee that member names/structures will remain unchanged in the next JDK.

If forced to use a flag:

1. Pinpoint the exact library needing access.
2. Open only the exact package and target module.
3. Document the reason, scope, and supported releases.
4. Upgrade the dependency so the flag can be removed once fixed.
5. Re-test when upgrading JDKs.

Do not add `ALL-UNNAMED` across dozens of packages just to get an old app running without knowing which dependency needs access.

### 6.4. Do Not Use SecurityManager for New Sandboxes

`SecurityManager` was deprecated for removal and permanently disabled starting in JDK 24. Do not design new sandboxing mechanisms around `SecurityManager` or legacy policy files. For process isolation requirements, evaluate OS/container controls, account privileges, filesystem, network, and process boundaries appropriately.

This is an example of a mechanism that was once part of the platform yet is no longer an available option on modern JDKs.

## 7. Distinguishing JEP 416 From Reflection APIs Applications Should Use

JEP 416 reimplemented core reflection using method handles in JDK 18. This change lives inside the JDK's implementation.

The public APIs retain their own contracts:

- `java.lang.reflect.Method`.
- `Method.invoke()`.
- `java.lang.invoke.MethodHandle`.
- `MethodHandles.lookup()`.
- `MethodHandle.invokeExact()`.

Example:

~~~java
Method method = Service.class.getMethod("execute");
try {
    method.invoke(service);
} catch (InvocationTargetException exception) {
    Throwable targetFailure = exception.getCause();
}
~~~

Applications can rely on the `InvocationTargetException` and cause contract. Applications must not rely on the JDK using a specific internal class to back `Method`, a specific object layout, or a specific reflection call path.

Do not use an old JDK's internal flag/property to force modern runtimes back to the legacy reflection implementation. If a framework needs deep access, manage module access through supported APIs and upgrade the framework to a version compatible with your target JDK.

## 8. Classifying the Status of Java 18 Changes

This table helps choose the right documentation type and verification method:

| Change | Current component | Classification | How to use |
|---|---|---|---|
| JEP 400 — UTF-8 by Default | `Charset.defaultCharset()` and default charset behavior | Java SE API + platform behavior | Use public APIs, log runtime options, and specify explicit charsets for fixed-format data |
| JEP 408 — Simple Web Server | `jwebserver`, `SimpleFileServer`, `jdk.httpserver` | JDK documented tool/API | Use for static-file development/testing; document JDK/module dependency |
| JEP 413 — Javadoc snippets | `{@snippet}` and standard doclet | JDK tool/documentation feature | Use a supporting JDK's Javadoc; test rendering separately from compiling/testing code |
| JEP 418 — Resolver SPI | `InetAddressResolverProvider`, `InetAddressResolver` | Java SE API since Java 18 | Use public provider SPI; control service registration and DNS tests |
| JEP 416 — Core reflection | `Method`, `MethodHandle`, and reflection runtime | Stable public API + implementation change | Rely on public contract; do not access reflection internals |

Key reminders:

- Not every JEP creates a new API.
- A JEP can change an implementation without changing public APIs.
- A documented JDK tool is not necessarily a Java SE API.
- An API present in a newer JDK did not necessarily exist in older releases.
- `--release N` checks source/platform APIs and class files of release N; it does not prove an API is portable Java SE rather than JDK-specific.

## 9. Distinguishing `--release` From API Stability Status

`javac --release N` is useful for holding a compile baseline at release N:

~~~shell
javac --release 18 Example.java
~~~

This checks source language rules, target class file version, and exported Java SE and JDK APIs for release N.

However, `--release` does not answer:

- Does the API belong to Java SE or only to the JDK?
- Is the API deprecated?
- Is the API incubator/preview?
- Does the app rely on internal APIs via reflection?
- Does the invoked tool come from the right JDK?
- Does the actual runtime have the required modules and providers?

Therefore, `--release` checks must pair with Javadoc/module inspection and dependency audits.

For example, `jdk.httpserver` is a documented JDK module. If an app uses `com.sun.net.httpserver`, record that it is a JDK-specific dependency even though the compiler accepts it cleanly under the appropriate release.

## 10. Dependency Audit Workflow Before Upgrading JDKs

When upgrading from an older JDK to a modern JDK, execute in order:

1. **Record baseline:** current JDK vendor/version and target JDK.
2. **Clean compile:** build from source, without reusing old class files.
3. **Select release:** set `--release` to the lowest API level your project commits to supporting.
4. **Scan internal APIs:** run `jdeps --jdk-internals` on the application and dependencies.
5. **Scan deprecated APIs:** run `jdeprscan` against the target release and check `forRemoval`.
6. **Scan preview/incubator:** look for `--enable-preview`, `jdk.incubator.*`, module flags, and doc annotations/statuses.
7. **Scan module access:** look for `--add-exports`, `--add-opens`, `--illegal-access` in scripts, IDEs, service files, and container configs.
8. **Upgrade dependencies:** update frameworks/libraries accessing internals or requiring open modules.
9. **Verify runtime:** run on the exact target JDK/vendor/OS and inspect the module graph.
10. **Remove transitional flags:** keep only flags with a concrete justification and test coverage.
11. **Run tests:** unit, integration, startup, serialization, network, reflection, and required smoke tests.
12. **Document decisions:** chosen APIs, removed APIs, rationale, and supported releases.

Do not inspect only source code. A JVM flag can hide in `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, Maven/Gradle, service units, Dockerfiles, or IDE run configs. Audit every launch entry point.

## 11. Finding Legacy Signals in Repositories and Configs

You can search for common signals using ripgrep:

~~~shell
rg -n --hidden -g '!target' -g '!build' -g '!out' \
  'jdk\.internal\.|sun\.|--illegal-access|--add-exports|--add-opens|--enable-preview|jdk\.incubator\.' .
~~~

This is a screening step, not a verdict:

- A `sun.` hit may be an internal import, or merely a string or documentation reference.
- `--add-opens` may serve an older library; find the owner and rationale.
- `--enable-preview` may be legitimately used in a JDK-pinned experimental project.
- `jdk.incubator.*` may be an intentional dependency needing a migration plan.

Follow up on each match in source/build/runtime configurations. Do not blindly delete flags or dependencies without understanding their effect.

### 11.1. Checking Deprecation Annotations in Source

Search for `@Deprecated` in source code or check Javadoc of called APIs. Watch for:

~~~java
@Deprecated(since = "25", forRemoval = true)
public void oldOperation() {
    // ...
}
~~~

This is an illustrative annotation example, not a specific Java API. `forRemoval=true` signals you should plan a migration rather than waiting until the JDK removes the API.

## 12. Misconceptions to Avoid

| Misconception | Proper understanding |
|---|---|
| Preview and incubator are the same | Preview applies to features/releases; incubator refers to experimental APIs/modules |
| `--enable-preview` enables all experimental features | The flag applies only to preview features of the matching compiler/runtime release |
| Having `jdk.incubator.*` in the JDK means it is stable | Module presence creates no compatibility guarantee |
| Deprecated means already removed | Deprecated APIs may still exist; check `forRemoval` and release |
| `com.sun.*` packages are always internal | Check docs/modules; `com.sun.net.httpserver` is a documented JDK API |
| `jdk.*` packages are always internal | Several JDK modules expose documented public APIs |
| `--add-opens` turns private APIs into public ones | It only grants deep reflection access to the target module |
| `--add-exports` is identical to `--add-opens` | One exports public types; the other opens deep reflection |
| `--illegal-access=permit` fixes all errors on newer JDKs | That bulk relaxation ceased to work starting in JDK 17 |
| `--release 18` proves all dependencies are portable | It constrains release compile APIs; it does not classify all dependencies as Java SE |
| JEP 416 requires apps to call `MethodHandle` instead of reflection | JEP 416 changed core reflection's implementation; pick public APIs based on application needs |

## 13. Designing an API Policy for a Project

A project should clearly document acceptable dependency levels:

| Group | Suggested policy |
|---|---|
| Stable Java SE APIs | Allowed by default |
| Documented JDK APIs/tools | Allowed once vendor/JDK dependency is accepted and documented in architecture |
| Preview features | Only in experiments or products with pinned release/runtime and an upgrade plan |
| Incubator APIs | Only when benefits are clear, wrapped behind abstractions, and backed by a replacement plan |
| Deprecated APIs | Do not add new usages; plan migration by risk level |
| Deprecated for removal | Prioritize early removal, tracking target releases |
| Internal APIs | Forbidden in new application code; remediate legacy dependencies |
| Implementation details | Never use as contracts or portable assertions |

For public libraries, standards should be stricter than internal apps: prefer Java SE APIs and avoid leaking incubator/JDK-specific types into public signatures if consumers require broad compatibility.

## 14. Practice Exercises

### Exercise 1 — Classify Java 18 APIs

Look up `Charset.defaultCharset`, `InetAddressResolverProvider`, `Method.invoke`, `SimpleFileServer`, and the `jwebserver` tool.

**Passing criteria:** Identify which APIs belong to Java SE, which components are JDK-specific, and which JEP only changed an implementation.

### Exercise 2 — Inspect Incubator Modules

Run `java --list-modules`, locate `jdk.incubator.*`, describe a present module with `--describe-module`, and read Javadoc for the matching release.

**Passing criteria:** Do not conclude a module is stable merely because it is present; explain the difference between incubator and preview.

### Exercise 3 — Try Preview in a Controlled Manner

Pick a preview feature of your current JDK, compile and run with `--enable-preview` for the same release. Then compare against a feature that used to be preview and is now final.

**Passing criteria:** Understand preview release lock and know to drop the flag for finalized features.

### Exercise 4 — Scan Internal/Deprecated Dependencies

Run `jdeps --jdk-internals` and `jdeprscan` on a sample JAR. Cross-check results with source/Javadoc.

**Passing criteria:** Understand limits of static analysis; distinguish internal APIs from deprecated APIs.

### Exercise 5 — Audit Legacy JVM Flags

Search for `--illegal-access`, `--add-exports`, `--add-opens`, and `--enable-preview` in project configs. Identify which flags are needed, which are obsolete, and which dependencies should be upgraded.

**Passing criteria:** Do not strip flags mechanically; provide rationale and a retirement plan for each flag.

## 15. Checklist Before Adopting an API

- [ ] Determined whether the API belongs to Java SE or is JDK-specific.
- [ ] Checked module and package export status.
- [ ] Read Javadoc for the exact target JDK release.
- [ ] Checked preview/incubator status.
- [ ] Checked `@Deprecated`, `since`, and `forRemoval`.
- [ ] Scanned for `jdk.internal.*` and `sun.*` packages.
- [ ] Audited `--illegal-access`, `--add-exports`, and `--add-opens` flags.
- [ ] Determined whether the API requires `--enable-preview` or `--add-modules`.
- [ ] Verified API baseline with `--release`.
- [ ] Tested on target runtime/vendor.
- [ ] Documented JDK-specific dependencies in architecture.
- [ ] Not relying on implementation details as application contracts.

## 16. Official Documentation

1. [Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/): distinguishing Java SE APIs and base modules.
2. [JEP 12 — Preview Features](https://openjdk.org/jeps/12): purpose and lifecycle of preview features.
3. [JEP 11 — Incubator Modules](https://openjdk.org/jeps/11): incubator module model.
4. [The javac Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--enable-preview`, `--release`, and compile options.
5. [The java Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): runtime preview option, module resolution, and launcher.
6. [The jdeps Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): detecting dependencies on JDK internals.
7. [The jdeprscan Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html): scanning deprecated APIs.
8. [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): strong encapsulation and `--illegal-access` changes.
9. [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): SecurityManager status as of JDK 24.
10. [JEP 471 — Deprecate the Memory-Access Methods of sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471): example of an internal/unsupported low-level API requiring migration.
11. [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset status.
12. [JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): documented JDK tool.
13. [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): snippets in the standard doclet.
14. [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): stable resolver API since Java 18.
15. [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): core reflection implementation change.
16. [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): native memory interaction API finalized in JDK 22.

**Required outcome:** When encountering any Java example, you can identify whether it uses stable Java SE APIs, JDK-specific APIs/tools, preview features, incubator modules, deprecated APIs, or internal implementations. You know how to check status on your target JDK, understand the limits of each mechanism, and select still-supported APIs to build safely upgradable applications.
