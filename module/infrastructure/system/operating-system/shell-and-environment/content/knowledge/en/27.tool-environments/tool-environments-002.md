# Configuration Precedence Order Is Decided by Each Application

## 1. Why Do Two Runs with the Same Config Variable Produce Different Results?

An engineer sets `APP_MODE=production` in a terminal, yet the program still starts in development mode. Another person edits `~/.config/tool/config.yaml`, yet a CI command still reads the project configuration. In another case, running a command from one directory finds the right server, while switching to another directory connects to a staging server.

These phenomena are not necessarily shell bugs. **Each application decides for itself where to obtain configuration, which source takes priority, when to re-read it, and how to resolve conflicts.** Common sources include command-line arguments, environment variables, project files, user files, system configuration, parameters passed by a launcher, and built-in defaults. There is no universal "CLI always beats environment, which always beats files" order across all tools.

This lesson belongs to the **Tool Environments** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module aims to master shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripting, and Bash/PowerShell differences for safe, verifiable automation. Here, the focus is on **determining and verifying the configuration precedence defined by the application itself**, rather than confusing shell rules with application rules.

### 1.1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **configuration source**, **scope**, **precedence**, **merge semantics**, and **effective value**.
- Explain why an environment variable existing does not guarantee the application uses it.
- Distinguish **`PATH` executable lookup** from **the configuration that the executable reads**.
- Identify configuration from CLI flags, environment, config files, profile/project, and defaults without assuming a fixed order.
- Understand that `.env` files, shell profiles, and launcher tools do not automatically form a single universal precedence system.
- Use appropriate observation commands to inspect configuration scope and origin in tools such as Git, npm, and pip.
- Test each hypothesis with isolated invocations, keeping secrets out of logs and leaving machine configuration intact.
- Write scripts and CI jobs with explicit config inputs, status checks, and reproducibility.

### 1.2. A Hypothetical Example to Frame the Problem

Suppose a program **ReportTool** (a fictional tool in this lesson) has a key `output_format`:

```text
Built-in default:         output_format = text
System config:            output_format = csv
User config:              output_format = json
Project config:           output_format = yaml
Environment:             REPORTTOOL_FORMAT=xml
Command line option:      --format jsonl
```

**You cannot determine the effective value from that list alone.** You must check what ReportTool defines: does CLI override everything? Is the project file even read when `--format` is passed? Is environment only used when no file exists? Is there a policy rejecting certain sources in secure mode?

Only if ReportTool's documentation states *"CLI overrides environment, environment overrides project configuration, project overrides user configuration, otherwise use default"* can you deduce the result `jsonl`. That is a **hypothetical contract for the example**, not a universal rule.

## 2. Five Concepts Commonly Conflated as "Precedence"

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Source** | Where did the value come from? | `--format json`, `APP_FORMAT`, `config.yml` |
| **Scope** | Who does it apply to and for how long? | One process, one project, one user, entire machine |
| **Precedence** | When multiple sources set the same key, which wins? | Only as published by the tool |
| **Merge semantics** | Replace whole object or merge per key/list? | Map merge, list append, first-match |
| **Effective value** | What value is the command actually using? | JSON during a specific command run |

### 2.1. Broad Scope Does Not Mean High Precedence

**System-wide** configuration has broad scope, yet an application may prioritize a project file so each project can customize itself. Conversely, an organization-wide security policy may **forbid** user overrides even via environment variables or flags. This is an application/deployment policy decision.

Do not translate "system-level" into "highest priority" or "project-level" into "always strongest."

### 2.2. Read Later Does Not Guarantee Higher Priority

One application may load a system file and then a user file using **last assignment wins**. Another application may use **first nonempty value wins**: once an environment variable is found, it skips subsequent files. A third tool may merge files piece by piece.

"Read later" and "higher priority" are equivalent only if you know the application's load/merge policy. Do not infer order merely from seeing files opened in a trace log.

### 2.3. Having a Value Present and Accepting That Value Are Two Different Things

Source A might set `timeout=abc` while the application requires an integer. Some tools error immediately; some fall back to default; some discard the invalid key and check lower-priority sources. Everything depends on the **application's validation/fallback rules**.

Therefore, checking that a variable exists with `echo` does not prove the application accepted that value.

### 2.4. Precedence Is Often Computed Per Key, Not "Whole File"

Suppose a project file sets only `timeout`, while the user file sets `proxy`. Even if project has higher precedence, the application may use `timeout` from project and `proxy` from user. This is **per-key merging**, not "the project file wins so all user values vanish."

For nested objects or lists, outcomes can differ: the application might replace the entire map, deep-merge, append lists, or treat a higher-layer list as replacing a lower-layer list. You must check the rules **for each config type**.

### 2.5. Different Configurations Can Be Resolved at Different Times

An application may read environment **at startup**, config files **when opening a project**, and certain options **when handling each request**. Editing a file after the program starts does not necessarily take effect immediately. Likewise, changing an environment variable in a parent shell does not push changes into child processes **already running**.

**When configuration is read** is part of the contract; do not assume "the value was edited" means the running process already received it.

## 3. Layered Model: The Application Makes the Final Decision

```mermaid
flowchart TD
    A["User / CI / service"] --> B["Shell, IDE, or launcher"]
    B --> C["Executable resolved via PATH or explicit path"]
    C --> D["Application starts"]
    E["CLI flags and arguments"] --> D
    F["Process environment"] --> D
    G["Project config / explicit config"] --> D
    H["User and system config"] --> D
    I["Defaults / policy / runtime API"] --> D
    D --> J{"Application load, precedence, merge, validation rules"}
    J --> K["Effective configuration"]
    K --> L["Command behavior / output / exit code"]
```

The diagram shows two boundaries:

1. **Shell/launcher** decides which executable runs and how environment/arguments are passed.
2. **Application** decides how to resolve the configuration sources it supports.

A tool may also have **plugins**, **wrappers**, **SDKs**, **remote policies**, or **server-side config**; those sources do not appear in this simplified diagram yet can still have an impact. Nor do they create a single universal ordering rule across applications.

### 3.1. A Mental Formula, Not a Mandatory Algorithm

```text
effective_config =
  resolve(
    recognized_sources,
    key_specific_precedence,
    merge_rules,
    validation_rules,
    current_execution_context
  )
```

Not every program literally has a `resolve` function like this. The formula helps learners ask the **right questions**, instead of guessing order from filenames, dots in `.env`, or another tool's conventions.

## 4. Common Application Configuration Sources

| Source | Example form | What to check |
| --- | --- | --- |
| **CLI flag/argument** | `tool --format json` | Supported? Allowed to override policy? |
| **Environment variable** | `TOOL_FORMAT=json` | Exact variable name, case, did process receive it? |
| **Explicitly specified config file** | `tool --config ./ci.yml` | Replaces or supplements auto-discovery? |
| **Project/workspace file** | `./tool.yml`, `.toolrc` | How is project root determined? Walks parent dirs? |
| **User file** | `~/.config/tool/config.yml` | Which `HOME`/XDG/`APPDATA` is used? |
| **System file** | `/etc/tool.conf` | Does admin policy lock config keys? |
| **Application defaults** | `timeout=30` | Changes across versions or platforms? |
| **Profile/launcher/wrapper** | Startup script setting vars/flags | Who creates those vars/flags and when? |
| **Remote/managed config** | Server, secret manager, policy service | Caching, TTL, overrides, or dedicated precedence? |
| **Plugin/extension** | Hooks or extra config | Modifies values after main config is loaded? |

### 4.1. Not Every Application Supports Every Source

One tool may accept **only** flags, another reads files + variables, a daemon may receive config primarily from a service manager, and an in-process library may be configured via an object API. You cannot conclude "there is no `.toolrc` file so the tool must be using an environment variable."

### 4.2. A Plausible-Looking Variable Name May Have No Effect

