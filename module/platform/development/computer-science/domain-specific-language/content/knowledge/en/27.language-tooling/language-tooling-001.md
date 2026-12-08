# Command-Line Interface

A **Command-Line Interface (CLI)** is a way for users to interact with a program by entering commands and parameters in a terminal or shell. For a DSL (*Domain-Specific Language*) toolchain, a CLI provides a unified way to create projects, check syntax, perform semantic analysis, format code, generate code, build, run programs, and manage dependencies.

For example:

~~~bash
dsl init my-service
dsl check project.dslproj
dsl format src/
dsl generate --target typescript project.dslproj
dsl run examples/hello.dsl
~~~

A CLI can run on a developer's machine, in scripts, CI/CD, containers, or headless servers without a graphical interface. A good CLI needs consistent syntax, clear messages, meaningful exit codes, stable output, and automatable behavior.

## 1. The Role of a CLI in a DSL Toolchain

A DSL typically has multiple components: lexer, parser, semantic analyzer, validator, formatter, compiler, runtime, package manager, and language server. The CLI provides an entry point for users to invoke these capabilities.

For example, an infrastructure description project might consist of:

~~~text
infra/
├── project.dslproj
├── modules/
│   ├── network.dsl
│   └── database.dsl
└── services/
    └── api.dsl
~~~

Users can invoke the CLI to check the entire project, inspect the dependency graph, generate configurations for the target platform, or run simulations.

### 1.1. CLI and Graphical User Interface

A GUI provides buttons, menus, and visual windows. A CLI provides commands that can be saved, copied, chained, and executed automatically.

| Criterion | CLI | GUI |
|---|---|---|
| Interaction | Entering commands and parameters | Mouse, keyboard, menus |
| Automation | Convenient in scripts and CI | Usually requires dedicated automation |
| Repeatability | Exact executed commands can be saved | Hard to reproduce long sequences of actions |
| Server environments | Typically suitable | May require a display server |
| Feature discovery | Help, completion, documentation | Menus and visual interfaces |
| Feedback | Text, streams, exit codes | Visual components, notifications |

The CLI and GUI should share the same compiler core or application services. If each interface implements its own parser and business rules, results may become inconsistent.

### 1.2. User Groups

A DSL CLI can serve DSL authors, module developers, operations engineers, maintainers, tooling developers, and CI systems. These groups have different needs, but all need to know what a command does, what inputs it accepts, and what state it can modify.

## 2. Basic Structure of a Command

A command typically takes the form:

~~~text
program [global-options] <subcommand> [command-options] [arguments]
~~~

For example:

~~~bash
dsl --verbose check --format json project.dslproj
~~~

- `dsl` is the program name.
- `--verbose` is a global option.
- `check` is a subcommand.
- `--format json` is a command option.
- `project.dslproj` is a positional argument.

A CLI must clearly specify whether global options can appear before or after the subcommand. The same option should not be parsed differently depending on position without documentation.

### 2.1. Program Name

The program name should be short, easy to type, and consistent across the binary, package, documentation, error messages, and shell completion.

### 2.2. Subcommand

A subcommand represents an action:

~~~text
dsl init
dsl check
dsl format
dsl build
dsl generate
dsl run
~~~

Subcommands allow the tool to expand without creating a separate executable for each feature.

### 2.3. Positional Argument

Positional arguments are typically files, directories, module names, or resources:

~~~bash
dsl check src/main.dsl
dsl generate project.dslproj
dsl module add acme.logging
~~~

### 2.4. Option

Options adjust how a command operates:

~~~bash
dsl check --strict --format json project.dslproj
~~~

In this example, `--strict` enables a strict policy and `--format json` selects the diagnostics format.

## 3. Designing Commands and Subcommands

When a CLI has many features, commands should be organized into groups:

~~~text
dsl
├── init
├── check
├── format
├── build
├── generate
├── run
├── module
│   ├── add
│   ├── remove
│   └── list
├── schema
│   ├── validate
│   ├── diff
│   └── migrate
└── cache
    ├── inspect
    └── clean
~~~

### 3.1. One Command, One Clear Purpose

`dsl format` formats code; `dsl check` checks code; `dsl build` builds artifacts. If a single command simultaneously formats, migrates schemas, and deploys, its effects become hard to predict and difficult to use in scripts.

### 3.2. Consistent Naming

