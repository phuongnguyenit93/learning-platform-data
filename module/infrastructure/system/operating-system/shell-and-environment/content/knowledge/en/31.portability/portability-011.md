# Building a Supported-Environment Matrix

## 1. "Works on My Machine" Is Not a Support Commitment

A deployment script works in Bash on a Linux laptop, but fails when run from cron via `/bin/sh`. The same script is placed into an Alpine container, where `grep` is the BusyBox version and does not support an option previously used with GNU grep. A Windows operator opens PowerShell 7 and runs it successfully, while CI uses Windows PowerShell 5.1 and runs into differences in encoding, syntax, and how arguments are passed to native executables.

This is not strictly "a random script bug": the product **has not clearly defined which environments it is committed to running on**. Ad-hoc testing on a single machine is not enough to infer portability.

A **supported-environment matrix** is a document and a test suite that specify the exact **combinations of platform, runtime, shell, version, invocation mode, and operating conditions** that the development team commits to supporting, together with evidence, support tier, limitations, and owners.

The lesson **"Building a Supported-Environment Matrix"** belongs to the **Portability** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. Its content aligns with the module objective: mastering the shell and command-line environment through PATH, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, scripting, process control, and Bash–PowerShell differences, in order to automate work safely and testably.

**After this lesson, you will be able to:**

1. Clearly define the meaning of "supported", "best effort", "unsupported", and "untested".
2. Select dimensions that affect shell behavior: operating system, version, architecture, shell, shell version, interactive/non-interactive mode, filesystem, locale, tools, and permissions.
3. Build a small matrix with **high testing value**, instead of listing every combination and being unable to run CI.
4. Write a **unified test contract** for Bash, POSIX sh, PowerShell, and CMD, covering exit codes, quoting, encoding, PATH, permissions, and signals.
5. Organize CI, manual testing, and evidence for each cell in the matrix.
6. Update the matrix when adding a new runtime, dropping support for an old version, or discovering discrepancies between developer laptops, CI, containers, and remote hosts.

**Core mindset:** the matrix is not a list of operating systems printed in a README. It is a **verifiable contract** between the tool author, the deployer, and the user.

## 2. What Is an "Environment" in Shell Automation?

A script execution environment consists of multiple layers. Two machines both labeled "Linux" can still differ in shell, tools, access permissions, encoding, filesystem configuration, and how the job is launched.

```mermaid
flowchart TD
    S["Script + business requirements"] --> H["Host OS/kernel + architecture"]
    H --> R["Runtime/container/WSL/remote session"]
    R --> P["Shell/interpreter and version"]
    P --> E["PATH, env, locale, timezone, cwd"]
    E --> F["Filesystem, permissions, mounts"]
    F --> T["Utilities and dependencies"]
    T --> M["I/O, terminal, exit/signal semantics"]
    M --> O["Behavior to verify"]
```

### 2.1. Core Dimensions of a Matrix Cell

| Dimension | Example | Why does it affect the outcome? |
|---|---|---|
| Operating system | Linux, macOS, Windows | Kernel APIs, filesystem, process model |
| OS version | Distribution release, Windows release, macOS release | Tool versions, security policies, APIs |
| CPU architecture | x86_64, arm64 | Binary compatibility, image/platform, native modules |
| Shell | `sh`, Bash, Zsh, `pwsh`, CMD | Parser, expansion, pipelines, builtins |
| Shell version | Bash 3.x/5.x; PowerShell 5.1/7.x | Different features and behaviors |
| Deployment runtime form | Host, container, WSL, SSH, CI runner | Namespaces, mounts, login shell, PATH |
| Invocation mode | Interactive, batch, cron, systemd, Task Scheduler | Profile, TTY, stdin, permissions, cwd |
| Utilities | GNU, BSD, BusyBox, native Windows | Different options, output, exit codes |
| Encoding/locale/timezone | UTF-8, code pages, `LC_ALL`, `TZ` | Comparison/sorting, parsing, filenames |
| Filesystem | ext4, APFS, NTFS, network share | Case sensitivity, symlinks, ACLs, atomic rename |
| Identity/permissions | Standard user, service account, container UID | Execute/read/write permissions, elevation |
| Network/proxy | Direct, corporate proxy, offline | Dependency download, DNS, timeout |

Not every task needs to test every dimension. For example, a script that only prints a fixed string may not need network testing; a script that modifies ACLs on Windows must pay attention to tokens, share permissions, and the filesystem. The matrix must **start from the product's actual contract**.

### 2.2. Distinguishing "Host", "Guest", "Shell", and "Runner"

A Windows CI runner can invoke `pwsh`, Git for Windows Bash, or a Linux container. When running WSL, Windows is the host, while the shell and kernel interface reside in the Linux guest/distro; a path like `C:\Work` does not automatically become `/mnt/c/Work` in every configuration.

Therefore, writing "Windows" in a row is **not enough**. At a minimum, you must specify the target shell/interpreter and whether it runs **on the Windows host, WSL, or a Linux container**. Do not assume PowerShell behavior on Linux matches PowerShell on Windows in every respect just because the name `pwsh` is the same.

### 2.3. Do Not Conflate Platform with Support Policy

A combination might work by coincidence even though the team **does not commit to supporting it**. Conversely, a committed environment whose tests are currently failing is a **regression to fix**, not a row you can delete from the table to turn the build green.

Therefore, two independent columns are needed:

- **Support policy:** whether a commitment exists or not.
- **Evidence/result:** how it was tested, which version, and what the latest result is.

Never turn `not tested` into `passed`, and never confuse `not supported` with a technical result meaning "cannot run".

## 3. Define Support Tiers Before Building the Table

An easy-to-operate classification:

| Tier | Meaning | Enforcement rule |
|---|---|---|
| **Supported** | The team commits that the product operates according to contract | Must have periodic testing and a bug-fix policy |
| **Supported with constraints** | Committed, but under limited conditions or features | Clearly document constraints and test the boundaries |
| **Best effort** | May run, but without full commitment or automated CI | Do not advertise as guaranteed; prioritize bugs per policy |
| **Unsupported** | Outside the support scope | Fail-fast or warn clearly; do not create expectations |
| **Untested/unknown** | Insufficient evidence to classify | Must not be assumed to be supported |
| **Deprecated** | Supported for a limited time and scheduled for removal | Publish transition timeline and migration path |

**Note:** the tier names are **a suggested convention for a project**, not a universal standard from Docker, POSIX, or Microsoft. An organization needs to choose consistent definitions, SLA expectations, and exception-handling procedures.

### 3.1. Support Conditions Must Be Measurable

Do not write "modern Linux"; write a concrete condition, for example:

> "Linux x86_64, Bash 5.x, UTF-8 locale; running non-interactively under an unprivileged user; GNU coreutils present; nightly CI pipeline and smoke tests on every release."

However, writing that is only meaningful when **real CI** tests that exact configuration and the release policy actually enforces it. For PowerShell, state the minimum/exact version, OS, and module dependencies.

### 3.2. "Unsupported" Also Needs to Specify How It Is Handled

A script can **check the version** and return a message:

```text
Unsupported shell runtime: expected Bash >= 4, found Bash 3.2
Exit status: nonzero
Suggested action: use the POSIX fallback or a supported Bash package
```

That is an illustrative example. Actual conditions must be based on the features used: if the script only needs POSIX sh, do not arbitrarily force users to upgrade to Bash 4.

## 4. Start from the Tool's Contract, Not from an OS Table

Before writing a matrix with hundreds of cells, describe a valid invocation:

```text
Input:
  --source  <readable file path>
  --output  <writable result file path>
  --mode    csv | json

Behavior:
  processes the file without requiring interactive user input
  does not execute command strings constructed from input data
  does not write outside the authorized output path

Outputs:
  stdout  = schema-valid JSON on success
  stderr  = diagnostics, containing no secrets
  exit 0  = success
  exit !=0 = error or specified business condition

Environment:
  cwd may be arbitrary
  stdin may be EOF, with no TTY
  PATH/toolchain and locale are defined
  has a timeout, cancels/cleans up child processes per policy
```

If the requirements above are unclear, a row saying "Linux x86_64: pass" **cannot explain what passed**. The matrix needs to link each platform to the same test suite and postconditions.

### 4.1. An 8-Step Process for Building the Matrix

1. **Scope the product:** a single script, CLI, shell library, or an entire workflow? Which features need support?
2. **Write the contract:** inputs, outputs, exit codes, side effects, timeout, permissions, and dependencies.
3. **List environment dimensions:** OS, architecture, shell, version, toolchain, filesystem, scheduler, locale, etc.
4. **Rank risks:** which dimensions directly change the semantics of the contract?
5. **Select representative cells:** baseline, boundaries, known incompatibilities, high-risk combinations.
6. **Assign support tiers and owners:** promising support without an owner/tests is an unverifiable commitment.
7. **Run the same test contract:** automatically where appropriate, and manually with recorded evidence where no runner exists yet.
8. **Update per release:** check for regressions, add support for new versions, handle deprecations, and track exceptions.

### 4.2. Minimum Information Set for a Cell

| Field | Meaning |
|---|---|
| ID | Stable key to link tests/reports/releases |
| OS / version / architecture | Target operating system, version, and CPU |
| Shell / version / mode | Interpreter, version, interactive/noninteractive |
| Runner context | Host, container, WSL, remote, scheduler |
| Utility profile | GNU/BSD/BusyBox/native Windows; critical versions |
| Locale/encoding/filesystem | Values or constraints that have an impact |
| Support tier | Current commitment |
| Required tests | Smoke/contract/security test suites |
| Last evidence | CI run or test record with version/timestamp |
| Known issues | Limitations and official workarounds |
| Owner / review date | Managing person/team and review schedule |

There is no need to repeat every constant detail in every row if there is a shared **baseline profile** with clearly documented overrides. However, the documentation must allow someone else to reconstruct **a complete cell**, rather than guessing hidden assumptions.

## 5. Select Test Dimensions by Risk Instead of an Infinite Cartesian Product

Suppose there are 3 OSes × 3 CPU architectures × 4 shells × 3 shell versions × 2 execution modes × 3 locale profiles × 3 filesystem profiles, that is:

