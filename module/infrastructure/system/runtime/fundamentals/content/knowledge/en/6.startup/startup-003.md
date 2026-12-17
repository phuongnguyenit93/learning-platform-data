# Receiving Command-Line Arguments, Environment Variables, and Working Directory

When a program is launched, it receives an **initial context** supplied by the caller and the execution environment. That context may include command-line arguments, environment variables, the current working directory, input/output streams, access permissions, and other resources. Three components that commonly affect how an application interprets a launch request are **command-line arguments**, **environment variables**, and **current working directory**.

For example, the same executable file can process different input files depending on arguments, choose a server to connect to based on environment variables, and locate a configuration file relative to the working directory. Thus, two launches of the same program can produce different behavior even though the program code and executable file have not changed.

This lesson belongs to the **Startup** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime in this scope is the runtime of **programs and software in general**, not tied to a specific programming language. Examples use pseudocode and common operating system models; detailed argument-passing mechanics may differ by platform and launch mechanism.

## 1. What Is the Launch Context?

**Launch context** is the set of information and conditions established by the launcher for a program to begin operating. On general-purpose operating systems, three common channels are:

| Channel | Content | Question the program can answer |
| --- | --- | --- |
| **Command-line arguments** | List of arguments passed when requesting execution. | Which task should the program perform, on which data, and with which options? |
| **Environment variables** | Name-value pairs attached to the process's environment. | In which environment is the program running, which mode/config should it use, and where are services or libraries found? |
| **Current working directory** | Default directory used to resolve relative paths. | From where are relative paths interpreted? |

The three channels are related but **cannot fully substitute for one another**:

- Command-line arguments typically express the specific request of a single run.
- Environment variables typically pass configuration or deployment-environment information.
- The working directory defines the resolution context for relative paths; it is not itself an arbitrary configuration string.

In addition, a program may receive data via stdin, configuration files, host APIs, parameters supplied by a service manager, or network protocols. There is no universal rule that every application must use all three channels above.

## 2. The Caller Sets Up the Context Before the Program Starts

A program can be launched from a terminal, service manager, scheduled job, graphical interface, container, automation tool, or another program. The caller decides which information is passed and, in many cases, can choose the working directory.

```mermaid
flowchart TD
    A["Caller / launcher"] --> B["Choose program and arguments"]
    A --> C["Prepare process environment"]
    A --> D["Choose working directory"]
    B --> E["Request process creation / launch"]
    C --> E
    D --> E
    E --> F["OS / loader / host environment sets context"]
    F --> G["Initialization code and app logic start"]
    G --> H["Read, validate, and use launch context"]
```

The diagram depicts logical responsibilities. For a module running inside a host, the host can provide equivalent values without creating a separate process. For bare-metal firmware, initial parameters and configuration may come from memory regions, devices, or a bootloader.

It is important to distinguish **who sets the value** from **who interprets the value**. The caller may set `APP_MODE` to `production`, but the program itself decides what `APP_MODE` means. The operating system provides the data-passing mechanism; it does not inherently know how that option alters business logic.

## 3. Command-Line Arguments

### 3.1. Arguments Are Input Data for a Single Run

Command-line arguments are the parameters that the caller passes to the program when requesting execution. They are commonly used to specify:

- The task to perform, such as `report`, `convert`, `serve`.
- Input files or resources.
- Output paths.
- Operating modes such as `verbose`, `dry-run`, or `help`.
- Optional values such as record limit, network port, or format.

An illustrative command:

```text
data-tool report --input "monthly data.csv" --format json --limit 500
```

At the conceptual level, the program may receive the list:

```text
[
  "report",
  "--input",
  "monthly data.csv",
  "--format",
  "json",
  "--limit",
  "500"
]
```

This is the **argument list after splitting**, not the literal string typed into the terminal by the user. Quotation marks in the example command serve to group words into a single argument in shells supporting that rule; the quotation marks themselves are usually not passed as characters of the value.

