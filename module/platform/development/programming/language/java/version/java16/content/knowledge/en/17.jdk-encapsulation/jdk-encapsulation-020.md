# Verifying the Application Runs Using Public APIs After Removing Unnecessary Exceptions

When upgrading an application to a modern JDK, options such as `--add-exports`, `--add-opens`, and `--add-reads` sometimes linger in launch scripts from the migration phase. Some options are reasonable workarounds during transition, yet if kept without knowing why, they can conceal dependencies on JDK internal APIs or open access permissions more broadly than the application needs.

The goal of verification is to prove the application and its libraries operate using supported APIs after removing every unnecessary exception. Combine bytecode analysis via `jdeps`, auditing reflection and JVM flags, and running builds, unit tests, and integration tests on the exact target JDK without the removed workarounds.

## 1. Distinguishing public Java APIs from classes with the `public` modifier

A class with the `public` modifier is not necessarily a public API guaranteed by Java SE. For example, classes in `sun.*` or `jdk.internal.*` packages may be visible under a specific module configuration, yet they remain JDK internal APIs. Developers should not depend on them the way they depend on APIs described in the Java SE API Specification.

When evaluating an API, verify all three conditions:

1. **Package and module:** does the package belong to a supported module and is it exported to the application?
2. **API documentation:** are the types and methods described in the Java SE API or official public documentation with an appropriate compatibility commitment?
3. **Access method:** is the application calling a normal public API or using reflection to access implementation details/private members?

For instance, `java.util.Base64` is a public Java SE API. Conversely, being able to access a `sun.*` class via `--add-exports` does not turn that class into a Java SE API.

## 2. Listing all module exceptions currently in use

Before making changes, check every place capable of passing JVM options:

- Application launch scripts such as `.bat`, `.ps1`, `.sh`.
- Dockerfiles, image entrypoints, Kubernetes manifests, and container configurations.
- Service managers, systemd units, Windows service wrappers, and CI/CD variables.
- IDE run configurations, application servers, and test runners.
- Environment variables `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS`, and `_JAVA_OPTIONS`.
- Build/test configurations passing JVM arguments to forked processes.

Look for options commonly used as workarounds:

| Option | Purpose | Audit Question |
| --- | --- | --- |
| `--add-reads` | Supplements readability between modules. | Which dependency needs this read edge? Can `requires` be declared or the dependency packaged on the module path properly? |
| `--add-exports` | Exports a package to another module at compile/runtime. | Is that package a supported API? Can it be replaced with a public API? |
| `--add-opens` | Permits deep reflection into a package at runtime. | Which framework needs reflection, on which package, and can qualified `opens` be used? |
| `--illegal-access` | Legacy compatibility option for JDK internal access. | Are we relying on an option that no longer has effect? |

Record each option alongside its source module, package, target module, related library, and responsible owner. Do not delete them in bulk before understanding why each was added.

## 3. Using `jdeps --jdk-internals` to find internal JDK references

`jdeps` is a class-level and module-level dependency analysis tool included with the JDK. The `--jdk-internals` option reports references to JDK internal APIs detectable in bytecode.

For applications running on the classpath with libraries in `lib`:

```powershell
jdeps --jdk-internals --recursive --class-path "lib/*" app.jar
```

For modular applications on the module path:

```powershell
jdeps --jdk-internals --recursive --module-path mods --module com.example.app
```

If the application publishes a multi-release JAR, specify the runtime version to analyze with `--multi-release` so the tool inspects the matching class versions:

```powershell
jdeps --jdk-internals --multi-release 17 --class-path "lib/*" app.jar
```

Replace `17` with the product's target Java version. Use the same JDK toolchain as the test environment or a compatible JDK capable of analyzing that class version.

The output can point out which class references an internal package and suggest replacement APIs when available. Analyze both direct dependencies and third-party libraries; the application might not call internal APIs directly, yet an older library still could.

