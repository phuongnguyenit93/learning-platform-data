# Reviewing Shell, Version, and Target Platform

> **Chapter:** Script Review  
> **Module:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell to automate work safely and testably.

## 1. Where this lesson fits in the script review workflow

When receiving a script in a pull request, the first question is not merely "does it run on the author's machine?", but **"which shell language will execute this script, with which version, and on which operating system and toolset?"**. Without answering this, a reviewer can hardly evaluate syntax, quoting, options, external calls, and error-reporting mechanisms accurately.

For example, `[[ -f "$path" ]]` may be valid in Bash but is not POSIX `test` syntax; `sed -i` has GNU/BSD variants; `$LASTEXITCODE` is a PowerShell variable rather than a Bash variable. The same file may run when invoked with `bash file.sh` yet fail when CI invokes `sh file.sh`.

After this lesson, you will be able to:

1. Read the **execution contract**: shell, interpreter executable, minimum version, OS, and toolchain.
2. Inspect the shebang, file extension, launcher, CI environment, and execute permissions without confusing them with one another.
3. Distinguish **POSIX sh**, Bash/dash/ash/ksh/zsh, and PowerShell; understand the limits of the claim "portable".
4. Detect the required minimum version from actual constructs instead of guessing from the file extension.
5. Separate **shell syntax errors** from GNU/BSD/BusyBox utility differences, path issues, locale, encoding, permissions, and the process model.
6. Propose minimal, justified changes, or require the author to explicitly document unsupported platforms.
7. Require evidence including syntax checks, behavior tests, and test environments matching the target before approving.
8. Write actionable review comments: **finding → impact → target → recommendation → additional evidence needed**.

**Scope:** This is a guide to *reviewing scripts*, not a guarantee that every shell/OS version is compatible. Illustrative examples should be run in an **authorized test environment** with dummy data, without using credentials or production files.

## 2. Boundary map: scripts do not run in a vacuum

~~~text
Source file + invocation method
        |
        v
Launcher: terminal / cron / CI / systemd / Task Scheduler / application
        |
        +--> Actual interpreter: sh / bash / pwsh / powershell.exe / ...
        |          |
        |          +--> version + options + startup/profile mode
        |
        +--> CWD, PATH, environment, locale, identity, arguments
        |
        v
Shell parses source, expansions, redirections
        |
        v
Utilities/native executables: grep/sed/find/git/python/...
        |
        v
OS + filesystem + process/permission model
        |
        v
Exit status + stdout/stderr + file/network side effects
~~~

A reviewer must know **which layer** a failure belongs to. Do not attach a generic "script is not portable" label when the real cause is `grep -P` not being installed, or the CWD in a service differing from the developer's machine.

| Field | Review question | Example evidence |
|---|---|---|
| Interpreter | What actually parses the file? | CI run command and resolved executable path. |
| Version | From which version are the required features available? | Bash associative arrays require Bash 4+. |
| OS | Is the host Linux, macOS, native Windows, or WSL? | Required target matrix and runner. |
| Utilities | Which tools are called, and are their flags POSIX? | GNU/BSD `sed`, `find`/`date` options. |
| Runtime | How are CWD/PATH/locale/home/permissions provided? | Runner config and sanitized logs. |
| Behavior | Does the result match the protocol? | Assertions for exit codes, streams, and effects. |

## 3. Write out the support scope before reading line by line

### 3.1. A verifiable compatibility statement

~~~text
Executable: scripts/export-report.sh
Interpreter: POSIX /bin/sh
Target OS: Declared Debian Linux + Alpine Linux + macOS runners
External tools: POSIX printf, test, sed, grep, sort
Input: UTF-8 text, file names may contain spaces
CWD: project root specified by caller
Exit: 0 success, 2 usage error, nonzero on I/O failure
Unsupported: Windows native without a POSIX shell environment
Evidence: syntax + contract tests under each required target
~~~

Another contract can also be valid:

~~~text
Executable: scripts/build.bash
Interpreter: Bash >= 4.0
Target OS: Pinned Linux x86_64/arm64 images with Bash 4+
External tools: GNU coreutils at approved versions
Unsupported: macOS system Bash 3.x, /bin/sh (dash/ash), PowerShell
Evidence: Bash minimum-version CI job + production image tests
~~~

And an example for PowerShell:

~~~text
Executable: scripts/publish.ps1
Interpreter: PowerShell 7+
Target OS: Verified Windows Server and Linux runners
External tools: git + version-pinned deployment CLI
Execution: pwsh -NoProfile -File scripts/publish.ps1
Unsupported: Windows PowerShell 5.1 unless a dedicated test job exists
Evidence: Pester + native process/exit contract tests
~~~

This does not mean Bash is "less portable" than POSIX in every situation. If a project manages Bash 5.x across all runners, using Bash arrays can be **clearer and safer** than forcing a set of arguments into a manually concatenated shell string. The review must be based on the actual contract.

### 3.2. Do not fill in missing assumptions yourself

If a PR only states "works on Linux/macOS", ask **which OS versions, where the shell is invoked from, which shell versions, and which external utilities**. If the repo/CI does not specify targets, the reviewer should note **contract not yet established**, rather than assuming Linux always has Bash or macOS has GNU sed.

### 3.3. Classify required and optional scope

- **Required target:** a release must have PASS evidence; a missing job cannot be considered verified.
- **Supported but optional environment:** may be tested on a schedule, but the level of guarantee must be clearly stated.
- **Unsupported target:** failure may be expected rejection behavior; this should be documented.
- **Unknown/unverified:** do not mark PASS or claim support just because the author has not encountered an error yet.

### 3.4. The reviewer's goal is not to expand the matrix infinitely

Prioritize the lowest supported version, differing implementations that introduce real risk, the production runtime, and a few impactful variants such as locale/path. A large matrix that does not test output/status/permissions only creates a false sense of security.

## 4. Check how the script is invoked before checking the shebang

### 4.1. The same file can have multiple interpreters

Suppose `scripts/check.sh` starts with:

~~~bash
#!/usr/bin/env bash
items=(one two)
printf '%s\n' "${items[@]}"
~~~

| Invocation | What parses the source? | Reviewer conclusion |
|---|---|---|
| `./scripts/check.sh` | Interpreter requested by the shebang if OS/launcher supports it | May be Bash, but still depends on execute permissions/PATH. |
| `bash scripts/check.sh` | Bash chosen by the caller | May ignore the shebang to select Bash. |
| `sh scripts/check.sh` | `sh` chosen by the caller | Bash arrays are not portable to dash/ash. |
| `. scripts/check.sh` | Current shell itself sources the contents | May modify the caller's variables/CWD/options. |
| Inline CI `run: ...` | Interpreter specified by the CI config | Do not infer from the extension or another file's shebang. |

**Assessment:** if a job runs `sh scripts/check.sh`, changing a comment or renaming the extension to `.bash` does not fix the parser; either the launcher must be changed to `bash` **or** the source must be rewritten for POSIX sh, with corresponding tests.

### 4.2. File extensions are naming conventions, not proof

`.sh` is commonly a shell script but does not guarantee POSIX; `.bash` typically signals Bash-specific code; `.ps1` is PowerShell source. Unix kernels typically rely on the execute interface/shebang when running a file directly, not on the file extension to choose Bash. Windows file associations, PowerShell script execution, and policies operate under different mechanisms.

### 4.3. Distinguish a program from a shell wrapper

A service might invoke `/usr/bin/python3`, and Python then calls `subprocess.run(["/bin/sh", "job.sh"])`. The reviewer must examine the **actual launcher path**, not just the final source file. Similarly, `cmd.exe /c`, `powershell.exe -Command`, or `bash -c` adds another parsing layer that can alter quoting/argv.

### 4.4. Evidence to request in the PR

The reviewer should see the **exact invocation command** used by CI/task scheduler/service, how arguments are passed, and the working directory. If missing, leave a review comment:

> Please specify whether the script is launched using `sh`, `bash`, or `pwsh` in CI/production. The file currently uses features tied to a specific interpreter; checking the shebang alone is insufficient if the launcher invokes a different interpreter.

### 4.5. Watch out for interactive/login shells

A terminal may read `.bashrc`, `.profile`, or a PowerShell profile depending on mode; CI is usually non-interactive. Aliases, functions, `PATH`, and startup options may exist on a developer's machine but not on the runner. A review should not ask to "source my profile" to legitimize an undeclared dependency.

## 5. Evaluating shebang and executable resolution

