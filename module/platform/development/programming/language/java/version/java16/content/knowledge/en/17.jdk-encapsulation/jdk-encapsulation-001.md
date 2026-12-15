# Strong Encapsulation by Default from Java 16 and the Significance of JEP 396

Java 16 changes how the JDK encapsulates internal APIs: **strong encapsulation becomes the default**. Internal packages that were previously accessible via compatibility mechanisms in earlier JDK versions are no longer automatically open to application code. This is the change described in JEP 396.

This clarifies the boundary between public APIs supported by Java and internal implementation details of the JDK. Applications should use documented public APIs. If a legacy library requires internal access to operate, identify the specific package and purpose of access, then plan a migration. Flags that grant broad access should only be treated as transitional measures.

In Java 17, JEP 403 continues and completes the strong encapsulation of JDK internals. Therefore, when developing or upgrading modern applications, you should not rely on reopening large sets of internal packages as existed in older JDKs.

## 1. What is strong encapsulation?

Encapsulation restricts which members external code can access. In the Java Platform Module System (JPMS), a module can declare which packages are exposed publicly to other modules and which packages are open for reflection.

The JDK itself is also divided into modules such as:

- `java.base`: foundational APIs such as `java.lang`, `java.util`, `java.io`, and many core packages.
- `java.sql`: the JDBC API.
- `java.logging`: the logging API.
- `java.net.http`: the HTTP Client API.
- `jdk.unsupported`: certain critical internal APIs retained for compatibility reasons.

A package belonging to a JDK module can be:

- **Exported package:** public types in the package are accessible to other modules according to JPMS rules.
- **Open package:** other code is allowed to use deep reflection to access non-public members according to Java access rules.
- **Non-exported and non-open package:** external code cannot access it directly as a normal module API, nor freely perform deep reflection into that package.

Strong encapsulation means module boundaries are clearly enforced at compile time and runtime. A class residing in the JDK is not implicitly a public API simply because it can be found in the runtime library or has a familiar-looking package name.

## 2. Why does the JDK need to encapsulate internal APIs?

Before the module system, many applications and libraries accessed classes that were not public JDK APIs. They could directly call classes in internal packages or use reflection to modify internal state of JDK objects.

This practice caused several problems:

- **Implementation coupling:** application code became tied to how the JDK implemented a feature rather than a public API contract.
- **Upgrade difficulty:** the JDK could change or remove internal classes without having to preserve compatibility like public APIs.
- **Maintenance burden:** third-party libraries had to handle differences across multiple JDK versions and vendors.
- **Optimization constraints:** the JDK was restricted when changing internal structures because applications depended on unsupported details.
- **Uncontrolled reflection:** frameworks could deeply access internal fields and methods that the owning module never intended to expose.

Strong encapsulation enables the JDK to evolve its implementation without having to maintain every internal detail as a compatibility commitment.

## 3. What does JEP 396 change in Java 16?

Since Java 9, JPMS has established module boundaries and provided encapsulation mechanisms. However, early versions retained a compatibility mode so legacy applications could continue accessing certain widely used internal APIs.

JEP 396 changes that default in Java 16:

- Strong encapsulation of internal JDK packages becomes the default mode.
- The broad compatibility mechanism of earlier JDKs is no longer enabled by default.
- Applications may need to update dependencies or configure access if they still use internals.
- Specific access cases can be handled with narrow module options during the migration period.

JEP 396 also deprecates the `--illegal-access` option, as it was only a temporary compatibility mechanism. This option can still be used in Java 16 to support certain legacy applications, but it should not become a long-term configuration.

JEP 396 leaves a few exceptions for critical internal APIs for compatibility reasons, such as `sun.misc.Unsafe`. The fact that a special API remains accessible does not turn it into a recommended public API for new applications.

The key point to remember is that Java 16 changes the **access default**. This is not a Java language syntax change, nor does it mean every package in the JDK is closed. Exported public APIs continue to work according to their contracts.

