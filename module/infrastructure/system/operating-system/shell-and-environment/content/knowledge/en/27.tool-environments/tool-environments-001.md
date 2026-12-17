# Tool Configuration via Arguments, Environment Variables, and Files

A command-line tool can receive the same option through multiple paths: a user types `--timeout 30` at runtime, the process receives `TOOL_TIMEOUT_SECONDS=30` from the environment, or the tool reads `timeout_seconds = 30` from a configuration file. All three provide **configuration data**, yet they differ in when they take effect, their scope of impact, persistence, access permissions, security, and override behavior. Without distinguishing these sources, a command can behave differently on a laptop, an IDE integrated terminal, a container, CI, and a Windows service even when the command looks identical.

This lesson belongs to the **Tool Environments** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module focuses on mastering shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing scripts, processes, and `PATH`; and distinguishing Bash from PowerShell for safe, verifiable automation. The focus of this lesson is **how to choose, combine, and verify a tool's configuration**, rather than the syntax specific to a single product.

**After this lesson, you will be able to:**

- Distinguish **command-line arguments/options**, **environment variables**, and **configuration files** by where they are stored and when they are read.
- Read a tool's documentation to identify **option names, default values, precedence order, and override capabilities** instead of applying a guessed generic order.
- Design precedence rules with verifiable examples and properly handle **missing value, empty string, and valid value** states.
- Use appropriate quoting and argument boundaries in Bash, PowerShell, and CMD to preserve data intact.
- Explain why a child process inherits the environment but does not automatically read profiles or User/Machine configurations the way you might expect.
- Choose formats, locations, permissions, and validation mechanisms for configuration files.
- Avoid putting tokens/passwords into command history, process arguments, logs, or unprotected configuration files.
- Test configuration using scripts that **only print verified state**, without making system changes.
- Diagnose situations such as "set the right variable yet the tool does not pick it up," "the flag has no effect," or "CI runs differently from local."

## 1. How Are the Three Configuration Sources Used?

| Source | Example | Passed via | Typical lifetime |
| --- | --- | --- | --- |
| Argument/flag | `mytool --mode summary` | Argument list when creating the process | Tied to a single invocation |
| Environment variable | `TOOL_MODE=summary` | Process environment block | Per process and subsequently spawned children, depending on the launcher |
| Configuration file | `mode = "summary"` | Content on the filesystem or another config source | Can persist across multiple runs |
| Built-in default | `mode = "summary"` in code | Value inside the program | Follows the tool's version/policy |

The first three sources can carry the **same business meaning** without being synonymous. A file containing `TOOL_MODE=summary` does not automatically become an environment variable; an environment variable named `TOOL_MODE` does not make every tool automatically read it. Only a **tool with logic to recognize and decode that source** applies the value.

### 1.1. Data Flow When a Tool Starts

~~~text
User / shell / task runner
          |
          +-- Command arguments ------+
          |                           |
          +-- Process environment ----+--> Application configuration loader
          |                           |           |
          +-- Config file path -------+           v
          |                               Parse -> merge -> validate
          +-- Defaults / built-in ----------------|
                                                  v
                                          Effective configuration
                                                  |
                                                  v
                                          Execute the operation
~~~

A sound model is for the tool to **collect sources**, **merge according to the contract**, **validate types/values**, and only then perform I/O. A source read later does not automatically have higher priority: precedence order is an explicit decision of the tool.

### 1.2. "Configuration" Differs from "Permissions"

`TOOL_OUTPUT_DIR=C:\Reports` or `--config /etc/mytool/config.toml` are strings indicating locations. They **do not grant permissions** to the process. Read access to configuration files and write access to outputs still depend on the identity/token, ACLs, owner, filesystem, and operating system policy.

### 1.3. Configuration Can Have More Than Three Layers

Real-world tools may read a system-wide file, a user file, a project file, configuration from a service manager, a secret store, remote configuration, or parameters passed by a build tool through a wrapper. This lesson centers on the three fundamental sources; in real deployments, you must **map out every layer actually present**.

## 2. Why Do Tools Support Multiple Sources?

The three sources address three distinct needs:

- **Flags/arguments:** intentional overrides for a specific command, easy to see in scripts and easy to reproduce if they contain no secrets.
- **Environment:** supplying parameters to multiple child processes, well suited for CI, containers, launchers, or applications running within a session.
- **Files:** storing long, structured configuration sets that can be reviewed, versioned, or distributed to a team through a workflow.
- **Defaults:** keeping commands short when most users accept standard behavior.

Example of a report-processing tool configured per environment:

~~~text
Built-in defaults: mode=summary, timeout=30
Project file:      mode=verbose, timeout=60
CI environment:    TOOL_TIMEOUT_SECONDS=20
One invocation:    --mode summary

Effective values (IF the tool specifies CLI > env > file > defaults):
    mode=summary
    timeout=20
~~~

This is an **illustrative design assumption**. Another tool might place environment above flags, or disallow overriding certain fields. Read the documentation and run concrete tests before making assertions.

### 2.1. "One Command Works" Is Not Enough

A script may work in the current terminal because the shell profile added `PATH`, `TOOL_HOME`, or `TOOL_MODE`. In CI, the launcher does not run that profile and the tool may use different defaults. For a workflow to be reproducible, you must **specify exactly which source supplies each value**.

### 2.2. Avoid Unintentional Configuration Duplication Across Multiple Places

If a user sets a timeout in CLI, environment, and a file without knowing which value wins, changes may appear to have no effect. A well-designed system should report the **effective source** when asked to diagnose, without exposing secrets.

## 3. Start from the Configuration Contract, Not from Shell Syntax

Before writing scripts, determine which keys the tool's configuration consists of, their types, and their constraints. Consider a demo tool that **only displays configuration** without touching data:

| Effective key | Default | Flag | Env | File | Type/valid domain |
| --- | --- | --- | --- | --- | --- |
| `mode` | `summary` | `--mode` | `TOOL_MODE` | `MODE` | `summary` or `verbose` |
| `timeout_seconds` | `30` | `--timeout` | `TOOL_TIMEOUT_SECONDS` | `TIMEOUT_SECONDS` | Integer from 1 to 100 |
| `config_path` | None | `--config` | Not applicable in demo | Does not self-reference | Readable file path |

Demo rules:

1. If no source sets `mode` or `timeout_seconds`, use the default.
2. If `--config` is provided, read the file according to the simple grammar specified in the hands-on section.
3. For each key, **CLI beats environment, environment beats file, and file beats default**.
4. A key that is provided but empty or malformed is an **error**, not silently treated as unprovided.
5. A file containing unknown keys or duplicate keys is rejected in the demo.
6. After merging, validate the **effective values** before running any business logic.
7. `value + source` of **non-sensitive fields** may be printed for verification.

### 3.1. The Contract Must Specify Data Types Explicitly

CLI arguments, environment variables, and most file values start as text. For example, `'false'`, `'0'`, `''`, and **absent key** are distinct cases; you should not rely on a single truthiness expression to decide everything.

### 3.2. The Contract Must Specify Error Behavior

Example:

| Error | Demo policy |
| --- | --- |
| Unknown flag | Usage message, exit code 2 |
| Flag requires value but missing | Error message, exit code 2 |
| Config file unreadable | Error message, exit code 2 |
| Unknown or duplicate config key | Error message, exit code 2 |
| Invalid `timeout` value | Error message, exit code 2 |
| Valid config | Print demo state, exit code 0 |

These are conventions of the demo application, not standard error codes for every tool.

## 4. Arguments and Flags: Configuration Bound to a Single Invocation

Tools commonly support the following syntax patterns, though **not every tool supports all of them**:

~~~text
mytool --mode verbose
mytool --mode=verbose
mytool -m verbose
mytool --timeout 30
mytool --config ./settings.conf
~~~

An **option** consists of a name and a value when needed, whereas a **positional argument** is typically interpreted by position. Both are part of the interface defined by the tool itself.

### 4.1. Do Not Assume Every Tool Accepts `=`

`--timeout 30` and `--timeout=30` may be equivalent in one parser yet behave differently in another. Do not arbitrarily insert `=` or switch to a short flag unless the documentation guarantees it.

### 4.2. `--` Is a Common Convention, Not Mandatory for Every Tool

Many CLIs use `--` to end the options section:

~~~bash
mytool --mode summary -- "-filename.txt"
~~~

If the tool follows this convention, `-filename.txt` becomes a positional argument instead of a flag. However, you must read the tool's own help/reference to know whether `--` is supported.

### 4.3. A Repeated Flag Can Behave in Several Ways

For example, `--include a --include b` may accumulate a list, use the last value, or report an error. With `--mode summary --mode verbose`, there is no universal rule forcing every parser to take `verbose`. Repeated fields must be documented in the contract.

### 4.4. Help and Version Should Not Depend on Complex Configuration

In user-friendly tools, `--help` and `--version` can typically run even when the config file is broken. If displaying help also requires reading secrets/config first, UX and recovery when configuration is invalid suffer. This is a design recommendation, not a rule across every application.

## 5. Quoting and Argument Boundaries in the Shell

The shell turns the text a user types into tokens/arguments sent to a process. How you write it determines whether the tool receives **one value containing spaces** or multiple separate values.

### 5.1. Bash

~~~bash
# Two arguments: option name and a single string value containing spaces.
mytool --config "./my configs/settings.conf"

# Use an array to preserve individual argument boundaries.
args=(--mode summary --config "./my configs/settings.conf")
mytool "${args[@]}"
~~~

In Bash, `"$var"` preserves one argument; `"${args[@]}"` keeps each array element as a separate argument. Unquoted expansions are subject to word splitting and pathname expansion; do not build a command as a single string and pass it to `eval`.

### 5.2. PowerShell

~~~powershell
# A quoted string is a single argument:
mytool --config './my configs/settings.conf'

# Simple argument array without Invoke-Expression:
$toolArgs = @('--mode', 'summary', '--config', './my configs/settings.conf')
& mytool @toolArgs
~~~

PowerShell has different native argument-passing semantics across versions and platforms, especially with empty arguments and embedded quotes. When a script must support both Windows PowerShell 5.1 and PowerShell 7+, test **what the actual process receives**, rather than just looking at how a string renders.

### 5.3. CMD

~~~bat
rem Quote paths containing spaces:
mytool --config "C:\My Configs\settings.conf"

rem In batch, %~1 strips surrounding quotes according to batch syntax.
rem However, do not treat %~1 as safe validation for arbitrary input.
~~~

