# Building from a Clean Checkout on Another Machine

A Java project can build successfully on the author's machine yet fail when a teammate checks it out on a new machine or when CI runs in a clean environment. The cause usually lies in hidden inputs: a globally installed JDK, cached dependencies, uncommitted local config files, custom environment variables, stale outputs from an earlier build, or settings added automatically by an IDE.

Testing a build from a clean checkout verifies that the repository describes everything needed to recreate the artifact. The verifier checks out the exact source revision, prepares the right toolchain, uses the build wrapper, resolves dependencies from declared repositories, runs tests, and inspects the output.

Two levels should be distinguished:

- **Repeatable build:** the same controlled inputs and environment produce equivalent results.
- **Reproducible build (strict):** the same defined inputs produce a byte-for-byte identical artifact.

A build succeeding on another machine does not prove the artifact is byte-for-byte identical. Conversely, identical checksums do not prove the application meets functional requirements. Reproducibility must be considered alongside correctness, testing, and traceability.

    Defined repository / commit
                 |
                 v
           Fresh checkout
                 |
                 v
       Prepare JDK + wrapper
                 |
                 v
    Verify configuration and dependencies
                 |
                 v
          Clean build + tests
                 |
                 v
        Compare output / checksum
                 |
                 v
     Record environment and results

## 1. Why Test on Another Machine?

Development machines often accumulate state not fully reflected in the repository:

- Globally installed JDK or Maven/Gradle.
- Dependencies already cached or in a local repository.
- Environment variables like `JAVA_HOME`, proxies, or repository tokens.
- Personal uncommitted configuration files.
- Leftover `.class` files, generated sources, or resources from prior builds.
- IDE-selected JDKs, added annotation processors, or custom run configurations.
- Native libraries or external tools installed on the machine.
- Build cache hiding an undeclared dependency input.

Such state can allow a build to pass on a personal machine even though the repository does not fully declare its requirements. A fresh checkout tests whether required inputs are properly declared and documented.

Before starting, answer:

1. Which commit or tag should be tested?
2. Which JDK version does the project require?
3. Is there a Gradle Wrapper or Maven Wrapper?
4. From which repositories are dependencies fetched, and what authentication is needed?
5. Are any environment variables or local config files mandatory?
6. Are external tools such as Docker, Node.js, `protoc`, or native compilers required?
7. What are the standard build and test/package commands?
8. Where are artifacts, reports, and checksums generated?

If these questions lack answers in the repository or onboarding docs, add the missing information so others can reproduce the workflow.

## 2. Identifying the Exact Source Revision

To compare two builds, first ensure both use the same source code input. Do not compare a machine with uncommitted changes against another machine checked out to an old commit.

### Checking Git Status on the Original Machine

Run:

    git status --short
    git rev-parse HEAD
    git branch --show-current

- `git status --short` shows modified files, untracked files, or index status.
- `git rev-parse HEAD` prints the current commit.
- `git branch --show-current` prints the checked-out branch.

If a build relies on uncommitted changes, commit them or document them explicitly before comparing. A commit SHA is a better reference than a branch name because branches move over time.

### Fresh Clone on Another Machine

Example:

    git clone https://example.com/team/java-app.git
    cd java-app
    git checkout <commit-sha>

If the repository uses SSH or an internal system, substitute the URL provided by your organization. After checking out, verify:

    git rev-parse HEAD
    git status --short

The commit SHA must match the recorded target. The working tree should be clean before building.

### Using a Worktree or Separate Clone

If you do not want to disturb your active development directory, create a separate clone or a Git worktree:

    git worktree add ../java-app-clean <commit-sha>

A worktree shares the object database with the original repository while maintaining a separate working directory. It is useful for testing a commit without switching branches in your working folder. If the goal is testing behavior on a new machine, still perform an independent clone on that machine because a worktree does not simulate another machine's environment.

### Do Not Delete Working Data Indiscriminately

