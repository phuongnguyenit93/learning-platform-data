# Creating a JAR from Compiled Classes and Resources

In Apache Ant, the `<jar>` task packages files into a Java Archive (JAR). For a typical Java application or library, the inputs to a JAR include compiled classes (`.class`), resources required on the classpath, and metadata such as the manifest. Ant does not compile source files while running the `<jar>` task; the packaging target must receive classes already produced by an earlier compile step.

A common build flow:

~~~text
src/main/java              src/main/resources
      |                            |
      v                            v
    javac                      copy resources
      |                            |
      v                            v
 build/classes  <------------------+
      |
      v
    jar task  +  manifest
      |
      v
 dist/application.jar
~~~

A JAR preserves the relative path structure inside the archive. For example, the class `com.example.Main` must reside at `com/example/Main.class`; the resource `config/app.properties` must reside at `config/app.properties` if the program reads it using the corresponding classpath path.

## 1. What Is a JAR and What Does It Contain?

A JAR is an archive file based on the ZIP format, used to distribute Java classes, resources, and metadata. A typical JAR may contain:

- `.class` bytecode generated from Java source code.
- Resources such as `.properties`, `.xml`, `.yml`, images, templates, or static data.
- The `META-INF/` directory, especially the `META-INF/MANIFEST.MF` file.
- Additional metadata such as signatures, version information, or service descriptors if required by the project.

Example structure of an application JAR:

~~~text
application.jar
├── META-INF/
│   └── MANIFEST.MF
├── com/
│   └── example/
│       ├── Main.class
│       └── service/
│           └── UserService.class
└── config/
    └── app.properties
~~~

A JAR is not required to contain `.java` source code. Normally, sources are compiled into `.class` first; resources are copied or added directly into the archive. If you want to distribute source code, projects typically create a separate source JAR.

## 2. Basic `<jar>` Task

The `<jar>` task creates an archive from a directory or a set of files. The simplest way is to specify `destfile` and `basedir`:

~~~xml
<target name="package">
    <mkdir dir="dist"/>
    <jar destfile="dist/application.jar"
         basedir="build/classes"/>
</target>
~~~

- `destfile`: the path of the JAR file to create.
- `basedir`: the root directory containing the files to be packaged.

Ant takes the contents under `build/classes` and stores their relative paths inside the archive. For example, `build/classes/com/example/Main.class` becomes `com/example/Main.class` in the JAR; the `build/classes` directory name does not appear at the beginning of the path inside the archive.

The output directory should be created beforehand with `<mkdir>`. If the build needs to package multiple groups of files or exclude certain contents, nested filesets can be used instead of `basedir`.

## 3. Compiling Classes Before Packaging

The `<jar>` task only packages existing files. Therefore, the package target must depend on the compile target to ensure `.class` files have been generated.

Example declaring properties and the compile target:

~~~xml
<property name="src.main" location="src/main/java"/>
<property name="classes.dir" location="build/classes"/>
<property name="dist.dir" location="dist"/>

<target name="init">
    <mkdir dir="${classes.dir}"/>
</target>

<target name="compile" depends="init">
    <javac srcdir="${src.main}"
           destdir="${classes.dir}"
           encoding="UTF-8"
           includeantruntime="false"/>
</target>

<target name="package" depends="compile">
    <mkdir dir="${dist.dir}"/>
    <jar destfile="${dist.dir}/application.jar"
         basedir="${classes.dir}"/>
</target>
~~~

When running:

~~~bash
ant package
~~~

Ant executes `init`, then `compile`, and then `package`. If compilation fails, the dependency graph prevents the package target from proceeding as though valid bytecode were present.

The `depends` relationship only coordinates target execution order. It does not guarantee that the classes directory is free of stale files. If a source file is deleted or moved to a different package, old output may still remain. A clean release build typically includes a `clean` target that deletes build-generated outputs before recompiling and repackaging.

## 4. Including Resources in a JAR

Applications often require resources in addition to bytecode, such as configuration files, message bundles, templates, or static data. These files must be placed in the proper locations so the application can read them at runtime.

Common project structure:

~~~text
project/
├── src/
│   └── main/
│       ├── java/
│       │   └── com/example/Main.java
│       └── resources/
│           ├── app.properties
│           └── config/logging.xml
└── build/
~~~

