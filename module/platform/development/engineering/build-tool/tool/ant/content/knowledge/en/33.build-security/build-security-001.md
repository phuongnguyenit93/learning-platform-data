# Trust Boundaries of build.xml, antlib, and External Tools in Apache Ant

Apache Ant reads an XML file to build software. Because of the `.xml` extension, `build.xml` is easily mistaken for harmless declarative data. In reality, **a build file can instruct Ant to perform operations on files, the network, operating system processes, and custom Java code**. An `antlib` extension library can load Java classes into the Ant process; a program invoked with `<exec>` can execute under the privileges of the account running the build.

In the **Build Security** chapter of **Build Tool Ant**, this lesson identifies three critical trust boundaries: **(1) build.xml and related build files; (2) antlib, tasks, and extension libraries; (3) external tools invoked during the build**. The content focuses on how to assess execution privileges, how an untrusted input crosses a boundary, and how to design CI/builds so that an unapproved component does not automatically inherit the privileges of a release machine.

## 1. Understanding “Trust Boundaries” Correctly

A **trust boundary** is the point where data or code from a source with a lower trust level begins to be used in a higher-privilege context. With Ant, boundary-crossing points usually do not appear under the name “security” but under ordinary task names:

- **`build.xml`:** a file created by a user, repository, pull request, or tool can control Ant's tasks.
- **`<import>`, `<include>`, and `<ant>`:** can load or trigger other build files. Reviewing only the root file while ignoring imported build files means not seeing all the code that will run.
- **`<taskdef>`, `<typedef>`, and antlib:** register classes, types, or tasks provided by external Java libraries. Once loaded/executed, they participate in the same build process.
- **`<exec>`, `<apply>`, and `<java>`:** can run executables or Java programs; they inherit the privileges and resources of the execution environment.
- **Input resources:** URLs, JARs, configuration files, environment variables, `-D` arguments, paths, and executables on `PATH` can alter which program is invoked or what data enters a privileged operation.

Typical trust flow diagram:

```text
External sources
(PR, dependency, URL, PATH, input, config)
                  |
                  v
        [Boundary A: select and
         approve build sources]
                  |
                  v
         build.xml + imports
                  |
        +---------+-----------+
        |                     |
        v                     v
[Boundary B]            [Boundary C]
taskdef / typedef      exec / apply / java
antlib JAR              executable / interpreter
        |                     |
        v                     v
Java code inside        Operating system
the Ant process         child process
        |                     |
        +----------+----------+
                   |
                   v
       Build execution account
  (filesystem, network, credentials)
                   |
                   v
         Artifact + log + cache
```

**Foundational statement:** Ant does not provide a security sandbox for an arbitrary `build.xml`. If a build file is untrusted, it cannot be solved by merely “restricting a few targets” inside that very file: whoever controls the file can modify tasks, add new tasks, import other build files, or alter check configurations.

The boundary must be protected **outside the untrusted code**: runner privileges, CI event types, read/write permissions, secret distribution, toolchain sources, and change approval mechanisms.

## 2. First Boundary: build.xml Is Execution-Controlling Code

### 2.1. Why Can XML Still Produce Side Effects?

A build file can contain:

```xml
<project name="demo" default="package" basedir=".">
    <target name="prepare">
        <mkdir dir="build"/>
        <copy file="config/sample.properties"
              tofile="build/sample.properties"/>
    </target>

    <target name="package" depends="prepare">
        <jar destfile="dist/demo.jar"
             basedir="build"/>
    </target>
</project>
```

This is a normal build: creating a directory, copying a file, and packaging a JAR. Yet the same XML syntax can also request:

| Ant Capability | Example Tasks | Affected Resources |
| --- | --- | --- |
| Read/write/delete data | `<copy>`, `<move>`, `<delete>` | Files in the workspace and wherever the account has permissions |
| Create new packages/outputs | `<jar>`, `<zip>`, `<echo file="...">` | Artifacts and published files |
| Invoke external processes | `<exec>`, `<apply>` | Executables, shells, system libraries |
| Execute Java programs | `<java>`, `<taskdef>` | JVM and loaded Java code |
| Access network resources | `<get>` and additional tasks from antlib | Download sources, repositories, external services |
| Expand the execution graph | `<import>`, `<include>`, `<ant>`, `<antcall>` | Additional build files/targets |

