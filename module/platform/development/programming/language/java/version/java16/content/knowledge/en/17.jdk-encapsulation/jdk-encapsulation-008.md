# Reading Stack Traces to Identify Libraries Depending on JDK Internals

## 1. Why read stack traces when encountering JDK internal errors?

Since Java 9, the JDK's module system defines which packages are exported to other modules and which packages are open for deep reflection. Java 16 changed the default to strongly encapsulate internal JDK components via JEP 396. Starting in Java 17, JEP 403 further reinforced this encapsulation and removed the legacy compatibility mechanism based on `--illegal-access`.

Consequently, a library that previously accessed internal JDK classes or fields might run on older JDKs yet fail when the application runs on modern JDKs. The stack trace helps identify:

- Which operation was blocked: direct access or reflection.
- Which JDK module contains the package being accessed.
- Which package is not exported or open.
- Which module or library is attempting to access that package.
- Which frame in the stack trace leads to the failing call.
- Whether to upgrade the library, replace the API, or temporarily configure module access.

Some internal packages are named `sun.*`, `com.sun.*`, or `jdk.internal.*`, but you should not conclude solely from a package prefix. Read the exception message, module name, and stack frames to pinpoint the exact issue.

Lesson objectives:

- Recognize errors caused by strong encapsulation in the JDK.
- Distinguish `InaccessibleObjectException`, `IllegalAccessError`, and other errors.
- Read the module, package, and caller module in the exception message.
- Locate the relevant library from stack trace frames.
- Use `jdeps --jdk-internals` to find static references to JDK internal APIs.
- Distinguish `--add-opens` from `--add-exports`.
- Choose fixes sustainable across modern Java versions.

## 2. Strong encapsulation context from Java 16

The JDK has documented public APIs and internal components serving implementation purposes. Those internal components are not stable API contracts; class names, fields, packages, and implementations can change across versions.

The module system distinguishes two mechanisms:

- `exports`: allows other modules to access public types in the exported package per module rules.
- `opens`: allows deep reflection into members of the package, within the scope of modules it is opened to.

JEP 396 made strong encapsulation the default in Java 16 for most internal JDK packages. Certain critical internal APIs still have exceptions for compatibility reasons, yet they still should not be regarded as APIs guaranteed stable for new applications.

JEP 403 in Java 17 further strongly encapsulated internal components and made the `--illegal-access` compatibility option no longer a way to reopen packages as before. Therefore, when investigating errors on modern JDKs, do not rely on old guidance recommending enabling `--illegal-access=permit`.

Points to remember:

- Java 16 is a major default-change milestone.
- Java 17 onward maintains strong encapsulation and removes the old relaxation path.
- `--add-opens` and `--add-exports` remain specifically scoped module configuration options, but should only be used as transitional solutions while understanding the risks.
- Libraries should move to supported public APIs instead of depending on JDK implementation details.

## 3. Two key error indicators in stack traces

Two common errors when a library accesses a JDK package that is not opened or exported are:

| Exception/Error | Common Scenario | Cue in Message |
| --- | --- | --- |
| `InaccessibleObjectException` | Deep reflection, such as calling `setAccessible(true)` on a field or method in an unopened package. | `module ... does not "opens package" to ...` |
| `IllegalAccessError` | Bytecode directly accesses a class or member in a package not exported to the caller module. | `module ... does not export package to ...` |

Both can relate to module encapsulation, but they represent two different types of access.

Additionally, reflection can raise `IllegalAccessException` when a reflective operation lacks necessary access permission. `trySetAccessible()` can return `false` when deep access cannot be enabled. Do not lump all reflection errors into a single exception category.

## 4. Reading InaccessibleObjectException

Example stack trace:

