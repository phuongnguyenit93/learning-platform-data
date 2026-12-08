# Packaging, Versioning, and Distributing an Antlib

Antlib allows a set of Apache Ant tasks, data types, and macros to be packaged into a library reusable across multiple projects. For the library to be used reliably, you need to organize the `antlib.xml` descriptor, compile the extension classes, build the JAR, manage versioning, record release metadata, and distribute the artifact through a channel accessible to other builds.

A well-released antlib answers key questions: which tasks the library provides, which version is in use, which Ant/JDK versions are required, which dependencies must be present at runtime, where the artifact can be downloaded from, and how to verify it has not been altered. This information allows consuming projects to pin versions, reproduce builds, and upgrade in a controlled manner.

## 1. Structure of a Releasable Antlib Project

A task library project can be organized as follows:

```text
acme-ant-tasks/
├── build.xml
├── README.md
├── CHANGELOG.md
├── LICENSE
├── NOTICE
├── ivy.xml
├── src/
│   ├── main/java/
│   │   └── com/example/ant/
│   │       ├── HelloTask.java
│   │       └── GreetingType.java
│   └── main/resources/
│       └── com/example/ant/
│           └── antlib.xml
├── build/
│   └── classes/
└── dist/
```

Each directory and file has a distinct responsibility:

- `src/main/java`: Java source implementing custom tasks and data types.
- `src/main/resources`: the descriptor and resources to include in the JAR.
- `antlib.xml`: maps XML names to task or data type classes.
- `build/classes`: compiled bytecode.
- `build/`: intermediate outputs that can be deleted and regenerated.
- `dist/`: release artifacts, such as JARs, ZIPs, metadata, and checksums.
- `README.md`, `CHANGELOG.md`, `LICENSE`, `NOTICE`: documentation, change history, and accompanying legal notices.
- `ivy.xml` or POM: describes coordinates and dependencies when publishing to repositories supporting the respective metadata.

This is an organizational convention, not a structure mandated by Ant. What matters is that the buildfile can regenerate the artifact from repository-managed sources and resources.

## 2. The `antlib.xml` Descriptor as the Library's Public Interface

Example descriptor for the `com.example.ant` library:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<antlib>
    <taskdef name="hello"
             classname="com.example.ant.HelloTask"/>

    <typedef name="greeting"
             classname="com.example.ant.GreetingType"/>

    <macrodef name="say-hello">
        <attribute name="who"/>
        <sequential>
            <echo message="Hello, @{who}!"/>
        </sequential>
    </macrodef>
</antlib>
```

This descriptor exposes three components callable from a buildfile:

| Local Name | Kind | Meaning |
|---|---|---|
| `hello` | Java task | Invokes the `HelloTask` class |
| `greeting` | Data type | Creates a `GreetingType` configuration object |
| `say-hello` | Macro task | Runs a predefined sequence of Ant tasks |

If the namespace URI is `antlib:com.example.ant`, the descriptor must be packaged at resource path `com/example/ant/antlib.xml`. Do not place the descriptor at the JAR root unless the URI and loading mechanism are designed accordingly.

Task names, attributes, nested elements, and default behaviors form the interface that other buildfiles depend on. Once released, renaming a task or removing an attribute in use can break consumer builds. Therefore, treat both the descriptor and the task's Java API as part of the compatibility contract.

## 3. Separating Task Library Dependencies from Application Dependencies

Custom tasks run inside Ant's JVM. They may require Ant API classes and dedicated supporting libraries. Those dependencies differ from the libraries used at runtime by the Java application being built with Ant.

For instance, `HelloTask` extends `org.apache.tools.ant.Task`. When compiling the library, the compiler needs `ant.jar` on the compile classpath:

```xml
<path id="ant.compile.classpath">
    <pathelement location="${ant.home}/lib/ant.jar"/>
</path>

<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false"
       encoding="UTF-8">
    <classpath refid="ant.compile.classpath"/>