CMD has `%VAR%` expansion phases, delayed `!VAR!` expansion, and characters `^`, `&`, `|`, `<`, and `>`. Quoting a path alone does not automatically prevent all injection cases, especially when building commands from untrusted data.

### 5.4. Do Not Use the Shell to Re-Parse Input Data

~~~bash
# DO NOT do this with input controlled by others:
# eval "mytool $user_args"
~~~

~~~powershell
# DO NOT concatenate input into source code:
# Invoke-Expression "mytool $userArgs"
~~~

Use **argument arrays**, a schema-backed parser, and process-launcher APIs that separate the command from its arguments. Arguments are data, not a shell code snippet to be executed again.

## 6. Environment Variables: Configuration That Follows the Process

An environment variable is a **name/value** pair in a process's environment. A program only receives a value if the launcher provides it and the program **reads the exact variable name** specified by the contract.

For example, the demo tool reads `TOOL_MODE` and `TOOL_TIMEOUT_SECONDS`. If the caller sets `MYTOOL_MODE` instead of `TOOL_MODE`, the program does not "guess" that the two names are equivalent.

### 6.1. The Environment Is Not a Live-Synced Shared Config Store

~~~text
Launcher / terminal (E0)
       |
       +-- child A created at T0 -> environment snapshot from E0
       |
       +-- launcher modifies TOOL_MODE to E1 at T1
       |
       +-- child B created at T2 -> typically receives E1

Already-running Child A does not automatically switch to E1.
Child A modifying its own environment does not update the launcher.
~~~

Some launchers may replace or strip the environment when spawning a child. OS mechanisms also differ across Windows, POSIX, and other runtimes; the **typical model is inheriting a copy at creation time**, not sharing a continuously synchronized dictionary.

### 6.2. Environment Variables Only Hold Strings, Without Built-In Types

~~~text
TOOL_TIMEOUT_SECONDS=30
TOOL_VERBOSE=false
TOOL_TAGS=alpha,beta
~~~

These are three strings; the tool must parse numbers, booleans, and lists according to its schema. In particular, `false` is non-empty text: in many languages, checking "non-empty string" is not equivalent to boolean false.

### 6.3. A Variable Can Be "Set but Empty"

You must distinguish:

1. **Absent:** the process does not have the key.
2. **Present-empty:** the key exists, and its value is the empty string.
3. **Present-nonempty:** the key has a non-empty value.

The demo tool treats `TOOL_MODE=""` as a **configuration error**. Other tools may use an empty string to disable a feature or clear a value from a file. The rule must be documented; do not silently "fall back to default" when a value is invalid.

## 7. Bash: Shell Variables and Exported Environment

In Bash, a variable created by assignment is not necessarily present in the environment of an external child:

~~~bash
TOOL_MODE=verbose
printf 'Shell variable: %s\n' "$TOOL_MODE"

# Export so subsequently spawned children can receive it:
export TOOL_MODE
mytool
~~~

`export` marks a variable name to be placed into the environment of child commands/processes within the Bash context. It does not persist system configuration and does not modify another already-running Bash session.

### 7.1. Setting for a Single Invocation Only

~~~bash
TOOL_MODE=verbose TOOL_TIMEOUT_SECONDS=20 mytool --mode summary
~~~

In this example invoking an external executable, the two preceding assignments supply the environment only for that invocation under shell semantics. If the tool follows the **CLI > env** rule, effective `mode` is `summary`, while timeout is 20.

### 7.2. Using a Subshell to Scope Changes

~~~bash
(
  export TOOL_MODE=verbose
  export TOOL_TIMEOUT_SECONDS=20
  mytool
)

# After the subshell, the parent Bash shell's variables remain as before.
~~~

Parentheses `(...)` in Bash create a subshell context; **do not confuse** this with CMD's `(...)` command grouping. Bash child shells and subshells have their own rules, but the goal here is to limit the scope of assignments.

### 7.3. Do Not Automatically `source` Untrusted Configuration Files

~~~bash
# Do not use on untrusted pure-data configuration files:
# source ./tool.conf
# . ./tool.conf
~~~

`source`/`.` executes Bash syntax in the **current shell**, rather than merely reading key/value pairs. A line containing command substitution, redirection, or unintended commands will execute with the shell's privileges. For data configuration files, use a data parser with allowlisting/validation.

### 7.4. Unset vs. Empty String in Bash

~~~bash
unset TOOL_MODE
printf 'Is set? %s\n' "${TOOL_MODE+x}"

TOOL_MODE=''
printf 'Is set? %s\n' "${TOOL_MODE+x}"
~~~

When `TOOL_MODE` is unset, `${TOOL_MODE+x}` evaluates to the empty string; when the variable is set even to an empty value, the expression evaluates to `x`. This checks **presence**, unlike `-n "$TOOL_MODE"`.

## 8. PowerShell: `$env:` and the Environment Provider

In PowerShell, the assignment:

~~~powershell
$env:TOOL_MODE = 'verbose'
$env:TOOL_TIMEOUT_SECONDS = '20'

& mytool --mode summary
~~~

modifies the **Process environment** of the running PowerShell process; native commands spawned afterward typically inherit this value. `$TOOL_MODE` is a separate PowerShell variable, **not synonymous** with `$env:TOOL_MODE`.

### 8.1. Checking via the Provider Without Printing Values

~~~powershell
Test-Path -LiteralPath 'Env:TOOL_MODE'
Get-Item -LiteralPath 'Env:TOOL_MODE' -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty Name
~~~

`Env:` is PowerShell's PSDrive for the Environment provider. These commands read **Process scope**, and do not automatically inspect Windows User/Machine persistent registry entries.

### 8.2. Creating a Scoped Environment for a Child in PowerShell

One way to avoid leaving persistent changes in the current session is to capture the old value, modify Process in `try`, and restore it in `finally`:

~~~powershell
$name = 'TOOL_MODE'
$path = 'Env:' + $name
$hadValue = Test-Path -LiteralPath $path

$old = if ($hadValue) {
    (Get-Item -LiteralPath $path).Value
}
else {
    $null
}

try {
    $env:TOOL_MODE = 'verbose'

    # Demo only displays; can be replaced with a trusted native executable.
    "One-run TOOL_MODE is $env:TOOL_MODE"
}
finally {
    if ($hadValue) {
        $env:TOOL_MODE = $old
    }
    else {
        Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue
    }
}
~~~

In PowerShell 7.5+, an environment variable can exist with an empty value; older PowerShell versions behave differently when assigning an empty string. If you need to distinguish all three absent/empty/nonempty states, test on the actual runtime and choose the appropriate restore approach.

### 8.3. Invoking a Native Program with an Argument Array

~~~powershell
$arguments = @('--mode', 'summary', '--timeout', '20')
& mytool @arguments
~~~

Do not concatenate `$arguments` into a source string and call `Invoke-Expression`. When using a launcher/API instead of `&`, check how environment and argument lists are passed, especially on Windows PowerShell 5.1.

### 8.4. Saving User/Machine on Windows Is a Separate Step

~~~powershell
# ILLUSTRATES persistent config API ONLY, DO NOT run in lab:
# [Environment]::SetEnvironmentVariable(
#     'TOOL_MODE', 'verbose', 'User'
# )
~~~

Saved User/Machine entries on Windows do not automatically push values into already-running processes. Existing terminals, IDEs, or runners may still hold an earlier environment snapshot.

## 9. CMD and Batch: `SET`, `SETLOCAL`, `SETX`

CMD has its own environment syntax:

~~~bat
rem Modifies only the current CMD environment:
set "TOOL_MODE=verbose"
set "TOOL_TIMEOUT_SECONDS=20"

rem Child tools launched from CMD typically inherit.
mytool --mode summary
~~~

`set "NAME=value"` helps prevent accidental trailing spaces at the end of an assignment. A batch file that wants to avoid altering the caller CMD's environment can use:

~~~bat
@echo off
setlocal
set "TOOL_MODE=verbose"
rem mytool --mode summary
endlocal
~~~

### 9.1. `SETX` Is Not Equivalent to `SET`

`setx TOOL_MODE verbose` on Windows is used to save persistent environment configuration for future processes in the appropriate scope, and **does not directly modify the running CMD's environment**. `setx` also has limitations and quirks regarding `PATH` handling, variable expansion, and length that must be reviewed carefully.

This lesson **does not require running `setx`**. When a tool fails to read a variable in the current terminal, editing the registry again may not help and can easily create lingering misconfigurations.

### 9.2. Percent Expansion and Command Blocks in CMD

~~~bat
@echo off
set "TOOL_MODE=summary"
(
    set "TOOL_MODE=verbose"
    echo Current: %TOOL_MODE%
)
~~~

`%TOOL_MODE%` inside the `(...)` block can be expanded **before** the `set` command inside executes. Delayed expansion `!TOOL_MODE!` can help in appropriate cases, though enabling it can also alter data containing `!`. Do not memorize a syntax and apply it without checking the input.

### 9.3. Do Not Use PowerShell's `ENV:` as CMD Syntax

PowerShell: `$env:TOOL_MODE`. CMD: `%TOOL_MODE%`. Bash: `$TOOL_MODE` or `${TOOL_MODE}`. All three refer to the environment, but **each shell has its own parser**.

## 10. Differences Across Windows, Linux/macOS, and Tool Environments

| Property | Windows | Linux/macOS |
| --- | --- | --- |
| Env name case sensitivity | Typically **case-insensitive** | Typically **case-sensitive** |
| Common PATH name | `Path`/`PATH` | `PATH` |
| PATH entry separator | `;` | `:` |
| User/Machine persistent env | Windows Registry/Settings/API | Startup/session/service config, not Windows registry |
| Common shells | CMD, PowerShell | Bash/zsh, and PowerShell if installed |
| Home/config directory | `APPDATA`, `LOCALAPPDATA`, user profile... | `HOME`, XDG directories, app-specific conventions |

There is no universal rule guaranteeing every tool on Windows reads `%APPDATA%` or every tool on Linux uses XDG. Each tool's contract and version are the authoritative source.

### 10.1. `PATH` Is Not a Permission Switch

A tool executable appearing in `PATH` only helps the shell **locate** it according to search order; it does not guarantee the exact expected version exists, that the OS permits execution, or that the binary is trustworthy. If a command runs in an elevated process, a `PATH` pointing to a directory writable by an untrusted party is also an arbitrary code execution risk.

### 10.2. `HOME`/`USERPROFILE` Is Not a Security Identity

