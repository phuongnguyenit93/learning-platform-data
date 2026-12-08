# Classpath, modulepath, and usage boundaries in Java projects

When compiling or running a Java application, tooling needs to know where to find the classes, libraries, and modules used by the program. Two important lookup mechanisms are **classpath** and **modulepath**. Apache Ant provides the `Path` datatype to describe these locations in `build.xml`, then pass them to tasks such as `javac` or `java`.

Classpath serves Java's traditional class lookup mechanism. Modulepath serves the JPMS module system introduced in Java 9, where each module has a name and can declare dependencies, exported packages, or packages opened for reflection. These two paths are related, yet they have different semantics. Putting a library on the wrong path can prevent the build from finding classes or stop a module from reading a dependency.

## 1. What is a classpath?

A classpath is a list of locations where the compiler or JVM searches for Java classes and resources. A classpath entry is typically:

- A directory containing compiled `.class` files.
- A JAR file containing classes and resources.
- Other locations supported by Java tooling, such as appropriate directories or archives.

When using the Java command line, the classpath is usually passed via `-cp` or `--class-path`:

```sh
javac -cp "lib/*" -d build/classes src/main/java/com/example/Main.java
java -cp "build/classes:lib/*" com.example.Main
```

The example above illustrates the concept. The separator between classpath elements depends on the operating system: Windows uses a semicolon (`;`), while Linux and macOS use a colon (`:`). When writing `build.xml`, let Ant's `Path` datatype handle separation instead of manually concatenating strings for a single operating system.

With traditional classpath applications, application classes and libraries are loaded into the unnamed module. They do not have explicit module boundaries like modules that have a `module-info.java`.

## 2. What is a modulepath?

A modulepath is a list of locations used by the Java Module System to locate modules. A module can be packaged as a JAR or exist as a compiled module directory. An explicit module typically contains a `module-info.class` file in its output or `module-info.java` in its source code.

Example of a module declaration:

```java
module com.example.inventory {
    requires java.sql;
    requires com.example.shared;

    exports com.example.inventory.api;
}
```

This declaration states that the `com.example.inventory` module needs to read the `java.sql` module and the `com.example.shared` module, while exposing the `com.example.inventory.api` package to other modules.

When compiling or running modules, Java uses the modulepath, typically passed via `--module-path` or the shorthand `-p`:

```sh
javac --module-path lib -d build/modules src/main/java/module-info.java
java --module-path build/modules:lib --module com.example.inventory
```

Command-line paths still follow OS-specific separator rules. With Ant, use the `Path` datatype so you do not have to handle separators manually.

In addition to explicit modules with `module-info.class`, a JAR without a module descriptor placed on the modulepath can be treated as an **automatic module** according to Java's rules. The automatic module name is derived from the JAR name or related metadata. This is a helpful transition mechanism for legacy libraries, though it does not mean every library on the classpath automatically becomes a module just by being added to the classpath.

## 3. Comparing classpath and modulepath

| Criterion | Classpath | Modulepath |
|---|---|---|
| Purpose | Locate classes and resources via traditional class loading | Locate and resolve JPMS modules |
| Java flags | `-cp`, `--class-path` | `-p`, `--module-path` |
| Common inputs | Class directories, JARs | Module JARs, module directories, automatic modules |
| Access boundaries | Primarily based on packages, class visibility, and class loaders | Adds module boundaries, `requires`, `exports`, `opens` |
| Dependency declaration | No `requires` in a module descriptor | Modules declare dependencies in `module-info.java` |
| Best suited for | Applications or libraries not yet migrated to JPMS | Applications/modules using the Java Platform Module System |

Do not treat the two paths as two ways of writing the same configuration. A library on the classpath belongs to the unnamed module; a library found on the modulepath can become a named module or an automatic module. Moving a library's placement can change accessibility and how Java resolves dependencies.

## 4. Directory layout and dependency boundaries

An Ant project can separate source code, libraries, and outputs using a structure such as:

