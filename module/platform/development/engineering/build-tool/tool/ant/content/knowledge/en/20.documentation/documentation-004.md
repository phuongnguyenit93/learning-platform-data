# Generating Version Information and Distribution Package Documentation

When packaging a Java application with Apache Ant, recipients need to know precisely which version they are using, what purpose the package serves, what environment it requires, and how to install or run it. This information should accompany the artifact so users and deployment systems can identify the package without opening the project's source code.

In Ant, version information can be generated in several places:

- The manifest inside the JAR, using attributes such as `Implementation-Version`, `Implementation-Title`, and `Main-Class`.
- Separate metadata files, such as `version.properties` or `VERSION.txt`, for deployment tools and operators to read.
- Release documentation such as `README`, `INSTALL`, `RELEASE-NOTES`, `LICENSE`, and `NOTICE` included in the distribution bundle.
- A ZIP or TAR archive containing the JAR, dependent libraries, sample configurations, and documentation.

An important principle is to source the version from a single location and reuse that value across the manifest, metadata files, and package names. If each place records its own version separately, the values can drift out of sync after a few releases.

## 1. Centralizing Version Information in One File

Release information can be stored in `version.properties` at the project root:

```properties
app.name=inventory-service
app.version=2.4.0
app.vendor=Example Engineering
app.description=Inventory management service
app.main.class=com.example.inventory.Main
```

Load this file using the `<property>` task:

```xml
<project name="inventory-service" default="dist">
    <property file="version.properties"/>

    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.stage.dir" location="${build.dir}/dist-stage"/>
    <property name="dist.dir" location="${build.dir}/distribution"/>
</project>
```

Once the file is loaded, Ant can substitute `${app.name}`, `${app.version}`, and other properties across tasks. Ant properties are immutable once set: if a property already has a value, a subsequent `<property>` declaration does not overwrite it. This allows whoever runs the build to pass values from the command line to choose the version or vendor for a single build, provided the property has not already been set.

Example:

```shell
ant -Dapp.version=2.4.1 dist
```

When run this way, `app.version` from the command line takes precedence because the property already exists before Ant reads `version.properties`. Decide explicitly whether the project permits overriding the release version from the command line; for release builds, you may want the version file to remain the single source of truth to prevent building mislabeled packages.

Distinguish between:

| Information | Example | Purpose |
|---|---|---|
| Application version | `2.4.0` | Identifies the product version |
| Build number | `build-1842` | Identifies a specific CI run |
| Revision/commit | `a1b2c3d` | Traces back to the source code that produced the artifact |
| Build time | `2026-11-12T10:00:00Z` | Aids investigation and operations |

The application version is normally stable within a release. Build number, revision, and build timestamp add traceability. Avoid using a timestamp as a substitute for the product version, since every rebuild would yield a different value even when the source code has not changed.

## 2. Creating a JAR Manifest with the `<manifest>` Task

The manifest is a metadata file inside the JAR at `META-INF/MANIFEST.MF`. The Java runtime and packaging tools can use the manifest to determine the startup class, classpath, and package version information.

The `<manifest>` task creates a standalone manifest file. Example:

```xml
<target name="write-manifest">
    <mkdir dir="${build.dir}/metadata"/>

    <manifest file="${build.dir}/metadata/MANIFEST.MF"
              mode="replace">
        <attribute name="Built-By" value="${user.name}"/>
        <attribute name="Implementation-Title" value="${app.name}"/>
        <attribute name="Implementation-Version" value="${app.version}"/>
        <attribute name="Implementation-Vendor" value="${app.vendor}"/>
        <attribute name="Specification-Title" value="${app.name}"/>
        <attribute name="Specification-Version" value="${app.version}"/>
        <attribute name="Specification-Vendor" value="${app.vendor}"/>
    </manifest>
</target>
```

The task has two primary modes:

- `mode="replace"` creates a new manifest with the declared contents; this is the default.
- `mode="update"` reads an existing manifest and updates or appends the specified attributes.

`file` is the path to the manifest to create or update. Each `<attribute>` represents a header in the main section. You can use `<section>` to attach dedicated metadata to a package or entry group:

```xml
<manifest file="${build.dir}/metadata/MANIFEST.MF" mode="replace">
    <attribute name="Built-By" value="${user.name}"/>

    <section name="com/example/inventory/">
        <attribute name="Specification-Title" value="Inventory API"/>
        <attribute name="Specification-Version" value="${app.version}"/>
        <attribute name="Implementation-Title" value="Inventory Service"/>
        <attribute name="Implementation-Version" value="${app.version}"/>
        <attribute name="Implementation-Vendor" value="${app.vendor}"/>
    </section>
</manifest>
```