Changing `HOME`, `USERPROFILE`, or `USERNAME` alters text in the environment, and **does not change the UID or Windows access token**. A tool using these variables to determine a config file path must still check read/write permissions on the actual path.

### 10.3. WSL, Containers, and CI Are Distinct Process Environments

Bash inside WSL does not automatically use the exact same Windows environment/registry as a PowerShell process; containers have their own environment provided by the runtime/orchestrator, and CI has its own runner/agent account and startup rules. Do not infer "same laptop" means those processes share the same configuration.

## 11. Configuration Files: Data Stored Independently of Invocation

When there are many options or when the same configuration set must be shared, a file is usually clearer than a long command line or dozens of environment variables.

~~~text
myproject/
  config/
    tool.conf
  scripts/
    run-report.sh
~~~

A demo file following the `KEY=VALUE` grammar (explained in section 20) may contain:

~~~text
# tool.conf — data file, NOT a Bash script
MODE=verbose
TIMEOUT_SECONDS=45
~~~

Only when `mytool` is designed to read this format does it know what `MODE` means. Naming a file `tool.conf` does not cause the shell to load it automatically; CMD, Bash, and PowerShell do not parse that file by default on startup.

### 11.1. Do Not Confuse Config Files with Scripts

- **Config file:** data for a tool parser to read and validate.
- **Shell script:** code executed by a shell.
- **Dotenv file:** a data convention typically having `KEY=value` lines, though grammar and loading behavior depend on the tool.
- **PowerShell profile, Bash rc/profile:** startup scripts that can execute commands, not "pure-data config files."

A file named `.env` does not automatically add values to the environment unless the application or launcher supports loading it. Running `source .env` in Bash on an untrusted file can **execute code**.

## 12. Common Configuration Formats

| Format | Example | Strengths | Points to verify |
| --- | --- | --- | --- |
| JSON | `{"mode":"summary"}` | Typed data, ubiquitous parsers | Does not support comments in standard JSON |
| TOML | `mode = "summary"` | Readable, typed with tables | Parser/version, duplicate keys |
| YAML | `mode: summary` | Nested structures | Scalar rules, aliases, parser/schema |
| INI | `mode=summary` | Simple key/value pairs | No single universal INI grammar |
| Dotenv-style | `TOOL_MODE=summary` | Convenient for loading into env per tool | Escaping, quotes, multiline, substitution depend on loader |
| Custom format | `MODE=summary` | Tight control over small schema | Must define a strict grammar |

### 12.1. Same Meaning, Multiple Representations

JSON:

~~~json
{
  "mode": "verbose",
  "timeout_seconds": 45
}
~~~

TOML:

~~~toml
mode = "verbose"
timeout_seconds = 45
~~~

YAML:

~~~yaml
mode: verbose
timeout_seconds: 45
~~~

Lesson demo format:

~~~text
MODE=verbose
TIMEOUT_SECONDS=45
~~~

**Never use a parser for one format to parse another.** A JSON number has a numeric type after parsing; `TIMEOUT_SECONDS=45` in a line-based format starts as the text `'45'` and only becomes a number after validation.

### 12.2. Are Comments, Duplicate Keys, and Ordering Universal Rules?

No. One parser may forbid duplicate keys while another takes the last value; some parsers allow comments while others do not. A project should specify **duplicate keys are an error** to avoid ambiguity. Do not rely on accidental behavior of whichever library happens to be installed.

### 12.3. Encoding and Line Endings

Files may be UTF-8, UTF-8 with BOM, UTF-16, or another encoding, and use LF or CRLF. A line-by-line Bash parser may need to strip a trailing `\r` from CRLF files; a PowerShell reader may have different encoding defaults across versions. **Declare the encoding and test on target OSes**; do not treat misread bytes as valid config values.

## 13. Where Are Configuration Files Searched?

Tools typically search across several path layers, though the order has no universal standard. For example:

- `--config /path/to/file`: explicit path supplied by the caller.
- `./tool.conf`: file relative to the process's current working directory.
- User config: `~/.config/mytool/config.toml` in environments following XDG conventions.
- Windows user config: appropriate directory based on `APPDATA` or `LOCALAPPDATA`.
- System-level config: location provisioned by a package/service manager.

### 13.1. Current Working Directory Differs from Script Directory

Bash:

~~~bash
printf 'Current directory: %s\n' "$PWD"
printf 'Script path argument: %s\n' "$0"
~~~

PowerShell:

~~~powershell
Get-Location
$PSScriptRoot
~~~

`Get-Location` returns the current location; `$PSScriptRoot` inside a script file reflects where that file resides. The two values can differ if the script is invoked from another directory or from an IDE/CI.

A relative config path like `./config/tool.conf` is normally resolved against the **working directory** under the tool's contract; do not assume it resolves relative to the script's location. If a stable location is needed, define an explicit base directory and use path construction APIs.

### 13.2. XDG Base Directory Is Only a Convention Applied When Supported by the Tool

On many Linux/Unix-like applications, `XDG_CONFIG_HOME` can specify the user config directory; if unset, the convention typically falls back to `$HOME/.config`. However, **not every tool** implements this convention, and some have their own options or prioritize legacy paths.

### 13.3. `APPDATA` and `LOCALAPPDATA` on Windows Serve Different Purposes

`APPDATA` typically relates to roaming application data, while `LOCALAPPDATA` relates to local user data in many applications. Do not hard-code example paths from another account; use Windows known folders/APIs or the tool's documented rules.

### 13.4. Do Not Assume File "Presence" Means "Loaded"

A `.mytoolrc` in the home directory or `settings.json` in a project may be ignored because the tool is using `--config`, file discovery is disabled, the working directory differs, or the parser failed. When diagnosing, you must know **which path was actually read**.

## 14. Explicit Paths and File Discovery Need Distinct Policies

If a tool supports `--config`, distinguish two states:

- **Without `--config`:** the tool may use defaults, auto-discover user/project files, or read no file at all.
- **With `--config path`:** the tool should read that exact path and report a clear error if it does not exist or is unreadable, unless documentation defines a different policy.

In this lesson's demo, **there is no implicit file auto-discovery**. A file is read only when `--config` is passed. This helps learners predict which sources participate in merging.

### 14.1. Relative Paths Must Be Resolved Consistently

For example, `--config ./tool.conf`: it typically depends on the working directory. The same command line in two different directories can read two different files. A reproducible system should log the **normalized path (when permitted)** and the working directory, without necessarily logging file contents.

### 14.2. Symlinks and Race Conditions

A `Test-Path` or `-f` check is only a preliminary check; the file can be replaced between check and open. For privileged tasks, reading config from a directory writable by an untrusted party can lead to unintended behavior changes. Apply a path/permissions/trust model matching the application's risk.

### 14.3. Do Not Use Config Files as a Place to Execute Arbitrary Code

A parser for data files should have a key allowlist, validation, explicit representation, and reject invalid content. Do not use `eval`, `Invoke-Expression`, or assemble scripts for "flexibility" when input comes from untrusted project configuration.

## 15. Precedence Order: A Mandatory Published Design Decision

We use a transparent example:

<escape>CLI > Process environment > explicit config file > built-in defaults.</escape>

The `>` symbol above denotes "takes precedence over," **not a shell redirection operator**.

~~~text
Field MODE:
  CLI --mode? ----------> use CLI
          |
          no
          v
  TOOL_MODE set? -------> use env
          |
          no
          v
  config has MODE? -----> use file
          |
          no
          v
  built-in summary -----> use default
~~~

The rule applies **per field**, not "pick a single source for all configuration." If CLI only supplies `mode`, timeout can still come from environment or file.

### 15.1. Outcome Matrix for the Demo

| Default | File | Environment | CLI | Effective value |
| --- | --- | --- | --- | --- |
| summary | — | — | — | summary |
| summary | verbose | — | — | verbose |
| summary | verbose | summary | — | summary |
| summary | verbose | summary | verbose | verbose |
| summary | — | verbose | summary | summary |
| summary | verbose | *(set empty)* | — | **Validation error** |
| summary | verbose | — | *(passed empty)* | **Validation error** |

Here "—" means **no value in that source**, not a literal `-` string.

### 15.2. There Is No Universal Precedence Order

One tool may let command-line flags override environment; another uses environment as a "forced policy"; a service manager may impose a higher layer; a build system may have `--no-config` or lock certain keys. **Do not apply illustrative rules to Git, Docker, npm, kubectl, or any specific product** without verifying its own documentation and version.

### 15.3. Avoid Creating Two Ambiguous Effective-Source Paths

If source code uses logic like "read env if truthy, otherwise file," an empty string can be treated as unset. If elsewhere in code an empty env is treated as disabling a setting, the same source acquires inconsistent meanings. Write **one configuration resolution function** and test it against a matrix.

## 16. Missing, Empty, Null, False, and Zero

These values are **not interchangeable**:

| State | Example | Decision needed |
| --- | --- | --- |
| Not provided | No flag/env/file key | Fall back to lower-priority source? |
| Empty string | `--mode ''` or `TOOL_MODE=''` | Accept or report error? |
| Null in typed format | JSON `null` or YAML `null` | Clear value, inherit, or error? |
| Boolean false | JSON `false` | False is an intentional value |
| Number 0 | `--retries 0` | Zero may be valid and distinct from missing |
| Text `'false'` | Environment `TOOL_ENABLED=false` | Parse boolean per schema |
| Text `'0'` | Environment `TOOL_RETRIES=0` | Parse number, do not merely check truthiness |

### 16.1. A Present Flag Does Not Necessarily Have a Non-Empty Value

~~~bash
# This is a genuine empty argument in Bash.
mytool --mode ''
~~~

If a parser merely writes `if [[ -n $mode ]]` to infer whether the flag was passed, it can confuse `--mode ''` with "flag omitted." Track **presence** separately.

### 16.2. PowerShell `PSBoundParameters` Helps Distinguish Supplied Parameters

~~~powershell
param([string]$Mode)

if ($PSBoundParameters.ContainsKey('Mode')) {
    'Caller supplied -Mode'
}
else {
    'Caller omitted -Mode'
}
~~~

This illustrative snippet must appear at the **top of a script file or appropriate scriptblock**, because `param` has positional rules in PowerShell. Tracking presence is especially important for `-Mode ''` or `-TimeoutSeconds 0`.

### 16.3. When Does Empty Mean "Clear"?

Some tools allow an empty env string to clear a value from a file; others report an error. In this demo, empty in `MODE`/`TIMEOUT_SECONDS` is an **error**. For secrets or endpoints, "empty" can indicate a missing required credential; do not automatically fall back to an older file value that an operator thought they had disabled.