</javac>
```

`ant.jar` supplies the Ant API and is normally already present in the Ant runtime when the task library is loaded. Do not bundle a copy of `ant.jar` inside the antlib JAR as a regular dependency; doing so can create classloader and API version conflicts. Document the minimum required Ant version in your documentation and metadata.

If a task uses a supporting library, such as a parser or HTTP client, that dependency must be available when Ant loads the task. You can distribute dependent JARs alongside the antlib JAR or declare them in repository metadata. When users load the library, all required dependencies must be on the task library's classpath.

## 4. Versioning an Antlib

An antlib library should have explicit release versions whose contents never change once published. Semantic Versioning (SemVer) is a common choice:

```text
MAJOR.MINOR.PATCH
```

| Component | When to Increment? | Example Changes |
|---|---|---|
| MAJOR | Breaking changes | Removing a task, renaming an attribute, changing XML data types, raising Ant/JDK requirements in a way that breaks older builds |
| MINOR | Backward-compatible feature additions | Adding a new task, adding an optional attribute with a safe default |
| PATCH | Backward-compatible bug fixes | Fixing path handling, error messages, or internal bugs without changing the usage contract |

Examples:

- `1.4.0`: adds the `copy-report` task without breaking existing tasks.
- `1.4.1`: fixes filename handling in `copy-report`.
- `2.0.0`: makes a legacy task attribute required or removes a previously published API.

For prereleases, use suffixes such as `2.0.0-alpha.1`, `2.0.0-beta.2`, or `2.0.0-rc.1`. Do not publish experimental builds under stable version names because consumers cannot easily tell maturity levels apart.

SemVer is a policy that the development team commits to follow; Ant does not automatically verify whether code changes match the version bump. Document the policy in `README` or contributing guidelines and apply it consistently.

## 5. Which Changes Affect Compatibility?

For an antlib, compatibility does not stop at Java method signatures. Buildfiles call tasks via XML, so the following changes can break consumer builds:

- Changing the namespace URI or a task's local name.
- Removing or renaming an XML attribute.
- Changing an attribute from optional to required.
- Altering an attribute's meaning or default value.
- Changing a nested element's type or how a task receives a data type.
- Changing execution order or task side effects.
- Raising the minimum Ant/JDK version without notice.
- Switching a dependency to a version with incompatible behavior or APIs.
- Moving the descriptor resource path or changing how the library is loaded.

For example, an existing buildfile:

```xml
<acme:hello message="Build started"/>
```

If a new version renames the `message` attribute to `text` and drops support for the old name, consuming buildfiles will fail. If an API change is needed, keep the old attribute during a transition period, mark it deprecated, update documentation, and remove it only in a major release.

## 6. Centralizing the Version in `build.xml`

Avoid repeating version numbers across multiple tasks. Declare a property and reuse it for the JAR filename, manifest, staging directory, and archives:

```xml
<project name="acme-ant-tasks" default="package" basedir=".">

    <property name="library.name" value="acme-ant-tasks"/>
    <property name="library.version" value="1.4.0"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="dist.dir" location="dist"/>
    <property name="jar.file"
              location="${dist.dir}/${library.name}-${library.version}.jar"/>

</project>
```

The resulting artifact name will be:

```text
dist/acme-ant-tasks-1.4.0.jar
```

When releasing a new version, update a single `library.version` value. You can put the version in a properties file or pass it from CI via `-Dlibrary.version=...`; if using a default property in the buildfile, command-line properties are set by Ant first and will not be overwritten by a normal `<property>` task.

Do not use `latest.jar` as an official release artifact filename. Versioned filenames allow consumers to pin exact binaries and enable keeping multiple releases in a repository without overwriting each other.

## 7. Recording Version Metadata in the Manifest

In addition to the JAR filename, release information can be recorded in `META-INF/MANIFEST.MF`:

```xml
<jar destfile="${jar.file}" basedir="${classes.dir}">
    <manifest>
        <attribute name="Implementation-Title" value="Acme Ant Tasks"/>
        <attribute name="Implementation-Version" value="${library.version}"/>
        <attribute name="Implementation-Vendor" value="Example Engineering"/>
        <attribute name="Specification-Title" value="Acme Ant Task API"/>
        <attribute name="Specification-Version" value="1"/>
    </manifest>