\[
3 \times 3 \times 4 \times 3 \times 2 \times 3 \times 3 = 648\ \text{combinations}.
\]

In practice, **many cells are invalid** (CMD does not run natively on Linux; `/bin/sh` is not the default Windows shell). The remaining cells do not all need the exact same set of tests either.

### 5.1. Categorizing Dimensions

- **Must differ:** shell/parser (POSIX sh, Bash, PowerShell, CMD), Windows vs POSIX path/process semantics, local vs remote identity.
- **Can share a profile:** Linux distros with the same libc/toolchain, though they must be split when GNU vs BusyBox utilities or a different libc has an impact.
- **Boundary cases:** lowest supported shell version, oldest OS release, ARM CPU when native binaries exist.
- **Cross-cutting:** Unicode/whitespace, closed stdin, large stderr, unprivileged paths, timezone, exit codes; these should be run across multiple representatives in the test suite.
- **Scope-dependent:** WSL, macOS, PowerShell on Linux, Windows Server Core, Alpine containers; include only when the product truly commits to them or needs to verify specific risks.

### 5.2. Pairwise Is a Sampling Technique, Not a Proof of Correctness

**Pairwise testing** tries to ensure pairs of parameter values appear together in one or more valid test cases. This approach reduces the number of combinations, but is **not** sufficient when a bug depends simultaneously on three conditions (e.g., Windows + CMD + filenames containing `!` when delayed expansion is enabled), or when a single platform has unique behavior.

Therefore, you need to supplement it with:

1. One **full baseline** for each supported shell family.
2. High-risk pairs/combinations.
3. Cases that have previously caused regressions.
4. Security/permission tests for privileged or networked workflows.
5. End-to-end testing on the actual deployment platform before release.

### 5.3. Tiering Testing Costs

| Layer | When it runs | Scope |
|---|---|---|
| **Fast lint/static** | Every commit | ShellCheck for applicable shells, parser/syntax, schema, style |
| **Unit/contract** | Every PR | Input/quote/error mappings, mock external dependencies |
| **Representative matrix** | Every PR/merge | Baseline supported platforms |
| **Extended matrix** | Nightly/periodic | Less common OS/versions/architectures, locale/filesystem variants |
| **Release qualification** | Before release | Officially committed cells and required integration tests |
| **Manual/hardware** | Scheduled or on specific changes | Environments without automated runners, privileges/services/drivers |

If a **Supported** cell is only tested manually, record its cadence, evidence, and owner. Do not mark it "passed" when the latest run is stale or did not test the current version.

## 6. A Manageable Sample Matrix

Suppose the product is a log-processing CLI with two implementations: `job.sh` written in POSIX sh and `job.ps1` for PowerShell. The test contract is the same, though the script syntax differs and output may need normalization.

| ID | OS / architecture | Runtime shell | Execution mode | Tier | Expected tests |
|---|---|---|---|---|---|
| LNX-SH-A | Linux x86_64 | POSIX-compatible `/bin/sh` | CI noninteractive | Supported | Contract + error + UTF-8 |
| LNX-SH-B | Linux arm64 | POSIX sh | Container noninteractive | Supported with constraints | Contract + native dependency check |
| LNX-BASH | Linux x86_64 | Bash 5.x | cron/service | Supported | Contract + signal/timeout |
| MAC-SH | macOS arm64 | `/bin/sh` | Local batch | Best effort | Smoke + BSD utility variance |
| WIN-PS7 | Windows x64 | PowerShell 7.x | CI / Scheduled Task | Supported | Contract + Unicode + native args |
| WIN-PS51 | Windows x64 | Windows PowerShell 5.1 | Scheduled Task | Supported with constraints | Encoding/quote compatibility |
| WIN-CMD | Windows x64 | CMD batch wrapper | Batch | Unsupported | Corresponding invocation errors out / documented |
| WSL-BASH | WSL2 Linux x86_64 on Windows | Bash | Noninteractive | Best effort | Mount/path/interoperability |
| ALPINE-SH | Linux container | BusyBox ash (`/bin/sh`) | Container | Untested | Needs utility flag tests before tier upgrade |

**This is purely an example matrix**, not a claim that any real product or organization supports these cells. The team must replace OS releases, shell versions, and evidence with actual measured data. For example, "POSIX-compatible" must be verified against the feature set used by the script; simply reading the name `sh` is not enough.

### 6.1. Distinguish "Where the App Runs" from "Which Shell Runs the Script"

If the host application invokes an executable directly, the host shell may be irrelevant to argv parsing; yet it still matters when a CI step is written with `run: |` under Bash/PowerShell. If an installation pipeline uses `curl | sh`, the shell *once again* becomes a critical component.

Define the matrix around the **product's actual entrypoints**, not around whichever terminal the developer happens to have open while experimenting.

### 6.2. Conditionally Supported Cells Must Have Specific Conditions

Do not write a vague "Windows PowerShell 5.1: limited". A clearer example:

> "Supports UTF-8 text file operations in authorized NTFS directories; does not support native arguments containing empty strings when passed through legacy wrapper X; CI includes fixtures testing Unicode paths and quotes, and other wrappers must select PowerShell 7."

A limitation needs **inputs to reproduce it**, a way to detect it, a workaround or clear failure message, and a migration plan if needed.

## 7. Collecting Environment Information with Read-Only Tools

Before promoting a cell to `Supported`, collect evidence on the **actual runner**, not just expected image specs or host documentation.

### 7.1. In a POSIX-Like Shell on Unix

```sh
printf 'OS/kernel: '; uname -s
printf 'Kernel release: '; uname -r
printf 'Architecture: '; uname -m
printf 'Current directory: '; pwd
printf 'PATH: %s\n' "$PATH"
printf 'Locale: %s\n' "${LC_ALL-${LANG-}}"

if command -v grep >/dev/null 2>&1; then
    printf 'grep is resolvable\n'
else
    printf 'grep is missing\n' >&2
fi
```

This example assumes `uname`, `printf`, and `grep` exist if the lookup succeeds. A minimal container may lack `uname`, and `uname -m` reports the architecture presented by the kernel/process view, which is **not always the selected artifact architecture** when running under emulation or multi-arch builds.

`/etc/os-release` is a common source of distro information on Linux, though it is not guaranteed to exist on every Unix/macOS/container. If reading that file, **parse it safely according to its spec** rather than `eval`-ing untrusted contents.

### 7.2. Bash: Recording Version and Interactive State

```bash
if [[ -z ${BASH_VERSION-} ]]; then
    printf 'This script requires Bash\n' >&2
    exit 64
fi

printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Bash major/minor: %s.%s\n' "${BASH_VERSINFO[0]}" "${BASH_VERSINFO[1]}"

case $- in
  *i*) printf 'interactive=yes\n' ;;
  *)   printf 'interactive=no\n' ;;
esac

if [ -t 0 ]; then
    printf 'stdin_tty=yes\n'
else
    printf 'stdin_tty=no\n'
fi
```

The snippet above is **Bash-only**; `[[ ... ]]` and `BASH_VERSINFO` are not POSIX sh. When identifying the shell inside a `#!/bin/sh` script, do not sneak those features in.

### 7.3. PowerShell: Version and .NET Platform

```powershell
$PSVersionTable | Format-List PSVersion, PSEdition, Platform, OS

[System.Runtime.InteropServices.RuntimeInformation]::OSDescription
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
[System.Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture

Get-Location
Get-Command -Name git -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

`OSDescription`/`OSArchitecture`/`ProcessArchitecture` are .NET properties; their level of detail and availability can differ between Windows PowerShell 5.1/.NET Framework and PowerShell 7/modern .NET. Some fields of `$PSVersionTable` may be empty on certain versions/platforms; record the **actual values** instead of inferring from missing fields.

`Get-Command -All` may list aliases/functions before applications; to find the native executable, filter with `-CommandType Application` and check its path/owner/version. **Do not dump all of `Env:` into CI logs**, because environment variables may contain credentials.

### 7.4. CMD: Minimal Check on Windows

```bat
@echo off
ver
echo PROCESSOR_ARCHITECTURE=%PROCESSOR_ARCHITECTURE%
echo CD=%CD%
where.exe powershell.exe
```

`PROCESSOR_ARCHITECTURE` can describe the **process context** architecture and is affected by WoW64; do not rely solely on this variable to conclude 32/64-bit host OS or binary compatibility. `where.exe` and `ver` provide evidence about the active system, but do not by themselves prove access rights, tool versions, or support policy.

### 7.5. Do Not Use Observed Output as Security Verification

An untrusted process can modify `PATH`, `LANG`, `SHELL`, or variables printed by a script. `command -v` can also point to an executable inside a user-writable directory. Inventory is **diagnostic data**, not a substitute for checking executable integrity, authorization, or execution sandboxes.

### 7.6. Where Should Inventory Be Stored?

A CI report might contain:

```text
matrix_cell: WIN-PS7
runner_image: <pinned image/runner identifier>
os_release: <actual collected result>
process_arch: <actual value>
shell_version: <actual value>
tools: {git: <version>, python: <version>}
locale_encoding: <configuration and test check>
test_suite_revision: <commit>
result: PASS | FAIL | SKIP
artifacts: <appropriately permissioned logs/test reports>
```

This is an illustrative schema. Do not store tokens, passwords, or the entire environment in public artifacts. If a field cannot be collected, record `unknown` with a reason rather than filling it in by guessing.

## 8. POSIX sh Is Not a Stripped-Down Bash

One of the most important axes of the matrix is **the shell language actually executed**, not the operating system.

### 8.1. Familiar-Looking Syntax, Different Contracts

| Feature | POSIX sh | Bash |
|---|---|---|
| `case`, `test`, `while` | Yes | Yes |
| `[ ... ]` | Yes, via `test` | Yes |
| `[[ ... ]]` | **Not part of POSIX** | Yes |
| Bash-style indexed/associative arrays | **No** | Yes, with version constraints |
| `(( expression ))` as a shell arithmetic command | Not part of POSIX command grammar | Yes |
| Arithmetic expansion `$((...))` | Yes | Yes |
| Process substitution `<(...)` | No | Yes |
| `source file` | Non-standard; use `. file` | `source` and `.` |
| `set -o pipefail` | Not guaranteed across all target sh/POSIX versions | Yes in Bash |
| `mapfile`, `readarray` | No | Bash (version-dependent) |
| `BASH_SOURCE`, `BASH_VERSINFO` | No | Yes |

A `#!/bin/sh` script using `[[ ... ]]` may run on a machine where `/bin/sh` happens to be symlinked to Bash, yet fail on Debian/Ubuntu where `/bin/sh` is usually dash or on Alpine where it is usually BusyBox ash.

