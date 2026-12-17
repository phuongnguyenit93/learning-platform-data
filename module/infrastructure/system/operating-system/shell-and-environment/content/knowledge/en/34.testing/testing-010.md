# Testing Across Multiple Shell Versions and Operating Systems

> **Chapter:** Testing  
> **Module:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell for safe, testable automation.

## 1. Objectives and Scope

After this lesson, you will be able to:

1. Establish a **compatibility contract** instead of making vague claims like "the script runs on every OS".
2. Distinguish shell grammar, shell implementation/version, external utilities, OS, architecture, filesystem, locale, launcher, and process permissions.
3. Design a **bounded test matrix** across POSIX `sh`, Bash, other Unix-like shells, and PowerShell.
4. Test syntax, behavior, exit status, stdout/stderr, paths, environment variables, edge inputs, and data effects.
5. Spot scripts that only "work by accident" because `/bin/sh` happens to be Bash or the default runner picks a shell different from expected.
6. Write a minimal shell test harness that asserts behavior without relying on a single host's output.
7. Set up multi-OS/version testing in CI using **authorized** runners, containers, or virtual machines.
8. Identify differences across Bash 3/4/5, dash, BusyBox ash, and PowerShell 5.1/7 without assuming features blindly.
9. Manage test fixtures, cleanup, process timeouts, redacted logs, and separate product bugs from test infrastructure errors.
10. Summarize portability evidence, publish known limitations, and design regression tests for every fixed bug.

**Safety scope:** Test exercises operate on dummy data, temp directories owned by the test, and child processes created by the test. Never run `rm -rf` on arbitrary paths, change system permissions, install software on production hosts, or emit logs containing credentials. CI/container configuration snippets may require adjustment for the runner or image versions approved by your project.

## 2. "Runs on Multiple Systems" Has Multiple Levels

### 2.1. Five Distinct Quality Levels

| Level | Evidence | What Remains Unproven |
|---|---|---|
| **1 — Parse** | `sh -n script.sh` or `bash -n` succeeds | Logic or whether external tools exist. |
| **2 — Launch** | Interpreter/executable found, process starts | Correct output or proper error handling. |
| **3 — Behavior** | Test cases verify status, stdout/stderr, file output | Every platform or every edge case. |
| **4 — Compatibility matrix** | Same behavioral contract passes on every declared target | OSes/versions outside the matrix. |
| **5 — Operational readiness** | Has timeouts, cleanup, permissions, logging, reproducible rollout | Does not guarantee "never fails". |

A script passing `bash -n` only shows **zero parse errors under the invoked Bash binary**. Even running correctly on Bash 5 on Linux proves nothing about Bash 3, dash, Alpine ash, or Windows PowerShell.

### 2.2. Four Difference Layers to Identify Independently

~~~text
                      Script / Automation
                              |
               +--------------+--------------+
               |              |              |
             Parser       External tools   Runtime context
        sh / bash / pwsh   grep / sed / awk  PATH / cwd / env / locale
               |              |              |
               +--------------+--------------+
                              |
                    OS, filesystem, process model
                      Linux / macOS / Windows
                              |
                       Behavioral assertions
~~~

Two tests with the exact same shell version on different OSes can still fail due to `sed -i`, `date -d`, executable permissions, or path separators. Even identical OS runners can differ because of CWD or PATH.

### 2.3. Distinguish Compatibility from Correctness

*Compatibility* means an environment can execute the **specified behavior**. *Correctness* means outputs, exit statuses, and side effects satisfy business requirements. A script running across many OSes while formatting data wrong is still broken; a script accurate on Linux that fails for missing Bash on the target image still violates its portability contract.

### 2.4. Never Use the Absence of Visible Failure as a PASS Condition

~~~sh
# Overly weak test pattern:
sh report.sh
printf 'done\n'
~~~

The trailing `printf` can return `0` even if `report.sh` failed; if CI checks only the final exit code, the test reports a false PASS. Good tests assert **the status of the command under test**, expected outputs, and absence of unintended side effects.

## 3. Define the Contract Before Choosing a Matrix

### 3.1. Sample Contract for a POSIX sh Script

~~~text
Name: scripts/normalize-report.sh
Supported OS: Debian Linux, Alpine Linux, macOS versions in CI
Interpreter: POSIX-style /bin/sh, no Bash-only constructs
External commands: POSIX printf, test, grep -E, sort, wc
Input: UTF-8 text files, names may contain spaces
Output: UTF-8 records; no stdout diagnostics mixed with data
Exit: 0 success; 2 invalid arguments; nonzero on I/O errors
Relative paths: resolved against the supplied working directory
Locale used for deterministic sorting: LC_ALL=C when acceptable
Security: run as unprivileged account; no network or privileged writes
Evidence: syntax + behavior tests on named images/runners
~~~

"POSIX shell" defines a **syntax and behavior tier**; it does not mean native Windows ships `/bin/sh`. Any locale setting must match business needs: `LC_ALL=C` ensures byte/ASCII-deterministic sorting, but cannot substitute for Vietnamese Unicode collation.

### 3.2. Sample Contract for a Bash Script

~~~text
Name: scripts/build-bundle.bash
Interpreter: Bash >= 4.0
Required extensions: indexed arrays, associative arrays, [[ ]]
OS target: supported Linux/macOS runners with compatible Bash installed
Tools: explicitly documented executable versions and flags
CI launcher: bash (not sh)
Unsupported: Bash 3, dash/ash alone, Windows CMD/PowerShell native
Tests: Bash minimum-version job + current supported-version jobs
~~~

Do not change `#!/usr/bin/env bash` to `#!/bin/sh` if the body still relies on arrays, `[[ ... ]]`, `declare -A`, or `pipefail`. **Choose the shell matching the required features**, then test on real targets.

### 3.3. Sample Contract for PowerShell

~~~text
Name: scripts/package.ps1
Interpreter: PowerShell 7+ (pwsh)
OS targets: Windows, Linux, macOS versions supported by project
Native tools: git and a declared packaging CLI with pinned contract
Input: typed parameters / validated strings; no Invoke-Expression
Output: structured objects for cmdlets; explicit files/encoding for native CLI
Exit: script explicitly returns intended process exit code
Unsupported: Windows PowerShell 5.1 unless tested separately
Tests: Pester + direct invocation on each supported OS
~~~

Windows PowerShell **5.1** and PowerShell **7+** are not drop-in equivalents. Verify path handling, encoding, native argv passing, error handling, and installed modules per target version.

### 3.4. "Unsupported" Is Also Part of the Contract

A clear contract can state "Bash 5.x on Linux only" or "Windows PowerShell 5.1 on Windows", provided it aligns with the product. **Portability is not "the wider the better"**: adding targets adds test cost, maintenance overhead, and unintended dependency surface.

## 4. Inventory the Targets You Truly Need to Support

### 4.1. Classification by OS, Shell Implementation, and Version

| Platform | Target Shell | What Needs Proving |
|---|---|---|
| Debian/Ubuntu Linux | `/bin/sh` is often dash; Bash installed separately | POSIX syntax, GNU utilities, file permissions, locale. |
| Alpine Linux | BusyBox ash via `/bin/sh` is common | Bash is absent by default in many images; BusyBox flags differ. |
| Other Linux | Bash, dash, ash, or declared implementation | OS image, toolchain, shell version, and architecture. |
| macOS | `/bin/sh`, system Bash, or separately installed Bash | BSD utilities, actual Bash version, filesystem/locale. |
| Windows native | PowerShell 5.1, PowerShell 7+, CMD if needed | Object pipeline, native arg parsing, ACLs, CRLF/paths. |
| WSL | Linux distro `sh`/Bash running on Windows | Linux process/filesystem semantics, Windows interoperability. |
| Git Bash/MSYS2 | Bundled runtime shell and Unix utilities | Path conversion, native Windows apps, permissions. |

This table describes **common possibilities**, not a substitute for inspecting your specific image, container, or host. Never assume every macOS has Bash 4+, every Linux has dash, or every Windows ships `pwsh`.

### 4.2. Shell Version Is Its Own Test Axis

If a script requires Bash >= 4, do not test only `bash --version` on your laptop. Test at least the **minimum supported version** alongside current production versions. Features can exist across releases yet differ in option defaults and edge semantics.

Examples:
- Bash 3.x: lacks Bash associative arrays `declare -A`.
- Bash 4+: has associative arrays, though newer features are still absent in several 4.x builds.
- Bash 5.x: introduces newer behaviors/features, without automatically making GNU utilities portable.
- Dash/ash: generally match POSIX sh with specific extensions; must not receive Bash arrays.
- ksh/zsh/fish: distinct grammars and compatibility modes; never lump them into an undifferentiated "Unix shell" bucket.

### 4.3. Avoid Pointless Combinatorial Explosion

Testing 6 OSes × 5 shells × 4 versions × 3 locales = 360 jobs is very expensive. Prune the matrix by:
1. **Required:** combinations actually deployed or explicitly supported.
2. **Boundary:** oldest and newest releases within the support window.
3. **Representative:** independent POSIX shells and key filesystem/locale variants.
4. **Nightly/periodic:** broader low-churn combinations if budget permits.
5. **Negative target:** verify explicit rejection or failure when dependencies are absent rather than reporting false PASS.

Focus on covering **distinct failure risks**, not inflating job count.

### 4.4. Record Environment Provenance

Log OS release/image digest or version, architecture, resolved executable path, shell version, tool versions, locale, sanitized working directory, and runner mode. Never dump the full raw environment since it may contain secrets. A `PASS` result means little if nobody knows which build ran.

## 5. Identify Which Shell Actually Executes the Script

### 5.1. Shebang vs. Invocation Command

| Invocation | Who Selects the Interpreter? |
|---|---|
| `./script.sh` | OS/shebang support, execute bit, and launcher. |
| `sh script.sh` | Caller's `sh` command, typically ignoring the shebang. |
| `bash script.sh` | Caller selects Bash; proves nothing about POSIX compatibility. |
| `pwsh -File script.ps1` | PowerShell 7+ if `pwsh` is present and resolves properly. |
| CI inline `run` | Shell configured by the CI runner/step, often independent of shebangs. |
| `sh -c 'literal'` | A fresh shell parses that literal string, not the script file's contents. |

A file starting with `#!/usr/bin/env bash` is unsafe to invoke via `sh script.sh` if it uses Bashisms. Conversely, Bash cleanly parsing a `#!/bin/sh` script proves nothing about POSIX correctness.

### 5.2. Current Shell vs. Login Shell Preference

`$SHELL` typically records the user's configured login shell, **not necessarily the interpreter executing the script**. `$0` can also reflect an invocation name or script path; `$BASH_VERSION` is Bash-specific and only meaningful when Bash interprets the code.

**Better evidence:** record the launch command, the resolved interpreter path in the runner, run syntax checks under the target shell, and run behavioral assertions.

### 5.3. Check Command Existence Without Mutating the System

~~~sh
command -v sh
command -v bash || :
command -v dash || :
command -v pwsh || :
~~~

`command -v` performs shell command lookup, though some names may resolve to functions or aliases; when an exact executable matters, verify platform path resolution. Never auto-install tools onto CI or production hosts just to "fill matrix rows" outside your approved test plan.

### 5.4. Do Not Rely on Non-Portable Process Introspection Alone

`ps -p $$ -o comm=` can help on some Unix hosts, yet it is not a universally reliable way to detect the shell across wrappers, subshells, and custom invocation names. Rely on the **launcher contract plus runtime observation** and functional tests instead of fragile heuristics.

## 6. Syntax Tests Across Multiple Shells and Their Limits

### 6.1. Common Parse-Check Commands

~~~sh
sh -n ./script.sh

