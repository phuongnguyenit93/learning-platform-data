# Configuring classpath, sourcepath, and includeAntRuntime

## Objective

When compiling Java with Apache Ant's `javac` task, the compiler needs to know where to find dependent classes and related source files. Ant provides three common configurations:

- **classpath** specifies the compiled classes and libraries that the source code needs to reference.
- **sourcepath** specifies where the compiler can search for additional Java source code when resolving a type that has not yet been provided as a compiled class.
- **includeAntRuntime** determines whether Ant's own runtime libraries are added to the compilation classpath.

These three configurations are related but not interchangeable. A buildfile may find source code in `srcdir` yet still fail to compile because a library is missing from the classpath. Similarly, a build might succeed on a development machine because the Ant runtime was implicitly added to the classpath, yet fail in another environment when the configuration or Ant version changes.

This article explains how to distinguish each path, how to declare them using Path for reuse, and how to control the Ant runtime so builds are reproducible.

## 1. Context: Where Does the javac Task Compile From?

The `javac` task takes source files, invokes the Java compiler, and writes `.class` files to the destination directory.

Minimal example:

~~~xml
<project name="compile-demo" default="compile" basedir=".">
    <property name="src.dir" location="src"/>
    <property name="classes.dir" location="build/classes"/>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"/>
    </target>
</project>
~~~

In the example:

- `srcdir` is where Ant searches for source files to compile.
- `destdir` is where compiled classes are written.
- `includeantruntime="false"` tells Ant not to automatically add Ant's runtime libraries to the compilation's classpath.

If the source code only uses classes from the Java platform and other classes within the same compilation pass, this configuration may suffice. When source code depends on external libraries or source code in another location, classpath or sourcepath must also be configured.

## 2. Classpath: Where to Find Dependent Classes and Libraries

### 2.1. What Does the Classpath Contain?

The classpath is the list of locations where the Java compiler searches for compiled classes and libraries needed to verify types, methods, and fields referenced from source code.

Common elements include:

- Directories containing compiled `.class` files.
- JAR files containing library classes.
- Output directories of other modules on which the current module depends.

For example, source code uses a class in `lib/logging-api.jar`. The compiler must find that JAR in the classpath; otherwise, it will report errors such as `package ... does not exist` or `cannot find symbol`.

### 2.2. Declaring Classpath Directly in javac

The `classpath` attribute can be declared:

~~~xml
<javac srcdir="src"
       destdir="build/classes"
       classpath="lib/logging-api.jar"
       includeantruntime="false"/>
~~~

When there are multiple elements, the classpath attribute uses a path string separated according to the operating system. The separator is typically a semicolon on Windows and a colon on Unix-like systems.

Avoid manually concatenating strings with a fixed separator if the buildfile needs to run on multiple operating systems. Ant's Path handles platform-specific separation and is easier to reuse.

### 2.3. Declaring with Path

You can define a Path with an ID and then reference it via `classpathref` or a nested element:

~~~xml
<path id="compile.classpath">
    <pathelement location="lib/logging-api.jar"/>
    <pathelement location="lib/json-core.jar"/>
    <pathelement location="build/shared-classes"/>
</path>

<javac srcdir="src"
       destdir="build/classes"
       classpathref="compile.classpath"
       includeantruntime="false"/>
~~~

Path allows combining multiple element types. For example, a FileSet can be used to include all JARs in a directory:

~~~xml
<path id="compile.classpath">
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
    <pathelement location="build/shared-classes"/>
</path>
~~~

This approach automatically includes matching JARs in the classpath without listing each file individually.

You can also write a nested element inside javac:

~~~xml
<javac srcdir="src"
       destdir="build/classes"
       includeantruntime="false">
    <classpath>
        <pathelement location="lib/logging-api.jar"/>
        <fileset dir="lib">
            <include name="*.jar"/>
        </fileset>
    </classpath>
</javac>
~~~

Use `classpathref` when the Path is declared elsewhere and needs to be shared across multiple targets. Use a nested `classpath` when the dependency list serves only one task and you want to keep the configuration inline.

### 2.4. Order of Elements in the Classpath

The classpath is an ordered list. When multiple locations contain a class with the same fully qualified name, the location appearing earlier may take precedence by the compiler or class loader depending on context.

