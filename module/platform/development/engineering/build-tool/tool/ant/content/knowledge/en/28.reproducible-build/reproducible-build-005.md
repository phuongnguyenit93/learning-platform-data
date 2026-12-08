# Controlling Auto-Generated Version Metadata and Absolute Paths in Apache Ant

Within the **Build Tool Ant** topic, this lesson addresses a common reason why **reproducible builds** fail: the same source code and configuration produce a different JAR/ZIP on every Apache Ant run because version metadata is generated from runtime state or because absolute paths on the build machine are written into the output.

The goal is not merely that the program runs the same way. Given the same pinned inputs and controlled environment, two independent builds must be able to produce the **exact same byte sequence**, and therefore the same SHA-256. To achieve this, you must separate data describing the **source code version** from data describing the **CI run**, while also knowing which paths are only used by Ant to access files and which paths are actually written into the artifact.

## 1. Two Groups of Divergence Sources

| Source of Variation | Example | Why Does It Affect Reproducibility? | Remediation |
| --- | --- | --- | --- |
| Current time | `<tstamp/>`, `new Date()` in a code generator | Two builds differ by minutes/seconds | Pick a fixed timestamp from the commit/release |
| Run counter | `<buildnumber/>`, CI run number | Value increments even when source is unchanged | Separate from metadata inside the artifact |
| User/host info | `user.name`, hostname, `user.home` | Differs between local and CI | Do not embed into JAR/resources |
| Checkout path | `${basedir}`, `${ant.file}` | Checked out into two different directories | Use relative logical names inside the artifact |
| Packaged files | Timestamps, entry order, file permissions | ZIP/JAR stores metadata beyond file contents | Normalize timestamps, stabilize inputs and toolchain |
| Code gen/compiler tools | Annotation processor, compiler, dependencies | May write dates, paths, or alter bytecode | Pin tools and generation configuration |

For example, the same commit is built at `C:\Users\Lan\projects\demo` and `/home/runner/work/demo`. If the manifest contains `Build-Directory: ...`, the two JARs will differ in bytes even when `Demo.class` is identical. Another case: the manifests differ only in `Build-Time` due to execution time, or file contents match while ZIP entry timestamps differ.

**Important distinction:** Ant using absolute paths to *locate* files during execution is completely normal. The problem occurs when those values are *written into* resources, auto-generated sources, manifests, or packaging metadata.

## 2. Designing a Source of Truth for Version Metadata

A project might need three release metadata fields:

```properties
app.version=1.4.2
source.revision=8c0e5a4f7b0123456789abcdef0123456789abcd
build.instant=2025-01-01T00:00:00Z
```

Meaning of each field:

- **`app.version`:** product version locked in a release config file or a disciplined tag; does not depend on wall-clock time or build counts.
- **`source.revision`:** input commit/snapshot; must match the code actually compiled. The SHA in the example is illustrative data only.
- **`build.instant`:** a *fixed timestamp of the source or release*, expressed in ISO-8601 UTC; not the current agent's clock.

You can commit `release.properties` or have the pipeline pass values via `ant -Dapp.version=... -Dsource.revision=... -Dbuild.instant=... release`. The condition is that each value must have **one clear authoritative source**. Avoid generating a Java class from one file while generating the manifest from a different environment variable.

Ant properties are generally **immutable after first assignment**. Command-line `-D...` properties can take precedence over values loaded by `<property file="..."/>`. Therefore, load order and override rules must be part of the release contract.

### Why Is `<buildnumber/>` Prone to Breaking Reproducibility?

```xml
<!-- Unsuitable when run count determines artifact bytes -->
<buildnumber file="build.number"/>
<jar destfile="dist/demo.jar">
    <manifest>
        <attribute name="Implementation-Version"
                   value="1.4.2-${build.number}"/>
    </manifest>
</jar>
```

The `buildnumber` task reads a counter, increments it, and writes it back to the file. Re-running the same commit can yield version `1.4.2-37`, then `1.4.2-38`. If you need to know which CI run produced an artifact, store `CI_RUN_ID` in logs, workflow outputs, or provenance/attestations linked to the artifact's digest. Product identity and run identity are two separate pieces of information.

Similarly, values like `git describe --dirty` can vary with working tree state; shallow clones might lack necessary tags. If using Git as the version source, strictly define the commit, tag, clean state, and handling for missing data.

## 3. Controlling Timestamps at Two Layers

### 3.1. Timestamps Appearing in Content

