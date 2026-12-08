# Running Java Module Applications and Distinguishing Modulepath from Classpath in Apache Ant

Since Java 9, the Java Platform Module System (JPMS) has allowed applications to be split into named modules, declare dependencies, and control which packages are exposed to other modules. When building or running an application under this model, Java distinguishes two library search regions: **classpath** and **modulepath**.

Apache Ant supports both. You can declare separate paths for traditional libraries and modular libraries, and use them when compiling with the `javac` task and when running the application with the `java` task. Choosing the right path type ensures Java resolves dependencies according to the application's model.

## 1. What Is a Java Module?

Before Java 9, Java applications typically organized source code into packages and placed libraries onto the classpath. The classpath gathers the class directories and JAR files that the JVM or compiler needs to locate.

JPMS adds a higher level of organization: the **module**. A module has an identifying name and can declare:

- Which modules it needs via `requires`.
- Which packages are usable by other modules via `exports`.
- Which packages are open for reflective access via `opens`.
- Which services it provides or consumes via `provides` and `uses`.

A module typically has a `module-info.java` file at the root of the module's source tree. Example:

~~~java
module com.example.greeter {
    requires java.logging;
    exports com.example.greeter.api;
}
~~~

In this example, the module name is `com.example.greeter`, it depends on the platform module `java.logging`, and it exposes the `com.example.greeter.api` package to other modules. Packages that are not exported remain internal to the module.

After compilation, `module-info.java` becomes `module-info.class` in the output. The JVM uses this module descriptor to build the module graph and enforce relationships between modules.

### 1.1. Structure of a Simple Module

~~~text
src/
└── com.example.app/
    ├── module-info.java
    └── com/
        └── example/
            └── app/
                └── Main.java
~~~

File `src/com.example.app/module-info.java`:

~~~java
module com.example.app {
    requires java.logging;
}
~~~

File `src/com.example.app/com/example/app/Main.java`:

~~~java
package com.example.app;

import java.util.logging.Logger;

public class Main {
    public static void main(String[] args) {
        Logger logger = Logger.getLogger(Main.class.getName());
        logger.info("Application started");
    }
}
~~~

The module name is `com.example.app`, and the package name of the `Main` class is also `com.example.app`. These two names can be identical, but module names and package names are two separate concepts.

## 2. Distinguishing Classpath and Modulepath

Both classpath and modulepath help Java find compiled code and dependency libraries. The difference lies in how Java interprets the libraries it finds.

| Criterion | Classpath | Modulepath |
|---|---|---|
| Model | Traditional class/package model | JPMS module model |
| Common inputs | Class directories, traditional JARs | Modular JARs, exploded compiled module directories, automatic modules |
| Identification | Does not require a module name | Named module |
| Dependencies | Class loader locates classes along the classpath | Module graph resolved from module descriptors and required modules |
| Package access | Based on class visibility and Java access rules | Governed not only by Java rules but also by `exports`, `opens`, and module readability |
| Java option | `--class-path` or `-cp` | `--module-path` or `-p` |

### 2.1. Classpath and the Unnamed Module

When classes or JARs are placed on the classpath, Java treats them as belonging to the **unnamed module** of the corresponding class loader. These libraries do not need `module-info.java` to be loaded in the traditional way.

Example Java command:

~~~bash
java -cp "build/classes:lib/core.jar:lib/logging.jar" com.example.app.Main
~~~

On Windows, the classpath separator is typically a semicolon:

~~~powershell
java -cp "build\classes;lib\core.jar;lib\logging.jar" com.example.app.Main
~~~

Classpath entries are separated according to operating-system conventions. For applications that have not migrated to JPMS, this remains the standard way to run.

### 2.2. Modulepath and Named Modules

When a modular JAR or module directory is placed on the modulepath, Java reads the module descriptor to determine the module name and its dependencies.

Example Java command:

~~~bash
java --module-path "build/modules:lib" --module com.example.app/com.example.app.Main
~~~

Short form:

~~~bash
java -p "build/modules:lib" -m com.example.app/com.example.app.Main
~~~

