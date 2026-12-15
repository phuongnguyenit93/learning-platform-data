# Assessing Risks of Opening Packages Too Broadly to All Libraries

## 1. Why is opening packages too broadly risky?

The Java Platform Module System (JPMS) uses module and package boundaries to control which parts of a module external code can use. Some frameworks need deep reflection to map objects, create proxies, serialize data, or inject dependencies. When encountering access errors, a common quick fix is adding `--add-opens ...=ALL-UNNAMED`.

This option can let the application keep running, yet the opened permission scope is far wider than one specific library. `ALL-UNNAMED` means every unnamed module—usually all code on the classpath—is permitted deep reflection into the specified package. That includes transitive dependencies, plugins, and code loaded later.

Opening packages broadly can:

- Allow multiple libraries to read or mutate private state they have no need to know about.
- Expose internal data such as tokens, passwords, configuration, or object state.
- Couple the application to field names, class structures, and implementation details that are not public APIs.
- Create extra breakage points when upgrading the JDK or updating frameworks.
- Weaken control over boundaries between modules.

The goal of this lesson is to pinpoint the exact package and exact module needing reflection, understand each option's scope, and narrow opening permissions per library. This knowledge remains essential when operating modern Java applications.

## 2. Distinguishing exports and opens

`exports` and `opens` address two distinct needs:

| Mechanism | Granted Access | Scope |
| --- | --- | --- |
| `exports package.name` | External code uses `public` types and their `public`/`protected` members per Java access rules | Compile time and runtime; ordinary reflection on exported APIs |
| `opens package.name` | Deep reflection into all types and members in the package, including private | Runtime; grants no compile-time access |
| `exports package.name to module.name` | Export restricted to the named module | Compile time and runtime |
| `opens package.name to module.name` | Deep reflection opened to the named module | Runtime |

An exported package does not mean every library can access private fields. When a framework needs to call `setAccessible(true)`, `MethodHandles.privateLookupIn`, or similar operations on non-public members, the package must be opened to the framework's module.

Conversely, `opens` does not help source code compile when directly referencing a non-exported type. When needing public types of an unexported package, evaluate public APIs or `--add-exports`, rather than substituting `--add-opens`.

## 3. Strong encapsulation in modern JDKs

JPMS was introduced in Java 9. JDK 16 switched to strong encapsulation by default for most JDK internal APIs per JEP 396. From JDK 17 onward, JEP 403 further strengthened encapsulation of internal components; applications cannot rely on broad reflective access as in older Java eras.

This means:

- Non-exported or non-open packages block access from other modules under JPMS rules.
- Reflection into private members of encapsulated JDK packages may fail with `InaccessibleObjectException`.
- Libraries relying on internal JDK details must be upgraded or replaced with supported APIs.

Do not use `--illegal-access` as a current solution. Since JDK 17, this transitional option no longer reopens access; using it merely produces a warning and resolves nothing. When temporary compatibility is genuinely needed, identify the exact package and module and evaluate `--add-opens` or `--add-exports` for its intended purpose.

## 4. Syntax and scope of --add-opens

Syntax:

~~~text
--add-opens <source-module>/<package>=<target-module>(,<target-module>)*
~~~

Example:

~~~powershell
java --add-opens=java.base/java.lang=com.example.json -m com.example.app/com.example.app.Main
~~~

In this example:

- `java.base` is the module containing the package to open.
- `java.lang` is the opened package.
- `com.example.json` is the module permitted deep reflection into that package.

The name on the right-hand side must be the actual module name, not the JAR filename or Maven/Gradle artifact name. You can determine the module name from the library's descriptor or corresponding module metadata.

A package can be opened to multiple modules using a comma-separated list:

~~~text
--add-opens=java.base/java.lang=com.example.json,com.example.orm
~~~

Open only packages genuinely needed and only to modules actually invoking reflection. Multiple `--add-opens` options can be declared separately so each package has a clear scope.

## 5. Why is ALL-UNNAMED too broad?

Example:

~~~powershell
java --add-opens=java.base/java.lang=ALL-UNNAMED -jar app.jar
~~~

`ALL-UNNAMED` is a special target representing all unnamed modules. Code on the classpath is placed in the unnamed module of its respective class loader. Therefore, this option can grant deep reflection to many libraries on the classpath, not solely the library that caused the initial error. It also applies to unnamed modules created after the JVM starts.

Practical risks:

1. A JSON library might need to read model fields, yet another dependency on the classpath also receives permission to the opened package.
2. A plugin loaded later can also exercise this permission without needing to be listed separately.
3. Libraries can start depending on private fields of the JDK or application modules. When internal structure changes, the application can fail even when public APIs remain compatible.
4. Code with deep reflection permission can read or modify private state not belonging to the class's public contract.

