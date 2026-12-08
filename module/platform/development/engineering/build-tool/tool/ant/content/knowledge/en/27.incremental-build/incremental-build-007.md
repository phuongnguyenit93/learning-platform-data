# Using Checksums When Timestamps Do Not Reflect Content Changes

In an incremental build, Apache Ant often compares modification times of source files and output files to decide whether a step needs to re-run. This approach is fast and works well for most projects. However, a timestamp only shows when the filesystem recorded a modification time for a file; it does not prove whether the file's content actually changed.

There are cases where content changed while the timestamp stayed the same, or the timestamp changed even though the content did not. In those situations, time-based decisions may skip a change that requires rebuilding or run redundant builds. To compare content directly, you can use a **checksum**: a hash value computed from the bytes of a file.

Ant provides the `<checksum>` task to compute checksums for a single file or a set of files. By saving the checksum from a previous build and comparing it against the current checksum, the build file can determine whether input content changed, even when timestamps do not accurately reflect changes.

After this lesson, you can:

- Understand the limitations of timestamp checks in incremental builds.
- Distinguish timestamps, checksums, and checksum sidecars.
- Compute checksums using Ant's `<checksum>` task.
- Persist digests across builds and compare against current contents.
- Re-run targets only when input content changes or outputs are missing.
- Compute checksums for multiple files using FileSet and `totalproperty`.
- Combine checksums with properties, conditions, and `unless` targets.
- Verify artifact integrity using checksum files.
- Weigh I/O overhead, input scope, and parameters affecting build results.

## 1. Timestamps in Incremental Builds

An incremental build re-runs only steps whose inputs changed or whose outputs are no longer valid. Instead of compiling and packaging everything on every run, the build tool checks input status to skip unnecessary work.

A common rule is comparing timestamps of source and target:

```text
source.java  --newer than-->  source.class
     |                             |
     +------- needs compile -------+
```

If the source file is newer than the `.class` file, the compiler may need to run again. If the `.class` file is newer or has the same timestamp, the tool can treat the output as still valid.

In Ant, many tasks and datatypes use timestamps to decide work. For example:

- `<javac>` recompiles only classes deemed to need updating.
- `<uptodate>` sets a property if target files are up to date relative to sources.
- `<copy>` can skip destination files newer than the source, depending on attributes and configuration.
- Targets can be conditioned on properties derived from file state.

Timestamps are an efficient signal, but they are not content fingerprints.

## 2. Why Might Timestamps Not Reflect Content Changes?

Timestamps are normally taken from filesystem metadata. They can be preserved, rounded, or modified by tools other than the application that edited the content.

### 2.1. Content changes while timestamp is preserved

Some file copying or restoration tools have options to preserve modification times. For example:

1. File `config.properties` has timestamp 10:00.
2. A tool writes new content into the file while keeping timestamp 10:00.
3. The incremental build compares timestamps against the output.
4. Because the timestamp did not change, the build may assume the input is unchanged and skip the step that needed to re-run.

As a result, the output no longer matches the current source content.

### 2.2. Low timestamp granularity

Some filesystems or storage environments have coarse time resolution. Two writes very close together may be saved with the same timestamp, or timestamps may be rounded to units larger than actual precision.

For example, if timestamps only distinguish two-second intervals, two content versions written within that interval can share the same modification time. A build relying on time comparisons may miss the change.

### 2.3. Unsynchronized clocks across machines

When sources and outputs reside on different machines or filesystems, clocks may drift. A freshly updated file can carry a timestamp earlier than the output because the machine creating it has a slower clock.

This commonly occurs in distributed build environments, network shared folders, synchronized caches, or artifacts extracted from another machine.

### 2.4. Timestamp changes while content is unchanged

Conversely, a copy, checkout, or archive extraction may assign a new timestamp to a file even though its content bytes are identical to before. A time-based build may re-run an expensive step even though actual inputs did not change.

### 2.5. Output regenerated with identical content

A tool may rewrite an output file with identical content but a new timestamp. The next build may have to check or regenerate more outputs than necessary, depending on the task's incremental mechanism.

### 2.6. Comparison Table