Suppose you set `MYAPP_TIMEOUT=10`, but the application only reads `MYAPP_REQUEST_TIMEOUT`. The first variable exists in the environment, yet it is **not part of the application's configuration interface**.

Check the help/reference for the exact version; do not guess a variable name and conclude from a single successful run that the variable was accepted.

### 4.3. Environment Variables Are Not Automatically Configuration

The shell knows how to store and pass environment variables. Whether an application **reads a variable** and **how it prioritizes it** is up to the application. For example, many tools read `HOME` to locate files, which is different from letting `HOME` override an `endpoint` key.

Similarly, a variable may only **select a path to config**, rather than supplying a config key's value directly.

## 5. `PATH` Determines Command Lookup, Not Config Precedence

Someone runs:

```text
tool --version
```

sees a different version from a teammate's machine, and concludes "the config file is not being prioritized." First, determine **which executable the `tool` command is actually running**. Another installation in an earlier `PATH` directory might come first, or the shell might have a same-named alias, function, or shim.

### 5.1. Two Independent Orders

| Question | Who is primarily responsible? | Example |
| --- | --- | --- |
| **What does the name `tool` point to?** | Shell/OS, `PATH`, alias, function, command cache/shim | `tool` from `/opt/old/bin` instead of `/opt/new/bin` |
| **Where does executable `tool` get `endpoint`?** | The tool itself and its config/launcher layers | Project file or environment |

Changing `PATH` order can **change the tool version**, which in turn alters its config rules. However, `PATH` does not become a "config precedence tier" simply because a different executable ran.

### 5.2. Checking in Bash

```bash
type -a tool
command -v tool
printf 'PATH=%s\n' "$PATH"
```

Replace `tool` with a **known** program name in these examples. `type -a` is a utility commonly available in Bash that lists matching aliases/functions/executables; `command -v` shows how the shell resolves the command name. Neither proves which configuration is effective.

If Bash has a hash table caching located command paths, changing `PATH` and shell caching can affect observations. Re-verify intentionally without modifying system-wide profiles.

### 5.3. Checking in PowerShell

```powershell
Get-Command tool -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source

$env:Path -split ';'
```

In PowerShell, aliases, functions, cmdlets, and executables follow command-name resolution rules. `Get-Command -All` reveals overlapping definitions. On Windows you can also run `where.exe tool` for executables located by Windows rules; `where.exe` does not find PowerShell aliases or functions.

### 5.4. Version Is an Input to Precedence Rules

Even when two machines invoke the same executable name, different versions can:

- Rename supported environment variables.
- Drop a legacy config search location.
- Change list merging behavior.
- Enable a new default or tighten security policy.
- Change the syntax of config inspection commands.

Record the **executable path, version, OS, and shell** in any bug reproduction report. Do not assume new-version docs fully describe old-version behavior.

## 6. Process Environment: Who Passes What to Whom?

When a shell launches a child program, the program typically receives **a copy of the process environment at creation time**. Variables from the user account, terminal, IDE, container runtime, or CI may be assembled or overridden before the process receives them.

### 6.1. Bash: Unexported Shell Variables vs. Environment Variables

```bash
TOOL_MODE=local
printf 'Shell variable: %s\n' "$TOOL_MODE"

# In Bash, unexported variables do not automatically appear in child processes:
env | grep '^TOOL_MODE=' || true

export TOOL_MODE
env | grep '^TOOL_MODE=' || true
```

This snippet intentionally modifies a variable **in the current test session** without persisting it. If `TOOL_MODE` was already set/exported earlier, the initial state check will differ; practice in an isolated terminal without sensitive configuration.

**Note:** `env` displays many variables that may contain secrets. The example uses `grep` to filter for the demo variable name only; do not run bare `env` and paste all output into public logs.

### 6.2. Bash: Variable Scoped to a Single Invocation

```bash
TOOL_MODE=ci env | grep '^TOOL_MODE=ci$'
```

A variable assigned before a command name applies to the environment of **that command invocation**. This is convenient for testing a setting without editing `~/.bashrc` or global files.

However, if the application does not read `TOOL_MODE`, the test only proves the variable reached the `env` process—**not that the real application uses it**.

### 6.3. PowerShell: `$env:` Modifies the Process Environment

```powershell
$previous = [Environment]::GetEnvironmentVariable(
    'TOOL_MODE', 'Process'
)

try {
    $env:TOOL_MODE = 'ci'
    [Environment]::GetEnvironmentVariable('TOOL_MODE', 'Process')
}
finally {
    if ($null -eq $previous) {
        Remove-Item Env:TOOL_MODE -ErrorAction SilentlyContinue
    } else {
        $env:TOOL_MODE = $previous
    }
}
```

Key point: **process environment variables do not share the same lexical scoping rules as regular PowerShell variables**. If you modify `$env:TOOL_MODE` inside `& { ... }`, do not assume it reverts automatically when the scriptblock exits. The pattern above saves the prior value, uses `try/finally`, and restores explicitly.

In Windows PowerShell 5.1, empty-string assignment and env deletion can differ from PowerShell 7; the pattern uses `Remove-Item` when the variable was originally absent to avoid leaving stale state behind.

### 6.4. Windows User/Machine Environment vs. Current Process

```powershell
[Environment]::GetEnvironmentVariable('TOOL_MODE', 'Process')
[Environment]::GetEnvironmentVariable('TOOL_MODE', 'User')
[Environment]::GetEnvironmentVariable('TOOL_MODE', 'Machine')
```

In PowerShell on Windows, these three calls query different targets for **observation**. Writing a value to User or Machine does not push changes into already-launched services, IDEs, or terminals. New sessions also depend on the launcher and environment policies.

Do not edit Machine environment or the registry merely to investigate a tool's precedence order.

### 6.5. CMD: `set` vs. Persistent Variables

```bat
set "TOOL_MODE=demo"
echo %TOOL_MODE%
```

In `cmd.exe`, `set` changes the environment of the current session and its child processes, not persistent account configuration by default. To test within a temporary batch scope:

```bat
@echo off
setlocal
set "TOOL_MODE=demo"
echo Mode in batch: %TOOL_MODE%
endlocal
```

Environment mechanics do not answer "does the tool prioritize `TOOL_MODE` or the config file": that remains the tool's decision.

### 6.6. Running Parent Processes Can Hold Stale Environments

You update your account's environment configuration, then open a new terminal tab **inside an IDE that was already running**. That tab may inherit variables from the **older IDE process**, rather than the latest settings. Therefore, distinguish:

- The value saved in the variable store.
- The value the launcher process actually holds.
- The value the tool process receives.
- The value the tool actually uses after reading other config sources.

To pinpoint where a fault lies, inspect each boundary rather than repeatedly editing the variable.

## 7. `.env` Files Are Not Automatically Read by Shells or Every Application

A file like:

```dotenv
TOOL_MODE=development
TOOL_ENDPOINT=https://example.invalid
```

is merely a **text file following a convention defined by a loader**. Bash does not automatically read `.env` files in every directory; PowerShell does not apply them automatically; native applications are under no obligation to understand that format.

### 7.1. Who Loads `.env`?

An application/framework might include a `dotenv` library; an IDE might have an environment-loading feature for run configs; a container tool might read the file with its own semantics. These cases **do not necessarily share rules**:

- Is the file searched in current working directory, project root, or an explicit path?
- Is it loaded on module import, process startup, or before each task?
- Does it overwrite variables already present in the environment?
- Does it support quotes, escapes, Unicode, variable interpolation, and multiline values?
- Are variables exported to child processes or kept only in a config object?

You cannot deduce the answers from the `.env` extension alone.

### 7.2. Two Opposite Loading Policies Are Both Reasonable

Hypothetical example with `TOOL_MODE`:

| Loader policy | Environment already has `production` | `.env` file says `development` | Result |
| --- | --- | --- | --- |
| **Fill missing only** | Yes | Yes | `production` |
| **Override existing** | Yes | Yes | `development` |

