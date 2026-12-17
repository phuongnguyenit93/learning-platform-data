# Syntax Checking and Static Analysis by Language

> **Chapter:** Testing
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell for safe, testable automation.

An automated backup script written in Bash might pass `bash -n`, yet fail when the job runner executes it with `/bin/sh`. A PowerShell snippet might parse cleanly yet call a cmdlet that does not exist in the target version. A batch file that looks valid in an editor can still expand `%VARIABLE%` incorrectly inside a parenthesized block. ShellCheck can point out missing quotes that cause filename splitting, yet it cannot prove that `rm` will delete the right directory or that service account permissions are configured safely.

That is why **syntax checking** and **static analysis** must be applied strictly within their proper scope. Syntax checking asks: *does the parser for the selected language/version accept this code?* Static analysis asks: *in unexecuted source, are there suspicious patterns involving variables, quoting, control flow, compatibility, or conventions?* Neither step alone proves the script implements business logic safely on real data.

This lesson establishes a workflow for picking the right tools for POSIX sh, Bash, Zsh, Fish, PowerShell, CMD/batch, and Python/JavaScript helper scripts commonly invoked from shells. Examples focus on **checking without running destructive commands**, controlling interpreter/version selection, reading exit statuses, and integrating into pre-commit/CI. You will also learn when a tool only inspects source **without expanding variables, running command substitutions, or calling system APIs**; when tools themselves load configs/plugins and must be treated as privileged executables; and how to handle false positives, suppressions, `eval`, and static analysis boundaries.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **syntax check**, formatter, linter, static analyzer, type checker, and runtime test.
2. Identify the exact language, dialect, and parser version of a script.
3. Explain why shebang, file extension, and how a launcher invokes a script can conflict.
4. Run `bash -n`, `sh -n`, `dash -n`, or the target shell to perform appropriate syntax checks.
5. Understand the limitations of `-n` checks without executing the script.
6. Run ShellCheck with the proper shell dialect and interpret rule codes.
7. Use `shfmt` to check formatting and understand why it **does not replace** ShellCheck.
8. Recognize `checkbashisms` and ways to test POSIX sh portability.
9. Know when to use `zsh -n`, `fish -n`, `fish_indent`, and their differing limits.
10. Parse PowerShell via the AST/`ParseFile` API without running the script.
11. Use PSScriptAnalyzer to detect common coding, compatibility, and safety issues.
12. Understand that CMD/batch lacks a standard parse-only mode equivalent to Bash or PowerShell.
13. Spot CMD traps involving `%VAR%`, `!VAR!`, `^`, `call`, and parenthesized blocks.
14. Run `python -m py_compile`/`ast.parse` and `node --check` when the toolchain includes those scripts.
15. Distinguish static validation from script execution performed through a linter wrapper.
16. Recognize typical static warnings: missing quotes, word splitting, globbing, undefined variables.
17. Separate parse errors, style violations, compatibility warnings, and potential runtime failures.
18. Build a multi-layer pipeline per language instead of passing every file to Bash.
19. Test shell-target matrix scenarios across Bash, dash, BusyBox ash, Zsh, and PowerShell.
20. Explain why `bash -n` PASS is insufficient for `#!/bin/sh`.
21. Distinguish a linter false positive from a source bug that needs fixing.
22. Use scoped, justified annotations/suppressions rather than arbitrarily disabling whole rule sets.
23. Inspect exit status and standard error from static tools in automation.
24. Protect scripts/repositories when running third-party linters and untrusted configs/plugins.
25. Understand static analysis limits on dynamic code via `eval`, `source`, and variable indirection.
26. Set sound code review rules, CI baselines, and quality gates.
27. Design safe labs proving that syntax PASS can still fail at runtime.
28. Write multi-language checklists and test matrices without conflating tools.

## 2. Verification Layers in a Workflow

| Layer | Core Question | Example | Does Not Prove |
| --- | --- | --- | --- |
| **Language identification** | Who parses this source? | `#!/usr/bin/env bash`; `*.ps1`. | That the real launcher picks the right interpreter. |
| **Syntax/parse** | Does the parser accept the syntax? | `bash -n file.sh`; `Parser.ParseFile`. | Behavior, command availability, permissions. |
| **Formatting** | Does source match agreed style? | `shfmt -d`; `fish_indent --check`. | Correct quoting and logic. |
| **Lint/static rules** | Are there risky patterns in source? | ShellCheck; PSScriptAnalyzer. | Zero business-logic bugs. |
| **Portability/compatibility** | Are syntax/options supported by target? | `dash -n`, ShellCheck `-s sh`. | That all external utilities are also compatible. |
| **Runtime smoke** | On small fixtures, does it run? | Unit tests in a temp workspace. | Absolute safety in production. |
| **Integration/system** | Are permissions, APIs, deployment right? | CI container, service account, staging. | All failure modes outside the matrix. |

**Never treat a PASS at one layer as a PASS for another layer.** Safe scripts require multiple independent forms of evidence.

## 3. Tool Selection Flowchart

```mermaid
flowchart TD
    A["Receive file and target contract"] --> B["Identify actual interpreter\nand version/dialect"]
    B --> C{"Language?"}
    C -->|POSIX sh / Bash| D["sh or bash -n\nShellCheck with right dialect\nshfmt if used"]
    C -->|Zsh / Fish| E["zsh -n or fish -n\ncorresponding formatter/analysis"]
    C -->|PowerShell| F["PowerShell Parser AST\nPSScriptAnalyzer if available"]
    C -->|CMD / batch| G["Review grammar / escaping\nsmoke test in sandbox"]
    C -->|Python / JavaScript| H["ast/compile or node --check\nappropriate linter"]
    D --> I["Classify errors / warnings"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"Syntax and rule gate PASS?"}
    J -->|No| K["Fix in the right language\nor record justified suppression"]
    J -->|Yes| L["Isolated runtime tests\nmatching OS/shell/version"]
    L --> M["Review effects, secrets, permissions\nand deployment contract"]
```

Note: `shfmt` is not a general-purpose static analyzer. `CMD` has no standard parse-only checker like Bash; workflows must compensate with review and isolated runtime tests. Choose tools based on the project's real target set rather than treating an example matrix as mandatory for every repository.

## 4. Identify the Real Interpreter Before Checking

Consider three cases:

```text
A. ./script.sh              → OS/shebang/launcher picks interpreter
B. bash ./script.sh         → Bash is invoked; shebang does not pick parser
C. sh ./script.sh           → sh is invoked, even if shebang says bash
```

In Windows environments:

```text
D. pwsh -File .\script.ps1  → PowerShell Core/7 process
E. powershell.exe -File ... → Windows PowerShell process
F. cmd.exe /c tool.cmd      → CMD parser
```

The same source can PASS in Bash yet FAIL in dash. A `.ps1` file containing valid grammar that uses `??` or `?.` can fail on Windows PowerShell 5.1 even though it parses on PowerShell 7. Similarly, scripts using `[[ ... ]]` and arrays do not belong to POSIX sh.

**Proper workflow:** lock down supported shells/interpreters; test the exact version used by the launcher/CI/service; only then pick the rule set.

## 5. Shebang and Extension Are Hints, Not Proof

Example shebangs:

```sh
#!/bin/sh
```

```bash
#!/usr/bin/env bash
```

```python
#!/usr/bin/env python3
```

Shebangs are helpful for executable scripts on systems that support them, with caveats:

- Running `sh file.sh` ignores the shebang for parser selection.
- `env bash` depends on the caller's `PATH`, which may resolve to a different Bash version.
- A script with CRLF in its shebang on Unix can fail at launch even if invoking the parser directly reports no syntax error.
- `*.sh` might actually contain Bash, dash, or tool-specific shell syntax.
- On Windows, file associations, task/IDE launchers, and `PATHEXT` also influence execution.
- Code loaded via `source`/dot-sourcing runs inside **the current shell**; it does not spawn a new process using its own shebang.
- Static checkers must be configured according to the **target contract**, not guessed from file suffixes alone.

**Do not switch a shebang to Bash merely to silence POSIX portability linter warnings** if production actually runs the script with `sh`.

## 6. What Is a Syntax Error?

A syntax error occurs when the parser rejects the statement structure. Bash example:

```bash
if [[ -f config.yaml ]]; then
    printf 'Found\n'
# Missing fi
```

Running a syntax check:

```sh
bash -n example.sh
```

typically reports an error because `if` is unclosed. This is **source checking**, not running `printf` or reading `config.yaml`.

### Remember However

- A misspelled command name like `prnft` is still valid shell syntax.
- A nonexistent path still parses cleanly.
- An undeclared variable can still parse cleanly.
- `set -e` does not guarantee catching all runtime failures.
- Code constructed dynamically later via `eval` may not appear as explicit syntax in source.
- Parsers may interpret syntax differently across versions/dialects.

**The parser knows grammar, not all runtime environment semantics.**

## 7. Checking Bash with `bash -n`

Using a `.bash` or `.sh` file known to target Bash:

```sh
bash -n ./scripts/build.bash
```

### What It Checks

- Whether the running Bash version's parser accepts the source.
- Many token, quoting, compound command, function definition, and here-doc boundary mistakes.

### What It Does Not Check

- Whether files loaded via `source` at runtime exist or parse correctly (outside what a linter parser separately reads).
- Whether `PATH` resolves the expected `git`, `sed`, or `python`.
- Whether commands inside branches exist.
- Whether test operators match current permissions or OS behavior.
- Whether the script contains command injection, path traversal, or destructive effects.
- Whether a **different** Bash version on the target can parse it.

**Run under the minimum supported Bash version** or a target matrix. Running `bash -n` on a newer developer machine does not verify an older CI target.

## 8. `bash -n` Does Not Execute the Whole Script

Example containing a potentially side-effecting command, used **solely for parse-only study**:

```bash
#!/usr/bin/env bash

printf 'Runtime output\n'
# Comment for illustration only, performs no deletion:
# rm -rf -- "$UNTRUSTED_PATH"
```

`bash -n` reads and parses the source without running `printf`. Nor would it run an `rm` command present as valid source syntax.

### Nevertheless