# Only when the executable exists:
bash -n ./script.sh
dash -n ./script.sh
~~~

`-n` asks the shell to read and parse without executing ordinary commands, yet it does not verify runtime semantics or errors arising only during expansion or evaluation. In interactive mode, some shells handle `-n` differently as well. Use noninteractive file checks in CI.

### 6.2. Syntax Tests Must Match the Target

If a Bash script uses:
~~~bash
declare -A mapping=([ok]=pass)
[[ -n "${mapping[ok]}" ]]
~~~
then `bash -n` succeeding is expected; `sh -n` may fail on some shells or pass by accident if `sh` points to Bash. That still does not alter the **Bash 4+** contract.

### 6.3. Parsing Is Not Executing Logic

~~~sh
#!/bin/sh
missing_command --mode test
~~~

A shell can parse this cleanly even when `missing_command` is not installed. To test behavior, run against a **safe fixture**, inspecting exit status and stderr. Never mark a shell test PASSED merely because the parser stayed silent.

### 6.4. Linting Helps, Yet Does Not Replace the Runtime Matrix

ShellCheck catches many quoting errors, unset variables, and Bashisms when configured with the right target dialect (`sh`/`bash`). Still, a linter cannot verify whether the target OS's `grep`, `date`, or `sed` supports specific flags, nor can it prove filesystem permissions.

### 6.5. Check Versions Before Testing Version-Specific Behavior

In Bash:
~~~bash
if (( BASH_VERSINFO[0] < 4 )); then
    printf 'Bash 4+ required\n' >&2
    exit 2
fi
~~~

This snippet is **not POSIX shell script**. When running a job labeled as a Bash 3 negative-target check, expect an explicit rejection rather than marking the job broken over an accidental parse mismatch.

## 7. Language Differences: Checking Bashisms and POSIX Contracts

### 7.1. Constructs to Test or Exclude from POSIX Scripts

| Construct | POSIX sh | Bash and Conditions |
|---|---|---|
| `[ "$x" = y ]` | Yes, via `test` | Yes. |
| `[[ $x == y ]]` | Not required | Bash/ksh-style extension, not POSIX. |
| `$((a+1))` | Yes, arithmetic expansion | Yes. |
| `((a++))` as a command | Not required | Bash arithmetic command. |
| `a=(red blue)` | No arrays | Bash indexed arrays. |
| `declare -A a` | No | Bash 4+ associative array. |
| `source ./file` | No | Provided by Bash; POSIX uses `. ./file`. |
| `<<< "$text"` | No | Bash here-string. |
| `<(cmd)` | No | Bash process substitution. |
| `set -o pipefail` | Not in older baseline POSIX sh | Supported in Bash and some shells; document version/standard edition. |
| `local name` | Not guaranteed | Variants exist in Bash/ash/dash; avoid as a universal POSIX contract. |
| `printf '%s\n' "$x"` | Yes | Yes; preferable over `echo -e` for predictable output. |

**Standards note:** POSIX editions and active shell implementations evolve over time. Document the exact POSIX edition and shell versions your project supports rather than assuming "every `sh` ever written" shares identical options.

### 7.2. Unit Test Against Word Splitting

~~~sh
#!/bin/sh
value='Bao cao; *.txt'
actual=$(printf '<%s>' "$value")
expected='<Bao cao; *.txt>'
[ "$actual" = "$expected" ] || exit 1
~~~

Passing `value` quoted preserves one single argument. Leaving `$value` unquoted changes behavior depending on `IFS` and matching files in CWD—precisely the bug to catch. Fixtures should include filenames with spaces and shell metacharacters so flaws surface immediately.

### 7.3. Shell Command Substitution Strips Trailing Newlines

~~~sh
value=$(printf 'line\n\n')
[ "$value" = line ] || exit 1
~~~

This behavior is specified by POSIX: trailing newlines in command substitution output are stripped. If a test must preserve exact bytes, never shuttle binary or exact multiline data through shell variables; use files, stdin, or byte-level tools.

### 7.4. `read -r` and `IFS` Change Data Parsing

~~~sh
#!/bin/sh
printf ' first\\path \n' |
while IFS= read -r line; do
    printf 'line=[%s]\n' "$line"
done
~~~

`IFS=` prevents leading/trailing whitespace trimming, and `-r` preserves literal backslashes. Assert results using a clear text protocol without relying on `$line` surviving in the parent shell after a pipeline (subshell rules vary by shell).

### 7.5. Never Treat Sourced Files as Read-Only Data

`. ./file` can mutate CWD, PATH, shell options, and run arbitrary commands inside the current shell. When testing config parsers, supply **data fixtures** parsed per format; never `source` files originating from PRs or user input as a "shortcut".

## 8. External Utilities: Test GNU, BSD, and BusyBox Separately

### 8.1. Shell Parser and Utility Version Are Independent Axes

Example:
~~~sh
#!/bin/sh
date -d 'yesterday'
~~~

The script is valid shell syntax, yet `date -d` is a GNU-style extension absent from many BSD/macOS `date` implementations. `#!/bin/sh` does not turn external utilities into POSIX-portable tools.

### 8.2. Common Differences Causing Failures

| Utility | Flag/Behavior to Check | Matrix Implications |
|---|---|---|
| `sed` | GNU vs. BSD `-i` suffix handling | Never test in-place on original files; use private fixtures. |
| `grep` | Availability of `-P`, ERE, and locale | Specify the supported regex flavor and encoding. |
| `find` | `-maxdepth`, `-printf` | Do not assume all flags are POSIX. |
| `date` | `-d`, timezone parsing | Use cross-platform runtime time APIs where needed. |
| `stat` | GNU `-c`, BSD `-f` | Branch per OS or wrap behind an abstraction. |
| `readlink` | `-f` inconsistency | Do not rely solely on one canonicalization flag. |
| `sort` | Locale-dependent collation, `-V` extension | Test inputs with uppercase, accents, and digits. |
| `xargs` | `-0`, `-r` across implementations | Test empty input and filenames with spaces. |
| `awk` | POSIX awk vs. gawk-specific functions | Document dependencies/feature sets, not just command basename. |
| `mktemp` | Availability and flag differences | Use platform APIs or verified test helpers. |

This does not imply every BSD or BusyBox build lacks every flag; **availability must be measured per version**. If your product requires GNU utilities, declare that explicitly and pin the toolchain/image instead of claiming false cross-platform parity.

### 8.3. Test Output Is a Contract, Not a Terminal Screenshot

For instance, `sort` output changes with locale; if bytewise order is required, tests set `C` locale intentionally. If Vietnamese collation is required, specify the exact collation rules and library/locale rather than assuming `LC_ALL=C` is right.

### 8.4. Never Test Destructive Flags on Real Data

Testing `sed -i` must create a temporary file:
~~~sh
# Pseudocode on a test-owned fixture:
# create temp/owned.txt
# invoke selected sed implementation on temp/owned.txt
# assert resulting bytes and cleanup only temp dir
~~~
Never run `sed -i` against shared configs or someone else's home files.

## 9. Paths, CWD, Permissions, and Filesystem Semantics

### 9.1. Runner CWD Does Not Equal the Script Directory

~~~text
Script:  /work/project/scripts/run.sh
CWD:     /work/project/build
Input:   ./fixtures/input.txt
Resolve: /work/project/build/fixtures/input.txt
~~~

When invoked by CI, cron, an IDE, or a container, CWD often differs from an interactive terminal. Run tests from **at least two distinct CWDs** if the contract permits varying locations, or pin CWD explicitly via runner configuration.

### 9.2. Linux and Windows Paths Differ—Along with Much Else

Native Windows uses drive letters, UNC paths, ACLs, and file associations; Unix-like systems use forward slashes and permission bits. WSL and Git Bash follow distinct interop rules. Never assume:
- Filename case-sensitivity matches across filesystems.
- Unix `chmod +x` corresponds to PowerShell execution policy.
- Symlink or mount behavior matches between host and container.
- A Windows service sees the same mapped drives as an interactive desktop user.
- `/tmp` exists in every native Windows environment.

### 9.3. Fixtures Must Test "Hard" Characters

A path test suite can include:
~~~text
plain.txt
ten file co khoang trang.txt
-dau-gach-ngang.txt
unicode-tiếng-Việt.txt
duong-dan/thu-muc-con/input.csv
~~~

Not every filesystem supports all characters or Unicode normalizations; build target-appropriate fixtures and **SKIP with justification** cases unrepresentable on a target instead of falsely marking PASS. Unix filenames can even contain newlines; if an app claims to support all filenames, test byte-safe traversal rather than line splitting.

### 9.4. Run Tests Under the Expected Identity

CI jobs running as `root`/Administrator mask permission errors that production service accounts hit. Run tests as an **unprivileged account** resembling production where practical; never escalate host privileges to fake production. To test denied paths, build isolated permission fixtures inside a container/test VM or mock filesystem policies without altering ACLs outside the lab.

### 9.5. Path Tests Must Verify the Exact File Read

A test checking only exit 0 can PASS even when reading a wrong file with the same name in another CWD. Embed **unique content markers** in fixtures, assert the exact marker in output, and confirm zero files appear outside the test root.

## 10. Locale, Encoding, Newlines, and Environment Variables

### 10.1. Meaningful Locale Matrix Variables

| Variable | Example Effect |
|---|---|
| `LC_ALL` | Overrides all locale categories; useful for deterministic tests. |
| `LANG` | Fallback locale when specific categories are unset. |
| `LC_COLLATE` | `sort` ordering and pattern range matching. |
| `LC_CTYPE` | Character classification and text processing in utilities. |
| `TZ` | Timezone formatting and parsing in date tools. |

Test only locales **actually installed**; `C.UTF-8` is not present in every image. Across multiple locales, clarify in the spec whether differing outputs are expected behavior or bugs.

### 10.2. CRLF, BOM, and Shebangs

Unix shell scripts saved with CRLF can append a carriage return to the shebang interpreter path; a UTF-8 BOM before `#!` can prevent the loader from recognizing the shebang. `sh script.sh` and `./script.sh` may behave differently because of this. In CI, verify line endings and encodings on fixtures without silently auto-rewriting the whole repository.

### 10.3. Vietnamese Text Violates ASCII-Only Assumptions

UTF-8 is an encoding, not a fixed length unit. `wc -c` counts bytes, `wc -m` (where supported) counts characters per locale, and neither necessarily equals displayed grapheme clusters. Tests must specify whether they expect **byte length, code point count, or visual character count**.

### 10.4. Design Test Environments via Allowlists

Tests can be skewed by `PATH`, `HOME`, `TMPDIR`, `BASH_ENV`, `CDPATH`, `IFS`, or PowerShell profiles. Construct a minimal environment and document **exact required variables**; never dump raw `env` in public CI logs where secrets may leak.

### 10.5. Don't Test Only "Clean" Inputs

Edge-case inputs include empty strings, missing arguments, spaces, tabs, missing final newlines, quotes `'`/`"`, `*`, `?`, `;`, `$()` as **literal text**, filenames starting with `-`, and malformed encodings where specified. Use literal quoting or argv arrays so fixture data is never interpreted by a shell.

## 11. Exit Status and Failure Semantics Must Be Asserted Explicitly

### 11.1. Three Independent Result Channels

A CLI emits:
- **stdout:** structured or primary output for consumers.
- **stderr:** diagnostics/errors, not always signifying failure.
- **exit code:** numeric process status returned to the runner.

Example test contract:
~~~text
Given: invalid mode
Expected stdout: empty
Expected stderr: contains "invalid mode"
Expected status: 2
Expected files changed: none
~~~

Checking only empty `stderr` misses silent failures. Checking only exit `0` misses bad output. Assert **every channel promised by the product**.

