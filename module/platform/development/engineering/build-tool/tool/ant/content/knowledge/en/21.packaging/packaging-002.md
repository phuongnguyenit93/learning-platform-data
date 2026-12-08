# Configuring Manifest with Main-Class, Class-Path, and Version Information

## Objective

The manifest is a metadata file inside a JAR, typically located at `META-INF/MANIFEST.MF`. It describes how the Java launcher starts the application, which dependent JARs need to be loaded, and version or vendor information for the packaged component.

When creating a JAR with Apache Ant, the `jar` task allows declaring the manifest directly in the buildfile. Three groups of information commonly need configuration:

- **Main-Class**: the name of the class containing the application entry point when run via `java -jar`.
- **Class-Path**: external library or directory locations required by the application at runtime.
- **Version information**: attributes such as `Implementation-Version`, `Specification-Version`, product name, and vendor.

The manifest affects how the JAR is used after packaging. A JAR may be built successfully yet fail to run if `Main-Class` is wrong, `Class-Path` points to the wrong location, or dependent libraries are not distributed alongside the application.

## 1. Where Does the Manifest Live and What Is It Used For?

JAR is an archive format based on ZIP. In addition to application classes and resources, a JAR can contain a `META-INF` directory. The standard manifest file resides at:

~~~text
META-INF/MANIFEST.MF
~~~

A simple manifest may look like this:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
Class-Path: lib/logging.jar lib/json-core.jar
Implementation-Title: Sample Application
Implementation-Version: 2.4.0
Implementation-Vendor: Example Corporation

~~~

A manifest consists of headers in name-value form. Primary headers reside in the main section at the top of the file. Additional sections may exist for individual packages or resource groups.

The manifest is read by the Java runtime when the JAR is used. It is also where metadata is stored for packaging, deployment, or version-inspection tools.

### 1.1. Ant Generating the Manifest When Packaging a JAR

Ant's `jar` task creates a JAR from classes and resources while optionally adding a manifest:

~~~xml
<jar destfile="build/sample-app.jar">
    <fileset dir="build/classes"/>
    <manifest>
        <attribute name="Main-Class"
                   value="com.example.app.Main"/>
        <attribute name="Implementation-Version"
                   value="2.4.0"/>
    </manifest>
</jar>
~~~

The `manifest` element nested inside `jar` contains the attributes to write to `META-INF/MANIFEST.MF`. Ant generates a default manifest if the buildfile does not provide custom content, then appends the declared attributes.

It is good practice to declare the manifest directly inside the `jar` task so packaging configuration can be reviewed and maintained in one place.

## 2. Main-Class: Specifying the Application Entry Point

### 2.1. Value of Main-Class

`Main-Class` must be the fully qualified Java class name, including package and class name, without the `.class` extension.

For example, given the class:

~~~java
package com.example.app;

public class Main {
    public static void main(String[] args) {
        System.out.println("Application started");
    }
}
~~~

The manifest value is:

~~~text
Main-Class: com.example.app.Main
~~~

Do not write a file path such as `com/example/app/Main.class`, do not add a leading slash, and do not write the Java source filename `Main.java`.

### 2.2. Configuring Main-Class in Ant

~~~xml
<jar destfile="build/sample-app.jar">
    <fileset dir="build/classes"/>
    <manifest>
        <attribute name="Main-Class"
                   value="com.example.app.Main"/>
    </manifest>
</jar>
~~~

During packaging, Ant writes `Main-Class` into the main section of the manifest. Afterward, you can run:

~~~text
java -jar build/sample-app.jar
~~~

The Java launcher reads the manifest, locates the specified class, and invokes the `main` method.

### 2.3. Requirements for the Main Class to Run

The specified class must have a valid `main` method according to Java launcher rules, typically:

~~~java
public static void main(String[] args)
~~~

The class must also be inside the JAR or discoverable on the runtime classpath. If `Main-Class` has the wrong package, wrong casing, or the class was not packaged, `java -jar` reports that the main class could not be found or loaded.

A library JAR usually does not need `Main-Class`. If the JAR only provides an API for other applications to use, omit this attribute instead of setting an arbitrary class as the entry point.

### 2.4. Main-Class Does Not Automatically Add Classes to the JAR