### 8.2. Choose the Shebang According to the Actual Language

```sh
#!/bin/sh
set -eu
if [ "$#" -ne 1 ]; then
    printf 'Usage: %s FILE\n' "$0" >&2
    exit 64
fi
printf 'Input: %s\n' "$1"
```

This is an example in **basic POSIX sh**; `exit 64` is a convention chosen by the script, not mandated by POSIX for usage errors.

If the script truly requires Bash:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail
values=(red blue)
printf '%s\n' "${values[@]}"
```

`/usr/bin/env bash` locates Bash via `PATH`, which fits some environments, but depends on `PATH` and the presence of `env`. Where security or deployment requires pinning the interpreter, specify the provisioned interpreter path directly. Do not run a Bash script with `sh script.sh`: invoking it that way generally **ignores the shebang** and runs it under the invoked shell.

### 8.3. Bash Version Cannot Be Specified as "Whatever Bash Is Installed"

A feature may exist starting in Bash 4 while being absent in Bash 3.2, which was commonly found as the legacy macOS default. Associative arrays (`declare -A`) are unsuitable if the team commits to supporting Bash 3.2.

**Procedure:** list the Bash-specific features in use; determine the minimum version for each feature from documentation and tests; put the lowest baseline version into CI. Do not test only on the latest Bash release and claim support for all Bash versions.

## 9. GNU, BSD, and BusyBox: Same Utility Names, Different Options

A script can be written in valid POSIX sh and still be **non-portable** because it invokes external utilities with implementation-specific extensions. For example, GNU coreutils, BSD userland on macOS, and BusyBox in Alpine share certain program names, yet options and output can differ.

### 9.1. Matrix of Common Sources of Divergence

| Utility | Common source of divergence | Design approach |
|---|---|---|
| `sed` | `-i` and how the backup suffix is passed | Use a temp file + controlled move, or branch by implementation |
| `date` | GNU `-d` vs BSD `-j -f` and format flags | Use host time APIs or standardize input/output |
| `stat` | GNU `-c` format flags vs BSD `-f` | Use filesystem APIs or a tested adapter |
| `readlink` | `-f` not portable to all BSD/macOS | Use an appropriate algorithm/API when a canonical path is truly needed |
| `grep` | GNU extensions like `-P`, binary/locale behavior | Use a defined subset or pin GNU grep |
| `find` | Predicates/options/action variants | Use only the POSIX subset or test the implementation |
| `xargs` | Empty-input behavior, `-r`, delimiter flags | Handle zero-input explicitly; test filenames with spaces/newlines |
| `sort` | Locale collation, GNU-specific flags | Choose locale/format and test the result |
| `tar` | GNU/BSD/BusyBox options, metadata | Pin the tool; use archive round-trip tests |
| `ps` | Column lists, flags, output | Use process APIs or platform-specific adapters |

**Caution:** this table describes sources of risk; it **does not assert that every version of BSD/GNU/BusyBox lacks every listed option**. Utilities change across releases and distribution build flags; support claims must rest on **the specific tool version**.

### 9.2. Non-Portable Example: In-Place File Editing with sed

```sh
# Common GNU sed may allow:
# sed -i 's/old/new/g' config.txt

# Common BSD sed syntax takes a backup suffix argument:
# sed -i '' 's/old/new/g' config.txt
```

Do not copy either line into a cross-platform script and treat them as strictly equivalent. For critical configuration files, you also need policies for **atomic write/no-overwrite, symlinks, permissions, and backups**, not just `-i` syntax differences.

### 9.3. Check Dependencies by Behavior, Not Just by Name

Instead of only checking:

```sh
command -v sed >/dev/null 2>&1
```

you can perform a non-destructive **feature test**:

```sh
# Operates only on demo stdin without modifying files.
actual=$(printf 'a\n' | sed 's/a/b/') || exit $?
if [ "$actual" != b ]; then
    printf 'sed does not satisfy the required contract\n' >&2
    exit 69
fi
```

A feature test confirms the **required behavior** of the tool being invoked, but does not replace pinning the executable/owner or testing other options. In privileged workflows, resolve binaries from trusted locations rather than trusting whichever `sed` appears on `PATH`.

### 9.4. Locale Can Skew Text Tests

```sh
# Example of locale-dependent sorting order:
printf '%s\n' b A a | sort

# Forcing C-locale ordering where appropriate:
printf '%s\n' b A a | LC_ALL=C sort
```

`LC_ALL=C` is appropriate when byte-oriented behavior is desired in certain tests, but it does not guarantee proper handling of user Unicode text. A product processing Vietnamese text must test normalization, collation, encoding, and whether input is genuinely UTF-8; do not use a locale flag to "cure" every text difference.

## 10. PowerShell: Windows PowerShell 5.1 and PowerShell 7+ Are Two Distinct Environments

PowerShell can run on Windows, Linux, and macOS, yet **sharing `Get-ChildItem` syntax does not mean every command, module, path, and native process works the same way**.

### 10.1. Differences Affecting the Support Matrix

| Topic | Windows PowerShell 5.1 | PowerShell 7+ |
|---|---|---|
| Underlying runtime | .NET Framework on Windows | Cross-platform .NET |
| Common executable | `powershell.exe` | `pwsh` or `pwsh.exe` |
| Platforms | Windows | Windows/Linux/macOS (per supported release) |
| Native argument passing | Legacy behavior | Newer mechanism in modern versions; test per mode |
| Default text encoding | Legacy behavior across many cmdlets/redirections | Differs from 5.1; generally more UTF-8-oriented |
| Module availability | Windows-specific modules may be present | Not all Windows-only modules run by default |
| Platform APIs | Windows Registry, WMI, COM available | OS/module-dependent; not natively portable |

The matrix should not simply state `powershell: true`. It needs version, OS, native toolchain, and dedicated tests for quoting, empty arguments, encoding, and filesystem cases.

### 10.2. Native Arguments Must Be Tested End-to-End

```powershell
$argsForTool = @(
    '--name', 'two words',
    '--empty', '',
    '--quoted', 'a"b',
    '--unicode', 'Tiếng Việt'
)

# Assuming $exe is a trusted executable that prints argv:
# & $exe @argsForTool
```

PowerShell 7.3+ supports `$PSNativeCommandArgumentPassing` with configurable modes, whereas Windows PowerShell 5.1 has legacy quoting behavior. You must test **argv after the native executable parses it**, not just display the array in the PowerShell parent process. `.cmd` targets add another CMD parsing layer even when invoked from PowerShell.

### 10.3. Checking PowerShell Version in Code

```powershell
$minimum = [version]'7.2'
if ($PSVersionTable.PSVersion -lt $minimum) {
    [Console]::Error.WriteLine(
        "Requires PowerShell $minimum or later"
    )
    exit 64
}
```

**Do not arbitrarily choose 7.2 for every project**: this is an example guard. The minimum version must be decided from the APIs/features the product actually uses and the deprecation policy. The guard runs at the start of the script before calling features unsupported by older runtimes, but it cannot catch **parse-time syntax** that an older runtime cannot understand; avoid placing unparseable syntax before the guard if you need a compatibility message.

### 10.4. Cmdlet Names and Aliases Are Not Portable Contracts

PowerShell on Windows may have aliases like `ls`, `cat`, or `where`, yet they are not `/bin/ls`, `/bin/cat`, or `where.exe`. Use full cmdlet names in PowerShell scripts or absolute/verified native executable paths for external programs.

PowerShell invoked with `-NoProfile -NonInteractive` does not load aliases/functions from personal profiles by default. Test automation in this mode rather than only running from the author's interactive terminal.

### 10.5. Streams and Exit Status in PowerShell

In PowerShell, pipelines between cmdlets pass **objects**, whereas native executables typically exchange bytes/text over stdout/stderr. `$?` and `$LASTEXITCODE` are two separate mechanisms; native exit codes must be captured immediately after the command being checked.

```powershell
# Windows example with cmd.exe via ComSpec:
& $env:ComSpec /d /c "exit /b 7"
$code = $LASTEXITCODE
if ($code -ne 0) {
    [Console]::Error.WriteLine("Native command failed: $code")
    exit $code
}
```

This command only illustrates capturing a failure code; **it is not a portable test for PowerShell on Linux**. A `pwsh on Linux` cell needs a different executable/fixture.

## 11. CMD Batch Is Neither PowerShell Nor POSIX sh

A `.cmd` script has its own CMD semantics: `%NAME%` variables, `!NAME!` delayed expansion, metacharacters `&`, `|`, `>`, caret escaping, and command-group parsing rules. It cannot be treated as another implementation of Bash or PowerShell.

### 11.1. Same Intent, Different Syntax

| Goal | POSIX sh | PowerShell | CMD batch |
|---|---|---|---|
| Read environment variable | `$NAME` | `$env:NAME` | `%NAME%` |
| Check file exists | `[ -f "$p" ]` | `Test-Path -LiteralPath $p` | `if exist "path"...` |
| Send diagnostic to stderr | `printf ... >&2` | `[Console]::Error.WriteLine(...)` | `1>&2 echo ...` |
| Capture native exit code | `rc=$?` | `$code=$LASTEXITCODE` | `set "rc=%ERRORLEVEL%"` |
| First script parameter | `$1` | `param(...).` | `%1` |
| Keep env changes inside batch | Shell process scope | Script/function scope | `setlocal/endlocal` |

This is a **conceptual comparison**, not ready-to-copy snippets for every context. Each shell's quoting, path, and error-handling rules require dedicated tests. In particular, `%ERRORLEVEL%` is expanded when CMD parses a command group; do not place status checks inside a block where they reflect stale values.

### 11.2. Test CMD When Inputs Contain Metacharacters

Input names to test include:

```text
my report.txt
data&stats.txt
cost^plan.txt
important!file.txt
name%2026.txt
Tiếng Việt.txt
```

Under certain delayed expansion modes, `!` can still be interpreted even when you double-quote the path. Names containing `%` carry risk across other expansion layers, especially when building command strings and calling `cmd /c`. Therefore, a CMD matrix must include **tests accepting real inputs**, rather than just stating "quoted paths supported".

### 11.3. A Minimal Batch Script Checking Noninteractive Status

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

if "%~1"=="" (
    1>&2 echo Usage: job.cmd INPUT_PATH
    endlocal & exit /b 64
)

if not exist "%~1" (
    1>&2 echo Input not found
    endlocal & exit /b 66
)

echo Input found
endlocal & exit /b 0
```