`git clean -xfd` deletes untracked files, including local config files or unrecoverable data. Do not run it merely to clean up without checking what is there. Preview files that would be deleted with:

    git clean -ndx

A fresh clone is usually safer and clearer for testing a build from a clean state.

## 3. Inspecting Repository Structure and Documentation

After checking out, inspect the root files to identify the build tool and instructions.

Typical Gradle structure:

    java-app/
    ├── .gitignore
    ├── README.md
    ├── CONTRIBUTING.md
    ├── gradlew
    ├── gradlew.bat
    ├── gradle/
    │   └── wrapper/
    ├── settings.gradle
    ├── build.gradle
    └── src/

Maven projects typically have `pom.xml`, `mvnw`, `mvnw.cmd`, and `.mvn/wrapper/`.

Documentation should specify:

- Required JDK or toolchain.
- Standard wrapper commands.
- Required environment variables and how to obtain values safely.
- Dependency repositories requiring access.
- How to run tests and produce artifacts.
- External tools that must be installed.
- Special build profiles or properties.
- Output locations and how to verify build success.

New team members should not have to infer build commands from an IDE. The wrapper and repository documentation should be the primary guide.

## 4. Using the Gradle Wrapper Instead of Global Gradle

The Gradle Wrapper consists of launch scripts and configuration pinning the project's Gradle version. Running the wrapper downloads and uses the version declared in `gradle/wrapper/gradle-wrapper.properties` if not already present.

Example configuration:

    distributionUrl=https://services.gradle.org/distributions/gradle-8.10.2-bin.zip

The value above is only an example; use the actual version specified by the repository.

Linux/macOS:

    ./gradlew --version
    ./gradlew clean test

If the wrapper script lacks execute permissions after checkout, check the mode stored by Git. You can add execute permission in the working tree:

    chmod +x gradlew

If missing executable bits happen repeatedly, fix the file mode in Git so future checkouts get the right permissions.

Windows PowerShell:

    .\gradlew.bat --version
    .\gradlew.bat clean test

The Wrapper prevents Machine A from using Gradle 8.x while Machine B uses a globally installed Gradle 7.x. It does not automatically pin the JDK, dependency repositories, environment variables, or all plugins; those still must be managed separately.

Gradle repositories typically need these files:

    gradlew
    gradlew.bat
    gradle/wrapper/gradle-wrapper.jar
    gradle/wrapper/gradle-wrapper.properties

The Wrapper JAR and scripts are part of the build bootstrap. Keep them in version control as recommended by Gradle. Verify the distribution configuration and checksum if the project uses distribution verification properties.

## 5. Using the Maven Wrapper

The Maven Wrapper lets a project specify the Maven version contributors and CI must use instead of relying on globally installed Maven.

Common files:

    mvnw
    mvnw.cmd
    .mvn/
    └── wrapper/
        ├── maven-wrapper.properties
        └── maven-wrapper.jar

Depending on the wrapper type generated, some bootstrap files may differ.

Example `maven-wrapper.properties`:

    distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip

This is only an example of specifying a Maven distribution. Use the version verified by the project.

Linux/macOS:

    ./mvnw --version
    ./mvnw clean verify

Windows:

    .\mvnw.cmd --version
    .\mvnw.cmd clean verify

The Maven Wrapper pins the Maven version, though the JDK must still be compatible. Maven can run on a different JDK than the target bytecode version if compiler/toolchain settings permit; clearly state the JDK required for the build.

## 6. Pinning the JDK Version and Toolchain

Java builds depend on both compiler and runtime versions. Writing only "requires Java" in the README is insufficient. Specify the JDK version, vendor if needed, and how the build tool selects the toolchain.

### Checking Which JDK Is Used

Run:

    java -version
    javac -version

For Gradle, also inspect the JVM used by the Gradle daemon:

    ./gradlew --version

Output shows the Gradle version and JVM associated with the build process. Terminal `java -version` and the JVM used by the Gradle daemon can differ if `JAVA_HOME`, daemon JVM criteria, or toolchain settings are configured differently.

