# Build Regression Testing with Clean Builds, Failure Cases, and Artifact Verification in Apache Ant

During **maintenance** of a project using **Apache Ant**, a small edit to `build.xml`, build libraries, resource paths, or packaging rules can break previously working behavior. The build may still print `BUILD SUCCESSFUL` while the JAR is missing classes, missing configuration, carrying a wrong manifest, failing to launch, or containing stale files from an earlier compile.

**Build regression testing** means re-running representative scenarios to confirm that the **build's contracts** still hold after changes. This lesson focuses on three complementary test categories:

1. **Clean build:** building from a state with no prior outputs, verifying all required inputs are declared and the workflow regenerates the full product.
2. **Failure cases (negative/failure cases):** intentionally supplying invalid conditions in a test environment, proving the build **fails explicitly** and does not publish invalid outputs.
3. **Artifact verification:** inspecting the generated JAR/ZIP or distribution package itself—existence, structure, metadata, runnability, and release conditions.

These three test groups answer three distinct questions: **can it rebuild cleanly, does it reject invalid conditions, and does the produced artifact satisfy the contract?**

## 1. Why Is "Ant Returned Exit Code 0" Not Enough?

Consider a Java project previously containing:

```text
src/demo/App.java
src/demo/Unused.java
resources/application.properties
build.xml
```

A developer deletes `Unused.java`, edits `build.xml`, and runs a JAR-packaging target over an existing `build/classes` directory. If `Unused.class` from an old build remains in the output folder, the new artifact may include a class that no longer belongs to the source code.

Another example: a `<copy>` task has a misconfigured pattern and skips `resources/application.properties`; `<jar>` still succeeds; only at deployment does the app fail from missing configuration. Thus, **build command success is a necessary signal, not a sufficient one**.

| Situation | Might still show `BUILD SUCCESSFUL`? | Test that catches it |
|---|---|---|
| Stale `.class` remains in output dir | Yes | Clean build + JAR entry comparison |
| Resource omitted from packaging | Yes | Required entry/resource check |
| `Main-Class` in manifest points to wrong class | Yes, if only `jar` ran | Smoke-running the packaged JAR |
| Wrong release version or metadata | Yes | Inspecting manifest and metadata |
| External tool exits non-zero but Ant ignores it | Yes when `failonerror="true"` is missing | Negative test and exit-code check |
| Required file missing and target skipped | Yes if logic does not fail | Missing-input case expecting non-zero exit |
| Release includes files from previous run | Yes | Clean build in a fresh workspace |
| JAR file exists but is empty/corrupt | Yes in superficial checks | Structure, size, and execution checks |

**The build contract** should be written as observable conditions: artifact name, required contents, required inputs, failure exit codes, handling of failed outputs, and runtime smoke results.

## 2. Defining a Baseline Before Editing the Build

Before maintenance, document the expected build behavior on a known stable revision. This is a **behavioral baseline**, not necessarily just a checksum file.

Example contract for a small Java project:

| ID | Input / action | Required outcome |
|---|---|---|
| B01 | Run `ant release` from a clean checkout | Process exits `0`; creates `dist/demo.jar` |
| B02 | Inspect generated JAR | Contains `demo/Main.class` and `META-INF/MANIFEST.MF` |
| B03 | Read manifest | `Main-Class: demo.Main`, `Implementation-Version: 1.0.0` |
| B04 | Run `java -jar dist/demo.jar` | Exits `0`, stdout matches `ant-regression-ok` |
| B05 | Missing required source | Process exits non-zero; no release JAR exists |
| B06 | Manifest points to nonexistent main class | Build refuses to publish JAR, process exits non-zero |
| B07 | Edit source then clean build | Artifact reflects new source; no stale classes remain |
| B08 | Run build in pinned CI environment | Matches contract on supported platforms |

Do not pick metrics arbitrarily. For instance, if JAR bytes must be **reproducible**, the baseline may include a stable SHA-256; if toolchain, timestamps, or signatures are not normalized, hashes can differ even while functional contents remain valid. Check **the invariants that are actually required**, and handle byte-level normalization separately when required for release.

A useful baseline has four parts: **controlled inputs, commands to run, expected status/exit code, and final artifact evidence**. Record the revision, Ant/JDK versions, command, and expectations so future maintenance runs can repeat it.

## 3. Clean Build: Deleting Only Build Outputs, Rebuilding from Source

