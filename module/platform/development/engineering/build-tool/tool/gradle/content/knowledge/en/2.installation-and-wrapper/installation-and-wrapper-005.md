# Initializing and Using the Gradle Wrapper Consistently on Windows, Linux, and macOS

## 1. What Problem Does the Gradle Wrapper Solve?

The **Gradle Wrapper** is a set of files placed directly inside the repository to run the **Gradle version specified by the project**. When running `gradlew` or `gradlew.bat`, the Wrapper reads its configuration, downloads the Gradle distribution if the machine does not have it yet, and forwards arguments such as `build`, `test`, or `tasks` to Gradle for execution.

Important distinction:

- `gradle build` invokes whatever Gradle is installed on the machine and depends on each individual's version.
- `./gradlew build` (Linux/macOS) or `.\gradlew.bat build` (Windows PowerShell) invokes the Gradle version configured by the repository itself. Once a Wrapper is present, new team members and CI **do not need to install Gradle globally**.
- The Wrapper standardizes the **Gradle version**, but does not automatically pin the JDK version, plugins, dependencies, or OS-dependent task outputs. For strong build reproducibility, manage those factors separately.

**Practical goal:** a single repository containing the same four Wrapper files; on Windows, Linux, and macOS, each environment invokes its respective script and gets the exact same Gradle version.

## 2. Preparation

1. Open a terminal at the **root directory of the Gradle build** (typically where `settings.gradle` or `settings.gradle.kts`, and `build.gradle` or `build.gradle.kts` reside).
2. Have a **compatible JDK** for the planned Gradle version. Check `java -version` and, if compiling Java, `javac -version`. On machines with multiple JDKs, also check `JAVA_HOME` and which JDK your IDE/CI tools select. The JVM used to **run Gradle** can differ from the toolchain used to **compile**.
3. Have network access to download the Gradle distribution on the first run (or have it cached already). Ensure read/write permissions to Gradle User Home, defaulting to the user's `.gradle` directory.
4. **Only when creating the Wrapper for the first time in a project without one**, you need an installed Gradle or can run `gradle init` to bootstrap the project; from then on, use the committed scripts.

The commands below use **Gradle 8.14.3 as a fixed example**, compatible with JDK 17/21. This is not a requirement to upgrade every project to this version: choose a version verified to be compatible with your project's JDK, plugins, and environment. Before changing major versions, read the upgrade guides for Gradle and relevant plugins.

## 3. Four Wrapper Files That Must Be Committed to Git

```text
project-root/
├── settings.gradle                 # or settings.gradle.kts
├── build.gradle                    # or build.gradle.kts
├── gradlew                         # sh script for Linux/macOS
├── gradlew.bat                     # batch script for Windows
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar      # Wrapper bootstrap code
        └── gradle-wrapper.properties  # URL, version, download settings
```

- `gradlew` is a shell script run on Linux/macOS (and typically in WSL/Git Bash).
- `gradlew.bat` is a batch script used in Command Prompt and PowerShell on Windows.
- `gradle-wrapper.jar` contains the code that downloads/runs the distribution; **it must be committed with the repository** even though it is a binary file.
- `gradle-wrapper.properties` contains `distributionUrl`, which specifies the Gradle distribution used across all machines. Do not mistake `gradle-wrapper.jar` for your application's JAR.

There is **one Wrapper at the root of a Gradle build**, even in multi-subproject builds. Do not create separate Wrappers for each subproject; if working from a subdirectory, use a relative path to the root script.

## 4. Initializing the Wrapper for the First Time

### Case A — Existing Gradle Project Without a Wrapper

Install a Gradle release on the initializing machine, open a terminal at the project root, and run:

```bash
gradle --version
gradle :wrapper --gradle-version=8.14.3 --distribution-type=bin
```

In Windows PowerShell or Command Prompt, both `gradle` commands above are identical if Gradle is on `PATH`. The `:` specifies the `wrapper` task on the root project. `bin` includes the Gradle runtime and suffices for most cases; `all` additionally includes documentation, sources, and samples, useful when IDE support or offline documentation is needed.

Once the files are generated, **immediately switch to invoking the Wrapper** instead of continuing to use the global `gradle` command:

```bash
# Linux/macOS
./gradlew --version
./gradlew help
```

```powershell
# Windows PowerShell
.\gradlew.bat --version
.\gradlew.bat help
```

```bat
REM Windows Command Prompt
gradlew.bat --version
gradlew.bat help
```

`--version` should display **Gradle 8.14.3** in this example. `help` confirms Gradle can read the project configuration. On the first run, you may see a download and unzip step; subsequent runs reuse the cached distribution.