For example, if both `lib/old-api.jar` and `lib/new-api.jar` contain a class with the same name, putting both in the classpath can make the result order-dependent. Avoid keeping multiple versions of the same library in one classpath unless intentional.

Check for duplicate JARs or old class directories when encountering errors related to incompatible APIs, missing methods, or types loaded from a different version than expected.

### 2.5. Compile Classpath Differs from Application Runtime Classpath

The classpath used during compilation must contain the libraries needed for the compiler to understand the source code. The classpath when running the application must contain the classes needed when the JVM executes.

The two lists often overlap, but they do not have to be identical:

- A library used only during compilation or annotation processing may not be needed at runtime.
- A library loaded dynamically at runtime may not be referenced directly by source code.
- Output classes of other modules are often needed on the classpath when compiling the current module.

Therefore, use clear names like `compile.classpath` and `runtime.classpath` instead of sharing a single Path for all purposes.

## 3. Sourcepath: Where to Search for Additional Java Source Code

### 3.1. How Does Sourcepath Differ from srcdir?

These two attributes are often confused:

| Component | Role |
|---|---|
| `srcdir` | Source directories scanned by the javac task to determine which files to compile |
| `sourcepath` | Directories where the Java compiler can search for additional source files when resolving required types |
| `classpath` | Directories of compiled classes and libraries that the compiler needs to reference |

For example, a project has the structure:

~~~text
project/
├── src/
│   └── app/
│       └── Main.java
├── shared-src/
│   └── common/
│       └── TextUtil.java
├── lib/
│   └── external-api.jar
└── build/
~~~

Main.java uses `common.TextUtil`. If `TextUtil` has not been compiled to `.class`, the compiler needs to know where to find the `TextUtil.java` source file. That is the role of sourcepath.

If `TextUtil` has already been compiled into classes in an output directory, that directory can be added to the classpath instead of searching for source code again.

### 3.2. Declaring sourcepath

The javac task supports the `sourcepath` attribute and the corresponding Path reference. For example:

~~~xml
<javac srcdir="src"
       destdir="build/classes"
       sourcepath="shared-src"
       includeantruntime="false"/>
~~~

When multiple source directories are needed, a Path can be declared:

~~~xml
<path id="compile.sourcepath">
    <pathelement location="src"/>
    <pathelement location="shared-src"/>
    <pathelement location="build/generated/sources"/>
</path>

<javac srcdir="src"
       destdir="build/classes"
       sourcepathref="compile.sourcepath"
       includeantruntime="false"/>
~~~

Sourcepath may include the main source directory, shared source directories, or generated source code. Include exactly the locations where the compiler needs to look up supplemental sources.

### 3.3. Sourcepath Is Not Classpath

Do not put every source directory onto the classpath just because the compiler needs to find a class. The classpath is designed to find compiled classes and libraries; the sourcepath is used to find source code.

Suppose a project has:

- `shared-src/common/TextUtil.java`
- `build/shared-classes/common/TextUtil.class`

If you want the compiler to use the compiled class, add `build/shared-classes` to the classpath. If you want the compiler to find and compile source when needed, add `shared-src` to the sourcepath.

Choose one approach according to your build process. If the same class exists in both sourcepath and classpath with different versions, confusion may arise over which version is used.

### 3.4. Sourcepath and Implicit Compilation

The Java compiler can locate source code for dependent types via sourcepath and compile that source when needed, depending on compiler options and behavior. This can be convenient in small projects, but it makes compilation scope harder to see if the build does not manage sources explicitly.

For larger builds, it is usually more predictable to list the source directories to compile in the Ant configuration and manage dependent modules via separate targets. Sourcepath then serves its proper purpose of finding supplemental sources rather than becoming a replacement for compile target structure.

### 3.5. Default Value and When to Declare Explicitly

If sourcepath is not set, the task and compiler use their default configuration; in many Ant configurations, this default is tied to the source directories specified via srcdir. However, when the project has shared source directories or generated sources outside srcdir, declare sourcepath explicitly to avoid relying on defaults.

## 4. includeAntRuntime: Whether to Include Ant Libraries in the Classpath