Either policy can be implemented depending on the library or option. Therefore, "shell variables always beat `.env`" **is not a law**. Check the loader for the exact app and version.

### 7.3. Do Not `source` an Untrusted File to "Apply Env"

In Bash, `source file` or `. file` **executes the file as shell code**, rather than merely parsing `KEY=value` data. If the file contains commands, command substitutions, redirections, or dangerous shell syntax, it can run with your current privileges.

**Do not automatically `source` `.env` files downloaded from the Internet or received from untrusted sources.** Use the application's parser under a known contract, control read permissions, and keep secrets out of source control.

### 7.4. A `.env` File Is Not Synonymous with Application Config Files

An application may read values directly from YAML/JSON/TOML without touching the environment; another app may load `.env` and then read environment; another may use both with specific precedence. Those two paths create **different resolution pipelines**, so the same key name may not yield the same behavior.

## 8. Finding Config: Current Directory, Project Root, `HOME`, and XDG Are Not the Same

A correctly named file in the wrong search location can still be **completely ignored** by the application. Before debating precedence order, verify **whether the application even discovered that source**.

### 8.1. Current Working Directory Is a Process Attribute

In Bash:

```bash
pwd
printf 'HOME=%s\n' "$HOME"
```

In PowerShell:

```powershell
Get-Location
$HOME
[Environment]::CurrentDirectory
```

PowerShell's current location and the current directory used by some .NET/native APIs can **differ in certain contexts, hosts, or providers**. Do not assume every application looks for config in the same place just because the PowerShell prompt shows directory A.

### 8.2. Project Files May Be Searched in Current Directory or Upward Through Parents

Some tools look for a project marker first (for example, a directory containing a project manifest) and load config from there. Other tools walk upward from the working directory through parent directories, stopping at the filesystem root, repository root, or home. Some tools only read config when given an explicit flag.

Example project:

```text
/work/project/
  config.tool
  src/
    module/
```

If `tool` is invoked from `/work/project/src/module`, three outcomes are possible depending on the rules:

- The tool walks upward and loads `/work/project/config.tool`.
- The tool inspects only the working directory and **does not find** the config.
- The tool obtains the project root from another parameter/metadata and loads the corresponding file.

Do not ascribe "automatically walks up to Git repository root" behavior to every CLI unless the application documents it.

### 8.3. `HOME`, `USERPROFILE`, `APPDATA`, and XDG

Some Unix applications use `HOME`/`XDG_CONFIG_HOME` to locate user files. Windows applications may use `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, the registry, or known-folder APIs; cross-platform applications may use OS-specific rules.

The **XDG Base Directory Specification** defines a convention for a subset of applications; it does not force every tool to follow it. Setting `XDG_CONFIG_HOME` does not mean every Windows and Unix application will change its config path.

### 8.4. Flag-Specified Config May Replace or Supplement Discovery

Two tools may both accept `--config ./custom.yml` yet interpret it differently:

1. **Exclusive:** loads only the custom file, disabling auto-discovery.
2. **Supplemental:** loads default files and then merges the custom file.
3. **Priority list:** reads the custom file first, falling back to other files for missing keys.
4. **Per-command:** only certain subcommands honor the flag; others have separate logic.

Before concluding `--config` "has the highest priority," verify whether it **replaces the source set or overrides specific values**.

### 8.5. `include` and `import` Can Introduce Another Precedence Layer

Example file:

```yaml
# Hypothetical structure; not a schema of any specific tool
include:
  - common.yml
timeout: 10
```

A tool might apply `common.yml` first and let `timeout=10` override it, apply the include afterward, or forbid includes for security reasons. An externally specified file might also include another file via a path **relative to the file containing the include** rather than the working directory.

You must know the include path resolution mechanism, load order, cycle handling, and allowed read scope. Do not assume "the last config file" always wins while ignoring includes.

## 9. Merging by Key, Lists, and Nested Objects

When multiple sources contain configuration, "precedence" is rarely a whole-file selection. The model below illustrates **three different merge behaviors**, entirely dependent on the application:

```yaml
# lower layer
server:
  host: service.internal
  port: 8080
plugins:
  - audit
  - metrics
```

```yaml
# higher layer
server:
  port: 9090
plugins:
  - tracing
```

### 9.1. Shallow Merge: Upper Object Replaces Lower Object Entirely

The result may be:

```yaml
server:
  port: 9090
plugins:
  - tracing
```

The `host` key disappears because the higher-layer `server` object replaces the entire lower-layer object. Not every application deep-merges.

### 9.2. Deep Merge: Only Inner Keys Are Replaced

The result may be:

```yaml
server:
  host: service.internal
  port: 9090
plugins:
  - tracing
```

This shows **deep merge for objects**, combined with a hypothetical **replace list** policy for `plugins`.

### 9.3. List Append: Plugins from Multiple Sources Coexist

Another tool might preserve:

```yaml
plugins:
  - audit
  - metrics
  - tracing
