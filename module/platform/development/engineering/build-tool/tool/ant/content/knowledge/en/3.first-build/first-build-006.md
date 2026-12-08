# Creating the init, compile, test, jar, and clean Chain

An Apache Ant build is typically divided into small targets, each responsible for a clearly named step. For a Java application, a basic chain can consist of `init` to prepare directories, `compile` to compile source code, `test` to run tests, `jar` to package, and `clean` to remove old build outputs.

The goal of this lesson is to create a complete `build.xml`, understand the execution order among targets, and know how to invoke individual steps or the entire workflow from the terminal. The example uses JUnit 4 to illustrate Ant's test task; the test configuration can be replaced with an appropriate runner if the project uses JUnit 5.

## 1. Understanding the Role of Each Target

Each target should represent an easily describable piece of work and be independently invocable when needed.

| Target | Responsibility | Main Output |
|---|---|---|
| `init` | Create required output directories | `build/classes`, `build/test-classes`, `build/reports`, `dist` |
| `compile` | Compile main source code | `.class` files in `build/classes` |
| `compile-test` | Compile test source code | `.class` files in `build/test-classes` |
| `test` | Run the test suite after compilation | Test results and reports in `build/reports` |
| `jar` | Package main classes into a JAR | `dist/hello-app.jar` |
| `clean` | Remove build-generated directories | Stale outputs are removed |

`compile-test` is a supporting target to keep test compilation separate. That way, the `test` target focuses on executing tests, while syntax or compilation errors in tests are caught in the preceding step.

Normally, `jar` runs only when tests succeed. If a test fails, Ant stops the build and does not produce a new release artifact. `clean` serves a different role: it removes outputs and is not a mandatory prerequisite for every build.

## 2. Sample Project Structure

Create a small project with the following layout:

```text
hello-app/
├── build.xml
├── lib/
│   ├── junit-4.13.2.jar
│   └── hamcrest-core-1.3.jar
├── src/
│   ├── main/
│   │   └── java/
│   │       └── com/example/App.java
│   └── test/
│       └── java/
│           └── com/example/AppTest.java
├── build/                 # created by Ant when running init
│   ├── classes/
│   ├── test-classes/
│   └── reports/
└── dist/                  # created by Ant when running init
```

`src/main/java` contains application source code. `src/test/java` contains test source code. `lib` holds test libraries used in this example. Both `build` and `dist` are automatically generated output directories, not places to store source code.

This example uses JUnit 4.13.2 and Hamcrest 1.3. Place both corresponding JARs into `lib` before running the build. The `<junit>` task also needs the `ant-junit` task library on Ant's own classpath, typically installed in `ANT_HOME/lib`. The project's JUnit/Hamcrest JARs and Ant's `ant-junit` JAR serve two distinct roles.

## 3. Creating Sample Source Code and Tests

Create `src/main/java/com/example/App.java`:

```java
package com.example;

public class App {

    public int add(int left, int right) {
        return left + right;
    }

    public static void main(String[] args) {
        App app = new App();
        System.out.println("2 + 3 = " + app.add(2, 3));
    }
}
```

Create `src/test/java/com/example/AppTest.java`:

```java
package com.example;

import org.junit.Test;

import static org.junit.Assert.assertEquals;

public class AppTest {

    @Test
    public void addsTwoNumbers() {
        App app = new App();

        assertEquals(5, app.add(2, 3));
    }
}
```

The test verifies the behavior of the `App` class. When the logic of `add` changes, the test step helps detect cases where the result is no longer as expected.

## 4. Declaring Properties and Classpath

At the top of `build.xml`, declare the application name, main class, and paths:

```xml
<project name="hello-app" default="build" basedir=".">
    <property name="app.name" value="hello-app"/>
    <property name="main.class" value="com.example.App"/>

    <property name="java.source" value="11"/>
    <property name="java.target" value="11"/>

    <property name="src.main" location="${basedir}/src/main/java"/>
    <property name="src.test" location="${basedir}/src/test/java"/>
    <property name="lib.dir" location="${basedir}/lib"/>

    <property name="build.dir" location="${basedir}/build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir" location="${build.dir}/test-classes"/>
    <property name="reports.dir" location="${build.dir}/reports"/>
    <property name="dist.dir" location="${basedir}/dist"/>

    <!-- Targets will be declared below. -->
</project>
```

`basedir` specifies the root directory so relative paths are resolved consistently. The `location` attribute declares a path, and Ant normalizes its value to an absolute path. Ant properties are immutable: once a property is set, subsequent declarations generally do not overwrite the old value. Therefore, declare default values intentionally and use command-line parameters to pass values that need overriding.

The test classpath needs to contain application classes, test classes, and JUnit/Hamcrest libraries:

```xml
<path id="test.classpath">
    <pathelement location="${classes.dir}"/>
    <pathelement location="${test.classes.dir}"/>
    <fileset dir="${lib.dir}">
        <include name="junit-*.jar"/>
        <include name="hamcrest-*.jar"/>
    </fileset>
</path>
```

`path` groups multiple classpath entries into a reference with an `id`. Tasks can reuse the reference via `refid`, keeping classpath configuration centralized in one place. If the project has separate dependencies for main source code, create an additional `main.classpath` and include only the required dependencies there; the current example has no external runtime libraries.

## 5. Creating the init Target

The `init` target prepares the directories where subsequent steps will write files:

```xml
<target name="init" description="Create build output directories">
    <mkdir dir="${classes.dir}"/>
    <mkdir dir="${test.classes.dir}"/>
    <mkdir dir="${reports.dir}"/>
    <mkdir dir="${dist.dir}"/>
</target>
```

The `<mkdir>` task creates a directory if it does not exist yet. If the directory already exists, the task does not disturb existing outputs. Thus, `init` can be invoked before multiple steps without needing manual directory checks using conditional statements.

Do not put source files into directories created by `init`. Outputs are kept separate so `clean` can safely delete build outputs without touching source code.

## 6. Creating the compile Target

The `compile` target depends on `init`, so Ant always prepares directories before invoking the compiler:

```xml
<target name="compile" depends="init"
        description="Compile main Java sources">
    <javac srcdir="${src.main}"
           destdir="${classes.dir}"
           encoding="UTF-8"
           source="${java.source}"
           target="${java.target}"
           includeantruntime="false"/>
</target>
```

The `<javac>` task finds Java files in `src.main` and writes bytecode to `classes.dir`. `encoding` sets the source encoding. `source` and `target` illustrate setting language and bytecode levels; choose values suited to the JDK your project supports. On newer JDKs, consider the `release` attribute if supported by your Ant version and compiler.

`includeantruntime="false"` prevents Ant's internal libraries from being inadvertently added to the compilation classpath. If the application uses external libraries, add the application classpath to the `javac` task:

```xml
<javac srcdir="${src.main}"
       destdir="${classes.dir}"
       includeantruntime="false">
    <classpath refid="main.classpath"/>
</javac>
```

Ant can recompile only modified sources based on timestamps. However, if a source file is deleted or the output structure changes, stale class files may remain behind. A clean build verifies that results do not depend on leftover files.

## 7. Creating the compile-test Target

Tests require compiled application classes and test libraries. Therefore, `compile-test` depends on `compile`:

```xml
<target name="compile-test" depends="compile"
        description="Compile test sources">
    <javac srcdir="${src.test}"
           destdir="${test.classes.dir}"
           encoding="UTF-8"
           source="${java.source}"
           target="${java.target}"
           includeantruntime="false">
        <classpath refid="test.classpath"/>
    </javac>
</target>
```

The execution order up to this point is:

```text
init
  └── compile
        └── compile-test
```

When running `ant compile-test`, Ant executes dependencies in order before running the requested target. The user does not need to invoke `init` and `compile` separately beforehand.

## 8. Creating the test Target

For JUnit 4, Ant provides the `<junit>` task through the optional `ant-junit` library. The `test` target can be written as follows:

```xml
<target name="test" depends="compile-test"
        description="Run unit tests">
    <junit printsummary="yes"
           haltonfailure="yes"
           haltonerror="yes"
           fork="true">
        <classpath refid="test.classpath"/>
        <formatter type="plain" usefile="false"/>
        <formatter type="xml"/>
        <batchtest todir="${reports.dir}">
            <fileset dir="${test.classes.dir}">
                <include name="**/*Test.class"/>
            </fileset>
        </batchtest>
    </junit>
</target>
```

Key attributes:

- `printsummary="yes"` prints a test summary to the log.
- `haltonfailure="yes"` fails the build when an assertion fails.
- `haltonerror="yes"` fails the build when a test encounters a runtime error.
- `fork="true"` runs tests in a separate JVM, isolating the test process from the Ant process.
- `formatter` selects how results are output. The `plain` formatter prints to the console; the `xml` formatter writes reports into `reports.dir`.
- `batchtest` searches for classes matching `**/*Test.class` in the compiled test directory.

For this target to run, JUnit and Hamcrest must be in `lib`, and the `ant-junit` task library must be loaded by Ant. If Ant reports it cannot find the `junit` task or the `JUnitTask` class, check Ant's optional task installation. If the task runs but cannot find `org.junit.Test`, check the project's classpath.

The example above uses JUnit 4. For JUnit 5, use a compatible runner such as the JUnit Platform Console Launcher and invoke the runner via the `<java>` task or configure a suitable integration. Do not assume the classic `<junit>` task automatically runs all JUnit 5 tests.