### 5.1. A shebang is a request to the launcher, not a dependency installer

~~~sh
#!/bin/sh
~~~

typically selects the system's POSIX-style sh on Unix systems that have `/bin/sh`. Meanwhile:

~~~bash
#!/usr/bin/env bash
~~~

requires the system to have `env` at the specified path, and the `bash` executable is resolved via the calling process's `PATH`. This is convenient when interpreters live in different locations, but it does not guarantee the right version and carries a **PATH shadowing** risk if the path contains untrusted directories.

### 5.2. Cases where a shebang does not behave as expected

- The file lacks the executable bit on Unix when invoked directly.
- The interpreter path does not exist or lacks execute permission.
- The file uses CRLF: the CR character can end up in the interpreter path or argument; a BOM before `#!` also causes errors.
- Overly long shebangs or multiple arguments: limits and handling vary across OSes; `/usr/bin/env -S` is not available in all versions of `env`.
- CI explicitly runs `sh file`, bypassing the shebang that would select Bash.
- Native Windows does not have a general POSIX shebang mechanism like Unix, though WSL/MSYS2 have their own environments.

### 5.3. Reviewers must verify the executable path in the right context

In an authorized test runner, observe:

~~~sh
command -v sh
command -v bash
command -v env
~~~

`command -v` looks up a shell command name, though depending on the shell it can return an alias or function. If you need to prove the exact binary, check the resolved executable and version via OS/runtime APIs or verified tooling. Do not log the entire `PATH` if it contains sensitive paths.

### 5.4. Error 126/127 requires context

In a POSIX shell, exit 127 typically suggests **command not found**, and 126 typically means **found but cannot execute**. However, a missing interpreter/shebang or dynamic loader can appear with a `No such file or directory` message even when the script file itself exists. Do not conclude the CWD is wrong from a single error line alone.

### 5.5. Actionable finding template

> **Blocker — interpreter not pinned:** the file uses Bash arrays, but CI invokes it with `sh`. On dash/ash, the script may fail before executing its logic. Recommend switching the launcher to a Bash version that supports arrays, documenting the minimum version, and adding a behavioral test on the target image; or rewriting the source for POSIX sh and testing across at least two implementations.

## 6. POSIX sh is a syntax and behavior contract, not a single shell name

### 6.1. Two common review approaches

**If the contract is POSIX sh:** audit the code to avoid Bash-only constructs and non-portable external flags. Run syntax and behavior checks on independent implementations (such as dash and BusyBox ash) in approved images.

**If the contract is Bash:** do not unconditionally demand removing all `[[...]]`/arrays; verify the minimum Bash version and proper launcher while keeping quoting and argument boundaries safe.

### 6.2. Quick identification table

| Construct | Can it be expected in baseline POSIX sh? | What should the reviewer do? |
|---|---|---|
| `case "$x" in ... esac` | Yes | Check patterns and default branch. |
| `[ "$x" = foo ]` | Yes | Quote variables, test empty input. |
| `printf '%s\n' "$x"` | Yes | Prefer for explicit output. |
| `$((x+1))` | Yes | Check numeric input and range. |
| `. ./config.sh` | Yes | Source only trusted code; it executes in the caller. |
| `[[ $x == foo ]]` | No | Bash/ksh-style; requires a matching contract. |
| `function name { ... }` | Not the standard POSIX definition form | POSIX uses `name() { ...; }`. |
| `a=(one two)` | No | Bash arrays or a different language. |
| `<<< "$input"` | No | Bash here-string. |
| `<(command)` | No | Process substitution. |
| `source file` | No | POSIX uses `. file` (source must be trusted). |
| `local x` | Not guaranteed by baseline POSIX | Shell-specific extension. |
| `set -o pipefail` | Not in many older POSIX targets/editions | Check the declared edition/version. |

### 6.3. Parsing success does not guarantee command availability

In some shells, `[[ "$x" = foo ]]` may parse as a simple command and then fail at runtime reporting that `[[` was not found. Therefore `sh -n` is only a static parse check and does not prove full behavioral portability.

### 6.4. Differences that cannot be fixed by quoting

Quoting `"$value"` preserves an argument containing spaces, but it **does not create** Bash arrays in dash or `grep -P` in BSD grep. Reviewers must classify grammar, semantics, and external tool capability issues before recommending a fix.

## 7. Auditing Bash features by minimum version

### 7.1. A Bash shebang does not guarantee every syntax in every version

Multiple Bash version branches exist across different machines. A PR that adds `declare -A` must be evaluated against the **minimum supported version**, not just the result on the author's machine.

| Bash feature | Notable conditions/limits |
|---|---|
| Indexed arrays `a=(x y)` | Long-standing in Bash; still not POSIX sh. |
| Associative arrays `declare -A map` | Bash 4.0 and newer. |
| `mapfile`/`readarray` | Bash 4+ in common usage; not part of POSIX sh. |
| `globstar` via `shopt -s globstar` | Available since Bash 4; option must be enabled and globs tested. |
| `nameref` via `declare -n` | Bash 4.3+; use caution with dynamic variable names. |
| `wait -n` | Available from Bash 4.3+ in common builds; options continued evolving. |
| `${var@Q}` and parameter transforms | Bash-specific feature with specific version milestones to verify. |
| `[[ ... =~ ... ]]` | Bash regex matching; quoting and locale affect meaning. |

Milestones are review hints; when supporting a specific version, **check the manual for that exact version**, run behavioral tests, and avoid lumping "Bash 4" into a single build.

### 7.2. Version guards must run before version-dependent logic

~~~bash
#!/usr/bin/env bash
if (( BASH_VERSINFO[0] < 4 )); then
    printf 'This script requires Bash 4 or newer\n' >&2
    exit 2
fi

declare -A formats=([json]=enabled [csv]=enabled)
printf 'json=%s\n' "${formats[json]}"
~~~

This is Bash source, not portable to POSIX sh despite the guard. Newer constructs can cause older parsers to fail **before the guard ever has a chance to run**, because the shell must parse the enclosing construct before execution. For features that cannot even parse on older versions, test an external launcher version check or separate the code into another file.

### 7.3. Version number alone is not enough

`BASH_VERSINFO` and `BASH_VERSION` show the running version. However, build options, OS libraries, shell options such as `extglob`/`nullglob`, environment startup, `bash --posix`, and invocation as `sh` also matter. A newer Bash version does not automatically fix missing quotes, a wrong PATH, or `set -e` bugs.

### 7.4. Reviewer checklist for a PR adding declare -A

1. Does the contract already specify Bash ≥4?
2. Does CI/production invoke `bash` or `sh`?
3. Does the macOS target provide a separately installed sufficiently new Bash?
4. Are keys/values containing spaces, empty strings, and Unicode tested?
5. Is there a behavioral test on the lowest committed Bash version?
6. Are unsupported versions rejected clearly rather than silently producing wrong results?

## 8. PowerShell: edition, OS, and native arguments

### 8.1. Windows PowerShell 5.1 differs from PowerShell 7+

Windows PowerShell 5.1 runs on Windows and uses .NET Framework; PowerShell 7+ (`pwsh`) runs cross-platform on modern .NET. There are differences in installed modules, default encodings, native arguments, certain operators, and process/OS APIs. Do not conclude that every `.ps1` works across every edition.

### 8.2. Questions a reviewer should ask

| Item | Required evidence |
|---|---|
| Entry point | `powershell.exe` or `pwsh`? |
| Version | Minimum `PSVersion`, version-dependent features? |
| OS | Does it use Windows Registry, UNC, ACL, or GUI APIs? |
| Native args | How are external executables called with spaces/quotes? |
| Exit | Does it propagate a process exit code when the script fails? |
| Errors | How are cmdlet non-terminating errors handled? |
| Encoding | Are file encoding and newlines chosen for the consumer? |
| Profiles | Does it depend on an interactive profile to load modules? |

### 8.3. $LASTEXITCODE differs from $?

~~~powershell
# $trustedExe must point to an executable approved before running.
& $trustedExe --version
$nativeExit = $LASTEXITCODE
if ($nativeExit -ne 0) {
    throw "Native tool failed: $nativeExit"
}
~~~

`$LASTEXITCODE` typically holds the numeric exit code of the most recent native executable; `$?` is the Boolean success status of a statement in PowerShell. Reviewers must check that the script reads the right value to report failures, especially in pipelines mixing cmdlets and native tools.

### 8.4. Location and current directory are not identical concepts

