# Diagnosing Failed `taskdef`, `ClassNotFoundException`, and `NoClassDefFoundError` in Apache Ant

## 1. Context: Why Does Ant Report a Missing Class Even When the JAR Exists?

Apache Ant provides built-in tasks such as **javac**, **copy**, **jar**, and **mkdir**. When specialized operations are needed, a project can register a **custom task** using the **taskdef** element or import a task library (**Antlib**). For example, to run the **verify** task, Ant must be able to load the Java class whose fully qualified name is **com.example.ant.VerifyTask**.

A familiar error message:

~~~text
BUILD FAILED
build.xml:13: taskdef class com.example.ant.VerifyTask cannot be found
 using the classloader AntClassLoader[...]
~~~

Having the JAR file present in the project **is not enough** to conclude Ant can load the class. The JAR must be on the classpath of the **right classloader**; the package and class name must match; dependencies needed by the JVM when loading/running the task must also be available; and the bytecode must be compatible with the Java version running Ant.

Therefore, when an error occurs, distinguish three questions:

1. **Which class is Ant looking for?** A class declared directly in `taskdef`, a class from `antlib.xml`, or a dependency class used by the task?
2. **Where is Ant looking?** The task's classpath, Ant runtime, user libraries, and the JVM running Ant do not necessarily match the classpath of an IDE or `javac`.
3. **Is the located class usable?** The JVM must still link dependencies and initialize the class. Having the `.class` file can still result in errors.

The goal of diagnosis is to locate the cause in the **task definition, classpath, dependencies, or runtime**, then fix the right place so the build runs consistently on local machines and CI.

## 2. Understanding the Custom Task Loading Mechanism

### 2.1. Defining a Task with Its Own Classpath

Suppose a project has two JARs:

~~~text
project/
├── build.xml
└── tools/
    ├── verify-task.jar
    └── verify-core.jar
~~~

Inside **verify-task.jar** is the class:

~~~text
com/example/ant/VerifyTask.class
~~~

**verify-core.jar** contains classes that `VerifyTask` depends on at runtime. Explicit declaration:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="diagnostics-demo" default="verify" basedir=".">
    <path id="verify.task.classpath">
        <pathelement location="tools/verify-task.jar"/>
        <pathelement location="tools/verify-core.jar"/>
    </path>

    <taskdef name="verify"
             classname="com.example.ant.VerifyTask"
             classpathref="verify.task.classpath"/>

    <target name="verify">
        <verify/>
    </target>
</project>
~~~

**taskdef** binds the task name **verify** to a Java class. **classpathref** points to a defined **path**, telling Ant where to load the class along with its dependencies. **location** resolves relative paths against the Ant project's **basedir**, avoiding reliance on whatever working directory the terminal happened to be in.

The classloader looks for **com.example.ant.VerifyTask** at the path **com/example/ant/VerifyTask.class** relative to the **root** of a classpath directory or an **entry inside a JAR**. For a class file at path:

~~~text
build/task-classes/com/example/ant/VerifyTask.class
~~~

the correct classpath must contain **build/task-classes**, not **build/task-classes/com/example/ant**. Likewise, when using JARs, add the **JAR files themselves**, not just the parent directory containing them.

If the project manages multiple JARs in one directory, you can use:

~~~xml
<path id="verify.task.classpath">
    <pathelement location="build/task-classes"/>
    <fileset dir="tools/ant-tasks" includes="*.jar"/>
</path>
~~~

**fileset** includes files matching the pattern in the path; whereas **pathelement location="tools/ant-tasks"** adds only that directory itself and does not automatically open every JAR inside it. For reproducible builds, it is better to pin the dependency list and versions rather than sweeping in all JARs from unknown sources.

### 2.2. Distinguishing Compile Classpath from Runtime Classpath

| Classpath type | Who uses it? | Why is it easily confused? |
|---|---|---|
| **javac classpath** | Compiler when compiling Java source | Successful compilation does not prove the task can run in Ant |
| **java -cp** | JVM of a separately launched application | Does not automatically become the classpath of the JVM running Ant |
| **taskdef classpath/classpathref** | Classloader used for the custom task | This is where the task class and compatible runtime dependencies must be visible |
| **Ant runtime libraries** | Ant when starting up and processing builds | JARs in `ANT_HOME/lib` or user libraries can affect the task |
| **Ant's `-lib`** | Adds libraries for a specific Ant invocation | Can make an error vanish on one machine while leaving an environment dependency |