### 3.1. Incremental Build vs Clean Build

**Incremental builds** reuse previously compiled classes/resources; Ant can skip `<javac>` or `<copy>` after comparing modification timestamps and output state. This speeds up local development loops but depends on on-disk state.

**Clean builds** delete intermediate and distribution outputs owned by the build, then run every generation step from scratch.

Example:

```xml
<project name="demo" default="release" basedir=".">
    <property name="work.dir" value="build"/>
    <property name="dist.dir" value="dist"/>

    <target name="clean">
        <delete dir="${work.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="compile">
        <!-- actual compile -->
    </target>

    <target name="package" depends="compile">
        <!-- actual artifact creation -->
    </target>

    <target name="release" depends="clean,package"/>
</project>
```

Here, `ant release` forces `clean` before `package`. Ant traverses target dependencies in declared order and does not re-run a target already executed in the same invocation. Calling `ant package` alone does not automatically wipe prior outputs.

Two common invocations:

```bash
ant clean package
ant release
```

These two commands can differ if `release` also performs validation, signing, or artifact promotion. In CI, invoke **the target representing the real release pipeline** and document it in the contract.

### 3.2. Clean Must Never Delete Data Outside Build Scope

The `clean` target must know **which outputs the build owns**. Never let an unchecked caller variable dictate deletion of critical directories.

Risky configuration example:

```xml
<target name="clean">
    <delete dir="${output.dir}"/>
</target>
```

If `output.dir` comes from `-Doutput.dir=...` without validation, `clean` could delete files outside the project. In reliable pipelines, fix dedicated output directories (such as `build/`, `dist/`), restrict configuration sources, and run inside isolated workspaces. Avoid broad globs covering sources or user home folders.

**A clean build means more than "running clean once."** To prove the project truly declares all inputs, test from a fresh checkout with declared dependencies and no leaked config files from a developer machine. A newly provisioned CI workspace provides stronger verification than a long-lived folder with only a few directories deleted.

### 3.3. Clean Builds Still Do Not Catch All Hidden State

Even after wiping `build/` and `dist/`, other hidden state can exist:

- External dependency caches; unpinned downloaded artifacts.
- Files generated inside `src/` or a directory not wiped by clean.
- Local config files, environment variables, secrets, or absolute file paths.
- Tools reading current time, hostname, timezone, or locale.
- Targets guarded by file existence that silently skip a mandatory step.
- External tools writing temporary state in system directories.

Regression testing may therefore need **two tiers**: routine clean builds per change, and builds from a fresh checkout/runner with a pinned toolchain for releases.

## 4. Complete Example: Build, Verify the JAR, Then Publish Locally

The example below uses **Apache Ant supporting `<javac>`'s `release` attribute** and **JDK 17+**. It simulates a small Java app. The goal is to build the JAR into a staging area, inspect its contents and smoke-test it, and only then copy it to `dist/` to represent a local release artifact.

Layout:

```text
ant-regression-demo/
├── build.xml
├── src/
│   └── demo/
│       └── Main.java
├── build/                   # Ant-generated, safe to delete
│   ├── classes/
│   ├── staging/
│   └── inspection/
└── dist/                    # Populated only after verification succeeds
```

**File `src/demo/Main.java`:**

```java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("ant-regression-ok");
    }
}
```

