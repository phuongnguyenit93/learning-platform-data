# Preparing an Agent with Pinned Ant, JDK, and External Tool Versions

When moving an **Apache Ant** project onto a **CI/CD** system, checking out the same source code and running the same `build.xml` is not enough to guarantee reliable results. An agent might have a different Ant version installed, pick the wrong JDK from `PATH`, download uncatalogued build libraries, or invoke `protoc` and `node` at different versions from a developer's machine. The consequences are hard-to-reproduce compilation errors, flaky test results, differing artifacts, or a release job passing in one environment while failing in another.

To **prepare a reproducible agent**, the team needs to treat the build toolset as a set of managed inputs: **approved versions, corresponding binaries, download sources, checksums, execution paths, environment configuration, and post-build provenance**. This lesson focuses on implementing that contract for Ant, the JDK, and external tools in CI/CD.

## 1. The CI/CD Agent Is Part of the Build Environment

An *agent* or *runner* is a virtual machine, physical machine, or container that executes the job: checkout, toolchain initialization, compilation, testing, packaging, and artifact publishing.

| Agent Type | Advantages | Risks |
|---|---|---|
| Ephemeral hosted runner | Relatively clean environment between jobs | Default images and pre-installed tools can be updated by the provider |
| Long-lived self-hosted runner | Pre-installed large toolchains, fast caches, and internal network access | Versions, caches, environment variables, and write permissions can drift across jobs |
| Container-image runner | Packages the toolchain into a single image for uniform distribution | Mutable tags can point to a new image; image contents must be pinned by digest |
| Bootstrap-scripted runner | Can be rebuilt from manifests and verified artifacts | Downloading and extracting takes time; scripts must handle checksums/OS/architecture properly |

Every job must be able to answer three questions:

1. **Which version is used?** Not just “JDK 21”, but the exact vendor and full version, such as a specific JDK patch release.
2. **Is it the right binary?** Where was the file fetched from, and does its SHA-256 checksum match the approved release?
3. **Was the right binary actually executed?** Are Ant, Java, the compiler, and tools invoked by `<exec>` using the verified paths?

Simply printing `ant -version` or `java -version` to the log does not answer all three questions. Two different binaries can report the same version, and a properly installed JDK is not guaranteed to be the JDK Ant actually uses.

## 2. Cataloging the Inputs That Must Be Locked

An Ant build can span multiple layers of tooling:

| Input | Information to Record | Why It Matters |
|---|---|---|
| **Apache Ant** | Exact version, URL/artifact ID, SHA-256 | Ensures tasks run on the intended Ant release |
| **JDK running Ant** | Vendor, full release, OS/CPU architecture, and SHA-256 | Directly affects Ant's JVM and in-process Java tasks |
| **Compiler JDK** | Separate executable and version if `<javac fork="true">` | Can differ from the JDK running Ant |
| **Output Java release** | `javac release="17"` or appropriate value | Governs standard Java APIs and class file target |
| **Ant task JARs** | Artifact name, version, and checksum | Extra tasks may come from `ANT_HOME/lib` or `taskdef` |
| **Application libraries** | Direct/transitive dependencies, versions, checksums | Prevents differing classpaths and bytecode |
| **External tools** | Version, binary, digest, OS/arch | Includes `protoc`, `node`, `python`, `zip`, and other generators |
| **Image/environment** | Image digest, OS, arch, relevant locale, timezone | Reduces drift caused by runner updates |
| **Build source** | Git commit SHA and build parameters | The same branch name can point to different commits |

Example of a readable version catalog in `versions.properties`:

~~~properties
# Illustrative values only, not the latest versions.
ant.required=1.10.14
jdk.release=21
protoc.required=25.3
~~~

This file works well for Ant targets verifying the running versions. However, it is **not sufficient** to bootstrap an agent: it lacks concrete URLs, checksums, vendors, JDK patch versions, and target platforms. An additional manifest managed in the same repository is needed, such as:

~~~yaml
# Structural example. Replace all placeholders with real verified data.
platform: linux-x86_64
ant:
  version: "1.10.14"
  artifact: "apache-ant-1.10.14-bin.tar.gz"
  source: "https://artifacts.example.org/ant/apache-ant-1.10.14-bin.tar.gz"
  sha256: "<REAL_SHA_256>"