A project that works in an IDE yet fails in the terminal or CI very likely uses **two different class-loading configurations**. Do not assume Ant uses the same JDK, the same Ant version, or the same JARs as the IDE.

## 3. Distinguishing Error Types Precisely

### 3.1. Task Definition Errors

Example:

~~~text
taskdef class com.example.ant.VerifyTask cannot be found
 using the classloader AntClassLoader[...]
~~~

Ant cannot define the task from the specified class. Common causes to check are a wrong **classname**, wrong path, JAR not existing at the moment Ant executes `taskdef`, JAR missing the corresponding class, or a dependency required to load the class being absent.

Another message:

~~~text
Problem: failed to create task or type verify
Cause: The name is undefined.
~~~

This message indicates the task name has not been registered or is unavailable in the current scope. Check the `taskdef` location, declaration/execution order, task name, and Antlib namespace. **An unrecognized task name** does not automatically mean the **Java class does not exist**.

### 3.2. ClassNotFoundException

Example:

~~~text
Caused by: java.lang.ClassNotFoundException: com.example.ant.VerifyTask
~~~

**java.lang.ClassNotFoundException** is a checked exception typically thrown when code asks a classloader to find a class **by name** and receives no class definition. Related APIs include **ClassLoader.loadClass(...)** and **Class.forName(...)**.

Example illustrating a task dynamically loading a plugin class:

~~~java
Class<?> pluginType =
    Class.forName("com.example.plugins.ReportWriter");
~~~

If the runtime classloader cannot see the JAR containing **ReportWriter**, the operation can throw **ClassNotFoundException**. For `taskdef`, Ant can also report that it cannot find the class named in **classname** and record the corresponding cause in the stack trace.

Resolution path: check the **fully qualified class name**, entry location in the JAR, path passed to the relevant loader, and variants of the same class across multiple libraries.

### 3.3. NoClassDefFoundError

Example:

~~~text
java.lang.NoClassDefFoundError: com/example/codec/JsonCodec
Caused by: java.lang.ClassNotFoundException: com.example.codec.JsonCodec
~~~

**java.lang.NoClassDefFoundError** is a **LinkageError**. The JVM needed a class definition at runtime yet could not obtain a usable definition in the current runtime state. Common case: the main task class was found, but a class it references is **missing from the runtime classpath**.

For example, `VerifyTask` holds a reference to **JsonCodec**. Ant loads `VerifyTask` from **verify-task.jar**, then the JVM needs `JsonCodec` and fails because the JAR containing that class is missing. In this scenario, copying **verify-task.jar** again will not fix the error; you must supply `JsonCodec`'s dependency on the appropriate classpath.

Another form:

~~~text
java.lang.NoClassDefFoundError: Could not initialize class com.example.Config
~~~

The **Could not initialize class** message usually means the class previously failed during **static initialization**. The first attempt may have thrown **ExceptionInInitializerError** with a deeper cause, such as a missing configuration file or a static initializer bug. Subsequent uses in the same classloader may report only **NoClassDefFoundError**, misleading readers into thinking a JAR is missing.

### 3.4. Related Errors with Different Root Causes

| Primary message | First thing to suspect | Where to investigate |
|---|---|---|
| **taskdef class X cannot be found** | Classname/path/JAR or dependency when loading task | `taskdef` and nested cause |
| **ClassNotFoundException: X** | Loader cannot find class requested by name | Package, classpath, JAR, and classloader |
| **NoClassDefFoundError: X** | Missing runtime dependency or class linkage error | Named class, transitive dependencies, and cause |
| **NoClassDefFoundError: Could not initialize class X** | Static initialization failed | First `ExceptionInInitializerError` |
| **UnsupportedClassVersionError** | Class compiled for newer Java than running JVM | Ant's Java version and class-file version |
| **NoSuchMethodError / NoSuchFieldError** | Binary API incompatibility, usually wrong JAR version | Duplicate dependencies, compile/runtime versions |
| **ClassCastException / other LinkageError** | Same API across multiple loaders or incompatible JAR versions | Class-loading order, Ant/user libraries, JARs |

Do not conclude from the exception name alone. A **NoClassDefFoundError** can wrap a **ClassNotFoundException** in the same cause chain; read the full message and error location.