~~~text
java.lang.reflect.InaccessibleObjectException:
Unable to make field private final byte[] java.lang.String.value accessible:
module java.base does not "opens java.lang" to unnamed module @4a54c0de
    at java.base/java.lang.reflect.AccessibleObject.checkCanSetAccessible(AccessibleObject.java:...)
    at java.base/java.lang.reflect.Field.checkCanSetAccessible(Field.java:...)
    at java.base/java.lang.reflect.Field.setAccessible(Field.java:...)
    at com.vendor.legacy.ReflectionHelper.inspect(ReflectionHelper.java:42)
    at com.vendor.serializer.ObjectMapper.readValue(ObjectMapper.java:118)
    at com.example.app.RequestHandler.handle(RequestHandler.java:57)
~~~

How to read it:

1. `InaccessibleObjectException` indicates the operation enabling deep reflection access was denied.
2. `java.base` is the module containing the accessed package.
3. `java.lang` is the package requested to be opened.
4. `unnamed module` indicates the caller comes from the classpath, not a named module.
5. `ReflectionHelper.inspect` is the library frame making the reflection call.
6. `ObjectMapper.readValue` shows the call path passing through the serializer library.
7. `RequestHandler.handle` is the application frame calling into the library.

In the example, the serializer library is attempting to access an internal implementation field inside `java.lang.String`. This is not an error caused by bad string input content; it is a permission error accessing a JDK implementation detail.

### Finding the frame to investigate

The top frames usually belong to `java.lang.reflect` or a JDK component because the JDK performs the access check. Continue reading downward to find the first frame belonging to a library or the application.

That frame helps identify where reflection is called. If the frame belongs to a third-party library, record:

- Class and method name.
- File and line number if available.
- Artifact name containing the class.
- Running version of the artifact.

The first non-JDK frame is not always the root culprit. The application might call reflection itself, or one framework might invoke another library. Read the full frame chain and any `Caused by` sections to find the actual caller.

## 5. Understanding module, package, and caller in the exception message

A typical message has the structure:

~~~text
module java.base does not "opens java.lang" to unnamed module @4a54c0de
~~~

It can be split into three parts:

| Component | Meaning |
| --- | --- |
| `java.base` | Module owning the package being accessed. |
| `java.lang` | Package that needs to be open for deep reflection. |
| `unnamed module` | Caller's module; typically code loaded from the classpath. |

If the caller is a named module, the message may show that module's name, such as `com.example.serializer`.

When configuring `--add-opens`, the module on the left is the module containing the package, while the module on the right is the module needing deep reflection permission:

~~~text
--add-opens java.base/java.lang=com.example.serializer
~~~

Do not swap the two modules. Also do not confuse the target package with the class invoking reflection.

For callers on the classpath, the target is usually written as `ALL-UNNAMED` in JVM options. This opens the package to all unnamed modules within that JVM scope, making it broader than opening to a specific named module.

## 6. Reading IllegalAccessError on direct access

Not every encapsulation error originates from reflection. A library may directly reference a class in an internal package.

Example:

~~~text
java.lang.IllegalAccessError:
class com.vendor.crypto.LegacyCertReader (in unnamed module @2f92e0f4)
cannot access class sun.security.x509.X509CertImpl (in module java.base)
because module java.base does not export sun.security.x509
to unnamed module @2f92e0f4
    at com.vendor.crypto.LegacyCertReader.read(LegacyCertReader.java:81)
    at com.vendor.crypto.CertificateLoader.load(CertificateLoader.java:35)
    at com.example.app.Startup.initialize(Startup.java:24)
~~~

How to read it:

- `IllegalAccessError` is a linkage/runtime error when bytecode attempts to access a disallowed type.
- `com.vendor.crypto.LegacyCertReader` is the caller.
- `sun.security.x509.X509CertImpl` is the target class in an internal package.
- `java.base` is the module containing the package.
- `does not export sun.security.x509` indicates the package is not exported to the calling module.
- Frame `LegacyCertReader.read` pinpoints the location in the library that needs upgrading or replacing.

Unlike `InaccessibleObjectException`, the message here says `does not export`, not `does not opens`. This is an important cue for choosing the right resolution.

## 7. Distinguishing encapsulation errors from other errors

Do not conclude every class-related or reflection-related error is caused by JDK internals.