jdk:
  vendor: "Eclipse Adoptium"
  runtimeVersion: "21.0.5+11"
  source: "<Fixed JDK artifact URL for Linux x86_64>"
  sha256: "<REAL_SHA_256>"
externalTools:
  protoc:
    version: "25.3"
    source: "<Fixed protoc binary URL for Linux x86_64>"
    sha256: "<REAL_SHA_256>"
~~~

Do not use placeholders in real CI. A parse/validate manifest step must reject empty versions, unapproved URLs, or invalid checksums. When a project supports multiple platforms, each `OS + architecture` pair needs its own URL and SHA-256; never assume Linux and Windows files share a digest.

**Versions and checksums serve different roles:** a version describes the intended release; a checksum confirms the actual bytes. When an intermediate repository, cache, or mirror returns the wrong file, checking the version by filename may miss the error, whereas verifying SHA-256 will catch it.

## 3. Two Primary Strategies for Provisioning the Toolchain

### A. Bootstrapping the Toolchain at the Start of the Job

Workflow:

1. Check out the exact commit, including manifests and checksums.
2. Identify the agent platform and select the artifacts from the catalog.
3. Download the JDK, Ant, and required tools from approved URLs.
4. Verify the SHA-256 of each package **before extracting or executing**.
5. Install into a job-isolated directory or read-only location with explicit version/digest naming.
6. Configure `JAVA_HOME`, `ANT_HOME`, and external tool paths.
7. Run a runtime verification step before any target that generates artifacts.

The advantage is that a fresh agent can build the environment from deterministic sources without relying on pre-installed packages. In return, downloading and extracting large JDKs/SDKs can incur significant overhead, so it is often paired with digest-keyed caching.

### B. Using a Pre-Built Toolchain Image

A CI image can contain the exact versions of Ant, JDK, and external tools. Reference the image by immutable digest rather than only a mutable tag:

~~~text
registry.example.org/ci/ant-jdk:ant-1.10.14-jdk21@sha256:<ACTUAL_DIGEST>
~~~

This is an illustrative identifier format; replace it with the real image digest. The image should be built from checksum-verified artifacts and updated via reviewed changes. The job should still run runtime verification because a validly named image does not prove the script invoked the right executable.

A tag like `jdk:21` or `ant:latest` can change when the publisher pushes a new build. Pinning the digest locks the selected image, though remember that **build sources, dependencies, and runtime-downloaded resources** must also be controlled.

### Self-Hosted Agents Need an Equivalent Contract

When the agent is a long-lived machine, do not treat `/opt/java` or `C:\Java` as proof of the JDK version. An administrator could update a binary, or another job could mutate caches or add task JARs. Restrict toolchain modification permissions, verify before every job, and avoid letting two concurrent jobs write into the same directory being used for builds.

## 4. Bootstrapping Apache Ant with SHA-256 Verification

A reference project layout:

~~~text
project/
├── build.xml
├── versions.properties
├── ci/
│   ├── toolchains.lock
│   ├── checksums/
│   │   └── apache-ant-1.10.14-bin.tar.gz.sha256
│   ├── bootstrap-toolchain.sh
│   ├── verify-toolchain.sh
│   └── antw.sh
├── .toolchains/              # created after bootstrap
├── tools/antlib/             # pinned extra task JARs
└── src/
~~~

The file `ci/checksums/apache-ant-1.10.14-bin.tar.gz.sha256` contains one line in standard `sha256sum -c` format:

~~~text
<64 real SHA-256 hex characters>  apache-ant-1.10.14-bin.tar.gz
~~~

The line above is a **format template**, not a usable digest. Populate it with the approved SHA-256 matching the downloaded archive.

The following `ci/bootstrap-toolchain.sh` snippet is for Linux, illustrating the Ant installation step alone:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ant_version="1.10.14"
ant_archive="apache-ant-${ant_version}-bin.tar.gz"
artifact_base="https://artifacts.example.org/ant"

download_dir="${repo_dir}/.toolchains/downloads"
install_dir="${repo_dir}/.toolchains"

mkdir -p "$download_dir" "$install_dir"

curl --fail --location --show-error --silent --retry 3 \
    "${artifact_base}/${ant_archive}" \
    --output "${download_dir}/${ant_archive}"

