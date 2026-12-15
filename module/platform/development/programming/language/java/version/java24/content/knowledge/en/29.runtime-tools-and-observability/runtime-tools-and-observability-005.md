# Extracting JARs with `--keep-old-files` and `--dir` in JDK 24's `jar` Tool

## 1. Why Do These Two Extraction Options Matter?

A **JAR** (*Java Archive*) file is a ZIP-based archive typically containing `.class` files, resources, metadata under `META-INF/`, and sometimes a module descriptor `module-info.class`. When investigating a dependency, inspecting resources, extracting a build for comparison, or preparing a distribution, we commonly use the **`jar` tool** bundled with the JDK.

Previously, when extracting with `jar -xf app.jar`, entries were placed into the **current working directory**; if a file already existed at the same path, the version from the archive would **overwrite** it. This was inconvenient when you wanted to preserve locally edited files or extract an archive into **a separate destination directory** without changing the working directory.

**JDK 24** adds two capabilities for extraction operations:

1. **JDK-8335912:** `-k` or `--keep-old-files` — **do not overwrite existing files** at the destination.
2. **JDK-8173970:** `--dir DIR` or `-C DIR` **in extract mode** — extract entries into **DIR**, instead of forcing extraction into the working directory.

This is the lesson **"Extracting JARs with --keep-old-files and --dir in JDK 24's jar Tool"** in the **Runtime Tools and Observability** chapter of module **JAVA_VERSION_JAVA24**. Although the topic sits in the tools chapter, `jar` is an **archive manipulation tool**, not a runtime monitoring system like JFR or JMX. It helps inspect contents before/after extraction and supports investigative or deployment tooling.

> **Currency as of 29/11/2026:** Both `--keep-old-files` and `--dir` are official in **JDK 24** and remain documented in **JDK 25–27**. They are **not preview features** and do not require `--enable-preview`. When building new workflows, prefer the explicit long syntax; the short form `jar -xkf file.jar -C out` remains valid. **`--keep-old-files` is not a mechanism for JAR provenance authentication, integrity verification, or atomic updates**.