Tasks are limited only by the actual privileges of the Ant process, operating system conditions, and runtime policies; they are **not** restricted merely because the project calls them “build tasks”.

For example, if Ant runs on a runner that has write permissions to a release destination, an altered build file could attempt to use that permission. If Ant runs under an account that is not granted release permissions, the same behavior will be constrained by the operating system or the service.

### 2.2. Build File Paths Are Also a Code Source

Operators commonly run:

```bash
ant -f build.xml release
```

Depending on the system, a build can also use `-f` to select another file, or a file loaded via `<import>`:

```xml
<project name="demo" default="release">
    <import file="build/common.xml"/>
    <target name="release" depends="shared.prepare"/>
</project>
```

When reviewing, you must inspect **the contents of `build/common.xml` as well**, along with any imports and taskdefs from that file. A change in `build/common.xml` can alter the behavior of `ant release` even though the command line and the root `build.xml` remain unchanged.

Other components that can affect execution:

- Additional files invoked via `<ant antfile="...">` or `<subant>`.
- Tasks defined with `<macrodef>` or `<presetdef>`: these are ways to reuse behavior, not safe zones.
- Libraries loaded via `<taskdef>`, `<typedef>`, `-lib`, or Ant's classpath.
- Properties passed via `-Dkey=value` and `.properties` files/environment variables read by the build file.
- Arguments, files, and paths chosen by the CI script when invoking Ant.

Even an operation merely to “list targets” should not be treated as executing an untrusted build file in a sandbox; Ant may have to parse the project and process project-level configurations/definitions. With an unfamiliar repository, treat XML as **code that must be reviewed**, not something to execute just to explore it.

### 2.3. Trusted Source Rules

For release builds, it is necessary to determine:

1. **Revision:** build from an approved commit or tag, not from `build.xml` contents modified in an unreviewed PR.
2. **File dependency chain:** every `import`, `include`, sub-build file, target-controlling configuration file, and script called from Ant falls within the review scope.
3. **Execution privileges:** jobs processing untrusted code use low privileges and must not be given signing keys or release write tokens.
4. **Policies outside the build file:** branch protection, runner controls, token permissions, secret issuance rules, and artifact sources must be enforced by trusted CI or infrastructure.

You cannot place a `<target name="security-check">` inside a file controlled by an untrusted party and treat that as adequate protection: the same party can also modify or remove that target.

## 3. Second Boundary: antlib and Custom Tasks Are Java Code

### 3.1. What Is an antlib Actually?

In Ant, an **antlib** is a collection of task/type definitions, usually packaged inside a JAR containing an `antlib.xml` file. For example:

```xml
<!-- File inside JAR:
     org/example/build/antlib.xml -->
<antlib>
    <taskdef name="transform"
             classname="org.example.build.TransformTask"/>
</antlib>
```

A build file can load the library:

```xml
<project name="demo"
         xmlns:tools="antlib:org.example.build">
    <taskdef uri="antlib:org.example.build"
             resource="org/example/build/antlib.xml"
             classpath="vendor/example-build-antlib.jar"/>

    <target name="transform">
        <!-- Illustrative syntax; specific attributes depend on the task's API. -->
        <tools:transform/>
    </target>
</project>
```

The name `antlib:org.example.build` is a **namespace identifier URI** that helps Ant route task names. It is **not a certificate or digital signature, does not verify the publisher, and does not create a sandbox**.

A class declared via `<taskdef>` can be loaded into the Ant JVM. When executed, a custom task can use Java APIs, read environment variables, open files, or invoke processes with the privileges of the account running Ant. It does not automatically become safe because it is written in Java or has its own namespace.

### 3.2. What Lies Within the antlib Boundary?

| Component | What Needs to Be Verified? |
| --- | --- |
| antlib JAR | Release source, version, checksum/signature, file replacement |
| `antlib.xml` | The tasks/types/scripts/macros actually declared |
| Classes and bundled dependencies | Code executed when loading or invoking the task |
| `classpath` and `-lib` | Which JARs Ant can find and load |
| Artifact repository | Trusted address, pinned version, write permissions, content replacement risk |
| Local/cache paths | A file with a valid name whose bytes may have been replaced |

