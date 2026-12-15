# Limitations of --add-reads and the Meaning of ALL-UNNAMED

In the Java Platform Module System (JPMS), a module is only permitted to reference public types of another module when it **reads** that module and the package containing the type is **exported** to the calling module. These two conditions are independent: readability answers the question “can this module depend on that module?”, while exports determine “which packages are allowed to be used from outside?”.

The **--add-reads** option adds a read edge to the module graph when compiling or running a program. It is useful when integrating legacy libraries, testing, or handling a special module boundary without yet being able to modify the module descriptor. This option does not modify the **module-info.java** file, does not automatically export packages, and does not grant reflection permissions.

**ALL-UNNAMED** is a special target name that can be used with **--add-reads**. It represents all unnamed modules, typically code loaded from the classpath. Because this scope can be much broader than a single specific library, you need to understand clearly what permissions are being granted before putting the configuration into production.

The examples in this article use Java 17+ syntax and have been verified on JDK 24.

## 1. What is readability in the module graph?

A named module can declare dependencies directly in **module-info.java**:

~~~java
module com.example.application {
    requires com.example.service;
}
~~~

The **requires** directive creates a read relationship from **com.example.application** to **com.example.service**. Code in application can reference public types belonging to packages that service exports to application.

If the module descriptor lacks **requires**, the application module does not implicitly read every named module just because that module is present on the module path. Placing a JAR on the module path also does not automatically create read relationships among all modules.

You can visualize the conditions for accessing a public API as follows:

1. The calling module must read the module containing the API.
2. The package containing the API must be exported by the source module to the calling module.
3. The types and members used must satisfy standard Java access rules.

**--add-reads** only addresses the first condition. It does not replace the export condition and does not change the **public**, **protected**, **package-private**, or **private** modifiers of classes/members.

## 2. Syntax of --add-reads

Syntax on the Java launcher:

~~~text
--add-reads <source-module>=<target-module>(,<target-module>)*
~~~

Example:

~~~bash
java --add-reads=com.example.application=com.example.service -m com.example.application/com.example.application.Main
~~~

Meaning:

- **source-module** is the named module being granted read access.
- **target-module** is the named module that the source module needs to read.
- Multiple target modules can be specified separated by commas.
- The relationship is added in one direction: application reading service does not mean service automatically reads application.

The option also exists on **javac** so the compiler accepts the additional read relationship during compilation:

~~~bash
javac --add-reads com.example.application=com.example.service ...
~~~

If the program is compiled using an additional read edge, runtime also needs the corresponding configuration. **javac --add-reads** does not write a new directive into **module-info.class** and does not automatically carry that configuration over to the **java** command.

When a stable dependency is needed as part of the application design, declare **requires** in the module descriptor. **--add-reads** is better suited for build/test configurations, migration, or clearly scoped integration.

## 3. First limitation: only adds readability, does not export packages

Suppose module **com.example.library** has the descriptor:

~~~java
module com.example.library {
    // Package com.example.library.internal is not exported.
}
~~~

The application module adds:

~~~bash
--add-reads=com.example.application=com.example.library
~~~

Application can read the library module in the module graph, yet still cannot import types located in package **com.example.library.internal** because this package has not been exported.

If you need to access the public API of a restrictedly exported package, check the **exports** directive. If the package is not exported and there is a valid reason to allow access, the appropriate option is **--add-exports**. If a framework needs deep reflection into non-public members, the relevant mechanism is **opens** or **--add-opens**.

| Need | Related directive/option |
|---|---|
| Module A needs to read module B | **requires** or **--add-reads** |
| Module A needs to use public types in an exported package of B | **exports** |
| Grant permission to use public types of an unexported package to a module | **--add-exports** |
| Grant permission for deep reflection into a package | **opens** or **--add-opens** |

Do not use **--add-reads** to fix an unexported package error. Likewise, do not use **--add-exports** to resolve a missing module read error. Identify exactly which condition is missing from the compiler/runtime message.

## 4. Second limitation: the target module must be resolved

A named module may sit on the module path without necessarily being included in the process's module graph. If **--add-reads** references an unresolved module, runtime may warn about an unknown module and the needed classes will not be loaded.

For example, if application needs to read **com.example.provider**, you can explicitly resolve that module using:

~~~bash
--add-modules com.example.provider
~~~

Combined:

~~~bash
java --module-path mods --add-modules com.example.provider --add-reads=com.example.application=com.example.provider -m com.example.application/com.example.application.Main
~~~

**--add-modules** and **--add-reads** serve two distinct roles:

- **--add-modules** requests resolving the specified module into the module graph.
- **--add-reads** adds a read edge from the source module to the target module.

You do not always need to add **--add-modules**. If the target module has already been resolved through another dependency or is a root module of the application, it is already in the graph. When a module is merely on the module path and has not been resolved, inspect with **--show-module-resolution** and add **--add-modules** if needed.

For a named target module, use its exact actual module name. The JAR artifact name, Maven file name, or directory name does not necessarily match the module name. You can inspect the module descriptor with:

~~~bash
jar --describe-module --file path/to/library.jar
~~~