## 17. Per-Field, Map, and List Merging Must Be Defined Separately

Not every config field is a scalar. For example:

~~~yaml
mode: summary
headers:
  X-Project: alpha
  X-Region: apac
include_paths:
  - ./src
  - ./tests
~~~

When CLI passes `--include ./docs`, possible interpretations include:

1. **Replace list:** only `./docs` remains.
2. **Append:** add `./docs` to the end of the list.
3. **Prepend:** add `./docs` to the beginning, altering search order.
4. **Union/deduplicate:** merge unique values.
5. **Reject conflict:** error if both the file list and CLI option are present.

The `headers` map could also be **replaced as a whole map** or **deep-merged by key**. There is no universal implicit rule. When designing a parser, test lists and maps explicitly, especially when ordering affects security or build outcomes.

### 17.1. `PATH` Arrays Should Not Be Merged Like Ordinary Scalars

`PATH` is a list of directories with OS separators and meaningful lookup order. Concatenating two `PATH` values can introduce empty entries, duplicates, untrusted directories, or change which executable is selected. A program that wants to add to `PATH` should manage it carefully, rather than taking a combined Process `PATH` and overwriting Windows User `PATH`.

### 17.2. Nested Configs May Need Per-Key Provenance

If `server.tls.enabled=true` comes from a file while CLI only sets `server.port=8443`, you should not simply report "all server config came from CLI" when TLS actually came from the file. Preserve source metadata at an appropriate granularity.

## 18. Validation and Normalization: Run After Merge, with Pre-Merge Controls

A well-designed pipeline typically has two validation layers:

1. **When reading each source:** check syntax, supported keys, duplicates, basic schema, file readability, and whether flags have required arguments.
2. **After selecting effective values:** check types, value ranges, paths, cross-key relationships, and business constraints.

Demo example:

~~~text
MODE in {"summary", "verbose"}
TIMEOUT_SECONDS is a decimal integer in [1, 100]
If config is opened read-only, do not require write permission.
No secret keys in demo files.
~~~

### 18.1. Should an Invalid Low-Priority Value Block the Command?

There are two policies:

- **Strict source validation:** a file containing an invalid key is rejected immediately, even if CLI would override that key.
- **Effective-only validation:** parse syntactically valid files, but validate key value ranges only after merging, so CLI can override an invalid value.

Both have tradeoffs. The demo **validates file structure first**, then validates effective values; avoid asserting one policy as a universal standard.

### 18.2. Normalization Must Not Hide Errors

Trimming whitespace, expanding `~`, normalizing paths, or changing case can alter the value the user actually supplied. Publish the normalization policy, especially for tokens, identifiers, URLs, paths, and booleans. Do not silently coerce `timeout=abc` to 0 and continue running.

### 18.3. Validating a Path Does Not Grant Permissions

A syntactically valid path does not guarantee the file is readable; `Test-Path`/`-f` returning true also does not guarantee the real operation will succeed if ACLs or the file change between check and use. The program must handle **I/O errors at the point of opening**.

## 19. Error States and Config Source Observability

A tool that merely prints `invalid config` rarely gives enough information to remediate. Good messages should state **which key**, **which source**, **what is required**, and **remediation**, without printing secrets.

Example:

~~~text
error: TOOL_TIMEOUT_SECONDS must be an integer from 1 to 100
error: config file contains unknown key on line 7
error: --mode requires a value
~~~

Exit codes defined in the demo:

| Code | Meaning |
| --- | --- |
| 0 | Help or valid effective configuration, demo completed successfully |
| 2 | Invalid/unreadable CLI or configuration |

In real applications, distinguishing config errors, main-task I/O errors, network errors, and output validation errors may require additional codes; do not force every error to 0 just because a warning line was printed.

### 19.1. Config Sources Can Be Printed Without Printing Values

~~~text
mode source: command-line
timeout_seconds source: process-environment
config loaded: yes
~~~

An `--explain-config` or `--check-config` command is helpful if the tool supports it: reporting keys and provenance, masking sensitive keys, and validating before taking action. Never assume every tool has such a flag.

### 19.2. Do Not Print Passwords to the Console for Debugging

If a variable or flag contains a token, logging `"--token=..."`, printing all `Env:` variables, or writing the raw config file to a CI artifact can leak secrets. In diagnostics, show **present/missing**, the source, and the schema name; if deeper inspection is needed, use a secret store or controlled method.

### 19.3. Do Not Hide Config Errors Behind Silent Fallbacks

If an operator explicitly sets `--timeout abc` and the tool silently falls back to default 30 without warning, the workflow can run contrary to intent. When a value is invalid, **fail fast** is usually safer; if a tool supports fallback, its conditions and observability must be clearly documented.

## 20. A Complete Read-Only Bash Demo Script That Reports Configuration

The script below **does not run any real tool, modify files, write to the registry, or send network traffic**. It only accepts flags, reads a config file **if specified**, selects values by precedence order, validates them, and prints the results. Save it as `demo-config.sh` in your own practice directory.

**Demo-specific contract:**

- `MODE` in config or `TOOL_MODE` in environment: `summary` / `verbose`.
- `TIMEOUT_SECONDS` or `TOOL_TIMEOUT_SECONDS`: an integer from 1 to 100, with no leading zeros.
- File consists of `KEY=VALUE` lines, blank lines, or comments starting with `#`; keys must be exact uppercase and contain no whitespace.
- Duplicate keys, unknown keys, lines without `=`, or invalid effective values are errors.
- Supports `--mode VALUE`, `--mode=VALUE`, `--timeout VALUE`, `--timeout=VALUE`, `--config FILE`, and `--help`.
- Duplicate flags of the same kind are rejected in the demo to avoid ambiguity.
- Positional arguments are disallowed; `--` is valid only if nothing follows it.
- `CLI > environment > config file > defaults` **per field**.

~~~bash
#!/usr/bin/env bash
set -u

usage() {
  cat <<'USAGE'
Usage: demo-config.sh [--config FILE] [--mode MODE] [--timeout N]
       demo-config.sh --help

MODE: summary | verbose
N: integer 1..100
Precedence per key: CLI > environment > file > default
Environment: TOOL_MODE, TOOL_TIMEOUT_SECONDS
File keys: MODE, TIMEOUT_SECONDS (KEY=VALUE, no whitespace)
USAGE
}

fail() {
  printf 'config error: %s\n' "$1" >&2
  exit 2
}

# 1. Parse CLI, recording whether each flag was provided.
mode_cli_set=0
timeout_cli_set=0
config_set=0
mode_cli=''
timeout_cli=''
config_path=''

while (( $# > 0 )); do
  case $1 in
    --help)
      usage
      exit 0
      ;;
    --mode)
      (( mode_cli_set == 0 )) || fail 'duplicate --mode'
      (( $# >= 2 )) || fail '--mode requires a value'
      mode_cli=$2
      mode_cli_set=1
      shift 2
      ;;
    --mode=*)
      (( mode_cli_set == 0 )) || fail 'duplicate --mode'
      mode_cli=${1#--mode=}
      mode_cli_set=1
      shift
      ;;
    --timeout)
      (( timeout_cli_set == 0 )) || fail 'duplicate --timeout'
      (( $# >= 2 )) || fail '--timeout requires a value'
      timeout_cli=$2
      timeout_cli_set=1
      shift 2
      ;;
    --timeout=*)
      (( timeout_cli_set == 0 )) || fail 'duplicate --timeout'
      timeout_cli=${1#--timeout=}
      timeout_cli_set=1
      shift
      ;;
    --config)
      (( config_set == 0 )) || fail 'duplicate --config'
      (( $# >= 2 )) || fail '--config requires a path'
      config_path=$2
      config_set=1
      shift 2
      ;;
    --config=*)
      (( config_set == 0 )) || fail 'duplicate --config'
      config_path=${1#--config=}
      config_set=1
      shift
      ;;
    --)
      shift
      (( $# == 0 )) || fail 'no positional arguments supported'
      break
      ;;
    *)
      fail "unknown argument: $1"
      ;;
  esac
done

# 2. Parse an explicitly specified file. Never source/eval it.
mode_file_set=0
timeout_file_set=0
mode_file=''
timeout_file=''

if (( config_set )); then
  [[ -n $config_path ]] || fail 'empty --config path'
  [[ -f $config_path && -r $config_path ]] ||
    fail 'config file is missing or not readable'

  line_number=0
  while IFS= read -r line || [[ -n $line ]]; do
    line_number=$((line_number + 1))
    line=${line%$'\r'}  # Accept one CR in CRLF files.

    case $line in
      ''|'#'*) continue ;;
    esac

    [[ $line == *=* ]] ||
      fail "missing '=' on config line $line_number"

    key=${line%%=*}
    value=${line#*=}

    case $key in
      MODE)
        (( mode_file_set == 0 )) ||
          fail "duplicate MODE on line $line_number"
        mode_file=$value
        mode_file_set=1
        ;;
      TIMEOUT_SECONDS)
        (( timeout_file_set == 0 )) ||
          fail "duplicate TIMEOUT_SECONDS on line $line_number"
        timeout_file=$value
        timeout_file_set=1
        ;;
      *)
        fail "unknown config key on line $line_number"
        ;;
    esac
  done < "$config_path"
fi

# 3. Resolve each key: default -> file -> env -> CLI.
mode='summary'
mode_source='default'
timeout='30'
timeout_source='default'

if (( mode_file_set )); then
  mode=$mode_file
  mode_source='file'
fi

if (( timeout_file_set )); then
  timeout=$timeout_file
  timeout_source='file'
fi

# Presence test distinguishes an unset var from a set-but-empty var.
if [[ ${TOOL_MODE+x} == x ]]; then
  mode=$TOOL_MODE
  mode_source='environment'
fi

if [[ ${TOOL_TIMEOUT_SECONDS+x} == x ]]; then
  timeout=$TOOL_TIMEOUT_SECONDS
  timeout_source='environment'
fi

if (( mode_cli_set )); then
  mode=$mode_cli
  mode_source='CLI'
fi

if (( timeout_cli_set )); then
  timeout=$timeout_cli
  timeout_source='CLI'
fi

# 4. Validate effective values. No arithmetic parsing of user text.
case $mode in
  summary|verbose) ;;
  *) fail 'mode must be summary or verbose' ;;
esac

# 1..9, 10..99 or 100; leading zeros are rejected.
case $timeout in
  [1-9]|[1-9][0-9]|100) ;;
  *) fail 'timeout must be an integer from 1 to 100' ;;
