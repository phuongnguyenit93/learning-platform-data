# Tracing Module Resolution with --show-module-resolution

## 1. When Does Module Resolution Happen?

When launching an application using the Java Platform Module System (JPMS), Java must determine which modules belong to the application's module graph. This process is called *module resolution*.

Starting from the root modules, the runtime locates modules required directly and transitively via **requires** directives. The runtime also considers observable modules on the module path, additional options such as **--add-modules**, and service relationships between **uses** and **provides** when service binding is performed.

The result is a module graph that the application can read under JPMS rules. This graph determines which modules are present and which dependency relationships are established.

The **--show-module-resolution** option of the Java launcher prints resolution information during application startup. It is a useful diagnostic tool when you need to know:

- Which module was selected as a root module.
- Which modules were loaded because another module declared **requires**.
- Which modules were added due to service binding.
- Where a module was found: in the runtime image or on the module path.
- Why an expected module does not appear in the graph.

This option was introduced with JPMS in Java 9 and remains available in modern JDKs.

## 2. How to Use It

Basic syntax:

~~~bash
java --show-module-resolution --module-path <module-path> --module <module-name>/<main-class>
~~~

Components:

- **java** launches the application.
- **--show-module-resolution** instructs the launcher to print module resolution details during startup.
- **--module-path** specifies the directories or JARs containing application modules.
- **--module** (short form **-m**) specifies the module and main class to run.

Example:

~~~bash
java --show-module-resolution --module-path mods --module com.example.app/com.example.app.Main
~~~

In the command above, **com.example.app** is the module selected to launch and **com.example.app.Main** is the class containing the `main` method. The runtime starts resolution from this root module and then processes its dependencies.

This diagnostic option does not alter module descriptors, does not automatically add dependencies, and does not grant package access. It only displays the resolution result performed by the runtime under the current configuration.

## 3. Reading the Output Lines

A typical output can contain lines of the following forms:

~~~text
root com.example.app file:///.../mods/com.example.app/
com.example.app requires com.example.math file:///.../mods/com.example.math/
com.example.app requires mandated java.base jrt:/java.base
com.example.math requires mandated java.base jrt:/java.base
~~~

This is an illustrative example. Actual paths, line ordering, and displayed modules depend on the JDK, module path, and the application's module graph.

### 3.1. The root line

~~~text
root com.example.app file:///.../mods/com.example.app/
~~~

The **root** line indicates a root module included in the resolution graph. When running with **--module com.example.app/...**, module **com.example.app** is a root module.

An application can have additional root modules specified by options such as **--add-modules**. Therefore, do not assume every graph has only a single root.

### 3.2. The requires line

~~~text
com.example.app requires com.example.math file:///.../mods/com.example.math/
~~~

This line indicates that **com.example.app** declares a dependency on **com.example.math**. The runtime found the math module at the displayed location and added it to the graph.

Dependencies can further pull in other modules. For example, if math declares **requires com.example.common**, the runtime continues resolving common and whatever dependencies common requires.

### 3.3. The requires mandated line

~~~text
com.example.math requires mandated java.base jrt:/java.base
~~~

Every named module has a mandatory dependency on **java.base**, even if the module descriptor does not write this directive explicitly. Therefore, the output typically displays **requires mandated java.base**.

The **mandated** prefix indicates a dependency mandated by the platform. It does not mean the developer manually declared a regular `requires` line in `module-info.java`.

### 3.4. The binds line

When service binding adds a module that provides a service, the output may show a line like:

~~~text
some.consumer.module binds some.provider.module file:///.../mods/some.provider.module/
~~~

The **binds** line indicates that a provider module was added to the graph due to a service relationship. This relates to **uses** declarations in the consuming module and **provides ... with ...** in the providing module.

Not every application has `binds` lines. If the application has no service bindings that pull in additional providers, this section may not appear.

### 3.5. Reading module locations

Some common location prefixes:

| Location | Meaning |
|---|---|
| **jrt:/java.base** | Module belonging to the JDK runtime image. |
| **file:///.../mods/com.example.math/** | Exploded module in a directory on the file system. |
| **file:///.../library.jar** | Module loaded from a JAR on the module path. |

The path helps confirm that the runtime is picking up modules from the intended JDK or application directory. If multiple copies of the same module exist in different locations, check the module path and how the runtime selects the module.

## 4. Complete Example: Observing the Graph of Two Modules

We create a `math` library and an `app` application. `app` requires `math`; both are named modules.

Directory structure:

~~~text
project/
├── src/
│   ├── com.example.math/
│   │   ├── module-info.java
│   │   └── com/example/math/Calculator.java
│   └── com.example.app/
│       ├── module-info.java
│       └── com/example/app/Main.java
~~~

### 4.1. Library module

File **src/com.example.math/module-info.java**:

~~~java
module com.example.math {
    exports com.example.math;
}
~~~

File **src/com.example.math/com/example/math/Calculator.java**:

~~~java
package com.example.math;

public class Calculator {
    public int add(int left, int right) {
        return left + right;
    }
}
~~~

Module `math` exports the package containing the `Calculator` API so the `app` module can use it.

### 4.2. Application module

File **src/com.example.app/module-info.java**:

~~~java
module com.example.app {
    requires com.example.math;
}
~~~

File **src/com.example.app/com/example/app/Main.java**:

~~~java
package com.example.app;

import com.example.math.Calculator;

public class Main {
    public static void main(String[] args) {
        Calculator calculator = new Calculator();
        System.out.println(calculator.add(19, 23));
    }
}
~~~

The **requires com.example.math** directive creates a dependency from `app` to `math`. When `app` is the root module, `math` must be resolved for `app` to run.