~~~powershell
Write-Output ('provider=' + (Get-Location).Path)
Write-Output ('filesystem-cwd=' + [Environment]::CurrentDirectory)
Write-Output ('pid=' + $PID)
~~~

`Get-Location` can refer to the filesystem or another provider such as the Registry; native executables use the filesystem CWD. If a script constructs paths like `./config.json`, test it under the exact host, provider, and launcher.

### 8.5. Do not turn data into PowerShell source

~~~powershell
$label = 'Report; Write-Output NOT_EXECUTED'
Write-Output $label
# Do not do: Invoke-Expression "Write-Output $label"
~~~

For data coming from CI/events/users, use typed parameters and argument lists. `Invoke-Expression` or `[scriptblock]::Create($text)` is a code-execution boundary, not a data parser.

### 8.6. Encoding and modules must match the target

Windows PowerShell 5.1 and PowerShell 7 have different default file encodings in several APIs and cmdlets. When generating JSON/CSV, explicitly choose the encoding expected by the consumer and verify the bytes. Do not assume modules installed on Windows exist on Linux; `Get-Module -ListAvailable` only inspects the current host.

### 8.7. Sample review comment

> **Compatibility risk — PowerShell version:** the workflow declares support for Windows PowerShell 5.1, but the new code uses syntax/APIs unverified on that version. Please test under 5.1 or raise the contract to PowerShell 7+, aligning the runners, documentation, and process-level tests.

## 9. External utilities: the right shell can still hit the wrong platform

### 9.1. Calling an external command is a dependency

`grep`, `find`, `date`, `sed`, `stat`, and `readlink` are not all implemented by the current shell itself. The same `#!/bin/sh` on Linux with GNU tools and on macOS with BSD utilities can accept different options.

| Diff indicator | Risk | What the reviewer should request |
|---|---|---|
| `sed -i` | GNU/BSD differ in how backup suffix is accepted | Test on GNU/BSD fixtures, choose target-appropriate invocation. |
| `grep -P` | PCRE flag is not present in every grep | Use ERE if sufficient, or declare a tool supporting PCRE. |
| `date -d` | GNU date-style parsing is not common in BSD date | Use a runtime API or explicitly require GNU date. |
| `find -maxdepth` | Extension beyond some POSIX environments | Test implementations across the matrix. |
| `stat -c` | GNU `stat` differs from BSD `-f` | Branch per OS or use a filesystem API. |
| `readlink -f` | Canonicalization flags differ | Check version/capability and semantics. |
| `sort -V` | GNU-style version sorting | Define business ordering and support. |
| `xargs -r` | Empty-input behavior and options differ | Test empty input and paths with spaces. |

Do not claim "all BSDs lack this option" without knowing the version. Ask specifically: **which executable, which version, running where, taking what input, and producing what output?**

### 9.2. PATH can select the wrong binary

`command -v python3` in a developer's terminal is not necessarily the same Python invoked by systemd/cron/CI. There may be virtualenvs, multiple Java/Node versions, shell functions, aliases, and package-manager shims. When a script runs with elevated privileges or handles deployment, a PATH containing a directory writable by untrusted users is also a security risk.

**Recommendation:** pin tool versions in the image/runtime, verify which executable is called in the actual job, control PATH, and log sanitized versions. Do not hardcode personal machine paths into shared scripts.

### 9.3. Review output semantics, not just flag existence

Even if two implementations both support `-E`, regex rules, locale/collation, and encoding can produce different output. Test with inputs containing spaces, backslashes, empty lines, filenames starting with `-`, and Vietnamese text if applicable to the domain.

### 9.4. Avoid "fixing" by installing unapproved GNU tool suites everywhere

If the project only runs on Linux images with pinned GNU utilities, that is a **valid scope**. If macOS/BSD support is claimed, require an appropriate toolchain or dedicated handling branches; update the contract and CI alongside the code.

## 10. Target OS is more than an OS_NAME variable

### 10.1. Differences that must be considered

| Axis | Risk example | How to review |
|---|---|---|
| Filesystem paths | Windows drive/UNC vs Unix absolute paths | Identify the path API and launcher. |
| Case sensitivity | `Readme.md` differs from `README.md` depending on FS | Use case-consistent fixtures. |
| Symlinks/mounts | Same text path points to a different object | Check the process's filesystem view. |
| Line endings | CRLF/BOM breaks Unix shebangs | Test bytes and direct invocation. |
| File execute | Unix executable permission vs Windows execution mechanisms | Test launch behavior, not just parsing. |
| Identity | UID/EUID/GID vs Windows access token/UAC | Test under the expected service account. |
| Process model | POSIX signals vs Windows termination/console events | Do not assume `kill` equals `Stop-Process`. |
| Locale/encoding | `sort` collation, stdout encoding | Assert bytes/semantic text per contract. |
| Architecture | x86_64/arm64 native tools | Pin binary architecture and test target. |

### 10.2. WSL, Git Bash, and native Windows differ

WSL runs a Linux userland against a Linux kernel interface; Git Bash/MSYS2 provides a Unix-like runtime on Windows with path conversion when invoking native executables; Windows PowerShell uses a different parser and APIs. A PASS in WSL is **not sufficient** to conclude native CMD/PowerShell or Git Bash will also PASS.

### 10.3. Containers have their own namespaces

`WORKDIR` in a Dockerfile, `docker run -w`, or Kubernetes `workingDir` can determine the CWD. User namespaces/rootless mode and bind mount permissions affect access even if the container reports `uid=0`. A debug shell spawned via `docker exec` is a **different process**; its `pwd` is not necessarily the CWD of the main application that called `chdir`.

### 10.4. Services/CI may lack profiles, HOME, or network mappings

Cron, systemd, CI, Task Scheduler, and Windows Services have their own working directories, PATH, environments, and security identities. Every reviewer should ask: **what supplies the CWD, where do relative paths resolve, which token/account opens files, and are startup profiles loaded?**

### 10.5. Do not mutate global cwd to fix every error

In a concurrent service, calling `cd`/`process.chdir()` can cause other requests to read the wrong file. Prefer absolute paths from a defined base or a dedicated working directory when spawning a child process; test with two different CWDs to clarify the contract.

## 11. Quoting, arguments, data, and shells are tightly coupled

### 11.1. Review unquoted expansions

~~~sh
# Risk: globbing and word splitting if path holds arbitrary data.
# tool --input $input_file

# Typical safe direction in POSIX sh:
# tool --input "$input_file"
~~~

Quoting keeps an input containing spaces as a single argument. However, a tool can still interpret a value starting with `-` as an option; many utilities support `--` to mark end-of-options, though not all tools do. Check the target executable's contract.

### 11.2. Passing an argument list

In POSIX sh:

~~~sh
(
    label='Report name with spaces'
    set -- --label "$label" --format csv
    for arg do
        printf 'arg=[%s]\n' "$arg"
    done
)
~~~

Use `"$@"` when invoking an executable to preserve argument boundaries. In Bash:

~~~bash
args=(--label "$label" --format csv)
# approved_tool "${args[@]}"
~~~

Do not concatenate a command string and then `eval` it to "recover" spaces.

### 11.3. Avoid reparsing untrusted data

Patterns requiring special scrutiny: `eval "$input"`, `sh -c "$input"`, `Invoke-Expression $input`, Python `subprocess(..., shell=True)`, and Node `exec(command)`. When user/event data is involved, prefer **trusted executable + argv/data channel**. If dynamic source execution is genuinely required, it must have separate review, permissions, and isolation — do not rely on character blacklists.

### 11.4. Do not confuse text interpolation with code execution

A `;` inside `printf '%s\n' "$payload"` is data; when `payload` is passed into `eval`, it can be treated as a command separator in the subsequent parse pass. You do not need to run an exploit during review to prove the model: clearly pointing out the input → source parse path is enough to require a different design.

## 12. Environment, locale, encoding, and shell startup

### 12.1. Checklist of variables that can alter behavior

| Variable or state | What to check |
|---|---|
| `PATH` | Executable resolution, virtual envs, untrusted directories. |
| `PWD` and OS CWD | Relative input/output paths, logical/physical symlinks. |
| `HOME` | Config lookup and startup files, not automatically equal to CWD. |
| `IFS` | Word splitting in POSIX/Bash, affects unquoted variables. |
| `CDPATH` | Relative `cd` behavior in shell, may print extra output. |
| `BASH_ENV` | Bash noninteractive startup code when set. |
| `LANG` / `LC_ALL` | Locale, text classification, sort, encoding. |
| `TZ` | Parsing/display of times and dates. |
| PowerShell profile | Functions, aliases, modules, and environment variables per host. |