## 9. Creating the jar Target

The `jar` target depends on `test`, so the artifact is created only after both source and tests compile and tests pass:

```xml
<target name="jar" depends="test"
        description="Package the application JAR">
    <jar destfile="${dist.dir}/${app.name}.jar"
         basedir="${classes.dir}">
        <manifest>
            <attribute name="Main-Class" value="${main.class}"/>
        </manifest>
    </jar>
</target>
```

The `<jar>` task packages the contents of `classes.dir`. Test classes live in `test.classes.dir`, so they are not placed into the application artifact. The manifest declares `Main-Class`, allowing the JVM to locate the class containing `main` when running with `java -jar`.

This example does not bundle external libraries inside the JAR. If the application has runtime dependencies, distribute those JARs alongside the application and declare the classpath in the manifest, or choose an appropriate packaging strategy such as creating a fat JAR with a dedicated tool. `Main-Class` alone is not enough for a JAR to run standalone when dependencies are missing.

## 10. Creating the clean Target

The `clean` target deletes build-generated outputs:

```xml
<target name="clean" description="Remove generated build output">
    <delete dir="${build.dir}"/>
    <delete dir="${dist.dir}"/>
</target>
```

`clean` does not depend on `init`, `compile`, `test`, or `jar`. When running `ant clean`, Ant only deletes the declared output directories. Do not point `<delete>` at `src`, `lib`, or the project root directory.

Keeping `clean` independent has two benefits. Users can clean outputs without triggering a rebuild, and they can combine `clean` with build targets in the same command in the desired order.

## 11. Assembling the Complete build.xml

The file below combines all the created pieces. The default target is `build`, which depends on `jar`; the dependency chain enforces the order `init` → `compile` → `compile-test` → `test` → `jar`.

```xml
<project name="hello-app" default="build" basedir=".">
    <property name="app.name" value="hello-app"/>
    <property name="main.class" value="com.example.App"/>
    <property name="java.source" value="11"/>
    <property name="java.target" value="11"/>

    <property name="src.main" location="${basedir}/src/main/java"/>
    <property name="src.test" location="${basedir}/src/test/java"/>
    <property name="lib.dir" location="${basedir}/lib"/>

    <property name="build.dir" location="${basedir}/build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir" location="${build.dir}/test-classes"/>
    <property name="reports.dir" location="${build.dir}/reports"/>
    <property name="dist.dir" location="${basedir}/dist"/>

    <path id="test.classpath">
        <pathelement location="${classes.dir}"/>
        <pathelement location="${test.classes.dir}"/>
        <fileset dir="${lib.dir}">
            <include name="junit-*.jar"/>
            <include name="hamcrest-*.jar"/>
        </fileset>
    </path>

    <target name="init" description="Create build output directories">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
        <mkdir dir="${reports.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="init"
            description="Compile main Java sources">
        <javac srcdir="${src.main}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               source="${java.source}"
               target="${java.target}"
               includeantruntime="false"/>
    </target>

    <target name="compile-test" depends="compile"
            description="Compile test sources">
        <javac srcdir="${src.test}"
               destdir="${test.classes.dir}"
               encoding="UTF-8"
               source="${java.source}"
               target="${java.target}"
               includeantruntime="false">
            <classpath refid="test.classpath"/>
        </javac>
    </target>

    <target name="test" depends="compile-test"
            description="Run unit tests">
        <junit printsummary="yes"
               haltonfailure="yes"
               haltonerror="yes"
               fork="true">
            <classpath refid="test.classpath"/>
            <formatter type="plain" usefile="false"/>
            <formatter type="xml"/>
            <batchtest todir="${reports.dir}">
                <fileset dir="${test.classes.dir}">
                    <include name="**/*Test.class"/>
                </fileset>
            </batchtest>
        </junit>
    </target>

    <target name="jar" depends="test"
            description="Package the application JAR">
        <jar destfile="${dist.dir}/${app.name}.jar"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class" value="${main.class}"/>
            </manifest>
        </jar>
    </target>

    <target name="build" depends="jar"
            description="Compile, test and package the application"/>

    <target name="clean" description="Remove generated build output">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="rebuild" depends="clean,build"
            description="Clean and build from scratch"/>
</project>
```

In the `rebuild` target, the dependency list `clean,build` expresses the order: clean outputs first, then run the build chain. The `build` target can still be invoked on its own to leverage Ant's incremental compilation mechanism.

## 12. Reading the Dependency Graph and Execution Order

The dependency relationships in the example:

```text
build
  └── jar
        └── test
              └── compile-test
                    └── compile
                          └── init

rebuild
  ├── clean
  └── build
```

Arrows/connections in the diagram indicate that the target above depends on the target below. When a target is invoked, Ant executes its dependencies first before executing the target's own body. Within a single build invocation, a target runs only once even if referenced from multiple dependency branches.