| Scenario | Timestamp | Content | Risk to Incremental Build |
|---|---|---|---|
| Normal file edit | Changes | Changes | Usually detected. |
| Content edited while restoring timestamp | Unchanged | Changes | May skip a step that needed to re-run. |
| Two writes within the same time resolution | May match | Changes | May miss the change. |
| Source machine clock behind output machine | May be earlier | Changes | May treat input as not newer. |
| Copy preserving timestamp | Unchanged | May change | May skip the change. |
| Touch or re-extract identical bytes | Changes | Unchanged | May run redundant builds. |

## 3. What Is a Checksum?

A checksum is a value computed from a file's byte content using an algorithm. With the same algorithm, the same sequence of bytes produces the same digest. When content changes, the digest is virtually guaranteed to change for strong hashing algorithms such as SHA-256.

Illustrative example:

```text
Content A:  app.mode=development
SHA-256:    4d... (illustrative digest)

Content B:  app.mode=production
SHA-256:    a8... (illustrative digest)
```

Two contents can share the same timestamp yet have different checksums because their input bytes differ.

### 3.1. Checksum vs. Timestamp

| Characteristic | Timestamp | Checksum |
|---|---|---|
| Based on | Modification time metadata. | Content bytes. |
| Detects content change when timestamp preserved | Unreliable. | Can detect. |
| Detects timestamp change when content identical | No; usually treated as newer. | Digest remains identical. |
| Inspection cost | Low, mostly reading metadata. | Must read content and compute digest. |
| Suitable for | Normal builds, fast checks. | Inputs with unreliable timestamps or needing content verification. |

Checksums do not necessarily replace all timestamp checks. A build can use timestamps for fast screening and checksums for critical inputs or steps where timestamps are not reliable enough.

### 3.2. Hashing algorithms

Ant `<checksum>` uses algorithms supported by Java's `MessageDigest`. The `algorithm` attribute specifies the algorithm.

Example:

```xml
<checksum file="src/config/app.properties"
          algorithm="SHA-256"
          property="app.config.digest" />
```

Commonly used algorithms include:

- `MD5`
- `SHA-1`
- `SHA-256`
- Other algorithms if supported by the current JDK and providers.

Ant may default to MD5 if no algorithm is specified. For new builds, explicitly specify `SHA-256` to avoid relying on defaults and to use an algorithm with stronger collision resistance.

Checksums in this lesson are used to detect content changes and verify integrity. They do not prove who created a file. When artifact provenance authentication is required, use digital signatures or an appropriate artifact verification mechanism.

## 4. Ant's `<checksum>` Task

The `<checksum>` task computes digests for a file or a set of files. Results can be written to a checksum file, stored in a property, or used to verify an existing checksum.

### 4.1. Computing a checksum and writing to a file

Example:

```xml
<checksum file="build/dist/sample-app.jar"
          algorithm="SHA-256"
          fileext=".sha256" />
```

Ant computes the JAR's checksum and writes the result to a sidecar file next to the artifact. With the configuration above, the sidecar name is formed by appending the `.sha256` extension to the source file name, according to the task's rules.

The checksum sidecar can be stored alongside the artifact so recipients can verify it after downloading or copying.

### 4.2. Storing the checksum in a property

If you only need the digest within the current build run, use the `property` attribute:

```xml
<checksum file="src/config/app.properties"
          algorithm="SHA-256"
          property="current.config.digest" />

<echo message="Current digest: ${current.config.digest}" />
```

Ant sets the `current.config.digest` property to the computed digest value. This property exists only during the current Ant execution; it is not automatically persisted for comparison in a future build.

To use checksums for incremental builds across multiple runs, persist the digest to a state file or another durable cache mechanism and read it back on the next run.

### 4.3. Verifying a checksum sidecar with `verifyproperty`

The `<checksum>` task can also check whether a source file matches an existing checksum sidecar:

```xml
<checksum file="build/dist/sample-app.jar"
          algorithm="SHA-256"
          fileext=".sha256"
          verifyproperty="artifact.checksum.valid" />
```

`verifyproperty` is the property name where Ant stores the verification result. The value indicates whether the current checksum matches the sidecar. This attribute is for verification mode; do not combine it with `property` in the same task invocation.

You can halt the build if verification fails:

```xml
<checksum file="build/dist/sample-app.jar"
          algorithm="SHA-256"
          fileext=".sha256"
          verifyproperty="artifact.checksum.valid" />

<condition property="artifact.checksum.invalid">
    <equals arg1="${artifact.checksum.valid}" arg2="false" />
</condition>

<fail if="artifact.checksum.invalid"
      message="Artifact checksum verification failed" />
```

`fail` stops the build if the invalid property is set. Ensure the sidecar was created or fetched before the verification step.

### 4.4. Useful attributes

| Attribute | Purpose |
|---|---|
| `file` | Single file to compute or verify checksum for. |
| `todir` | Destination directory containing checksum sidecars when processing files/filesets. |
| `algorithm` | Hash algorithm, e.g., `SHA-256`. |
| `fileext` | File extension for checksum files. |
| `property` | Property receiving the computed file digest. |
| `verifyproperty` | Property receiving the sidecar verification result. |
| `totalproperty` | Property receiving the combined checksum of the selected file set. |
| `forceOverwrite` | Controls rewriting checksum files when the task might skip due to timestamps. |
| `readbuffersize` | Read buffer size when computing checksums. |

The `property` and `verifyproperty` attributes serve two different modes. Choose the mode matching your goal: obtaining a digest for comparison, or verifying an existing sidecar.

## 5. Persisting Digests Across Builds

For checksums to help decide whether a rebuild is needed, there must be a place to store the digest from the last successful run.

A simple state file can store the digest:

```text
build/state/app-properties.sha256
```

On the next run, the build file reads the old digest, computes the current digest, and compares the two values.

```text
                 input file
                     |
                     v
              current SHA-256
                     |
                     v
            compare with old digest
                     |
            +--------+--------+
            |                 |
          equal           different
            |                 |
            v                 v
          skip            re-run task
                              |
                              v
                       save new digest
```

Key point: the checksum task computes digests, but does not automatically remember the digest from the previous build if you only use `property`. The build file must save state and read it back on subsequent runs.

## 6. Example: Checksum-Based Incremental Build for One File

Suppose a project copies a configuration file into a `generated` directory. When source timestamps are unreliable, we want to re-copy only when content bytes change or the output does not exist yet.

### 6.1. Directory structure

```text
checksum-demo/
├── build.xml
├── src/
│   └── config.properties
└── build/
    ├── generated/
    └── state/
        └── config.sha256
```

Source file `src/config.properties`:

```properties
app.name=SampleApp
app.environment=development
```

### 6.2. Build file

```xml
<project name="checksum-demo" default="generate-config" basedir=".">
    <property name="input.file" location="src/config.properties" />
    <property name="generated.dir" location="build/generated" />
    <property name="generated.file" location="${generated.dir}/config.properties" />
    <property name="state.dir" location="build/state" />
    <property name="state.file" location="${state.dir}/config.sha256" />

    <target name="check-config">
        <available file="${state.file}" property="state.exists" />
        <available file="${generated.file}" property="output.exists" />

        <loadfile property="previous.digest"
                  srcFile="${state.file}"
                  failonerror="false" />

        <checksum file="${input.file}"
                  algorithm="SHA-256"
                  property="current.digest" />

        <condition property="config.unchanged">
            <and>
                <isset property="state.exists" />
                <isset property="output.exists" />
                <isset property="previous.digest" />
                <equals arg1="${current.digest}"
                        arg2="${previous.digest}"
                        trim="true" />
            </and>
        </condition>
    </target>

    <target name="generate-config"
            depends="check-config"
            unless="config.unchanged">
        <mkdir dir="${generated.dir}" />
        <mkdir dir="${state.dir}" />

        <copy file="${input.file}"
              tofile="${generated.file}"
              overwrite="true" />

        <!-- Write digest only after the output-generation step succeeds. -->
        <echo file="${state.file}" message="${current.digest}" />
        <echo message="Configuration copied because content changed or output was missing." />
    </target>
</project>
```

### 6.3. Processing flow explanation

Target `check-config` performs the following steps:

1. Checks whether the state digest file exists.
2. Checks whether the output file exists.
3. Reads the digest from the previous run using `<loadfile>`.
4. Computes the current digest of the source using `<checksum>`.
5. Sets `config.unchanged` only when the old state, output, and previous digest all exist and the two digests match.

Target `generate-config` depends on `check-config`. If `config.unchanged` is set, the `unless` attribute causes the target to be skipped. If the property is unset, Ant runs the `copy` task and writes the current digest to the state file.

Writing the digest after copying succeeds is critical. If the new state were written before generating the output, a mid-step failure could make the next build think the content had been processed successfully even though the output is incomplete.

### 6.4. Behavior across runs

| Scenario | Previous Digest | Current Digest | Output | Result |
|---|---|---|---|---|
| First run | Absent | Computed | Absent | Runs copy and saves digest. |
| Unchanged content | Present | Matches old digest | Present | Skips output-generation target. |
| Content changed, timestamp preserved | Present | Differs from old digest | Present | Re-runs copy and updates digest. |
| Timestamp changed, identical bytes | Present | Matches old digest | Present | Skips copy. |
| Output deleted | Present | Matches old digest | Absent | Re-runs copy. |
| State file deleted | Absent | Computed | May exist | Runs copy and recreates state. |

In the example, `<loadfile failonerror="false">` lets the first build proceed when the state file does not exist yet. If the source file does not exist, `<checksum>` still raises an error because it cannot compute a digest for a required input.

### 6.5. Ant properties and state across runs

`current.digest`, `previous.digest`, and `config.unchanged` are properties of a single Ant run. They do not persist automatically after the Ant process terminates.

Only the file `build/state/config.sha256` remains on disk for the next run to read. If the `clean` target deletes all of `build`, the checksum state is also deleted and the next build will reprocess the inputs.

If you want to preserve incremental state across `clean`, place the state cache in a separate location and delete it only via a dedicated cache-cleaning target. However, keeping state after deleting outputs may offer little benefit because the output no longer exists; the output-existence condition in the example still forces regeneration.

## 7. Computing Checksums for Multiple Files with FileSet

A build step often depends on multiple files, such as Java sources, resources, schemas, or configurations. The `<checksum>` task supports nested FileSets.

Example of computing a combined checksum for all configurations:

```xml
<checksum algorithm="SHA-256"
          totalproperty="config.set.digest">
    <fileset dir="src/config">
        <include name="**/*.properties" />
        <include name="**/*.xml" />
        <include name="**/*.yml" />
    </fileset>
</checksum>

<echo message="Configuration set digest: ${config.set.digest}" />
```

`totalproperty` instructs Ant to compute a combined digest over the selected file set and store it in a property. This is useful when you want a single fingerprint for an entire input group instead of managing separate digests.

### 7.1. FileSet scoping

The FileSet scope is part of the incremental logic. If a task actually reads both `.properties` and `.xml` files while the checksum selects only `.properties`, XML changes will not change the fingerprint.

Select the exact input set:

```xml
<checksum algorithm="SHA-256"
          totalproperty="compile.inputs.digest">
    <fileset dir="src/main/java">
        <include name="**/*.java" />
    </fileset>
    <fileset dir="src/main/resources">
        <include name="**/*" />
    </fileset>
    <fileset dir="config">
        <include name="compiler-options.properties" />
    </fileset>
</checksum>
```

In this example, the fingerprint depends on Java sources, resources, and the selected compiler configuration file. If the build also reads schemas, generated files, templates, or other files, add them to the input set.

### 7.2. Include and exclude

Files that do not affect the output can be excluded:

```xml
<checksum algorithm="SHA-256"
          totalproperty="source.digest">
    <fileset dir="src">
        <include name="**/*.java" />
        <exclude name="**/generated/**" />
        <exclude name="**/test/**" />
    </fileset>
</checksum>
```

Exclude files only when you are certain the build step does not depend on them. If a file is excluded from the fingerprint yet affects the result, incremental builds may skip necessary work.

### 7.3. File names and locations may also matter

Checksums of file set contents must be designed to match how the task uses inputs. In some workflows, renaming a file or moving a directory can change results even when file bytes stay unchanged, for instance when a file name determines a generated class name or a resource path inside an artifact.