### Declaring a Java Toolchain in Gradle

Example:

    java {
        toolchain {
            languageVersion = JavaLanguageVersion.of(21)
        }
    }

This tells Gradle to use a Java 21 toolchain for supported Java tasks. The new machine must have a matching JDK or be configured so Gradle locates/downloads toolchains per project policy. Do not assume toolchains will download automatically without configuring a resolver and appropriate access.

### Declaring Compiler Release

If the build uses a newer JDK while needing older bytecode/API compatibility, configure:

    tasks.withType(JavaCompile).configureEach {
        options.release = 17
        options.encoding = 'UTF-8'
    }

`options.release` controls the target language level, bytecode, and standard Java APIs. It does not mean the task necessarily runs on JDK 17; the selected compiler toolchain must still support that release.

### Maven Compiler/Toolchain

In Maven, configure the compiler plugin:

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

`maven.compiler.release` selects the target API and bytecode. To use a compiler JDK different from the JVM running Maven, use the Maven Toolchains Plugin and `toolchains.xml` in local/CI environments. A toolchains file contains per-machine JDK installation paths and is therefore configured locally, while version requirements are documented in the project.

### Do Not Confuse the Build Runtime JDK with Target Java

A project may run Maven/Gradle on JDK 21 while compiling the application with release 17. Conversely, a build plugin may require a newer JDK even when the application runs on an older Java version. Check all four:

- The JDK running the build tool.
- The JDK/compiler toolchain used for compilation.
- The Java version of the runtime image or deployment server.
- The API/bytecode version targeted by the artifact.

## 7. Controlling Dependencies and Repositories

A fresh machine usually has no dependency cache. This is a good test for catching undeclared dependencies or misconfigured repositories.

### Using Explicit Versions

Prefer explicit versions or managed dependency locking/BOM mechanisms. Dynamic versions like `1.+`, `latest.release`, or ranges can resolve to different versions over time based on repository metadata.

Gradle can enable dependency locking:

    dependencyLocking {
        lockAllConfigurations()
    }

Then generate/update lock state per project workflow and commit lockfiles. Locking preserves resolved versions; it does not automatically guarantee immutable artifact contents if a repository permits overwriting the same coordinates.

Maven typically manages versions centrally via `dependencyManagement`, BOMs, and explicit versions in the POM. Additional tools can be used to generate dependency locks if required by the project. What matters is defining the dependency graph and controlling version updates.

### Local Repository Is Not the Source of Truth

Maven typically stores dependencies in `~/.m2/repository`; Gradle caches dependencies in the user directory. A build can pass because an old machine had a manually installed JAR or cached artifacts from a repository that is no longer reachable.

To verify, clone fresh and run the build with an empty or isolated cache. You do not need to wipe your global user cache; use a temporary cache directory for the test.

Gradle example on Linux/macOS:

    GRADLE_USER_HOME=/tmp/gradle-home-clean ./gradlew clean build

On PowerShell:

    $env:GRADLE_USER_HOME = Join-Path $env:TEMP 'gradle-home-clean'
    .\gradlew.bat clean build

Maven can use a separate local repository:

    mvn -Dmaven.repo.local=/tmp/m2-repository-clean clean verify

On Windows, substitute an appropriate temporary directory path. The wrapper distribution and dependencies will need to be re-downloaded; the machine must have repository access. An isolated cache verifies dependency resolution, though it makes that build slower.

### Private Repositories and Credentials

If dependencies live in an internal repository, the new machine needs the URL and authentication method. Never commit tokens or passwords into `build.gradle`, `pom.xml`, or shared config files.

Gradle can read credentials from environment variables or Gradle properties outside the repository. Maven typically uses `<server>` entries in `settings.xml` whose IDs match repository IDs in POMs/settings profiles. Onboarding docs should describe:

- Which repositories require access.
- Where credentials are issued.
- Which environment variable names or server IDs to configure.
- How to verify dependency read access.
- How to handle VPN/proxy issues on a new machine.

If the build needs secrets to download dependencies or run tasks, use the CI secret store or an organization-approved credential mechanism.

## 8. Controlling Environment Variables and Local Configuration

Builds can depend on environment variables such as:

    JAVA_HOME
    GRADLE_USER_HOME
    MAVEN_OPTS
    HTTP_PROXY / HTTPS_PROXY
    ARTIFACT_REPOSITORY_USER
    ARTIFACT_REPOSITORY_TOKEN

These are only examples; actual variable names are determined by the project and tools. Distinguish:

- **Mandatory configuration:** without it, the build cannot finish (e.g., private repository credentials).
- **Optional configuration:** sensible defaults exist (e.g., local log level).
- **Secrets:** never committed or logged (e.g., tokens and passwords).
- **Per-environment configuration:** varies across local, CI, staging, and production.

### Providing Example Files

If a project requires local configuration files, commit a template file:

    config/
    ├── application.example.yml
    └── application.local.yml

The local file can hold personal data and must be excluded from Git if it contains secrets. The README should instruct copying the template and filling in required values. The build should fail clearly when mandatory configuration is missing rather than silently falling back to dummy values.

### Do Not Depend on the IDE

If a project only builds after importing into an IDE, check whether the IDE is:

- Automatically supplying a JDK or annotation processor.
- Using profiles/VM options absent from wrapper commands.
- Setting a different working directory.
- Adding resources or classpath entries from a run configuration.
- Supplying custom environment variables.

The goal is bringing required settings into build scripts, the wrapper, documentation, or controlled environment config so Terminal and CI execute the same workflow.

## 9. Detecting Undeclared Inputs

A common cause of non-repeatable builds is a task reading external files or tools that the build script does not declare.

For instance, a custom task reads `config/version.txt` without declaring it as an input. Gradle may not know output depends on that file. When the file changes or is missing on a new machine, output can be wrong or tasks may not run as expected.

Custom tasks should declare:

- Input files, directories, properties, and toolchains.
- Output files/directories created.
- Task dependencies if outputs rely on results from another task.
- Working directory and child-process environment when they affect results.

For Maven, plugin goals should also declare and receive necessary inputs via explicit configuration. Do not rely on files created manually in `target/` or in a home directory.

### Generated Source and Annotation Processors

If the project generates source code, determine:

- Which task/plugin generates the source.
- Which build directory receives the output.
- Whether the compiler depends on the generation task before compiling.
- Whether the generator tool and its version are pinned.
- Whether output contains timestamps, local machine paths, or unstable data.

Do not commit generated output if project convention expects the build tool to regenerate it. Conversely, if generated files are official committed inputs, ensure the process to update and check them is documented.

## 10. Operating System and Environment Differences

Builds on Windows and Linux/macOS can behave differently on the same commit. Common differences include:

- Path and classpath separators.
- Script execute permissions.
- Filename case sensitivity.
- CRLF/LF line endings.
- Default encoding.
- Shell and argument quoting.
- Native libraries and CPU architecture.
- Timezone, locale, and date/number formatting.
- Paths containing spaces or Unicode characters.

### Encoding

Save source code and text resources as UTF-8, and declare encoding in the build tool. Maven can use:

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

Gradle Java compilation can set:

    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
    }

If tests compare text output, specify encoding when reading/writing files rather than relying on the machine's default charset.

### Line Endings and Executable Bits

`.gitattributes` can normalize line endings, for example:

    *.java text eol=lf
    *.gradle text eol=lf
    *.xml text eol=lf
    *.sh text eol=lf
    *.bat text eol=crlf

Actual rules must suit the repository and file types. Shell scripts need LF and the executable bit on Unix-like systems. Windows batch files typically use CRLF. When wrapper or script files have wrong line endings, the build can fail immediately at startup.