```

Yet the app might also deduplicate, prioritize load order, or treat the list as a set. Do not infer that **all lists append** just because one list key in the same app appends elsewhere.

### 9.4. `null`, Empty Values, and Missing Keys Differ

A source contains:

```yaml
proxy: null
timeout: 0
name: ""
```

These three values **differ from omitting the key**. One application treats `null` as "clear inherited value"; another treats it as missing and falls back; another rejects it. `timeout: 0` may mean disable timeout, immediate timeout, or an error depending on the contract.

When testing precedence, do not test only ordinary string values. Test **missing keys, empty values, invalid values, and `false`/`0` values** against the application's rules.

### 9.5. Ordering Between Two Files at the Same Level Also Needs Rules

An application may accept multiple files in a list:

```text
tool --config base.yml --config deploy.yml
```

Some tools take only the last file, some merge multiple files in order, and some error on repeated flags. Similarly, multiple environment variables with similar prefixes might map to the same key and be rejected. **Do not assume "the later flag wins"** without reading the CLI specification.

## 10. Precedence Sources Can Vary by Subcommand and Target

In many applications, a `tool` command has subcommands:

```text
tool run
tool build
tool deploy
tool config
```

Each subcommand may:

- Support only a specific subset of flags.
- Read a different configuration file.
- Use different defaults for the same key name.
- Pull additional config from project, workspace, account, or remote sources.
- Send requests to a server; the server enforces policy **after** the client resolves local config.

In a hypothetical example, `tool deploy` might enforce an organization-managed target even though `tool run` lets `TOOL_TARGET` override it. Thus the rule "`TOOL_TARGET` always beats config file" may hold for one subcommand and fail for another.

### 10.1. Client Config Is Not Necessarily Server Config

A CLI might read `--region` to **choose an endpoint**, while the server still enforces policies on quotas, permissions, or org settings. Output from `config get region` on the client does not prove the server is applying that region if the server has its own routing or policy.

### 10.2. Locked Policies and Disallowed Sources

A setting like `allow_insecure_tls=false` may be **locked** by security policy. If a tool rejects `--allow-insecure-tls` in a managed environment, that is not necessarily a precedence bug; it may be intentional enforcement.

Do not attempt to bypass policy by editing hidden config files, registry entries, or startup scripts. Identify the configuration owner and request changes through the proper process.

### 10.3. Runtime Overrides May Not Persist

A `--timeout 5` flag may apply to **one command** without writing back to a config file. A command like `tool config set timeout 5`, if supported, may write to a specific **store** and affect subsequent invocations.

Do not confuse "the command ran with the new value" with "configuration was permanently updated." In hands-on exercises, prefer **temporary** flags/env rather than writing machine-wide config.

## 11. Git: An Example with Multiple Config Levels and Sources

Git is a useful example because it has multiple config levels as well as **dedicated environment variables** affecting specific behaviors. Even within Git, however, there is no single statement "every setting follows CLI > env > repo > user > system" for every feature.

### 11.1. Common Git Config Levels

| Level | Scope | Notes |
| --- | --- | --- |
| System | Git/OS installation | Applies across users in the installation environment |
| Global | Current user account | May include home/XDG-style locations depending on Git |
| Local | Current repository | Typically in the repository's config |
| Worktree | Individual worktree when enabled | Not all repositories enable this mechanism |
| Command | Config passed on the Git invocation, e.g., `-c` | Applies only to that invocation |

For **config values sharing the same key in loaded files** under Git's standard rules, more specific levels generally take precedence over broader levels; depending on worktree settings and options, command-level config can override file values. However, Git also has includes, environment variables, conditional repo configs, and specialized APIs: **check the specific key and command**.

### 11.2. Observing a Key Without Modifying Files

If Git is installed:

```bash
git --version
git config --show-origin --get core.autocrlf
```

`--show-origin` shows the corresponding file or configuration source when the key has a value. If the key **does not exist**, `git config --get` can return a non-zero exit code with no output; do not treat that as a broken Git installation.

**Do not publish raw `git config --list` output from a real machine without inspecting it first:** it may contain private URLs, emails, credential-related fields, or sensitive environment values.

### 11.3. Overriding for a Single Git Invocation

```bash
git -c core.quotePath=false config --get core.quotePath
```

This example only **reads** a value under a temporary override without writing to `.git/config` or global config. `core.quotePath` is a Git key controlling how path names are displayed in certain contexts; it is not a shell environment variable.

Do not treat `git -c ...` as a way to write persistent config. Making a persistent change is a separate configuration action requiring the right scope and write permissions.

### 11.4. Git Environment Variables Have Specific Semantics, Not the Full Config Table

For example, Git has environment variables for **repository paths**, **author/committer identity**, or config lookup behavior. They do not necessarily map 1:1 to `git config key=value`, and their precedence can depend on the command being run.

Do not assume you can take any `user.name`, `core.editor`, or `remote.origin.url` key, uppercase it as an environment variable, and expect an override to succeed.

### 11.5. `includeIf` and Worktrees Require Empirical Observation

Git supports conditional includes—for instance based on repository path or branch in certain versions. A user config can therefore **indirectly load extra files**, producing values not visible in the main file.

A sound diagnostic approach is to observe the **specific key with its source/scope**, in the **exact repository and executable version**, rather than reading a single global file and assuming the full state.

### 11.6. Avoid Modifying Git Config Outside Exercise Scope

Commands like `git config --global ...` or `git config --system ...` can affect other work, commit signing, proxies, paths, and security behavior. In this lesson, use only **read-only** commands and temporary `-c` overrides.

## 12. npm: Config Precedence Has npm-Specific Rules

npm provides another multi-source example. In common npm versions, npm documentation describes a typical configuration hierarchy from highest to lowest precedence consisting of **command-line flags, npm-recognized environment variables, and project, user, global, and built-in `.npmrc`/config files**. This is an **npm rule**, not a universal CLI rule.

### 12.1. npm Sources Worth Distinguishing

| npm source | Example form | Point to note |
| --- | --- | --- |
| CLI option | `npm --audit=false ...` | Applies only to that invocation |
| npm-read environment | `npm_config_audit=false` | Naming/type conversion follows npm |
| Project `.npmrc` | Project file | Affected by context and execution mode |
| User `.npmrc` | User file | Location can be changed via config/npm options |
| Global `npmrc` | Installation-level config file | Not specific to individual projects |
| Built-in defaults | Values provided by npm | Can change across versions |

A notable detail: **project `.npmrc` is not always read the same way**, such as when npm runs in global mode. You must check the version and invocation style rather than relying solely on the filename.

### 12.2. Observing a Key Without Writing Config

If npm is installed:

```bash
npm --version
npm config get audit
```

`audit` is a relatively safe illustrative key for read-only inspection, typically boolean. To test an invocation-only override:

```bash
npm --audit=false config get audit
```

This illustrates **npm syntax**; if the target npm version does not support that behavior, consult the docs for that specific version. Do not write to `.npmrc` just to see whether a flag beats a file.

### 12.3. An Appropriately Prefixed Environment Variable

In Bash you can test a variable for a single process:

```bash
npm_config_audit=false npm config get audit
```

This example does not persist any variable. However, **do not assume any arbitrary `npm_config_XXX` name is a valid npm key**. Check the option name, value type, case handling, and how the corresponding npm version processes it.

### 12.4. Do Not Dump npm Config for Public Sharing

Keys related to registries, scopes, tokens, or auth can be sensitive. Commands that print **all** configuration or file paths can expose internal details if pasted into an issue tracker.

Prefer inspecting a **single non-sensitive key**. If detailed diagnostics are unavoidable, store them locally per security policy and redact URLs, tokens, usernames, or sensitive paths before sharing.

### 12.5. npm Config Differs from Shell `PATH` and Node Runtime Config

You may have multiple `npm` executables on `PATH`, each paired with a different Node/npm version and default rules. A variable like `NODE_OPTIONS` pertains to the Node runtime, **not every npm configuration key**. Do not collapse them into one precedence order simply because they belong to the JavaScript ecosystem.

## 13. pip: CLI, Environment, and Multiple Config File Locations

pip also supports configuration from **command line**, **environment variables**, and **config files**. Common pip versions describe a general precedence from highest to lowest of **CLI options, environment, and config files**; within config files there may be global, user, site/virtual-environment locations, and a location specified via `PIP_CONFIG_FILE`. Those files follow a **load order defined by pip**.

### 13.1. This Is Not a General Python Rule

pip's ordering is **pip's configuration interface**. It cannot be used to infer precedence for the Python interpreter, `pytest`, `ruff`, `black`, or any tool installed by pip. Each tool may handle config files, environment, and flags differently.

### 13.2. Check Version First, Then Inspect Sources If Needed

```bash
python -m pip --version
python -m pip config debug
```

`python -m pip` ties pip to the **invoked Python interpreter** rather than an unrelated `pip` executable elsewhere on `PATH`. `pip config debug` lists config file locations and known values where supported.

**Security warning:** debug output can include user paths, index URLs, credentials, or private data. **Do not copy raw output** into public channels; extract only what is needed with secrets redacted.

### 13.3. `PIP_CONFIG_FILE` Controls Where Files Are Found

In pip versions that support it, `PIP_CONFIG_FILE` **specifies a configuration file to load under pip's rules** and can alter the order or set of files read. It is not an ordinary numeric value like timeout.

Do not assume "explicit config file" means "always skips all default files": verify the actual pip version's behavior. Likewise, a virtual environment can have its own site config and alter applicability.

### 13.4. Do Not Run `pip config set` on Shared Machines for Experiments

Write operations can alter proxies, index repositories, certificates, or timeouts for other tasks. Safe practice prioritizes **observation**, recording source/key, and using temporary invocations when needed, rather than writing persistent config.

### 13.5. Be Careful with Package Index Policy

Changing index URLs to test precedence can cause pip to contact external systems, affecting supply-chain security and leaking metadata. Never test against an untrusted server or disable certificate checks just to prove which variable wins.

Use non-sensitive keys, or config-reading invocations that **perform no network/install operations**, when observing precedence.

## 14. A Useful Counterexample: GNU Make and Precedence-Altering Options

Some tools even allow **changing their own precedence rules via an option**. For example, in **GNU Make**, variables can come from environment, Makefiles, and the command line. Under typical behavior, variable assignments inside a Makefile can override values from the environment, whereas command-line assignments have different precedence. GNU Make has the `-e` option, which alters how environment variables are weighted; the `override` directive in a Makefile is yet another mechanism.

### 14.1. Illustrating the Concept, Without Modifying Real Makefiles

Suppose a Makefile contains:

```makefile
MODE = local
show:
	@printf 'MODE=%s\n' '$(MODE)'