esac

# 5. Only display non-secret demonstration values.
printf 'mode=%s (source=%s)\n' "$mode" "$mode_source"
printf 'timeout_seconds=%s (source=%s)\n' \
  "$timeout" "$timeout_source"
exit 0
~~~

### 20.1. Why Does the Script Follow This Order?

- **Parse flags first** to know which file was specified; do not auto-discover files implicitly.
- **Parse files with an allowlist**: no `source`, `eval`, or command substitution from the file.
- **Track presence bits** for file and CLI so empty values are not confused with missing ones.
- **Use `${TOOL_MODE+x}`** to distinguish an absent environment variable from one that is set but empty.
- **Merge per field**: passing `--mode` does not wipe out timeout from env or file.
- **Validate after merging**: invalid effective values return an error; integers are checked via pattern matching without running arithmetic evaluation on input text.
- **Print sources alongside non-sensitive values**: learners can observe the precedence policy through tests.

### 20.2. Intentional Limitations

This is an **educational parser for two simple keys**, not a universal dotenv/TOML/INI format. It does not trim whitespace, support quotes, escaped newlines, multiline values, BOM, or duplicates in other forms; keys with other characters are rejected. Lines with leading whitespace before `#` are **not** valid comments. For configs with complex Unicode, nested data, untrusted paths, or large schemas, use a dedicated parser library.

The script does not prove a config file is safe merely because `-f` and `-r` are true: the file or its permissions can change between check and open. Do not use this script as the configuration loader for a privileged process when the file comes from an untrusted location.

### 20.3. Rules When Extending for a Real Application

Add explicit file read errors, file size limits, schema versioning, separate secret handling, redacted logging, atomic updates, and output validation. If code begins performing destructive changes, add appropriate dry-run/approval gates and re-verify all paths and identities before acting. `exit 0` only means the demo config was validly selected; it does not prove any business operation succeeded.

## 21. Testing the Bash Demo Contract with a Matrix

For example, create a `tool.conf` file **in a new lab directory**. This writes **one test file you own**, without touching the registry, `PATH`, or production files:

~~~bash
cat > tool.conf <<'CONF'
MODE=verbose
TIMEOUT_SECONDS=45
CONF
~~~

After saving `demo-config.sh` and granting execute permission as appropriate under your environment policy, you can invoke it via `bash` without needing to modify the executable bit:

~~~bash
# No config: both use defaults.
bash demo-config.sh

# File beats defaults.
bash demo-config.sh --config tool.conf

# Env beats file for timeout, while mode comes from file.
TOOL_TIMEOUT_SECONDS=20 bash demo-config.sh --config tool.conf

# CLI beats env for mode.
TOOL_MODE=verbose bash demo-config.sh \
  --config tool.conf --mode summary

# CLI can override timeout independently.
TOOL_TIMEOUT_SECONDS=20 bash demo-config.sh \
  --config tool.conf --timeout 60
~~~

### 21.1. Expected Values

| Test run | Effective mode | Effective timeout | Mode / timeout source |
| --- | --- | --- | --- |
| No flag/env/file | summary | 30 | default / default |
| `--config tool.conf` | verbose | 45 | file / file |
| File + env timeout=20 | verbose | 20 | file / environment |
| File + env mode=verbose + CLI mode=summary | summary | 45 | CLI / file |
| File + env timeout=20 + CLI timeout=60 | verbose | 60 | file / CLI |

Note: if your terminal already has `TOOL_MODE` or `TOOL_TIMEOUT_SECONDS` set, the "no env" test will differ from the table. Use a subshell clean of the two demo variables when permitted; do not `unset` real variables of other tools unless you are sure of their scope.

### 21.2. Testing Error Values

~~~bash
# Explicit empty mode must error, not fall back.
TOOL_MODE='' bash demo-config.sh --config tool.conf

# Number failing schema must error.
bash demo-config.sh --timeout abc

# Missing value:
bash demo-config.sh --mode

# Unknown flag:
bash demo-config.sh --unknown
~~~

Expected: diagnostic on stderr, exit status `2`. To inspect the exit code in Bash, capture it immediately after the command:

~~~bash
bash demo-config.sh --timeout abc
rc=$?
printf 'Command exit code: %s\n' "$rc"
~~~

Do not run another command before reading `$?`: it holds the status of the **most recent command/pipeline**, not a per-step status history.

### 21.3. Testing Files with Missing Keys and Duplicate Keys

If a file only contains `MODE=verbose`, timeout comes from default/env/CLI. If a file has two `MODE=...` lines, the demo reports a duplicate even if CLI intends to override mode. This is the **strict structural validation** declared in section 18.

### 21.4. Testing CRLF and Paths Containing Spaces

A standard CRLF file has one trailing CR stripped per line by the demo. UTF-8 files with BOM, lines with whitespace before `#`, or values with spaces are outside the demo's simple grammar and may be rejected. Config file paths containing spaces must be quoted in the shell:

~~~bash
bash demo-config.sh --config "./my configs/tool.conf"
~~~

This does not guarantee the file exists; the path is resolved relative to the working directory.

## 22. PowerShell: Script That Reads and Resolves the Same Configuration

PowerShell has **parameter binding** and `$PSBoundParameters`, which identify whether a named parameter was supplied by the caller. The following script is equivalent in **configuration outcome** to the Bash demo, while using PowerShell's `-Mode`, `-TimeoutSeconds`, and `-ConfigFile` interface instead of pretending PowerShell is Bash.

Save `demo-config.ps1` in the lab directory. This file **only reads an explicit file and prints two non-sensitive values and their sources**, without writing config or persistent environment.

~~~powershell
[CmdletBinding()]
param(
    [string]$ConfigFile,
    [string]$Mode,
    [string]$TimeoutSeconds
)

try {
    # 1. Parse a simple explicitly specified KEY=VALUE file.
    $fromFile = @{}

    if ($PSBoundParameters.ContainsKey('ConfigFile')) {
        if ([string]::IsNullOrEmpty($ConfigFile)) {
            throw 'ConfigFile cannot be empty'
        }

        if (-not [IO.File]::Exists($ConfigFile)) {
            throw 'ConfigFile is missing or is not a regular file'
        }

        $number = 0
        foreach ($line in [IO.File]::ReadAllLines($ConfigFile)) {
            $number++

            if ($line -eq '' -or $line.StartsWith('#')) {
                continue
            }

            $splitAt = $line.IndexOf('=')
            if ($splitAt -lt 0) {
                throw "Missing '=' on config line $number"
            }

            $key = $line.Substring(0, $splitAt)
            $value = $line.Substring($splitAt + 1)

            switch -CaseSensitive ($key) {
                'MODE' {
                    if ($fromFile.ContainsKey('MODE')) {
                        throw "Duplicate MODE on line $number"
                    }
                    $fromFile['MODE'] = $value
                }
                'TIMEOUT_SECONDS' {
                    if ($fromFile.ContainsKey('TIMEOUT_SECONDS')) {
                        throw "Duplicate TIMEOUT_SECONDS on line $number"
                    }
                    $fromFile['TIMEOUT_SECONDS'] = $value
                }
                default {
                    throw "Unknown config key on line $number"
                }
            }
        }
    }

    # 2. Start from defaults.
    $effectiveMode = 'summary'
    $modeSource = 'default'
    $effectiveTimeout = '30'
    $timeoutSource = 'default'

    # 3. File overrides defaults.
    if ($fromFile.ContainsKey('MODE')) {
        $effectiveMode = $fromFile['MODE']
        $modeSource = 'file'
    }

    if ($fromFile.ContainsKey('TIMEOUT_SECONDS')) {
        $effectiveTimeout = $fromFile['TIMEOUT_SECONDS']
        $timeoutSource = 'file'
    }

    # 4. Process environment overrides file.
    # Provider item existence is tested separately from its value.
    if (Test-Path -LiteralPath 'Env:TOOL_MODE') {
        $effectiveMode = (Get-Item -LiteralPath 'Env:TOOL_MODE').Value
        $modeSource = 'environment'
    }

    if (Test-Path -LiteralPath 'Env:TOOL_TIMEOUT_SECONDS') {
        $effectiveTimeout = (
            Get-Item -LiteralPath 'Env:TOOL_TIMEOUT_SECONDS'
        ).Value
        $timeoutSource = 'environment'
    }

    # 5. Explicitly supplied parameters override environment.
    if ($PSBoundParameters.ContainsKey('Mode')) {
        $effectiveMode = $Mode
        $modeSource = 'CLI'
    }

    if ($PSBoundParameters.ContainsKey('TimeoutSeconds')) {
        $effectiveTimeout = $TimeoutSeconds
        $timeoutSource = 'CLI'
    }

    # 6. Validate effective values, including deliberate empties.
    if ($effectiveMode -cne 'summary' -and
        $effectiveMode -cne 'verbose') {
        throw 'Mode must be summary or verbose'
    }

    if ($effectiveTimeout -cnotmatch '^(?:[1-9]|[1-9][0-9]|100)$') {
        throw 'TimeoutSeconds must be an integer from 1 to 100'
    }

    # 7. Only print safe demonstration values.
    "mode=$effectiveMode (source=$modeSource)"
    "timeout_seconds=$effectiveTimeout (source=$timeoutSource)"
}
catch {
    [Console]::Error.WriteLine(
        "config error: $($_.Exception.Message)"
    )
    exit 2
}
~~~

### 22.1. Example Runs

~~~powershell
# When PowerShell policy/host permits running .ps1 scripts.
.\demo-config.ps1
.\demo-config.ps1 -ConfigFile '.\tool.conf'
.\demo-config.ps1 -ConfigFile '.\tool.conf' -Mode summary
.\demo-config.ps1 -TimeoutSeconds 60 -Mode verbose
~~~

PowerShell binds parameters by name; do not mechanically apply `--mode=...` as in the lesson's Bash parser. If execution policy or organizational policy disallows running scripts, **do not disable or bypass protections just to run the lab**; learn through code review or an approved test environment.

### 22.2. Equivalences with the Bash Demo

- Explicit defaults `summary/30`.
- **File read only when specified by the caller**; does not auto-load arbitrary `.env` files.
- File key allowlist and duplicate rejection.
- Precedence **file → environment → CLI**.
- **Presence** check before selecting a source.
- Validation and error return when effective values are invalid.
- Exit status 2 for recognizable errors inside `try/catch` at the script entry point.

### 22.3. Differences That Are Not Strictly Equivalent

