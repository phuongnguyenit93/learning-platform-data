# Choosing an Executable and Memory Limits for External Compilers in Apache Ant

Apache Ant's javac task can compile Java source code right inside the JVM running Ant or launch a separate compiler process. When you need to choose the exact JDK used for compilation, isolate compiler memory, or tune the heap for large projects, you can enable fork and specify the javac executable.

Three attributes to distinguish:

- fork determines whether the compiler runs in a separate process.
- executable specifies the external compiler program invoked when fork is enabled.
- memoryInitialSize and memoryMaximumSize set the initial memory and heap limit for the JVM running the forked compiler.

These memory attributes do not adjust the heap of the Ant process itself. Understanding that boundary clearly helps resolve out-of-memory errors in the right process.

## 1. Two Ways Ant Invokes the Java Compiler

The javac task provides a unified interface for compiling source code. Depending on configuration, Ant can invoke the compiler in two ways.

### 1.1. Compiling in Ant's JVM

By default, fork is false. Ant uses the compiler through APIs inside the same JVM running the build:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false" />
~~~

In this mode:

- The compiler runs inside the Ant process.
- The executable, memoryInitialSize, and memoryMaximumSize attributes are not used to launch a separate compiler JVM.
- Memory used by the compiler resides inside Ant's JVM heap.
- Compiler adapter selection is controlled by the task's compiler attribute or the build.compiler property.

This approach is convenient for standard builds because no extra external process needs to be managed. However, if you need to invoke a specific javac binary or configure a dedicated heap for the compiler, the default mode does not meet that requirement.

### 1.2. Compiling in a Separate Process

Set fork="true" so Ant launches the compiler in a separate process:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       fork="true"
       includeantruntime="false" />
~~~

Ant then invokes an external compiler program. If executable is not specified, Ant runs the javac command using the environment's executable lookup mechanism, usually via PATH.

Fork mode is appropriate when:

- A specific JDK needs to be chosen for compilation.
- You want to separate the compiler heap from Ant's heap.
- You want to pass JVM options intended for the compiler.
- You need to run an external compiler executable configured by the build environment.

In return, the build must launch an extra process. Ensure the executable exists, has execute permissions, and is compatible with the source code and javac options being used.

## 2. Choosing a Compiler Adapter and Choosing an Executable Are Two Different Things

In the javac task, the compiler and executable attributes have distinct purposes.

| Attribute | Meaning |
|---|---|
| compiler | Selects the adapter Ant uses to communicate with a compiler type or version |
| fork | Selects whether to run the compiler in Ant's JVM or in a separate process |
| executable | Specifies the path to the external compiler program when fork=true |

Example:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       compiler="modern"
       fork="true"
       executable="/opt/jdk-21/bin/javac" />
~~~

compiler="modern" selects Ant's compiler adapter; executable points to the actual program file to run. Do not confuse compiler="..." with the path to javac.

If the project requires using a specific JDK build, specify executable explicitly and check that file's version. This prevents Ant from accidentally picking up a different javac on PATH.

Supported compiler adapter names and options can vary by Ant version. For new projects using standard javac, the default adapter is usually the appropriate choice; only set compiler when there is a specific compatibility reason.

## 3. Specifying the javac Executable

The executable attribute takes a path or compiler program name. Using an absolute path clearly identifies the JDK installation to use in the buildfile.

Example on Linux or macOS:

~~~xml
<property name="jdk.home" location="/opt/jdk-21" />
<property name="javac.executable"
          location="${jdk.home}/bin/javac" />

<target name="compile">
    <mkdir dir="build/classes" />

    <javac srcdir="src/main/java"
           destdir="build/classes"
           fork="true"
           executable="${javac.executable}"
           includeantruntime="false"
           encoding="UTF-8" />
</target>
~~~

Example on Windows:

~~~xml
<property name="jdk.home"
          location="C:/Program Files/Java/jdk-21" />