Mechanisms such as `loaderref`, classloaders, and namespaces can help organize class loading or avoid conflicts, but they are **not security isolation boundaries**. If a custom task is untrusted, it should not be loaded in a process with sensitive privileges.

An antlib itself can also define `macrodef`, `presetdef`, or `scriptdef`, in addition to `taskdef`/`typedef`. A task that uses a script engine (when a suitable engine exists at runtime) or invokes an external program still needs to be evaluated as executable code.

### 3.3. Do Not Load a JAR Before Verification

Uncontrolled pattern:

```xml
<!-- Does not guarantee provenance or integrity. -->
<get src="https://example.invalid/latest/tasks.jar"
     dest="build/tasks.jar"/>
<taskdef resource="org/example/build/antlib.xml"
         classpath="build/tasks.jar"/>
```

Here the `latest` path can change over time; there is no mechanism ensuring the JAR bytes are the approved version. HTTPS protects the download channel according to TLS capabilities, but **does not by itself prove that the JAR contents were approved by the project developers**.

Safer ordering:

1. Identify an **immutable version** from an approved provider.
2. Fetch the artifact via the organization's dependency management mechanism or a controlled repository.
3. Verify the SHA-256 digest/signature against an **independently pinned trusted value**.
4. Only then register the task using `<taskdef>` or `<typedef>`.
5. Keep the verified file in a location where a less-trusted step cannot replace it before loading.

Example of Ant computing a digest and rejecting a mismatched JAR:

```xml
<project name="verified-antlib" default="load-extension"
         basedir=".">

    <property name="extension.jar"
              location="vendor/example-build-antlib-1.2.3.jar"/>

    <target name="verify-extension">
        <!-- This value must come from trusted config/release data
             controlled by CI, not from the newly downloaded JAR itself. -->
        <fail unless="approved.extension.sha256"
              message="Approved antlib SHA-256 was not provided"/>

        <available file="${extension.jar}"
                   type="file"
                   property="extension.exists"/>
        <fail unless="extension.exists"
              message="Missing pinned antlib JAR"/>

        <checksum file="${extension.jar}"
                  algorithm="SHA-256"
                  property="extension.actual.sha256"/>

        <condition property="extension.hash.matches">
            <equals arg1="${extension.actual.sha256}"
                    arg2="${approved.extension.sha256}"
                    casesensitive="false"/>
        </condition>
        <fail unless="extension.hash.matches"
              message="Antlib SHA-256 does not match the approved version"/>
    </target>

    <target name="load-extension" depends="verify-extension">
        <taskdef uri="antlib:org.example.build"
                 resource="org/example/build/antlib.xml"
                 classpath="${extension.jar}"/>
        <echo message="Registered antlib from verified JAR"/>
    </target>
</project>
```

To use this example, CI must provide `approved.extension.sha256` from a **source controlled by the build owners**. In real builds, this value may reside in a reviewed lockfile/release manifest alongside a trusted repository. Do not download a `.sha256` file from the same arbitrary URL and assume it is an independent authoritative source. Hash comparison verifies **integrity against a pinned digest**; it does not by itself prove that the library provider is safe.

**Important limitation:** If someone can edit the entire `build.xml` and also control the job running it, they can remove the verification block above. Therefore, this internal check is only effective when the build script and digest source belong to the trusted part; for untrusted PRs, CI isolation is still required.

## 4. Third Boundary: `<exec>` and External Programs

### 4.1. What Privileges Does a Child Process Use?

The `<exec>` task spawns an operating system process:

```xml
<exec executable="git"
      dir="${basedir}"
      failonerror="true">
    <arg value="--version"/>
</exec>
```

The child process typically runs under the **same operating system account** as the Ant process, inherits the environment according to `<exec>` configuration, and can access resources permitted to that account. `osfamily="unix"`, `timeout`, or placing the executable in a variable are not security privilege boundaries.

Before invoking an executable in a build with release privileges, determine:

- **Which binary will run?** Is there a specific path or only a name looked up on PATH?
- **Is the binary source trusted?** Is it pre-installed in a managed image, downloaded from a repository with a digest, or could it be replaced by a build step?
- **What inputs does the program receive?** Do files/arguments come from a PR, user input, or external metadata?
- **What privileges does the program have?** Can it read secrets, make network calls, alter artifacts, or write to the release directory?
- **How does the system determine success?** What are the exit code, output files, signatures, and artifact verification criteria?