Sources: [Oracle JDK 24 Consolidated Release Notes — JDK-8335912 and JDK-8173970](https://www.oracle.com/java/technologies/javase/24all-relnotes.html), [Oracle JDK 24 `jar` manual](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html), and [Oracle JDK 27 `jar` manual](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html).

**After this lesson**, you will be able to choose accurately when to overwrite or keep; extract into a separate folder; extract a specific entry; distinguish the meaning of `-C` during creation versus extraction; verify results across operating systems; and avoid confusing preserving existing files with protecting against untrusted archives.

## 2. Overview of Relevant `jar` Modes

### 2.1. `jar` Is a Program Bundled with the **JDK**

To check which JDK version's tool you are running:

```bash
java --version
jar --version
jar --help
```

If `java` comes from JDK 24 while `jar` on `PATH` comes from JDK 21 or another distribution, the new options may not exist or behave differently. In multi-JDK environments, invoke **`$JAVA_HOME/bin/jar`** (Bash/Linux/macOS) or `%JAVA_HOME%\bin\jar.exe`/`$env:JAVA_HOME\bin\jar.exe` depending on your Windows shell so you use the matching toolchain.

| Operation | Basic command | Meaning |
| --- | --- | --- |
| **Create** | `jar --create --file demo.jar -C classes .` | Creates a JAR from files in `classes`; here `-C` handles **input source** |
| **List** | `jar --list --file demo.jar` | Lists **entry names** without extracting |
| **Extract** | `jar --extract --file demo.jar` | Extracts **all entries into working directory**, possibly overwriting |
| **Extract to destination** | `jar --extract --file demo.jar --dir out` | Extracts entries into `out`, still overwrites existing files by default |
| **Extract without overwriting** | `jar --extract --keep-old-files --file demo.jar` | Extracts into working directory, keeping existing files |
| **Combined** | `jar --extract --keep-old-files --file demo.jar --dir out` | Extracts into `out` and **preserves already existing files** |
| **View entries being processed** | `jar --extract --verbose --file demo.jar --dir out` | Prints extraction details for diagnostics |

**`-x` and `--extract` are the same mode**; `-f`/`--file` specifies the source file; `-t`/`--list` only reads the table of contents; `-v`/`--verbose` adds detail. **`-k` and `--dir` are extract options** and do not change how `jar --create` or `java -jar` works.

### 2.2. Quick Decision Diagram

```mermaid
flowchart TD
    A[Need to inspect or extract a JAR?] --> B{Only view entry list?}
    B -->|Yes| L[jar --list --file archive.jar]
    B -->|No| C{Separate target directory?}
    C -->|Yes| D[Add --dir OUT]
    C -->|No| E[Target is working directory]
    D --> F{Keep existing files?}
    E --> F
    F -->|Yes| K[Add --keep-old-files]
    F -->|No| O[Default: allow overwriting]
    K --> V[Extract and verify results]
    O --> V
```

## 3. `--keep-old-files`: Do Not Overwrite Files at the Destination

### 3.1. Exact Behavior per the JDK 24 Manual

`--keep-old-files` has the short option `-k` and **only applies to extract**. When an entry corresponds to a file that already exists in the destination directory, the tool **skips overwriting** that file. Entries that **do not yet exist** are still extracted normally.

Suppose `app.jar` contains:

```text
META-INF/
META-INF/MANIFEST.MF
config/app.properties        -> "FROM_ARCHIVE"
docs/readme.txt              -> "README_IN_ARCHIVE"
docs/new.txt                 -> "NEW_IN_ARCHIVE"
```

And the destination directory already has:

```text
out/
└── config/
    └── app.properties       -> "LOCAL_EDIT"
```

| Command | `out/config/app.properties` after extract | `out/docs/new.txt` |
| --- | --- | --- |
| `jar --extract --file app.jar --dir out` | **`FROM_ARCHIVE`** — overwritten | Created from JAR |
| `jar --extract --keep-old-files --file app.jar --dir out` | **`LOCAL_EDIT`** — preserved | Created from JAR |

This is an ideal example with **regular files**, no concurrent process races, and no permission errors. Actual results also depend on filesystem permissions, case sensitivity, path collisions, and directory state.

### 3.2. Duplicate Names **Inside the JAR** Are Also Affected

An archive created by other ZIP tools can contain **multiple entries with the same name**. The Oracle `jar` manual states:

- **Without `-k`:** each copy is extracted; **later entries** may replace earlier ones.
- **With `-k`:** once the first entry has created the destination file, subsequent duplicate entries **cannot overwrite** the first one.

However, JARs with duplicate entry names **can be read differently across libraries/runtimes**, so **do not** rely on duplicate ordering to store multiple valid config versions. Instead, **fix or reject malformed archives**, choose trusted artifacts, and use unique entry names.

**Case sensitivity:** One filesystem may treat `Config/App.properties` and `config/app.properties` as the same file (common under default Windows and some macOS configurations), while another treats them as two distinct files. `--keep-old-files` must be evaluated under **the destination filesystem's rules**. Never build a release relying on two paths differing only in letter case always remaining distinct.

### 3.3. Do Not Confuse "Keep Old" with "Extract Only If Safe"

`-k` only implements a policy of **preserving existing paths**. It **does not**:

- Verify who built the JAR, the JAR's digital signature, or SHA-256 checksums.
- Scan contents for malware, secret configurations, or dangerous classes.
- Guarantee that **paths supplied by the archive** have no security issues in all situations.
- Promise that the entire operation is **atomic** or rolls back if an error occurs mid-way.
- Guarantee all files in the archive were updated in sync.

A system with an old `app.properties` could **miss a mandatory configuration change** in a new archive because `-k` kept the old file. Therefore, use `-k` for **controlled resource merging**, not as a full application upgrade/patch strategy by default.

## 4. `--dir`: Extracting into a Desired Folder

### 4.1. Explicit Syntax

```bash
# Extract the entire archive into a separate destination.
jar --extract --file app.jar --dir extracted

# Still pick a separate destination, without overwriting existing files.
jar --extract --file app.jar --dir extracted --keep-old-files

# Equivalent with short options:
jar -xf app.jar -C extracted
jar -xkf app.jar -C extracted
```

The `extracted` directory serves as the **root of the extracted file tree**. If the JAR contains `assets/icons/logo.png`, the destination is `extracted/assets/icons/logo.png` — **not** `extracted/logo.png`. The tool has no "strip leading directories" option like some other archive tools.

To keep workflows predictable across environments, **create/verify the destination directory beforehand**, set appropriate permissions, and prefer a **dedicated** directory without critical files. `--dir` does not turn extraction into a security sandbox.

### 4.2. `-C` Means Different Things Between Create and Extract

| Mode | What does `-C DIR` do? | Example |
| --- | --- | --- |
| **Create** (`-c`) | Changes to `DIR` to **read input files**; path components outside DIR are excluded from entries | `jar --create --file app.jar -C classes .` |
| **Extract** (`-x`) | Selects the **output destination directory**, equivalent to `--dir DIR` | `jar --extract --file app.jar -C extracted` |

In **extract mode**, `-C` **may only be specified once** (Oracle JDK 24 manual). Do not assume patterns used in `create` — such as multiple `-C source1 . -C source2 .` groups — are valid during `extract`.

A common mistake: `--dir` selects the **destination**, not the directory used to locate the **source JAR file**. With:

```bash
jar --extract --file build/output/app.jar --dir extracted
```

`build/output/app.jar` is resolved relative to the **command's working directory**, while `extracted` is the destination path. In automation, use **absolute paths or unambiguous relative paths**, especially when shells/scripts run from varying directories.

### 4.3. Why Not Use `cd` Instead of `--dir`?

Before the new flag, many scripts did:

```bash
# HISTORICAL STYLE: required changing working directory and easily broke source paths.
cd extracted
jar -xf ../app.jar
```

Today, the following syntax is clearer, especially in CI/CD:

```bash
jar --extract --file app.jar --dir extracted
```

It avoids changing the **shell's working directory** for extraction. This reduces errors if subsequent commands still depend on the current path. The `cd` pattern **is not a forbidden API**, simply unnecessary on JDK 24+.

## 5. Short Bash Lab: Proving Old Files Are Preserved

The example below is for **Linux/macOS Bash**, run inside **an isolated practice directory** and deliberately creating dummy files. It does not require downloading a JAR from the Internet.

```bash
# Step 1: create isolated source and destination directories.
mkdir -p jar-demo/source/config jar-demo/dest/config
cd jar-demo

# Step 2: files to be packaged into the JAR.
printf 'FROM_JAR\n' > source/config/app.properties
printf 'NEW_FILE\n' > source/config/new.properties
jar --create --file demo.jar -C source .

# Step 3: simulate a manually edited file at the destination.
printf 'LOCAL_EDIT\n' > dest/config/app.properties

# Step 4: extract using JDK 24's two new options.
jar --extract --file demo.jar --dir dest --keep-old-files

# Step 5: verify. Existing file must be kept; new file is created.
cat dest/config/app.properties
cat dest/config/new.properties

# Step 6: if you want to see how default overwriting works:
jar --extract --file demo.jar --dir dest
cat dest/config/app.properties
```

Expected output of the three `cat` commands at the end:

```text
LOCAL_EDIT
NEW_FILE
FROM_JAR
```

**Note:** Step 6 **deliberately overwrites** `dest/config/app.properties` in the lab directory. **Do not** run step 6 on an application installation folder or real data location. `jar --create` may add metadata such as `META-INF/MANIFEST.MF`; that is normal and does not affect the `config/` results.

In **PowerShell on Windows**, you can reproduce the same scenario with:

```powershell
New-Item -ItemType Directory -Force -Path .\jar-demo\source\config, .\jar-demo\dest\config | Out-Null
Set-Content -Path .\jar-demo\source\config\app.properties -Value FROM_JAR
Set-Content -Path .\jar-demo\source\config\new.properties -Value NEW_FILE
Set-Location .\jar-demo
jar --create --file demo.jar -C source .
Set-Content -Path .\dest\config\app.properties -Value LOCAL_EDIT
jar --extract --file demo.jar --dir dest --keep-old-files
Get-Content .\dest\config\app.properties
Get-Content .\dest\config\new.properties
```

In PowerShell, `-C` is a **`jar`-specific option**, not a PowerShell directory-change flag. If you need to return to the previous working directory after the lab, run `Set-Location ..` or open a dedicated terminal.

## 6. Standalone Java 24 Lab: Creating a JAR, Invoking `jar`, and Self-Verifying Results

In automation that must run across **Windows, Linux, and macOS**, you can write a **Java program using only standard APIs** to prepare a test archive and invoke `jar` from **the currently running JDK**. The following example uses `JarOutputStream`, `Files.createTempDirectory`, and `ProcessBuilder`.

**Advantages:** The code does not depend on `printf`/`cat` or shell syntax and automatically generates sample data in a **new temporary directory**. It does not extract into the project source directory or overwrite existing files on the learner's machine.

Create `JarExtractModes24.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;

public class JarExtractModes24 {
    private static void add(JarOutputStream out, String name, String value)
            throws IOException {
        out.putNextEntry(new JarEntry(name));
        out.write(value.getBytes(StandardCharsets.UTF_8));
        out.closeEntry();
    }

    private static void extract(Path archive, Path target, boolean keepOld)
            throws Exception {
        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win");
        String executable = windows ? "jar.exe" : "jar";
        Path jarTool = Path.of(
                System.getProperty("java.home"), "bin", executable);

        List<String> command = new ArrayList<>(List.of(
                jarTool.toString(),
                "--extract", "--file", archive.toString(),
                "--dir", target.toString()));
        if (keepOld) {
            command.add("--keep-old-files");
        }

        Process process = new ProcessBuilder(command)
                .redirectErrorStream(true)
                .start();
        String output;
        try (var in = process.getInputStream()) {
            output = new String(in.readAllBytes(), StandardCharsets.UTF_8);
        }
        int code = process.waitFor();
        if (code != 0) {
            throw new IllegalStateException(
                    "jar extract failed (exit=" + code + "): " + output);
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("jdk24-jar-extract-");
        Path archive = root.resolve("demo.jar");

        // Create valid entries with unique names containing only dummy data.
        try (JarOutputStream out =
                new JarOutputStream(Files.newOutputStream(archive))) {
            add(out, "docs/readme.txt", "FROM_ARCHIVE");
            add(out, "docs/new.txt", "NEW_FROM_ARCHIVE");
        }

        Path keep = root.resolve("keep");
        Path overwrite = root.resolve("overwrite");
        for (Path target : List.of(keep, overwrite)) {
            Files.createDirectories(target.resolve("docs"));
            Files.writeString(target.resolve("docs/readme.txt"), "LOCAL_EDIT");
        }

        extract(archive, keep, true);        // With --keep-old-files.
        extract(archive, overwrite, false);  // Default overwrite.

        String kept = Files.readString(keep.resolve("docs/readme.txt"));
        String replaced = Files.readString(overwrite.resolve("docs/readme.txt"));
        String added = Files.readString(keep.resolve("docs/new.txt"));

        if (!kept.equals("LOCAL_EDIT")
                || !replaced.equals("FROM_ARCHIVE")
                || !added.equals("NEW_FROM_ARCHIVE")) {
            throw new AssertionError("Unexpected jar extraction behavior");
        }

        System.out.println("keep/readme=" + kept);
        System.out.println("overwrite/readme=" + replaced);
        System.out.println("keep/new=" + added);
        System.out.println("sandbox=" + root);
    }
}
```

Run on **JDK 24+**:

```bash
javac --release 24 JarExtractModes24.java
java JarExtractModes24
```

Expected logical output (the `sandbox` path varies by OS/run):

```text
keep/readme=LOCAL_EDIT
overwrite/readme=FROM_ARCHIVE
keep/new=NEW_FROM_ARCHIVE
sandbox=<temporary-directory>
```

**Limitations of the lab:**

- `java.home/bin/jar` exists only if the program runs on a **JDK image containing the `jar` tool**, not a stripped custom runtime image. If not found, run the lab using a full JDK.
- `JarOutputStream` builds a valid JAR/ZIP archive from entries **we control**, not an external JAR from the Internet. Never pass arbitrary untrusted entry paths in a real program without path validation.
- `Files.createTempDirectory` creates a **real** temporary directory and the example **leaves it behind for learner inspection**. When no longer needed, delete it safely with proper permissions; never run recursive deletes on unverified paths.
- The example tests basic functionality, **not** performance benchmarking or file races/symlinks across all filesystems.

## 7. **Selective** Extraction Instead of the Whole JAR

The Oracle `jar` manual allows `extract` mode to extract specific **named entries** instead of the entire archive. For example, when `demo.jar` contains `config/app.properties`:

```bash
# View exact entry name and path before selecting.
jar --list --file demo.jar

# Extract only a specific resource into the review folder.
jar --extract --file demo.jar --dir review config/app.properties

# If review/config/app.properties already exists, keep the current version.
jar --extract --keep-old-files --file demo.jar \
    --dir review config/app.properties
```

The command works only if the archive actually contains `config/app.properties`. Case and `/` separators in the entry name **must match** the JAR contents. `--dir review` does not strip `config/` from the destination path; the file lands at `review/config/app.properties`.

**Selective extraction does not replace inspecting the entire archive** when auditing an artifact's validity. A JAR may contain `META-INF/`, signatures, multi-release classes, or other resources affecting runtime behavior that you will miss if you open only one file.

## 8. Reading JAR Structure Properly, Including Manifest and Multi-Release Entries

### 8.1. A JAR Can Contain More Than Application Files

```text
sample.jar
  ├── META-INF/
  │    ├── MANIFEST.MF
  │    └── versions/
  │         └── 24/com/example/Feature.class
  ├── module-info.class            (if it is an explicit modular JAR)
  ├── com/example/Main.class
  └── config/app.properties
```

A **multi-release JAR** stores JDK-version-specific classes/resources under `META-INF/versions/N/`. `jar --extract` **preserves the entry directory structure** on disk; it **does not automatically select** a class version for the current JDK and overwrite `com/example/Main.class`. Runtime class selection is a **JAR class loading** rule, not a folder-flattening rule during extraction.

**Manifest and signatures:** Entries such as `META-INF/MANIFEST.MF` and `META-INF/*.SF`/`*.RSA`/`*.EC` may relate to JAR signing. Extraction **does not automatically verify** the publisher identity or certificate chain. When auditing artifacts, also check **`jarsigner`** and corresponding trust policies.

### 8.2. `--keep-old-files` Can Create a **Mixed-Version** Tree

Suppose `out/` already contains `module-info.class` and several `com/example/*.class` files from a prior extraction. Using `-k` to extract a new build preserves **old classes with matching names** while adding new ones not previously present. The result is **a directory tree that may not match any single version of the JAR**.

This can cause subtle bugs if `out/` is used as a deployed application, build artifact, or classpath. **Recommendation:** for release builds, **extract into a new, empty, versioned directory**, and inspect/copy files to retain under an explicit policy. `-k` fits preserving specific files during inspection, **not a semantically correct merge** for binary application upgrades.

## 9. Safety and Integrity: Do Not Treat `-k` or `--dir` as a Sandbox

Extracting an archive from an untrusted source poses risks if filenames, symlinks, sizes, or contents are inadequately checked. Appropriate safeguards include:

1. **Establish provenance before extracting:** trusted artifact repository/distribution channel, checksum from a trusted source, or signature verified per policy.
2. **Inspect entry list:** `jar --list --file archive.jar`; watch for duplicate names, empty/unusual names, absolute paths, `..`, OS-inappropriate separators, and oversized files. Listing is only an **initial check**.
3. **Choose a new managed destination:** never use `--dir /`, home directories, system installation folders, secrets, or critical source trees. Check parent directories and filesystem permissions.
4. **Do not follow untrusted symlinks:** create a **new** staging directory and ensure parent/descendant paths cannot be altered by other processes during extraction. `-k` **is not general protection against symlink/path attacks**.
5. **Enforce resource limits:** prevent untrusted ZIP bombs/decompression exhaustion by capping size, entry count, time, and disk quota with proper pipeline tooling.
6. **Verify after extraction:** entry list, hashes/contents, permissions, structure, and new/old files; promote artifacts only when results match the manifest/expectations.
7. **Use staging and controlled publishing:** avoid extracting directly onto live production directories. Never claim a `jar --extract` command provides transactions or rollback.

**Do not assert that the tool definitely has or lacks a specific vulnerability across all patch levels.** Path traversal risks during ZIP extraction are well documented in general, and protection levels depend on the **`jar` implementation, JDK security updates, filesystem, and how the pipeline creates/installs files**. Even if the tool validates certain entry names, isolate operations involving untrusted archives.

### 9.1. `jar --validate` on Newer JDKs

**Oracle JDK 25** **enhanced `jar --validate`** to detect and warn on issues such as **duplicate entry names, absolute paths, backslashes, `.`/`..` path elements, and ZIP header inconsistencies**. The Oracle `jar` manual for **JDK 25–27** documents these checks.

```bash
# Use JDK 25–27 supporting --validate per the manual.
jar --validate --file archive.jar
```

In **JDK 24** exercises, do not rely on **JDK 25's** enhanced validation suite as if it were already present and identical on JDK 24. Check `jar --help` **on the exact JDK in use** and add an independent validation step if your pipeline must check entry paths/duplicates before extracting.

**`--validate` does not prove code is safe, nor replace signature checks, trust chains, or decompression limits.** Success (on a supporting JDK) only indicates that the checks the tool performs found no violations under its contract.

### 9.2. Verifying Signatures and Checksums Is a Separate Task

```bash
# Lists entries; does not prove authenticity.
jar --list --file release.jar

# If the JAR is signed and policy requires it, verify signature/digest with jarsigner.
jarsigner -verify -verbose -certs release.jar
```

`jarsigner` results must be interpreted against the system's **trust policy and certificate validation**. Do not treat "the JAR contains signature entries" or "a digest matches one supplied by an attacker" as publisher verification.

When you only need to check SHA-256 on a distributed artifact:

```bash
# Linux/macOS (if sha256sum is available):
sha256sum release.jar
```

On Windows PowerShell use `Get-FileHash -Algorithm SHA256 release.jar`. Compare against a **digest obtained from a trusted channel**, not a checksum downloaded alongside the JAR over an unauthenticated channel.

## 10. Behavior Across JDK Versions and Script Compatibility

| Version | `--keep-old-files` / `-k` | `--dir` / extract `-C` | Notes |
| --- | --- | --- | --- |
| **JDK 24** | **Yes, added JDK-8335912** | **Yes, added JDK-8173970** | Core two features of this lesson |
| **JDK 25** | **Still supported** | **Still supported** | `jar --validate` adds enhanced checks per JDK-8345431 |
| **JDK 26** | **Still supported** | **Still supported** | Verify vendor/toolchain in CI |
| **JDK 27** | **Still supported** | **Still supported** | Oracle `jar` manual continues to document both |

Some JDK 21 LTS builds or update branches may have **backported** `-k`, but **never infer from major version numbers** that all older JDK branches have both flags. **Run `jar --help` on the exact target runtime/toolchain** and document the minimum supported JDK build in scripts. For scripts **targeting JDK 24+**, the syntax used in this lesson is appropriate.

### 10.1. Note on `java -jar`

`java -jar app.jar` uses the JAR as a **launchable artifact**. It **does not** extract contents to a destination directory like `jar --extract`, and does not accept `--keep-old-files` or `--dir` as equivalent options. Do not pass `-k` to `java` expecting to protect files when running an application.

### 10.2. Differences Between `jar`, `unzip`, `jlink`, and `jpackage`

- `jar`: create/list/extract/update JAR (ZIP-based archive).
- `unzip`/ZIP tools: may have different overwrite/path flags; **do not blindly interchange syntax with `jar`**.
- `jlink`: builds a **custom runtime image** from modules, not an option of `jar --extract`.
- `jpackage`: builds **installers/app bundles**, with its own packaging/OS policies.

These tools solve **different problems**. An application needing safe deployment should not treat `jar --extract --keep-old-files` as a replacement for a package manager, installer, artifact repository, or rollout system.

## 11. Common Error Diagnostics

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `Unrecognized option: --keep-old-files` / unsupported option | `jar` on `PATH` is wrong JDK or older build | `jar --version` / `jar --help`; use JDK 24+ tool |
| `--dir` has no expected effect | Confused source JAR lookup path with output folder | Check working directory; `--file` and `--dir` paths are independent |
| Passed `-C` twice during extract | Extract mode accepts only one `-C` per manual | Use one `--dir OUT` or `-C OUT` |
| Manually edited file overwritten | Missing `--keep-old-files` | Use `-k` if old files must be kept, or a clean staging dir |
| File needing update stayed on old version | `-k` is active so matching existing file **was kept** | Use a clean destination when synchronized updates are needed |
| Extracted file not at destination root | Archive contains nested path like `config/app.properties` | Look under `OUT/config/app.properties`; tool does not strip prefixes |
| Selective extract yields no file | Wrong entry name, case mismatch, or entry absent | `jar --list --file archive.jar` and use exact entry name |
| Files collide on Windows/macOS yet differ on Linux | Filesystems have different case-sensitivity rules | Avoid names differing only in case; test cross-OS |
| JAR has duplicate entries and output differs by mode | `-k` keeps first copy; default may overwrite with later copy | Reject/fix non-standard archive instead of relying on duplicate order |
| `java -jar` rejects `--dir` | Confused `java` launcher with `jar` tool | Use `jar --extract` when extracting |
| `jar --validate` misses path issues on JDK 24 | Enhanced path checks belong to JDK 25 | Use suitable JDK 25+ or independent validator; do not assume newer docs apply to 24 |
| `AccessDeniedException` or destination write failure | Filesystem permissions, read-only dir, antivirus/quota | Pick writable destination with valid permissions; check disk and policy |
| JAR extracted yet app fails to run | Missing dependencies, classpath/module path/manifest, wrong binary/resources | Do not equate extraction with build/deploy; check metadata and build pipeline |
| `-k` did not stop another process modifying file | Concurrent writers/races or symlinks | Use isolated staging and filesystem synchronization/isolation |

## 12. Practical Scenario: Inspecting a Release Archive Without Polluting the Workspace

Suppose a pipeline needs to inspect a newly received JAR, compare a `config/app.properties` resource against a version edited in a test environment, and verify newly added entries. The workflow should:

1. **Obtain a provenance-verified artifact** from the repository, verifying version/hash/signature per policy.
2. **List the archive** and check resource names to compare: `jar --list --file release.jar`.
3. **Prepare fresh destinations** under `work/review-v24/`, without touching the installation directory.
4. **Use `--keep-old-files`** when the goal is preserving the local file while seeing newly added resources.
5. **Use a second clean destination** and extract without `-k` to get the full true archive layout; **compare both trees** and log intentionally preserved files.
6. **Never turn the `-k` merged tree into a release artifact** if classes/resources must stay version-consistent.
7. **Output the report** (added files, kept files, file hashes) for reviewers, then **clean up staging in a controlled manner** afterward.

Example Bash commands in a **test working directory** containing `release.jar` and `work`:

```bash
mkdir -p work/review-v24/config work/pristine-v24

# This file is a dummy edit simulating a local override.
printf 'LOCAL_OVERRIDE\n' > work/review-v24/config/app.properties

jar --list --file release.jar
jar --extract --file release.jar --dir work/review-v24 --keep-old-files
jar --extract --file release.jar --dir work/pristine-v24

# Compare both files (only valid if the JAR actually has entry config/app.properties).
cat work/review-v24/config/app.properties
cat work/pristine-v24/config/app.properties
```

A production solution should maintain a manifest listing **precisely which files may be overridden** rather than preserving all colliding names; it should detect discrepancies and reject the update if a mandatory file failed to upgrade.

## 13. Checklist for Safe, Reproducible `jar --extract` Usage

1. **Right toolchain:** verify `jar --version`/`jar --help`, JDK 24+ or an older JDK build verified to support the options.
2. **Right source:** resolve the archive via `--file` using working directory or absolute path.
3. **Right destination:** use `--dir OUT` or a single `-C OUT` when extracting; create/verify the directory beforehand.
4. **Right overwrite policy:** pass `-k` only when **existing files should be preserved**; default allows overwriting.
5. **Understand duplicate behavior:** `-k` may preserve the first copy; **never** treat JARs with duplicate entry names as valid.
6. **Understand case sensitivity:** paths differing only in case can collide on other OSes.
7. **Prefer clean staging:** never extract an unverified archive into source trees, production paths, or host secrets.
8. **Preview entries:** `jar --list --file`, inspect paths and archive scale; apply enhanced validation when the toolchain supports it.
9. **Do not confuse integrity:** `jar --extract` and `--keep-old-files` do not verify signatures/digests or protect against malware/ZIP bombs.
10. **Do not confuse tools:** `--dir` does not strip archive paths, `java -jar` is not extract, and `jlink`/`jpackage` serve different purposes.
11. **Verify after extract:** inspect old/new files, hashes, permissions, version consistency, and expected entries.
12. **Ensure rollback/atomic publishing at the pipeline layer**; do not assume the `jar` tool provides transaction semantics.

## 14. Official Sources and Applicable References

1. [Oracle JDK 24 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html), item **JDK-8335912**: adds `--keep-old-files`/`-k` when extracting and how existing destination files are preserved.
2. [Oracle JDK 24 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html), item **JDK-8173970**: adds `--dir`/`-C` in **extract mode**, examples of equivalent syntaxes.
3. [Oracle Java 24 — `jar` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html): `--extract`, `--file`, `-k`, `--dir`, `-C`, `--list`, and selecting named entries.
4. [Oracle Java 27 — `jar` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html): confirms **both options remain supported**, while documenting `--validate`/archive integrity checks in newer JDKs.
5. [Oracle Java 25 — `jar` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html) and [Oracle JDK 25 Release Notes — JDK-8345431](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): enhanced `jar --validate` checks for duplicate names, paths, and ZIP headers.
6. [Oracle Java 24 — JAR File Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/jar/jar.html): `META-INF/` layout, manifest, entry placement, and multi-release JARs.
7. [Oracle Java 24 — `jarsigner` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jarsigner.html): signing/verifying JARs, distinguishing signatures from mere archive extraction.
8. [GitHub CodeQL — Arbitrary file access during archive extraction (Zip Slip)](https://codeql.github.com/codeql-query-help/java/java-zipslip/): general risks of unvalidated entry paths in ZIP archives and limits of treating extraction as a sandbox.