| Error | Common Meaning | What to Check |
| --- | --- | --- |
| `InaccessibleObjectException` | Cannot enable deep reflection access. | Module, package, caller, and `setAccessible` call. |
| `IllegalAccessError` | Bytecode accesses an unexported or inaccessible type/member. | Module descriptor, target package, and calling library. |
| `IllegalAccessException` | A reflective operation lacks access permission under current rules. | How `Method`/`Field` was obtained, modifiers, and permissions. |
| `NoSuchFieldException` | Requested field could not be found. | Whether the field was renamed/removed or implementation changed. |
| `NoSuchMethodException` | Requested method could not be found. | Method signature and library/JDK version. |
| `NoClassDefFoundError` | Class needed at runtime could not be loaded or initialized successfully. | Classpath, module path, and runtime dependencies. |
| `NoSuchMethodError` | Bytecode was compiled against a method missing from the running class version. | Dependency version conflict or mismatch. |

For instance, `NoSuchFieldException` when a library looks up a `value` field does not itself prove a module blocked access. The field may have changed or no longer exist on the running JDK.

An encapsulation error usually contains explicit module/package details or a specialized exception. If the message lacks those cues, also check for version mismatches or missing dependencies before adding module flags.

## 8. Finding the library owning a stack trace frame

Package names in frames often help identify the vendor, but package names do not always match Maven artifact names or module names.

Example frame:

~~~text
at com.vendor.serializer.ReflectionHelper.inspect(ReflectionHelper.java:42)
~~~

Workflow to identify the library:

1. Note the full class name `com.vendor.serializer.ReflectionHelper`.
2. Inspect the dependency tree to see which artifact brings it into runtime.
3. Verify the running artifact version, including transitive dependencies.
4. If multiple JARs contain similar classes, check classpath order and which source loads the class.
5. Check the library's release notes for a version that supports strong encapsulation or the current JDK.

With Maven:

~~~bash
mvn dependency:tree
~~~

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

If the class is loaded from a specific JAR, you can check its source location in a debug environment:

~~~java
Class<?> type = com.vendor.serializer.ReflectionHelper.class;
java.security.CodeSource source =
    type.getProtectionDomain().getCodeSource();

System.out.println(
    source == null ? "Code source unavailable" : source.getLocation()
);
~~~

`CodeSource` may not be available in all class loader environments or when classes are loaded specially. In those cases, combine the dependency tree, class loading logs, and inspecting JAR contents.

Do not upgrade a dependency solely based on a package name in a stack trace. First confirm the exact artifact and version actually being loaded.

## 9. Using jdeps to find static references to JDK internal APIs

A stack trace only shows an execution path that failed. `jdeps` can add a static check to locate bytecode referencing internal JDK APIs.

Basic command:

~~~bash
jdeps --jdk-internals app.jar
~~~

To analyze dependencies recursively and provide the classpath for runtime libraries:

~~~bash
jdeps --jdk-internals --recursive --class-path "lib/*" app.jar
~~~

The output can list:

- Classes in the application or libraries referencing internal APIs.
- Name of the referenced JDK internal API.
- Module containing that API.
- Replacement suggestions if the JDK has a corresponding public API.

You can run the command on individual dependency JARs to locate third-party libraries using internal APIs.

### Limitations of jdeps

`jdeps --jdk-internals` analyzes references identifiable in bytecode. It does not fully detect all dynamically constructed reflection accesses, class names concatenated from strings, runtime-generated bytecode, or native code behavior.

Therefore:

- `jdeps` reporting no errors does not mean the application definitely does not access JDK internals.
- Runtime stack traces and source/JAR inspection remain necessary.
- Combine static analysis with testing on the target JDK.

## 10. Investigation workflow from stack trace to dependency

You can follow this sequence:

1. **Collect the full error:** capture the top exception, complete stack trace, `Caused by`, and suppressed exceptions.
2. **Confirm the runtime:** record the `java -version` output of the exact process that failed.
3. **Identify the error type:** check for `InaccessibleObjectException`, `IllegalAccessError`, or another error.
4. **Read module and package:** identify the module owning the package and the blocked package.
5. **Identify the caller module:** see whether calling code belongs to an unnamed module or a named module.
6. **Locate the library frame:** step past JDK frames to identify the framework or dependency class/method.
7. **Find artifact and version:** use the dependency tree, class loading info, or JAR inspection.
8. **Run jdeps:** check static references to JDK internal APIs.
9. **Check newer versions:** see if the library changed its access approach or released support for the target JDK.
10. **Choose a fix:** upgrade, replace the dependency, or use public APIs.
11. **Consider temporary package opening only if needed:** if the library cannot be replaced yet and the required scope has been evaluated.
12. **Retest:** run on the exact deployment JDK and verify no unauthorized access remains.

When reporting an issue to a library's maintainers, provide the exception type, module/package, caller frame, artifact/version, and JDK runtime. This data is far more helpful than sending a single `InaccessibleObjectException` line.

## 11. Choosing the right --add-opens and --add-exports

These two options are not interchangeable.

| Option | Purpose | Use Case |
| --- | --- | --- |
| `--add-opens` | Opens a package for deep reflection at runtime. | Library needs to access private fields/methods via reflection. |
| `--add-exports` | Exports a package for ordinary type access to public types in the package. | Bytecode needs to reference public types in an unexported package. |

### add-opens examples

If the library is on the classpath and needs deep reflection into `java.lang`:

~~~bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar
~~~

If the library belongs to named module `com.example.serializer`:

~~~bash
java --add-opens java.base/java.lang=com.example.serializer --module-path mods --module com.example.app/com.example.app.Main
~~~

Granting permission to the exact calling module is narrower than opening to `ALL-UNNAMED`.

### add-exports example

If bytecode needs to access public types in the `sun.security.x509` package:

~~~bash
java --add-exports java.base/sun.security.x509=ALL-UNNAMED -jar app.jar
~~~

`--add-exports` does not make private members accessible via deep reflection. For `InaccessibleObjectException`, identify the package that needs opening and consider `--add-opens` if a transitional workaround is truly required.

Both options alter the process's module boundaries. Grant permission only to the needed package and caller; do not open large sets of internal packages just to force an application to start at all costs.

## 12. Why should you not rely on --illegal-access?

Old guides may suggest running:

~~~bash
java --illegal-access=permit -jar app.jar
~~~

This option served the transition period from the legacy access model to strong encapsulation. In Java 16, strong encapsulation became the default; starting in Java 17, `--illegal-access` is no longer a mechanism to reopen internal packages.

Do not use this option as a fix for modern applications. If transitional configuration is needed, specify the exact package and caller via `--add-opens` or `--add-exports`, and plan to remove the configuration once the dependency is replaced.

Some critical internal APIs still have compatibility exceptions, such as `sun.misc.Unsafe` in module `jdk.unsupported`. Remaining accessible does not turn an API into a stably guaranteed public API. `jdeps` may still warn about dependencies of this kind; avoid introducing them into new code when supported APIs meet the need.

## 13. Sustainable fixes: upgrading or replacing dependencies

When a stack trace points to a library accessing internal fields or classes, the resolution order should be:

1. Check if a newer library version supports the target JDK.
2. Upgrade to a version that eliminated internal access.
3. If the library is unmaintained, find an alternative offering public APIs.
4. If the code is under your team's control, replace internal access with standard APIs.
5. Use limited package-opening options only as an evaluated transitional measure.

Examples of replacing internal APIs with public APIs:

| Legacy Dependency | Public API to Consider |
| --- | --- |
| `sun.misc.BASE64Encoder` or `sun.misc.BASE64Decoder` | `java.util.Base64` |
| Internal cleanup mechanisms | `java.lang.ref.Cleaner` |
| Low-level/atomic variable access | `VarHandle` and suitable concurrency APIs |
| Accessing private fields of JDK implementations | Public APIs of the class/module instead of reflection into internal fields |

Not every internal API has a one-to-one replacement. Where no equivalent API exists, revisit the design goal or use an officially supported library instead of relying on implementation details.

