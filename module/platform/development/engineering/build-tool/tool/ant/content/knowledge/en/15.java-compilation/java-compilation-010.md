# Separating Main Code, Test Code, and Resource Outputs in Apache Ant

A Java project usually has at least two source groups: main code that makes up the application and test code used to verify the application. Beyond `.java` files, a project also has resources such as `.properties`, XML, JSON, templates, images, or data files. When compiling with Apache Ant, place each output group in its own location to avoid leaking test classes into release artifacts, prevent test resources from overwriting production resources, and keep each step's classpath aligned with its purpose.

In this article, we use the following output structure under `build/`:

```text
project/
├── build.xml
├── src/
│   ├── main/
│   │   ├── java/             # Application source code
│   │   └── resources/        # Application resources
│   └── test/
│       ├── java/             # Test source code
│       └── resources/        # Test-specific resources
├── lib/
│   ├── main/                 # Libraries needed to compile/run the application
│   └── test/                 # Test libraries, e.g., JUnit
└── build/
    ├── classes/
    │   ├── main/             # Application .class files
    │   └── test/             # Test .class files
    ├── resources/
    │   ├── main/             # Copied application resources
    │   └── test/             # Copied test resources
    ├── reports/              # Test reports
    └── libs/                 # Release JARs
```

Directories under `build/` are generated outputs. They can be deleted and recreated without losing developer-managed source code or resources.

## 1. Why Must Outputs Be Separated?

### Main Code and Test Code Have Different Purposes

Main code (`src/main/java`) is the content packaged into the application. Test code (`src/test/java`) serves only the verification process. If both groups are compiled into the same directory, packaging tasks can accidentally include test classes, mocks, or fixtures in the production JAR.

For example, if both `Main.java` and `MainTest.java` are compiled into `build/classes`, a `jar` task using that entire directory risks packaging `MainTest.class`. That makes the release artifact contain unnecessary code and can pull in test dependencies.

### Application Resources and Test Resources Also Differ

Resources in `src/main/resources` are used by the application when running. Resources in `src/test/resources` are only for tests, such as sample data, test configuration files, or fixtures. Do not copy both groups into the same production directory.

### Benefits of Separation

- Production JARs contain only main code and application resources.
- The test classpath can add JUnit, Mockito, or testing tools without leaking them into production artifacts.
- Test resources can share the same relative name as main resources to override them intentionally in the test environment.
- `clean` can delete all generated outputs without affecting sources.
- When a step fails, it is easy to locate where that step's output resides.
- IDEs and CI can share a familiar source/output structure.

## 2. Declaring Output Directories with Properties

Placing paths at the top of the buildfile helps all targets follow the same convention. Avoid scattering literal strings like `build/classes/main` or `build/resources/test` across multiple tasks.

```xml
<property name="src.main.java" location="src/main/java"/>
<property name="src.main.resources" location="src/main/resources"/>
<property name="src.test.java" location="src/test/java"/>
<property name="src.test.resources" location="src/test/resources"/>

<property name="build.dir" location="build"/>
<property name="main.classes.dir" location="${build.dir}/classes/main"/>
<property name="test.classes.dir" location="${build.dir}/classes/test"/>
<property name="main.resources.dir" location="${build.dir}/resources/main"/>
<property name="test.resources.dir" location="${build.dir}/resources/test"/>
<property name="test.reports.dir" location="${build.dir}/reports"/>
<property name="libs.dir" location="${build.dir}/libs"/>
```

These properties clearly describe sources and destinations:

| Group | Source | Build Output |
|---|---|---|
| Main code | `src/main/java` | `build/classes/main` |
| Test code | `src/test/java` | `build/classes/test` |
| Main resources | `src/main/resources` | `build/resources/main` |
| Test resources | `src/test/resources` | `build/resources/test` |
| Test reports | Test execution results | `build/reports` |
| Release JAR | Main classes and resources | `build/libs` |

You do not have to use these exact directory names. What matters is that main code, test code, main resources, and test resources each have separate output directories used consistently across compile, test, and package.

## 3. Creating Output Directories

The `mkdir` task creates directories if they do not exist yet. Preparing the structure can be grouped into an `init` target:

```xml
<target name="init">
    <mkdir dir="${main.classes.dir}"/>
    <mkdir dir="${test.classes.dir}"/>
    <mkdir dir="${main.resources.dir}"/>
    <mkdir dir="${test.resources.dir}"/>
    <mkdir dir="${test.reports.dir}"/>
    <mkdir dir="${libs.dir}"/>
</target>
```