### 4.2. PATH Is Part of the Boundary

```xml
<exec executable="converter"
      failonerror="true">
    <arg value="--version"/>
</exec>
```

This command relies on how Java/the OS resolves executables. If `PATH` differs between developer machines and CI, Ant may use a different version of the tool or an entirely different program than intended. Risk increases if an earlier directory in PATH is writable by untrusted content.

For sensitive steps, it is better to let **trusted CI resolve the path of an approved tool**, keep it in a directory that cannot be modified by an untrusted workspace, and pass that path to Ant. Only accept executable override configuration from trusted administrative sources; do not let an arbitrary PR input decide which file executes in a high-privilege job.

Checking with `<available type="file">` only tells you the file exists; `--version` verifies basic launchability; **a trusted digest or signature** is what verifies binary contents against the pinned version. Different verification layers answer different questions.

### 4.3. Separating Arguments from Shell Strings

Risky pattern when filenames come from an untrusted source:

```xml
<!-- The shell will interpret an interpolated string. -->
<exec executable="sh"
      failonerror="true">
    <arg value="-c"/>
    <arg value="converter --input ${input.from.user}"/>
</exec>
```

Here, special characters introduced by the input source can be interpreted by the shell as control syntax. Quoting and escaping differ across `sh`, `bash`, `cmd.exe`, and PowerShell.

When the tool has a standalone executable, pass an argument list instead of concatenating a command string:

```xml
<exec executable="${converter.executable}"
      dir="${basedir}"
      failifexecutionfails="true"
      failonerror="true">
    <arg value="--input"/>
    <arg file="${input.file}"/>
    <arg value="--output"/>
    <arg file="${output.file}"/>
</exec>
```

`<arg file>` helps Ant pass paths consistently; `<arg value>` creates exactly one argument. Avoiding a shell reduces the risk of metacharacters being interpreted, but **does not mean the input is safe for the invoked program itself**. A tool can still interpret a value starting with `-` as an option, follow a symlink outside the workspace, or read a specified sensitive file. You still need to control file types, allowed paths, and process privileges.

`<arg line="...">` has its own string-splitting rules; avoid passing a dynamic string containing multiple arguments there when you want clear argument boundaries. With `cmd.exe /c` or `sh -c`, treat the entire string after `-c` as potentially executable shell code.

### 4.4. Environment Inheritance and Secrets

`<exec>` can pass environment variables to the child process via `<env>`; by default it inherits Ant's environment. The `newenvironment="true"` attribute can change inheritance when providing new environment variables, but it is **not a security sandbox**: the process still belongs to the account with corresponding access to files and resources.

Example of configuring a non-sensitive variable:

```xml
<exec executable="${converter.executable}"
      failonerror="true">
    <env key="LC_ALL" value="C"/>
    <arg value="--version"/>
</exec>
```

Do not print tokens or private keys with `<echo>` to inspect values; do not embed secrets in filenames, artifacts, command arguments, or logs if a safer delivery method exists. On many systems, command-line arguments can be exposed via process listings/logs. Even if CI masks secret strings from logs, that **does not stop running code from reading the secret and sending it elsewhere**. The most effective protection is not providing secrets to an untrusted build at all.

### 4.5. Fail Explicitly If a Required Tool Fails

By default, the `<exec>` task **does not fail the entire build solely because the process returns a non-zero exit code**, unless `failonerror="true"` is set. You must distinguish **failure to launch** from **launched but exited non-zero**:

```xml
<!-- In a real work step: missing process or exit != 0
     must both stop the build. -->
<exec executable="${converter.executable}"
      dir="${basedir}"
      failifexecutionfails="true"
      failonerror="true"
      timeout="30000">
    <arg value="--version"/>
</exec>
```

For a probe step before deciding whether to use a tool, you can set `failifexecutionfails="false"`, `failonerror="false"`, and use `resultproperty` to handle it yourself. However, if the tool is a mandatory condition for the release, it must not silently skip when absent.

## 5. Practice Pattern: Verifying a Binary Before Delegating Work

