# Managing Reproducible Input Artifacts for JMOD

## 1. Objectives and Scope

Managing reproducible input artifacts means identifying, version-pinning, verifying the integrity of, and recording provenance for every file and tool required to produce a JMOD. When re-running the workflow under the same conditions, the development team must be able to regenerate the exact same module contents; in a fully standardized workflow, the higher goal is to produce a JMOD file with the exact same SHA-256.

This content focuses on JMOD in the Java module workflow: preparing class files and resources, packaging with the `jmod` command, inspecting the package, and supplying it to `jlink`. JMOD was introduced alongside Java 9's module system. In current work, use a maintained and version-pinned JDK; do not treat the old JDK 9 as the default build environment.

Three levels must be distinguished:

- **Input content reproducibility:** the same source commit, dependencies, resources, and configuration are used.
- **Package structure reproducibility:** the JMOD has the same module descriptor, entry paths, and file contents.
- **Byte-for-byte reproducibility:** two independent builds produce JMOD files with the exact same SHA-256.

The first two levels do not automatically guarantee the third. Timestamps, entry ordering, compiler, packaging tool, or build-generated data can alter artifact bytes even when the logical contents are equivalent.

## 2. Where JMOD Fits in the Module Workflow

JMOD is a module package intended for JDK tools. It can contain:

- Compiled class files, including the module descriptor **module-info.class**.
- Resources accompanying the module.
- Native libraries and native commands.
- Configuration files, header files, legal notices, and man pages when the module requires these types of data.

The **jmod** command creates, lists, describes, or extracts a JMOD. The **jlink** tool reads modules from the module path, resolves the module graph, and creates a custom runtime image.

A JMOD is not an ordinary JAR and is not added directly to the classpath to run an application. If you need to distribute a library or modular application to run on an existing JDK, choose an appropriate deployment format, typically a modular JAR. JMOD primarily serves the runtime image linking step with `jlink`.

The **jmod create** command only packages the specified paths. It does not compile Java sources, does not automatically download dependencies, and does not automatically package all dependent modules. Compile the module first, then ensure all required modules are present on the module path when running `jlink`.

## 3. Identifying All Inputs

Before building, create an auditable inventory of inputs. The inventory should include the following groups:

| Group | What to Pin | How to Verify |
|---|---|---|
| Source code | Commit, working tree status, submodules, and generated sources | Record commit ID; require a clean working tree or explicitly record allowed changes |
| Module descriptor | **module-info.java** and compiled **module-info.class** | Check **requires**, **exports**, **opens**, **uses**, **provides** via compilation output and **jmod describe** |
| Class files | All class files included in the JMOD | Store path list and SHA-256 |
| Resources | Properties, default configurations, static data, and generated resources | Pin generation sources, encoding, and file generation rules |
| Dependencies | Artifact coordinates, versions, repositories, and checksums | Use dependency locking or the build tool's checksum verification mechanism |
| Toolchain | JDK vendor, version, build number, architecture, and JDK package checksum | Record versions of **java**, **javac**, **jmod**, and **jlink** |
| Packaging configuration | `jmod` arguments, staging directory, module version, and target platform | Store build scripts in version control |
| Native inputs | Native libraries, commands, and target OS/CPU | Record checksum, architecture, and build source of each file |

Do not rely on a leftover build directory from a previous run. Create fresh class files and staging directories in each build. Only include declared files in staging; exclude temporary files, caches, editor files, logs, secrets, and personal machine data.

If the build tool downloads dependencies from repositories, pin versions and verify checksums. Avoid dynamic versions, unlocked dependencies, or snapshots that can be overwritten or resolve to a different artifact under the same coordinates. Keep wrappers and repository configurations in version control so CI machines use the same workflow.

## 4. Pinning the Toolchain and Build Environment

Use one specific JDK distribution for compilation, JMOD creation, and `jlink` linking. Do not let **PATH** accidentally pick a different JDK from **JAVA_HOME**.

Save the output of the following commands in the build log or provenance manifest:

~~~bash
java --version
javac --version
jmod --version
jlink --version
jmod --help
~~~

In addition to the JDK version, record the vendor, build number, operating system, CPU architecture, and checksum of the installed JDK package. For modules containing native libraries or native commands, this platform information is part of the inputs; a JMOD for Linux x64 cannot be treated as an equivalent artifact to a JMOD containing native binaries for Windows or macOS.

Standardize environmental factors that can affect output:

- Use a defined locale and timezone in CI.
- Do not embed absolute paths from the build machine, random temp directories, or personal information into generated resources.
- Pin encoding and resource generation rules.
- Sort input data before generating files if data ordering can vary between runs.
- Do not use the current timestamp, random numbers, or data from external services without recording the input values.
- Separate source, build, staging, and output directories so each run can start from a clean state.

JMOD and `jlink` should use the same pinned JDK release line. Do not assume a JMOD created by an arbitrary JDK will be compatible with every other JDK.

## 5. Preparing a Stable Staging Directory

The staging directory is the exact set of files that the `jmod` command will package. Create it from scratch on every build, following the same directory structure and naming conventions.

For example, a module containing only class files may have the structure:

~~~text
build/
  classes/
    module-info.class
    com/
      example/
        greetings/
          GreetingService.class
  jmods/
~~~

If the module needs native libraries or auxiliary data, place them in separate directories and declare them explicitly when creating the JMOD. Do not arbitrarily copy the project's entire output directory into the JMOD.

Check the following conditions before packaging:

1. **module-info.class** belongs to the expected module.
2. Class files and resources were generated from the exact pinned commit and dependencies.
3. Each file has a stable relative path in staging.
4. There are no unlisted files, case-conflicting duplicate filenames, or symlinks pointing outside the build area.
5. Native files match the target OS and CPU.
6. Unnecessary optional directories are omitted from the packaging command.

Creating staging from scratch helps catch files deleted from source that still linger in a previous build's output. This is a common cause of two artifacts having different contents even when the source code is identical.

## 6. Creating a JMOD with Stable Metadata

Use **jmod create** from the pinned JDK. The following example packages the class files of module **com.example.greetings**:

~~~bash
jmod create --class-path build/classes --module-version 1.0.0 --target-platform linux-x64 --date 2025-01-01T00:00:00Z build/jmods/com.example.greetings.jmod
~~~

The parameters have the following meanings:

- **--class-path**: directory or input containing class files and resources to package.
- **--module-version**: module version recorded in the module's metadata.
- **--target-platform**: declares the target platform for a JMOD with platform-dependent contents. This value does not recompile native code and does not perform cross-compilation.
- **--date**: sets a stable timestamp for entries instead of letting the build execution time determine the timestamp. Use a fixed ISO-8601 value per release policy, such as the release commit timestamp.

The **--date** option exists in modern JDKs but is not present in all older JDK versions. Therefore, confirm with **jmod --help** of the pinned toolchain and do not assume the original JDK 9 supports this option. When byte-for-byte reproducibility is required, do not omit the timestamp or let each build pick the current time.

JMOD can accept additional input groups when the module genuinely needs them:

~~~bash
jmod create --class-path build/classes --cmds build/staging/cmds --config build/staging/config --header-files build/staging/include --libs build/staging/lib --legal-notices build/staging/legal --man-pages build/staging/man --module-version 1.0.0 --target-platform linux-x64 --date 2025-01-01T00:00:00Z build/jmods/com.example.native.jmod
~~~

There is no need to create empty directories or pass every option for every module. Only declare content groups that actually exist and have been inventoried. If the module has a main class, you can declare **--main-class** per the module design; otherwise, do not add unnecessary metadata.

The **--date** value must be identical across builds with the same inputs. At the same time, keep input ordering and pathnames, class file contents, generated resources, and tool versions consistent. Normalizing timestamps addresses only one source of variance; it does not by itself guarantee the entire JMOD will be byte-identical.

## 7. Inspecting a JMOD After Creation

Do not treat a successful exit from **jmod create** as sufficient proof that the artifact is correct. Run the following inspection steps:

~~~bash
jmod describe build/jmods/com.example.greetings.jmod
jmod list build/jmods/com.example.greetings.jmod
jmod extract --dir build/verify/extracted build/jmods/com.example.greetings.jmod
~~~

Use the results to confirm:

- The module name and module version match the release.
- The module descriptor accurately reflects the designed dependencies, exported packages, services, and main class.
- The entry list contains only approved files.
- Class files, resources, native files, and metadata are in the right locations.
- There are no sensitive files, temporary files, or out-of-scope outputs.

After inspecting the structure, compute the SHA-256 of the JMOD and store the result alongside the artifact in the provenance record:

~~~bash
sha256sum build/jmods/com.example.greetings.jmod
~~~

In PowerShell, you can use:

~~~powershell
Get-FileHash .\build\jmods\com.example.greetings.jmod -Algorithm SHA256
~~~

The JMOD checksum confirms the integrity of the created file itself. It does not prove a trusted origin if the manifest and checksum are stored in the same location where they could be replaced. For release pipelines, store provenance and checksums in an access-controlled artifact system; sign or attest according to the organization's security mechanisms when publisher identity verification is needed.

## 8. Verifying Linkability with jlink

Place the JMOD and required dependent modules on `jlink`'s module path. Example on a Unix-like shell:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:build/jmods" --add-modules com.example.greetings --output build/runtime
~~~

On Windows, the separator for module path elements is a semicolon (**;**); adjust according to the shell in use.

`jlink` resolves the module graph from the modules present on the module path. It does not fetch dependencies from repositories and does not make missing dependencies appear inside the JMOD. If linking fails, check the module path, module names, module descriptors, and pinned dependencies.

After creating the runtime image, run smoke tests on the target platform. For modules with native libraries, test on the exact OS and architecture declared by the artifact.

## 9. Proving Reproducibility

A single successful build only proves that the workflow can produce an artifact. To prove reproducibility, perform two independent builds:

1. Check out the same commit into two clean workspaces.
2. Use the same JDK, build tool, dependency lock, repositories, and environment configuration.
3. Create a new staging directory in each workspace.
4. Use the same `jmod` arguments, including the same **--date** and **--target-platform** when applicable.
5. Create the JMOD, and inspect with **jmod describe** and **jmod list**.
6. Compute the SHA-256 of both JMODs and compare.