This sample only demonstrates basic batch control flow and is insufficient to protect against all untrusted filenames containing `%`, `!`, quotes, or special paths. `if exist` is an existence check, not an authorization check or a guarantee that the file will not change between check and use. For tools handling complex inputs, consider a native executable or PowerShell APIs with `-LiteralPath`.

### 11.4. DOSKEY Macros and CMD AutoRun Are Not Supported Dependencies

Macros such as `doskey ll=...` are typically meant for interactive consoles; batch scripts should not depend on macros from a prior session. `cmd /d /c` can reduce AutoRun effects for a new CMD instance, though it does not completely sanitize the environment. The matrix should explicitly state **run from fresh process, no interactive profile**.

## 12. Windows, WSL, Git Bash, MSYS2, Cygwin, and Containers Are Different Profiles

All of them can coexist on the same Windows laptop, yet their process, environment, and filesystem semantics differ. "Bash on Windows" could mean:

- Bash running inside a **WSL Linux distro**, using Linux APIs with its own path interoperability rules.
- **Git for Windows** Bash, built on the MSYS2 runtime and supporting integration with certain Windows executables.
- **MSYS2/Cygwin** Bash, providing a POSIX layer on Windows with its own path/argv translation rules.
- Bash inside a **Linux container** running through an appropriate container backend.
- An SSH session to a **Linux host** from a Windows machine, where the code actually runs on the remote host.

**Do not collapse these profiles into a single "Windows Bash" row.** Record the shell executable, runtime, filesystem mounts, and target native commands.

### 12.1. Path Translation and Newlines

```text
Windows path: C:\Users\Example\file.txt
WSL path:     /mnt/c/Users/Example/file.txt  (common, not guaranteed)
POSIX path:   /home/example/file.txt
```

Do not replace `\` with `/` and assume every Windows path has become a valid Linux path. Drive mappings, UNC shares, symbolic links, and mount points do not have a simple one-to-one mapping in all cases. When WSL path conversion is needed, use the utility/interface provided by WSL in the real environment and test Unicode, space, and network paths.

### 12.2. Process Architecture and Binary Formats

A Linux ELF binary does not become a Windows PE executable simply by running a shell named Bash. Similarly, cross-platform `pwsh` does not make a Windows-only native module run on Linux. If an application depends on binaries, the matrix must record **the exact OS ABI, architecture, and runtime dependencies** of the executable, not just the shell.

### 12.3. Filesystem Permissions Are Not Bit-for-Bit Portable

`chmod 700` has Unix/POSIX-like semantics, whereas Windows NTFS DACLs and UAC access tokens follow a different model. Under WSL with DrvFs mounts, displayed POSIX mode bits also depend on mount options/metadata and the actual Windows ACLs. Do not make authorization decisions solely from `ls -l` output when the path resides on a Windows mount or network share.

### 12.4. Remote Sessions Do Not Guarantee Interactive Terminal Profiles

`ssh server command` can execute a command in a non-interactive shell/session with a different PATH/profile than an interactive SSH login. `ssh -T` disables pseudo-terminal allocation; stdout/stderr/exit codes must be collected properly, and host keys must be verified per policy. The matrix should include at least one **remote/headless** test case if that is an official deployment path.

## 13. Cross-Platform Test Contract: One Goal, Multiple Implementations

A useful matrix does not merely ask "did the script exit 0?", but uses a **shared set of requirements** to verify that Bash, PowerShell, and CMD accomplish the same business logic correctly.

### 13.1. Example Contract for a Report-Filtering Tool

Assume a CLI named `report-filter`:

```text
Inputs:
  input path, literal search pattern, output format json/csv

Positive case:
  input has two matching lines -> returns match count = 2

Expected behavior:
  supports paths with spaces and Vietnamese characters per published encoding
  never prompts interactively
  never prints logs to stdout when stdout must be JSON
  never resolves commands via prior-session aliases
  never writes outside the authorized output directory

Negative cases:
  missing input -> nonzero + diagnostic
  permission denied -> nonzero, does not auto-sudo/elevate
  missing dependency -> fail-fast with message
  stdin EOF -> does not hang
  SIGTERM/cancel -> leaves no runaway child processes
```

Each implementation must produce results conforming to the **schema and semantics**. If a platform cannot guarantee Unicode filenames or atomic renames, explicitly mark that limitation rather than ignoring the test.

### 13.2. A Reusable Test Set

| Test ID | Input/condition | What to verify |
|---|---|---|
| ARG-001 | Normal arguments | Argument count and values are exact |
| ARG-002 | Path with spaces, tabs if supported | Arguments are not split unexpectedly |
| ARG-003 | Empty argument | Semantics match target CLI |
| ARG-004 | Embedded quotes | Not added/stripped by parser outside contract |
| ARG-005 | Data starting with `-` | Not treated as an unintended option |
| ARG-006 | Shell metacharacters | Does not turn into command injection |
| FS-001 | Unicode path | Reads/writes the right file per encoding/OS |
| FS-002 | Missing file | Nonzero, clear message |
| FS-003 | Unauthorized file | Nonzero, does not alter ACLs |
| FS-004 | Symlink/mount | Does not escape authorization scope |
| TXT-001 | CRLF/LF | Normalized per contract or reported unsupported |
| TXT-002 | UTF-8/BOM | Produces no corrupted characters in output |
| ENV-001 | Minimal PATH | Dependencies resolved properly or fail clearly |
| ENV-002 | Different locales | Machine-readable output remains stable |
| PROC-001 | stdin EOF, no TTY | Does not wait for prompt |
| PROC-002 | Native command nonzero | Does not report a false pass |
| PROC-003 | Pipeline producer fails | Failure is not masked by final stage |
| PROC-004 | Large stderr output | Does not deadlock |
| PROC-005 | Timeout/cancel | Process and descendants cleaned up per policy |
| SEC-001 | Standard user | Requires no elevated privileges beyond contract |
| SEC-002 | Untrusted input | Never evals or runs user-selected executables |

### 13.3. Normalize Test Inputs, Do Not Normalize Away Failures

A test may normalize **output newlines** if the contract permits LF/CRLF variation. However, it must never strip all whitespace and ignore broken argument splitting. Path separators can be normalized when comparing logical paths, without masking code accessing **the wrong file**. Choose normalization based on business requirements, not on the easiest way to make tests green.

## 14. Quoting and Argument Boundaries: The Most Critical Test

Portability bugs frequently appear when the **shell parser converts command text into arguments**. POSIX systems, PowerShell, CMD, and Windows native executables each have their own rules.

### 14.1. Separate Data from Code When Invoking Directly

In Python:

```python
import subprocess

# For Unix environments with the executable at a trusted path.
subprocess.run(
    ["/usr/bin/grep", "-F", "--", "a b", "/data/my report.txt"],
    check=False,
    timeout=10,
)
```

The argument list keeps `a b` and `/data/my report.txt` as two distinct values without sending them through a shell. Even so, `grep` must support the options used, and the file path must be authorized.

### 14.2. Do Not Use `eval` to "Fix" Quoting

```sh
# Do not use with inputs from untrusted requests/files:
# cmd="grep -F $pattern $filename"
# eval "$cmd"
```

`eval`, PowerShell `Invoke-Expression`, and `cmd /c` with command strings concatenated from inputs can all turn **data into code**. A security matrix must test characters such as `;`, `&`, `|`, `$()`, quotes, and newlines for each parser.

### 14.3. Inspect the Actual Native argv Received on Windows

On Windows, process creation APIs often receive a command-line string, and the **target program** splits arguments using its own runtime/parser. Consequently, an argument array in a .NET/Python/PowerShell parent does not prove the child receives an empty argument or embedded quote intact.

An argv-printing fixture should produce output such as:

```json
{
  "argc": 5,
  "args": ["", "two words", "a\"b", "Tiếng Việt", "-optionlike"]
}
```

**This is an output template**, not the result of an executed test. Compare element counts and each byte/code point against the contract under the actual PowerShell version and target executable. `.cmd` batch wrappers must have a separate test row due to the additional CMD parsing layer.

### 14.4. Option Injection Does Not Vanish When You Remove the Shell

A filename like `--output=/unsafe/path` passed as **a single intact argument** can still be interpreted as an option by the target program. For tools supporting `--`, use it to separate options from operands; otherwise, design input validation/argument placement for that specific tool. **An argv array is not automatically a sandbox.**

### 14.5. Pass Criteria Must Touch Real Data

A test running `echo "hello world"` does not prove a script handles paths with spaces, because `echo` may be a builtin and parsers receive strings differently. Tests need demo files with tricky names, expected hashes/contents, and post-checks verifying that **the exact intended file** was processed and no extra files were touched.

## 15. Encoding, Newlines, Locale, and Timezone

Portability is not just "whether a command runs"; the same data can be interpreted differently due to encoding and locale.

### 15.1. LF, CRLF, BOM, and Text File Encoding

| Test case | Common problem | Expected behavior to define |
|---|---|---|
| Shell script with CRLF | Unix shebang may include `\r`, corrupting interpreter path | Repo enforces line endings for scripts |
| CRLF/LF text input | Regex, line splitting, and hashes differ | Normalize or preserve, per contract |
| UTF-8 with BOM | Tool may treat BOM as part of data | Supported or stripped per rule |
| UTF-16LE text | Cmdlets/utilities misread if assuming UTF-8 | Select encoding explicitly or fail clearly |
| Legacy code page | Filenames and stdout on Windows may get garbled | Test end-to-end against real toolchain |
| Unicode normalization | Two visually identical strings have different code points | Clear matching/normalization contract |

In a Linux shebang, a trailing carriage return byte `\r` on `#!/bin/bash\r` can cause the kernel/interpreter to look up the wrong path, leading to "bad interpreter" or similar errors. Do not conclude every CRLF file fails identically; invoking an interpreter explicitly via `bash script.sh` behaves differently from shebang execution, though CR characters can still affect the script body.