Here:

- `--module-path` or `-p` specifies where to locate modules.
- `--module` or `-m` specifies the module to launch.
- `com.example.app` is the module name.
- `com.example.app.Main` is the class containing the `main` method.

With named modules, Java resolves modules declared via `requires`. A package can only be used normally by another module when that package is exported and the consuming module has an appropriate read relationship.

### 2.3. A JAR Can Be Placed on Either Path Type

Pay attention to how Java interprets a JAR depending on where you place it:

- A modular JAR containing `module-info.class` on the modulepath is treated as a named module.
- A traditional JAR without a module descriptor on the modulepath is typically treated as an **automatic module**.
- A JAR with a module descriptor placed on the classpath is treated as a traditional JAR in the unnamed module; its module descriptor is not used to construct the module graph.

Automatic modules allow legacy libraries to participate in the module graph in many cases, though the automatic module name may be derived from the JAR filename if the manifest does not declare `Automatic-Module-Name`. For long-term applications, use a stable module name or a library version that already provides a module descriptor.

### 2.4. Modulepath Cannot Be Mechanically Replaced by Classpath

A named module does not automatically read every class on the classpath. Therefore, if `module-info.java` declares:

~~~java
module com.example.app {
    requires com.example.util;
}
~~~

then Java must find module `com.example.util` on the modulepath or in other valid module sources. Simply adding `com.example.util.jar` to the classpath does not satisfy `requires com.example.util`.

If a legacy library is not yet a modular JAR, you can place that JAR on the modulepath as an automatic module when the library is compatible. Do not assume every classpath library can be used directly by a named module.

## 3. Declaring Modulepath and Classpath in Apache Ant

In Ant, both path types are typically described with the `path` task/type. Using separate paths keeps the build file readable and avoids mixing dependencies from the two models.

### 3.1. Declaring the Classpath

Example for a traditional application:

~~~xml
<path id="compile.classpath">
    <pathelement location="build/classes"/>
    <pathelement location="lib/core.jar"/>
    <pathelement location="lib/logging.jar"/>
</path>
~~~

This path can be reused in the `javac` task:

~~~xml
<javac
    srcdir="src"
    destdir="build/classes"
    includeantruntime="false">
    <classpath refid="compile.classpath"/>
</javac>
~~~

And when running the main class with the `java` task:

~~~xml
<java
    classname="com.example.legacy.Main"
    fork="true"
    failonerror="true">
    <classpath refid="runtime.classpath"/>
</java>
~~~

In real builds, `compile.classpath` and `runtime.classpath` may differ. For instance, a compile-only library does not necessarily need to be packaged on the runtime classpath.

### 3.2. Declaring the Modulepath

For a JPMS application, create a separate path:

~~~xml
<path id="compile.modulepath">
    <pathelement location="build/modules"/>
    <pathelement location="lib/modules"/>
</path>
~~~

`build/modules` can contain compiled modules as directories; `lib/modules` can contain modular JARs or automatic modules.

Using `modulepath` in the `javac` task:

~~~xml
<javac
    srcdir="src/com.example.app"
    destdir="build/modules/com.example.app"
    includeantruntime="false"
    release="17">
    <modulepath refid="compile.modulepath"/>
</javac>
~~~

When compiling a named module, `module-info.java` must be inside the source tree processed by `javac`. The module descriptor declares dependencies, while the modulepath supplies the modules the compiler needs to find.

### 3.3. Modulepath When Running the Application

Ant's `java` task can run a module using the `module` attribute and supply the modulepath using the nested `modulepath` element:

~~~xml
<java
    module="com.example.app/com.example.app.Main"
    fork="true"
    failonerror="true">
    <modulepath refid="runtime.modulepath"/>
</java>
~~~

This syntax corresponds conceptually to the Java command:

~~~bash
java --module-path <module-path> --module com.example.app/com.example.app.Main
~~~

`module` specifies the module and main class to run. `modulepath` specifies where the JVM looks for modules. When launching a named module, use `modulepath` instead of `classpath` for the modular application.

