# Packaging and Running in a Real Terminal and CI Environment

A Spring Shell application is only truly ready for distribution when users can build the artifact, run it in their operating system's terminal, invoke commands from scripts, and drop the exact same artifact into a CI pipeline. Running inside an IDE does not prove these scenarios work: IDEs can provide a different working directory, environment, classpath, and console from an end user's machine.

This practice exercise packages a Spring Shell application as an executable JAR, organizes a distribution directory with launchers for Windows and Linux/macOS, verifies interactive behavior in a real terminal with TTY, and runs commands non-interactively in CI. The final part extends to OCI images built with Spring Boot Buildpacks.

One key point to remember for Spring Shell 4.x: interactive mode is enabled by default, even when the process receives command arguments. When running commands from scripts or CI, explicitly select non-interactive mode via `spring.shell.interactive.enabled=false`. Skipping this step can cause the process to open a prompt and wait indefinitely in a pipeline.

## Practice Objectives

After this lesson, you can:

- Configure the Spring Boot Maven Plugin or Gradle Plugin to build an executable JAR.
- Distinguish an executable JAR from a plain Java JAR.
- Run the exact same artifact with java -jar on development and deployment machines.
- Organize a distribution directory containing launchers, JAR, configuration, and documentation.
- Write Bash, CMD, and PowerShell launchers that forward arguments and exit codes.
- Test commands in a real terminal with TTY and JLine.
- Distinguish interactive mode from non-interactive mode in Spring Shell 4.x.
- Run a single command or a multi-command script in CI.
- Verify encoding, Unicode, paths, output, exit codes, and working directory behavior.
- Build an OCI image with Spring Boot Buildpacks when container distribution is needed.
- Build a post-packaging smoke test to catch missing dependencies or broken launchers.
- Create a release checklist across multiple operating systems.

## 1. Final Outcome

Suppose the application provides these commands:

~~~text
help
backend status
report export --format csv --output <file>
customer show --id <id>
~~~

After completing the exercise, users can:

**Run the interactive shell:**

~~~bash
./bin/support
~~~

**Run a single command in CI:**

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false ./bin/support backend status
~~~

**Run a script file containing multiple commands:**

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
java -jar lib/support-cli.jar @scripts/smoke.shell
~~~

**Run inside a container:**

~~~bash
docker run --rm -it example/support-cli:1.0
~~~

Sample distribution layout:

~~~text
support-cli/
  bin/
    support
    support.cmd
    support.ps1
  lib/
    support-cli.jar
  conf/
    application.yml
  scripts/
    smoke.shell
  README.txt
~~~

The JAR is the primary artifact. Launchers simply standardize how the JAR is located, set environment variables, and forward arguments. Environment-specific configuration stays outside the JAR so the same artifact can be deployed across multiple environments.

## 2. Preparing Versions and the Build Environment

Before packaging, identify:

- Java version used to compile and run.
- Spring Boot version.
- Spring Shell version.
- Build tool and wrapper version.
- Supported operating systems, CPU architectures, and runtimes.

All Spring Shell modules must come from the same version line. Do not mix spring-shell-core, spring-shell-jline, and spring-shell-test from different versions.

Check Java:

~~~bash
java -version
~~~

Check the Maven Wrapper:

~~~bash
./mvnw -version
~~~

On Windows:

~~~powershell
.\mvnw.cmd -version
~~~

If using the Gradle Wrapper:

~~~bash
./gradlew --version
~~~

Wrappers ensure developer machines and CI use the exact same build tool version. The target machine's Java runtime must still be compatible with the compiled bytecode and packaged dependencies.

Do not assume the JDK on the build machine matches the JRE/JDK on runtime machines. Document the minimum Java version in distribution notes and verify that version in the pipeline.

## 3. Creating an Executable JAR with Maven

The Spring Boot Maven Plugin builds an executable archive containing application classes, resources, and dependencies needed to run with java -jar.

If the project uses spring-boot-starter-parent, add the plugin to pom.xml:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

Spring Boot's parent POM already configures the repackage execution in the package lifecycle. Running package repackages the plain JAR into an executable JAR.