### 3.2. Shell and Program Are Two Different Layers

When entering a command in a terminal, there are typically at least two steps:

1. **The shell or launcher processes the command expression:** word splitting, applying quoting/escaping rules, possibly expanding variables, wildcards, redirections, or pipelines.
2. **The program receives arguments:** the launch mechanism passes the argument values to the process or host environment; the program parses them according to its own conventions.

For example, quotation marks help pass a path containing a space as a single argument:

```text
--output "monthly report.csv"
```

If quotation marks are omitted in a shell that treats spaces as word boundaries, the program may receive two unintended arguments (`monthly` and `report.csv`) instead of one path. Quoting, escaping, wildcard expansion, and variable syntax **vary across shells and platforms**. Therefore, check the documentation of the actual shell when diagnosing command-input errors.

A notable platform difference:

- On Unix-like systems, process creation interfaces typically pass an array of separate argument strings to the process.
- On Windows, common process creation interfaces pass a single command-line string; how that string is turned into an argument list depends on the parsing rules of the runtime or the application itself.

Hence, one should not assume every program on every system receives the exact same initial representation. When using process creation APIs, prefer mechanisms that pass a **structured list of arguments** if the platform provides one, rather than concatenating a command string and asking a shell to re-parse it.

### 3.3. Common Argument Conventions

Operating systems do not mandate a single option format. Applications typically choose a convention and document it.

| Form | Example | Common meaning |
| --- | --- | --- |
| Positional argument | `report input.csv` | Value interpreted by position or order. |
| Flag option | `--verbose` | Toggles a behavior on/off. |
| Option with separate value | `--limit 500` | The following argument provides a value. |
| Option with attached value | `--limit=500` | Name and value reside in the same argument. |
| Short option | `-v` | Short alias, if defined by the application. |
| End-of-options marker | `--` | In many CLI conventions, subsequent arguments are treated as positional values even if starting with a hyphen. |

These forms are **common conventions**, not syntax automatically understood by every program. For example, the end-of-options marker only has meaning if the application's argument parser supports it.

### 3.4. Parsing and Validating Arguments

A program should parse arguments into a meaningful data structure, then validate them before starting main work:

```text
function parse_startup_arguments(arguments):
    options = parse_options(arguments)

    if options.help_requested:
        show_usage()
        return HELP_ONLY

    if options.input_path is missing:
        report_error("Missing input path")
        return INVALID_ARGUMENTS

    if options.limit is present:
        limit = parse_integer(options.limit)
        if limit is invalid or limit <= 0:
            report_error("Limit must be a positive integer")
            return INVALID_ARGUMENTS

    return VALIDATED_OPTIONS(options)
```

This example describes steps at the logical level, independent of any specific CLI parsing library. A good parser typically handles:

- Missing required options.
- Unsupported or misspelled options.
- Repeated options and value selection rules.
- Wrong-type, out-of-range, or malformed values.
- Conflicts between options.
- Help and version information.
- Paths containing spaces or special characters.

Argument errors should be detected early, clearly reporting which option has an issue and how to use it properly. Do not let the program proceed deep into processing before discovering an invalid configuration value that could have been checked at the very beginning.

### 3.5. Arguments Are Not Global Configuration Variables

Command-line arguments typically belong to a specific invocation. When a process spawns a child process, it can construct a new argument list for the child; the parent's arguments do not automatically become a shared configuration set for all other processes.

Arguments are also not inherently secret. They may appear in shell history, launcher logs, process information, or monitoring systems. Therefore **do not place passwords, tokens, or secret keys on the command line** if the environment can observe them. Use the platform's appropriate secret-delivery mechanisms.

## 4. Environment Variables

### 4.1. Environment Variables Are Name–Value Pairs

Environment variables are name–value data attached to a process's environment. Some illustrative names:

```text
APP_MODE=production
APP_LOG_LEVEL=info
APP_CONFIG_PATH=/srv/app/config/settings.json
HTTP_PROXY=http://proxy.example:8080
```

These examples only illustrate the form; meaning and support for each name depend on the application, libraries, operating system, and deployment environment.

Environment variables are commonly used to:

- Select an operating environment such as `development`, `test`, `staging`, or `production`.
- Adjust logging, timeouts, worker counts, or resource limits.
- Specify endpoints, proxies, locale, or search paths.
- Pass configuration information to child programs.
- Integrate with the deployment platform's configuration and secrets mechanisms.

Most process environment interfaces represent values as strings. If an application needs integers, booleans, lists, or durations, it must **parse and validate** those strings itself.

### 4.2. Environment Variables Are Inherited on Process Creation

In the common model, a child process receives an environment prepared by the caller, typically starting from the parent process's environment. The caller can add, override, or remove variables before launching.

```mermaid
flowchart TD
    A["Parent process environment"]
    A --> B["Launcher selects variables to keep"]
    B --> C["Add / override / remove variables"]
    D["Arguments and working directory"] --> E["Request child process launch"]
    C --> E
    E --> F["Child process receives environment at creation time"]
    F --> G["Application reads required variables"]
    F --> H["Child process can pass its own environment to subsequent processes"]
```

A child process's environment is typically a **snapshot established at launch time**, not an automatically synchronized channel with the parent process. If the child program modifies a variable in its own environment, that does not automatically change the parent's environment or already-running sibling processes.

Example:

1. A launcher sets `APP_MODE=test`.
2. The launcher creates a test process with the prepared environment.
3. The process reads `APP_MODE` and selects the test configuration.
4. If the process spawns another child process, it can forward, override, or remove this variable.

Inheritance is common behavior in process models, but callers can **intentionally create a clean environment** or pass only an allowed subset of variables.

### 4.3. Variable Names, Scope, and Values

Several differences to note:

- On many Unix-like systems, environment variable names are case-sensitive; `APP_MODE` and `app_mode` are two different names.
- On Windows, environment variable names are typically handled case-insensitively per platform rules.
- Uppercase names with underscores are a common convention, though not a strict requirement of every system.
- Environment values are typically strings; an empty string, a non-existent variable, and a value like `false` are cases the application must define clearly.
- Limits exist on environment size and representation depending on the platform; do not pass large data blocks via environment variables.

An application should clearly define when a variable **does not exist** versus when it **exists but is empty**. For example, omitting `APP_PORT` might use the default port, whereas an empty `APP_PORT` might be treated as a misconfiguration or have a specific documented meaning.

### 4.4. Reading and Validating Environment Variables

Pseudocode:

```text
function load_environment_settings(environment):
    mode = environment.get("APP_MODE", default="development")
    log_level = environment.get("APP_LOG_LEVEL", default="info")
    timeout_text = environment.get("APP_TIMEOUT_SECONDS", default="30")

    if mode not in supported_modes:
        report_error("Invalid APP_MODE")
        return INVALID_CONFIGURATION

    timeout = parse_positive_number(timeout_text)
    if timeout is invalid:
        report_error("Invalid APP_TIMEOUT_SECONDS")
        return INVALID_CONFIGURATION

    return Settings(mode, log_level, timeout)
```

Do not treat the mere existence of a variable as proof of a valid value. For instance, `"false"` is not an empty string; if a program simply checks "is there a non-empty value" to enable a feature, it can misinterpret it. Conversion rules for booleans, numbers, lists, and durations must be defined consistently.

### 4.5. Environment and Secrets

Environment variables are sometimes used to supply tokens, passwords, or access keys due to convenient integration with deployment systems. However, the process environment is not a secure secret store by default:

- Values can leak through debug logs, diagnostic pages, crash dumps, or process inspection tools depending on platform/permissions.
- Child processes can inherit variables containing secrets if the launcher passes the entire environment.
- Users with administrative or process-inspection privileges may be able to view part of the environment data.
- Secrets may persist longer than intended in processes or diagnostic records.