### 11.2. Capture Status Immediately After the Target Command

~~~sh
if sh ./safe-tool.sh invalid; then
    printf 'unexpected success\n' >&2
    exit 1
else
    status=$?
    printf 'observed-error-status=%s\n' "$status"
fi
~~~

Inside `else`, `$?` holds the command's exit status (via the `if` condition) before `printf` overwrites it. With `! command`, status is negated; when the **exact original code** matters, avoid `!` before reading `$?` unless you account for its semantics.

### 11.3. Pipelines Can Hide Earlier Command Failures

~~~sh
false | true
printf 'pipeline=%s\n' "$?"
~~~

Under baseline POSIX shell without `!`, pipeline exit status normally reflects the last command; this prints `0`. Bash provides `pipefail`, and some shells offer similar extensions. Test **per contract**: POSIX scripts must check statuses without relying on `pipefail` when targeting older shells, while Bash scripts can enable `set -o pipefail` and verify it.

### 11.4. `set -e` Is Not a Comprehensive Error Handler

`set -e` carries exceptions in `if`, `&&`/`||`, pipelines, functions, and command substitutions, with subtleties differing across shells and modes. Test failure paths with explicit guards:
~~~sh
if run_step; then
    printf 'step passed\n'
else
    code=$?
    printf 'step failed: %s\n' "$code" >&2
    exit "$code"
fi
~~~
This is a logic illustration: `run_step` must be a real function or executable in your code, not an imaginary host command.

### 11.5. Codes 126 and 127 Are Clues, Not a Complete Error Contract

In POSIX shells, `127` typically indicates command not found and `126` indicates found but not executable. Still, wrappers can transform exit statuses and applications return custom codes. Never infer root cause from a bare number alone; collect stderr, executable path, and permission context.

### 11.6. Processes Terminated by Signals

On Unix, signal termination codes are surfaced through OS/shell interfaces, yet avoid treating `128+signal` as strictly portable across all shells and platforms. When testing `SIGTERM`, target only test-owned children with cleanup and timeouts; never run `kill -9` on PIDs copied from old logs. Windows termination semantics differ completely from Unix signals.

## 12. Streams, Redirection, Pipelines, and File Descriptors

### 12.1. Inspect stdout and stderr Separately

~~~sh
# Example generating two separate streams without writing files:
sh -c 'printf "OUT\n"; printf "ERR\n" >&2'
~~~

A test harness should capture both **independently**:
~~~text
stdout == "OUT\n"
stderr == "ERR\n"
status == 0
~~~
Do not merge `2>&1` when the contract separates streams, because interleaving order across pipes and terminals is unreliable.

### 12.2. Redirection Order Matters

~~~sh
# Illustrative syntax only (do not run against real logs):
# command >out.txt 2>&1
# command 2>&1 >out.txt
~~~

These two forms are **not equivalent**. Left-to-right descriptor merging must be tested with fixtures whenever scripts handle logs. Bash's `&>` shorthand is not generally portable POSIX shell syntax.

### 12.3. Newline Rules in Output

Byte-exact stdout assertions distinguish:
- `printf 'ok'` emits no trailing newline.
- `printf 'ok\n'` emits a trailing newline.
- Command substitution `$(cmd)` strips trailing newlines, risking false PASSes.

For byte-exact checks, redirect output to a **temporary file** and compare against an expected fixture, or use Python/Node byte-reading APIs.

### 12.4. Non-Empty stderr Does Not Always Mean Failure

Many tools write progress or warnings to stderr while exiting `0`. Specs must state whether warnings are allowed; never enforce a blanket rule `"non-empty stderr = FAIL"` unless the product requires it.

### 12.5. Buffering and Deadlocks in CI

If a launcher redirects both stdout and stderr to pipes, read both concurrently; a parent calling `waitFor()` without draining pipes can deadlock a child when pipe buffers fill. Set timeouts, cap output sizes, and clean up via APIs instead of letting a test hang indefinitely and blaming "shell freeze".

## 13. Jobs, Background Tasks, and Signals

### 13.1. Background Jobs Introduce Wait Dependencies

~~~sh
(
    sleep 0.1 &
    job_pid=$!
    wait "$job_pid"
    printf 'child-complete\n'
)
~~~

`$!` holds the PID of the most recent background command list in the shell; `wait` awaits that shell-owned child. This lab uses only test-owned children without touching other processes.

### 13.2. Never Report PASS Before Children Finish

A script launching a background job and exiting `0` immediately creates a race: CI ends before the output file is ready. Tests must verify `wait`/process handles, per-child statuses, and bounded timeouts. Never use `sleep 10` as "proof" of completion; wait on a deterministic condition with a deadline.

### 13.3. Traps and Cleanup Have Limits

~~~sh
cleanup() {
    printf 'cleanup triggered\n' >&2
}
trap cleanup 0
~~~

`trap ... 0` runs on normal shell exits, yet `SIGKILL` cannot be trapped; sudden CI cancellation, host crashes, or container kills skip cleanup. Scope cleanup strictly to **files and processes owned by the test**, never broad directory globs.

### 13.4. macOS/Windows Do Not Share Identical Signal Models

PowerShell `Stop-Process`, Windows Job Objects, and Unix `kill` differ in behavior. When graceful shutdown is required, define an OS-specific contract, track process handles, and verify terminal state.

### 13.5. Timeout Tests Must Distinguish App Failures from Infrastructure Timeouts

- The application itself returns nonzero when unfinished.
- The test harness actively cancels after an elapsed deadline.
- The CI runner triggers a global job timeout.
- The host disconnects or the container is killed.

These are four distinct outcomes. Reports must distinguish timeout classes rather than collapsing everything into "exit 1".

## 14. Designing the Test Suite: Unit, Integration, Portability, and Smoke

### 14.1. Test Layers

| Layer | Purpose | Execution |
|---|---|---|
| **Static checks** | Parse + lint matching target shell | Fast on every commit. |
| **Unit** | Pure functions/formatting, edge cases | Small, isolated fixtures. |
| **Contract** | Arguments, stdout, stderr, status, side effects | Invoke script via true launcher. |
| **Integration** | `PATH`, real utilities, permissions, filesystem | Target OS image/VM. |
| **Compatibility matrix** | Same contract across platforms/versions | Multi-job CI with recorded provenance. |
| **Smoke** | Minimal post-package/deploy check | Target environment under restricted permissions. |

Not every test must run on every target. **Core contract tests** belong across the mandatory matrix; static checks can run on dedicated jobs once properly scoped.

### 14.2. Pick High-Value Test Cases

Start with empty arguments, spaces in strings, missing trailing newlines, leading-dash filenames, missing commands, missing files, unreadable inputs, failing dependencies, simultaneous stdout/stderr, alternate CWDs, minimal `PATH`, timeouts, and varied line endings.

Every test needs **preconditions, action, assertions, and cleanup**. If a precondition cannot be met (such as a missing optional locale), record **SKIP with reason**, never PASS.

### 14.3. Determinism Over Raw Volume

Re-running on the same environment must yield identical outputs for identical inputs and contracts. Fix locale, timezone, test root, RNG seeds (if any), and external tool availability; avoid clock/network dependencies unless necessary.

### 14.4. Negative Tests Must Fail as Designed

A test verifying "Bash 3 lacks associative arrays" confirms the tool **rejects explicitly with a clear diagnostic** rather than expecting success. In a matrix, a properly asserted **expected rejection** is a PASS, not an unhandled crash disguised as an unconditional skip.

### 14.5. Isolation and Cleanup

Create a **dedicated test root per job** via safe temporary APIs. Never recursively delete paths built from unvalidated inputs. If debug artifacts are retained, scrub secrets, enforce retention windows, and restrict permissions.

## 15. Building a Framework-Free POSIX sh Test Harness

### 15.1. Define a Small Contract

Suppose `subject.sh` accepts `show TEXT`, prints `TEXT` plus a newline, and exits `0`; invalid arguments write `usage` to stderr and exit `2`. We want to test argument boundaries without `eval` or command string assembly.

Illustrative fixture script, not a production tool:

~~~sh
#!/bin/sh
if [ "$#" -ne 2 ] || [ "$1" != show ]; then
    printf 'usage: subject.sh show TEXT\n' >&2
    exit 2
fi
printf '%s\n' "$2"
~~~

### 15.2. Harness Verifying Output Bytes and Status

Save as `test-subject.sh` inside a **fresh test workspace** you own alongside checked `subject.sh`. Files are created strictly inside a new temp root:

~~~sh
#!/bin/sh
set -u

fail() {
    printf 'FAIL: %s\n' "$1" >&2
    exit 1
}

scratch=$(mktemp -d) || fail 'cannot create safe temp directory'
cleanup() {
    rm -f "$scratch/stdout" "$scratch/stderr" "$scratch/expected"
    rmdir "$scratch"
}
trap cleanup 0

sh ./subject.sh show 'A B; *.txt' \
    > "$scratch/stdout" 2> "$scratch/stderr"
status=$?

[ "$status" -eq 0 ] || fail "unexpected exit: $status"
printf '%s\n' 'A B; *.txt' > "$scratch/expected"
cmp "$scratch/expected" "$scratch/stdout" >/dev/null 2>&1 ||
    fail 'stdout bytes differed'
[ ! -s "$scratch/stderr" ] || fail 'unexpected stderr'

printf '%s\n' 'PASS: argv and output'
~~~

**Stated limitations:** `mktemp -d` must be supported by the test toolchain, `cmp` is an external dependency, and the temp location must be writable. The harness omits `set -e` so it can inspect nonzero statuses; cleanup deletes only fixed paths under `scratch`. If `subject.sh` drops unexpected files in `scratch`, `rmdir` fails with directory-not-empty—signaling a bug to investigate rather than wiping an unverified directory.

### 15.3. Why Avoid `$(command)` for Exact stdout Checks?

`$(...)` strips trailing newlines, making `ok` and `ok\n` look identical after capture. Redirecting to files and running `cmp` checks **exact bytes**. On native Windows PowerShell, use equivalent file/byte-array APIs rather than copying POSIX shell idioms.

### 15.4. Adding a Negative Test for Exit Status 2

~~~sh
sh ./subject.sh invalid x \
    > "$scratch/stdout" 2> "$scratch/stderr"
status=$?

[ "$status" -eq 2 ] || fail "expected exit 2, got $status"
[ ! -s "$scratch/stdout" ] || fail 'stdout should be empty'
grep -F 'usage:' "$scratch/stderr" >/dev/null 2>&1 ||
    fail 'missing usage diagnostic'
~~~

Place this extension **inside the same harness** before cleanup runs. `grep -F` uses fixed-string matching without PCRE. To assert exact stderr bytes, create an `expected-stderr` fixture and compare with `cmp`.

## 16. Using Frameworks Without Over-Depending on Them

### 16.1. ShellCheck: Static Analysis

ShellCheck flags quoting flaws, `SC2086` (word splitting), `SC2046` (unquoted substitution), and more. Rule coverage depends on tool version and dialect; never disable all warnings just to pass CI.

~~~sh
# Run only when pinned and installed in the test image:
shellcheck -s sh ./subject.sh
shellcheck -s bash ./bash-only.sh
~~~

For Bash scripts, specify `-s bash`; never claim POSIX compliance just because ShellCheck passed. Log the tool version in CI metadata.

### 16.2. Bats for Bash-Style Test Workflows

Bats (Bash Automated Testing System) provides `@test` blocks and helpers for status and output assertions. Example:
~~~bash
@test "show preserves one argument with spaces" {
  run sh ./subject.sh show "hello world"
  [ "$status" -eq 0 ]
  [ "$output" = "hello world" ]
}
~~~