(
    cd "$download_dir"
    sha256sum --check \
        "${repo_dir}/ci/checksums/apache-ant-1.10.14-bin.tar.gz.sha256"
)

tar -xzf "${download_dir}/${ant_archive}" -C "$install_dir"

test -x "${install_dir}/apache-ant-${ant_version}/bin/ant"
"${install_dir}/apache-ant-${ant_version}/bin/ant" -version
~~~

The example requires a valid URL and checksum configured from a trusted source. The `sha256sum --check` step halts the script on a digest mismatch because `set -e` is enabled. Never run `curl | sh` on dynamically fetched scripts without verifying contents. Simply printing a checksum to the console without comparing it is also not an integrity check.

In environments with parallel jobs, download and extract into an isolated temporary directory, verify first, and then move into place—or use digest-named directories that cannot be overwritten. For the JDK and external tools, the verification sequence is similar, though archive layouts and binaries must be handled per OS/architecture.

## 5. Invoking Ant via a Wrapper Using the Approved Toolchain

Apache Ant has no built-in standard wrapper akin to the Gradle Wrapper. If a pipeline simply runs `ant`, the OS searches `PATH` and might pick an installation that does not belong to the project. The solution is a short wrapper script that selects the bootstrapped JDK and Ant and invokes them by explicit path.

Example `ci/antw.sh` on Linux:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

export JAVA_HOME="${repo_dir}/.toolchains/temurin-21.0.5+11"
export ANT_HOME="${repo_dir}/.toolchains/apache-ant-1.10.14"

test -x "${JAVA_HOME}/bin/java"
test -x "${JAVA_HOME}/bin/javac"
test -x "${ANT_HOME}/bin/ant"

export PATH="${JAVA_HOME}/bin:${ANT_HOME}/bin:/usr/bin:/bin"
unset CLASSPATH ANT_OPTS JAVA_TOOL_OPTIONS JDK_JAVA_OPTIONS

exec "${ANT_HOME}/bin/ant" \
    -nouserlib -noclasspath -noinput \
    -f "${repo_dir}/build.xml" "$@"
~~~

Directory names are illustrative conventions; bootstrapping must create the matching layout and have verified binary digests. If the project needs specific JVM options, declare them from managed configuration instead of inheriting unknown values present on the agent.

Two options reduce agent interference: `-nouserlib` prevents loading JARs from the user's personal Ant library; `-noclasspath` avoids picking up an implicit classpath from the environment. They do not exclude JARs residing inside `ANT_HOME/lib`, so the entire Ant distribution and extra tasks must still be controlled.

PowerShell example on Windows:

~~~powershell
$repoDir = Split-Path -Parent $PSScriptRoot

$env:JAVA_HOME = Join-Path $repoDir '.toolchains\temurin-21.0.5+11'
$env:ANT_HOME = Join-Path $repoDir '.toolchains\apache-ant-1.10.14'

$java = Join-Path $env:JAVA_HOME 'bin\java.exe'
$ant = Join-Path $env:ANT_HOME 'bin\ant.bat'

if (-not (Test-Path -LiteralPath $java)) {
    throw 'Pinned JDK does not exist'
}
if (-not (Test-Path -LiteralPath $ant)) {
    throw 'Pinned Ant does not exist'
}

Remove-Item Env:CLASSPATH -ErrorAction SilentlyContinue