### 4.1. Copying Resources into the Classes Directory

A common approach is to copy resources into the same compiler output directory:

~~~xml
<property name="resources.dir" location="src/main/resources"/>

<target name="process-resources" depends="init">
    <copy todir="${classes.dir}">
        <fileset dir="${resources.dir}">
            <include name="**/*"/>
        </fileset>
    </copy>
</target>

<target name="compile" depends="process-resources">
    <javac srcdir="${src.main}"
           destdir="${classes.dir}"
           encoding="UTF-8"
           includeantruntime="false"/>
</target>

<target name="package" depends="compile">
    <mkdir dir="${dist.dir}"/>
    <jar destfile="${dist.dir}/application.jar"
         basedir="${classes.dir}"/>
</target>
~~~

`<copy todir>` preserves the relative path structure of resources under `src/main/resources`. For example:

- `src/main/resources/app.properties` is copied to `build/classes/app.properties`.
- `src/main/resources/config/logging.xml` is copied to `build/classes/config/logging.xml`.

When the JAR is created from `build/classes`, both `.class` files and resources are packaged. In Java, resources can be read from the classpath using `Class.getResourceAsStream` or `ClassLoader.getResourceAsStream`, depending on how the path is specified.

Example:

~~~java
try (var input = Main.class.getResourceAsStream("/app.properties")) {
    if (input == null) {
        throw new IllegalStateException("app.properties not found");
    }
    // Load the properties from input.
}
~~~

The leading `/` in `Class.getResourceAsStream` indicates a path from the classpath root. Because the resource is packaged at the root of the JAR, the path `/app.properties` locates the file properly.

### 4.2. Packaging Resources Directly with a Nested Fileset

It is not strictly necessary to copy resources into the classes directory. The `<jar>` task can accept multiple FileSets:

~~~xml
<target name="package" depends="compile">
    <mkdir dir="${dist.dir}"/>
    <jar destfile="${dist.dir}/application.jar">
        <fileset dir="${classes.dir}">
            <include name="**/*.class"/>
        </fileset>
        <fileset dir="${resources.dir}">
            <include name="**/*"/>
        </fileset>
    </jar>
</target>
~~~

Each FileSet contributes files with paths relative to its `dir`. This approach keeps the resources directory separate and avoids copying resources into the compiled classes output. However, if two FileSets contain the same relative path, they may produce duplicate entry names in the JAR. Design paths or include/exclude rules to avoid conflicts.

Choose either approach based on your build structure. Copying resources into classes is convenient when multiple tasks need a single complete output directory; adding FileSets directly is suitable when you want to keep bytecode and resources separated during the build.

## 5. Creating a Manifest for the JAR

Every JAR can contain a manifest at `META-INF/MANIFEST.MF`. The manifest stores attributes describing the archive or instructing the Java runtime on how to handle the JAR.

The `<jar>` task supports a nested `<manifest>` element:

~~~xml
<target name="package" depends="compile">
    <mkdir dir="${dist.dir}"/>
    <jar destfile="${dist.dir}/application.jar"
         basedir="${classes.dir}">
        <manifest>
            <attribute name="Manifest-Version" value="1.0"/>
            <attribute name="Implementation-Title" value="Sample Application"/>
            <attribute name="Implementation-Version" value="1.0.0"/>
        </manifest>
    </jar>
</target>
~~~

Common attributes:

| Attribute | Meaning |
|---|---|
| `Manifest-Version` | Manifest format version; usually `1.0` |
| `Implementation-Title` | Name of the packaged product or module |
| `Implementation-Version` | Implementation version |
| `Implementation-Vendor` | Vendor or publishing organization |
| `Specification-Title` | Name of the specification implemented by the library |
| `Specification-Version` | Specification version |
| `Main-Class` | Class containing `public static void main(String[] args)` to run the JAR as an application |
| `Class-Path` | List of external dependency locations that the launcher can locate according to manifest rules |

Ant can automatically generate `Manifest-Version` if not declared. When explicit artifact metadata is needed, declare the attributes required by your release process.

## 6. Creating an Executable JAR with `Main-Class`

A JAR can be executed with `java -jar` if the manifest has a `Main-Class` attribute pointing to the application entry-point class.

Example source:

~~~java
package com.example;

public class Main {
    public static void main(String[] args) {
        System.out.println("Application started");
    }
}
~~~

