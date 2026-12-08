# Compiling in the Current JVM or in a Separate Process with fork

Apache Ant's `<javac>` task can compile Java source code right inside the JVM running Ant or launch the compiler in a separate process. Both approaches produce the same kind of output—class files—but differ in how the compiler is chosen, how memory is used, isolation level, and environment requirements.

By default, the `javac` task runs the compiler inside the current Ant process. When `fork="true"` is set, Ant invokes an external compiler program, typically the `javac` executable, in a separate process. Choosing the right mode aligns the build with the JDK, machine resources, and CI requirements.

## 1. Two Execution Modes of the javac Task

### 1.1. Compiling in the Current JVM: fork=false

When `fork` is not enabled, Ant uses the compiler inside the same JVM running Ant. This is the default mode of the `javac` task.

Example:

~~~xml
<target name="compile">
    <mkdir dir="build/classes" />

    <javac srcdir="src/main/java"
           destdir="build/classes"
           fork="false"
           includeantruntime="false"
           encoding="UTF-8" />
</target>
~~~

In this case:

- The Ant process starts the JVM.
- The `javac` task invokes the compiler through the adapter Ant uses.
- The compiler runs in the same process and shares that JVM's memory space.
- The JVM and JDK providing the compiler to Ant must match the selected compilation mode.

The advantage of this mode is not needing to spawn a separate compiler process for each invocation. Builds usually have lower startup overhead and simpler configuration. This is the right choice for standard projects when the JDK running Ant already provides the compiler the project needs.

The limitation is that the compiler shares JVM resources with Ant and other tasks. You cannot allocate a dedicated heap to the compiler as when running an external process. If the compiler or compiler libraries encounter classloader issues, they can also affect the Ant process.

### 1.2. Compiling in a Separate Process: fork=true

When `fork="true"` is set, Ant launches an external compiler instead of running the compiler inside the current JVM:

~~~xml
<target name="compile">
    <mkdir dir="build/classes" />

    <javac srcdir="src/main/java"
           destdir="build/classes"
           fork="true"
           includeantruntime="false"
           encoding="UTF-8" />
</target>
~~~

Normally Ant locates the `javac` executable via the Java environment and `PATH`. If a specific compiler needs to be chosen, you can set the `executable` attribute:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       fork="true"
       executable="/opt/jdk-17/bin/javac"
       includeantruntime="false" />
~~~

The path above is a Linux example. On Windows, use the path to `javac.exe` of the chosen JDK. If `executable` is not specified, Ant uses its environment-based compiler lookup.

With fork mode:

- Ant still runs in the initial JVM.
- Ant creates a new operating system process to run the compiler.
- The compiler uses the JVM and JDK corresponding to the invoked executable.
- The compiler process has its own memory space and lifecycle.
- Ant waits for the compiler to finish and then processes its exit code and result.

The advantage is being able to choose a JDK compiler different from the JDK running Ant, set separate memory limits, and isolate certain compiler issues from the Ant JVM. Conversely, each invocation must launch an external process, requires the compiler executable to exist, and the build must handle environment differences across machines.

## 2. Comparing fork=false and fork=true

| Criterion | fork=false | fork=true |
|---|---|---|
| Execution location | Inside the JVM running Ant | In a separate compiler process |
| Compiler | Loaded and invoked inside Ant's JVM | Invoked via an external executable |
| Compiler JDK | Tied to the JDK/runtime supplying the compiler to Ant | Can be chosen via executable or PATH environment |
| Memory | Shares Ant's JVM heap | Memory can be configured for the forked compiler |
| Process isolation | Compiler and Ant share the same process | Compiler has its own process |
| Startup overhead | Lower since no separate compiler process is created | Adds process startup and teardown overhead |
| Custom executable | Not applicable in forked manner | Can specify executable |
| Suitable when | Standard builds, unified JDK environment | Need a separate JDK, dedicated memory, or compiler isolation |

Neither mode is always faster in every project. Actual duration depends on source code size, number of javac invocations, compiler, disk speed, cache, and machine resources. For large builds, measure on the same environment before deciding.

## 3. Relationship Between the JVM Running Ant and the Compiling JDK

### 3.1. When Not Forked

When `fork=false`, the compiler runs in Ant's JVM. Therefore, the JDK used to launch Ant also determines which compiler the task can use.

Example:

~~~text
JAVA_HOME=/opt/jdk-17
ant compile
~~~