Therefore, pass only necessary variables, avoid logging the full environment, and use a secret manager or dedicated secret-delivery mechanism when supported by the platform. Also determine who is permitted to spawn processes with environments containing secrets.

## 5. Current Working Directory

### 5.1. The Working Directory Determines the Root of Relative Paths

The **current working directory (CWD)** is the process's current working directory in systems supporting this concept. When a program uses a relative path, the system or library usually resolves that path based on the CWD.

Example:

```text
Current working directory:
  /srv/jobs/daily

Relative path:
  input/orders.csv

Resolved path (conceptual):
  /srv/jobs/daily/input/orders.csv
```

An absolute path specifies a location directly under filesystem rules; a relative path needs a starting point. CWD is the common starting point for many file operation APIs.

**CWD is not by default the directory containing the executable file.** A program can be launched from a terminal in another directory, from a service manager with its own `WorkingDirectory`, or from a launcher that sets CWD per configuration.

### 5.2. CWD Is Usually Inherited or Specified by the Launcher

When creating a child process, the caller can typically choose a working directory for the new process; if unspecified, many environments use the caller's current directory via inheritance. Launchers and service managers can also set a dedicated CWD.

Examples:

| Launch method | CWD may be |
| --- | --- |
| User opens a terminal in `/home/user/project` and runs the program | `/home/user/project` |
| Scheduled job configured with run directory `/srv/worker` | `/srv/worker` |
| Service manager sets working directory to `/opt/service` | `/opt/service` |
| A parent process spawns a child process and picks a different directory | Directory specified by the parent |

These are examples of configuration, not mandatory defaults. Check the actual launcher configuration when a program looks up the wrong file.

### 5.3. CWD Differs from the Program's Location

An application may need to identify multiple path roots:

- **CWD:** where relative paths provided by the user or configuration are resolved.
- **Installation directory or executable location:** where the binary and some bundled assets reside.
- **User/system configuration directory:** where configuration is stored per platform policy.
- **Data directory:** where input files, output files, or business state are stored.
- **Temporary directory:** where temporary data is stored per system rules.

Do not use CWD as a way to infer all the locations above. For example, if a user runs `/opt/app/bin/tool` from `/tmp`, CWD may be `/tmp` while the executable is in `/opt/app/bin`.

If the program needs files bundled with the installation, use a platform-appropriate mechanism to locate the application or explicit configuration. If a user passes `input.csv`, they normally expect that path to be interpreted from the CWD they chose.

### 5.4. Changing CWD While the Program Is Running

Some environments allow a program to change its current working directory. In a multithreaded process, CWD is typically process-wide state and can affect other threads when they open relative paths.

This creates risks:

- One thread changes CWD while another thread is opening a relative file.
- A third-party library assumes CWD is stable.
- A task running concurrently accidentally uses a path based on the modified CWD.

In multithreaded applications, it is usually best to **set CWD before starting concurrent work and keep it stable**, or use absolute paths/directory handles and APIs that operate relative to an explicitly specified root directory. Exact methods depend on the operating system.

## 6. How Do the Three Channels Work Together?

Suppose a report export tool needs to receive an input file, select a format, and connect to a storage service. The caller can configure:

```text
Arguments:
  report
  --input
  data/today.csv
  --format
  json

Environment:
  APP_MODE=production
  APP_STORAGE_ENDPOINT=https://storage.example
  APP_LOG_LEVEL=info

Working directory:
  /srv/report-jobs
```

The program can interpret:

- `report` selects the task.
- `data/today.csv` is a relative path, resolved from `/srv/report-jobs`.
- `json` selects the report format.
- `APP_MODE` selects the production environment configuration set.
- `APP_STORAGE_ENDPOINT` specifies the target service.
- `APP_LOG_LEVEL` adjusts the log level.

