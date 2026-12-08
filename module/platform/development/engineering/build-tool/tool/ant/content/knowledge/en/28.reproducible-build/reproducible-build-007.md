# Verifying Two Builds Using Checksums and Artifact Content Comparison in Apache Ant

## 1. Why Compare Artifacts from Two Builds?

A project can run `ant dist` successfully twice yet produce two different JAR files. The `BUILD SUCCESSFUL` message only confirms that the Ant tasks finished; it **does not prove** that the output bytes are identical.

In the topic of **Reproducible Builds**, the central question is:

> Given the same source code, the same inputs, and the same controlled toolchain, do two independent builds produce the exact same set of artifacts and identical byte contents?

We need to check at two levels:

1. **Artifact level:** Do the list of relative paths, file count, and SHA-256 hash of each output file match?
2. **Internal content level:** If a JAR/ZIP has a different checksum, which internal entries actually changed? Or did only archive metadata (timestamps, entry ordering, compression, file permissions) differ?

For instance, two builds of `dist/demo.jar` may run identically yet differ in bytes due to timestamps stored in the ZIP. Conversely, two JARs sharing the same filename do not necessarily contain identical `.class` files, resources, or manifests.

### Verification Criteria and Limitations

| Check | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Both `ant dist` runs succeed | Both build runs completed | Artifacts are identical |
| Two files have the same size | Byte counts match | Byte contents match |
| SHA-256 of the same file matches | Very strong basis to treat byte contents as identical | Entire artifact set or application behavior is identical |
| Relative path lists and SHA-256 of **all** artifacts match | The compared file set has identical byte contents | Executable permissions, symlinks, empty directories, or runtime environments match |
| Extracting two JARs yields identical entry contents | Extracted payloads match | Raw bytes of the two original JAR files match |

SHA-256 is a cryptographic hash function producing a 256-bit digest. The probability of accidental collision is negligible, making it suitable for verifying build artifacts. Even so, if **direct** byte-by-byte confirmation is needed, you can pair it with `cmp`/binary comparison; checksums do not replace controlling input provenance, testing, or verifying release signatures.

## 2. Defining Input and Output Boundaries

For a comparison to be meaningful, you first need to know exactly what Ant produces and what can influence the output.

~~~text
                          CONTROLLED INPUTS
  source code + resources + build.xml + dependencies + JDK + Ant
                                  |
                                  v
                           ant clean dist
                                  |
                                  v
                       dist/ (artifacts to measure)
                                  |
                       save independent snapshots
                                  |
                  +---------------+---------------+
                  |                               |
             run-1/dist                      run-2/dist
                  |                               |
                  +----- file set + SHA-256 ------+
                                  |
                         compare, analyze
~~~

Details to pin and record before both runs:

- **Source code and resources:** same commit or identical source tree; do not modify files between runs.
- **Ant configuration:** same `build.xml`, `.properties` files, and `-D...` arguments; explicitly designate the publishing target, such as `dist` or `package`.
- **Toolchain:** same versions of Ant, Java/JDK, compiler, and any tools invoked via `<exec>`.
- **Dependencies:** same versions and exact dependent JAR contents; ideally pin versions and verify input dependency checksums. External artifact changes can alter outputs even when source code is untouched.
- **Environment:** align locale, timezone, charset, relevant environment variables, paths, OS, and file permissions in baseline checks.
- **Output scope:** compare only artifacts intended for delivery or deployment, such as all of `dist/`. Do not accidentally include run logs, snapshot directories, or extra generated checksum files inside the comparison scope.

Start with **two consecutive clean builds on the same machine**, then escalate to two checkout directories, two CI runners, or two independent machines. Matching checksums on one machine provide evidence for the tested scenario, not automatic proof of cross-environment reproducibility.

## 3. Sample Ant Project for Practice

Consider a small Java project with this layout:

~~~text
ant-demo/
├── build.xml
└── src/
    └── example/
        └── Hello.java