### Case Sensitivity

Windows filesystems are typically case-insensitive by default; Linux is typically case-sensitive. An import or path like `Config/app.yml` may work on Windows and fail on Linux if the real filename is `config/app.yml`. Use exact casing in source and test on a case-sensitive system.

### Locale, Timezone, and Time

Tests depending on machine timezone or locale can yield different outcomes. If logic needs a specific timezone, pass `ZoneId` explicitly or configure tests. Avoid comparing date-time strings formatted under the default locale. For builds producing archives or timestamped files, system time can also alter checksums.

## 11. Cache and Clean Builds

Caching speeds up builds, but it can hide missing dependency or input declarations. When investigating repeatability, distinguish:

- **Clean build:** deletes project outputs and rebuilds them.
- **Clean dependency cache:** avoids reusing previously downloaded artifact/dependency caches.
- **Clean build cache:** avoids restoring task outputs from the build cache.
- **Clean checkout:** fresh source revision in a new working directory.

These are distinct scopes. `clean` does not necessarily clear the user's dependency cache. Conversely, using a fresh dependency cache does not remove stale outputs inside the project.

### Gradle

Run a clean build:

    ./gradlew clean build

Skip the build cache for the run:

    ./gradlew clean build --no-build-cache

Refresh dependency resolution:

    ./gradlew build --refresh-dependencies

These options do different things. `--no-build-cache` does not wipe the dependency cache. `--refresh-dependencies` tells Gradle to refresh resolution; it does not guarantee re-downloading every byte if artifacts/metadata are verified unchanged.

### Maven

Run the lifecycle from scratch:

    mvn clean verify

Maven `clean` removes project output, typically `target/`. It does not wipe the entire `~/.m2/repository`. You can use `-Dmaven.repo.local=<path>` to test with an isolated local repository.

### Do Not Equate Clean Builds with Reproducible Builds

A clean build on a personal machine can still rely on a custom JDK, environment variables, and personal dependency cache. To verify reproducibility, perform a clean checkout in another environment and control inputs outside the build directory as well.

## 12. Constructing Paths Independent of the Current Working Directory

Build scripts should resolve paths relative to the project directory rather than assuming the user always runs commands from a specific directory.

In Gradle, use `layout.projectDirectory`, `rootProject`, and `layout.buildDirectory` for internal files. In Maven, use `project.basedir` and `project.build.directory`.

Do not write tasks depending on paths like `C:/Users/Alice/project/config.yml`. Reference config files stored in the repository or receive external tool locations via documented environment variables.

If a task invokes an external program, set the working directory explicitly when needed. Gradle `Exec` task example:

    tasks.register('runGenerator', Exec) {
        workingDir = layout.projectDirectory.asFile
        commandLine 'java', '-jar', 'tools/generator.jar',
            'src/schema', layout.buildDirectory.dir('generated').get().asFile
    }

This example assumes `tools/generator.jar` exists in the repository and `java` is on `PATH`. In real projects, declare tools/dependencies and outputs explicitly, avoiding reliance on unversioned manually installed tools.

## 13. Verifying Dependencies and Artifacts After the Build

After building on a new machine, verify not only the exit code but also the created artifacts.

### Gradle

    ./gradlew clean test jar

Check outputs:

    find build/libs -maxdepth 1 -type f

On PowerShell:

    Get-ChildItem build/libs -File

Inspect JAR contents:

    jar tf build/libs/my-app-1.0.0.jar

### Maven

    mvn clean verify

Check outputs:

    find target -maxdepth 1 -type f

On PowerShell:

    Get-ChildItem target -File

Artifact names must match group, `artifactId`, version, and packaging per configuration. If output is missing, inspect lifecycle, profiles, and plugin execution.

### Dependency Tree

Gradle:

    ./gradlew dependencies --configuration runtimeClasspath

Maven:

    mvn dependency:tree