If the launcher changes CWD to `/tmp`, the same argument `data/today.csv` may point to a different file or not exist. If the launcher omits `APP_STORAGE_ENDPOINT`, the application may use a default or report an error depending on the configuration contract. If the `format` argument changes, the output can change even if the environment and CWD stay the same.

Diagram:

```mermaid
flowchart TB
    A["Command-line arguments"] --> D["Parse request and options"]
    B["Environment variables"] --> E["Load environment-based config"]
    C["Current working directory"] --> F["Resolve relative paths"]
    D --> G["Effective configuration for the run"]
    E --> G
    F --> G
    G --> H["Validate inputs and dependencies"]
    H --> I["Start application work"]
```

Not every application merges all three channels into one configuration object. The diagram shows a common design pattern: read each source, validate, and produce an **effective configuration** before starting main work.

## 7. Configuration Precedence Rules Must Be Defined by the Application

When the same setting appears in multiple places, the application must specify which source takes precedence. A common convention is:

```text
Default values
    < Configuration file
    < Environment variables
    < Command-line arguments
```

Under this convention, run-specific arguments override general configuration; environment variables override values in the configuration file; default values are used when no source provides one.

This is **not an OS-mandated order**. An application can choose a different order, or allow certain settings to be declared via only one channel. Rules must be documented to avoid cases where an operator changes a variable yet the program continues using a value from a higher-precedence source.

Pseudocode example:

```text
function resolve_setting(name, defaults, file_config, environment, cli):
    if cli contains name:
        return cli[name]
    if environment contains mapped_environment_name(name):
        return environment[mapped_environment_name(name)]
    if file_config contains name:
        return file_config[name]
    return defaults[name]
```

When merging configuration from multiple sources, distinguish between:

- Undeclared value.
- Declared empty value.
- Declared malformed value.
- Valid value overridden by a higher-precedence source.
- Value intentionally set to disable a feature.

Do not silently fall back to defaults when a critical variable is declared but malformed; that can mask production configuration errors.

## 8. Paths and Working Directory: Common Failures

### 8.1. Succeeds from Terminal but Fails via Service Manager

When run manually, the terminal may be in the project directory where `config/app.json` exists. When run as a service, CWD may be another system directory. If the program opens `config/app.json` with a relative path, it will look in a different location.

Remediation steps:

1. Log the actual CWD at startup.
2. Check whether the launcher sets a working directory.
3. Determine whether the configuration file is expected relative to CWD or the installation directory.
4. If the path must be stable, configure it explicitly or build it from a known root.

### 8.2. Paths Containing Spaces or Special Characters

A path containing spaces must be passed as **a single argument**. Quoting depends on the shell; if spawning a process from another program, use a structured argument-passing API rather than concatenating a shell command string.

Do not manually split or slice path strings on spaces. A path value is a data argument, not arbitrary text to split.

### 8.3. Relative Paths and Untrusted Paths

Relative paths can escape the intended directory via components like `../` on systems supporting that syntax. If an application is only allowed to read/write within a root directory, merely checking whether the string starts with the root directory name is insufficient: consider path normalization, symbolic links, mounts, and platform-specific race conditions.

When handling user-specified files:

- Clearly define whether relative paths are based on CWD or an application root directory.
- Validate permissions and access scope at the actual operation.
- Avoid assuming that string concatenation of root directory and filename always yields a safe path.
- Use platform-appropriate file APIs if access must be confined to a directory.

## 9. Designing a Clear Launch Interface

An easily operable program should specify the three channels by principle:

**Command-line arguments for run intent.** Choices such as task, input file, format, or dry-run mode usually belong here. Help output should state names, types, default values, and examples.

**Environment variables for deployment-environment configuration.** Examples include endpoints, log level, worker limits, or operating mode. Provide a list of supported variable names and type-conversion rules.