<property name="javac.executable"
          location="${jdk.home}/bin/javac.exe" />

<target name="compile">
    <mkdir dir="build/classes" />

    <javac srcdir="src/main/java"
           destdir="build/classes"
           fork="true"
           executable="${javac.executable}"
           includeantruntime="false"
           encoding="UTF-8" />
</target>
~~~

Paths in the examples should be replaced with the actual JDK location on the machine or build server. For paths containing spaces, declare properties with location or specify the path properly in XML; Ant treats this attribute as a program path rather than a manually concatenated shell command string.

### 3.1. Using JAVA_HOME as a Configuration Source

You can obtain the JDK location from the JAVA_HOME environment variable:

~~~xml
<property environment="env" />
<property name="jdk.home" value="${env.JAVA_HOME}" />
~~~

Then set executable appropriately for the operating system. Example on Unix-like systems:

~~~xml
<property name="javac.executable"
          location="${jdk.home}/bin/javac" />
~~~

On Windows:

~~~xml
<property name="javac.executable"
          location="${jdk.home}/bin/javac.exe" />
~~~

Ensure JAVA_HOME points to a JDK directory containing bin/javac. If JAVA_HOME points to a runtime that only has java without a compiler, Ant cannot compile with that executable.

Do not assume that java.home is always the desired JDK directory. That value may point to the runtime currently running Ant; if a different JDK is needed, configure jdk.home separately.

### 3.2. Verifying the Executable

Before running a build, you can verify the specified program:

~~~bash
/opt/jdk-21/bin/javac -version
~~~

On Windows:

~~~powershell
& "C:/Program Files/Java/jdk-21/bin/javac.exe" -version
~~~

The command should succeed and display the expected javac version. If it fails to run, check the path, execute permissions, environment variables, and JDK installation.

## 4. Memory Limits for the Compiler Using memoryInitialSize and memoryMaximumSize

When fork="true", the javac task supports two attributes to configure the heap of the JVM running the compiler:

- memoryInitialSize: initial heap size.
- memoryMaximumSize: maximum heap limit.

Example:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       fork="true"
       executable="${javac.executable}"
       memoryInitialSize="256m"
       memoryMaximumSize="2g"
       includeantruntime="false" />
~~~

Values such as 256m or 2g represent memory capacities. Ant translates these settings into JVM options for the compiler process, corresponding to -J-Xms and -J-Xmx when invoking javac.

Meaning:

- Xms is the initial heap requested by the compiler JVM.
- Xmx is the maximum heap limit the compiler JVM is permitted to use.
- memoryInitialSize is not a guarantee that the compiler will use that entire amount immediately at startup.
- memoryMaximumSize limits the heap, not the total RAM of the process; native memory and off-heap regions can still consume additional resources.

These attributes only take effect when the compiler is forked. If fork=false, setting memoryInitialSize or memoryMaximumSize does not increase Ant's heap.

### 4.1. Choosing Reasonable Heap Sizes

No single number suits every project. Heap size depends on source volume, type complexity, annotation processors, compiler plugins, and build machine resources.

Some reference starting points for testing:

| Build Scale / Characteristics | Reference Maximum Heap |
|---|---:|
| Small project, few modules | 512m |
| Medium project, many libraries | 1g |
| Large project, many modules or annotation processors | 2g or higher if the machine has enough RAM |

These are starting points, not mandatory quotas. Monitor memory usage and compilation times in the actual environment before increasing heap.

If memoryMaximumSize is set too low, the compiler may terminate with OutOfMemoryError. If set too high, multiple concurrent build processes can put pressure on RAM and the operating system.

### 4.2. Setting Only memoryMaximumSize When Needed

You can specify the maximum limit without setting the initial heap:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       fork="true"
       executable="${javac.executable}"
       memoryMaximumSize="1536m"
       includeantruntime="false" />
~~~

When memoryInitialSize is unspecified, the compiler JVM uses the JVM default. This is suitable when you only want to cap maximum memory to prevent the compiler from consuming too much.

