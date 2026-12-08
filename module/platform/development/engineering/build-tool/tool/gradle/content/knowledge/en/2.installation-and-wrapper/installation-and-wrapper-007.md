# Verifying Distribution Checksums and Gradle Wrapper Integrity

## 1. Objectives and Scope

After this lesson, you will be able to: (1) distinguish the integrity of the Gradle distribution from the integrity of the Wrapper bootstrap code; (2) pin the ZIP file's SHA-256 checksum in `gradle-wrapper.properties`; (3) independently verify `gradle-wrapper.jar` before trusting execution; (4) integrate verification into code review and CI workflows; (5) handle checksum mismatches without disabling protections.

This lesson belongs to the **Installation and Wrapper** topic of **Build Tool Gradle**. The illustrative commands use Gradle **9.8.2** solely to provide a consistent example with real published checksums; projects using another version must retrieve the exact checksum for the **version and ZIP type** declared by that project. You do not need to upgrade Gradle just to practice verification.

## 2. Two Distinct Components Must Be Verified

A project using the Gradle Wrapper typically commits four files:

```text
gradlew                              # Script for Linux/macOS
gradlew.bat                          # Script for Windows
gradle/wrapper/gradle-wrapper.jar    # Java code that bootstraps the Wrapper
gradle/wrapper/gradle-wrapper.properties  # URL, version, and Gradle download options
```

The basic execution chain is:

```text
Developer/CI runs ./gradlew
       |
       v
gradlew -> gradle-wrapper.jar
       |
       v
Reads gradle-wrapper.properties
       |
       v
Downloads gradle-<version>-bin.zip (if no valid distribution is cached)
       |
       v
Compares ZIP SHA-256 against distributionSha256Sum (if configured)
       |
       v
Extracts/runs Gradle -> configures and executes build
```

| Artifact | Where it resides | How to verify | Risk if skipped |
| --- | --- | --- | --- |
| Gradle distribution (ZIP) | Downloaded from `distributionUrl`, typically cached under `GRADLE_USER_HOME/wrapper/dists` | Pin `distributionSha256Sum` | Altered or corrupted ZIP gets used anyway |
| Wrapper JAR | `gradle/wrapper/gradle-wrapper.jar` in the repository | Compare JAR SHA-256 against checksum published by Gradle or use CI validation | Arbitrary JAR code can run **before** the ZIP verification check takes effect |
| Wrapper scripts and config | `gradlew`, `gradlew.bat`, `gradle-wrapper.properties` | Review diffs, release source, URLs, and hashes in PRs | Scripts/URL/hash modified together, redirecting trust |

**Core takeaway:** `distributionSha256Sum` verifies the **downloaded ZIP**, not `gradle-wrapper.jar`, launcher scripts, or build logic. Nor does the JAR prove its own trustworthiness.

## 3. Verifying the Distribution SHA-256 Checksum

### 3.1. Trusted Checksum Sources

First, read `distributionUrl` in `gradle/wrapper/gradle-wrapper.properties`. From the URL, identify the **exact version** and distribution type (`-bin` or `-all`). Then match the SHA-256 against official pages:

- Checksum directory: https://gradle.org/release-checksums/
- Accompanying ZIP checksum file: `https://services.gradle.org/distributions/gradle-<version>-bin.zip.sha256` (change `-bin` to `-all` if appropriate).

`-bin` and `-all` **do not have the same checksum**. Never reuse a hash from one version for another; never copy a hash from an unknown source or from the very untrusted server you are investigating. SHA-256 provides security value only when the expected value comes from or is confirmed against a trusted source.

### 3.2. Pinning the Checksum in Properties