Compare dependency graphs between the original machine and the new machine if you suspect different versions were selected. Differences can stem from dynamic versions, profiles, repository metadata, lock state, or environment attributes.

## 14. Comparing Checksums Between Two Builds

To test whether artifacts are byte-for-byte identical, compute SHA-256 on both machines.

Linux/macOS:

    sha256sum build/libs/my-app-1.0.0.jar

Windows PowerShell:

    Get-FileHash build/libs/my-app-1.0.0.jar -Algorithm SHA256

If checksums match, the two files have identical byte contents. If checksums differ, do not immediately conclude the build is broken. Inspect whether the archive contains timestamps, entry order differences, build metadata, generated files, or time-dependent data.

### Reasons Checksums Differ

- Timestamps in ZIP/JAR entries.
- Manifest or resources containing build time.
- Generated source containing absolute machine paths.
- Changing build numbers or commit metadata.
- Dynamic dependencies resolving to different versions.
- Updated base images or tools/plugins.
- Different encoding or line endings.
- Different archive entry order or compression.
- Files not declared as task inputs.

To achieve reproducible archives, build tools/plugins must support normalizing timestamps and file ordering. Gradle archive tasks can be configured with:

    tasks.withType(AbstractArchiveTask).configureEach {
        isPreserveFileTimestamps = false
        isReproducibleFileOrder = true
    }

This eliminates some sources of archive instability. It does not by itself guarantee the entire build is reproducible if internal file contents still embed timestamps, machine paths, or other variable data.

### Comparing Equivalent Results

Two builds can only be meaningfully compared if they share:

- Source commit.
- Wrapper and plugin versions.
- JDK/toolchain.
- Dependency graph and repository metadata.
- Build properties/profiles.
- Input files and supplied configuration.
- Architecture/OS if the build has native output.

If these factors differ, differing checksums may be the valid outcome of differing inputs. Record conditions before comparing.

## 15. Building in CI as a Fresh Machine

CI runners are generally cleaner than developer machines, though they can still use caches, custom runner images, or pre-installed tools. A solid pipeline clearly expresses these steps:

1. Check out a specific commit.
2. Install or select the project's JDK/toolchain.
3. Launch via the wrapper.
4. Supply credentials/repository configuration securely.
5. Run build and tests.
6. Save reports and artifacts as needed, even when tests fail.
7. Record commit, version, and checksum.