- PowerShell parameter binding can reject invalid input before entering `try`; binding error codes and messages depend on the runtime/host.
- `[IO.File]::ReadAllLines` handles BOM/encoding via the .NET runtime, differing from the Bash line reader; **do not promise identical byte-level parsing for every file**.
- Empty-string environment variables have different semantics in Windows PowerShell 5.1 compared to newer PowerShell versions like 7.5+.
- On Windows, environment names are typically case-insensitive; on Unix-like systems they are typically case-sensitive.
- `exit 2` in a **script entry point** is appropriate for returning an error code externally; do not call `exit` arbitrarily inside a function/module library because it can terminate an unintended scope or process.

### 22.4. When to Use .NET `ProcessStartInfo`?

If a PowerShell script must launch a native child with a **dedicated environment**, needs to minimize host variable leakage, or wants to avoid modifying `$env:` in the parent process, you can use `System.Diagnostics.ProcessStartInfo` and configure the argument list and environment for the child per the API/runtime. You must check differences between .NET Framework and modern .NET (especially Windows PowerShell 5.1 vs. PowerShell 7+). Do not assemble a command string and pass it to `Invoke-Expression` as a substitute.

## 23. CMD/Batch Wrapper: Preserving Environment Scope and Exit Codes

In Windows CMD, batch files commonly act as a **launcher** for another tool. The launcher can set a dedicated environment, forward flags, and capture the exit code, but it should not be expected to parse configuration files like PowerShell or Bash.

Example wrapper that **only prints demo config**, without running another executable:

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Environment is inherited from parent CMD if already set.
if not defined TOOL_MODE set "TOOL_MODE=summary"
if not defined TOOL_TIMEOUT_SECONDS set "TOOL_TIMEOUT_SECONDS=30"

echo Mode configured for this CMD child: %TOOL_MODE%
echo Timeout configured for this CMD child: %TOOL_TIMEOUT_SECONDS%

rem In a version running a real tool, capture ERRORLEVEL immediately after the tool.
endlocal & exit /b 0
~~~

### 23.1. `SETLOCAL` Does Not Write Environment to Other Terminals

`setlocal`/`endlocal` isolates environment modifications within the batch context. It does not create Windows User/Machine persistent variables and does not synchronize across other running CMD windows.

### 23.2. Why Does the Example Not Parse Files Directly?

Batch has traps with percent expansion inside blocks, delayed expansion with `!`, quoting, and `CALL` command re-parsing. For long, complex, or untrusted config data, delegate parsing to a tool/library with a clear API instead of trying to build a JSON/YAML parser out of a few `FOR /F` commands.

### 23.3. Propagating the Invoked Tool's Exit Code

~~~bat
@echo off
setlocal

rem When using a real installed tool with a clear status contract:
rem mytool.exe --mode summary
rem set "rc=%ERRORLEVEL%"
rem endlocal & exit /b %rc%

endlocal & exit /b 0
~~~

These are two **illustrative code branches**, not a wrapper running a real tool. In practice, propagate the status accurately via `endlocal & exit /b %rc%` immediately after capturing it, without letting a trailing `echo` or cleanup mask the original error.

### 23.4. Do Not Open an Elevated CMD Just Because a Tool Lacks Config

A tool failing to find a file or read an environment variable is usually a **path, launcher, scope, or schema** issue; elevating to Administrator may not solve it and increases risk. Diagnose before elevating.

## 24. Secrets and Sensitive Data: Choose Sources Carefully

Every source carries its own risks; there is no rule that "putting a token in the environment is completely safe."

| Secret source | Notable risks | Mitigations |
| --- | --- | --- |
| CLI flag | Can enter shell history, process list, diagnostics, runner logs | Prefer secret injection or a dedicated channel |
| Environment | Can be inherited by children, accessed via crash dumps/logs/debuggers depending on privileges | Provide only to processes that need it, shorten lifetime, never dump |
| Plaintext config file | Sits on disk, backups, Git, image layers; ACLs may be too broad | Secret store, least-privilege read permissions, never commit |
| CI variable/secret | Job code can print or exfiltrate it | Job isolation, protected variables, scoped credentials, redaction |
| Cloud/OS secret store | Has its own access policy and lifecycle | Use properly scoped APIs, audit, rotate, and limit caching |

### 24.1. Do Not Put Tokens into Command Examples and Share History

~~~bash
# Anti-pattern, do not use with real tokens:
# mytool --api-token "actual-secret-value"
~~~

Some programs support an environment variable holding a token, a file descriptor, stdin, or identity-based authentication. Choose the approach **according to the tool's documentation and available protections**, rather than inventing a security flag the tool does not support.

### 24.2. Using Environment Does Not Eliminate Secret Exposure Risk

~~~bash
# Do not publish the entire environment from CI:
# env
# printenv
~~~

~~~powershell
# Do not dump all variables into logs when secrets exist:
# Get-ChildItem Env:
~~~

CI redaction/masking does not guarantee masking every transformation of a secret (substrings, encodings, alternate formats). Code running inside the job can actively read the environment if permitted, so restrict job identity and secret permissions from the outset.

### 24.3. Version-Controlled Config Files Should Not Contain Production Passwords

An appropriate layout:

~~~text
config.example.toml  --> committed, contains schema and placeholders only
config.local.toml    --> local override, excluded from VCS per policy
production secrets   --> secret store/CI/service mechanism
~~~

A `.gitignore` entry helps prevent accidental commits **but is not a standalone security control**: the file may already be tracked, exist in backups, or be readable by other processes. If a secret is exposed, handle it per policy—typically **revoke/rotate**, not merely deleting the line in a new commit.

### 24.4. Untrusted Configuration Can Be an Attack Vector

Even non-secret keys can cause harm: `output_dir` pointing to a critical file, `plugin_path` pointing to unintended code, `shell_command` carrying executable content, or `endpoint` exfiltrating data elsewhere. Validate **value types, trust boundaries, permissions, and side effects**, not merely file existence.

### 24.5. Do Not Log the Entire Merged Config

A poorly designed `--dump-config` command can expose a password after merging even if the file source was redacted. When building tooling, attach `sensitive` metadata to each key to **mask values across all sources and all logs**, rather than guessing based on whether the key name contains `TOKEN`.

## 25. Reproducibility and Change Management

A command that works today may not behave the same tomorrow if the config file, environment, or binary version changed. To reproduce results, manage:

1. **Command/arguments** and the quoting actually passed to the process.
2. **Tool version**, OS/shell/runtime, and working directory.
3. **Effective config** and the source of each important field.
4. **Config file path**, version/schema, or checksum when appropriate.
5. **Intentionally supplied environment**, rather than relying on incidental host variables.
6. **Credentials and access permissions** following least privilege.
7. **Output validation**, exit status, and redacted logs.

### 25.1. A Useful Run Record Without Secrets

~~~text
run_id: example-2026-12
tool: mytool (version from verified installation)
working_directory: <project workspace>
config_source: explicit file
config_schema_version: 1
effective.mode: summary
effective.timeout_seconds: 20
effective.mode_source: cli
effective.timeout_source: process-environment
secret_sources: injected by job (values omitted)
result_exit_code: 0
~~~

This is a **metadata template**, not real output from an actual application. When producing evidence, use trustworthy data from the running system, never fabricated fields.

### 25.2. Pin Versions to Avoid Silent Parser Changes

A tool update can alter flag names, config search paths, precedence order, validation, or empty-value handling. Therefore, CI/releases should record and control tool versions per policy and run config tests after upgrades. Do not assume a new version preserves every old convention.

### 25.3. Avoid Configuration That Only Exists in One Person's Shell Profile

If running a build depends on a developer's personal profile, CI and teammates will struggle to reproduce it. Put **project configuration requirements** into documentation and source-explicit scripts/launchers; profiles can be a personal convenience but must not be an implicit dependency of shared pipelines.

### 25.4. Config Changes With High Impact Need Review Like Code Changes

A key like `delete_after_upload=true`, `verify_tls=false`, or an endpoint change can alter data safety without changing a line of code. In production, enforce write permissions on config files/stores, code review, audit trails, rollback plans, and testing comparable to other critical changes.

## 26. CI, Containers, Services, and IDEs: Each Launcher Has Its Own Environment

| Context | Actual config source | Common pitfall |
| --- | --- | --- |
| Personal terminal | Shell profile, user env, flags | Works locally because a variable was set incidentally |
| IDE integrated terminal | Environment inherited from IDE host | IDE holds an old `PATH`/`TOOL_MODE` |
| CI runner | Job/step vars, secret store, checkout config | Different runner account or working directory |
| Container | Image defaults, runtime env, mounted config/secrets | Host variables were not forwarded into the container |
| Linux service | systemd unit/manager, env file/app config | Does not source interactive Bash profile |
| Windows service | Service account/launcher, service config | Does not receive desktop user's User variables |
| Scheduled job | Task scheduler, invoked shell, working directory | Lacks `HOME`/`PATH` of an interactive session |
| Remote command | SSH/WinRM session, remote account | Does not automatically have local shell vars and permissions |

### 26.1. CI Jobs Must Declare Dependencies Explicitly

A build job should specify the tool/version, supplied files, required environment, working directory, and credential sources. Avoid relying on a `~/.bashrc` or PowerShell profile on a developer machine.

If a script needs `TOOL_TIMEOUT_SECONDS` and CI does not provide it, either document a clear default or fail explicitly. Do not read secrets by dumping all of `env` to logs to "see what's there."

### 26.2. Containers: Image Environment vs. Runtime Environment

A container image can declare default environment variables, while the launcher/orchestrator supplies values when creating the container. A container does not automatically pull your entire host terminal environment; you must know exactly which variables are forwarded.

Example command **illustrating how env is passed**, without running a container in this lesson:

~~~bash
# Only when Docker and the image are approved; never use real secrets:
# docker run --rm -e TOOL_MODE=verbose my-example-image
~~~

A container runtime's `--env-file` does not inherently share the same grammar as Bash `source` or a specific dotenv loader format. Read the runtime/version documentation for syntax, escaping, and precedence.

### 26.3. Image Config Differs from Secret Injection

Baking production passwords into a Dockerfile/image layer can leave persistent data in image caches and distribution registries. Container secrets should be supplied via an approved runtime mechanism with restricted read access and lifecycle, never written into image layers.

### 26.4. Service Processes Do Not Necessarily Read User Shell Profiles

A systemd service may run under a dedicated user with an environment declared by the manager/unit; a Windows service has a service account and process environment from its launcher. In both cases, **setting a variable in an administrator's terminal does not modify the running service's environment**.