In such cases, the fingerprint must reflect path structure or an input manifest, not just byte contents. Check how `totalproperty` in your Ant version aggregates file sets; if names/paths matter to the build, you can generate a stable manifest containing relative paths alongside each file's digest and then checksum that manifest.

## 8. Including Build Parameters in the Fingerprint

Source code checksums are insufficient if build results also depend on other parameters. For example, the same source code can produce different bytecode when changing:

- Target Java version (`release`, `source`, `target`).
- Compiler arguments or annotation processors.
- Dependency versions on the classpath.
- Resource filtering configuration.
- Profiles or configuration variables used during generation.
- Code generator tool version.

If these values change while the fingerprint covers only source code, the build may reuse stale outputs that are no longer valid.

### 8.1. Creating a parameter manifest

Influencing parameters can be written to a state manifest file:

```xml
<property name="java.release" value="17" />
<property name="compiler.mode" value="release" />

<target name="write-build-options">
    <mkdir dir="build/state" />
    <echo file="build/state/build-options.txt"
          message="java.release=${java.release}${line.separator}compiler.mode=${compiler.mode}${line.separator}" />
</target>
```

Then add the manifest to the checksummed set:

```xml
<target name="calculate-input-digest" depends="write-build-options">
    <checksum algorithm="SHA-256"
              totalproperty="build.inputs.digest">
        <fileset dir="src/main/java">
            <include name="**/*.java" />
        </fileset>
        <fileset dir="build/state">
            <include name="build-options.txt" />
        </fileset>
    </checksum>
</target>
```

In this example, changing the Java level or compiler mode changes the manifest content and thus changes the fingerprint. Depending on build structure, dependency, resource, and tool-configuration manifests can be added similarly.

### 8.2. Dependency versions are also inputs

If a compiler or generator uses external libraries, changing a dependency version can alter results even when source code is unchanged. The fingerprint should include resolved dependency information, such as a lockfile, a manifest of module/version coordinates, or checksums of relevant JARs.

Do not merely include a cache directory name in the fingerprint. A cache may contain multiple versions; what must be recorded are the exact artifacts the task uses.

### 8.3. Do not include every environment variable in the fingerprint

Include only variables that truly affect the output. Adding the current timestamp, machine hostname, or an unrelated variable will make the fingerprint change on every build and defeat incremental benefits.

Conversely, omitting an influential parameter will cause the build to reuse invalid outputs. You must understand the input contract of each task or generator.

## 9. Combining Checksums with Conditional Targets

After computing the fingerprint, Ant can use `<condition>` to set a property and target `if`/`unless` attributes to decide whether to run the output-generating step.

General example:

```xml
<target name="check-inputs">
    <!-- Compute current.digest and read previous.digest. -->
    <condition property="inputs.changed">
        <not>
            <equals arg1="${current.digest}"
                    arg2="${previous.digest}"
                    trim="true" />
        </not>
    </condition>
</target>

<target name="regenerate" depends="check-inputs" if="inputs.changed">
    <!-- Run output generation tool. -->
</target>
```

In this condensed example, the first run when `previous.digest` does not exist yet and the case where the output was deleted must be handled explicitly. The complete example in the previous section checked both the state file and the output file before setting `config.unchanged`.

### 9.1. `if` and `unless` check property existence

With target:

```xml
<target name="generate" unless="inputs.unchanged">
    ...
</target>
```

Ant skips the target if the `inputs.unchanged` property is set, regardless of its string value. Therefore, set this property with `<condition>` only when the expression truly holds.

Do not use:

```xml
<property name="inputs.unchanged" value="false" />
```

to represent false and expect `unless` to evaluate a boolean value. The property already exists, so the target will be skipped. Instead, create the property only when the condition is true.

### 9.2. Immutable properties and a single Ant run

Regular Ant properties are immutable. If the `check-inputs` target has set `inputs.unchanged`, that property cannot be unset within the same build to force the target to re-run after a file changes.

This is not a problem for incremental builds across Ant invocations: each new Ant process creates a new project and a fresh property set. Perform checksum calculation and target decisions within the same run, with inputs stable throughout that run.

## 10. Verifying Artifacts with Checksum Files

Beyond deciding rebuilds, checksums are useful for verifying artifacts after packaging or downloading from a repository.