Packaging target:

~~~xml
<target name="package" depends="compile">
    <mkdir dir="${dist.dir}"/>
    <jar destfile="${dist.dir}/application.jar"
         basedir="${classes.dir}">
        <manifest>
            <attribute name="Main-Class" value="com.example.Main"/>
            <attribute name="Implementation-Version" value="1.0.0"/>
        </manifest>
    </jar>
</target>
~~~

After building, you can run:

~~~bash
java -jar dist/application.jar
~~~

The `Main-Class` value is the fully qualified class name, including the package if the class is in a package. Do not append `.class` and do not use a file path such as `com/example/Main.class`.

A valid example is `com.example.Main`. If the class name is declared incorrectly or the class lacks a valid `main` method, the Java launcher cannot start the application.

An executable JAR only means the manifest specifies the entry point. It does not automatically embed all dependent libraries into the JAR.

## 7. External Dependencies and Manifest `Class-Path`

The basic `<jar>` task packages only the specified files. If the application depends on external libraries, those JARs are not automatically embedded into the archive just because they are on the compile classpath.

Dependencies can be distributed alongside the application JAR:

~~~text
dist/
├── application.jar
└── lib/
    ├── commons-lang3-3.14.0.jar
    └── jackson-core-2.17.1.jar
~~~

The manifest can declare `Class-Path`:

~~~xml
<manifest>
    <attribute name="Main-Class" value="com.example.Main"/>
    <attribute name="Class-Path"
               value="lib/commons-lang3-3.14.0.jar lib/jackson-core-2.17.1.jar"/>
</manifest>
~~~

Paths in `Class-Path` are interpreted relative to the URL of the JAR containing the manifest and follow Java's manifest class path rules. With the structure above, the libraries reside in the `lib` directory alongside `application.jar`.

When running:

~~~bash
java -jar dist/application.jar
~~~

The Java launcher reads `Main-Class` and `Class-Path` from the manifest. Dependencies must actually exist at the declared locations and be compatible with the application.

Notes:

- `Class-Path` is not an Ant classpath and does not automatically copy dependencies into `dist`.
- The value must list appropriate relative URLs/paths separated by spaces according to manifest rules.
- Paths containing spaces or special characters must follow URL/manifest syntax; simple directory names are preferable.
- If a dependency is missing, the application may start and then fail with `ClassNotFoundException` or `NoClassDefFoundError`.
- `java -jar` uses the classpath configured in the manifest; do not expect an external `-cp` argument to supplement the classpath as when running a class directly.

An Ant target can copy dependencies to `dist/lib` and generate the corresponding manifest:

~~~xml
<target name="copy-runtime-libs">
    <mkdir dir="${dist.dir}/lib"/>
    <copy todir="${dist.dir}/lib">
        <fileset dir="lib/runtime">
            <include name="*.jar"/>
        </fileset>
    </copy>
</target>

<target name="package" depends="compile,copy-runtime-libs">
    <jar destfile="${dist.dir}/application.jar"
         basedir="${classes.dir}">
        <manifest>
            <attribute name="Main-Class" value="com.example.Main"/>
            <attribute name="Class-Path"
                       value="lib/commons-lang3-3.14.0.jar lib/jackson-core-2.17.1.jar"/>
        </manifest>
    </jar>
</target>
~~~

The list in the manifest must match the files actually copied. For projects with many dependencies, avoid maintaining two lists by hand if you can generate the manifest class path from the same configuration source or from a dependency resolver.

## 8. Regular JAR, Executable JAR, and Fat JAR

These concepts are not synonymous:

| Type | Contents | How It Is Used |
|---|---|---|
| Library JAR | Classes and resources of a module | Added to the classpath of another application |
| Executable JAR | JAR with a `Main-Class` manifest attribute | Can be run with `java -jar` if runtime dependencies are available |
| JAR with manifest `Class-Path` | JAR referencing external dependencies | Runs alongside the JARs at the declared locations |
| Fat JAR / uber JAR | Merges application and dependency classes and resources into one archive | Convenient single-file distribution, but requires handling duplicate contents and special metadata |

The `<jar>` task with `basedir` does not automatically create a fat JAR. It only packages the selected contents. To combine contents from dependency archives, you must configure archive unpacking/merging, use supporting tasks or tools, and handle duplicate entry names.

