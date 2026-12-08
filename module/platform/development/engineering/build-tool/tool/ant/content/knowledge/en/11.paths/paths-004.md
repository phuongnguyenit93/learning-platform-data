# Distinguishing Ant, compiler, application, and test classpaths

In a Java project using Apache Ant, the term "classpath" appears in many places, but it does not always refer to the same list of libraries. Ant has a classpath for loading Ant itself and extension tasks; the compiler needs a classpath to locate classes referenced by source code; the application needs a classpath at runtime; and test code additionally needs test classes and testing libraries.

If these classpaths are mixed into a single list, the build may accidentally use Ant's internal libraries to compile the application, work on a developer's machine but miss dependencies upon deployment, or package JUnit into the production artifact. Good organization means defining classpaths according to the exact stage and purpose they serve.

## 1. Four types of classpaths to distinguish

| Classpath type | Who uses it? | What does it contain? | Purpose |
|---|---|---|---|
| Ant runtime classpath | The JVM running Ant and Ant's class loader | Ant core, extension tasks, libraries needed to load tasks/types | Helps Ant start up and recognize tasks, data types, and listeners |
| Compiler classpath | The Java compiler invoked by the javac task | Compiled classes and JARs referenced by source code | Helps the compiler locate external data types and APIs during compilation |
| Application runtime classpath | The JVM running the application | Compiled class directories and dependencies needed when the application executes | Helps the JVM load classes used by the application at runtime |
| Test classpath | Compiler and test runner | Application classes, test classes, application dependencies, and testing libraries | Helps compile and execute tests in the right environment |

These lists may share some of the same JARs, but they do not have the same scope. For example, a logging library may be needed on both the compiler classpath and the application runtime classpath; JUnit is typically only needed on the test classpath; an Ant custom task library is needed on the Ant runtime classpath.

Overview diagram:

```text
JVM launching Ant
    |
    +-- Ant runtime classpath
    |      +-- Ant core
    |      +-- ant-junit / custom task libraries
    |      +-- task definitions
    |
    +-- build.xml
           |
           +-- javac
           |      +-- Compiler classpath
           |      +-- src/main/java
           |      +-- build/classes
           |
           +-- java
           |      +-- Application runtime classpath
           |      +-- build/classes
           |      +-- application libraries
           |
           +-- test runner
                  +-- Test classpath
                  +-- build/classes
                  +-- build/test-classes
                  +-- application and test libraries
```

The important point is that Ant orchestrates these stages, yet each tool or process has its own class-loading rules.

## 2. Ant runtime classpath

### 2.1. Used to load Ant and extensions

Ant runs inside a JVM. That JVM needs to find Ant core classes and the libraries required to start Ant. When a build uses optional tasks or custom tasks, the classes implementing those tasks must also be found by Ant's class loader.

For example, suppose a project uses Ant's optional JUnit task. The JUnit task implementation (usually the ant-junit library matching the Ant version in use) must be present in Ant's task-loading environment. The JUnit framework that the tests run against is a dependency of the test runner. The two libraries may be related, but they play different roles.

Some ways to add libraries to the Ant runtime classpath:

- Place extension libraries in the lib directory of the Ant installation, if that is the management approach chosen by the project.
- Use the `-lib` command-line option to add a directory or JAR to Ant's classpath for that run.
- Declare a dedicated classpath for a task/type using the task's own configuration, such as the classpath attribute on taskdef when loading a custom task.

Example running Ant with a custom task library:

```text
ant -lib tools/ant-tasks/custom-task.jar build
```

The `-lib` option affects Ant's class-loading environment. It does not automatically add that JAR to the classpath used by javac to compile the application, nor does it automatically add that JAR to the classpath of the JVM running the application.

### 2.2. Loading a custom task with taskdef

A custom task can be declared in the build file using taskdef. Illustrative example:

```xml
<taskdef name="custom-check"
         classname="com.example.ant.CustomCheck"
         classpath="tools/ant-tasks/custom-task.jar" />

<target name="check">
    <custom-check />
</target>
```

The classpath attribute here helps Ant find the task implementation class. This is a classpath for loading the task, not the classpath of the application source code.

If the custom task also depends on other libraries, those libraries must also be loadable alongside the task. You can use a predefined path and reference it in taskdef if the configuration supports it:

```xml
<path id="custom.task.path">
    <pathelement location="tools/ant-tasks/custom-task.jar" />
    <pathelement location="tools/ant-tasks/helper.jar" />
</path>

<taskdef name="custom-check"
         classname="com.example.ant.CustomCheck"
         classpathref="custom.task.path" />
```

Check the syntax according to the version of Ant and taskdef in use. With taskdef, the classpathref attribute references a defined path; it applies to loading the task.

### 2.3. Do not include Ant libraries in the application just because Ant loaded them

A common mistake is assuming that if Ant can find a JAR, the application will also find that JAR. This is incorrect. The Ant runtime classpath only serves the Ant process and tasks running within that environment.

The javac task has the includeantruntime attribute to control whether Ant's runtime libraries are included on the compilation classpath. This attribute defaults to true in the javac task; for typical applications, you should set:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false" />
```

Disabling includeantruntime helps prevent application code from accidentally depending on Ant classes. If the application genuinely needs a library, declare that library in the compiler classpath and application runtime classpath accordingly.

## 3. Compiler classpath

### 3.1. What does the compiler need a classpath for?

When compiling a Java class, javac must resolve the types used by the source code. For example:

```java
import org.apache.commons.lang3.StringUtils;

public class GreetingService {
    public String normalize(String value) {
        return StringUtils.trimToEmpty(value);
    }
}
```

If the source code uses the Commons Lang library, the compiler must find the StringUtils class on the classpath. If the JAR is missing from the compiler classpath, compilation may fail with an error stating that the package or symbol does not exist.

In Ant, the compiler classpath is usually declared inside the javac task:

```xml
<path id="app.compile.classpath">
    <fileset dir="lib/compile" includes="*.jar" />
</path>

<target name="compile">
    <mkdir dir="build/classes" />

    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"
           encoding="UTF-8">
        <classpath refid="app.compile.classpath" />
    </javac>
</target>
```

Here, the path app.compile.classpath contains the JARs needed during compilation. The javac task uses that path to locate classes referenced by the source code.

### 3.2. Compiler classpath is not sourcepath

A classpath typically contains compiled classes and JAR libraries. Sourcepath indicates directories containing source code that the compiler can additionally search when resolving types.

In Ant, the javac task can declare a separate sourcepath:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false">
    <classpath refid="app.compile.classpath" />
    <sourcepath>
        <pathelement location="src/generated/java" />
    </sourcepath>
</javac>
```

Do not use sourcepath as a replacement for JAR libraries on the classpath. If a type exists only in a compiled library, that library must be put on the classpath. If a type is provided as additional source code, sourcepath can help the compiler locate that source code.

### 3.3. Compilation output can also be input to a subsequent compilation

In a multi-module project or a project with multiple source groups, the output of a base module can be a dependency of another module. For example, when compiling an adapter module that needs classes already compiled in build/classes:

```xml
<path id="adapter.compile.classpath">
    <pathelement location="build/classes" />
    <fileset dir="lib/compile" includes="*.jar" />
</path>

<target name="compile-adapter">
    <javac srcdir="src/adapter/java"
           destdir="build/adapter-classes"
           includeantruntime="false">
        <classpath refid="adapter.compile.classpath" />
    </javac>
</target>
```

This classpath includes the output of the base module and external dependencies. If the adapter module is compiled before the base module, the build must declare target dependencies to ensure the output already exists.

### 3.4. Include only necessary compile dependencies

Not every library present on the machine needs to be put on the compiler classpath. Only add dependencies that the source code actually references or that the compiler needs to process corresponding configurations.

Some dependencies are only needed at runtime, such as drivers or providers loaded dynamically by class name. Conversely, annotation processors or libraries used in source code may need to appear on the compiler classpath or processor path depending on compiler configuration. Distinguish directly referenced dependencies from dynamically loaded dependencies.

## 4. Application runtime classpath

### 4.1. The JVM needs a classpath when running the application

Successful compilation only proves that the compiler found the required types during compilation. When the application runs, the JVM must find every class that needs to be loaded at execution time.

For example, if GreetingService compiled cleanly, yet at runtime the JAR containing StringUtils is missing, the JVM may report NoClassDefFoundError or ClassNotFoundException depending on timing and how the class is loaded.

In Ant, the java task can receive a classpath for the application:

```xml
<path id="app.runtime.classpath">
    <pathelement location="build/classes" />
    <fileset dir="lib/runtime" includes="*.jar" />
</path>

<target name="run" depends="compile">
    <java classname="com.example.Main" fork="true">
        <classpath refid="app.runtime.classpath" />
    </java>
</target>
```

