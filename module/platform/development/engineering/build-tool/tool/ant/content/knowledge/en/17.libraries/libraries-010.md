# Pinning Versions and Preparing Libraries for Offline Builds

An Ant build can run reliably only when the libraries it requires are clearly defined and already available in the build environment. If a build fetches the latest dependencies from the Internet on every run, results can change whenever server versions change, networks fail, or a repository becomes unreachable.

A reliable approach is to pin the version of every dependency, record the library list with verification data, prepare all required files before going offline, and configure the build to use only locally available components. That way, the same source code can be built on developer machines, CI servers, or restricted-network environments with predictable results.

In Apache Ant, core Ant itself does not automatically resolve and download application dependencies like a dependency manager. Build files typically declare classpaths from JARs already on disk. If a project integrates Apache Ivy or another resolver tool, downloading and caching are handled by that tool. You must explicitly design both the dependency preparation step and the offline build step.

## 1. Why Must Library Versions Be Pinned?

A Java application typically depends on multiple external libraries: logging, JSON processing, database connectivity, test frameworks, or specialized APIs. Each library may have many versions, and different versions are not necessarily compatible with one another.

If a build uses unpinned version names or grabs arbitrary JARs from a directory, the following problems can arise:

- A build passes today and fails tomorrow because a repository published a new version.
- An updated library changes an API or runtime behavior.
- Two libraries depend on different versions of the same underlying library.
- A developer's machine has a newer JAR than CI, yielding different outcomes.
- An offline environment cannot fetch missing dependencies.
- A JAR file is replaced without the build detecting it.

Pinning versions means explicitly recording the exact version chosen by the project and using the corresponding file. For example:

| Unpinned | Pinned |
|---|---|
| `commons-lang3.jar` of unknown version | `commons-lang3-3.14.0.jar` |
| `junit.jar` varying by machine | `junit-4.13.2.jar` |
| Fetching latest from repository | Recording approved coordinates, version, and checksum |
| Including every JAR in a directory | Explicitly declaring each required JAR |

Versioned filenames help humans identify dependencies, yet filenames alone do not prove the contents inside are valid. Combine them with SHA-256 checksums and a dependency list managed alongside source code.

## 2. Identifying All Project Dependencies

### 2.1. Distinguishing Direct and Transitive Dependencies

A direct dependency is a library the project actively uses. A transitive dependency is another library required by a direct dependency.

Example:

~~~text
Application
  |
  +-- JSON library
  |      |
  |      +-- annotations library
  |
  +-- logging API library
         |
         +-- logging implementation
~~~

If only the JSON library and logging API are copied while transitive dependencies are omitted, the application may compile yet fail at runtime. Therefore, the offline inventory must include every library required for each phase, not just the JARs imported directly in source code.

For each dependency, record:

- Library name and version.
- Download source, such as an internal repository or approved artifact store.
- Exact JAR filename.
- Required transitive dependencies.
- Scope of usage: compile, runtime, test, or build tooling.
- SHA-256 checksum.
- License terms or distribution notices if required by the project.

### 2.2. Separating Dependencies by Purpose

Do not lump every JAR into a single classpath. A simple structure:

~~~text
my-ant-project/
├── build.xml
├── config/
│   └── dependencies.lock.properties
├── lib/
│   ├── compile/
│   │   └── commons-lang3-3.14.0.jar
│   ├── runtime/
│   │   └── logging-implementation-1.0.0.jar
│   └── test/
│       └── junit-4.13.2.jar
├── src/
│   ├── main/java/
│   └── test/java/
└── build/
~~~

Meaning:

- `lib/compile`: libraries needed to compile source code.
- `lib/runtime`: libraries needed when running the application.
- `lib/test`: libraries used only to compile or run tests.
- `config/dependencies.lock.properties`: locked list of versions, filenames, and checksums.

A library may be needed at both compile and runtime. When so, include it in the corresponding classpaths. Do not put JUnit or test tools into the application artifact simply because they live under a shared `lib` folder.

## 3. Creating a Pinned Dependency List

### 3.1. Using a Project-Managed Lock File

In a pure Ant build, filenames and checksums can be stored in a properties file. Example `config/dependencies.lock.properties`:

~~~properties
commons.lang.jar=commons-lang3-3.14.0.jar
commons.lang.sha256=PASTE_APPROVED_64_HEX_SHA256_HERE

junit.jar=junit-4.13.2.jar
junit.sha256=PASTE_APPROVED_64_HEX_SHA256_HERE
~~~