## 4. JEP 396 and JEP 403 in modern JDKs

The two JEPs are related but mark different stages:

| JEP | Version | Significance |
|---|---:|---|
| JEP 396 | Java 16 | Strong encapsulation becomes the default; transitional options can be used to handle legacy applications |
| JEP 403 | Java 17 | Completes strong encapsulation of JDK internals; the old broad compatibility mechanism is no longer a way to restore access |

JEP 403 continues the policy begun in Java 16. On Java 17 and later, you cannot rely on the `--illegal-access` flag to broadly open internal packages using the old mechanism. This flag no longer opens access as before and only emits a warning that it is obsolete.

For applications running on modern JDKs, handle internal dependencies using public APIs or by configuring access only for the exact package and module needed. Do not assume Java 8 or Java 11 behavior for newer runtimes.

## 5. How do public APIs and internal JDK APIs differ?

A public API is documented by the JDK and committed to under the platform's compatibility policy. An internal API is an implementation detail or an API not published as a stable part of Java SE.

Examples of preferred choices:

| Need | Preferred Public API | Internal Dependency to Avoid |
|---|---|---|
| HTTP client | `java.net.http.HttpClient` | Internal JDK HTTP implementation classes |
| Date and time handling | `java.time` | Internal calendar or formatting classes |
| Collections | `java.util` | Specific implementation structures such as internal packages |
| Reflection | `java.lang.reflect` and `java.lang.invoke` | Accessing private JDK fields via broad access flags |
| Process management | `java.lang.ProcessBuilder` | Internal APIs used to launch processes |
| Files and I/O | `java.nio.file`, `java.nio.channels` | Internal provider or implementation classes |

A package name alone is not enough to conclude an API is public. Check the Java SE documentation and the module descriptor of the JDK in use. Packages under namespaces such as `sun.*` or implementation packages inside modules are usually signs to inspect closely, though the final decision must be based on documentation and actual export status.

Do not use reflection to access private fields of a JDK class simply because it happens to work on a specific version. Implementations can change and access can be blocked by JPMS.

## 6. Exports and opens in JPMS

These two concepts serve two different kinds of access:

- `exports` allows other modules to access public types in the exported package.
- `opens` allows deep reflection into the package, including non-public members, subject to Java access rules.

Example of an application module exposing an API package and opening a model package to a serialization framework:

```java
module com.example.orders {
    exports com.example.orders.api;

    opens com.example.orders.model to com.example.json;
}
```

In this example:

- The `com.example.json` module can access public types in the `com.example.orders.api` package because this package is exported, provided the calling module also reads `com.example.orders`.
- The framework in module `com.example.json` can use deep reflection into the `com.example.orders.model` package because the package is opened specifically to it.
- Other packages of module `com.example.orders` remain closed by default unless given appropriate directives.

Package names in `exports` and `opens` are exact package names; they do not automatically include subpackages.

If you only need to open a package to a specific framework, using qualified opens with the target module name restricts scope better than opening the entire module.

## 7. Distinguishing exports from opens

Do not substitute `exports` for `opens` or vice versa:

| Need | exports | opens |
|---|---|---|
| Access public types from another module per JPMS | Yes | Does not automatically grant compile-time access |
| Deep reflection into private fields/methods | No | Yes |
| Used in module descriptor | Yes | Yes |
| Open entire module for reflection | No | Use `open module` |
| Expose API to module consumers | Appropriate | Does not replace exports |

A module can export an API package without opening it for deep reflection. This is usually the right configuration for public libraries: consumers can call the public API, but cannot arbitrarily modify internal state via reflection.

Conversely, a model package can be opened to a serialization framework without exporting it as a public API. The framework only needs reflection permission; consumers in other modules do not necessarily need permission to reference types in that package at compile time.

## 8. open module does not mean exporting all packages

A module can be declared as open:

```java
open module com.example.legacy.model {
    requires com.example.json;
}
```