Standard `<tstamp/>` assigns `DSTAMP`, `TSTAMP`, and `TODAY` from the current time. Putting these properties directly into `MANIFEST.MF` or `build-info.properties` causes contents to change with build time:

```xml
<!-- Time changes on every run -->
<tstamp/>
<echo message="Build at ${DSTAMP}-${TSTAMP}"/>
```

To format a fixed timestamp, Ant 1.10.2+ supports `ant.tstamp.now.iso`:

```xml
<property name="ant.tstamp.now.iso"
          value="2025-01-01T00:00:00Z"/>
<tstamp>
    <format property="build.time.utc"
            pattern="yyyy-MM-dd'T'HH:mm:ss'Z'"
            timezone="UTC"
            locale="en,US"/>
</tstamp>
```

When the input value is fixed, `build.time.utc` is also fixed. Explicitly specifying timezone and locale ensures formatting does not depend on the build machine's language/timezone settings.

Ant provides related mechanisms:

- Since **1.10.2**, `ant.tstamp.now` accepts Unix epoch **in seconds**, while `ant.tstamp.now.iso` accepts an ISO-8601 string.
- Since **1.10.8**, `<tstamp>` recognizes `SOURCE_DATE_EPOCH` from the environment when set.
- Since **1.10.18**, when using `SOURCE_DATE_EPOCH`, `tstamp`'s default timezone is UTC; it can and should still be specified explicitly when output formatting must remain stable.

Choose a single mechanism as the time source; do not set conflicting values between properties and the environment. If a timestamp field is unnecessary in product metadata, the simplest choice is **not to emit that field**.

### 3.2. Entry Timestamps Inside JAR/ZIP Archives

Even when `MANIFEST.MF` is byte-identical, the JAR can still differ because ZIP stores timestamps for entries such as `Demo.class`, `META-INF/MANIFEST.MF`, and resources. Since Ant **1.10.2**, the `jar` and `zip` tasks provide the `modificationtime` attribute to set a uniform timestamp:

```xml
<jar destfile="dist/demo.jar"
     basedir="build/classes"
     modificationtime="2025-01-01T00:00:00Z"
     update="false"
     duplicate="fail"/>
```

`modificationtime` only controls timestamps stored in the archive; it does not rewrite date/time strings already embedded inside resources or Java classes. You must handle **both file contents and ZIP metadata**.

A unit pitfall: `SOURCE_DATE_EPOCH` and `ant.tstamp.now` use **seconds**, whereas `modificationtime`, when passed as a **number**, is interpreted as **milliseconds**. Do not feed a raw epoch-seconds number into both places assuming they represent the same instant. Using a shared ISO-8601 string with a timezone avoids this.

ZIP has a traditional timestamp resolution of roughly **2 seconds**. Ant's `roundup` attribute controls rounding behavior; choosing a consistent even-second timestamp simplifies verification. Entry ordering, file permissions, and compression settings remain additional factors to control.

## 4. Absolute Paths in Apache Ant

These two declarations have different meanings:

```xml
<!-- Ant converts this to an absolute path relative to basedir -->
<property name="root.abs" location="."/>

<!-- Keeps the relative string verbatim, carrying logical meaning -->
<property name="source.logical" value="src/main/java"/>
```

According to the `property` task documentation, `location` converts a path to absolute form by default; `value` preserves the literal string provided. Built-in properties `basedir` and `ant.file` also normally hold absolute paths.

**Example embedding machine information into the manifest:**

```xml
<jar destfile="dist/demo.jar" basedir="build/classes">
    <manifest>
        <attribute name="Build-Directory" value="${basedir}"/>
        <attribute name="Built-By" value="${user.name}"/>
    </manifest>
</jar>
```

**Example using more stable source metadata:**

```xml
<jar destfile="dist/demo.jar" basedir="build/classes">
    <manifest>
        <attribute name="Implementation-Version"
                   value="${app.version}"/>
        <attribute name="SCM-Revision"
                   value="${source.revision}"/>
        <attribute name="Source-Layout"
                   value="src/main/java"/>
    </manifest>
</jar>
```

`Source-Layout` is a logical name inside the repository, not a checkout directory on a host. If the application does not need it, omit that attribute altogether.

Rules for working with paths:

1. **Allow tasks to use physical paths:** `srcdir`, `destdir`, `file`, and `todir` can be resolved by Ant from `basedir` without tainting the artifact.
2. **Names inside the artifact must be host-independent:** use classpath/resource names such as `META-INF/build-info.properties` or `config/app.yml`, using `/` when defining logical names.
3. **Set specific file-set roots:** `<fileset dir="src">` and `<zipfileset dir="...">` preserve entry paths relative to the selected root. Avoid packaging the entire checkout, caches, `.git`, and stale outputs.
4. **Inspect file-generation steps too:** annotation processors, templates, `echo`, filtered `copy`, and report generators can write `user.home`, `java.io.tmpdir`, or `ant.file`.
5. **Do not misdiagnose external symptoms:** logs printing absolute paths do not make a JAR's bytes differ if those strings are never written into the product.

Ant also supports `<property location="..." relative="true" basedir="..."/>` to obtain relative paths. For outputs consumed across Windows/Linux, you must still decide how to normalize separators; known logical names are usually simpler and more reliable.

## 5. Complete Example: Generating Version Metadata from Stable Inputs

The following example uses **Ant 1.10.2+** and JDK 17+ (the same JDK build across both compared environments). Structure:

```text
repro-demo/
├── build.xml
├── release.properties
├── metadata/
│   └── build-info.properties.in
└── src/
    └── com/example/Demo.java

# build/ and dist/ are outputs generated when running Ant.
```

**File `release.properties`** — release values:

```properties
app.version=1.4.2
source.revision=8c0e5a4f7b0123456789abcdef0123456789abcd
build.instant=2025-01-01T00:00:00Z
```

In practice, `source.revision` must be the real SHA of the source being built; the example here shows sample data only.

**File `metadata/build-info.properties.in`** — text template:

```properties
version=@VERSION@
revision=@REVISION@
buildTime=@BUILD_TIME@
```

**File `src/com/example/Demo.java`** — minimal class:

```java
package com.example;

public final class Demo {
    private Demo() {}

    public static void main(String[] args) {
        System.out.println("Reproducible Ant example");
    }
}
```

**File `build.xml`** — shares the same inputs across resources, manifest, and ZIP timestamps:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="repro-demo" default="release" basedir=".">

    <property name="src.dir" value="src"/>
    <property name="build.dir" value="build"/>
    <property name="classes.dir" value="${build.dir}/classes"/>
    <property name="dist.dir" value="dist"/>

    <!-- -D... can supply release metadata ahead of the file. -->
    <property file="release.properties"/>

    <target name="validate">
        <fail unless="app.version"
              message="Missing app.version"/>
        <fail unless="source.revision"
              message="Missing source.revision"/>
        <fail unless="build.instant"
              message="Missing build.instant"/>

        <!-- fail unless only checks property existence;
             check separately for empty strings. -->
        <condition property="metadata.is.empty">
            <or>
                <equals arg1="${app.version}" arg2="" trim="true"/>
                <equals arg1="${source.revision}" arg2="" trim="true"/>
                <equals arg1="${build.instant}" arg2="" trim="true"/>
            </or>
        </condition>
        <fail if="metadata.is.empty"
              message="Release metadata must not be blank"/>
    </target>

    <target name="clean">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="prepare" depends="validate">
        <mkdir dir="${classes.dir}/META-INF"/>
        <mkdir dir="${dist.dir}"/>

        <property name="ant.tstamp.now.iso"
                  value="${build.instant}"/>
        <tstamp>
            <format property="build.time.utc"
                    pattern="yyyy-MM-dd'T'HH:mm:ss'Z'"
                    timezone="UTC"
                    locale="en,US"/>
        </tstamp>
    </target>

    <target name="generate-info" depends="prepare">
        <!-- Filter only text files; pin encoding. -->
        <copy file="metadata/build-info.properties.in"
              tofile="${classes.dir}/META-INF/build-info.properties"
              overwrite="true"
              encoding="UTF-8"
              outputencoding="UTF-8">
            <filterset begintoken="@" endtoken="@">
                <filter token="VERSION" value="${app.version}"/>
                <filter token="REVISION" value="${source.revision}"/>
                <filter token="BUILD_TIME" value="${build.time.utc}"/>
            </filterset>
        </copy>
    </target>

    <target name="compile" depends="generate-info">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               release="17"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile">
        <jar destfile="${dist.dir}/demo.jar"
             basedir="${classes.dir}"
             update="false"
             duplicate="fail"
             modificationtime="${build.instant}">
            <manifest>
                <attribute name="Implementation-Title"
                           value="repro-demo"/>
                <attribute name="Implementation-Version"
                           value="${app.version}"/>
                <attribute name="SCM-Revision"
                           value="${source.revision}"/>
                <attribute name="Build-Time"
                           value="${build.time.utc}"/>
            </manifest>
        </jar>
    </target>

    <!-- Ensure classes/resources from a previous build are not mixed in. -->
    <target name="release" depends="clean,package"/>