## 5. What does ALL-UNNAMED represent?

In JPMS, code on the classpath belongs to the unnamed module. Each class loader can have a corresponding unnamed module; classes not belonging to a named module are organized in an unnamed module rather than a named module with a name in **module-info.java**.

**ALL-UNNAMED** is a special target of module command-line options. In:

~~~bash
--add-reads=com.example.application=ALL-UNNAMED
~~~

the named module **com.example.application** is granted readability to all unnamed modules. This generally allows code in the named module to reference public types of libraries placed on the classpath, provided those types can be found and the remaining access rules are satisfied.

Points to remember:

- **ALL-UNNAMED is not the name of a named module.** Do not declare **requires ALL-UNNAMED** in **module-info.java**.
- It is a special target for command-line options, not module declaration syntax.
- Read access is granted from the source module to every unnamed module; it does not automatically create the reverse relationship.
- The scope covers all unnamed modules, not just a specific JAR or a single classpath directory.
- It does not add JARs to the classpath or module path. Paths must still be configured so the class loader can find the library.
- It does not export packages of another named module and does not open packages for deep reflection.

Because of its broad scope, **ALL-UNNAMED** is typically useful when a named module needs to integrate with multiple legacy libraries still running on the classpath. If you only need to read a specific named module, use the exact module name instead of broadening to all unnamed modules.

## 6. Example 1: adding a read edge to a named module

This example has two named modules. The provider module exports a public API; the application module does not declare **requires** in its descriptor. The read edge is added using compiler and runtime options.

Structure:

~~~text
project/
  provider-src/
    com.example.provider/
      module-info.java
      com/example/provider/api/Greeting.java
  app-src/
    com.example.app/
      module-info.java
      com/example/app/Main.java
  mods/
~~~

**File provider-src/com.example.provider/module-info.java:**

~~~java
module com.example.provider {
    exports com.example.provider.api;
}
~~~

**File provider-src/com.example.provider/com/example/provider/api/Greeting.java:**

~~~java
package com.example.provider.api;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "named-module";
    }
}
~~~

**File app-src/com.example.app/module-info.java:**

~~~java
module com.example.app {
}
~~~

**File app-src/com.example.app/com/example/app/Main.java:**

~~~java
package com.example.app;

import com.example.provider.api.Greeting;

public class Main {
    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
~~~

Create the output directory for provider and compile this module:

~~~bash
mkdir -p mods/com.example.provider
javac --release 17 -d mods/com.example.provider provider-src/com.example.provider/module-info.java provider-src/com.example.provider/com/example/provider/api/Greeting.java
~~~

Compile application with the read edge and request resolving provider:

~~~bash
javac --release 17 --module-path mods --add-modules com.example.provider --add-reads com.example.app=com.example.provider --module-source-path app-src -d mods -m com.example.app
~~~

Run application with the same read relationship:

~~~bash
java --module-path mods --add-modules com.example.provider --add-reads=com.example.app=com.example.provider -m com.example.app/com.example.app.Main
~~~

Output:

~~~text
named-module
~~~

In the example, package **com.example.provider.api** is exported so application can use its public types once granted readability. If **--add-reads** is omitted, application has no read relationship to provider even though provider is already on the module path. If **--add-modules** is omitted in a situation where provider is not yet resolved, runtime may fail to recognize the target module and fail to load the class.

## 7. Example 2: reading a classpath library using ALL-UNNAMED

The next example uses a legacy library placed on the classpath. The application module does not declare **requires** for the library because the library is not a named module.

Structure:

~~~text
project/
  legacy-src/
    legacy/util/LegacyFormatter.java
  legacy-classes/
  app-src/
    com.example.app/
      module-info.java
      com/example/app/Main.java
  mods/
~~~

**File legacy-src/legacy/util/LegacyFormatter.java:**

~~~java
package legacy.util;

public final class LegacyFormatter {
    private LegacyFormatter() {
    }