An open module opens all of its packages for deep reflection. However, this **does not automatically export all packages** for other modules to use public types at compile time.

Use `open module` only when all packages genuinely need to be open for reflection, such as a legacy application that depends extensively on a reflection framework. For new designs, prefer targeted opens:

```java
module com.example.orders {
    requires com.example.json;

    opens com.example.orders.model to com.example.json;
}
```

Targeted configuration limits the access surface and makes clear which framework needs reflection permissions.

## 9. Why can setAccessible(true) fail?

Before JPMS, many frameworks used `AccessibleObject.setAccessible(true)` to access private fields or methods. Since the module system, this operation must also comply with whether the package is open to the calling module.

Example:

```java
import java.lang.reflect.Field;

Field valueField = SomeType.class.getDeclaredField("value");
valueField.setAccessible(true);
```

If `SomeType` belongs to a module that does not open the package containing that class to the calling module, `setAccessible(true)` may throw `InaccessibleObjectException`.

You can use `trySetAccessible()` when you want to check whether access can be enabled without having to throw an exception if denied:

```java
import java.lang.reflect.Field;

Field valueField = SomeType.class.getDeclaredField("value");

if (valueField.trySetAccessible()) {
    Object value = valueField.get(instance);
} else {
    // No deep reflection access; use a public API or report an error.
}
```

`trySetAccessible()` returns `false` if access cannot be enabled. It is not a way to bypass strong encapsulation; it simply allows the application to handle denial explicitly.

If `SomeType` belongs to an application module, consider opening the required package in `module-info.java`. If the class belongs to the JDK, prefer a public API instead of opening an internal package.

## 10. When to use --add-exports?

`--add-exports` adds an export relationship at runtime or compile time for a specific package. It is useful during migration when a legacy application needs to access public types in another module's package that is not exported by default.

General syntax:

```bash
--add-exports module/package=target-module
```

Syntax example with a named application module:

```bash
javac --add-exports java.base/some.internal.package=com.example.app ...
```

And at runtime:

```bash
java --add-exports java.base/some.internal.package=com.example.app -m com.example.app/com.example.Main
```

The name `some.internal.package` in the example is a placeholder; replace it with the actual package identified by your analysis tool. Do not copy the placeholder literally into your command.

If code is on the classpath and belongs to the unnamed module, the target can be `ALL-UNNAMED`:

```bash
java --add-exports java.base/some.internal.package=ALL-UNNAMED -jar app.jar
```

`--add-exports` only permits access to public types in the specified package. It does not permit deep reflection into private fields or private methods. Nor does it turn an internal package into a stable API guaranteed to be maintained by the JDK.

If type access is needed at compile time, the corresponding option must be passed to `javac`; if added only at runtime, precompiled code may still fail to compile from scratch.

## 11. When to use --add-opens?

`--add-opens` opens a source module's package for deep reflection from a target module at runtime. This is a transitional option when a legacy framework needs to access private fields or methods via reflection.

Syntax:

```bash
--add-opens module/package=target-module
```

Example:

```bash
java --add-opens java.base/java.lang=com.example.framework -m com.example.app/com.example.Main
```

This example opens the `java.lang` package of module `java.base` to module `com.example.framework`. Use it only if the framework genuinely requires deep reflection into that package and no newer version exists that resolves it using supported APIs.