The SHA-256 values in the example are placeholders, not real checksums. Before use, replace them with digests taken from artifacts verified through a trusted source. The build below will fail if checksums do not match.

The lock file should be reviewed and version-controlled alongside source code. When upgrading a library, update the version, filename, checksum, and related transitive dependencies in the same change. Never update a JAR file alone while leaving the dependency list outdated.

### 3.2. Avoiding Generic Filenames

Avoid renaming JARs to `library.jar`, `common.jar`, or `latest.jar`. Generic names erase version traceability and make it harder to detect when a library is replaced.

Filenames should reflect the artifact and version. If a vendor distributes a file without a version in its name, store the corresponding metadata in the lock file and verify its checksum. Do not rely on directory names to infer versions.

### 3.3. Recording Transitive Dependencies Too

A complete lock file should list every required JAR, including transitive dependencies. Example:

~~~properties
json.api.jar=json-api-2.1.0.jar
json.api.sha256=...

annotations.jar=annotations-24.1.0.jar
annotations.sha256=...

logging.api.jar=logging-api-1.0.0.jar
logging.api.sha256=...
~~~

The `...` indicates sections to fill in within illustrative documentation. In a real project, use full, verified SHA-256 digests. Do not leave missing values in lock files for release builds.

If using a dependency management tool, save the corresponding lock/descriptor files and ensure all transitive dependencies resolve to specific versions. Pinning only direct dependencies while letting transitive dependencies float can still produce differing results across builds.

## 4. Declaring Classpaths with Specific JAR Names

Ant supports the `path` data type to group paths. You can load the lock file and declare classpaths explicitly:

~~~xml
<project name="offline-build" default="compile" basedir=".">

    <property name="lib.dir" location="${basedir}/lib" />
    <property name="build.dir" location="${basedir}/build" />
    <property name="classes.dir" location="${build.dir}/classes" />

    <property file="${basedir}/config/dependencies.lock.properties" />

    <path id="application.compile.classpath">
        <pathelement location="${lib.dir}/compile/${commons.lang.jar}" />
    </path>

    <target name="compile">
        <mkdir dir="${classes.dir}" />

        <javac srcdir="${basedir}/src/main/java"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="application.compile.classpath" />
        </javac>
    </target>

</project>
~~~

The build file references JAR names pinned in the lock file. When upgrading a version, simply update the lock file once the new dependency is approved and staged in the `lib` directory.

For critical classpaths, declare each JAR using `pathelement` rather than matching everything with `*.jar`. Wildcards can inadvertently pull stale JARs, duplicate JARs, or unapproved JARs onto the classpath. Classpath ordering can also affect which class gets loaded when multiple JARs contain the same class.

Example paths separating compile and test:

~~~xml
<path id="application.compile.classpath">
    <pathelement location="${lib.dir}/compile/commons-lang3-3.14.0.jar" />
</path>

<path id="test.compile.classpath">
    <path refid="application.compile.classpath" />
    <pathelement location="${lib.dir}/test/junit-4.13.2.jar" />
</path>
~~~

This configuration merely illustrates how to split classpaths. Replace the JAR list with the exact dependencies used by your project.

## 5. Checking Library Existence Before Building

An offline build should detect missing dependencies immediately at the start, rather than waiting for the compiler to report missing packages or classes.

The `available` task can check that a file exists on disk:

~~~xml
<target name="verify-library-files">
    <available file="${lib.dir}/compile/${commons.lang.jar}"
               type="file"
               property="commons.lang.present" />

    <fail unless="commons.lang.present"
          message="Missing library: ${commons.lang.jar}" />
</target>
~~~

Then the compile target can depend on the check step:

~~~xml
<target name="compile" depends="verify-library-files">
    <mkdir dir="${classes.dir}" />
    <javac srcdir="${basedir}/src/main/java"
           destdir="${classes.dir}"
           includeantruntime="false">
        <classpath refid="application.compile.classpath" />
    </javac>
</target>
~~~

This produces a clear error when a JAR is missing. With many dependencies, check each file or group checks into a dedicated verification target reporting specific messages per library.

## 6. Verifying Integrity with SHA-256

### 6.1. Why Checksums Are Needed

A checksum is a fingerprint computed from a file's contents. If a JAR is replaced, partially downloaded, or corrupted during copying, its checksum will normally differ from the recorded value.