### 10.1. Creating a checksum alongside an artifact

```xml
<target name="write-artifact-checksum" depends="package">
    <checksum file="build/dist/sample-app.jar"
              algorithm="SHA-256"
              fileext=".sha256" />
</target>
```

The result includes the artifact and an accompanying checksum file. Both can be stored in a repository or build artifacts.

### 10.2. Verifying after download

Suppose the artifact and sidecar were downloaded into the `incoming` directory:

```xml
<target name="verify-downloaded-artifact">
    <checksum file="incoming/sample-app.jar"
              algorithm="SHA-256"
              fileext=".sha256"
              verifyproperty="download.valid" />

    <condition property="download.invalid">
        <equals arg1="${download.valid}" arg2="false" />
    </condition>

    <fail if="download.invalid"
          message="Downloaded artifact does not match its checksum file." />
</target>
```

If the checksum does not match, the build fails before the artifact is used in subsequent steps.

### 10.3. Checksums do not replace digital signatures

If the artifact and checksum sidecar are downloaded from the same untrusted source, an attacker could replace both. When release origin verification is needed, digital signatures, certificates, or an appropriate provenance mechanism must be used.

SHA-256 is suitable for detecting content changes and ordinary transmission errors. It does not authenticate the author of the artifact.

## 11. Cost and Performance When Using Checksums

Timestamps usually require only reading file metadata. Checksums must read every byte to compute a digest. For a small file, the cost is usually negligible; for thousands of large files or source trees on network drives, computing checksums on every build can consume significant I/O time.

### 11.1. Checksum only necessary inputs

There is no need to checksum the entire repository if a target depends only on a small group of files. Use FileSet with precise `include` and `exclude` patterns.

For example, a documentation step needs only templates and configuration:

```xml
<checksum algorithm="SHA-256"
          totalproperty="docs.inputs.digest">
    <fileset dir="docs/templates">
        <include name="**/*" />
    </fileset>
    <fileset dir="config/docs">
        <include name="*.properties" />
    </fileset>
</checksum>
```

Do not include bytecode, images, or unrelated resources in the documentation step's fingerprint if the task does not read them.

### 11.2. Use timestamps to screen and checksums when needed

A hybrid strategy can be:

1. Use timestamps to identify files likely to have changed.
2. Compute checksums only for input groups with unreliable timestamps or needing exact content checks.
3. Compare stored digests to decide whether to re-run the output-generating step.

However, if timestamps themselves are the unreliable signal in your environment, do not use them as the sole condition for deciding whether to compute checksums. If you only checksum when timestamps change, you still miss cases where content changes while timestamps are preserved.

### 11.3. Keep caches in a stable location

If every build deletes the checksum state file, the build will have to reprocess all inputs. Distinguish:

- Output directories that can be deleted and recreated.
- State/cache directories used to remember fingerprints across builds.
- Source and input configuration directories.

The state cache should be tied to the exact project, output type, and tool version. Sharing a single digest file across two different targets can cause one target to inadvertently skip necessary processing.

### 11.4. Buffer size

The `readbuffersize` attribute of `<checksum>` allows tuning the read buffer size. For most projects, the default value is sufficient. Change it only when measurements show checksum reading is a bottleneck.

## 12. Common Design Mistakes

### 12.1. Computing a checksum without persisting the result

The following snippet creates a digest only for the current run:

```xml
<checksum file="src/config.properties"
          algorithm="SHA-256"
          property="current.digest" />
```

Without saving the digest to a file or durable cache, the next run has no old value to compare against. Incremental behavior across builds requires persisted state.

### 12.2. Writing the digest before output generation succeeds

If the new digest is saved before copying/generating and that step fails, the next build may see a matching digest and skip creating the output. Update state only after the output is produced successfully.

### 12.3. Failing to check whether the output exists

Unchanged sources do not mean the output definitely still exists. A user might manually delete the output or a clean step might remove it. The skip condition must also check for the output.

### 12.4. Fingerprint missing critical inputs

If a task depends on sources, resources, and compiler options while the checksum covers only sources, changes to resources or compiler options will not alter the fingerprint. Model the task's complete input set.

### 12.5. Using checksums as an origin authentication mechanism