### 12.2. Locale can make tests differ

`LC_ALL=C` is often useful when the contract wants byte-oriented ordering and stable output; however, it can alter Vietnamese Unicode handling compared to expectations. The review must explicitly state "byte-order sort" vs "language-rule sort" and verify the target locale is actually installed.

### 12.3. Newlines and encoding are part of the contract

`printf 'ok'` differs from `printf 'ok\n'` in the final byte. Shell command substitution `$(...)` strips trailing newlines, so **do not use substitution output to assert byte-exact stdout**. Use file fixtures and `cmp`, or byte APIs in Python/Node/PowerShell. When writing files in PowerShell, specify encoding explicitly because defaults differ between Windows PowerShell 5.1 and PowerShell 7.

### 12.4. Do not demand dumping the whole environment for review

`env`, `set`, `ps -ef`, or process argument logs may contain tokens. Recommend an allowlist log: OS/shell version, sanitized executable path, CWD, locale, and status; never log raw secrets or the entire environment.

## 13. Seven-step review workflow: from contract to decision

### Step 1 — Verify the script's scope and origin

Read the PR description, expected inputs/outputs, system impact, and where the script runs. Is it used in production/deploy? Is the script an optional dev helper or a stable API for multiple teams? The level of assurance should be proportional to **actual risk and support scope**.

### Step 2 — Trace the invocation chain

Do not read only the new file. Identify the invocation command **within the PR scope provided**, CI/build jobs, or launcher contract; if absent, ask the author to provide it. Record the interpreter, flags, working directory, arguments, environment, and process account. A source file invoked from CI as `sh file.sh` must be reviewed as `sh` even if its contents have a Bash shebang.

### Step 3 — Identify shell/version-specific requirements

Read the diff and list constructs: `[[ ]]`, arrays, `declare -A`, here-strings, process substitution, `source`, `local`, `pipefail`, Bash-specific regex; PowerShell typed features, module dependencies, and native argument behavior. Do not conclude from the extension or a single `bash -n` PASS.

### Step 4 — List external commands and options

Find every call to `sed`, `grep`, `find`, `date`, `stat`, package managers, and app-specific CLIs. Check how they are resolved, whether a minimum version is pinned, and whether the flags actually exist on the target OS. Check utilities called indirectly inside functions or child scripts modified by the PR.

### Step 5 — Verify filesystem/process context

Check CWD, resource paths, quoting, permissions, locale, line endings, and exit code reporting. With user/CI inputs, pay special attention to dynamic command string construction, secret logging, and PATH shadowing.

### Step 6 — Require target-accurate evidence

| Evidence | What it proves | What it does not prove |
|---|---|---|
| `sh -n script.sh` | Target shell parses the file without certain syntax errors | Commands exist, output is correct. |
| `bash -n` | Currently invoked Bash parses the file | POSIX portability, older Bash runs it. |
| ShellCheck/PSScriptAnalyzer | Static scan for recognizable error patterns | Full utility/version/OS behavior. |
| Bats/Pester/unit tests | Logic and outputs across test cases | Shebang, process wrapper, deploy permissions if caller is bypassed. |
| CI contract test | Behavior on a specific target runner | Targets outside the matrix. |
| Integration test via real launcher | CWD/PATH/argv/status in real runtime | Every permission/production race condition. |

### Step 7 — Conclude with risk severity and action items

When evidence is missing, mark **unverified**, rather than assigning false failures or false PASSes. If an incompatibility on a required target can corrupt data/deployments, require a fix and tests before approving. If a target is out of scope, require documenting the limitation; do not force the author to support unrequested systems.

## 14. Finding classification and review comment standards

### 14.1. Recommended priority levels

| Level | When to use | Required outcome |
|---|---|---|
| **Blocker** | Fails on a required target, executes in the wrong shell, permission/secret flaw, or harmful output | Fix/guard + tests before merge. |
| **Major** | Claimed portability lacks evidence, minimum version unclear, incomplete error handling | Clear contract + evidence/scope adjustment. |
| **Minor** | Naming, comments, debug ergonomics, portability improvements outside required targets | Specific suggestion, can be follow-up if low risk. |
| **Question** | Missing context to conclude | One question confirming environment and launcher. |

These labels are guiding templates, **not imposed** over team policy. Each comment must be tied to reproducibility or technical reasoning; avoid marking a blocker merely out of dislike for Bash.

### 14.2. Copy-ready PR comment template

> **Finding:** New code uses `declare -A`, requiring Bash 4+.  
> **Impact:** The macOS target may use a system Bash that does not meet the minimum version.  
> **Evidence:** The contract does not currently pin Bash or include a matrix job for the lowest supported version.  
> **Action:** Please declare Bash ≥4, invoke the proper Bash executable in the launcher, and add tests on the minimum target; or rewrite to the POSIX contract if required.  
> **Decision:** Not approving until required targets have PASS evidence or the support scope is updated.

### 14.3. Avoid three time-wasting review patterns

1. **Vague commands:** "Run shellcheck" without stating the target shell or which warnings need fixing.
2. **Confusing preference with requirement:** Forcing every script into POSIX sh when the project intentionally standardizes on Bash 5.
3. **Unchecked suggestions:** "Just add sudo" or "just install GNU tools" without considering permission impact, dependencies, CI, and regression tests.

### 14.4. Clear conditional outcomes

If the author replies "the target is strictly Linux with Bash 5 in a pinned container", the reviewer can reclassify the finding from **Bashism blocker** to **documented dependency**. This must be recorded in the contract, tests, and release configuration — not just stated verbally in a comment.

## 15. Choosing an evidence matrix: minimal yet targeted

### 15.1. Sample target matrix for POSIX sh

| Job | Interpreter | Utility profile | Goal |
|---|---|---|---|
| Linux Debian-based | `/bin/sh` typically dash | GNU tools | Catch Bashisms, Linux GNU behavior. |
| Linux Alpine-based | BusyBox ash | BusyBox tools | Catch differing extensions/flags. |
| macOS | Host POSIX-style sh | BSD tools | Catch platform/utility assumptions. |
| Windows native | Outside default POSIX scope | Windows APIs | Document unsupported or test separately via WSL/MSYS2 if contracted. |

Job names are **design examples** only. A distro can change implementations or versions; each job must verify the actual interpreter rather than relying on the image name as sole proof.

### 15.2. Target matrix for Bash

If the contract is Bash ≥4, at least one job should run **a Bash near the lowest supported 4.x milestone** and another job should run the production version. If the OS target is macOS with upgraded Bash, CI must install/package the approved Bash version; do not assume `/bin/bash` on macOS satisfies it.

### 15.3. Target matrix for PowerShell

If supporting both Windows PowerShell 5.1 **and** PowerShell 7+, two job groups are needed; if supporting PowerShell 7 across OSes, include approved Windows/Linux/macOS runners. Pin module/plugin dependencies and test paths, encodings, native argv, and exit behavior on each group.

### 15.4. Select high-value boundary inputs

A test suite should include at least: empty argument, string with spaces, `'` and `"` quotes, `;`/`|` as literal text, filename starting with `-`, Vietnamese Unicode, missing input, child nonzero exit, a different CWD, an impactful locale, and output with/without a trailing newline.

### 15.5. Distinguish PASS, FAIL, SKIP, INFRA ERROR

- **PASS:** assertions on the target actually ran and succeeded.
- **FAIL:** behavior did not meet the contract.
- **SKIP:** optional case not executed due to a precondition, with a clear reason.
- **INFRA ERROR:** runner/image/network failed before behavior could be measured.

A skipped/unrun **required target** must not count as PASS to approve a release. Only claim "compatible" within the measured matrix and recorded artifact provenance.

## 16. Case review A — Bash array in a file named .sh

### 16.1. Illustrative pull request

~~~bash
#!/bin/sh
files=("first report.csv" "second report.csv")
for file in "${files[@]}"; do
    printf 'Processing %s\n' "$file"
done
~~~

Here `#!/bin/sh` declares `sh`, but array assignment and expansion are Bash syntax. On dash/ash this can produce syntax errors or wrong behavior depending on implementation. **Do not fix this by adding extra quotes around the array string.**

### 16.2. Two contract-driven fixes

**A — Project intentionally uses Bash:** change to `#!/usr/bin/env bash`, update the CI launcher to invoke Bash, check the Bash minimum version, and add tests on the actual target runtime.