`fork="true"` instructs Ant to run a child JVM. This is appropriate when passing launcher options and running the application via Java's module mechanism. `failonerror="true"` makes Ant fail the build if the program returns a non-zero exit code.

## 4. Example Two-Module Project

To see how `modulepath` works, let us build an application consisting of:

- `com.example.util`: a module providing a utility class.
- `com.example.app`: an application module using that utility.

Project structure:

~~~text
inventory-app/
├── build.xml
├── src/
│   ├── com.example.util/
│   │   ├── module-info.java
│   │   └── com/example/util/Greeting.java
│   └── com.example.app/
│       ├── module-info.java
│       └── com/example/app/Main.java
└── build/
    └── modules/
~~~

### 4.1. Creating the Library Module

File `src/com.example.util/module-info.java`:

~~~java
module com.example.util {
    exports com.example.util;
}
~~~

File `src/com.example.util/com/example/util/Greeting.java`:

~~~java
package com.example.util;

public class Greeting {
    public static String message() {
        return "Hello from a named module";
    }
}
~~~

This module exports the `com.example.util` package, allowing other modules to use the public `Greeting` class in that package.

### 4.2. Creating the Application Module

File `src/com.example.app/module-info.java`:

~~~java
module com.example.app {
    requires com.example.util;
}
~~~

File `src/com.example.app/com/example/app/Main.java`:

~~~java
package com.example.app;

import com.example.util.Greeting;

public class Main {
    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
~~~

Declaring `requires com.example.util` establishes a dependency between the application and the library module. Without this declaration, the application module cannot use the library module under normal JPMS rules.

### 4.3. Complete Ant Build File

File `build.xml`:

~~~xml
<project name="inventory-app" default="run" basedir=".">

    <property name="src.dir" location="src"/>
    <property name="build.dir" location="build"/>
    <property name="modules.dir" location="${build.dir}/modules"/>

    <!-- Parent directory containing compiled modules. -->
    <path id="compile.modulepath">
        <pathelement location="${modules.dir}"/>
    </path>

    <path id="runtime.modulepath">
        <pathelement location="${modules.dir}"/>
    </path>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

    <target name="prepare">
        <mkdir dir="${modules.dir}/com.example.util"/>
        <mkdir dir="${modules.dir}/com.example.app"/>
    </target>

    <target name="compile-util" depends="prepare">
        <javac
            srcdir="${src.dir}/com.example.util"
            destdir="${modules.dir}/com.example.util"
            release="17"
            encoding="UTF-8"
            includeantruntime="false"/>
    </target>

    <target name="compile-app" depends="compile-util">
        <javac
            srcdir="${src.dir}/com.example.app"
            destdir="${modules.dir}/com.example.app"
            release="17"
            encoding="UTF-8"
            includeantruntime="false">
            <modulepath refid="compile.modulepath"/>
        </javac>
    </target>

    <target name="run" depends="compile-app">
        <java
            module="com.example.app/com.example.app.Main"
            fork="true"
            failonerror="true">
            <modulepath refid="runtime.modulepath"/>
        </java>
    </target>

</project>
~~~

In this example, the two modules are compiled into two subdirectories of `build/modules`. When compiling `com.example.app`, the modulepath points to the parent directory `build/modules`, where the compiled `com.example.util` module resides.

At runtime, the JVM also locates modules from the same parent directory. Ant launches the `com.example.app` module and specifies `com.example.app.Main` as the entry point.

### 4.4. Running the Build

In the directory containing `build.xml`, run:

~~~bash
ant
~~~

Because the default target is `run`, Ant executes the sequence:

~~~text
prepare
   |
   v
compile-util
   |
   v
compile-app
   |
   v
run
~~~

Each step can also be invoked individually:

~~~bash
ant clean
ant compile-util
ant compile-app
ant run
~~~

If you need to pass arguments to the program, use nested `arg` inside the `java` task:

~~~xml
<java
    module="com.example.app/com.example.app.Main"
    fork="true"
    failonerror="true">
    <modulepath refid="runtime.modulepath"/>
    <arg value="staging"/>
    <arg value="verbose"/>
</java>
~~~

In Java code, these values appear in the `args` array of the `main` method.

## 5. Packaging Modules into Modular JARs

Compiled modules in directory form can run directly from the modulepath. When distributing an application, you typically package each module into a JAR.

If the output already contains `module-info.class` at the root of the module directory, the `jar` task can package it:

~~~xml
<property name="dist.dir" location="dist/modules"/>

<target name="package-modules" depends="compile-app">
    <mkdir dir="${dist.dir}"/>

