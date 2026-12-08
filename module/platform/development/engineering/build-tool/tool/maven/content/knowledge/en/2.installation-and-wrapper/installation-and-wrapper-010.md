# Verifying Download Source, Checksum, and Execute Permissions of Maven Wrapper

## 1. Why Must You Inspect the Wrapper Before Running It?

Maven Wrapper is a set of files bundled with a project to run the exact Apache Maven version selected by the project. Instead of requiring every member to manually install the same Maven and run `mvn`, a project can use `./mvnw` on Linux/macOS or `mvnw.cmd` on Windows. When needed, the Wrapper downloads the Maven distribution onto the machine and uses it to run build commands.

Crucial point: **the Wrapper is executable code run on developer machines or CI and may download additional programs from the network**. Therefore, merely seeing `mvnw` in a repository is not enough to conclude it is safe. Before the first run, answer three questions:

1. **Is the download source trustworthy?** Which server, over which protocol, will the Wrapper contact to obtain the Maven distribution or bootstrap component?
2. **Does the downloaded file match the expected content?** Does the SHA-256 checksum trusted by the project match the bytes received?
3. **Is the script permitted to execute properly on the OS/CI?** Does the Unix file have execute permission in Git, has its line ending style been altered, and is it invoked correctly?

These three verification layers address different concerns. A valid URL does not prove downloaded bytes are intact; a valid checksum does not prove the `mvnw` script was not tampered with; proper execute permissions do not prove the script contents are trustworthy.

## 2. Identifying the Components That Must Be Checked

A Maven Wrapper project typically contains these files:

```text
project/
├── mvnw
├── mvnw.cmd
├── .mvn/
│   └── wrapper/
│       └── maven-wrapper.properties
└── pom.xml
```

- `mvnw`: script for POSIX shell environments, common on Linux and macOS. Typically invoked as `./mvnw`.
- `mvnw.cmd`: script for Windows; in PowerShell, typically invoked as `.\mvnw.cmd`.
- `.mvn/wrapper/maven-wrapper.properties`: Wrapper configuration, notably `distributionUrl` and checksums if declared.
- `.mvn/wrapper/maven-wrapper.jar`: may be present in the `bin` distribution type, or downloaded when the Wrapper type requires a JAR to bootstrap.
- `.mvn/wrapper/MavenWrapperDownloader.java`: may be present in the `source` type to assist with downloading the Wrapper component.

**Do not treat a missing `maven-wrapper.jar` as an error in every project.** Maven Wrapper now supports the `only-script` type (default for fresh setups in corresponding Wrapper versions), where the script directly downloads the Maven distribution without needing a Wrapper JAR. The `bin`, `source`, and `script` types use different bootstrap mechanisms. When inspecting, examine the actual files and configured Wrapper type instead of applying a single mandatory checklist to every version.

The Wrapper **does not replace a JDK**. Machines still need a Java/JDK matching Maven runtime and project compilation requirements. Downloading the right Maven does not mean the right Java version is being used.

## 3. Verifying the Download Source Before Letting Scripts Access the Network

### 3.1. Reading configuration and identifying what artifact is actually downloaded

In `.mvn/wrapper/maven-wrapper.properties`, focus on these keys:

| Key | What is it for? | What to verify |
|---|---|---|
| `distributionUrl` | Address of the Apache Maven distribution, usually a ZIP file | Exact product, version, filename, host, and protocol |
| `distributionSha256Sum` | Expected SHA-256 of the Maven distribution file | Provided from a trusted source and matches the exact artifact at `distributionUrl` |
| `wrapperUrl` | Download source of `maven-wrapper.jar` in Wrapper types that download the JAR | Exact version, trusted source; does not apply to all types |
| `wrapperSha256Sum` | Expected SHA-256 of `maven-wrapper.jar` | Verifies only the Wrapper JAR, does not replace the Maven ZIP checksum |