### 26.5. IDEs and Windows Terminal Can Retain Stale Snapshots

If Windows User `PATH` or variables are saved after an IDE/Windows Terminal host has already opened, new terminals spawned inside the old host can continue seeing the old environment. Check `Process` and persisted sources separately; restart the appropriate host/launcher per procedure before rewriting `PATH`.

### 26.6. Profiles, Config Files, and Environment Should Be Tracked Separately

A PowerShell profile can assign `$env:TOOL_MODE` when the shell starts; `tool.conf` can be read when the app runs; a Windows User variable is persisted for future processes. These three paths can produce the same effective string in a session, yet their **origin, permissions, and timing** differ greatly. A report with provenance speeds up troubleshooting.

## 27. Diagnostic Workflow When a Tool Ignores Configuration

When a value in a file or environment "has no effect," avoid editing multiple sources at once. Proceed sequentially:

1. **Identify the exact tool and version** actually executing; check command resolution and executable path.
2. **Identify the launcher**: Bash, PowerShell, CMD, CI, IDE, service, container, or remote host.
3. **Identify the working directory**, without assuming it is the script's directory.
4. **Read the config contract for that tool/version**: flag names, env keys, file format, defaults, precedence.
5. **Capture argument boundaries** using an approved test/diagnostic mechanism without printing secrets.
6. **Verify the Process environment** inside the exact target process/child.
7. **Distinguish missing from empty**; verify whether the CLI flag was actually passed.
8. **Identify which file was actually opened**: explicit path, user/project/system discovery.
9. **Check format and encoding**: quotes, BOM, newlines, key case, duplicates, and unknown keys.
10. **Check precedence per key**, rather than treating the entire config as a single scalar.
11. **Check type parsing**: integers, booleans, URLs, durations, lists, nested objects.
12. **Verify file read permissions and output permissions**, without confusing existence with permission.
13. **Check the environment supplied by parent/launcher**: profile, service, IDE, runner image.
14. **Use only redacted diagnostics** to inspect effective sources; never dump the full env.
15. **Test a recognizable value in Process scope** and check how the tool selects sources.
16. **Clean up/restore demo variables**, leaving no unintended changes in User/Machine registry.
17. **Check exit codes, stderr, and output** against the contract, rather than inferring from a "Done" message.
18. **Document the root cause, minimal change, and rollback plan** if config is persisted.

### 27.1. Symptom – Cause – Action Table

| Symptom | Possible cause | First check |
| --- | --- | --- |
| `--mode verbose` has no effect | Wrong flag, wrapper drops argument, or different policy | Check parser/help and actual arguments |
| Exported env yet tool still uses file | Wrong env name, unsupported by tool, or file takes precedence | Check contract/version and child env |
| Bash variable has value yet child does not see it | Not `export`ed | Check `export` or per-command prefix assignment |
| PowerShell `$Mode` has value yet native child does not see it | PowerShell variable is not env | Use `$env:TOOL_MODE` if tool expects env |
| CMD `setx` succeeds yet old window does not see it | Persisted User value does not change existing Process | Check target separately; start new host/process |
| IDE terminal uses old timeout | IDE host inherited environment before change | Compare Process env inside/outside IDE |
| `--config config.toml` "not found" | Wrong working directory | Check cwd and absolute config path |
| File has key yet tool uses default | Wrong name, wrong schema, file not loaded, or key overridden | Check provenance and actual file path |
| File has valid value yet env is empty | Empty env has higher precedence | Distinguish presence/empty; check policy |
| Boolean `false` still "enabled" | Tool uses string truthiness | Parse boolean per schema |
| Timeout `08` errors or becomes another number | Numeric parser/leading zero unspecified | Check numeric grammar |
| `PATH` has directory yet tool not found | Executable/path/case/order/permission | `Get-Command` or `type -a` |
| Container lacks variables from laptop | Runtime did not forward variables | Check container env per launcher |
| Service does not read User config | Service account/home differs from desktop | Check service identity and config path |
| CI runs differently from local | Different tool version, working dir, env, secrets, or files | Print safe provenance and version |
| Committed config leaked secret | Secret entered VCS/backups/logs | Follow revoke/rotate procedure |
| Can read config file, yet tool fails to write | Output directory has different ACL/permissions | Check actual operation |
| Flag containing token appeared in CI log | Exposed via command display/args | Redact, switch injection method, and rotate |
| New config does not change runtime value | Process reads only at startup / caches | Check lifecycle/reload support |
| Different runtime/OS parses file differently | BOM, CRLF, case, native-arg rules | Test on target OS/version |

### 27.2. Multiple Faults Can Occur Simultaneously

For example, an older tool version **lacks flag support**, the config file sits in the wrong working directory, and the IDE holds a stale env. Fixing one issue can expose another. Maintain an evidence table: **source**, **expected value**, **actual value**, **point of application**, **error code, and timing**; do not draw conclusions from a single symptom.

### 27.3. Do Not Elevate Privileges to Mask Schema Errors

`Permission denied` when opening config requires inspecting ACLs/identity; however, `unknown option` or `invalid timeout` is primarily an interface/schema problem. Running `sudo`/Administrator on a parse error can cause side effects without helping the command understand an unsupported option.

## 28. Five Practical Scenarios

### 28.1. Scenario A — Local Succeeds, CI Uses Wrong Timeout

A developer has the file:

~~~text
MODE=verbose
TIMEOUT_SECONDS=60
~~~

The CI job sets `TOOL_TIMEOUT_SECONDS=20` and runs the script with `--config tool.conf` without `--timeout`.

Under the **demo contract**, the effective timeout is **20** from the environment, and mode is **verbose** from the file. A developer who only looks at the file and assumes timeout 60 will be surprised.

**Takeaway:** when multiple sources exist, always verify precedence **per field**; putting a file in the repo does not mean the file beats runtime env.

### 28.2. Scenario B — CLI Only Overrides One Key

The config file has `MODE=verbose` and `TIMEOUT_SECONDS=45`. The caller runs `--mode summary`.

Demo result: mode `summary` comes from CLI; timeout `45` still comes from the file. Supplying a CLI flag **does not automatically clear other keys**; a wrapper implemented as "if CLI is present, ignore the whole file" changes the contract.

**Takeaway:** merge per field and track provenance.

### 28.3. Scenario C — Empty Env Accidentally Blocks Valid Config

The file has `MODE=verbose`. The CI pipeline creates the `TOOL_MODE` variable, but its value is empty due to a template expression or missing secret/variable data.

If the tool follows the demo rules, the environment is **supplied but empty** and has higher precedence than the file; the result is a **validation error**, rather than silently falling back to verbose.

**Takeaway:** empty is data that can carry distinct meaning. This bug is easily hidden if code only checks `if [ -n "$TOOL_MODE" ]`.

### 28.4. Scenario D — IDE Opened Before User `PATH` Changed

An installer adds a directory to Windows User `PATH`, yet an integrated IDE terminal opened afterward still cannot find the executable; a newly opened terminal from an updated launcher finds it.

**Analysis:** the IDE host may hold an older Process `PATH` snapshot and pass it to child terminals. There is no need to run `setx PATH ...` again before verifying.

**Takeaway:** **file/config persistence**, **in-process environment**, and **command lookup** are three separate layers.

### 28.5. Scenario E — Privileged Script Reads Config from an Untrusted Project

An administrative tool runs with elevated privileges and auto-discovers `./tool.conf` in the current working directory. Another user has write access to the workspace and can alter `output_dir` or `plugin_path` to influence execution.

**Analysis:** config discovery in an untrusted directory can become a **behavior-injection path for a privileged process**. Syntactic schema validity does not guarantee safe values.

**Takeaway:** control config sources, ownership/ACLs, paths, and keys with side effects; for sensitive tasks, prefer explicit paths/trusted policy and least privilege.

## 29. Comprehension Exercises with Answers

These exercises are based on the **demo contract**: `CLI > environment > file > defaults`, `mode` is `summary/verbose`, and timeout is an integer 1–100. If a prompt omits a source, treat that source as **not provided**. Do not apply these precedence conclusions to arbitrary real-world products.

### Exercise A — Are the Three Sources the Same?

A file contains the line `TOOL_MODE=verbose`. No program reads this file, and Bash does not `source` it.

**Question:** Does `TOOL_MODE` automatically appear in the running process's environment?

**Answer:** No. A file is data on disk; only an app/launcher/parser that supports it loads and uses it.

### Exercise B — Compute Effective Mode from Multiple Sources

Given default `summary`, file `MODE=verbose`, env `TOOL_MODE=summary`, CLI `--mode verbose`.

**Answer:** `verbose` from CLI. All four sources have values, and CLI is highest **in the demo contract**.

### Exercise C — CLI Omits Timeout

The file has `TIMEOUT_SECONDS=45` and env `TOOL_TIMEOUT_SECONDS=20`; CLI passes only `--mode summary`.

**Answer:** Mode `summary` from CLI, timeout `20` from env. Overriding mode does not erase timeout.

### Exercise D — No Overrides at All

No `--mode`, no `TOOL_MODE`, and no `--config` passed.

**Answer:** Mode `summary` from default. That is the demo behavior; real tools might auto-discover files or require mandatory options.

### Exercise E — Environment Set but Empty

The file has `MODE=verbose`; `TOOL_MODE` **is set to the empty string**; no CLI mode is passed.

**Answer:** The demo reports a validation error with code 2. It does not fall back to the file because the **presence** of the environment variable has higher precedence.

### Exercise F — Empty Flag

The caller runs:

~~~bash
bash demo-config.sh --mode ''
~~~

**Answer:** CLI mode was provided but empty, so the demo reports an error instead of treating it as "missing flag" and using the default.

### Exercise G — Bash Export

~~~bash
TOOL_MODE=verbose
bash demo-config.sh
~~~

**Question:** In a fresh Bash session, is the child guaranteed to receive the variable?

**Answer:** No, if it is merely an unexported shell variable under standard semantics. Use `export TOOL_MODE` or a single-command prefix assignment for an external command.

### Exercise H — Assignment for a Single External Command

~~~bash
TOOL_MODE=verbose bash demo-config.sh
~~~

**Question:** Does this assignment persist configuration for the next Bash session?

**Answer:** No. It supplies the variable in the environment for that invocation only, without writing user/system persistence.

### Exercise I — PowerShell Variable vs. Env

~~~powershell
$TOOL_MODE = 'verbose'
& mytool
~~~

**Question:** Is the native tool guaranteed to see `TOOL_MODE=verbose` in its environment?