Attributes in the main section apply globally; named sections allow providing more specific metadata for a package or entry. Manifest attribute names must follow valid header syntax. Ant handles line wrapping continuations according to JAR manifest rules; do not split long strings manually by inserting arbitrary newlines.

## 3. Embedding the Manifest into a JAR with `<jar>`

If you only need to generate a manifest to place directly into a JAR, you can nest `<manifest>` inside `<jar>`. This keeps packaging metadata with the same task:

```xml
<target name="jar" depends="compile">
    <mkdir dir="${build.dir}/libs"/>

    <jar destfile="${build.dir}/libs/${app.name}-${app.version}.jar"
         basedir="${classes.dir}">
        <manifest>
            <attribute name="Main-Class" value="${app.main.class}"/>
            <attribute name="Implementation-Title" value="${app.name}"/>
            <attribute name="Implementation-Version" value="${app.version}"/>
            <attribute name="Implementation-Vendor" value="${app.vendor}"/>
        </manifest>
    </jar>
</target>
```

`Main-Class` allows launching the JAR via:

```shell
java -jar inventory-service-2.4.0.jar
```

If the manifest is omitted, Ant still creates a minimal manifest for the JAR. A manifest nested inside `<jar>` is similar to the `<manifest>` task, except it does not declare `file` or `mode` because the manifest is written directly into the archive. If you use both an external manifest file via `<jar>`'s `manifest` attribute and a nested manifest, Ant merges them according to the task's rules.

### Passing Classpath for an Executable JAR

`Main-Class` only specifies the startup class; it does not automatically bundle or locate external libraries. If the application requires dependent JARs placed beside the main JAR in a `lib` directory, the manifest can declare `Class-Path` with paths relative to the JAR's location:

```xml
<path id="runtime.dependencies">
    <fileset dir="${dist.stage.dir}/lib">
        <include name="*.jar"/>
    </fileset>
</path>

<manifestclasspath property="jar.classpath"
                    jarfile="${dist.stage.dir}/${app.name}-${app.version}.jar">
    <classpath refid="runtime.dependencies"/>
</manifestclasspath>

<jar destfile="${dist.stage.dir}/${app.name}-${app.version}.jar"
     basedir="${classes.dir}">
    <manifest>
        <attribute name="Main-Class" value="${app.main.class}"/>
        <attribute name="Class-Path" value="${jar.classpath}"/>
        <attribute name="Implementation-Version" value="${app.version}"/>
    </manifest>
</jar>
```

The `<manifestclasspath>` task computes the relative classpath string based on the JAR location and the elements in the path. The actual directories and locations of dependencies upon deployment must match the layout used during calculation. If the classpath contains paths that do not exist in the distributed bundle, `java -jar` may launch the main class but fail when loading dependent classes.

Do not add `Class-Path` if the application is launched by a script or another launcher that already constructs the classpath itself. Choose a single, clear runtime classpath management approach.

## 4. Creating a Separate Version Metadata File

The manifest suits metadata tied to the JAR. A separate metadata file is useful when deployment scripts, inventory systems, or operators need to read the version without opening the archive.

You can generate a properties file using `<echo>`:

```xml
<target name="write-version-file">
    <mkdir dir="${build.dir}/metadata"/>

    <echo file="${build.dir}/metadata/version.properties"
          encoding="UTF-8">app.name=${app.name}
app.version=${app.version}
app.vendor=${app.vendor}
app.main.class=${app.main.class}
</echo>
</target>
```

A Java application or deployment script can read this file like any standard properties file. If you also need to store a commit or build number, declare those properties explicitly and write them into the same file.

Java example reading the metadata:

```java
Properties version = new Properties();
try (InputStream input = Files.newInputStream(
        Path.of("metadata", "version.properties"))) {
    version.load(input);
}

System.out.println("Application: " + version.getProperty("app.name"));
System.out.println("Version: " + version.getProperty("app.version"));
```

The path in the Java example is resolved relative to the working directory. If the metadata is placed inside the JAR, read it as a classpath resource rather than using `Files.newInputStream` with an external file path.

For a human-readable text file, you can create `VERSION.txt`:

```xml
<echo file="${dist.stage.dir}/VERSION.txt" encoding="UTF-8">${app.name}
Version: ${app.version}
Vendor: ${app.vendor}
</echo>
```

Do not maintain `version.properties`, `VERSION.txt`, and the manifest using separate handwritten numbers. Generate all of them from the same set of Ant properties.

## 5. Writing Documentation Describing the Distribution Package

A distribution package should explain its contents and usage on its own. Accompanying documentation typically includes:

| File | Expected Contents |
|---|---|
| `README.md` | Product name, short description, version, capabilities, environment requirements, installation and run instructions |
| `INSTALL.md` or `INSTALL.txt` | Installation steps, configuration, permissions, and post-install verification |
| `RELEASE-NOTES.md` | New features, bug fixes, breaking/user-impacting changes, and known issues |
| `LICENSE` | License terms applying to the distributed software |
| `NOTICE` | Copyright notices or required attributions for bundled dependencies, if any |
| `config/*.example` | Sample configurations free of passwords, tokens, or secrets |
| `VERSION.txt` | Exact version of the artifact in the package |

Documentation content must match the actual package. If the README instructs users to run `bin/start.sh` while the archive omits that script, the distribution package is incomplete. Likewise, do not tell users to install a dependency separately if it is already bundled in the package.

A minimal README can be structured as follows:

```markdown
# Inventory Service

Version: 2.4.0

## Overview
Inventory management service for internal applications.

## Requirements
- JDK 21 or compatible runtime
- Access to the configured database

## Distribution contents
- `inventory-service-2.4.0.jar`: application
- `lib/`: runtime libraries
- `config/application.properties.example`: sample configuration
- `VERSION.txt`: release metadata

## Configure
Copy the sample configuration and set environment-specific values.
Do not commit production credentials into the configuration file.

## Run
Use the deployment script or the documented Java command.

## Release notes
See `RELEASE-NOTES.md`.
```

In real projects, the README and release notes should be files maintained by the development team. Ant only needs to copy them into the right location inside the archive; do not overwrite carefully authored documentation automatically.

## 6. Organizing the Staging Directory and Creating a ZIP Package

Construct a staging directory whose layout matches the extracted package exactly. Then compress the entire staging directory into an archive. This lets you inspect the layout before release and avoids accidentally shipping internal build files.

Example desired layout:

```text
inventory-service-2.4.0/
├── inventory-service-2.4.0.jar
├── VERSION.txt
├── README.md
├── RELEASE-NOTES.md
├── LICENSE
├── NOTICE
├── config/
│   └── application.properties.example
└── lib/
    ├── database-driver.jar
    └── logging-api.jar
```

The buildfile can construct this structure as follows:

```xml
<target name="stage-distribution" depends="jar">
    <delete dir="${dist.stage.dir}"/>
    <mkdir dir="${dist.stage.dir}/config"/>
    <mkdir dir="${dist.stage.dir}/lib"/>

    <copy file="${build.dir}/libs/${app.name}-${app.version}.jar"
          todir="${dist.stage.dir}"/>

    <copy file="README.md" todir="${dist.stage.dir}"/>
    <copy file="RELEASE-NOTES.md" todir="${dist.stage.dir}"/>
    <copy file="LICENSE" todir="${dist.stage.dir}"/>
    <copy file="NOTICE" todir="${dist.stage.dir}"/>

    <copy file="config/application.properties.example"
          todir="${dist.stage.dir}/config"/>

    <copy todir="${dist.stage.dir}/lib">
        <fileset dir="lib">
            <include name="*.jar"/>
        </fileset>
    </copy>

    <echo file="${dist.stage.dir}/VERSION.txt" encoding="UTF-8">${app.name}
Version: ${app.version}
Vendor: ${app.vendor}
</echo>
</target>

<target name="dist" depends="stage-distribution">
    <mkdir dir="${dist.dir}"/>
    <zip destfile="${dist.dir}/${app.name}-${app.version}.zip"
         basedir="${dist.stage.dir}"
         duplicate="fail"/>
</target>
```

In the example, `<zip>` uses the staging directory as `basedir`, so entries inside the archive start directly with the files and subdirectories inside staging. If you want the archive to contain a single top-level directory `inventory-service-2.4.0/`, place the staging directory inside a parent directory and run `<zip>` on that parent directory, or use `zipfileset` with a suitable `prefix`.