### 15.2. Test with Byte-Verified Fixture Files

Store fixtures or generate them inside the test harness:

```text
ascii-lf.txt
ascii-crlf.txt
utf8-nfc.txt
utf8-nfd.txt
utf8-bom.txt
utf16le.txt
binary-data.bin
```

Each fixture should document its encoding/byte checksum and expected outcome, not merely "the file looks fine in an editor". Do not assume PowerShell's default `Out-File` produces identical bytes across versions; Windows PowerShell 5.1 and PowerShell 7 have different default encodings.

### 15.3. Locale and Sorting

`sort`, `grep`, pattern ranges, case conversion, and number/date formatters can be affected by locale. If output is machine-parsed, choose a format like JSON or ISO 8601 with explicit timezone and configuration. If the workload processes Vietnamese text, test real Unicode rather than forcing `LC_ALL=C` everywhere.

### 15.4. Timezone and DST

A job scheduled at `02:30` local time can hit a repeated or nonexistent timestamp during DST transitions in some regions. Cron, Task Scheduler, and CI providers also have distinct timezone semantics. The support matrix for schedulers should include timezone policy, UTC timestamps, deadlines, and DST-transition tests when relevant.

### 15.5. Do Not Use Terminal Display as Encoding Proof

Terminal fonts, code pages, and rendering can display a string differently from the actual bytes of stdout/files. Tests must inspect raw bytes/code points or schema-parsed data; seeing "Tiếng Việt" rendered nicely on screen does not prove Unicode paths work at the filesystem layer.

## 16. Filesystem: Case Sensitivity, Symlinks, ACLs, and Mount Semantics

A script running fine on ext4 can fail on NTFS, APFS, or network filesystems. The support matrix must reflect **required filesystem behavior**, not just OS names.

### 16.1. Case Sensitivity and Case Preservation

Some volumes/filesystems distinguish `Config.json` and `config.json`, while others do not. macOS often installs with a case-insensitive filesystem by default, yet supports case-sensitive configurations; NTFS has its own semantics and per-directory configuration. Do not assume "macOS is always insensitive" or "Windows never supports case-sensitive names".

If an app requires two files in the same directory differing only by case, that is a **critical limitation**. Test on the actual volume type used, including container bind mounts from the host.

### 16.2. Permission Bits vs ACLs

On Unix, mode bits, ACLs, owner/group, umask, and mount options govern permissions. On Windows, NTFS DACLs, token groups, integrity levels, and share permissions determine effective access. WSL DrvFs adds its own mapping layer.

A file on Linux may need `chmod +x` (execute bit) to run via `./script.sh`; however, invoking `sh script.sh` has different semantics, and Windows PowerShell `.ps1` scripts are governed by execution policy, authorization, and host rules. **Do not treat `chmod` as equivalent to Windows ACLs or execution policies.**

### 16.3. Symlinks, Canonical Paths, and TOCTOU

`realpath` and `readlink -f` do not share the same availability or flags across all Unix systems. Windows has symlinks, junctions, and reparse points. If a workflow relies on canonicalization to confine input paths, you must test:

- Symlinks pointing outside the allowed directory.
- Directories swapped between validation and open.
- Paths containing `..`, Unicode, spaces, and trailing separators.
- Network shares/mounts being disconnected or changing permissions.
- Case normalization and path-prefix checks.

**String-based path checks do not replace real filesystem access checks.** For sensitive operations, use APIs supporting file descriptors/handles along with appropriate no-follow/no-overwrite policies.

### 16.4. Atomic Operations and Filesystem Boundaries

Rename/move may guarantee atomicity **within a single filesystem**, yet fail to do so across devices or over network volumes. `mv` can fall back to copy/delete in some situations, and Windows/NTFS APIs have their own semantics.

When the contract requires "no partial output", the matrix must test against the **actual deployment storage type**, especially NFS/SMB/mounted volumes. Do not test only on the CI runner's local filesystem and assume every remote share is safe.

### 16.5. Path Length, Separators, and Valid Names

Windows enforces reserved names, path prefixes, and limits depending on API/configuration; Unix forbids NUL bytes and uses `/` as separator. Backslash `\` is normally a separator/path character on Windows, yet can be a valid filename character on POSIX.

The matrix should include boundary tests for long paths, names with spaces/tabs/Unicode, leading `-` in filenames, and case-colliding names where applicable. Never ask users to rename valid files just to work around quoting bugs in a script.

## 17. Processes, Pipelines, Signals, and Exit Status Across OSes

A shell script may pass the "happy path" yet fail when cancelled, facing a closed pipe, hanging child processes, or voluminous diagnostics.

### 17.1. Exit Code of a Command vs a Pipeline

In POSIX sh and default Bash, pipeline status normally reflects **the last command**, rather than aggregating all stages. Bash provides `pipefail` and the `PIPESTATUS` array; do not assume POSIX sh or CMD has those facilities.

```bash
# Bash:
set -o pipefail
producer | consumer
rc=$?
printf 'Pipeline status: %s\n' "$rc"
```

This code snippet assumes `producer`/`consumer` exist; it is not a standalone runnable command. If `producer` returns 1 meaning "no matches found", `pipefail` can cause the pipeline to exit nonzero even when `consumer` produces valid output. Contract tests must **classify codes per program**, rather than applying a blanket `exit != 0` rule.

### 17.2. Native Commands in PowerShell

`$LASTEXITCODE` captures the native exit code when calling external programs, while `$?` reflects the success state of the most recent pipeline/command. In PowerShell 7 and under settings like `$PSNativeCommandUseErrorActionPreference`, error-reporting behavior can vary across versions. Test native fixtures returning 0, 1, and 7 to verify actual wrapper behavior.

### 17.3. Process Groups/Trees and Cancellation

On POSIX, signals, process groups, and sessions have their own semantics; on Windows, Job Objects, console control events, and process creation flags serve partially analogous purposes **without using the same APIs**. Shell job control with a TTY also behaves differently from headless runs.

A tool invoked via `sh -c` may spawn a shell process in addition to the application process. If the parent kills only the shell PID, descendants may keep running. The matrix should include a "cancellation with grandchildren" test case on supported OSes/runtimes and verify postconditions instead of assuming `kill(pid)` stops the whole job.

### 17.4. Stdout and Stderr Are Separate Streams

If a parent redirects both channels into pipes and reads stdout to EOF before reading stderr, the child can block if the stderr pipe buffer fills up. Test `PROC-004` should include a fixture generating enough output to verify **concurrent draining** and max-buffer policies.

Never merge stderr into stdout when stdout carries machine-readable JSON/CSV. In PowerShell, native pipeline/encoding behavior also changes across versions; check bytes/objects against the contract.

### 17.5. No TTY and Input EOF

A CLI may automatically display prompts, pagers, or ANSI colors when it detects a terminal. In cron/CI, stdin may be closed and no PTY allocated. Test under a **noninteractive** runner and verify the program fails clearly on missing input rather than hanging for a password or Enter key.

### 17.6. Return Code Does Not Equal Postcondition

A command returning 0 does not automatically prove output was durably written or a remote service reached readiness. Verify actual artifacts, checksums, health endpoints, or transaction state. A release matrix can include **postcondition tests** alongside exit status checks.

## 18. Headless Environments, Profiles, and Hidden Dependencies

Many discrepancies between "my machine" and a runner stem from session state rather than the OS itself.

### 18.1. Interactive Bash and Cron Are Not Identical

Interactive Bash may load `~/.bashrc`, aliases, functions, and PATH entries from version managers; cron does not necessarily load any of those. `BASH_ENV` can affect noninteractive Bash when set. Do not work around this with `source ~/.bashrc` inside privileged jobs: that runs arbitrary customizable code with potential side effects.

### 18.2. PowerShell Profiles and Task Scheduler

`pwsh -NoProfile -NonInteractive -File job.ps1` removes profile dependencies and unwanted prompts, yet does not automatically set cwd, permissions, module versions, or environment variables. In Task Scheduler, the `Start in` field (working directory) and the task principal must be documented in the matrix.

### 18.3. CMD AutoRun and DOSKEY

`cmd /d /c` disables AutoRun for that CMD invocation; DOSKEY macros are for interactive consoles and must not be batch dependencies. That still does not clear environment variables, PATH, registry policies, or process privileges.

### 18.4. Remote SSH, Docker, and Kubernetes

A non-interactive SSH command, a Docker container launched from an image, and a Kubernetes Pod each have a different process context from the host terminal. When testing, collect metadata **on the execution target**, not merely from the machine issuing the command. If CI uses Linux containers on a Windows host, the matrix ID must specify the target OS/shell inside the container.

### 18.5. Dependency Preflight

A script should verify the **actual programs** it needs (version/capability/path) before performing operations with side effects. However:

```sh
command -v git >/dev/null 2>&1
```

only indicates that the name `git` resolves in the shell; it does not prove the executable has permissions or the right version. For privileged actions, use allowlisted paths and check ownership/permissions per policy. For version-sensitive binaries, run a **feature/version test** with expected output rather than just checking command existence.

## 19. Storing the Matrix as Structured, Reviewable Data

Markdown helps human readers understand commitments, while a structured dataset serving as the source of truth lets CI and release automation enforce and cross-check them. For larger systems, you can declare matrix cell definitions in YAML/JSON and generate documentation tables from the same data.

### 19.1. A Hypothetical YAML Example

```yaml
schema_version: 1
product: "report-filter-cli"
contract_suite: "shell-contract-v3"
review_cycle: "per-release"

profiles:
  linux_posix:
    os_family: linux
    shell: /bin/sh
    launch: noninteractive
    locale_policy: utf8
    utilities: posix_subset
  windows_ps:
    os_family: windows
    shell: pwsh
    launch: noninteractive_no_profile
    encoding_policy: utf8

