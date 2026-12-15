# Recognizing IllegalAccessError and InaccessibleObjectException

`IllegalAccessError` and `InaccessibleObjectException` can both appear when an application attempts to access a type, member, or internal state that a module disallows. However, the two errors occur in different mechanisms: `IllegalAccessError` is a linkage error when bytecode accesses a class or member not permitted at runtime; `InaccessibleObjectException` is a runtime reflection exception when an application tries to enable deep access yet module boundaries forbid it.

Distinguishing the two errors properly helps find the right fix. For ordinary Java access, check module readability and exported packages. For deep reflection, check whether the package is open to the calling module. Do not open permissions across the entire JDK to mask errors; fix the module descriptor or use narrowly scoped permission options when temporary compatibility is needed.

This lesson belongs to the **JDK Encapsulation** chapter of module **JAVA_VERSION_JAVA16**. Starting in Java 16, strong encapsulation is applied more broadly by default; Java 17 further reinforced JDK internal encapsulation. The principles of module readability, exports, opens, and diagnostics below continue to apply in modern JDKs.

## 1. Where do these two errors differ?

| Characteristic | IllegalAccessError | InaccessibleObjectException |
| --- | --- | --- |
| Error category | Linkage error, part of the Error hierarchy | Runtime exception, unchecked |
| When commonly seen | When the JVM links or executes bytecode containing invalid access | When reflection attempts to enable deep access |
| Mechanism | Bytecode accesses a class/member violating visibility or module export limits | Calling setAccessible(true) when the module does not open the package to the caller |
| Example | Bytecode of client module calls a public class in a non-exported package of provider module | Framework calls Field.setAccessible(true) on a private field in an unopened package |
| Primary resolution | Check requires, exports, binary versions, and module graph | Check opens, trySetAccessible, and reflection configuration |

`IllegalAccessError` extends `IncompatibleClassChangeError` and `LinkageError`. It typically occurs when bytecode was compiled in an environment where access was permitted, but at runtime encounters a different module descriptor or class version that disallows that access.

`InaccessibleObjectException` resides in the `java.lang.reflect` package. It is thrown when `AccessibleObject.setAccessible(true)` cannot enable access due to language or module restrictions. With `trySetAccessible()`, inability to open access is typically indicated by returning `false` instead of throwing an exception.

## 2. Understanding the three permission layers in the module system

To access a type in a named module, distinguish three questions:

1. Can the calling module read the target module?
2. Is the package containing the type exported by the target module to the calling module?
3. If deep access via reflection is needed, is the package open to the calling module?

| Mechanism | Declaration in module-info.java | Runtime option | Meaning |
| --- | --- | --- | --- |
| Readability | `requires target.module;` | `--add-reads source=target` | Source module is allowed to read target module |
| Public API access | `exports package.name;` or `exports package.name to client.module;` | `--add-exports source/package=target` | Allows target module to access public types in the package |
| Deep reflection | `opens package.name to client.module;` or `open module` | `--add-opens source/package=target` | Allows reflection deep access into members of the package |

These mechanisms do not replace one another. `requires` does not automatically export packages. `exports` does not mean a package is open for deep reflection. `opens` does not make a package an API that can be normally imported and used at compile time.

## 3. Recognizing IllegalAccessError

For example, a provider module has a non-exported implementation package:

```java
module com.example.provider {
    // Only export the public API package.
    exports com.example.provider.api;
}
```

Client module declares:

```java
module com.example.client {
    requires com.example.provider;
}
```

If code in client directly calls a type in `com.example.provider.internal`, that package is not exported to client. When compiling fresh with the module system, the compiler usually reports that the package is not exported. However, another scenario can happen: client was compiled earlier when the package was still exported, then provider updated its descriptor and removed the export. When running with the new module, the JVM can throw `IllegalAccessError` as bytecode executes the access.

The error message usually indicates:

- Which module is performing the access.
- Which type or package is being accessed.
- Which module contains that type.
- That the package is not exported to the calling module.

When seeing this error, do not start by adding `--add-opens`. Direct access from bytecode requires ordinary API access permissions; check readability and exports.

## 4. Fixing IllegalAccessError with the module descriptor

If the package is an API that the provider module intentionally supports, declare an appropriate export:

```java
module com.example.provider {
    exports com.example.provider.api;
    exports com.example.provider.spi
        to com.example.client;
}
```

The client module still needs to declare the dependency:

```java
module com.example.client {
    requires com.example.provider;
}
```

In this example, `com.example.provider.spi` is exported only to `com.example.client`. This is a qualified export, limiting the exposed API to the module that needs it.