## 14. What to check in the deployment environment

An application may work fine on a developer machine yet fail in production because the two environments use different JDKs or dependencies.

When comparing environments, check:

- JDK vendor and version.
- Module path and classpath.
- Actual versions of transitive libraries.
- JVM arguments for `--add-opens`, `--add-exports`, or legacy options.
- Which frameworks/plugins perform reflection.
- Whether the image/container contains the same dependency set as the build environment.
- Whether multiple JAR versions with duplicate classes exist on the runtime classpath.

Do not assume `javac` and `java` in the shell point to the same JDK. Check both compiler and runtime if an error appears in only one environment.

If using containers or launchers, inspect JVM arguments from the actual entrypoint. An option configured in an IDE does not automatically appear in the production launch command.

## 15. Common mistakes and fixes

1. **Reading only the exception line and skipping stack frames:** continue reading down to the library class/method performing reflection or direct access.
2. **Confusing `opens` with `exports`:** deep reflection needs `opens`; public type access needs `exports`.
3. **Assuming `java.base` is the buggy library:** it is usually the module owning the target package; the caller may be an external dependency.
4. **Treating `unnamed module` as a library name:** it typically refers to code loaded from the classpath; locate the specific class in the stack trace.
5. **Concluding `NoSuchFieldException` is strong encapsulation:** verify whether the field still exists and matches the version.
6. **Using `--illegal-access=permit` on modern JDKs:** the legacy option no longer reopens packages as of Java 17; fix dependencies or configure specific package opening if truly necessary.
7. **Opening all packages to `ALL-UNNAMED`:** grants broader access than needed; prefer a specific target module.
8. **Running only jdeps and assuming safety:** static analysis does not catch all dynamic reflection.
9. **Upgrading the wrong dependency:** confirm the actual artifact and class version loaded before making changes.
10. **Using an internal API because it still works:** current accessibility is not a future compatibility guarantee.

## 16. Practice exercises

1. Read a stack trace with `InaccessibleObjectException`; identify the module, package, and caller module.
2. Locate the first frame belonging to a third-party library and record the class, method, file, and line number.
3. Read a stack trace with `IllegalAccessError`; explain why the message says `does not export`.
4. Compare `InaccessibleObjectException` with `IllegalAccessException`.
5. Use `mvn dependency:tree` or a Gradle runtime dependency report to find the artifact containing a class from a stack trace.
6. Run `jdeps --jdk-internals` on a JAR and explain the output.
7. Explain why `jdeps` cannot detect every dynamic reflection access.
8. Write an `--add-opens` command for a specific package and a named caller module.
9. Write an `--add-exports` command for a specific package and explain why it does not replace `--add-opens`.
10. Inspect a legacy dependency and propose how to replace it with a supported public API.
11. Explain why `--illegal-access=permit` is not a sustainable fix on modern Java.
12. Write a short report for the library's maintainers containing JDK version, exception, module/package, caller frame, and artifact/version.

## Key takeaways

When the JDK blocks access to an internal component, read the exception message and stack trace to find the module containing the package, the blocked package, the caller module, and the library class/method performing the access. `InaccessibleObjectException` usually indicates deep reflection into an unopened package; `IllegalAccessError` usually indicates direct access into an unexported package. `jdeps --jdk-internals` helps detect static references but does not replace checking runtime reflection. Prefer upgrading or replacing the library with public APIs. `--add-opens` is for deep reflection and `--add-exports` is for public type access; use them only with narrow scope as transitional measures. `--illegal-access` is no longer a way to reopen internal packages as of Java 17. These rules remain important on modern JDKs after Java 16.

**Official references:**

- [JEP 396 – Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396)
- [JEP 403 – Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
- [Java API – InaccessibleObjectException](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html)
- [Java API – AccessibleObject](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [JDK Tool Specification – jdeps](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jdeps.html)
- [Java Platform Module System – Module directives](https://docs.oracle.com/javase/specs/jls/se16/html/jls-7.html#jls-7.7)