If the project does not use spring-boot-starter-parent, explicitly declare the repackage execution:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
            <executions>
                <execution>
                    <goals>
                        <goal>repackage</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

Keep the plugin version aligned with the Spring Boot version managed by the project. If using Spring Boot dependency management, avoid declaring a standalone plugin version from a different line.

Build:

~~~bash
./mvnw clean package
~~~

The artifact typically lands in:

~~~text
target/support-cli-1.0.0.jar
~~~

The exact filename depends on artifactId and version in pom.xml.

Run the artifact:

~~~bash
java -jar target/support-cli-1.0.0.jar
~~~

The Spring Boot plugin manages the Main-Class and Start-Class entries in the manifest. You do not need to manually assemble all dependencies onto the classpath when running a repackaged JAR.

### 3.1. Why Might a Plain JAR Fail to Run?

A JAR produced by the Maven Jar Plugin may contain only the project's own classes and resources. If dependencies are not packaged alongside it, the command:

~~~bash
java -jar target/support-cli-1.0.0.jar
~~~

can fail with missing-class errors or an inability to locate a suitable main class.

A Spring Boot executable JAR has a specific structure, typically containing:

~~~text
BOOT-INF/
  classes/
  lib/
META-INF/
  MANIFEST.MF
org/springframework/boot/loader/
~~~

BOOT-INF/classes holds application classes and resources; BOOT-INF/lib holds dependencies. The Spring Boot Loader reads this structure at startup.

You can inspect its contents:

~~~bash
jar tf target/support-cli-1.0.0.jar
~~~

Do not use an application's executable JAR as a regular dependency in another project. If you need shared code, create a dedicated library module or keep the plain JAR as the library artifact.

## 4. Creating an Executable JAR with Gradle

With Gradle, the Spring Boot plugin provides the bootJar task:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.0.7'
}
~~~

Replace the version in the example with the Spring Boot version managed by your project. If using dependency management plugins or a version catalog, follow your project's existing version-management conventions.

Build:

~~~bash
./gradlew clean bootJar
~~~

Or run build if assemble/build already depends on bootJar:

~~~bash
./gradlew clean build
~~~

Artifacts are placed in:

~~~text
build/libs/
~~~

Run:

~~~bash
java -jar build/libs/support-cli-1.0.0.jar
~~~

Gradle can produce both a plain JAR and an executable JAR. Check classifiers and filenames before copying the artifact into the distribution folder; never accidentally ship the plain JAR instead of bootJar.

## 5. Smoke Testing the Artifact Right After Building

Do not stop at a successful build. Execute the packaged artifact to verify its manifest, runtime dependencies, and Spring context.

Example using an environment variable to select non-interactive mode:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
java -jar target/support-cli-1.0.0.jar help
~~~

With PowerShell:

~~~powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = 'false'
java -jar .\target\support-cli-1.0.0.jar help
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
~~~

A minimal smoke test should confirm:

- The process finishes within a bounded time.
- The help command runs cleanly.
- The success exit code is 0.
- No missing class or dependency errors occur.
- Output lists expected commands.
- No terminal input is awaited.

Do not treat a command that merely boots the Spring context as proof that all commands work. A smoke test should invoke at least one real command or the help command.

## 6. Interactive Mode and Non-Interactive Mode in Spring Shell 4.x

Spring Shell 4.x requires the application to select an execution mode at startup.

| Mode | Runner | Usage |
|---|---|---|
| Interactive | JLineShellRunner or SystemShellRunner | User opens a shell and enters multiple commands |
| Non-interactive | NonInteractiveShellRunner | Process receives a command or script and exits |

Interactive mode is enabled by default. Passing command arguments does not automatically switch the application to non-interactive mode.

To run a command from arguments:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
java -jar support-cli.jar backend status
~~~

The environment variable name maps from the property spring.shell.interactive.enabled via relaxed binding:

~~~text
SPRING_SHELL_INTERACTIVE_ENABLED=false
~~~

It can also be placed in application.yml:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