**CWD for relative path context.** Documentation should state clearly whether input/output paths are interpreted from CWD, the installation directory, or a configured root directory.

Additionally, specify:

- Behavior when values are missing or empty.
- Precedence rules when configuration sources overlap.
- Error reporting and exit status on launch failure.
- Which values are forwarded to child processes.
- Which sensitive variables must never be logged or inherited.
- How behavior differs across terminals, service managers, containers, and host environments.

## 10. Security and Reliability of the Launch Context

The launch context can come from users, deployment pipelines, scheduled jobs, or a parent process. Not every received value should be trusted.

### 10.1. Validate Inputs Before Use

Arguments and environment variables must be validated for type, range, and relationships among values. A network port must be within valid bounds; a timeout must be positive and bounded; a mode name must belong to the supported list. CWD and input paths must also match permissions and resource scope.

### 10.2. Avoid String Concatenation into Shell Commands

If a program needs to launch a child program, directly concatenating untrusted data into a shell command string can cause the data to be interpreted as control syntax. Prefer process creation APIs that accept the program path and argument list separately, while controlling the passed environment and CWD.

### 10.3. Limit the Inherited Environment

Not every parent process variable needs to be passed to child processes. A minimal environment reduces accidental dependencies and limits secret exposure. When creating a child process, explicitly decide which variables are inherited, overridden, or removed.

### 10.4. Do Not Mechanically Log All Configuration

Logging configuration values is helpful for diagnostics, but can expose tokens, passwords, user info, or internal data. Log the source name and loaded status; mask or omit sensitive values.

## 11. Example: Launching the Same Program in Three Environments

Suppose there is a queue-processing worker. The same artifact can be launched in three ways:

| Environment | Arguments | Environment variables | CWD |
| --- | --- | --- | --- |
| Developer terminal | `worker --queue local` | `APP_MODE=development` | Project directory |
| Service manager | `worker --queue orders` | `APP_MODE=production`, admin-configured endpoints | Deployment directory |
| Container | `worker --queue orders` | Variables declared in container config | Working directory in image or set by container runtime |

Differences can change:

- The queue source the worker connects to.
- Which configuration files and log paths are found.
- Log level, timeouts, or worker count.
- Read/write permissions and resources visible to the process.

If a program only runs properly in a developer's terminal, do not rush to conclude the binaries differ. Compare **actual received arguments, the set of environment variables, CWD, permissions, and visible resources** between the two launches.

### 11.1. Record Sheet for Incident Reproduction

When a run needs to be reproduced, non-sensitive information can be recorded:

| Information | Example record |
| --- | --- |
| Artifact version | `worker 2.4.1` |
| Launch source | Service manager |
| Normalized arguments | `--queue orders, --max-items 200` |
| CWD | `/srv/worker` |
| Relevant environment variable names | `APP_MODE, APP_LOG_LEVEL, APP_ENDPOINT` |
| Effective configuration values | `mode=production, log_level=info` |
| Validation status | Valid / missing / malformed |
| Startup timing and outcome | Ready after a period; or error at a specific step |

Do not include secret values in the record. If a secret must be cross-referenced, record only a version identifier or secret source safely according to system practice.

## 12. Diagnostic Procedure When a Program Launches Incorrectly

When a program fails to receive the right configuration or cannot locate data, check in order:

1. **Verify the artifact and launch command.** Is it the right program, version, parameters, and launcher?
2. **Verify arguments after splitting.** How many arguments did the program actually receive, and what is each argument's value? Are there quoting or shell expansion issues?
3. **Verify the process environment.** Do required variables exist with the right names, values, and casing rules?
4. **Verify CWD.** What is the actual working directory? Where do relative paths resolve?
5. **Verify precedence rules.** Is the value overridden by CLI, environment, config file, or defaults?
6. **Verify permissions and dependencies.** Does the process have read/write access and access to required resources?
7. **Verify post-initialization state.** Did the program report ready? Did the error occur before or after starting processing?