The example below assumes an approved conversion tool at `tools/converter` accepting `--version` and `--input PATH --output PATH`. This is a **hypothetical CLI to illustrate Ant's mechanism**: when applying it, substitute the real tool's binary, checksum, and argument interface.

`build.xml` file:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="verified-external-tool"
         default="convert"
         basedir=".">

    <!-- Internal paths controlled by the project/trusted CI. -->
    <property name="tool.file" location="tools/converter"/>
    <property name="input.file" location="input/data.txt"/>
    <property name="output.file" location="build/result.txt"/>

    <target name="verify-tool">
        <!-- Expected digest must be supplied by CI policy or
             approved config; never derive it from the tool itself. -->
        <fail unless="approved.tool.sha256"
              message="Missing SHA-256 of the approved executable"/>

        <available file="${tool.file}"
                   type="file"
                   property="tool.file.exists"/>
        <fail unless="tool.file.exists"
              message="Configured executable not found"/>

        <!-- Compare bytes against the approved version. -->
        <checksum file="${tool.file}"
                  algorithm="SHA-256"
                  property="tool.sha256.actual"/>

        <condition property="tool.sha256.matches">
            <equals arg1="${tool.sha256.actual}"
                    arg2="${approved.tool.sha256}"
                    casesensitive="false"/>
        </condition>
        <fail unless="tool.sha256.matches"
              message="Executable does not match trusted digest"/>

        <!-- Test-launch a side-effect-free command.
             Allows capturing the result for accurate error reporting. -->
        <exec executable="${tool.file}"
              dir="${basedir}"
              failifexecutionfails="false"
              failonerror="false"
              resultproperty="tool.probe.exit"
              timeout="10000">
            <arg value="--version"/>
        </exec>

        <condition property="tool.probe.ok">
            <equals arg1="${tool.probe.exit}" arg2="0"/>
        </condition>
        <fail unless="tool.probe.ok"
              message="Tool failed to launch or --version failed"/>
    </target>

    <target name="convert" depends="verify-tool">
        <available file="${input.file}"
                   type="file"
                   property="input.exists"/>
        <fail unless="input.exists"
              message="Missing input data"/>

        <mkdir dir="build"/>

        <exec executable="${tool.file}"
              dir="${basedir}"
              failifexecutionfails="true"
              failonerror="true"
              timeout="30000">
            <arg value="--input"/>
            <arg file="${input.file}"/>
            <arg value="--output"/>
            <arg file="${output.file}"/>
        </exec>

        <available file="${output.file}"
                   type="file"
                   property="result.exists"/>
        <fail unless="result.exists"
              message="Tool exited successfully but produced no output"/>
    </target>