- Reading source files from disk and launching the **Bash executable** still incur normal process effects.
- Wrappers executed ahead of Bash (such as CI scripts creating files or installing dependencies) **can have side effects**.
- Linters/formatters should not be granted unnecessary privileges or secrets.
- Shell options, startup mechanisms, and other tooling have their own rules; never equate a parse-only command with a security sandbox.
- Avoid `bash -n -c "$user_input"` on untrusted input; source input can still consume parser resources and carry risk if wrapper layers execute elsewhere.

Distinguish **"the target script is not executed"** from **"the entire check pipeline has no side effects"**.

## 9. POSIX sh: Check Against the Real Target `/bin/sh`

For a script declared portable POSIX sh:

```sh
sh -n ./scripts/portable.sh
```

If the target includes `dash`, also check:

```sh
dash -n ./scripts/portable.sh
```

Inside a BusyBox container providing the `sh` applet, test using the shell **inside that image**.

### Why Use Multiple Interpreters?

`/bin/sh` may be dash, Bash invoked-as-sh, BusyBox ash, or another shell. Syntax accepted by one parser is not guaranteed to be standard POSIX. One shell may accept an extension missing on another target.

### A Stronger Contract

- Use only POSIX grammar/features for POSIX sh targets.
- Run `shellcheck -s sh` to catch dialect-specific static issues.
- Parse-check against target shells where available.
- Test real utilities (GNU/BSD/BusyBox), environment, paths, and exit codes in runtime tests.
- Never trust host `sh -n` to represent every target shell.

## 10. Bash Syntax Can Slip Into `#!/bin/sh` Scripts

Example:

```sh
#!/bin/sh

name=demo

if [[ "$name" == demo ]]; then
    echo "matched"
fi
```

In some shells, `[[` is parsed as a valid command name so the script **parses PASS yet fails at runtime** when command `[[` is not found; in other shells it may be accepted as a grammar extension. Hence **`sh -n` PASS does not guarantee portable sh behavior**.

### POSIX Alternative

```sh
#!/bin/sh

name=demo

if [ "$name" = demo ]; then
    printf 'matched\n'
fi
```

With Bash arrays and process substitution, many POSIX parsers reject them immediately as syntax errors. Still, not every bashism is caught by parse-only checks.

## 11. Distinguish Shell Syntax from External Tool Syntax

Example:

```sh
grep -Pq 'a(?=b)' input.txt
```

This is completely valid POSIX shell grammar, yet `grep -P` does not exist or is not built into every system.

Similarly:

```sh
date -d '@0' '+%F'
```

may be valid shell syntax while failing due to utility differences.

### Rules

- The shell parser checks **shell grammar**.
- Static analyzers can flag some common pitfalls or portability rules, but cannot verify every external utility version.
- Capability probes and runtime tests verify **external command behavior**.
- When portability is required, state the supported set of GNU/BSD/BusyBox tools explicitly.
- Do not use `uname` as proof that a utility supports an option.
- Verify output correctness (e.g., version sorting) via **both data and exit status**.

## 12. What Is ShellCheck?

ShellCheck is a widely used linter/static analysis tool for shell scripts. It analyzes source to detect issues such as:

- Word splitting and pathname expansion from missing quotes.
- Misuse of variables in assignments and command substitutions.
- Suspicious string comparisons and test expressions.
- `read` without `-r` where backslashes may occur.
- Unreachable code or misuse of `return`/`exit`.
- Certain bashisms/portability concerns for the selected dialect.
- Quoting and array/loop mistakes.
- Error-prone uses of `sudo`, `find`, `xargs`, or pipelines.
- `SC` rule codes linking to documentation.

Example:

```sh
shellcheck ./scripts/portable.sh
```

**Do not treat ShellCheck as a compiler, complete security scanner, or correctness certification.** It operates within defined language models and rules; dynamic code, external utilities, permissions, and business logic largely lie beyond its scope.

## 13. Selecting the Dialect for ShellCheck

A file with a shebang:

```bash
#!/usr/bin/env bash
```

is typically analyzed by ShellCheck as Bash when recognized. For files without a shebang or where the shebang does not reflect the real launcher, configure it explicitly:

```sh
shellcheck -s bash ./scripts/build.sh
shellcheck -s sh ./scripts/portable.sh
```

### Why It Matters

`-s bash` allows or understands many Bash-specific constructs that `-s sh` flags for portability. Changing the flag solely to make warnings vanish makes static checking **stop reflecting real runtime execution**.

ShellCheck supports a specific set of versioned dialects (such as sh, bash, dash, ksh in supported versions); do not blindly apply it to PowerShell, CMD, Fish, or arbitrary Zsh extensions.

## 14. Classifying ShellCheck Diagnostics

Illustrative output:

```text
In script.sh line 8:
for file in $files; do
            ^----^ SC2086: Double quote to prevent globbing and word splitting.
```

### How to Read It

- `SC2086` is the rule ID. It signals an unquoted expansion in source, **not a compile error**.
- Interpret code in context: if `$files` is intentionally a word list, you may need to switch the data model to an array/arguments rather than quoting blindly.
- For arbitrary filenames, use `"$@"`, Bash arrays, or NUL-safe tools instead of a string containing path lists.
- Never slap quotes around something and conclude the pipeline works; e.g., `for file in "$files"` changes semantics if `$files` holds multiple space-separated paths.
- Consult the rule documentation for the exact ShellCheck version in use.
- For lower-severity rules, choose warning/error policies fitting CI.

**Fix the data model first—do not "appease the linter" by adding one character if the underlying logic is broken.**

## 15. Example of Unquoted Expansion

Error-prone pattern:

```sh
#!/bin/sh

path='report final.txt'
printf '%s\n' $path
```

Unquoted `$path` undergoes word splitting and pathname expansion, passing multiple arguments to `printf`.

Fix:

```sh
#!/bin/sh

path='report final.txt'
printf '%s\n' "$path"
```

### Distinguish Contexts Carefully

- In an assignment `name=$value`, certain contexts do not undergo word splitting the way command arguments do.
- In `case`/`[[ ]]`/arithmetic contexts, shell rules vary.
- Double quotes do not validate path roots or command authorization.
- `"$@"` preserves argument boundaries, whereas `"$*"` typically joins arguments into one string per shell rules.
- If user data flows into `eval`, outer quotes are not enough to stop code execution.

A static rule is only a prompt to verify **actual semantics**.

## 16. Example: `read` and Escaping

In POSIX-like shells:

```sh
IFS= read -r line
```

is usually appropriate to read a whole line intact, preserving literal backslashes and avoiding unwanted IFS trimming.

Compare with:

```sh
read line
```

which can interpret backslash escapes or trim whitespace differently.

### Notes

- `read` can return nonzero on EOF without a trailing newline while still setting the variable to the final chunk.
- A single line cannot safely represent an arbitrary Unix filename if names contain newlines.
- When reading a defined protocol, specify record separators and encoding.
- ShellCheck does not know your program's full input protocol.
- If NUL-delimited filenames are required, check shell/tool support and use a proper interface rather than a line-based `read` loop.

## 17. ShellCheck Does Not Replace a General Type Checker

Shells use dynamic typing and expansion; many errors surface only at runtime:

```sh
count=$((count + 1))
```

This may pass parsing and static checks, yet non-integer `count`, `set -u`, overflow, or shell differences can still fail.

Similarly:

```sh
cp "$source" "$destination"
```

can pass linting while hitting missing permissions, wrong file kinds, vanishing source, unexpected destination overwrite, or disk full.

### Boundaries

- Static analysis warns about **patterns detectable from source**.
- Runtime tests verify behavior against fixtures and target OS/toolchain.
- Threat modeling/review must examine trust boundaries, permissions, path traversal, and destructive operations.
- Production monitoring/rollback handles post-deployment failures.

Never treat "ShellCheck zero warnings" as a safety certificate for bulk delete commands.

## 18. ShellCheck Rule Suppression: Allowed, With Justification

Some situations require intentional word splitting, dynamic sourcing, or generated code. ShellCheck supports comment **directives**, for example:

```sh
# shellcheck disable=SC2086
# Next line intentionally expands tokens from an already-validated source.
# Still, consider refactoring to an array.
printf '%s\n' $word_list
```

This only illustrates the annotation mechanism; in production code narrow directive scope per ShellCheck documentation and document the input contract.

### Preventing Abuse

- Never `disable` all rules just to turn CI green.
- Never disable `SC2086` repository-wide because of a few false positives.
- Never suppress a warning simply because a reviewer didn't understand it.
- Never mis-scope a directive thinking it covers a single line when it applies differently.
- For generated code, consider fixing the generator rather than masking output.
- Require rule ID, version context, and reason during code review.

## 19. `source`/`.` and Dependency Analysis

In POSIX sh:

```sh
. ./lib/helpers.sh
```

In Bash:

```bash
source ./lib/helpers.sh
```

`source` is a Bash/Zsh-style builtin, not guaranteed in POSIX sh; `.` is the POSIX equivalent, though path resolution has specific rules.

### Static Limitations

- If a path is built dynamically from a variable, analyzers may not know which file is loaded.
- If loaded at runtime, sourced code can mutate current variables, functions, and exit status.
- ShellCheck provides source-path annotations when static resolution misses, which should reference trusted paths only.
- `sh -n main.sh` does not prove a sourced library parses cleanly in the target shell.
- If a user can modify the sourced file, it becomes a **code execution trust boundary**.

**Check every sourced library/script in the target set**, not just the entrypoint file.

## 20. Dynamic Code: `eval` Restricts Static Analysis

Conceptually dangerous example:

```sh
eval "$EXTERNAL_INPUT"
```

If `EXTERNAL_INPUT` is untrusted, it can execute arbitrary shell source with the process's privileges.

### What Can Static Analysis Do?

- Warn about `eval` usage or suspicious expansions.
- It cannot prove every runtime value of `EXTERNAL_INPUT`.
- It cannot know code returned by remote APIs/templates without specific models.
- It may not analyze strings assembled at runtime.

### Safe Alternatives

- Pass **data as arguments**, never as source code.
- Use a `case` allowlist mapping action names to known commands/functions.
- In POSIX/Bash, preserve `"$@"` and use arrays where available.
- In PowerShell, invoke `&` with proper arguments instead of `Invoke-Expression`.
- In Python/Node, spawn with argv arrays rather than `shell=True` command strings from input.

**Never execute `eval` as part of syntax checking.**

## 21. `shfmt`: Formatter and Parser, Not a Linter Substitute

