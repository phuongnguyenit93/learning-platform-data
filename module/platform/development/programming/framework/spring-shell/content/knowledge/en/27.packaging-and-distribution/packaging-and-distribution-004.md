# Wrapper Scripts for Windows, Linux, and macOS

A Spring Shell application is typically packaged as a Spring Boot executable JAR. Users can run it directly with **java -jar**, but they have to remember the JAR path, Java location, JVM options, and environment configuration. A wrapper script bundles those details into a stable command such as **spring-shell**, while forwarding the user's arguments as-is to the application.

To distribute for Windows, Linux, and macOS, you can ship the same JAR with two wrappers:

- A POSIX shell script shared between Linux and macOS.
- A **.cmd** batch script used in Windows Command Prompt and callable from PowerShell.

The wrapper only launches the Java process. Spring Shell still determines which command runs, how arguments are parsed, whether interactive or non-interactive mode is used, and the final exit code. Therefore, the wrapper must preserve argument order, handle paths containing spaces, and return Java's exit code.

## 1. Distribution Package Structure

A simple installation package can be organized as follows:

```text
spring-shell-cli/
├── bin/
│   ├── spring-shell
│   └── spring-shell.cmd
├── lib/
│   └── spring-shell-cli.jar
├── conf/
│   └── application.yml
├── README.md
└── LICENSES/
```

