# History Files, Working Directory, and User Configuration Location

A Spring Shell application can create or read several files at runtime: command history files, scripts, user-specific configuration, and command-exported data. Without clearly defining the root directory for these files, the same command can write data to different places depending on where the user launched the application. Placing history files inside a read-only installation directory can also cause writes to fail.

This lesson belongs to the **Configuration and Operations** chapter. It explains three concepts that must be distinguished: the process's current working directory, the user configuration directory provided by Spring Shell, and JLine's command history file. You will learn how to configure storage locations, resolve paths at runtime, organize files per application, and protect history contents.

After this lesson, you will be able to:

- Distinguish working directory, user home, and user configuration directory.
- Determine the working directory using `user.dir` or `Path`.
- Understand where Spring Shell stores history by default and how to rename the file.
- Configure `spring.shell.config.location` and the `{userconfig}` placeholder.
- Use `spring.shell.config.env` to read the location from an environment variable.
- Retrieve or replace `UserConfigPathProvider`.
- Distinguish Spring Shell's data storage configuration from Spring Boot's `spring.config.location`.
- Manage access permissions, sensitive content, and history file lifecycle.
- Recognize JLine integration changes when migrating from Spring Shell 3.x to 4.x.

## Three Locations to Distinguish

A CLI application typically interacts with at least three types of directories. They serve different purposes and should not be treated as a single path.

| Concept | Meaning | Example Usage |
| --- | --- | --- |
| Working directory | Current directory of the process when the application starts. | Reading `./scripts/setup.shell`, writing `./exports/report.csv`. |
| User home | Personal directory of the OS account running the process, usually exposed by the JVM via `user.home`. | Storing personal data or configuration chosen by the application. |
| User configuration directory | User-level configuration directory provided by `UserConfigPathProvider`. | Storing CLI history or CLI-specific configuration data. |

The working directory depends on where the launch command is invoked. User home is tied to the OS user account. The user configuration directory is a concept your application can retrieve from Spring Shell; never assume it always equals the working directory or a fixed directory under user home.

For example, the same JAR can be launched from two places:

```bash
cd /opt/deploy
java -jar deploy-cli.jar
```

```bash
cd /srv/jobs/nightly
java -jar /opt/deploy/deploy-cli.jar
```

In the first run, the working directory is `/opt/deploy`; in the second run, the working directory is `/srv/jobs/nightly`. Relative paths are resolved against the process's working directory, not automatically against the directory containing the JAR.

## Determining the Working Directory

In Java, `System.getProperty("user.dir")` reports the process working directory. You can use `Path` to normalize and combine paths:

```java
import java.nio.file.Path;

Path workingDirectory = Path.of("")
    .toAbsolutePath()
    .normalize();

Path reportPath = workingDirectory
    .resolve(Path.of("exports", "report.csv"))
    .normalize();
```

`Path.of("")` represents an empty relative path; `toAbsolutePath()` converts it to an absolute path based on the current working directory. `resolve(...)` appends a child path, and `normalize()` removes syntactically redundant `.` or `..` segments.

You can log or print `System.getProperty("user.dir")` for diagnostics when a file is not found:

```java
String userDir = System.getProperty("user.dir");
System.out.println("Working directory: " + userDir);
```

Do not build paths by concatenating strings with `/` or `\\`. `Path.of(...)` and `Path.resolve(...)` handle OS-specific path separators.

### Relative and Absolute Paths

Relative paths depend on the working directory:

```java
Path script = Path.of("scripts", "bootstrap.shell");
Path resolvedScript = script.toAbsolutePath().normalize();
```

Absolute paths do not depend on the directory from which the user invoked the command:

```java
Path configFile = Path.of("/etc/deploy-cli/application.yml");
```

In cross-platform applications, avoid hardcoding Unix paths as in the example above. Obtain paths from configuration, environment variables, or `Path` constructed according to OS conventions.