</jar>
```

Manifest attributes help tools and administrators identify the JAR. You can read the manifest from Java or extract `META-INF/MANIFEST.MF` to inspect it.

Do not confuse `Implementation-Version` with the API specification version. If the API is governed independently from implementation releases, increment `Specification-Version` under its own policy. Manifest metadata aids identification; the authoritative source for release versions should still be artifact coordinates and the changelog.

## 8. Building an Antlib JAR with Descriptor and Resources

Suppose sources are compiled into `build/classes` and the descriptor is in `src/main/resources/com/example/ant/antlib.xml`. The `<jar>` task can package both:

```xml
<target name="jar" depends="compile">
    <mkdir dir="${dist.dir}"/>

    <jar destfile="${jar.file}" basedir="${classes.dir}">
        <fileset dir="src/main/resources"/>
        <manifest>
            <attribute name="Implementation-Title" value="Acme Ant Tasks"/>
            <attribute name="Implementation-Version" value="${library.version}"/>
            <attribute name="Implementation-Vendor" value="Example Engineering"/>
        </manifest>
    </jar>
</target>
```

The resulting JAR must contain at least:

```text
com/example/ant/antlib.xml
com/example/ant/HelloTask.class
com/example/ant/GreetingType.class
META-INF/MANIFEST.MF
```

If the descriptor is not copied into the archive, the `antlib:com.example.ant` namespace will not find the resource. If classes declared in the descriptor are not packaged, Ant may read the descriptor yet fail when instantiating tasks.

Verify JAR contents with:

```sh
jar tf dist/acme-ant-tasks-1.4.0.jar
```

## 9. Complete Buildfile to Compile and Package

The following example illustrates a minimal buildfile for an antlib library. It compiles Java sources, copies resources, builds a versioned JAR, and packages release documentation:

```xml
<project name="acme-ant-tasks" default="distribution" basedir=".">

    <property name="library.name" value="acme-ant-tasks"/>
    <property name="library.version" value="1.4.0"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="dist.dir" location="dist"/>
    <property name="stage.dir" location="build/distribution"/>
    <property name="jar.file"
              location="${dist.dir}/${library.name}-${library.version}.jar"/>

    <path id="ant.compile.classpath">
        <pathelement location="${ant.home}/lib/ant.jar"/>
    </path>

    <target name="clean">
        <delete dir="build"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="src/main/java"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="ant.compile.classpath"/>
        </javac>
    </target>

    <target name="jar" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${jar.file}" basedir="${classes.dir}">
            <fileset dir="src/main/resources"/>
            <manifest>
                <attribute name="Implementation-Title" value="Acme Ant Tasks"/>
                <attribute name="Implementation-Version" value="${library.version}"/>
                <attribute name="Implementation-Vendor" value="Example Engineering"/>
            </manifest>
        </jar>
    </target>

    <target name="distribution" depends="jar">
        <mkdir dir="${stage.dir}"/>
        <copy file="${jar.file}" todir="${stage.dir}"/>
        <copy file="README.md" todir="${stage.dir}"/>
        <copy file="CHANGELOG.md" todir="${stage.dir}"/>
        <copy file="LICENSE" todir="${stage.dir}"/>
        <copy file="NOTICE" todir="${stage.dir}"/>

        <zip destfile="${dist.dir}/${library.name}-${library.version}-distribution.zip"
             basedir="${stage.dir}"/>
    </target>

</project>
```

In this example, `ant.jar` is only on the compile classpath. It is not bundled inside the antlib JAR. If the custom task has other runtime dependencies, they must be added to the classpath when the antlib is loaded and documented in metadata or the distribution bundle.

## 10. Distinguishing the Library JAR from the Distribution Bundle

The JAR is the primary artifact containing classes and resources for Ant to load. A distribution bundle can include the JAR alongside documentation and metadata.

```text
acme-ant-tasks-1.4.0-distribution.zip
├── acme-ant-tasks-1.4.0.jar
├── README.md
├── CHANGELOG.md
├── LICENSE
├── NOTICE
├── dependencies.md
└── checksums/
    └── SHA256SUMS
```

It is not necessary to put all documentation inside the JAR. Consumers typically need the JAR and dependencies to run; administrators or distributors need the README, changelog, license, notice, and checksums to verify provenance and terms of use.

If distributing dependencies separately, you can use a layout like:

```text
acme-ant-tasks-1.4.0/
├── lib/
│   ├── acme-ant-tasks-1.4.0.jar
│   └── acme-ant-support-2.3.1.jar
├── README.md
├── CHANGELOG.md
├── LICENSE
└── NOTICE
```

Documentation must explain clearly how to add the JARs to Ant's classpath. Do not assume that placing JARs inside a project's `lib` directory causes Ant to load them automatically.

## 11. Dependency Metadata via Maven POM or Ivy Descriptor

If the artifact is distributed through a Maven repository, Maven coordinate metadata such as `groupId`, `artifactId`, `version`, and dependencies is required. Minimal POM example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.build</groupId>
    <artifactId>acme-ant-tasks</artifactId>
    <version>1.4.0</version>
    <packaging>jar</packaging>
    <name>Acme Ant Tasks</name>
    <description>Reusable Ant tasks and datatypes.</description>
    <url>https://example.com/acme-ant-tasks</url>
    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        </license>
    </licenses>
    <dependencies>
        <dependency>
            <groupId>org.apache.ant</groupId>
            <artifactId>ant</artifactId>
            <version>1.10.15</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>
</project>
```