`shfmt` formats shell source and offers diff/list/check modes depending on version. To **view diffs without modifying files**:

```sh
shfmt -d ./scripts/build.sh
```

A project might also run:

```sh
shfmt -l ./scripts
```

to list files needing formatting per options/version.

### Limitations

- `shfmt` does not enforce all ShellCheck quoting/logic checks.
- The formatter accepts dialect flags (`-ln bash`, `-ln posix`, etc., depending on version).
- Editor/repo configuration must be aligned so CI does not churn formatting.
- `shfmt -w` **rewrites files on disk**; never invoke it in a read-only lint stage unless modifications are permitted.
- Formatters do not prove runtime commands exist or that script logic works.
- For mixed-dialect files, formatter parsers may reject Zsh/Fish-specific syntax.

**Prefer non-mutating check/diff modes in CI**; apply autoformatting in an authorized edit step with diff review.

## 22. `shfmt` and ShellCheck Complement Each Other

A file may have messy indentation yet quote every variable properly. `shfmt` suggests formatting fixes while ShellCheck raises no warnings.

Conversely, a neatly formatted file:

```sh
#!/bin/sh

for item in $files; do
    printf '%s\n' "$item"
done
```

passes formatting cleanly, yet `$files` still suffers from word splitting and pathname expansion.

### Sensible Pipeline

1. Parse with the target interpreter.
2. Run `shfmt` check if the project enforces style.
3. Run ShellCheck with the matching dialect.
4. Run portability review/tests if targeting multiple shells.
5. Run runtime unit/integration tests in a sandbox.

Do not replace ShellCheck with a formatter merely because both "parse shell source".

## 23. `checkbashisms` and POSIX Portability Checking

A script with `#!/bin/sh` must avoid Bash-only extensions when targeting POSIX sh. `checkbashisms` (often packaged in distro dev tools) helps spot certain bashisms in shell source.

### Reference Usage

```sh
checkbashisms ./scripts/portable.sh
```

However:

- The tool might not be preinstalled.
- Rule coverage varies by version.
- It does not prove every compatibility case.
- Certain extensions may be supported by a target shell despite being non-POSIX; define the contract explicitly.
- Warnings alone do not prove failure on every shell.
- External utility differences (GNU/BSD/BusyBox) still require a separate check layer.

Use `checkbashisms` as a **supporting signal**, not a replacement for parser matrices and runtime tests.

## 24. Checking POSIX sh with Multiple Parsers

A simple matrix using available toolchain binaries:

```text
sh -n portable.sh
dash -n portable.sh
bash --posix -n portable.sh
```

Note: Bash POSIX mode **does not turn Bash's parser into a strict POSIX validator**; it retains Bash-specific behaviors and extensions. `dash` catches several Bash-only parse constructs, yet still does not prove every POSIX portability aspect.

### When Is BusyBox ash Needed?

If production runs Alpine/BusyBox, parse-test inside that exact image and version. Use a pinned container in CI instead of assuming developer-laptop `sh` behaves like BusyBox.

### Exit Code Handling

- If any parser returns nonzero, retain stderr, file path/line, and the failing command.
- If a parser binary is missing on the runner, that is a **missing check infrastructure error**, not a script PASS.
- If the target uses specific shell options, lock those flags into the invocation.
- If the script `source`s libraries, check them under the same scope.

## 25. Exact Parser Version Matters More Than Shell Name

Two Bash versions can accept different syntax:

```text
Target A: Bash 3.x
Target B: Bash 5.x
```

Basic Bash arrays have existed for ages, while newer constructs or shell options may be missing on older versions. PowerShell 5.1 and 7+ also differ in grammar features.

### Workflow

- Record the minimum supported version per deployment.
- Test inside a container/VM/runner representing that minimum version.
- Do not rely solely on the newest `bash -n` or `pwsh` on a development host.
- If a newer feature is needed, update the requirement/dependency contract explicitly.
- Do not try to bypass missing grammar in an old interpreter with runtime conditionals if the parser cannot parse the syntax at all.
- Audit CI image updates so tests do not silently drift to newer versions.

**Static analysis with the right dialect but wrong version can still miss deployment failures.**

## 26. Zsh: `zsh -n` for Zsh Scripts

A script written specifically for Zsh should be checked by an actual Zsh executable:

```sh
zsh -n ./scripts/setup.zsh
```

Unlike Bash and POSIX sh, Zsh has distinct grammar, options, expansions, and startup files. `zsh -n` **parses** source using the invoked Zsh version without checking `PATH`, external commands, user permissions, or interactive session state. Functions `source`d in interactive Zsh may rely on current shell variables/options; single-file parsing cannot reconstruct that context.

**Do not use `bash -n` to claim a Zsh script is valid.** If multiple Zsh versions are supported, run parser and runtime tests across them.

## 27. Fish: `fish -n` and `fish_indent`

Fish is not a POSIX sh dialect. Example:

```fish
set -gx APP_MODE test

if test -f config.fish
    echo "config exists"
end
```

Check with Fish if installed:

```sh
fish -n ./scripts/setup.fish
```

Some Fish versions support checking formatting:

```sh
fish_indent --check ./scripts/setup.fish
```

**Distinguish:** `fish -n` checks syntax; `fish_indent` checks/applies formatting; neither checks all logic, filesystem state, external commands, or permissions. A CI runner missing Fish is **tool unavailable**, not PASS. Never force ShellCheck or Bash parsers onto Fish source.

## 28. PowerShell Is Its Own Language, Tied to Engine/Version

PowerShell uses expressions, scriptblocks, pipelines, and objects distinct from POSIX-style shells:

```powershell
$items = @('a.txt', 'b.txt')

foreach ($item in $items) {
    Write-Output $item
}
```

Common targets:

- Windows PowerShell 5.1 via `powershell.exe`.
- PowerShell 7+ via `pwsh`.
- IDE/debugger PowerShell hosts with distinct engines and profiles.

A PowerShell 7 parser can accept syntax absent in Windows PowerShell 5.1. **Check on the minimum target engine**, not just the latest version on a dev machine. Even a valid `.ps1` file does not prove cmdlets or parameters exist.

## 29. PowerShell `Parser.ParseFile`: Check Syntax Without Executing the Script

The AST parser reads and parses a file without running statements inside it:

```powershell
$path = '.\scripts\health-check.ps1'
$tokens = $null
$parseErrors = $null

$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    $path,
    [ref]$tokens,
    [ref]$parseErrors
)

if ($parseErrors.Count -gt 0) {
    foreach ($problem in $parseErrors) {
        Write-Error $problem.Message
    }

    exit 1
}

Write-Output 'PowerShell syntax PASS'
```

`ParseFile` produces an AST, tokens, and parse errors **without executing application code in the file**. Note that the wrapper script itself still runs in PowerShell, reading the file and subject to I/O exceptions or startup/config behavior.

**Do not replace `ParseFile` with `& $path` or `. $path`**: those execute the script. A parse PASS still does not prove modules, commands, permissions, or runtime logic.

## 30. `Parser.ParseInput` Is Not `Invoke-Expression`

Static string check:

```powershell
$source = 'Write-Output "Hello"'
$tokens = $null
$errors = $null

$ast = [System.Management.Automation.Language.Parser]::ParseInput(
    $source,
    [ref]$tokens,
    [ref]$errors
)

Write-Output "Parser errors: $($errors.Count)"
```

This is parse-only. `Invoke-Expression` or `&` with dynamic source **can execute code**; never use them to inspect untrusted scripts.

When parsing dynamically generated input, limit size and trust source—and remember **parse success does not prove safety**. Never assemble untrusted input into PowerShell source; use parameter binding or process APIs with separate argument arrays.

## 31. PSScriptAnalyzer: Static Analysis for PowerShell

PSScriptAnalyzer is a module that analyzes source via AST/rules and reports diagnostics such as unapproved verbs, aliases/style, common semantic pitfalls, compatibility, and sensitive patterns per version/config.

Example:

```powershell
Invoke-ScriptAnalyzer -Path '.\scripts\health-check.ps1'
```

**Requirement:** the module must be installed and managed. Never assume every Windows PowerShell or `pwsh` installation includes it. Pin module versions and settings in CI so rule behavior does not shift unexpectedly. Zero analyzer warnings **do not prove** the application is bug-free or secure.

## 32. PSScriptAnalyzer: Failure Conditions and Severity

A project may decide to fail CI on Error/Warning findings:

```powershell
$results = Invoke-ScriptAnalyzer -Path '.\scripts\health-check.ps1'

$blocking = @(
    $results | Where-Object {
        $_.Severity -in @('Error', 'Warning')
    }
)

if ($blocking.Count -gt 0) {
    $blocking | Format-Table -AutoSize
    exit 1
}
```

This is a **sample policy**, not a rule forcing every project to fail on every warning. A rigorous pipeline separates *missing module / analyzer launch error* from *tool ran with zero violations*. Never treat empty output from a failing command as PASS; check command availability, exceptions, and runner status.

## 33. PSScriptAnalyzer Settings Are Part of the Toolchain

A repository may maintain `PSScriptAnalyzerSettings.psd1` to pin rules, severities, exclusions, and policies per tool version.

### When Reviewing Settings

- Have any rules been disabled broadly?
- Are rule sets and versions pinned?
- Do CI and editors share the same settings?
- Are risky paths excluded from analysis?
- Do settings changes undergo PR review?
- Are parsers, plugins, and configs trusted and permission-controlled?

A modified static config can weaken the gate even when source files haven't changed. **Do not claim "CI is green" is sufficient if the rule set was silently relaxed.**

## 34. Suppressions in PowerShell Must Also Be Justified

A diagnostic may be a false positive caused by public API naming or external conventions. PSScriptAnalyzer provides suppression/config mechanisms varying by version.

### Workflow

1. Identify the exact rule and version.
2. Explain why the warning does not apply in context.
3. Scope the suppression to the smallest function or file.
4. Keep the rule enabled everywhere else.
5. Re-review when runtime or analyzer versions change.
6. If a warning involves dynamic code execution or secret handling, fix the root cause first.

Never disable an entire rule set just to "clear red squiggles in the editor".

## 35. PowerShell Parses PASS Yet Command Does Not Exist

Source like:

```powershell
NonExistent-Command -Mode Fast
```