**Answer:** No. `$TOOL_MODE` is a PowerShell variable. If the tool requires an environment variable, use `$env:TOOL_MODE` or a launcher mechanism that provides it.

### Exercise J — CMD `SET` and `SETX`

**Question:** Do `set "TOOL_MODE=verbose"` and `setx TOOL_MODE verbose` in CMD have the same scope and immediate effect?

**Answer:** No. `set` modifies the current CMD Process; `setx` typically writes persistent configuration for future processes without changing the existing CMD's environment.

### Exercise K — Which Path Resolves the File?

The script is at `/home/user/project/scripts`, the current directory is `/tmp`, and the caller passes `--config ./tool.conf`. Where does the Bash demo read from?

**Answer:** Relative to the process working directory: `/tmp/tool.conf`. The demo does not resolve paths relative to the script directory.

### Exercise L — Quotes in Bash

~~~bash
bash demo-config.sh --config "./my configs/tool.conf"
~~~

**Question:** How many arguments follow `--config`?

**Answer:** One argument containing spaces, assuming standard Bash expansion.

### Exercise M — Repeated Flags

~~~bash
bash demo-config.sh --mode summary --mode verbose
~~~

**Answer:** The demo reports a duplicate flag with exit code 2. Other tools might take the last value, accumulate, or error; check the contract.

### Exercise N — Duplicate File Key

~~~text
MODE=summary
MODE=verbose
~~~

**Answer:** The demo rejects the file due to duplicate `MODE`. This avoids depending on line order or implicit parser behavior.

### Exercise O — Boolean False

A tool reads `TOOL_ENABLED=false` and checks "non-empty string."

**Question:** Has it parsed the boolean correctly?

**Answer:** Not yet. The string `'false'` is non-empty; it must be parsed according to a boolean schema with supported literals.

### Exercise P — Numeric Timeout

The Bash demo receives `--timeout 08`. Should it automatically convert to 8?

**Answer:** Not under the demo contract: values with leading zeros do not match the specified 1–100 grammar. Do not rely on a language's implicit octal/decimal conversion.

### Exercise Q — Config File and Permissions

`--config /etc/mytool.conf` points to a real file, but the tool lacks read permission.

**Answer:** File existence is insufficient. Handle the read error under the actual process identity, rather than making the file world-readable or elevating the whole shell by default.

### Exercise R — Secret in a Flag

A script puts `--token real-secret` directly in a CI command line and logs.

**Answer:** Risk of exposure via logs, process arguments, and debugging. Prefer secret delivery supported by the tool/CI, least privilege, redaction, and rotation if exposed.

### Exercise S — IDE and Host Environment

Windows User `PATH` was just updated, yet a new terminal inside a long-running IDE still sees the old `PATH`.

**Answer:** The IDE parent may hold the old Process `PATH` and pass it to children. Verify persisted User `PATH` and the launcher; restart the appropriate IDE/host before writing `PATH` again.

### Exercise T — How Does a List Field Override?

The file has `include_paths=[A,B]`, and CLI passes `--include C`.

**Question:** Is the effective list `[C]` or `[A,B,C]`?

**Answer:** **Undefined without a list merge contract.** The tool must define replace/append/prepend/union or reject; do not infer from scalar precedence order.

### 29.1. True/False Table

| Statement | True/False | Reason |
| --- | --- | --- |
| "`.env` files are automatically loaded by every shell" | False | Depends on launcher/loader |
| "Every tool applies CLI > env > file" | False | Precedence is defined by the tool |
| "A CLI flag only exists for a single invocation" | Usually true | Passed via args to that process |
| "Environment is live-synced across all processes by default" | False | Process/lifecycle boundaries exist |
| "An unexported Bash variable is always present in native children" | False | Needs `export` or prefix assignment |
| "PowerShell `$Mode` is the same as `$env:MODE`" | False | Different namespaces |
| "CMD `setx` immediately updates every open terminal" | False | Persistence differs from Process |
| "Absent key and empty key can carry two meanings" | True | Requires presence tracking/schema |
| "JSON null, boolean false, and text false are identical" | False | Different types/representations |
| "A mode flag erases all keys from the file" | False | Demo merges per field |
| "List merge order is always determined by scalar precedence" | False | Lists require their own contract |
| "Any syntactically valid file is safe for a privileged process" | False | Trust/ACLs/paths/side effects matter |
| "`Get-Command` finding a binary verifies its publisher" | False | Command resolution does not verify trust |
| "`--config` with a relative path depends on working directory in the demo" | True | Demo does not resolve relative to script |
| "Invalid file schema should silently fall back to default" | False | Demo fails fast |
| "Environment is an unconditionally safe secret manager" | False | Children/logs/debuggers can access it |
| "You should print the whole merged config to debug a token" | False | Must redact per schema |
| "CI config can differ from local for the same script" | True | Launcher/env/version/working dir differ |
| "Demo exit code 0 verifies config, not other business logic" | True | Demo performs no data processing |
| "Application order can differ between tools/versions" | True | Must check docs and test |

## 30. Checklist Before Putting Tool Configuration into Automation

- [ ] Have I identified the **exact tool/version**, not just the command name in `PATH`?
- [ ] Have I read the tool's contract for flags, environment variables, file format, and defaults?
- [ ] Have I avoided assuming every tool uses CLI > env > file?
- [ ] Do I know the exact **source priority per field** in this workflow?
- [ ] Do I know each option is passed as a separate argument, even when containing spaces?
- [ ] In Bash, do I quote `"$var"` and use `"${args[@]}"` when passing argument arrays?
- [ ] In PowerShell, do I distinguish `$var` from `$env:VAR` and use proper parameter binding?
- [ ] In CMD, do I understand `%VAR%`, `setlocal`, and early block parsing risks?
- [ ] Have I avoided `eval` or `Invoke-Expression` with untrusted config/arguments?
- [ ] If the tool takes positional args starting with `-`, have I verified whether it supports `--`?
- [ ] Have I defined behavior when a flag/key is repeated?
- [ ] Have I checked the environment in the **actual target child process**, not just the parent shell?
- [ ] Do I know Bash variables must be exported for native children to receive them under standard rules?
- [ ] Do I know Windows User/Machine persistence does not update already-running terminals/IDEs?
- [ ] Have I avoided `setx PATH "%PATH%;..."` that mistakenly writes Process `PATH` into User `PATH`?
- [ ] Have I distinguished absent, present-empty, zero, false, and null per schema?
- [ ] Have I decided explicitly whether empty string overrides, clears, falls back, or errors?
- [ ] Have I avoided using string truthiness to parse booleans or check presence?
- [ ] Do I have clearly documented defaults that do not change invisibly between steps?
- [ ] Does each key have a type, format, valid range, and error code when invalid?
- [ ] Have I defined list/map merge rules separately if structured config exists?
- [ ] Do I know `.env` files are not auto-loaded, and `source` can execute code?
- [ ] Have I chosen the right parser for JSON/TOML/YAML/INI or the documented grammar?
- [ ] Do I reject unknown/duplicate keys according to the chosen contract?
- [ ] Do I know whether config files are resolved from **working directory or script directory**?
- [ ] Have I verified explicit config paths instead of confusing them with same-named files in another project?
- [ ] Have I verified encoding, CRLF/BOM, and behavior on the target OS?
- [ ] Have I avoided assuming Windows and Linux share case sensitivity or `PATH` separators?
- [ ] Do I know `PATH` affects command lookup and requires trusted directories?
- [ ] Have I avoided treating configuration data as OS access permissions or credentials?
- [ ] Have I checked file read permissions under the **actual process identity**, not just my own account?
- [ ] Have I prevented privileged processes from auto-reading config files in untrusted directories?
- [ ] Have I identified keys capable of side effects (plugin path, output dir, endpoint)?
- [ ] Have I avoided committing real passwords/tokens into sample config files or image layers?
- [ ] Have I avoided printing CLI secrets, full `Env:`, or sensitive merged config to logs?
- [ ] If a secret is exposed, do I know how to report, revoke, and rotate it per policy?
- [ ] Do I have a way to diagnose **effective config sources** without exposing sensitive values?
- [ ] Do I record working directory, tool version, schema, and per-key sources when reproducibility is needed?
- [ ] For CI, do I declare variables/dependencies per job rather than relying on a personal shell profile?
- [ ] For containers, do I know exactly which env/files/secrets the runtime passed into the process?
- [ ] For services/scheduled jobs, have I verified the launcher, account, and environment of that exact process?
- [ ] Have I tested default-only, file-only, env override, CLI override, and invalid config?
- [ ] Have I tested empty env, empty flag, duplicate keys, and unknown flags?
- [ ] Have I tested paths with spaces, missing files, and inputs with special characters?
- [ ] Have I avoided changing User/Machine registry or production `PATH` just to run labs?
- [ ] Have I checked exit codes and stderr on validation failure, not only stdout?
- [ ] With real I/O, do I handle errors at open/write time rather than relying solely on preflight checks?
- [ ] For persistent config changes, do I have review, audit, and a rollback plan?
- [ ] Do I avoid treating a config-demo success exit as proof that business processing succeeded?

### 30.1. Summary of the Three Sources in One Table

| Criterion | Argument/flag | Environment variable | Configuration file |
| --- | --- | --- | --- |
| Typical scope | Single invocation | Process and children per launcher | Multiple invocations while file persists |
| Delivery mechanism | Argument vector | Environment block | File path + parser |
| Override mechanism | Per tool parser | Per tool merge policy | Per file discovery/precedence |
| Quoting needed | Shell argument boundaries | When assigning/passing via shell | Filename and format parser |
| Presence check | Flag presence/parser | Env presence, distinct from empty | File/key presence |
| Notable risk areas | History/process args/logs | Child inheritance/debug/logs | ACLs/VCS/backups/trust |
| Proper observation | Arguments + parser trace | Target process environment | Actual opened file and schema |

**Conclusion:** configuring tools via **arguments, environment variables, and files** involves three related yet independent mechanisms. Arguments bind to a single invocation, environment binds to the process/launcher, and files store data for the application to read explicitly. Tools must have a **clear contract for key names, syntax, defaults, precedence, empty/null handling, merging, and validation**; there is no universal precedence rule across all tools. When working in Bash, PowerShell, CMD, CI, or containers, pass data across boundaries cleanly, verify the real process's environment, choose trusted files/paths, protect secrets, and log provenance safely. **Verified effective configuration**, combined with least privilege and exit-code/output checks, is what makes automation reproducible and reliable.
