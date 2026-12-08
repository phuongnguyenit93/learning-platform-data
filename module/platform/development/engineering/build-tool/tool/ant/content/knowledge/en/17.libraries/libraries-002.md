# Manual Library Management in `lib` and Version Provenance Documentation

A Java project often needs external libraries to work with databases, process JSON, write logs, or provide shared functionality. With Apache Ant, a project can manage these JARs directly in a `lib` directory and declare them on the classpaths of compile, test, or application-execution tasks.

Manual management means the development team downloads, selects, stores, and updates each library themselves. Because the buildfile does not automatically resolve dependencies and transitive dependencies, the project must clearly record which libraries are used, where they come from, which versions and licenses apply, and how to verify the JAR files. Without provenance information, a JAR in `lib` can become an unverified binary of unknown origin that is hard to update and hard to reproduce in builds.

## 1. Structure of the `lib` Directory

A simple organization places the application's runtime JARs in `lib`:

```text
inventory-app/
├── build.xml
├── src/
│   └── main/java/
├── lib/
│   ├── jackson-core-2.17.2.jar
│   ├── jackson-databind-2.17.2.jar
│   ├── jackson-annotations-2.17.2.jar
│   ├── slf4j-api-2.0.16.jar
│   ├── README.md
│   └── dependencies.properties
├── build/
└── dist/
```

JAR filenames should state the artifact name and specific version. For example, `jackson-core-2.17.2.jar` is easier to identify than `jackson-core.jar` or `latest.jar`. When multiple versions of the same library exist, the filename lets readers immediately see which version is stored in the repository.

For larger projects, libraries can be grouped by purpose:

```text
lib/
├── compile/
├── runtime/
├── test/
├── tools/
└── metadata/
```

- `compile`: libraries required to compile source code.
- `runtime`: libraries required when the application runs.
- `test`: frameworks and libraries used only when compiling or running tests.
- `tools`: build support libraries or tools if the project genuinely needs to manage them here.
- `metadata`: dependency lists, license information, checksums, or provenance documentation.

This is a project convention, not a mandatory Ant directory layout. A single `lib` directory can be used for small projects, provided naming and scope of use remain clear.

## 2. Recording the Provenance and Version of Each Library

Each JAR should have a record answering: what is this library, who published it, where was it obtained, which version is used, why is it needed, what license applies, and what other dependencies accompany it?

A table in `lib/README.md` can use the following structure:

| Artifact | Version | Download Source | License | Purpose |
|---|---|---|---|---|
| `jackson-core` | `2.17.2` | Maven Central, group `com.fasterxml.jackson.core` | Apache-2.0 | Reading/writing JSON at runtime |
| `jackson-databind` | `2.17.2` | Maven Central, group `com.fasterxml.jackson.core` | Apache-2.0 | Mapping JSON to Java objects |
| `jackson-annotations` | `2.17.2` | Maven Central, group `com.fasterxml.jackson.core` | Apache-2.0 | Annotations used by Jackson |
| `slf4j-api` | `2.0.16` | Maven Central, group `org.slf4j` | MIT | Logging API |

The values above are illustrative examples of how to record metadata. When adding a library to a real project, verify the version, distribution source, and license of the exact artifact downloaded. Never infer a JAR's license from its filename alone.

Information to record for each dependency:

- **Artifact name and version:** identifies the exact binary in use.
- **Publisher group or namespace:** distinguishes libraries with similar names.
- **Download source:** repository URL or official release page, along with download date if required by process.
- **Checksum:** SHA-256 of the exact JAR file placed in the project.
- **License:** license identifier and link to the applicable license text.
- **Intended usage:** which component needs the library and whether it is for compile, test, or runtime.
- **Transitive dependencies:** other libraries required for this library to function.
- **Update notes:** rationale for choosing the version, compatibility constraints, or notable changes.

## 3. Creating a Metadata File for Dependencies

You can maintain a `lib/README.md` or `lib/dependencies.properties` file in the repository. For example:

`lib/dependencies.properties`:

```properties
# JSON processing
jackson.group=com.fasterxml.jackson.core
jackson.version=2.17.2
jackson.core=jackson-core-2.17.2.jar
jackson.databind=jackson-databind-2.17.2.jar
jackson.annotations=jackson-annotations-2.17.2.jar

# Logging API
slf4j.group=org.slf4j
slf4j.version=2.0.16
slf4j.api=slf4j-api-2.0.16.jar
```

This file is project-managed metadata. Ant can load it using `<property file="..."/>` if the buildfile needs to reuse versions or JAR filenames across multiple places:

```xml
<property file="lib/dependencies.properties"/>

<path id="application.classpath">
    <pathelement location="lib/${jackson.core}"/>
    <pathelement location="lib/${jackson.databind}"/>
    <pathelement location="lib/${jackson.annotations}"/>
    <pathelement location="lib/${slf4j.api}"/>
</path>
```