Bats requires a Bash/Bats environment, though **it need not bind the script under test to Bash**. Because `$output` captures text and can collapse trailing newlines, add byte-level file assertions when needed and run from the expected fixture CWD.

### 16.3. Pester for PowerShell

Pester organizes suites, assertions, and setup/teardown in PowerShell:
~~~powershell
Describe 'Normalize-Label' {
    It 'preserves spaces in labels' {
        Normalize-Label -Label 'Hai tu' | Should -Be 'Hai tu'
    }
}
~~~

This illustrates test structure; `Normalize-Label` must be defined or imported from project code. Pester syntax and dependencies differ across major versions, so pin versions. Never invoke PowerShell-only tests inside a `/bin/sh` job and call it portability testing.

### 16.4. Frameworks Do Not Replace Process-Level Tests

Unit tests dot-sourcing functions bypass shebangs, `PATH`, native argument serialization, and startup profiles. Pair Bats/Pester unit suites with **process-level tests invoking the script exactly as the production launcher does**.

## 17. CI Matrix: Contract-Driven Design Over Hardcoded Runner Names

### 17.1. Provider-Agnostic Matrix Sketch

~~~yaml
# PSEUDOCONFIG — not copy-paste ready YAML for every CI system.
targets:
  - os: linux-debian
    shell: posix-sh
    interpreter: /bin/sh
  - os: linux-alpine
    shell: busybox-ash
    interpreter: /bin/sh
  - os: macos
    shell: bash
    minimum_bash: "4.0"
  - os: windows
    shell: powershell
    version_family: "7+"
steps:
  - checkout_source
  - install_or_select_approved_test_toolchain
  - collect_sanitized_environment_metadata
  - run_syntax_checks
  - run_contract_tests_with_owned_fixtures
  - publish_status_and_sanitized_logs
~~~

Actual CI platforms define their own schemas for `os`, `shell`, and `steps`. Include only contracted platforms; if a runner lacks Bash 4+, either provision the approved version or mark that target unverified—**never assume whatever version happens to exist is valid**.

### 17.2. CI Jobs Must Produce Reproducible Evidence

Record sanitized metadata in every job:
~~~text
CI job = os / shell / version class / architecture
Source revision = commit identifier
Test scenario = contract test name
Executable path / version = verified
Working directory = sanitized and non-secret
Locale = selected locale
Result = PASS / FAIL / SKIP + reason
~~~

Never publish raw secret environments or tokenized CLI arguments in artifacts. When a runner drops connectivity, classify it as **INFRA ERROR**, not a script FAIL.

### 17.3. Choose Execution Environments by Target Goal

- **Native OS runners:** required for Windows ACLs, PowerShell, and macOS/BSD tools.
- **Linux containers:** ideal for Debian dash, Alpine ash, and pinned Bash versions via immutable digests; never substitutes for macOS or Windows.
- **Dedicated VMs/images:** needed for permission, locale, symlink, or OS kernel behaviors containers don't isolate.
- **Local development:** fast inner loop, never a substitute for mandatory CI checks.

A Linux container running on a Windows host **is not a native Windows behavior test**.

### 17.4. Matrices Must Fail When Assertions Fail

CI wrappers must propagate the test suite's exit status. Avoid:
~~~sh
# BROKEN PATTERN if CI checks only the final command's exit code:
sh ./test-subject.sh
printf 'tests done\n'
~~~
Invoke tests directly or preserve status explicitly:
~~~sh
if sh ./test-subject.sh; then
    printf 'tests passed\n'
else
    code=$?
    printf 'tests failed: %s\n' "$code" >&2
    exit "$code"
fi
~~~

### 17.5. Expected Failures Need Exact Verification

An invalid-argument test expecting exit `2` must assert **literally `2`**, expected stderr, empty stdout, and zero unwanted side effects. Never append `|| true` to a pipeline and wave away failures as expected.

### 17.6. Cadence Strategy

- Every commit: syntax/lint plus mandatory target contract tests in parallel.
- Nightly/daily: extended OS/version/locale matrix actually required by users.
- Pre-release: architecture coverage, minimum supported versions, reproducibility records.
- Post-incident: regression fixture capturing the **confirmed real bug**.

Match cadence to cost and risk; never spin up periodic jobs without team approval.

## 18. Containers for Testing POSIX sh on Linux

### 18.1. Why Debian dash and Alpine ash Pair Well

They typically combine distinct POSIX-oriented shells and toolchains: Debian ships dash plus GNU utilities, while Alpine typically ships BusyBox ash and BusyBox tools. Accidental Bashisms or GNU-only flags usually fail in at least one of the two.

### 18.2. Test Architecture

~~~text
Host test controller
      |
      +-> Linux container A: /bin/sh = dash-like
      |       -> syntax + contract suite
      |
      +-> Linux container B: /bin/sh = BusyBox ash-like
      |       -> syntax + contract suite
      |
      +-> Linux container C: required Bash version
              -> Bash-specific suite
~~~

Pin container images by **approved version/digest**, mount source read-only when tests only read it, and grant a separate writable temp mount for fixtures. Never mount secret directories or run privileged containers just to test quoting.

### 18.3. Illustrative Docker Command on a Unix Host

~~~sh
# ILLUSTRATIVE: replace APPROVED_IMAGE_REF with an approved pinned image.
# docker run --rm --read-only --tmpfs /tmp \
#   --mount type=bind,src="$PWD",dst=/src,readonly \
#   --workdir /src APPROVED_IMAGE_REF \
#   /bin/sh -c 'sh -n ./subject.sh && sh ./test-subject.sh'
~~~

Commented out because `APPROVED_IMAGE_REF` is a placeholder; mounts and user IDs depend on your Docker daemon and host policy. `--read-only` root filesystems normally require a writable temp mount; never drop all isolation controls merely to force a job green.

### 18.4. Minimal Containers May Lack Harness Tools

Minimal images may omit `grep`, `cmp`, `mktemp`, or full `ps`. Separate:
- **Product dependency failure:** the target script needs a tool missing from the image.
- **Harness dependency failure:** only the test driver needs that tool.
- **Unsupported target:** the image is outside the contract.

Bundle test utilities inside an **approved test image**, or drive tests from outside while running only the subject inside. Never silently add production dependencies just to appease a harness.

### 18.5. Containers Do Not Emulate Other Kernels

Linux containers share the host Linux kernel (aside from any container-VM boundary). When macOS kernel rules, Windows ACLs, or OS-specific process models matter, use native runners or VMs—never claim "Windows tested" from a Linux Docker run.

### 18.6. Re-Verify Image Provenance on PASS

Mutable tags can silently point to new builds; lock digests and log them in test reports for high reproducibility. Even a pinned digest does not eliminate network, clock, or host-mount dependencies, so control or document those too.

## 19. PowerShell Across Windows, Linux, and macOS

### 19.1. Inspect the Active Host and Version

~~~powershell
$PSVersionTable | Format-List
Write-Output ('PowerShell process PID: ' + $PID)
Write-Output ('Provider location: ' + (Get-Location).Path)
Write-Output ('Filesystem CWD: ' + [Environment]::CurrentDirectory)
~~~

`$PSVersionTable` identifies PowerShell version and edition. PowerShell 7+ provides `$IsWindows`, `$IsLinux`, and `$IsMacOS`, whereas Windows PowerShell 5.1 does not expose all of them identically. Inspect `$PSVersionTable.PSEdition` and OS variables per version rather than guessing.

### 19.2. Major Difference from POSIX Pipelines

PowerShell cmdlets pass **objects** down pipelines, whereas POSIX shells normally pass byte/text streams. Testing `Get-Process | Where-Object` should assert object fields and types rather than comparing console screenshots whose width and formatting vary.

Example:
~~~powershell
$rows = @(
    [pscustomobject]@{ Name = 'alpha'; Count = 2 }
    [pscustomobject]@{ Name = 'beta'; Count = 3 }
)
$result = @($rows | Where-Object Count -ge 3)
if ($result.Count -ne 1 -or $result[0].Name -ne 'beta') {
    throw 'PowerShell object-pipeline contract failed'
}
~~~

### 19.3. PowerShell `$?`, `$LASTEXITCODE`, and `throw`

`$?` reports Boolean statement success in PowerShell context. `$LASTEXITCODE` normally tracks the numeric exit code of the last native executable and is not updated uniformly by cmdlets. Behaviors also vary between PowerShell 5.1 and 7+.

~~~powershell
& $trustedNativeTool --version
$nativeStatus = $LASTEXITCODE
if ($nativeStatus -ne 0) {
    throw "Native tool failed: $nativeStatus"
}
~~~

Initialize `$trustedNativeTool` with a verified test executable. To assert the exact process exit code returned by `pwsh -File`, wrap the call in a child process and read its `ExitCode` rather than running inline and inspecting `$?`.

### 19.4. Encoding and Redirection Vary by Version

Windows PowerShell 5.1 and PowerShell 7+ differ in default encoding, text output, and native pipeline behavior. Use explicit .NET/file APIs for exact byte verification:
~~~powershell
$bytes = [System.Text.Encoding]::UTF8.GetBytes("Việt Nam" + [Environment]::NewLine)
[System.IO.File]::WriteAllBytes($approvedTempFile, $bytes)
~~~

Example only: `$approvedTempFile` must reside **inside a test-owned temp root**, never a real file. If the protocol mandates LF even on Windows, emit `[char]10` instead of `Environment.NewLine` and verify bytes directly.

### 19.5. Provider Location Differs from Filesystem CWD

`Get-Location` can point to `HKCU:` (Registry provider) on Windows, whereas native binaries still need a filesystem working directory. Test launchers with explicit `-WorkingDirectory`/`ProcessStartInfo.WorkingDirectory` and inspect CWD **from inside the child**, not via `$PWD` alone.

### 19.6. Never Use `Invoke-Expression` on Test Inputs

To pass filenames or arguments containing `;`, spaces, or `$()` as literal text:
~~~powershell
$tool = 'git'
$argv = @('--version')
& $tool @argv
~~~
If `$tool` originates from user input, an executable allowlist is still required. Never construct `$command = "$tool $value"` and feed it to `Invoke-Expression` just to test quoting.

## 20. Invoking Scripts from Host Applications: `shell=False` and argv

### 20.1. Python `subprocess` Separates Executable from Arguments

~~~python
import subprocess
import sys
import tempfile

program = "import os,sys; print('cwd=' + os.getcwd()); print('value=' + sys.argv[1])"
value = "A B; $(printf SHOULD_STAY_TEXT)"