### Case B — No Gradle Project Exists Yet

In a new directory, you can run `gradle init` with a temporarily installed Gradle to generate the project structure; Gradle's initializer automatically generates the Wrapper files. For example:

```bash
gradle init --type basic --dsl groovy
gradle :wrapper --gradle-version=8.14.3 --distribution-type=bin
```

`gradle init` may ask additional prompts depending on the version; answer according to your project needs. If the project was created via an IDE or template that already includes the Wrapper, **do not recreate it**. A new project may also use Kotlin DSL (`*.gradle.kts`); invoking the Wrapper **remains unchanged**.

### When You Lack Permission to Install Gradle

If you clone a project that **already has all four Wrapper files committed**, you only need a JDK and network/cache: run the repository's script directly. Never download `gradle-wrapper.jar` separately from an unverified source, and do not copy a random Wrapper from another repository.

## 5. Running the Same Tasks on Each Operating System

| Environment | Check version | Run build | Run tests |
| --- | --- | --- | --- |
| Linux (bash, zsh, sh) | `./gradlew --version` | `./gradlew build` | `./gradlew test` |
| macOS (zsh, bash) | `./gradlew --version` | `./gradlew build` | `./gradlew test` |
| Windows PowerShell | `.\gradlew.bat --version` | `.\gradlew.bat build` | `.\gradlew.bat test` |
| Windows Command Prompt | `gradlew.bat --version` | `gradlew.bat build` | `gradlew.bat test` |

The `build` and `test` tasks exist when project plugins provide them—for instance, `java` or `java-library`; an empty `base` project may not have a `test` task yet. Use `help` or `tasks --all` to see actual tasks.

**PowerShell:** the `.\` prefix specifies executing a file in the current directory; typing bare `gradlew` may fail with "not recognized". **Linux/macOS:** the `./` prefix means execute the file in the current directory. **WSL:** if you are inside a WSL Linux shell, use `./gradlew` and WSL's Java/JDK rather than mistakenly invoking the Windows batch script.

Examples running multiple tasks or requesting plain console logs:

```bash
./gradlew clean build --console=plain
./gradlew tasks --all
```

```powershell
.\gradlew.bat clean build --console=plain
.\gradlew.bat tasks --all
```

Gradle executes tasks according to dependencies and up-to-date status; "same task + same Gradle" does not mean logs, execution time, or binary outputs are byte-for-byte identical across every OS.

## 6. Cross-Platform Practice Check with a Minimal Task

To prove that **the exact same task** runs across all three OSes, create a minimal Groovy DSL Gradle project (for a new demo project—do not overwrite a real project's build scripts).

`settings.gradle`:

```groovy
rootProject.name = 'wrapper-demo'
```

`build.gradle`:

```groovy
plugins {
    id 'base'
}

tasks.register('helloWrapper') {
    doLast {
        println 'Gradle Wrapper OK'
    }
}
```

Generate the Wrapper as shown in section 4. Run from the corresponding terminal:

```bash
# Linux/macOS
./gradlew -q helloWrapper
```

```powershell
# Windows PowerShell
.\gradlew.bat -q helloWrapper
```

```bat
REM Windows Command Prompt
gradlew.bat -q helloWrapper
```

The stdout result **of this demo task** across all three environments:

```text
Gradle Wrapper OK
```

Depending on the environment, the first run may print Gradle download messages on another stream. The `-q` flag reduces Gradle logging to make comparing stdout easier. Because the example uses the `base` plugin, it demonstrates the Wrapper and tasks in isolation without needing Java sources. In a real Java project, replace `helloWrapper` with `test` or `build` and inspect the actual build/test reports.

## 7. What Does the Wrapper Do When Executed?

```text
User command
  ├── Linux/macOS: ./gradlew
  └── Windows:    gradlew.bat
          |
          v
   gradle-wrapper.jar
          |
          v
   Reads gradle-wrapper.properties
          |
          v
   Looks for Gradle distribution in cache
          |
     Found --+-- Missing -> Downloads ZIP -> Verifies SHA-256 if configured
          |                                -> Extracts/caches
          v
   Launches exact Gradle distribution
          |
          v
   Executes task: help / build / test / ...