However, do not disable interactive mode by default inside an artifact meant for users opening a terminal. Choose configuration based on deployment purpose or provide a separate launcher for batch runs.

### 6.1. JLineShellRunner and SystemShellRunner

When using the Spring Shell starter, interactive mode uses JLineShellRunner. If JLine is absent from the classpath, Spring Shell falls back to SystemShellRunner built on Java Console.

JLine provides a richer terminal experience, such as:

- Command history.
- Line navigation via arrow keys.
- Tab completion.
- Terminal and prompt handling.
- Password interaction via the corresponding input reader.

SystemShellRunner uses the JDK's java.io.Console and fits basic interactive shells.

Do not create a new reader directly from System.in inside a command while the shell manages input. Having two components read the same stream can drop lines or break prompts.

### 6.2. Choosing Modes by Deployment Scenario

| Scenario | Execution Mode |
|---|---|
| User opens shell on a local workstation | Default interactive |
| User invokes one command from a script | Non-interactive |
| CI builds and smoke tests | Non-interactive |
| Scheduler generating reports | Non-interactive |
| Container opening a terminal for operators | Interactive with TTY attached |
| Container running one command and exiting | Non-interactive |

If a command calls readInput() or readPassword(), it requires an interactive session with suitable input. Never design a batch job to wait on a prompt inside a CI runner.

## 7. Running Multiple Commands from a Script File

NonInteractiveShellRunner supports either a single command or a script file. Pass the script path prefixed with @.

Example scripts/smoke.shell file:

~~~text
help
backend status
customer show --id 1001
~~~

Run:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
java -jar support-cli.jar @/absolute/path/scripts/smoke.shell
~~~

Use absolute paths in CI to avoid depending on the working directory. Scripts should contain commands that run without prompts.

Spring Shell also provides the built-in script command to read files inside an interactive shell:

~~~text
script --file /absolute/path/scripts/setup.shell
~~~

Script files contain one command per line; comments starting with // can be included.

Distinguish the two approaches:

| Approach | Purpose |
|---|---|
| @file with NonInteractiveShellRunner | Executes a command file and exits the process |
| script --file in interactive shell | Instructs the active shell session to execute a command file |

Do not confuse Spring Shell script files with Bash, PowerShell, or CMD scripts. A .shell file holds Spring Shell commands, whereas .sh/.ps1/.cmd files are OS scripts used to launch the application.

## 8. Organizing the Distribution Directory

Do not distribute a bare JAR if users need launchers, sample configuration files, or operational scripts. A cleanly structured ZIP archive makes installation and upgrades much easier.

Example:

~~~text
support-cli-1.0.0/
  bin/
    support
    support.cmd
    support.ps1
  lib/
    support-cli.jar
  conf/
    application.yml
  scripts/
    smoke.shell
  README.txt
  LICENSE.txt
~~~

Roles:

- bin: OS-specific launchers.
- lib: executable JAR.
- conf: external configuration adjustable per environment.
- scripts: sample Spring Shell scripts or operational tasks.
- README: Java requirements, launch commands, configuration, and examples.
- LICENSE: distribution license if required by the project.

Launchers should locate the JAR relative to the launcher's own directory. Never assume users always run commands from the installation root.

Never place passwords, tokens, or private keys into packaged config files. Supply secrets through a secret manager or deployment-environment protection mechanisms.

## 9. Writing the Bash Launcher for Linux and macOS

Create bin/support:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
APP_HOME=$(CDPATH= cd "$SCRIPT_DIR/.." && pwd)

exec java -jar "$APP_HOME/lib/support-cli.jar" "$@"
~~~

Purpose:

- Resolve the directory containing the script.
- Resolve the root directory of the distribution package.
- Build an absolute path to the JAR.
- Forward all arguments with "$@" to preserve argument boundaries.
- Use exec so the Java process replaces the shell process, forwarding exit codes and signals naturally.

Grant execute permission:

~~~bash
chmod +x bin/support
~~~

If the launcher is tracked in Git, verify its executable bit:

~~~bash
git ls-files --stage bin/support
~~~

