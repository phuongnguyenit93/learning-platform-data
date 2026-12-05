# Distributing with Configuration Files, Examples, and Help Documentation

A runnable JAR file by itself is not a complete CLI distribution. Users also need to know how to launch it, where to place configuration, how to switch environments, command syntax, usage examples, and how to look up help without an IDE or Internet access. If you ship only the JAR, operations teams often have to guess the working directory, property names, profiles, and command invocation syntax.

With Spring Shell 3.x, you can package the application into an executable JAR using the Spring Boot Maven/Gradle plugin, then distribute it alongside `config`, `examples`, `docs` directories, and launcher scripts. Sample configuration files should contain safe values without secrets; offline documentation should explain how to use built-in `help`, `version`, `script`, and completion.

## Identifying What Recipients Need

Before creating a package, determine how users will receive the CLI and what tasks they need to perform:

| Component | Contents | Purpose |
|---|---|---|
| Executable JAR | Application and runtime dependencies | Run via `java -jar` |
| Launcher script | Scripts for Bash and Windows CMD (also callable from PowerShell) | Standardize working directory, JAR path, and forward arguments verbatim |
| `config/` | Sample configuration files, per-profile configuration | Launch with environment-appropriate settings |
| `examples/` | Command scripts, sample inputs, and non-sensitive demo data | Help users try common workflows |
| `docs/` | README, command reference, operations guide, troubleshooting | Support offline usage |
| Completion | Bash completion script if needed | Suggest commands/options in the OS shell |
| Release metadata | Version, checksums, changelog, license, and third-party notices | Identify provenance and verify the package |

Not every distribution needs all components. A small internal CLI might only need the JAR, README, and sample config. A CLI used in production, CI, or installed across multiple teams needs examples, operations documentation, checksum verification, and upgrade instructions.

## Creating the Executable JAR

The Spring Boot Maven Plugin packages the application along with its dependencies into an executable JAR to run via `java -jar`. For projects using `spring-boot-starter-parent`, the `repackage` execution is preconfigured; you only need to declare the plugin. If not using the parent, declare an execution for the `repackage` goal.

Maven example:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
            <executions>
                <execution>
                    <goals>
                        <goal>build-info</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

If using `spring-boot-starter-parent`, the `repackage` execution is already configured. If not using the parent, add the following execution to the same plugin:

```xml
<execution>
    <id>repackage</id>
    <goals>
        <goal>repackage</goal>
    </goals>
</execution>
```

The `build-info` goal generates `META-INF/build-info.properties` with project coordinates and build timestamp. Spring Shell provides a built-in `version` command, so build metadata helps operators identify the running version.

Build with Maven Wrapper:

```bash
./mvnw clean package
```

On Windows:

```powershell
.\mvnw.cmd clean package
```

With Gradle, the Spring Boot plugin provides the `bootJar` task:

```bash
./gradlew clean bootJar
```

The artifact is typically located in `target/` for Maven or `build/libs/` for Gradle. Verify the filename and confirm the JAR runs:

```bash
java -version
java -jar target/customer-cli-1.4.0.jar
```

When distributing, clearly state the minimum Java version compatible with the Spring Boot version in use. Recipients must install a compatible runtime or receive a separate runtime bundle if the product chooses that distribution model.

## Choosing the Right Artifact Type

| Packaging Type | When to Use | Notes |
|---|---|---|
| Standard executable JAR | Cross-platform CLI distribution | Users run `java -jar`; external launcher scripts can be provided |
| Fully executable JAR | Direct execution on Linux or init system integration | A launch script is prepended to the JAR; some ZIP/JAR tools cannot read this format |
| Layered JAR | Packaging into Docker images | Dependencies and application are split into layers to leverage image caching |
| Native executable | When a native build/test pipeline exists and JRE dependency must be reduced | Requires separate verification of native compatibility, reflection, resources, and startup behavior |

For ZIP/TAR packages targeting Windows, macOS, and Linux, a standard executable JAR plus launcher scripts is usually easiest to manage. A fully executable JAR is useful for certain Linux installations, though Spring Boot notes that tools like `jar -xf` may not process this format properly. If you need to extract layers using `jarmode=tools`, do not enable the launch script on that same artifact.

## Release Directory Layout

A CLI package can be structured as follows:

```text
customer-cli-1.4.0/
├── bin/
│   ├── customer-cli
│   └── customer-cli.cmd
├── lib/
│   └── customer-cli-1.4.0.jar
├── config/
│   ├── application.yaml.example
│   └── application-production.yaml.example
├── examples/
│   ├── first-run.shell
│   └── daily-check.shell
├── completion/
│   └── customer-cli.bash
├── docs/
│   ├── README.md
│   ├── COMMANDS.md
│   ├── CONFIGURATION.md
│   ├── OPERATIONS.md
│   └── TROUBLESHOOTING.md
├── CHANGELOG.md
├── LICENSE
└── THIRD-PARTY-NOTICES.txt
```

Filenames are examples. Use the same version across the directory name, JAR filename, release tag, and documentation. Keeping `lib/` separate ensures the launcher does not depend on whichever directory the user runs from; `config/`, `examples/`, and `docs/` sit side by side for easy backup or deployment.

Do not place configuration files containing passwords, tokens, private keys, or production data into the release package. `.example` files should contain only safe sample values and guidance on where to supply secrets at runtime.

## Distributing Configuration Outside the JAR

Spring Boot lets you separate configuration from code so the same JAR can run across multiple environments. By default, Boot looks for `application.properties`/`application.yaml` on the classpath and in the working directory, including the current directory, `config/`, and direct subdirectories of `config/`.

Configuration files outside the JAR are processed after packaged configuration, so they can override defaults inside the JAR. Environment variables, Java system properties, and command-line arguments have higher precedence than config data. Therefore:

- Put non-sensitive defaults in the packaged `application.yaml`.
- Put deployment configuration in `config/application.yaml` outside the JAR.
- Use `application-{profile}.yaml` for profile-specific settings.
- Use environment variables or a secret manager/configuration tree for secrets.
- Never override configuration by editing files inside the JAR directly.

### Creating a Sample Configuration File

The release package can include `config/application.yaml.example`:

```yaml
spring:
  application:
    name: customer-cli
  main:
    banner-mode: "off"

app:
  api:
    base-url: "https://api.example.invalid"
    connect-timeout: 3s
    read-timeout: 10s
  output:
    format: table

logging:
  level:
    root: INFO
```

The `.invalid` domain is a placeholder value, not a real service endpoint. Never put API keys or passwords in sample files.

Users copy the sample file to a name Spring Boot recognizes automatically:

```bash
cp config/application.yaml.example config/application.yaml
```

PowerShell:

```powershell
Copy-Item config/application.yaml.example config/application.yaml
```

Then adjust environment values in `config/application.yaml`. If you want to name the file something other than `application`, configure `spring.config.name` or import the file explicitly.

### Profile-Specific Configuration

For example, `config/application-production.yaml.example` can contain production URLs, timeouts, and log levels without credentials. Deployers copy it to `config/application-production.yaml` and activate the profile:

```bash
SPRING_PROFILES_ACTIVE=production ./bin/customer-cli version
```

In PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "production"
.\bin\customer-cli.cmd version
```

The profile name must match the suffix of `application-{profile}.yaml`. Do not make the production profile active by default if the package is also used in development or demo environments.

### Choosing additional-location vs. location

If configuration lives in the standard `config/` directory inside the working directory, extra properties are usually unnecessary. If you want to read from a custom location, use `spring.config.additional-location` to add a location while keeping the default search locations:

```bash
SPRING_CONFIG_ADDITIONAL_LOCATION=optional:file:/etc/customer-cli/ \
  ./bin/customer-cli customer-list
```

Directory paths end with a `/`. The `optional:` prefix is used only when the file/directory might not exist. If the configuration is mandatory, omit `optional:` so the application fails fast when the file is missing.

`spring.config.location` replaces the default search locations; `spring.config.additional-location` appends new locations and is usually preferable when packagers want users to retain defaults inside the JAR. Both properties are processed very early at startup and must be passed via environment variables, system properties, or command-line arguments. The example uses `SPRING_CONFIG_ADDITIONAL_LOCATION` so the configuration property is not confused with a Spring Shell command option.

## Launcher Keeping a Stable Working Directory

Spring Boot searches for `config/` relative to the working directory. If a user invokes the JAR from another directory, configuration alongside the JAR may not be found. The launcher can determine the package directory, switch the working directory there, and pass the remaining parameters verbatim.

### Bash Launcher

File `bin/customer-cli`:

```sh
#!/usr/bin/env sh
set -eu