When building a fat JAR, pay attention to:

- Multiple JARs may contain `META-INF/MANIFEST.MF`; do not blindly merge all manifests as-is.
- Service provider descriptors in `META-INF/services` may need to be concatenated rather than overwritten.
- Signatures of dependency JARs become invalid once archive contents are altered; signature files must be handled according to an appropriate policy.
- Dependency licenses, notices, and metadata may need to be preserved.
- Files with the same path may overwrite each other or cause the task to report duplicates.
- Some libraries require special structures or package relocation to avoid class conflicts.

If a project requires a fat JAR, use a packaging mechanism designed for that goal and test the final artifact. Do not assume that renaming an extension or adding all JARs to a FileSet is enough to produce a valid executable archive.

## 9. Selecting Contents with `fileset`, `include`, and `exclude`

When you only want to package a subset of contents, use a nested FileSet:

~~~xml
<target name="package" depends="compile">
    <mkdir dir="${dist.dir}"/>
    <jar destfile="${dist.dir}/application.jar">
        <fileset dir="${classes.dir}">
            <include name="**/*.class"/>
            <include name="**/*.properties"/>
            <exclude name="**/*Test.class"/>
            <exclude name="**/internal/debug/**"/>
        </fileset>
        <manifest>
            <attribute name="Main-Class" value="com.example.Main"/>
        </manifest>
    </jar>
</target>
~~~

- `**/*.class` selects bytecode across all packages.
- `**/*.properties` selects properties resources at any depth.
- `**/*Test.class` excludes test classes.
- `**/internal/debug/**` excludes internal debug contents.

If the classes directory contains only production code, you can package the entire directory with `basedir`. If using a FileSet, verify that all required resources are included and no classes used by the application at runtime are accidentally excluded.

## 10. Loading a Manifest from a Separate File

When a manifest has many attributes or is managed separately, you can prepare a manifest file and pass it to the `<jar>` task:

~~~text
project/
├── build.xml
├── config/
│   └── MANIFEST.MF
└── build/classes/
~~~

Example `config/MANIFEST.MF` file:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.Main
Implementation-Title: Sample Application
Implementation-Version: 1.0.0
~~~

Build file:

~~~xml
<jar destfile="dist/application.jar"
     basedir="build/classes"
     manifest="config/MANIFEST.MF"/>
~~~

The `<jar>` task uses the specified file as the input manifest. If you need to add or override attributes, you can use a nested `<manifest>` according to task capabilities and appropriate merge settings. Avoid creating multiple different manifests in multiple places without clearly defining the primary source.

Manifests have their own formatting rules: each attribute is a `Name: Value` line, blank lines separate sections, and long lines may be wrapped according to the manifest specification. Using Ant tasks to generate the manifest is generally safer than concatenating strings manually when dynamic values are needed.

## 11. Complete Build Example: Compile, Resources, and JAR

The example below combines the main steps in a single `build.xml`:

~~~xml
<project name="sample-app" default="package" basedir=".">

    <property name="src.main" location="src/main/java"/>
    <property name="resources.dir" location="src/main/resources"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="dist.dir" location="dist"/>
    <property name="app.version" value="1.0.0"/>
    <property name="main.class" value="com.example.Main"/>

    <target name="clean">
        <delete dir="build"/>
        <delete dir="dist"/>
    </target>

    <target name="init">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="process-resources" depends="init">
        <copy todir="${classes.dir}">
            <fileset dir="${resources.dir}">
                <include name="**/*"/>
            </fileset>
        </copy>
    </target>

    <target name="compile" depends="process-resources">
        <javac srcdir="${src.main}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile">
        <jar destfile="${dist.dir}/application-${app.version}.jar"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class" value="${main.class}"/>
                <attribute name="Implementation-Title" value="Sample Application"/>
                <attribute name="Implementation-Version" value="${app.version}"/>
            </manifest>
        </jar>
    </target>

    <target name="clean-package" depends="clean,package"/>

</project>
~~~

You can run:

~~~bash
ant clean-package
~~~

The `clean-package` target invokes `clean` and then `package`. `package` runs through `compile`, `process-resources`, and `init`. Thus, the artifact is built from clean output, containing both compiled bytecode and copied resources.