```text
inventory-app/
├── build.xml
├── src/
│   └── main/java/
│       ├── module-info.java
│       └── com/example/inventory/
│           └── Main.java
├── lib/
│   ├── classpath/
│   │   └── legacy-helper.jar
│   └── modules/
│       └── com.example.shared.jar
├── build/
│   ├── classes/
│   └── modules/
└── dist/
```

This is just one illustrative layout. A project may choose different directory names, but it should clearly indicate:

- Which module source code belongs to.
- Which libraries are classpath dependencies.
- Which libraries are modulepath dependencies.
- Where compiled outputs are placed.
- Where outputs used for running or packaging reside.

Avoid dumping all JARs into a single directory and passing that entire directory simultaneously to both the classpath and modulepath. Doing so blurs module boundaries, can cause package conflicts, or may cause a dependency to be resolved through an unintended mechanism.

## 5. Declaring a classpath with Ant datatype `Path`

Ant has the `path` datatype to describe a list of paths. A path can consist of `pathelement`, `fileset`, or another referenced path.

```xml
<path id="compile.classpath">
    <pathelement location="build/classes"/>
    <fileset dir="lib/classpath" includes="**/*.jar"/>
</path>
```

In this example:

- `id` sets a reference name for the path.
- `pathelement` adds a specific location.
- `fileset` finds matching JARs in the library directory.
- `includes="**/*.jar"` selects JARs at all directory levels beneath the root directory.

When a task needs a classpath, you can use its reference attribute or corresponding nested element. For example, with `javac`:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false"
       encoding="UTF-8">
    <classpath refid="compile.classpath"/>
</javac>
```

`includeantruntime="false"` prevents Ant's runtime libraries from being automatically included in the application's compile classpath. This keeps application dependencies explicitly declared and reduces accidental dependence on the build execution environment.

## 6. Declaring a modulepath with Ant datatype `Path`

A modulepath is also described using a path, but should be kept separate to preserve the semantics of module dependencies:

```xml
<path id="compile.modulepath">
    <pathelement location="lib/modules/com.example.shared.jar"/>
</path>
```

When compiling a module, pass this path to the `javac` task via the `modulepath` element:

```xml
<javac srcdir="src/main/java"
       destdir="build/modules/com.example.inventory"
       release="21"
       includeantruntime="false"
       encoding="UTF-8">
    <modulepath refid="compile.modulepath"/>
</javac>
```

This example assumes the source code contains `module-info.java` and the module descriptor declares `requires com.example.shared;`. The `com.example.shared.jar` file must provide the corresponding module on the modulepath.

A modulepath can contain multiple elements:

```xml
<path id="runtime.modulepath">
    <pathelement location="build/modules/com.example.inventory"/>
    <pathelement location="lib/modules/com.example.shared.jar"/>
    <fileset dir="lib/modules" includes="*.jar"/>
</path>
```

Ensure the collection contains only the required modules and avoid placing the same library in multiple locations. When there are multiple modules, clearly describe output modules and dependencies so readers can trace the source of each module.

## 7. Distinguishing compile classpath and runtime classpath

The compile-time classpath and runtime classpath do not have to be identical. The compiler needs libraries containing data types referenced directly in source code. At runtime, the JVM needs the classes that the program actually uses during execution.

Example:

```xml
<path id="compile.classpath">
    <fileset dir="lib/compile" includes="*.jar"/>
</path>

<path id="runtime.classpath">
    <pathelement location="build/classes"/>
    <fileset dir="lib/runtime" includes="*.jar"/>
    <fileset dir="lib/compile" includes="*.jar"/>
</path>
```

The compile target uses the compile classpath:

```xml
<target name="compile">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false">
        <classpath refid="compile.classpath"/>
    </javac>
</target>
```

The application execution target uses the runtime classpath:

```xml
<target name="run" depends="compile">
    <java classname="com.example.Main" fork="true" failonerror="true">
        <classpath refid="runtime.classpath"/>
    </java>
</target>
```

`fork="true"` runs the application in a child JVM. `failonerror="true"` tells Ant to mark the target as failed if the program returns an error. For traditional classpath applications, the runtime classpath must include the application classes and required dependencies.

## 8. Compiling and running modular applications

For JPMS applications, the module descriptor specifies dependencies via `requires`. For example:

```java
module com.example.inventory {
    requires java.sql;
    requires com.example.shared;