cells:
  - id: LNX-SH-A
    profile: linux_posix
    architecture: x86_64
    os_release: "Ubuntu 24.04 LTS"
    support: supported
    tests: [smoke, contract, negative]
    owner: runtime-team
  - id: WIN-PS7
    profile: windows_ps
    architecture: x64
    os_release: "Windows Server 2022"
    shell_version_range: ">=7.3,<8.0"
    support: supported
    tests: [smoke, contract, unicode_paths, native_argv]
    owner: runtime-team
  - id: ALPINE-SH
    profile: linux_posix
    architecture: x86_64
    userland: busybox
    support: untested
    tests: [smoke, utility_compatibility]
    owner: runtime-team
```

This is an **illustrative schema**, not a configuration file automatically understood by a CI system. The release names in the example **do not imply any real project currently supports them**; teams must substitute releases matching their actual scope and test evidence. Version ranges and identifiers require schema/parser validation if used to drive tests.

### 19.2. Separate "Support Claims" from "Test Results"

Do not put `last_result: pass` inside the policy YAML and forget to update it. Instead:

- The **policy file** stores support tiers, OS/runtime constraints, required tests, owners, and rationale.
- **Test results** are generated by CI on every run, containing commit, build ID, environment fingerprint, timestamp, pass/fail/skip, and artifacts.
- The **release report** reconciles the policy against the latest test results for the exact release candidate.

A cell remains `support: supported` when a test fails, while the release status becomes **BLOCKED/FAILED** rather than quietly changing the support tier to push a release through.

### 19.3. Validate the Schema and Allowed Values

Check at least the following:

1. No duplicate `id`s; every ID maps to a well-defined environment.
2. No missing shell/OS/version when tier is Supported.
3. No Unsupported cell accidentally marked as a required release gate.
4. Every required test has an implementation or an approved exception.
5. Every cell has an owner and review schedule.
6. Placeholder/`unknown` fields cannot appear as real values in public support statements.
7. CI result rows match the policy's IDs; CI must never report pass under a different profile.

### 19.4. Never Put Secrets in the Support Matrix

The matrix can state `secret_provider: vault` or `auth_mode: workload-identity`, but must never include tokens/passwords, private URLs with embedded credentials, or sensitive file contents. CI artifacts and reports must redact these fields, even if an `env` command accidentally prints them.

## 20. From Matrix to CI: Testing the Right Shell in the Right Environment

A real test matrix has two goals: **routing code to the right host/runner** and **invoking the right interpreter/entrypoint**. Changing one without the other can produce false greens.

### 20.1. Example CI Workflow with Two Shell Families

```yaml
# GitHub Actions illustration. tests/* files must exist in the repo;
# runner labels and action versions must be pinned/reviewed per policy.
name: Shell portability contracts
on: [push, pull_request]

jobs:
  posix-shell:
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-24.04, macos-15]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - name: Test POSIX sh implementation
        shell: bash
        run: |
          sh ./tests/contract-posix.sh

  powershell:
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-24.04, windows-2022]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - name: Test PowerShell implementation
        shell: pwsh
        run: |
          & ./tests/contract-pwsh.ps1
```

**Important clarifications:**

- The snippet above is only an **example**, with no guarantee that those runner labels or action versions remain available from the provider when you use it. Verify against your actual CI provider.
- `shell: bash` is the shell running the **CI step**, whereas `sh ./tests/contract-posix.sh` explicitly chooses the **target shell under test**. Do not confuse the two layers.
- The PowerShell job uses `shell: pwsh` to run the PowerShell tests, which may require setting up `pwsh` on self-hosted runners where it is not preinstalled.
- Additional Windows PowerShell 5.1/CMD/WSL/container jobs are required if the policy commits to them; this sample does not automatically test them.
- In production, CI actions can be pinned by **full commit SHA**, with workflow permissions/secrets and runner images tightly controlled; `actions/checkout@v4` is used here for readability.

### 20.2. Running the Latest Bash Does Not Test the Oldest Bash

If the support policy includes Bash 3.2 or PowerShell 5.1, modern runners defaulting to Bash 5.x/PowerShell 7.x are **not enough**. You must install/pin the required runtime version, use corresponding test runners/containers, or maintain a manual environment with recorded evidence. Cases that cannot be automated must be marked `manual-required` with an owner and cadence.

### 20.3. Compare CI Environment Fingerprints

In each cell, collect at least OS release, process architecture, interpreter version, relevant utility versions, locale/encoding, filesystem profile, and test suite revision. Never hard-code "ubuntu-latest must be Ubuntu X" in reports. Runner tags/images can be updated without changing workflow code.

### 20.4. Matrix Expansion Is a Test Strategy, Not a Support Policy

Do not treat the CI workflow list as the sole source of "what is supported". CI might temporarily skip a cell due to a runner outage; that **does not erase the product commitment**. Conversely, CI might run an exploratory profile that is not officially supported yet.

### 20.5. Gating and Flaky Tests

For supported cells:

- A real failure in a required test must **block the release** or have a reviewed, time-bound exception.
- A runner/network outage has status **INCONCLUSIVE**, not PASS.
- Flaky tests are investigated and tracked for fixing; never retry indefinitely and cherry-pick a green run.
- Any skip must state a clear reason; never turn skipped tests into an "all passed" summary.
- If a cell is tested only nightly, the release report must link to evidence still valid under policy.

## 21. Writing a Test Harness That Verifies Behavior, Not Just Prints Versions

A CI step running `bash --version` proves Bash is present, not that the script works. A test harness must construct deliberate inputs, invoke the target script with defined environment and arguments, capture stdout/stderr/status, and verify **postconditions**.

### 21.1. POSIX sh Harness Example

Assume the repository contains `scripts/count-lines.sh` accepting `INPUT_FILE LITERAL_PATTERN`, printing the **matching line count** to stdout, returning 0 on valid processing (even with zero matches), and returning nonzero with a diagnostic on stderr upon error.

```sh
#!/bin/sh
set -eu

# TEST_ROOT is an isolated, writable workspace provided by the runner.
: "${TEST_ROOT:?TEST_ROOT is required}"
: "${SCRIPT_PATH:?SCRIPT_PATH is required}"

input="$TEST_ROOT/my report.txt"
printf 'READY\nskip\nREADY\n' > "$input"

if result=$(sh "$SCRIPT_PATH" "$input" READY); then
    :
else
    rc=$?
    printf 'FAIL: count-lines exited %s\n' "$rc" >&2
    exit 1
fi

if [ "$result" != 2 ]; then
    printf 'FAIL: expected 2, got %s\n' "$result" >&2
    exit 1
fi

printf 'PASS: literal match with space in path\n'
```

**Design notes:** the harness receives a runner-managed `TEST_ROOT` and **does not create or delete arbitrary directories** from input. Exit status is captured immediately in the `else` branch. This test does not yet verify Unicode/CRLF bytes or security; those require dedicated fixtures. If `count-lines.sh` is Bash-specific, do not invoke it with `sh` as a POSIX test; here the actual implementation is assumed to be POSIX sh.

### 21.2. Adding a Negative Test Without Breaking the Environment

```sh
#!/bin/sh
set -eu
: "${TEST_ROOT:?}"
: "${SCRIPT_PATH:?}"

missing="$TEST_ROOT/does-not-exist.txt"

if sh "$SCRIPT_PATH" "$missing" READY >/dev/null 2>&1; then
    printf 'FAIL: missing input incorrectly accepted\n' >&2
    exit 1
fi

printf 'PASS: missing input rejected\n'
```

This snippet only verifies **nonzero** exit, not a specific error code or message. In real tests, capture stderr and match it against a schema with path normalization, without stripping away all error details. Permission tests require an isolated environment and pre-provisioned identities/ACLs, not running `chmod 000` on a shared host and leaving unreadable files behind.

### 21.3. PowerShell 7 Harness Example

```powershell
param(
    [string]$TestRoot,
    [string]$ScriptPath
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($TestRoot) -or
    [string]::IsNullOrWhiteSpace($ScriptPath)) {
    throw 'TestRoot and ScriptPath are required'
}

$inputPath = Join-Path -Path $TestRoot -ChildPath 'my report.txt'
[System.IO.File]::WriteAllText(
    $inputPath,
    ('READY' + [char]10 + 'other' + [char]10 + 'READY' + [char]10),
    ([System.Text.UTF8Encoding]::new($false))
)

# Launch a fresh PowerShell 7 process to verify end-to-end exit code.
$output = & pwsh -NoProfile -NonInteractive -File $ScriptPath `
    -InputFile $inputPath -Pattern READY
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0 -or [string]::Join('', $output) -ne '2') {
    throw "FAIL: exit=$exitCode output=$output"
}

Write-Output 'PASS: PowerShell count-lines contract'
```

This sample assumes the runner has the right `pwsh` version, the target script has matching CLI parameters, and `TestRoot` is an already created writable directory. It tests **a single case** and does not yet cover bounded stderr, timeout, or cancellation. To test Windows PowerShell 5.1, create a separate job invoking `powershell.exe` on Windows with matching fixtures instead of claiming PowerShell 7 runs are enough.

### 21.4. Do Not Let the Harness Accidentally Run the Wrong Target Shell

Separate three layers:

- **Orchestrator:** CI workflow and step shell (could be Bash or PowerShell).
- **Target interpreter:** `sh`, Bash, `pwsh`, `powershell.exe`, CMD.
- **Workload under test:** the project's real script or CLI.

In the GitHub Actions example above, `shell: bash` is the **CI step** shell, while `sh ./tests/contract-posix.sh` explicitly selects the **target shell being tested**. Do not take the step shell choice as evidence of the target script's interpreter.

### 21.5. Capture the Target Program's Exit Code, Not the Logging Command's

```sh
# Anti-pattern if you need the real exit code of ./job.sh:
./job.sh | tee job.log
echo "finished"
```

The pipeline or final command can mask failures in `job.sh`. For portable POSIX sh, redirect stdout/stderr to a temporary file **inside the provisioned test workspace**, capture `job.sh`'s status before printing the log, and then check postconditions. If using Bash and pipelines, `pipefail` helps where appropriate, though it does not replace understanding each stage's status.

### 21.6. Test Harnesses Must Not Have Out-of-Scope Side Effects

Avoid running tests against live data, production registries, shared workspaces, or real secrets. Before cleaning up test-created files/volumes, verify paths belong inside the test root. For tests that must alter ACLs, stop services, or measure signals, use an isolated test environment with controlled cleanup/rollback.

