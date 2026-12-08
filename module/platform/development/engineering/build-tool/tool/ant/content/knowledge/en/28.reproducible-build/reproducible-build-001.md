# Controlling Versions of Ant, JDK, Libraries, and External Tools

In a project using **Apache Ant**, having the same source code and the same `build.xml` does not guarantee that two machines will build the same output. Different Ant versions can execute tasks differently; different JDKs can produce different bytecode, error messages, or metadata; libraries and external tools can change even when the build command does not change.

Within the scope of **Reproducible Builds**, version control is the process of **declaring, pinning, verifying, and recording every component that affects the build**. Both the version number and the **binary content** must be pinned, because a filename or version string is not proof that the bytes are identical.

## 1. Components That Must Be Controlled

| Component | If Not Pinned | Control Mechanism |
|---|---|---|
| **Apache Ant** | Tasks, classpath resolution, or packaging behavior may change | Pin a specific Ant version; distribute from a trusted source, verify checksum, check at runtime |
| **JDK running Ant** | Different JVM, compiler, standard library, encoding, or TLS handling | Pin vendor, full version, platform, and SHA-256; set `JAVA_HOME` explicitly |
| **Output Java release** | May use overly new APIs or incompatible bytecode | Set `javac release="..."` and verify the target runtime |
| **Application JARs** | Direct/transitive dependencies fluctuate, same name but different bytes | Use fixed versions, a dependency lock/manifest, and a checksum per JAR |
| **Libraries for Ant tasks** | One machine has extra tasks in `~/.ant/lib`, another does not | Declare `taskdef` with a dedicated classpath and pin task JARs |
| **External tools** | `protoc`, `git`, `node`, `zip`… picked arbitrarily from `PATH` | Invoke binaries via managed paths; verify version and checksum |
| **Download repositories and environment** | Same build but different repository, OS, locale, timestamp, or environment variables | Pin sources and artifacts, control the environment, record build information |

Three levels of results should be distinguished:

1. **Rebuildable:** retrieves the exact inputs that were used.
2. **Functionally consistent results:** the same tool versions, code, and configuration yield equivalent test/runtime behavior.
3. **Byte-for-byte reproducible:** two builds produce artifacts with the same SHA-256.

Version pinning is the foundation for all three, but the third goal also requires controlling timestamps, file ordering, ZIP/JAR metadata, and other sources of non-determinism.

## 2. Creating a Project Version Catalog

Example structure:

~~~text
project/
├── build.xml
├── versions.properties
├── scripts/
│   ├── antw.sh
│   └── antw.ps1
├── .toolchains/                # created and verified by bootstrap
│   ├── apache-ant-1.10.14/
│   └── jdk-17.0.12+7/
├── vendor/lib/
│   ├── commons-lang3-3.14.0.jar
│   └── commons-lang3-3.14.0.jar.sha256
├── tools/
│   └── protoc/linux-x86_64/bin/protoc
├── src/main/java/
└── dist/
~~~

`versions.properties`:

~~~properties
# Values only illustrate a selected set, not a recommendation for the latest version.
ant.required=1.10.14

jdk.vendor=Eclipse Adoptium
jdk.version=17.0.12+7
jdk.release=17

commons.lang3.version=3.14.0
protoc.version=25.3
~~~

In addition to versions, there should be a bootstrap manifest recording the **artifact name, source URL/repository, OS/architecture, and SHA-256** of Ant, the JDK, libraries, and tools. SHA-256 is integrity verification data; do not use dummy hash strings in real configurations. Each binary for a different operating system/architecture has its own digest.

**Important note:** Ant allows passing `-Dproperty.name=value` on the CLI, and a user property can take precedence over values in `<property file="versions.properties"/>`. Therefore, `versions.properties` is only a declaration; official CI must control input parameters and verify the actual toolchain.

## 3. Pinning the Ant Executable

The `ant` command in a terminal is usually resolved from `PATH`. One machine may have an IDE-bundled Ant, while another has Ant installed via a package manager or an earlier version on `PATH`. The same command invokes different executables.

Recommended workflow:

1. Choose an **exact** version, such as Apache Ant 1.10.14.
2. Download the distribution from an approved source and verify its checksum **before extracting**.
3. Place it in a standard directory, such as `.toolchains/apache-ant-1.10.14/`, or use a digest-pinned image.
4. Invoke it through the project wrapper: `scripts/antw.sh` or `scripts/antw.ps1`.
5. Include a runtime check inside `build.xml` to fail early if the version differs.