    exports com.example.inventory.api;
}
```

Source code can invoke classes in the `com.example.shared` module if that module is present on the modulepath and the required packages are exported according to JPMS rules.

An illustrative Ant configuration:

```xml
<project name="inventory-modules" default="compile" basedir=".">

    <property name="src.dir" location="src/main/java"/>
    <property name="module.output" location="build/modules/com.example.inventory"/>

    <path id="compile.modulepath">
        <pathelement location="lib/modules/com.example.shared.jar"/>
    </path>

    <target name="compile">
        <mkdir dir="${module.output}"/>
        <javac srcdir="${src.dir}"
               destdir="${module.output}"
               release="21"
               includeantruntime="false"
               encoding="UTF-8">
            <modulepath refid="compile.modulepath"/>
        </javac>
    </target>

</project>
```

When running a module, the JVM needs the application module and dependent modules on the modulepath. With Ant versions that support the `module` attribute and nested `modulepath` on the `java` task, you can configure:

```xml
<path id="runtime.modulepath">
    <pathelement location="build/modules/com.example.inventory"/>
    <pathelement location="lib/modules/com.example.shared.jar"/>
</path>

<target name="run" depends="compile">
    <java module="com.example.inventory/com.example.inventory.Main"
          fork="true"
          failonerror="true">
        <modulepath refid="runtime.modulepath"/>
    </java>
</target>
```

Module launch syntax and level of support for modulepath attributes depend on the Apache Ant version. Use an Ant version that supports the Java module system matching your project's JDK; if your Ant version is too old, upgrade Ant before relying on these attributes.

## 9. JPMS boundaries: `requires`, `exports`, and `opens`

The modulepath only helps Java locate modules. It does not automatically grant access to every class inside those modules. Readability and package access are controlled by the module descriptor.

| Declaration | Meaning |
|---|---|
| `requires other.module;` | The current module needs to read another module |
| `requires transitive other.module;` | The dependency is propagated to modules that read the current module |
| `requires static other.module;` | Dependency needed at compile time, though optional at runtime |
| `exports com.example.api;` | Exposes the package to other modules |
| `exports com.example.api to client.module;` | Exports the package only to the specified module |
| `opens com.example.model;` | Allows deep reflection access to the package under JPMS rules |
| `opens com.example.model to framework.module;` | Opens the package only to the specified module |

A module may be properly placed on the modulepath, yet compilation can still fail if `requires` is missing, or classes remain inaccessible if the package is not exported. Reflection can also be blocked if the package is not opened appropriately.

Avoid resolving every access error by moving dependencies to the classpath or adding flags that open entire modules broadly. Identify which packages need to be exposed and choose `exports` or `opens` as intended.

## 10. Automatic modules and legacy libraries

When a JAR without `module-info.class` is placed on the modulepath, Java can treat it as an automatic module. This supports modularizing an application incrementally while still using some legacy libraries.

However, automatic modules have several differences from explicit modules:

- The module name is usually derived from the JAR filename or metadata attributes.
- Automatic modules read all other modules in the module system according to JPMS rules.
- Packages of an automatic module are exported under automatic module rules.
- Renaming the JAR can affect the derived module name if stable naming metadata is absent.

When you need to `requires` an automatic module, determine the actual module name using `jar --describe-module` or the library's metadata, rather than guessing the name from the filename arbitrarily.

Example:

```sh
jar --describe-module --file lib/legacy-helper.jar
```

The output shows the module descriptor or automatic module name recognized by Java. Use that exact name in `requires` afterward.

## 11. Library and output boundaries in an Ant project

A maintainable project should clearly identify each dependency group:

| Group | Illustrative location | Where is it used? |
|---|---|---|
| Traditional compile libraries | `lib/classpath/` | Compile classpath and usually runtime classpath |
| Module dependencies | `lib/modules/` | Compile modulepath and runtime modulepath |
| Compiled application classes | `build/classes/` | Runtime classpath of classpath-based applications |
| Compiled application modules | `build/modules/<module-name>/` | Runtime modulepath |
| Distribution JARs | `dist/` | Packaging output, not the default place for the compiler to look for dependencies |

In a multi-module project, each module should declare the direct dependencies it genuinely needs. Do not rely on a module incidentally receiving a library because another module added it to the classpath. That makes builds harder to reproduce and can hide undeclared dependencies.

If module A uses module B, module A must declare the corresponding dependency and A's build must supply B on the modulepath. If a classpath application uses library C, C must be on the compile classpath and runtime classpath as actually needed.

## 12. Inspecting path configuration

When the compiler or JVM cannot find a class or module, first inspect the path Ant generated. You can use `pathconvert` to convert a Path into a property that can be printed to the log:

```xml
<path id="compile.classpath">
    <fileset dir="lib/classpath" includes="*.jar"/>