</project>
```

The example has three control gates:

| Gate | Check | Assurance Scope |
| --- | --- | --- |
| `available` | Executable file exists at pinned path | Existence/file type only |
| `checksum` + trusted digest | Binary bytes match approved version | Integrity against digest |
| `exec --version` + exit code | Binary can perform basic startup | Executability, not a guarantee of all features |
| Main `exec` + output | Work completes successfully and file exists | Output meeting minimum criteria |

The `convert` step also needs to validate the **format/content of `result.txt`** if it is a security-sensitive output or release artifact. File existence alone does not prove valid content. To avoid mistaking stale output, clean or generate new output in a clean/dedicated directory before running. If atomicity is needed, generate output in a temporary area and move it into the final artifact location only after verification.

**Important condition:** Even when the example includes a hash check, someone who controls `build.xml` can bypass that target. Therefore, a hash check **does not replace** running a trusted script and restricting runner privileges.

## 6. What Are Untrusted Inputs When Invoking Ant?

### 6.1. Properties and Command-Line Arguments

Ant allows passing properties via `-D`:

```bash
ant -Dinput.file=input/data.txt convert
```

If a job receives this path from a PR or an external request, treat it as **unvalidated data**. Ant properties are generally immutable once first set, so `-D` can override defaults in `build.xml`.

Risk increases if a property is used for:

- `<delete dir="${cleanup.dir}"/>`: may accidentally delete outside the workspace.
- `<exec executable="${tool.executable}">`: may select a different binary.
- `<import file="${common.file}"/>`: may swap the loaded build code.
- `<copy todir="${publish.dir}">`: may write to an unintended destination.
- Command strings passed to `sh -c` or `cmd /c`: may be interpreted as shell syntax.

Do not treat `<property location="...">` as a “stays within workspace” check. It can normalize/resolve a relative path into an absolute path, but **does not guarantee the path is allowed**, especially with `..` or symlinks. If inputs are allowed to control sensitive paths, canonical path validation, destination directory allowlisting, and symlink checks are required at a trusted layer.

### 6.2. External Files and Downloaded URLs

Untrusted sources can include:

- Files downloaded via `<get>` from an input-determined URL.
- JARs resolved from a repository without integrity policies.
- Scripts or binaries extracted from an archive that may have been altered.
- Documents/XML/configs parsed by a custom task running with the runner's file and network permissions.
- Artifacts produced by another CI job without trusted provenance information.
- Caches shared between trusted and untrusted work.

A file “already being inside the workspace” does not make it trusted: the workspace can contain PR code, cache written by another job, or resources generated from external input.

### 6.3. Environment Variables and Tool Names

`<property environment="env"/>` lets Ant load environment variables as properties. These variables may be valid configuration paths, or they may be influenced by the runner, IDE, or the script invoking Ant.

If a user can modify even a single CI value, such as `TOOL_HOME`, that value can change which executable is found. You must distinguish whether something is **data input** or a **security decision**; decisions such as binary source, publish destination, and signing privileges must be controlled by trusted configuration.

## 7. Designing CI Privilege Separation by Trust Level

The same repository often has different execution flows:

| Flow | Trust Level of Running Code | Appropriate Granted Privileges |
| --- | --- | --- |
| Build from unreviewed PR | Untrusted, even if PR is in the same repository | Isolated runner, minimal token, no release secrets |
| Test build from controlled branch | Higher after review | Permissions needed for testing; avoid publish permissions unless needed |
| Release build from approved revision/tag | Code and configuration trusted per release policy | Only the secrets, write permissions, and toolchain actually needed |
| Signing or publish job | Especially sensitive | Isolated environment, verified input artifacts, short-lived permissions |

A flow can be organized as follows:

```text
Pull request from unapproved source
            |
            v
     Isolated CI test
  read-only perms / no secrets
            |
      review + merge
            |
            v
   checkout trusted revision
            |
            v
    pin Ant/JDK + dependencies
   verify antlib and binaries
            |
            v
    build + verify artifacts
            |
            v
    release/sign/publish job
  least-privilege secrets and perms
