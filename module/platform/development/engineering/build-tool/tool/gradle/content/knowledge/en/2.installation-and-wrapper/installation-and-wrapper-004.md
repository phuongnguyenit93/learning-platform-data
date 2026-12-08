# Gradle Wrapper: The Roles of `gradlew`, `gradlew.bat`, and `gradle-wrapper`

## 1. What Problem Does the Gradle Wrapper Solve?

When working in a team, developer laptops, CI servers, and deployment environments may have different versions of Gradle installed. If everyone runs `gradle build`, the command uses whichever Gradle version happens to be on each machine's `PATH`; version differences can lead to differing behavior, plugin errors, or inconsistent build results.

The **Gradle Wrapper** is a small set of files stored alongside the project's source code. Instead of requiring everyone to install the exact Gradle version, the project declares a Gradle distribution in `gradle-wrapper.properties`; the `gradlew` or `gradlew.bat` scripts launch that version and download it automatically if the machine does not have it yet.

Key distinctions:

- **No global Gradle installation is needed** to run *a project that already has a complete Wrapper*.
- **A compatible Java/JDK is still required** to launch the Wrapper and run the chosen Gradle version; the project's Java toolchain is a related concept but distinct from the Java used to run Gradle itself.
- **Network access may be needed on the first run** to download the distribution; subsequent runs typically reuse the cached copy.
- The Wrapper standardizes the **build tool version**; it does not by itself guarantee that all dependencies, environments, configuration variables, or build inputs are identical.

## 2. Four Files That Make Up a Complete Wrapper

A project using Gradle Kotlin DSL may look like this (with Groovy DSL, the corresponding files are `settings.gradle` and `build.gradle`):

```text
my-project/
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── settings.gradle.kts
├── build.gradle.kts
└── src/
```

| File | Primary function | When is it used? |
| --- | --- | --- |
| `gradlew` | Shell script for Linux, macOS, and Unix environments; locates Java and invokes the Wrapper JAR | Running `./gradlew ...` in a Unix terminal |
| `gradlew.bat` | Batch script for Windows, performing the same role as `gradlew` | Running `gradlew.bat ...` or `.\gradlew.bat ...` on Windows |
| `gradle/wrapper/gradle-wrapper.jar` | Contains Java code to read configuration, download/extract the required Gradle distribution, and launch it | Invoked by both scripts via the JVM |
| `gradle/wrapper/gradle-wrapper.properties` | Declares the URL and options for downloading the Gradle distribution | Read by the Wrapper JAR before launching Gradle |

**`gradle-wrapper` is not the name of a separate command.** Learners often use this name to refer to the Wrapper component in general or to the two files `gradle-wrapper.jar` and `gradle-wrapper.properties` inside `gradle/wrapper/`.

`settings.gradle(.kts)` describes the build structure, and `build.gradle(.kts)` declares plugins, tasks, and dependencies. They are *project* configuration files and do not replace the four Wrapper files.

## 3. Execution Flow: Who Calls Whom?

```text
User runs ./gradlew test (Linux/macOS)
       or .\gradlew.bat test (Windows)
                   │
                   ▼
          gradlew / gradlew.bat
         locates Java and invokes JVM
        with gradle-wrapper.jar on classpath
                   │
                   ▼
           GradleWrapperMain
     reads gradle-wrapper.properties
                   │
      ┌────────────┴────────────┐
      │                         │
  Gradle already           Matching Gradle not
   in cache?                  in cache yet?
      │                         │
      │                  downloads ZIP from distributionUrl
      │                  verifies checksum if configured
      │                  extracts into GRADLE_USER_HOME
      └────────────┬────────────┘
                   ▼
             starts Gradle
         forwards arguments: test
                   │
                   ▼
          Gradle executes task
```

Specifically, each script passes the user's arguments to the Java program `org.gradle.wrapper.GradleWrapperMain` inside the JAR. This program uses `distributionUrl` to determine which Gradle version to run; if needed, it downloads and extracts the distribution under `GRADLE_USER_HOME/wrapper/dists` (typically located under `~/.gradle` on Linux/macOS or the Windows user directory). Gradle then executes the requested tasks and arguments.