`clean` is not part of `build`'s dependencies, so calling `ant build` does not automatically delete outputs. If `clean` were added as a dependency of `build`, every build would start by wiping all outputs and lose the benefit of incremental compilation. Only use `rebuild` when you need to verify a build from a clean state.

## 13. Running Each Target from the Terminal

Open a terminal in the directory containing `build.xml`.

| Command | Effect |
|---|---|
| `ant -p` | List targets and descriptions |
| `ant init` | Create output directories |
| `ant compile` | Run `init` then compile main sources |
| `ant compile-test` | Run preparation, compile, and compile tests |
| `ant test` | Run all dependencies through `compile-test` and execute tests |
| `ant jar` | Run tests successfully then create JAR |
| `ant build` | Run the default composite target for compile, test, and package |
| `ant clean` | Delete `build` and `dist` |
| `ant clean build` | Run clean first, then build |
| `ant rebuild` | Invoke the composite target that runs clean then build |

If no target is specified, the `ant` command invokes the target declared in the `default` attribute of `<project>`. With this sample file, `ant` is equivalent to `ant build`.

You can pass properties at runtime:

```bash
ant -Djava.source=17 -Djava.target=17 rebuild
```

Command-line values allow selecting the Java level without editing `build.xml`. Only use values supported by your current JDK and Ant version.

## 14. Observing Outputs After Each Step

After `ant init`, the output directories are created with no classes yet. After `ant compile`, `build/classes` contains `com/example/App.class`. After `ant compile-test`, `build/test-classes` has `com/example/AppTest.class`. After `ant test`, the log shows the number of tests run and XML reports are placed in `build/reports`. After `ant jar`, `dist/hello-app.jar` is created.

You can inspect JAR contents using the JDK tool:

```bash
jar tf dist/hello-app.jar
```

The output should contain `com/example/App.class` and `META-INF/MANIFEST.MF`. `AppTest.class` should not appear in the release JAR.

To verify the manifest and run the application:

```bash
java -jar dist/hello-app.jar
```

For this example with no runtime dependencies, the program prints the addition result. If external libraries are added, ensure those libraries are present when running the JAR.

After `ant clean`, both `build` and `dist` are gone. Sources in `src` and libraries in `lib` remain intact. Running `ant build` afterward regenerates outputs from scratch.

## 15. Common Errors and How to Handle Them

| Error | Possible Cause | Troubleshooting Direction |
|---|---|---|
| `srcdir` does not exist | Source structure not created yet or property is wrong | Check `src.main` and `src.test` |
| `package org.junit does not exist` | JUnit is missing from the test compilation classpath | Check JARs in `lib` and `test.classpath` |
| Task `junit` not found | Ant has not loaded the optional `ant-junit` task library | Check Ant installation and Ant's classpath |
| `JUnitTask` not found | Missing JAR containing the task implementation | Add/configure an `ant-junit` version compatible with Ant |
| Test fails yet JAR is still built | `test` target does not propagate failure to Ant or `jar` does not depend on `test` | Use `haltonfailure`, `haltonerror`, and `depends="test"` |
| JAR is missing main class | `javac` did not compile sources or `jar` `basedir` is wrong | Check `classes.dir` and output contents |
| `java -jar` reports class not found | Manifest is wrong or runtime dependency is missing | Check `Main-Class` and runtime classpath |
| Stale output still appears after deleting source | Old class remains in the build directory | Run `ant clean build` to regenerate clean output |

When debugging, run the failing target directly and observe which dependency targets Ant executes. You can increase log verbosity with:

```bash
ant -verbose test
ant -debug jar
ant -diagnostics
```

`-verbose` provides extra information about tasks and targets; `-debug` prints more detailed logs; `-diagnostics` provides Ant environment information. Always inspect the first error in the log, because later errors may simply be consequences of an earlier failed step.

## 16. Practice Exercises

1. Create the project following the sample structure and write `App.java` with a simple processing method.
2. Create an `init` target, then run `ant init` and verify the output directories appear.
3. Write a `compile` target depending on `init`; run `ant compile` and check the `.class` file.
4. Add a JUnit test, create `compile-test` depending on `compile`, and create a `test` target depending on `compile-test`.
5. Intentionally make an assertion fail to verify the build fails and the `jar` target does not run.
6. Fix the test, run `ant jar`, and inspect the manifest and JAR contents.
7. Run `ant clean`, verify outputs are deleted while sources remain; finally run `ant rebuild`.

Upon completion, you should be able to explain why `jar` depends on `test`, why `test` depends on `compile-test`, why `compile` depends on `init`, and why `clean` normally stands alone. This is the foundation for extending build scripts with resources, external dependencies, multiple modules, and CI pipelines.