    public static String message() {
        return "unnamed-module";
    }
}
~~~

Compile the legacy library into the classpath output:

~~~bash
mkdir -p legacy-classes
javac --release 17 -d legacy-classes legacy-src/legacy/util/LegacyFormatter.java
~~~

**File app-src/com.example.app/module-info.java:**

~~~java
module com.example.app {
}
~~~

**File app-src/com.example.app/com/example/app/Main.java:**

~~~java
package com.example.app;

import legacy.util.LegacyFormatter;

public class Main {
    public static void main(String[] args) {
        System.out.println(LegacyFormatter.message());
    }
}
~~~

Compile the application module with the classpath and a read edge to all unnamed modules:

~~~bash
javac --release 17 --class-path legacy-classes --add-reads com.example.app=ALL-UNNAMED --module-source-path app-src -d mods -m com.example.app
~~~

Run with the same classpath and read edge:

~~~bash
java --module-path mods --class-path legacy-classes --add-reads=com.example.app=ALL-UNNAMED -m com.example.app/com.example.app.Main
~~~

Output:

~~~text
unnamed-module
~~~

Here, **LegacyFormatter** belongs to the unnamed module because it is loaded from the classpath. **ALL-UNNAMED** allows the named application module to read that unnamed module. It is neither necessary nor possible to write **requires ALL-UNNAMED** in the descriptor.

This example shows how to remain compatible with legacy libraries while keeping the application module as a named module. However, read access is granted to all unnamed modules, so if the classpath contains many unrelated libraries, they also fall within that readability scope.

## 8. Distinguishing requires, --add-reads, and ALL-UNNAMED

| Mechanism | Where Declared | Target | Nature |
|---|---|---|---|
| **requires module.name;** | module-info.java | A named module | Dependency recorded in the module descriptor |
| **--add-reads=source=target** | javac/java command line | Resolved named module | Adds a read edge for the configured compilation or execution |
| **--add-reads=source=ALL-UNNAMED** | javac/java command line | All unnamed modules | Extends readability to code on the classpath |
| **--add-modules module.name** | java/javac command line | Named module | Requests resolving the module into the graph; does not itself grant a read edge |

Prefer **requires** when a dependency is a stable part of the architecture. The **--add-reads** option fits when adding temporary or environment-specific readability. **ALL-UNNAMED** should only be used when truly integrating with code without a module name.

Command-line configurations can be overlooked in an environment. For instance, an IDE might pass the option when running the app while a test runner or production container does not. Therefore, manage these options in controlled build profiles or deployment configurations, and verify the actual JVM command line.

## 9. Diagnosing errors related to --add-reads

When encountering a module access error, first classify the error by which condition is missing.

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Compiler reports module does not read another module | Missing read edge | Add **requires** or appropriate **--add-reads** |
| Runtime warns Unknown module when using **--add-reads** | Target named module is not resolved or module name is wrong | Check the module name and add **--add-modules** if needed |
| Compiler reports package is not exported | Readability exists but package is not exported | Check **exports** or **--add-exports** |
| Reflection throws **InaccessibleObjectException** | Package is not open for deep reflection | Check **opens** or **--add-opens** |
| Class not found after adding **ALL-UNNAMED** | Library is not on the classpath or path is wrong | Check **--class-path** and package/class structure |
| App runs in IDE but fails in production | Production JVM lacks options used during testing | Inspect the actual command line of the production process |
| Other module still cannot read application | Read edge is only added in one direction | Grant a separate read edge if the architecture genuinely requires the reverse direction |

Diagnostic helper tools:

~~~bash
java --show-module-resolution --module-path mods -m com.example.app/com.example.app.Main
java --list-modules
jar --describe-module --file path/to/library.jar
~~~

**--show-module-resolution** lets you inspect module resolution at startup. **--list-modules** lists modules observable from the runtime. **jar --describe-module** helps verify the module name, exported packages, and descriptor of a JAR.

If the error occurs at compile time, inspect the **javac** message to determine whether the compiler lacks readability or lacks an export. If the error occurs at runtime, check whether the option is being passed to the right JVM process.

## 10. Limitations and security notes

- **Read edges are directional:** granting A permission to read B does not automatically grant B permission to read A.
- **Not reflection permission:** readability does not open private fields, constructors, or methods.
- **Does not replace exports:** a module that reads a target still needs the package to be exported to use public types via normal Java code.
- **Does not auto-resolve the target:** the target module must be present in the module graph; use **--add-modules** if it is not yet resolved.
- **ALL-UNNAMED has broad scope:** every unnamed module can fall within scope, not just the intended dependency.
- **Does not modify module descriptors:** command-line options do not alter **module-info.java** or packaged artifacts.
- **Compile and runtime are two separate configurations:** if the compiler needs the read edge, pass the option to **javac**; if the application needs the edge at runtime, pass the option to **java**.
- **Do not use a JAR file name in place of a module name:** a named target module must use the declared or module-rule-derived module name.
- **Do not leave migration options in production indefinitely:** document the reason, scope, applicable environments, and a plan to transition to stable dependencies/module descriptors where appropriate.

## 11. Checklist before adding --add-reads

- [ ] Identified the actual source module and target module.
- [ ] Confirmed the error is missing readability, not missing export or opens.
- [ ] Target named module is resolved; configured **--add-modules** if necessary.
- [ ] If the target is classpath code, understood that **ALL-UNNAMED** covers all unnamed modules.
- [ ] Considered **requires** in the module descriptor for stable dependencies.
- [ ] Added the option for both compiler and runtime if both need the read edge.
- [ ] Verified the actual module graph and classpath/module path.
- [ ] Not using **ALL-UNNAMED** merely to avoid identifying a specific named dependency.
- [ ] Configuration is scoped to the proper build/test/deployment profile.
- [ ] Tested on the exact target JDK and deployment environment.

## 12. References

- [Java SE 25 — java launcher options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [Java SE 25 — javac compiler options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html)
- [Java Language Specification — Module Declarations, §7.7](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html#jls-7.7)
- [JEP 261 — Module System](https://openjdk.org/jeps/261)
- [Java Platform Module System — Module resolution and readability](https://openjdk.org/projects/jigsaw/spec/sotms/)