If the framework runs on the classpath:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar
```

`--add-opens` is a runtime option. It does not allow source code to import types in an unexported package at compile time. Nor does it grant permission to all modules unless the target is `ALL-UNNAMED` or an appropriately specified target module.

## 12. Comparing --add-exports and --add-opens

These two flags are not interchangeable:

| Criterion | `--add-exports` | `--add-opens` |
|---|---|---|
| Purpose | Allow access to public types in a package | Allow deep reflection into a package |
| Compile time | Can be used with `javac` | Does not replace export during compilation |
| Runtime | Yes | Yes |
| Private fields/methods via reflection | Does not grant deep reflection | Yes |
| Scope | One package to target module | One package to target module |
| Modern usage | Controlled transitional workaround | Transitional workaround for reflection frameworks |

If a compile error states that a package is not exported or not visible, check whether `--add-exports` is needed or replace the internal API with a public API.

If a runtime error is `InaccessibleObjectException` when a framework accesses a private member, check whether `--add-opens` is needed. Do not add both flags mechanically.

## 13. Why is --illegal-access no longer a modern solution?

JDKs prior to Java 16 had the `--illegal-access` option to help legacy applications access certain internal packages. JEP 396 changed the default in Java 16 and marked this mechanism as transitional.

By Java 17, JEP 403 removed `--illegal-access`'s ability to broadly reopen packages as in earlier versions. On JDK 17 and later, this flag only emits a warning that it is obsolete and does not restore the old access mechanism.

Do not add commands such as:

```bash
java --illegal-access=permit -jar app.jar
```

to modern production configurations expecting them to fix strong encapsulation errors. Upgrade libraries, switch to public APIs, or use a properly scoped `--add-exports`/`--add-opens` option during migration.

Package-opening flags can still be useful for controlled compatibility, but they weaken encapsulation and may need to change during future JDK upgrades. Document the reason, target module/package, and removal plan clearly.

## 14. Finding dependencies on JDK internals with jdeps

`jdeps` is the dependency analysis tool in the JDK. The `--jdk-internals` option helps find bytecode references to internal JDK APIs in class files or JARs.

Example:

```bash
jdeps --jdk-internals app.jar
```

It can be used on application artifacts and library dependencies:

```bash
jdeps --jdk-internals application.jar libraries/legacy-library.jar
```

The output helps identify which library references an internal package and suggests alternatives when the tool recognizes a corresponding API.

Understand the limits of static analysis:

- `jdeps` can detect class/method references present in bytecode.
- It cannot guarantee detection of all reflection accesses constructed from string names at runtime.
- Frameworks may generate class or field names dynamically, so you must inspect configurations and run integration tests.
- A dependency may lie deep in the library tree rather than in application source code.

Run the tool on all deployable artifacts, not just the main module. When upgrading dependencies, recheck to confirm internal references have been removed.

## 15. Migration workflow when encountering strong encapsulation errors

When migrating an application to Java 16 or a newer JDK and encountering internal access errors, proceed in order:

1. **Identify the failing class and package.** Read the stack trace, especially the source module name, package, and calling module.
2. **Find the library owning the access.** The error may come from a framework or dependency, not directly from application code.
3. **Check for a newer library version.** Prefer upgrading to a version that already supports JPMS and the target JDK.
4. **Find a public replacement API.** Check Java SE APIs or APIs documented by the JDK vendor.
5. **If reflection targets an application module,** declare a targeted `opens` in the module descriptor when appropriate.
6. **If a workaround with JDK internals is needed,** identify the exact package and target module and use minimal `--add-exports` or `--add-opens`.
7. **Run tests on the deployment JDK.** Include unit tests, integration tests, and real flows involving reflection frameworks.
8. **Document the workaround.** Include the owner, reason, scope, dependency version to upgrade to, and condition for removing the flag.

Do not solve it by opening all JDK packages. A broad workaround can mask multiple internal dependencies and make future upgrades harder.

## 16. Example of handling a library that needs deep reflection

Suppose an application has module `com.example.app` and framework `com.example.framework` needs to access private fields in the application's model package.

Targeted configuration:

```java
module com.example.app {
    requires com.example.framework;