| Command | Meaning |
|---|---|
| `init` | Create an initial structure |
| `check` | Validate correctness |
| `format` | Format code |
| `build` | Build artifacts |
| `generate` | Generate code or resources |
| `run` | Run a program |
| `inspect` | Display information |
| `list` | List items |
| `add` | Add a dependency or component |
| `remove` | Remove a component |
| `migrate` | Convert schema or data |

### 3.3. Grouping by Domain

When the number of commands grows large, they can be grouped by domain such as `module`, `schema`, `cache`, or `plugin`. Grouping helps users discover features and reduces naming conflicts.

### 3.4. Aliases

Short aliases can be convenient, such as `dsl fmt` for `dsl format`. However, too many aliases make help hard to follow. Aliases must be clearly documented and should not change meaning across versions.

### 3.5. Default Command

If a user runs only `dsl`, the tool can print help or open an interactive mode. This behavior must be clearly defined; CLIs used in scripts should generally produce deterministic results and not wait unexpectedly for input.

## 4. Positional Arguments and Paths

Positional arguments fit the core inputs of a command:

~~~bash
dsl check project.dslproj
dsl format src/
dsl module add acme.logging
~~~

### 4.1. Required and Optional

Usage can indicate:

~~~text
dsl check [options] <file-or-project>
dsl format [options] <paths...>
~~~

Angle brackets typically denote required arguments; square brackets denote optional parts. Conventions must remain consistent in help output.

### 4.2. Paths with Spaces

Shells have their own quoting rules. For example, in PowerShell:

~~~powershell
dsl check "Computer Science Domain Specific Language/project.dslproj"
~~~

The CLI receives the list of arguments provided by the runtime; it should not manually split a command string on spaces.

### 4.3. Relative and Absolute Paths

The CLI must define whether paths are resolved relative to the working directory or the project root. A common policy is:

- User-supplied paths are resolved relative to the working directory.
- Internal paths within the project are resolved relative to the project root.
- Output paths are normalized and clearly displayed.

Error messages should show the resolved path so users can identify the exact file.

### 4.4. Globs and Multiple Files

Some shells expand patterns like `src/**/*.dsl` automatically, while some environments do not behave identically. If the CLI supports globs itself, it must define handling for subdirectories, unmatched patterns, duplicate files, and processing order.

### 4.5. Stdin

Some commands use `-` to read from standard input:

~~~bash
cat config.dsl | dsl check -
~~~

The CLI must document which commands support stdin, along with encoding, size limits, and empty input handling.

## 5. Options and Flags

Options control how a command executes. Two common forms are valued options and boolean flags.

### 5.1. Valued Options

~~~bash
dsl build --target typescript --output dist/
~~~

`--target` takes a target name; `--output` takes a path.

### 5.2. Boolean Flags

~~~bash
dsl check --strict
dsl format --no-write
~~~

Flags enable or disable a behavior. A single flag should not serve multiple unrelated purposes, such as acting as both dry-run and stdout-only printing.

### 5.3. Short Options

~~~bash
dsl build -o dist -t java
~~~

Short options are useful for frequent operations, but you should avoid creating too many hard-to-remember single-character aliases.

### 5.4. Value Types

Options can accept strings, integers, decimals, booleans, enums, paths, lists, or values with units:

~~~bash
dsl check --min-severity warning
dsl run --timeout 30s
dsl build --jobs 4
~~~

If a value is invalid, the CLI should name the offending option and list valid values when possible.

### 5.5. Defaults

Help output should display important default values:

~~~text
--target <name>       Target language (default: java)
--jobs <count>        Parallel jobs (default: processor count)
--format <format>     Output format: text, json (default: text)
~~~

Defaults that significantly affect build or deployment results should not be hidden.

### 5.6. Repeated Options

An option may appear multiple times:

~~~bash
dsl check --exclude generated/ --exclude vendor/ project.dslproj
~~~

The CLI must specify whether repeated values accumulate, override previous ones, or cause an error.

## 6. Global Options and Command Options

Global options apply across many commands:

- `--help`
- `--version`
- `--verbose`
- `--quiet`
- `--config`
- `--no-color`
- `--log-level`

Command options have meaning only within a specific command:

- `check --strict`
- `format --write`
- `build --target`
- `generate --output`
- `run --timeout`

### 6.1. Avoiding Ambiguous Options

If `--output` in `build` is an artifact directory while in `format` it is a log file, users are easily confused. Use more specific names or scope options per command.

### 6.2. Configuration Precedence

A CLI can draw configuration from multiple sources:

~~~text
Built-in defaults
       <
Project configuration
       <
Environment variables
       <
Command-line options
~~~