Expected mode is 100755. If checked out as 100644, users may not be able to execute it directly even with a valid shebang.

Run interactively:

~~~bash
./bin/support
~~~

Run a command in CI:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
./bin/support backend status
~~~

Export a report:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
./bin/support report export --format csv --output "$PWD/out/report.csv"
~~~

The launcher does not change the working directory. Therefore, relative paths passed to commands still resolve relative to the directory where the user invoked the script. This is normally the expected CLI behavior. If a product requires relative paths to always resolve from APP_HOME, document that clearly and test it before changing the working directory.

## 10. Writing the CMD Launcher for Windows

Create bin/support.cmd:

~~~bat
@echo off
setlocal

set "APP_HOME=%~dp0.."
set "SPRING_SHELL_INTERACTIVE_ENABLED=false"

java -jar "%APP_HOME%\lib\support-cli.jar" %*
exit /b %ERRORLEVEL%
~~~

%~dp0 is the directory containing the batch file. Quoting the JAR path protects paths containing spaces.

%* forwards all arguments passed to the launcher by the user. exit /b returns the Java process exit code to the caller.

Example:

~~~bat
bin\support.cmd backend status
~~~

Because this launcher sets SPRING_SHELL_INTERACTIVE_ENABLED=false, it is meant for batch commands and scripts. If an interactive shell is needed, provide a separate interactive launcher without that variable or invoke the JAR directly.

In CMD scripts calling the launcher, check ERRORLEVEL immediately after the process finishes:

~~~bat
call bin\support.cmd backend status
if errorlevel 1 exit /b %ERRORLEVEL%
~~~

Do not run any command that could overwrite ERRORLEVEL before checking it.

## 11. Writing the PowerShell Launcher

Create bin/support.ps1:

~~~powershell
$appHome = Split-Path -Parent $PSScriptRoot
$jarPath = Join-Path $appHome 'lib\support-cli.jar'

$env:SPRING_SHELL_INTERACTIVE_ENABLED = 'false'

& java -jar $jarPath @args
$exitCode = $LASTEXITCODE
exit $exitCode
~~~

PowerShell splatting with @args passes each argument individually to the Java process. Never concatenate arguments into one command-line string because quoting can break when values contain spaces or Unicode.

Run:

~~~powershell
.\bin\support.ps1 backend status
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
~~~

If your organization requires script signing or enforces a specific Execution Policy, follow that policy. Never ask users to disable script protections just so the launcher works.

## 12. Testing in a Real Terminal with TTY

A real terminal provides a TTY, console, or pseudo-terminal. When running in an IDE, CI, or through a pipe, the application can receive input/output differently.

Open the OS terminal and run:

~~~bash
java -jar support-cli.jar
~~~

Or run the launcher:

~~~bash
./bin/support
~~~

Verify:

1. The shell displays the prompt correctly.
2. Commands can be typed and return results.
3. Arrow keys work when JLine is active.
4. History behaves as configured.
5. Tab completion suggests commands or values.
6. Vietnamese diacritics and Unicode display properly.
7. Long lines and narrow terminals do not render unreadable output.
8. Ctrl+C stops operations according to defined behavior.
9. EOF or Ctrl+D exits cleanly as expected.
10. The terminal returns to a normal state after the shell exits.

If using password prompts, verify passwords are not echoed on screen in terminals supporting masking. Never draw conclusions about password behavior from piped CI tests.

### 12.1. JLine and System Console

With the Spring Shell starter, the JLine runner is used when JLine is on the classpath. Without JLine, SystemShellRunner uses Java Console.

When running in a terminal:

- JLine provides line editing, history, and completion.
- Java Console provides line reading and password reading via the JDK API.
- Specific capabilities also depend on the terminal emulator and operating system.

If a command works under JLine but fails in an IDE or background service, check whether the application received a TTY/Console. Never treat a stdin pipe as an interactive terminal.

### 12.2. Testing Unicode and Terminal Width

Try accented names and data:

~~~text
customer show --name "Nguyễn Thị Ánh"
~~~

Check:

- UTF-8 is used for configuration files and output files.
- Vietnamese diacritics are not replaced by garbled characters.
- Tables do not break columns on narrow terminals.
- CJK characters or emojis do not cause unexpected layout shifts.
- ANSI colors do not pollute redirected output files.

For output files, specify encoding independently of terminal encoding. Do not assume console encoding and file encoding are always identical.

## 13. Running Non-Interactively in CI

CI normally lacks an interactive terminal. Spring Shell 4.x still enables interactive mode by default even when commands are passed via process arguments. Therefore, pipelines must set:

~~~text
SPRING_SHELL_INTERACTIVE_ENABLED=false
~~~

Linux example:

~~~bash
export SPRING_SHELL_INTERACTIVE_ENABLED=false
java -jar target/support-cli.jar help
~~~

Or set the variable inline for a single command:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
java -jar target/support-cli.jar backend status
~~~

In PowerShell:

~~~powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = 'false'
java -jar .\target\support-cli.jar backend status
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
~~~

Do not invoke commands requiring readInput() or readPassword() in CI unless an automation-safe input mechanism is designed. CI tasks should receive all options/arguments and secrets from protected sources.

### 13.1. Build and Smoke Test Pipeline

A basic pipeline:

~~~yaml
steps:
  - name: Checkout
    run: checkout source

  - name: Set up Java
    run: install supported JDK

  - name: Build and test
    run: ./mvnw -B clean verify

  - name: Smoke test packaged CLI
    run: SPRING_SHELL_INTERACTIVE_ENABLED=false java -jar target/support-cli.jar help

  - name: Upload distribution
    run: publish target/support-cli-1.0.0.zip
~~~

This is an illustrative structure, not syntax for any specific CI vendor. Replace checkout, Java setup, and upload steps with your CI system's native actions or tasks.

Builds and smoke tests must run on the packaged artifact. Tests run solely from Maven or Gradle's classpath can miss issues that arise when the JAR is built and executed standalone.

### 13.2. Testing a Multi-Command Script

File scripts/ci-smoke.shell:

~~~text
help
backend status
~~~

Run:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
java -jar target/support-cli.jar @scripts/ci-smoke.shell
~~~

Use a script file to test a sequence of multiple commands. If one command fails, verify how your Spring Shell version propagates the error result and terminates the script; never infer success solely from the final process exiting with 0.

For critical CI steps, invoke each command as a separate process so the pipeline clearly knows which step failed and captures its diagnostics.

## 14. Testing Launchers Like an End User

Do not only invoke the JAR directly. Invoke the exact launchers shipped in the ZIP:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
./dist/support-cli/bin/support backend status
~~~

On Windows:

~~~powershell
.\dist\support-cli\bin\support.cmd backend status
~~~

Verify these contracts:

| Item | How to Verify |
|---|---|
| Locate JAR | Run launcher from a different working directory |
| Arguments | Pass options and values containing spaces |
| Working directory | Use relative output file paths |
| Environment | Set profiles and config variables |
| Exit code | Run both succeeding and failing commands |
| Encoding | Pass Unicode paths and inspect output files |
| Permissions | Execute POSIX launcher after extracting archive |
| External config | Place config file in its documented location |

A key test is extracting the ZIP into a directory path containing spaces and running the launcher from a different working directory. This catches relative-path and quoting bugs that in-tree source tests often miss.

## 15. Building an OCI Image with Spring Boot Buildpacks

If your deployment platform uses containers, you can build an OCI image from the application using Spring Boot Buildpacks. This avoids writing a custom Dockerfile for standard Java packaging.

With Maven:

~~~bash
./mvnw spring-boot:build-image \
  -Dspring-boot.build-image.imageName=example/support-cli:1.0.0
~~~

Building the image requires a Docker daemon or compatible container runtime for the buildpack to run.

Run a command non-interactively:

~~~bash
docker run --rm \
  -e SPRING_SHELL_INTERACTIVE_ENABLED=false \
  example/support-cli:1.0.0 \
  help
~~~

Open an interactive shell:

~~~bash
docker run --rm -it example/support-cli:1.0.0
~~~