Ant provides `<antversion>`:

~~~xml
<project name="version-demo" default="verify-ant" basedir=".">
    <property file="versions.properties"/>

    <target name="verify-ant">
        <antversion property="ant.version.ok"
                    exactly="${ant.required}"/>
        <fail unless="ant.version.ok"
              message="Sai phien ban Apache Ant; hay chay qua wrapper cua du an."/>
    </target>
</project>
~~~

The version check detects configuration drift, while the **checksum of the Ant distribution** confirms the binary content. Do not use `ant -version` output as a substitute for checksum verification.

### Preventing Implicit Ant Libraries from Personal Machines

Ant can load tasks or libraries from installation locations and user libraries. The official command can use:

~~~bash
"$ANT_HOME/bin/ant" -nouserlib -noclasspath -noinput -f build.xml clean package
~~~

`-nouserlib` prevents using personal libraries in the user's Ant directory; `-noclasspath` prevents loading `CLASSPATH` from the environment. Additional tasks must be declared with an explicit classpath and binary-verified like any other dependency.

Example when the project actually has a custom task:

~~~xml
<path id="build.tasks.classpath">
    <pathelement location="tools/antlib/project-ant-task-2.1.0.jar"/>
</path>

<taskdef name="projectTask"
         classname="com.example.build.ProjectTask"
         classpathref="build.tasks.classpath"/>
~~~

The class/JAR names in the example are illustrative; during implementation, replace them with the real task and include its JAR file in the checksum manifest. Using an explicit classpath makes it clear where the task comes from and reduces reliance on IDE settings.

## 4. Distinguishing the JDK Running Ant from the Target Java Version

You must control simultaneously:

- **The JVM running Ant:** selected via the launcher script and usually tied to `JAVA_HOME`. It affects tasks running in the same JVM and Java system properties.
- **The compiler's JDK:** `<javac>` can use the compiler of the JVM running Ant, or a separate compiler when `fork`/`executable` is used.
- **The release of compiled code:** the bytecode version and standard API surface that the program is allowed to use.

Example pinning the runtime JDK and targeting Java 17:

~~~xml
<target name="verify-jdk">
    <condition property="jdk.runtime.ok">
        <and>
            <equals arg1="${java.vendor}"
                    arg2="${jdk.vendor}"/>
            <equals arg1="${java.runtime.version}"
                    arg2="${jdk.version}"/>
            <equals arg1="${java.specification.version}"
                    arg2="${jdk.release}"/>
        </and>
    </condition>
    <fail unless="jdk.runtime.ok"
          message="JDK runtime khac ban da khoa; kiem tra JAVA_HOME."/>
</target>

<target name="compile" depends="verify-jdk">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           release="${jdk.release}"
           encoding="UTF-8"
           includeantruntime="false"
           fork="false"/>
</target>
~~~

The system properties above reflect the **JVM currently running Ant**. The strings `java.runtime.version` and `java.vendor` can differ by vendor/distribution; you must fill in the actual values of the chosen JDK, inspected via `java -XshowSettings:properties -version` from the exact `JAVA_HOME`. Pinning down to patch level requires verifying the JDK binary, not just comparing strings.

`release="17"` tells the compiler to restrict the standard APIs and bytecode to Java 17. It does not pin the JDK and does not control external libraries. Do not arbitrarily combine `release` with `source`/`target`; when using a compiler that supports `--release`, prefer one clear policy.

If using a compiler separate from Ant's JVM, both must be checked:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       fork="true"
       executable="${pinned.jdk.home}/bin/javac"
       release="${jdk.release}"
       encoding="UTF-8"
       includeantruntime="false"/>
~~~

The executable path above is for Unix systems; Windows requires the proper binary and file extension. When `fork="true"` is configured, checking Ant's `JAVA_HOME` is **not sufficient** to guarantee the invoked compiler has the right version.

### Pinning the Operating System and JDK at the Binary Level

Two JDKs with the same "17" label can come from different vendors or different update releases. A directory named `jdk-17` can also have its internal binaries replaced. You must record the vendor, release/patch version, OS/architecture, and JDK package digest.