If Ant is started using JDK 17, the compilation task in that JVM uses the compiler provided by JDK 17. You cannot simply put a different `javac` path on `PATH` and expect in-process mode to switch automatically to that JDK's compiler.

On modern Java systems, the compiler is provided by the JDK, usually through the JDK's compiler module. If Ant is run using a runtime environment without a compiler, the task may not be able to compile in-process. Ensure Ant is launched with an appropriate full JDK.

### 3.2. When Forked

When `fork=true`, you can choose a compiler executable different from the JDK running Ant:

~~~xml
<property name="javac.executable"
          value="/opt/jdk-21/bin/javac" />

<target name="compile">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           fork="true"
           executable="${javac.executable}"
           includeantruntime="false" />
</target>
~~~

Ant may be running on JDK 17 while the external compiler is JDK 21. In that case, check separately:

- The Java version running Ant.
- The compiler executable version.
- The target Java version the application must support.
- The compiler options and APIs used by the source code.

Example checking the chosen executable:

~~~text
/opt/jdk-21/bin/java -version
/opt/jdk-21/bin/javac -version
~~~

On Windows, you can run:

~~~powershell
& "C:\Java\jdk-21\bin\java.exe" -version
& "C:\Java\jdk-21\bin\javac.exe" -version
~~~

Do not rely solely on `java -version` output in a terminal to conclude that the forked compiler is using the right JDK. Check the exact executable invoked by the `javac` task directly.

### 3.3. Choosing the Output Java Version

The JDK used for compilation and the application's target Java version are two distinct concepts. For example, JDK 21 can produce output compatible with Java 17 if supported by the compiler and configuration.

With Ant and compilers supporting the `release` attribute, you can use:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       release="17"
       includeantruntime="false" />
~~~

The release option lets the compiler enforce the language level, bytecode, and platform APIs for the target version. If using JDK 8, `--release` does not exist; you must use appropriate source/target settings and take measures to ensure source code does not call APIs introduced only in newer JDKs.

When forking the compiler to a different JDK, verify that your Ant version supports the compiler attributes you want to use and that the actual compiler executable accepts those options.

## 4. Controlling Memory for the Forked Compiler

### 4.1. Why Is Dedicated Memory Needed?

When the compiler runs in Ant's JVM, it uses that JVM's heap. If a build has many tasks and the compiler also consumes substantial memory, an out-of-heap error may occur in the Ant process.

When the compiler is forked, Ant can pass memory settings to the compiler process. Two commonly used attributes are:

- `memoryInitialSize`: initial heap size of the forked compiler.
- `memoryMaximumSize`: maximum heap limit of the forked compiler.

Example:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       fork="true"
       memoryInitialSize="128m"
       memoryMaximumSize="1024m"
       includeantruntime="false" />
~~~

The values above are examples. Adjust them according to project size, machine memory, and how many compiler processes may run concurrently. These memory attributes are meaningful only when the compiler is forked; they do not set a separate heap for the compiler when `fork=false`.

### 4.2. Do Not Increase Heap Arbitrarily

Increasing memoryMaximumSize can help large projects avoid OutOfMemoryError in the compiler process, but it also increases the maximum memory a process can consume.

If CI runs multiple jobs in parallel and each job forks a compiler with a large maximum heap, total memory demand can exceed machine or container limits. Account for concurrent processes, memory reserved for Ant, test runners, and other services.

When encountering an out-of-memory error, identify whether it happened in Ant's JVM or in the forked compiler:

- If the stack trace belongs to the Ant process while `fork=false`, check the heap configuration of the JVM launching Ant.
- If the forked compiler process failed, check memoryInitialSize/memoryMaximumSize and the javac logs.
- If CI is killed for exceeding container limits, check actual memory limits and pipeline concurrency.

## 5. Passing Options to the Compiler

### 5.1. Using compilerarg

The javac task allows passing additional arguments directly to the compiler using the compilerarg element:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       fork="true"
       includeantruntime="false">
    <compilerarg value="-Xlint:deprecation" />
    <compilerarg value="-Xlint:unchecked" />
</javac>
~~~

This example asks the compiler to display warnings about deprecated APIs and unsafe generic operations. Compiler-supported options depend on the JDK version.

You can pass an argument string or multiple compilerarg elements. For values containing spaces, use appropriate attributes and quoting per Ant syntax. Do not concatenate a complete shell command string into compilerarg; Ant passes arguments to the compiler using its own structure.