**File `build.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-regression-demo" default="release" basedir=".">

    <!-- -D... overrides can replace defaults when testing failure cases. -->
    <property name="src.dir" value="src"/>
    <property name="work.dir" value="build"/>
    <property name="classes.dir" value="${work.dir}/classes"/>
    <property name="stage.dir" value="${work.dir}/staging"/>
    <property name="inspection.dir" value="${work.dir}/inspection"/>
    <property name="stage.jar" value="${stage.dir}/demo.jar"/>
    <property name="dist.dir" value="dist"/>
    <property name="release.jar" value="${dist.dir}/demo.jar"/>
    <property name="main.class" value="demo.Main"/>
    <property name="release.version" value="1.0.0"/>

    <target name="clean">
        <!-- Delete only build-owned outputs. -->
        <delete dir="${work.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="check-input">
        <available file="${src.dir}/demo/Main.java"
                   type="file"
                   property="source.exists"/>
        <fail unless="source.exists"
              message="Missing required source: demo/Main.java"/>
    </target>

    <target name="prepare" depends="check-input">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${stage.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               release="17"
               includeantruntime="false"
               failonerror="true"/>
    </target>

    <target name="package" depends="compile">
        <!-- Do not publish to dist/ yet: output is awaiting verification. -->
        <jar destfile="${stage.jar}"
             basedir="${classes.dir}"
             duplicate="fail"
             update="false"
             whenmanifestonly="fail">
            <manifest>
                <attribute name="Main-Class"
                           value="${main.class}"/>
                <attribute name="Implementation-Version"
                           value="${release.version}"/>
            </manifest>
        </jar>
    </target>

    <target name="verify-artifact" depends="package">
        <available file="${stage.jar}"
                   type="file"
                   property="jar.exists"/>
        <fail unless="jar.exists"
              message="Staging JAR not found"/>

        <!-- Inspect actual JAR entries rather than assuming compile
             success guarantees files were packaged. -->
        <unzip src="${stage.jar}"
               dest="${inspection.dir}"/>

        <available file="${inspection.dir}/demo/Main.class"
                   type="file"
                   property="main.class.in.jar"/>
        <available file="${inspection.dir}/META-INF/MANIFEST.MF"
                   type="file"
                   property="manifest.in.jar"/>

        <fail unless="main.class.in.jar"
              message="JAR missing demo/Main.class"/>
        <fail unless="manifest.in.jar"
              message="JAR missing META-INF/MANIFEST.MF"/>

        <!-- Confirm release version in manifest. -->
        <loadfile property="manifest.text"
                  srcFile="${inspection.dir}/META-INF/MANIFEST.MF"
                  encoding="UTF-8"/>
        <condition property="manifest.version.ok">
            <contains string="${manifest.text}"
                      substring="Implementation-Version: ${release.version}"/>
        </condition>
        <fail unless="manifest.version.ok"
              message="Manifest does not contain expected version"/>

        <!-- Smoke test the JAR itself, not loose class files. -->
        <java jar="${stage.jar}"
              fork="true"
              failonerror="true"
              outputproperty="smoke.stdout"
              errorproperty="smoke.stderr"/>

        <condition property="smoke.ok">
            <equals arg1="${smoke.stdout}"
                    arg2="ant-regression-ok"
                    trim="true"/>
        </condition>
        <fail unless="smoke.ok"
              message="Smoke test output mismatch"/>
    </target>

    <target name="publish-local" depends="verify-artifact">
        <mkdir dir="${dist.dir}"/>
        <copy file="${stage.jar}"
              tofile="${release.jar}"
              overwrite="true"/>

        <available file="${release.jar}"
                   type="file"
                   property="release.jar.exists"/>
        <fail unless="release.jar.exists"
              message="Failed to create dist/demo.jar"/>

        <!-- Prove published copy matches verified artifact. -->
        <checksum file="${stage.jar}"
                  algorithm="SHA-256"
                  property="stage.sha256"/>
        <checksum file="${release.jar}"
                  algorithm="SHA-256"
                  property="release.sha256"/>
        <condition property="published.bytes.match">
            <equals arg1="${stage.sha256}"
                    arg2="${release.sha256}"
                    casesensitive="false"/>
        </condition>
        <fail unless="published.bytes.match"
              message="Published JAR differs in bytes from verified JAR"/>
    </target>

    <!-- Release flow forces wiping prior outputs first. -->
    <target name="release"
            depends="clean,publish-local"/>
</project>
```

**Run clean build:**

```bash
ant -version
java -version
ant release
```

In a workspace with those two input files, the expected flow is:

```text
ant release
   |
   v
clean                  deletes build/, dist/
   |
   v
check-input            requires src/demo/Main.java to exist
   |
   v
prepare -> compile     generates build/classes/demo/Main.class
   |
   v
package                generates build/staging/demo.jar
   |
   v
verify-artifact        checks entries, manifest, java -jar
   |
   v
publish-local          copies -> dist/demo.jar; compares SHA-256
   |
   v
BUILD SUCCESSFUL
```

**Why build the JAR in staging?** If compilation or JAR verification fails, an unverified JAR is never placed in the release directory. While this does not replace transactional/atomic publishing in a real artifact repository, it establishes a clean build rule: **verify first, publish second**.

**Why use `java jar="..." fork="true"`?** The smoke test runs the packaged archive in a child JVM using `Main-Class` from the manifest. Running `<java classname="demo.Main" classpath="build/classes">` could pass even if the JAR lacked entries or had a broken manifest, missing packaging regressions.