with tempfile.TemporaryDirectory(prefix="shell-test-") as root:
    result = subprocess.run(
        [sys.executable, "-c", program, value],
        cwd=root,
        shell=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "value=" + value in result.stdout
~~~

The child reports the parent-supplied CWD, while `;` and `$(...)` inside `value` remain literal argv data. Keep the `-c` source literal in test code; concatenating input into code creates **Python code injection** even with `shell=False`.

### 20.2. Node.js `spawn` and `process.cwd`

~~~javascript
const { spawnSync } = require("node:child_process");
const os = require("node:os");
const fs = require("node:fs");
const path = require("node:path");

const root = fs.mkdtempSync(path.join(os.tmpdir(), "shell-test-"));
try {
  const data = "A B; $(printf STILL_TEXT)";
  const source = "process.stdout.write(process.argv[1]);";
  const child = spawnSync(process.execPath, ["-e", source, data], {
    cwd: root,
    shell: false,
    encoding: "utf8",
    timeout: 5000
  });
  if (child.error || child.status !== 0 || child.stdout !== data) {
    throw new Error("argv contract failed");
  }
} finally {
  fs.rmdirSync(root);
}
~~~

This short `spawnSync` fixture suits test drivers, **not** multi-request web servers. Pin Node versions, verify how `process.argv` behaves alongside `-e` and binary paths, and remove only the empty test root you created.

### 20.3. Java `ProcessBuilder` with an Explicit Directory

~~~java
ProcessBuilder pb = new ProcessBuilder(
    "/path/to/approved/executable", "--mode", "test"
);
pb.directory(new java.io.File("/path/to/owned/test-directory"));
pb.inheritIO();
Process child = pb.start();
int code = child.waitFor();
if (code != 0) {
    throw new IllegalStateException("child exit=" + code);
}
~~~

This is an **API illustration**; paths must point to real test binaries and directories. Passing an explicit argument list to Java `ProcessBuilder` avoids invoking a shell. Calling `sh -c` explicitly introduces another parser layer that must be tested separately. Production callers must also enforce timeouts and drain streams instead of waiting indefinitely.

### 20.4. Invocation Mechanisms Require Separate Tests

| Invocation Style | Shell Parser Involved? | Key Tests |
|---|---|---|
| POSIX `sh script.sh` | Yes, parses script file | Shell choice, CWD, argv, stdout/status. |
| Python `subprocess.run([exe,*args],shell=False)` | No intermediate shell | Target binary, arg boundaries, timeout. |
| Node `spawn(exe,args,{shell:false})` | No shell required | Unparsed escaping, process streams. |
| Java `ProcessBuilder(List)` | No implicit shell | Working directory, args, env, exit code. |
| PowerShell `& $exe @args` | PowerShell parses caller; native args per runtime | Version-specific native argv rules. |
| `sh -c "$untrusted"` or `Invoke-Expression` | Parses input as fresh code | Risky pattern to eliminate, not "safety-test" with malicious input. |

### 20.5. Run Harnesses Through the Real Production Caller

If production launches a shell script via Python `subprocess`, terminal-only tests miss Python-injected `cwd`, `env`, and timeouts. Include at least one integration test exercising the **exact launcher chain**.

## 21. Controlled A/B Pairs for Diagnosing Compatibility Bugs

### 21.1. Vary One Axis at a Time

| A/B Pair | Held Constant | Varied Axis |
|---|---|---|
| Dash vs. Bash | OS, source, data, CWD | Interpreter. |
| Bash 3 vs. Bash 5 | Equivalent OS/image where possible | Minimum/version feature set. |
| GNU sed vs. BSD sed | Input fixture and expected output | External utility. |
| Linux vs. macOS | Shell contract and input | OS/filesystem/utility platform. |
| Windows PowerShell 5.1 vs. PowerShell 7+ | Script interface and fixtures | Runtime/parser/version. |
| Default locale vs. `C` | Tool/data and OS | Locale behavior. |
| Project root vs. temp CWD | Executable and input files | Working directory. |
| Valid vs. invalid argument | Interpreter and environment | Input validation. |
| Path with spaces vs. simple path | Code and command | Filename encoding/quoting. |
| Root/admin vs. unprivileged user | Fixture and operation | Permission context in authorized test env only. |

### 21.2. Never Change Multiple Axes Just to Force Green CI

If Alpine fails while Debian passes, the culprit may be BusyBox utilities, ash, filesystem layout, or missing packages. Run minimal tests targeting **one hypothesis** and log findings before patching—never install GNU coreutils wholesale and blame ash anyway.

### 21.3. Layer-by-Layer Triage

~~~text
Failure detected
      |
      v
Did interpreter launch? --No--> PATH/shebang/permission/loader
      |
     Yes
      |
      v
Did syntax parse? -------No--> Bashism/PowerShell grammar/version
      |
     Yes
      |
      v
Did required tool run? --No--> command lookup/tool flags/version
      |
     Yes
      |
      v
Were inputs resolved? --No--> cwd/paths/locale/encoding
      |
     Yes
      |
      v
Are outputs/status right? --No--> logic/streams/errors/permissions
      |
     Yes
      |
      v
PASS for this exact target + fixture
~~~

This is a decision order, not a claim that only one bug exists. An upstream failure can hide downstream flaws, so re-run the entire suite after fixing.

## 22. Lab 1 — Testing a POSIX sh Script Across Interpreters

**Goal:** Create two new files in a private lab directory and run the exact same behavioral contract under installed shells: `/bin/sh`, Bash, and dash/ash (if present). Avoid destructive commands or host permission edits.

### 22.1. Subject Script Under Test

Create `portable-label.sh` inside your owned lab directory:
~~~sh
#!/bin/sh

if [ "$#" -ne 2 ] || [ "$1" != show ]; then
    printf 'usage: show TEXT\n' >&2
    exit 2
fi

printf 'label=[%s]\n' "$2"
~~~

`printf` uses a fixed format string; input stays a single string argument. No Bash `[[ ]]`, arrays, or `eval`.

### 22.2. Invoke from a CWD Different from the Script Directory

Assuming the file sits at `/approved/lab/portable-label.sh`, run from another directory:
~~~sh
# Replace the placeholder path with the real absolute path to your lab file:
# sh /approved/lab/portable-label.sh show 'A B'
~~~

Expected output:
~~~text
label=[A B]
~~~

Running from another CWD catches hidden assumptions about `./`. Because this lab reads no files, output must remain CWD-independent.

### 22.3. Manual Matrix

| Available Shell | Syntax Test | Behavior Test |
|---|---|---|
| `sh` | `sh -n portable-label.sh` | `sh portable-label.sh show 'A B'` |
| `bash` | `bash -n portable-label.sh` | `bash portable-label.sh show 'A B'` |
| `dash` | `dash -n portable-label.sh` | `dash portable-label.sh show 'A B'` |
| `ash` | Only if `ash` exists on host | Only if supported and validly installed |

**Never mark a missing interpreter as PASS.** Record SKIP explaining the missing target; if that target is required, block release until tested.

### 22.4. Edge Inputs

~~~sh
sh ./portable-label.sh show ''
sh ./portable-label.sh show 'hai tu'
sh ./portable-label.sh show 'a; $(printf LITERAL)'
sh ./portable-label.sh bad anything
~~~

In the third call, `$(...)` sits inside the caller's **single quotes**, remaining literal text with no secondary command. Expected output:
~~~text
label=[]
label=[hai tu]
label=[a; $(printf LITERAL)]
usage: show TEXT
~~~

The invalid call writes to stderr and exits `2`. Automate per-stream/status assertions as shown in Section 15 instead of eyeballing terminal output.

### 22.5. Safe Negative Experiment

In a **copy of the fixture**, replace the comparison with Bash-only syntax:
~~~bash
[[ "$1" == show ]]
~~~

Notice `bash -n` accepts it, while `dash -n` may treat `[[ ... ]]` as a regular command name and *parse cleanly* yet fail at runtime with command not found. This demonstrates why **parse-only checks cannot catch all Bashisms**. Never mutate the original POSIX script for ad-hoc tests; use a clearly named fixture copy.

## 23. Lab 2 — Testing Exit Status and Both Output Streams

**Goal:** Prevent CI false PASSes caused by a trailing `printf` masking an earlier failure. Fixtures emit markers only without touching real data.

### 23.1. Sample Subject Script

Create `report-status.sh`:
~~~sh
#!/bin/sh
case "${1-}" in
    ok)
        printf 'RESULT:OK\n'
        exit 0
        ;;
    invalid)
        printf 'ERROR:invalid mode\n' >&2
        exit 2
        ;;
    *)
        printf 'ERROR:missing or unknown\n' >&2
        exit 3
        ;;
esac
~~~

### 23.2. Self-Checking Shell Harness

~~~sh
#!/bin/sh
set -u
scratch=$(mktemp -d) || exit 1

cleanup() {
    rm -f "$scratch/out" "$scratch/err"
    rmdir "$scratch"
}
trap cleanup 0

sh ./report-status.sh invalid >"$scratch/out" 2>"$scratch/err"
status=$?

if [ "$status" -ne 2 ]; then
    printf 'FAIL: expected 2, got %s\n' "$status" >&2
    exit 1
fi

if [ -s "$scratch/out" ]; then
    printf 'FAIL: stdout not empty\n' >&2
    exit 1
fi

if ! grep -F 'ERROR:invalid mode' "$scratch/err" >/dev/null 2>&1; then
    printf 'FAIL: missing stderr diagnostic\n' >&2
    exit 1
fi

printf 'PASS: invalid-mode contract\n'
~~~

Do not enable `set -e` right where an expected exit `2` runs before capturing `$?`. All harness files live in `scratch`; `mktemp -d` must be supported. `grep -F` asserts the diagnostic text; use `cmp` for byte-exact stderr checks.

### 23.3. Additional Cases for the Suite

| Action | stdout | stderr | Status |
|---|---|---|---|
| `ok` | `RESULT:OK` + LF | Empty | 0 |
| `invalid` | Empty | `ERROR:invalid mode` + LF | 2 |
| No argument | Empty | `ERROR:missing or unknown` + LF | 3 |
| `other` | Empty | `ERROR:missing or unknown` + LF | 3 |

Never assert a `"success"` keyword when exit status is nonzero. Avoid merging `2>&1` beforehand, which destroys stream-level checks.

### 23.4. What Still Varies Across Shells?

Because the script uses POSIX `case` and `printf`, expected outputs/statuses agree across compliant targets. Still, `mktemp`, `grep`, execute permissions, and `/bin/sh` resolution remain environment conditions, not grammar checks.

## 24. Lab 3 — Checking Consistent PowerShell Behavior Across OSes

**Goal:** Design a test avoiding Windows-only native process assumptions, passing spaces/semicolons as literal data, and checking output explicitly. Run on PowerShell 5.1 and 7 **where those targets are supported and installed**.

### 24.1. `Show-Label.ps1`

Create in your lab folder:
~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Text
)
Write-Output ('label=[' + $Text + ']')
~~~

PowerShell binds typed parameters; `;` inside the string argument **does not turn into a second command** when passed as data. Avoid `Invoke-Expression` or converting input into script blocks.

### 24.2. `test-show-label.ps1`

~~~powershell
$ErrorActionPreference = 'Stop'
$scriptPath = Join-Path $PSScriptRoot 'Show-Label.ps1'

$inputs = @(
    'hello'
    'hai tu'
    'a; Write-Output NOT_EXECUTED'
    '$(Write-Output LITERAL)'
)

foreach ($value in $inputs) {
    $actual = & $scriptPath -Text $value
    $expected = 'label=[' + $value + ']'

    if ($actual -cne $expected) {
        throw ('Output mismatch: ' + $value)
    }
}

Write-Output ('PASS: PowerShell ' + $PSVersionTable.PSVersion)
~~~

`$PSScriptRoot` anchors resolution to the **test script's directory**, keeping runs CWD-independent. When running code interactively or dot-sourced/injected rather than from a script file, `$PSScriptRoot` may differ or be empty—another reason to test true production invocations.

### 24.3. Run Against the Target Version

~~~powershell
# PowerShell 7+ when pwsh is installed:
pwsh -NoProfile -File ./test-show-label.ps1

# Windows-only for Windows PowerShell 5.1 if supported:
# powershell.exe -NoProfile -File .\test-show-label.ps1
~~~

Never assume `powershell.exe` exists on Linux/macOS or `pwsh` exists on every Windows box. PowerShell 5.1 and PowerShell 7 jobs can execute the **same test file** yet still represent two distinct targets reported separately.

### 24.4. CWD and Execution Policy Remain Separate Variables

If a test fails due to `ExecutionPolicy`, file permissions, or host configuration, classify it as security/launcher rather than globally weakening machine policy to pass. If code relies on `Get-Location` or `[Environment]::CurrentDirectory`, test from two CWDs and relevant provider paths.