Declaring `Main-Class` only writes the class name into the manifest. It does not compile source code, automatically find missing classes, or package other classes.

Ensure the `compile` target runs before the `jar` target and the directory containing compiled classes is added to the archive:

~~~xml
<target name="compile">
    <mkdir dir="build/classes"/>
    <javac srcdir="src"
           destdir="build/classes"
           includeantruntime="false"/>
</target>

<target name="package" depends="compile">
    <jar destfile="build/sample-app.jar">
        <fileset dir="build/classes"/>
        <manifest>
            <attribute name="Main-Class"
                       value="com.example.app.Main"/>
        </manifest>
    </jar>
</target>
~~~

The target dependency ensures compilation completes before packaging.

## 3. Class-Path: Declaring Libraries Needed at Runtime

### 3.1. Manifest Class-Path Differs from javac Classpath

The manifest `Class-Path` attribute describes additional locations the Java runtime should search when loading the JAR. It is commonly used so an application launched with `java -jar` can load libraries placed outside the main JAR.

Distinguish between:

| Configuration | When Used | Purpose |
|---|---|---|
| `javac` classpath in Ant | During compilation | Helps the compiler find dependent classes and libraries |
| `Class-Path` in manifest | When running the JAR | Helps the Java runtime find external libraries |
| Directories or JARs packaged directly | When running the JAR | Provides classes and resources directly inside the archive |

Writing `Class-Path` into the manifest does not replace the classpath needed by the `javac` task. The build must still supply dependencies to the compiler during compilation.

### 3.2. Class-Path Syntax

The `Class-Path` value is a space-separated list of relative URLs:

~~~text
Class-Path: lib/logging.jar lib/json-core.jar
~~~

Do not use semicolons on Windows or colons on Unix as in command-line classpath strings. The manifest uses spaces between URLs.

URLs are resolved relative to the location of the JAR containing the manifest. Example distribution layout:

~~~text
dist/
├── sample-app.jar
└── lib/
    ├── logging.jar
    └── json-core.jar
~~~

The manifest of `sample-app.jar` can specify:

~~~text
Class-Path: lib/logging.jar lib/json-core.jar
~~~

When running the main JAR in `dist`, the Java runtime looks for libraries in `dist/lib`.

### 3.3. Declaring Class-Path in Ant

~~~xml
<jar destfile="dist/sample-app.jar">
    <fileset dir="build/classes"/>

    <manifest>
        <attribute name="Main-Class"
                   value="com.example.app.Main"/>
        <attribute name="Class-Path"
                   value="lib/logging.jar lib/json-core.jar"/>
    </manifest>
</jar>
~~~

The `jar` task only writes references into the manifest. It does not automatically download or copy dependent JARs into `lib`. The build needs a separate distribution step to place dependencies in the right location.

Example:

~~~xml
<target name="package" depends="compile">
    <mkdir dir="dist/lib"/>

    <copy todir="dist/lib">
        <fileset dir="lib">
            <include name="logging.jar"/>
            <include name="json-core.jar"/>
        </fileset>
    </copy>

    <jar destfile="dist/sample-app.jar">
        <fileset dir="build/classes"/>
        <manifest>
            <attribute name="Main-Class"
                       value="com.example.app.Main"/>
            <attribute name="Class-Path"
                       value="lib/logging.jar lib/json-core.jar"/>
        </manifest>
    </jar>
</target>
~~~

As a result, `dist` contains the main JAR and the libraries at the exact paths referenced by the manifest.

### 3.4. Paths in Class-Path Are Relative URLs

Manifest `Class-Path` follows URL rules, not operating-system path rules. Key points to remember:

- Use forward slashes `/` in URLs.
- Use spaces to separate entries.
- Each entry is resolved relative to the location of the main JAR.
- Referenced directories should end with a trailing `/` to indicate a directory.
- Names with spaces or special characters must be URL-encoded; it is best to avoid spaces in distribution directories.
- Do not use wildcards like `lib/*`; manifest `Class-Path` does not expand wildcards like the Java launcher's `-cp` option.

Example referencing a directory:

~~~text
Class-Path: classes/ lib/logging.jar
~~~

If the JAR is located in `dist`, `classes/` resolves to the `dist/classes` directory.

### 3.5. Class-Path Does Not Package Dependencies