Storing filenames in metadata avoids repeating version strings in multiple places. However, metadata does not download JARs automatically and does not verify that file contents match the recorded artifact. The team must still place the exact binaries in `lib` and verify checksums.

## 4. Declaring Classpaths Explicitly in `build.xml`

After placing JARs into `lib`, declare them in a `Path` datatype:

```xml
<path id="compile.classpath">
    <pathelement location="lib/jackson-core-2.17.2.jar"/>
    <pathelement location="lib/jackson-databind-2.17.2.jar"/>
    <pathelement location="lib/jackson-annotations-2.17.2.jar"/>
    <pathelement location="lib/slf4j-api-2.0.16.jar"/>
</path>
```

Then use this path in the `javac` task:

```xml
<target name="compile">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"
           encoding="UTF-8">
        <classpath refid="compile.classpath"/>
    </javac>
</target>
```

And use a runtime path when running the application:

```xml
<target name="run" depends="compile">
    <java classname="com.example.Main"
          fork="true"
          failonerror="true">
        <classpath>
            <pathelement location="build/classes"/>
            <path refid="compile.classpath"/>
        </classpath>
    </java>
</target>
```

`Path` allows combining explicit elements and previously declared paths. This makes the buildfile show exactly which JARs participate in compilation and runtime.

### Using FileSet to Include All JARs

For small projects, all JARs in a directory can be included via FileSet:

```xml
<path id="application.classpath">
    <pathelement location="build/classes"/>
    <fileset dir="lib" includes="*.jar"/>
</path>
```

This is concise, but its effect must be understood: any JAR placed in `lib` automatically enters the classpath. If that directory contains compile-only JARs, test JARs, old versions, or replacement versions, the build may load unintended libraries. For projects requiring strict control, declare each JAR individually or use separate FileSets grouped by clear conventions.

Do not keep two versions of the same artifact in a directory scanned by `*.jar`. Both can appear on the classpath, making behavior depend on classloading order. Remove the old version from the active set or separate it outside the active classpath.

## 5. Distinguishing Compile, Runtime, and Test Dependencies

Not every library is needed at every stage. For example, a library's API may be required to compile, while a specific implementation is only loaded at runtime. Test frameworks are needed only for test targets.

```xml
<path id="compile.classpath">
    <fileset dir="lib/compile" includes="*.jar"/>
</path>

<path id="runtime.classpath">
    <pathelement location="build/classes"/>
    <fileset dir="lib/compile" includes="*.jar"/>
    <fileset dir="lib/runtime" includes="*.jar"/>
</path>

<path id="test.classpath">
    <pathelement location="build/classes"/>
    <pathelement location="build/test-classes"/>
    <path refid="compile.classpath"/>
    <path refid="runtime.classpath"/>
    <fileset dir="lib/test" includes="*.jar"/>
</path>
```

This example illustrates scope separation. Some JARs may be needed at both compile and runtime, so they can appear in both paths. Avoid adding test libraries to the runtime of a released application if the application does not need them.

## 6. Managing Transitive Dependencies

One JAR may depend on other JARs. For example, library A uses library B; if only A is added to `lib`, the application may compile yet fail at runtime due to missing classes from B.

When managing dependencies manually, the project must document transitive dependencies and add the required artifacts by hand. Ant does not automatically read Maven metadata from JARs to resolve and download transitive dependencies like a dedicated dependency manager.

A dependency record may include:

```text
Application
└── jackson-databind 2.17.2
    ├── jackson-core 2.17.2
    └── jackson-annotations 2.17.2
```

This illustrates how relationships can be represented. Obtain the exact dependency list from the release metadata of the version in use, such as the corresponding POM in a repository or the library's official documentation. Do not guess transitive dependencies from JAR filenames currently sitting in a directory.

If a library needs a transitive dependency that is missing from `lib`, common errors are `NoClassDefFoundError` or `ClassNotFoundException` at runtime. When this happens, identify which artifact contains the missing class, add the appropriate compatible version, and update the metadata.

## 7. Recording Checksums to Verify Binaries

Checksums help detect a modified JAR, an incomplete download, or a binary replaced by a different file with the same name. SHA-256 is a common choice for recording a file's fingerprint.

On Windows PowerShell:

```powershell
Get-FileHash .\lib\jackson-core-2.17.2.jar -Algorithm SHA256
```

On Linux:

```sh
sha256sum lib/jackson-core-2.17.2.jar
```

On macOS:

```sh
shasum -a 256 lib/jackson-core-2.17.2.jar
```

Record the resulting checksum value in metadata along with the filename and download source. When receiving the JAR from another machine or restoring from storage, recompute the checksum and compare it against the recorded value.

