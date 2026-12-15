# Packages, Source Root, and How to Organize Dependent Files

Starting in Java 22, the **java** command can run a program consisting of multiple source files directly. When launching a **.java** file, the launcher automatically determines the root directory of the source tree based on the package of the class being run, and then finds and compiles the required dependent source files within that tree.

This feature was introduced via **JEP 458 — Launch Multi-File Source-Code Programs** and was finalized directly in JDK 22. It continues to be supported in modern JDKs, including JDK 25 LTS and JDK 27. It is an extension of the source-file mode that previously supported running a single source file; no preview or incubator flags are required to use the multi-file capability.

## 1. How Does Source-File Mode Work?

Typically, source-file mode is selected when the first non-option argument to the **java** command is a path to a file with the **.java** extension:

~~~shell
java Main.java
~~~

The launcher compiles the source code in memory and then runs the main class declared in the file. With JDK 22 and later, the compilation process can also locate other source files that the main class depends on.

You can think of the command above as conceptually equivalent to compiling the main file with a source path and then running the compiled class:

~~~shell
javac -d <memory> --source-path <source-root> Main.java
java --class-path <memory> Main
~~~

This is only an explanatory model. The launcher performs compilation and class loading in memory; you do not need to create a class output directory or run two separate commands.

At launch, the launcher:

1. Reads the package of the class in the specified source file.
2. Uses the package and file location to determine the **source root**.
3. Uses the source root as the search location for dependent Java source files.
4. Compiles the required source files.
5. Loads the compiled classes in memory and invokes the entry point of the first class in the launched file.

The launcher does not necessarily compile every .java file in the source tree. It searches for the source files needed to compile the program starting from the specified file.

## 2. Organizing Packages and Source Directories

In Java, the directory structure of the source tree should reflect the package declared in each file. Consider a small program with three classes:

~~~text
my-app/
└── src/
    └── com/
        └── acme/
            ├── app/
            │   └── Main.java
            ├── model/
            │   └── Person.java
            └── service/
                └── GreetingService.java
~~~

File contents:

**src/com/acme/app/Main.java**

~~~java
package com.acme.app;

import com.acme.model.Person;
import com.acme.service.GreetingService;

public class Main {
    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "Bạn";

        Person person = new Person(name);
        GreetingService service = new GreetingService();

        System.out.println(service.greet(person));
    }
}
~~~

**src/com/acme/model/Person.java**

~~~java
package com.acme.model;

public record Person(String name) {
}
~~~

**src/com/acme/service/GreetingService.java**

~~~java
package com.acme.service;

import com.acme.model.Person;

public class GreetingService {
    public String greet(Person person) {
        return "Xin chào, " + person.name() + "!";
    }
}
~~~

From the **my-app** directory, run:

~~~shell
java src/com/acme/app/Main.java An
~~~

Output:

~~~text
Xin chào, An!
~~~

There is no need to list **Person.java** and **GreetingService.java** in the command. The launcher infers the source root as **src** from package **com.acme.app** and the location of **Main.java**. When compiling **Main**, the compiler finds the imported types in their corresponding packages under the source root.

This example uses standard packages and the **public static void main(String[] args)** entry point so it can run on JDK 22 through newer JDKs.

## 3. Source Root Is Determined from the Package

The **source root** is the root directory of the source file tree that the launcher uses to locate dependent .java files. It does not have to be the terminal's current directory, nor does it have to be named **src**.

Suppose the launched file declares:

~~~java
package com.acme.app;
~~~

And is saved at:

~~~text
workspace/
└── source-code/
    └── com/
        └── acme/
            └── app/
                └── Main.java
~~~

The package path **com.acme.app** corresponds to the directories **com/acme/app**. Therefore, the source root is **source-code**.

| Package in launched file | File location | Source root |
|---|---|---|
| **com.acme.app** | **src/com/acme/app/Main.java** | **src** |
| **org.example.tool** | **source/org/example/tool/Launcher.java** | **source** |
| **com.store.api.v1** | **app-src/com/store/api/v1/Main.java** | **app-src** |
| No package declared | **src/Main.java** | **src** |

If the class does not declare a package, place the launched file directly in the source root. Do not mix classes in the unnamed package with classes in named packages within the same application design; organize packages cleanly when a program has multiple classes.

### Running from the Source Root Directory

You can change the working directory to the source root and pass a relative path to the launched file:

~~~shell
cd src
java com/acme/app/Main.java An
~~~

The source root is still **src**. Only the relative path changes according to the working directory; the package rules do not change.