A digest is not a digital signature. If the checksum source is unauthenticated, someone can replace both artifact and checksum. Use signatures/provenance when verifying release origin.

### 12.6. Storing state where clean deletes it

If the `clean` target also deletes the state cache, the next build always acts like a first run. This is not wrong for correctness, but it can forfeit incremental benefits. Decide explicitly whether state should be preserved.

### 12.7. Sharing digests between different steps

Two targets may read different input sets. Each target should have its own state file, for example:

```text
build-state/
├── compile.inputs.sha256
├── docs.inputs.sha256
└── resources.inputs.sha256
```

Do not share one property or state file across steps with different input scopes.

## 13. Comprehensive Example: Checking Content Before Generating Resources

This example has multiple inputs: a template, a configuration file, and a property selecting the environment. The resource-generation target runs only when the fingerprint changes or the output does not exist yet.

### 13.1. Project structure

```text
resource-build/
├── build.xml
├── config/
│   └── build.properties
├── templates/
│   └── app.properties.template
└── build/
    ├── generated/
    └── state/
```

File `config/build.properties`:

```properties
app.name=SampleApp
```

File `templates/app.properties.template`:

```properties
app.name=@APP_NAME@
app.environment=@ENVIRONMENT@
```

### 13.2. Build file

```xml
<project name="resource-build" default="generate" basedir=".">
    <property file="config/build.properties" />
    <property name="environment" value="development" />

    <property name="template.file" location="templates/app.properties.template" />
    <property name="config.file" location="config/build.properties" />
    <property name="generated.dir" location="build/generated" />
    <property name="generated.file" location="${generated.dir}/app.properties" />
    <property name="state.dir" location="build/state" />
    <property name="options.file" location="${state.dir}/generation-options.txt" />
    <property name="state.file" location="${state.dir}/generation.sha256" />

    <target name="write-options">
        <mkdir dir="${state.dir}" />
        <echo file="${options.file}"
              message="environment=${environment}${line.separator}app.name=${app.name}${line.separator}" />
    </target>

    <target name="check-inputs" depends="write-options">
        <available file="${state.file}" property="state.exists" />
        <available file="${generated.file}" property="output.exists" />

        <loadfile property="previous.digest"
                  srcFile="${state.file}"
                  failonerror="false" />

        <checksum algorithm="SHA-256"
                  totalproperty="current.digest">
            <fileset dir="templates">
                <include name="**/*" />
            </fileset>
            <fileset dir="config">
                <include name="**/*" />
            </fileset>
            <fileset dir="${state.dir}">
                <include name="generation-options.txt" />
            </fileset>
        </checksum>

        <condition property="inputs.unchanged">
            <and>
                <isset property="state.exists" />
                <isset property="output.exists" />
                <isset property="previous.digest" />
                <equals arg1="${current.digest}"
                        arg2="${previous.digest}"
                        trim="true" />
            </and>
        </condition>
    </target>

    <target name="generate" depends="check-inputs" unless="inputs.unchanged">
        <mkdir dir="${generated.dir}" />

        <copy file="${template.file}"
              tofile="${generated.file}"
              overwrite="true">
            <filterset>
                <filter token="APP_NAME" value="${app.name}" />
                <filter token="ENVIRONMENT" value="${environment}" />
            </filterset>
        </copy>

        <echo file="${state.file}" message="${current.digest}" />
        <echo message="Generated resources because one or more inputs changed." />
    </target>
</project>
```

In this example, the manifest `generation-options.txt` records property values affecting the output. The combined checksum is computed across templates, configuration, and the manifest. Changing `environment` changes the manifest content and produces a new fingerprint.

On the first run, state or output does not exist yet, so the `generate` target runs. On later runs, if inputs and options are identical, the target is skipped. If template content changes while its timestamp is preserved, the combined digest still changes and the resources are regenerated.

## 14. When Should Checksums Be Used Instead of Timestamps?

Checksums are especially useful when:

- Inputs are synchronized across multiple machines and timestamps are inconsistent.
- Files are extracted or copied using tools that preserve timestamps.
- Filesystems have low timestamp granularity.
- Build caches are shared across different environments.
- A code or resource generation step needs exact byte-level change detection.
- Artifacts downloaded from repositories need integrity verification.