### 5.2. Using compilerclasspath for the Compiler Adapter

Ant supports adapters for working with different compilers. The `compilerclasspath` attribute relates to the classpath used to load the compiler adapter implementation in the Ant environment. It is distinct from the `classpath` element inside javac used for application source code.

Distinction:

| Configuration | Purpose |
|---|---|
| `<classpath>` inside `<javac>` | Dependencies that the source code being compiled needs to reference |
| `compilerclasspath` | Classes and libraries Ant needs to load the compiler adapter in the appropriate mode |
| `executable` | External compiler program when forked |
| `<compilerarg>` | Additional arguments passed to the compiler |

Do not put application libraries in compilerclasspath just because source code needs them; use the classpath element meant for javac. Similarly, compilerclasspath is not the application's runtime classpath.

## 6. Example build.xml Supporting Fork Mode Selection

You can use a property to choose the compilation mode by environment:

~~~xml
<project name="compile-modes" default="compile" basedir=".">

    <property name="src.dir" location="${basedir}/src/main/java" />
    <property name="classes.dir" location="${basedir}/build/classes" />

    <!-- Default to using compiler inside Ant's JVM. -->
    <property name="compile.fork" value="false" />

    <path id="compile.classpath">
        <fileset dir="${basedir}/lib" includes="*.jar" />
    </path>

    <target name="prepare">
        <mkdir dir="${classes.dir}" />
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               fork="${compile.fork}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="compile.classpath" />
            <compilerarg value="-Xlint:deprecation" />
        </javac>
    </target>

</project>
~~~

By default, running:

~~~text
ant compile
~~~

will use in-process mode because compile.fork has the value false.

To fork the compiler:

~~~text
ant -Dcompile.fork=true compile
~~~

If a specific compiler needs to be chosen, you can add an executable property to the buildfile or configure it per environment:

~~~xml
<property name="javac.executable" value="javac" />

<target name="compile-forked" depends="prepare">
    <javac srcdir="${src.dir}"
           destdir="${classes.dir}"
           fork="true"
           executable="${javac.executable}"
           memoryMaximumSize="1024m"
           includeantruntime="false">
        <classpath refid="compile.classpath" />
    </javac>
</target>
~~~

The forked target can be invoked with:

~~~text
ant -Djavac.executable=/opt/jdk-21/bin/javac compile-forked
~~~

On Windows, pass the path to `javac.exe` using the syntax of your shell. If executable is simply `javac`, the process must be able to locate it via `PATH`.

This example buildfile assumes the lib directory and source code exist. If the lib directory might not exist, adjust the fileset or create that directory before running the build.

## 7. When Should You Choose fork=false?

Choose in-process when:

- Ant is launched with a full JDK and the corresponding compiler meets project requirements.
- The build does not need to select a different javac executable.
- Source code size and memory usage fit within Ant's JVM.
- You want to reduce the overhead of spawning a separate compiler process.
- There are no conflicts between the compiler, compiler adapter, and libraries loaded in Ant's JVM.

This is a reasonable choice for most simple Java builds. It keeps the configuration concise and ensures the JDK running Ant is also the compiling JDK, reducing the risk of accidentally using two different Java versions.

If CI or an IDE launches Ant with its own JDK, ensure that JDK matches compiler requirements. Do not assume the project JDK selected in an IDE is always the JDK running Ant.

## 8. When Should You Choose fork=true?

Choose fork when there is a clear technical reason:

- Need to compile with a JDK different from the JDK running Ant.
- Need to specify the exact compiler executable.
- Need to allocate a dedicated heap for the compiler.
- Compiler or adapter causes classloader conflicts inside Ant's JVM.
- Want to isolate compiler crashes or internal state from the Ant process.
- Need to test multiple compiler versions on the same build machine.

For example, a project must run Ant with JDK 17 yet verify compilation compatibility with JDK 21. You can use fork and executable pointing to JDK 21. However, both the target Java version and project dependencies must be checked for the result to be meaningful.

Do not enable fork simply because it sounds like the "stronger" option. Forking adds process overhead and can make CI configuration more complex. If you do not need a separate JDK, dedicated memory, or compiler isolation, the default mode is usually sufficient.

## 9. Differences to Watch Out For in CI and IDEs

### 9.1. JAVA_HOME and PATH

When forking, Ant must locate the right compiler executable. If `JAVA_HOME` and `PATH` point to two different JDKs, the result may not match expectations.