In containerized CI, pin images by digest, such as `registry.example/build-jdk@sha256:<digest>`, instead of using only a mutable tag like `jdk:17`. The image must also contain the exact versions of Ant and external tools; pinning the image does not replace verifying the input manifest.

## 5. Pinning Libraries and Transitive Dependencies

A library is described by `group:artifact:version`, but **coordinates do not prove bytes**. An artifact repository that allows overwrites, a proxy, a corrupted cache, or a bad mirror can return a different JAR even when the name is unchanged.

A manifest for a dependency should contain at minimum:

~~~text
Artifact: org.apache.commons:commons-lang3:3.14.0
Filename: commons-lang3-3.14.0.jar
Source: <approved artifact repository>
SHA-256: <64 hex characters of the exact approved JAR>
Scope: compile/runtime
~~~

In a vendoring example, store `vendor/lib/commons-lang3-3.14.0.jar` and its corresponding checksum file `vendor/lib/commons-lang3-3.14.0.jar.sha256`. The checksum file contains the real value in the format Ant reads; never automatically "accept" a new binary by overwriting the checksum when verification fails.

Ant supports the `<checksum>` condition:

~~~xml
<property name="lib.dir" location="vendor/lib"/>

<target name="verify-library">
    <available file="${lib.dir}/commons-lang3-${commons.lang3.version}.jar"
               property="commons.jar.exists"/>
    <fail unless="commons.jar.exists"
          message="Thieu commons-lang3 da khoa."/>

    <condition property="commons.jar.sha256.ok">
        <checksum file="${lib.dir}/commons-lang3-${commons.lang3.version}.jar"
                  algorithm="SHA-256"
                  fileext=".sha256"/>
    </condition>
    <fail unless="commons.jar.sha256.ok"
          message="Checksum cua commons-lang3 khong khop."/>
</target>
~~~