& $ant -nouserlib -noclasspath -noinput `
    -f (Join-Path $repoDir 'build.xml') @args

exit $LASTEXITCODE
~~~

The Windows wrapper must also be paired with Windows-specific bootstrapping and SHA-256 checks. That a file exists and runs does not substitute for integrity verification.

## 6. Verifying Ant and JDK Before Build Targets

Agents should have two layers of verification:

1. **Integrity:** Ant, JDK packages, and executables match the digests in the manifest.
2. **Effective runtime:** the actual Ant, JVM, and compiler match the approved versions, vendors, and paths.

Diagnostic commands using absolute paths:

~~~bash
"$JAVA_HOME/bin/java" -version
"$JAVA_HOME/bin/javac" -version
"$ANT_HOME/bin/ant" -version
"$PROTOC_HOME/bin/protoc" --version
~~~

Logging alone is not enough: `ci/verify-toolchain.sh` should compare actual versions/runtimes against locked values and exit with a non-zero code on mismatch.

A verification gate inside `build.xml`:

~~~xml
<project name="ant-ci-demo" default="package" basedir=".">
    <property file="versions.properties"/>

    <target name="verify-ant">
        <antversion property="ant.version.ok"
                    exactly="${ant.required}"/>
        <fail unless="ant.version.ok"
              message="Wrong Ant version; use the project wrapper"/>
    </target>

    <target name="verify-java-release">
        <condition property="java.release.ok">
            <equals arg1="${java.specification.version}"
                    arg2="${jdk.release}"/>
        </condition>
        <fail unless="java.release.ok"
              message="Java running Ant differs from expected release"/>
    </target>

    <target name="verify-environment"
            depends="verify-ant,verify-java-release"/>

    <target name="compile" depends="verify-environment">
        <mkdir dir="build/classes"/>
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false"
               encoding="UTF-8"
               release="${jdk.release}"/>
    </target>

    <target name="package" depends="compile">
        <mkdir dir="dist"/>
        <jar destfile="dist/app.jar" basedir="build/classes"/>
    </target>
</project>
~~~

The example verifies `java.specification.version` at the major release level. It does **not** verify patch version `21.0.5+11` or the vendor; add checks for `java.vendor`, `java.runtime.version`, and/or binary checksums in an independent verification script. Version string formats can vary across vendors.

Three concepts to keep distinct:

- **JVM running Ant:** determined by the launcher and `JAVA_HOME`.
- **Invoked compiler:** `<javac>` may use the in-process compiler of Ant's JVM or a binary specified via `fork="true" executable="..."`.
- **Target release:** `release="..."` governs standard Java APIs and bytecode; it does not pin the compiler binary.

When using a forked separate compiler, CI scripts must check **both JDKs** if they differ. Furthermore, Ant command-line flags like `-Dname=value` can take precedence over values in `versions.properties`; do not allow jobs to arbitrarily override properties used as verification gates. An independent verification step at the script/image level catches drift early.

## 7. Pinning Ant Task JARs and Application Dependencies

A project may use extra Ant tasks from `~/.ant/lib`, `ANT_HOME/lib`, or `<taskdef>`. If a task JAR exists only on a personal machine, a build on a clean agent can fail with missing classes or run a different version.

Use a dedicated classpath with checksum verification:

~~~xml
<path id="team.task.classpath">
    <pathelement location="tools/antlib/team-task-2.0.0.jar"/>
</path>

<taskdef name="teamTask"
         classname="org.example.build.TeamTask"
         classpathref="team.task.classpath"/>
~~~

Class/JAR names are illustrative; the project must substitute real JARs and store approved SHA-256 digests. Ant can use `<checksum>` to verify a JAR when a checksum sidecar file exists:

~~~xml
<target name="verify-team-task-jar">
    <available file="tools/antlib/team-task-2.0.0.jar"
               property="team.task.exists"/>
    <fail unless="team.task.exists"
          message="Missing pinned Ant task JAR"/>

    <condition property="team.task.sha256.ok">
        <checksum file="tools/antlib/team-task-2.0.0.jar"
                  algorithm="SHA-256"
                  fileext=".sha256"/>
    </condition>
    <fail unless="team.task.sha256.ok"
          message="Ant task JAR checksum mismatch"/>
</target>
~~~

The sidecar `tools/antlib/team-task-2.0.0.jar.sha256` must hold the real digest in the format Ant reads. Never automatically overwrite the digest when a different JAR is detected, or verification becomes meaningless.

Application libraries also need a list of both direct **and transitive** artifacts. If Ant uses Ivy or a similar resolver, avoid dynamic versions like `latest.integration`, open version ranges, and snapshots that could be overwritten in release pipelines. Compare resolution results against an approved lock/manifest, including repository, artifact ID, version, and binary checksum.

Be careful with classpaths using `<fileset includes="**/*.jar">`: unmanifested JARs can be introduced by caches or other jobs. For reproducibility, verify both the **exact set of filenames** and their digests, rather than checking only a few familiar JARs.

## 8. Pinning External Tools Invoked by Ant via `<exec>`

A build might invoke `protoc`, `node`, `npm`, `git`, `python`, code generators, archivers, or signing tools. The following relies on a binary found on `PATH`:

~~~xml
<exec executable="protoc" failonerror="true">
    <arg value="--version"/>
</exec>
~~~

After bootstrapping the binary for the right OS/architecture and verifying its SHA-256, declare the executable explicitly:

~~~xml
<property name="protoc.executable"
          location=".toolchains/protoc-25.3/bin/protoc"/>

<target name="verify-protoc">
    <available file="${protoc.executable}"
               property="protoc.exists"/>
    <fail unless="protoc.exists"
          message="Missing pinned protoc"/>

    <exec executable="${protoc.executable}"
          failonerror="true"
          outputproperty="protoc.actual">
        <arg value="--version"/>
    </exec>

    <condition property="protoc.version.ok">
        <equals arg1="${protoc.actual}"
                arg2="libprotoc ${protoc.required}"
                trim="true"/>
    </condition>
    <fail unless="protoc.version.ok"
          message="Wrong protoc version"/>
</target>
~~~

The path above fits the example Linux layout; Windows typically needs `protoc.exe`. The **version string** detects running the wrong tool, while the **checksum** proves the binary has the exact approved bytes. When a tool has accompanying plugins or packages, the manifest must pin those components too, not just the main executable.

## 9. Making Toolchain Preparation a Mandatory CI/CD Stage

Steps should run in a clear order:

~~~mermaid
flowchart TD
    A["Check out exact commit"] --> B["Read lock/manifest in commit"]
    B --> C["Select artifact by OS/architecture"]
    C --> D["Download or restore from digest-keyed cache"]
    D --> E{"Checksum/digest valid?"}
    E -->|No| X["Fail job, report invalid input"]
    E -->|Yes| F["Set JAVA_HOME, ANT_HOME, and tool paths"]
    F --> G{"Actual runtime/version matches?"}
    G -->|No| X
    G -->|Yes| H["Ant clean, compile, test, package"]
    H --> I{"Build/test succeeded?"}
    I -->|No| Y["Stop publish and save error logs"]
    I -->|Yes| J["Store artifact, checksum, and provenance"]
    J --> K["Release step per CI/CD policy"]
~~~

Verification must happen **before any target that generates code, compiles, or packages**. If version checks only happen at deploy time, the artifact may already have been built in the wrong environment.

### GitHub Actions Pipeline Example

This is a reference structure assuming the repository has implemented bootstrap and verify scripts for **all** toolchains in the manifest:

~~~yaml
name: Apache Ant CI

on:
  push:
  pull_request:

jobs:
  build:
    runs-on: ubuntu-24.04
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Install pinned Ant, JDK and external tools
        shell: bash
        run: ./ci/bootstrap-toolchain.sh

      - name: Verify toolchain version and checksums
        shell: bash
        run: ./ci/verify-toolchain.sh

      - name: Build and test with project wrapper
        shell: bash
        run: ./ci/antw.sh clean test package

      - name: Record artifact checksum
        shell: bash
        run: sha256sum dist/app.jar
~~~

**This is a skeleton of step ordering**, not a drop-in file for every project: real scripts, a real lock file, and `clean`, `test`, `package` targets matching `build.xml` are required. The `bootstrap-toolchain.sh` example earlier only illustrated fetching Ant; when implementing this job, add bootstrapping/verification for the JDK, `protoc`, and other tools in use.

`ubuntu-24.04` selects the runner OS family but does not freeze every pre-installed binary inside the runner image. `actions/checkout@v4` is a major tag that can be updated; for strict supply-chain requirements, pin actions by **approved full commit SHA** and update via review. If using a pre-built CI container, record the image digest in the job configuration and still verify tools inside it.

The same organizational principles apply to Jenkins, GitLab CI, TeamCity, or Azure Pipelines. The CI tool is responsible for selecting agents, providing secrets, managing caches, and routing artifacts; project scripts verify the toolchain, while Ant orchestrates compile/test/package.

### Who Is Responsible for What?

| Component | Responsibility |
|---|---|
| CI agent/image | Provide controlled OS, CPU, filesystem, and execution environment |
| Version manifest | Define valid artifact IDs/URLs, versions, digests, and platforms |
| Bootstrap script | Download exact binaries, verify checksums, and install to fixed paths |
| Verify script | Validate selected binaries and runtime, failing on mismatch |
| Ant wrapper | Set paths and invoke the exact Ant/JDK |
| `build.xml` | Orchestrate targets and verify additional build conditions |
| CI/CD pipeline | Run in order, collect logs, store artifacts, and gate releases |

Do not scatter conflicting version definitions across Dockerfiles, workflows, and `build.xml` without synchronization rules. Use a single source manifest from which the remaining properties are generated or verified.

## 10. Caching for Fast Builds While Preserving Reproducibility

Downloading and extracting the JDK, Ant, or code generators in every job can slow down CI. Caching is permitted to improve speed, provided it **stores copies of pinned artifacts** rather than becoming the authority that determines versions.

A cache key should reflect:

~~~text
OS + architecture + SHA-256(toolchain manifest)
~~~

Conceptual example:

~~~text
toolchain-linux-x86_64-sha256_<manifest-hash>
~~~

On a cache hit, never skip integrity conditions. Re-verify checksums or use a validated read-only content-addressed cache. On a cache miss, bootstrap from immutable URLs and verify digests as normal.

Common cache design mistakes:

- Using keys like `ant-latest` or `jdk21` that omit patch version, vendor, and binary identity.
- Installing toolchains into a shared directory where concurrent jobs can overwrite one another.
- Reusing `~/.ant/lib` from previous jobs without verifying the exact set of JARs.
- Accepting cached files even when their SHA-256 differs from the approved release.
- Automatically updating checksums in the lock file whenever cached/downloaded bytes change.

Dependencies downloaded by Ivy or other resolvers also need manifests/locks. A pipeline should be able to rebuild from a cold cache. If a build only succeeds when the cache is pre-warmed, the input catalog is missing required data.

## 11. Agent Environment Factors That Can Alter Outputs

Pinning the toolchain is foundational, but other sources of drift exist:

| Factor | Possible Effect | How to Control |
|---|---|---|
| `JAVA_HOME` | Ant runs on the wrong JDK | Wrapper selects the verified JDK and invokes explicit executables |
| `PATH` | External tools resolve wrong binaries | Use absolute paths or a tightly managed `PATH` |
| `ANT_HOME` | Different Ant version/libraries | Select the pinned distribution and verify SHA-256 |
| `CLASSPATH` | Unmanifested JARs affect tasks | Suppress implicit classpath and declare dedicated paths |
| `ANT_OPTS`, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` | Inject unwanted JVM flags, agents, or system properties | Declare JVM options explicitly; unset unexpected overrides |
| `LANG`, `LC_ALL`, `TZ` | Encoding, date formats, and sort orders change | Fix appropriate locale/timezone; set encoding explicitly |
| Dirty workspace | Leftover files from previous builds leak into artifacts | Run in a clean workspace, separate inputs/outputs, clean scoped paths |
| OS/CPU architecture | Native tools and paths differ | Pin platform or use per-platform manifests |
| Artifact repository state | Downloads a different dependency despite identical name | Verify resolved artifacts and SHA-256 |
| System clock, ZIP/JAR entry ordering | Artifacts differ in hash despite equivalent classes | Normalize metadata and timestamps when byte-level reproducibility is required |