**B — POSIX sh required:** do not use Bash arrays. If there is only a list of literal arguments, use positional parameters:

~~~sh
#!/bin/sh
set -- "first report.csv" "second report.csv"
for file do
    printf 'Processing %s\n' "$file"
done
~~~

`"$@"` can forward all arguments intact to another executable. This is not a general-purpose array replacement for every complex use case: when a script needs dynamic data structures, the reviewer may accept Bash/Python/PowerShell if the support contract matches.

### 16.3. Reviewers look beyond syntax

The revised script must also handle filenames with newlines, leading `-`, missing files, read permissions, process exit status, and output paths. If `printf` only reports `Processing` without performing the operation, **PASS** does not prove the data was processed. Test behavior where it actually executes.

### 16.4. Sample comment

> **Blocker — shell mismatch:** the file declares `/bin/sh` but uses Bash arrays. Please confirm the target: if Bash is required, update both the shebang *and* CI invocation and document the minimum Bash version; if POSIX sh is required, replace the construct and add a behavioral test on dash/ash.

## 17. Case review B — Tool extension on macOS

### 17.1. Hypothetical diff

~~~sh
#!/bin/sh
date -d 'yesterday' '+%Y-%m-%d'
~~~

Linux GNU date supports `-d`; BSD date on macOS does not provide the same contract. The script may parse cleanly in POSIX shell on both OSes, yet the external command is not portable.

### 17.2. Choosing a justified resolution

1. **If macOS is required:** use the date/time API of a cross-OS runtime supported by the project, define timezone/calendar semantics, and test month-end/DST boundaries if needed.
2. **If GNU date is a controlled dependency:** declare and pin the executable/toolchain on macOS, avoiding accidental calls to BSD `date`.
3. **If macOS is not supported:** update the contract and CI expected targets, and do not label the script macOS-compatible.

### 17.3. Evidence needed in the PR

| Item | Specify |
|---|---|
| Executable | Path and version of `date` in each job. |
| Invocation | Exact command/arguments executed. |
| Inputs | Timezone, locale, mock date. |
| Expected | ISO date output or declared format. |
| Errors | Exit code and stderr when target fails. |
| Regression | Actual tests on supported Linux + macOS. |

Do not push the burden onto the reviewer to "try running it on a macOS laptop" if the pipeline claims macOS support yet lacks a job. The author needs to supply target evidence.

## 18. Case review C — PowerShell wrapper calling a native CLI

### 18.1. Risky pattern

~~~powershell
param([string]$Name)
$command = "tool --name $Name"
Invoke-Expression $command
Write-Output 'done'
~~~

There are three review concerns: input is injected into PowerShell **source**, shell-native quoting is ambiguous, and the script may print `done` even if the tool failed. Furthermore `tool` is resolved via PATH; PowerShell 5.1/7+ differ in native argv behavior.

### 18.2. Alternative design

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Name
)

$exe = 'tool'  # Replace with an approved executable.
& $exe --name $Name
$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Tool failed with exit code $code"
}
Write-Output 'done'
~~~

Each argument is data; `$Name` is not parsed into new PowerShell source. **This code cannot be called production-ready** while `tool` is an illustrative name; binary identity, `--name` options, exit contract, and permissions must be verified. On Windows PowerShell 5.1, when calling native executables with empty strings/quotes, test actual versions instead of assuming splatting/argv behavior always matches PowerShell 7+.

### 18.3. Sample PR comment

> **Blocker — data-as-code + error propagation:** `Invoke-Expression` turns `Name` into part of the PowerShell source, while the native CLI status is unchecked. Please invoke the approved executable with separate arguments, check `$LASTEXITCODE`, and add tests with spaces/semicolon inputs, failure exits, and jobs for all supported PowerShell versions.

## 19. Review lab 1 — Classify constructs without modifying production files

**Goal:** Read two snippets and identify the correct contract; no external executable execution required.

### 19.1. Snippet A

~~~sh
#!/bin/sh
name=$1
if [ -z "$name" ]; then
    printf 'missing name\n' >&2
    exit 2
fi
printf 'name=[%s]\n' "$name"
~~~

Items a reviewer should confirm: POSIX syntax, missing argument check, quoted variable, separated `stdout`/`stderr`, error status 2. For a full assessment, also check empty vs absent input, extra args, and launcher/cwd target. `$1` typically expands to empty if no positional argument is passed and `set -u` is off; in a script with nounset enabled, default parameter expansion may be needed.

### 19.2. Snippet B

~~~bash
#!/usr/bin/env bash
set -u
args=(--name "$1" --mode test)
printf 'argc=%s\n' "${#args[@]}"
~~~

Note: this is a Bash-specific indexed array; `$1` with no argument under `set -u` can trigger an unbound variable error. The reviewer should recommend checking arity before reading `$1` to avoid `set -u` accidentally substituting for usage validation.

### 19.3. Conclusion table

| Snippet | Target shell | Review disposition |
|---|---|---|
| A | POSIX sh per scope | Approvable after runtime tests and argument contract. |
| B | Bash, with proper parser | Require `$#` validation, edge-case tests; do not invoke with `sh`. |

### 19.4. Exercise

Write a review comment of at most four sentences identifying: target shell, failure point on missing argument, minimal fix, and test to add. Focus on **observable behavior**, not merely "changing code style".

## 20. Review lab 2 — Distinguish parse pass from behavior pass

**Goal:** Design a safe test for a POSIX sh script across multiple implementations. All test files live in a learner-owned directory, requiring no admin privileges.

### 20.1. Illustrative subject script

Create `review-subject.sh` in a new test workspace:

~~~sh
#!/bin/sh
if [ "$#" -ne 2 ] || [ "$1" != show ]; then
    printf 'usage: show TEXT\n' >&2
    exit 2
fi
printf 'value=[%s]\n' "$2"
~~~

Contract:

| Input | stdout | stderr | Exit |
|---|---|---|---|
| `show hello` | `value=[hello]` + LF | Empty | 0 |
| `show "a b"` | `value=[a b]` + LF | Empty | 0 |
| `show "a; $(printf X)"` passed **as text literal** | Prints exact text, does not run `printf X` | Empty | 0 |
| Missing/wrong operation | Empty | Usage message + LF | 2 |

### 20.2. Minimum syntax tests

~~~sh
# Run only on authorized machines/CI with installed shells:
sh -n ./review-subject.sh
bash -n ./review-subject.sh
dash -n ./review-subject.sh
~~~

The `dash` line runs only if `dash` is present in the test environment; for a required target whose interpreter is absent, **it does not count as PASS**. Syntax tests do not prove the third case executes properly.

### 20.3. Behavioral test preserving data

~~~sh
#!/bin/sh
(
    set -u
    scratch=$(mktemp -d) || exit 1
    cleanup() {
        rm -f "$scratch/out" "$scratch/err" "$scratch/expected"
        rmdir "$scratch"
    }
    trap cleanup 0

    sh ./review-subject.sh show 'a; $(printf X)' \
        >"$scratch/out" 2>"$scratch/err"
    code=$?

    printf 'value=[a; $(printf X)]\n' >"$scratch/expected"
    [ "$code" -eq 0 ] || exit 1
    cmp "$scratch/expected" "$scratch/out" >/dev/null 2>&1 || exit 1
    [ ! -s "$scratch/err" ] || exit 1
    printf 'PASS\n'
)
~~~

`mktemp -d` and `cmp` are test dependencies that must be available; they are not provided by POSIX shell itself. Cleanup removes only the three fixture files and the newly created test directory, avoiding broad wildcards. If unexpected files appear in the fixture directory, `rmdir` fails and calls for investigation.

### 20.4. Reviewer comment when only bash -n exists

> Static parsing under Bash does not verify the script runs on POSIX sh and does not test argument boundaries, output, or exit codes. Please add behavioral tests on the actual target `sh`, using fixtures with spaces and metacharacters, comparing stdout/stderr and status; if the contract includes Alpine/macOS, add the corresponding runners.

## 21. Review lab 3 — Decision tree for PowerShell

**Goal:** Safely check PowerShell code against version/OS contracts without calling external tools.

### 21.1. Sample script with typed parameter

~~~powershell
param([Parameter(Mandatory = $true)][string]$Label)

Write-Output ('label=[' + $Label + ']')
~~~

Test source:

~~~powershell
$inputs = @(
    'normal'
    'Hai tu'
    'A; Write-Output NOT_EXECUTED'
    '$(Write-Output NOT_EXECUTED)'
)

foreach ($item in $inputs) {
    $actual = & ./show-label.ps1 -Label $item
    if ($actual -cne ('label=[' + $item + ']')) {
        throw "Unexpected output"
    }
}
~~~

`show-label.ps1` must be created by the learner from the sample script in the lab directory. Tests must be invoked in the chosen PowerShell, without executing source via `Invoke-Expression`. On native Windows PowerShell, execution policy/script paths can affect invocation; do not change machine-wide policy just to bypass environment errors.

### 21.2. Reviewing against different targets

- **Windows PowerShell 5.1:** verify syntax and encoding/file behavior on 5.1, ensuring module dependencies do not require PowerShell 7.
- **PowerShell 7 on Linux:** check actual `pwsh`, path case sensitivity, and absence of Windows-specific APIs.
- **PowerShell 7 on Windows:** check native CLI argument behavior, filesystem/ACL, and line endings.

An inline test on PowerShell 7 Windows does not automatically prove the other two targets.

### 21.3. Failure classification exercise

| Observation | Area to inspect first |
|---|---|
| `pwsh` not found | Launcher/PATH/runtime installation. |
| `HKLM:` does not exist on Linux | OS/provider-specific feature. |
| `Access is denied` | Token/ACL/integrity/file lock, not just parser. |
| Script uses different encoding than expected | PowerShell version/encoding API/consumer contract. |
| Native CLI returns 7 but script returns 0 | Error propagation and process exit code. |

## 22. Evidence package for reviewers

### 22.1. Evidence set to accompany a PR

~~~text
Revision: commit identifier
Scope: script file + launcher/CI change
Contract: interpreter + minimum version + required OS/arch
Dependencies: required external executables and options
Start mode: exact CI runner command / shebang usage
Environment: sanitized CWD, PATH strategy, locale, identity class
Static: syntax/lint status per shell
Behavior: stdout, stderr, exit, file side-effects
Negative cases: missing args, invalid input, missing tools/files
Compatibility: target results PASS/FAIL/SKIP/INFRA ERROR
Artifacts: sanitized logs and fixture definitions
Known limitations: unsupported targets and follow-up owner
~~~

There is no need to upload the entire process environment, secret files, or user-specific home paths. If an important path is sensitive, log an approved alias/relative root and the exact target in a system with appropriate access controls.

### 22.2. What if the script parses but CI does not exist?

If CI lacks a required OS/target, separate two things:

1. **Source/contract reviewed:** the reviewer can conclude syntax appears compliant per documentation and highlight risks.
2. **Compatibility proven:** **not yet**, without a valid behavioral job/evidence source on that target.

A blocking finding for missing coverage is reasonable when a release requires supporting that target. If only documentation for an optional tool is needed, it can be marked unverified with an assigned owner in the project workflow; do not record a fake PASS.

### 22.3. Review must not turn into destructive system testing

Do not test permission errors by running `chmod 777` on shared files, do not use `sudo` arbitrarily, do not source user-submitted shell files, and do not inject real payloads with side effects. Use fresh test roots, harmless data markers, and authorized unprivileged accounts/containers/VMs.

### 22.4. Record reproducible metrics

When reporting `bash --version` or `pwsh` version, record it **alongside the resolved executable path, OS/arch, and CI image revision**. Versions observed on a reviewer's laptop cannot substitute for CI/prod. Tie the outcome to the exact job run, without extrapolating to all other images.


## 23. Thirty common review scenarios

### 23.1. "It has .sh so it is obviously POSIX"

File extension does not dictate the parser. **Recommendation:** confirm CI invocation and actual syntax, fixing shebang/contract if needed.

### 23.2. "Shebang is Bash, but the job invokes sh file"

The caller selected `sh`. **Recommendation:** change the job to invoke an appropriate Bash version or write POSIX sh.

### 23.3. "/bin/sh on the developer's machine is Bash"

Other OSes may use dash/ash. **Recommendation:** test independent implementations rather than treating a dev machine symlink/alias as the contract.

### 23.4. "Bash -n PASS, reviewer marks it portable"

Parse-only does not prove runtime semantics. **Recommendation:** behavioral tests for exact targets, output, status, and utilities.

### 23.5. "sh -n PASS but [[...]] errors at runtime"

Some shells parse it as a simple command. **Recommendation:** use `[ ... ]` if POSIX; or Bash launcher/contract.

### 23.6. "Script uses declare -A on macOS"

System Bash may be old; `declare -A` needs Bash 4+. **Recommendation:** pin Bash 4+ on macOS and test the lowest version.

### 23.7. "Added wait -n without updating minimum Bash"

Features/options have version milestones. **Recommendation:** document minimum version and add a boundary-version job.

### 23.8. "Added source to read config from a pull request"

`source` executes shell code, not a data parser. **Recommendation:** use a schema-driven parser instead of sourcing external data.

### 23.9. "Added eval to preserve spaces in command"

`eval` reparses source. **Recommendation:** `set --` and `"$@"` or Bash arrays, passing separate argv elements.

### 23.10. "Command not found when running in cron"

Cron does not necessarily have a terminal's PATH/profile. **Recommendation:** pin executable/version, configure PATH/CWD, test the launcher.

### 23.11. "Running a different Python version inside venv"

`python` via PATH can point to another interpreter. **Recommendation:** manage the virtual environment and executable resolution inside the job.

### 23.12. "Linux script fails on macOS due to sed -i"

External utility mismatch. **Recommendation:** use a compatible invocation or pin GNU sed and test on macOS.

### 23.13. "date -d fails on macOS"

GNU-specific date interface. **Recommendation:** use a runtime date API or declare GNU date; do not pointlessly swap shells.

### 23.14. "grep -P missing on BusyBox"

Different external grep implementation. **Recommendation:** use ERE if sufficient, or bundle an approved dependency.

### 23.15. "Filename starting with - treated as an option"

This is option injection. **Recommendation:** use `--` if supported by the tool or a safe pathname prefix, and add edge tests.

### 23.16. "Filename with spaces gets split"

Unquoted expansion or dynamically concatenated command string. **Recommendation:** POSIX shell quoting, Bash arrays, or caller argv lists.

### 23.17. "PWD variable looks right yet file is still not found"

`$PWD` may be logical/stale, the process may have changed CWD, or mounts differ. **Recommendation:** measure OS CWD and path in the target process.

### 23.18. "Script runs in IDE but not in CI"

Launcher CWD/PATH/env/identity differ. **Recommendation:** instrument the runtime, varying one factor in a controlled manner.

### 23.19. "Needs chmod 777 for the job to PASS"

Overly broad permissions. **Recommendation:** inspect effective identity, ACLs, directory traversal/mount policy, and grant least privilege.

### 23.20. "Container root so permissions must match host"

Rootless/user namespaces/capabilities differ from the host. **Recommendation:** test with the actual container identity and mount policy.

### 23.21. "Windows PowerShell 5.1 and pwsh 7 treated as identical"

Editions/runtimes/encodings/native args differ. **Recommendation:** split jobs or narrow the support contract.

### 23.22. "PowerShell calls Invoke-Expression with event text"

Input becomes code. **Recommendation:** typed args and executable allowlists; do not reparse data.

### 23.23. "PowerShell Get-Location is always the native CWD"

A provider location may not be a filesystem path. **Recommendation:** inspect `Environment.CurrentDirectory` and child working directory.

### 23.24. "PowerShell prints done even when tool fails"

Native exit unchecked. **Recommendation:** capture `$LASTEXITCODE` immediately and propagate failure to CI.

### 23.25. "Vietnamese sorts differently between two runners"

`LC_COLLATE`/locale data differs; `C` is not automatically right for Unicode. **Recommendation:** define collation and test installed locales.

### 23.26. "CRLF/BOM causes bad interpreter"

File bytes/shebang issue rather than execute permission alone. **Recommendation:** check line endings, encoding, and direct invocation.

### 23.27. "Test only asserts output without asserting exit"

A script can print data and still fail. **Recommendation:** check status, stdout/stderr, and side effects per contract.

### 23.28. "Bash set -e enabled so all errors are caught"

`set -e` has exceptions. **Recommendation:** explicit guards for critical steps and negative tests.

### 23.29. "CI matrix skips required target yet build is green"

Support for that target is unproven. **Recommendation:** release gate requires mandatory coverage or an updated contract.

### 23.30. "Want to debug so print entire env, ps, and token"