## 4. Ordered Diagnostic Workflow

### Step 1 — Reproduce with an Explicit Ant Command

Record the buildfile, target, passed arguments, JDK, and Ant actually used. Useful commands:

~~~bash
ant -version
java -version
ant -diagnostics
ant -f build.xml -verbose verify
~~~

If more data is needed, raise the log level:

~~~bash
ant -f build.xml -debug verify
~~~

Save logs in common shells:

~~~bash
ant -f build.xml -debug verify > ant-debug.log 2>&1
~~~

In PowerShell:

~~~powershell
ant -f build.xml -debug verify *> ant-debug.log
~~~

Read from the **first error related to class loading** and the **Caused by** lines, then cross-reference **build.xml:line** and the task name. The **BUILD FAILED** summary line is only the final outcome and is not enough to separate a missing task class from a missing dependency. If a message reports a missing **resource antlib.xml**, follow the Antlib resource branch rather than looking only for classes.

When sharing debug logs, strip sensitive information printed from properties or internal paths.

### Step 2 — Verify the Exact Ant/JDK and Runtime Environment

In PowerShell:

~~~powershell
Get-Command ant
Get-Command java
ant -version
java -version
ant -diagnostics
~~~

On Unix systems:

~~~bash
command -v ant
command -v java
ant -version
java -version
ant -diagnostics
~~~

Compare **JAVA_HOME**, **ANT_HOME**, the runtime version in CI/IDE, libraries loaded when Ant starts, and **-lib** flags if any. The local Ant installation path may differ from the version selected by an IDE. A task compiled with a newer JDK yet loaded by Ant under an older JVM can trigger binary compatibility errors.

### Step 3 — Inspect the Exact `taskdef` and Resolved Path

Example:

~~~xml
<path id="report.task.path">
    <pathelement location="build/task-classes"/>
    <pathelement location="lib/report-lib.jar"/>
</path>
<taskdef name="report"
         classname="com.example.ant.ReportTask"
         classpathref="report.task.path"/>
~~~

Questions to answer:

1. Does **classname** have the exact package and class name, including case?
2. Does **classpathref** point to the exact **id** of the path? Is the path declared in the right scope?
3. Do the JAR/root directory exist **before `taskdef` executes**? Is there a target that downloads dependencies or compiles the task that hasn't run yet?
4. Are relative paths resolved from the expected **basedir**?
5. Are the task's runtime dependencies included in this path, or only in the IDE/`javac` compile classpath?

To observe the path resolved by Ant itself, temporarily add:

~~~xml
<pathconvert property="report.task.path.printable"
             refid="report.task.path"/>
<echo message="Task path: ${report.task.path.printable}"/>
~~~

**pathconvert** displays the entries in the path; it does not verify that a JAR contains the target class. You must still inspect the file contents.

### Step 4 — Inspect the JAR for the Exact Class and Package

For **com.example.ant.VerifyTask**, the expected entry is:

~~~text
com/example/ant/VerifyTask.class
~~~

List entries:

~~~bash
jar tf tools/verify-task.jar
~~~

Search by class path in PowerShell:

~~~powershell
jar tf tools/verify-task.jar |
    Select-String 'com/example/ant/VerifyTask'
~~~

Use **javap** to verify the class that the JDK can read from the file:

~~~bash
javap -classpath tools/verify-task.jar com.example.ant.VerifyTask
~~~

If the entry does not exist, check the packaging process, package name, and whether the right JAR version was obtained. If the entry exists yet `taskdef` still fails, investigate the actual classpath, runtime dependencies, and nested exceptions rather than looking only at the JAR filename.

For a classes directory, the right layout is:

~~~text
build/task-classes/com/example/ant/VerifyTask.class
~~~

If the classpath points to **build/task-classes/com**, the JVM will search from the wrong package root.

### Step 5 — Find Indirect Dependencies

Suppose **verify-task.jar** genuinely contains `VerifyTask`, yet the log reports:

~~~text
java.lang.NoClassDefFoundError: com/example/codec/JsonCodec
~~~

Identify the JAR providing **JsonCodec** and add it along with its actual dependencies to the task's runtime path. Illustrative names:

~~~xml
<path id="verify.task.classpath">
    <pathelement location="tools/verify-task.jar"/>
    <pathelement location="tools/codec-api.jar"/>
    <pathelement location="tools/codec-runtime.jar"/>