`jdeps` is a static screening step, not complete proof that no internal accesses remain. It cannot reliably detect every case of reflection built from string class names, classes generated dynamically at runtime, native code, or agent/framework behavior. Therefore, an output with no warnings is a good sign, yet runtime testing is still required.

## 4. Analyzing module dependencies and descriptors

For modular applications, use `jdeps --check` to inspect module descriptors, dependencies, and related warnings:

```powershell
jdeps --check com.example.app --module-path mods
```

This command helps verify the application's module configuration. Combine it with `jdeps --jdk-internals` to look for internal APIs; the two commands answer different questions:

- `--check`: do module dependencies and descriptors match the resolved modules?
- `--jdk-internals`: does bytecode reference JDK internal APIs?

Re-read `module-info.java` and declare only dependencies the module actually uses. `requires transitive` should be used only when the current module's public API exposes types from that dependency to consumers. Avoid adding `requires` merely to silence a runtime error without understanding module relationships.

## 5. Auditing deprecated APIs separately from internal APIs

Deprecated APIs and JDK internal APIs are two distinct groups. A Java SE API can be marked deprecated while remaining a public API; conversely, an internal API may not be marked deprecated yet still carry no compatibility guarantee.

Use `jdeprscan` to audit deprecated API usage:

```powershell
jdeprscan --release 17 --class-path "lib/*" app.jar
```

Replace `17` with the target release. This output complements `jdeps --jdk-internals`; do not use it as a substitute for finding internal APIs. For deprecation warnings, read the API documentation to check whether the API is marked for removal or what recommended alternative exists.

## 6. Checking reflection and dynamic accesses

`jdeps` primarily analyzes references identifiable in bytecode. Reflection can hide class or package names inside strings, XML/JSON configurations, annotations, service files, or framework metadata.

Audit common patterns:

```java
Class.forName(className);
type.getDeclaredField("value");
field.setAccessible(true);
method.trySetAccessible();
MethodHandles.privateLookupIn(targetType, lookup);
```

These APIs are not wrong by default. They become an issue when code needs to cross module boundaries to access implementation details or unopened members.

Check:

- Do class/package names belong to JDK internal packages like `sun.*` or `jdk.internal.*`?
- Does a framework use `setAccessible(true)` to access private fields of JDK classes?
- Does `privateLookupIn` require the package to be open to the caller module?
- Does the framework have a newer version using public APIs or explicit module descriptors?
- Can serializer/ORM configurations switch to public constructors, accessors, or adapters?

`trySetAccessible()` returns `false` when access cannot be enabled; do not ignore this value and assume reflection succeeded. With `setAccessible(true)`, deep access blocked by the module system can throw `InaccessibleObjectException`.

## 7. Replacing internal APIs with supported APIs

There is no single universal replacement API for every JDK internal API. Choose according to the actual capability the application needs:

| Legacy Dependency | Replacement Direction |
| --- | --- |
| `sun.misc.BASE64Encoder` or `sun.misc.BASE64Decoder` | `java.util.Base64` with the appropriate encoder/decoder. |
| File access via classes in `sun.nio.*` | Use `java.nio.file.Path`, `Files`, `FileSystem`, and public NIO APIs. |
| Using `sun.misc.Unsafe` for supported data-type/atomic operations | Evaluate `VarHandle`, `ByteBuffer`, or suitable Java SE APIs; do not assume a drop-in replacement exists for every `Unsafe` capability. |
| Reflection into private fields of JDK collection/date/time classes | Use public accessors, constructors, factories, or documented conversion APIs. |
| Relying on concrete JDK implementation classes | Rely on public interfaces/APIs such as `List`, `Map`, `Path`, `ExecutorService`. |

Example replacing legacy Base64 with the Java SE API:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

class Base64Example {
    static String encode(String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        return Base64.getEncoder().encodeToString(bytes);
    }