```

And Bash invocations:

```bash
MODE=ci make show
make MODE=release show
```

The outcome depends on the **selected GNU Make**, other settings, assignment syntax, and options used. The example shows:

- An environment variable is present yet may **not beat** a Makefile assignment.
- A command-line variable can be handled by GNU Make at a different precedence tier.
- Using `make -e` or the `override` directive changes the rules again.

Do not generalize all of Make from those three lines. Nor should you run `make` in an unfamiliar repository: a Makefile can execute commands that write files, download packages, or alter the environment. This only illustrates **how precedence can be a property of both the tool and its options**.

### 14.2. Same Name Does Not Mean Same Evaluation Semantics

An environment variable `MODE=ci` enters Make as text; a `MODE` variable in a Makefile can be recursively expanded or simply expanded depending on the assignment operator. How it is **expanded later** is a separate issue from which source won.

This is an example where "config precedence" and "evaluation semantics" are two orthogonal axes.

## 15. Containers, CI, and Services: Multiple Layers Build the Environment Before the App Reads Config

In a CI job or container, the application's environment is often assembled from **multiple orchestration layers**: runner defaults, pipeline variables, environment-specific settings, runtime flags, secrets, entrypoint scripts, and in-image launchers.

Yet those layers only determine **the data the application receives**, not how the application combines it with its own config files.

### 15.1. Separating Three Stages

```mermaid
flowchart TD
    A["CI / container / service settings"] --> B["Build process environment and arguments"]
    B --> C["Entrypoint / wrapper / startup script"]
    C --> D["Application executes"]
    E["Mounted / packaged / project config files"] --> D
    F["Application defaults / remote policy"] --> D
    D --> G["Application applies precedence and validation"]
    G --> H["Effective settings"]
```

If a variable never reaches the process, the fault is in the **environment-construction layer**. If the variable reaches the process yet is overridden by a project file or unsupported by the app, the fault is in the **config-application layer**.

### 15.2. Docker Compose: Do Not Mix Up Interpolation and Container Environment

When using Docker Compose, there are at least two distinct needs:

1. Variables used to **substitute values in the Compose file** when building the service model (*interpolation*).
2. Environment variables **passed into the running container/process**.

They do not necessarily share the same source or precedence. A `.env` file used for interpolation does not automatically mean every line in it appears inside the container's environment.

Structural example:

```yaml
services:
  app:
    image: example/app:1.0
    environment:
      APP_MODE: production
```

Even when the container receives `APP_MODE=production`, the application can still read `config.yml` and pick a different value according to **its own rules**.

**Do not** deduce Compose rules from this single YAML snippet; `environment`, `env_file`, interpolation, image `ENV`, and command-line options have distinct semantics and precedence that can vary by Compose version.

### 15.3. CI Runners May Spawn a Fresh Process Per Step

In some runners, modifying the environment in one shell step lasts only for that step's process. The next step may start in a separate process with an environment rebuilt by the runner.

Example:

```bash
export TOOL_MODE=temporary
./tool --version
```

A **subsequent** CI step is not guaranteed to receive `TOOL_MODE`. You must use the runner's official **environment/outputs** mechanism to pass values between steps, rather than expecting `export` in one process to modify another process's environment.

### 15.4. Services Have Their Own Accounts and Environments

A Windows service, systemd service, or scheduled task may run under a different account and receive an environment built from manager configuration. Variables set in a personal terminal **do not apply automatically** to that service.

To investigate properly:

- Identify the **service account** and process-creation mechanism.
- Check arguments and config paths passed by the service manager.
- Determine the actual working directory and mounted/provisioned config files.
- Do not restart critical services just to see if a variable changed.
- When a persistent change is needed, use authorized deployment/config management procedures.

### 15.5. Container Image, Runtime, and Application Are Three Separate Places

An image may carry default environment variables, the runtime can override some variables, and an entrypoint script may set new variables before invoking the app. At the same time, the app may load config files from a volume. You cannot inspect only `Dockerfile ENV` and assert the app's effective value.

To prove what is happening, observe the **final process**, identify which files the app opened, and use app-supported diagnostic tools. Never expose secrets by dumping the entire container environment to logs.

## 16. IDEs, Plugins, and Wrappers: Config Modified Before Calling the Executable

Many developers invoke tools through an IDE or wrapper without noticing **automatic parameters** added on the way:

```text
IDE Run Configuration
     |
     +-- working directory
     +-- environment variables
     +-- executable path / SDK version
     +-- CLI flags
     +-- startup scripts
     v
Executable + application configuration
```

### 16.1. An IDE Can Change Both the Executable and Context

An IDE's integrated terminal and its `Run/Debug` feature **do not necessarily share the same environment**. A Run configuration can choose a different working directory, a different interpreter, add env vars or flags, or even run through a wrapper.

Thus, a command working in the integrated terminal while failing on clicking Run does not prove the application's config file is being read in the wrong order.

### 16.2. Wrappers Can Transform Parameters

A wrapper script:

```bash
#!/usr/bin/env bash
set -e
export TOOL_MODE=ci
exec /opt/tools/report-tool --format json "$@"
```

This is purely a structural example. If you invoke the wrapper rather than the executable directly, the tool sees `TOOL_MODE=ci` and `--format json` **set by the wrapper**, not chosen by shell precedence.

In production, a wrapper must also handle errors, quoting, locating a trusted executable, signals, and secrets. Do not copy `/opt/tools/report-tool` if that path does not exist.

### 16.3. PowerShell Wrappers Can Also Set Process-Wide Environment

A PowerShell function that changes `$env:TOOL_MODE` and runs a tool can affect subsequent calls in the same session if **not restored**. To scope it to a single invocation, isolate it or save and restore inside `try/finally`.

A wrapper printing `TOOL_MODE=ci` does not prove the app will use it; verify that the app actually recognizes that source and that no flag, file, or policy overrides it.

### 16.4. Shell Profiles Are Not Application "System Config"

Files like `~/.bashrc`, PowerShell profiles, or terminal configs can define aliases, alter `PATH`, export variables, and run startup scripts. They **shape the environment before the app runs** but are not necessarily part of the app's internal config chain.

**Interactive vs. non-interactive**, **login vs. non-login** sessions, CI shells, SSH sessions, and containers read different startup files. Do not conclude that a variable "is in my profile" means every command launched everywhere receives it.

### 16.5. Version Managers and Environment Managers

Version/environment managers can place shims on `PATH`, set variables, or select executables per project file. That often explains why two people with the same `config.yml` see different application behavior.

Before altering application config, verify the **actual executable and runtime** executing, not just the command name.

## 17. Workflow for Tracing the Origin of a Configuration Value

When someone reports "I set the environment variable yet the tool still reads the file," do not immediately rework your mental precedence table. Investigate **from the outside in**.

### Step 1 — Identify the Exact Program Running

Collect:

- Command name and **executable path** after shell resolution.
- Tool version/build, OS, runtime, and shell.
- Invocation path: terminal, IDE, CI, service, wrapper, or container entrypoint.
- Subcommand and passed flags (with secrets redacted).

Do not save only `tool --version` and omit the executable path. Two copies of the same version behind different wrappers/launchers can receive different environments.

### Step 2 — Identify the Specific Key and Expected Value

Example:

```text
Key:            output_format
Expected:       json
Observed:       text
Command:        report-tool export
Execution mode: CI / noninteractive
```

Inspect **one key** or a clearly related group of keys. Printing the entire config is noisy, risks leaking secrets, and makes conflicting sources harder to spot.

### Step 3 — List Sources the Application **Actually Supports**

Check the help/reference for that exact version:

- What is the CLI option named, and which subcommands accept it?
- Is the environment variable name recognized?
- What are the config file names and paths? Where are they searched?
- Are there system/user/project configs, or only one file?
- Are there explicit file flags, includes, or profiles?
- What are the defaults, and can policies lock options?

Do not populate a theoretical table with sources the tool does not even support.

### Step 4 — Verify Which Sources Are **Seen**

For environment, verify the tool process received the variable. For files, inspect the **paths the tool reports loading** or use an appropriate diagnostic mechanism. For CLI, verify the parser received the flag; wrappers sometimes swallow, rewrite, or inject flags.

Some tools offer `config get`, `config list`, `config debug`, `--verbose`, or `--show-origin`. Syntax and reliability vary by application. **There is no universal `tool config explain` command across all tools.**

### Step 5 — Obtain the **Effective Value** Along with Its Source If Available

Very helpful information looks like:

```text
effective.output_format: json
source: command-line
config_file: (not used for this key)
```

This is an **illustrative output sample**, not guaranteed output of any real tool. If the tool lacks provenance output, design single-source tests instead of guessing from a value seen in some file.

### Step 6 — Test a Controlled Change

Use a **non-sensitive** key in a test environment or with a single-invocation flag/env. Choose easily distinguishable values:

```text
default  = plain
user     = json
project  = csv
env      = yaml
cli      = xml
```

Change **only one source per test**. If two sources are changed at once, you can no longer prove which one won.

For programs with side effects, use only **read-only** subcommands to inspect config or run a dry-run simulation. Never run deploy, install, delete, or production requests just to test precedence.

### Step 7 — Inspect Merging, Validation, and Reload Timing

Once you have an effective value, check:

- Which value wins on key collision?
- Do keys absent from a higher source fall back to lower sources?
- Are objects/lists replaced or merged?
- How are empty values, `null`, and invalid types handled?
- Does the tool load config once at startup or reload dynamically?
- Can remote policies or plugins alter values after the file is loaded?

### Step 8 — Record a Reproducible Case File Without Secrets

A report sufficient for others to investigate should contain:

```yaml
# Example case record, not data from a real system
tool: report-tool
version: "2.x"
os: Windows
shell: PowerShell
entrypoint: CI step
working_directory: ./project
key: output_format
expected: json
observed: text
sources_checked:
  - command-line option
  - process environment
  - project config