The two container flags have distinct meanings:

- -i keeps stdin open.
- -t allocates a pseudo-terminal.

When a user needs to enter commands interactively, pass both via -it. In CI, typically omit TTY allocation and set non-interactive mode.

Buildpacks construct the image according to the builder and run image configuration. By default, Spring Boot Buildpacks configure the process to run as a non-root user for security. If the CLI writes files, ensure volume mounts and target directories are writable by the container user.

### 15.1. Passing Configuration into the Container

Never bake secrets into the image. Pass configuration via environment variables or mount config/secret files at runtime.

Example:

~~~bash
docker run --rm \
  -e SPRING_SHELL_INTERACTIVE_ENABLED=false \
  -e SPRING_PROFILES_ACTIVE=production \
  -e SUPPORT_BACKEND_BASEURL=https://api.example.internal \
  example/support-cli:1.0.0 \
  backend status
~~~

If the application exports files, mount a writable directory and pass a path inside the container. Check directory ownership before running.

### 15.2. When to Use an Executable JAR vs. an OCI Image?

| Criterion | Executable JAR | OCI Image |
|---|---|---|
| Requirement | Java runtime | Container runtime |
| Distribution | ZIP or package manager | Registry |
| Configuration | Environment/external files | Environment/volume/secret mounts |
| Updates | Replace JAR or ZIP | Build and push a new image |
| Runtime isolation | Depends on host machine | Runtime bundled inside image |
| Terminal interaction | Runs directly in host terminal | Requires allocating TTY to container |

For small internal CLI tools, an executable JAR with launchers may be simpler. For container-standardized platforms, an OCI image unifies the runtime and deployment model.

## 16. Managing Configuration and Secrets on Distribution

The application.yml inside the JAR should hold only non-sensitive default settings. Deployment configuration is supplied externally.

Place application-prod.yml in an external config directory, such as /etc/support-cli/. The spring.config.additional-location property is processed before Spring Boot loads Config Data, so pass it via an environment variable or JVM system property rather than inside application.yml:

~~~bash
SPRING_CONFIG_ADDITIONALLOCATION=optional:file:/etc/support-cli/ \
SPRING_PROFILES_ACTIVE=prod \
SPRING_SHELL_INTERACTIVE_ENABLED=false \
./bin/support backend status
~~~

If that file is mandatory in production, drop the optional: prefix so the application fails fast when the file is missing. You can configure the corresponding absolute path in launchers or deployment manifests; never assume relative paths always resolve from the directory containing the JAR.

For secrets:

- Use a secret manager or the platform's secret store.
- When using environment variables, ensure CI does not print their values to logs.
- When using secret files, restrict read permissions and never bundle them into public ZIPs.
- Never pass tokens on the command line because process lists or logs may record them.
- Never write secrets into diagnostic output.

Do not mark mandatory production config files as optional. If a file supplies endpoints or settings required for commands to work properly, let the application fail fast on missing configuration rather than running with inappropriate defaults.

## 17. Verifying Artifacts and Integrity

After building the ZIP or image:

- Verify the right JAR was copied.
- Verify launcher files are present.
- Verify POSIX launcher permissions.
- Verify sample configuration contains no secrets.
- Verify README lists accurate run commands.
- Verify the artifact runs after extracting to a brand-new directory.
- Generate checksums so recipients can verify downloads.

Linux/macOS:

~~~bash
sha256sum support-cli-1.0.0.zip
~~~

Windows PowerShell:

~~~powershell
Get-FileHash .\support-cli-1.0.0.zip -Algorithm SHA256
~~~

Publish the checksum in release notes or release metadata. Recipients can recompute the hash after downloading to confirm the file was not altered in transit.

## 18. Terminal and CI Verification Matrix

A multi-OS product needs launcher and runtime verification on every supported platform:

| Item | Windows | Linux | macOS |
|---|---|---|---|
| Launcher | CMD/PowerShell | Bash/POSIX shell | Bash/zsh |
| Executable JAR | java -jar | java -jar | java -jar |
| Interactive terminal | Windows Terminal/PowerShell | Terminal emulator | Terminal/iTerm |
| Batch mode | Non-interactive | Non-interactive | Non-interactive |
| Exit code | ERRORLEVEL/LASTEXITCODE | $? | $? |
| Unicode paths | Accented characters and spaces | Accented characters and spaces | Accented characters and spaces |
| Line endings | CRLF for batch | LF | LF |
| Permissions | Execution policy/file associations | Git mode/chmod | Git mode/chmod |
| CI | Windows runner | Linux runner | macOS runner |

Maintain two test groups:

1. **Terminal smoke tests:** run manually or in a TTY-enabled environment to check prompts, history, completion, Unicode, Ctrl+C, and password input.
2. **CI contract tests:** run non-interactively to verify commands, exit codes, stdout/stderr, file output, and configuration.

Never simulate a terminal with a pipe and conclude JLine behaves identically to a real terminal. Never rely solely on a Linux runner to verify Windows or macOS launchers.

## 19. Common Errors When Packaging and Running

### JAR runs in IDE, yet java -jar reports missing classes

Check whether the artifact was produced by Spring Boot repackage or Gradle bootJar. You may be running the plain JAR instead of the executable JAR.

### CI hangs at a prompt

Spring Shell 4.x defaults to interactive mode even when command arguments are passed. Set SPRING_SHELL_INTERACTIVE_ENABLED=false in the CI process environment.

### Command arguments are not executed

Check which runner is active and the interactive property. With NonInteractiveShellRunner, command arguments execute and the process exits.

### Script file does not run

Check file path, read permissions, and invocation syntax. NonInteractiveShellRunner takes script files via the @ prefix; the built-in script command uses --file inside an interactive shell.

### Launcher cannot find the JAR

Do not construct paths from the current working directory. Compute the path from the launcher's own directory and quote the entire path.

### POSIX launcher reports permission denied

Check the executable bit in Git and after extraction. Files must be stored with mode 100755 when invoked directly.

### Windows does not forward arguments properly

Check how the launcher uses %* or PowerShell @args. Never concatenate all arguments into a single string with ad-hoc quotes.

### Exit code is always 0

Check whether the launcher returns Java's exit code. Bash should use exec; CMD uses exit /b with ERRORLEVEL; PowerShell must capture LASTEXITCODE before running any other command.

### Unicode renders corrupted

Check terminal encoding, output file encoding, and locale. Writing UTF-8 files does not guarantee the console itself uses UTF-8.

### JLine does not work in CI

CI normally has no TTY. Use non-interactive mode for CI; test JLine features in a real terminal.

### Container cannot write files

Buildpack images run as a non-root user by default. Check write permissions on mounted volumes and target directories.

### External configuration file is not loaded

Check working directory, additional-location, active profiles, and file paths. Do not assume the working directory is the JAR directory.

## 20. Sample Release Workflow

A release workflow can follow this sequence:

~~~mermaid
flowchart TD
    A["Checkout source"] --> B["Build with wrapper"]
    B --> C["Unit and Spring Shell tests"]
    C --> D["Package executable JAR"]
    D --> E["Smoke test with java -jar"]
    E --> F["Build ZIP with launchers and sample config"]
    F --> G["Test launchers after extraction"]
    G --> H["Verify in a real terminal"]
    H --> I["Run non-interactive CI on supported OSes"]
    I --> J["Generate checksums and release notes"]
    J --> K["Publish artifact"]
~~~

If distributing an OCI image, add steps to build the image, run a container smoke test, and push the image to a registry. Never skip post-packaging artifact tests just because unit tests passed.

## 21. Completion Checklist

