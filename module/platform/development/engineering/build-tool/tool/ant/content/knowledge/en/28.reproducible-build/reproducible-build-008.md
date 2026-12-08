# Balancing Reproducibility with Release Timestamp Metadata in Apache Ant

## 1. A Release Needs Two Kinds of Truth

Suppose a development team uses Apache Ant to build a JAR file from the same Git commit. The first packaging run happens at 09:00, and the second at 15:00. If source code, libraries, tools, and configuration are identical, the goal of a **reproducible build** is for both JAR files to have identical byte contents and the exact same SHA-256 hash.

However, the release team still needs to know when the release was published, which pipeline approved it, who signed off on it, and when it was deployed. These details change with each **release event**, even when the source code does not change. If the current time is written into the JAR on every build, the team loses the ability to compare two artifacts by hash.

Therefore, you must distinguish:

- **Artifact identity:** determined by build inputs; verifiable and reproducible.
- **Release event log:** describes a publication, signing, distribution, or deployment of an artifact; carries real wall-clock timestamps.

An artifact can be built once and released across multiple environments. Each event has its own timestamp, while the artifact's bytes remain unchanged.

### Three Time Concepts That Must Not Be Conflated

| Concept | Meaning | Stability | Appropriate Storage |
|---|---|---|---|
| **Source timestamp** | A timestamp chosen from source code, a commit, or a release schedule to normalize metadata | Fixed for the same inputs | Build configuration, normalized timestamps in JAR/ZIP |
| **Build execution time** | When a job actually executes the Ant command | Changes across runs | CI logs, job-tracking systems |
| **Publication time** (*publishedAt / releasedAt*) | When the artifact repository or release workflow confirms publication | Changes per event | Release records, registry, metadata outside the JAR |

The time when a system **deploys** an artifact (*deployedAt*) is yet another distinct timestamp. It belongs to each environment's deployment record, not as an intrinsic property of the JAR file.

## 2. Why Does Putting Current Time into a JAR Break Reproducibility?

The following Ant snippet commonly appears in projects wanting to display "Build-Time":

~~~xml
<target name="package">
    <tstamp>
        <format property="build.time"
                pattern="yyyy-MM-dd'T'HH:mm:ss'Z'"
                timezone="UTC"/>
    </tstamp>

    <jar destfile="dist/app.jar" basedir="build/classes">
        <manifest>
            <attribute name="Build-Time" value="${build.time}"/>
        </manifest>
    </jar>
</target>
~~~

By default, the **tstamp** task reads the current wall-clock time. A later run generates a different "Build-Time" value, altering **META-INF/MANIFEST.MF** and the JAR's hash. Switching to UTC fixes only the display timezone, not the timestamp value itself.

Even without declaring "Build-Time", JAR/ZIP files can still differ due to the modification timestamp of each entry inside the archive. Compiled files or resources created at different times carry different timestamp metadata unless normalized. Other sources of variation include JDK/Ant versions, unpinned dependencies, randomly generated data, file ordering, encoding, locale, or build-host paths written into the product.

Thus, **removing the Build-Time field addresses only one source of instability**; achieving identical SHA-256 hashes across two builds also requires controlling other inputs and metadata.

## 3. Design Rule: Pin Artifact Data, Separate Event Data

| Information | Can It Be Embedded in the JAR? | How to Handle It |
|---|---|---|
| Application name, release version | Yes | Take from the build's fixed version configuration |
| Git commit or source revision | Yes | Supply from a pinned checkout; same commit must yield same value |
| Normalized ZIP/JAR entry timestamp | Yes | Choose a deterministic, immutable value for the same input set |
| Ant, JDK, and dependency versions | Can be recorded | Pin in the build environment; record in build provenance if needed |
| CI job start/end times | Should be stored outside the JAR | Record in logs and build records |
| Pipeline run number, job URL, approvers | Should be stored outside the JAR | Attach to the execution or release record |
| Artifact publish, promote, and deploy times | Store outside the JAR | Registry, release records, deployment history |

You can visualize the data flow as follows:

~~~text
Commit + source + pinned dependencies + toolchain + version
                 + normalized timestamp
                           |
                           v
                  Apache Ant build
                           |
                           v
                 app.jar (SHA-256 = H)
                           |
             +-------------+-------------+
             |                           |
             v                           v
       Release staging             Release production
       artifact hash H             artifact hash H
       publishedAt T1              publishedAt T2
       deployment D1               deployment D2