Sources on the right typically override sources on the left. The CLI should document this order and may provide an inspect command to view the effective configuration.

## 7. Parsing the Command Line

When a program starts, the runtime provides an argument list already split by the shell. The CLI parser converts them into a data structure for command handlers to use.

~~~text
Input:
  ["dsl", "check", "--strict", "--format", "json", "project.dslproj"]

Parsed:
  command = check
  strict = true
  format = json
  input = project.dslproj
~~~

### 7.1. Do Not Parse by Splitting Strings

Do not join commands into a single string and split them on spaces manually. That approach breaks easily on paths with spaces, quotes, and escape characters. Use the argument list and a parser with clear rules.

### 7.2. Unknown Options

If the user enters:

~~~bash
dsl check --strcit project.dslproj
~~~

The CLI should report that `--strcit` is unrecognized and may suggest `--strict` if sufficiently confident. It should not automatically execute a guessed option.

### 7.3. Missing Values

If the user enters:

~~~bash
dsl build --target
~~~

The CLI must report that `--target` requires a value. It should not silently fall back to a default, as that could produce artifacts for the wrong target.

### 7.4. Conflicting Options

If `--quiet` and `--verbose` cannot both be enabled together, the parser or command validation must report the conflict. Behavior for repeated options must also be defined.

### 7.5. Parsing and Validation

Parsing determines the structure of arguments. Commands still need to check contextual rules, such as `--watch` only being valid with `check` or a target needing to belong to the list of installed backends.

## 8. Help and Usage

Help is an essential part of a CLI because users frequently discover the tool directly in the terminal.

~~~text
DSL Tool

Usage:
  dsl <command> [options]

Commands:
  init       Create a new DSL project
  check      Validate DSL source and project
  format     Format DSL files
  build      Compile a project
  generate   Generate target-language code
  run        Execute a DSL program
  module     Manage project modules

Global options:
  -h, --help       Show help
  -V, --version    Show version
  -v, --verbose    Show detailed output
      --no-color   Disable colored output
~~~

### 8.1. Usage Line

The usage line should show the order and form of arguments:

~~~text
dsl check [options] <file-or-project>
~~~

### 8.2. General Help and Detailed Help

General help lists commands and brief descriptions. Detailed help for each command can explain its purpose, arguments, options, defaults, examples, exit behavior, and effects on files or the system.

### 8.3. Runnable Examples

~~~bash
# Check the current project
dsl check project.dslproj

# Emit machine-readable diagnostics
dsl check --format json project.dslproj

# Verify formatting without writing changes
dsl format --check src/
~~~

### 8.4. Suggesting Close Commands

~~~text
Unknown command: chek
Did you mean: check?
Run 'dsl --help' to list available commands.
~~~

Suggestions should only appear when confidence is high enough.

## 9. stdin, stdout, and stderr

A CLI communicates with the shell via three standard streams:

- **stdin:** input data from keyboard, pipe, or file redirection.
- **stdout:** primary output of the command.
- **stderr:** diagnostics, warnings, progress, and operational messages.

### 9.1. stdout for Results

For commands that emit JSON, stdout should contain valid JSON:

~~~bash
dsl check --format json project.dslproj > diagnostics.json
~~~

If the CLI prints progress before the JSON to stdout, the resulting file is no longer valid JSON.

### 9.2. stderr for Messages

Progress and logs can be sent to stderr so users still see information in the terminal while stdout stays clean for pipelines.

### 9.3. Piping Between Commands

~~~bash
dsl symbols --format json project.dslproj | jq '.symbols[] | .name'
~~~

Machine-readable output should be stable and have a documented schema.

### 9.4. Encoding and stdin

If a command reads source from stdin, it must define encoding, size limits, empty-input behavior, and how parse errors are reported. It should not close caller-managed streams if invoked through an embedded API.

## 10. Exit Codes

An exit code is an integer returned by a process upon termination. Shells and CI use it to determine whether a command succeeded or failed.

A common convention is `0` for success; a non-zero value indicates an error or that the command did not complete as requested.

### 10.1. Example Exit Code Table

| Code | Meaning |
|---:|---|
| `0` | Success |
| `1` | General error or validation failure |
| `2` | Invalid command syntax or arguments |
| `3` | File or project not found |
| `4` | Invalid dependency or configuration |
| `5` | Execution or runtime error |
| `130` | Cancelled by Ctrl+C on some environments |

This is an illustrative convention, not a mandatory standard. Codes relied upon by scripts must be kept stable and documented.