`duplicate="fail"` stops the build if multiple filesets add the same entry path to the archive. This is helpful for catching duplicate packaged files. `<zip>` supports `fileset`, `include`, and `exclude` patterns; put only the files needed by end users into the release bundle.

## 7. Generating Checksums and Verifying the Release Artifact

After creating the archive, you can generate a checksum so recipients can verify the downloaded file has not been altered. Example using Ant's `<checksum>` task:

```xml
<target name="checksum" depends="dist">
    <checksum file="${dist.dir}/${app.name}-${app.version}.zip"
              algorithm="SHA-256"
              fileext=".sha256"/>
</target>
```

The task creates a checksum file next to the archive with the specified extension. Recipients must use the same algorithm to recompute the hash on the downloaded file and compare it with the published value. A checksum detects transfer corruption or content modification; it does not prove authenticity of the publisher if the checksum is downloaded from the same untrusted source. To verify origin authenticity, a digital signature or protected distribution channel is required.

Before publishing the package, you can verify the following items in the release checklist:

- The archive filename contains the exact product name and version.
- The JAR manifest contains `Main-Class` and version metadata as expected.
- `VERSION.txt` matches the manifest and archive filename.
- `README`, release notes, license, notice, and sample configurations are present.
- No configuration file contains passwords, tokens, or secret keys.
- Required runtime libraries are placed in the expected directory.
- The archive can be extracted and the application started following the instructions.
- The checksum was generated after the archive was finalized.

## 8. Common Pitfalls

1. **Manifest and JAR filename use two different versions.** Source both from the same `${app.version}` in a single properties file rather than hardcoding versions separately per task.
2. **Assuming `Main-Class` automatically bundles dependencies into the JAR.** This attribute only names the entry-point class. Package required libraries or configure `Class-Path`/a launcher appropriately.
3. **Creating a standalone manifest without attaching it to the JAR.** The `<manifest>` task only creates a file; specify the `manifest` attribute on `<jar>` or declare a nested manifest inside `<jar>`.
4. **Putting `file` or `mode` inside a nested manifest.** A manifest nested inside `<jar>` does not use those attributes; they belong to the standalone `<manifest>` task.
5. **Using `mode="update"` when a clean rebuild is intended.** Update preserves existing attributes instead of replacing them. Use `replace` when you want the manifest to reflect the exact metadata declared for this build.
6. **Manually wrapping lines in manifest values.** Ant handles line continuation per the JAR specification. Wrapped long strings do not indicate a broken manifest.
7. **Packaging the entire `build` directory or secret files.** Use a staging directory and explicit `fileset` includes to control release contents.
8. **Documentation mismatches the archive layout.** Cross-check run instructions and file listings against the actual staging directory before release.
9. **Generating the checksum before the archive stops changing.** Compute checksums after the final ZIP step; if the archive is repackaged, regenerate the checksum.
10. **Unintended version overrides.** Ant properties are immutable, and previously set values win over values loaded from files. Control command-line inputs on release builds.

## 9. Organizing Targets for a Release Pipeline

An easy-to-follow target chain can be divided by responsibility:

```text
load-version
     |
     v
  compile
     |
     v
    jar  --------> MANIFEST.MF
     |
     v
stage-distribution ----> README / RELEASE-NOTES / LICENSE / config
     |
     v
    dist --------------> product-version.zip
     |
     v
  checksum ------------> product-version.zip.sha256
```

`load-version` is typically performed as Ant reads the buildfile and loads `version.properties`. `compile` produces class files; `jar` packages code with its manifest; `stage-distribution` assembles artifacts and documentation; `dist` creates the archive; and `checksum` generates the final hash. Targets can be split finer depending on project scale, provided dependencies guarantee metadata and checksums are always produced after the artifacts they describe.

## References

- [Apache Ant Manual — Manifest Task](https://ant.apache.org/manual/Tasks/manifest.html): creating or updating manifests, attributes, and sections.
- [Apache Ant Manual — JAR Task](https://ant.apache.org/manual/Tasks/jar.html): creating JARs with an external or nested manifest.
- [Apache Ant Manual — Manifest Class-Path Task](https://ant.apache.org/manual/Tasks/manifestclasspath.html): computing a relative classpath for inclusion in a manifest.
- [Apache Ant Manual — ZIP Task](https://ant.apache.org/manual/Tasks/zip.html): building archives from `basedir` and `fileset`, controlling duplicates.
- [Apache Ant Manual — Checksum Task](https://ant.apache.org/manual/Tasks/checksum.html): generating checksums for release artifacts.