SHA-256 is well suited for checking artifact integrity. It does not prove who published an artifact if the digest came from the same untrusted source. Obtain artifacts and checksums from approved sources, verify vendor signatures or authenticated metadata where available, and record approved digests in the lock file.

### 6.2. Computing Checksums Using OS Tools

On Windows PowerShell:

~~~powershell
Get-FileHash .\lib\compile\commons-lang3-3.14.0.jar -Algorithm SHA256
~~~

On Linux:

~~~bash
sha256sum lib/compile/commons-lang3-3.14.0.jar
~~~

On macOS:

~~~bash
shasum -a 256 lib/compile/commons-lang3-3.14.0.jar
~~~

The output is a 64-character hex string for SHA-256. Save the verified value in the lock file and review changes alongside library upgrades.

### 6.3. Checking Checksums Directly in Ant

Ant provides the `checksum` task to compute a file's digest. Example:

~~~xml
<target name="verify-commons-lang">
    <available file="${lib.dir}/compile/${commons.lang.jar}"
               type="file"
               property="commons.lang.present" />

    <fail unless="commons.lang.present"
          message="Missing ${commons.lang.jar}" />

    <checksum file="${lib.dir}/compile/${commons.lang.jar}"
              algorithm="SHA-256"
              property="commons.lang.actual.sha256" />

    <condition property="commons.lang.checksum.valid">
        <equals arg1="${commons.lang.actual.sha256}"
                arg2="${commons.lang.sha256}" />
    </condition>

    <fail unless="commons.lang.checksum.valid"
          message="SHA-256 mismatch for ${commons.lang.jar}" />
</target>
~~~

In this example, `commons.lang.sha256` comes from the lock file and `commons.lang.actual.sha256` is computed by Ant from the JAR on disk. If the two values do not match, the build stops.

Place checksum verification before compile, test, and package. When there are multiple JARs, repeat checks for each artifact or create dedicated verification targets so error messages pinpoint which file failed.

### 6.4. Never Auto-Accept New Checksums

When a checksum mismatches, do not automatically recompute the new digest and overwrite the lock file to let the build proceed. Doing so could legitimize an unintended binary replacement.

The proper upgrade workflow is:

1. Identify the dependency version to change.
2. Obtain the artifact from an approved source.
3. Verify provenance and checksum.
4. Update the filename, version, digest, and related dependencies.
5. Review the lock file changes.
6. Run the build in an offline environment to verify the bundle is complete.

## 7. Preparing Libraries for Offline Environments

### 7.1. Building a Complete Dependency Bundle

Before moving a build into an environment without Internet access, prepare a bundle containing:

- All compile JARs.
- All runtime JARs.
- All test JARs if tests must run offline.
- Transitive dependencies for every group.
- Custom Ant task libraries or compiler adapters if required by the build.
- Lock file containing versions, artifact names, and checksums.
- Provenance and license documentation per project policy.

Bundle example:

~~~text
offline-build-bundle/
├── lib/
│   ├── compile/
│   │   ├── commons-lang3-3.14.0.jar
│   │   └── annotations-24.1.0.jar
│   ├── runtime/
│   │   └── logging-implementation-1.0.0.jar
│   └── test/
│       └── junit-4.13.2.jar
├── ant-tools/
│   └── custom-ant-task.jar
├── config/
│   └── dependencies.lock.properties
└── README-offline.md
~~~

Names and versions in the example illustrate layout only. Real bundles must contain the exact artifacts and versions used by your project.

### 7.2. Sourcing Dependencies from Controlled Locations

Libraries can be prepared using one of these approaches:

- Store approved JARs in the project repository if repository policy permits.
- Download from an internal artifact repository before transferring the bundle to an offline environment.
- Create a versioned, checksummed dependency package and store it in an internal artifact repository.
- Use a dependency resolver's cache after verifying that the cache contains all required artifacts.

Do not copy a `lib` directory from a developer machine with unknown history. That machine may hold experimental JARs, snapshots, or old dependencies not declared by the build file.

### 7.3. Distinguishing Application Libraries from Ant Libraries

The Ant runtime itself may require libraries to load custom tasks or extensions. Those libraries are not necessarily application dependencies.

For example, `-lib` adds a JAR or directory to Ant's classpath:

~~~text
ant -lib ant-tools/custom-ant-task.jar offline-build
~~~

The `-lib` option lets Ant load tasks or extensions. It does not automatically add the JAR to the application's runtime classpath and does not replace `<classpath>` elements inside `javac` or `java` tasks.