Example `distributionUrl` for a specific Maven version:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
```

This is a **URL structure example for Maven 3.9.9**, not advice that new projects must use that version. The chosen version should fit project needs and update policies. The actual checksum must be obtained/verified for **that exact ZIP file** before writing it into properties; never fill in an example hash string.

Check the actual host (such as an official artifact repository approved by the project or an internal repository manager), HTTPS, and any redirects to other servers. For internal repository managers, know who administers the mirror, its upstream source, and how incoming artifacts are vetted. A familiar-looking domain or HTTPS only validates connection to that host via the certificate authority chain; by itself, it does not prove the release contents were verified by the publisher.

Do not assume `distributionUrl` is the only factor influencing downloads: Wrapper configuration, distribution type, environment variables (for example repository manager setting `MVNW_REPOURL`), and CI network infrastructure can alter the download target. When investigating discrepancies between local machines and CI, compare those settings as well.

### 3.2. Inspecting the source of the Wrapper scripts themselves

The `mvnw` and `mvnw.cmd` scripts live in the repository, so they are executable code too. A checksum declared for the Maven ZIP **does not automatically validate the contents of these two scripts**. Before running scripts from an untrusted branch or pull request, inspect changes against the version approved by your team:

```bash
git status --short -- mvnw mvnw.cmd .mvn/wrapper
git diff -- mvnw mvnw.cmd .mvn/wrapper
git diff --cached -- mvnw mvnw.cmd .mvn/wrapper
```

These three commands only inspect status, unstaged changes, and staged changes; they do not execute the Wrapper. For files not yet tracked by Git, open and inspect their contents separately because standard `git diff` does not show untracked file contents.

Pay special attention to lines adding unexpected program downloads/executions, changes to `distributionUrl` or `wrapperUrl`, removed checksum checks, commands exfiltrating environment variables or secrets, and script edits without an accompanying Wrapper update reason. When updating the Wrapper, prefer regenerating the file set with the official tool/plugin in a trusted environment and reviewing the diff before committing.

## 4. Verifying Checksums Properly

### 4.1. What does a checksum verify?

SHA-256 maps a file's contents to a 256-bit hash value, commonly represented as **64 hex characters**. If the ZIP contents change, the recomputed hash will almost certainly differ. Maven Wrapper supports configuring:

- `distributionSha256Sum`: expected SHA-256 of the downloaded **Maven distribution file**.
- `wrapperSha256Sum`: expected SHA-256 of the **Maven Wrapper JAR** when that component is used/downloaded.

Apache Maven Wrapper expects declared checksum values in lowercase hex. Checksum verification must occur before trusting and executing the downloaded file.

**Key insight on checksum provenance:** if an attacker can alter both the ZIP file and the hash obtained from the same untrusted source, the comparison can still "PASS". Obtain checksums from a trusted release channel, or verify the release's authenticity before computing the checksum the project will pin.

Apache publishes SHA-512 checksums and PGP signatures for many Maven distribution packages. Meanwhile, the Wrapper's `distributionSha256Sum` requires **SHA-256**. These two algorithms are not interchangeable: never paste a SHA-512 string into a SHA-256 field. You can verify the release package using Apache's SHA-512/PGP signature, then compute SHA-256 of **those exact verified ZIP bytes** to place into the Wrapper configuration. When using PGP, also verify that the signing key belongs to the publisher through a trusted channel; seeing "Good signature" with an unverified key is not sufficient.

### 4.2. Computing SHA-256 of a verified ZIP

Suppose you downloaded and verified `apache-maven-3.9.9-bin.zip` using a trusted source/signature. How to compute SHA-256 on each OS:

**Linux:**

```bash
sha256sum apache-maven-3.9.9-bin.zip
```

**macOS:**

```bash
shasum -a 256 apache-maven-3.9.9-bin.zip
```

**Windows PowerShell:**

```powershell
(Get-FileHash .\apache-maven-3.9.9-bin.zip -Algorithm SHA256).Hash.ToLowerInvariant()
```

Each command computes the hash of the actual file; **there is no single fixed SHA-256 string valid across every version or archive format**. After verifying the release source and choosing the exact ZIP in `distributionUrl`, record its corresponding SHA-256 in `distributionSha256Sum`. When changing the Maven version or switching to a different TAR/ZIP file, re-verify and update the checksum accordingly.

When a project uses the Wrapper JAR, also verify the origin of `maven-wrapper.jar` and set `wrapperSha256Sum` for the exact JAR bytes, rather than reusing the Maven ZIP's SHA-256. With `only-script`, there is no Wrapper JAR to hash; focus shifts to reviewing the scripts and verifying the Maven distribution.

### 4.3. Interpreting verification results

| Outcome | Meaning | Action |
|---|---|---|
| Downloaded file's SHA-256 matches trusted expected value | File bytes match the approved release | Safe to proceed with remaining verification and build steps |
| SHA-256 mismatch | File bytes differ from the approved release, or checksum/URL is misconfigured | Halt the build; check source, version, mirror, cache; never disable verification just to "make it run" |
| No trusted checksum yet | Insufficient evidence of approved bytes | Obtain/verify checksum and pin it in configuration |
| Only checked SHA-256 of the ZIP | Covers only those ZIP bytes | Still inspect scripts, Wrapper JAR if present, JDK, plugins, and other dependencies |

Checksums do not replace code review, release signatures, repository write-access controls, or library/plugin vetting. They serve as one integrity layer in the software supply chain.

## 5. Verifying Execute Permissions and Line Endings

### 5.1. Linux/macOS: execute permission of `mvnw`

On Unix systems, invoking `./mvnw` requires the script file to have execute permission for the running user. Check locally:

```bash
ls -l mvnw
test -x mvnw
```

`ls -l` displays permission bits; `test -x mvnw` returns exit code `0` if execute permission is present, non-zero otherwise. Neither command executes the Wrapper.

Because source code is shared via Git/CI, also check the **mode recorded in the Git index**, not just local filesystem permissions:

```bash
git ls-files --stage -- mvnw
```

If saved properly as an executable file, the mode in the output line is typically `100755`. If it is `100644`, Git records the file as non-executable; another machine checking it out may hit `Permission denied` when running `./mvnw`.

Once the team has verified the script and decided to enable execution, a maintainer with write access can fix it:

```bash
chmod +x mvnw
git add mvnw
git ls-files --stage -- mvnw
```

If the filesystem/Git configuration does not pick up mode changes via `chmod`, update only the index mode using:

```bash
git update-index --chmod=+x mvnw
git ls-files --stage -- mvnw
```

Fixing the mode only addresses executability; it **does not make the script trustworthy**. `chmod 777 mvnw` is unnecessary and grants overly broad write permissions. Never use administrator/root privileges just to work around `Permission denied` when the issue is a missing execute bit.

Another pitfall is converting `mvnw` to Windows CRLF line endings, causing the shebang line to be interpreted with a trailing `^M`. Keep LF for `mvnw` in cross-platform work; you can enforce this via `.gitattributes`, for example:

```gitattributes
/mvnw text eol=lf
```

### 5.2. Windows: using the right script

Windows uses `mvnw.cmd` and does not rely on POSIX `+x` bits for the `.cmd` file itself. In PowerShell, the explicit invocation from the project directory is:

```powershell
.\mvnw.cmd --version
```

In Command Prompt, `mvnw.cmd --version` works. Conversely, `./mvnw --version` is a POSIX shell command and may not run in pure Windows environments without a compatible shell.

**Run the version check only after download sources, scripts, and checksums are verified**: `--version` can still trigger the initial Maven download. Do not treat "just checking version" as an operation exempt from trusting the execution source.

### 5.3. CI and containers

In Linux CI or containers, `mvnw` may lose its execute bit if packaged/copied from a filesystem that does not preserve modes. Check the Git mode and post-checkout/copy permissions, and fix the source if incorrect. Inserting a temporary `chmod +x mvnw` before every job can mask permission bugs in the repository; if done intentionally, document the reason clearly.

CI needs a suitable JDK, write access to the Maven download cache directory, authorized repository access, and checksum controls. For pull requests from untrusted sources, do not automatically execute modified Wrapper scripts with access to privileged secrets or tokens. Review Wrapper changes before allowing trusted jobs to execute them.

## 6. Practical Pre-Run Checklist for the First Execution

Apply sequentially to a freshly cloned repository or a pull request modifying Maven Wrapper:

1. **Identify files**: locate `mvnw`, `mvnw.cmd`, `.mvn/wrapper/maven-wrapper.properties`, and check whether a JAR/source downloader exists. Understand which Wrapper type is in use.
2. **Review changes**: compare scripts and properties against an approved version; watch for untracked new files, unfamiliar URLs, added execution logic, and removed checksums.
3. **Verify download source**: check `distributionUrl` for exact product/version and trusted repository; check `wrapperUrl` if the Wrapper type needs a JAR. Also inspect mirror/environment variables that might redirect downloads.
4. **Pin checksums**: obtain a trusted SHA-256 for the exact artifact and configure `distributionSha256Sum`; if `maven-wrapper.jar` is used, verify `wrapperSha256Sum`. Never use hashes from another version or format.
5. **Verify executability**: on Linux/macOS, confirm `mvnw` has mode `100755` in Git, `x` permission after checkout, and LF line endings; on Windows, invoke `mvnw.cmd` with the right shell.
6. **Run verification after approval**: run `./mvnw --version` or `.\mvnw.cmd --version`; match Maven/JDK versions in the output against project requirements. Only then run build/test goals.

Final commands on Linux/macOS:

```bash
./mvnw --version
./mvnw verify
```

In PowerShell:

```powershell
.\mvnw.cmd --version
.\mvnw.cmd verify
```

`verify` executes the Maven lifecycle through phase `verify` with the plugins/goals bound in the POM. Passing only indicates the project steps completed under actual configuration; it does not prove every supply-chain risk has been eliminated.

## 7. Failure Scenarios and Root-Cause Handling

**Scenario A — Linux CI reports `Permission denied` when running `./mvnw`.** Check `git ls-files --stage mvnw` and post-checkout permissions. If the mode is `100644`, update to `100755` in Git and commit the reviewed mode change. Do not disable checksums or switch to downloading another script to fix a permission error.

**Scenario B — Wrapper reports a checksum mismatch.** Stop the build; compare `distributionUrl`, ZIP version/filename, `distributionSha256Sum`, download source, mirror, and downloaded file. If you just upgraded Maven, the old checksum is no longer valid. Never delete the checksum field or adopt a hash computed from an untrusted file as the "new value" just to get the build green.

**Scenario C — Java is present on the machine, yet the Wrapper cannot download Maven.** Inspect network connectivity, DNS, proxy, TLS certificates, internal repository manager, and URL configuration. This is a download-reachability error, not automatically a bad checksum. If only an internal mirror is permitted, verify the mirror and configuration before retrying.

**Scenario D — A PR edits `mvnw` to add suspicious commands while `distributionSha256Sum` still matches.** The Maven ZIP checksum does not prove the script is safe. Pause running the script on CI with secrets; review the change provenance and regenerate Wrapper files via a trusted update process.

**Scenario E — `mvnw` has mode `100755`, yet Linux reports an interpreter error containing `^M`.** This is usually a CRLF line-ending issue in the shebang/script. Check line endings, convert the Unix file to LF, and enforce Git conventions; repeatedly running `chmod +x` will not fix CRLF errors.

## 8. Distinguishing Levels of "Verified"

- **Usability**: the script runs, downloads the expected version, and completes the build.
- **Artifact integrity**: downloaded ZIP/JAR bytes match a trusted checksum.
- **Provenance and authenticity**: artifacts/scripts trace back to the publisher or verified internal source via signatures, trusted keys, code review, and change control.
- **Overall build security**: still requires vetting JDK, plugins, dependencies, repositories, CI permissions, secrets, and build tasks triggered by the POM.

When handing over a project with Maven Wrapper, practical evidence should include: download source URL, pinned Maven version, verified checksums for required artifacts, script review status, `mvnw` mode/line endings, and a successful `--version`/build run on the target environment. This evidence lets recipients reproduce the verification rather than taking "works on the author's machine" on faith.

### Official Documentation

- [Apache Maven Wrapper — installation, distribution types, URL, and SHA-256](https://maven.apache.org/tools/wrapper/)
- [Apache Maven Wrapper Plugin — distributionUrl/distributionSha256Sum/wrapperSha256Sum parameters](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/wrapper-mojo.html)
- [Apache Maven Downloads — release checksums and PGP signatures](https://maven.apache.org/download.cgi)