If a command accepts a path from the user, display the resolved path when needed for diagnostics and check read/write permissions before operating. Never assume a file exists merely because a `Path` object was created.

## Spring Shell's History File

In Spring Shell 3.3.x with JLine, entered command history is saved to a log file and is enabled by default. The built-in `history` command lets you view previously run commands; it can also write history to a file for use with the `script` command.

Spring Shell provides these main properties:

| Property | Purpose | Default Behavior per 3.3.x Docs |
| --- | --- | --- |
| `spring.shell.history.enabled` | Enables/disables saving history to a log file. | `true`. |
| `spring.shell.history.name` | Sets the history filename. | Name derived from `spring.application.name`; otherwise `spring-shell.log`. |
| `spring.shell.config.location` | Sets the base directory for shell runtime config data, including the history location. | Current working directory. |
| `spring.shell.config.env` | Specifies the environment variable name supplying the user config location. | Optional. |
| `spring.shell.command.history.enabled` | Enables/disables the `history` command in the command registry. | `true` if unconfigured. |

The two properties starting with `history` have different purposes: `spring.shell.history.enabled` controls saving history; `spring.shell.command.history.enabled` controls whether the `history` command appears and can be invoked. Disabling the command does not disable file persistence, and vice versa.

### Configuring the History File

The following example sets the application name, enables history persistence, and sets an explicit filename:

```yaml
spring:
  application:
    name: deploy-cli
  shell:
    history:
      enabled: true
      name: deploy-cli-history.log
```

If `spring.shell.config.location` is not set, Spring Shell 3.3.x documentation states the log file is created in the working directory. Thus, if the application is launched from different directories, the default history location can change as well.

You can disable saving history:

```yaml
spring:
  shell:
    history:
      enabled: false
```

You can hide the `history` command from the command registry:

```yaml
spring:
  shell:
    command:
      history:
        enabled: false
```

Disable the command only if the requirement is preventing users from calling `history`. If the requirement is preventing commands from being written to disk, configure `spring.shell.history.enabled=false`.

## Setting the Directory with spring.shell.config.location

`spring.shell.config.location` controls the base directory Spring Shell uses for runtime configuration data such as history. This property accepts a relative path, an absolute path, or the `{userconfig}` placeholder.

### Storing History in a Working Directory Subfolder

```yaml
spring:
  shell:
    config:
      location: "./.deploy-cli"
    history:
      name: history.log
```

With this configuration, `.deploy-cli` is resolved relative to the process's working directory. This works well when each workspace needs its own history, such as a CI environment running in isolated workspaces.

Ensure the directory exists and the process has write permissions. If launched from a read-only installation directory or an unstable directory, saving history can fail or create files in unexpected places.

### Storing in the User Configuration Directory

Spring Shell supports the `{userconfig}` placeholder. This placeholder is replaced by the path provided by `UserConfigPathProvider`:

```yaml
spring:
  application:
    name: deploy-cli
  shell:
    config:
      location: "{userconfig}/deploy-cli"
    history:
      name: history.log
```

This keeps history independent of whichever directory the user launches the JAR from. Users can open the CLI from any terminal and still use the same user-level configuration directory.

Do not hardcode a default path for Linux, macOS, or Windows without checking the active provider. Retrieve the path from `UserConfigPathProvider` or configure it explicitly if the product requires a fixed location.

### Getting the Location from an Environment Variable

`spring.shell.config.env` lets you specify the name of an environment variable supplying the configuration directory. For example:

```yaml
spring:
  shell:
    config:
      env: DEPLOY_CLI_CONFIG_DIR
```

Before launching, set that environment variable for the deployment environment.

PowerShell:

```powershell
$env:DEPLOY_CLI_CONFIG_DIR = "D:\Data\deploy-cli"
java -jar deploy-cli.jar
```

Bash:

```bash
export DEPLOY_CLI_CONFIG_DIR="$HOME/.config/deploy-cli"
java -jar deploy-cli.jar
```