When assembling an offline bundle, categorize separately:

- Ant distribution and custom task libraries.
- JDK/compiler.
- Application compile/runtime libraries.
- Test framework and test libraries.
- OS tools invoked by build scripts.

If a custom task JAR is missing, Ant may fail to parse the build file even if all application libraries are present.

## 8. Pinning Ant, JDK, and Build Tools as Well

Application libraries are not the only factor affecting build outcomes. Identify the versions of:

- Apache Ant.
- The JDK running Ant.
- The JDK compiler if `javac` forks to a separate executable.
- Compiler adapters or custom Ant tasks.
- Test runners.
- Native tools invoked via `<exec>`, scripts, or other tasks.
- Operating system or runner image/container if strict reproducibility is required.

Record versions using:

~~~text
ant -version
java -version
javac -version
ant -diagnostics
~~~

If `fork="true"` and `javac` specifies an `executable` attribute, verify the specified compiler executable directly. When using an in-process compiler, the JDK launching Ant determines which compiler is loaded.

Plain Ant does not provide a universal command to download all dependencies, nor a global `-offline` flag guaranteeing no task accesses the network. Offline builds must be designed so targets do not invoke remote download steps. If the project uses Ivy or another resolver, configure that tool's own offline/cache mode and confirm all dependencies are present locally.

## 9. Avoiding Dependency Downloads in Offline Build Targets

A build file can accidentally access the network through tasks or scripts such as:

- Tasks downloading files from URLs.
- Shell or PowerShell scripts calling curl, wget, or APIs.
- Dependency resolvers configured to resolve against remote repositories.
- Custom tasks fetching remote data or plugins.
- Build steps calling external services for schemas, code generators, or metadata.

In offline mode, remove these steps from the build flow or replace them with pre-prepared artifacts. Never let a compile target automatically download a missing JAR, as the build is then no longer truly offline.

You can clearly separate dependency preparation targets from build targets:

~~~xml
<target name="prepare-dependencies">
    <!-- Run only in environments with artifact repository access. -->
    <!-- Download/copy approved dependencies into lib directory. -->
</target>

<target name="verify-offline-dependencies">
    <!-- Only check local files and checksums already present on disk. -->
</target>

<target name="offline-build" depends="verify-offline-dependencies">
    <antcall target="compile" />
    <antcall target="test" />
    <antcall target="package" />
</target>
~~~

The comments above indicate where preparation belongs, not live download tasks. The `offline-build` target should only verify and consume local files. When using `antcall`, ensure called targets do not silently trigger dependency download steps.

Another organization uses a separate build file for preparing dependencies and a main build file for compile/test/package. Either way, maintain a clear boundary so operators know which steps require network access.

## 10. Testing Offline Builds in a Clean Environment

A build succeeding on a long-lived workstation does not prove the dependency bundle is complete. That machine might be picking up JARs from a personal cache, Ant lib, an IDE, or an unpackaged local repository.

Validation should be performed in a clean workspace:

1. Create a fresh workspace from source code and the released dependency bundle.
2. Install the exact specified Ant and JDK versions.
3. Do not use personal caches or lib directories outside the bundle.
4. Disconnect the network or run in an environment with no route to external repositories.
5. Run the dependency verification target and verify checksums.
6. Run compile, test, and package.
7. Archive logs, tool versions, and build outputs alongside artifacts.

Example:

~~~text
ant -version
java -version
javac -version
ant verify-offline-dependencies
ant clean offline-build
~~~

Target names in the example must be defined in your project's build file. If the `clean` target deletes outputs, make sure it deletes only project-managed build directories and never deletes the dependency bundle.

Do not simply disable the network after a build has already succeeded once in the same workspace. Caches or prior outputs can mask missing dependencies. A clean workspace confirms the build truly relies only on packaged inputs.

## 11. Managing Version Updates

Pinning dependencies does not mean never upgrading. It means every version change is intentional and traceable.

When upgrading a library:

1. Review release notes and minimum Java requirements for the new version.
2. Check compatibility with related dependencies.
3. Fetch the exact artifact from an approved source.
4. Verify checksum or signature.
5. Update the lock file and bundle directories.
6. Run tests, verify runtime behavior, and test offline builds.
7. Record the upgrade rationale and old/new versions in the commit or changelog.

Avoid dynamic names like `latest`, `RELEASE`, or unlocked snapshots for builds requiring reproducibility. If snapshots must be used during development, keep them separate from release configurations and never treat snapshots as pinned dependencies.