Check environment on Linux/macOS:

~~~bash
echo "$JAVA_HOME"
command -v java
command -v javac
java -version
javac -version
~~~

On PowerShell:

~~~powershell
$env:JAVA_HOME
Get-Command java
Get-Command javac
java -version
javac -version
~~~

If the build uses the executable attribute, check that exact path. The output of `command -v javac` or `Get-Command javac` only shows what the shell finds; it does not prove the Ant task is using the same executable if configured separately.

### 9.2. IDEs May Run Ant with a Different JDK

An IDE may have multiple Java selections:

- The JDK used to run the IDE itself.
- The JDK used for the project.
- The JDK used for the Ant runner.
- The compiler JDK specified via executable when forking.

When a build succeeds in the terminal but fails in the IDE, check the Ant runner's JDK and fork settings. When a build succeeds in the IDE but fails in CI, check the CI runner's JDK environment and PATH.

### 9.3. Parallel CI Runs

If multiple targets or jobs fork the compiler simultaneously, each process can consume extra memory and CPU resources. Consider the number of concurrent processes, heap per process, and container limits. Do not set memoryMaximumSize too high if multiple jobs can run concurrently on a single runner.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| In-process cannot find compiler | Ant running on a runtime without a compiler or unsuitable JDK | Launch Ant with a full JDK; check JDK running Ant |
| Fork reports javac not found | Executable not on PATH or executable path is wrong | Set PATH properly or point executable to the JDK's javac |
| Terminal and CI use different javac versions | Inconsistent JAVA_HOME/PATH or executable configuration | Print compiler version and verify actual path in each environment |
| In-process hits OutOfMemoryError | Compiler and Ant share JVM heap | Adjust heap of JVM running Ant or consider forking |
| Forked compiler runs out of memory | Heap allocated to forked compiler too low or many concurrent processes | Adjust memoryInitialSize/memoryMaximumSize and concurrency |
| Compiler argument unrecognized | Option unsupported by current JDK or passed incorrectly | Check javac -version and compilerarg syntax |
| Source compiled with new JDK fails on old Java | Bytecode version or API exceeds target runtime | Use appropriate release and verify on actual runtime |
| Classpath contains unexpected Ant libraries | includeantruntime is enabled | Set includeantruntime="false" and declare app dependencies separately |
| Fork slower than expected | Process startup overhead, many javac calls, or heavy I/O | Measure timing, group compile targets sensibly, and fork only when needed |
| Local machine builds fine but IDE fails | IDE runs Ant with a different JDK | Check Ant runner configuration and project JDK |

When investigating, gather the Ant version, the JDK running Ant, and the compiler executable. Do not merely toggle fork and assume the issue is fixed; determine exactly which process lacks a compiler, lacks memory, or uses the wrong Java version.

## 11. Checklist for Choosing Compilation Mode

Before configuring the javac task, determine:

- Which JDK is running Ant?
- Does that JDK include the compiler needed for in-process mode?
- Does the project require a different compiler executable?
- If forking, which executable will be invoked?
- What is the application's target Java version?
- Does the forked compiler need dedicated memory allocation?
- Does the compiler need extra arguments via compilerarg?
- Is the application classpath separated from Ant libraries?
- Do the IDE and CI use the same JDK/compiler configuration?
- When forking multiple jobs, are memory and CPU limits sufficient?

If all answers align with the JDK running Ant, using the default `fork=false` is usually sufficient. If a separate compiler, dedicated heap, or process isolation is needed, configure `fork=true` and specify executable explicitly.

## 12. Maintenance Principles

- Understand that `fork=false` is the default mode and the compiler runs in Ant's JVM.
- Use `fork=true` when a separate compiler process is needed.
- Use `executable` to specify an exact compiler when forking.
- Only use `memoryInitialSize` and `memoryMaximumSize` for forked compilers.
- Use `compilerarg` for javac arguments; do not confuse it with source code classpath dependencies.
- Keep `includeantruntime="false"` for standard applications and declare dependencies explicitly.
- Verify the actual JDK version, especially in IDEs and CI.
- Choose `release` or source/target settings suited to the target runtime.
- Measure performance and memory in real environments before changing modes across the entire project.

Choosing between compiling in the current JVM and forking the compiler is a decision about execution environment, resources, and JDK control. When you clearly understand which process runs the compiler, which executable is used, and which classpath serves the source code, Ant builds become much more predictable across both developer machines and CI.