```

Enforcement principles:

1. **Do not run unreviewed builds with release credentials.** If a job must run PR code, isolate the runner, do not supply signing keys or publish tokens, and restrict egress where policy allows.
2. **Do not treat a CI event name as proof of trusted code.** Verify the actual checked-out revision and whether files from the PR are executed in a privileged job.
3. **Separate testing from publishing.** A job can test less-trusted content without artifact push permissions. Allow only approved release workflows to access secrets.
4. **Scope tokens and execution accounts.** Grant read/write permissions only to the exact repository, registry, or destination needed; prefer short-lived credentials.
5. **Keep cache/artifact boundaries clear.** Do not allow data from untrusted jobs to overwrite JARs/tools loaded later by trusted jobs.
6. **Do not hand policy control to an untrusted `build.xml` itself.** Conditions governing secret issuance, runner selection, and JAR sources must reside in trusted CI/infrastructure.

If using a self-hosted runner accessed by multiple repositories or jobs, consider leftover files on disk, processes, and credentials between runs. Ephemeral, isolated, least-privilege runners reduce blast radius when a malicious build file is executed.

## 8. Comparing the Three Boundaries: What to Check Before Trusting?

| Question | `build.xml` / imports | `antlib` / JAR | External tool |
| --- | --- | --- | --- |
| What kind of artifact is this? | Build-controlling code | Java/extension task code | External program/process |
| Who can modify it? | Anyone with access to commits/PRs/build config | Publisher, repo, cache, JAR modifier | Vendor, image, PATH, filesystem |
| Where does it run? | Inside the Ant project and invoked tasks | Usually inside the Ant JVM when custom tasks run | OS child process |
| What privileges does it use? | Privileges of Ant or invoked processes/tasks | Privileges of the Ant JVM | Privileges of the process account |
| Primary verification checks | Approved revision; review import/call graph; CI gates | Version, source, SHA-256/signature, classpath | Path, source, SHA-256, probe/version, exit/output |
| Sufficient condition for safety? | No check inside XML is self-sufficient | Hash does not prove a trustworthy author | `--version`/file exists does not prove trusted content |
| Most critical control | CI permissions outside the build file | Load only pinned binaries in a trusted environment | Run only pinned binaries with appropriate inputs and privileges |

**Key takeaway:** “Verified” has multiple meanings. `<available>` proves a file exists; SHA-256 against a pinned digest proves the file has not changed; a valid signature can help verify the signing source under a trust model; version/functional checks prove technical readiness; source/vendor review and runtime privilege separation determine whether that code should be granted privileges.

No single check replaces all the others.

## 9. Common Mistakes

### 9.1. “build.xml is XML, so it can be run to see what it does”

Boundary error: this XML describes **executable actions**. It can contain `<exec>`, `<delete>`, `<taskdef>`, and many other tasks. Inspect contents with a file reader and review sources before executing. In particular, never run an unfamiliar project just to inspect it on a machine holding personal keys, registry tokens, or critical resources.

### 9.2. “Safe and dangerous targets are separated, so only call the safe target”

Separating targets helps organize work, but if the build file or custom task is untrusted, whoever controls them can still alter dependencies, top-level configuration, or logic used by the safe target. Execution privilege isolation matters more than target names.

### 9.3. “Antlib has its own namespace, so it is sandboxed”

Namespaces only distinguish task names. Java classes inside a JAR are not privilege-restricted by namespace. Using an explicit classpath reduces library confusion, but it is not a standalone security mechanism either.

### 9.4. “Downloading over HTTPS is enough”

TLS protects the connection to the server under the certificate model, but it does not automatically verify that you downloaded **the exact approved version and content**. You must pin sources/versions and verify digests/signatures from a trusted source.

### 9.5. “If available finds the file, the executable is safe”

`<available>` does not check execute permissions, version, signature, behavior, or provenance. Perform appropriate probes and compare binary contents against the approved version when risk requires it.

### 9.6. “Using arg value automatically makes all inputs safe”

Separating arguments avoids a class of shell interpretation bugs when invoking executables directly. However, if the program accepts paths outside allowed areas, config files with their own commands, or options causing dangerous modifications, the problem remains. Validate inputs against the tool's contract.

### 9.7. “A build with failonerror=true is safe”

`failonerror="true"` detects non-zero exit codes. It does not restrict actions taken by the process before exiting, does not prevent reading secrets, and does not guarantee artifact content correctness.

### 9.8. “CI masking secrets in logs already protects secrets”

Log masking only blocks exposure along one channel. Build code still has permission to read the secret if it was injected into the job; prevent granting secrets to untrusted code in the first place.

## 10. Review Checklist Before Running a New Ant Build

For a newly handed-over repository or a PR touching the build, follow this checklist:

1. **Identify the revision and who controls inputs.** Has the code been reviewed, is there content from a fork/PR/cache, and what privileges does the runner have?
2. **Read `build.xml` and the file-loading chain.** Check the default target, `depends`, `import`, `include`, `ant`/`subant`, and project-level tasks that can run during configuration.
3. **List all side-effect points.** Look for `exec`, `apply`, `java`, `taskdef`, `typedef`, `get`, `delete`, `copy` to sensitive destinations, and loaded plugins.
4. **Record the source of every antlib/binary.** Which artifact, publisher, version, and checksum/signature is used, and can it be overwritten by cache or workspace?
5. **Control driving data.** Are `-D` flags, environment variables, URLs, script names, paths, and user inputs allowed to alter executables or write destinations?
6. **Identify the execution environment.** What file, network, registry, and secret permissions does the Ant process have? Can privileges be reduced or moved to an isolated runner?
7. **Choose appropriate verification checks.** File existence, hash, version/probe, exit code, fresh artifacts, and output contents.
8. **Keep release privileges out of untrusted scope.** Confirm that only approved jobs/revisions have signing keys or publish credentials.

This checklist is a holistic review mindset, not “turning on a security flag for Ant”. When a risk is found, fix it at the **right boundary**: external inputs are enforced by CI policy; antlib dependencies by artifact verification/pinning; toolchain executables by binary verification and process limits; file writes in build scripts by restricting destinations and privileges.

## 11. Exercises

### Exercise 1 — Draw the Boundaries for a Build

Given the following flow: CI checks out a PR and runs `ant package`; `build.xml` imports `build/common.xml`; `common.xml` loads `vendor/tasks.jar`; a custom task invokes an external script to generate an artifact.

Answer the following:

1. Which files are considered build-controlling code?
2. How many points load/execute code outside Ant core?
3. Who can modify the JAR, script, and `-D` configuration?
4. If the runner has a registry write token, what class does the greatest risk belong to?
5. What controls must be placed **outside `build.xml`** so PR code does not receive release privileges?

### Exercise 2 — Distinguish Existence Checks from Trust Checks

In a practice environment with no secrets, create a dummy file `vendor/demo-antlib.jar` and use `<available>` to confirm it exists. Next, use `<checksum algorithm="SHA-256">` to compute its digest. Change one byte of the file and re-run the check to observe the different hash. Explain why a hash matching a digest **supplied by that same file** is not proof of a trusted source.

Do not load the dummy file as an antlib: this exercise only practices file and digest checks.

### Exercise 3 — Identify Dangerous Inputs

Examine the configuration:

```xml
<target name="clean-selected">
    <delete dir="${target.dir}"/>