`DEPLOY_CLI_CONFIG_DIR` is the environment variable name specified in configuration; the variable's value is the directory to use. This is useful when deploying the same artifact across multiple machines that have different data storage policies.

## UserConfigPathProvider

`UserConfigPathProvider` is a functional interface providing a `Path` to the user-level runtime configuration location. Spring Shell's auto-configuration registers a default implementation if the application does not provide another bean.

In Spring Shell 3.3.x, the interface resides in package `org.springframework.shell.config`:

```java
import java.nio.file.Path;

import org.springframework.shell.config.UserConfigPathProvider;
import org.springframework.stereotype.Component;

@Component
public class ShellPathCommands {

    private final UserConfigPathProvider userConfigPathProvider;

    public ShellPathCommands(UserConfigPathProvider userConfigPathProvider) {
        this.userConfigPathProvider = userConfigPathProvider;
    }

    public Path userConfigDirectory() {
        return userConfigPathProvider.provide();
    }
}
```

`provide()` returns the user configuration path. You can use this value for diagnostic output, setting a default directory for application-specific files, or checking write permissions.

Complete example command displaying both locations:

```java
import java.nio.file.Path;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.config.UserConfigPathProvider;

@ShellComponent
public class LocationCommands {

    private final UserConfigPathProvider userConfigPathProvider;

    public LocationCommands(UserConfigPathProvider userConfigPathProvider) {
        this.userConfigPathProvider = userConfigPathProvider;
    }

    @ShellMethod(key = "paths show", value = "Display shell directories")
    public String showPaths() {
        Path workingDirectory = Path.of("")
            .toAbsolutePath()
            .normalize();
        Path userConfigDirectory = userConfigPathProvider.provide();

        return "Working directory: " + workingDirectory
            + System.lineSeparator()
            + "User config directory: " + userConfigDirectory;
    }
}
```

When running `paths show`, operators can see the exact working directory and user config directory the application receives. This helps troubleshoot file write errors without guessing OS-specific paths.

### Replacing the Default Provider

If the product has its own conventions, you can register a `UserConfigPathProvider` bean. The following example intentionally selects a subdirectory under user home:

```java
import java.nio.file.Path;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.config.UserConfigPathProvider;

@Configuration(proxyBeanMethods = false)
public class UserConfigLocationConfiguration {

    @Bean
    UserConfigPathProvider userConfigPathProvider() {
        return () -> Path.of(System.getProperty("user.home"), ".deploy-cli");
    }
}
```

This is an application-specific choice, not a claim that `.deploy-cli` is standard across every OS. When replacing the provider, align this convention with installation docs, backups, permissions, and uninstallation.

Do not assume calling `provide()` creates directories or files. The provider returns a path; file-writing code must create directories if needed, verify permissions, and handle `IOException`.

## Distinguishing Spring Shell Config from Spring Boot Config

The following two properties look similar in name but solve two different problems:

| Property | Owner | Purpose |
| --- | --- | --- |
| `spring.shell.config.location` | Spring Shell | Selects the base directory for shell runtime configuration data, including history. |
| `spring.config.location` | Spring Boot | Selects the locations of application config files such as `application.yml` or `application.properties`. |

For example, if you want Spring Boot to load an external application config file:

```bash
java -jar deploy-cli.jar --spring.config.location=file:./config/application.yml
```

If you want to change where Spring Shell stores history, use `spring.shell.config.location` in YAML, a system property, or an appropriate configuration source. Setting `spring.config.location` does not automatically move the history file; conversely, setting `spring.shell.config.location` does not change where Spring Boot looks for `application.yml`.

Spring Boot processes `spring.config.location` very early in startup. If configuring this property via environment variables, system properties, or command-line arguments, use Spring Boot's externalized configuration mechanism. Do not confuse shell configuration properties with Boot's property source loader.

## Working Directory in Scripts and When Exporting Data