### 4.3. Compiling and running with module resolution trace

Run in the **project** directory using JDK 17 or later:

~~~bash
javac --module-source-path src -d mods -m com.example.math,com.example.app
java --show-module-resolution --module-path mods --module com.example.app/com.example.app.Main
~~~

The `javac` command compiles both modules and places the output into the **mods** directory. The `java` command launches `app` while printing the module resolution trace.

The trace output may look similar to:

~~~text
root com.example.app file:///.../mods/com.example.app/
com.example.app requires com.example.math file:///.../mods/com.example.math/
com.example.app requires mandated java.base jrt:/java.base
com.example.math requires mandated java.base jrt:/java.base
~~~

After the diagnostic lines, the program prints the result:

~~~text
42
~~~

The trace lines above only illustrate the core relationships of this example. Full URIs and line ordering may vary across Windows, Linux, macOS, or JDK builds.

## 5. Combining with Other Module Options

**--show-module-resolution** is most useful when observed alongside options that control the module graph.

### 5.1. Adding root modules with --add-modules

~~~bash
java --show-module-resolution --module-path mods --add-modules com.example.tools --module com.example.app/com.example.app.Main
~~~

**--add-modules** instructs the runtime to include the specified module in the root modules or the set of modules to resolve for the launch context. The trace helps confirm whether that module was found and added to the graph.

This option is typically useful when a module is used indirectly via services or when the application needs a module present despite lacking a direct `requires` relationship from the root module.

### 5.2. Limiting observable modules with --limit-modules

**--limit-modules** restricts the set of system modules observable during resolution. If a required dependency is no longer within the observable set, startup can fail.

When using this option, read the error together with the trace to identify which module became unavailable. Do not add limits merely to shorten the graph if the application still relies on the excluded dependencies.

### 5.3. Combining module path and root modules

Example on Windows:

~~~bash
java --show-module-resolution --module-path "mods;plugins" --add-modules com.example.plugin --module com.example.app/com.example.app.Main
~~~

On Windows, the separator for multiple directories on the module path is usually a semicolon. On Linux and macOS, use a colon:

~~~bash
java --show-module-resolution --module-path "mods:plugins" --add-modules com.example.plugin --module com.example.app/com.example.app.Main
~~~

If a module does not appear, confirm that it actually resides on the provided module path, that its module name matches the module descriptor or automatic module name, and that the module belongs to the resolved set.

## 6. Diagnostic Workflow When a Module Is Not Resolved

When an application reports a missing module or fails to start, you can check in the following order:

1. Identify the root module in the launch command. Check the value after **--module** or **-m**.
2. Check the module path. Ensure the directory or JAR containing the required module is included in **--module-path**.
3. Read the **requires** lines to identify direct and transitive dependencies.
4. Check the module name. The name in the `requires` directive must match the actual module name, not a package name or class name.
5. Check **--add-modules** if a module needs to be added to the graph as a root or requested additionally.
6. Check **--limit-modules** if a system dependency is no longer in the observable module set.
7. If the application uses `ServiceLoader`, verify **uses** and **provides** declarations along with the provider module on the module path.

For example, if the trace contains:

~~~text
root com.example.app file:///.../mods/com.example.app/
~~~

but lacks an expected dependency line, inspect `app`'s module descriptor and check whether that module is actually required or added via a launch option.

If the trace shows that the module was resolved yet the program still reports an inaccessible package, the issue may lie in access boundaries. In that case, check **exports**, qualified exports, or **opens** depending on reflection needs. **--show-module-resolution** does not replace these directives and does not grant package access on its own.

## 7. Distinguishing from Other Diagnostic Tools

| Tool | Purpose |
|---|---|
| **--show-module-resolution** | Displays root modules, dependencies, and service binding information during startup. |
| **--module-path** | Specifies where the runtime looks for application modules. |
| **--add-modules** | Adds modules to resolve beyond the default root module set. |
| **--limit-modules** | Restricts the set of observable system modules. |
| **--validate-modules** | Checks module path consistency using the Java launcher's validation feature. |
| **jdeps** | Analyzes class or JAR dependencies to assist with migration and module design. |

The tools above complement each other. The trace shows what the runtime is resolving at startup; **jdeps** is useful when you need to survey static dependencies before designing module descriptors.

## 8. Notes for Production and Real-World Environments

- Use **--show-module-resolution** when investigating startup failures, verifying dependencies, or confirming module path configurations.
- The trace can contain many lines if the application has a large graph or many service modules. Focus on `root`, `requires`, and `binds` relevant to the module under investigation.
- The displayed module location is an important clue for detecting the wrong JDK, wrong `mods` directory, or wrong JAR version being loaded.
- Trace content and ordering may vary by JDK and configuration. Treat it as diagnostic output for operators, and do not depend on fixed output strings in application logic.
- This option does not make the application run faster, fix invalid dependencies, or change access permissions.
- When collecting logs, you can redirect the error stream to save the trace separately, for example:

~~~bash
java --show-module-resolution --module-path mods --module com.example.app/com.example.app.Main 2> resolution.log
~~~

The trace is separated from standard application output in typical runs. When running through an IDE or deployment system, where it appears may depend on how that tool captures stdout and stderr.

## 9. Conclusion

**--show-module-resolution** lets you observe the module graph Java builds when launching a modular application. By reading **root**, **requires**, **requires mandated**, and **binds** lines, you can identify root modules, resolved dependencies, system modules, and providers added via service binding.

When debugging, use the trace alongside the module path and module graph control options to pinpoint the exact cause. If a module has been resolved but an API remains inaccessible, inspect **exports** and **opens** boundaries separately. This tool provides evidence of the resolution process, making JPMS configuration and operation clearer.