</project>
```

Run from the project directory:

```bash
ant -version
java -version
ant release
```

The main output is `dist/demo.jar`. Inside it are `META-INF/MANIFEST.MF`, `META-INF/build-info.properties`, and `com/example/Demo.class`.

| Field / Metadata | Source | Why Is It Stable? |
| --- | --- | --- |
| `Implementation-Version` | `app.version` | Derived from the pinned release |
| `SCM-Revision` | `source.revision` | A single fixed revision |
| `Build-Time` | `build.instant` via fixed `tstamp` | Does not read the current clock |
| Entry timestamps | `modificationtime="${build.instant}"` | Uses a single shared timestamp |
| Build path, username, CI run # | Not written | Does not embed run-session state into the product |

The sample uses `release="17"` to select APIs and classfile format, but that **does not pin the `javac` version**. Bytecode, default manifests, or ZIP compression can vary across different JDK/Ant versions. When true byte-for-byte identity is required, pin Ant, the JDK, dependencies, code generators, and environment configuration.

### If Metadata Is Retrieved from Git in a Pipeline

Two commonly used commands:

```bash
git rev-parse HEAD
git show -s --format=%ct HEAD
```

The first gives the commit; the second gives the commit timestamp as Unix epoch **seconds**. The pipeline can convert epoch seconds to ISO-8601 UTC before passing `-Dbuild.instant=...`. Do not use the job start time as `build.instant`. If a committed release file exists, do not simultaneously override its values using a different rule in the build script.

## 6. Verifying with Two Checkouts at Different Paths

Prepare two clean checkouts in different locations with the same source commit, release metadata, and toolchain. On Linux/macOS, for example:

```bash
(cd /tmp/repro-a && ant release)
(cd /tmp/repro-b && ant release)

sha256sum /tmp/repro-a/dist/demo.jar
sha256sum /tmp/repro-b/dist/demo.jar
```

On PowerShell you can use:

```powershell
Get-FileHash -Algorithm SHA256 C:\work\repro-a\dist\demo.jar
Get-FileHash -Algorithm SHA256 C:\work\repro-b\dist\demo.jar
```

Equal SHA-256 hashes prove **those two specific files** are byte-identical. If they differ, first inspect what is inside:

```bash
jar tf dist/demo.jar
jar tvf dist/demo.jar
unzip -p dist/demo.jar META-INF/MANIFEST.MF
unzip -p dist/demo.jar META-INF/build-info.properties
```

`jar tf` shows entry names; `jar tvf` adds timestamp/size information; `unzip -p` prints contents. If the environment lacks `unzip`, use an equivalent extraction tool or `jar xf` in a temporary directory.

Investigation steps when hashes differ:

1. Confirm both checkouts are on the **exact same revision** and input state; verify dependencies, Ant/JDK, and `-D` arguments.
2. Compare each generated file: `MANIFEST.MF`, `build-info.properties`, generated Java, JSON/XML, and packaging reports.
3. Search for host-specific strings: `${basedir}`, `${ant.file}`, `${user.name}`, hostname, home directory, and temp directories.
4. Compare timestamps, entry order, file permissions, compression method, ZIP extra fields, and filename encoding.
5. Re-run from a clean output directory; stale outputs can cause Ant to skip compilation or accidentally retain files not belonging to the current revision.

When the manifest and resources match yet the SHA still differs, do not assume the cause is definitely timestamps. The compiler, packaging order, and ZIP metadata can also change bytes.

## 7. Common Mistakes and How to Fix Them in the Right Place

### Pinning Only the JAR Filename

```xml
<jar destfile="dist/demo-1.4.2.jar"
     basedir="build/classes"/>
```

A fixed JAR filename does not control entry contents or timestamps. You still need to address metadata sources, `modificationtime`, and packaged inputs.

### Pinning `tstamp` but Forgetting `modificationtime`

```xml
<property name="ant.tstamp.now.iso"
          value="2025-01-01T00:00:00Z"/>