A common mistake is listing library names in `Class-Path` while forgetting to distribute those JAR files.

The manifest might contain:

~~~text
Class-Path: lib/logging.jar
~~~

but if `dist/lib/logging.jar` does not exist, the application will still throw missing-class errors at runtime.

Treat the manifest as a reference list. The actual files must be copied or fetched separately, and the directory structure must match the recorded URLs exactly.

### 3.6. When Running java -jar

When using:

~~~text
java -jar dist/sample-app.jar
~~~

The Java launcher uses `Main-Class` and `Class-Path` from the main JAR's manifest. External classpath options such as `-cp` are not used to override the application classpath in `-jar` mode.

If you want to control the classpath entirely from the command line, you can run:

~~~text
java -cp "dist/sample-app.jar;dist/lib/*" com.example.app.Main
~~~

The separator in this example is the Windows semicolon; on Unix-like systems, use a colon. This is a command-line mechanism, distinct from `Class-Path` in the manifest.

For applications distributed as executable JARs, test directly with `java -jar` to confirm the manifest behaves as expected.

## 4. Version Information in the Manifest

The manifest can store metadata describing the product version, API specification version, and vendor.

Commonly used attributes:

| Attribute | Meaning |
|---|---|
| `Implementation-Title` | Name of the implemented component or product |
| `Implementation-Version` | Specific version of the implementation |
| `Implementation-Vendor` | Organization providing the implementation |
| `Specification-Title` | Name of the specification or API implemented by the component |
| `Specification-Version` | Version of the specification or API |
| `Specification-Vendor` | Organization responsible for the specification |
| `Implementation-URL` | URL with information about the implementation |
| `Specification-URL` | URL of the specification document |

Do not confuse `Implementation-Version` with `Specification-Version`:

- `Implementation-Version` changes when the implementation or product release changes.
- `Specification-Version` describes the version of the contract/API that the component conforms to.

For example, a library may implement `Specification-Version` 3.1 while its specific implementation is at `Implementation-Version` 3.1.7.

### 4.1. Declaring Version Metadata

~~~xml
<manifest>
    <attribute name="Implementation-Title"
               value="Sample Application"/>
    <attribute name="Implementation-Version"
               value="2.4.0"/>
    <attribute name="Implementation-Vendor"
               value="Example Corporation"/>

    <attribute name="Specification-Title"
               value="Sample Application API"/>
    <attribute name="Specification-Version"
               value="2.3"/>
    <attribute name="Specification-Vendor"
               value="Example Corporation"/>
</manifest>
~~~

The values are written to the main section of the manifest. Other tools can read them to display version information or inspect components.

### 4.2. Using Properties to Manage Versions

Avoid repeating the same version number in multiple places in the buildfile. You can place values in a properties file:

**version.properties**

~~~properties
application.title=Sample Application
release.version=2.4.0
specification.version=2.3
vendor.name=Example Corporation
~~~

Load the file before packaging:

~~~xml
<project name="versioned-jar" default="package" basedir=".">
    <property file="version.properties"/>

    <target name="package" depends="compile">
        <jar destfile="dist/sample-app-${release.version}.jar">
            <fileset dir="build/classes"/>
            <manifest>
                <attribute name="Main-Class"
                           value="com.example.app.Main"/>
                <attribute name="Implementation-Title"
                           value="${application.title}"/>
                <attribute name="Implementation-Version"
                           value="${release.version}"/>
                <attribute name="Implementation-Vendor"
                           value="${vendor.name}"/>
                <attribute name="Specification-Version"
                           value="${specification.version}"/>
            </manifest>
        </jar>
    </target>
</project>
~~~

Benefits:

- The JAR filename and `Implementation-Version` can share the same source value.
- Versions can be updated without editing the manifest in multiple places.
- CI can pass the version via a command-line property.

Example:

~~~text
ant -Drelease.version=2.4.1 package
~~~

Properties passed from the command line take precedence over properties loaded from the buildfile or properties files. However, Ant properties are immutable once set; if a property has already been assigned earlier, a later declaration will not overwrite it. Organize the loading order of defaults and environment overrides deliberately.

### 4.3. Adding Build Number or Revision

Custom attributes can be added to record the build number or revision:

~~~xml
<manifest>
    <attribute name="Implementation-Version"
               value="${release.version}"/>
    <attribute name="Build-Number"
               value="${build.number}"/>
    <attribute name="Build-Revision"
               value="${git.revision}"/>
</manifest>
~~~

Custom headers help internal tools or operations teams trace metadata. Header names must follow manifest header naming rules, without spaces or arbitrary delimiters.

Only record verified information. If the build does not know the revision, do not fabricate a plausible-looking value that does not reflect the actual commit.

## 5. Package-Specific Sections

Besides the main section, a manifest can have sections applying to specific packages or resource paths.

Example:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
Implementation-Version: 2.4.0

Name: com/example/security/
Sealed: true

Name: com/example/api/
Specification-Version: 2.3

~~~

A section starts with a `Name` header. Subsequent attributes apply to the entry named in that section until the next section.

### 5.1. Declaring Sections in Ant

~~~xml
<manifest>
    <attribute name="Main-Class"
               value="com.example.app.Main"/>
    <attribute name="Implementation-Version"
               value="2.4.0"/>

    <section name="com/example/security/">
        <attribute name="Sealed" value="true"/>
    </section>

    <section name="com/example/api/">
        <attribute name="Specification-Version"
                   value="2.3"/>
    </section>
</manifest>
~~~

The `Sealed` attribute can be used to require that classes in the corresponding package be loaded only from the same code source under Java's package-sealing mechanism. This setting affects how class loaders handle packages; enable it only when the distribution structure is designed accordingly.

Package sections are useful when different packages have different specification information or sealing states. There is no need to create separate sections if the entire JAR shares a single set of metadata.

## 6. Complete Manifest for an Executable JAR

The following example combines `Main-Class`, `Class-Path`, and version information:

~~~xml
<project name="sample-app" default="package" basedir=".">
    <property file="version.properties"/>

    <property name="classes.dir" location="build/classes"/>
    <property name="dist.dir" location="dist"/>
    <property name="lib.dir" location="lib"/>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="src"
               destdir="${classes.dir}"
               classpathref="compile.classpath"
               includeantruntime="false"/>
    </target>

    <path id="compile.classpath">
        <fileset dir="${lib.dir}">
            <include name="*.jar"/>
        </fileset>
    </path>

    <target name="package" depends="compile">
        <mkdir dir="${dist.dir}/lib"/>

        <copy todir="${dist.dir}/lib">
            <fileset dir="${lib.dir}">
                <include name="*.jar"/>
            </fileset>
        </copy>

        <jar destfile="${dist.dir}/sample-app-${release.version}.jar">
            <fileset dir="${classes.dir}"/>

            <manifest>
                <attribute name="Main-Class"
                           value="com.example.app.Main"/>
                <attribute name="Class-Path"
                           value="lib/logging.jar lib/json-core.jar"/>

                <attribute name="Implementation-Title"
                           value="${application.title}"/>
                <attribute name="Implementation-Version"
                           value="${release.version}"/>
                <attribute name="Implementation-Vendor"
                           value="${vendor.name}"/>

                <attribute name="Specification-Version"
                           value="${specification.version}"/>
            </manifest>
        </jar>
    </target>
</project>
~~~

In this example, the build assumes `lib` contains only the libraries referenced in `Class-Path`. If the directory contains other JARs, adjust the copy fileset or the `Class-Path` value to avoid distributing extra or missing dependencies.

Output structure:

~~~text
dist/
├── sample-app-2.4.0.jar
└── lib/
    ├── logging.jar
    └── json-core.jar
~~~

Running the application:

~~~text
java -jar dist/sample-app-2.4.0.jar
~~~

`Main-Class` identifies the starting class; `Class-Path` locates the two JARs in `dist/lib`; `Implementation-Version` indicates the implementation version.

## 7. Moving the Manifest to a Separate File

When a manifest has many attributes or is shared across multiple buildfiles, you can store the manifest contents in a separate file and pass it to the `jar` task via its `manifest` attribute.

Example **config/MANIFEST.MF** file:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
Implementation-Title: Sample Application
Implementation-Version: 2.4.0

~~~

Using it in Ant:

~~~xml
<jar destfile="dist/sample-app.jar"
     manifest="config/MANIFEST.MF">
    <fileset dir="build/classes"/>
</jar>
~~~