APP_HOME=$(CDPATH= cd "$(dirname "$0")/.." && pwd)
JAR="$APP_HOME/lib/customer-cli-1.4.0.jar"

if [ ! -r "$JAR" ]; then
    printf '%s\n' "Application not found: $JAR" >&2
    exit 1
fi

cd "$APP_HOME"
exec java -jar "$JAR" "$@"
```

Set execute permissions when creating the archive or after extracting:

```bash
chmod +x bin/customer-cli
```

`"$@"` keeps each argument separate, even when values contain spaces. Never concatenate all arguments into one string and pass it to `eval`; doing so can break quoting and introduce command injection vulnerabilities.

### Windows CMD and PowerShell Launcher

File `bin/customer-cli.cmd`:

```bat
@echo off
setlocal
set "APP_HOME=%~dp0.."
pushd "%APP_HOME%"

if not exist "lib\customer-cli-1.4.0.jar" (
    echo Application not found: lib\customer-cli-1.4.0.jar 1>&2
    popd
    exit /b 1
)

java -jar "lib\customer-cli-1.4.0.jar" %*
set "APP_EXIT=%ERRORLEVEL%"
popd
exit /b %APP_EXIT%
```

The launcher uses `%*` to forward Spring Shell options and returns the JVM exit code. The `.cmd` file can be invoked from Command Prompt or PowerShell; users need a Java runtime installed with `java` on `PATH`.

## Including Usage Examples in the Package

Examples should use dummy data, never call production systems, and never require real credentials. Each file should clearly document its purpose, the commands being executed, and any prerequisites.

Example `examples/first-run.shell`:

```text
help
version
customer-list --limit 10
customer-show --id C001
```

`customer-list` and `customer-show` are illustrative commands; replace them with your application's actual commands. Each line in the script is one command. Spring Shell 3.x includes a built-in `script` command to read and execute a file:

```text
script --file examples/first-run.shell
```

If you want to execute command scripts as part of the startup flow, Spring Shell 3.3.x provides `ScriptShellRunner`; this runner is not enabled by default starting in 3.3.x. Enable `spring.shell.script.enabled=true` and test how the runner handles errors and exit codes before putting it into a pipeline. Do not confuse the built-in `script` command inside a shell session with the runner that processes startup arguments.

In examples, never store passwords or tokens in script files. If a step requires authentication, instruct users to retrieve secrets from a secret manager or a properly permissioned secrets file at runtime.

## Help Documentation Inside the Application and Package

Spring Shell has a built-in `help` command. When running the application, users can run:

```text
help
help customer-list
customer-list --help
```

`help` lists commands and short descriptions; `help <command>` displays the name, syntax, and options along with required/optional status. The `-h`/`--help` option is also wired into commands under default help configuration.

To make help useful, provide concise descriptions for commands and each option. With Spring Shell 3.x legacy annotations:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
class CustomerCommands {

    @ShellMethod(
            key = "customer-list",
            value = "List customers by filter.")
    public String list(
            @ShellOption(
                    value = "status",
                    defaultValue = "ACTIVE",
                    help = "Status to filter by.") String status,
            @ShellOption(
                    value = "limit",
                    defaultValue = "20",
                    help = "Maximum number of records to display.") int limit) {
        return "status=" + status + ", limit=" + limit;
    }
}
```

`@ShellMethod.value` describes the command; `@ShellOption.help` describes the option. Descriptions should be concise, start with a capital letter, and end with a period. Offline documentation in `docs/COMMANDS.md` should expand on runtime help with practical examples, sample inputs/outputs, required permissions, and exit codes.

### Organizing Offline Documentation

A distribution README should quickly answer:

1. What task does this CLI solve, and which operating systems does it support?
2. Which Java runtime version is required?
3. How do you extract and run the first command?
4. Where is configuration located, and which profiles are supported?
5. How are credentials supplied securely?
6. What are the key commands, and how do you view help?
7. How do you run examples/scripts?
8. How do you check the version, logs, exit codes, and troubleshoot errors?
9. How do you upgrade, back up configuration, and roll back to a previous release?

`CONFIGURATION.md` explains property names, default values, override sources, and profiles. `OPERATIONS.md` covers backups, logs, file permissions, secrets, proxies, networking, and recovery procedures. `TROUBLESHOOTING.md` maps common errors to concrete diagnostic steps.

## Distributing Command Completion