Example of the relevant lines in `gradle/wrapper/gradle-wrapper.properties`:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.8.2-bin.zip
distributionSha256Sum=21bd5da2de49b642904077f38c0efdc7778e92b3ed0889392dca61b97e389607
```

This is the checksum **for the 9.8.2-bin ZIP** published by Gradle; other Wrapper properties of the project remain untouched. The `distributionUrl` field is usually written with `https\://` in Java properties files because `:` is escaped. `distributionSha256Sum` is a 64-character hex string; it is neither a password nor a digital signature.

You can update the Wrapper in an already-trusted repository with the corresponding `wrapper` task command:

```bash
gradle wrapper --gradle-version 9.8.2 --distribution-type bin \
  --gradle-distribution-sha256-sum 21bd5da2de49b642904077f38c0efdc7778e92b3ed0889392dca61b97e389607
```

This command uses a trusted `gradle` installation to generate/update configuration. If only the distribution version changed, the Wrapper JAR may still come from the Gradle version used to run the task; a full upgrade may require running the `wrapper` task a second time with the new Gradle **after verifying the bootstrapper**. After upgrading, re-verify the JAR, scripts, URL, and checksum rather than assuming everything synced automatically.

### 3.3. When Does Gradle Verify It Automatically?

If `distributionSha256Sum` is configured, the Wrapper compares the ZIP's SHA-256 **when downloading a new distribution**. If they differ, it raises a verification failure and refuses to use the downloaded ZIP. Once a distribution is cached and marked valid, subsequent runs **do not necessarily re-download or recompute the checksum**. Adding a hash today therefore does not prove that Gradle distributions already sitting in the cache earlier were ever checked.

To observe a fresh download/verification without deleting your active cache, set a temporary Gradle user home directory. Linux/macOS example, run **only after** verifying the project's scripts/JAR:

```bash
tmp_gradle_home="$(mktemp -d)"
GRADLE_USER_HOME="$tmp_gradle_home" ./gradlew --version
rm -rf "$tmp_gradle_home"
```

The first line creates an isolated cache; the second forces the Wrapper to download the distribution into that cache and check the pinned checksum; the last deletes **that exact temporary directory** afterward. If the earlier command fails, clean up the temp directory once you've inspected the path. Downloading may require network access. Never inspect an untrusted project by running `./gradlew` before verification.

### 3.4. Manually Checking a Downloaded ZIP

When investigating a specific ZIP file, compute the hash over the **bytes of that ZIP itself**:

```bash
sha256sum gradle-9.8.2-bin.zip             # Linux
shasum -a 256 gradle-9.8.2-bin.zip        # macOS
```

```powershell
(Get-FileHash .\gradle-9.8.2-bin.zip -Algorithm SHA256).Hash.ToLowerInvariant()
```

For the official ZIP in this example, the digest must be `21bd5da2de49b642904077f38c0efdc7778e92b3ed0889392dca61b97e389607`. Any other hash means the file does not match the pinned release; **stop using it and investigate the cause**—never alter the expected value to match an unknown file.

## 4. Verifying the Integrity of `gradle-wrapper.jar`

### 4.1. Why Must the JAR Be Checked Independently?

`gradle-wrapper.jar` is a binary committed in the repository that executes before Gradle downloads the distribution and before many build-level controls take effect. A malicious PR could swap this file even when `distributionUrl` and `distributionSha256Sum` remain valid. Therefore, **a matching ZIP hash does not imply the JAR is safe**.

Gradle publishes SHA-256 checksums for the Wrapper JAR at https://gradle.org/release-checksums/. Compare against the corresponding official release. If the JAR was generated by a different Gradle version than the target version in `distributionUrl`, identify which version produced the JAR before assuming compromise. Some releases share identical JARs and thus the same hash. Older Gradle versions (3.3–4.0.2) do not offer the same reproducible JAR guarantees as modern versions; exercise extra caution with those.

### 4.2. Linux: Comparing Hash Against Published Checksum

This example assumes the Wrapper JAR was updated from release **9.8.2**. Run in the project root directory:

```bash
expected="$(curl -fsSL https://services.gradle.org/distributions/gradle-9.8.2-wrapper.jar.sha256 | tr -d '[:space:]')"
actual="$(sha256sum gradle/wrapper/gradle-wrapper.jar | awk '{print $1}')"

if [ "$actual" = "$expected" ]; then
  printf 'Wrapper JAR: OK\n'
else
  printf 'Wrapper JAR: CHECKSUM MISMATCH\n' >&2
  exit 1
fi
```

If the JAR is valid, the script prints:

```text
Wrapper JAR: OK
```

This output is **conditional on the two values matching**, not guaranteed for every repository. On macOS, replace `sha256sum gradle/wrapper/gradle-wrapper.jar` with `shasum -a 256 gradle/wrapper/gradle-wrapper.jar`; the rest is equivalent.

### 4.3. Windows PowerShell: Comparing Hash Against Published Checksum

Run in the project root directory:

```powershell
$expected = [string](Invoke-RestMethod -Uri 'https://services.gradle.org/distributions/gradle-9.8.2-wrapper.jar.sha256')
$actual = (Get-FileHash '.\gradle\wrapper\gradle-wrapper.jar' -Algorithm SHA256).Hash

if ($actual.ToLowerInvariant() -ne $expected.Trim().ToLowerInvariant()) {
    throw 'Wrapper JAR: CHECKSUM MISMATCH'
}
'Wrapper JAR: OK'
```

The Gradle 9.8.2 Wrapper JAR hash is listed by Gradle as `3b8a25775a69158b5ad2b1d17a80a88dc7b40a352a73eb27d06c612a7ce68e98`. You can also hash the local file and look it up under **Wrapper JAR Checksum** in the official catalog; do not confuse it with **Binary-only ZIP Checksum** or **Complete ZIP Checksum**.

If the JAR comes from another legitimate release, comparing specifically against 9.8.2 may report a mismatch even though the binary is official Gradle. Check the hash across the full release catalog, identify which version generated the JAR, and regenerate/update the Wrapper from a trusted source if needed. If the hash **does not appear in the catalog** or its origin cannot be explained, treat the JAR as unverified and do not run it.

## 5. Checking Scripts, URLs, and Git Changes

Wrapper JAR and ZIP checksums do not cover `gradlew`, `gradlew.bat`, `gradle-wrapper.properties`, or build logic. When reviewing a PR, before running the Wrapper:

1. Inspect changes across all four Wrapper files and the reason for upgrading; check whether the binary JAR changed unexpectedly.
2. Confirm `distributionUrl` points to the right version/distribution type and an organization-approved source, preferring HTTPS.
3. Verify `distributionSha256Sum` **independently** against a trusted release source; avoid accepting a PR that changes both the URL and the hash without verification.
4. Check `gradle-wrapper.jar` using the published checksum or a dedicated CI step.
5. Review the launcher scripts; any deviation from official `wrapper` task output requires clear explanation.
6. Only after these checks should you run `./gradlew` or `gradlew.bat` to execute Gradle.

Helpful commands for reviewing a checked-out repository:

```bash
git diff -- gradlew gradlew.bat gradle/wrapper/gradle-wrapper.properties
git diff --stat -- gradle/wrapper/gradle-wrapper.jar
```

`git diff --stat` only shows that the JAR changed; **it cannot verify binary contents**. For a PR, diff against the appropriate base branch rather than only the current working tree. SHA-256 proves a file matches a trusted reference artifact; it does not by itself prove the underlying code has no vulnerabilities or that build scripts are safe.

## 6. Automated Verification in CI

With GitHub Actions, `gradle/actions/setup-gradle@v4` includes built-in Wrapper JAR validation; when encountering a JAR not on the valid list, the action can fail the job early. Minimal example:

```yaml
name: Verify Gradle Wrapper
on: [pull_request, push]

jobs:
  verify-wrapper:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: gradle/actions/setup-gradle@v4
      - name: Confirm Gradle starts with pinned distribution
        run: ./gradlew --version
```