For example, `./gradlew test --info` is not a shell script executing tests on its own: the script simply **launches Gradle** and passes `test --info` to Gradle to handle. If the project does not define a `test` task, Gradle may report task not found, even though the Wrapper itself is working properly.

The **Gradle distribution** cache in `wrapper/dists` is separate from Gradle's dependency cache and from the project-local `.gradle/` folder. Extracted Gradle distributions should not be committed to Git.

## 4. Role of `gradlew` on Linux/macOS

`gradlew` is a shell script generated by Gradle at the build root. It sets up paths and environment needed to invoke the Wrapper JAR via Java. Users must specify the relative `./` path because the current directory is typically not in `PATH`.

```bash
# From the root directory of a project with a Wrapper
./gradlew --version
./gradlew tasks
./gradlew build

# Only when the project has a test task
./gradlew test
```

Meaning:

- `--version`: prints the Gradle version **launched by the Wrapper**; this is the easiest setup check and makes no assumptions about what tasks the project defines.
- `tasks`: lists tasks exposed by Gradle for the current build.
- `build`: invokes the `build` task when project plugins/configuration provide it.
- `test`: invokes the `test` task when the project defines one, commonly in Java projects.

On Linux/macOS, the script usually needs execute permission. If you get `Permission denied`, you can run:

```bash
chmod +x gradlew
./gradlew --version
```

In Git, the executable bit of `gradlew` must be preserved in commits so new teammates and CI runners can use it right after cloning. Do not manually edit generated script contents without controlled reasons; regenerate them via the `wrapper` task.

## 5. Role of `gradlew.bat` on Windows

Windows normally runs the **batch script** `gradlew.bat`, which also locates Java and invokes the same `gradle-wrapper.jar`. Both scripts target the same `gradle-wrapper.properties` configuration, so on the same project they select the identical Gradle distribution.

In **Command Prompt** (cmd.exe):

```bat
gradlew.bat --version
gradlew.bat tasks
gradlew.bat build
```

In **PowerShell** (at the project root directory):

```powershell
.\gradlew.bat --version
.\gradlew.bat tasks
.\gradlew.bat build
```

PowerShell normally requires `.\` to execute a program in the current directory. `.bat` files do not use Unix-style executable bits, so `chmod +x` is not a fix for execution errors on Windows. If one user runs on Linux and another runs on Windows, **they invoke different scripts but use the same Gradle version configuration**.

## 6. `gradle-wrapper.jar`: The Actual Bootstrapper

`gradle/wrapper/gradle-wrapper.jar` is the JAR containing the Wrapper's Java program—it is neither the full Gradle distribution nor your project's application JAR. Its primary responsibility is to read the properties file, find or download the matching Gradle distribution, extract it when needed, and hand execution over to Gradle.

Therefore:

1. Having `gradlew` without `gradle-wrapper.jar` prevents the script from launching the Wrapper program properly; errors typically mention `org.gradle.wrapper.GradleWrapperMain`.
2. **Commit the JAR to Git** along with the scripts and properties; overly broad `*.jar` ignore rules can accidentally exclude this file from commits.
3. The JAR is executable binary code, so verify its provenance and check the Wrapper JAR checksum when upgrading or accepting changes from untrusted sources.
4. Do not replace the JAR with an arbitrary JAR file, and never download a JAR from an unfamiliar source as a "quick fix" for a missing Wrapper.

## 7. `gradle-wrapper.properties`: Version and Download Location

Illustrative example for Gradle `9.9.0` (the version in the URL is a **fixed example**; when applying it, choose a version compatible with your project):

```properties
# gradle/wrapper/gradle-wrapper.properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-9.9.0-bin.zip
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
networkTimeout=10000
validateDistributionUrl=true
```

Key properties:

| Property | Meaning |
| --- | --- |
| `distributionUrl` | URL of the Gradle distribution to download and run; the version appears in the ZIP filename, e.g., `gradle-9.9.0-bin.zip` |
| `distributionBase`, `distributionPath` | Location of the installed/extracted distribution directory |
| `zipStoreBase`, `zipStorePath` | Location where downloaded ZIP files are stored |
| `networkTimeout` | Download timeout in milliseconds |
| `validateDistributionUrl` | Controls URL validation when configuring/regenerating the Wrapper |
| `distributionSha256Sum` | Optional **real** SHA-256 checksum of the distribution ZIP, used to verify fresh downloads |

In Java `.properties` format, `https\://` is a valid representation of `https://`; the `\` before `:` is an escape character. Choosing `-bin.zip` provides the Gradle runtime sufficient for most builds and downloads faster; `-all.zip` additionally includes Gradle's source code and documentation, useful for certain IDE features but heavier. This refers to the **Gradle distribution**, not your application's packaging format.