    <jar
        destfile="${dist.dir}/com.example.util.jar"
        basedir="${modules.dir}/com.example.util"/>

    <jar
        destfile="${dist.dir}/com.example.app.jar"
        basedir="${modules.dir}/com.example.app"/>
</target>
~~~

The generated JARs remain modular JARs because they contain the `module-info.class` module descriptor.

Create a runtime modulepath for the JARs:

~~~xml
<path id="packaged.modulepath">
    <pathelement location="${dist.dir}/com.example.util.jar"/>
    <pathelement location="${dist.dir}/com.example.app.jar"/>
</path>
~~~

Run the application from the JARs:

~~~xml
<target name="run-packaged" depends="package-modules">
    <java
        module="com.example.app/com.example.app.Main"
        fork="true"
        failonerror="true">
        <modulepath refid="packaged.modulepath"/>
    </java>
</target>
~~~

When running from modular JARs, the JVM reads the module descriptor in each JAR to resolve the module graph. The order of entries in the modulepath does not replace `requires` declarations; dependencies must be described in the module descriptor.

## 6. Running Traditional Applications with Classpath in Ant

Not every application needs to adopt JPMS. If a project does not yet have `module-info.java` and libraries are managed via the classpath, use the `classname` attribute of the `java` task along with nested `classpath`.

Example:

~~~xml
<path id="legacy.runtime.classpath">
    <pathelement location="build/classes"/>
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</path>

<target name="run-legacy">
    <java
        classname="com.example.legacy.Main"
        fork="true"
        failonerror="true">
        <classpath refid="legacy.runtime.classpath"/>
    </java>
</target>
~~~

This is the standard way to run traditional applications. Ant invokes the main class by its fully qualified name and places the directories/JARs onto the classpath.

Conceptually equivalent Java command:

~~~bash
java -cp "build/classes:lib/*" com.example.legacy.Main
~~~

On Windows, replace the colon with a semicolon in the classpath.

### 6.1. Comparing `java` Task Declarations

| Purpose | Classpath Application | Modular Application |
|---|---|---|
| Entry point | `classname="com.example.Main"` | `module="com.example.app/com.example.app.Main"` |
| Library path | `<classpath refid="..."/>` | `<modulepath refid="..."/>` |
| Launch mechanism | Classes in the unnamed module | Named modules and module graph |
| Source code | Typically no `module-info.java` | Has `module-info.java` for named modules |

The two approaches should not be mixed haphazardly. If the application is designed as named modules, declare module dependencies and run with the modulepath. If the application still follows the traditional model, using `classpath` and `classname` is appropriate.

## 7. Using Legacy Libraries with Java Modules

A common scenario is an application that already has `module-info.java` but still needs a legacy JAR library without a module descriptor.

### 7.1. Automatic Modules

Java can place a traditional JAR onto the modulepath as an automatic module. The module name can be taken from the `Automatic-Module-Name` attribute in the manifest or derived from the JAR filename according to Java's rules.

For example, a library with the manifest:

~~~text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.legacy.logging
~~~

The application module can declare:

~~~java
module com.example.app {
    requires com.example.legacy.logging;
}
~~~

Then add the JAR to Ant's modulepath:

~~~xml
<path id="runtime.modulepath">
    <pathelement location="lib/legacy-logging.jar"/>
    <pathelement location="build/modules"/>
</path>
~~~

Verify the library's actual module name before writing `requires`. If the name is derived from the filename, renaming the JAR can change the inferred module name.

### 7.2. Why Not Simply Add the JAR to the Classpath?

A named module does not automatically read the unnamed module. Therefore, adding a legacy JAR to the classpath does not necessarily make its classes usable from source code in a named module.

Placing a compatible JAR onto the modulepath so Java treats it as an automatic module is a common migration option. However, automatic modules have broader encapsulation and readability behavior than regular named modules. For large systems, carefully verify compatibility and plan to adopt explicitly modularized libraries.

### 7.3. Cases Requiring Advanced Module Options

Java provides several launcher/compiler options to handle special cases, such as:

- `--add-modules`: adds modules to the root module set to be resolved.
- `--add-reads`: adds a read edge between modules.
- `--add-exports`: permits access to a package not exported by default.
- `--add-opens`: opens a package for deep reflective access.
- `--patch-module`: augments or overrides contents within a module.

In Ant, additional launcher options can be passed via nested `jvmarg` when using the `java` task with `fork="true"`:

~~~xml
<java
    module="com.example.app/com.example.app.Main"
    fork="true"
    failonerror="true">
    <modulepath refid="runtime.modulepath"/>
    <jvmarg value="--add-opens"/>
    <jvmarg value="com.example.app/com.example.app.internal=ALL-UNNAMED"/>
</java>
~~~

Use these options only when there is a specific compatibility requirement. They alter module access boundaries and should not be added merely to mask an improperly declared dependency.

## 8. Passing JVM Arguments and Application Arguments

When running an application with the `java` task, distinguish parameters meant for the JVM from parameters meant for the `main` method.

### 8.1. JVM Arguments with `jvmarg`

`jvmarg` passes options to the forked JVM process:

~~~xml
<java
    module="com.example.app/com.example.app.Main"
    fork="true"
    failonerror="true">
    <modulepath refid="runtime.modulepath"/>
    <jvmarg value="-Xmx512m"/>
    <jvmarg value="-Dapp.environment=staging"/>
</java>
~~~

Where:

- `-Xmx512m` limits the JVM's maximum heap.
- `-Dapp.environment=staging` sets a system property in the child JVM.

If you need to enable module-resolution logging at runtime, you can use a launcher option such as `--show-module-resolution`:

~~~xml
<jvmarg value="--show-module-resolution"/>
~~~

### 8.2. Application Arguments with `arg`

`arg` passes parameters to `main(String[] args)`:

~~~xml
<java
    module="com.example.app/com.example.app.Main"
    fork="true"
    failonerror="true">
    <modulepath refid="runtime.modulepath"/>
    <arg value="staging"/>
    <arg value="--verbose"/>
</java>
~~~

Java code receives:

~~~java
public static void main(String[] args) {
    for (String arg : args) {
        System.out.println(arg);
    }
}
~~~

Do not use `arg` for JVM options. Options like `-Xmx`, `-D...`, or `--add-opens` must be passed before the JVM starts, so use `jvmarg`.

## 9. Ant and JDK Versions

JPMS started in Java 9. To compile and run modules, you need a JDK that supports the module system and an Ant version whose corresponding tasks support `modulepath`/`module` attributes.

Some points when setting up the environment:

- Use JDK 9 or later to compile and run modular applications.
- Use a recent enough Ant version so `javac` and `java` tasks support `modulepath` and module launching.
- If using the `release` attribute of `javac`, ensure your Ant version supports this attribute.
- Check `JAVA_HOME` and the JDK version Ant is actually using.
- Avoid using different JDKs between compile and run if the project relies on version-specific features or APIs.

You can check tool versions with:

~~~bash
ant -version
java -version
javac -version
~~~

If Ant runs with a different JDK than the one you think is installed, check environment variables and Ant's startup configuration. Having a newer JDK on `PATH` does not guarantee the Ant process is using that exact JDK.

## 10. Common Errors When Running Modules with Ant

### 10.1. Module Not Found

A module-not-found message usually means the modulepath does not point to where the required module resides, the module name is wrong, or the module has not been compiled/packaged yet.

Check:

- Whether the dependency module has been compiled.
- Whether the parent directory containing the modules is on the modulepath.
- Whether the name in `requires` matches the actual module name.
- Whether the JAR contains `module-info.class` or is recognized as an automatic module.

### 10.2. Package Is Not Visible

A package-not-visible error is usually related to the module descriptor. Check whether the module containing the package has exported that package:

~~~java
module com.example.util {
    exports com.example.util.api;
}
~~~

If the application module needs the `com.example.util.api` package, that package must be exported. A public class in an unexported package does not automatically become public API for other modules.

### 10.3. Module Does Not Read Another Module

If the application module uses another module, it needs to declare `requires`:

~~~java
module com.example.app {
    requires com.example.util;
}
~~~

At the same time, the required module must be present on the modulepath. Declaring `requires` without supplying the corresponding module still causes compilation or launch to fail.

### 10.4. Main Class Not Found

When using Ant's `module` attribute, specify both the module name and the main class name accurately:

~~~xml
<java
    module="com.example.app/com.example.app.Main"
    fork="true">
    <modulepath refid="runtime.modulepath"/>
</java>
~~~

The module name is the name in the module descriptor. The main class is the fully qualified name including package and class. These two names do not have to be the same.

### 10.5. Placing a Modular JAR on the Classpath

If a modular JAR is placed on the classpath, Java treats it as a traditional JAR in the unnamed module. Its module descriptor is not used to build the module graph.

If you want to use JPMS, place the JAR on the modulepath and declare dependencies with `requires`.

### 10.6. Confusing `arg` with `jvmarg`

If `--add-opens` or `-Xmx` is passed via `arg`, those values go into `main(String[] args)` instead of being processed by the JVM. Use `jvmarg` for JVM options and `arg` for application parameters.

### 10.7. Setting `modulepath` Only at Compile Time

An application may compile successfully yet fail at runtime if the runtime modulepath lacks dependencies. Configure separate modulepaths for compile and runtime, and ensure both contain all modules required in their respective phases.

## 11. Workflow for Choosing Classpath vs Modulepath

When designing a build file, determine the application's model first:

1. If the application has no module descriptor and still uses traditional packages/classpath, declare `classpath` and run with `classname`.
2. If the application has `module-info.java`, identify module names and `requires` dependencies.
3. Place modular JARs, automatic modules, or compiled module directories onto the `modulepath`.
4. When compiling a named module, use nested `modulepath` in the `javac` task to locate required modules.
5. When running a named module, use the `module` attribute and nested `modulepath` in the `java` task.
6. Keep `classpath` and `modulepath` as separate paths with clear names indicating compile or runtime purpose.
7. Check `exports` if another module needs to access a package; check `opens` if a framework requires reflection.
8. Check JDK and Ant versions if tasks do not recognize module-related attributes.

A project may contain both new modular source code and legacy libraries. In that case, decide whether legacy libraries will be used as automatic modules on the modulepath or remain on the classpath with an appropriate compatibility mechanism. Do not move all JARs onto one path type purely for declaration convenience.

## 12. Key Takeaways

- **Classpath** is the path for the traditional Java model; classes there belong to the unnamed module.
- **Modulepath** is where Java locates named modules and automatic modules to construct the module graph.
- `module-info.java` declares the module name, dependencies via `requires`, and public packages via `exports`.
- In Ant, use `<classpath>` with `javac`/`java` tasks for traditional applications.
- Use `<modulepath>` with `javac`/`java` tasks when compiling or running JPMS applications.
- With the `java` task, `classname` runs a class on the classpath; `module` runs a module and can specify the main class using `module/class` syntax.
- Modular JARs on the classpath are treated as traditional JARs; legacy JARs on the modulepath can become automatic modules if compatible.
- `arg` passes parameters to the application; `jvmarg` passes options to the JVM.
- Configure separate dependencies for compile and runtime, and verify JDK and Ant versions supporting modules.

Once you distinguish classpath from modulepath and properly declare module descriptors and dependencies, you can use Apache Ant to compile, package, and run modular Java applications consistently.