Timestamps are usually sufficient when:

- The source tree resides on a reliable local filesystem.
- Tools update timestamps properly when content changes.
- The cost of reading all inputs outweighs the benefit of exact change detection.
- Ant tasks already provide appropriate incremental behavior and there is no evidence of timestamps causing wrong results.

Do not add checksums to every file just because it is possible. Identify where timestamps cause errors or lack reliability, then apply fingerprints to the relevant inputs and targets.

## 15. Practice Exercise

Create a project:

```text
checksum-lab/
├── build.xml
├── src/
│   ├── config.properties
│   └── message.txt
└── build/
    ├── generated/
    └── state/
```

Write a buildfile with these requirements:

1. Declare properties for the source file, output directory, and digest storage file.
2. Create a `check-input` target using `<available>` to check output and state.
3. Read the old digest using `<loadfile failonerror="false">`.
4. Compute the current digest using `<checksum algorithm="SHA-256" property="...">`.
5. Use `<condition>` to set property `input.unchanged` when the digests match and the output exists.
6. Create a `generate` target depending on `check-input`, using `unless="input.unchanged"`.
7. Create the output using `<copy>` or a resource-processing step.
8. Write the new digest only after the output is generated successfully.
9. Test changing source file content while restoring the old timestamp.
10. Test changing only the timestamp while keeping content bytes identical.
11. Delete the output while keeping state, then re-run.
12. Delete state while keeping output, then re-run.

Verification commands you can use:

```bash
ant generate
ant generate
ant -Denvironment=staging generate
```

Observe the logs to see whether the output-generating target executes. To test the case where timestamps do not change while content does, use a tool or script capable of writing new content and then restoring the file's modification time. Compare timestamp behavior against checksum behavior.

### Self-Check Questions

1. Why might timestamps fail to reflect content changes?
2. From what data is a checksum computed?
3. What is the difference between `<checksum property="...">` and `<checksum verifyproperty="...">`?
4. Why is computing a checksum without persisting the digest insufficient for incremental builds across multiple runs?
5. Why must you check whether the output exists before skipping a target?
6. How is `totalproperty` useful when a task depends on multiple files?
7. Besides source code, what other information may need to be included in a fingerprint?
8. Why must the digest be written after the output-generation step succeeds?
9. Does target `unless` check for a `false` value or check whether the property exists?
10. Do checksums replace digital signatures when verifying artifact origin?
11. Why can checksumming every file in a repository slow down a build?
12. When are timestamps still the appropriate choice?

### Suggested Answers

- Timestamps can be preserved, rounded to filesystem granularity, or skewed across machines.
- Checksums are computed from the content bytes of the selected file or file set.
- `property` stores the newly computed digest; `verifyproperty` stores the result of verifying content against an existing checksum sidecar.
- Properties exist only within the current Ant invocation; digests must be saved to a file or durable cache so subsequent runs can read them.
- Sources may be unchanged while the output was deleted or never created.
- `totalproperty` creates a single fingerprint for the selected input set instead of managing individual digests.
- Resources, configuration, compiler options, dependency versions, annotation processors, and tool versions can affect results.
- If output generation fails after the new digest was already saved, the next build might skip an invalid output.
- `unless` checks whether the property is set; the string value `false` is still considered existing.
- No. Checksums detect content changes; digital signatures or provenance verify release origin.
- Because checksums must read all bytes, incurring I/O and CPU cost.
- When filesystems and tools update timestamps reliably, timestamp checks are fast and sufficient for the task.

## Conclusion

Timestamps help Ant quickly decide whether a build step may need to run again, but timestamps are not content fingerprints. When files can change while retaining their modification times, or times are rounded or skewed across machines, use checksums to compare input bytes. The `<checksum>` task can store digests in properties, create checksum sidecars, verify sidecars, or compute a fingerprint for a file set with `totalproperty`. For incremental builds to work across multiple runs, persist the old digest, read it back, compare against the current digest, check that the output still exists, and update state only after output generation succeeds. Include all inputs and parameters affecting the result in the fingerprint, and weigh file-reading costs before applying checksums broadly.