| Component | Role |
| --- | --- |
| **bin/spring-shell** | Wrapper for Linux and macOS |
| **bin/spring-shell.cmd** | Wrapper for Windows |
| **lib/spring-shell-cli.jar** | Executable JAR containing the application and dependencies |
| **conf/application.yml** | Configuration modifiable upon installation |
| **README.md** | Guide for installing Java, configuring, and using commands |
| **LICENSES/** | Licenses for the application and dependencies to be distributed |

Both wrappers reference the same JAR name so the scripts do not need to change on every release. During the build, copy the executable JAR to the target location and rename it to **spring-shell-cli.jar**, or adjust the JAR constant in both wrappers.

Do not hardcode build directory paths such as **target/** or **build/libs/** in the release wrapper. Those directories belong to the development workspace and may not exist on the user's machine.

## 2. Packaging the Executable JAR

The wrapper needs a JAR with the appropriate manifest and Spring Boot loader to run via **java -jar**. The Spring Boot Maven Plugin can package the application and its dependencies into an executable archive. With Gradle, the **bootJar** task produces the executable JAR.

### Maven

If the project uses **spring-boot-starter-parent**, the **repackage** execution is usually preconfigured. Just declare the plugin:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

If not using the Spring Boot parent or equivalent plugin management, declare the **repackage** goal:

```xml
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
```

Build:

```bash
mvn clean package
```

After building, check the executable JAR in **target/**. The actual file name depends on **artifactId**, **version**, and build configuration.

### Gradle

The Spring Boot Gradle Plugin provides the **bootJar** task:

```groovy
tasks.named('bootJar') {
    archiveFileName = 'spring-shell-cli.jar'
}
```

Build:

```bash
./gradlew clean bootJar
```

**build** or **assemble** also triggers **bootJar** under the plugin's default configuration. After building, retrieve the JAR from **build/libs/**.

### Creating the Distribution Directory

Example with Maven on Linux/macOS:

```bash
mkdir -p dist/spring-shell-cli/bin
mkdir -p dist/spring-shell-cli/lib
mkdir -p dist/spring-shell-cli/conf
cp target/my-app-1.0.0.jar dist/spring-shell-cli/lib/spring-shell-cli.jar
cp packaging/spring-shell dist/spring-shell-cli/bin/
cp packaging/spring-shell.cmd dist/spring-shell-cli/bin/
```

The **packaging/** path and JAR name are examples; replace them according to your project structure. Before archiving, verify that the package contains the JAR, both wrappers, sample configuration, README, and required licenses.

## 3. Wrapper for Linux and macOS

Linux and macOS both provide POSIX-compatible shells. A single script using **#!/usr/bin/env sh** can run on both operating systems if it uses only portable commands and syntax.

Contents of **bin/spring-shell**:

```sh
#!/usr/bin/env sh
set -e

# The bin directory contains the script; APP_HOME is the root directory of the distribution package.
SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)
APP_HOME=$(CDPATH= cd "$SCRIPT_DIR/.." && pwd)
JAR="$APP_HOME/lib/spring-shell-cli.jar"

if [ ! -f "$JAR" ]; then
    echo "Application not found: $JAR" >&2
    exit 2
fi

# Prefer JAVA_HOME; otherwise, search for java in PATH.
if [ -n "$JAVA_HOME" ]; then
    JAVA="$JAVA_HOME/bin/java"
else
    JAVA=$(command -v java 2>/dev/null || true)
fi

if [ -z "$JAVA" ] || [ ! -x "$JAVA" ]; then
    echo "Java not found. Please install a compatible JDK/JRE or set JAVA_HOME." >&2
    exit 127
fi

# exec replaces the shell process with the JVM and preserves arguments.
exec "$JAVA" -jar "$JAR" "$@"
```

**"$@"** forwards each argument as a separate argument, preserving spaces inside values that the user wrapped in quotes. Do not replace it with **$*** or unquoted **$@**, as the shell may re-split arguments and corrupt data.

**exec** replaces the wrapper process with the Java process. As a result, Ctrl+C and termination signals are delivered more directly to the JVM, and Java's exit code becomes the wrapper's exit code.

### Granting Execute Permission

After extracting the package on Linux or macOS, grant execute permission:

```bash
chmod +x bin/spring-shell
```

Run the application:

```bash
./bin/spring-shell help
./bin/spring-shell project list --status FAILED
```

If the installation directory contains spaces, wrap the entire script path in quotes:

```bash
"/opt/Development Tools/spring-shell-cli/bin/spring-shell" help
```

The wrapper locates the JAR relative to the script's own location, not the user's current directory. The script intentionally does not **cd** into the installation directory; thus, relative paths in command arguments are still resolved from the directory where the user invoked the wrapper. This is usually the right behavior for a CLI that operates on files.

## 4. Wrapper for Windows Using CMD

Windows can run the application using **java.exe** from Command Prompt or PowerShell. A **.cmd** file is a straightforward choice because it does not require users to change PowerShell's execution policy.

Contents of **bin/spring-shell.cmd**:

```bat
@echo off
setlocal

for %%I in ("%~dp0..") do set "APP_HOME=%%~fI"
set "JAR=%APP_HOME%\lib\spring-shell-cli.jar"

if not exist "%JAR%" (
    echo Application not found: "%JAR%" 1>&2
    endlocal
    exit /b 2
)

if defined JAVA_HOME goto use_java_home

where java.exe >nul 2>&1
if errorlevel 1 goto no_java
set "JAVA_EXE=java.exe"
goto launch

:use_java_home
set "JAVA_EXE=%JAVA_HOME%\bin\java.exe"
if not exist "%JAVA_EXE%" goto no_java

:launch
"%JAVA_EXE%" -jar "%JAR%" %*
set "APP_EXIT=%ERRORLEVEL%"
endlocal & exit /b %APP_EXIT%

:no_java
echo Java not found. Please install a compatible JDK/JRE or check JAVA_HOME. 1>&2
endlocal & exit /b 9009
```

Key points:

- **%~dp0** is the directory containing the **.cmd** file; **for %%I** normalizes the package root directory path.
- The JAR and Java paths are quoted to support directories such as **C:\Program Files\...**.
- **%*** forwards all arguments passed to the wrapper by the user.
- **%ERRORLEVEL%** captures Java's exit code before **endlocal** ends the local variable scope.
- **exit /b** returns the exit code to the calling shell.

If **JAVA_HOME** is set but points to a directory without **bin\java.exe**, the wrapper reports an error instead of silently running another Java from **PATH**. This prevents launching the wrong runtime accidentally.

### Running from Command Prompt

```bat
bin\spring-shell.cmd help
bin\spring-shell.cmd project list --status FAILED
```

### Running from PowerShell

PowerShell can invoke a **.cmd** file directly using the call operator:

```powershell
& ".\bin\spring-shell.cmd" project list --status FAILED
$LASTEXITCODE
```

**$LASTEXITCODE** holds the exit code of the native program that just ran. For arguments containing spaces, wrap the value in double quotes:

```powershell
& ".\bin\spring-shell.cmd" user create --display-name "Ada Lovelace"
```

When passing arguments through CMD, quote values containing spaces or shell special characters such as **&**, **|**, **(**, and **)**.

## 5. Distinguishing JVM Options and Spring Shell Arguments

The Java launcher follows this syntactic order:

```text
java [JVM options] -jar application.jar [application arguments]
```

Argument placement determines how the program receives them:

| Position | Example | Purpose |
| --- | --- | --- |
| Before **-jar** | **-Xms256m -Xmx1g** | JVM options |
| After **-jar** and JAR name | **project list --status FAILED** | Application arguments, forwarded by Spring Boot to Spring Shell runners |
| Java environment variable | **JDK_JAVA_OPTIONS** | Adds JVM options without modifying the wrapper |
| Spring Boot environment variable | **SPRING_PROFILES_ACTIVE** | Selects application configuration profiles |

The sample wrapper does not parse or reorder arguments. It simply places JVM options at the Java launcher position and passes all remaining arguments after the JAR to the application.

### Configuring the JVM via JDK_JAVA_OPTIONS

The Java launcher supports the **JDK_JAVA_OPTIONS** environment variable to add JVM options to the launch command. This variable understands space-separated arguments and allows quotes to preserve values containing spaces.

Linux/macOS:

```bash
JDK_JAVA_OPTIONS='-Xms256m -Xmx1g -Duser.timezone=UTC' \
    ./bin/spring-shell project list
```

Windows CMD:

```bat
set "JDK_JAVA_OPTIONS=-Xms256m -Xmx1g -Duser.timezone=UTC"
bin\spring-shell.cmd project list
```

PowerShell:

```powershell
$env:JDK_JAVA_OPTIONS = '-Xms256m -Xmx1g -Duser.timezone=UTC'
& ".\bin\spring-shell.cmd" project list
```

**JDK_JAVA_OPTIONS** is read automatically by the Java launcher; do not put **-jar** or the JAR name in this variable. Only use this variable for JVM options, while Spring Shell commands and options must be passed after the JAR name.

## 6. Externalizing Spring Boot Configuration Outside the Package

Environment-specific details such as profiles, endpoints, or data paths should not be hardcoded into the wrapper. Use Spring Boot environment variables or configuration files placed in the **conf/** directory.

Example on Linux/macOS:

```bash
export SPRING_PROFILES_ACTIVE=production
export SPRING_CONFIG_ADDITIONAL_LOCATION=optional:file:/etc/spring-shell/
./bin/spring-shell project list
```

Example on Windows CMD:

```bat
set "SPRING_PROFILES_ACTIVE=production"
set "SPRING_CONFIG_ADDITIONAL_LOCATION=optional:file:///C:/ProgramData/SpringShell/"
bin\spring-shell.cmd project list
```

**SPRING_CONFIG_ADDITIONAL_LOCATION** corresponds to the **spring.config.additional-location** property; the paths in the examples are absolute paths for each operating system. The configuration directory must exist unless the **optional:** prefix is used.

In the sample layout, **conf/application.yml** sits alongside **bin/** and **lib/**. Spring Boot does not automatically load that **conf/** directory merely because it sits next to the JAR. If you want to use the configuration file bundled with the package, set **SPRING_CONFIG_ADDITIONAL_LOCATION** to the absolute path of this directory—for example, **optional:file:/opt/spring-shell-cli/conf/** on Linux/macOS or **optional:file:///C:/ProgramData/SpringShell/conf/** on Windows. The wrapper intentionally preserves the caller's working directory so relative paths in commands are not altered.

If per-user or per-server configuration is needed, keep default **application.yml** inside the JAR and place additional configuration outside the package. Never put passwords, tokens, or secret keys into scripts; use secret/configuration mechanisms appropriate for the deployment environment.

## 7. Selecting Interactive, Non-Interactive, and Script Runners

The wrapper merely forwards arguments. Which runner handles those arguments is decided by Spring Shell and depends on the version and application configuration.

For Spring Shell 3.3.x and later:

- **NonInteractiveShellRunner** is enabled by default.
- **InteractiveShellRunner** must be enabled via **spring.shell.interactive.enabled=true**.
- **ScriptShellRunner** must be enabled via **spring.shell.script.enabled=true**.

Versions up to 3.2.x enabled all three runners by default. Therefore, check the exact Spring Shell version of your application before creating a distribution package.

Example configuration for an application that needs to support all three modes on Spring Shell 3.3.x/3.4.x:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: true
```

Users can then invoke the wrapper in the following ways:

```bash
# Open an interactive shell session when no command is passed.
./bin/spring-shell

# Run a single command and exit.
./bin/spring-shell project list --status FAILED

# Run a list of commands in a script file.
./bin/spring-shell @/opt/ops/project-maintenance.txt
```

**ScriptShellRunner** recognizes arguments starting with **@** and treats the rest as a script path. For paths containing spaces, enclose the entire argument in quotes:

```bash
./bin/spring-shell "@/opt/Operations Scripts/project-maintenance.txt"
```

On Windows:

```bat
bin\spring-shell.cmd "@C:\Operations Scripts\project-maintenance.txt"
```

The script file contains one command per line, executed sequentially. Example:

```text
project list
project show --id P101
project archive --id P101
```

Distinguish **ScriptShellRunner** from the built-in **script --file ...** command. The runner accepts an **@file** argument at startup; the **script** command is a shell command that can be invoked inside an interactive session or via the non-interactive runner if enabled.

## 8. Linux Services and Fully Executable JARs

Spring Boot can prepend a launch script to a JAR to create a fully executable archive. On Linux, this type of JAR can be invoked directly as an executable or integrated with **init.d**. Gradle supports **bootJar { launchScript() }**; Maven supports the **<executable>true</executable>** configuration.

However, a fully executable JAR is designed to be run directly via its embedded script. Spring Boot recommends using this format only when you intend to execute the JAR directly; some packaging or archiving tools do not handle that format properly. For the cross-platform package in this guide, the wrapper calls **java -jar**, so use a regular executable JAR and do not embed a launch script into the same artifact.

If you want to run the CLI as a Linux service, you can use systemd with a regular JAR:

```ini
[Unit]
Description=Spring Shell CLI worker
After=network.target

[Service]
Type=exec
User=shellapp
Group=shellapp
WorkingDirectory=/opt/spring-shell-cli
ExecStart=/usr/lib/jvm/java-17/bin/java -jar /opt/spring-shell-cli/lib/spring-shell-cli.jar
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
```

Adjust the Java path, user, group, and installation directory for your server. For services, systemd manages the process and logs according to the unit configuration; terminal wrappers for human users do not replace service configuration.

Spring Boot's default launch script targets common Linux distributions. Spring Boot documentation notes that macOS requires a custom script if you want to use a fully executable JAR in that manner. The separate POSIX wrapper package above avoids relying on an embedded launch script and works across both Linux and macOS.

## 9. Preserving Arguments and Paths

The most common wrapper bug is mangling arguments before passing them to Java:

| Syntax | Issue |
| --- | --- |
| POSIX: **java -jar app.jar $@** | Unquoted; arguments containing spaces can be split |
| POSIX: **java -jar app.jar "$@"** | Preserves each argument individually; the correct usage |
| POSIX: **java -jar app.jar "$*"** | Merges all arguments into a single string |
| CMD: **java -jar app.jar %*** | Forwards arguments; caller must quote values containing spaces |
| CMD: **java -jar app.jar "%*"** | Merges all arguments into a single argument |

Always test these scenarios:

- File or directory names containing spaces.
- Option values with Vietnamese diacritics or Unicode characters.
- Values containing hyphens, equals signs, or special characters.
- Users invoking the wrapper from a current directory different from the installation directory.
- JAR or Java paths located in directories containing spaces.

Never use **eval** to construct a Java command from user-supplied strings. Forward arguments using each shell's proper quoting/splatting mechanisms.

## 10. Preserving the Application's Exit Code

Exit codes allow scripts or CI pipelines to determine whether a command succeeded or failed. The wrapper should return Java's exact exit code:

- POSIX uses **exec** to replace the wrapper with the JVM.
- CMD saves **%ERRORLEVEL%** immediately after Java exits and returns it via **exit /b**.
- PowerShell reads **$LASTEXITCODE** after invoking **.cmd**.

Do not overwrite Java's exit code with a subsequent command. For example, if you run **java**, then run **echo**, and only then read **%ERRORLEVEL%**, the value may no longer be Java's exit code. Capture it immediately as shown in the sample wrapper.

Spring Shell commands should follow clear outcome conventions. If an application only prints an error message while still returning a success exit status, the wrapper cannot infer an error from text output. Configure or implement a mechanism that maps business errors to appropriate exit statuses, then verify it by invoking the wrapper in a script.

## 11. Testing Wrappers Before Release

Test on all three target operating systems, not just on the build machine:

| Check | Linux | macOS | Windows |
| --- | --- | --- | --- |
| Java present in **JAVA_HOME** | **JAVA_HOME/bin/java** | **JAVA_HOME/bin/java** | **JAVA_HOME\bin\java.exe** |
| Java discovered from **PATH** | **command -v java** | **command -v java** | **where java.exe** |
| Wrapper has execute permission | **chmod +x** | **chmod +x** | Not applicable |
| JAR is in expected location | Check **lib/** | Check **lib/** | Check **lib\** |
| Arguments with spaces | Quote in shell | Quote in shell | Quote in CMD/PowerShell |
| Exit code | Check **$?** | Check **$?** | Check **%ERRORLEVEL%** or **$LASTEXITCODE** |

Smoke test commands may include:

```bash
./bin/spring-shell version
./bin/spring-shell help
./bin/spring-shell project list
```

Additional checks:

1. The package runs when extracted to a directory containing spaces.
2. The wrapper reports a clear error when the JAR is missing.
3. The wrapper reports a clear error when Java is not found.
4. **JAVA_HOME** takes precedence over Java in **PATH**.
5. Profiles and external configuration load properly.
6. Interactive mode opens a prompt when enabled.
7. Non-interactive commands execute and terminate the process.
8. **@file** scripts execute commands sequentially.
9. Exit codes are propagated back to the terminal calling the wrapper.
10. Ctrl+C terminates the application following the JVM shutdown mechanism.

For Windows, save **.cmd** files with CMD-compatible encoding and CRLF line endings. For shell scripts, use LF line endings and keep the shebang on the first line. Do not test the wrapper merely by running **java -jar** directly, as doing so bypasses Java discovery, JAR resolution, and argument forwarding.

## 12. Creating the Archive and Verifying Release Contents

Once the distribution directory is prepared, you can create a shared ZIP for Windows, macOS, and Linux:

```bash
cd dist
zip -r spring-shell-cli-1.0.0.zip spring-shell-cli
```

Or create a tar.gz for Linux/macOS:

```bash
tar -czf spring-shell-cli-1.0.0.tar.gz spring-shell-cli
```

Before publishing:

- State the supported Spring Shell, Spring Boot, and minimum Java runtime versions.
- Document how to set **JAVA_HOME** and configure **PATH**.
- Specify which interactive, non-interactive, and script runners are enabled.
- Provide command examples and instructions for passing options containing spaces.
- Include dependency licenses/notices in the package if required by their licenses.
- Generate SHA-256 checksums so recipients can verify downloaded files.
- Test extracting and running from a clean installation directory without Maven/Gradle.

If you want users not to need a separate Java installation, bundle a runtime or build an installer/native image using the appropriate tools. The sample wrappers here assume the user's machine already has a compatible Java runtime.

## 13. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| **Unable to access jarfile** | JAR is not where the wrapper expects or file name mismatches | Check **lib/spring-shell-cli.jar** and APP_HOME |
| **java** not recognized | Java is not installed or **bin** is missing from PATH | Set **JAVA_HOME** or update PATH |
| Java runs wrong version | JAVA_HOME points to an older runtime than required | Check **java -version** and reset JAVA_HOME |
| Arguments are split | Wrapper does not quote arguments | Use **"$@"** on POSIX and quote values when calling CMD |
| Running a command opens the prompt instead | Interactive/non-interactive runners misconfigured | Check **spring.shell.*.enabled** properties |
| **@...** script file fails to run | Script runner is disabled or file path is wrong | Enable **spring.shell.script.enabled** and use a valid path |
| Wrapper fails to launch on Linux/macOS | Missing execute permission or wrong line endings/shebang | Run **chmod +x**, use LF, and inspect the first line |
| PowerShell cannot read exit code | Reading the wrong variable after calling the script | Check **$LASTEXITCODE** immediately after the wrapper |
| Production configuration is not loaded | Wrong external location or environment variable not set | Check **SPRING_CONFIG_ADDITIONAL_LOCATION** |
| JAR fails to run via wrapper | Embedded launch script added to artifact while still invoking **java -jar** | Use a regular executable JAR for the cross-platform wrapper |

## 14. Checklist for Creating Cross-Platform Wrappers

- Package the application as an executable JAR using the Spring Boot Maven Plugin or Gradle Plugin.
- Use a consistent JAR file name inside the **lib/** directory.
- Place the POSIX wrapper in **bin/** and grant execute permission.
- Provide a **.cmd** wrapper for Windows and forward **%***.
- Look up Java via **JAVA_HOME** first, then fall back to **PATH**.
- Quote all paths that might contain spaces.
- Use **"$@"** to preserve each argument on Linux/macOS.
- Do not change the user's working directory if commands need to resolve relative paths.
- Use **JDK_JAVA_OPTIONS** for JVM options.
- Use Spring Boot environment variables for profiles and external config.
- Verify interactive, non-interactive, and script runners for the exact Spring Shell minor version.
- Preserve Java's exit code.
- Do not confuse a fully executable JAR with an embedded launch script with a regular JAR run via **java -jar**.
- Test on real Windows, Linux, and macOS machines or corresponding CI environments.
- Distribute README, licenses, checksums, and Java runtime requirements alongside the archive.

## References

- [Spring Shell 3.3.4 — Execution and Shell Runners](https://docs.spring.io/spring-shell/reference/3.3/execution.html)
- [Spring Shell 3.4 — ScriptShellRunner API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/ScriptShellRunner.html)
- [Spring Shell 3.4 — Script command API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Script.html)
- [Spring Boot 3.4 — Installing Spring Boot Applications](https://docs.spring.io/spring-boot/3.4/how-to/deployment/installing.html)
- [Spring Boot — Packaging Executable Archives with Maven](https://docs.spring.io/spring-boot/maven-plugin/packaging.html)
- [Spring Boot — Packaging Executable Archives with Gradle](https://docs.spring.io/spring-boot/gradle-plugin/packaging.html)
- [Java Launcher — Command Syntax and JDK_JAVA_OPTIONS](https://docs.oracle.com/en/java/javase/18/docs/specs/man/java.html)