Functionally identical builds **do not necessarily** yield JARs with the same SHA-256. Archive timestamps, dynamic manifests, file ordering, and timestamp-inserting generators can introduce differences. If the goal is byte-level reproducible builds, configure each relevant task/tool to control those inputs; merely setting an environment variable like `SOURCE_DATE_EPOCH` will not automatically make every Ant task normalize output.

If the build includes artifact signing, signing keys and signature metadata also require separate policies. Pinned agent preparation does not by itself solve every non-deterministic factor of a release process.

## 12. Recording Toolchain Information Alongside Release Artifacts

After a successful build/test, the pipeline should save an auditable record:

~~~text
source.commit: <exact Git commit SHA>
agent.os: <OS name/version>
agent.arch: <CPU architecture>
agent.imageDigest: <image digest if applicable>
toolchain.manifestSha256: <manifest SHA-256>
ant.version: <actual version>
ant.binarySha256: <approved binary/package digest>
jdk.vendor: <actual vendor>
jdk.runtimeVersion: <full version>
jdk.binarySha256: <approved binary/package digest>
java.targetRelease: <compile target release>
externalTools: <name, version, OS/architecture, digest>
dependencies.lockSha256: <dependency lock digest>
build.command: <approved target and arguments>
build.result: <success/failure>
artifact.name: dist/app.jar
artifact.sha256: <actual artifact digest>
~~~