config_origin_verified: false
secrets_redacted: true
```

Remember to distinguish **verified** from **hypothesized**. If there is no mechanism to verify origin, state that clearly rather than putting a guessed path into the `source` field.

## 18. Security: Precedence Sources Are Also Trust Boundaries

Configuration order affects more than convenience. It can govern **target networks, certificates, permissions, sensitive logs, execution directories, package indexes, and authentication mechanisms**.

### 18.1. Project Files Are Not Always Trusted Sources

A project cloned from an untrusted source can contain configuration files for editors, formatters, build tools, or package managers. If a tool auto-reads config from the working directory and that config can trigger scripts or plugins, opening or running in the project can alter execution behavior.

Therefore, do not casually run build/install commands in unfamiliar repositories just to investigate precedence. Read only permitted files, check schema/plugin hooks, and run inside an appropriately isolated environment.

### 18.2. Environment Variables Can Contain Secrets

Variables such as tokens/passwords, private index URLs, internal endpoints, and cloud credentials can be passed to a process. Running:

```bash
env
```

or:

```powershell
Get-ChildItem Env:
```

can accidentally **print secrets**. Run full-listing commands only when authorized, keeping output local and permitted by security policy. In hands-on exercises, inspect **only a single demo variable name**.

### 18.3. Do Not Put Secrets in Command-Line Arguments When Better Mechanisms Exist

Command-line arguments can appear in process listings, CI logs, shell history, or telemetry depending on OS and permissions. Do not assume CLI flags are the safest place for tokens merely because flags have high precedence.

When an application supports a secret manager, credential helper, permissioned input file, or dedicated auth mechanism, use the system-recommended path. Never pass secrets into `--verbose` or `config dump` output to check values.

### 18.4. Config Files Can Inherit Unintended Permissions and Paths

If a config can `include` relative files or resolve paths via `HOME`/working directory, changing `HOME` or working directory can cause the tool to read a **different file**.

For privileged scripts, use trusted explicit config paths, check file ownership, and restrict allowed paths. Proper path quoting helps shell syntax, **not file safety verification**.

### 18.5. Do Not Delete Lower Sources to "Force Higher Sources to Win"

If a tool appears to prioritize the wrong key, deleting global config or editing another user's file can break unrelated commands. Determine the rule first; then modify **the single source in the right scope**, with backups/rollback and clear ownership.

### 18.6. Managed Mode and Locked Policies

An organization may enforce proxies, TLS validation, SSO, or trusted package registries. If an application locks those settings, an override flag having no effect is a **policy signal**, not a reason to look for workarounds.

Verify the conditions and contact the configuration owner when a change is truly needed. This lesson never recommends disabling certificate checks, moving secrets elsewhere, or altering shared machine configs for experimentation.

### 18.7. Config Injection vs. Command Injection

A string in a config file can alter **application behavior** without becoming a shell command. However, if config allows hooks/scripts, selects executables, or interpolates shell code, config contents can affect **command execution**.

Do not use `eval`, `Invoke-Expression`, `cmd /c`, or `source` on untrusted config content. Type constraints, proper APIs, and plugin/hook controls are independent of precedence.

## 19. Safe Lab: Proving a Hypothetical Precedence Rule

The goal is to **learn how to test a published rule**, not probe a machine by writing to system files. These examples use an in-memory PowerShell object, per-process Bash environment, and read-only Git/npm/pip commands when those tools are already installed.

### 19.1. Experiment A — Simulated Config Resolver in PowerShell

This is a **hypothetical application** with a rule we define ourselves: **CLI → Environment → Project → User → Defaults**, from highest to lowest.

```powershell
function Resolve-DemoSetting {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$Key,
        [Parameter(Mandatory)][hashtable]$Cli,
        [Parameter(Mandatory)][hashtable]$Environment,
        [Parameter(Mandatory)][hashtable]$Project,
        [Parameter(Mandatory)][hashtable]$User,
        [Parameter(Mandatory)][hashtable]$Defaults
    )

    $layers = @(
        [pscustomobject]@{ Name = 'CLI'; Data = $Cli }
        [pscustomobject]@{ Name = 'Environment'; Data = $Environment }
        [pscustomobject]@{ Name = 'Project'; Data = $Project }
        [pscustomobject]@{ Name = 'User'; Data = $User }
        [pscustomobject]@{ Name = 'Defaults'; Data = $Defaults }
    )

    foreach ($layer in $layers) {
        if ($layer.Data.ContainsKey($Key)) {
            return [pscustomobject]@{
                Key    = $Key
                Value  = $layer.Data[$Key]
                Source = $layer.Name
            }
        }
    }

    throw "No value for setting '$Key'"
}

$defaults = @{ mode = 'text'; timeout = 60 }
$user = @{ mode = 'json' }
$project = @{ timeout = 30 }
$environment = @{ mode = 'csv' }
$cli = @{ mode = 'yaml' }

Resolve-DemoSetting -Key mode -Cli $cli -Environment $environment `
    -Project $project -User $user -Defaults $defaults

Resolve-DemoSetting -Key timeout -Cli $cli -Environment $environment `
    -Project $project -User $user -Defaults $defaults
```

Expected logical output:

| Key | Value | Source | Explanation |
| --- | --- | --- | --- |
| `mode` | `yaml` | `CLI` | CLI has the key so it is selected first |
| `timeout` | `30` | `Project` | CLI/Environment omit it; Project has the key |

**Important:** this is **not** a model describing Git/npm/pip. We wrote the rule ourselves in `Resolve-DemoSetting`, so the output only demonstrates **how to read and test a defined rule**. Real tools may handle nulls, types, merges, validation, and policies differently.

### 19.2. Experiment B — Removing One Source and Checking Fallback

After running Experiment A in the same PowerShell session:

```powershell
$cli.Remove('mode')
Resolve-DemoSetting -Key mode -Cli $cli -Environment $environment `
    -Project $project -User $user -Defaults $defaults
```