If you need to control both initial and maximum sizes, set both. Do not mechanically set Xms equal to Xmx; doing so makes the JVM request a large heap upfront and can increase RAM pressure when running multiple builds concurrently.

## 5. Complete Example: Forked javac with Executable and Dedicated Heap

The example below illustrates a Java project using JDK 21, libraries in the lib directory, and the compiler running in a separate process.

Directory structure:

~~~text
inventory/
├── build.xml
├── src/
│   └── main/
│       └── java/
│           └── com/example/inventory/Main.java
├── lib/
│   ├── library-a.jar
│   └── library-b.jar
└── build/
    └── classes/
~~~

Buildfile on Linux or macOS:

~~~xml
<project name="inventory" default="compile" basedir=".">
    <property name="jdk.home" location="/opt/jdk-21" />
    <property name="javac.executable"
              location="${jdk.home}/bin/javac" />
    <property name="src.dir" location="src/main/java" />
    <property name="classes.dir" location="build/classes" />
    <property name="lib.dir" location="lib" />

    <path id="compile.classpath">
        <fileset dir="${lib.dir}">
            <include name="**/*.jar" />
        </fileset>
    </path>

    <target name="clean">
        <delete dir="build" />
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}" />

        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               fork="true"
               executable="${javac.executable}"
               memoryInitialSize="256m"
               memoryMaximumSize="2g"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="compile.classpath" />
        </javac>
    </target>
</project>
~~~

Run:

~~~bash
ant clean compile
~~~

Ant executes the clean target first, then compile. The javac task launches the configured executable, passes the classpath from JARs in lib, and assigns a 2 GB maximum heap limit to the compiler JVM.

For Windows, replace jdk.home with the JDK path on the machine and executable with bin/javac.exe. The rest of the buildfile can remain unchanged if paths are declared with appropriate properties.

## 6. Distinguishing Compiler Memory from Ant Memory

This is an important point when troubleshooting OutOfMemoryError.

When fork=true, at least two JVM processes are involved:

~~~text
Build machine
  |
  +-- JVM running Ant
  |     |
  |     +-- Reads build.xml
  |     +-- Orchestrates tasks and dependencies
  |     +-- Coordinates compiler
  |
  +-- JVM running javac (forked compiler)
        |
        +-- Reads source code
        +-- Parses and compiles
        +-- Generates .class files
~~~

memoryMaximumSize adjusts the heap of the JVM running the compiler. It does not change the heap of the JVM running Ant.

If the error occurs inside the compiler—for example, javac reports OutOfMemoryError while parsing source code or running annotation processors—consider increasing memoryMaximumSize.

If the Ant process itself runs out of memory while reading buildfile, processing many resources, or running other tasks, adjust Ant's JVM heap, typically via the ANT_OPTS environment variable or appropriate JVM launch options. For example:

~~~bash
ANT_OPTS="-Xms256m -Xmx1g" ant compile
~~~

On Windows PowerShell:

~~~powershell
$env:ANT_OPTS = "-Xms256m -Xmx1g"
ant compile
~~~

ANT_OPTS is used when launching Ant; flags inside it do not replace memoryMaximumSize of the forked compiler. Conversely, memoryMaximumSize does not fix out-of-heap errors in Ant itself.

## 7. When Should Fork Be Enabled?

Enable fork when there is a specific requirement:

- Need to choose a javac executable from a separate JDK.
- Want to cap compiler heap independently of Ant.
- Need to isolate the compiler from the build-orchestrating JVM.
- Want explicit control over which compiler version is invoked in CI.

Keep fork=false when the default compiler is suitable, the build does not need to specify an executable, and there is no need to separate memory. Running in the same JVM is usually simpler and avoids the overhead of spawning a separate process.

Enabling fork does not automatically make the compiler faster. Spawning a process has overhead; actual performance also depends on file count, dependencies, annotation processors, filesystem, and how well the javac task reuses prior outputs.