### 10.2. Do Warnings Fail a Command?

A common policy:

- Errors present: non-zero exit code.
- Warnings only: exit code 0, unless `--warnings-as-errors` is enabled.
- Information or hints only: exit code 0.

For example:

~~~bash
dsl check --warnings-as-errors project.dslproj
~~~

The severity of individual diagnostics is distinct from the overall exit code. A single run may emit multiple diagnostics while returning only one exit code.

### 10.3. Cancelling a Command

When a user presses Ctrl+C, the CLI should shut down cleanly, release resources, and return an appropriate cancellation code. Child processes should not keep writing artifacts after the parent command has exited.

## 11. Diagnostics in the CLI

Diagnostics are structured messages about errors, warnings, or information detected by the compiler.

~~~text
src/service.dsl:12:18: error DSL-TYPE-0017:
property 'replicas' expects Integer, found String
  replicas = "three"
             ^^^^^^^
~~~

A good diagnostic typically includes the file and location, severity, stable error code, clear message, related information, and a fix suggestion if safe.

### 11.1. Text Output

Text output is suited for human readers directly in the terminal. Colors, carets, and source lines can be used to pinpoint locations.

### 11.2. JSON Output

~~~json
{
  "diagnostics": [
    {
      "file": "src/service.dsl",
      "line": 12,
      "column": 18,
      "severity": "error",
      "code": "DSL-TYPE-0017",
      "message": "property 'replicas' expects Integer, found String"
    }
  ]
}
~~~

### 11.3. Formats

A command may support:

~~~bash
dsl check --format text project.dslproj
dsl check --format json project.dslproj
dsl check --format sarif project.dslproj
~~~

Format names must be documented. If an unsupported format is given, the CLI should report valid values.

### 11.4. Do Not Mix Logs with JSON

When JSON or SARIF is selected, machine-readable data should be emitted solely on stdout. Logs and progress should go to stderr or be suppressed according to options.

## 12. CLI Configuration

A CLI can accept configuration from multiple sources so users do not have to repeat options in every command.

~~~toml
[project]
name = "catalog"
source_roots = ["src"]

[compiler]
target = "typescript"
strict = true

[diagnostics]
warnings_as_errors = false
format = "text"
~~~

### 12.1. Configuration Files

The CLI can search for a configuration file at the project root or standard paths. Help should clearly state the file name, locations, and search rules.

### 12.2. Specifying Config

~~~bash
dsl check --config ci.dslconfig project.dslproj
~~~

This option is useful when CI needs a separate policy or when users test multiple configurations.

### 12.3. Environment Variables

~~~bash
DSL_TARGET=java dsl build project.dslproj
~~~

Variable names should follow a consistent prefix. Secrets must not appear in help output, debug logs, or command echoes.

### 12.4. Inspecting Effective Configuration

When multiple sources supply values, an inspect config command can help users see which value was selected and which source set it.

## 13. Working Directory and Project Discovery

The CLI needs to determine the project context before executing certain commands.

~~~text
Current directory
       |
       v
Look for project.dslproj
       |
       +-- found --> use this project
       |
       +-- not found --> inspect parent directory
~~~

### 13.1. Explicit Project Path

~~~bash
dsl check --project path/to/project.dslproj
~~~

Explicit paths prevent scripts from depending on the invocation location.

### 13.2. Multiple Projects in One Directory

If a directory contains multiple project files, the CLI should require specifying the file or have a documented selection rule. It should not arbitrarily pick the first file returned by the filesystem.

### 13.3. Symlinks and Canonical Paths

When comparing paths, caching, or checking project boundaries, symlinks and canonical paths must be considered. The same directory can be accessed through multiple paths.

## 14. Common DSL CLI Commands

### 14.1. init

~~~bash
dsl init my-service
~~~

This command can create a project file, source directory, examples, and default configuration. If the directory already exists, the CLI should ask before overwriting or require a confirmation flag.

### 14.2. check

~~~bash
dsl check --strict --format json project.dslproj
~~~

This command checks syntax, name resolution, type checking, and domain rules. Normally it does not modify source files.

### 14.3. format

~~~bash
dsl format --write src/
dsl format --check src/
~~~

`--write` updates files; `--check` only verifies whether files are properly formatted and may return a non-zero exit code if formatting is needed.

### 14.4. build

~~~bash
dsl build --target java --output build/ project.dslproj
~~~

The command should clearly specify where artifacts are written, whether old outputs are deleted, and whether the build uses caching.