The `.sha256` file must exist before the verify step and contain the exact digest (typically a single hex line following Ant's default pattern). Declare the classpath from the pinned dependency set:

~~~xml
<path id="compile.classpath">
    <pathelement
        location="${lib.dir}/commons-lang3-${commons.lang3.version}.jar"/>
</path>

<javac srcdir="src/main/java"
       destdir="build/classes"
       release="${jdk.release}"
       encoding="UTF-8"
       includeantruntime="false"
       classpathref="compile.classpath"/>
~~~

Be careful with `<fileset dir="lib" includes="**/*.jar"/>`: it can pull in extra JARs not listed in the manifest. If you must use a fileset, compare **both the filename set and the digests** against a lock file and fail if an unlisted JAR is present.

### Using Apache Ivy or Dynamic Resolution Mechanisms

If Ant uses Ivy to download dependencies, pinning only the directly declared list is still insufficient. A release build should:

1. Avoid `latest.integration`, open version ranges, and mutable `SNAPSHOT`s.
2. Pin all resolved **transitive dependencies**, classifiers, special artifacts, and per-file checksums.
3. Explicitly specify allowed repositories/resolvers, cache policies, and mirrors.
4. Verify the resolved artifact set against an approved lock/manifest; halt the build on drift.
5. Test rebuildability from a clean cache or a prepared offline environment to uncover hidden inputs.

If the resolution tool does not natively support immutable locking as required, you can generate a manifest from an approved resolution and write a verification step for the file list and digests; do not assume declaring a single version in `ivy.xml` automatically locks the entire dependency graph.

**Ant task libraries**, code generators, and build plugins must also be pinned just like application libraries. They affect the build output even if they are not packaged into the final artifact.

## 6. Pinning External Tools Invoked via `<exec>`

A command like the following pulls the `protoc` binary from `PATH` and depends on the machine running it:

~~~xml
<exec executable="protoc" failonerror="true">
    <arg value="--version"/>
</exec>
~~~

The controlled approach is to provision `protoc` for the exact OS/architecture from a checksum-verified artifact, then use an explicit path:

~~~xml
<property name="protoc.executable"
          location="tools/protoc/linux-x86_64/bin/protoc"/>

<target name="verify-protoc">
    <available file="${protoc.executable}"
               property="protoc.exists"/>
    <fail unless="protoc.exists"
          message="Thieu protoc theo manifest."/>

    <exec executable="${protoc.executable}"
          failonerror="true"
          outputproperty="protoc.actual">
        <arg value="--version"/>
    </exec>

    <condition property="protoc.version.ok">
        <equals arg1="${protoc.actual}"
                arg2="libprotoc ${protoc.version}"
                trim="true"/>
    </condition>
    <fail unless="protoc.version.ok"
          message="protoc khac phien ban da khoa."/>
</target>
~~~

This example is for Linux x86_64. On Windows or macOS, bootstrap must select the artifact for the appropriate platform. Checking `--version` catches version mismatches at runtime, while SHA-256 verifies the exact binary **before execution**. Two different binaries can print the exact same version string.

The same principle applies to `node`, `npm`, `git`, signing tools, generators, and archivers. Tools that have their own plugins must also have their plugins pinned, not just the main executable.

## 7. Project Wrapper to Eliminate Dependence on `PATH`

Ant does not have a built-in standard wrapper like the Gradle Wrapper. You can write a thin script that uses the bootstrapped, checksum-verified toolchain.

Example `scripts/antw.sh`:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

export JAVA_HOME="$repo_dir/.toolchains/jdk-17.0.12+7"
export ANT_HOME="$repo_dir/.toolchains/apache-ant-1.10.14"
unset CLASSPATH

exec "$ANT_HOME/bin/ant" \
  -nouserlib -noclasspath -noinput \
  -f "$repo_dir/build.xml" "$@"
~~~

Example `scripts/antw.ps1` for Windows:

~~~powershell
$repoDir = Split-Path -Parent $PSScriptRoot
$env:JAVA_HOME = Join-Path $repoDir '.toolchains\jdk-17.0.12+7'
$env:ANT_HOME = Join-Path $repoDir '.toolchains\apache-ant-1.10.14'

Remove-Item Env:CLASSPATH -ErrorAction SilentlyContinue

& (Join-Path $env:ANT_HOME 'bin\ant.bat') `
    -nouserlib -noclasspath -noinput `
    -f (Join-Path $repoDir 'build.xml') @args

exit $LASTEXITCODE
~~~

The paths in both examples are illustrative. In practice, use distributions appropriate for the operating system and place checksum pinning in the bootstrap step. Also keep versions consistent between the wrapper and the manifest, avoiding updating one place while missing another.

You can check the SHA-256 of a downloaded package using:

~~~bash
sha256sum apache-ant-1.10.14-bin.tar.gz
~~~

or PowerShell:

~~~powershell
(Get-FileHash -LiteralPath '.\apache-ant-1.10.14-bin.zip' -Algorithm SHA256).Hash
~~~

**You must automatically compare against the approved digest and halt if it differs**. Merely printing the digest to the console does not protect the build.

## 8. Creating a Verification Gate Before All Compilation Work

Main targets should depend on a verification gate so that no release path bypasses environment checks.

The following example shows how to wire the targets **defined in previous sections**; when using it, merge them into one complete `build.xml` without duplicate project or target declarations:

~~~xml
<target name="verify"
        depends="verify-ant,verify-jdk,verify-library,verify-protoc"/>

<target name="compile" depends="verify">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           release="${jdk.release}"
           encoding="UTF-8"
           includeantruntime="false"
           classpathref="compile.classpath"/>
</target>

<target name="package" depends="compile">
    <mkdir dir="dist"/>
    <jar destfile="dist/app.jar" basedir="build/classes"/>
</target>
~~~

Processing flow:

~~~mermaid
flowchart TD
    A["Load version manifest and checksums"] --> B["Bootstrap pinned Ant, JDK, JARs, and tools"]
    B --> C{"Valid bytes and environment?"}
    C -->|No| X["Stop: report input mismatch"]
    C -->|Yes| D["Run Ant verify-*"]
    D --> E{"Correct versions and classpath?"}
    E -->|No| X
    E -->|Yes| F["Generate code, compile, test, package"]
    F --> G["Save artifact SHA-256 and build metadata"]
~~~

For release builds, do not allow artifact-producing targets to bypass `verify`. Avoid mechanisms that auto-download the "latest version" inside a build target; if data must be fetched, use a pinned artifact ID and hash.

## 9. Remaining Factors That Can Break Reproducibility

Pinning Ant/JDK/JARs/tools is not enough if other inputs still vary:

| Factor | Example Impact | Control Direction |
|---|---|---|
| `ANT_OPTS`, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` | Injects unintended JVM flags, encoding, or agents | Define an environment variable policy and log only non-sensitive details |
| `CLASSPATH`, `ANT_HOME`, `PATH` | Selects different tasks, JDK, or executables | Wrapper and explicit classpaths |
| Locale, timezone, charset | Produces different text formatting, date/time, or sorting | Standardize locale/timezone; set encoding for all tasks reading/writing text |
| Dirty workspace | Files built from a previous run leak into output | Create a clean workspace and strictly define input/output directories |
| Repositories and caches | Reads a different binary with the same version or relies on stale cache | Pin digests and test bootstrapping from a clean cache |
| ZIP/JAR timestamps, file order | Same classes but different JAR SHA-256 | Normalize metadata, timestamps, and entry ordering |
| OS and architecture | Native libraries and tools have different bytes | Pin the build platform or normalize the outputs |
| Generated code | Generator embeds timestamps, paths, or dynamic versions | Fix generator inputs and make outputs deterministic |

For byte-for-byte reproducibility, `SOURCE_DATE_EPOCH` can be used as a unified timestamp **if each task/tool actually supports it or is configured to use that value**. Setting this variable alone does not automatically strip timestamps from JAR/ZIP archives. Manifests, signatures, entry order, and compiler output must also be controlled.

A program with identical behavior does not necessarily produce a JAR with the same hash. Functional equivalence and byte identity should be evaluated with two separate checks when release policy requires it.

## 10. Controlled Version Upgrade Procedure

1. **Plan the change:** document the component being upgraded, old/new versions, and rationale; check compatibility among Ant, JDK, Ant tasks, and the compiler.
2. **Acquire and verify binaries:** record the URL or artifact ID, SHA-256, vendor, and OS/architecture of every replaced package.
3. **Update synchronously:** update `versions.properties`, the bootstrap manifest, checksum sidecars, dependency locks, wrappers, and necessary paths in a single reviewable change.
4. **Build from a clean environment:** use the proper wrapper, remove local library interference, and restore dependencies from approved sources.
5. **Verify the result:** run the compiler, tests, code generators, and packaging; if byte reproducibility is required, compare artifact SHA-256 hashes from two clean builds.
6. **Preserve the audit trail:** commit lock files together and keep traceable logs and artifact hashes.

Do not allow practices such as merely renaming a folder from `jdk-17.0.11` to `jdk-17.0.12` without verifying the binary, or re-downloading a new JAR and overwriting the checksum without review. When changing the major JDK version, the current Ant and task versions may also need corresponding upgrades; do not infer compatibility solely from the application's Java release.

### Common Diagnostic Scenarios

| Symptom | Likely Cause to Check |
|---|---|
| Works on personal machine, CI reports `taskdef not found` | Task JAR is being loaded from local Ant libraries |
| `Unsupported class file major version` error | Ant JVM or compiler is incompatible with task/library bytecode |
| Code accidentally uses newer Java APIs | `release` was not specified, or compiler is not the pinned version |
| Intermittent `ClassNotFoundException` | Classpath altered, missing transitive JAR, or JAR digest mismatch |
| `protoc` generates different files on CI | Executable found via `PATH` or toolchain differs in OS/version |
| Two functionally identical JARs have different SHA-256 | Timestamps, ZIP metadata, file order, manifest, or different compiler |
| Build succeeds only with a warm cache | Dependencies are unpinned or download source/resolver config lacks clarity |

## 11. Recording Evidence for Every Official Build

A reproducible build needs enough information for others to restore the **exact inputs**:

~~~text
Source commit: <specific Git commit>
Build: <target, allowed parameters, status>
Ant: <version, distribution checksum>
JDK: <vendor, runtime version, OS/architecture, checksum>
Java release: <compilation target value>
Libraries: <list of resolved dependencies and SHA-256 per artifact>
Ant tasks: <version, task JAR SHA-256>
External tools: <binary, version, OS/architecture, SHA-256>
Environment: <image digest or toolchain manifest>
Output: <artifact name, SHA-256>
~~~

If saving logs automatically, strip tokens, passwords, and sensitive data from the logs. A machine-readable manifest can be packaged alongside the artifact or stored in the release system for later traceability.

When properly controlled, the engineering team can answer five questions: **Which Ant ran? Which JDK compiled? Which JARs and binaries were actually used? Did they match approved checksums? How can the same inputs be reconstructed on a clean machine?** Automated verification gates turn those answers into verifiable evidence rather than relying on individual machine setups.