### 24.5. Native CLI stdout Differs from Cmdlet Output

If `Show-Label.ps1` later invokes `git`, capture `$LASTEXITCODE` immediately afterward rather than relying on `$?` or treating `Write-Output` identically to raw native byte stdout.

## 25. Lab 4 — Python Driver Running the Script in a Fresh Test CWD

**Goal:** Test the same POSIX script under a declared interpreter and fresh CWD, verifying status, streams, and exact bytes from Python instead of shell command substitution.

### 25.1. Python 3 Test Driver

~~~python
import pathlib
import subprocess
import tempfile

# Uses only a reviewed fixture script placed alongside this driver.
script = pathlib.Path(__file__).resolve().parent / "portable-label.sh"
assert script.is_file(), "Missing owned test fixture"

with tempfile.TemporaryDirectory(prefix="matrix-cwd-") as root:
    result = subprocess.run(
        ["/bin/sh", str(script), "show", "A B; *.txt"],
        cwd=root,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=5,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == b"label=[A B; *.txt]\n"
    assert result.stderr == b""

print("PASS: CWD and exact output bytes")
~~~

Native Windows lacks `/bin/sh` by default; this test targets **Unix-like environments with `/bin/sh`**. Python's `TemporaryDirectory` cleans up its own directory. `shell=False` passes `A B; *.txt` as a literal argument without an intermediate shell parser.

### 25.2. Know Exactly What Each Assertion Measures

- `result.returncode`: child numeric process status (as represented by OS/runtime).
- `result.stdout`: exact bytes including trailing newline.
- `result.stderr`: diagnostic bytes.
- `cwd=root`: child starts inside the fresh temp root without mutating the parent Python process CWD.
- `script`: resolved absolute fixture path, independent of child CWD.
- `timeout=5`: call deadline (does not guarantee zero side effects happened before expiration).

### 25.3. Scaling the Matrix via Parameterized Interpreters

When CI specifies verified shell paths:
~~~python
interpreters = ["/bin/sh"]  # Extend with CI-verified interpreter paths
for exe in interpreters:
    # Call subprocess.run([exe, str(script), "show", value], ...)
    # Assert byte-level contract and log exe/version/OS.
    pass
~~~

This **extension pseudocode** deliberately avoids auto-discovering arbitrary binaries on `PATH` and claiming full coverage. Use only contracted interpreters pinned to verified versions.

### 25.4. Add Negative Inputs

Invoking `["bad", "x"]` must return `2`, empty stdout, and `usage` on stderr. Keep negative assertions separate from positive ones so every case checks its own contract.

## 26. Case Study — Linux CI Green, macOS Red Over a Utility Flag

### 26.1. Symptom

A `#!/bin/sh` script builds report dates via:
~~~sh
date -d 'yesterday' '+%Y-%m-%d'
~~~
Linux GNU runners pass; macOS/BSD `date` rejects `-d`. The team blames "macOS Bash being broken" because the macOS job happens to run Bash.

### 26.2. Accurate Triage

The shell syntax is valid POSIX grammar. The failure belongs to the **external utility interface**, not Bash grammar. Switching between `bash` and `sh` does not add GNU options to BSD `date`.

### 26.3. Evidence Table

| Field | Linux Job | macOS Job |
|---|---|---|
| Shell grammar | `sh` | `sh` or Bash per runner |
| Invoked command | `date` | `date` |
| Utility implementation | GNU-style | BSD-style |
| Input | Equivalent | Equivalent |
| Behavior | Supports `-d` | Not guaranteed to support `-d` |
| Root cause | — | Uncontracted dependency on utility extension |

This is an **illustrative table**, not live CI telemetry. Real investigations capture resolved executable paths, versions, and exact stderr/exit codes from the runner.

### 26.4. Deliberate Remediation Options

**Pick one of three:**
1. Compute dates using a cross-platform runtime API already in the project (Python, Java, Node, PowerShell) with explicit timezone/calendar rules.
2. Rely strictly on POSIX-compatible command semantics if sufficient, dropping GNU-only parsing.
3. Require GNU `date` in the contract and bundle/pin that approved binary on every target with an explicit path.

Never sneak an undocumented `date` alias into CI just to silence the failure without updating the contract.

### 26.5. Regression Suite

After fixing, verify:
- Identical inputs and fixed/mocked timezones across Linux and macOS.
- Month-end, year-end, leap-day, and DST transitions where relevant.
- Exit statuses on missing timezones or invalid formats.
- Exact runner/container identity and `PATH`.
- Output independence from unexpected locales.

**Takeaway:** Shell differences are just one layer; matrices must verify the **full execution chain** across launcher, utilities, filesystem, locale, and app logic.

## 27. Fifty Common Matrix Pitfalls and How to Diagnose Them

### 27.1. "`bash -n` passed, so the script is portable"

`bash -n` only parses under the active Bash binary. **Action:** run parser and behavior tests under `sh`/dash/ash and target OSes; never infer POSIX portability from Bash.

### 27.2. "`sh -n` passed, yet `[[ ]]` breaks at runtime"

Some shells parse `[[ ... ]]` as a command word without having that builtin/executable. **Action:** run runtime checks and target-dialect linting; use `[ ... ]` or `case` for POSIX scripts.

### 27.3. "`/bin/sh` on my machine is Bash, so it works everywhere"

`/bin/sh` commonly points to dash, ash, or another shell. **Action:** either enforce a POSIX contract or set an explicit Bash shebang and test the minimum supported Bash version.

### 27.4. "Bash 3 and Bash 5 share identical features"

False; associative arrays require Bash 4+, and several options/semantics differ. **Action:** test against the lowest contracted version, not only the newest.

### 27.5. "macOS runs Bash, yet GNU `sed -i` still fails"

Shell grammar and external utility flags are distinct layers. **Action:** test `sed` variants/flags explicitly or pin GNU tools rather than tweaking shebangs.

### 27.6. "Alpine reports `bash: not found`"

Minimal Alpine images include ash and typically omit Bash. **Action:** write POSIX sh if feasible, or ship the required Bash version in an approved image.

### 27.7. "CI runs the script with `sh` despite a Bash shebang"

Runner/step invocation can override shebangs. **Action:** inspect the workflow `shell` field, command invocation, and resolved interpreter path rather than reading only line 1.

### 27.8. "`$SHELL=bash`, so Bash must be parsing it"

`$SHELL` reflects login shell preference, not script interpreter. **Action:** verify the launcher and test explicitly via the target shell binary.

### 27.9. "PowerShell 5.1 passes, PowerShell 7 fails on encoding"

Default encodings and native CLI handling differ across versions. **Action:** specify encodings explicitly, assert bytes in fixtures, and record runtime versions.

### 27.10. "A PowerShell script runs via CMD just by renaming `.sh` to `.ps1`"

PowerShell and POSIX sh are completely distinct languages. **Action:** author and test PowerShell scripts using typed parameters and version-matched APIs.

### 27.11. "A Linux container test proves Windows support"

Linux containers cannot emulate native Windows ACLs, paths, or process behavior. **Action:** run Windows native tests on Windows runners/VMs.

### 27.12. "WSL passing means Git Bash passes"

WSL and Git Bash/MSYS2 differ in path translation, utilities, and process interop. **Action:** test both separately if both are in contract.

### 27.13. "Script fails in CI due to CRLF"

CRLF or a leading BOM breaks Unix shebangs and parsing. **Action:** inspect exact file bytes and line endings rather than just re-running `chmod`.

### 27.14. "Filenames with spaces trigger random failures"

Unquoted variables suffer word splitting and globbing. **Action:** test space-containing fixtures and quote `"$var"`/`"$@"` in POSIX or use Bash arrays.

### 27.15. "Filenames starting with `-` act like flags"

This is an option-injection/utility interface issue, not a shell parser bug. **Action:** use `--` where supported or explicit path prefixes, verified against the real binary.

### 27.16. "Unicode tests pass for ASCII yet break on Vietnamese"

Locale, encoding, and byte vs. character length differ. **Action:** lock down encodings, test real Unicode fixtures, and specify length units.

### 27.17. "`sort` order differs between Linux and macOS"

Locale collation rules differ. **Action:** configure `LC_COLLATE`/`LC_ALL` deliberately, verify installed locales, and check output specs.

### 27.18. "`C.UTF-8` is absent in a minimal image"

Locales are not always pre-installed. **Action:** use verified common locales or bundle required locale data; never silently pass when missing.

### 27.19. "Runs in terminal yet misses config in CI"

CWD differs. **Action:** instrument CWD **inside the child**, resolve explicit config paths, or configure the runner's working directory.

### 27.20. "File exists yet test gets Permission denied"

Identity, directory traverse bits, ACLs, or mount flags differ. **Action:** run under the unprivileged target account, inspect exact error codes and parent path permissions—never blindly run `chmod 777`.

### 27.21. "Job PASSES even though stage 1 of pipeline exited nonzero"

POSIX pipelines default to the last stage's exit code. **Action:** verify each stage or use Bash `pipefail` when contracted without assuming universal shell support.

### 27.22. "`set -e` is enabled yet script keeps going"

`errexit` skips exits inside conditionals, pipelines, and functions. **Action:** test failure paths directly and use explicit status guards for key steps.

### 27.23. "Harness comparing `$(cmd)` misses trailing newlines"

Command substitution strips trailing newlines. **Action:** redirect to files and verify bytes with `cmp` or byte APIs when exact bytes matter.

### 27.24. "Test FAILS solely because stderr had a warning alongside exit 0"

Not all stderr output signals failure. **Action:** document warning/error contracts cleanly and check exit code plus diagnostic content.

### 27.25. "A trailing `printf` turns a failing test into PASS"

`printf`'s exit 0 overwrites the prior command's status. **Action:** save `$?` immediately or use `if`, propagating failures back to CI.

### 27.26. "Harness PASSES yet leaves files outside the test root"

Tests checked stdout/status only while ignoring side effects. **Action:** verify output locations, permissions, and absence of stray artifacts.

### 27.27. "Two parallel jobs write to `/tmp/report.txt`"

Fixed fixture paths cause races and cross-contamination. **Action:** give every job a unique test root and scoped cleanup—never shared host paths.

### 27.28. "Running tests as `root` hides permission bugs"

Privileged identities mask `EACCES` errors seen in production. **Action:** run as an unprivileged user matching deployment in authorized test environments.

### 27.29. "Pester unit tests pass yet `pwsh -File` fails"

Unit tests skip launcher, shebang, and process exit mechanics. **Action:** add integration tests invoking the script like production and checking `$LASTEXITCODE` or process exit code.

### 27.30. "PowerShell native tools behave unlike cmdlets"

Cmdlets emit objects; native binaries emit streams and numeric codes. **Action:** separate assertions and test version-specific native argument passing.

### 27.31. "Node `spawn` with `shell:true` treated as `shell:false`"

`shell:true` inserts an extra shell parser boundary. **Action:** use `shell:false` with explicit arg arrays when shell syntax isn't needed, and test metacharacters as literal data.

### 27.32. "Java `ProcessBuilder` invokes `sh -c` and breaks quoting"

Code explicitly launched a shell. **Action:** pass `ProcessBuilder(List<String>)` directly for executables, or test fixed shell script sources separately.

### 27.33. "Test hangs when child emits lots of stderr"

Unconsumed pipe buffers deadlock the child. **Action:** drain both stdout and stderr concurrently, enforce timeouts/output caps, and ensure cleanup.

### 27.34. "CI times out without showing script vs. runner fault"

Timeouts can stem from test logic, global job deadlines, or infra drops. **Action:** log failure categories, deadlines, child statuses, and sanitized runner logs.

### 27.35. "Results shift depending on time of day"

Unpinned locale, timezone, clock, network, or RNG state. **Action:** use deterministic fixtures, fake clocks/UTC, and explicit business timezone tests.

### 27.36. "`:latest` image passed yesterday, fails today"

Mutable tags silently swap toolchains. **Action:** pin image digests/versions, log provenance, and update deliberately.

### 27.37. "CI tests only the newest Bash release"

Minimum supported version bugs slip through. **Action:** enforce a mandatory boundary-version CI job rather than relying on developer laptops.

### 27.38. "Matrix entry reports SKIP while dashboard stays green"

Skips can mask untested mandatory targets. **Action:** distinguish optional skips from missing required targets; block release on missing required coverage.

### 27.39. "After patching `sed`, the rest of the suite didn't re-run"

Toolchain changes ripple across locales, outputs, and files. **Action:** re-run the affected contract suite across targets and add a regression fixture for the bug.

### 27.40. "CI logs print every env variable for reproducibility"

Raw environments leak credentials and PII. **Action:** log allowlisted metadata only (OS, shell/tool versions, sanitized cwd, locale, status), never raw secrets.

### 27.41. "Test fails only on filenames containing newlines"

Line-based shell loops cannot represent arbitrary Unix filenames safely. **Action:** use filesystem APIs/byte-safe interfaces per contract, or document newline filenames as unsupported.

### 27.42. "Cleanup deletes someone else's files"

Cleanup built paths from unvalidated variables or overly broad globs. **Action:** delete only test-owned files inside a verified unique temp root; avoid `rm -rf` on assembled paths.

### 27.43. "Windows PowerShell 5.1 script relies on `$IsWindows`"

`$IsWindows` is not uniformly present across older versions. **Action:** test host detection on the actual target runtime instead of inferring 5.1 compatibility from 7.

### 27.44. "`LC_ALL=C` forced onto Vietnamese text tests"

The `C` locale alters Unicode behavior against business expectations. **Action:** separate byte-oriented tests from Unicode-aware tests using approved locales/libraries.

### 27.45. "Tests pass from project root while production runs elsewhere"

Relative paths implicitly leaned on project root. **Action:** run from alternate CWDs or set explicit CWD per the production launcher.

### 27.46. "Script passes on `x86_64`, fails on `arm64`"

Compiled helpers and binary paths/resolutions differ across architectures. **Action:** include architecture in the matrix whenever multiple arches are supported.

### 27.47. "`sh file` works yet `./file` reports `bad interpreter`"

Shebang bytes, interpreter path, and execute bit differ between invocation styles. **Action:** test direct launch paths, LF/BOM, and execute permissions alongside syntax.

### 27.48. "Runner network outage mislabeled as a shell bug"

Infrastructure failures do not reflect product code. **Action:** classify as `INFRA ERROR` with controlled reruns rather than distorting assertions to pass.

### 27.49. "Loading user profiles to make tests pass"

Profiles inject hidden dependencies, PATH tweaks, aliases, functions, or credentials. **Action:** use minimal clean environments; if profiles are part of contract, test and declare them explicitly.

### 27.50. "Merging all stderr into stdout for cleaner logs"

Destroys stream separation, ordering verification, and error contracts. **Action:** capture streams separately in tests, merging only if explicitly contracted.

## 28. Self-Check Questions

1. What constitutes a compatibility contract for a shell script?
2. Why can't you claim "runs everywhere" from a single green CI run?
3. What does `bash -n` prove, and what does it fail to prove?
4. When a `#!/bin/sh` script is invoked via `bash script.sh`, which shell parses it?
5. Why can't a Bash shebang protect a script invoked via `sh file`?
6. Does `$SHELL` determine which interpreter is currently executing a script?
7. Which dimensions belong in a compatibility matrix?
8. Why test the minimum supported version?
9. What must be tested beyond parser syntax?
10. Do POSIX `[ ... ]` and Bash `[[ ... ]]` share the same contract?
11. How does POSIX arithmetic expansion `$((...))` differ from Bash `((...))`?
12. Which Bash version introduced associative arrays?
13. Can `source` be treated as portable POSIX sh syntax?
14. Why can't `set -o pipefail` be assumed on every older `/bin/sh`?
15. Can a script use Bash-specific features and still claim portability within scope?
16. Why can `grep -P` and `sed -i` break scripts across OSes?
17. Does `date -d` belong to the shell parser or an external utility?
18. In tests, why is `printf` usually preferable to `echo -e`?
19. Under baseline POSIX sh, what exit status does `false | true` return?
20. If `set -e` is enabled, do you still need explicit failure-path tests?
21. Why does command substitution cause false matches on trailing newlines?
22. Which technique should be used for byte-exact output comparison?
23. Does non-empty stderr always mean a command failed?
24. Why capture exit status immediately after the command under test?
25. How do `sh script.sh` and `./script.sh` differ in permissions and interpreter choice?
26. Why can a script reading `./input.csv` fail solely because CI uses a different CWD?
27. Is `$PWD` always authoritative proof of the OS process CWD?
28. Can native Windows and WSL be collapsed into a single target?
29. Does Git Bash match Linux userland on all path behaviors?
30. Can a Linux Docker container prove macOS/Windows kernel behavior?
31. How should tests handle filenames containing spaces, quotes, `;`, or leading `-`?
32. Why can running tests as root/Administrator mask permission bugs?
33. Is `LC_ALL=C` always suitable for Vietnamese Unicode text?
34. Which locale variables govern `sort` order and text comparisons?
35. Why can CRLF or a BOM break a shebang?
36. Do PowerShell 5.1 and 7 share identical encoding and native-process behavior?
37. How do PowerShell cmdlet pipelines differ from POSIX text pipelines?
38. In PowerShell, how does `$LASTEXITCODE` differ from `$?`?
39. Does Pester replace testing `pwsh -File` invocations?
40. What class of bugs does Python `subprocess.run(..., shell=False)` with an argv list help avoid?
41. How does Node `spawn(..., {shell:false})` differ from `exec(command)`?
42. Does Java `ProcessBuilder(List<String>)` spawn a shell automatically?
43. Why keep caller-API tests even after unit-testing the script?
44. Why avoid saving PIDs from old logs and killing them during cleanup?
45. What does `mktemp -d` do, and is it a guaranteed POSIX utility on every system?
46. Why must stdout and stderr pipes be drained?
47. How do `PASS`, `FAIL`, `SKIP`, and `INFRA ERROR` differ?
48. Why avoid running every target combination on every single commit?
49. Which provenance fields should a CI matrix record?
50. If a Bash 3 negative test rejects a Bash 4 feature as intended, is that PASS or FAIL?
51. Is a mutable `:latest` image tag valid for reproducibility?
52. Why check side effects even when output files look right?
53. Why run tests from a CWD different from the script directory?
54. What defines a "negative test with an expected status"?
55. Which variables should stay constant during a root-cause A/B test?
56. Can ShellCheck verify whether GNU/BSD utility flags work on every target OS?
57. Why doesn't CI printing `"test done"` prove earlier test steps passed?
58. If a contracted locale is absent on the runner, may the test mark PASS?
59. When is choosing Bash or PowerShell better than forcing code into POSIX sh?
60. What must a portability test report include before claiming a script was verified?

## 29. Answers and Brief Explanations

1. Declared OSes, shell/interpreter versions, utilities, inputs/outputs/statuses/permissions/locales, and committed behaviors.
2. One CI run tests a single environment and finite cases; untested targets remain unproven.
3. Confirms parsing under the invoked Bash version; does not run logic, check external flags, or prove POSIX behavior.
4. Bash. The caller chose the interpreter explicitly, overriding the shebang.
5. `sh` was invoked directly; Bashisms inside may fail under dash or ash.
6. No; it usually indicates login shell preference, not necessarily the script/job interpreter.
7. OS, shell implementation/version, utility variants, architecture, locale, CWD, permissions, and launcher.
8. Missing features surface on the oldest supported build; testing only the newest leaves minimum support unproven.
9. Binary resolution, outputs/exit/status/streams, utility flags, file I/O, locales, permissions, timing, and side effects.
10. No; `[[...]]` is a Bash/ksh-style extension outside baseline POSIX sh.
11. `$((...))` is POSIX arithmetic expansion; `((...))` as a standalone command is a Bash/ksh extension.
12. Bash 4+ for `declare -A` associative arrays.
13. No; POSIX sh specifies `.`, while `source` is an extension.
14. `pipefail` is absent from older POSIX sh standards/implementations; declare supported feature sets explicitly.
15. Yes—**portable across targets shipping the required Bash version**, never equating that with POSIX portability.
16. Options can be GNU/implementation extensions absent in BSD or BusyBox variants.
17. External utility `date`; the shell parser simply passes command names and arguments.
18. `printf` offers predictable formatting/escaping, avoiding `echo` inconsistencies around `-n` and backslashes.
19. Typically `0` from `true` as the final stage unless semantics like `pipefail` are enabled.
20. Yes. `set -e` has contextual exceptions and never replaces explicit guards or regression tests.
21. Command substitution strips trailing newlines, making byte-distinct outputs look identical.
22. Redirect raw stdout/stderr to files or byte arrays and check with `cmp` or byte equality APIs.
23. No; tools may print progress/warnings to stderr and still exit `0` per contract.
24. `$?` updates after every command; running anything beforehand discards the target status.
25. `sh file` uses the caller's shell (needing read permission); `./file` relies on OS shebang execution and execute permission.
26. Relative paths resolve against the process CWD, not automatically the script's directory.
27. No; it can be logical, stale, or overridden by env; cross-check the OS CWD.
28. No; WSL runs Linux userland/process semantics while native Windows uses Windows APIs/ACLs/paths.
29. No; Git Bash/MSYS2 adds path translation and runtime differences, especially with native Windows binaries.
30. No; Linux containers do not emulate Windows or macOS kernel/filesystem semantics.
31. Choose target-valid fixtures, quote carefully, pass separate argv elements, and guard leading-dash paths per utility contract.
32. Root/Admin can access files denied to unprivileged service accounts, creating false PASSes.
33. No; `C` fits byte comparisons yet can violate Unicode collation/display contracts.
34. `LC_COLLATE` (overridden by `LC_ALL`), plus `LC_CTYPE` in certain utilities.
35. Trailing CR on the shebang line or a leading BOM prevents OS loaders from finding `#!` and the interpreter.
36. Never assumed; default encoding, .NET runtime, native argument parsing, and modules differ.
37. PowerShell cmdlet pipelines pass typed objects/properties; POSIX pipelines carry byte/text streams.
38. `$LASTEXITCODE` is the last native exit code; `$?` is PowerShell Boolean statement status.
39. No; unit tests can bypass process launches and native exit code propagation.
40. Keeps executable and arguments separate without invoking an extra shell parser on data (options/tools still require validation).
41. `spawn` with `shell:false` passes argv directly; `exec` invokes a shell command string with output buffering.
42. No; a shell parser appears only if you explicitly launch an interpreter like `sh -c`.
43. Callers control CWD, `PATH`, env, args, timeouts, and pipe streams—all common failure sources.
44. PIDs get recycled; manage only live test child handles owned by the harness.
45. Safely creates unique temp directories where installed; `mktemp -d` is widespread yet not universally guaranteed in baseline POSIX.
46. Pipe buffers are finite; unread pipes stall writing children and hang waiting parents.
47. `PASS` meets contract; `FAIL` violates contract; `SKIP` reflects a valid missing precondition/optional target; `INFRA ERROR` reflects test-infra breakdown.
48. High cost; run required targets per commit, wider matrices periodically by risk, and full checks at release gates.
49. OS/release/digest, architecture, shell path/version, utility versions, locale, sanitized CWD/identity, source revision, and test outcome.
50. `PASS`, provided the **expected rejection** is asserted explicitly rather than silently swallowed.
51. No; mutable tags drift silently. Pin exact versions/digests and log provenance.
52. Correct outputs don't rule out stray writes, permission drift, or leaked background processes.
53. Catches hidden assumptions that CWD always equals project root or script directory.
54. Deliberately invalid input where expected exit code, stderr, and zero unintended side effects are asserted.
55. Keep source, input, and other axes fixed while varying one controlled axis at a time.
56. No; static shell linting does not verify target OS utility flags or runtime semantics.
57. A trailing `echo`/`printf` exits `0`, hiding earlier errors if CI inspects only the final command status.
58. No. SKIP with reason or fail setup when the locale is required; never fake a PASS without measurement.
59. When richer features are genuinely required and targets provide supported versions, yielding clearer, more testable code.
60. Supported/unsupported targets, interpreter/tool versions, launcher, environment/locale, fixtures, assertions, PASS/FAIL/SKIP/infra metadata, and stated limits.

### 29.1. Using Answers for Self-Assessment

Every solid answer states **the exact conditions making a conclusion valid**. Saying "the script is portable because it uses `#!/bin/sh`" is incomplete: you also need zero Bashisms, zero GNU-only flags, and behavioral passes across the contracted targets. Similarly, a "PASS" lacking OS, runtime, fixture, and exit status provenance is not reproducible evidence.

### 29.2. Advanced Exercise

Design an additional **non-destructive** test case reproducing a real compatibility flaw observed in your environment. Document:
- Root-cause hypothesis.
- Target A and Target B, varying a single axis.
- Independent fixture free of secrets.
- Exit, stdout, stderr, and side-effect assertions.
- Setup, cleanup, and valid SKIP conditions.
- Expected versioned behavior and verification steps.

You never need an exploit or elevated privileges to prove quoting or portability grammar bugs.

## 30. Pre-Release Checklist and Report Templates

### 30.1. Release-Readiness Checklist

| Question | Completion Criteria |
|---|---|
| **Compatibility contract published?** | Lists supported OSes, shell versions, utility features, and unsupported targets. |
| **Each target tested on a real runner?** | Recorded image/VM/OS versions, never substituted by a developer laptop. |
| **Minimum version tested?** | Dedicated job for the lowest supported release. |
| **Shebang and caller aligned?** | Real CI launch uses the expected shell; `sh file` does not override Bash. |
| **Parser checks present?** | `sh -n`/`bash -n`/PowerShell AST checks run per target with known limits noted. |
| **Target-appropriate linting enabled?** | Pinned ShellCheck/PSScriptAnalyzer where applicable with reviewed warnings. |
| **Runtime behavior tests included?** | Goes beyond syntax to verify status, stdout/stderr, and filesystem effects. |
| **Negative tests covered?** | Invalid args, missing files, command failures, permission paths, timeouts. |
| **Spaces in data tested?** | Quoting and argv boundaries explicitly verified. |
| **Edge filenames covered?** | Leading hyphens, quotes, Unicode, and newline filenames if contracted. |
| **Byte-exact output tests used?** | File comparison or byte arrays instead of `$(...)` when bytes/EOL matter. |
| **Output streams separated?** | stdout and stderr asserted independently per contract. |
| **Pipeline failures unmasked?** | Per-stage checks or contracted `pipefail` verified. |
| **GNU-only utility dependencies handled?** | Documented/pinned or replaced with portable alternatives. |
| **Tool versions logged?** | Exact implementations/versions/flags recorded, not bare tool names. |
| **CWD verified?** | Tested under runner CWD and alternate CWDs if contract permits. |
| **PATH controlled?** | Deterministic executable resolution without stray user-profile state. |
| **Permissions match deployment?** | Run under unprivileged target identity, not root/Admin alone. |
| **OS filesystem quirks tested?** | Unix/Windows paths, casing, symlinks, and mounts per targets. |
| **Locale and encoding specified?** | UTF-8/byte protocol, `LC_COLLATE`/`TZ` per spec rather than guessed. |
| **Line endings/shebangs valid?** | LF/CRLF/BOM verified per target launcher. |
| **PowerShell versions split?** | Windows PowerShell 5.1 vs. PowerShell 7+ tested separately if needed. |
| **Real caller chain tested?** | Python/Node/Java/CI/cron/service invocations covered when used in production. |
| **Process timeouts enforced?** | No indefinite hangs; timeout categories clearly reported. |
| **stdout/stderr drained?** | Concurrently read/redirected with output caps. |
| **Background jobs awaited?** | Children properly waited/reaped before CI finishes. |
| **Test root isolated?** | Unique fixture directory with strictly scoped cleanup. |
| **Production data untouched?** | Zero destructive actions on real files/hosts, zero blind privilege escalation. |
| **Secrets protected?** | No raw environments or token args in logs; bounded artifact retention. |
| **SKIP never confused with PASS?** | Missing required targets block release as incomplete/failed. |
| **Fix regression tests re-run?** | Full affected matrix re-executed after edits. |
| **Provenance recorded?** | Revision, image digest, OS/arch/shell versions, tool versions, fixture version. |
| **Owners assigned for known limits?** | Residual risks and accountable owners documented. |

### 30.2. Matrix Report Template

~~~text
Module: shell-and-environment / testing
Commit: <verified revision>
Contract: POSIX sh + listed POSIX utilities
Required targets:
  linux-debian (dash)
  linux-alpine (BusyBox ash)
  macos (system POSIX sh)
Optional target:
  windows-native (not in POSIX scope)

Result matrix:
  [target] syntax   PASS / FAIL / NOT RUN
  [target] behavior PASS / FAIL / NOT RUN
  [target] utility  PASS / FAIL / NOT RUN
  [target] identity PASS / FAIL / NOT RUN

Common data cases:
  empty, whitespace, leading dash, Unicode, invalid input

Observability:
  interpreter path/version, toolchain, CWD, locale,
  status/stdout/stderr, sanitized source revision

Outstanding issues:
  <issue id, exact target, repro command, approved fixture>
Release decision:
  APPROVE only if required coverage and assertions all meet contract.
~~~

Never fill cells with imagined `PASS` entries. Mark unexecuted targets `NOT RUN` with a clear reason rather than leaving blanks that mislead readers.

### 30.3. Compatibility Issue Reproduction Template

~~~text
Title: [macOS][date] unsupported flag in report script
Environment:
  OS & version: actual test runner
  Shell: resolved executable and version
  Utility: resolved date implementation
  Locale/timezone: observed values, sanitized
Minimal fixture:
  input file/data produced only for this test
Expected:
  date from agreed business rule
Actual:
  exact exit status and stderr excerpt
Reproduction:
  approved test command with no secrets
Root-cause hypothesis:
  GNU-specific date option used outside declared toolchain
Remediation:
  eliminate extension or declare/pin utility
Regression:
  Linux and macOS exact behavior assertions
~~~

A strong bug report separates **observations**, **hypotheses**, and **proven root cause**. Never paste tokens or full user environments into public tickets.

### 30.4. Final Shell Selection Decision Flow

~~~text
Start from business requirement
              |
              v
   Need Bash/PowerShell features?
        /                \
       No                Yes
       |                  |
       v                  v
   POSIX sh +       Pick interpreter
   utilities        + minimum version
       |                  |
       +--------+---------+
                |
                v
      Write behavior contract
                |
                v
     Select required target matrix
                |
                v
     Static + runtime + integration
                |
                v
       PASS all required targets?
          /                \
         No                Yes
         |                  |
         v                  v
   Fix/scope contract   Record provenance,
   and re-run tests     publish support
~~~

## 31. Standards and References

Consult these foundational references against your **exact toolchain versions**; options and runner support change across releases:

- [The Open Group — POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html): quoting, expansion, pipelines, exit status, and redirection.
- [The Open Group — sh](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/sh.html): shell invocation and semantics.
- [The Open Group — test](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/test.html): `test` and `[ ... ]`.
- [The Open Group — printf](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/printf.html): output formatting and escape rules.
- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/): Bash grammar/features, options, POSIX mode, jobs, and expansion.
- [ShellCheck](https://www.shellcheck.net/): linting Bash/sh for quoting, portability, and best practices.
- [Bats-core](https://bats-core.readthedocs.io/): shell test framework for status and output assertions.
- [Microsoft Learn — PowerShell about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): PowerShell parsing and native argument mode.
- [Microsoft Learn — PowerShell about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables): `$?`, `$LASTEXITCODE`, and `$PSVersionTable`.
- [Microsoft Learn — PowerShell about_Execution_Policies](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies): script execution conditions and security boundaries.
- [Pester documentation](https://pester.dev/docs/quick-start): PowerShell test setup and assertions by version.
- [Python subprocess documentation](https://docs.python.org/3/library/subprocess.html): argv, `shell=False`, `cwd`, timeouts, and stdout/stderr.
- [Python tempfile documentation](https://docs.python.org/3/library/tempfile.html): safe creation and cleanup of fixture directories.
- [Node.js child_process](https://nodejs.org/api/child_process.html): `spawn`, `spawnSync`, `exec`, and process lifecycles.
- [Java ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): executable, arguments, working directory, environment, and I/O.
- [GNU Coreutils manual](https://www.gnu.org/software/coreutils/manual/coreutils.html): GNU utility extensions (not a substitute for POSIX/BSD/BusyBox docs).
- [Dockerfile WORKDIR](https://docs.docker.com/reference/dockerfile/#workdir): working directory across image build and runtime.
- [Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/): mounts, isolation, environment, and working directory.
- [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): runner, shell, and matrix examples; other providers use distinct schemas.
- [OWASP OS Command Injection Defense](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): keeping external data out of shell code and separating executables from arguments.

**Note:** CI flags, image tags, and software releases change over time. Always verify documentation for your **pinned version** before copying any pseudoconfig into real infrastructure.

## 32. Summary

Testing cross-platform shell scripts takes far more than running `sh -n` or `bash script.sh` on a laptop and seeing exit `0`. Correctness is only proven **within an explicit boundary**: OS, shell implementation/version, utility variants, launcher, CWD, permissions, encoding/locale, inputs, and expected behaviors.

A sound strategy spans four layers:

1. **Contract:** explicitly declare POSIX sh or exact Bash/PowerShell versions, external tools, and OS scope.
2. **Testing:** syntax/lint checks plus contract tests covering status, stdout/stderr, side effects, quoting, arguments, paths, locales, and failure cases.
3. **Matrix:** execute on real targets, prioritizing minimum versions, distinct implementations, and native runners whenever OS behavior matters.
4. **Operations:** isolated fixtures, strictly test-owned cleanup, timeouts, redacted logs, clear separation of `FAIL`/`SKIP`/`INFRA ERROR`, and recorded provenance.

~~~text
       Features actually required
                  |
                  v
       POSIX sh or specific shell?
                  |
                  v
         Declare versions / OSes
                  |
                  v
       Define behavioral contract
                  |
          +-------+--------+
          |                |
          v                v
      Syntax/lint      Contract/runtime
          |                |
          +-------+--------+
                  |
                  v
        OS + shell + tool matrix
                  |
                  v
       Gather controlled evidence
                  |
                  v
       PASS/FAIL/SKIP/INFRA ERROR
                  |
                  v
        Regression + release decision
~~~

**Final takeaway:** **Only claim a script is "compatible" when you state exactly which environments it supports and back that claim with reproducible tests on those environments.** Upgrading a shell, OS, or utility requires re-verifying real data, exit codes, streams, and side effects under safe operational controls—never just re-running a syntax parser.