## 8. Common Errors and Troubleshooting

### 8.1. executable Is Not Used

If executable is declared while fork=false, Ant does not launch that executable in forked mode. Set fork="true" when you want to invoke an external program.

### 8.2. javac Not Found

Check:

- Does the executable path have the exact filename and extension?
- Does JAVA_HOME or jdk.home point to a JDK?
- Does the Ant process have execute permission on the file?
- Does the path contain spaces or special characters that need handling?
- Does the CI machine have the corresponding JDK installed?

You can run javac -version directly to confirm the executable works.

### 8.3. Still Out of Memory After Increasing memoryMaximumSize

First, identify which process reported the error. If the forked compiler reported OutOfMemoryError, inspect the heap limit, annotation processors, and project size. If Ant's JVM reported the error, adjust ANT_OPTS or the JVM options used to run Ant.

Also ensure the machine has sufficient RAM. Increasing Xmx above available RAM can cause the system to swap or kill the process.

### 8.4. Set memoryMaximumSize but Forgot fork

Both memoryInitialSize and memoryMaximumSize apply only to a forked compiler. When fork=false, they do not change Ant's JVM heap. Enable fork if you want to apply separate limits to the compiler.

### 8.5. Mistakenly Using java Instead of javac

The executable attribute of the javac task must point to the javac compiler program, not java. On a typical JDK, javac is located in the bin directory next to java.

### 8.6. Compiler Executable Differs from Application Runtime Java Version

The JDK used to compile can differ from the JDK used to run Ant or the application. Document the required JDK clearly and verify the actual compiler version. If the project specifies API or bytecode requirements, also configure release or source/target appropriate for the Ant and JDK versions in use.

### 8.7. Setting Heap Too Large on CI

A pipeline may run multiple jobs concurrently. If each compiler is given 4 GB of heap, multiple concurrent processes can exceed the build machine's RAM. Calculate total resources across all jobs and pick limits suited to actual concurrency.

## 9. Best Practices

- **Only enable fork when needed.** Do not add an external process if the default compiler already fits the project.
- **Specify executable from an explicit JDK configuration.** Avoid relying on an arbitrary javac on PATH when CI requires a deterministic version.
- **Use properties for JDK paths.** Separate jdk.home and javac.executable so they are easy to configure per environment.
- **Distinguish compiler and executable.** compiler chooses the adapter; executable chooses the external program.
- **Set heap limits based on measurements.** Start from a reasonable level, observe logs and RAM usage, then adjust.
- **Do not confuse compiler heap with Ant heap.** memoryMaximumSize applies only to the forked compiler JVM; ANT_OPTS configures the JVM running Ant.
- **Keep the classpath clear.** Use a Path with an id so the compiler receives the right class directories and required JARs.
- **Verify the actual javac version.** Run the executable with -version when diagnosing environments.
- **Account for parallel builds.** Combined heap across multiple forked compilers can exceed RAM even if individual jobs run fine.
- **Document environment requirements.** Build documentation should specify the minimum JDK, configuration paths, and how to run on Windows/Linux/macOS.

## 10. Conclusion

In Apache Ant, fork="true" instructs the javac task to run the compiler in a separate process. In that mode, executable selects the specific javac program, while memoryInitialSize and memoryMaximumSize configure the initial and maximum heap for the compiler JVM. These attributes do not adjust the memory of the JVM running Ant.

Choose fork when you need JDK control or separate compiler memory. Point executable directly to javac inside the JDK, choose heap sizes based on project size and machine resources, and distinguish compiler out-of-memory errors from Ant out-of-memory errors. Clear configuration keeps builds stable and reproducible between developer machines and CI.

## References

- [Apache Ant Javac Task](https://ant.apache.org/manual/Tasks/javac.html)
- [Apache Ant Running Ant](https://ant.apache.org/manual/running.html)
- [Java Compiler javac — Command Reference](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html)