If running from another directory, you can pass the full path or the correct relative path to the .java file. Make sure the path to the launched file reflects the package it declares.

## 4. How the Launcher Finds Dependent Source Files

Suppose **Main.java** imports a class:

~~~java
import com.acme.model.Person;
~~~

The launcher/compiler searches for the corresponding source under the source root by package:

~~~text
<source-root>/
└── com/
    └── acme/
        └── model/
            └── Person.java
~~~

If that class in turn depends on another class in a different package, the compilation process continues searching for required sources within the same source tree.

Example dependency relationship:

~~~mermaid
flowchart TD
    A["Main.java<br/>com.acme.app"] --> B["Person.java<br/>com.acme.model"]
    A --> C["GreetingService.java<br/>com.acme.service"]
    C --> B
~~~

Several organizational rules to keep:

- Each dependent source file should reside in the directory corresponding to the package declared in the file.
- The file name should match the name of the top-level public class, interface, enum, or record according to standard Java rules.
- Dependent sources must be placed inside the same source tree that the launcher infers from the launched file.
- **import** statements must use the exact package and type names.
- You do not need to write all dependent sources on the command line; the launcher finds them by type references during compilation.

If a class is located outside the source root, the launcher will not scan every directory in the project to find it. Place the source in the right source tree, or compile/package that dependency separately and put it on the classpath or module path.

## 5. Combining Source Files with Compiled Libraries

Source-file mode automatically locates .java files in the source tree. For external libraries already compiled into JARs or modules, pass the corresponding path to the launcher.

### Dependencies on the Classpath

Suppose the program uses a compiled library located in the **lib** directory:

~~~text
my-app/
├── lib/
│   └── commons-text.jar
└── src/
    └── com/
        └── acme/
            └── app/
                └── Main.java
~~~

Run:

~~~shell
java --class-path "lib/commons-text.jar" src/com/acme/app/Main.java
~~~

You can use a classpath wildcard if the directory contains multiple JARs:

~~~shell
java --class-path "lib/*" src/com/acme/app/Main.java
~~~

The classpath option must be placed before the launched source file. The launcher uses the classpath to locate compiled classes during source compilation and program execution.

There is a class loader limitation to keep in mind: classes compiled from source files are loaded by a separate class loader that delegates to the application class loader. Thus, source code can reference classes on the classpath, but classes already on the application classpath cannot reference back to classes compiled only in source-file mode.

### Dependencies on the Module Path

If the external library is a named module, place the compiled module on the module path:

~~~shell
java --module-path "mods" src/com/acme/app/Main.java
~~~

Options such as **--class-path**, **--module-path**, **--add-modules**, and several module-related options are handled by the launcher when compiling source files. Place those options before the .java file name.

Do not use the classpath instead of the module path when a dependency is designed and distributed as a named module that needs to be resolved by the module system.

## 6. Using `module-info.java` in the Source Tree

If the source root contains a **module-info.java** file, the launcher uses that module declaration to place classes compiled from the source tree into a named module. If there is no **module-info.java**, compiled classes belong to an unnamed module.

Example modular structure:

~~~text
my-app/
├── mods/
│   └── com.acme.logging.jar
└── src/
    ├── module-info.java
    └── com/
        └── acme/
            └── app/
                └── Main.java
~~~

**src/module-info.java**

~~~java
module com.acme.app {
    requires com.acme.logging;
}
~~~

**src/com/acme/app/Main.java**

~~~java
package com.acme.app;

import com.acme.logging.Logger;

public class Main {
    public static void main(String[] args) {
        Logger.info("Ứng dụng bắt đầu");
    }
}
~~~

Run:

~~~shell
java --module-path mods src/com/acme/app/Main.java
~~~

In this example, **src** is the source root and **module-info.java** sits directly in that directory. The compiled source files belong to the **com.acme.app** module. The **com.acme.logging** module is a compiled dependency located on the module path.

When the source tree has a module descriptor:

- The module name is taken from the declaration in **module-info.java**.
- Source packages and classes in the source tree belong to that module.
- Module dependencies must be declared with **requires** and be present on the module path.
- Export/readability rules of the Java Module System still apply.

If you do not need a named module, you can omit **module-info.java**. In that case, classes in the source tree run in an unnamed module.

## 7. Command-Line Arguments and the Source Version Option

Any arguments placed after the source file name are passed to the **main** method:

~~~shell
java src/com/acme/app/Main.java "Nguyễn An"
~~~

In this example, the string **Nguyễn An** is the first element of **args**.