## 22. Versioning, Evidence, and Support Matrix Lifecycle Governance

The matrix is a **living document**. Any major change to scripts, base images, runners, or shell versions can invalidate earlier commitments.

### 22.1. When Must the Matrix Be Reviewed?

- A release adds a new Bash/PowerShell feature or changes native argument quoting.
- The CI provider changes runner OS images or tool versions.
- Adding Linux arm64, Windows ARM, WSL, or a new container profile.
- A dependency switches from GNU to BusyBox/BSD or changes stdout decoding.
- Changing identity, working directory, mounts, ACLs, or execution policy.
- A security fix restricts behavior that an older platform relied on.
- An OS/shell version reaches upstream EOL or the organization plans to deprecate it.
- A customer-reported bug reproduces on a committed profile.

### 22.2. Version Ranges Must Be Verified at the Boundaries

If the policy states `PowerShell >= 7.2`, there must be a strategy to test **the lowest version**; testing only a newer release does not prove 7.2 works. If supporting Bash 3.x–5.x, test the supported 3.x release alongside representative newer versions. An overly broad range lacking evidence should be narrowed or downgraded with notice rather than pretending it was tested.

### 22.3. When a Matrix Cell Fails

```mermaid
flowchart TD
    F["Test fails on matrix cell"] --> G{"Runner/harness error?"}
    G -->|"Evidence exists"| R["Classify as infrastructure/inconclusive"]
    G -->|"No"| H{"Is cell committed?"}
    H -->|"Yes"| B["Block release / time-bound exception"]
    H -->|"No"| I["Log exploratory issue"]
    B --> Q["Fix + regression test + re-run"]
    R --> Q
    I --> Q
```

Do not flip Supported to Unsupported after a failure just to turn the dashboard green. If support scope needs to be reduced, that is a **product decision with notice and a roadmap**, not a CI fix.

### 22.4. Evidence Must Belong to the Exact Release Candidate

A passing result from an old commit, different image tag, or different shell version **does not directly prove** a new release. Tie evidence to:

```text
release candidate commit
image digest / package version
matrix cell ID
runner image + OS/shell/tool versions
test suite revision
timestamp + outcome + skip reason
appropriately permissioned link to logs/artifacts
```

If a team uses both Linux containers and Windows hosts, a passing CI matrix on Linux containers **does not replace** Windows PowerShell/CMD tests for the other cells.

### 22.5. Deprecation and Migration Policy

When dropping support for an old runtime:

1. Assess usage levels and risk.
2. Announce warning date, maintenance window, and removal milestone.
3. Provide runtime upgrade instructions, alternate implementations, or official fallbacks.
4. Keep regression tests during the transition period where feasible.
5. Update the matrix, documentation, release notes, and runtime guards together.

Do not let code silently adopt newer syntax and tell users "upgrade your shell" only after they hit an error.

### 22.6. Data-Driven Release Gate Rules

```text
Supported:
  required tests passed on the release candidate
  or approved exception with owner + expiry + mitigation

Supported with constraints:
  tests passed within the published limitation scope

Best effort:
  smoke tested on cadence; failures triaged per policy

Untested:
  does not appear in official support statements
```

These are **example internal rules**, not mandatory standards for every project. What matters is that support tier, test outcome, and release decision are recorded separately with clear ownership.

## 23. Runbook: Finding a Portability Bug and Fixing the Matrix

A report saying "script fails on Alpine" does not contain enough information to pinpoint the root cause. A runbook should trace the **execution path**, contract, and evidence rather than guessing.

### Step 1 — Reproduce on the Exact Profile

Collect the matrix cell ID, OS/release, architecture, shell/version/mode, runtime context (host/container/WSL/SSH), tool versions, cwd/PATH/locale, and UID/ACL **without secrets**. If the runner image uses a mutable tag, record the digest/revision when available.

Do not start by changing every script to `bash`; first see which shell the real entrypoint invokes, and whether the failure occurs during parsing, executable lookup, or logic.

### Step 2 — Classify the Failure Layer

| Symptom | Layer to inspect | Diagnostic example |
|---|---|---|
| `bad substitution` / unexpected token | Shell syntax/version | Using unsupported arrays, `[[...]]`, or substitutions? |
| `command not found` | PATH/profile/dependency | External binary or only an alias/function? |
| Unknown option | GNU/BSD/BusyBox | `sed -i`, `stat -c`, `date -d` |
| Path with spaces fails | Quoting/argv | Test argv fixture, real input paths |
| Unicode turns into question marks | Encoding/code page | Compare raw bytes and real API/files |
| `Permission denied` | Identity/ACL/mount | Running under the intended service account? |
| Script with CRLF fails to start | Shebang/newline | Inspect bytes of the first line |
| CMD reads stale values | Expansion timing | Parenthesized groups with `%VAR%`? |
| CI passes but users fail | Matrix coverage gap | Are the user's real shell/OS/version covered in CI? |
| Fails only on cancel | Signals/process tree | PID 1, children, TTY, process groups? |
| Output sorted differently | Locale/sort semantics | Test `LC_ALL`/Unicode |
| Fails with bind mounts | Filesystem/storage | Mount permissions and shadowed image files? |

### Step 3 — Write a Safe Minimal Reproduction

Create a small fixture inside a **test workspace** to isolate the problem. For example, for a `sed -i` failure, test against a demo file on the runner rather than production configs. For shell parsing bugs, use a 5–10 line snippet under the exact interpreter version of the failing cell.

### Step 4 — Determine the Right Level of Fix

- **Change syntax:** if genuine POSIX sh is desired, eliminate Bashisms and stick to the POSIX subset.
- **Branch by platform:** when OS APIs diverge, write adapters/dedicated tests instead of faking one portable command.
- **Pin dependencies:** if a GNU utility option is required, require the exact implementation/version.
- **Switch process APIs:** avoid multiple shell-parsing layers when invoking native executables.
- **Publish limitations:** if a filesystem/architecture cannot be supported within commitment scope, update the tier and provide migration guidance.

Avoid "fixes" using `sudo`, `chmod 777`, disabling host-key verification, deleting tests, or turning all failures into exit 0.

### Step 5 — Add a Regression Test and Update Data

A bug is considered resolved when:

1. A reproduction fixture exists prior to the fix.
2. The fix passes on the previously failing cell.
3. The representative matrix shows no regressions.
4. Logs/artifacts capture the environment fingerprint from the run.
5. The support matrix and known issues are updated in the same PR/release.

### Step 6 — Distinguish "Could Not Reproduce" from "Fixed"

If no suitable runner is available, record `inconclusive/needs hardware` along with the person responsible for manual testing. Never close an issue as fixed simply because it passes on a different environment. Test results lacking timestamp/revision/version do not substantiate support commitments.

## 24. Case Exercises with Solutions

### Exercise A — Is "Supports Linux" a Clear Enough Commitment?

**Scenario:** The README only says "Supports Linux". The script uses `#!/bin/sh`, yet contains `[[ -f "$p" ]]` and calls `sed -i`.

**Answer:** Insufficient. `[[...]]` is a Bash extension, not POSIX sh; `sed -i` differs across GNU/BSD/BusyBox. The matrix must record the actual shell (POSIX sh vs Bash and version), userland/tool versions, distro/release, and corresponding tests. If committing to POSIX sh, rewrite syntax and utility calls to the appropriate subset or use an adapter.

### Exercise B — Does Running Bash on Windows Equal One Cell?

**Scenario:** One engineer tests in WSL2 Bash while another runs Git Bash from Git for Windows. The team wants to label both as `WIN-BASH`.

**Answer:** Do not merge them. WSL2 uses a Linux environment/ABI and path mapping; Git Bash/MSYS2 runs on Windows with different path/argv translation and native executables. Record distinct IDs, runtimes, filesystem/mounts, shell versions, and native dependency behavior. They can share a test contract, while their evidence must stay separate.

### Exercise C — Does Testing on Bash 5 Prove Bash 3.2 Support?

**Answer:** No. For instance, associative arrays require Bash newer than 3.2. You must test on the **lowest committed version**, establish feature compatibility, and decide on fallbacks or upgrade paths. Having only a modern Bash in CI is a coverage gap.

### Exercise D — Should You Add 600 Cells and Mark Them All Supported?

**Answer:** No. Combinations grow as the product of dimensions, and many are invalid or lack runners. Start from user requirements and risk, select baseline/boundary/pairwise cells supplemented by risky interactions, classify untested/best effort transparently, and assign an owner and cadence to every supported cell.

### Exercise E — Does Pairwise Testing Prove No Portability Bugs Remain?

**Answer:** No. Pairwise testing only reduces combinations to cover pairs of values; bugs can depend on three dimensions or a platform-specific behavior. Risk-based tests—such as Windows + CMD + delayed expansion + filenames containing `!`—along with regression tests and end-to-end checks on real deployment platforms are still required.

### Exercise F — Why Is `which tool` Insufficient?

**Answer:** `which` varies across implementations and may miss shell functions/aliases compared to shell command resolution. Even when it returns a path, it does not prove the binary is the right version or protected from modification. Proper tool discovery, executable integrity checks where required by the threat model, and feature/version tests are necessary.

### Exercise G — `readlink -f` Runs on Linux but Fails on macOS

**Answer:** `-f` is not a guaranteed portable contract across all BSD/macOS `readlink` builds; specific releases may differ. If canonical paths are a business requirement, use an appropriate API, pin GNU coreutils, or write a tested adapter while testing symlinks/TOCTOU. Add tests for the macOS cell instead of marking all of macOS unsupported by default.

### Exercise H — Do Windows PowerShell 5.1 and PowerShell 7 Share Default Encodings?

**Answer:** No. Cmdlet defaults and native stream handling differ by version and platform. For JSON/text reports, specify encoding explicitly and inspect raw bytes, BOMs, and Unicode fixtures on each runtime. Do not rely solely on terminal visual output.

### Exercise I — Does `set -o pipefail` Always Work in POSIX sh?

**Answer:** It is not guaranteed across every POSIX sh implementation/version a project might run on. Bash provides `pipefail`, while scripts aiming for broader portability must capture stage status another way or explicitly restrict supported shells. A test should force a nonzero producer followed by a succeeding consumer and check the final status.