</path>
~~~

A JDK tool that helps inspect bytecode dependencies:

~~~bash
jdeps -verbose:class -cp tools/codec-api.jar tools/verify-task.jar
~~~

**jdeps** primarily reveals static dependencies analyzed from bytecode. It does not necessarily catch classes loaded dynamically via reflection, `ServiceLoader`, or class names read from configuration. Therefore, cross-check `jdeps` results against the stack trace and how the task actually runs.

When fixing, document which artifact provides the dependency and pin the appropriate version. Add only the required dependencies to the classpath; copying every JAR from another directory can introduce API conflicts.

### Step 6 — Distinguish a Missing Class from Initialization Failures

A static initializer can cause:

~~~text
java.lang.ExceptionInInitializerError
Caused by: java.lang.IllegalStateException: Missing config
...
java.lang.NoClassDefFoundError: Could not initialize class com.example.Config
~~~

The issue may be a required config file, file read permissions, or initialization logic; **the class is not necessarily missing**. Locate the first failure and actual cause before adding JARs.

For **UnsupportedClassVersionError**, check the JDK version Ant runs on and the class file level:

~~~bash
javap -verbose -classpath tools/verify-task.jar com.example.ant.VerifyTask
~~~

In the output, **major version 61** corresponds to Java 17 and **major version 65** corresponds to Java 21. If the task was compiled for Java 21 while Ant runs on Java 17, run Ant with a suitable JDK or recompile the task with a compatible **--release** level. Adding classpath entries cannot fix a bytecode version mismatch.

For **NoSuchMethodError**, **NoSuchFieldError**, or linkage conflicts, look for duplicate dependencies containing the same class name across multiple JARs. A task compiled against a newer library version while Ant loads an older version can find the class yet fail to find the method expected by the bytecode.

### Step 7 — Isolate Global Library Effects

Some Ant installations have JARs inside **ANT_HOME/lib** or personal libraries in **~/.ant/lib**; the **-lib** flag also adds libraries at runtime. These can make one machine pass while CI fails, or vice versa.

Ant provides useful options for comparison:

~~~bash
ant -nouserlib -f build.xml -verbose verify
ant -noclasspath -f build.xml -verbose verify
~~~

**-nouserlib** ignores user-level Ant libraries; **-noclasspath** ignores the **CLASSPATH** environment variable when launching Ant. These commands isolate sources of discrepancy. They **do not automatically supply** JARs that `taskdef` actually needs.

If the error disappears only when using **-nouserlib**, compare libraries in the user directory. If behavior changes with **-noclasspath**, check the `CLASSPATH` variable and launcher setup. Do not rely on randomly editing machine-wide libraries as a long-term solution.

## 5. Minimal Example: Self-Compiled and Self-Loaded Custom Task

A small example helps verify the mechanism before returning to a complex project.

### Structure

~~~text
ant-task-demo/
├── build.xml
└── src/tasks/com/example/ant/HelloTask.java
~~~

File **HelloTask.java**:

~~~java
package com.example.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.Task;

public final class HelloTask extends Task {
    @Override
    public void execute() throws BuildException {
        log("Custom task loaded successfully", Project.MSG_INFO);
    }
}
~~~

File **build.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="hello-ant-task" default="run" basedir=".">
    <property name="task.src" location="src/tasks"/>
    <property name="task.classes" location="build/task-classes"/>

    <path id="task.compile.classpath">
        <pathelement location="${ant.home}/lib/ant.jar"/>
    </path>

    <target name="compile-task">
        <mkdir dir="${task.classes}"/>
        <javac srcdir="${task.src}"
               destdir="${task.classes}"
               includeantruntime="false"
               encoding="UTF-8"
               classpathref="task.compile.classpath"/>
    </target>

    <target name="run" depends="compile-task">
        <path id="task.runtime.classpath">
            <pathelement location="${task.classes}"/>
        </path>

        <taskdef name="hello"
                 classname="com.example.ant.HelloTask"
                 classpathref="task.runtime.classpath"/>

        <hello/>
    </target>
</project>
~~~

Run with:

~~~bash
ant -f build.xml run
~~~

Explanation:

- **ant.jar** is placed on the **compile classpath** because custom tasks extend Ant's API. The example path fits standard Ant distributions; when an environment packages Ant differently, identify the JAR providing the actual Ant API.
- **build/task-classes** is on **`taskdef`'s runtime classpath** because this root contains the **com/example/ant/** package.
- The **run** target depends on **compile-task**, ensuring class files are generated before `taskdef` needs them.
- When `HelloTask` uses additional libraries, supply the corresponding dependencies to both the compiler and the task's runtime classloader as actually needed.

Imagine changing the runtime path from **build/task-classes** to **build**: the classloader will look for **build/com/example/ant/HelloTask.class**, whereas the real file sits at **build/task-classes/com/example/ant/HelloTask.class**. Being off by just one directory level is enough to cause a class-loading failure.

## 6. When Tasks Are Packaged with Antlib

An Antlib can contain:

~~~text
org/example/ant/antlib.xml
org/example/ant/HelloTask.class
~~~

Contents of resource **org/example/ant/antlib.xml**:

~~~xml
<antlib>
    <taskdef name="hello"
             classname="org.example.ant.HelloTask"/>
</antlib>
~~~

A buildfile can register it:

~~~xml
<project name="antlib-demo"
         default="run"
         xmlns:custom="antlib:org.example.ant">
    <path id="antlib.path">
        <pathelement location="tools/example-antlib.jar"/>
    </path>

    <taskdef uri="antlib:org.example.ant"
             resource="org/example/ant/antlib.xml"
             classpathref="antlib.path"/>

    <target name="run">
        <custom:hello/>
    </target>
</project>
~~~

Here **three independent links** must align:

1. **resource** is the actual XML resource path inside the JAR. If **org/example/ant/antlib.xml** is missing, Ant can report it failed to load definitions from the resource.
2. **classname** inside the XML must match the packaged Java class and its runtime dependencies.
3. **uri** on `taskdef` must match the **xmlns:custom** namespace used to invoke **custom:hello**; the name **hello** must be declared in `antlib`.

If the error is **Could not load definitions from resource ...**, inspect the XML resource first. If the resource loads yet the class fails to load, return to classpath/classname. If the class exists yet Ant reports the task name undefined, check the URI and task name. Diagnosing at the right layer prevents changing the JAR, XML, and buildfile all at once.

## 7. Real-World Scenarios and Remedies

| Symptom | Suggested cause | Priority action |
|---|---|---|
| IDE succeeds, terminal fails `taskdef` | IDE has a different Ant/JDK or extra libraries | Compare runtimes; make `taskdef` classpath explicit |
| Windows passes, Linux CI reports missing class | Case mismatch, path, unbuilt or unchecked-out file | Check filename, `basedir`, and actual file existence |
| JAR has `VerifyTask`, `NoClassDefFoundError` for `JsonCodec` | Missing indirect runtime dependency | Locate JAR containing `JsonCodec`, declare in path |
| First `ExceptionInInitializerError`, then `Could not initialize class` | Static initialization failed | Find first cause, fix config or logic |
| Upgraded library then `NoSuchMethodError` | Compile API differs from runtime API | Remove duplicate/wrong-version JAR, pin dependencies |
| Task built with JDK 21, Ant runs on Java 17 | Incompatible class-file version | Switch runtime JDK or compile with compatible `--release` |
| Ant cannot find `antlib.xml` | Resource not at right entry inside JAR | Verify with `jar tf` and repackage |
| Custom task unrecognized with prefixed name | Wrong namespace URI or task name | Cross-check `uri`, `xmlns`, and `antlib.xml` |
| Works only after adding `-lib` | Relies on globally loaded library | Move dependency into a controlled local classpath |

### 7.1. JAR Is Downloaded Only After `taskdef` Runs

Example:

~~~xml
<taskdef name="analyze"
         classname="com.example.ant.AnalyzeTask"
         classpath="build/downloaded/analyze-task.jar"/>
~~~

If the JAR download target has not run when Ant reaches `taskdef`, the path points to a non-existent file. Ensure the dependency-preparation task runs **before** the custom task registration task—for instance, place `taskdef` inside a target that properly depends on the preparation target. A JAR appearing after the classloader attempts to load the class will not rescue an already-failed registration.

### 7.2. Task Loads, Yet Failure Appears Only on One Execution Branch

A task may initialize and log normally, yet when exporting a report hit:

~~~text
java.lang.NoClassDefFoundError: com/example/reports/PdfWriter
~~~

Because the JVM may only link certain classes when that code branch executes, **a successful `taskdef` does not prove all runtime dependencies are complete**. Find the named class and the library providing it, then inspect the runtime path.

### 7.3. Two JARs Contain the Same Class

Suppose **report-api-v1.jar** and **report-api-v2.jar** both contain **com.example.report.ReportApi**. The task was compiled against API v2, yet runtime loads API v1. The JVM finds **ReportApi** so no `ClassNotFoundException` occurs, but the new method invoked by the task does not exist in v1, causing **NoSuchMethodError**.

Therefore, when a class exists yet errors persist, check for **multiple versions of the same class**, ordering, and the actual classloader behavior. Adding the new JAR while leaving the old version loaded does not guarantee fixing the root cause.

## 8. Recording Evidence for Teammates to Reproduce

A technical report should specify:

~~~text
Build file       : build.xml
Target           : verify
Failing line     : 24
Ant version      : <output from ant -version>
Java runtime     : <from ant -diagnostics>
Task name        : verify
Task classname   : com.example.ant.VerifyTask
Task classpath   : <resolved path>
Primary exception: taskdef class ... cannot be found
Nested cause     : NoClassDefFoundError: com/example/codec/JsonCodec
Inspected JAR    : verify-task.jar
Class entry      : com/example/ant/VerifyTask.class
Missing artifact : <JAR expected to provide JsonCodec>
~~~

This is a **report template**, not actual run output. If failures differ across environments, include checksums/versions of the JARs to prove both machines hold the same artifacts. In PowerShell:

~~~powershell
Get-FileHash tools/verify-task.jar -Algorithm SHA256
~~~

Identical JAR filenames do not guarantee identical bytes inside. Keep the stack trace excerpt with the nested cause, while removing sensitive details before sharing logs.

## 9. Investigation Branching Diagram

~~~mermaid
flowchart TD
    A["Ant reports taskdef or class loading error"] --> B{"Task name undefined?"}
    B -->|Yes| C["Check taskdef, Antlib URI, and task name"]
    B -->|No| D{"ClassNotFoundException or cannot be found?"}
    D -->|Yes| E["Check classname, classpath, basedir, and JAR class entry"]
    D -->|No| F{"NoClassDefFoundError?"}
    F -->|Yes| G{"Could not initialize class?"}
    G -->|Yes| H["Find the first ExceptionInInitializerError"]
    G -->|No| I["Trace runtime dependencies and classloader"]
    F -->|No| J["Check Java version, linkage, and task config"]
    C --> K["Cross-check JARs, debug logs, and actual config"]
    E --> K
    H --> K
    I --> K
    J --> K
    K --> L["Fix the exact error source and re-run reproduction"]
~~~

## 10. Principles to Remember

**`taskdef` registers the task; `classpathref` helps Ant locate the task bytecode and required libraries.** Declare paths to the exact classpath root/JAR, ensure availability at the right moment, and control runtime dependencies compatible with JDK/Ant.

**ClassNotFoundException** usually involves a failed by-name class load request. **NoClassDefFoundError** indicates the JVM could not use a class definition when needed at runtime, or the class previously failed initialization. Read the **nested cause** and the first error before deciding to add JARs.

A repeatable workflow is: **reproduce command → read stack trace → identify classloader and path → inspect JAR entries → check dependencies/JDK → isolate conflicting libraries → fix project configuration**. It avoids temporary fixes that only work on a single machine.

### References

- Apache Ant Manual — [Taskdef](https://ant.apache.org/manual/Tasks/taskdef.html): defining custom tasks, classname, classpath, and resource.
- Apache Ant Manual — [Typedef](https://ant.apache.org/manual/Tasks/typedef.html): class loading and type/task declarations in Ant.
- Apache Ant Manual — [Running Ant](https://ant.apache.org/manual/running.html): `-verbose`, `-debug`, `-diagnostics`, `-lib`, `-nouserlib`, and `-noclasspath`.
- Apache Ant Manual — [Path-like Structures](https://ant.apache.org/manual/using.html#path): path, pathelement, and references.
- Java SE API — [ClassNotFoundException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassNotFoundException.html) and [NoClassDefFoundError](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/NoClassDefFoundError.html): meaning of class-loading errors in Java.