When verifying distribution integrity, obtain the published SHA-256 for the **exact URL/version/ZIP type** from official Gradle sources and put it in `distributionSha256Sum`. Do not insert a fake hash or the JAR file's hash into this property. Distribution checksum verification runs when the Wrapper needs to download that distribution; if the distribution is already cached, subsequent runs may not re-download or re-check the ZIP.

Do not confuse `gradle-wrapper.properties` with `gradle.properties`: the former controls **locating and launching Gradle**, while the latter typically holds properties and settings for the Gradle build itself.

## 8. Creating the Wrapper for a Project for the First Time

For a new Gradle project or an existing project without a Wrapper, you can use a locally installed Gradle **once** to generate the files:

```bash
# Run at the root directory of an initialized Gradle project
gradle :wrapper --gradle-version 9.9.0 --distribution-type bin

# From this point on, use the project's Wrapper
./gradlew --version
```

The `:` in `:wrapper` targets the root project's task. If you create a project via `gradle init`, the tool usually generates the Wrapper files automatically during initialization. On Windows, after generating the Wrapper, verify with `.\gradlew.bat --version`.

After generation, add **all four files** to version control:

```bash
git add gradlew gradlew.bat gradle/wrapper/gradle-wrapper.jar gradle/wrapper/gradle-wrapper.properties
git commit -m "Add Gradle Wrapper"
```

The `git commit` command here is only an example learner workflow; it is not required for the Wrapper to run on the current machine. Check the executable status of `gradlew` on Unix systems before committing.

## 9. Controlled Gradle Version Upgrades

When changing versions, run the project's `:wrapper` task instead of manually replacing scripts or the JAR. The following example upgrades to `9.9.0` when the project is on an older version and **has not yet enabled `distributionSha256Sum`**:

```bash
./gradlew :wrapper --gradle-version 9.9.0 --distribution-type bin
./gradlew :wrapper --gradle-version 9.9.0 --distribution-type bin
./gradlew --version
```

The first run may only update `gradle-wrapper.properties`; the second run executes under the new Gradle version to refresh both the Wrapper JAR and the scripts. Afterward, run appropriate verification tasks, inspect changes across all four files, and commit them together. On Windows, use `.\gradlew.bat` instead of `./gradlew`.

**If properties already contains `distributionSha256Sum`**, changing versions requires supplying the matching new SHA-256—for example via `--gradle-distribution-sha256-sum` with the real checksum from the release page; the task may refuse to upgrade if the old checksum is not updated. Never keep an old version's checksum, and never bypass a mismatch error just to make a build pass.

Before upgrading, read the target Gradle version's compatibility docs (Java running Gradle, plugins, Android/Kotlin if applicable), run tests, and review release notes. **Pin a specific version** in the project so CI has stable inputs; dynamic labels like `latest` are better suited to controlled experiments than reproducible builds.

## 10. The Wrapper in Team Collaboration, IDEs, and CI

In the same repository, each environment uses the command matching its operating system:

| Environment | Example command | Requirements |
| --- | --- | --- |
| Linux/macOS machine | `./gradlew build` | Compatible Java; executable script |
| Windows PowerShell | `.\gradlew.bat build` | Compatible Java |
| Linux CI runner | `./gradlew --no-daemon build` | Runner provides Java, execute permission, distribution/cache access |
| Gradle-capable IDE | Choose **project's Gradle Wrapper** | IDE reads Wrapper config instead of forcing globally installed Gradle |

In CI, standard practice is to check out the code, set up a compatible JDK, let the Wrapper download/read the distribution, and run `./gradlew ...`. Depending on the project, `GRADLE_USER_HOME` can be cached to avoid repeated downloads; protect the cache and key it appropriately when versions change. The Wrapper does not provision a JDK for the runner, does not invent nonexistent tasks, and does not replace proxy/certificate settings required by the network environment.

## 11. Common Errors and Root Cause Diagnosis

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `./gradlew: Permission denied` | `gradlew` lacks execute permission on Unix | `chmod +x gradlew`, store executable bit in Git |
| `java: command not found` or `JAVA_HOME` error | Java missing or environment points to wrong JDK | Install/select compatible JDK; check `java -version` and `JAVA_HOME` |
| `Could not find or load main class org.gradle.wrapper.GradleWrapperMain` | Missing/corrupted `gradle-wrapper.jar` or broken script/classpath | Verify all four files, restore legitimate JAR, and verify integrity |
| Wrapper fails to download ZIP, TLS, proxy, 404/403 | Invalid `distributionUrl`, offline, proxy/certificate, or access permissions | Check URL, connectivity, and valid proxy/certificate/mirror config; do not disable security checks arbitrarily |
| SHA-256 mismatch | ZIP altered/corrupted or hash does not match version/ZIP type | Match URL and SHA-256 against official release; discard bad download and fetch from trusted source |
| Unix reports `/bin/sh^M`, `bad interpreter` | Script converted to CRLF when saving/transferring across OSes | Restore LF line endings for `gradlew` and configure Git appropriately |
| `gradle --version` differs from `./gradlew --version` | First uses global Gradle, second uses project version | Use the Wrapper for project builds; inspect `distributionUrl` to confirm version |
| First run fails with `--offline` | Gradle distribution not yet in cache | Allow initial download or pre-populate distribution; `--offline` cannot synthesize missing Gradle |

If `./gradlew --version` succeeds while `./gradlew test` reports `Task 'test' not found`, inspect the project's plugin/task configuration: this is a task issue, not evidence that the Wrapper is broken.

## 12. Self-Check After Cloning a Project

From the root directory, check sequentially:

1. Confirm `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, and `gradle/wrapper/gradle-wrapper.properties` are present.
2. Open properties and verify `distributionUrl` points to the expected Gradle version and checksum (if present) matches that exact ZIP.
3. Check the active Java with `java -version`; ensure the Java version meets Gradle's requirements.
4. Run `./gradlew --version` (Linux/macOS) or `.\gradlew.bat --version` (Windows) and match the printed version against the URL.
5. Run `tasks` to view available tasks; then run `build`/`test` according to the project's actual configuration.
6. If onboarding/CI fails, isolate **script → JAR → distribution download → JVM/Gradle → task/dependency** to pinpoint the exact layer to fix.

**Remember:** `gradlew` and `gradlew.bat` are the OS-specific entry points; `gradle-wrapper.jar` is the bootstrap/download code; `gradle-wrapper.properties` specifies the Gradle version and download settings. All four files must stay together in the repository so every machine runs the exact build tool version chosen by the project.

## References

- [Gradle User Manual — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): mechanics, creation, usage, upgrading, URL/checksum options.
- [Gradle User Manual — Installing Gradle](https://docs.gradle.org/current/userguide/installation.html): required Java and bootstrapping projects.
- [Gradle User Manual — Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html): verifying distribution and Wrapper JAR checksums.