With fork="true", Ant launches a separate JVM for the application. The classpath declared in the java task will be used for that process. This is an observable and controllable way to run the application with a runtime classpath independent of Ant.

### 4.2. Compiler classpath and runtime classpath can differ

A library may be needed at compile time and also needed at runtime. However, there are libraries that serve only compilation or are only loaded at runtime. Therefore, do not assume the two classpaths must be completely identical.

Example:

| Dependency type | Compiler classpath | Application runtime classpath |
|---|---:|---:|
| API directly imported and used by source code | Yes | Usually yes |
| Implementation library called directly at runtime | Yes if source needs its types | Yes |
| Library loaded dynamically via ServiceLoader/reflection | May not be needed if not directly referenced | Yes if application needs the provider |
| Tool used only for code generation or build checks | May be on a separate compiler/tool path | No |
| Ant custom task library | No | No |

A common example is a compile-time API library with an implementation provided at runtime. In that case, the compiler only needs the API to compile, while the JVM needs the corresponding implementation during execution. The exact organization depends on library design and how the application loads it.

### 4.3. When running an application from a JAR

If the application is run via the java command with a class name, you can pass the classpath explicitly:

```text
java -cp "build/classes;lib/runtime/*" com.example.Main
```

On Linux or macOS, the classpath entry separator is typically a colon:

```text
java -cp "build/classes:lib/runtime/*" com.example.Main
```

In Ant, use the path data type rather than manually concatenating OS-specific separators. Ant converts paths appropriately for the running platform.

If running the application with java -jar, the JVM uses the JAR's manifest to determine the main class and can use the Class-Path attribute in the manifest to reference external JAR dependencies. Do not assume you can freely combine -jar and -cp to add external classpaths: when using -jar, a user-supplied classpath via -cp is ignored according to Java launch rules.

An application distributed as a directory might be organized as follows:

```text
dist/
├── application.jar
└── lib/
    ├── commons-lang3.jar
    └── logging-api.jar
```

If using the manifest Class-Path, paths are usually written relative to the main JAR's location, such as lib/commons-lang3.jar. Verify the manifest and actual directory structure in the distribution package.

## 5. Test classpath

### 5.1. Tests require more components than the application classpath

Tests typically directly reference application classes, test classes, and test framework libraries. When executing tests, the test runner also needs the application dependencies used by the code under test.

A typical test classpath includes:

- build/classes: compiled main classes.
- build/test-classes: compiled test classes.
- Application runtime libraries.
- Test framework and test utility libraries.
- Test resources copied to test output or a separate resources directory.

Do not include test classes or JUnit in the production application runtime classpath if the application does not need them in actual execution.

### 5.2. Separating the test compiler classpath

When compiling tests, the compiler needs to see application classes and the libraries referenced by test code. For example:

```xml
<path id="test.compile.classpath">
    <pathelement location="build/classes" />
    <fileset dir="lib/application" includes="*.jar" />
    <fileset dir="lib/test" includes="*.jar" />
</path>

<target name="compile-test" depends="compile">
    <mkdir dir="build/test-classes" />

    <javac srcdir="src/test/java"
           destdir="build/test-classes"
           includeantruntime="false"
           encoding="UTF-8">
        <classpath refid="test.compile.classpath" />
    </javac>
</target>
```

In this example, test.compile.classpath contains the application output, application dependencies, and test libraries. If test code uses JUnit, the JUnit API must be present here for the compiler to resolve the annotations and assertions used by the tests.

### 5.3. Separating the test runtime classpath

When running tests, the test runner needs both main classes and test classes:

```xml
<path id="test.runtime.classpath">
    <pathelement location="build/classes" />
    <pathelement location="build/test-classes" />
    <fileset dir="lib/application" includes="*.jar" />
    <fileset dir="lib/test" includes="*.jar" />
</path>
```

With the Ant JUnit task, you can reference this classpath:

```xml
<target name="test" depends="compile-test">
    <junit fork="true" printsummary="true" haltonfailure="true">
        <classpath refid="test.runtime.classpath" />
        <formatter type="plain" usefile="false" />
        <batchtest>
            <fileset dir="build/test-classes"
                     includes="**/*Test.class" />
        </batchtest>
    </junit>
</target>
```

This is an example for a test runner compatible with the Ant JUnit task. The project must have the appropriate Ant JUnit task and corresponding JUnit library. The Ant JUnit component must be loaded by Ant in the Ant runtime classpath; the JUnit framework and test libraries must be present in the test process's test runtime classpath. These two places may contain different JARs and should not be confused.