Can expose secrets/PII. **Recommendation:** log sanitized allowlist metadata; never publish raw snapshots.

## 24. Reviewer self-check questions

1. Why must the contract be established before reading every line of shell source?
2. How do shebang, extension, and direct invocation command play different roles?
3. If a file says `#!/usr/bin/env bash` but CI invokes `sh file.sh`, which interpreter parses the source?
4. Is `/bin/sh` always Bash?
5. Is `$SHELL` authoritative proof of the executing interpreter?
6. What does `bash -n` PASS prove, and what does it leave unproven?
7. Why can `sh -n` miss a `[[ ... ]]` issue?
8. How does POSIX `. file` differ from Bash `source file` in portability?
9. Why should untrusted config files not be sourced with `source`?
10. Are Bash arrays part of POSIX sh?
11. What minimum Bash major version does `declare -A` require?
12. Why can a Bash version guard fail to run before a syntax error?
13. Besides version number, what can shell options or startup modes affect?
14. When a script explicitly declares Bash 5-only, must a reviewer force a rewrite to POSIX?
15. Are `sed -i`/`date -d` shell grammar issues or utility interface issues?
16. Why can `grep -P` fail in a BusyBox image?
17. Why verify the executable path and version instead of just the command name?
18. Does the same path string on host and container guarantee the same filesystem object?
19. Does a WSL PASS prove native Windows PowerShell PASS?
20. Do Windows PowerShell 5.1 and PowerShell 7 have identical runtime/encoding behavior?
21. Are `$LASTEXITCODE` and `$?` the same kind of status?
22. Is `Get-Location` always the filesystem CWD of a native process?
23. Why is `Invoke-Expression $text` from input a security blocker?
24. What does quoting `"$value"` in POSIX shell protect, and what features can it not create?
25. Why can a filename starting with `-` still be interpreted as an option even when quoted?
26. Does PATH in the reviewer's terminal prove the executable in cron/CI?
27. Why should tests run under a less-privileged user rather than admin/root?
28. Must inputs with spaces/Unicode/newlines be tested if supported by the contract?
29. Why is `LC_ALL=C` not automatically correct for every Vietnamese text problem?
30. When reviewing output, why separate stdout, stderr, and exit status?
31. Why avoid command substitution for comparing exact output bytes?
32. Why do parse checks not replace tests through the production launcher?
33. Can a required target marked SKIP be treated as PASS?
34. When is a native Windows/macOS runner needed instead of a Linux Docker container?
35. In a PR, is a finding "Bash is not portable" because it uses arrays accurate enough?
36. When should you assign blocker, major, minor, or question?
37. Why shouldn't multiple factors (CWD/PATH/user/OS) be changed simultaneously in a controlled comparison?
38. What minimum components must a useful review comment contain?
39. Why shouldn't raw environment or process command lines be dumped for debugging?
40. What information does the final review report need to substantiate support scope?

## 25. Suggested answers and rationale

1. The contract defines the PASS criteria and required targets; without knowing scope, real incompatibilities cannot be distinguished from out-of-scope environments.
2. Extension is a naming convention, shebang requests an interpreter on direct execution where supported by the OS, and the caller can override by invoking a different interpreter.
3. `sh` explicitly invoked by the caller, not Bash from the shebang.
4. No. It may point to dash, ash, Bash, or another implementation.
5. No; it typically indicates the default/login shell preference, not the forced interpreter of a job.
6. The currently invoked Bash parsed the source; it does not prove command existence, arguments, output, permissions, or POSIX portability.
7. Some shells parse `[[...]]` as a simple command and fail at runtime when looking up a command named `[[`.
8. POSIX specifies the dot special builtin `.`; `source` is an extension in shells like Bash.
9. Because sourcing executes the file as shell code in-process, potentially causing side effects or changing PATH/CWD/options.
10. No; indexed and associative arrays are features of Bash and certain other shells.
11. Bash 4 and newer for associative arrays.
12. Newer grammar constructs cause older parsers to error before runtime guards can execute; use a launcher guard or split the source.
13. Glob/regex/errexit/pipefail semantics and profile loading can differ; test the exact mode.
14. No, if Bash 5 is genuinely the contract and runners/versions substantiate it; just require clear documentation and matching tests.
15. External utility interfaces; the shell parser only splits command and arguments.
16. The grep implementation or provided flags differ; PCRE cannot be assumed present in every image.
17. PATH/shims/functions can resolve a different tool/version even when the command name matches.
18. No; mount namespaces, volumes, and container filesystems can map differently.
19. No; WSL is a Linux userland, whereas native Windows PowerShell uses different APIs and parsers.
20. No; edition/version defaults for encoding, runtime, and native args handling can differ.
21. No; `$LASTEXITCODE` is typically a numeric native process code, whereas `$?` is a Boolean statement status.
22. No; `Get-Location` returns a provider location, which can be the Registry on Windows.
23. Because input is parsed as PowerShell source, opening command/code injection.
24. Preserves expanded data as a single argument and avoids splitting/globbing in that parse pass; it cannot create Bash arrays or missing utility flags.
25. The target executable may parse a `-`-prefixed token as an option; use `--` if supported or a safe pathname.
26. No; the launcher has its own PATH/env, shell functions, and executable selection.
27. Root/admin can mask permission errors in production and make test side effects more dangerous.
28. Yes, when they lie within the committed input domain; if unsupported, document clearly rather than allowing silent corruption.
29. The C locale is typically byte-oriented and may not satisfy business Unicode collation or normalization rules.
30. They are three distinct channels/types of information; checking only one can mask failures or produce a false PASS.
31. Command substitution strips trailing newlines; use file fixtures or byte arrays for exact comparisons.
32. Unit/parse tests can bypass shebang, PATH, CWD, permissions, native argv, and caller error propagation.
33. No; an unmeasured required target lacks evidence and must be run or have scope adjusted deliberately.
34. When verifying Windows ACLs/process/native CLI, macOS BSD utilities, filesystem, or kernel-specific behavior.
35. Insufficient; state whether the contract requires POSIX or Bash. Arrays are an issue only if a target lacks a compatible Bash.
36. Blocker for required-target failure/security, major for significant missing dependency/coverage, minor for improvements that do not break the contract, question when context is needed.
37. You cannot tell which factor caused the difference; A/B testing one axis at a time isolates the root cause.
38. Finding with location/source, target impact, evidence, concrete action, and how to verify before approval.
39. Logs can expose credentials, tokens, and internal metadata; use allowlists and redact based on authorization.
40. Supported/unsupported OS/shell/versions, launcher, external tools, fixtures, static/runtime results, PASS/FAIL/SKIP/INFRA ERROR statuses, limitations, and provenance.

### 25.1. How to evaluate review quality

Memorizing command names is not enough. A good answer identifies **what is being checked**, **which environment executes it**, **measurable outcomes**, and **limits of the conclusion**. For instance, "ran on Bash 5" is insufficient if production targets require Bash 4 or macOS BSD tools.

### 25.2. Comment-writing exercise

A diff adds `grep -P` to a script advertised as POSIX sh on Linux and macOS. Write a comment containing:
- Finding: external grep PCRE option is not guaranteed across all targets.
- Impact: macOS/BSD grep or BusyBox may not support it.
- Action: if the regex is simple enough, use supported ERE; if PCRE is mandatory, pin grep and update the contract.
- Evidence: shell parse test + runtime regex test on both targets plus expected stdout/status.

You do not need to run an impactful payload to prove a dependency mismatch.

## 26. Checklist for reviewing shell, version, and target platform

Reviewers can follow this checklist in an evidence-based workflow. Any "not applicable" item must state a reason; do not treat an unrun row as PASS.