This is sample metadata; replace the Ant version, URL, license, and dependencies with actual values. The `provided` scope indicates that the Ant runtime supplies the Ant API when running the task. If the task library needs other external dependencies, declare them with an appropriate scope so consumers can fetch all required dependencies.

For systems using Apache Ivy, you can provide an `ivy.xml` descriptor:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ivy-module version="2.0">
    <info organisation="com.example.build"
          module="acme-ant-tasks"
          revision="1.4.0"
          status="release"/>

    <configurations>
        <conf name="default"/>
        <conf name="compile"/>
        <conf name="runtime" extends="compile"/>
    </configurations>

    <dependencies>
        <dependency org="org.apache.ant"
                    name="ant"
                    rev="1.10.15"
                    conf="compile->default;runtime->default"/>
    </dependencies>
</ivy-module>
```

Metadata must match the version of the released JAR. If the JAR is named `acme-ant-tasks-1.4.0.jar` while the POM or Ivy descriptor declares `1.3.0`, consumers may fetch the wrong version or fail to verify artifact coordinates.

## 12. Distributing Through a Repository

An antlib can be stored in an internal repository or a Maven/Ivy repository so other projects can resolve it by coordinates.

Example coordinates:

```text
groupId:    com.example.build
artifactId: acme-ant-tasks
version:    1.4.0
packaging:  jar
```

In a Maven repository layout, artifacts are typically stored in a structure like:

```text
com/example/build/acme-ant-tasks/1.4.0/
├── acme-ant-tasks-1.4.0.jar
├── acme-ant-tasks-1.4.0.pom
└── repository metadata/checksum files
```

Release builds can use the organization's repository manager, the Maven deploy plugin, or Ivy's publish task. Ant core does not provide a single built-in mechanism to publish to every repository type; select the tool suitable for the target repository and its authentication.

With Ivy, the `ivy:publish` task can publish artifacts and descriptors to a resolver that supports publishing. Conceptual example:

```xml
<project name="publish-antlib"
         default="publish"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <target name="publish">
        <ivy:settings file="ivysettings.xml"/>
        <ivy:publish resolver="company-releases"
                     pubrevision="1.4.0"
                     status="release"
                     overwrite="false">
            <artifacts pattern="dist/[artifact]-[revision].[ext]"/>
        </ivy:publish>
    </target>

</project>
```

This is a structural example; the `company-releases` resolver must be declared in `ivysettings.xml`, and the artifact/descriptor must be placed where `ivy:publish` expects them. Consult the documentation for your Ivy version regarding `publishpattern`, `artifactspattern`, descriptors, and resolver configuration. Never publish a release with `overwrite="true"` if repository policy requires immutable artifacts.

## 13. Immutability Rule for Release Artifacts

A release version should represent one exact binary payload. After publishing `1.4.0`, never replace the JAR at those same coordinates with a different binary while keeping version `1.4.0`.

If a bug is discovered in an already-released artifact:

1. Fix the source code.
2. Increment the version, for example from `1.4.0` to `1.4.1`.
3. Rebuild the JAR and metadata.
4. Generate new checksums.
5. Publish the new version.

Do not modify the contents of a release that users have already downloaded. Keeping artifacts immutable ensures caches, checksums, repository proxies, and reproducible builds operate reliably.

For snapshots or experimental builds, use a dedicated snapshot repository or pre-release version suffixes. Do not mix snapshots with stable releases in the same publish workflow when the repository enforces different policies.

## 14. Changelog and Deprecation Policy

`CHANGELOG.md` should describe changes per version, focusing on what consumers need to know:

```markdown
# Changelog