Here, `main.resources.dir` and `test.resources.dir` are output directories under `build/`, not source directories. Therefore, property names should clearly convey their role; in larger projects, you can use more specific names like `build.main.resources.dir` and `build.test.resources.dir` to avoid confusing them with source paths.

`mkdir` can be called repeatedly. If a directory already exists, the task does not need to recreate its contents. Compilation, resource copying, and packaging targets should depend on `init` or an equivalent setup target.

## 4. Compiling Main Code Separately

The `javac` task accepts `srcdir` as the source directory and `destdir` as the destination for `.class` files. For main code, `destdir` must be `build/classes/main`.

```xml
<path id="main.compile.classpath">
    <fileset dir="lib/main" includes="**/*.jar"/>
</path>

<target name="compile-main" depends="init"
        description="Compile application source code">
    <javac srcdir="${src.main.java}"
           destdir="${main.classes.dir}"
           encoding="UTF-8"
           includeantruntime="false">
        <classpath refid="main.compile.classpath"/>
    </javac>
</target>
```

`javac` writes classes only to `main.classes.dir`. Application libraries are declared in `main.compile.classpath`. The `includeantruntime="false"` attribute avoids automatically adding the Ant runtime to the application compilation classpath.

If the application has no external dependencies, the nested `classpath` can be omitted. If it uses libraries, place the exact needed JARs into `lib/main`; do not put JUnit or test-only libraries onto the main code classpath.

## 5. Copying Main Resources Separately

`javac` only compiles Java sources into classes. It does not automatically copy `.properties`, XML, JSON, templates, or images from `src/main/resources`. Use the `copy` task to place these resources into the corresponding output directory.

```xml
<target name="copy-main-resources" depends="init"
        description="Copy application resources">
    <copy todir="${main.resources.dir}">
        <fileset dir="${src.main.resources}"/>
    </copy>
</target>
```

For example, `src/main/resources/config/app.yml` will be placed at `build/resources/main/config/app.yml`. The relative structure beneath the source root is preserved.

When packaging a JAR, the contents of `main.classes.dir` and `main.resources.dir` are combined into the same archive. This allows the application to find resources on the classpath via `ClassLoader.getResource(...)` or `Class.getResource(...)`.

## 6. Compiling Test Code Separately

Test code typically references main classes while also using a testing framework. Therefore, the test compile classpath needs to contain:

- `build/classes/main`: compiled application classes.
- `lib/main`: dependencies required to compile main classes and APIs used by tests.
- `lib/test`: test libraries such as JUnit and supporting libraries.

Declaring the classpath and target:

```xml
<path id="test.compile.classpath">
    <pathelement location="${main.classes.dir}"/>
    <path refid="main.compile.classpath"/>
    <fileset dir="lib/test" includes="**/*.jar"/>
</path>

<target name="compile-test" depends="compile-main"
        description="Compile test code">
    <javac srcdir="${src.test.java}"
           destdir="${test.classes.dir}"
           encoding="UTF-8"
           includeantruntime="false">
        <classpath refid="test.compile.classpath"/>
    </javac>
</target>
```

The key point is that test `destdir` differs from main `destdir`. `compile-test` depends on `compile-main` so main classes are already present on the classpath. If test sources reference resources at compile time, review the design; normally resources are read at runtime, not as inputs to javac.

## 7. Copying Test Resources Separately

Test resources may include sample data files, JSON requests, XML fixtures, test configuration files, or mock data. Copy them into `build/resources/test`:

```xml
<target name="copy-test-resources" depends="init"
        description="Copy test resources">
    <copy todir="${test.resources.dir}">
        <fileset dir="${src.test.resources}"/>
    </copy>
</target>
```

Do not copy test resources into `build/resources/main`. Doing so can cause test fixtures or test configuration to enter the production JAR or alter application configuration when running outside a test environment.

When tests need a resource with the same name as a main resource to override configuration, place the test resource in `build/resources/test` and order the runtime classpath so the test directory precedes the main directory. Overriding then becomes intentional behavior in the test environment.

## 8. Classpath When Running Tests

The test compile classpath and test runtime classpath are usually very similar, but the runtime classpath must include all compiled outputs and resources used by tests. A separate runtime classpath can be declared:

```xml
<path id="test.runtime.classpath">
    <pathelement location="${test.classes.dir}"/>
    <pathelement location="${test.resources.dir}"/>
    <pathelement location="${main.classes.dir}"/>
    <pathelement location="${main.resources.dir}"/>
    <path refid="main.compile.classpath"/>
    <fileset dir="lib/test" includes="**/*.jar"/>
</path>
```

The order of classpath entries matters when multiple resources share the same name. In the example, test classes and test resources precede main classes and main resources. If both `src/test/resources/config/app.yml` and `src/main/resources/config/app.yml` exist, the classloader finds the test copy first. Use this rule intentionally and avoid unnecessary duplicate resources.

Example running a test class with JUnit 4 `JUnitCore`:

```xml
<target name="test" depends="compile-test,copy-main-resources,copy-test-resources"
        description="Run unit tests">
    <mkdir dir="${test.reports.dir}"/>
    <java classname="org.junit.runner.JUnitCore"
          fork="true"
          failonerror="true">
        <classpath refid="test.runtime.classpath"/>
        <arg value="com.example.service.InventoryServiceTest"/>
    </java>
</target>
```

The example requires JUnit 4 and its supporting dependencies in `lib/test`. `failonerror="true"` ensures a non-zero exit code from the test process fails the Ant build. If the project has many test classes, generate a class list or integrate a test runner suited to project conventions.

## 9. Packaging Only Main Code and Main Resources

The release JAR should be created from the two main outputs. Do not pass `test.classes.dir` or `test.resources.dir` into the `jar` task.

```xml
<target name="package" depends="compile-main,copy-main-resources"
        description="Package main application into JAR">
    <jar destfile="${libs.dir}/inventory-app.jar">
        <fileset dir="${main.classes.dir}"/>
        <fileset dir="${main.resources.dir}"/>
        <manifest>
            <attribute name="Main-Class" value="com.example.Main"/>
        </manifest>
    </jar>
</target>
```

The `jar` task takes two FileSets: one containing `.class` files, one containing main resources. The result places classes and resources together at the root of the JAR preserving the relative structure of each FileSet. Test files remain outside the artifact.

To inspect JAR contents, use the JDK command:

```bash
jar tf build/libs/inventory-app.jar
```

In the output list, you should see the application class packages and production resources. You should not see `*Test.class`, fixture data, or test-only configuration files.

## 10. Complete Buildfile Example

Suppose a project has the structure:

```text
project/
├── build.xml
├── src/
│   ├── main/
│   │   ├── java/com/example/Main.java
│   │   └── resources/config/app.properties
│   └── test/
│       ├── java/com/example/MainTest.java
│       └── resources/config/app.properties
└── lib/
    ├── main/
    └── test/
        ├── junit-4.13.2.jar
        └── hamcrest-core-1.3.jar
```

Buildfile:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="separated-output" default="test" basedir=".">

    <property name="src.main.java" location="src/main/java"/>
    <property name="src.main.resources" location="src/main/resources"/>
    <property name="src.test.java" location="src/test/java"/>
    <property name="src.test.resources" location="src/test/resources"/>

    <property name="build.dir" location="build"/>
    <property name="main.classes.dir" location="${build.dir}/classes/main"/>
    <property name="test.classes.dir" location="${build.dir}/classes/test"/>
    <property name="main.resources.dir" location="${build.dir}/resources/main"/>
    <property name="test.resources.dir" location="${build.dir}/resources/test"/>
    <property name="libs.dir" location="${build.dir}/libs"/>

    <path id="main.compile.classpath">
        <fileset dir="lib/main" includes="**/*.jar"/>
    </path>

    <path id="test.compile.classpath">
        <pathelement location="${main.classes.dir}"/>
        <path refid="main.compile.classpath"/>
        <fileset dir="lib/test" includes="**/*.jar"/>
    </path>

    <path id="test.runtime.classpath">
        <pathelement location="${test.classes.dir}"/>
        <pathelement location="${test.resources.dir}"/>
        <pathelement location="${main.classes.dir}"/>
        <pathelement location="${main.resources.dir}"/>
        <path refid="main.compile.classpath"/>
        <fileset dir="lib/test" includes="**/*.jar"/>
    </path>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

    <target name="init">
        <mkdir dir="${main.classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
        <mkdir dir="${main.resources.dir}"/>
        <mkdir dir="${test.resources.dir}"/>
        <mkdir dir="${libs.dir}"/>
    </target>

    <target name="compile-main" depends="init">
        <javac srcdir="${src.main.java}"
               destdir="${main.classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath refid="main.compile.classpath"/>
        </javac>
    </target>

    <target name="copy-main-resources" depends="init">
        <copy todir="${main.resources.dir}">
            <fileset dir="${src.main.resources}"/>
        </copy>
    </target>

    <target name="compile-test" depends="compile-main">
        <javac srcdir="${src.test.java}"
               destdir="${test.classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath refid="test.compile.classpath"/>
        </javac>
    </target>

    <target name="copy-test-resources" depends="init">
        <copy todir="${test.resources.dir}">
            <fileset dir="${src.test.resources}"/>
        </copy>
    </target>

    <target name="test" depends="compile-test,copy-main-resources,copy-test-resources">
        <java classname="org.junit.runner.JUnitCore"
              fork="true"
              failonerror="true">
            <classpath refid="test.runtime.classpath"/>
            <arg value="com.example.MainTest"/>
        </java>
    </target>

    <target name="package" depends="compile-main,copy-main-resources">
        <jar destfile="${libs.dir}/inventory-app.jar">
            <fileset dir="${main.classes.dir}"/>
            <fileset dir="${main.resources.dir}"/>
            <manifest>
                <attribute name="Main-Class" value="com.example.Main"/>
            </manifest>
        </jar>
    </target>

