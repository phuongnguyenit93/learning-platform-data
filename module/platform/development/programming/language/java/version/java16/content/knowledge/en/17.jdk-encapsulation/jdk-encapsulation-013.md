# Configuring --add-opens for Deep Reflection on the Exact Module and Package

## 1. When is --add-opens needed?

The Java module system controls which packages a module exposes to other modules. For ordinary code, a package must be exported for other modules to access public types. For deep reflection, such as reading or modifying private fields with the Reflection API, the package must be opened to the module performing that operation.

When a library needs deep reflection into a package that is not open, the application may encounter `InaccessibleObjectException`. The JVM option `--add-opens` allows opening a specific package of a source module to one or more target modules at runtime.

`--add-opens` is useful when:

- A framework or library needs to read private fields to map objects.
- A serialization library needs deep reflection into an application package.
- A legacy dependency needs access to a JDK package with no compatible upgrade available yet.
- The application has clearly identified the package and caller module requiring temporary permission.

`--add-opens` modifies the access boundaries of a JVM process. It does not fix the library and does not turn an internal package into a stable API. Prefer upgrading or replacing dependencies to remove the need for deep access whenever possible.

Lesson objectives:

- Read the structure of the `--add-opens` option accurately.
- Identify the source module, package to open, and caller module.
- Configure it for named modules and code running on the classpath.
- Distinguish `--add-opens` from `opens` in `module-info.java` and `--add-exports`.
- Place the option in the right JVM launch command.
- Limit package-opening scope and verify the configuration took effect.

## 2. Syntax of --add-opens

General syntax:

~~~text
--add-opens source-module/package=target-module(,target-module)*
~~~

Meaning of each component:

| Component | Meaning |
| --- | --- |
| `source-module` | Module owning the package to open. |
| `package` | Name of the package to open, dot-separated. |
| `target-module` | Module allowed deep reflection into that package. |
| `ALL-UNNAMED` | All unnamed modules, typically code loaded from the classpath. |

Example:

~~~bash
java --add-opens java.base/java.lang=com.example.mapper -jar app.jar
~~~

Reading left to right:

- `java.base` is the module containing the source package.
- `java.lang` is the package to open.
- `com.example.mapper` is the named module granted permission.
- The JVM runs the application with configuration opening that package to the target module.

This structure has a clear direction: source module/package on the left of `=`, receiving module on the right. Do not swap the two modules.

A single option can open the same package to multiple target modules by listing module names separated by commas. Only list callers that genuinely need permission.

## 3. Identifying the right source module and package

Do not guess the module solely from a class name. Read the exception message and identify the module containing the accessed class/package.

Example error:

~~~text
java.lang.reflect.InaccessibleObjectException:
Unable to make field private final byte[] java.lang.String.value accessible:
module java.base does not "opens java.lang"
to unnamed module @4a54c0de
~~~

From this message:

- The source module is `java.base`.
- The source package is `java.lang`.
- The caller belongs to `unnamed module`.
- Therefore, if temporary opening for classpath code is needed, the target can be `ALL-UNNAMED`.

Corresponding command:

~~~bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar
~~~

This example only illustrates reading the message and syntax. Opening `java.lang` to all unnamed modules is a broad permission; do not use this command as a default configuration for every application. First check which library accesses the package and whether an upgrade removes that need.

You can list modules present in the runtime:

~~~bash
java --list-modules
~~~

View packages/modules exposed by a module:

~~~bash
java --describe-module java.base
~~~

If a module comes from a JAR, inspect its descriptor:

~~~bash
jar --describe-module --file path/to/library.jar
~~~

The module name in the `--add-opens` command must be the actual module name, not necessarily the JAR filename or package name.

## 4. Identifying the right caller module

The target module is the module containing code performing deep reflection, not the module containing the accessed class.

The caller can take two forms:

- **Named module:** a module with a name declared in `module-info.java` or determined during modular packaging.
- **Unnamed module:** code running on the classpath, not belonging to a specific named module.

In exception messages, a caller on the classpath typically appears as:

~~~text
to unnamed module @4a54c0de
~~~

When configuring the JVM, use `ALL-UNNAMED`:

~~~bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar
~~~

`ALL-UNNAMED` applies to all unnamed modules in the JVM. If multiple libraries run on the classpath, all of them fall under the granted permission for the opened package. Therefore, when possible, move required dependencies into named modules or use an architecture that avoids opening packages so broadly.