    static String decode(String encoded) {
        byte[] bytes = Base64.getDecoder().decode(encoded);
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
```

Do not replace one internal API with another simply because the new API also happens to be public inside an internal package. Verify the package and type are described in the Java SE API or official vendor documentation.

## 8. Distinguishing application package opening from accessing JDK internals

Not every `--add-opens` means the application uses JDK internal APIs. A framework may need reflection into models owned by the application itself. For example, an application module can selectively open its model package to a serializer module:

```java
module com.example.app {
    requires com.example.json;

    exports com.example.app.api;
    opens com.example.app.model to com.example.json;
}
```

This is opening an application package to a known framework; it differs from opening `java.base/java.lang` or `java.base/java.util` to all code on the classpath. If the framework resides on the classpath during migration, `--add-opens com.example.app/com.example.app.model=ALL-UNNAMED` can serve as a temporary bridge. Once the framework becomes a named module, narrow the permission to that specific module name.

If the goal is for the application to use only public APIs, remove permissions opening internal JDK packages. Keeping a qualified `opens` on the application's own model package when a framework genuinely needs deep reflection can remain a valid design; document the reason and scope of that permission.

## 9. Removing workarounds in controlled steps

Perform migration in a reviewable change branch and run tests after each step:

1. **Capture a baseline:** save current JVM flags, build/test results, startup logs, and critical business flows.
2. **Run static analysis:** run `jdeps --jdk-internals` on the app and dependencies; run `jdeprscan` separately if auditing deprecated APIs.
3. **Classify each flag:** identify whether a flag opens a JDK package, an application package, or grants readability to classpath dependencies.
4. **Upgrade libraries:** update frameworks/drivers/serializers that support the target JDK and module system.
5. **Replace internal APIs:** update code to public APIs, verifying equivalent behavior and data differences.
6. **Remove flags incrementally:** remove one group of workarounds, run tests, and inspect any failures; do not delete all flags at once.
7. **Test without workarounds:** run the exact artifact with removed JVM flags on the target JDK.
8. **Re-audit deployment config:** confirm no environment variable or wrapper silently injects flags back.
9. **Document remaining items:** for genuinely necessary exceptions, record source module, package, target, reason, owner, and removal plan.

When removing a flag breaks the application, the stack trace and module/package in the error help identify the remaining dependency. Do not immediately restore a broad `ALL-UNNAMED` permission; identify the specific consumer and choose the right `requires`, `exports`, or `opens`.

## 10. Running the application on the target JDK without exceptions

Create a clean test configuration omitting options determined to be unnecessary. Example classpath application:

```powershell
java --class-path "app.jar;lib/*" com.example.Main
```

Modular application:

```powershell
java --module-path mods -m com.example.app/com.example.app.Main
```

These commands illustrate launching without `--add-reads`, `--add-exports`, or `--add-opens`. Substitute paths and main class according to your application. If production has other valid JVM options such as heap size, GC, or business system properties, keep them consistent between baseline and verification runs.

Check implicit option sources:

- `JDK_JAVA_OPTIONS` is prepended to the command line by the `java` launcher.
- `JAVA_TOOL_OPTIONS` is read by the JVM at initialization.
- `_JAVA_OPTIONS` is supported by certain JVM distributions; check if your environment uses it.
- Wrappers/services/containers may append flags even when the application script does not show them.

Do not use `--illegal-access=deny` as a test on modern JDKs. As of Java 17, `--illegal-access` no longer restores the old access mechanism and is not a verification tool. Run genuinely without this flag and without the open/export permissions slated for removal.

## 11. Testing all execution paths, not just startup

An application can start up cleanly yet fail when a rarely used feature performs reflection. The test suite should include:

- Startup, shutdown, and health checks.
- Serialization/deserialization of every important model type.
- ORM mapping, proxy generation, dependency injection, and runtime annotation processing if present.
- Logging, monitoring, metrics, tracing, and APM agents.
- Plugin loading, `ServiceLoader`, and extension modules.
- Code paths executed only under production environments or security configurations.
- Integration tests with databases, message brokers, filesystems, and related services.

Run on the exact supported JDK vendor/build and OS. If the product supports multiple JDK releases, run the matrix on each target release; clean `jdeps` on one JDK does not substitute for runtime testing on other releases.

## 12. Verifying compile-time compatibility

For code on the classpath, compile using `--release` matching the baseline supported by the product:

```powershell
$sources = Get-ChildItem -Path src -Recurse -Filter *.java | ForEach-Object { $_.FullName }
javac --release 16 -d out $sources
```

For modular projects, compile with module path and module source path per project build layout. `--release` restricts allowed Java SE APIs and language features to the target release; it does not prove code avoids reflection into internal APIs at runtime.

If a module descriptor needs public APIs from another module, declare `requires` and place the dependency on the module path. Do not use `--add-opens` to fix compile-time package visibility errors; `opens` serves deep reflection at runtime.

## 13. Handling `--illegal-access` and legacy flags

`--illegal-access` used to support the transitional phase after JPMS was introduced. Java 16 applied strong encapsulation by default for most JDK internals; Java 17 tightened encapsulation further per JEP 403. Starting in Java 17, `--illegal-access` is functionally disabled and retained solely as a compatibility/warning-emitting option on respective JDK releases.

Therefore:

- Do not add `--illegal-access=permit` to fix errors on Java 17 and later.
- Do not use `--illegal-access=deny` as proof an application is clean of internal APIs.
- Locate and replace the dependency actually accessing internal APIs.
- Keep `--add-exports` or `--add-opens` only with a concrete reason, narrow target, and removal plan.

## 14. Verification completion criteria

An application can be considered verified for the target configuration when:

| Criterion | Required Evidence |
| --- | --- |
| No known internal API references remain | `jdeps --jdk-internals` reports no unresolved dependencies in analyzed app and libraries. |
| Valid module dependencies | `jdeps --check` and module resolution have no errors needing workarounds. |
| No broad JDK opening permissions needed | `--add-opens` to JDK packages have been removed or have clearly explained exceptions. |
| No JDK internal exports needed | `--add-exports` to internal packages have been replaced with supported APIs. |
| No unintended classpath read edges remain | `--add-reads ...=ALL-UNNAMED` have been removed or have documented dependency migration plans. |
| Reflection works by design | Serialization/ORM/framework tests run through public APIs or valid qualified opens of application modules. |
| Clean runtime | Startup and integration tests run on the target JDK without removed workarounds. |
| Clean deployment configuration | No environment variables, wrappers, or containers secretly inject legacy flags. |

`jdeps` cannot prove that every case of reflection or native access is absent. Therefore, conclusions should explicitly state the scope of artifacts and runtimes verified, along with any retained exceptions.

## 15. Key points to remember

- The `public` modifier does not mean an API is guaranteed by Java SE; check the package, module, and API documentation.
- Use `jdeps --jdk-internals` to find JDK internal references in bytecode and analyze dependencies as well.
- Use `jdeps --check` for module dependencies; `jdeprscan` for deprecated APIs. These are different audit goals.
- Audit reflection and framework configs because static analysis does not catch all dynamic accesses.
- Replace internal APIs with Java SE APIs suited to the functionality; do not assume every internal API has a drop-in replacement.
- Distinguish opening JDK packages from qualified `opens` on application model packages.
- Remove workarounds step by step, run tests after each change, and verify no flags are re-injected by the environment.
- `--illegal-access` is no longer a solution on Java 17 and later.
- Conclude only after running builds, integration tests, and business flows on the target JDK without unnecessary exceptions.

Verifying module encapsulation is an inventory, replacement, and testing process. When an application runs reliably on the target JDK without opening JDK packages or exporting internal APIs, its dependencies are clearer and less vulnerable to implementation changes in subsequent JDK releases.

## References

- [JEP 396: Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396)
- [JEP 403: Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
- [jdeps – Java SE 26 Tools Reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)
- [jdeprscan – Java SE 26 Tools Reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeprscan.html)
- [java launcher options – Java SE 26 Tools Reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Java Platform Module System – Java Language Specification](https://docs.oracle.com/javase/specs/jls/se26/html/jls-7.html)