~~~

The hash **H** identifies the release file. Timestamps **T1** and **T2** describe events happening to that file. When promoting a verified artifact across environments, there is no need to recompile just to update a deployment date.

## 4. Building a JAR with Stable Timestamps Using Ant

The example below assumes a simple project using only the Java standard library, running on **Apache Ant 1.10.2 or later** with a JDK supporting Java 17. The **modificationtime** attribute on the **jar** task has been available since Ant 1.10.2; it sets the modification time stored for entries in the archive. For real projects, also pin versions and checksums of external dependencies.

### 4.1. Sample Structure

~~~text
demo/
├── build.xml
├── release-inputs.properties
└── src/
    └── example/
        └── App.java
~~~

In **release-inputs.properties**, all three values are intentional inputs and must never be silently replaced by the build machine's clock:

~~~properties
release.version=1.3.0
source.revision=0123456789abcdef0123456789abcdef01234567
archive.timestamp=2024-01-01T00:00:00Z
~~~

The revision above is illustrative only; in real deployments, replace it with the chosen commit being built. The archive timestamp can come from a commit, a team-defined baseline, or another deterministic rule. The requirement is that **two builds with the same inputs choose the same timestamp**. This value does not claim the product was released on 2024-01-01.

File **src/example/App.java**:

~~~java
package example;

public final class App {
    public static void main(String[] args) {
        System.out.println("Hello from Apache Ant");
    }
}
~~~

File **build.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-reproducible-demo" default="package" basedir=".">
    <property file="release-inputs.properties"/>

    <property name="src.dir" location="src"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="artifact.file" location="build/dist/demo.jar"/>

    <target name="validate">
        <fail unless="release.version" message="Missing release.version"/>
        <fail unless="source.revision" message="Missing source.revision"/>
        <fail unless="archive.timestamp" message="Missing archive.timestamp"/>
    </target>

    <target name="clean">
        <delete dir="build"/>
    </target>

    <target name="compile" depends="validate">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               release="17"
               encoding="UTF-8"
               includeantruntime="false"
               debug="false"/>
    </target>

    <target name="package" depends="compile">
        <mkdir dir="build/dist"/>
        <jar destfile="${artifact.file}"
             basedir="${classes.dir}"
             update="false"
             duplicate="fail"
             encoding="UTF8"
             modificationtime="${archive.timestamp}">
            <manifest>
                <attribute name="Implementation-Title" value="Ant Demo"/>
                <attribute name="Implementation-Version"
                           value="${release.version}"/>
                <attribute name="Source-Revision"
                           value="${source.revision}"/>
            </manifest>
        </jar>
    </target>
</project>
~~~

Key points in this configuration:

1. **release-inputs.properties** defines the values the artifact is allowed to contain. The same source revision, version, and archive timestamp must be supplied to both compared builds.
2. **modificationtime** normalizes entry timestamps inside the JAR. This is a technical timestamp for archive reproducibility, not a "publication date."
3. **Implementation-Version** and **Source-Revision** are stable identifiers useful for tracing a received JAR.
4. **release="17"**, **encoding="UTF-8"**, and **includeantruntime="false"** reduce reliance on Ant host defaults. Byte-for-byte stable results still require using the exact same pinned toolchain versions and compilation environment.
5. **update="false"** avoids intentionally updating contents from an existing archive; each verification run should execute in a clean workspace so stale classes or resources from a previous build are not carried over.

In the example, the properties file and revision must be managed by a verifiable process. If CI passes values via **-D** arguments, Ant can use those instead of the properties file; thus, CI parameters are also part of the input set that must be recorded and pinned.

### 4.2. Timestamps Inside ZIP/JAR Do Not Automatically Sync with SOURCE_DATE_EPOCH

The reproducible builds ecosystem commonly uses the **SOURCE_DATE_EPOCH** environment variable: seconds since the Unix epoch representing a fixed source timestamp. Apache Ant supports:

- For **tstamp**, since Ant **1.10.8**, when a valid `SOURCE_DATE_EPOCH` environment variable is set, the task uses it instead of the build execution time.
- Since Ant **1.10.18**, when `tstamp` takes its time from `SOURCE_DATE_EPOCH`, default formats use UTC (and the default locale for nested formats is `en_US` if not specified explicitly).
- For **jar** and **zip**, the **modificationtime** attribute accepts an ISO-8601 timestamp or **milliseconds** since the epoch; this is an archive-specific setting. Never assume that setting `SOURCE_DATE_EPOCH` alone automatically gives all JAR/ZIP entries normalized timestamps.

A common pitfall is that **SOURCE_DATE_EPOCH is in seconds**, whereas numeric **modificationtime** is in **milliseconds**. Never pass the raw seconds string from the environment variable directly into `modificationtime`. The example above uses ISO-8601 UTC to avoid unit confusion. If CI extracts a source timestamp from a commit and converts it to ISO-8601, that conversion must be consistent and repeatable.

Moreover, when `tstamp` is governed by `SOURCE_DATE_EPOCH`, the value generated by `tstamp` is a **controlled build timestamp**, not necessarily the actual release time. Therefore, do not use that same value to record `publishedAt` in a registry.

## 5. Where Should the Actual Release Timestamp Be Stored?

After Ant builds the JAR and the pipeline verifies the artifact, the release system can create a record outside the JAR, such as **release-info.json**:

~~~json
{
  "application": "ant-demo",
  "version": "1.3.0",
  "sourceRevision": "0123456789abcdef0123456789abcdef01234567",
  "artifact": "demo.jar",
  "artifactSha256": "<sha256-computed-by-release-system>",
  "publishedAt": "2026-11-13T02:30:00Z",
  "releaseChannel": "production",
  "releaseId": "release-2026-11-13-01"
}
~~~

This is a **data structure template**, not the direct output of the Ant example. The `publishedAt` field must be populated by the release-confirmation system at actual publication time; `artifactSha256` must be computed from the **bytes of the verified JAR**. For instance, a release registry can store this record alongside release assets, or a deployment system can store it in deployment history.

A practical workflow typically follows this sequence:

1. Check out the exact approved commit; lock Ant, JDK, dependencies, and build parameters.
2. Run Ant to build the JAR; compute SHA-256; verify outputs, run tests, and confirm the artifact is release-eligible.
3. Upload **that exact verified artifact** to the release repository; confirm the repository accepted the artifact with the matching hash.
4. Record `publishedAt` upon the successful event, along with revision, version, hash, release ID, and required approval metadata.
5. When promoting to another environment, reference the same artifact hash and record a new **deployedAt** per environment; do not embed a new timestamp and rebuild.

The distinction between **when an intended release record was created** and **when publication actually succeeded** should be explicit. If upload or approval fails, never mark the status as "released" merely because the pipeline started. If the same release is retried, use a release ID or a stable identifier to prevent duplicate publication records or losing retry traceability.

### What If the Application Must Display a Build Date?

First determine the real requirement:

- If users need to know **which code is running**, displaying the verified version, revision, and checksum provides strong traceability.
- If operators need to know **when the artifact was published**, the application can read release metadata from the deployment system or a separately released runtime configuration resource.
- If only a **stable source timestamp** is needed, you can embed a clearly named `Source-Date` or `Reproducible-Epoch` field, without calling it the actual build or release time.

If product requirements strictly mandate embedding the **current build wall-clock time** inside the JAR, accept that every build will have different contents and a different SHA-256. Treat each as a distinct artifact and explicitly manage that trade-off rather than claiming the build is byte-for-byte reproducible.

## 6. Verifying Reproducibility and Traceability

To verify an Ant pipeline configured for reproducibility, run two independent builds on two clean workspaces using the **exact same pinned inputs**. In an environment with suitable Ant and JDK, the illustrative commands are:

~~~bash
ant clean package
sha256sum build/dist/demo.jar
~~~

On PowerShell, compute the hash with:

~~~powershell
Get-FileHash -Path build/dist/demo.jar -Algorithm SHA256
~~~

Record the SHA-256 from the first run, remove outputs, rebuild in a second clean workspace, and compare SHA-256 hashes. Test across different build wall-clock times and workspace paths; if the two environments differ in OS or JDK, clarify whether cross-platform reproducibility is within the scope the project commits to.