## 1.4.1
- Fixed path handling in the copy-report task.
- Improved diagnostics when an input file is missing.

## 1.4.0
- Added the copy-report task.
- Added the greeting datatype.

## 1.3.0
- Added optional encoding configuration to the hello task.
```

When preparing to remove a task or attribute, follow a deprecation period:

- Keep the old API for one or more minor releases if feasible.
- Document the replacement API clearly.
- Emit a deprecation warning in the log when users still invoke the old API.
- Update README and examples.
- Remove the old API only in a major release according to published policy.

An antlib task may be used across many repositories and build pipelines. Giving early deprecation notice gives consuming projects time to update without sudden build breakages.

## 15. Verifying Artifacts Before Release

Before uploading a JAR to a repository, verify that the archive contains the expected descriptor, classes, and metadata. You can use:

```sh
jar tf dist/acme-ant-tasks-1.4.0.jar
```

Inspect the manifest:

```sh
jar xf dist/acme-ant-tasks-1.4.0.jar META-INF/MANIFEST.MF
```

Compute a SHA-256 checksum:

```sh
sha256sum dist/acme-ant-tasks-1.4.0.jar
```

On Windows PowerShell:

```powershell
Get-FileHash .\dist\acme-ant-tasks-1.4.0.jar -Algorithm SHA256
```

Checksums should be stored alongside the artifact or release metadata and computed from the final packaged binary. If the JAR changes after checksum generation, regenerate the checksum.

A checksum detects content mismatches against a reference value. If you need to verify release provenance, sign the artifact or checksums with a digital signature and publish the public key/fingerprint through a trusted channel. Digital signatures and checksums serve two related but distinct purposes: checksums compare content; signatures verify that the content was signed by the corresponding key.

## 16. Testing the Antlib from a Consumer Perspective

A JAR may contain all the right files and still fail to work if the descriptor is wrong, the classpath lacks dependencies, or tasks are incompatible with the Ant version. Therefore, before releasing, create a minimal consumer project in a test directory:

```xml
<project name="antlib-consumer-test"
         default="run"
         xmlns:acme="antlib:com.example.ant">

    <path id="acme.classpath">
        <pathelement location="dist/acme-ant-tasks-1.4.0.jar"/>
        <fileset dir="dist/lib" includes="*.jar"/>
    </path>

    <taskdef uri="antlib:com.example.ant"
             resource="com/example/ant/antlib.xml"
             classpathref="acme.classpath"/>

    <target name="run">
        <acme:hello message="Antlib consumer test"/>
    </target>

</project>
```

Run:

```sh
ant -f consumer-build.xml run
```

Test across the Ant and JDK versions the library claims to support. If supporting multiple major Ant versions, run a test matrix against each version. Do not test only inside the library's own source project because the development classpath may contain classes or dependencies absent from the release package.

## 17. Guiding Users to Load the Antlib

The library's README should include concise, accurate, copy-pasteable instructions:

### Option A: Loading via `-lib`

```sh
ant -lib lib/acme-ant-tasks-1.4.0.jar run
```

In the buildfile:

```xml
<project name="consumer" xmlns:acme="antlib:com.example.ant">
    <target name="run">
        <acme:hello message="Hello"/>
    </target>
</project>
```

If the task library has external dependencies, those JARs must also be added to Ant's classpath appropriately. You can supply multiple locations via `-lib` according to OS path rules, or configure an explicit classpath in the buildfile.

### Option B: Explicit Loading via `<taskdef>`

```xml
<project name="consumer"
         xmlns:acme="antlib:com.example.ant">

    <path id="acme.classpath">
        <pathelement location="tools/acme-ant-tasks-1.4.0.jar"/>
        <fileset dir="tools/acme-dependencies" includes="*.jar"/>
    </path>

    <taskdef uri="antlib:com.example.ant"
             resource="com/example/ant/antlib.xml"
             classpathref="acme.classpath"/>

    <target name="run">
        <acme:hello message="Hello"/>
    </target>