This approach is useful when the manifest is maintained independently of the buildfile. However, if values vary by version or environment, declaring a nested `manifest` with property expansion can be easier to manage.

Do not declare the same attribute redundantly in both the manifest file and the nested `manifest` unintentionally. When merging multiple manifest sources is necessary, understand the `jar` task's merge rules to avoid unexpected results.

## 8. Duplicate Manifests and Merging Manifests from Dependencies

Some input JARs may already contain `META-INF/MANIFEST.MF`. When the `jar` task pulls contents from a FileSet or resource collection into a new JAR, it must decide how to handle source manifests.

The `jar` task provides the `filesetmanifest` attribute with these modes:

| Value | Meaning |
|---|---|
| `skip` | Ignores manifests in input FileSets; this is the default behavior |
| `merge` | Merges manifests from input JARs into the target JAR's manifest |
| `mergewithoutmain` | Merges other sections without importing the main section of source manifests |

When building a normal application JAR, keeping the default `skip` mode is usually appropriate because the output JAR's manifest is controlled by the buildfile.

If repackaging multiple JARs and needing to retain per-package metadata, consider `merge` or `mergewithoutmain`. Inspect duplicate headers and section contents after packaging; do not assume merging automatically produces a semantically valid manifest for every dependency.

Manifest merging is not a complete substitute for building a fat JAR or shaded JAR. Packaging all classes and resources from multiple libraries into one JAR may also require handling service files, signatures, duplicate resource names, and module metadata.

## 9. Manifest Formatting Rules to Remember

### 9.1. Main Section and Package Sections

The main section sits at the top of the file. Attributes such as `Main-Class`, `Class-Path`, and `Implementation-Version` belong here.

A package section begins with a `Name` line and is separated from the previous section by a blank line. Attributes inside the section apply only to the entry specified in `Name`.

Do not place `Main-Class` or `Class-Path` inside a package section if the goal is to configure launch behavior for the entire JAR.

### 9.2. Long Lines and Special Characters

Manifests enforce physical line-length limits. When a header is long, the next line must be a continuation line starting with a single space. Ant automatically handles writing and line wrapping when using the `manifest` element; do not manually insert arbitrary line breaks into attribute values.

For example, a `Class-Path` with multiple dependencies should be passed as a single value in Ant:

~~~xml
<attribute name="Class-Path"
           value="lib/alpha.jar lib/beta.jar lib/gamma.jar"/>
~~~

Ant writes the manifest in the proper format. If you author `MANIFEST.MF` manually, follow continuation-line rules and manifest encoding requirements.

### 9.3. Blank Lines Ending Sections

The manifest uses blank lines to separate the main section and named sections. When authoring a manifest file by hand, keep a blank line at the end of each section. When using Ant's nested `manifest`, let the task handle formatting.

### 9.4. Header Names and Values

Header names cannot arbitrarily contain spaces. Use standard manifest attribute names such as `Main-Class`, `Class-Path`, `Implementation-Version`, or custom names conforming to the rules.

Values must be written as text. If a property expands to an empty string or is unset, the manifest may end up missing required metadata. Provide explicit version values before packaging.

## 10. Inspecting the Manifest After Building the JAR

After running the `package` target, verify the JAR contents and manifest rather than relying solely on the task succeeding.

### 10.1. Listing JAR Contents

Use the JDK `jar` tool:

~~~text
jar tf dist/sample-app-2.4.0.jar
~~~

Verify that `META-INF/MANIFEST.MF`, the `Main` class, and required resources are present.

### 10.2. Reading the Manifest

You can extract only the manifest into a temporary directory:

~~~text
jar xf dist/sample-app-2.4.0.jar META-INF/MANIFEST.MF
~~~

Then open `META-INF/MANIFEST.MF` to check `Main-Class`, `Class-Path`, and version attributes.

When running `jar xf`, execute it in a temporary directory to avoid overwriting an existing `META-INF` file in your workspace.

### 10.3. Testing the Executable JAR

~~~text
java -jar dist/sample-app-2.4.0.jar
~~~

If `Main-Class` is correct and dependencies are placed properly, the application should start.

Common errors:

- `No main manifest attribute`: the manifest lacks `Main-Class`.
- `Could not find or load main class`: `Main-Class` name is wrong or the class is missing from the JAR/classpath.
- `NoClassDefFoundError`: a library is missing or `Class-Path` points to the wrong location.
- `ClassNotFoundException`: the runtime cannot find a requested class.
- `UnsupportedClassVersionError`: the JAR was compiled with a newer Java version than the active runtime.

Inspect the manifest and `dist` directory layout to pinpoint the cause.

## 11. Common Manifest Configuration Errors

| Symptom | Cause | Resolution |
|---|---|---|
| `java -jar` reports no main manifest attribute | Missing `Main-Class` | Add `Main-Class` to the main section |
| Main class not found | Wrong package/class name or class not packaged | Check class files and fully qualified name |
| Application missing libraries at runtime | Incorrect `Class-Path` or dependent JARs not distributed | Compare relative URLs against the `dist` layout |
| Using `;` or `:` in `Class-Path` | Confused with command-line classpath | Use spaces to separate URLs |
| Libraries exist in `lib` directory but are not loaded | `Class-Path` does not point to the right relative location | Compute paths from the directory containing the main JAR |
| Added `Class-Path` yet `javac` still reports missing packages | Confusing runtime manifest classpath with compile classpath | Declare a separate classpath for `javac` |
| Version in JAR filename differs from manifest | Two values hardcoded in separate places | Share the same `release.version` property |
| Version metadata is empty | Property not loaded or misspelled property name | Check properties file and declaration order |
| Manifest has duplicate headers | Merging multiple manifest sources or duplicate declarations | Check `filesetmanifest` and manifest sources |
| JAR runs on build machine but fails elsewhere | `Class-Path` references local paths or undistributed dependencies | Use relative structure inside the distribution package |
| Hand-written manifest fails to parse | Broken line length, continuation, or section rules | Use Ant's nested `manifest` or follow standard formatting |

## 12. Best Practices

- Specify `Main-Class` using the fully qualified class name without `.class`.
- Only declare `Main-Class` for JARs intended to run as applications.
- Keep `Class-Path` relative to the main JAR's location so the distribution bundle is portable.
- Use spaces between URLs in `Class-Path`, not OS path separators.
- Do not use wildcards in manifest `Class-Path`.
- Copy dependencies into the exact directory structure referenced by `Class-Path`.
- Declare the compile classpath separately; manifest `Class-Path` does not serve the `javac` step.
- Manage `Implementation-Version` and the JAR filename from the same property.
- Distinguish between implementation version and specification version.
- Record build numbers or revisions only when reliable data is available.
- Use package sections for metadata specific to a package.
- Keep the default `filesetmanifest=skip` unless merging source manifests is genuinely needed.
- Inspect `META-INF/MANIFEST.MF` after creating the JAR.
- Test with `java -jar` in the actual distribution directory layout.
- Do not use absolute paths tied to the build machine in manifests of distributed artifacts.

## 13. Pre-Release JAR Self-Check

Before including an artifact in a release, answer:

1. Is the JAR a library or an executable JAR? Is `Main-Class` actually needed?
2. Does `Main-Class` have the exact fully qualified name, and is the class packaged?
3. Does the main class have a valid `main` method?
4. Does `Class-Path` include all required runtime dependencies?
5. Are `Class-Path` entries relative to the location of the main JAR?
6. Are dependent JARs copied into the right distribution directory?
7. Was manifest `Class-Path` confused with `javac`'s classpath?
8. Does `Implementation-Version` match the artifact filename?
9. Does `Specification-Version` accurately describe the API/specification version?
10. Are package sections or `Sealed` needed for any package?
11. Are there source manifests from dependencies that need merging, and is `filesetmanifest` set properly?
12. Have you read back `META-INF/MANIFEST.MF` and tested with `java -jar`?

The manifest is the metadata contract between the packaging step and the environment running the JAR. `Main-Class` defines the entry point, `Class-Path` describes external runtime dependencies, and version attributes identify which implementation or specification the artifact belongs to. When these values are managed via properties and verified after packaging, the JAR becomes easier to run, distribute, and trace.

## References

- [Apache Ant — Jar Task](https://ant.apache.org/manual/Tasks/jar.html)
- [Java JAR File Specification — Manifest](https://docs.oracle.com/en/java/javase/21/docs/specs/jar/jar.html)
- [Java Launcher — java command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