With other test frameworks or runners, task and classpath configuration may differ. The principle remains the same: the test runner must find test classes, application classes, and all dependencies needed at execution time.

### 5.4. Test resources also need to be included in test runtime

If tests read files in src/test/resources, the build must copy those files into the output used by the test runner. For example:

```xml
<target name="process-test-resources">
    <mkdir dir="build/test-classes" />
    <copy todir="build/test-classes">
        <fileset dir="src/test/resources" />
    </copy>
</target>

<target name="compile-test"
        depends="compile,process-test-resources">
    <javac srcdir="src/test/java"
           destdir="build/test-classes"
           includeantruntime="false">
        <classpath refid="test.compile.classpath" />
    </javac>
</target>
```

After copying, tests can load resources via the classpath if using appropriate relative paths. Test resources should not be included in the application JAR.

## 6. Organizing separate paths in build.xml

A maintainable build file typically defines paths by purpose rather than a single generic path named classpath. For example:

```xml
<project name="classpath-example" default="test" basedir=".">

    <property name="build.dir" location="${basedir}/build" />
    <property name="main.classes" location="${build.dir}/classes" />
    <property name="test.classes" location="${build.dir}/test-classes" />

    <!-- Application dependencies that may be needed at both compile and runtime. -->
    <path id="app.dependencies">
        <fileset dir="${basedir}/lib/application" includes="*.jar" />
    </path>

    <!-- Compiler needs application dependencies. -->
    <path id="app.compile.classpath">
        <path refid="app.dependencies" />
    </path>

    <!-- Application JVM needs main output and runtime dependencies. -->
    <path id="app.runtime.classpath">
        <pathelement location="${main.classes}" />
        <path refid="app.dependencies" />
    </path>

    <!-- Test compiler needs main classes and test libraries. -->
    <path id="test.compile.classpath">
        <pathelement location="${main.classes}" />
        <path refid="app.dependencies" />
        <fileset dir="${basedir}/lib/test" includes="*.jar" />
    </path>

    <!-- Test runner needs main classes, test classes, and test dependencies. -->
    <path id="test.runtime.classpath">
        <pathelement location="${main.classes}" />
        <pathelement location="${test.classes}" />
        <path refid="app.dependencies" />
        <fileset dir="${basedir}/lib/test" includes="*.jar" />
    </path>

    <target name="compile">
        <mkdir dir="${main.classes}" />
        <javac srcdir="${basedir}/src/main/java"
               destdir="${main.classes}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="app.compile.classpath" />
        </javac>
    </target>

    <target name="run" depends="compile">
        <java classname="com.example.Main" fork="true">
            <classpath refid="app.runtime.classpath" />
        </java>
    </target>

    <target name="process-test-resources">
        <mkdir dir="${test.classes}" />
        <copy todir="${test.classes}">
            <fileset dir="${basedir}/src/test/resources" />
        </copy>
    </target>

    <target name="compile-test"
            depends="compile,process-test-resources">
        <javac srcdir="${basedir}/src/test/java"
               destdir="${test.classes}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="test.compile.classpath" />
        </javac>
    </target>

    <!-- Test runner configuration is added according to the project's framework. -->
    <target name="test" depends="compile-test">
        <echo message="Run tests with test.runtime.classpath" />
    </target>

</project>
```

Each path has a distinct responsibility:

- app.dependencies is the application's shared set of dependencies.
- app.compile.classpath serves the compiler.
- app.runtime.classpath serves the JVM running the application.
- test.compile.classpath serves the compiler compiling tests.
- test.runtime.classpath serves the test runner.

The example has the test target print a message instead of running a specific framework, keeping the runner configuration independent of JUnit or another framework. When integrating a test runner, use test.runtime.classpath in the classpath element supported by the runner.

If an application library is only needed at runtime and is not directly referenced by source code, it can be placed only in app.runtime.classpath. If source code needs the library's API, add it to app.compile.classpath. Avoid putting all test libraries into app.dependencies, because doing so pollutes the application classpath with test-only dependencies.

## 7. Classpaths during packaging and deployment

The classpath in the build is not automatically preserved after packaging. When creating a JAR, the jar task generally packages the specified classes and resources; it does not automatically embed every JAR from the compiler classpath into the artifact.

There are three common ways to deploy dependencies:

1. Distribute the application JAR alongside a lib directory containing dependencies and run with an explicit classpath.
2. Record relative dependencies in the JAR's manifest Class-Path and preserve the distribution directory structure.
3. Build a single composite JAR containing application classes and dependencies (fat/uber JAR) using a specialized packaging process that handles duplicate resources and metadata.

Do not confuse the compiler classpath with the list of libraries to be packaged. If the build succeeds yet the distribution package is missing runtime JARs, the application can still fail when run on another machine.

With a directory package, the application JAR and libraries can be placed side by side:

```text
dist/
├── app.jar
└── lib/
    ├── dependency-a.jar
    └── dependency-b.jar
```

The launch script must construct a runtime classpath pointing to app.jar and the JARs in lib. If using the manifest Class-Path, paths in the manifest must match their actual locations in the package.

## 8. Java classpath and module-path

The classpath is the traditional mechanism for the JVM and compiler to locate classes belonging to the unnamed module. For modular Java projects using module-info.java, a module-path may be needed instead of only a classpath.

In the javac task, Ant has attributes/elements supporting the module path depending on the Ant and JDK versions. When working with the module system, distinguish:

- classpath: classes and JARs on the classpath, typically belonging to the unnamed module.
- module-path: named modules resolved according to the module system.
- processor path: a separate path for annotation processors if required by compiler configuration.

Do not move JARs arbitrarily between classpath and module-path. Module resolution, package accessibility, and dependency declarations differ. If a project does not use module-info.java yet, classpath remains the standard mechanism; if already modularized, design and verify the module-path according to the project's module structure.

## 9. Diagnosing classpath errors

| Symptom | Possible cause | Classpath to check |
|---|---|---|
| Ant reports custom task not found | Missing extension task JAR or task dependency | Ant runtime classpath, taskdef classpath |
| javac reports package or symbol does not exist | Missing library referenced by source code | Compiler classpath |
| Compilation succeeds but runtime throws NoClassDefFoundError | Dependency present at compile time but missing at runtime | Application runtime classpath |
| Test run reports test class not found | Test output not created or missing from runner classpath | Test runtime classpath |
| Tests do not recognize annotations or assertions | JUnit API missing when compiling tests | Test compiler classpath |
| Tests start but are missing application libraries | Test runner lacks the application's runtime dependencies | Test runtime classpath |
| Application works on developer machine but fails elsewhere | Developer machine has extra JARs outside the build, or distribution runtime classpath lacks dependencies | Application runtime classpath in the deployment package |
| Application unexpectedly sees Ant classes | includeantruntime enabled or shared classpath contains Ant libraries | Compiler classpath and Ant runtime leakage |

Some helpful commands and checks:

- Run Ant with `-verbose` to inspect tasks and the build process in greater detail.
- Print configured paths using pathconvert and echo.
- Inspect JAR contents using the jar tf command.
- Run the JVM with `-verbose:class` when needing to observe loaded classes; only applicable when the JVM is forked and JVM arguments can be passed.
- Compare the classpath in the build against the actual directory structure of the distribution package.

Example printing a path to the Ant log:

```xml
<pathconvert property="app.runtime.classpath.text">
    <path refid="app.runtime.classpath" />
</pathconvert>

<echo message="Application runtime classpath: ${app.runtime.classpath.text}" />
```

Pathconvert lets you inspect path entries after Ant converts them into an operating system path string. When verifying a specific classpath, print the exact path used by the task rather than printing a different path with a similar name.

## 10. Principles for organizing classpaths

- Use separate names for each purpose: ant task path, app compile path, app runtime path, test compile path, and test runtime path.
- Do not add Ant libraries to the application classpath just to fix missing dependency errors.
- Set includeantruntime="false" for regular application javac tasks, then explicitly declare the required libraries.
- Include application output in the test classpath so tests can access main classes.
- Include test output and test libraries in the test runtime classpath, not in the application artifact.
- Verify that runtime dependencies are distributed with the application or properly referenced in the manifest.
- Use path and refid to reuse path lists without manual string concatenation.
- If using module-info.java, check the module-path as well instead of looking only at the classpath.
- Verify classpaths in the CI environment and on the distribution package, not only on the developer machine.

When the classpaths for Ant, the compiler, the application, and tests are clearly separated, each stage receives the exact libraries it needs. This makes builds less dependent on personal machine environments, prevents tool libraries from leaking into the product, and makes missing dependency errors easier to pinpoint.