The `setup-gradle` step validates the JAR; `./gradlew --version` tests the bootstrap flow and configured distribution when a download is needed. The pipeline must still have a valid `distributionSha256Sum` to verify the ZIP; **using the JAR-checking action alone does not add a ZIP hash**. In CI environments outside GitHub Actions, add a step to check the JAR's SHA-256 before running `gradlew`, and enforce configuring the distribution hash. With cached CI runners, remember that loading from cache is not equivalent to re-verifying the ZIP on every run.

The template above focuses on the Wrapper. In real projects, review workflow/action permissions, scripts, and build logic according to your organization's security policy.

## 7. Handling a Checksum Mismatch

| Symptom | Cause to investigate | Proper resolution |
| --- | --- | --- |
| Wrapper reports `Verification of Gradle distribution failed` | ZIP corrupted/altered; wrong version checksum or `-bin`/`-all` mix-up | Cross-check URL + official checksum, investigate network/mirror error, re-download from trusted source |
| Recently added `distributionSha256Sum` but build uses stale cache | Wrapper verifies only when downloading a new distribution | Use an isolated cache to test fresh download verification; do not treat old cache as verified |
| `gradle-wrapper.jar` checksum mismatches declared version | JAR may not have been regenerated after an upgrade, or binary was modified | Look up actual hash in Gradle's catalog; if unexplained, isolate and regenerate from a trusted source |
| CI blocks Wrapper JAR | JAR not recognized as a valid artifact, or snapshot/legacy version used | Verify source and checksum; upgrade or configure per action docs once provenance is proven |
| PR edits both `distributionUrl` and `distributionSha256Sum` | Could be a valid upgrade, or could redirect download source | Independently review URL, version, ZIP hash, JAR hash, and scripts |

**Never change `distributionSha256Sum` to the hash of an unknown-origin ZIP "just to make the build pass". Never remove the property or disable verification to ignore a mismatch.** If binary tampering is suspected, stop running the Wrapper in that repository; restore the file from a verified source, inspect change history, and re-run checks before continuing.

## 8. Practice Scenario and Self-Check

Suppose a PR changes `distributionUrl` from `gradle-9.8.1-bin.zip` to `gradle-9.8.2-bin.zip`, while keeping the `distributionSha256Sum` from 9.8.1.

- **Question:** When does the error appear and why? **Answer:** When the Wrapper downloads the new 9.8.2 ZIP, its SHA-256 does not equal the pinned 9.8.1 hash, so verification fails. If a machine already has a valid cache, download behavior may differ; do not treat cache state as proof of valid config.
- **Question:** Is updating only the hash to the new ZIP's value enough? **Answer:** No. Check the URL, version, scripts, and `gradle-wrapper.jar` checksum as well, especially if the binary changed.
- **Question:** If the ZIP hash matches but the JAR hash is unknown, should you run `./gradlew test`? **Answer:** No. The Wrapper JAR executes before the ZIP check; verify/restore the JAR first.
- **Question:** If both the ZIP and JAR hashes match, is the build completely secure? **Answer:** No. Plugins, dependencies, scripts, repositories, and build code still require separate controls; checksums only establish the integrity of the verified artifacts.

Completion criteria for this lesson: you can identify the two separate hashes, explain why both matter, look up the right official artifacts, verify from the command line, and determine the safe action when either value mismatches.

## 9. Official Documentation

- Gradle Wrapper (structure, distribution checksum, JAR verification, upgrades): https://docs.gradle.org/current/userguide/gradle_wrapper.html
- Gradle Security Best Practices: https://docs.gradle.org/current/userguide/best_practices_security.html
- Gradle distribution & Wrapper JAR SHA-256 checksums: https://gradle.org/release-checksums/
- Gradle Securing the Build Tool (verification mechanics, caching, and trust boundaries): https://docs.gradle.org/current/userguide/securing_build_tool.html