If the message states the caller is `com.example.mapper`, use that exact name:

~~~bash
java --add-opens com.example.model/com.example.model.api=com.example.mapper ...
~~~

Do not use a package name `com.example.mapper` in place of a module name unless the two names happen to match and the module descriptor confirms the module name.

## 5. Example of opening a package of a named module

Suppose an application has two modules:

- `com.example.model` contains class `Account`.
- `com.example.mapper` uses reflection to read private fields of `Account`.

The model module exports the package so the mapper module can compile and use public types:

~~~java
// module com.example.model
module com.example.model {
    exports com.example.model.api;
}
~~~

Class `Account`:

~~~java
package com.example.model.api;

public class Account {
    private final String token;

    public Account(String token) {
        this.token = token;
    }
}
~~~

Mapper module:

~~~java
// module com.example.mapper
module com.example.mapper {
    requires com.example.model;
}
~~~

Mapper code using reflection:

~~~java
package com.example.mapper;

import com.example.model.api.Account;
import java.lang.reflect.Field;

public class AccountInspector {
    public static String readToken(Account account)
            throws ReflectiveOperationException {
        Field field = Account.class.getDeclaredField("token");

        if (!field.trySetAccessible()) {
            throw new IllegalStateException(
                "The model package is not open to this module"
            );
        }

        return (String) field.get(account);
    }
}
~~~

Package `com.example.model.api` is exported, so mapper can access public class `Account`. However, `exports` does not grant deep reflection into private field `token`. At runtime, you can open the package strictly to the mapper module:

~~~bash
java --add-opens com.example.model/com.example.model.api=com.example.mapper --module-path mods --module com.example.mapper/com.example.mapper.Main
~~~

In this example:

- `com.example.model` is the source module.
- `com.example.model.api` is the package to open.
- `com.example.mapper` is the caller module.
- `--module-path mods` points to module locations.
- `--module com.example.mapper/com.example.mapper.Main` selects the module and main class.

Without `--add-opens` or an appropriate `opens` directive, `trySetAccessible()` may return `false`; if `setAccessible(true)` is used, the operation may throw `InaccessibleObjectException`.

This example illustrates module mechanics on an application package. For real libraries, open only the package named in the exception message and only to the caller module genuinely needing permission.

## 6. Configuring for libraries running on the classpath

If a library is loaded from the classpath, the caller typically belongs to the unnamed module. Example message:

~~~text
module java.base does not "opens java.lang" to unnamed module
~~~

Launcher configuration:

~~~bash
java --add-opens java.base/java.lang=ALL-UNNAMED -cp "app.jar:lib/*" com.example.Main
~~~

On Windows, the classpath separator is a semicolon:

~~~powershell
java --add-opens java.base/java.lang=ALL-UNNAMED -cp "app.jar;lib/*" com.example.Main
~~~

With the `-jar` command, place JVM options before `-jar`:

~~~bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar
~~~

Do not place JVM options after the class name or after `-jar` expecting the launcher to interpret them as JVM options. Anything after the main class name or JAR is passed as application arguments.

Note that `ALL-UNNAMED` opens the package to all code in unnamed modules of the process. If only one dependency needs reflection, this permission has broader scope than a specific target module. Consider updating the dependency or moving it to a named module if appropriate for the application's architecture.

## 7. How does --add-opens differ from opens in module-info.java?

If you own the source module and know which package needs opening, you can declare the open permission right inside `module-info.java`.

Opening a package to a specific named module:

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.api to com.example.mapper;
}
~~~

This is a qualified open: the package is opened only to module `com.example.mapper`.

You can open a package without restricting targets using:

~~~java
module com.example.model {
    opens com.example.model.api;
}
~~~

Or declare the entire module as an open module:

~~~java
open module com.example.model {
    // requires as needed.
}
~~~

The latter two are broader than a qualified open because they allow deep reflection from more callers. Use them only when module design truly requires it.

Comparison:

| Configuration | Where Declared | Scope |
| --- | --- | --- |
| `--add-opens source/package=target` | JVM launch command | Opens specific package in the running process. |
| `opens package to target;` | Source module's `module-info.java` | Opens package to the module specified in the descriptor. |
| `opens package;` | `module-info.java` | Opens package to all modules. |
| `open module name { ... }` | `module-info.java` | Opens all packages of the module for deep reflection. |

If you own the module and want opening permissions to be part of the module contract, qualified `opens` usually expresses intent clearly. If temporary configuration is needed for a dependency or JDK module whose descriptor cannot be modified, `--add-opens` is the runtime choice.