| Result | Interpretation |
|---|---|
| Two JARs have the same SHA-256, identical sources and toolchain | Empirical evidence of reproducibility under the tested conditions |
| Two JARs have different SHA-256, but Java classes match | Check manifest, entry timestamps, generated resources, entry order, compression metadata |
| Two JARs have different class bytecode | Check JDK/compiler, classpath, annotation processors, code generation, encoding, config, and inputs |
| One JAR published twice, release metadata shows two different timestamps | Normal if the registry records separate events; the artifact's SHA-256 can still match |

**Do not use identical filenames or identical runtime behavior to conclude byte-for-byte reproducibility.** Two archives can behave identically yet differ in timestamps or manifests. Conversely, two release records can have different `publishedAt` values while pointing to the exact same artifact.

### Commonly Overlooked Sources of Divergence

- **Dynamic dependencies:** fetching "latest" or mutable SNAPSHOT versions causes actual inputs to diverge. Pin versions and ideally dependency checksums.
- **Build-time generated outputs:** Java, JSON, resource, or manifest files containing current timestamps, random UUIDs, host paths, or CI job numbers.
- **Archive metadata:** entry modification times, file permissions, filename encoding, packaging order, or metadata written by differing tools.
- **Compilation environment:** JDK/Ant versions, compiler flags, locale, timezone, line endings, or non-deterministic annotation processors.
- **Multiple packaging passes:** unpacking/repacking, updating a released JAR in place, or re-signing a JAR can introduce new bytes. For timestamped digital signatures, explicitly distinguish whether you are verifying the **unsigned JAR**, the **signed JAR**, or a **detached signature**; do not mix them into one comparison.

In operations, preserve checksums and build provenance (source, toolchain, dependencies, build parameters) alongside artifacts. Metadata can be signed or verified to prevent attaching a forged release record to a different file. Distinguish checking "two builds produce identical bytes" from checking "the artifact came from a trusted process and source": the two goals complement each other but are not equivalent.

## 7. Practical Scenarios and Appropriate Choices

**Scenario A — Same source code, two different build times.** Both builds use the same revision, the same `release-inputs.properties` file, and the same toolchain. If the artifact is properly reproducible, the SHA-256 hashes match; CI logs still record the distinct execution times. This is the desired outcome.

**Scenario B — Promoting an artifact to production.** A JAR verified in staging is promoted to production. Do not edit the manifest to insert the production date; store `deployedAt` and the release ID in the deployment system, referencing the same checksum.

**Scenario C — Querying the date customers received an update.** Use the timestamp from the release registry or deployment record linked to the customer/distribution channel. A timestamp inside the JAR, even when normalized, cannot accurately answer when a post-build distribution event occurred.

**Scenario D — Changing the version or commit.** This is an intentional input change. The new JAR may carry the new version/revision and a new hash. Reproducibility requires that rebuilding the **same set of inputs** yields the same bytes; it does not require two different product versions to share the same hash.

## 8. Principles to Remember

Reproducible builds target the relationship **deterministic inputs → reproducible, byte-verifiable artifact**. Release management targets the relationship **verified artifact → publication or deployment event with real timestamps**. In Apache Ant, this separation is achieved by pinning version/revision, normalizing archive timestamps via **jar/zip modificationtime**, controlling the compilation environment, and managing `releasedAt`/`deployedAt` metadata in release systems outside the artifact.

Do not sacrifice auditability just to obtain a stable SHA-256; and do not inject inherently variable audit data into the JAR at the cost of reproducibility. Both needs coexist cleanly when attached to **the right data objects**.

### References

- Apache Ant Manual — [TStamp Task](https://ant.apache.org/manual/Tasks/tstamp.html): time properties, `ant.tstamp.now`, `SOURCE_DATE_EPOCH`.
- Apache Ant Manual — [Jar Task](https://ant.apache.org/manual/Tasks/jar.html): JAR packaging, manifest, `modificationtime`.
- Apache Ant Manual — [Zip Task](https://ant.apache.org/manual/Tasks/zip.html): timestamps, encoding, duplicate entries, ZIP metadata.
- [SOURCE_DATE_EPOCH specification](https://reproducible-builds.org/specs/source-date-epoch/): source timestamp convention for reproducible builds.