</project>
```

The buildfile above keeps the four output groups independent. `test` requires both main/test classes and corresponding resources on the runtime classpath; `package` only combines main outputs. The `clean` target deletes the entire build directory to prevent stale classes or resources from remaining.

## 11. Common Design Mistakes

| Practice | Consequence | Adjustment |
|---|---|---|
| Compiling main and test into the same `destdir` | Test classes can leak into the production JAR | Use two separate output directories |
| Copying `src/test/resources` into main output | Fixtures or test configurations enter the application | Copy test resources into a separate test output directory |
| Packaging the entire `build/` directory | JAR may include test classes, reports, or temp files | Pass only main classes and main resources into `jar` |
| Test runtime missing main resources | Tests cannot find application configuration or fixtures | Add `main.resources.dir` to the test runtime classpath |
| Same-named test resource does not take priority | Classpath ordering puts main before test | Place test classes/resources before main in test classpath when override is needed |
| Test compile runs before main compile | Application classes not found | Declare `compile-test` depending on `compile-main` |
| JUnit library enters main classpath | Production artifact unintentionally depends on test libraries | Separate `lib/main` and `lib/test` |
| Build after deleting source retains old classes | Incremental `javac` does not delete classes whose source was removed | Use `clean` when a clean build is needed or manage outputs with suitable targets |

## 12. Buildfile Organization Rules

- Use `src/main/java` and `src/test/java` as two independent source roots.
- Place main classes, test classes, main resources, and test resources in four separate output directories.
- Ensure test compile classpath contains main classes along with test libraries.
- Ensure test runtime classpath contains both groups of classes/resources and test libraries.
- Place test output before main output in the classpath if tests need to override production resources with the same name.
- Build the JAR exclusively from main classes and main resources.
- Separate main dependencies from test dependencies to avoid pulling test libraries into production artifacts.
- Centralize path properties so targets do not define differing output locations independently.
- Use `clean` to delete generated outputs when ensuring no stale files remain.

## 13. Self-Check Exercises

**Exercise 1.** Why should `build/classes/main` and `build/classes/test` be separated?

**Answer:** Because main classes belong to the released application, while test classes serve only testing. Separating them lets the `jar` task select only main outputs.

**Exercise 2.** Tests need to read `src/test/resources/config/app.yml`. Where should that file be copied?

**Answer:** Into `build/resources/test`, then add this directory to the test runtime classpath.

**Exercise 3.** Which outputs should the production JAR contain?

**Answer:** Main classes and main resources. Do not include test classes, test resources, test reports, or test libraries in the production JAR.

**Exercise 4.** If a test resource has the same name as a main resource, how do tests use the test version?

**Answer:** Place `build/resources/test` before `build/resources/main` in the test runtime classpath so the classloader finds the test version first.

**Exercise 5.** Why should test compile depend on main compile?

**Answer:** Because test sources typically reference application classes. Main classes must be compiled and available on the classpath before compiling tests.

## Conclusion

Separating main code, test code, and resource outputs helps Apache Ant create builds with clear boundaries. Main code and production resources go into the JAR; test code and test resources appear only on the test classpath. When source roots, `destdir`, resource copies, classpaths, and target dependencies are declared properly, the buildfile is easier to maintain and reduces the risk of accidentally releasing test-only contents.