You cannot edit `module-info.java` of the installed JDK's `java.base` module to add an arbitrary `opens` directive; when temporary compatibility checks are needed, launcher options are the appropriate mechanism.

## 8. Distinguishing --add-opens from --add-exports

These two options address two different kinds of access permissions:

| Option | Permits | Does Not Permit |
| --- | --- | --- |
| `--add-opens` | Deep reflection into package members, including private members per reflection rules. | Does not replace export for code to compile/directly access public types in the package. |
| `--add-exports` | Ordinary access to public types in the exported package. | Does not grant deep reflection into private members. |

Examples:

~~~bash
# Permit deep reflection:
java --add-opens java.base/java.lang=ALL-UNNAMED -jar app.jar

# Permit accessing public types in an unexported package:
java --add-exports java.base/sun.security.x509=ALL-UNNAMED -jar app.jar
~~~

If the exception says `does not "opens package"`, investigate `--add-opens`.

If the error says `does not export package`, that indicates an export permission issue and requires evaluating `--add-exports` or a replacement public API.

Do not add both options out of habit. Identify the exact blocked operation and grant the right permission type.

## 9. --add-opens is a runtime option

`--add-opens` adjusts access permissions in the running JVM. It does not make a package an exported package when compiling source code.

If code needs to directly reference a public type from a non-exported package, resolve it via appropriate compile-time API/module configuration, such as `--add-exports` when the use case is acceptable.

For reflection, checks typically happen at runtime when a framework calls `trySetAccessible()` or `setAccessible(true)`. Therefore, the option must be passed to the exact JVM actually running the application or tests.

Places to check:

- The `java` command in startup scripts.
- Service manager JVM options.
- Container runtime configuration.
- JVMs forked by Maven Surefire or Gradle Test.
- IDE run configurations if the error occurs only when running from an IDE.

Setting an option on the build JVM does not guarantee it appears on the forked test JVM or production JVM. Verify the command line of the exact process.

## 10. Configuring in Maven and Gradle tests

If the error appears only during tests, place the option on the JVM executing tests.

With Maven Surefire, add it to `argLine`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <argLine>--add-opens java.base/java.lang=ALL-UNNAMED</argLine>
    </configuration>
</plugin>
~~~

If the project already uses `argLine` for JaCoCo or another agent, combine with existing options instead of overwriting them.

With Gradle:

~~~groovy
tasks.withType(Test).configureEach {
    jvmArgs(
        "--add-opens",
        "java.base/java.lang=ALL-UNNAMED"
    )
}
~~~

This is an example configuration for the test JVM. For production applications, configuration must reside in the launcher or service runtime actually starting the application.

Do not add global options to all tests or all services if only one specific library needs permission. Record the dependency, package, and reason for opening so it can be removed upon upgrade.

## 11. Choosing the smallest opening scope

`--add-opens` grants permission per package, not per individual class or field. Therefore, an opened package allows the target module to perform deep reflection on classes in that package under module rules.

Selection priority should be:

1. One specific source module.
2. One specific package in that module.
3. One specific target named module.
4. Use `ALL-UNNAMED` only when the caller genuinely runs on the classpath and a suitable named module cannot be identified.
5. Do not open the entire module if only one package needs reflection.

Narrow example:

~~~bash
java --add-opens com.example.model/com.example.model.api=com.example.mapper ...
~~~

Broader example:

~~~bash
java --add-opens com.example.model/com.example.model.api=ALL-UNNAMED ...
~~~

The second command grants all unnamed modules deep reflection permission into that package. Do not use it if the caller is a named module and its module name can be identified.

Opening a package does not authenticate the caller's business identity and does not replace application-layer authorization. It is an access permission change in the JVM and should be managed as part of security configuration.

## 12. Do not use --illegal-access instead of --add-opens

Old guides may recommend:

~~~bash
java --illegal-access=permit -jar app.jar
~~~

This was a transitional mechanism in Java versions before strong encapsulation became the default. Java 16 enabled strong encapsulation by default for most JDK internals. From Java 17 onward, per JEP 403, `--illegal-access` no longer reopens internal packages; this option is not a fix for modern JDKs.

When a temporary exception is needed, use `--add-opens` for the exact module/package/caller and document the reason. Then upgrade or replace the dependency so the option can be removed.

Do not add `--add-opens` wholesale to mask all reflection errors. Every additional opened package widens the access surface inside the process.