If the SHA-256 hashes match, the two JMOD files are byte-for-byte identical. If the checksums differ, do not immediately conclude that the module contents are wrong or right. First compare the entry lists and module descriptors; then extract into two clean directories and compare file by file.

When extracted contents are identical but JMOD checksums differ, check packaging metadata such as timestamps and entry ordering, along with the packaging tool version. When class files or resources differ, go back and check the compiler, dependencies, generated sources, locale, timezone, external data, and staging state. Every discrepancy must be traced back to a specific input or build step.

## 10. Provenance Manifest and Storage

Store a manifest alongside the JMOD, without relying on self-reported contents inside the artifact. The manifest should record:

- Module name, module version, JMOD filename, and target platform.
- Source commit, working tree status, and submodule list.
- JDK vendor, version, build number, architecture, and checksum.
- Build tool version, wrapper, plugins, and repository configuration.
- Dependency coordinates, versions, and checksums.
- List of input files, relative paths, and SHA-256 of each file.
- Actual `jmod` arguments, including the **--date** value.
- Output of **jmod describe**, **jmod list**, test results, and final SHA-256 of the JMOD.
- CI job details and release timestamp per organizational convention.

The manifest must be generated from actual build data, not entered manually from memory. Do not include tokens, passwords, private keys, or credentials in the manifest, staging, or JMOD. If the manifest changes, save the new version with a link to the corresponding artifact to preserve traceability.

Store the JMOD, manifest, and logs within the same immutable release. Do not overwrite a released artifact with another file of the same name; create a new version or build identifier to preserve history and comparability.

## 11. Recommended CI Workflow

A pipeline can be divided into sequential steps:

1. **Checkout:** fetch the exact commit and verify source status.
2. **Resolve dependencies:** use lockfiles and checksum verification.
3. **Prepare toolchain:** select the pinned JDK, verify versions of **javac**, **jmod**, and **jlink**.
4. **Compile:** compile modules and resources from defined inputs.
5. **Stage:** create a clean staging directory, inventory files, and compute input checksums.
6. **Package:** run **jmod create** with recorded arguments, especially a stable timestamp.
7. **Inspect:** run **jmod describe**, **jmod list**, and verify entries.
8. **Link and test:** run `jlink` with dependent modules and smoke-test the runtime image.
9. **Compare:** if the pipeline tests reproducibility, run a second independent build and compare SHA-256.
10. **Publish:** store the JMOD, manifest, checksums, and logs under the same release identity.

If a step fails, the pipeline must retain sufficient logs and input lists for investigation. Do not publish a JMOD created from unverified staging or unverified dependencies.

## 12. Common Errors and How to Fix Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| **jmod describe** reports invalid module or cannot read descriptor | Missing **module-info.class**, descriptor mismatch, or wrong toolchain used | Check compilation step and staging contents; rebuild with the pinned JDK |
| `jlink` reports module not found | Module path missing JMOD or dependency | Add the right module to the module path and verify module name |
| Two JMODs have different checksums | Differences in timestamp, toolchain, entry order, class files, or resources | Compare metadata, extract, and diff each entry |
| JMOD contains unwanted files | Staging reused from previous build or entire output directory packaged | Clear staging in a clean build workspace and copy only declared files |
| Native module fails on target machine | Native binary does not match OS/CPU or lacks system libraries | Check target platform and build native artifacts in a compatible environment |
| Local machine build succeeds but CI fails | JDK, dependencies, environment, or paths are not pinned | Standardize toolchain, lockfiles, environment variables, and build scripts |

## 13. Pre-Release Checklist

- [ ] Source commit, submodules, and generated sources are identified.
- [ ] Dependencies and build tools are version-pinned; input checksums are verified.
- [ ] JDK, **javac**, **jmod**, and **jlink** belong to the same selected toolchain.
- [ ] Staging directory is freshly created and contains only approved files.
- [ ] Module descriptor, class files, resources, and native inputs match the module.
- [ ] **jmod create** uses stable arguments; **--date** is fixed if supported by the toolchain.
- [ ] **jmod describe** and **jmod list** yield expected results.
- [ ] JMOD checksum is verified and provenance manifest is saved.
- [ ] `jlink` builds a runtime image with the required dependent modules.
- [ ] Tests on the target platform have passed.
- [ ] Two independent builds have been compared if the release requires byte-for-byte reproducibility.

## 14. Key Principles to Remember

Reproducibility starts with controlling inputs, not at the packaging command. A JMOD can only be consistently reproduced when source code, dependencies, toolchain, staging, arguments, and environment are all recorded and pinned. **--date** eliminates timestamp variance on modern JDKs, while checksums, entry inspection, and independent builds provide evidence that the artifact can truly be regenerated.

Treat the JMOD as an input with provenance for the linking step with `jlink`. Keep manifests and checksums alongside the artifact, validate the module graph on the module path, and use a maintained JDK. This approach enables the development team to trace every input file, explain differences between builds, and release runtime images in a controlled manner.