### 14.5. generate

~~~bash
dsl generate --target typescript --output generated/ schema.dsl
~~~

The generator needs to handle conflicts, imports, source mapping, and target versions.

### 14.6. run

~~~bash
dsl run examples/hello.dsl
~~~

The command can support input, timeout, environment, or arguments passed to the program.

### 14.7. inspect

~~~bash
dsl inspect symbols project.dslproj
dsl inspect ast src/main.dsl
dsl inspect dependencies project.dslproj
~~~

Inspect commands are helpful when developing a DSL or diagnosing errors.

## 15. Dry-Run and Confirming Impact

Commands that modify files or the system should provide a way to preview their effects.

~~~bash
dsl generate --dry-run project.dslproj
~~~

Dry-run can display files that will be created, updated, or deleted, migrations that will run, or dependencies that will be added.

### 15.1. Dry-Run Should Not Cause Side Effects

If a command writes temporary files, updates a shared cache, or calls a remote API, that behavior must be documented. Dry-run should avoid meaningful changes that the user does not expect.

### 15.2. Confirming Dangerous Operations

~~~bash
dsl clean --all
~~~

Commands that delete data may require confirmation. In CI without an interactive terminal, an explicit flag may be needed:

~~~bash
dsl clean --all --yes
~~~

`--yes` bypasses the confirmation step and should be used intentionally.

### 15.3. Idempotency

An idempotent command can be run multiple times without changing the final state after the first run. `format`, `check`, or configuration synchronization can aim for this property. For commands that create resources or run migrations, re-run behavior must be clearly defined.

## 16. Interactive and Non-Interactive Mode

A command may prompt the user:

~~~text
Create project in ./my-service? [Y/n]
~~~

Interactive mode is helpful for beginners but unsuitable for all scripts.

### 16.1. Non-Interactive Mode

~~~bash
dsl init my-service --non-interactive --template service
~~~

In this mode, all required values must be provided via arguments, options, configuration, or documented defaults.

### 16.2. Terminal Detection

The CLI can check whether stdin/stdout is an interactive terminal. If output is piped or redirected, prompts and animations should be avoided.

### 16.3. EOF and Prompt Cancellation

If the user sends EOF or cancels a prompt, the CLI must terminate cleanly and not treat it as affirmative confirmation.

## 17. Progress, Logging, and Verbosity

Long-running commands like build or migrate need progress reporting:

~~~text
[1/4] Parsing modules...
[2/4] Resolving dependencies...
[3/4] Generating Java sources...
[4/4] Writing artifacts...
Build completed in 2.4s
~~~

### 17.1. Quiet Mode

`--quiet` reduces normal output, suitable for scripts that only care about exit codes or artifacts.

### 17.2. Verbose Mode

`--verbose` displays additional details such as project root, target, dependency resolution, and cache decisions.

### 17.3. Debug Logging

`--log-level debug` can output details for investigation. Debug logs must avoid printing secrets or sensitive data.

### 17.4. Terminal Progress

Progress bars or spinners can use terminal control characters. When output is redirected, the CLI should fall back to normal line logging or disable animations.

## 18. Shell Completion

Shell completion helps users discover commands, options, files, or modules by pressing Tab.

~~~text
dsl bu<Tab>
build
~~~

Completion can suggest subcommands, options, enum values, project files, DSL sources, modules, or target backends.

### 18.1. Completion Must Be Fast

Completion is invoked frequently. It should not run full semantic analysis or slow network calls on every Tab press.

### 18.2. Context-Aware Completion

After:

~~~bash
dsl build --target <Tab>
~~~

The CLI can suggest installed targets such as `java` or `typescript`.

### 18.3. Installing Completion

The tool can provide a command to generate completion scripts for Bash, Zsh, Fish, or PowerShell. It should specify the generated file and how to load the script.

## 19. CLI and Automation

CLIs are heavily used in scripts and CI/CD. Key characteristics include exit codes, stable output, no unexpected prompts, and explicit paths.

~~~bash
dsl format --check src/
dsl check --strict --format sarif project.dslproj
dsl build --target java project.dslproj
~~~

If one step fails, pipelines typically halt or handle it based on the exit code.

### 19.1. Machine-Readable Output

JSON or SARIF enables other tools to parse diagnostics without scraping free-form text.

### 19.2. Do Not Depend on Colors

Scripts should not have to parse ANSI colors to determine severity. Use structured output or exit codes instead.

### 19.3. Stable Output Contract