Spring Shell supports completion inside the REPL when using JLine. Users press Tab to receive command and option suggestions. For the OS command-line shell, the Spring Shell 3.4.1 documentation notes that the built-in `completion` command generates a script for Bash; command-line completion is not documented as supported for all OS shells.

You can generate the completion file in the release package using a non-interactive command:

```bash
./bin/customer-cli completion bash > completion/customer-cli.bash
```

Bash users can load the script in their current session:

```bash
source completion/customer-cli.bash
```

To auto-load it in future sessions, append a `source` line pointing to the installed file in the user's Bash configuration. Do not overwrite the user's entire `.bashrc` or existing shell config file. Test the completion script with the actual executable name and published commands/options.

## Providing Version and Build Information

Spring Shell includes a built-in `version` command. The Spring Boot Maven Plugin has a `build-info` goal that generates `META-INF/build-info.properties`, allowing the application to display its version, artifact, and build timestamp.

Release metadata outside the package should also record:

- CLI version and release tag.
- Spring Boot/Spring Shell versions used to build.
- Minimum Java runtime.
- Source commit or revision.
- Release date.
- SHA-256 checksums of the archives.
- Notable changes and upgrade instructions.

Do not include secrets, sensitive internal endpoints, or unnecessary infrastructure details in build metadata.

## Creating Archives and Checksums

After assembling the release layout, package the directory into a ZIP for Windows and a TAR.GZ for macOS/Linux:

```bash
zip -r customer-cli-1.4.0.zip customer-cli-1.4.0/
tar -czf customer-cli-1.4.0.tar.gz customer-cli-1.4.0/
```

Generate SHA-256 checksums:

```bash
sha256sum customer-cli-1.4.0.zip customer-cli-1.4.0.tar.gz > SHA256SUMS
```

Place `SHA256SUMS` alongside both archives in the release directory; there is no need to embed the checksum file inside the very archive it verifies.

Recipients verify the archive:

```bash
sha256sum -c SHA256SUMS
```

On Windows PowerShell:

```powershell
Get-FileHash .\customer-cli-1.4.0.zip -Algorithm SHA256
```

Compare the hash against the value published through a trusted release channel. Checksums detect corrupted or altered files; if publisher authenticity verification is required, use digital signatures and publish the public key/fingerprint via an independent channel.

The release package must also include licenses and third-party notices required by dependencies. Never include temporary build files, test logs, `.env` files, private keys, database dumps, or `.git` directories in the archive.

## Installation and Upgrades

Users should install each version into a dedicated directory:

```text
/opt/customer-cli/
├── releases/
│   ├── 1.3.0/
│   └── 1.4.0/
├── shared/
│   └── config/
└── current -> releases/1.4.0
```

With this layout, configuration files and operational data live outside the release directory. When upgrading, extract the new release, verify config compatibility, and update the `current` symlink; to roll back, point it back to the previous release. Never overwrite a running JAR or delete user configuration when extracting a new version.

If the CLI runs as a long-lived service on Linux, you can integrate `systemd` with `WorkingDirectory` pointing to the installation directory and `ExecStart` invoking the JAR/launcher. For one-off commands in a terminal or CI, an appropriate launcher and exit code are sufficient; there is no need to install the CLI as a background service.

## Testing the Package Like a New User

Do not only run the application from an IDE or `target/`. Build the archive, extract it into a clean directory, and verify the exact released contents:

| Check | Expected Result |
|---|---|
| Archive has expected files | Contains JAR, launchers, sample config, examples, docs, license, and third-party notices; checksums published alongside archive |
| No secrets | No `.env`, passwords, tokens, private keys, or production config |
| Java runtime | Clear error message if Java is missing or wrong version |
| Launcher from another directory | Still locates the package's JAR and `config/` |
| Sample configuration | Copying to `application.yaml` works and application reads it |
| Profiles | `application-{profile}.yaml` loads when the corresponding profile is activated |
| Overrides | Environment variables and CLI properties override according to precedence |
| Built-in help | `help`, `help <command>`, and `--help` render properly |
| Version | `version` displays expected build information |
| Examples | Scripts run in order and produce expected results |
| Completion | Bash script is generated and suggests released commands |
| Exit codes | Success, validation errors, and system errors return codes per the CLI contract |
| Checksums | Recipients can verify the archive |
| Upgrade/rollback | User configuration is preserved and rolling back to the previous release works |