Relative paths in commands, scripts, or Java code depend on the process working directory. Therefore, clearly decide which paths are:

- Provided by user input.
- Relative to the current workspace.
- Inside the user configuration directory.
- Inside a data or output directory managed by the application.

For instance, a report export command should accept an explicit output path:

```text
report export --output ./exports/daily.csv
```

If you want a default directory based on user config, use the provider to get the base directory and combine it with the filename:

```java
Path outputDirectory = userConfigPathProvider.provide()
    .resolve("exports")
    .normalize();

Path outputFile = outputDirectory.resolve("daily.csv");
```

Before writing, create directories if needed:

```java
Files.createDirectories(outputFile.getParent());
Files.writeString(outputFile, csvContent);
```

In a real application, check that `outputFile.getParent()` is non-null before creating directories in case the path is just a filename. Also check write permissions and handle errors when the disk is full or the directory is unavailable.

For scripts, use explicit paths or a consistent workspace convention in operational docs. A script calling `script ./scripts/setup.shell` depends on the working directory if given a relative path.

## Protecting and Managing the History File

History is convenient for reviewing past commands, but it is local application-written data. Do not treat this file as an integrity-protected audit log or system of record for business operations.

Some commands may contain tokens, passwords, access codes, personal data, or internal data directly in arguments. If history records the raw command line, those values may persist on disk and be read by others if file permissions are too permissive.

Practices to follow:

- Do not pass passwords, access tokens, or secrets via command arguments when secure prompts or a secret manager can be used.
- Disable history recording with `spring.shell.history.enabled=false` in environments handling sensitive data if history is not needed.
- Restrict read/write permissions on the user config directory and history file to the account running the CLI.
- Never place history in a shared directory readable by all system users.
- Define a retention and cleanup policy per operational requirements.
- When exporting history to a script, review the contents before archiving or sharing.
- Only execute trusted scripts; an exported history file may contain executable commands.

Example configuration for an environment that does not persist history:

```yaml
spring:
  shell:
    history:
      enabled: false
```

If you only want to hide the `history` command while still recording history for internal purposes, configure `spring.shell.command.history.enabled=false` separately. Clarify security requirements before choosing between the two properties.

## Differences to Watch When Moving to Spring Shell 4.x

Spring Shell 4.x changes how modules are split. `spring-shell-core` no longer depends directly on JLine; the default console can use `java.io.Console`. If you want JLine, add the `spring-shell-jline` integration or an appropriate starter.

This affects history: JLine-based `History` is a feature of the JLine integration. When upgrading from 3.x to 4.x, do not assume `spring-shell-core` alone provides the same history file behavior as a 3.3.x application.

Several API packages also moved:

| API | Spring Shell 3.3.x | Spring Shell 4.x |
| --- | --- | --- |
| `UserConfigPathProvider` | `org.springframework.shell.config.UserConfigPathProvider` | `org.springframework.shell.core.config.UserConfigPathProvider` |
| `SpringShellProperties` | `org.springframework.shell.boot.SpringShellProperties` | `org.springframework.shell.core.autoconfigure.SpringShellProperties` |
| JLine history command | `org.springframework.shell.standard.commands.History` | `org.springframework.shell.jline.command.History` in the JLine integration. |

Before upgrading versions, inspect the dependency tree to see whether JLine is included, then re-verify the history location and permissions on the target machine. Do not rely on 3.3.x imports when writing code for 4.x.