can still be **grammatically valid**: the parser does not verify whether commands exist.

Likewise, a script can use a parameter added only in PowerShell 7, an unimported module, a missing .NET API, missing filesystem permissions, a native binary absent from PATH, or execution blocked by policy.

### Compensating Layers

- Lock down minimum PowerShell version/edition and module dependencies.
- Check `Get-Command`/parameter metadata in the target session where needed.
- Use mocks, fixtures, and non-destructive runtime tests.
- Run integration tests under the real job identity, sandbox, and paths.

## 36. PowerShell Execution Policy Is Not Syntax

PowerShell enforces execution policies and other controls depending on host/platform. A `.ps1` file can **parse PASS** yet be blocked at execution by policy, permissions, code signatures, or application control.

### Classification

- Syntax error: parser rejects source.
- Static violation: rule flags suspicious source pattern.
- Execution policy: script execution policy control.
- Permission failure: principal lacks access.
- Runtime error: command/API/data conditions unmet.

Never default to bypass flags or disabling policy just to "pass tests". **Execution policy does not substitute for a full security boundary.**

## 37. CMD/Batch Lacks an Equivalent Standard Parse-Only Checker

CMD has unique grammar for `if`, `for`, `call`, `%VAR%`, `!VAR!`, `^`, parentheses, and pipelines. There is no standard command like `cmd -n file.cmd` to read and parse an entire batch file while guaranteeing zero execution.

**Never confuse:**

```cmd
cmd /c script.cmd
```

with parse-only checking — that **executes** the batch file.

### Testing Strategy

- Review parser and variable expansion behavior.
- Minimize dynamic command string construction.
- Run smoke tests against fake data in a Windows sandbox/CI runner.
- Gate destructive actions behind an explicit apply mode.
- Prefer PowerShell or runtime APIs for complex logic needing better static checking.
- Never execute production batch scripts just to "check syntax".

## 38. CMD Parse-Time Expansion Inside Parenthesized Blocks

A harmless example:

```bat
@echo off
set "count=1"
(
    set "count=2"
    echo %count%
)
```

In typical CMD contexts, `%count%` expands when the entire parenthesized block is parsed, so `echo` can output `1`, not `2`.

`setlocal EnableDelayedExpansion` and `!count!` change expansion timing, yet can corrupt data containing `!`.

**Static review must inspect data content, delayed expansion mode, `call` re-expansion, and nested contexts**, not just count parentheses.

## 39. Interactive CMD `%F` Differs from Batch `%%F`

Interactive CMD:

```cmd
for %F in (*.txt) do @echo %F
```

Batch file:

```bat
for %%F in (*.txt) do @echo %%F
```

### Takeaways

- Copying a working interactive command straight into a `.cmd` file can break.
- `for /f` performs line/token parsing, not general-purpose safe filename iteration.
- Quoting paths containing spaces requires CMD-specific rules.
- Delayed expansion makes `!` in data alter evaluation.
- Parsing changes when commands pass through `cmd /c` or `call`.

Never assume PowerShell and CMD syntax rules or checkers are interchangeable.

## 40. Valid Syntax Can Still Be Command Injection

Conceptual example:

```text
userValue = "report & echo unexpected"
commandText = "cmd /c tool " + userValue
```

CMD may parse the resulting string as **multiple commands**, even though the business logic expected a single filename.

### What Static Tools Can Catch

They can flag string-built commands or uses of `Invoke-Expression`/`eval`, yet they cannot deduce every runtime user input.

### Remediation

- Validate IDs and restrict argument ranges.
- Use executable + argument arrays when runtime APIs support them.
- Never pass user data as shell code through `cmd /c`, `sh -c`, `eval`, or `Invoke-Expression`.
- Verify how the actual shell/launcher tokenizes arguments.
- Never treat parse success as a security certification.

## 41. Python `ast.parse`: In-Memory Syntax Checking

In projects where shells invoke Python helper scripts:

```python
import ast

source = 'name = "demo"\nprint(name)\n'
tree = ast.parse(source)
print(type(tree).__name__)
```

`ast.parse()` builds a syntax tree **without executing statements inside the string**.

### Limitations

- Validates grammar for the running Python version only, not every version.
- Runtime imports, undefined names, types, permissions, and side effects are unchecked.
- The parser can consume significant resources on oversized or deeply nested inputs; never treat it as an arbitrary-input sandbox.
- `exec`/`eval` on untrusted source are completely different from `ast.parse`.
- Compilers and type checkers enforce additional restrictions.

## 42. `python -m py_compile` Has File-Writing Side Effects

Running:

```sh
python3 -m py_compile ./scripts/helper.py
```

can compile source to bytecode and write `.pyc` files under `__pycache__` or a configured cache path. Even though application top-level logic does not execute, **this command is not strictly read-only**.

### Rules

- If CI allows artifacts/caches, control the output location.
- When zero writes are required, read source in test code and call `ast.parse`.
- Pin the Python version to match deployment.
- Never let checks write outside authorized directories in the source tree.
- Compilation success does not prove import dependencies exist or runtime logic is sound.

## 43. Python Type Checking Differs from Syntax Checking

In Python:

```python
name = "report"
count = 3
```

This is valid syntax, yet complex type and control-flow bugs require additional layers.

### Layers

- `ast.parse`: grammar.
- Ruff/Flake8: lints/style under configured rules.
- mypy/Pyright: type consistency within type annotation limits.
- pytest/unittest: executing code on fixtures.
- Integration tests: dependencies, filesystems, services.

Never confuse "type checker PASS" with "correct business logic / zero exceptions". Tool plugins, configs, and dependencies also require trust and version pinning.

## 44. JavaScript `node --check`: Parses JS Without Running the App

A `.js` helper can be syntax-checked via:

```sh
node --check ./scripts/helper.js
```

Use the **matching Node version and module mode** (CommonJS/ESM, package context, file extension). `node --check` does not load full runtime module dependencies, nor does it check API permissions or async logic.

Never use `node --check` as a TypeScript check: `.ts` sources require a TypeScript parser/compiler.

## 45. TypeScript `tsc`, ESLint, and Node Serve Different Goals

For TypeScript:

```typescript
const count: number = 3;
```

A Node JavaScript parser is not a TypeScript compiler. Separate layers:

- `tsc --noEmit` verifies grammar/types per TypeScript version and config without emitting JS artifacts under noEmit mode.
- ESLint checks lint rules using installed parsers/plugins.
- `node --check` verifies JavaScript syntax.
- Runtime tests verify transpiled/built artifacts in a real environment.

**Never run untrusted ESLint/TypeScript plugins alongside secrets or production privileges.** Lock dependency lockfiles and inspect cache/log behavior.

## 46. Bash Does Not Parse Child Python/Node/PowerShell Syntax

A shell script:

```sh
python3 helper.py
node helper.js
pwsh -File helper.ps1
```

can pass `bash -n` even when every helper script contains invalid syntax in its own language, because Bash parses only *the command invocation lines*, not the contents of those files.

### Enforce Layer-Appropriate Checks

1. Shell entrypoint → shell parser and ShellCheck.
2. Python helper → Python parser/lint/type rules if applicable.
3. JavaScript helper → Node parser/ESLint.
4. PowerShell helper → Parser/PSScriptAnalyzer.
5. Runtime integration → argument passing, environment, exit codes, encoding.

**A polyglot workflow needs one parser per language, not a single generic linter.**

## 47. Linters and Formatters Are Privileged Executables Too

Source analysis tools may:

- Read repository or home-directory configs.
- Load plugins or parser packages.
- Write cache, report, or temporary files.
- Access the network depending on tool/config.
- Spawn child processes.
- Consume large memory/CPU when parsing source.
- Leak raw code, config, or paths into logs.

### Safeguards

- Pin tool versions and dependencies from trusted sources.
- Run untrusted PR CI lint jobs in isolation without production secrets.
- Disable autofix/write flags in read-only inspection steps.
- Never grant elevated privileges just to run a linter.
- Inspect flags like `--fix`, `--write`, and `--cache` before using them.
- Treat config/plugin changes as security-sensitive in code review.

**"Not executing the target script" is not the same as "no code executes inside the toolchain".**

## 48. A Missing Tool Is Not a Source PASS

A CI log showing:

```text
shellcheck: command not found
```

means the checker **did not run**. Distinguish three distinct cases:

1. Tool unavailable or runner misconfigured.
2. Tool ran and reported violations.
3. Tool ran cleanly with zero blocking violations.

Never write:

```sh
shellcheck ./script.sh || true
```

in a quality gate, because it masks both missing tools and source violations.

**Verify command/tool availability first, then inspect the linter's exit status.**

## 49. `set -e` Does Not Replace Explicit Status Capture

Shells apply `set -e` exceptions inside `if`, `while`, `&&`, `||`, pipelines, and functions.

A clear pattern:

```sh
if ! command -v shellcheck >/dev/null 2>&1; then
    printf 'ERROR: shellcheck missing\n' >&2
    exit 127
fi

if shellcheck ./scripts/build.sh; then
    printf 'ShellCheck PASS\n'
else
    printf 'ShellCheck FAIL\n' >&2
    exit 1
fi
```

### A Common Pitfall

Right after `if ! tool; then`, `$?` holds the **negated** exit status from `!`, not the tool's original exit code. If you need to distinguish nonzero reasons, capture the status inside the proper branch or assignment immediately.

## 50. Piping Into `tee` Can Mask Analyzer Failures

Example:

```sh
shellcheck ./script.sh | tee shellcheck.log
```

Without `pipefail`, the pipeline exit status can reflect `tee` instead of `shellcheck`, yielding a false PASS.

### Better Patterns

- Bash targets can enable `set -o pipefail` and inspect status.
- POSIX sh targets cannot assume `pipefail` exists; capture output via files or another logging mechanism.
- CI runners can record the linter's exit status before formatting or displaying logs.
- Never let loggers, filters, or `grep` erase the upstream exit status.
- When a linter acts as a quality gate, the final step status must faithfully reflect the linter result.

**Pretty logging must never discard failure signals.**

## 51. Pick the Exact Target Contract, Not Just the Language

A repository may host multiple script types:

| File/Group | Target Runtime | Syntax Check | Static Analysis | Runtime Tests |
| --- | --- | --- | --- | --- |
| `scripts/deploy.bash` | Bash >= project minimum | `bash -n` at target version. | ShellCheck `-s bash`; `shfmt`. | Sandbox/mocks; never real deploy. |
| `scripts/health.sh` | POSIX sh, dash, ash | `sh -n` + parser matrix. | ShellCheck `-s sh`; portability review. | Representative runner images. |
| `scripts/setup.zsh` | Zsh | `zsh -n`. | Zsh-aware rules/review. | Target Zsh versions. |
| `scripts/config.fish` | Fish | `fish -n`. | `fish_indent` check + review. | Target Fish versions. |
| `scripts/maintain.ps1` | PowerShell 5.1 or 7+ | `Parser.ParseFile` on target engine. | PSScriptAnalyzer per policy. | Pester/mocks/sandbox. |
| `scripts/legacy.cmd` | Windows CMD | No universal standard parse-only mode. | Review parser/escaping conventions. | Windows sandbox fixtures. |
| `tools/helper.py` | Project-pinned Python version | `ast.parse`/compile. | Ruff/mypy where applied. | Python runtime tests. |
| `tools/helper.js` | Project-pinned Node.js runtime | `node --check`. | ESLint/TypeScript tools. | Node tests. |

This is an **illustrative matrix**, not a claim that every shell/tool is installed in a real project. For any actual repository, read the team's contract and check only scripts within authorized scope.

## 52. Distinguish Syntax, Semantics, and Execution Context

A script containing:

```sh
#!/bin/sh

output=/srv/app/current
printf '%s\n' "$output"
```

passes parser grammar and likely draws no ShellCheck warnings. Yet in production:

- Does `/srv/app/current` exist?
- Is the script permitted to create/read that output?
- Could the script hit another user's file?
- Does the config path traverse a symlink?
- Does the process run with the right cwd and permissions?
- Does output follow retention/policy rules?

**Static PASS never grants operational authorization.** Every delete, move, chmod, upload, or deploy still requires explicit scope, authorization, dry-run validation, and runtime checks.

## 53. Finding Multiple Scripts: Separate "Discover Files" from "Invoke Shell"

A CI job checking all `.sh` files under `scripts/` should avoid:

```sh
for file in $(find scripts -name '*.sh'); do
    bash -n "$file"
done
```

because command substitution plus word splitting breaks on filenames containing spaces or newlines.

### Safer Options

- Use a manifest or version-controlled file list via an API keeping one filename per record.
- POSIX `find -exec bash -n {} +` when supported and all matched files share the Bash dialect.
- CI framework file filters built on structured VCS lists.
- Language-specific tools accepting directory targets natively.
- When NUL-delimited streams are needed, check producer, consumer, and target shell support.

If a folder mixes POSIX sh and Bash files, **never force all of them through one parser** solely because they end in `.sh`.

## 54. Paths and Option Parsing in Lint Tools

Filenames can look like:

```text
scripts/my script.sh
scripts/-test.sh
```

Quote arguments in CLI calls:

```sh
bash -n "./scripts/my script.sh"
```

For names starting with `-`, some tools accept `--` to end option parsing; you can also keep explicit `./` path prefixes or use argument-list APIs.

### Notes

- Not every utility or version honors `--`.
- Building a command string from user input and passing it to `sh -c` is not equivalent to direct argv passing.
- Proper quoting does not prove the path is safe to read or that the repo is trusted.
- Never traverse symlinks into private directories just to "lint everything".
- When linting files from untrusted PRs, run with restricted permissions and secret isolation.

**Quality pipelines share the exact same path and trust boundaries as any other shell program.**

## 55. Syntax Checks Must Fail When the Parser Is Missing

A CI step like:

```sh
if command -v dash >/dev/null 2>&1; then
    dash -n ./scripts/portable.sh
fi
```

quietly **skips the check** if `dash` is absent and reports success anyway.

If `dash` is a required target shell, fail explicitly when missing:

```sh
if ! command -v dash >/dev/null 2>&1; then
    printf 'ERROR: dash required by test matrix\n' >&2
    exit 127
fi

if dash -n ./scripts/portable.sh; then
    printf 'dash syntax PASS\n'
else
    printf 'dash syntax FAIL\n' >&2
    exit 1
fi
```

This is an **illustrative CI snippet**, not executing user scripts in this session. A missing required tool is an **infrastructure failure**, not a valid script.

## 56. Checking Generated Scripts and Auto-Generated Files

Projects may use templates/generators to emit shell scripts:

```text
template → render variables → generated.sh → execute
```

### Check at the Right Stage

- Check template grammar independently, knowing templates themselves need not be valid shell syntax.
- Check generated source **after rendering** with the target parser.
- Run ShellCheck on generated output when appropriate.
- Prevent user data from turning into code injection during template rendering.
- When the generator changes, test output on representative fixtures.
- Ensure the exact artifact checked is the one executed.
- Avoid checking an outdated generated file that diverges from deployment.
- Never dump generated output derived from production secrets into logs.

Static analysis on an **unrendered template** does not guarantee the rendered output parses cleanly.

## 57. `eval`, Dynamic `source`, and Command Strings Limit Coverage

Example:

```sh
config_file=$1
. "$config_file"
```

The entrypoint parses cleanly, yet `config_file` could contain **arbitrary shell code** controlled by a caller or attacker.

### Static Analysis Blind Spots

- How `config_file` is passed in.
- File contents at runtime.
- Whether the file is swapped before sourcing.
- Whether sourced code relies on mutable global shell state.
- Whether `eval`/command substitutions synthesize new commands.

### Security Boundaries

- Parse untrusted configuration **as data**, never sourcing it as executable code.
- When genuinely loading code, verify provenance, file ownership, and least privilege.
- Analyze all managed sourced scripts, not only the entrypoint.
- Add sandboxed runtime/integration tests.
- Never accept "ShellCheck PASS" as proof against code injection.

## 58. Static Analysis False Positives and False Negatives

**False positive:** the analyzer flags a pattern, yet under the exact contract the behavior is intentional and proven safe.

**False negative:** the analyzer emits no warning, yet the script still contains a bug or vulnerability.

### Examples

- A linter flags a variable as undefined when the service launcher injects it by contract.
- A linter cannot detect a symlink swap between `realpath` and `rm`, missing a TOCTOU flaw.
- A linter spots missing quotes around a list variable without knowing an argument-preserving array is needed.
- A linter does not fully model every external utility option or locale effect.
- Syntax is valid, yet runtime permissions block reading the input file.

### Response Strategy

Map every warning to a **testable hypothesis**, inspect the contract, fix the root cause or document a narrow justified suppression—never optimize purely for "zero warnings" regardless of semantics.

## 59. Severity Policies and Legacy Code Baselines

Older repositories may contain hundreds of lint findings. Turning on "all warnings are errors" overnight can stall engineering workflows.

### Pragmatic Rollout

1. Make parser syntax checks mandatory on all files: syntax errors must never be ignored.
2. Pin analyzer/tool versions and configs.
3. Record a baseline of existing legacy warnings.
4. Block new warnings in modified code per policy.
5. Prioritize warnings tied to security, quoting, data loss, or portability.
6. Schedule gradual reduction of legacy warnings by code ownership.
7. Communicate and review impact before raising strictness gates.
8. Never use `|| true` to fake a baseline over all errors.

A baseline does not mean "turn off linting". It is an explicit, tracked checkpoint for incremental improvement.

## 60. Formatting Checks Must Not Mutate Files Inside a Gate Step

A read-only CI step can run:

```sh
shfmt -d ./scripts/portable.sh
```

printing diffs for the author to fix. By contrast, `shfmt -w` **modifies files on disk**, potentially producing unintended changes or obscuring which exact source was verified.

### Workflow Split

- Local pre-commit hooks: may autoformat if permitted by project policy.
- CI quality gates: run non-mutating check/diff modes only.
- PR autofix bots: if automated formatting commits are desired, isolate them into an authorized workflow.
- When archiving linter logs in CI, check whether they expose sensitive paths or secrets.
- Never apply another dialect's formatter to "fix syntax".

## 61. PowerShell Static Analysis Still Depends on Execution Context

A PowerShell check running in Windows CI:

```text
Engine: PowerShell 7
Target application: Windows PowerShell 5.1
```

can pass new syntax that the older target engine rejects.

### Proper Validation

- Parse on engine 5.1 when 5.1 is supported.
- Enable PSScriptAnalyzer compatibility rules where configured.
- Smoke-test on the actual target engine in a sandbox.
- Separate missing module/cmdlet version errors from syntax errors.
- If code targets PowerShell 7+ only, declare that minimum version and stop claiming 5.1 compatibility.
- Remember `Import-Module` or profiles can execute code with side effects; static AST parsing does not import target modules.

**Each engine/version is a distinct cell in the support matrix**, not merely "Windows".

## 62. Shell Options and Environment Alter Runtime Results

A script can pass `bash -n` yet behave completely differently at runtime under:

```sh
set -u
set -e
```

failing on unset variables or behaving unexpectedly in compound commands and pipelines. `pipefail` itself exists only in certain shells/versions and must be documented in the contract.

### Beyond the Parser

- `IFS`, `LC_ALL`, `PATH`, `HOME`, and `TMPDIR` alter behavior.
- Shell functions and aliases override command resolution.
- `shopt` and Zsh options alter expansion rules.
- `stdin`/TTY availability differs between interactive terminals and CI.
- Different working directories break relative paths.
- Concurrency and filesystem state can change after pre-checks.

**Passing syntax in the right shell does not prove the runtime environment matches.** Representative fixtures and integration tests remain essential.

## 63. Testing `exit`/`return` and Business-Meaningful Errors

In shell:

```sh
if grep -q 'needle' file.txt; then
    printf 'found\n'
else
    printf 'not found or an error\n'
fi
```

is valid syntax, yet `grep` exiting `1` (no match) versus `2` or another error code (depending on implementation) carry different meanings. A single `"not found or error"` message can mask permission or I/O failures.

### Additional Tests Needed

- Matching fixture.
- Non-matching fixture.
- Unreadable file in a sandbox.
- Missing tool or unsupported option.
- Parser/source failure.
- Exit code propagation across functions, pipes, and `if`.

Static analyzers catch **some** status-handling bugs, but cannot replace testing external utility contracts.

## 64. Do Not Treat "Parse-Only" as Data Authorization Validation

A script containing:

```sh
TARGET=/srv/jobs
```

may be valid syntax. Yet a subsequent command:

```sh
# Do not run in this lab:
# rm -rf -- "$TARGET"
```

can wipe data if path-root policy is not enforced.

### Clear Separation

- Parser: statement grammar is valid.
- Static analyzer: may flag suspicious patterns.
- Security review: path authorization, symlink/TOCTOU protection, least privilege.
- Unit/integration tests: side effects confined strictly to a sandbox.
- Deployment: backups, approvals, rollback.

**Never let a clean linter run authorize real-data mutations automatically.**

## 65. Local Git Hooks Help Speed Up Checks, Not Replace CI

A pre-commit hook can run ShellCheck/`shfmt` on staged files before committing. Still:

- Users can bypass hooks or lack local tool installations.
- Local tool versions may diverge from CI.
- Hooks often inspect only staged/changed files, missing dependent files.
- Autofix hooks can silently rewrite files mid-commit.
- Repo-supplied hooks execute with local user permissions and must be trusted.
- CI serves as the centrally governed quality gate with pinned tool versions.
- Runtime tests must still execute independently.

**Local hooks give fast feedback; CI enforces consistency.**

## 66. Pin Linter and Formatter Versions

Drift risk:

```text
Developer A: ShellCheck version X
Developer B: ShellCheck version Y
CI:           auto-updating latest image
```

Rule sets and syntax support shift across releases, causing warnings to appear or disappear unpredictably.

### Policy

- Select managed container/image or package versions.
- Log tool versions concisely in CI output.
- Review upgrades via explicit dependency-bump PRs.
- Verify compatibility against the minimum supported shell.
- Avoid mutable `latest` tags for reproducible builds.
- Check suppressions, baselines, and runtime outputs during upgrades.
- Provide local helper commands to verify installed versions.

Pinning does not mean freezing vulnerable versions forever; it keeps upgrades deliberate and auditable.

## 67. Running Analyzers on Untrusted PRs: Least Privilege

An attacker submitting a PR can modify linter config files, package scripts, or hook code.

### Pipeline Hardening

- Never inject production secrets into lint jobs triggered by untrusted PRs.
- Run inside isolated runners/containers with restricted filesystem and network access.
- Pin analyzer binaries and dependencies.
- Never run `npm install` with untrusted lifecycle scripts unless policy allows; use a package workflow with an explicit threat model.
- Never `source` repository files to populate the environment before linting.
- Restrict checkout tokens from having write permissions.
- Guard caches and artifacts against poisoning.
- Never echo environment variables, raw arguments, or secrets to logs.
- Review linter rule/config changes with the same scrutiny as security code.

**Static analysis does not imply zero untrusted execution** if configs, plugins, or setup scripts run inside the job.

## 68. Script Generators, Templates, and Interpolated CI YAML

Many pipelines generate shell commands inside YAML workflows:

```text
CI YAML → shell command string → shell -c
```

Here **two parsers** are involved: the CI templating language and the shell parser. Valid YAML does not prove the interpolated shell command is valid or safe.

### What to Verify

- YAML/CI pipeline syntax.
- Resulting shell syntax **after interpolation** against fixture values.
- Quoting of CI-injected variables.
- Never interpolating untrusted branch names or PR titles as executable shell syntax.
- Proper argument boundaries when spawning subprocesses.
- Runtime exit-status propagation.
- Exact runner-provided environment variables.

Shell snippets embedded in YAML should be treated as executable code; static linters scanning standalone `.sh` files will miss them.

## 69. Exit Statuses and Accurate Failure Reporting

A pipeline should clearly separate failure classes:

| Situation | Reported Result |
| --- | --- |
| Missing parser binary | **Infrastructure FAIL**. |
| Parser ran, syntax error found | **Syntax FAIL**. |
| Non-empty formatter diff | **Style FAIL**, if style is gated. |
| Linter reports blocking diagnostics | **Static FAIL**. |
| Tool crash/timeout | **Tool FAIL/UNKNOWN**, never silent PASS. |
| Runtime fixture assertion failed | **Behavior FAIL**. |
| All scoped checks passed | **Scoped PASS**, not a security certification. |

### Avoid

- Appending `|| true` after required checks.
- Letting `tee` pipelines hide exit codes.
- Grepping stdout for `"error"` instead of checking exit codes and structured diagnostics.
- Treating empty output from a crashed tool as PASS.
- Treating informational hints as critical security blockers unless policy dictates.
- Reporting unsupported targets as verified.

## 70. Triaging Static Findings by Risk

A sound review workflow:

1. Read the diagnostic ID, line number, and rule documentation.
2. Confirm the source's target interpreter and version.
3. Inspect expansion, quoting, input trust level, and side effects.
4. Build a minimal safe reproduction if unclear.
5. Classify as a real bug, false positive, style issue, or policy mismatch.
6. Fix source/contract; document justified suppressions only where warranted.
7. Re-run parser and linter checks.
8. Run runtime tests against fixtures.
9. Verify edits still handle spaces/newlines in paths properly.
10. Require separate authorization, backup, and restore reviews for side-effecting commands.

**The goal is not merely erasing red warnings; the goal is stronger evidence that the script behaves correctly and safely in its target environment.**

## 71. Lab 1 — Syntax PASS While the Runtime Command Does Not Exist

Create a lab file (only inside a learning workspace):

```sh
#!/bin/sh

nonexistent_command_name
```

Run **parse-only** verification:

```sh
sh -n ./lab1.sh
```

### Prediction and Answer

The parser can PASS because `nonexistent_command_name` is syntactically a valid command name. If executed for real (no execution needed in this lab), the shell reports command not found. **The parser never checks PATH commands or permissions.** This first lab demonstrates why syntax PASS does not equal runtime PASS.

## 72. Lab 2 — Bash Array vs. POSIX sh

Sample file:

```bash
#!/usr/bin/env bash

names=("alpha" "beta")
printf '%s\n' "${names[@]}"
```

Syntax check only:

```sh
bash -n ./lab2.bash
dash -n ./lab2.bash
```

Run `dash -n` only if `dash` is available and part of your target matrix. A matching Bash parser normally reports PASS, whereas `dash` normally reports FAIL near `(`. No `printf` command inside the file needs to run to observe this.

**Question:** Does `bash -n` PASS allow CI to invoke this file via `sh lab2.bash`?

**Answer:** No. The actual interpreter must be Bash, or the source must be rewritten in POSIX sh.

## 73. Lab 3 — A Bashism Can Slip Past Parse-Only Checking

Sample file:

```sh
#!/bin/sh

name=demo
if [[ "$name" == demo ]]; then
    printf 'matched\n'
fi
```

Check:

```sh
sh -n ./lab3.sh
shellcheck -s sh ./lab3.sh
```

### Analysis

Some shells parse `[[` as an ordinary command name and therefore **parse PASS**, yet fail at runtime when the command is absent. ShellCheck flags the Bash-only construct under POSIX sh mode.

**Portable fix:**

```sh
if [ "$name" = demo ]; then
    printf 'matched\n'
fi
```

### Lesson

Syntax checks and static portability rules complement each other; never assume every bashism triggers a parser error.

## 74. Lab 4 — ShellCheck and Unquoted Variables

Lab file:

```sh
#!/bin/sh

path='file with spaces.txt'
printf '%s\n' $path
```

If ShellCheck is available:

```sh
shellcheck -s sh ./lab4.sh
```

### Prediction

`SC2086` is expected for the unquoted expansion. Basic fix:

```sh
printf '%s\n' "$path"
```

### Question

If `$path` holds **multiple filenames**, should you simply quote the whole string and call it fixed?

**Answer:** Not automatically. Storing multiple filenames in one flat string may itself be the wrong data model; use positional parameters, Bash arrays, or safe delimited streams per contract.

## 75. Lab 5 — Formatter and Analyzer Catch Different Issues

Bash sample:

```bash
#!/usr/bin/env bash

name="demo"

if [[ -n "$name" ]]; then
printf '%s\n' "$name"
fi
```

Run non-mutating checks only:

```sh
bash -n ./lab5.bash
shellcheck -s bash ./lab5.bash
shfmt -d ./lab5.bash
```

### Observations

- The parser accepts the syntax.
- ShellCheck likely emits no serious logic warnings for this trivial script.
- `shfmt` suggests indenting `printf`.
- Style diffs differ from syntax errors.
- **Never run `shfmt -w`** in a read-only check step where file edits are unauthorized.

## 76. Lab 6 — PowerShell AST Without Executing Source

PowerShell snippet using a here-string missing a closing `}`:

```powershell
$source = @'
function Get-Demo {
    Write-Output "hello"
'@

$tokens = $null
$errors = $null

[void][System.Management.Automation.Language.Parser]::ParseInput(
    $source,
    [ref]$tokens,
    [ref]$errors
)

Write-Output "Error count: $($errors.Count)"
foreach ($problem in $errors) {
    Write-Output $problem.Message
}
```

### Prediction

The parser reports the unclosed function block; `Write-Output "hello"` **inside the source string** is never called. The PowerShell host runs the wrapper to invoke the parser, without calling `Invoke-Expression` on the snippet.

### Limitation

Results depend on the active PowerShell version; the Parser API does not verify cmdlets or runtime permissions inside the script.

## 77. Lab 7 — Python In-Memory AST Parsing

```python
import ast

cases = {
    "valid": "name = 'demo'\nprint(name)\n",
    "invalid": "if True\n    print('oops')\n",
}

for label, source in cases.items():
    try:
        ast.parse(source)
    except SyntaxError as exc:
        print(label, "FAIL:", type(exc).__name__)
    else:
        print(label, "PASS")
```

### Outcome

`valid` parses PASS; `invalid` fails for missing `:`. Statements inside the strings do not execute and no `.pyc` files are created.

**Question:** Can the AST parser verify `import some_missing_package`?

**Answer:** No. Missing packages are a runtime/dependency concern, not grammar parsing.

## 78. Lab 8 — Node.js and TypeScript Are Distinct Parser Targets

Sample JavaScript:

```javascript
const value = 3;
console.log(value);
```

Check:

```sh
node --check ./lab8.js
```

TypeScript snippet:

```typescript
const value: number = 3;
```

requires a version-matched TypeScript toolchain rather than relying solely on `node --check`. `tsc --noEmit` is appropriate for checking types and compiler errors per project configuration.