### 4.1. Meaning of the Attribute

The javac task has the `includeAntRuntime` attribute. This attribute controls whether Ant's runtime libraries are added to the classpath used for compilation.

The default value of this attribute is `true`. That means if unspecified, Ant may add its own runtime libraries to the compilation classpath.

For example:

~~~xml
<javac srcdir="src"
       destdir="build/classes"
       includeantruntime="true"/>
~~~

In that case, source code can reference Ant classes without declaring them directly in the classpath.

### 4.2. Why Consider Setting It to false?

For typical Java applications, source code should usually depend only on:

- The Java platform or corresponding JDK.
- Application libraries explicitly declared in the classpath.
- Internal modules previously compiled by the build.

If `includeAntRuntime="true"` is left on, the application might accidentally compile thanks to a class present in the Ant runtime even though the buildfile did not declare that dependency. Another machine using a different Ant version might have different libraries or class versions, causing inconsistent compilation results.

Therefore, for typical applications, it is usually best to use:

~~~xml
<javac srcdir="src"
       destdir="build/classes"
       classpathref="compile.classpath"
       includeantruntime="false"/>
~~~

When set to false, required dependencies must be declared explicitly in the classpath. This makes the build more transparent and reproducible.

### 4.3. When Is includeAntRuntime=true Needed?

A valid case is when compiling source code for a custom Ant task or a component that directly uses Ant's API, such as a class extending `org.apache.tools.ant.Task`.

~~~java
package example.ant;

import org.apache.tools.ant.Task;

public class HelloTask extends Task {
    @Override
    public void execute() {
        log("Hello from a custom Ant task");
    }
}
~~~

This source code needs to find the `org.apache.tools.ant.Task` class. You can allow the Ant runtime to be added to the classpath:

~~~xml
<javac srcdir="src"
       destdir="build/custom-ant-tasks"
       includeantruntime="true"/>
~~~

Or disable includeAntRuntime and declare the Ant API explicitly:

~~~xml
<path id="custom-task.classpath">
    <pathelement location="${ant.home}/lib/ant.jar"/>
</path>

<javac srcdir="src"
       destdir="build/custom-ant-tasks"
       classpathref="custom-task.classpath"
       includeantruntime="false"/>
~~~

The second approach lets the buildfile show the direct dependency of the custom task clearly. Depending on the Ant version and APIs used, custom tasks may need additional Ant libraries; declare the exact libraries that the source code actually references.

### 4.4. Distinguishing includeAntRuntime and includeJavaRuntime

These two attributes have similar names but control two different groups of libraries:

| Attribute | Meaning |
|---|---|
| `includeAntRuntime` | Whether to add Ant's runtime libraries to the compilation classpath |
| `includeJavaRuntime` | Whether to include the runtime libraries of the currently running Java in the classpath |

`includeJavaRuntime` defaults to false. With modern Java compilers, platform classes are provided via the JDK/toolchain mechanism, so do not enable this attribute "just to be safe".

If you need to compile for a specific Java platform, configure the proper JDK and compatibility options such as source, target, or release according to the Ant and compiler versions in use. Do not use includeJavaRuntime to replace toolchain configuration.

## 5. Declaring Path to Manage classpath and sourcepath

### 5.1. Separating Paths by Purpose

A maintainable buildfile usually defines Paths named by purpose:

~~~xml
<project name="path-configuration" default="compile" basedir=".">
    <property name="src.dir" location="src/main/java"/>
    <property name="shared.src.dir" location="shared-src"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="lib.dir" location="lib"/>

    <path id="compile.classpath">
        <fileset dir="${lib.dir}">
            <include name="*.jar"/>
        </fileset>
        <pathelement location="build/shared-classes"/>
    </path>

    <path id="compile.sourcepath">
        <pathelement location="${src.dir}"/>
        <pathelement location="${shared.src.dir}"/>
    </path>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               classpathref="compile.classpath"
               sourcepathref="compile.sourcepath"
               includeantruntime="false"
               encoding="UTF-8"/>
    </target>
</project>
~~~

In the example:

- `compile.classpath` contains JARs and compiled class directories.
- `compile.sourcepath` contains directories with supplemental source code.
- `src.dir` specifies the main sources Ant passes into the compilation.
- `includeantruntime="false"` prevents the Ant runtime from becoming an implicit dependency of the application.

### 5.2. Using classpathref for Multiple Targets

If multiple targets need the same dependencies, a Path with an ID enables reuse:

~~~xml
<path id="compile.classpath">
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</path>

<path id="test.classpath">
    <path refid="compile.classpath"/>
    <pathelement location="build/classes"/>
</path>

<target name="compile-main">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           classpathref="compile.classpath"
           includeantruntime="false"/>
</target>

<target name="compile-test" depends="compile-main">
    <javac srcdir="src/test/java"
           destdir="build/test-classes"
           classpathref="test.classpath"
           includeantruntime="false"/>
</target>
~~~

In this example, test code uses external libraries in `compile.classpath` and also needs compiled application classes in `build/classes`. The `test.classpath` Path combines both groups into a dedicated classpath for test compilation.

### 5.3. Classpath for Multiple Modules

When module B depends on module A, A's output directory needs to be on the classpath when compiling B:

~~~xml
<path id="module-b.classpath">
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
    <pathelement location="build/module-a/classes"/>
</path>

<target name="compile-module-b" depends="compile-module-a">
    <mkdir dir="build/module-b/classes"/>
    <javac srcdir="module-b/src"
           destdir="build/module-b/classes"
           classpathref="module-b.classpath"
           includeantruntime="false"/>
</target>
~~~

The target dependency ensures module A is compiled first. The classpath then points to A's generated output. If the dependency is omitted or the wrong output directory is specified, the compiler may report that types belonging to module A cannot be found.

## 6. Complete Example with srcdir, classpath, sourcepath, and includeAntRuntime

Suppose a project has the structure:

~~~text
project/
├── build.xml
├── src/
│   └── app/
│       └── Main.java
├── shared-src/
│   └── common/
│       └── TextUtil.java
├── lib/
│   └── logging-api.jar
└── build/
    ├── classes/
    └── generated/
        └── sources/
~~~

Main.java source code uses an external library and a class from shared-src.

Buildfile:

~~~xml
<project name="compile-with-paths" default="compile" basedir=".">
    <property name="src.dir" location="src"/>
    <property name="shared.src.dir" location="shared-src"/>
    <property name="generated.src.dir" location="build/generated/sources"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="lib.dir" location="lib"/>

    <path id="compile.classpath">
        <fileset dir="${lib.dir}">
            <include name="*.jar"/>
        </fileset>
    </path>

    <path id="compile.sourcepath">
        <pathelement location="${src.dir}"/>
        <pathelement location="${shared.src.dir}"/>
        <pathelement location="${generated.src.dir}"/>
    </path>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               classpathref="compile.classpath"
               sourcepathref="compile.sourcepath"
               includeantruntime="false"
               includejavaruntime="false"
               encoding="UTF-8"
               debug="true"/>
    </target>
</project>
~~~

Processing flow:

1. Ant finds main source files in src.
2. javac uses compile.classpath to locate external libraries.
3. javac uses compile.sourcepath to search for additional required source code.
4. Ant does not automatically add Ant or Java runtime libraries to the compilation classpath per the two corresponding include attributes.
5. Compiled classes are written to build/classes.

If shared-src is compiled in a separate target and produces classes in an output directory, that output directory can be moved from sourcepath to classpath. This organization clarifies the boundary between source code to compile and existing compiled classes.

## 7. Notes on Java Modules and Modern JDKs

For Java projects not using modules, the classpath remains the standard way to declare libraries. However, if the project uses the Java Platform Module System, some libraries may need to be placed on the module path instead of the classpath.

Ant supports module path attributes in appropriate versions and compilers. Do not put all libraries on the classpath if the build is compiling named modules and requires module resolution rules.

Distinguish between:

- classpath: classes and libraries on the traditional classpath.
- module path: modules recognized by the Java module system.
- sourcepath: Java source files the compiler can search when resolving types.
- module source path: source structure of modules when using the corresponding module compilation mechanism.

Check the Ant version, JDK, and javac syntax used by your project before adding module path configuration. For builds not yet using Java modules, this configuration does not need to be added.