`ALL-UNNAMED` does not mean every named module is opened. Still, in classpath applications with many dependencies, this is typically a very large scope. Do not add it to production configuration just to silence a reflection error before identifying the offending library.

## 6. Distinguishing --add-exports and --add-opens

Two options often misused:

| Option | When Used | Does Not Solve |
| --- | --- | --- |
| `--add-exports source/package=target` | Code needs to access public types in an unexported package, including internal APIs | Does not grant deep reflection into private members |
| `--add-opens source/package=target` | Framework needs deep reflection into a package at runtime | Does not allow source code to directly reference unexported types at compile time |

Example `--add-exports`:

~~~powershell
javac --add-exports java.management/com.sun.jmx.remote.internal=com.example.app -d out src\com\example\app\Main.java
~~~

Example `--add-opens`:

~~~powershell
java --add-opens=java.base/java.lang=com.example.legacyjson -m com.example.app/com.example.app.Main
~~~

`--add-exports` can be used at compile time and runtime. `--add-opens` is runtime configuration for reflection. If a library needs access to private members, adding `--add-exports` typically fails to fix the root cause.

Accessing internal JDK APIs with `--add-exports` still creates dependencies without compatibility guarantees. Prefer supported Java SE APIs or library versions that have replaced internal APIs.

## 7. Limited package opening in module-info.java

If you own the module containing models and the framework is a named module, declare qualified opens in the module descriptor:

~~~java
module com.example.domain {
    exports com.example.domain.api;

    opens com.example.domain.model to com.example.orm;
}
~~~

Here:

- The API package is exported so application code uses public types.
- Only the model package is opened to the ORM module.
- Other packages remain encapsulated by default.

This is usually a clearer choice than opening the entire module. If the framework runs on the classpath, the module descriptor cannot use `ALL-UNNAMED` as an ordinary module name; in that case evaluate the runtime option `--add-opens` while understanding it opens to all unnamed modules.

Avoid declaring:

~~~java
open module com.example.domain {
    // ...
}
~~~

`open module` opens all packages of the module for reflection at runtime. If only one framework needs access to the model package, opening the whole module is broader than needed.

## 8. Automatic modules also affect encapsulation

A JAR without `module-info.class` placed on the module path can become an automatic module. Under JPMS rules, an automatic module is treated as though all of its packages are exported and open at runtime.

This helps when migrating libraries to the module path, but does not establish strict encapsulation boundaries like an explicit module. Therefore:

- Do not treat an automatic module as proof that its packages were designed as stable APIs.
- Do not let internal packages become contracts that other modules depend on long-term.
- When you control the library, consider adding an explicit module descriptor and exporting/opening only necessary packages.

An automatic module does not automatically open packages of other JDK modules. It only carries broad export/open rules for packages belonging to that automatic module itself.

## 9. Checking reflection errors before adding opening permissions

Example of a legacy library attempting to access a private field in `java.lang.String`:

~~~java
import java.lang.reflect.Field;

public class ReflectionProbe {
    public static void main(String[] args) throws Exception {
        Field field = String.class.getDeclaredField("value");

        if (!field.trySetAccessible()) {
            System.out.println("Package is not open to this module");
            return;
        }

        System.out.println("Deep reflection is available");
    }
}
~~~

This is an illustrative probe for module boundaries, not a string-handling technique to use in applications. On modern JDKs, `trySetAccessible()` can return `false` because `java.base/java.lang` is not open to the calling module. Calling `setAccessible(true)` when blocked can throw `InaccessibleObjectException`.

When encountering an error:

1. Read the full stack trace and identify which class performs reflection.
2. Identify the module containing that class: named module or unnamed module on the classpath.
3. Identify the exact source package being blocked.
4. Check whether the library has a newer version using public APIs.
5. Test opening the package only in a test environment to confirm the root cause; do not put broad options into production yet.

Do not infer that every `IllegalAccessException` requires `--add-opens`. Errors can come from Java modifiers, a module not reading another module, an unexported package, an unopened package, or other access policies.

## 10. Risks when frameworks read and modify private state

Deep reflection is often needed by ORMs, serializers, dependency injection containers, proxies, or mappers. However, opening a package to a framework means the framework can observe internal members within that package.

Consequences to evaluate:

- **Sensitive data:** private fields may hold credentials, tokens, or personal data. An unintended framework/plugin can gain access if it falls within the same opened scope.
- **Object invariants:** a framework can alter state normally controlled by public constructors or methods.
- **Implementation coupling:** libraries depend on specific field names, field types, or class structures.
- **Difficult upgrades:** internal changes in the JDK or application modules can break reflection.
- **Larger failure surface:** many libraries having deep reflection permission complicate tracing access sources and assessing impact.

JPMS is an encapsulation and cross-module access control mechanism, not a complete security sandbox. Opening packages does not replace OS permissions, plugin controls, or process isolation. Even so, opening packages too broadly substantially weakens internal access limits inside the JVM.