Metadata example:

```text
File: jackson-core-2.17.2.jar
Artifact: com.fasterxml.jackson.core:jackson-core:2.17.2
Source: https://repo.maven.apache.org/maven2/
SHA-256: <record-verified-value>
License: Apache-2.0
```

Do not copy a checksum from another version or an untrusted page. A checksum only verifies that file contents match a reference value; it does not prove who published the file if the checksum source itself is untrusted. When a repository provides checksums or digital signatures, obtain them from official release channels and follow organizational verification procedures.

## 8. Inspecting JAR Contents and Release Information

A JAR is a structured ZIP file. You can list its contents with:

```sh
jar tf lib/jackson-core-2.17.2.jar
```

To inspect the manifest:

```sh
jar xf lib/jackson-core-2.17.2.jar META-INF/MANIFEST.MF
```

The second command extracts the manifest into the current directory. If you only want to read it without modifying the working directory, use an appropriate ZIP tool to print the entry contents. The manifest may contain implementation titles, versions, or packaging metadata, though not every JAR provides complete metadata and manifest entries do not replace official release sources.

For JARs that may be Java modules, use:

```sh
jar --describe-module --file lib/some-library.jar
```

To inspect dependencies and class references at the bytecode level, you can use `jdeps`:

```sh
jdeps --summary lib/some-library.jar
```

These tools help investigate the binaries in use, but they do not replace recording artifact coordinates, versions, download sources, and licenses in project metadata.

## 9. Recording Licenses and Distribution Obligations

External libraries come with license terms. Before placing a JAR into a repository or release package, identify the license of the exact version and check the obligations applicable to your project's usage.

Key points to check:

- Record the license name and either the license text or a link to the official source.
- Check requirements for preserving copyright notices, license notices, or `NOTICE` files.
- Determine whether notice files must be included in distribution packages.
- Check licenses of transitive dependencies, not only directly declared libraries.
- Document if the project modifies or repackages a binary compared to the original release.

Do not assume that every JAR downloaded from Maven Central carries the same license. The same repository hosts artifacts under many different licenses; inspect the metadata and accompanying documentation for each artifact and version.

## 10. Naming Rules and Version Pinning

Versioned filenames prevent silent binary replacement. For example:

```text
lib/
├── gson-2.11.0.jar
├── slf4j-api-2.0.16.jar
└── logback-classic-1.5.8.jar
```

Recommended principles:

1. Include the exact artifact name and version in the filename.
2. Do not use generic names such as `library.jar`, `new.jar`, or `latest.jar`.
3. Never overwrite an active JAR with a new version's binary while keeping the old filename.
4. Update the buildfile and metadata in the same change when upgrading a version.
5. If an old version must be kept for comparison, place it outside any directory included on the classpath.
6. Record the download source and checksum for the new binary.

Pinning versions ensures all build machines use the same dependencies. If `lib/*.jar` is scanned without conventions, someone can add an arbitrary JAR and inadvertently alter the application's classpath.

## 11. Updating or Replacing a Library

When upgrading a library, do more than just swap the JAR file. Handle all related information:

1. Identify the reason for upgrading, such as bug fixes, feature requirements, JDK compatibility, or security patches.
2. Select a specific version and review its release notes.
3. Identify transitive dependencies and compatible versions.
4. Download the binary from a trusted release source.
5. Verify checksum and license.
6. Place the new JAR in the proper directory, and update `Path` in `build.xml` and metadata.
7. Remove the old JAR from the active classpath to prevent two versions from being loaded together.
8. Compile, run tests, and start the application with the new configuration.
9. Record the change and rationale in the project's version history.

Do not keep both the old and new versions in the same FileSet passed to a classpath. Two JARs may contain the same fully qualified class names; the JVM typically uses the first class found, making behavior dependent on classpath ordering and hard to diagnose.

## 12. Creating a Target to Check Library Presence

Ant provides the `<available>` task to verify whether a file exists before running dependent targets. Example:

```xml
<target name="check-libraries">
    <available file="lib/jackson-core-2.17.2.jar"
               property="jackson.core.present"/>
    <fail unless="jackson.core.present"
          message="Missing lib/jackson-core-2.17.2.jar"/>
</target>

<target name="compile" depends="check-libraries">
    <!-- javac tasks are declared here. -->
</target>
```

This target checks for the file's presence at the specified path. It does not verify the JAR's checksum, license, or compatibility. If binary content verification is needed, add a checksum step or appropriate verification tool.

Multiple files can be checked using multiple `<available>` elements or a dedicated verification target so missing dependency errors surface early with clear messages.

## 13. Example Buildfile with Manual Library Management

The example below uses properties to pin JAR names, declares compile/runtime paths, and checks dependencies before compilation:

```xml
<project name="manual-library-demo" default="run" basedir=".">

    <property file="lib/dependencies.properties"/>
    <property name="src.dir" location="src/main/java"/>
    <property name="classes.dir" location="build/classes"/>

    <path id="application.dependencies">
        <pathelement location="lib/${jackson.core}"/>
        <pathelement location="lib/${jackson.databind}"/>
        <pathelement location="lib/${jackson.annotations}"/>
        <pathelement location="lib/${slf4j.api}"/>
    </path>

    <path id="runtime.classpath">
        <pathelement location="${classes.dir}"/>
        <path refid="application.dependencies"/>
    </path>

    <target name="check-libraries">
        <available file="lib/${jackson.core}"
                   property="jackson.core.present"/>
        <available file="lib/${jackson.databind}"
                   property="jackson.databind.present"/>
        <available file="lib/${jackson.annotations}"
                   property="jackson.annotations.present"/>
        <fail unless="jackson.core.present"
              message="Missing Jackson Core JAR"/>
        <fail unless="jackson.databind.present"
              message="Missing Jackson Databind JAR"/>
        <fail unless="jackson.annotations.present"
              message="Missing Jackson Annotations JAR"/>
    </target>

    <target name="compile" depends="check-libraries">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="application.dependencies"/>
        </javac>
    </target>

    <target name="run" depends="compile">
        <java classname="com.example.Main"
              fork="true"
              failonerror="true">
            <classpath refid="runtime.classpath"/>
        </java>
    </target>

</project>
```

The `dependencies.properties` file must contain keys matching the actual filenames. The example above only illustrates the structure; if changing a JAR version, update the artifact name, version, checksum, license, and transitive dependencies together.

## 14. Should JARs Be Committed to the Repository?

Storing binaries in Git has the advantage that checking out the repository already includes dependencies and builds do not require network access. However, JARs increase repository size, make diffs hard to review, and require clear update procedures.

Some projects store libraries directly in `lib`; others store binaries in an internal artifact repository and download them according to separate instructions. If choosing to commit JARs:

- Store only binaries whose licenses permit redistribution.
- Record provenance, checksums, and versions in the repository.
- Do not commit self-built JARs or JARs downloaded from unknown sources.
- Use immutable versioned filenames.
- Consider organizational binary storage policies and repository size limits.

If JARs are not committed, provide instructions for downloading the exact binaries and verifying checksums. Do not let builds silently rely on an unmanaged personal `lib` directory or lack reproducible setup instructions.

## 15. Common Issues and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| `javac` reports missing package | JAR missing from compile classpath or transitive dependency not added | Identify the artifact containing the required class and update Path and metadata |
| Application throws `NoClassDefFoundError` | Dependency present at compile time but missing at runtime | Add the JAR to the runtime classpath and verify transitive dependencies |
| Wrong library version runs | Multiple JARs for same artifact or filename lacks version | Pin version in filename and remove old version from classpath |
| Build behaves differently on two machines | One machine has undocumented local JAR or classpath scans uncontrolled JARs | Manage JARs and metadata in repository or provide a reproducible download process |
| Downloaded JAR does not match record | Binary replaced, corrupted download, or wrong reference checksum | Re-download from a trusted source and verify SHA-256 |
| Library license is unknown | Only JAR saved without release metadata | Verify exact artifact/version and record license and required distribution notices |
| Two JARs contain the same class | Duplicate versions or shaded/repackaged library | Remove duplicates, inspect classpath order and transitive dependencies |
| JAR has right name but unexpected contents | File renamed or wrong artifact retrieved | Inspect manifest, archive listing, module metadata, and checksum |
| Buildfile reports missing file even though JAR exists | Relative path resolved from unexpected project base directory | Use `${basedir}` or `location` property to construct explicit paths |

## 16. Manual Library Management Checklist

- [ ] Each JAR has a specific artifact name and version.
- [ ] Group/artifact/version and publisher have been identified.
- [ ] Official download source or trusted repository has been recorded.
- [ ] Binary SHA-256 has been verified and saved.
- [ ] License and notices required for distribution have been recorded.
- [ ] Transitive dependencies and compile/runtime/test scopes have been documented.
- [ ] `build.xml` declares classpaths explicitly using `Path`, `pathelement`, or controlled FileSets.
- [ ] No multiple versions of the same artifact exist on active classpaths.
- [ ] Instructions exist to recreate the `lib` directory on a fresh checkout.
- [ ] Every upgrade updates the binary, buildfile, and metadata in the same change.
- [ ] Compilation, tests, and application startup have been verified after dependency changes.

Manual library management in `lib` suits small projects or build environments where dependencies must be kept locally. To keep this approach reliable, pin versions, declare classpaths intentionally, record provenance and licenses, store checksums, manage transitive dependencies, and update all metadata alongside the corresponding binaries.