**Takeaway:** file extensions do not decide everything; source language and runtime/build contracts select the parser.

## 79. Lab 9 — Batch Expansion Without a Standard Parse-Only Mode

Sample `.cmd` file:

```bat
@echo off
set "count=1"
(
    set "count=2"
    echo %count%
)
```

### Questions

1. In standard CMD batch execution, will `echo` likely print `1` or `2`?
2. Is `cmd /c lab9.cmd` a parse-only check?
3. Should you run a batch file that deletes real data just to "test syntax"?

**Answers:** (1) It typically prints `1` because percent expansion happens when the block is parsed. (2) No; `/c` executes the command. (3) No; use sandboxes, fixtures, and keep destructive logic gated outside test modes.

## 80. Lab 10 — Designing a Multi-Language Quality Gate

Hypothetical project:

```text
scripts/check.sh    → POSIX sh on dash and BusyBox ash
scripts/repair.ps1  → PowerShell 7+
```

Pipeline design:

```text
1. Verify required tools are installed at pinned versions.
2. Parse check.sh on sh/dash/ash targets.
3. Run ShellCheck -s sh and shfmt diff/check.
4. Parse repair.ps1 via PowerShell 7 Parser.ParseFile.
5. Run PSScriptAnalyzer per policy.
6. Run unit tests with private temp workspaces and mocked side effects.
7. Run a runtime matrix verifying versions, env, and permissions.
8. Report source errors separately from tool/infrastructure failures.
```

### Exercises

- If ShellCheck is missing, may the pipeline report PASS?
- If PowerShell parses PASS, what if a runtime parameter only exists in a newer PowerShell release than the target?
- What if linters PASS yet the script deletes the wrong root path?

**Answers:** (1) No, if the tool is required; that is an infrastructure FAIL. (2) Verify minimum target version, parameter availability, and runtime tests. (3) Enforce path authorization, filesystem boundaries, safe tests, and security review, because linting never proves business safety.

## 81. Static Testing Troubleshooting Matrix

| Symptom | Likely Cause | Next Diagnostic Step |
| --- | --- | --- |
| `bash -n` PASS yet `sh` fails | Bash-specific grammar or different shell version | Identify real launcher; check `sh -n`, ShellCheck `-s sh`, runtime test |
| `sh -n` PASS yet `[[` reports not found | Parser treated `[[` as a command name without checking availability | Rewrite with POSIX `[ ]` or lock target to Bash |
| `dash -n` errors on `(` | Bash array syntax or process substitution | Convert source to POSIX or run under pinned Bash |
| ShellCheck SC2086 | Unquoted expansion risks word splitting/globbing | Review data model; quote or switch to array/argv |
| ShellCheck warns on wrong dialect | Shebang/`-s` mismatches real target | Lock target runtime; never tweak flags just to hide warnings |
| ShellCheck skips sourced file | Dynamic path or different lookup path | Check each sourced file; use trusted source annotations per policy |
| ShellCheck warns on generated code | Template/indirection in source | Check rendered output and fix generator |
| `shfmt` shows diff while ShellCheck PASSES | Style mismatch, not necessarily broken logic | Format per policy and inspect semantic diff |
| `shfmt` rejects Zsh/Fish | Wrong language/parser | Use `zsh -n`, `fish -n`, and matching tools |
| `checkbashisms` missing | Tool not installed | Fail infrastructure if required or fix CI image |
| Parser errors on quote/here-doc at EOF | Unclosed delimiter or CRLF line endings | Inspect exact lines, encoding, and quoting |
| Script fails only on Bash 3.x | Newer grammar/features used | Test against minimum target version |
| PowerShell Parser PASS, command not found | AST does not validate cmdlets/runtime | Check modules/cmdlets/parameters in target session |
| PowerShell 7 PASS, 5.1 fails parse | Version syntax incompatibility | Parse on 5.1 if supported |
| `Invoke-ScriptAnalyzer` unrecognized | Module not installed/loaded | Verify dependency; never treat empty output as PASS |
| Too many PSScriptAnalyzer warnings | Legacy code or rule policy update | Pin versions, establish baseline, prioritize security |
| PSScriptAnalyzer false positive | Analyzer lacks context | Review contract and apply narrow, justified suppression |
| CMD `cmd /c` executes unwanted action | Mistook `/c` for parse-only | Stop immediately; smoke-test only in sandbox |
| Batch `echo %count%` prints old value | Parse-time percent expansion in block | Evaluate delayed expansion and `!` in data |
| Python AST PASS, import fails | Runtime dependencies/venv differ | Run unit tests in target interpreter |
| `py_compile` creates unexpected `.pyc` | Compiler writes bytecode cache | Use `ast.parse` or managed cache paths |
| Node `--check` fails on TypeScript | Wrong parser used on `.ts` | Use matching TypeScript compiler/type checker |
| ESLint job writes cache | Tool cache enabled in config | Inspect flags, output paths, and CI isolation |
| CI ignores ShellCheck failure | `|| true` or pipeline masks status | Capture checker status directly, enable `pipefail` where available |
| CI reports PASS with missing tool | Missing tool was silently skipped | Gate strictly on tool availability |
| Git hook PASSES yet CI FAILS | Tool version/config drift | Pin versions and share identical config |
| Clean linter run still wipes wrong path | Static rules do not enforce path authorization | Sandbox testing and security boundary review |
| Script fails only on BusyBox | Utility options or ash differences | Test in exact container image and probe capabilities |
| Warning says variable unset, works at runtime | Launcher injects variable | Document contract and test set/unset behavior in-process |
| Valid syntax still crashes service | Permissions, cwd, env, TTY, network | Run integration tests under exact service account |

**Treat this table as a hypothesis map**, not automatic root-cause proof. Gather exit status, interpreter version, tool version, and redacted logs before editing code.

## 82. Self-Check Exercises and Answers

### Exercise 1 — Syntax Check

**Question:** What does a successful `bash -n` prove?

**Answer:** That the invoked Bash version's parser accepts the source grammar. It does not prove the script runs cleanly, external commands exist, or data operations are safe.

### Exercise 2 — Target Language

**Question:** Is a `#!/bin/sh` file passing `bash -n` guaranteed to be POSIX portable?

**Answer:** No. You must check POSIX sh grammar/semantics with a parser matrix (`dash`/`ash`), static portability rules, and runtime tests.

### Exercise 3 — Shebang

**Question:** When running `sh ./script.sh`, does `#!/usr/bin/env bash` determine the parser?

**Answer:** No. The caller explicitly invoked `sh`, so `sh` parses the script.

### Exercise 4 — Static Analysis

**Question:** Does ShellCheck run the entire target script to find errors?

**Answer:** Not normally; it performs static source analysis. Even so, the linter executable and any plugins/configs run as live code with privileges and must be trusted.

### Exercise 5 — Bash Arrays

**Question:** Why is `names=(a b)` outside a POSIX sh target?

**Answer:** It uses Bash array assignment syntax, which POSIX shell grammar does not require.

### Exercise 6 — `[[ ]]`

**Question:** Why can `sh -n` pass a script using `[[ ]]` that then fails at runtime?

**Answer:** The parser can treat `[[` as a simple command name. Parse-only checking does not verify that the builtin or command exists.

### Exercise 7 — `command -v`

**Question:** Does finding `grep` on `PATH` prove `grep -P` supports PCRE?

**Answer:** No. Run a behavior probe/runtime test matching the implementation and input contract.

### Exercise 8 — `shfmt`

**Question:** Do `shfmt` and ShellCheck serve the same purpose?

**Answer:** No. `shfmt` mainly formats/parses shell source, whereas ShellCheck flags coding, logic, and portability patterns.

### Exercise 9 — `shfmt -w`

**Question:** Why avoid `shfmt -w` in a read-only CI gate?

**Answer:** `-w` rewrites files on disk. Non-mutating diff/check mode is appropriate for validation.

### Exercise 10 — `checkbashisms`

**Question:** Does `checkbashisms` PASS guarantee all GNU/BSD utility flags are portable?

**Answer:** No. It targets certain Bash-specific shell constructs and does not check all external utilities.

### Exercise 11 — Shell Version

**Question:** Why test on the minimum Bash/PowerShell version rather than only the latest?

**Answer:** Parsers, grammars, and APIs evolve; source accepted by a new release may fail to parse or run on an older target.

### Exercise 12 — PowerShell AST

**Question:** Does `Parser.ParseFile` execute commands inside the `.ps1` file being read?

**Answer:** No. It produces an AST, tokens, and errors; the wrapper invoking the API is still an active process.

### Exercise 13 — `Invoke-Expression`

**Question:** Should you use `Invoke-Expression` to "just check syntax"?

**Answer:** No. It executes the source string; use the PowerShell Parser API instead.

### Exercise 14 — PSScriptAnalyzer

**Question:** Is `Invoke-ScriptAnalyzer` built into every PowerShell installation?

**Answer:** No. The module must be installed and managed per toolchain contract.

### Exercise 15 — PowerShell Commands

**Question:** Does `.ps1` parse PASS prove a newly added cmdlet works in Windows PowerShell 5.1?

**Answer:** No. Verify target engine, module, and parameter availability plus runtime tests.

### Exercise 16 — Severity

**Question:** Should pipelines fail automatically on every Information warning from every analyzer?

**Answer:** That depends on quality policy. Lock down severities, baselines, and tool versions instead of treating every rule equally by default.

### Exercise 17 — Suppression

**Question:** When encountering a false positive, is the first step disabling the entire rule?

**Answer:** No. Understand the rule and context, fix code if needed, or add a narrowly scoped, reviewed suppression with justification.

### Exercise 18 — CMD

**Question:** Is `cmd /c myscript.cmd` a parse-only check?

**Answer:** No. It executes the script; batch files require manual review and safe sandbox runtime tests.

### Exercise 19 — CMD Percent Expansion

**Question:** Why can `%VAR%` inside a parenthesized batch block evaluate differently after `set`?

**Answer:** Percent expansion normally happens when the block is parsed, before commands inside the block execute.

### Exercise 20 — Python AST

**Question:** Does `ast.parse` run `print` inside the source string?

**Answer:** No. It only builds the syntax tree.

### Exercise 21 — Bytecode

**Question:** Does `python -m py_compile` guarantee zero file writes?