## 11. Specific note on final fields in JDK 26

Opening a package for deep reflection does not mean every field can be arbitrarily written. Starting in JDK 26, mutating a `final` instance field via deep reflection emits a warning on first occurrence in a module. The JDK plans to block this behavior in a future release.

`--add-opens` alone does not grant permission to write final fields. JDK 26 has separate `--enable-final-field-mutation` and `--illegal-final-field-mutation` mechanisms; mutating final fields still requires the package to be open and the mutating module to be permitted under a separate policy. Final fields that cannot be modified under reflection rules, such as `static final`, record fields, and hidden class fields, remain restricted.

If JDK 26 emits a warning about final field mutation:

- Identify the module and library causing the mutation.
- Prefer upgrading or replacing the library so it does not mutate final fields after construction.
- Use `--illegal-final-field-mutation=debug` in a test environment to get a stack trace locating the mutation source.
- Do not add `--enable-final-field-mutation=ALL-UNNAMED` as a blanket fix for the entire classpath.

Do not use `--add-opens` expecting to restore all legacy reflection behaviors. Encapsulation and final field integrity are two related restriction layers with separate mechanisms.

## 12. Analyzing dependencies and finding libraries needing upgrades

`jdeps` can detect static references to JDK internal APIs:

~~~powershell
jdeps --jdk-internals --class-path "lib\*" app.jar
~~~

Or inspect individual libraries:

~~~powershell
jdeps --jdk-internals lib\legacy-library.jar
~~~

Results help identify dependencies on internal packages such as `sun.*` packages or unsupported JDK APIs. Once identified, locate library versions that have moved to public APIs.

Limitations of `jdeps`:

- Static dependency analysis tool on bytecode.
- Cannot fully detect class/package names dynamically assembled and passed to `Class.forName`.
- Cannot determine whether every `setAccessible`, `privateLookupIn`, or runtime reflection call will succeed.
- Does not replace integration tests on the target JDK.

Therefore, combine `jdeps` with reflection error logs, source/dependency searches, and tests for ORM, JSON, serialization, proxy, or plugin features.

## 13. Workflow for narrowing opened packages

Apply this workflow when a library reports an access error:

1. **Identify the caller:** record the class, module, library version, and stack trace.
2. **Identify the source package:** capture the exact module/package appearing in the error message.
3. **Inspect intent:** does the library need a public API, an internal API, or deep reflection into private members?
4. **Upgrade first:** check whether a newer library version already eliminated internal access.
5. **Select the right mechanism:** use public APIs; if public internal types are needed, evaluate `--add-exports`; if deep reflection is needed, evaluate limited `opens`.
6. **Narrow the target:** prefer a specific named module; use `ALL-UNNAMED` only when the consumer genuinely sits on the classpath and the scope of all unnamed modules is acceptable.
7. **Test:** run tests on the lowest and target release JDKs, including startup tests and tests of reflection-triggering features.
8. **Document the exception:** record the package, consumer module, library, reason, owner, and condition for removing the opening configuration.
9. **Review periodically:** after upgrading libraries, try removing `--add-opens` or qualified `opens` to verify whether it is still needed.

Example temporary configuration for a specific module:

~~~powershell
java --add-opens=java.base/java.lang=com.example.legacyjson -m com.example.app/com.example.app.Main
~~~

Once the framework is upgraded and no longer needs access to that package, remove the option. Do not retain opening configurations merely because they have existed in launch scripts for a long time.

## 14. Production configuration review checklist

- Have the library and class performing reflection been identified?
- Is there a newer library version that does not require accessing JDK internals?
- Are `--add-exports` and `--add-opens` being confused?
- Is the opened package the minimal required package?
- Is the target a specific named module or `ALL-UNNAMED`?
- If using `ALL-UNNAMED`, have all dependencies/plugins on the classpath been assessed?
- Is `open module` or an automatic module causing more packages to be opened than intended?
- Has it been tested on a modern JDK with the exact launcher options?
- Have final field mutation warnings on JDK 26 been checked?
- Is there a plan to remove each package-opening exception after upgrading libraries?

**Key takeaway:** `--add-opens` is a runtime deep reflection permission. Opening to `ALL-UNNAMED` can grant permission to all code on the classpath, including dependencies and plugins loaded later. Prefer public APIs, library upgrades, or qualified `opens`/`--add-opens` to the exact module needed. Do not use `--illegal-access`, which lost its effect in JDK 17; and on JDK 26, do not confuse opening a package with permission to mutate `final` fields.

## Official references

- [JEP 396: Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396)
- [JEP 403: Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
- [Migrating from JDK 8 to Later JDK Releases — JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html)
- [ModuleDescriptor API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/ModuleDescriptor.html)
- [Module API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html)
- [The jdeps Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)
- [Preparing for final Field Mutation Restrictions — JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html)