```

By default, Gradle stores distributions at `GRADLE_USER_HOME/wrapper/dists` (usually `~/.gradle/wrapper/dists` on Linux/macOS, or `.gradle\wrapper\dists` under the user profile on Windows). You can set a custom `GRADLE_USER_HOME` for special environments; this is a per-machine cache and is not committed to the repository.

Typical contents of `gradle/wrapper/gradle-wrapper.properties`:

```properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.14.3-bin.zip
networkTimeout=10000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
```

In this example, `distributionUrl` pins Gradle **8.14.3**. The other keys control storage location, timeout, and URL validation; real files may contain additional settings. Do not set `distributionUrl` to `latest` when aiming for reproducible builds, and do not manually edit scripts or the JAR to "upgrade".

## 8. Committing the Wrapper for Teammates and CI

Commit **all four files**, and do not omit `gradle-wrapper.jar` from Git merely because of its `.jar` extension. If `.gitignore` ignores all JARs, explicitly allow `gradle/wrapper/gradle-wrapper.jar`.

```bash
git add gradlew gradlew.bat gradle/wrapper/gradle-wrapper.jar gradle/wrapper/gradle-wrapper.properties
git status --short
git diff --cached -- gradlew gradlew.bat gradle/wrapper/gradle-wrapper.properties
```

On Linux/macOS, the Unix script must have the execute bit:

```bash
chmod +x gradlew
git add gradlew
git ls-files --stage gradlew
```

In Git, the expected mode of `gradlew` is `100755`, not `100644`. If you are on Windows and need to set the execute bit in the Git index, use:

```powershell
git add --chmod=+x gradlew
git ls-files --stage gradlew
```

To prevent line-ending errors in cross-platform development, the repository can configure `.gitattributes`:

```gitattributes
gradlew text eol=lf
gradlew.bat text eol=crlf
gradle/wrapper/gradle-wrapper.jar binary
```

`gradlew` requires **LF** line endings, as CRLF can cause `/bin/sh^M` errors on Linux. `gradlew.bat` runs on Windows. When adding `.gitattributes` to an existing repo, inspect and normalize changes deliberately; do not reformat unrelated files in bulk.

Do not commit `.gradle/`, `build/`, or Gradle distribution ZIPs to Git just to make the Wrapper work. Each machine downloads and caches the specified distribution automatically.

## 9. Controlled Gradle Wrapper Upgrades

When a project already has a Wrapper and you decide to move to a new version, use the **current Wrapper's task**. For example, upgrading to Gradle 8.14.3 from a compatible older version:

```bash
# Linux/macOS
./gradlew :wrapper --gradle-version=8.14.3 --distribution-type=bin
./gradlew :wrapper
./gradlew --version
./gradlew build
```

```powershell
# Windows PowerShell
.\gradlew.bat :wrapper --gradle-version=8.14.3 --distribution-type=bin
.\gradlew.bat :wrapper
.\gradlew.bat --version
.\gradlew.bat build
```

**Why run `:wrapper` twice?** The first run usually updates `gradle-wrapper.properties`. The second run executes using the newly specified distribution to refresh both the scripts and the JAR; Gradle recommends this when synchronizing the full Wrapper set. If the project already has `distributionSha256Sum` enabled and you change the version or ZIP type, you must supply the exact checksum of the new ZIP to the Wrapper task; otherwise, the task may refuse to update.

After upgrading, review the diff of **all four files**, check JDK/plugin compatibility, run tasks and tests across supported OSes, and then commit. Avoid mixing a Gradle upgrade with simultaneously upgrading all dependencies unless necessary.

## 10. Security and Consistency When Downloading Gradle

- **Verify the distribution ZIP's SHA-256:** obtain the official checksum from Gradle's release page or the `.sha256` file for the exact version and ZIP type. For the example ZIP, the official source is `https://services.gradle.org/distributions/gradle-8.14.3-bin.zip.sha256`. Add the 64-character hex value to `distributionSha256Sum` in `gradle-wrapper.properties`, or pass `--gradle-distribution-sha256-sum` when running the Wrapper task. **Never fabricate a checksum** and do not use an `all.zip` checksum for `bin.zip`.
- **Scope of the check:** the Wrapper verifies the distribution SHA-256 **when the distribution has not yet been downloaded**. A ZIP already in cache is not automatically re-verified on every subsequent run.
- **Verify the Wrapper JAR:** `gradle-wrapper.jar` itself is executable code, so review changed files and verify the JAR checksum against official documentation during upgrades or pull requests. The `gradle/actions/setup-gradle@v4` action on GitHub Actions includes built-in Wrapper JAR verification.
- **Keep download sources trustworthy:** use `services.gradle.org` or a controlled corporate mirror; avoid untrusted links/ZIPs and never commit proxy passwords or tokens in Wrapper files.
- **Align the environment:** pin the JDK/toolchain and critical plugins/dependencies; for external dependencies, consider dependency locking/verification. The Wrapper only guarantees which Gradle version is invoked, not that every build input is identical.