### 11.1. Avoiding Version Conflicts

Two libraries may depend on two different versions of the same artifact. If both JARs end up on the classpath, loading order can cause one version to shadow the other.

Do not resolve conflicts by dumping all JARs into one folder and using `*.jar`. Determine the dependency graph, pick a compatible version, remove duplicates, and declare classpaths intentionally.

### 11.2. Keeping a Change History

You can maintain a table in dependency documentation:

| Artifact | Old Version | New Version | Reason |
|---|---|---|---|
| commons-lang3 | 3.13.0 | 3.14.0 | Verified bug-fix release |
| junit | 4.13.1 | 4.13.2 | Patch update |
| logging implementation | 1.0.0 | 1.1.0 | Updated per application requirements |

Values in the table are illustrative. Record your project's actual history and link changes to the corresponding commit or release.

## 12. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Offline build reports missing class or package | Missing direct JAR or transitive dependency | Add the dependency to the bundle and lock file |
| Build works only on developer machine | Machine has cached or external JARs outside the bundle | Test in a clean workspace and remove external classpaths |
| Checksum mismatch | JAR was replaced, download corrupted, or lock file not updated | Verify artifact provenance; update digest only after approval |
| Runs yet throws NoClassDefFoundError | Runtime dependency unpackaged or missing from runtime classpath | Check application runtime classpath and release bundle |
| Ant does not recognize custom task | JAR missing from Ant runtime classpath | Supply custom task library and configure `-lib` or taskdef |
| Library version on CI differs from local | Using wildcards, generic filenames, or differing dependency configs | Use explicit artifact names and a unified lock file |
| Duplicate class errors or unstable behavior | Multiple versions present on the classpath | Remove duplicates, pick one version, and declare explicit order |
| Build still accesses the Internet | A target, script, or resolver still resolves remotely | Separate download steps from offline build and test disconnected |
| Tests do not run offline | JUnit or test runner dependencies unprepared | Add all test dependencies and corresponding Ant tasks |
| Build uses unexpected compiler version | Inconsistent JAVA_HOME, PATH, or forked executable | Specify JDK explicitly and check actual compiler |
| Bundle lacks license metadata | JARs copied without saving distribution info | Add licenses, notices, and artifact provenance per project policy |

## 13. Sample Workflow for an Offline Ant Project

A practical workflow can be split into two phases.

**Online preparation phase:**

1. Identify direct and transitive dependencies.
2. Select compatible versions and record them in the lock file.
3. Fetch JARs from approved repositories.
4. Verify checksums/signatures and record metadata.
5. Place JARs into the appropriate compile/runtime/test directories.
6. Package the bundle along with Ant/JDK versions or required toolchain installation instructions.

**Offline build phase:**

1. Obtain source code and the prepared dependency bundle.
2. Install the exact Ant and JDK versions.
3. Verify every JAR exists and checksums match.
4. Run compile, test, and package without remote resolution.
5. Store logs and artifacts for traceability.

Diagram:

~~~text
Online environment
    |
    +-- Select dependency versions
    |
    +-- Fetch artifacts from approved source
    |
    +-- Verify checksums / signatures
    |
    +-- Produce lock file and dependency bundle
              |
              v
       Offline environment
              |
              +-- Obtain source code + bundle
              |
              +-- Verify Ant/JDK
              |
              +-- Verify files and checksums
              |
              +-- Compile
              |
              +-- Test
              |
              +-- Package
~~~

This separation ensures dependency updates occur in a controlled step. Offline builds consume only pre-prepared and verified artifacts.

## 14. Maintenance Principles

- Pin specific versions for all direct and transitive libraries.
- Store artifact names, provenance, scope, and checksums in a lock file.
- Separate compile, runtime, test, and Ant task libraries.
- Declare classpaths with explicit JAR names, avoiding uncontrolled wildcards.
- Verify SHA-256 before compiling or packaging.
- Never auto-accept new checksums when a mismatch is detected.
- Prepare JDK, Ant, custom tasks, and required native tools in addition to application JARs.
- Separate dependency download steps from offline build targets.
- Do not assume core Ant has a global offline flag or automatic dependency management.
- Test in a clean workspace with networking disconnected.
- Review every dependency upgrade alongside its lock file and license metadata.

A reliable offline Ant build requires complete inputs, exact knowledge of versions in use, and content verification before execution. When dependencies are locked, stored, and verified clearly, builds depend far less on network access, personal caches, and external repository state.