| Symptom | Possibilities to check |
| --- | --- |
| Option treated as missing despite being typed | Shell quoting, argument splitting, launcher dropping values. |
| Path with spaces split in two | Quoting/escaping or process creation API. |
| Works manually but fails as a service | CWD, environment, permissions, process user, launcher config. |
| Application uses wrong endpoint | Missing/misnamed environment variable, value overridden by higher-precedence source. |
| Configuration file not found | Unexpected CWD, confusing CWD with executable/config directory. |
| Child process lacks configuration | Launcher creates clean environment or fails to pass needed variables. |
| Error occurs on only one OS | Differences in shell rules, command-line parsing, variable naming, paths, or permissions. |

In diagnostic logs, record **normalized values with sensitive data masked**, rather than dumping the entire process environment or full command line if they might contain secrets.

## 13. Common Misconceptions

**"Command-line arguments are a single string that the program always receives verbatim."** No. Passing and splitting differ by OS, runtime, shell, and launcher. Applications typically work with already-split arguments.

**"Quotation marks are passed literally into the value."** Shells typically use quotes to group/preserve an argument and strip the quotes when passing; details depend on the shell and launch method.

**"Environment variables are automatically synchronized system-wide configuration."** No. They belong to a process's environment and are typically prepared/inherited at process creation. Changes in a child process do not automatically update the parent.

**"Every operating system has case-sensitive environment variable names."** No. Rules differ by platform.

**"CWD is always the directory containing the executable."** No. CWD is usually chosen by the terminal, launcher, or caller and can be completely different from the executable's location.

**"Relative paths are always based on the project directory."** No. They depend on API rules and current context; many systems use CWD.

**"Changing CWD affects only the currently running function."** No. On many systems, CWD is process-wide state; changing it can affect other threads using relative paths.

**"You can log the entire launch context for easy debugging."** You should not. Arguments and environment variables can contain secrets or sensitive information.

## 14. Self-Check Questions

**Scenario 1.** A program is run from a terminal in `/home/user/project`, while the executable resides in `/opt/tools/bin`. From where is the path `data/input.csv` interpreted?

Typically, it is resolved from **CWD** `/home/user/project`, if the program uses standard file APIs with relative paths. The executable's location does not determine the root of that path.

**Scenario 2.** A parent process sets `APP_MODE=test`, then spawns a child process. The child process changes `APP_MODE=production`. Does the parent's environment automatically change?

No. A child process typically works with its own environment prepared at launch. Changes in the child do not propagate back to the parent.

**Scenario 3.** A program receives `--timeout 30` and variable `APP_TIMEOUT=10`. Which value is used?

This cannot be concluded without knowing **the application's configuration precedence rules**. If CLI takes precedence over environment, the value is 30; if rules differ, the result differs.

**Scenario 4.** Running in a terminal succeeds, while running via a service manager reports a relative file not found. What needs to be compared?

First compare **actual CWD**, then check permissions, environment variables, and launcher configuration. The service manager may run with a different working directory than the terminal.

**Scenario 5.** A program spawns a child process by concatenating a command string containing user data and invoking a shell. What risk must be considered?

The data may be interpreted as shell syntax rather than an argument value. Use a process creation API that accepts a separate argument list and controls environment/CWD.

## Summary

Command-line arguments, environment variables, and working directory are three vital parts of the **launch context**. Arguments convey the intent of the run; environment variables provide per-process configuration data; CWD defines the starting point for relative paths. The caller typically sets them before application code starts, while the program must parse, validate, and interpret them according to its own contract.

For reliable startup, one must understand **how the shell/launcher passes arguments, how environments are inherited and overridden, where relative paths are resolved from, which configuration source takes precedence, and which data must be protected**. When a program behaves differently across a terminal, service manager, container, or another machine, comparing these three components along with permissions and dependencies usually isolates the root cause quickly.