## Common Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| History appears in different directories after each run | Default location depends on working directory. | Set `spring.shell.config.location` or use `{userconfig}`. |
| Cannot write history when launched from installation folder | Current directory lacks write permissions. | Switch to the user config directory or a writable directory. |
| Expecting `spring.config.location` to move history | Confusing Spring Boot's property with Spring Shell's property. | Use `spring.shell.config.location` for shell data. |
| History file has an unexpected name | Default name is derived from `spring.application.name` or fallback. | Explicitly set `spring.shell.history.name`. |
| `history` command is missing | `spring.shell.command.history.enabled=false` or command was replaced. | Check command registry and command configuration. |
| History file still exists after hiding the command | Only `spring.shell.command.history.enabled` was disabled. | Disable persistence with `spring.shell.history.enabled=false`. |
| `{userconfig}` placeholder does not resolve to expected path | Default provider or location configuration is wrong. | Check `UserConfigPathProvider.provide()` and `spring.shell.config.location`. |
| Environment variable is ignored | `spring.shell.config.env` does not point to the right variable name or variable was not set before launch. | Check variable name and value in the process environment. |
| Script cannot find file | Relative path resolved against an unexpected working directory. | Print `user.dir`, use absolute paths, or normalize the workspace. |
| Cannot inject `UserConfigPathProvider` | Auto-configuration not active or excluded by the application. | Check starter/auto-configuration or register a provider bean explicitly. |
| Spring Shell 4.x lacks 3.x-style history | Only core console present, JLine integration not added. | Add appropriate `spring-shell-jline` if JLine history is needed. |

## Pre-Release Checklist

- [ ] Determined the working directory when the application is launched.
- [ ] Distinguished working directory, user home, and user config directory.
- [ ] Selected a history location independent of read-only installation directories.
- [ ] Configured `spring.shell.history.name` if a stable filename is needed.
- [ ] Decided whether history should be persisted.
- [ ] Distinguished `spring.shell.history.enabled` from `spring.shell.command.history.enabled`.
- [ ] Verified `{userconfig}` and `UserConfigPathProvider`.
- [ ] Verified the environment variable if using `spring.shell.config.env`.
- [ ] Distinguished `spring.shell.config.location` from `spring.config.location`.
- [ ] Verified read/write permissions and retention policy for history.
- [ ] Ensured passwords or tokens are never written to command-line history.
- [ ] Reviewed history files before exporting or replaying with `script`.
- [ ] When using Spring Shell 4.x, verified JLine integration and new API packages.

## Key Takeaways

The working directory is the process's directory at launch and determines how relative paths are resolved. Spring Shell 3.3.x stores history by default in the working directory; the filename is derived from `spring.application.name` or defaults to `spring-shell.log`, which can be changed via `spring.shell.history.name`. Use `spring.shell.config.location` to choose the storage directory and `{userconfig}` to rely on `UserConfigPathProvider`. `spring.shell.history.enabled` controls file persistence; `spring.shell.command.history.enabled` controls displaying the command. History files can contain sensitive commands and can be exported as scripts, so protect file permissions and avoid passing secrets via arguments. When upgrading to Spring Shell 4.x, check JLine integration because core no longer depends on JLine by default.

## References

- [Spring Shell 3.3.4 — History](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/history.html): configuring history enable/disable, log filename, working directory, and `{userconfig}` placeholder.
- [Spring Shell 3.3.0 API — `UserConfigPathProvider`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/config/UserConfigPathProvider.html): interface providing user configuration path.
- [Spring Shell 3.3.0 API — `SpringShellProperties.Config`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/boot/SpringShellProperties.Config.html): `env` and `location` properties.
- [Spring Shell 3.3.0 API — `SpringShellProperties.History`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/boot/SpringShellProperties.History.html): history enable/disable and name properties.
- [Spring Shell 3.3.0 API — `History`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/commands/History.html): viewing or writing executed history to a file.
- [Spring Shell 3.3.0 API — `History.Command`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/commands/History.Command.html): how to disable the history command from the command registry.
- [Spring Boot 3.3 — Externalized Configuration](https://docs.spring.io/spring-boot/3.3/reference/features/external-config.html): application config file locations and the meaning of `spring.config.location`.
- [Spring Shell — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): JLine module changes, default console, and API package moves when upgrading.
- [Spring Shell 4.0.4 API — `UserConfigPathProvider`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/config/UserConfigPathProvider.html): provider package and interface in the 4.x line.