Gradle workflow example on Linux:

    git rev-parse HEAD
    java -version
    ./gradlew --version
    ./gradlew --no-daemon clean test jar
    sha256sum build/libs/*.jar

For Maven:

    git rev-parse HEAD
    java -version
    ./mvnw --version
    ./mvnw --batch-mode clean verify
    sha256sum target/*.jar

`sha256sum` suits Linux runners; on Windows use `Get-FileHash` or an equivalent tool. Real pipelines must also upload artifacts and test reports per CI system configuration.

### CI Caches Must Have Appropriate Keys

Gradle/Maven caching can speed up pipelines. However, cache keys should reflect factors affecting dependencies/build output, such as wrapper version, lockfiles, build scripts, and JDK. Stale caches must not become a secret input allowing builds to pass only on one specific runner.

Run at least a periodic job or a cold-cache check to confirm the project can still download dependencies and build from scratch. You do not need to disable caching on every CI build, as that increases duration and repository load.

## 16. Building Container Images from a Clean Checkout

If the project builds container images, verify both the Java artifact and the image.

### Pre-Built Artifact Model

    ./gradlew clean test jar
    docker build -t example/my-app:commit-a1b2c3d .

The Dockerfile copies the built JAR. Under this model, the build context must include the artifact, and `.dockerignore` must not exclude files the Dockerfile needs.

### Multi-Stage Model

The Dockerfile can execute both the Java build and runtime image creation. When doing so:

- Copy full wrapper scripts and wrapper configuration.
- Grant the executable bit to the wrapper in the Linux stage.
- Copy required build files and source.
- Supply credentials for private dependencies using build secret mechanisms, never baking them into image layers.
- Use a runtime base image compatible with the JDK/compiler release.
- Copy the exact artifact and required runtime dependencies.

Build an image from a clean checkout:

    docker build --pull -t example/my-app:clean-checkout .

`--pull` requests checking/updating the base image for the given tag. For strict reproducibility, pin the base image by digest and manage update timing intentionally; base image tags can shift to new content over time.

### Build Context and `.dockerignore`

The build context is the set of files sent by the Docker client to the builder. `.dockerignore` can exclude `build/`, `target/`, `.git`, secret files, or caches. If the Dockerfile copies a host-built artifact, do not exclude that output. If the Dockerfile builds inside a multi-stage step, you can exclude stale outputs so the build stage generates them fresh from source.

A clean clone catches Dockerfiles relying on uncommitted files or outputs existing only on a personal machine.

## 17. Testing Builds on Another Operating System

If an application must support multiple operating systems, running two builds on the same machine is insufficient. Maintain a CI matrix by OS/architecture when budget allows.

| Environment | Verification Goal |
|---|---|
| Linux x86_64 | Standard build and common server runtime. |
| Windows x86_64 | Wrapper, paths, line endings, batch scripts. |
| macOS ARM64 | Toolchain and native dependencies on ARM architecture. |
| Linux ARM64 | Images and native libraries for ARM nodes. |

Not every project needs every environment. Choose the matrix based on where artifacts are built and deployed.

### Checking Native Dependencies

A Java library may call native libraries via JNI/JNA or depend on external binaries. In such cases, the Java artifact is the same while runtime behavior can vary by OS/CPU. Manage corresponding binaries, architectures, and ABIs; do not assume one JAR contains native code for all platforms.

### Checking Shells and Scripts

If the project includes `.sh` scripts, test them on the target shell/OS. If it includes `.bat` or PowerShell scripts, test separately on Windows. Do not treat a Bash script passing in Git Bash as proof it works in PowerShell or Command Prompt.

## 18. Recording Build Evidence

To allow others to verify results, store minimum metadata for each important build:

- Repository URL and commit SHA.
- Branch/tag and working tree state.
- JDK version and vendor if required.
- Gradle/Maven Wrapper version.
- OS version and architecture.
- Dependency lock state or dependency tree.
- Profiles/properties passed to the build (without secrets).
- Exact build command.
- Test status and report paths.
- Artifact filename, size, and SHA-256.
- Base image tag/digest if container images are built.

Never put passwords, tokens, or secret contents into build logs or metadata. Record only the secret name/reference and provider if traceability is needed.

### Build Metadata

You can generate a metadata file alongside the artifact or image labels linking the product to its source revision. Example fields:

    application.version=1.0.0
    source.revision=a1b2c3d
    build.tool=Gradle 8.x
    java.version=21

Actual values should be generated automatically by CI or build configuration, not typed manually. If metadata contains timestamps, the artifact may no longer be byte-identical across builds; consider keeping time metadata outside the content needing reproducibility.

## 19. Common Errors When Building from a Clean Checkout

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Wrapper fails to run on Linux | Missing executable bit or wrong line endings. | Check Git file mode, LF endings, and execute permissions. |
| Build uses different Gradle/Maven than old machine | Global command used instead of wrapper. | Use committed `gradlew` or `mvnw`. |
| Compiler or JDK not found | Wrong `JAVA_HOME`, toolchain, or JDK version. | Check `java -version`, wrapper JVM, and toolchain. |
| Dependencies fail to download | Private repository, credentials, proxy, or VPN unconfigured. | Check URLs, permissions, and secret config. |
| Old build succeeded, fresh checkout fails | Manually installed dependency or uncommitted local file. | Locate source of dependency/file, declare properly or document input. |
| Test results differ between machines | Differing timezone, locale, clock, random seed, or external data. | Pin test inputs and configure environment explicitly. |
| Build works only in IDE | IDE supplies config or classpath absent from wrapper build. | Put required config into build scripts and verify via Terminal. |
| JAR checksums differ | Differing timestamps, metadata, dependencies, or tools. | Compare commit, toolchain, dependency graph, and archive settings. |
| Container build missing JAR | `.dockerignore` excludes output or wrong Dockerfile copy path. | Check build context and `COPY` paths. |
| Linux reports resource not found, Windows works | Wrong casing or inappropriate path separator. | Normalize filenames and use path APIs. |
| Build fails on generated source | Generation task missing dependency or tool absent on new machine. | Declare task/inputs/outputs and tool versions. |
| Build hangs downloading dependencies | Proxy, DNS, repository rate limit, or network. | Check connectivity and mirror/proxy config. |

## 20. Verification Checklist on a New Machine

### Before Running

- [ ] Correct commit SHA checked out.
- [ ] Working tree clean.
- [ ] Read README/onboarding and environment requirements.
- [ ] Verified JDK and architecture.
- [ ] Using the right Gradle/Maven Wrapper.
- [ ] Local config and credentials provided via secure channel.
- [ ] Verified dependency repositories are reachable.
- [ ] Checked external tools and script execute permissions.

### During Execution

- [ ] Run standard build/test command from documentation.
- [ ] Record command and exit code.
- [ ] Save logs and test reports.
- [ ] Verify dependency graph if differences appear.
- [ ] Do not skip tests merely to make the build pass.

### After Execution

- [ ] Confirm artifacts created in expected locations.
- [ ] Inspect JAR/WAR or image contents.
- [ ] Compute checksums if comparison is needed.
- [ ] Record JDK, wrapper, OS, commit, and dependency state.
- [ ] Test running the artifact in its target runtime.
- [ ] Document any manual steps not yet automated.

This checklist helps avoid missing environmental inputs. It does not replace functional testing or quality review.

## 21. Hands-on Exercise

Practice with a Java project using Gradle or Maven:

1. Record the commit SHA and Git status on your development machine.
2. Clone the repository into a completely new directory or create a worktree at that commit.
3. Inspect the README, wrapper files, JDK version, and required environment variables.
4. Run `wrapper --version` to confirm the exact build tool version.
5. Create an isolated dependency cache or separate Maven local repository to test downloading dependencies from scratch.
6. Run `clean test` with Gradle or `clean verify` with Maven.
7. Confirm test reports and artifacts are created.
8. Print the dependency tree or confirm lock state if the project uses dependency locking.
9. Compute SHA-256 of the artifact and compare it with the build on the first machine once both environments are controlled equivalently.
10. If checksums differ, compare commit, JDK, wrapper, dependencies, timestamps, generated files, and metadata before drawing conclusions.
11. If the project produces an image, build the image from the clean checkout, inspect the base image, and run a test container.
12. Write down the environmental steps needed so a new team member can reproduce the workflow without asking the project creator.

After this exercise, you should be able to explain why a clean checkout matters, what part of the environment the wrapper controls, how JDK and dependencies are pinned, how caches differ from outputs, and how to compare artifacts via checksums. You should also be able to distinguish a successful build, a repeatable build, and a byte-level reproducible build.

## 22. Completion Criteria for a Cross-Machine Build Check

A verification is complete when:

1. The new machine checked out the exact source revision.
2. The build environment satisfies documented requirements.
3. The wrapper runs the exact tool version.
4. Dependencies resolve from declared repositories without relying on undocumented manual installs.
5. Build and mandatory tests complete successfully.
6. Expected artifacts are produced and verifiable.
7. Any checksum or runtime differences are explained by specific inputs.
8. Missing manual steps are documented to improve onboarding or build automation.

If the build fails, the result is still valuable: it exposes an unmanaged input or assumption. Record the commit, environment, command, and first error so the team can fix the root cause. The goal is for any team member with the repository, access permissions, and published environment to recreate the artifact through the exact same process.