This record can be JSON, YAML, or release metadata. It documents **which set of inputs** produced the artifact, aiding comparisons across runs and drift investigations.

Obtain the artifact hash after packaging:

~~~bash
sha256sum dist/app.jar
~~~

Or in Windows PowerShell:

~~~powershell
(Get-FileHash -LiteralPath 'dist\app.jar' -Algorithm SHA256).Hash
~~~

Never write tokens, passwords, or environment secrets to logs. The deploy step should consume **the exact built and tested artifact** along with its checksum, rather than quietly rebuilding on an agent that might have different versions. If a process requires rebuilding, apply the same toolchain policy and output verification required by the project.

## 13. Diagnosing Agent Failures and Version Drift

| Symptom | Causes to Check | Resolution |
|---|---|---|
| `ant -version` differs in CI | Runner picked pre-installed Ant from `PATH` | Invoke project wrapper or absolute executable path |
| `Unsupported release version` or compiler error | Compiler JDK differs from expected release | Check `JAVA_HOME`, `javac -version`, and `executable` attribute |
| `taskdef class not found` | JAR only exists on personal machine in `~/.ant/lib` | Declare dedicated task classpath and pin checksum |
| `ClassNotFoundException` only in CI | Different classpath or transitive dependencies | Compare resolved JAR list and SHA-256 digests |
| Generator produces different code | `protoc` or external tool differs in version/platform | Check path, version, and binary digest |
| Cache hit but wrong digest | Cache key too broad or data altered | Reject cache, re-download from pinned artifact |
| Failure appears after hosted runner update | Pipeline depended on pre-installed unmanifested tool | Bootstrap everything or pin image digest |
| Builds only on one self-hosted runner | Hidden state, stale packages, or local config | Test on a clean agent, verify every input |
| JAR behaves identically but hash differs | Timestamps, entry ordering, manifest, or generated files | Inspect archive normalization process |
| Deployed artifact differs from tested artifact | Deploy rebuilt or fetched wrong cached file | Transfer the exact artifact and verify checksum before publish |