| Question before approving | Evidence/criteria |
|---|---|
| **Scope documented?** | Supported/unsupported OS, minimum shell version, utility dependencies. |
| **What actually invokes the script?** | CI/service/task runner command, not just filename. |
| **Shebang accurate?** | Interpreter path exists, matches entry point, standard line endings. |
| **sh not confused with Bash?** | If POSIX, no Bashisms; if Bash, launcher invokes the right Bash. |
| **Minimum version verified?** | Features and docs match the lowest version in the matrix. |
| **Required options enabled?** | `pipefail`, `extglob`, glob behavior/strict modes configured explicitly. |
| **Command lookup path clear?** | PATH/executable/version independent of personal profile. |
| **External tools contracted?** | GNU/BSD/BusyBox differences checked or pinned. |
| **Multiple runtimes involved?** | Python/Node/Java/PowerShell versions and launcher chain checked. |
| **PowerShell edition/OS clear?** | 5.1 vs 7+, Windows-only modules/Registry/native process behavior. |
| **CWD defined?** | Relative inputs/outputs resolved against a declared base. |
| **Script dir confused with CWD?** | Tested from at least one different CWD if allowed by contract. |
| **Arguments with spaces preserved?** | Quoting/`"$@"`/Bash array or proper argv API. |
| **Inputs starting with - handled?** | Strategy matches executable contract; do not assume every tool supports `--`. |
| **Is data parsed as code?** | Avoid `eval`, dynamic `sh -c`, `Invoke-Expression` on external input. |
| **Least privilege accurate?** | Tested under effective user/token matching real environment. |
| **Unnecessary elevation present?** | No `sudo`/`chmod 777` added to mask errors. |
| **Container/mount/PID namespace clear?** | Real workload filesystem view and user mapping tested. |
| **Windows/Unix file behaviors checked?** | Paths, case, symlinks, CRLF, BOM, execution policy within scope. |
| **Locale and encoding defined?** | `LC_ALL`, `LANG`, `TZ`, and text protocol verified. |
| **Static parse checks run?** | Appropriate target shell: `sh -n`, `bash -n`, PowerShell parser/lint. |
| **Linter configured properly?** | ShellCheck target shell, PSScriptAnalyzer if in approved toolchain. |
| **Contract tests present?** | stdout/stderr/exit code/file outputs/side effects explicitly asserted. |
| **Negative cases present?** | Missing args, bad input, missing file/tool, nonzero child status. |
| **Contract boundary inputs present?** | Spaces, Unicode, empty, newline, leading dash, metacharacters as text. |
| **Exact output bytes checked if needed?** | Use file/byte APIs; do not lose trailing LF via command substitution. |
| **Safe timeouts/cleanup present?** | Clean only test-owned files/child processes, no broad delete paths. |
| **Required matrix actually executed?** | Do not treat SKIP/INFRA ERROR as PASS. |
| **CI image/runtime provenance recorded?** | OS release/digest, architecture, shell path/version, external tool versions. |
| **Security/secret risks protected?** | No full env/argv dumps, no sourcing untrusted configs. |
| **Known limitations have owners?** | Unsupported targets clearly stated with release decision. |
| **No regressions after fixes?** | Specific fixtures and assertions executed on affected targets. |

### 26.1. PR decision record template

~~~text
Review scope:
  Script: <assigned path>
  Caller/launcher: <actual command, secrets redacted>
  Required shell: <POSIX sh / Bash >= N / PowerShell >= N>
  Required platforms: <OS + version + architecture>
  External dependencies: <executable + version + required options>

Findings:
  BLOCKER: <issue + target + evidence + fix>
  MAJOR: <scope missing evidence + required action>
  MINOR: <recommendation outside critical path>
  QUESTION: <condition needing confirmation>

Tests:
  Syntax/lint: <tool/version/status per target>
  Contract: <input/output/error/side effect results>
  CI matrix: <PASS/FAIL/SKIP/INFRA ERROR per target>

Decision:
  APPROVE / REQUEST CHANGES / NEED MORE EVIDENCE
  Reason: <tied directly to required contract>
  Owner and regression follow-up: <assigned per team process>
~~~

### 26.2. Defining "sufficient evidence"

Not every item in the checklist requires a sprawling pipeline. An internal script running only Bash 5 in a single container can be proven with a pinned image + Bash 5 runtime tests + shellcheck and key cases. A script promising macOS, Debian, Alpine, and native Windows requires very different runners and cases. Conclusions must scale with **committed scope and failure impact**.

### 26.3. Short review decision map

~~~text
     PR received with script changes
                  |
                  v
     Shell/OS contract clear?
          /                    \
        No                     Yes
         |                      |
         v                      v
  Request declaration    Trace invocation chain
         |                      |
         +----------+-----------+
                    |
                    v
       Grammar matches interpreter?
             /              \
            No              Yes
            |                |
            v                v
    Fix source/launcher   Check tool flags,
    or update contract    CWD/PATH/identity
            |                |
            +--------+-------+
                     |
                     v
      Tests pass all required targets?
            /                  \
          No                   Yes
           |                    |
           v                    v
    REQUEST CHANGES /       APPROVE per
    NEED MORE EVIDENCE      review policy
~~~

The key point is **do not pull an out-of-scope target into the required set on your own**, and **do not silently drop a failing required target**. Changing the support contract must be an owned decision, not a side effect of a PR.

## 27. Official references to consult during review

The following resources provide grammar, APIs, and examples per runtime. Consult the **exact version** committed by the project; do not assume current documentation describes every older shell or OS.

- [The Open Group — POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html): shell grammar, tokenization, quoting, expansions, redirections, pipelines, and exit status.
- [The Open Group — sh](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/sh.html): invocation semantics of the POSIX shell utility.
- [The Open Group — test](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/test.html): `test` and `[ ... ]`.
- [The Open Group — printf](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/printf.html): portable output formatting.
- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/): Bash-specific features, arrays, expansions, startup files, and POSIX mode.
- [ShellCheck](https://www.shellcheck.net/): static analysis for shell scripts; select the right target shell.
- [Bats-core documentation](https://bats-core.readthedocs.io/): shell test structure and output/status assertions.
- [Microsoft Learn — PowerShell about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): PowerShell parser and native argument passing.
- [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables): `$?`, `$LASTEXITCODE`, and runtime variables.
- [Microsoft Learn — Get-Location](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-location): filesystem/provider locations.
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): working directory, arguments, and process launch.
- [Microsoft Learn — about_Execution_Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies): script execution policies; not a security sandbox.
- [Pester documentation](https://pester.dev/docs/quick-start): organizing PowerShell tests and assertions.
- [GNU Coreutils manual](https://www.gnu.org/software/coreutils/manual/coreutils.html): GNU utilities and features not guaranteed in BSD/BusyBox.
- [Python subprocess](https://docs.python.org/3/library/subprocess.html): `shell=False`, argv, `cwd`, exit code, timeout, and streams.
- [Node.js child_process](https://nodejs.org/api/child_process.html): `spawn`, `exec`, `shell`, and process management.
- [Java ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): executable, arguments, environment, working directory, and I/O.
- [Dockerfile reference — WORKDIR](https://docs.docker.com/reference/dockerfile/#workdir): image working directory contract.
- [OWASP OS Command Injection Defense](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): separating executables, data, and least privilege.

**Reference caveat:** Documentation provides rules per standard or version; it does not replace testing the actual shell binary, utilities, CI image, and OS in a real environment. A valid URL does not mean a command in a PR is proven compatible.

## 28. Summary: "portability review" means verifying the execution contract

Reviewing shell, version, and target platform must start from **the environment that actually runs the script**. Reviewers must distinguish:

- **Source and invocation:** shebang or extension does not always determine the interpreter, especially when the caller invokes `sh file`, `bash file`, or `pwsh -File`.
- **Shell grammar and version:** Bash arrays, `declare -A`, `[[ ]]`, POSIX `[ ]`, and PowerShell objects/modules have different contracts.
- **External tools:** `sed`, `grep`, `date`, and native CLIs have their own implementations and options.
- **OS and runtime context:** native Windows, WSL, Git Bash, Linux, macOS, and containers/runners differ in paths, locale, CWD, permissions, and process semantics.
- **Tests and evidence:** a syntax pass is not a behavior pass; verify exit codes, stdout/stderr, expected files, error branches, and minimum supported versions.
- **Review disposition:** blocker if a required target fails or poses a security risk; request evidence if untested; allow explicit dependencies if within the decided support scope.

~~~text
             Script in pull request
                        |
                        v
         Identify shell + version + OS contract
                        |
                        v
           Identify caller and interpreter
                        |
                        v
             Audit shell/version syntax
                        |
                        v
          Audit toolchain and runtime context
                        |
                        v
         Require tests on exact required targets
                        |
              +---------+---------+
              |                   |
           Not met               Met
              |                   |
              v                   v
        Fix / evidence /        Approve per
        contract decision       review policy
~~~

**Final takeaway:** **A script is not "portable" just because it ends in .sh or ran on a laptop.** A valuable review specifies **which shell, which version, which OS, and which dependencies**, proves behavior on committed targets, and provides actionable comments — without confusing runtime errors with parser errors or demanding support for platforms outside the contract.