### Exercise J — The Case of `Config.json` and `config.json`

**Scenario:** A script creates two files differing only by letter case and reads each separately.

**Answer:** Behavior depends on filesystem/volume case-sensitivity and configuration, not just OS name. Test on the real deployment filesystem; if no guarantee exists, change the naming design or explicitly publish the limitation. Never assume macOS or Windows uses one fixed mode.

### Exercise K — A CRLF Shell Script Run on Linux

**Scenario:** A file starts with shebang `#!/bin/sh` yet uses CRLF line endings; direct execution fails with an interpreter error.

**Answer:** The `\r` byte can become part of the interpreter path when the kernel processes the shebang line. Inspect raw bytes, normalize **script source** line endings per policy, and add direct-execution tests rather than only invoking `sh script.sh`, which bypasses shebang handling.

### Exercise L — CLI Returns 0 Yet CI Produces No Artifact

**Answer:** Exit 0 is necessary but insufficient when the contract requires an output file or remote state change. Verify postconditions (exact path, checksum, schema, readiness), cwd, and mounts. The matrix should include postcondition tests; never treat prompts or printing "Done" as proof of success.

### Exercise M — Does Green Linux CI Prove PowerShell on Windows?

**Answer:** No. `pwsh` on Ubuntu differs from Windows in OS APIs, filesystem, native tools, and permissions. If Windows PowerShell or PowerShell on Windows is a supported cell, you need a Windows runner and the declared shell versions.

### Exercise N — Why Is `shell: bash` in CI Not Enough to Test POSIX sh?

**Answer:** That configures the **CI step shell**; the target script might still be invoked by Bash, `sh`, shebang, or process APIs. To test a POSIX script, explicitly run `sh ./script.sh` on a runner using a policy-supported `sh` implementation. Inspect the environment fingerprint to verify the real shell.

### Exercise O — Option Failure on Alpine BusyBox

**Scenario:** A script uses GNU `date -d` inside an Alpine container that only has BusyBox date, and certain inputs fail.

**Answer:** This is a utility capability gap. Options include using the host language's time API, pinning/installing GNU coreutils, or writing an adapter, plus adding real date-parsing tests to the Alpine matrix cell. Do not change the shebang to Bash, because Bash **does not turn BusyBox date into GNU date**.

### Exercise P — Standard User Cannot Write to a Directory in CI

**Answer:** Inspect runner identity, path ownership/ACL, container UID, bind mounts, and output policy. If the product must run as a standard user, treat this as a permission/negative test case to solve via proper provisioning rather than elevating the whole script to root or `chmod 777` on the workspace.

### Exercise Q — CI Tests Skipped on macOS Yet Report Says "All Green"

**Answer:** Reporting is inaccurate if macOS is a committed cell and required tests did not run. **SKIP/INCONCLUSIVE** must stay distinct from PASS; release gates must block or require an approved exception with owner, expiry, and mitigation, and the report must link evidence for the exact release candidate.

### Exercise R — What Must Be Checked When Adding arm64 to the Matrix?

**Answer:** CPU architecture/binary ABI, native modules, image manifest/platform, actual process architecture, runtime dependencies, and contract behavior tests. If a script uses only POSIX shell builtins, architecture risk may be lower, yet external executables and deployment paths still matter. Never merely rename a label from x86_64 to arm64.

### Exercise S — Is a Docker Container from the Same Image Digest Identical on Two Hosts?

**Answer:** No. Kernel/architecture variants, mounted volumes, UID/ACLs, networking, runtime env, locale, quotas, and secrets can differ. An image digest improves artifact reproducibility without proving identical runtime behavior. The matrix must capture host/runtime context and postconditions.

### Exercise T — Designing a Responsible Minimal Matrix

**Requirement:** A product provides `job.sh` (POSIX sh) and `job.ps1` (PowerShell 7), operated on Linux x86_64, macOS arm64, and Windows x64. Propose cells, tests, and policy.

**Reference answer:** Define at least three separate cells `LNX-SH-X64`, `MAC-SH-ARM64`, and `WIN-PS7-X64` with real OS releases, shell versions, and launch modes. Assign support tiers according to **testable commitments**, rather than marking everything Supported by default. Run smoke + contract tests on every cell for argv/path spaces, UTF-8, missing input, nonzero/status, no TTY, permissions, and postconditions. Add BSD vs GNU utility tests for macOS; native argv/NTFS/encoding tests for Windows; and PATH/cwd/permission tests in Linux services/containers if used. Record results by commit, runner fingerprint, test revision, and artifacts; define owners, cadence, release gates, and known limitations.

## 25. Checklist for Publishing and Maintaining a Support Matrix

### 25.1. Before Publishing Support Scope

- [ ] A **behavioral contract** exists for the script/CLI: inputs, outputs, side effects, timeouts, exit codes, postconditions.
- [ ] **Actual entrypoints** are identified (POSIX sh, Bash, PowerShell, CMD, or direct executable), rather than using the tester's terminal as a proxy.
- [ ] Every cell defines ID, OS/release, architecture, shell/version, launch mode, and runner context.
- [ ] Key diverging dimensions (GNU/BSD/BusyBox utilities, filesystem, locale, encoding, permissions) are captured via profiles or overrides.
- [ ] Consistent definitions and rules exist for Supported, Supported with constraints, Best effort, Unsupported, and Untested.
- [ ] Every Supported cell has an explicit **test suite, owner, cadence, and release gating**.
- [ ] No platform is advertised simply because it "ran once" or shares an OS name with a tested environment.
- [ ] Published limitations are concrete, with reproduction conditions and workarounds.

### 25.2. When Designing Test Cases

- [ ] Fixtures exist for spaces, quotes, empty args, leading `-` data, and shell metacharacters.
- [ ] Unicode/path/CRLF/BOM/locale tests match the product contract.
- [ ] Correct executables, argv, cwd, PATH, and tool versions are verified.
- [ ] Tests cover missing input, permission denied, and missing dependencies.
- [ ] Tests cover noninteractive/no-TTY runs, stdin EOF, and zero reliance on aliases/profiles/history.
- [ ] Tests verify separated stdout/stderr, large outputs, exit codes, and pipeline producer failures.
- [ ] If the workflow spawns child processes, timeout/cancellation and descendant cleanup are tested.
- [ ] If using network/mounted storage, tests run against policy-compliant mounts/ACLs/service identities.
- [ ] **Postcondition checks** exist rather than checking only exit status 0.
- [ ] Normalization never masks genuine failures in argv, files/paths, or output bytes.

### 25.3. When Connecting CI and Releases

- [ ] The CI matrix invokes the **exact target interpreter**, rather than running the step under a similarly named shell.
- [ ] Runner images/versions are managed and fingerprinted per run.
- [ ] Minimum committed versions are tested; OS/architecture boundaries are checked.
- [ ] Supported tier enforces required checks; skipped/inconclusive runs never count as passes.
- [ ] Results link to exact commits, image digests/package versions, and test revisions.
- [ ] Release exceptions specify owner, justification, expiration, and mitigation.
- [ ] Regressions are distinguished from runner infrastructure outages.
- [ ] Test secrets/credentials are injected with least privilege and never appear in public logs.
- [ ] Manual tests have assigned owners and evidence rather than assumptions.

### 25.4. During Long-Term Maintenance

- [ ] The matrix is reviewed whenever shell features, utilities, runners, images, permissions, or deployment environments change.
- [ ] Known issues/limitations are updated alongside regression tests when bugs are discovered.
- [ ] Tiers are never quietly downgraded to hide failing tests; scope changes require a formal decision and notice.
- [ ] Deprecation/upgrade paths exist for aging runtimes.
- [ ] Documentation, matrix data, CI, and runtime guards stay consistent with one another.

### 25.5. Four Most Important Takeaways

**1. State clearly where you support:** "Linux" or "PowerShell" is not enough; specify OS release, shell/version, architecture, and impactful execution modes.

**2. State clearly what you support:** contracts, data encodings, permissions, stdin/stdout/stderr, exit status, and postconditions must be measurable.

**3. Rely on real evidence:** CI/test results from the actual environment, exact code revision, and exact versions; unknown and skipped are not passed.

**4. Keep the matrix alive with the product:** changes to shells/toolchains/runners require reviewing scope, adding regression tests, and updating commitments.

**Conclusion:** Building a supported-environment matrix is not an effort to guarantee a shell script runs everywhere. It is the process of **deliberately choosing support scope, describing OS/shell/runtime boundaries, verifying with test contracts, and maintaining release-level evidence**. A small yet measurable matrix makes Bash, POSIX sh, PowerShell, and CMD deployments more reliable and reduces bugs that only surface once code leaves the author's laptop.

### Technical References

- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — POSIX shell syntax, environment, and exit status.
- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/) — Bash-specific features, startup, pipelines, and variables.
- [GNU Bash — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html) — interactive/login/noninteractive behavior.
- [ShellCheck](https://www.shellcheck.net/) — analyzing shell scripts and detecting portability issues.
- [GNU Coreutils Manual](https://www.gnu.org/software/coreutils/manual/) — GNU utility options; not identical to BSD/BusyBox by default.
- [BusyBox](https://busybox.net/) — details on the compact utility suite commonly found in containers.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing) — PowerShell parsing and native arguments.
- [Microsoft Learn — about_Quoting_Rules](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules) — quoting and expansion in PowerShell.
- [Microsoft Learn — about_Automatic_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables) — `$LASTEXITCODE`, `$?`, and PowerShell variables.
- [Microsoft Learn — about_Pwsh](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh) — invoking PowerShell 7 from processes.
- [Microsoft Learn — cmd](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd) — CMD batch mode and `/c`/`/d`.
- [Microsoft Learn — Windows Subsystem for Linux Filesystems](https://learn.microsoft.com/en-us/windows/wsl/filesystems) — paths and mounts between Windows and WSL.
- [Python — subprocess](https://docs.python.org/3/library/subprocess.html) — process creation, argument lists, I/O, and timeouts.
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) — CI runners, job matrices, and step shells.
- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/) — image architecture variants.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — effects of mounts and host filesystems.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — identity and permissions in Pods.