## 13. Workflow for determining and verifying the option

When encountering `InaccessibleObjectException`, follow this workflow:

1. Obtain the complete exception message and stack trace.
2. Read the source module and package in the `does not "opens ..."` clause.
3. Identify the caller module after `to ...`.
4. Locate the frame of the framework or library performing reflection.
5. Identify the artifact/version and check for upgrades.
6. If package opening is still needed, write the option as `source-module/package=target-module`.
7. Place the option on the exact JVM running the application or tests.
8. Restart the process; command-line changes do not apply retroactively to an already running JVM.
9. Re-run the exact flow that triggered the error.
10. Check logs and confirm the error is gone.
11. Record the option along with the dependency and removal conditions.
12. Once the dependency is fixed, delete the option and re-run tests to ensure no dependency remains.

You can verify the options received by the launcher by running the full command line in the corresponding environment. For production systems, inspect the actual process/container runtime configuration rather than only checking source configuration files.

## 14. Common mistakes and fixes

1. **Swapping source module and target module:** the module owning the package must precede `/`; the caller module follows `=`.
2. **Misplacing slashes:** the syntax is `source-module/package=target-module`; package names use dots.
3. **Using a package name instead of a module name:** identify the module name from the exception or module descriptor.
4. **Using `ALL-UNNAMED` for a named module:** the target must be the caller module's name if the caller is a named module.
5. **Using `--add-exports` for private reflection:** deep reflection requires `--add-opens`.
6. **Using `--add-opens` to fix compile-time access:** this option applies to runtime; evaluate appropriate exports/APIs for compile time.
7. **Placing the option after the main class name or after `-jar`:** the launcher treats that portion as application arguments; place JVM options before the main/JAR/module selection.
8. **Configuring only on the build JVM:** test forks or production JVMs may not receive the option; configure the exact process.
9. **Opening `ALL-UNNAMED` unnecessarily:** permission is granted to all unnamed modules; prefer a specific target named module.
10. **Opening an entire module:** open only the required package; avoid `open module` without a clear requirement.
11. **Relying on `--illegal-access`:** the legacy option no longer reopens packages as of Java 17; use public APIs or narrow configurations during transition.
12. **Failing to remove the option after upgrading libraries:** keeping unneeded configuration grants unnecessary access permissions.

## 15. Practice exercises

1. Given message `module java.base does not "opens java.lang" to unnamed module`; write the corresponding `--add-opens` option.
2. Given caller module `com.example.mapper`, source module `com.example.model`, package `com.example.model.api`; write the right option.
3. Break down each part in the syntax `--add-opens source-module/package=target-module`.
4. Explain why `ALL-UNNAMED` has a broader scope than a single named module.
5. Write `module-info.java` using qualified `opens package to target;` and compare it with the runtime option.
6. Distinguish `--add-opens` from `--add-exports` via two exception messages.
7. Place the option in Maven Surefire and Gradle Test JVMs.
8. Inspect the actual options in the command line of a running application JVM.
9. Test `trySetAccessible()` before and after opening a package in a small module example.
10. Propose a dependency upgrade plan to remove an `--add-opens` option currently in use.
11. Explain why you should not open all packages to `ALL-UNNAMED`.
12. Verify why `--illegal-access=permit` is not a solution on Java 17 and later.

## Key takeaways

`--add-opens` has the syntax `source-module/package=target-module` and is passed to the JVM at runtime. The source module is the one containing the package to open; the target is the module performing deep reflection. If the caller is on the classpath, the target is typically `ALL-UNNAMED`; if the caller is a named module, use its exact module name. `--add-opens` permits deep reflection, whereas `--add-exports` permits ordinary access to public types; the two options do not replace each other. If you own the source module, you can use qualified `opens package to target;` in `module-info.java`. Open only the required package and caller, place the option on the exact JVM process, and treat it as a transitional solution while dependencies cannot yet be upgraded. On modern Java, prefer public APIs and compatible libraries over relying on JDK internal access.

**Official references:**

- [JEP 261 – Module System](https://openjdk.org/jeps/261)
- [JEP 396 – Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396)
- [JEP 403 – Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
- [Java Launcher – java command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/java.html)
- [Java Language Specification – Module declarations](https://docs.oracle.com/javase/specs/jls/se16/html/jls-7.html#jls-7.7)
- [Java API – AccessibleObject](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/lang/reflect/AccessibleObject.html)
- [Java API – InaccessibleObjectException](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html)