- [ ] Minimum Java runtime version is clearly documented.
- [ ] Spring Boot and Spring Shell use compatible versions.
- [ ] Maven repackage or Gradle bootJar produces the executable JAR.
- [ ] Artifact runs via java -jar.
- [ ] Help command smoke test succeeds.
- [ ] Interactive mode runs in a real terminal.
- [ ] JLine works when the application uses the JLine runner.
- [ ] Non-interactive mode is explicitly enabled in CI.
- [ ] Batch commands do not depend on interactive prompts.
- [ ] Multi-command scripts execute via the chosen mechanism.
- [ ] POSIX launcher forwards arguments and exit codes.
- [ ] CMD/PowerShell launchers forward arguments and exit codes.
- [ ] Launchers locate the JAR relative to their own location.
- [ ] Paths with spaces and Unicode are tested.
- [ ] Working directory and output file behavior are well-defined.
- [ ] Environment-specific configuration stays outside the JAR.
- [ ] Secrets are absent from artifacts and logs.
- [ ] ZIP runs cleanly after extracting into a new directory.
- [ ] Executable permissions are preserved after packaging.
- [ ] CI runs on all officially supported operating systems.
- [ ] Checksums and installation/release instructions are provided.

## 22. Self-Check

**Question 1.** Which Maven plugin builds an executable JAR for a Spring Boot application?

**Suggested answer:** spring-boot-maven-plugin with the repackage goal. When using Spring Boot Starter Parent, this execution is preconfigured in the package lifecycle.

**Question 2.** Which Gradle task creates the executable JAR?

**Suggested answer:** bootJar.

**Question 3.** Why does java -jar require an executable JAR?

**Suggested answer:** An executable JAR includes the loader structure, main class metadata, and runtime dependencies needed to bootstrap itself.

**Question 4.** Does Spring Shell 4.x automatically switch to non-interactive mode when given command arguments?

**Suggested answer:** No. Interactive mode is enabled by default. Set spring.shell.interactive.enabled=false to use NonInteractiveShellRunner.

**Question 5.** Which environment variable disables interactive mode?

**Suggested answer:** SPRING_SHELL_INTERACTIVE_ENABLED=false.

**Question 6.** How does NonInteractiveShellRunner accept a script file?

**Suggested answer:** Pass the file path prefixed with @, for example @/absolute/path/commands.shell.

**Question 7.** Why is testing in a real terminal necessary?

**Suggested answer:** TTY, JLine, history, completion, password prompts, Unicode, and terminal width behave differently from IDEs or pipes.

**Question 8.** Why must launchers return Java's exit code?

**Suggested answer:** Schedulers and CI rely on exit codes to tell whether a command succeeded or failed. A wrapper that masks exit codes causes pipelines to misjudge outcomes.

**Question 9.** When should you use an OCI image instead of a ZIP containing an executable JAR?

**Suggested answer:** When the deployment platform standardizes on containers and needs a consistent bundled runtime, image management via a registry, and configuration via environment variables or volumes.

## Conclusion

Packaging a CLI goes beyond creating a single JAR file. A complete distribution needs an executable archive, OS-appropriate launchers, external configuration, usage instructions, and verification after extraction. Spring Boot Maven Plugin or Gradle bootJar builds the executable JAR; launchers let users invoke the same artifact from any working directory while forwarding arguments and exit codes.

With Spring Shell 4.x, keep interactive and non-interactive modes clearly separated. Real terminals need a TTY to test prompts, JLine, history, completion, and Unicode. CI needs spring.shell.interactive.enabled=false to run commands or scripts and exit cleanly. Finally, test the artifact and launchers across supported operating systems and verify output files, executable permissions, configuration, and checksums before releasing.

## References

- [Spring Shell 4.0.3 — Execution and Interaction Modes](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell 4.0.3 — NonInteractiveShellRunner API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [Spring Shell 4.0.3 — Script Command](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Spring Boot 4.0 — Packaging Executable Archives with Maven](https://docs.spring.io/spring-boot/4.0/maven-plugin/packaging.html)
- [Spring Boot 4.0 — Packaging Executable Archives with Gradle](https://docs.spring.io/spring-boot/gradle-plugin/packaging.html)
- [Spring Boot — Packaging OCI Images](https://docs.spring.io/spring-boot/maven-plugin/build-image.html)
- [Spring Boot — Efficient Container Images](https://docs.spring.io/spring-boot/reference/packaging/container-images/efficient-images.html)
- [Java SE — Process and Runtime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Process.html)