If CI depends on JSON fields or exit codes, format changes must be managed like API changes. Output schemas should have versioning or compatibility rules.

### 19.4. No Prompts in CI

Commands running in non-interactive environments should not wait indefinitely for user input. Support `--non-interactive` or detect the environment automatically.

### 19.5. Reproducible Commands

For builds to be reproducible, compiler versions, dependency versions, targets, and configurations must be pinned. The CLI can provide `--version`, lockfiles, and an option to print the effective configuration.

## 20. Chaining Commands in a Shell

Shells have their own syntax for combining commands. The CLI must return proper exit codes for these constructs to work.

POSIX shell example:

~~~bash
dsl check project.dslproj && dsl build project.dslproj
~~~

The build command only runs if check succeeds.

~~~bash
dsl check project.dslproj || echo "DSL validation failed"
~~~

The fallback message runs if check fails.

PowerShell has its own mechanism for handling native process exit codes. CLI documentation should not assume all shells share the same syntax and status variables.

### 20.1. Pipeline Exit Codes

When output is piped, the shell may take the exit code of the last command or use a `pipefail` mechanism depending on the shell. Script authors need to know these rules.

### 20.2. Broken Pipe

If a consumer closes a pipe early, the producer may encounter a broken pipe. The CLI should handle this gracefully and avoid printing long stack traces for normal pipe behavior.

## 21. Security When Designing a CLI

A CLI can read files, run plugins, access networks, write artifacts, and execute programs. Inputs and permissions must be controlled.

### 21.1. Do Not Construct Arbitrary Command Strings

If the CLI spawns child processes, do not concatenate user input into a string and pass it to a shell. Pass the executable and arguments separately through the appropriate process API to prevent command injection.

### 21.2. Validate Paths

A project may contain relative paths:

~~~text
output = "../../outside/generated"
~~~

If a command is only permitted to write inside the project root, resolve canonical paths and check boundaries before writing. Simple `../` string checks may be insufficient when symlinks are present.

### 21.3. Secret Handling

Do not expose credentials in help output, logs, exceptions, or command echoes. Prefer secret stores, secure environment injection, or properly permissioned files.

### 21.4. Plugin Execution

If the CLI loads or runs plugins, verify their source, version, and execution permissions. Do not automatically run plugin code from untrusted projects without an explicit policy.

### 21.5. File Overwrites

Commands that write files must handle existing files. They can require `--force` or interactive confirmation; important data should not be overwritten silently.

### 21.6. Network Access

Commands that download dependencies or publish artifacts should display target sources, handle TLS properly, and never print tokens. Clearly distinguish dry-run from execution.

## 22. Cross-Platform CLI

A DSL tool may run on Windows, Linux, and macOS. The CLI should avoid assuming a single shell or a single path style.

### 22.1. Path Separators

Windows commonly uses backslashes in native paths; Unix uses forward slashes. Use runtime path APIs for file operations, while target-language module specifiers follow their own rules.

### 22.2. Case Sensitivity

Some filesystems are case-sensitive while others are not. The CLI should avoid creating two files differing only by case if projects need to be portable across platforms.

### 22.3. Encoding

DSL sources, configs, and outputs should have clear encoding rules, typically UTF-8. The CLI should handle Unicode filenames and content properly.

### 22.4. Terminal Capabilities

Not all terminals support ANSI colors, cursor movement, or Unicode glyphs identically. Provide `--no-color` and avoid relying solely on decorative characters to convey status.

### 22.5. Signals and Processes

Ctrl+C, termination signals, and process trees differ across platforms. The CLI should implement appropriate cancellation and cleanup mechanisms.

## 23. CLI and Versioning

The CLI is a public interface. Scripts or users may depend on commands, options, output, and exit codes, so these elements must be managed stably.

### 23.1. Version Command

~~~bash
dsl --version
~~~

It can display:

~~~text
dsl 2.4.1
compiler 2.4.1
runtime 2.3.0
target plugins: java 1.8, typescript 1.5
~~~

### 23.2. Deprecation

When renaming a command or option, provide a warning period:

~~~text
Option --old-target is deprecated; use --target.
It will be removed in a future major release.
~~~

### 23.3. Backward-Compatible Changes

Adding a new command is generally less risky than changing the meaning of an existing command. Changing defaults, exit codes, JSON schemas, or path resolution can break scripts even if the command line still runs.

### 23.4. Version-Matched Help

Help output must match the running binary. It should not display options that only exist in newer versions if the current binary does not support them yet.

## 24. Internal Architecture for a CLI