## 8. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| `package ... does not exist` | Missing JAR or class directory in classpath | Check compile.classpath and dependency paths |
| `cannot find symbol` | Missing dependent class, wrong library version, or sourcepath does not contain required source code | Identify missing type and add the proper classpath or sourcepath |
| Build works on one machine but fails on another | Implicit dependency on Ant runtime or locally installed library | Set includeAntRuntime=false and declare dependencies explicitly |
| Source uses a class from another directory but compiler cannot find it | Sourcepath does not point to that source directory | Add directory to sourcepath or organize a separate compile target |
| Wrong old class used | Classpath has duplicate libraries or old output precedes the right version | Remove duplicate JARs and check Path order |
| Output directory cannot be created | destdir does not exist yet | Use mkdir in a dependent target before javac |
| Classpath incompatible between Windows and Linux | Manually concatenated path string with fixed separator | Use Ant's Path and pathelement |
| Compiling custom Ant task reports missing org.apache.tools.ant | Ant runtime not in classpath | Enable includeAntRuntime or add ant.jar explicitly |
| Module project cannot resolve module | Module dependency placed on classpath instead of module path | Configure modulepath according to Ant/JDK version |

### 8.1. Inspecting the Actual Classpath

You can convert a Path into a string to view the configured elements:

~~~xml
<pathconvert property="compile.classpath.text"
             refid="compile.classpath"/>

<echo message="Compile classpath: ${compile.classpath.text}"/>
~~~

Place these tasks in a diagnostic target or before javac when troubleshooting. Ensure the referenced ID has been declared.

### 8.2. Inspecting the sourcepath

Print the sourcepath value if a Path with an ID has been created:

~~~xml
<pathconvert property="compile.sourcepath.text"
             refid="compile.sourcepath"/>

<echo message="Compile sourcepath: ${compile.sourcepath.text}"/>
~~~

If a required source directory does not appear, check properties, relative paths, and directory structure.

### 8.3. Checking Ant Runtime Dependencies

If a standard application only compiles when `includeantruntime="true"`, the source code may accidentally be using a class from the Ant runtime. Setting it to false will help surface that dependency.

After identifying the missing class, decide explicitly whether the dependency is actually needed. If it is an application library, add it to the project classpath. If it is a custom Ant task, declare the needed Ant API explicitly or keep includeAntRuntime intentionally.

## 9. Best Practices

- Use Paths with IDs to declare reusable classpaths and sourcepaths.
- Name Paths by purpose such as compile.classpath, test.classpath, and compile.sourcepath.
- Only include necessary JARs and class directories in the classpath.
- Use sourcepath for source directories the compiler needs to search additionally; do not confuse it with where compiled classes are stored.
- Keep srcdir clear so Ant identifies the primary source set to compile.
- For typical applications, set includeAntRuntime=false to avoid implicit dependencies on Ant libraries.
- When compiling custom Ant tasks, declare the Ant APIs needed by the source code.
- Do not keep multiple versions of the same library in the classpath unless intentional.
- Create destdir before running javac.
- Use Path instead of manually concatenating path strings with OS-dependent separators.
- Separate compile classpath and runtime classpath when the two purposes have different dependencies.
- For Java module projects, distinguish classpath and module path.

## 10. Self-Check for Compilation Configuration

Before running a javac target, ask yourself:

1. Does srcdir point to the main source directories to compile?
2. Has destdir been created and is it in the right location?
3. Does the classpath include all JARs and class directories referenced by source code?
4. Are there duplicate JAR versions or stale outputs in the classpath?
5. Does sourcepath contain any supplemental source directories that need to be searched?
6. Is sourcepath being confused with classpath or srcdir?
7. Should includeAntRuntime be false for a standard application?
8. If source uses the Ant API, is the Ant dependency declared intentionally?
9. Are named modules being compiled that need module path instead of classpath?
10. Does the configuration behave identically on development machines and CI?

Classpath specifies compiled classes and libraries the compiler needs; sourcepath specifies where to search for additional source code; includeAntRuntime controls whether the Ant runtime participates in the classpath. When these three parts are declared according to their proper roles, the javac task has a clear compilation environment with minimal reliance on implicit build machine configuration.