You can use the **--source N** option before the file name to specify the Java language and API version that the source files are allowed to use:

~~~shell
java --source 27 src/com/acme/app/Main.java An
~~~

If **--source** is not specified, the launcher uses the default source version corresponding to the running JDK. When **--source N** is specified, the compiler effectively applies **--release N** to the source files, limiting both language syntax and the Java SE APIs allowed.

Supported **N** values vary by JDK. Choose only a version supported by the launcher/compiler of the currently installed JDK; do not assume every older Java version is always accepted.

JVM/compiler environment options must be placed before the source file:

~~~shell
java --class-path "lib/*" --source 27 src/com/acme/app/Main.java An
~~~

Arguments after the source file are program arguments, no longer launcher options. If a long argument list is needed, the launcher also supports argument files using the **@file** syntax.

## 8. Limitations of Source-File Mode

The multi-file source launcher is suitable for quickly running small programs, Java learning examples, API demos, internal scripts, or simple tools. It does not replace the full build workflow of a software project.

| Limitation | Implication When Organizing a Project |
|---|---|
| Source root is inferred from the package and launched file location | Cannot expect the launcher to find sources in arbitrary directories outside the determined source tree |
| Dependent source files must reside in the source tree | Dependencies outside the source tree need to be compiled/packaged separately or placed on the classpath/module path |
| Annotation processing is disabled | Annotation processors used to generate sources or metadata do not run in source-file mode |
| Not all compiler options can be passed | Options such as **-processor** or **-Werror** have no mechanism to be passed specifically to the compiler through source-file mode |
| Classes are compiled in memory | No .class output directory for direct packaging or deployment |
| Uses a custom class loader | Classes on the application classpath cannot depend back on classes only in the running source tree |
| Resources and build workflows are not fully managed | Copying resources, handling generated sources, testing, packaging, and reproducible builds require proper tooling |

If a project uses annotation processors, code generation, multiple modules, resource filtering, unit/integration tests, JAR packaging, or CI/CD workflows, use **javac** with Maven or Gradle. Build tools provide clearer configuration for source sets, dependencies, compiler options, and outputs.

## 9. Common Errors When Organizing Multiple Source Files

| Symptom | Common Cause | Resolution |
|---|---|---|
| Cannot find imported class | Source file is not under the source root or package does not match the directory | Check the package declaration and file location in the directory tree |
| Main runs but misses external dependency | JAR has not been placed on the classpath or module path | Add **--class-path** or **--module-path** before the source file |
| Class in JAR cannot access package of another module | Module has not exported the package or application module has not required the dependency | Check **module-info.java** of the modules |
| Wrong main class runs in the file | There are multiple top-level classes and the first class is not the intended one | Place the entry-point class first in the launched file |
| Compiler does not run annotation processor | Source-file mode automatically disables annotation processing | Switch to a **javac** or build-tool workflow |
| Classpath dependency cannot see type only in the source tree | Classpath classes cannot reference back to classes loaded by the source launcher | Move shared classes into a compiled dependency or reorganize module boundaries |
| Reports duplicate main class name | The application classpath already contains a class with the same name as the launched class | Remove the duplicate class or use an appropriate classpath |

## 10. Checklist for Verifying the Source Tree Before Running

1. **Identify the package of the launched class.** Read the package line in the .java file.
2. **Verify file location.** The trailing directories of the path must match the package; the remaining path prefix is the source root.
3. **List source dependencies.** Find imported or directly referenced classes and check the corresponding files under the same source root.
4. **Verify compiled dependencies.** Identify which JARs belong on the classpath and which modules belong on the module path.
5. **Check the module descriptor.** If the source root contains module-info.java, verify requires and the module path of dependencies.
6. **Run from the right path.** Place launcher options before the source file; place application arguments after the source file.
7. **Switch to a build tool when needed.** If annotation processing, generated sources, testing, or packaging are required, configure Maven/Gradle and run the appropriate compiler/build pipeline.

## Official References

- [JEP 458 — Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458): specification of the feature introduced in JDK 22.
- [The java Command — Java SE 22](https://docs.oracle.com/en/java/javase/22/docs/specs/man/java.html): source-file mode, how the source root is calculated, and source dependency lookup rules at the introducing release.
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): current source-file mode behavior, module-info, classloader, and launcher options.
- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): source path, module source path, and compiler options when a full compilation workflow is needed.
- [Launching a Multi-File Program — dev.java](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/): examples of organizing packages and running multi-source-file programs.