Perform smoke tests on at least one clean machine without source code or an IDE. If supporting Windows, Linux, and macOS, verify the launcher, path separators, execute permissions, encoding, and Java runtime on each target platform.

## Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| JAR runs on dev machine but fails on recipient machine | Recipient machine lacks Java or has the wrong version | Document Java requirement clearly and check `java -version` |
| Configuration not found | Working directory differs from package directory | Use a launcher that switches to app home or pass `spring.config.additional-location` |
| `.yaml.example` file is not loaded | Spring Boot auto-loads only the `application` basename | Copy to `application.yaml` or import explicitly |
| External config does not override JAR config | Wrong location or misused `spring.config.location` | Check config search paths; consider `spring.config.additional-location` |
| ZIP fails to extract with standard tools | Used a fully executable JAR with an embedded launch script | Use a standard executable JAR for cross-platform archives |
| Help lacks option descriptions | Missing `@ShellMethod.value` or `@ShellOption.help` | Add concise descriptions to commands and options |
| Bash Tab completion does not work | Completion script not generated/sourced or executable name differs | Run `completion bash`, source the file, and verify the CLI name |
| Script works in REPL but fails at startup | `ScriptShellRunner` is disabled in Spring Shell 3.3.x | Enable `spring.shell.script.enabled=true` if startup scripts are needed |
| New release loses configuration | Extracted directly over the old directory | Keep config outside the release directory and upgrade via versioned directories |
| Checksum mismatch | Archive corrupted or modified after release | Re-download from a trusted source and verify signature/checksum |
| README diverges from actual commands | Documentation not updated with the release | Verify commands/help/examples as part of the release checklist |

## Release Process

1. Finalize version, Java baseline, and target platforms.
2. Build the executable JAR and build metadata using Maven or Gradle.
3. Assemble the release directory containing `bin`, `lib`, `config`, `examples`, `completion`, and `docs`.
4. Include safe sample configuration; keep secrets in a secret manager or runtime environment.
5. Write README, command reference, configuration guide, operations guide, and troubleshooting docs.
6. Create repeatable example scripts using dummy data.
7. Generate Bash completion if the product requires command-line completion.
8. Package ZIP/TAR.GZ archives, license, third-party notices, and changelog.
9. Generate SHA-256 checksums and digital signatures if required by the release process.
10. Extract the archive in a clean environment and verify launchers, config, help, examples, completion, and exit codes.
11. Publish along with installation, upgrade, rollback, and Java requirement instructions.

A well-packaged distribution enables users to install and run their first command without opening the source code. The JAR delivers the program, the config directory separates environments, examples let users try common flows, and built-in help plus offline docs support self-service operations.

## References

- [Spring Boot 3.4 — Packaging Executable Archives](https://docs.spring.io/spring-boot/3.4/maven-plugin/packaging.html): `repackage` goal, executable JAR, manifest, and layered archives.
- [Spring Boot 3.4 — Externalized Configuration](https://docs.spring.io/spring-boot/3.4/reference/features/external-config.html): config search locations, profile-specific files, property precedence, `spring.config.location`, and `spring.config.additional-location`.
- [Spring Boot 3.4 — Installing Applications](https://docs.spring.io/spring-boot/3.4/how-to/deployment/installing.html): running JARs directly, systemd, and fully executable JARs for init.d.
- [Spring Boot 3.4 — Dockerfiles and Layered JARs](https://docs.spring.io/spring-boot/3.4/reference/packaging/container-images/dockerfiles.html): extracting layers with `jarmode=tools` and optimizing Docker images.
- [Spring Boot 3.4 — Build Info](https://docs.spring.io/spring-boot/3.4/maven-plugin/build-info.html): generating `META-INF/build-info.properties` with the `build-info` goal.
- [Spring Shell 3.3.4 — Help](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/help.html): built-in help command, command descriptions, and help templates.
- [Spring Shell 3.4.1 — Completion](https://docs.spring.io/spring-shell/reference/completion.html): REPL completion and Bash completion for the command line.
- [Spring Shell 3.4.2 API — Script](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Script.html): built-in command to read and execute commands from a file.
- [Spring Shell 3.3.4 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): interactive, non-interactive, and script runners; runner configuration since 3.3.x.
- [Spring Shell 3.3.4 — Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): built-in commands and declaring command descriptions with `@ShellMethod`.
- [Spring Shell 3.4 API — Version](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Version.html): built-in `version` command and retrieving `BuildProperties`/`GitProperties`.