**Answer:** No. It can emit `.pyc`/`__pycache__` files.

### Exercise 22 — Node.js

**Question:** Does `node --check` check TypeScript type errors?

**Answer:** No. Use the matching TypeScript parser/compiler/type checker.

### Exercise 23 — Mixed Languages

**Question:** If a shell script invokes `python helper.py` and passes `bash -n`, is the Python helper guaranteed valid syntax?

**Answer:** No. Bash only parses the command invocation line; check the helper with a Python parser.

### Exercise 24 — Missing CI Tool

**Question:** If ShellCheck is absent on the runner and the step skips with success, did it meet the quality gate?

**Answer:** No, if ShellCheck is required. That is an infrastructure failure.

### Exercise 25 — `|| true`

**Question:** Why never append `|| true` after a required linter?

**Answer:** It hides violations, missing tools, and linter crashes.

### Exercise 26 — Pipelines

**Question:** Can `shellcheck file | tee log` exit 0 even if ShellCheck failed?

**Answer:** Yes in shells without `pipefail`, because exit status comes from the last command (`tee`); capture analyzer status directly.

### Exercise 27 — CI Security

**Question:** Because static tools don't run the target app source, is it safe to run them on untrusted PRs with production secrets?

**Answer:** No. Configs, plugins, and setup scripts can execute arbitrary code; isolate runners, pin dependencies, and withhold secrets.

### Exercise 28 — Generated Scripts

**Question:** Does a template passing its syntax check prove the rendered shell output parses cleanly?

**Answer:** No. Parse-check rendered output against test fixtures and defend against code injection during rendering.

### Exercise 29 — Runtime

**Question:** Does a clean linter run authorize running `rm -rf` in production?

**Answer:** No. Path authorization, sandbox tests, destructive-effect review, least privilege, and backup/rollback are still mandatory.

### Exercise 30 — End-to-End Flow

**Question:** What is a sound verification sequence for an automation script?

**Answer:** Lock interpreter/version → parser check → static rules/style → portability matrix → fixture runtime tests → integration/security review → monitored rollout with recovery.

## 83. Syntax Checking and Static Analysis Checklist

- [ ] Is the **exact language of every file** identified?
- [ ] Do you know whether the real launcher invokes `sh`, `bash`, `pwsh`, `cmd`, or another binary?
- [ ] Have you separated shebang hints from explicit caller interpreter selection?
- [ ] Is the minimum supported shell/runtime version locked per deployment?
- [ ] Are POSIX sh files checked on target shells (`dash`, BusyBox ash where applicable)?
- [ ] Are Bash files checked with `bash -n` on target versions?
- [ ] Are you avoiding treating Bash POSIX mode as full POSIX certification?
- [ ] Do checks separate syntax errors from command-not-found/runtime errors?
- [ ] Is ShellCheck run with `-s` matching the true target dialect?
- [ ] Are rule IDs, lines, and input contracts inspected before editing?
- [ ] Are you avoiding "fixing" unquoted string lists by adding broken quotes?
- [ ] Are word splitting, pathname expansion, and `"$@"`/arrays verified?
- [ ] Are control flow and exit-status propagation verified?
- [ ] Are sourced libraries and generated code checked in actual execution form?
- [ ] Are `eval` and dynamic execution of untrusted input avoided?
- [ ] If `shfmt` is a style gate, does CI run non-mutating diff/check mode?
- [ ] Are formatters kept distinct from analyzers?
- [ ] Have you evaluated `checkbashisms` or portability review where needed?
- [ ] Are Zsh scripts checked with target `zsh -n`?
- [ ] Are Fish scripts checked with version-appropriate `fish -n`/formatting?
- [ ] Do PowerShell checks use Parser AST instead of dot-sourcing or `Invoke-Expression`?
- [ ] Are PowerShell 5.1 and 7+ tested per support policy?
- [ ] Is the PSScriptAnalyzer module and version managed?
- [ ] Have PSScriptAnalyzer rules, severities, and settings been reviewed?
- [ ] Do CMD/batch workflows avoid treating `cmd /c` as parse-only?
- [ ] Is batch code reviewed for `%VAR%`, `!VAR!`, `call`, `for`, and escaping?
- [ ] Are Python helpers checked with version-matched parser/compile tools?
- [ ] If using `py_compile`, are `.pyc` write side effects controlled?
- [ ] Are Node JS helpers checked with `node --check` matching module/version?
- [ ] Does TypeScript use its own compiler/type checker instead of a JS parser?
- [ ] Is external command behavior tested independently from shell syntax?
- [ ] Do gates verify tools actually ran rather than trusting empty logs?
- [ ] When a required checker is missing, does CI report infrastructure FAIL?
- [ ] Have all `|| true` overrides masking checker failures been removed?
- [ ] Are exit statuses preserved across pipelines and `tee`?
- [ ] Do CI and local hooks use pinned tool versions and shared config?
- [ ] Do untrusted PR lint runs execute in a sandbox without production secrets?
- [ ] Are configs, plugins, autofixes, and caches reviewed with bounded side effects?
- [ ] Are false positives, false negatives, and real code bugs distinguished?
- [ ] Do suppressions include rule ID, rationale, narrow scope, and review?
- [ ] Is there a managed baseline/gate for legacy repositories with many warnings?
- [ ] Are runtime unit tests backed by fixtures and private temp workspaces?
- [ ] Do runtime tests cover paths with spaces, newlines, Unicode, and leading hyphens?
- [ ] Do target integration tests verify permissions, cwd, `PATH`, and locale?
- [ ] Is there a separate security review for path traversal, quoting, and side effects?
- [ ] Do reports avoid claiming lint PASS proves delete/move/deploy safety?
- [ ] Are errors reported separately by layer (syntax/static/style/tool/runtime)?
- [ ] Are interpreter versions, tool versions, and check scopes recorded in CI reports?
- [ ] After fixes, is the exact failing entrypoint, service, or runner re-tested?

## 84. References

Consult documentation for the **exact versions** of tools and target engines in use, since flags, rules, and grammars evolve over time:

1. [GNU Bash Manual — Invoking Bash](https://www.gnu.org/software/bash/manual/html_node/Invoking-Bash.html): options such as `-n` and invocation modes.
2. [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): startup and environment behavior during checks/runtime.
3. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): shell grammar, expansion, and commands.
4. [ShellCheck documentation](https://www.shellcheck.net/): static analysis and rule codes.
5. [ShellCheck GitHub repository](https://github.com/koalaman/shellcheck): CLI options, directives, and shell support.
6. [shfmt / mvdan/sh](https://github.com/mvdan/sh): parser, formatter, and flags.
7. [checkbashisms manual](https://manpages.debian.org/testing/devscripts/checkbashisms.1.en.html): bashism detection in scripts.
8. [Zsh manual](https://zsh.sourceforge.io/Doc/Release/): grammar, invocation options, and startup.
9. [Fish shell documentation](https://fishshell.com/docs/current/): `fish -n`, `fish_indent`, and non-POSIX syntax.
10. [Microsoft Learn — PowerShell Parser.ParseFile](https://learn.microsoft.com/en-us/dotnet/api/system.management.automation.language.parser.parsefile): PowerShell AST parsing.
11. [Microsoft Learn — PowerShell Parser.ParseInput](https://learn.microsoft.com/en-us/dotnet/api/system.management.automation.language.parser.parseinput): parsing source strings.
12. [PSScriptAnalyzer repository](https://github.com/PowerShell/PSScriptAnalyzer): module, rules, and settings.
13. [Microsoft Learn — `Invoke-ScriptAnalyzer`](https://learn.microsoft.com/en-us/powershell/module/psscriptanalyzer/invoke-scriptanalyzer): invocation and output.
14. [Microsoft Learn — Windows CMD](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd): CMD parameters and startup rules.
15. [Microsoft Learn — `for`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/for): `%` in interactive CMD versus batch files.
16. [Python — `ast`](https://docs.python.org/3/library/ast.html): parsing and AST inspection.
17. [Python — `py_compile`](https://docs.python.org/3/library/py_compile.html): compilation and output files.
18. [Python — `compileall`](https://docs.python.org/3/library/compileall.html): module compilation.
19. [Node.js CLI — `--check`](https://nodejs.org/api/cli.html#-c---check): syntax check per Node version.
20. [TypeScript compiler options](https://www.typescriptlang.org/tsconfig/): compiler configuration and `noEmit`.
21. [ESLint documentation](https://eslint.org/docs/latest/): JavaScript lint rules, configs, and plugins.

**Limitations:** Parsers and static analyzers validate against language models and rule sets; they cannot prove full correctness, security, or production behavior. The labs illustrate behavior inside authorized workspaces; never use static tools as justification to execute untrusted code with high privileges. Scripts using `source`, `eval`, templates, dynamic command strings, and external utilities require additional tests and dedicated review.

## 85. Summary

**Syntax checking and static analysis must match the exact language, version, and target.** `bash -n`/`sh -n` checks the grammar of the invoked shell; `dash -n` or other target shells help catch portability issues. ShellCheck inspects coding, quoting, and portability patterns, `shfmt` focuses on formatting, while Zsh and Fish use their own parsers and tooling. PowerShell AST `ParseFile`/`ParseInput` inspects source without executing script statements; PSScriptAnalyzer adds static rule checks. CMD/batch has no equivalent general parse-only mode, requiring manual review and sandboxed runtime tests against fake data. Python, Node, and TypeScript helpers must be checked with their own language parsers and toolchains.

**A parse PASS does not prove runtime tools exist, permissions are valid, paths are safe, or business logic works.** Static PASS does not eliminate false negatives, dynamically generated code, external utility quirks, TOCTOU races, or command injection. Lock down dialects and versions, evaluate rules meaningfully, and justify suppressions. In CI, verify checkers genuinely execute, preserve upstream exit codes, pin tool versions, and isolate untrusted configs/plugins from secrets.

A trustworthy pipeline follows **target contract → syntax checks → static analysis/style → portability matrix → runtime fixtures/integration → security review and deployment verification**. Missing required checkers must fail infrastructure checks; source fixes must address real semantics; and data-destructive actions always require authorization, sandboxing, backup/rollback, and post-condition verification. That is how static verification transforms from a mere green checkmark into meaningful evidence for safe, testable, maintainable automation.