If the provider module is managed by your own application, editing the module descriptor is explicit and trackable in source control. Do not export an internal implementation package merely to make an error disappear; consider moving the needed type into the API package or providing a public facade.

## 5. Using --add-exports in limited compatibility scenarios

When the module descriptor cannot be modified immediately, `--add-exports` can grant access to a package's public API for a target module at runtime:

```powershell
java --add-exports com.example.provider/com.example.provider.spi=com.example.client --module-path mods --module com.example.client/com.example.client.Main
```

Syntax:

```text
--add-exports source.module/package.name=target.module
```

If the application calls from the classpath, the caller belongs to the unnamed module and `ALL-UNNAMED` can be used as the target:

```powershell
java --add-exports com.example.provider/com.example.provider.spi=ALL-UNNAMED -cp "app.jar;lib/*" com.example.Main
```

`--add-exports` only resolves access to public types and members in the exported package. It does not open private fields/methods for deep reflection. For modules you control, prefer editing `module-info.java` so access permissions are recorded in the module structure.

If source code needs to compile against an unexported package, `javac` also accepts `--add-exports`; at runtime, the JVM must receive the matching configuration so bytecode has access. Adding the option at only one stage can let compilation succeed while runtime still throws `IllegalAccessError`.

For JDK internal packages, exporting the package does not turn the classes inside into stably supported Java SE APIs. Do not build new applications depending on `sun.*` or internal implementation packages just because access can be granted via runtime options.

## 6. Recognizing InaccessibleObjectException

This error typically appears when a library or framework uses reflection to access a private field, private method, or constructor in a package belonging to another module.

For example, a model module exports its API but does not open the entity package:

```java
module com.example.model {
    exports com.example.model;
}
```

Model class:

```java
package com.example.model;

public class Account {
    private String secret = "internal-value";
}
```

Inspector module reads the model module:

```java
module com.example.inspector {
    requires com.example.model;
}
```

Reflection code:

```java
package com.example.inspector;

import com.example.model.Account;
import java.lang.reflect.Field;

public class Inspector {
    public static void main(String[] args) throws Exception {
        Field secret = Account.class.getDeclaredField("secret");
        secret.setAccessible(true);

        Account account = new Account();
        System.out.println(secret.get(account));
    }
}
```

The `com.example.model` package is exported so the client can reference the public class `Account`. However, the package is not open, so calling `setAccessible(true)` to bypass private access can throw `InaccessibleObjectException`. Exporting a public API does not grant deep reflection permission.

## 7. Fixing InaccessibleObjectException with opens

If the model module intentionally supports the inspector framework deeply accessing the package, declare a qualified open:

```java
module com.example.model {
    exports com.example.model;
    opens com.example.model to com.example.inspector;
}
```

`opens` opens the package for deep reflection from the target module, without turning every private member into a public API for other code to call directly.

If many packages need to be opened for reflection and the module is genuinely designed for framework introspection, `open module` can be used:

```java
open module com.example.model {
}
```

An open module opens all packages of the module for deep reflection. Use it only when that is the design intent; qualified `opens` usually restricts permissions better.

## 8. Using targeted --add-opens

If the module descriptor cannot yet be modified, a package can be opened for the exact module needing reflection:

```powershell
java --add-opens com.example.model/com.example.model=com.example.inspector --module-path mods --module com.example.inspector/com.example.inspector.Inspector
```

Syntax:

```text
--add-opens source.module/package.name=target.module
```

For libraries running on the classpath, the caller belongs to the unnamed module:

```powershell
java --add-opens java.base/java.lang=ALL-UNNAMED -cp "app.jar;lib/*" com.example.Main
```

The last example is only a specifically scoped compatibility measure when a legacy library needs deep reflection into the `java.lang` package. Update the library to a version using supported APIs and remove the JDK package-opening option once no longer needed.

`--add-opens` does not fix direct bytecode access errors and does not replace `--add-exports`. Choose the right option based on the mechanism causing the error.

## 9. Distinguishing from IllegalAccessException

Do not confuse `InaccessibleObjectException` with `IllegalAccessException`:

| Exception | Scenario |
| --- | --- |
| `IllegalAccessException` | A reflective operation such as `Field.get()` or `Method.invoke()` lacks the necessary access permission |
| `InaccessibleObjectException` | The application attempted to enable deep access via `setAccessible(true)` but module boundaries forbid it |
| `IllegalAccessError` | The JVM encountered illegal access while linking/executing bytecode |

For example, `trySetAccessible()` lets you check whether access can be enabled without relying on exceptions:

```java
Field field = Account.class.getDeclaredField("secret");

if (field.trySetAccessible()) {
    Object value = field.get(account);
    System.out.println(value);
} else {
    System.out.println("Package is not open for deep reflection");
}
```

If `trySetAccessible()` returns `false`, treat it as a signal that the code lacks deep reflection permission. Do not continue assuming `Field.get()` will read the private field. Design a public API or open the package deliberately if reflection is a valid requirement.

## 10. Diagnosing modules and dependencies

When encountering an access error, follow these steps:

1. Read the full exception message and stack trace to identify the caller, target module, and package.
2. Determine whether the application is running on the classpath or module path.
3. Inspect the module descriptor of the target module.
4. Verify whether the actual JAR version at runtime matches the compiled artifact.
5. Distinguish ordinary bytecode access from deep reflection.
6. Re-run with module resolution output if you need to confirm the module graph.

Useful commands:

```powershell
jar --describe-module --file lib\provider.jar
java --show-module-resolution --module-path mods --module com.example.client/com.example.client.Main
jdeps --jdk-internals app.jar
```

Meaning:

- `jar --describe-module` shows the module name and directives of a modular JAR.
- `java --show-module-resolution` displays how the JVM resolves modules at startup.
- `jdeps --jdk-internals` finds dependencies on JDK internal APIs in JARs or class directories.

For projects with many dependencies, inspect the build tool's dependency tree to spot multiple versions of the same artifact. An older JAR may be loaded at runtime even if the current source was built against another version.

## 11. Error-handling workflow by message

| Symptom | First Question | Resolution |
| --- | --- | --- |
| `IllegalAccessError` with package not exported message | Does caller read target module and is package exported? | Fix `requires`/`exports` or temporarily use qualified `--add-exports` |
| `InaccessibleObjectException` with package not open message | Which library called `setAccessible(true)`? | Update library or declare qualified `opens`/`--add-opens` |
| `IllegalAccessException` in reflection | Is the invoked member accessible? | Check reflection API usage and granted access permissions |
| Error appears only at runtime | Do runtime artifact or module descriptor differ from compile time? | Check classpath/module path and actual dependencies |
| Error occurs after upgrading JDK | Is there a dependency on JDK internals or unsupported deep reflection? | Replace with standard APIs or upgrade to a compatible library |

## 12. Sustainable fixing principles

- Prefer Java SE APIs and public APIs exported by modules.
- If you own the module, declare `requires`, `exports`, and `opens` according to actual needs.
- Open only needed packages and only to modules needing access.
- Use `--add-exports` for public API access; use `--add-opens` for deep reflection.
- Treat command-line options strictly as scoped compatibility bridges, not long-term design.
- Upgrade frameworks/ORMs/serializers so they support JPMS and do not require accessing JDK internals.
- Do not rely on `sun.*` or `com.sun.*` packages as stable application APIs.
- Re-verify on the target JDK after changing module descriptors or dependencies.

## 13. Self-check exercise

An application has modules `com.example.model` and `com.example.json`. The model module exports package `com.example.model.api` but does not open package `com.example.model.entity`. The JSON framework can create objects through the public API but needs to read private fields in entities via reflection.

Answer:

1. If code in the json module imports a public class from an unexported package, which bytecode access error can occur when running a previously compiled binary?
2. If the framework calls `Field.setAccessible(true)` on a private field of an entity, which error can occur?
3. Is `exports` sufficient for the framework to access private fields?
4. What should the model module declare if it only wants to open entity to the json module?
5. If the module descriptor cannot yet be modified, which runtime option has the appropriate scope?

**Answers:**

1. `IllegalAccessError`.
2. `InaccessibleObjectException`.
3. No. `exports` grants access to public APIs; deep reflection requires the package to be open.
4. `opens com.example.model.entity to com.example.json;`.
5. `--add-opens com.example.model/com.example.model.entity=com.example.json`.

## Key takeaways

**`IllegalAccessError` typically indicates bytecode is accessing a disallowed type or member; `InaccessibleObjectException` indicates reflection cannot enable deep access across module boundaries.** Verify readability via `requires`, public API access via `exports`, and deep reflection via `opens` separately. Edit the module descriptor when you own the module; if temporary compatibility is needed, use `--add-exports` or `--add-opens` with the right purpose and exact target. Prefer replacing JDK internals with supported APIs and updating libraries compatible with strong encapsulation.

## References

- [Oracle Java SE 26 — IllegalAccessError](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/IllegalAccessError.html)
- [Oracle Java SE 26 — InaccessibleObjectException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html)
- [Oracle Java SE 26 — AccessibleObject](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [Oracle Java SE 26 — The java Command: --add-exports and --add-opens](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [JEP 396 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396)
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