**Why check `loadfile`/`contains`?** Launching the JAR proves startup works, not that the declared version is present. The manifest is part of the artifact contract, so read it back from the packaged archive and verify expectations.

**Scope limits of the example:** Launching a JAR with two entries does not prove a large system has every required resource, dependency, signature, or config path. In real applications, expand verification checks to match the deployment contract.

## 5. Failure Cases: Forcing the Build to Fail Under Known Bad Conditions

A regression suite testing only the **happy path** easily misses edits that make Ant "swallow errors." A **negative test** supplies invalid inputs, expects *failure*, and verifies that no valid release artifact is emitted.

### 5.1. Missing Required Source

Because the project allows `-Dsrc.dir=...` to override the source location, you can run:

```bash
ant -Dsrc.dir=missing-source release
```

Expectations:

- `clean` runs first, clearing old `build/` and `dist/`.
- `check-input` does not find `missing-source/demo/Main.java`.
- `<fail>` makes Ant exit with a **non-zero** exit code.
- No `dist/demo.jar` is published.

This tests **validation of mandatory inputs**. If the build still passes by creating an empty JAR or letting `<javac>` find zero sources and quietly succeed, the contract is broken.

### 5.2. Manifest Pointing to a Nonexistent Main Class

Use `main.class` to inject an intentional error:

```bash
ant -Dmain.class=demo.DoesNotExist release
```

`<javac>` still succeeds; `<jar>` still packages a manifest with `Main-Class: demo.DoesNotExist`. However, `<java jar="..." fork="true" failonerror="true">` must fail when the entry point cannot be found. Since `publish-local` runs only after `verify-artifact`, `dist/demo.jar` will not exist after a failed clean release.

This case shows why **verifying the artifact differs from checking file creation**. Checking only that `dist/demo.jar` exists cannot prove the JAR is usable.

### 5.3. Compilation Error

In a test working copy, introduce a small syntax error in `Main.java` and run `ant release`. Expectations:

- `<javac failonerror="true">` fails and stops Ant.
- Neither `package` nor `publish-local` runs.
- Logs identify the failing file/line.
- The build command exits non-zero.

Never intentionally break real release-branch sources to run negative tests. Use a separate fixture or temporary checkout; keep all destructive input modifications strictly inside the test sandbox.

### 5.4. External Tool Failure

If the project uses `<exec>` to run Git, an archiver, a signing tool, or a code generator, test at least two failure classes:

1. **Failed to launch** — executable name/path does not exist or lacks execute permission.
2. **Ran but returned non-zero exit code** — the program failed while processing inputs.

Example invocation in a build step:

```xml
<exec executable="${tool.executable}"
      dir="${basedir}"
      failifexecutionfails="true"
      failonerror="true"
      timeout="30000">
    <arg value="--input"/>
    <arg file="${input.file}"/>
</exec>
```

`failifexecutionfails="true"` handles inability to spawn the process; `failonerror="true"` handles the process exiting non-zero. When a tool is mandatory, both conditions must halt the build. Also inspect outputs from external tools, since a binary can exit `0` yet fail to create the expected output due to contract mismatches or bugs.

### 5.5. How to Test a Command That Is Expected to Fail

A negative test **passes** when the tested command **fails as expected**. If Ant unexpectedly returns `0`, the test itself must fail.

Unix shell example (Linux/macOS):

```bash
#!/bin/sh
set -eu

if ant -Dsrc.dir=missing-source release; then
    echo "ERROR: missing-source build succeeded unexpectedly"
    exit 1
fi

if test -e dist/demo.jar; then
    echo "ERROR: release artifact exists after failed build"
    exit 1
fi

echo "PASS: missing source rejected, no artifact published"
```

PowerShell example:

```powershell
& ant -Dsrc.dir=missing-source release
if ($LASTEXITCODE -eq 0) {
    throw 'ERROR: expected build failure for missing source'
}
if (Test-Path -LiteralPath 'dist/demo.jar') {
    throw 'ERROR: release artifact exists after failed build'
}
Write-Output 'PASS: missing input rejected'
```

Both examples check **exit code** and **post-failure state**. In real codebases, run negative cases in isolated workspaces so they cannot collide with outputs from other tests. If sharing a workspace, ensure every case starts clean and restores data afterward.

### 5.6. Distinguishing Expected Failure from Infrastructure Failure