    opens com.example.app.model to com.example.framework;
}
```

The framework is only granted reflection access to the `com.example.app.model` package. The remaining packages of the application stay closed.

If the framework needs reflection into a JDK package, you cannot edit the `java.base` module descriptor in application source. During migration, you can pass a specific `--add-opens` at runtime if there is a clear compatibility reason:

```bash
java --add-opens java.base/java.lang=com.example.framework -m com.example.app/com.example.Main
```

Afterward, upgrade the framework or change the integration approach to remove this flag. Do not keep workarounds indefinitely without compatibility checks.

## 17. Strong encapsulation is not a security sandbox

JPMS controls accessibility between modules and helps protect implementation boundaries. However, the module system is not a sandbox for running untrusted code.

Do not infer that:

- A module not exporting a package has completely isolated malicious code.
- `opens` can replace operating system permission controls.
- Strong encapsulation itself authenticates peer identities or protects data over the network.
- Using a module descriptor replaces application security measures.

It is an API design and access control mechanism within the Java platform. Application security still requires proper authentication, authorization, input validation, secret management, and OS configuration.

## 18. Common mistakes

**Assuming every class in the JDK is a public API.** Only use documented and properly exported APIs; internal classes carry no compatibility guarantee like Java SE APIs.

**Thinking JEP 396 changes Java syntax.** It is a change to the JDK's encapsulation default, not a language syntax change.

**Using --illegal-access=permit on modern JDKs.** This flag no longer restores the old broad access mechanism as of Java 17. Address dependencies or use specific options when truly necessary.

**Using --add-exports to access private fields.** Export grants access to public types, not deep reflection. Deep reflection requires an open package.

**Using --add-opens to fix a compile-time package not exported error.** Opens is for runtime reflection; it does not replace exports during compilation.

**Opening an entire module to a framework when only one package is needed.** Use qualified opens to limit scope.

**Assuming jdeps detects all reflection.** Static analysis does not guarantee detecting dynamically constructed accesses; testing and framework configuration inspection are needed.

**Treating --add-exports or --add-opens as stable APIs.** They are access configuration options, not guarantees that a JDK internal will remain a long-term supported API.

**Catching InaccessibleObjectException and continuing as if no error occurred.** If a framework cannot read/write data, the application may enter an invalid state. Upgrade the library or report a clear configuration error.

**Treating strong encapsulation as a security sandbox.** JPMS controls module access and does not replace application-level and OS-level security mechanisms.

## 19. Key takeaways

- JEP 396 makes strong encapsulation the default in Java 16.
- JEP 403 completes strong encapsulation of the JDK in Java 17.
- Documented public APIs are the stable choice for applications.
- `exports` allows other modules to access public types in a package; `opens` allows deep reflection.
- `open module` opens all packages for reflection but does not automatically export all packages.
- `setAccessible(true)` can fail with `InaccessibleObjectException` if the package is not open.
- `trySetAccessible()` lets you check deep reflection capability and returns `false` when it cannot be opened.
- `--add-exports` is for accessing public types in a specified package; `--add-opens` is for deep reflection at runtime.
- `--illegal-access` is a legacy transitional mechanism and no longer opens packages the old way on JDK 17 and later.
- `jdeps --jdk-internals` helps find bytecode references to JDK internals, but cannot reliably detect all dynamic reflection.
- During migration, upgrade dependencies and replace internal APIs first; use narrow workarounds only when immediate removal is not possible.
- Strong encapsulation is a module boundary, not a security sandbox.

Strong encapsulation helps applications depend on clear API contracts and gives the JDK freedom to improve implementations. Understanding the differences between exports, opens, and module options helps resolve upgrade errors at their root cause while keeping modern Java code stable across JDK versions.

## References

- [JEP 396 – Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396) — default strong encapsulation change in Java 16.
- [JEP 403 – Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403) — completion of strong encapsulation in Java 17.
- [Java Platform Module System – Module Declaration](https://docs.oracle.com/javase/specs/jls/se16/html/jls-7.html#jls-7.7) — `exports`, `opens`, and module declaration syntax.
- [Java SE 16 – jdeps tool](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jdeps.html) — dependency analysis and references to JDK internals.
- [Java SE 16 – java launcher](https://docs.oracle.com/en/java/javase/16/docs/specs/man/java.html) — `--add-exports`, `--add-opens`, and `--illegal-access` options.