</project>
```

Explicit loading lets the buildfile declare the task library's dependencies directly inside the project. `-lib` can be convenient when the library is installed at the build-environment level or when automatic antlib descriptor discovery is desired.

## 18. Repository Organization and Artifact Naming

For an internal repository, use stable coordinates and a versioned layout:

```text
com/example/build/acme-ant-tasks/1.4.0/
├── acme-ant-tasks-1.4.0.jar
├── acme-ant-tasks-1.4.0.pom
├── acme-ant-tasks-1.4.0.jar.sha256
└── repository metadata
```

Useful principles:

- Use a group/organization reflecting the development team's namespace.
- Keep the artifact ID stable; do not rename it merely because a new task was added.
- Pin the version in consumer builds.
- Never overwrite release artifacts.
- Use separate repositories or policies for snapshots and releases if required by your organization.
- Declare complete dependencies and licenses in metadata.
- Distribute checksums and signatures with artifacts when required by policy.

## 19. Example Consuming a Specific Version in Another Build

A consumer project can pin the antlib version in a property:

```xml
<project name="inventory-app"
         default="build"
         xmlns:acme="antlib:com.example.ant">

    <property name="acme.ant.version" value="1.4.0"/>

    <path id="acme.ant.classpath">
        <pathelement location="tools/acme-ant-tasks-${acme.ant.version}.jar"/>
        <fileset dir="tools/acme-ant-dependencies" includes="*.jar"/>
    </path>

    <taskdef uri="antlib:com.example.ant"
             resource="com/example/ant/antlib.xml"
             classpathref="acme.ant.classpath"/>

    <target name="build">
        <acme:hello message="Build inventory application"/>
    </target>

</project>
```

To upgrade to `1.5.0`, the consumer updates a single property and reviews the changelog, dependencies, and Ant/JDK compatibility before merging. Never use a `latest` name to silently swap the task library between builds.

## 20. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Released JAR does not recognize namespace | Descriptor missing from archive or at wrong resource path | Check `jar tf` and place `antlib.xml` according to `antlib:<package>` |
| Task registers but cannot instantiate | Task class missing or dependency absent from Ant classpath | Check `classname` in the descriptor and the entire task classpath |
| Users must add JARs manually despite installing library | README lacks loading instructions or mixes up app classpath with Ant classpath | Provide `-lib` and `<taskdef classpathref>` instructions |
| Two projects using the same version get different binaries | Repository allows overwriting release artifacts | Enable immutable release policy and release a new version when contents change |
| Consumer breaks after minor version upgrade | Actual change broke compatibility, not reflected in version policy | Audit XML and Java APIs; bump major version for breaking changes |
| Consumer cannot resolve task dependencies | POM/Ivy metadata missing dependencies or wrong scope | Declare all runtime dependencies of the task library |
| Build depends on Ant version on developer machine | Ant API or task behavior not pinned/documented | Document minimum/maximum supported Ant versions and run a version matrix |
| JAR works locally but fails in CI | Dev classpath contains dependencies not in release bundle | Test with a clean consumer project using only the released artifacts |
| Checksum mismatch after publish | Checksum generated before JAR finalized or binary modified | Compute checksum from final artifact and recheck file returned by repository |
| Changelog does not reflect changes | Release lacks a release-notes update step | Update changelog in the release commit and review before publishing |

## 21. Antlib Release Checklist

- [ ] Descriptor `antlib.xml` is at the right resource path and declares all tasks/data types to publish.
- [ ] The JAR contains all required classes, descriptor, and resources.
- [ ] Version is centralized and appears in artifact filenames, manifest, and metadata.
- [ ] Versioning policy accurately reflects compatible or breaking changes.
- [ ] Task library dependencies are separated from application dependencies.
- [ ] `ant.jar` is treated as a compile/runtime environment API, not bundled into the antlib JAR.
- [ ] README explains how to load the namespace, classpath, and dependencies.
- [ ] Changelog clearly records features, bug fixes, and breaking changes.
- [ ] License, NOTICE, and repository metadata are updated.
- [ ] JAR contents and manifest have been inspected.
- [ ] Checksum is generated from the final binary; digital signature is included if required by policy.
- [ ] Consumer test runs using the released artifact on a clean classpath.
- [ ] Supported Ant/JDK versions are documented and verified.
- [ ] Release artifacts are immutable; post-release bugs are fixed in a new version.

## 22. Conclusion

Packaging an antlib turns custom tasks, data types, and macros into a JAR with a properly located descriptor, clear dependencies, and a stable namespace interface. Managing versions under a compatibility policy, recording metadata in the manifest and repository, maintaining a changelog, verifying checksums, and testing the artifact from a clean consumer project ensure the library can be distributed and upgraded safely across multiple Ant builds.