~~~

`src/example/Hello.java`:

~~~java
package example;

public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello from Ant");
    }
}
~~~

`build.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-demo" default="dist" basedir=".">
    <property name="src.dir" location="src"/>
    <property name="build.dir" location="build"/>
    <property name="dist.dir" location="dist"/>

    <target name="clean">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="compile">
        <mkdir dir="${build.dir}/classes"/>
        <javac srcdir="${src.dir}"
               destdir="${build.dir}/classes"
               includeantruntime="false"
               encoding="UTF-8"
               release="17"/>
    </target>

    <target name="dist" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/demo.jar"
             basedir="${build.dir}/classes">
            <manifest>
                <attribute name="Main-Class" value="example.Hello"/>
            </manifest>
        </jar>
    </target>

    <target name="checksum" depends="dist">
        <checksum file="${dist.dir}/demo.jar"
                  algorithm="SHA-256"
                  property="demo.sha256"/>
        <echo message="demo.jar SHA-256: ${demo.sha256}"/>
    </target>
</project>
~~~

This example uses **JDK 17 or later** and an Ant version supporting the `release` attribute on `javac` (Ant 1.9.8 or later; Ant 1.10.x is recommended). `includeantruntime="false"` avoids automatically mixing Ant runtime libraries into the compile classpath. `encoding="UTF-8"` specifies source encoding. The `jar` task packages `.class` files, but this sample configuration **does not yet guarantee a strictly reproducible JAR**: entry timestamp metadata still needs to be checked.

From inside `ant-demo`, record:

~~~bash
ant -version
java -version
ant -p
~~~

If using Git, also record `git rev-parse HEAD` and working tree status. `ant -p` lists exposed targets; in real projects, substitute `dist` with your corresponding packaging target.

## 4. Running Two Clean Builds and Saving Two Snapshots

The key is to **clean old outputs every time**, then copy the artifacts out before the next run executes `clean`. Never compare a clean build against an incremental build: caches or leftover files can mask issues.

### Method A — Bash (Linux or macOS)

Run from the directory containing `build.xml`:

~~~bash
set -euo pipefail

evidence="../ant-build-evidence"
if [ -e "$evidence/run-1" ] || [ -e "$evidence/run-2" ]; then
    echo "Snapshot đã tồn tại; chọn thư mục evidence mới."
    exit 1
fi
mkdir -p "$evidence"

ant clean dist
cp -R dist "$evidence/run-1"

ant clean dist
cp -R dist "$evidence/run-2"
~~~

This yields two independent artifact trees:

~~~text
ant-build-evidence/
├── run-1/
│   └── demo.jar
└── run-2/
    └── demo.jar
~~~

Note: `ant clean` is safe only when the project's `clean` target is strictly scoped to build outputs. Know what the target deletes; here it only deletes `build/` and `dist/`. The `ant-build-evidence` directory sits **outside** both directories so it is neither deleted nor swept into the second build's outputs.

### Method B — PowerShell (Windows)

~~~powershell
$project = (Get-Location).Path
$evidence = Join-Path (Split-Path -Parent $project) "ant-build-evidence"
$run1 = Join-Path $evidence "run-1"
$run2 = Join-Path $evidence "run-2"

if ((Test-Path $run1) -or (Test-Path $run2)) {
    throw "Snapshot đã tồn tại; chọn thư mục evidence mới."
}
New-Item -ItemType Directory -Path $evidence -Force | Out-Null

ant clean dist
if ($LASTEXITCODE -ne 0) { throw "Build 1 thất bại" }
Copy-Item -LiteralPath (Join-Path $project "dist") -Destination $run1 -Recurse

ant clean dist
if ($LASTEXITCODE -ne 0) { throw "Build 2 thất bại" }
Copy-Item -LiteralPath (Join-Path $project "dist") -Destination $run2 -Recurse
~~~

For projects with multiple published files, copy the **entire output tree**, not just the main JAR. If one run omits a resource, the file-set comparison script below will catch it.

## 5. Comparing Checksums of a Single Artifact

With both snapshots saved, compute SHA-256 independently:

~~~bash
# Linux (typically has sha256sum)
sha256sum ../ant-build-evidence/run-1/demo.jar
sha256sum ../ant-build-evidence/run-2/demo.jar

# macOS (includes shasum)
shasum -a 256 ../ant-build-evidence/run-1/demo.jar
shasum -a 256 ../ant-build-evidence/run-2/demo.jar
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash ../ant-build-evidence/run-1/demo.jar -Algorithm SHA256
Get-FileHash ../ant-build-evidence/run-2/demo.jar -Algorithm SHA256
~~~

Be sure to **compare the digest column**, not the entire printed line: the `run-1` and `run-2` paths naturally differ. Illustrative example:

~~~text
run-1/demo.jar   SHA-256 = 0123...abcd
run-2/demo.jar   SHA-256 = 0123...abcd   => MATCH

run-1/demo.jar   SHA-256 = 0123...abcd
run-2/demo.jar   SHA-256 = 89ab...ef01   => DIFFERENT
~~~

The abbreviated strings above are for explanation only; real checksums must have all **64 hexadecimal characters**. When logging reports or performing automated checks, always store the full value and never compare only the first few characters.

### Using Ant's Built-in `<checksum>` Task

The `checksum` target in the sample `build.xml` is configured as:

~~~xml
<checksum file="${dist.dir}/demo.jar"
          algorithm="SHA-256"
          property="demo.sha256"/>
<echo message="demo.jar SHA-256: ${demo.sha256}"/>
~~~

Run `ant clean checksum` for **each** build and save the digest with the snapshot. Ant can generate or verify checksums, but proving reproducibility requires comparing **two independent results**. Do not run the `checksum` target once and draw a conclusion.

## 6. Comparing the Entire Artifact Tree: Relative Paths + SHA-256

A matching `demo.jar` is not enough if `dist/` also contains `config.properties`, documentation, scripts, or other JARs. A useful comparison baseline is a **manifest**: a mapping from relative paths to the full checksum of every file.

Example:

~~~text
app.jar               2c... (full SHA-256)
config/app.properties 8f... (full SHA-256)
scripts/start.sh       71... (full SHA-256)
~~~

Filenames must match because `app.jar` and `old/app.jar` are not in the same release location. Sort filenames for deterministic output, then compare both the **set of names** and the **digests**.

Save the following as `compare_artifacts.py` (this is an illustrative Python 3 script that runs on Linux, macOS, or Windows):

~~~python
from hashlib import sha256
from pathlib import Path
import sys


def hash_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(root: Path) -> dict[str, str]:
    if not root.is_dir():
        raise ValueError(f"Không tìm thấy thư mục sản phẩm: {root}")

    result = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Chưa hỗ trợ so sánh symbolic link: {path}")
        if path.is_file():
            relative_path = path.relative_to(root).as_posix()
            result[relative_path] = hash_file(path)

    if not result:
        raise ValueError(f"Thư mục sản phẩm không chứa tệp nào: {root}")
    return result


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: python compare_artifacts.py RUN1_DIR RUN2_DIR")
        return 2

    try:
        first = build_manifest(Path(sys.argv[1]))
        second = build_manifest(Path(sys.argv[2]))
    except (OSError, ValueError) as error:
        print(f"INPUT_ERROR: {error}", file=sys.stderr)
        return 2

    different = False
    for name in sorted(first.keys() | second.keys()):
        if name not in first:
            print(f"ONLY_RUN_2  {name}  SHA256={second[name]}")
            different = True
        elif name not in second:
            print(f"ONLY_RUN_1  {name}  SHA256={first[name]}")
            different = True
        elif first[name] != second[name]:
            print(f"DIFFERENT   {name}")
            print(f"  run-1 SHA256={first[name]}")
            print(f"  run-2 SHA256={second[name]}")
            different = True
        else:
            print(f"MATCH       {name}  SHA256={first[name]}")

    if different:
        print("RESULT: FAIL - Tập sản phẩm hoặc nội dung byte khác nhau")
        return 1

    print(f"RESULT: PASS - {len(first)} tệp giống nhau theo SHA-256")
    return 0


if __name__ == "__main__":
    sys.exit(main())
~~~

Run (on Windows you can use `py -3` instead of `python3`):

~~~bash
python3 compare_artifacts.py +  ../ant-build-evidence/run-1 +  ../ant-build-evidence/run-2
~~~

The script uses three exit codes:

| Exit Code | Meaning | Usage in CI |
| --- | --- | --- |
| `0` | File list and SHA-256 hashes all match | Allow next step |
| `1` | Missing/extra files or checksum mismatch | Mark reproducibility check as failed |
| `2` | Invalid arguments, empty/missing directory, or read error | Fix experiment configuration |

The script reads in 1 MiB chunks to avoid loading large JARs entirely into RAM. It intentionally rejects symbolic links instead of silently treating symlink targets as regular files. If artifacts include symlinks, execute bits, special attributes, or deployment-significant empty directories, extend the manifest to compare those factors too.

**Example result interpretation**:

~~~text
MATCH       demo.jar  SHA256=<64-matching-characters>
RESULT: PASS - 1 tệp giống nhau theo SHA-256
~~~

or:

~~~text
DIFFERENT   demo.jar
  run-1 SHA256=<digest-1>
  run-2 SHA256=<digest-2>
RESULT: FAIL - Tập sản phẩm hoặc nội dung byte khác nhau
~~~

From here, determine **why** an artifact differs rather than guessing bugs in the source code.

## 7. When JARs Have Different Checksums: Comparing Internal Contents

A JAR is a form of ZIP. Separate two comparisons:

- **Whole JAR file:** differing checksums mean at least one byte-level difference in the archive.
- **Extracted payload:** internal `.class` files, `META-INF/MANIFEST.MF`, and resources may still match; the difference lies in metadata or packaging.

### Step 1 — List Entries

~~~bash
jar tf ../ant-build-evidence/run-1/demo.jar
jar tf ../ant-build-evidence/run-2/demo.jar
~~~

`jar tf` prints entry names and ordering; it is useful for spotting missing/extra files, though it does **not** show which entry changed bytes. If `unzip` is available, use:

~~~bash
unzip -lv ../ant-build-evidence/run-1/demo.jar
unzip -lv ../ant-build-evidence/run-2/demo.jar
~~~

The verbose listing shows sizes, timestamps, and compression methods (exact columns vary by `unzip` version). Archive metadata can differ even when the content bytes of every entry match.

### Step 2 — Extract to Two Fresh Directories, Then Compare Hashes

~~~bash
mkdir -p ../ant-build-evidence/unpacked-1
mkdir -p ../ant-build-evidence/unpacked-2

(cd ../ant-build-evidence/unpacked-1 && jar xf ../run-1/demo.jar)
(cd ../ant-build-evidence/unpacked-2 && jar xf ../run-2/demo.jar)

python3 compare_artifacts.py +  ../ant-build-evidence/unpacked-1 +  ../ant-build-evidence/unpacked-2
~~~

This procedure is meant for **trusted** artifacts produced by your own pipeline; do not extract untrusted archives into sensitive directories.

**Three scenarios to distinguish:**

1. **JAR hashes differ, all extracted entry hashes match:** logical data in the entries matches; inspect entry timestamps, entry ordering, compression method/level, ZIP attributes, extra fields, or archive metadata.
2. **A `.class` entry differs:** inspect JDK/`javac`, annotation processors, input ordering, generated code, absolute paths, time-derived constants, or compiler flags.
3. **`META-INF/MANIFEST.MF` or a resource differs:** inspect build-time attributes, auto-incrementing versions, host paths, environment values, charset/line endings, or config files filtered with Ant properties.

If two JARs have identical extracted contents yet different JAR bytes, do not call them **bit-for-bit reproducible**. What gets shipped in a release is the intact JAR file, including its packaging metadata.

### Step 3 — Isolate the Cause in the Build Script

Example of a non-deterministic configuration:

~~~xml
<tstamp/>
<jar destfile="${dist.dir}/demo.jar"
     basedir="${build.dir}/classes">
    <manifest>
        <attribute name="Build-Date" value="${DSTAMP}"/>
        <attribute name="Build-Time" value="${TSTAMP}"/>
    </manifest>
</jar>
~~~

`<tstamp>` generates values from the host clock. If two runs occur at different times, the manifest and SHA-256 can change even when source code is unchanged. In pipelines requiring reproducibility, **remove time-varying data** from the artifact, or replace it with a deterministic value derived from well-defined inputs, such as a standardized release timestamp.

Even without `Build-Time` in the manifest, newly compiled `.class` files still get fresh filesystem modification times; during ZIP/JAR packaging, entry timestamps can enter the archive. Inspect your actual Ant/ZIP configuration to normalize entry timestamps and ordering at packaging time. Do not assume `clean` automatically makes archive metadata deterministic.

## 8. Diagnostic Table for Common Discrepancies

| Observation After Two Builds | Likely Cause | Investigation/Fix Direction |
| --- | --- | --- |
| Same filenames, different JAR hash; extracted files match | ZIP timestamps, entry order, compression method, permissions/extra fields | Inspect `unzip -lv` and packaging tool; normalize metadata before release |
| `MANIFEST.MF` differs | `<tstamp>`, `Build-Time`, auto-incrementing version, host paths | Remove variable data or derive from fixed inputs |
| `.class` file differs | Different JDK/compiler, generated sources, annotation processor, input ordering | Record `java -version`, pin processor versions, inspect class via `javap -v` |
| Properties, YAML, or JSON files differ | Environment variable filtering, charset, locale, data generation order | Define encoding, sort inputs, remove host info |
| One run has missing/extra files | Target fails to produce full output, stale leftover files, environment conditions | Check `clean`, target dependencies, and `if/unless` conditions |
| Only machine A and B differ | Different OS/JDK/Ant/timezone/line endings, external dependencies | Compare toolchains, environment variables, and end-to-end inputs |
| SHA matches, yet file fails on another machine | Different runtime or unbundled deployment components | Check dependencies/runtime and run a separate runtime test |

Tips during inspection:

- Use `javap -v -classpath path/to/demo.jar example.Hello` to inspect Java class details when suspecting a differing `.class`.
- For text files, use a diff tool to view changed lines while also checking BOM, `CRLF/LF` newlines, and encoding.
- For nested JARs inside JARs or binary resources, per-entry checksums pinpoint the specific differing sub-file.
- A mismatched hash does not identify the **cause**; locate the first differing entry, trace how it is generated, and repeat controlled experiments.

## 9. Integrating Comparison into the CI Pipeline

A reproducibility verification job can follow this sequence:

~~~text
Checkout a pinned commit
    |
    v
Record Ant/JDK/dependencies and build config
    |
    v
ant clean dist  ---> save dist as run-1/
    |
    v
ant clean dist  ---> save dist as run-2/
    |
    v
compare_artifacts.py run-1/ run-2/
    |
    +-- exit 0 --> PASS: save manifest/checksums, continue pipeline
    |
    +-- exit 1 --> FAIL: save both snapshots + diffs for analysis
    |
    +-- exit 2 --> ERROR: recheck job directories/inputs
~~~

At a basic level, `ant clean dist` and `python3 compare_artifacts.py ...` can be invoked directly in CI. Configure CI to **fail** on any non-zero exit code, and archive the SHA-256 log, commit, Ant/JDK versions, and both artifacts for investigation.

For stronger verification, run two builds in **two independent workspaces** from the same commit with pinned dependencies; use the same toolchain first, then test across distinct environments (if cross-host reproducibility is targeted). Two runs in the same directory may still share caches outside `build/` that `clean` does not erase. Therefore, a PASS result should be reported alongside its tested environment scope and actual level of isolation.

In the report, you can record:

~~~text
Commit: <git-commit>
Ant: <ant-version>
JDK: <java-version>
Target: clean dist
Snapshot 1: run-1/
Snapshot 2: run-2/
Files compared: <N>
Checksum algorithm: SHA-256
Result: PASS or FAIL
Differences: <paths + corresponding digests, if any>
~~~

Do not merely record "build succeeded." A report with paths and digests documents **exactly what was verified**.

## 10. Mistakes That Render Verification Meaningless

1. **Skipping `clean`:** the second run reuses old class files or archives, creating a false match.
2. **Comparing only names and sizes:** identical names and lengths can still contain different bytes.
3. **Hashing only the main JAR:** misses resources, scripts, or dependencies sitting beside the JAR in the release.
4. **Extracting, seeing matching contents, and declaring the JARs byte-identical:** ignores timestamps, ZIP order, compression, and archive metadata.
5. **Leaving the two snapshots inside the next build's input tree:** alters copy scopes, resource scans, or packaging targets.
6. **Writing checksum files into `dist/` itself between runs:** introduces artificial differences into the output set.
7. **Using two dependencies with the "same version" but different bytes:** external or snapshot dependencies can mutate; pin content digests when needed.
8. **Comparing only the first few characters of SHA-256:** use full digests and verify the full path set as well.
9. **Ignoring exit codes:** the script prints `FAIL`, yet CI proceeds as if it succeeded.
10. **Conflating reproducible builds with program correctness:** artifact comparison and functional testing answer two different questions.

## 11. Hands-On Self-Guided Exercises

**Run A — Establish a baseline:** create the sample project, run `ant clean dist` twice, save `run-1`/`run-2`, compare the JAR's SHA-256, and run the file-set comparison script. Record both PASS and FAIL results. If FAIL, unpack the JAR and identify the differing entry.

**Run B — Intentionally change an input:** change the string `Hello from Ant` to `Hello from Ant v2` between runs, then rerun the procedure on two new snapshots. The JAR hash must differ and the extracted `example/Hello.class` hash will differ too. This experiment proves the comparison tool detects genuine product changes.

**Run C — Investigate metadata:** revert to the same commit, add a time attribute to the manifest as in the `<tstamp>` example, and run two builds at different times. Observe how the full-JAR checksum and manifest content change. Remove the time field, then investigate timestamps/packaging further if the archive still differs.

**Run D — Broaden scope:** add a resource file in `dist/` or generate two artifacts, then verify the script catches a case where one run misses a file even when the main JAR's checksum matches.

### Self-Check Questions

- Why do two `BUILD SUCCESSFUL` lines not prove a reproducible build?
- If `demo.jar` has a different SHA-256 yet all extracted entries match, where should you look for the cause?
- Why must you compare relative paths and the entire `dist/` tree instead of hashing just one JAR?
- What does a PASS from two clean builds on the same machine prove, and what does it not yet prove?
- If CI reports `ONLY_RUN_2 config/app.properties`, is that a checksum mismatch or an artifact-set mismatch?

**Conclusion:** A verifiable Ant build check must keep inputs constant, run two clean builds, store artifacts separately, compare **relative path sets and full SHA-256 digests**, and analyze JAR/ZIP internals whenever discrepancies arise. When all artifacts match, you have concrete evidence of reproducibility within the tested scope; when they differ, the manifest and entry comparison show where to start investigating.