<tstamp/>
<jar destfile="dist/demo.jar" basedir="build/classes"/>
```

Property timestamps may be stable, but ZIP entry timestamps are still unpinned. The two use separate mechanisms.

### Writing `location` into a Resource

```xml
<property name="config.path"
          location="src/main/resources/app.yml"/>
<echo file="build/classes/config-location.txt"
      message="${config.path}"/>
```

`config-location.txt` will carry the current machine's path. If the application needs to access a resource inside the JAR, use the classpath name such as `app.yml` instead of the workspace path.

### Packaging Too Broadly

```xml
<!-- May pull in build/, dist/, personal files, or .git. -->
<zip destfile="dist/source.zip">
    <fileset dir="."/>
</zip>
```

Replace with a specific input set, such as `<fileset dir="src"/>` plus the configuration files meant for release. Exclude files generated by prior runs and pin ZIP metadata for releases.

### Using Run Numbers to Identify Content

`demo-1.4.2-ci-482.jar` and `demo-1.4.2-ci-483.jar` may represent the same commit yet differ in both filename and content if the run number is embedded. If individual jobs must be tracked, associate the CI run ID with an artifact by its **hash** in the release management system.

### Auxiliary Tools Still Write Timestamps or Paths

Annotation processors can emit date/time comments, code-generation libraries can write source paths, and other plugins can read `user.dir`. Ant does not strip those automatically. Locate the exact file and step creating the difference, then adjust configuration or fix how the generator produces output.

## 8. Reproducibility Contract to Apply in Projects

| Component | Recommended Convention |
| --- | --- |
| Source | A specific commit or snapshot; guard against uncommitted changes |
| Version | `app.version` from a single release source |
| Revision | Deterministic SHA/tag, independent of job names |
| Content timestamps | Fixed timestamp, ISO-8601, explicit UTC and locale |
| JAR/ZIP timestamps | Fixed `modificationtime`; watch 2-second resolution |
| Paths | Physical paths used internally; artifacts contain relative logical names |
| Host/user metadata | Never embedded in reproducible products |
| Generated files | Explicit template, encoding, newline, and inputs |
| Packaging | Controlled file set, entries, compression, permissions, and toolchain |
| Dependencies | Pinned versions and download sources |
| Verification | Two checkouts at different paths, same inputs, compare SHA-256 and investigate causes |

A build that produces identical bytes does not automatically guarantee trustworthy sources and dependencies. Reproducibility is a technical property of the artifact-building process; source verification and provenance provide additional assurance of origin.

## 9. Practice Exercises

1. Add `<attribute name="Build-Directory" value="${basedir}"/>` to the example manifest and build from two different paths. Open the manifest and explain why the SHA-256 changes.
2. Replace `build.instant` with the current timestamp and use it for both `Build-Time` and `modificationtime`. Point out two places where bytes can change.
3. Restore the three fixed metadata fields; run two clean builds from the same commit in two checkouts at different paths. Compare SHA-256 hashes, list entries with `jar tvf`, then change only `app.version` to observe an intentional change.

**Self-assessment question:** Does changing every `location="..."` to `value="..."` always solve path issues? No. The first task is finding **which values are written into the artifact**. Changing a path that a task needs to read files can introduce new failures, while another generator may still be writing `${basedir}`.

## References

- Apache Ant — [Tstamp](https://ant.apache.org/manual/Tasks/tstamp.html): fixed timestamps, `SOURCE_DATE_EPOCH`, timezone.
- Apache Ant — [Jar](https://ant.apache.org/manual/Tasks/jar.html) and [Zip](https://ant.apache.org/manual/Tasks/zip.html): manifest, timestamps, `modificationtime`, and `roundup`.
- Apache Ant — [Property](https://ant.apache.org/manual/Tasks/property.html): immutable properties, `value`, `location`, and relative paths.
- Apache Ant — [Copy](https://ant.apache.org/manual/Tasks/copy.html) and [FilterSet](https://ant.apache.org/manual/Types/filterset.html): generating resources from templates with explicit encoding.
- Apache Ant — [BuildNumber](https://ant.apache.org/manual/Tasks/buildnumber.html): reading, incrementing, and writing back a counter.
- Reproducible Builds — [Build path](https://reproducible-builds.org/docs/build-path/): build-host paths in outputs.

**Core takeaway:** With Ant, versions and timestamps must come from **immutable inputs**, while absolute paths serve only internal operations. Only when metadata content, archive timestamps, and the toolchain are all controlled does byte-comparing two builds become meaningful.