A good verification failure should state: **which tool failed, the path being used, the expected version or checksum, and the actual value**. On mismatch, the pipeline must halt before compile/package—or at a minimum before publish. Do not “fix” errors by updating the manifest checksum to match a freshly downloaded binary without review, as that defeats tool source approval.

## 14. Controlled Version Upgrade Process

When upgrading Ant, the JDK, or external tools, execute it as a reviewable change:

1. **Define scope:** component, current version, target version, rationale, and compatibility risks.
2. **Select deterministic artifacts:** verify vendor, source URL/ID, platform, and real SHA-256.
3. **Update the contract:** update the manifest, checksum sidecars, wrapper, image digest, verify script, and `versions.properties` consistently.
4. **Test on a clean agent:** bootstrap with the new toolset and verify mismatches fail before building.
5. **Evaluate outputs:** compile, test, codegen, package, inspect artifacts; if byte-level reproducibility is required, compare hashes from two clean builds.
6. **Review and roll out:** update cache keys or official images, retaining the ability to roll back to the previous toolchain.
7. **Record provenance:** associate the new versions/digests with artifacts produced after the update.

A separate workflow can monitor new releases and open upgrade proposals, but release pipelines must never fetch `latest` on every run. The goal is that every build of the same commit and manifest selects **the exact same approved set of tools**.

## 15. Summary: The Agent Preparation Contract

A properly prepared CI/CD agent for Apache Ant satisfies a sequential chain of conditions: **the manifest specifies pinned versions and checksums → bootstrap fetches the right binaries per platform → verify checks actual bytes and runtime → wrapper invokes the right Ant/JDK → the build starts only after verification succeeds → artifacts are accompanied by checksums and toolchain metadata**.

Applying this contract eliminates guesswork about build machines: the team can state precisely **which Ant ran, which JDK compiled, which external tools generated code, whether their binaries matched approved releases, and how to recreate the same environment on a clean agent**. This is the foundation for stable, reproducible, and trustworthy Ant release pipelines.