If your company uses a proxy or internal mirror, configure it per Gradle's documentation and organizational policy; network distribution downloads can fail due to TLS, DNS, proxy, or certificates even when the Wrapper scripts are completely valid.

## 11. Verifying on CI Across Windows + Linux + macOS

GitHub Actions can run the same repository across three runners to catch shell, file permission, and JDK differences early. Example `.github/workflows/gradle-wrapper.yml`:

```yaml
name: Verify Gradle Wrapper

on:
  push:
  pull_request:

jobs:
  verify:
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest, macos-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - uses: gradle/actions/setup-gradle@v4
      - name: Verify on Linux and macOS
        if: runner.os != 'Windows'
        run: ./gradlew --version && ./gradlew help
      - name: Verify on Windows
        if: runner.os == 'Windows'
        shell: pwsh
        run: .\gradlew.bat --version; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; .\gradlew.bat help; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

This serves as a general smoke test for any Gradle build. For Java projects with `test`/`build` tasks, replace or supplement with those tasks for full verification. Runners execute the **scripts committed in Git**, not a preinstalled Gradle. The Gradle setup action supports caching and Wrapper JAR verification; adjust JDK 17 in the example to match your project.

## 12. Common Errors and Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `./gradlew: Permission denied` (Linux/macOS) | `gradlew` lacks execute bit | `chmod +x gradlew`, commit mode `100755`; verify with `git ls-files --stage gradlew` |
| `/bin/sh^M: bad interpreter` or `\r` character error | Unix script converted to CRLF | Convert `gradlew` back to LF, set `.gitattributes`, and recommit |
| PowerShell reports `gradlew` is not recognized | Missing directory prefix or wrong script | Run `.\gradlew.bat help` at root |
| `java` missing or "JAVA_HOME is set to an invalid directory" | JDK not installed, wrong `PATH`/`JAVA_HOME` | Install/select compatible JDK; check `java -version` and env vars |
| "Unsupported class file major version", JVM version error | Gradle/plugin/JDK incompatibility | Check compatibility matrix, Gradle JVM, and toolchain; switch to supported versions |
| `Could not find or load main class org.gradle.wrapper.GradleWrapperMain` | Missing/corrupted `gradle-wrapper.jar` or incomplete checkout | Restore verified JAR from Git/official release; commit all four files |
| Download timeout, `PKIX path building failed`, proxy error | Network/TLS/certificate/proxy | Check URL, connectivity, trusted CA/proxy; configure Gradle per environment; never disable TLS verification arbitrarily |
| Checksum mismatch | ZIP does not match declared SHA or wrong type/release used | Match exact `distributionUrl` and official SHA; never remove check to bypass error |
| `Task 'test' not found` | Build does not apply a plugin providing a `test` task | Check `./gradlew tasks --all` or `gradlew.bat tasks --all` |
| Offline build fails on a new machine | Distribution/dependencies not yet cached | Allow initial online download; only use offline mode once cache is complete |

**Do not solve errors by installing "any Gradle version" and switching to `gradle build`:** doing so bypasses the repository's Gradle version contract.

## 13. Acceptance Checklist for a Cross-Platform Repository

1. Repository contains `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, and `gradle/wrapper/gradle-wrapper.properties`; all are committed.
2. `distributionUrl` points to **a specific version and ZIP type**; SHA-256 checksum, if configured, matches that exact ZIP.
3. `gradlew` uses LF and is committed with the execute bit; `gradlew.bat` is present for Windows.
4. All three OSes show the same Gradle version from Wrapper `--version`; machines do not require global Gradle.
5. `help` succeeds and actual tasks (`build`/`test` where present) are verified; CI runs via the Wrapper with the chosen JDK.
6. When upgrading Gradle, refresh the full Wrapper set, verify checksums, review the diff, and re-run CI.

## Official Reference Documentation

- [Gradle Wrapper — adding, running, upgrading, checksums](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
- [Wrapper Basics — file functions and OS-specific commands](https://docs.gradle.org/current/userguide/gradle_wrapper_basics.html)
- [Gradle Compatibility Matrix — JDK/Gradle](https://docs.gradle.org/current/userguide/compatibility.html)
- [Gradle 8.14.3 release notes — example version used in this article](https://docs.gradle.org/8.14.3/release-notes.html)
- [Gradle best practices for security](https://docs.gradle.org/current/userguide/best_practices_security.html)