A CLI should be a thin interface layer calling services shared with IDEs or other APIs.

~~~text
Process entry point
       |
       v
Argument parser
       |
       v
Command dispatcher
       |
       v
Command handler
       |
       v
Application services
       |
       +--> Parser
       +--> Semantic analyzer
       +--> Formatter
       +--> Compiler
       +--> Runtime
       +--> Dependency resolver
       |
       v
Output renderer and exit policy
~~~

### 24.1. Argument Parser

Parses the command line, checks argument types, and constructs a command request.

### 24.2. Command Dispatcher

Selects the handler corresponding to the subcommand.

### 24.3. Command Handler

Coordinates the command's workflow without containing all the parser/compiler logic itself.

### 24.4. Application Service

Services can be reused by the CLI, IDE, GUI, or server. For example, `ProjectCheckService` performs project checking; the CLI only decides how to receive input and render diagnostics.

### 24.5. Output Renderer

The renderer converts results into text, JSON, or SARIF. The renderer must not alter semantic results.

### 24.6. Exit Policy

The exit policy maps business results to exit codes. For instance, diagnostics with errors make the `check` command fail; `inspect` may succeed when merely displaying symbols.

## 25. Example Design of the `check` Command

Usage:

~~~text
dsl check [options] <file-or-project>

Options:
  --strict                 Treat selected warnings as errors
  --warnings-as-errors     Fail when any warning is reported
  --format <text|json>     Diagnostic output format
  --exclude <path>         Exclude a path; may be repeated
  --config <file>          Use a specific configuration file
  --quiet                  Suppress non-essential messages
  --verbose                Print analysis details
~~~

Example:

~~~bash
dsl check --strict --format text project.dslproj
~~~

Internal flow:

1. Parse arguments.
2. Resolve project path.
3. Load configuration.
4. Discover source files.
5. Parse each file.
6. Build symbol index and dependency graph.
7. Run semantic analysis and domain validation.
8. Collect diagnostics.
9. Render diagnostics according to format.
10. Compute exit code based on severity and policy.

### 25.1. Text Output

~~~text
Checking project: shop

src/order.dsl:18:14: error DSL-TYPE-0017:
expected Money, found String

src/legacy.dsl:4:1: warning DSL-DEPR-0003:
property 'legacyMode' is deprecated

1 error, 1 warning
Check failed.
~~~

### 25.2. JSON Output

~~~json
{
  "project": "shop",
  "success": false,
  "diagnostics": [
    {
      "file": "src/order.dsl",
      "line": 18,
      "column": 14,
      "severity": "error",
      "code": "DSL-TYPE-0017",
      "message": "expected Money, found String"
    }
  ],
  "summary": {
    "errors": 1,
    "warnings": 1
  }
}
~~~

If policy specifies that errors fail the check, the command returns a non-zero code. Warnings may not cause failure unless `--warnings-as-errors` is enabled.

## 26. Example Design of the `generate` Command

~~~text
dsl generate [options] <input>

Options:
  --target <name>       Target language
  --output <directory> Output directory
  --dry-run             Show planned changes without writing
  --force               Overwrite generated files
  --clean               Remove stale generated files
~~~

Example:

~~~bash
dsl generate --target typescript --output generated/ project.dslproj
~~~

The command must determine which files are created, updated, or deleted; how to handle user-modified files; how to handle import conflicts; source mapping; and target versions.

`--clean` and `--force` have different impacts. `--force` typically allows overwriting existing outputs; `--clean` may delete outputs that are no longer generated. Help must describe them clearly to prevent data loss.

## 27. Example Design of the `run` Command

The `run` command needs to distinguish CLI options from arguments passed to the DSL program. A common syntax uses the `--` separator:

~~~bash
dsl run examples/report.dsl -- --month 11 --format csv
~~~

Everything before the separator belongs to the CLI; everything after is passed to the program being executed.

The command can support timeouts, environments, inputs, tracing, or profiling. If the DSL program can execute code or access resources, the CLI must clarify permissions and the execution environment.

## 28. Interactive REPL

Some DSLs provide a REPL (*Read-Eval-Print Loop*) to enter expressions and see results immediately.

~~~text
$ dsl repl
DSL REPL 2.4.1
> 1 + 2
3
> let x = 10
> x * 2
20
> :type x
Integer
> :quit
~~~

A REPL typically has four steps:

1. Read: read input.
2. Eval: parse and evaluate.
3. Print: display results.
4. Loop: wait for the next input.