A negative test can exit non-zero for many reasons: valid validation failure, full disk, missing JDK, unreachable dependencies, or a broken runner. **A non-zero exit code is necessary, not sufficient, to prove the right failure occurred.**

For critical cases, beyond checking the exit code and absence of artifacts, check a specific error marker such as `Missing required source` or a project-defined task error code. When asserting log messages, match stable markers controlled by the build itself rather than full compiler/JDK wording that can change across versions.

The test harness should also separate *test could not run* from *test ran and caught the error*. If Ant or the JDK is missing, CI must report an infrastructure error instead of marking the negative test green simply because the exit code was non-zero.

## 6. Artifact Verification: Proving What Gets Deployed Is Right

### 6.1. Do Not Stop at "File Exists"

A minimal check:

```xml
<available file="dist/demo.jar"
           type="file"
           property="artifact.exists"/>
<fail unless="artifact.exists"
      message="Missing artifact"/>
```

This proves a file exists at that path, but does not answer:

- Is the JAR a valid ZIP archive?
- Was the file freshly built or left over from a prior run?
- Does it contain the right classes, resources, and manifest?
- Do the manifest version and entry point match?
- Does the JAR actually run on the target environment?
- Does it contain forbidden files such as secrets, backups, caches, or machine-specific files?
- Is this JAR safe to publish to a release repository?

Therefore, inspect in **layers** matching the product contract.

### 6.2. Four Layers of JAR/ZIP Inspection

| Layer | Requirements | How to verify |
|---|---|---|
| Physical file | Right name, right path, reasonable size, created by current run | `<available>`; clean/staging; file metadata |
| Archive structure | Valid readable ZIP, required entries present, no forbidden entries | `jar tf`, `<unzip>`, ZIP verification tools |
| Metadata | Correct `Main-Class`, `Implementation-Version`, manifest, release config | Inspect `META-INF/MANIFEST.MF` and resources |
| Behavior | JAR runs/passes smoke/tests; expected stdout and exit code | `java -jar`, `<java fork="true">`, integration tests |

Complex systems can add a fifth layer: **provenance and integrity verification**, such as SHA-256 digests, valid signatures, dependency bills of materials, or provenance attestations tied to the actual release process.

### 6.3. Inspecting Archives with JDK Tools

After building, inspect:

```bash
jar tf dist/demo.jar
jar tvf dist/demo.jar
java -jar dist/demo.jar
```

`jar tf` lists entries; `jar tvf` adds metadata like size and timestamps; `java -jar` exercises the entry point. To inspect the manifest without `unzip`, extract into a dedicated inspection directory:

```bash
mkdir inspection
cd inspection
jar xf ../dist/demo.jar
```

These commands assume the current shell and working directory are appropriate. **Never extract an untrusted archive into a location containing important data.** For external artifacts, use an isolated directory and inspect entry paths against path-traversal risks.

Inside Ant, the example in section 4 uses `<unzip>` into `build/inspection/`, then verifies class and manifest presence directly via `<available>`. This avoids relying on OS-specific `grep` or `unzip` CLI tools.

### 6.4. Checking for Forbidden Contents

Besides required entries, a list of **entries that must never appear** is part of the contract:

- `.env` files or configurations containing tokens/passwords.
- `.git/`, `node_modules/`, caches, and personal logs outside release scope.
- Backup files `*.bak`, `*.tmp`, old builds, and test-only fixtures.
- Build-agent absolute paths or hostnames in metadata, if reproducible builds are required.
- Classes or resources deleted from source that lingered in stale outputs.

Read the entry list and validate it against an allowlist or explicit packaging rules. For pure Java JARs, building `<jar basedir="${classes.dir}">` from a clean classes directory is much safer to control than scooping up the whole project with `<fileset dir=".">`.

### 6.5. Checking Versions and Bundled Components

If the JAR must declare `Implementation-Version: 1.0.0`, checking the manifest is mandatory. If a ZIP distribution must ship `bin/start.sh`, `lib/app.jar`, and `config/default.yml`, verify every required entry. If a release requires all runtime dependencies bundled, a separate smoke test in a clean environment catches missing libraries that running inside an IDE can mask.

When an application relies on external services (databases, message brokers...), separate the **minimal artifact smoke test** from **infrastructure-dependent integration tests**. Do not let an unrelated external service make every local clean build impossible; equally, do not declare a release fully tested without running required integration tests.

## 7. Dedicated Regression Testing for Incremental Builds