Now `mode` is expected to be `csv` from **Environment**. Continue:

```powershell
$environment.Remove('mode')
Resolve-DemoSetting -Key mode -Cli $cli -Environment $environment `
    -Project $project -User $user -Defaults $defaults
```

The expected value becomes `json` from **User** because Project does not set `mode`. This exercise shows **omitting a key in a higher layer does not necessarily erase all values from lower layers**.

The function and hashtables live only in the test PowerShell session; the example **writes no registry keys, touches no YAML files, and makes no network calls**.

### 19.3. Experiment C — Difference Between Null and Missing Key

In the same session:

```powershell
$cli['mode'] = $null
$result = Resolve-DemoSetting -Key mode -Cli $cli `
    -Environment $environment -Project $project `
    -User $user -Defaults $defaults

"Source: $($result.Source)"
"Value is null: $($null -eq $result.Value)"
```

Under **this simulated rule**, null **still counts as a present key**, so the result has Source `CLI` and Value null. Another application might treat null as "no value" and fall back, or raise an error. Do not turn the demo's behavior into a universal rule.

### 19.4. Experiment D — Process-Only Environment in Bash

If Bash is available:

```bash
TOOL_MODE=experiment sh -c 'printf "Child sees: %s\n" "$TOOL_MODE"'
printf 'Parent sees: %s\n' "${TOOL_MODE-<unset>}"
```

This example demonstrates passing a variable to a **child process** without editing config files. The Parent line also depends on whether the variable existed beforehand; a command-scoped assignment **does not clear pre-existing config from the parent session**.

It does not prove a real tool named `tool` reads `TOOL_MODE`; `sh -c` is used solely to print the received environment value.

### 19.5. Experiment E — Temporary Git Override Without Touching Files

If Git is available:

```bash
git --version
git -c core.quotePath=false config --get core.quotePath
```

Expected output from `config --get` is `false`. No `git config --global` or `--system` commands are run.

This is a **Git-specific** example; do not assume every application has a `-c` flag with the same meaning.

### 19.6. Experiment F — npm CLI vs. Environment

If npm is available, try read-only invocations:

```bash
npm config get audit
npm_config_audit=false npm config get audit
npm --audit=true config get audit
```

In npm versions supporting these options, the latter two invocations illustrate temporary environment and CLI configuration. To prove a **direct conflict**, test with both sources active in an isolated environment and consult npm's rules.

Do not make `npm_config_audit` a global configuration, and do not use tokens or private registries as examples.

### 19.7. Experiment G — Which Python Does pip Belong To?

If Python and pip are available:

```bash
python -m pip --version
```

Observe the **path/version** of pip associated with the chosen interpreter. When multiple interpreters or virtual environments exist, `python` in your terminal and the Python used by an IDE/CI can differ.

Afterward, if needed, only **observe** config state via `python -m pip config debug` in accordance with your environment's security policy; never post the full output to public channels.

### 19.8. Recording Results by Hypothesis — Do Not Conclude by Guesswork

| Test | Hypothesis | What observation proves it? |
| --- | --- | --- |
| Remove CLI in toy resolver | Environment is the next source containing `mode` | Source changes to Environment |
| Also remove Environment | User wins for `mode` because Project omits it | Source changes to User |
| Set null in CLI | Toy resolver treats null as a present value | Source remains CLI |
| Assign var before Bash call | Child process receives temporary variable | Child output has the new value |
| Git `-c` | Override applies to one Git invocation | Value read within the same invocation |
| npm/pip | Exact tool/version matters | Tool's help/config diagnostics confirm |

None of these tests **alter system configuration**. Never run write/deploy commands or use real credentials just to discover precedence rules.

## 20. Self-Check Exercises with Answers

### Exercise A — Is There a Universal Precedence Order for Every CLI?

**Question:** A colleague says: "Just set an environment variable and it is guaranteed to beat config files unless a CLI flag is passed." Is that statement true for every tool?

**Answer:** **No.** Every application defines its own sources, order, merge rules, and policies. Some tools do not support that variable; some read project files after environment; some lock values by policy. Rules for Git/npm/pip do not automatically carry over to other tools.

### Exercise B — Is `PATH` a Config Precedence Tier?

You set `timeout=10` in a project file, yet `tool` still sees the default timeout. Why check `PATH`?

**Answer:** `PATH` confirms **which executable/version** is running. `tool` might resolve to an older version that does not support project files, yet `PATH` **does not itself decide** config values. Once the right executable is confirmed, inspect the application's config-reading rules.

### Exercise C — Environment Variable Exists Yet Has No Effect

In PowerShell, `$env:APP_MODE` prints `ci`, yet the app still runs in local mode. Has the app definitely received the variable?

**Answer:** Not necessarily. The shell you are reading may differ from the process that spawned the app; the variable may have been set **after the app started**, the app might not support that name, or another source took precedence. Check the **app process's** environment, official variable name, and effective setting.

### Exercise D — What If a Higher Source Omits a Key?

A hypothetical app uses **CLI → Environment → Project → User → Defaults**. `timeout` is set only in Project as 25 and Defaults as 60; higher layers omit `timeout`.

**Answer:** If the app uses **per-key fallback** as in the lesson's hypothetical rule, effective timeout is **25**, source Project. It does not mean all other User keys are discarded simply because Project contains one key.

### Exercise E — Null Differs from Missing Key

Using the toy resolver in section 19, if `Cli = @{ mode = $null }` and `User = @{ mode = 'json' }`, what is the source of `mode`?

**Answer:** **CLI**, because `ContainsKey('mode')` returns True even though the value is null. That is the **toy resolver's** policy; real apps may fall back or error on null.

### Exercise F — Two Merge Modes for the Same YAML

Lower file sets `server.host=A`, `server.port=8080`. Upper file sets only `server.port=9090`. If the tool uses **shallow replace** on the `server` object, does `host` remain?

**Answer:** Probably **not**, because the entire `server` object is replaced. With **deep merge**, `host` can be preserved from the lower layer. Saying "the upper file wins" is not enough to determine the result.

### Exercise G — Are Lists Appended or Replaced?

Base config has `[audit, metrics]`, project config has `[tracing]`. Is the result guaranteed to be all three plugins?

**Answer:** No. The app might **replace the list**, append, concatenate and deduplicate, or reject conflicts. You must check the **list-key merge rule** in the version being used.

### Exercise H — Does PowerShell Automatically Load `.env` Files?

You create a `.env` file next to your script, yet `$env:APP_MODE` is still empty. Is PowerShell broken?

**Answer:** No. PowerShell **does not load `.env` files by default** just because they exist. A supporting loader, IDE, launcher, or app is required, with specific syntax and override policy.

### Exercise I — Two Dotenv Loaders Can Give Opposite Results

Environment has `APP_MODE=production`; `.env` has `APP_MODE=development`. Loader X only fills missing variables, while Loader Y always overrides existing variables. What are the results?

**Answer:** With X, **production**; with Y, **development**. The `.env` filename does not decide the policy; you must know the loader and its options.

### Exercise J — Why Is `source .env` Not a Safe Data Parser?

A `.env` file comes from an untrusted repository. Should you run `source .env` to check precedence?

**Answer:** **No.** `source` executes the contents as **shell code** and can run commands rather than merely reading key/value pairs. Use a contract-compliant parser in a trusted environment and avoid executing config from unknown sources.

### Exercise K — Does Git `-c` Persist Config?

```bash
git -c core.quotePath=false config --get core.quotePath
```

**Answer:** No. Here `-c` sets config for **a single Git invocation**. It is not equivalent to `git config --global` or editing `.git/config`. This is Git-specific syntax, not a universal flag across applications.

### Exercise L — Do npm Rules Apply to pip?

Someone remembers that npm typically prioritizes CLI flags, env, and `.npmrc` files in a particular order and directly applies that order to pip.

**Answer:** Faulty reasoning. pip has its **own config sources and load order**, including supported pip config locations and `PIP_CONFIG_FILE`. To know precedence, check the exact **pip/version/interpreter** and pip's diagnostic tools; do not infer from npm.

### Exercise M — pip in IDE Differs from pip in Terminal

`python -m pip --version` in a terminal reports one path, while the IDE uses a different Python virtual environment. Are both places guaranteed to share the same pip config?

**Answer:** No. The interpreter/virtual environment and site/user config scopes can differ. Identify each environment's Python interpreter and how pip loads config; do not modify system pip to fix a wrong IDE context.

### Exercise N — Project Config Not Read After Changing Directories

A tool looks for `config.tool` only in the working directory. You run it from `project/src` instead of `project` and see defaults. Does project config have lower priority than defaults?

**Answer:** **Insufficient evidence.** The tool may simply have **failed to find** the file when run from `src`. Check config search paths, project root, and working directory. An undiscovered source differs from a read source losing precedence.

### Exercise O — Does an Explicit Config File Always Replace All Others?

An app accepts `--config custom.yml`. Does that guarantee user, system, and project files are no longer read?

**Answer:** No. One tool treats explicit config as **exclusive**, while another treats it as **supplemental** or as a fallback/priority layer. Verify the contract of that option and version.

### Exercise P — Case of `LC_ALL` and App Config

A Unix program has locale variable `LC_ALL=C`, while app config has `output_format=json`. Can you state a general rule that `LC_ALL` overrides `output_format`?

**Answer:** No. `LC_ALL` typically controls **library/application locale**, not the `output_format` config key by default. The program may use locale for number/date formatting, yet output format selection remains governed by the app's rules.

### Exercise Q — Docker Compose `.env` File and Container Environment

You see `APP_MODE=ci` in a `.env` file beside a Compose project. Is the process inside the container guaranteed to receive `APP_MODE=ci`?

**Answer:** No. Distinguish files used for Compose **interpolation** from **environment injection into the container** via appropriate mechanisms. Even when the container receives the variable, the application still applies its own precedence.

### Exercise R — Why Doesn't a Service Receive a New Variable?

You add `TOOL_MODE=ci` in a personal terminal; a Windows service running under another account keeps behaving as before.

**Answer:** Services typically have a **process environment created at launch time by the service manager**, often under a separate account. A variable in your personal terminal does not alter the service process's environment; inspect the launcher, account, arguments, config files, and service reload mechanism.

### Exercise S — What Risks Come from Printing All Config?

A colleague suggests running `env` and `npm config list` and pasting the raw output into a public chat channel to determine precedence.

**Answer:** It can expose **tokens, registry URLs, internal endpoints, user paths, or credentials**. Inspect only necessary keys, use safe provenance tools, redact secrets, and follow log access and retention policies.

### Exercise T — Writing an Investigation Report for Unexpected Configuration

A CI job running `report-tool` outputs `text` while the project file specifies `json`. List the investigation order **without modifying configuration**.

**Sample answer:** identify the executable path and version; check the job's shell/working directory; inspect CLI flags passed by the runner/wrapper; check the **process** environment variables; verify whether the project file was found and loaded; review user/system/default/policy sources supported by the tool; inspect effective value and origin if the app provides a mechanism; test a temporary value in an isolated environment; check exit codes and record **secret-redacted** evidence. Only after pinpointing the fault should the rightful owner update the appropriate source.

## 21. Checklist: Determining Configuration Precedence for a New Application

### 21.1. Before Changing Any Value

- **Right executable:** verified that the command name resolves to the intended binary, shim, alias, or wrapper?
- **Right version:** consulted documentation for the actual version/build and OS in use?
- **Right command:** does the invoked subcommand follow the same config rules as other subcommands?
- **Right context:** what are the working directory, project root, home directory, and execution account?
- **Right scope:** is the config scoped to one process, repository, user, machine, or service?
- **Supported sources:** which sources does the app actually read—CLI, env, config file, plugin, defaults, or remote policy?
- **Key names:** are flag/variable/config key names exact, properly cased, and typed?
- **File discovery:** did the app find the right config file, or is it searching another directory?
- **Environment variables:** did the variable reach the app process, or does it exist only in another terminal/IDE?
- **Startup:** does a loader actively read `.env`? Are profiles actually loaded in CI/non-interactive shells?

### 21.2. When Multiple Sources Set the Same Key

- **Precedence:** do you have evidence of the order from **this application's** docs/diagnostics?
- **Per-key:** verified the rule for the current key, rather than inferring from another key?
- **Merge:** are objects deep-merged or replaced as a whole? Are lists appended or replaced?
- **Missing/null:** are omitted keys, empty strings, `null`, `false`, and zero distinguished?
- **Includes:** are additional files loaded via `include` or conditional config?
- **Explicit config:** does an explicit path replace auto-discovery or add another layer?
- **Priority changes:** do any options, policies, or command modes alter the precedence rules?
- **Validation:** do wrongly typed values fail, fall back, or get implicitly coerced?
- **Timing:** does the app read values at startup or reload on demand? Has the running process picked up the change?
- **Final source:** can effective value and provenance be inspected via an appropriate diagnostic command?

### 21.3. When Automating with Bash, PowerShell, or CMD

- **Different shells:** have Bash, PowerShell, and CMD variable/quoting syntaxes been kept distinct?
- **Temporary environment:** using per-process assignment or `try/finally` save/restore instead of global edits?
- **Separate `PATH`:** separated executable lookup issues from application config reading issues?
- **CI steps:** do you know whether the runner preserves environment across steps?
- **Containers:** distinguished Compose interpolation, in-container variables, and app-internal precedence?
- **IDE/service:** checked executable, arguments, environment, and account created by the launcher/service manager?
- **Working directory:** do commands in cron/CI/services share the interactive terminal's working directory?
- **Results:** checked stdout/stderr and exit status on failure, not merely printed text?
- **Reproducibility:** clearly recorded version, command, config sources, test data, and outcomes?

### 21.4. Security and Handoff

- **Minimal impact:** used read-only commands or temporary overrides instead of modifying user/system/machine files?
- **Trusted sources:** avoided sourcing external files or running unverified build scripts?
- **No secret leaks:** redacted tokens, passwords, private URLs, and sensitive paths before sharing logs?
- **Administrative privileges:** avoided elevating or disabling security checks just to "force" a config to win?
- **Backup/rollback:** if persistent edits are unavoidable, recorded scope and rollback steps?
- **Policy:** if a key is managed/locked, respected organizational processes instead of bypassing them?
- **Evidence:** labeled conclusions clearly as **verified** facts versus hypotheses?

### 21.5. Decision Flowchart When a Config "Has No Effect"

```mermaid
flowchart TD
    A["Config value not as expected"] --> B{"Right executable and version?"}
    B -->|"No"| C["Check PATH, alias, shim, wrapper"]
    B -->|"Yes"| D{"Does the app support that source/key?"}
    D -->|"No"| E["Use a supported config interface"]
    D -->|"Yes"| F{"Did the source reach the right process/project?"}
    F -->|"No"| G["Check launcher, cwd, environment, file discovery"]
    F -->|"Yes"| H{"Are effective value and origin available?"}
    H -->|"Yes"| I["Check key-specific precedence and merge/policy"]
    H -->|"No"| J["Test each source in an isolated environment"]
    J --> I
    I --> K{"Is the value rejected or locked?"}
    K -->|"Yes"| L["Inspect validation or managed policy"]
    K -->|"No"| M["Edit the authorized source and re-verify"]
    L --> M
```

The flowchart does not mean every "locked" case should be changed—if a policy is mandatory, the right action may be to **leave it unchanged** and notify the owner. This is an investigation workflow, not an automatic recipe to override configuration.