### 28.1. Special Commands

Commands like `:help`, `:type`, `:load`, or `:quit` can be REPL commands rather than DSL syntax. They must be distinguished from user-entered expressions.

### 28.2. Multi-line Input

DSLs with multi-line blocks or expressions need a mechanism to determine whether input is complete. The REPL can continue with a secondary prompt when brackets or blocks remain unclosed.

### 28.3. State

A REPL can retain variables and definitions across multiple inputs. It must specify how duplicate declarations, environment resets, and file loading are handled.

## 29. Output Formats

A CLI should separate result data from presentation. A command can support `text`, `json`, `yaml`, or `sarif` depending on needs.

### 29.1. Output Schema

~~~json
{
  "version": 1,
  "command": "check",
  "success": true,
  "diagnostics": []
}
~~~

### 29.2. Output Schema Versioning

Output schemas can evolve independently of the CLI version. If external scripts consume JSON, compatibility policies and a way to identify the version are required.

### 29.3. Deterministic Output

The same input and configuration should produce stable output. Timestamps or local machine paths can make output hard to compare; only include metadata when necessary or when requested in verbose mode.

## 30. Common Pitfalls

**A command doing too much.** A command with many unclear side effects is difficult to use and automate. Split actions into clear subcommands.

**Help omitting defaults.** Users do not know which target or config the command will choose when options are omitted.

**Mixing logs with machine-readable output.** A single progress line on stdout can break JSON or pipelines.

**Exit codes not reflecting results.** CI might report success despite validation failure, or fail due to minor warnings.

**Prompting in non-interactive environments.** Scripts can hang if the CLI waits for an answer.

**Inconsistent path resolution.** The same command might read different files depending on the working directory without the user realizing it.

**Parsing commands by splitting strings.** Paths with spaces and special characters are easily mishandled.

**Failing to check conflicting options.** Enabling two opposing options simultaneously can create confusing behavior.

**Changing defaults without notice.** Existing scripts may produce different artifacts even though the command line has not changed.

**Printing secrets in verbose logs.** Credentials can end up stored in CI logs or shell history.

**Lacking machine-readable output.** Scripts are forced to parse unstable text instead of relying on a schema.

**Uncontrolled file writes/deletions.** Generators can overwrite user code or accidentally clean up unintended data.

## 31. Key Takeaways

- A CLI is a text-based interface for users and scripts to invoke capabilities of a DSL toolchain.
- A command typically consists of a program, subcommand, positional arguments, and options.
- Subcommands should have clear purposes; global options and command options must be distinguished.
- Parsers must properly handle arguments, quoting, missing option values, unknown options, and conflicts.
- Help should provide usage, descriptions, defaults, and runnable examples.
- stdin, stdout, and stderr have distinct roles; stdout should stay clean when emitting JSON or piped data.
- Exit codes are the contract between the CLI and shells/CI; they should be stable and reflect actual outcomes.
- Diagnostics should include severity, code, location, and text or machine-readable formats.
- Configuration can come from defaults, files, environment variables, and command-line flags; precedence must be documented.
- Dry-run, confirmation, and non-interactive modes make side-effecting commands explicit and safe to automate.
- A CLI must handle cancellation, paths, encoding, secrets, and plugins according to security policies.
- Output schemas, command names, options, defaults, and exit codes must all be version-managed.

## 32. Self-Check Questions

1. What is a CLI, and why does a DSL toolchain need one?
2. Distinguish between subcommand, positional argument, option, and global option.
3. Why should a command have one clear purpose?
4. How should a CLI handle paths with spaces and globs?
5. Distinguish between valued options and boolean flags.
6. Why must precedence be defined among defaults, config files, environment variables, and command-line options?
7. What roles do stdin, stdout, and stderr play in shell pipelines?
8. Why should progress and logs not be mixed into stdout when a command outputs JSON?
9. What do exit codes help shells and CI decide?
10. When should warnings cause a command to return a failing exit code?
11. How do dry-run and force overwrite differ in purpose?
12. Why does a CLI need a non-interactive mode?
13. What information should shell completion pull from, and why must it respond quickly?
14. What principles keep a CLI secure when handling paths, secrets, and child processes?
15. Distinguish between human-readable output and machine-readable output.
16. Design usage and options for a `check` command supporting strict mode, JSON diagnostics, and exclude paths.
17. Why should a CLI call shared application services instead of implementing its own parser and semantic analysis?
18. When changing defaults or exit codes in a new version, which scripts and users could be affected?