Clean builds prove the workflow can reconstruct from source; **incremental regression** tests correctness across repeated builds in the same workspace. Neither replaces the other.

A typical test sequence:

1. Run `ant release` from a clean state; record JAR entries.
2. Edit a valid source file and run compile/package targets **without clean**; verify updated class and behavior.
3. Delete an unused source class; run incremental build; check whether the stale class remains in the JAR.
4. Compare against a clean-build artifact from the same revision. If they are expected to match, differences expose missing stale-output cleanup or packaging flaws.
5. Re-run the target with unchanged inputs; check for unexpected diffs from timestamps, generated versions, or leftover resources.

Short example: suppose `src/demo/Legacy.java` existed; after deleting the Java file, `build/classes/demo/Legacy.class` may stay behind because `<javac>` does not automatically prune `.class` files for deleted sources. `<jar basedir="build/classes">` risks packaging the stale class. Therefore:

- **Clean releases** ensure products contain no stale classes.
- **Incremental packaging** may need stale-output pruning or mandatory clean at release boundaries.
- **Artifact verification** should check for forbidden entries so such issues become observable failures.

Not every local developer invocation needs a full clean (which is slower), but the release pipeline needs an explicit contract for eliminating stale files.

## 8. Organizing a Build Regression Suite in CI

A test matrix separates build logic bugs from platform, tool version, or cache state bugs:

| Category | Scenario | Expected outcome |
|---|---|---|
| Clean positive | Clean workspace, pinned JDK/Ant, `ant release` | Exit `0` and verified artifact produced |
| Artifact positive | List entries, inspect manifest, run smoke | Complete contents, valid metadata, expected exit/output |
| Missing input negative | `src.dir` points to nonexistent folder | Non-zero exit, no release artifact |
| Invalid entry point | Wrong `main.class` | Staging JAR may build, smoke fails, no publish |
| Compile failure | Test source has syntax error | Compiler fails, package/publish never run |
| Tool failure | Missing binary or non-zero exit | Build fails, no false success |
| Repeat clean | Same source/toolchain, clean run twice | Same contract; same digest if byte-reproducible |
| Incremental change | Source/resource edited or deleted | Artifact reflects change without stale files |
| Cross-platform | Supported Windows/Linux/macOS | Consistent behavior and package per contract |

You can structure the suite into three cost tiers:

**Fast tier (every pull request).** Run clean build + artifact verification + key negative cases on a primary platform. Catches common `build.xml` regressions before merge.

**Extended tier (sensitive PRs or scheduled).** Run across multiple OSes, supported Java versions, missing inputs, missing tools, incremental file deletions, and resource packaging. Catches OS differences and edge cases.

**Release tier (approved tag/revision).** Run release on a clean workspace/runner, verify final artifact, metadata, signatures, digests, dependencies, and required smoke/integration tests before allowing publish jobs to proceed.

Even when CI uses caches for speed, retain a job **that does not depend on cached compile outputs**. Otherwise missing dependencies or unrebuildable outputs can stay hidden.

### 8.1. Checking Exit Codes from Ant Processes

When CI invokes Ant through a script, the orchestration script itself must stop if Ant fails unexpectedly.

Shell:

```bash
#!/bin/sh
set -eu
ant release
test -f dist/demo.jar
java -jar dist/demo.jar
```

PowerShell:

```powershell
& ant release
if ($LASTEXITCODE -ne 0) {
    throw 'Ant release failed'
}
if (-not (Test-Path -LiteralPath 'dist/demo.jar')) {
    throw 'Missing release artifact'
}
& java -jar dist/demo.jar
if ($LASTEXITCODE -ne 0) {
    throw 'JAR smoke test failed'
}
```

A pipeline can falsely report green if a script ignores `$LASTEXITCODE` or masks an earlier failure with a trailing successful command. That is a bug in **the build test suite**, not just `build.xml`.

### 8.2. Useful Evidence to Capture for Maintenance

For each run, save the following evidence in CI artifacts/logs:

- Source revision, Ant/JDK versions, OS/architecture.
- Commands/targets executed along with non-secret parameters.
- Exit codes and names of executed positive/negative cases.
- Entry lists or metadata verified inside artifacts.
- SHA-256 of the final artifact when digest tracking aids comparison.
- Failure logs and paths of verified artifacts.

Recording **digests alongside revisions** enables traceability and comparison, though it alone does not guarantee reproducibility or provenance trust. Pair it with source/toolchain controls and publishing policies per project standards.