</path>

<target name="show-classpath">
    <pathconvert property="compile.classpath.text" refid="compile.classpath"/>
    <echo message="Compile classpath: ${compile.classpath.text}"/>
</target>
```

For modulepath, you can do the same:

```xml
<path id="compile.modulepath">
    <fileset dir="lib/modules" includes="*.jar"/>
</path>

<target name="show-modulepath">
    <pathconvert property="compile.modulepath.text" refid="compile.modulepath"/>
    <echo message="Compile modulepath: ${compile.modulepath.text}"/>
</target>
```

Then run the target you want to inspect:

```sh
ant show-classpath
ant show-modulepath
```

`ant -verbose compile` also helps observe compiler commands and parameters passed down by Ant. If you need to check whether a JAR is a module, use `jar --describe-module` on the exact JAR file.

## 13. Common errors

| Symptom | Common cause | How to fix |
|---|---|---|
| `javac` reports package or class not found | Missing JAR or class directory on compile classpath/modulepath | Check direct dependencies and print the Path with `pathconvert` |
| Running the app throws `ClassNotFoundException` | Runtime classpath is missing required classes or JARs | Add the dependency to the runtime classpath and check the launch command |
| JVM reports module not found | Module JAR or module directory is not on the modulepath | Check `modulepath`, module name, and output module structure |
| Module reads dependency at compile time but fails at runtime | Runtime modulepath is missing the dependency or the module is not resolved | Place required dependencies on the runtime modulepath and check `requires` |
| Class is in the module but inaccessible | Package is not exported or module has not declared `requires` | Check module descriptors of both consuming and providing modules |
| Reflection is denied | Package is not opened to the framework module needing access | Use scoped `opens` if reflection is genuinely required |
| Legacy JAR is not recognized on modulepath | Automatic module name is unexpected or JAR structure is unsuitable | Use `jar --describe-module` to determine the module name and status |
| Build works on one machine but fails on another | Dependencies are pulled from local paths or an implicit classpath | Declare Paths explicitly, manage libraries in the project, and remove external environment dependencies |
| Classpath contains Ant libraries | `includeantruntime` is enabled or unwanted default is active | Set `includeantruntime="false"` and declare application dependencies explicitly |

## 14. Checklist for organizing classpath and modulepath

- [ ] Determined whether the project uses traditional classpath or JPMS modules.
- [ ] Separated classpath dependencies and modulepath dependencies.
- [ ] Compile classpath/modulepath contains dependencies needed for compilation.
- [ ] Runtime classpath/modulepath contains dependencies needed during execution.
- [ ] Paths are declared with `id` and reused with `refid` where appropriate.
- [ ] Paths are built from locations inside the project rather than hard-coded per personal machine.
- [ ] Module descriptor declares `requires`, `exports`, and `opens` as needed.
- [ ] Checked automatic module names of legacy libraries before writing `requires`.
- [ ] Verified that Ant and the JDK support the modulepath attributes in use.
- [ ] Avoided placing binaries or unrelated dependencies onto lookup paths.
- [ ] Verified actual paths via logs or `pathconvert`.

Classpath and modulepath define how Java locates dependencies, while Ant `Path` is how the buildfile describes those locations. Keeping compile/runtime and classpath/modulepath boundaries clear makes builds reproducible, avoids implicit dependencies, and leverages Java's module system when the project requires explicit access boundaries.