In a real build, ensure `src/main/resources` exists or adjust the target if the project has no resource directory. You also need to configure the dependency classpath for `javac` if the source uses external libraries. The example above focuses on combining classes and resources into a JAR.

## 12. Inspecting JAR Contents After Creation

After packaging, verify that the artifact has the expected entries and manifest.

List contents:

~~~bash
jar tf dist/application-1.0.0.jar
~~~

Check specifically:

- `com/example/Main.class` is present.
- Required production classes are present.
- `app.properties` or other resources are at the expected paths.
- `META-INF/MANIFEST.MF` is present.
- No unintended source files, test classes, or temporary files are included.

To inspect the manifest, extract it into a temporary directory:

~~~bash
mkdir jar-inspect
cd jar-inspect
jar xf ../dist/application-1.0.0.jar META-INF/MANIFEST.MF
cat META-INF/MANIFEST.MF
~~~

On Windows PowerShell, you can use `Get-Content` to read the manifest after extraction. If the JAR has `Main-Class`, try running it with `java -jar` in a compatible environment. A successful run does not replace inspecting archive contents, but it confirms the launcher and runtime dependencies at a basic level.

You can use an Ant task to verify the file exists before proceeding to release steps:

~~~xml
<target name="check-package" depends="package">
    <available file="${dist.dir}/application-${app.version}.jar"
               type="file"
               property="jar.exists"/>
    <fail unless="jar.exists"
          message="JAR artifact was not created"/>
</target>
~~~

This only checks existence. Verifying entries, manifest, checksums, and runnability requires dedicated verification steps.

## 13. Common Errors When Creating a JAR

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Empty JAR or missing classes | Compilation did not run, wrong `basedir`, or wrong output directory | Check target dependencies and the classes directory |
| JAR has classes but missing resources | Resources were not copied or FileSet was not added | Check `process-resources`, `resources.dir`, and JAR entries |
| Resource cannot be read at runtime | Path in JAR differs from the path requested in code | Check package path and `getResourceAsStream` calls |
| `no main manifest attribute` | Manifest lacks `Main-Class` | Add `Main-Class` attribute with the fully qualified class name |
| `Could not find or load main class` | Wrong package/class name or class missing from archive | Compare `Main-Class` with the `.class` path in the JAR |
| `NoClassDefFoundError` at runtime | External dependencies are not provided | Copy dependencies and configure manifest `Class-Path`, or build a fat JAR properly |
| Stale files in JAR | Classes directory retains outputs from a previous build | Run clean and regenerate outputs |
| Duplicate entry names | Multiple FileSets contribute the same relative path | Adjust include/exclude rules or reorganize the resource tree |
| Manifest lacks expected values | Wrong property used or another manifest source | Print properties and check `manifest`/nested `<manifest>` configuration |
| JAR fails to run on target runtime | Incompatible bytecode/API or dependencies | Check Java release, runtime, and dependency versions |

When debugging, check in order: whether compiled classes output is correct, whether resources are correct, whether the package target receives the right directory, whether the manifest is correct, and whether runtime dependencies are distributed.

## 14. Notes on Artifact Quality

Release artifacts should be built from deterministic inputs and be verifiable. Useful principles:

- Run a clean build when you need to guarantee no stale outputs are reused.
- Include the version in both the JAR filename and the manifest.
- Package only necessary contents; exclude test files, logs, caches, and secrets.
- Verify that resources are placed at the right paths.
- Distribute dependencies using a clear strategy: sibling JARs with manifest `Class-Path`, or a properly processed combined archive.
- Store checksums and release metadata according to project policy.
- Inspect the actual generated JAR before uploading or deploying.

A JAR is an artifact built from bytecode and resources. Successfully creating the file does not prove the application has all required dependencies or can run on the target environment. Therefore, archive inspection and runtime testing are essential parts of the packaging workflow.

## Conclusion

In Ant, the `<jar>` task packages compiled classes and resources into an archive using `basedir` or nested FileSets. The packaging target should depend on compilation and resource preparation to ensure inputs are ready. A nested `<manifest>` can add metadata and `Main-Class` to produce an executable JAR; `Class-Path` only references external dependencies and does not embed them into the archive. Distinguish between library JARs, executable JARs, and fat JARs, and verify the artifact's contents, manifest, resources, and runtime dependencies before releasing.