## 9. Regression Testing When Editing `build.xml`: Matching Cases to Changes

Not every edit needs to trigger every external subsystem, yet you should evaluate its impact against **build contracts**.

| Change | Primary risk | Cases to prioritize |
|---|---|---|
| Edit `srcdir`, `destdir` paths | Wrong sources compiled, stale classes left | Clean, missing input, JAR class entries |
| Edit `<copy>` and `fileset` | Missing or extra resources | Required and forbidden entry checks |
| Change `Main-Class` or manifest | JAR fails to run, wrong version | Manifest check, `java -jar` |
| Add `<exec>` | Errors swallowed, missing binary on CI | Non-zero exit, missing tool, probe, cross-platform |
| Add `<taskdef>`/antlib | Wrong classpath, missing task, dependency drift | Clean build on fresh runner, pin dependencies |
| Change target `depends` | Wrong execution order, skipped checks | Clean/release, negative tests, gate checks |
| Change timestamp/version settings | Unintended artifact changes | Compare metadata and digests if required |
| Change compression/signing | Invalid JAR/ZIP or broken signature | Archive validation and signature verify |
| Add caching/incremental logic | Stale output reused | Clean vs incremental comparison |
| Change output paths | Wrong or stale file published | Verify exact final artifact path |

Here is a **very easy-to-miss regression**:

```xml
<target name="release" depends="package,verify-artifact"/>
```

If `package` writes directly to `dist/demo.jar` and `verify-artifact` fails afterward, a broken file already sits in the release location. Prefer **staging + verify + publish-local** as in the full example, and treat external publishing as a separate step gated behind all verification checks passing.

Another common regression is dropping `failonerror="true"` from `<exec>`: a signer or generator fails, yet `ant release` still reports success. A negative case where the tool exits non-zero catches this mistake immediately.

## 10. Avoiding Flaky Tests and False Conclusions

### 10.1. Time- or Network-Dependent Tests

If core build regression tests call internet APIs, depend on system clocks, or hit external servers, failures can be unrelated to build changes. Use local fixtures and pinned inputs for core build regression; isolate network-dependent integration tests in a separate tier with clear preconditions.

### 10.2. Differing Hashes Do Not Always Mean Functional Regression

When artifact hashes differ across two environments, first check: are sources identical, are JDK/Ant versions identical, are archive/manifest timestamps normalized, and is entry ordering deterministic? If release rules require **byte-for-byte reproducibility**, every diff must be investigated. If only functional equivalence is required, a differing hash is an analytical cue rather than a substitute for structure and behavior checks.

### 10.3. Negative Tests Failing for the Wrong Reason

For example, a missing-source test exits non-zero because the JDK is not installed. If the test runner only checks the exit code, it reports a false **PASS**. Add prerequisite checks and assert stable error markers emitted by Ant itself, separating infrastructure failures cleanly.

### 10.4. Stale Artifacts Producing False Test Results

If `dist/demo.jar` already exists from a previous successful build, a failed build can leave that file behind. A "fails and produces no JAR" test must start clean or in a fresh workspace; real release pipelines should keep staging separate from final output and never reuse stale outputs as new results.

### 10.5. Testing Loose Classes Without Testing the Archive

Running `java -cp build/classes demo.Main` proves only that classes in the build directory run; it does not prove the JAR has the right manifest or packaged entries. **Always smoke-test the actual artifact** when the release contract is a runnable JAR.

### 10.6. Overwriting Inputs or Fixtures During Tests

Run negative cases on isolated copies, test folders, or fixture files. Never point `clean` at source folders or modify real files just to stage a failure test. Destructive test suites undermine confidence in the maintenance process.

### 10.7. Setting Expectations Too Weakly

Checks such as "log contains BUILD SUCCESSFUL", "JAR file exists", or "JAR size > 0" are helpful yet far too weak on their own. Projects should enforce at least the conditions representing **how the artifact is actually used**: required classes/resources, valid metadata, successful launch/initialization, and no publishing on failure.

## 11. Handoff Acceptance Criteria After Build Maintenance

Once an Ant change is complete, the maintainer should be able to answer these questions with evidence:

| Question | Expected evidence |
|---|---|
| Does it build from a clean state? | Clean release log in a fresh workspace, exit 0 |
| Does it depend on stale outputs? | Comparison after deleting build/dist vs incremental run |
| Does Ant halt on missing inputs? | Missing-source negative test, non-zero exit |
| Does Ant halt before packaging on compile errors? | Compiler failure, no release artifact present |
| Does Ant fail when external tools fail? | Non-zero exit and missing-executable cases |
| Does the artifact contain all required components? | JAR entry listing and resource checks |
| Is metadata accurate? | Checked manifest, version, and entry point |
| Does the artifact actually work? | Smoke test on the JAR/ZIP itself |
| Can a bad artifact be published accidentally? | Only promoted from staging to dist after verification |
| Does CI report status accurately? | Ant exit codes checked; negative tests cannot false-pass |
| Which OS/JDK versions are supported? | Matrix run across defined environments |
| Is the build traceable? | Revision, toolchain, logs, and digests recorded |

These are **maintenance process criteria**, not a rule to cram every check into one target. Some checks live in `build.xml`, some in CI scripts, and some in release jobs. What matters is that every mandatory condition is enforced before an artifact is considered valid.

## 12. Practice Exercises

### Exercise 1 — Clean Build and Valid Artifact

Create `build.xml` and `src/demo/Main.java` from section 4 and run `ant release`. Inspect `build/staging/demo.jar` and `dist/demo.jar`. Use `jar tf` and `java -jar` to inspect the archive's actual contents and output. Note all checks performed by `verify-artifact`.

### Exercise 2 — Missing Source Negative Case

Run `ant -Dsrc.dir=missing-source release` in a test workspace. Check **both** the exit code and the absence of `dist/demo.jar`. Explain `check-input`'s role and why relying solely on `<javac>`'s default behavior when sources are missing is unsafe.

### Exercise 3 — Wrong Manifest Negative Case

Run `ant -Dmain.class=demo.DoesNotExist release`. Inspect why `package` can create a JAR in `build/staging` while `verify-artifact` fails. Answer: why must `dist/demo.jar` remain absent, and what risk arises if `package` writes straight to `dist/`?

### Exercise 4 — Stale Class Regression

In a project copy, add `src/demo/Legacy.java` and compile. Delete the Java file, then run `ant package` **without clean** to observe `Legacy.class` lingering in the JAR. Next run `ant release` and compare entry lists. Discuss when a pipeline must force clean and when stale-output pruning can be used.

### Exercise 5 — Design a Regression Table for a Real Project

Pick an Ant project producing a JAR/ZIP or generated resources. Define at least one case for each category: **clean positive**, **negative input/tool failure**, and **artifact verification**. For each case, specify inputs, target, expected exit code, output files, and verification checks. If the project supports multiple OSes, state which environments must run each case.

## References

- Apache Ant — [Targets](https://ant.apache.org/manual/targets.html): targets, `depends`, `if`/`unless`, and execution order.
- Apache Ant — [Delete task](https://ant.apache.org/manual/Tasks/delete.html): deleting output directories/files in `clean`.
- Apache Ant — [Javac task](https://ant.apache.org/manual/Tasks/javac.html): compilation and attributes affecting incremental compilation.
- Apache Ant — [Jar task](https://ant.apache.org/manual/Tasks/jar.html): manifests, packaging, and archive controls.
- Apache Ant — [Unzip task](https://ant.apache.org/manual/Tasks/unzip.html), [Available task](https://ant.apache.org/manual/Tasks/available.html), and [Checksum task](https://ant.apache.org/manual/Tasks/checksum.html): inspecting files and artifact contents.
- Apache Ant — [Java task](https://ant.apache.org/manual/Tasks/java.html): smoke-testing Java apps/JARs in a child JVM, handling exit codes and output.
- Apache Ant — [Exec task](https://ant.apache.org/manual/Tasks/exec.html): external tools, `failonerror`, `failifexecutionfails`, `resultproperty`.
- Apache Ant — [Fail task](https://ant.apache.org/manual/Tasks/fail.html), [Condition task](https://ant.apache.org/manual/Tasks/condition.html), and [LoadFile task](https://ant.apache.org/manual/Tasks/loadfile.html): expressing required conditions and intentional failures.

**Key takeaway:** A change to `build.xml` is trustworthy only after proving the workflow **builds cleanly from source**, **rejects representative failure conditions**, and **produces the exact artifact actually used or deployed**. Clean runs, failure cases, and artifact verification form three distinct layers of evidence; combining them into a repeatable regression contract lets you maintain Ant without accidentally breaking release paths.