</target>

<target name="run-helper">
    <exec executable="${helper.path}">
        <arg line="${helper.args}"/>
    </exec>
</target>
```

Assume all three properties come from an external request. Identify which input can change the deletion target, change the executable, or alter arguments; propose how to constrain paths/allowlists and separate arguments. Discuss why such a target should not run in a broadly privileged job.

### Exercise 4 — Design a Three-Tier Privilege Pipeline

For a project that needs to run unit tests, package a JAR, and then digitally sign it, design three jobs: **PR test**, **trusted build**, and **sign/publish**. Specify the code allowed to run, toolchain pinning, input/output artifacts, token permissions, and where signing keys are supplied. Explain at which boundary a failing or maliciously modified PR job will be blocked.

### Exercise 5 — Safely Test External Tool Failures

In a practice directory with no secrets, run the `--version` probe of an already-installed tool. Try a non-existent executable name to observe launch failure; then create a test script that simply returns a non-zero exit code and invoke it via `<exec resultproperty="..." failonerror="false">` to read the code. Finally, enable `failonerror="true"` for a mandatory step and explain the result.

## References

- Apache Ant — [Manual: Concepts and Tasks](https://ant.apache.org/manual/index.html): project, target, task, and property model.
- Apache Ant — [Antlib](https://ant.apache.org/manual/Types/antlib.html): antlib files, definition types, namespaces, and loading from JARs.
- Apache Ant — [Taskdef](https://ant.apache.org/manual/Tasks/taskdef.html) and [Typedef](https://ant.apache.org/manual/Tasks/typedef.html): registering custom Java tasks/types.
- Apache Ant — [Exec](https://ant.apache.org/manual/Tasks/exec.html): executables, arguments, environment, launch failures, and exit codes.
- Apache Ant — [Java](https://ant.apache.org/manual/Tasks/java.html): running Java inside or outside the Ant JVM.
- Apache Ant — [Checksum](https://ant.apache.org/manual/Tasks/checksum.html) and [Available](https://ant.apache.org/manual/Tasks/available.html): checking file hashes and existence.
- Apache Ant — [Import](https://ant.apache.org/manual/Tasks/import.html), [Include](https://ant.apache.org/manual/Tasks/include.html), and [Subant](https://ant.apache.org/manual/Tasks/subant.html): loading secondary build files/targets.
- Reproducible Builds — [Build dependencies](https://reproducible-builds.org/docs/recording/): recording input sources, toolchains, and reproducibility.

**Principle to remember:** An unapproved `build.xml` must be treated as **executable code**; an `antlib` must be treated as a **Java library executable within the build**; an external executable must be treated as a **program with the privileges of the environment running it**. Only load and run components whose sources are verified, restrict CI privileges before execution, and verify results at each boundary. Checks placed *inside* an untrusted build file cannot replace isolation and approval from external infrastructure.
