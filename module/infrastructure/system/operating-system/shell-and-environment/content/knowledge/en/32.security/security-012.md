# Designing Practice Labs Within Private Data Scope

## 1. Why Does a Shell Practice Exercise Also Need Data Boundaries?

When learning the command line, learners often want to run `find`, `grep`, `sed`, `tar`, `Get-ChildItem`, or custom scripts straight against real folders. The danger is accidentally reading personal documents, overwriting important files, printing sensitive values into logs, or escaping the intended folder via symbolic links, empty variables, and badly joined paths.

For example, an exercise to "list configuration files" can unintentionally scan folders holding tokens, SSH keys, and work documents if run from `$HOME` with overly broad scope. A temp-cleanup script can hit the wrong folder if a target path variable is empty or unvalidated. Even running inside a container, WSL, or SSH does **not automatically** keep out-of-scope data safe.

The **Security** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module aims to master shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, and processes for **safe, auditable** automation. The lesson **"Designing Practice Labs Within Private Data Scope"** focuses on building small, explicit, verifiable practice labs without touching unnecessary real data.

**Learning objectives:**

1. Define what counts as **owned or explicitly authorized** data, distinct from accidentally reachable data.
2. Design **synthetic** datasets, isolated directories, least-privilege accounts, and written scope limits.
3. Write exercises accepting inputs/outputs strictly within allowed scope, guarding against quoting, wildcard, path-traversal, and symlink pitfalls.
4. Distinguish **stdout**, **stderr**, exit statuses, and logs that could leak data across Bash, POSIX sh, PowerShell, and CMD.
5. Test both positive and negative cases without reading, deleting, or editing real files outside scope.
6. Define completion criteria, cleanup, retention, and result reporting without embedding secrets.

> **Core rule:** Practice strictly inside a fresh workspace under your control or explicit authorization, using **synthetic** data. Never use someone else's files, company datasets, terminal history, home folders, or cloud buckets as sample inputs without proper authorization, purpose, and safeguards.

## 2. "Private Data" Is a Defined Scope, Not a Feeling of Safety

"Private" does not merely mean a file sits in a personal directory, carries `private` in its name, or runs inside a container under your username. Every lab must answer **who is permitted**, **what they may do**, **where**, **for how long**, and **where outputs go**.

| Question | Acceptable answer | Insufficient answer |
|---|---|---|
| **Data source?** | Self-generated synthetic CSV holding no real information | "Just grab some file on disk" |
| **Authorized actor?** | Learner creating the data; runner using a dedicated unprivileged user | "This account can read it, so it's allowed" |
| **Read scope?** | Strictly `input/events.csv` in the lab workspace | "Search every file under home" |
| **Write scope?** | Strictly newly created `output/summary.txt` | "Overwrite whatever path the user enters" |
| **Network?** | No network calls needed; no artifact uploads | "Just post output to a test endpoint" |
| **Retention?** | Kept until learner checks output, then exact workspace cleaned | "Don't worry about logs/caches/backups" |
| **Evidence?** | Counts, exit codes, test case names, non-sensitive summary | Raw data dumps, full env, terminal history |

**Technical access never substitutes for authorization.** A world-readable file may still be unauthorized for an exercise; system access does not grant permission to publish or process data for arbitrary ends.

### 2.1. Data Classification for Learning Activities

- **Synthetic data:** fabricated rows and values representing no real person; the default choice.
- **Licensed public data:** use only if terms/scope permit; still verify trustworthiness and check for accidentally embedded sensitive info.
- **Real personal or internal data:** use only when a course explicitly requires it with authorization, retention/access policies, masking, and approval; **unnecessary** for any example in this lesson.
- **Secrets/credentials:** tokens, API keys, private keys, passwords; never place into fixtures, source code, terminal transcripts, screenshots, or submissions.

You cannot make real data synthetic simply by renaming columns or shifting one digit. A dataset can remain re-identifiable via distinctive values or combined attributes.

### 2.2. Three Boundaries to Enforce

```mermaid
flowchart LR
    A["Approved synthetic input"] --> B["Lab workspace"]
    B --> C["Least-privilege script / CLI"]
    C --> D["Aggregate output"]
    C --> E["Scoped diagnostics"]
    X["Home, credentials, others' data"] -. "OUT OF SCOPE" .-> B
    C -. "Do not upload/log raw data" .-> Y["Network / CI artifacts / shared logs"]
```

1. **Input boundary:** scripts open only files declared by the lab; never explore further with wildcards or unnecessary recursive scans.
2. **Execution boundary:** processes run under the required identity using trusted tools, never elevating privileges or running data as command strings.
3. **Output boundary:** aggregate results go to a dedicated output folder, logs expose no raw records or secrets, and nothing ships off-host automatically.

### 2.3. Purpose and Retention Belong in Design

Even a technically clean lab creates risk if demo files sit alongside real data in cloud-synced folders, public CI logs, or team shares. Before running, decide where the workspace lives, who can read it, and who deletes it when finished. If running inside an enterprise environment, use managed, authorized projects and runners.

## 3. Minimal Threat Model for a Practice Lab

The goal is not building an enterprise fortress against every attack, but anticipating realistic mistakes and designing the exercise to prevent them.

| Asset | Mistake / Threat | Consequence | Primary control |
|---|---|---|---|
| Out-of-lab files | Wrong path or empty variable | Accidental read/write | Dedicated workspace root, fixed inputs, validation |
| Personal files | Overly broad recursive scan | Information exposure | Read declared fixtures only; never scan `$HOME` |
| Secrets | `set -x`, env dump, raw input logs | Secrets captured in transcripts | Use no real secrets, redact, enforce log policy |
| Output files | Overwriting existing files | Data loss | Controlled output names, no-overwrite/atomic write |
| Filesystem boundary | Symlinks, `..`, reparse points | Escaping lab scope | Reject arbitrary paths in labs; check via proper APIs |
| Command execution | `eval`, `Invoke-Expression`, `cmd /c` on data | Command injection | Separate arguments, allowlisted actions |
| Build/CI logs | Excessive output printing | Exposure via artifacts/retention | Print counts/status, never raw data rows |
| CPU/RAM/disk | Huge files, infinite loops | Resource exhaustion | Size caps, timeouts, quotas |
| Other processes | Running unnecessarily as Admin/root | Off-lab side effects | Unprivileged user, isolated demo folder |
| Post-lab data | Uncontrolled or overly broad cleanup | Leaks or accidental deletion | Planned retention, clean tracked created files only |

### 3.1. Four Questions Before Every Command

1. Which paths **can the command read** after expansion and globbing?
2. What **can it write, chmod, or delete**, including temp files and logs?
3. Which **processes or endpoints can it invoke**, and what rights do they inherit?
4. If a variable is empty, a path holds spaces, writing output fails, or execution aborts midway, what is the **worst-case impact**?

If you cannot answer cleanly, narrow scope or switch to a read-only example.

## 4. Defining the Lab Contract

Sample specification: **read a synthetic CSV of check events and print total ALLOW/DENY counts**, without printing individual records, mutating input, or accessing the network.

```text
Lab:
  input/observations.csv   (synthetic)
  output/summary.txt       (written only when workflow requests it)

Input:
  id,environment,result
  DEMO001,stage,ALLOW
  DEMO002,stage,DENY
  DEMO003,test,ALLOW
  DEMO004,test,ALLOW

Expected aggregate:
  allowed=3 denied=1

Failure policy:
  missing input -> nonzero, clear stderr
  invalid schema -> nonzero, do not write invalid output
  unwritable output path -> nonzero, leave input untouched
  no stdin/TTY -> never prompt interactively
```

IDs like `DEMO001` are fabricated placeholders, not real identifiers. The fixture deliberately avoids passwords, email addresses, personal IPs, internal URLs, user lists, or HR details.

### 4.1. Technical Success Criteria

**PASS** when opening strictly the declared input, counting accurately as 3/1, writing only the aggregate to stdout, leaving stderr empty on success, exiting 0, and modifying no files outside the workspace. **FAIL** on record-level output, scanning extra directories, creating unexpected files, or making network calls.

Line counting is just a pedagogical example: aggregates can still be sensitive on small real datasets. That is why this lesson mandates **fully synthetic data**; never justify processing real sensitive files by saying "it's just a count."

## 5. Designing an Isolated POSIX Workspace: Fresh, Low-Privilege, No Pre-Existing Data

For Unix-like labs, the clearest design creates **a brand-new uniquely named directory** inside a permitted temp area and generates the sample files inside it. Learners need no `sudo`, touch no one else's folders, and modify nothing in repositories outside assigned exercise files.

### 5.1. Expected Directory Layout

```text
<lab-root>/                    # created fresh per single practice run
├── .lab-marker               # guard against using the wrong folder by mistake
├── input/
│   └── observations.csv      # synthetic data, read-only during analysis
└── output/                   # demo results, never uploaded automatically
```

The `input` folder never holds files downloaded from live systems. `output` stays isolated; if unexpected data appears, halt and investigate instead of blindly deleting it.

### 5.2. Lab Initialization Script Creating Files Strictly in a New Root

Below is **hypothetical file content** for `setup-lab.sh` for learners to store and run **inside a workspace they own**. It targets POSIX `sh` on Unix systems with `mktemp`, `mkdir`, and `printf`; environments lacking compatible `mktemp -d TEMPLATE` should use their platform's safe directory-creation API.

```sh
#!/bin/sh
set -eu
umask 077

temp_parent=${TMPDIR:-/tmp}
if [ ! -d "$temp_parent" ]; then
    printf 'ERROR: temporary parent unavailable\n' >&2
    exit 73
fi

lab_root=$(mktemp -d "$temp_parent/shell-private-lab.XXXXXX") || {
    printf 'ERROR: could not create private lab\n' >&2
    exit 73
}

mkdir "$lab_root/input" "$lab_root/output" || exit 73
printf '%s\n' 'synthetic-shell-lab-v1' > "$lab_root/.lab-marker"

printf '%s\n' \
  'id,environment,result' \
  'DEMO001,stage,ALLOW' \
  'DEMO002,stage,DENY' \
  'DEMO003,test,ALLOW' \
  'DEMO004,test,ALLOW' \
  > "$lab_root/input/observations.csv"

# stdout emits only the root path so a runner can capture it;
# diagnostics go to stderr, never printing data records.
printf '%s\n' "$lab_root"
```

**Protective meaning:** `umask 077` restricts permissions on newly created files and directories under Unix mode bits; `mktemp -d` creates a directory with a utility-generated unique name instead of a shared fixed name. Files inside `input` contain synthetic placeholders. The script makes no network calls, reads nothing under `$HOME`, scans no broader filesystem, and deletes nothing.

**Limits:** `umask` does not override ACLs, mount permissions, process identity, or filesystem behavior; `mktemp` and the parent directory still depend on platform rules. If `TMPDIR` is controlled by an untrusted party, never treat paths derived from it as a security boundary. Under strong threat models, the launcher must supply and verify the temp root.

### 5.3. Never Use Predictable Directory Names

A pattern like `mkdir /tmp/my-lab` collides easily with other runs; worse, if later steps overwrite files, a pre-existing directory/file/symlink can divert I/O to the wrong path. Rely on **atomic new-object creation** from the OS or runtime rather than concatenating timestamps or PIDs.

### 5.4. Do Not Delete the Lab Immediately Upon Completion

This design intentionally **keeps** the workspace afterward so learners can inspect files and permissions before cleaning up. Cleanup is a separate step verifying paths created in that session. Never slap `rm -rf "$lab_root"` into a script accepting arbitrary user input as root and trust a string-prefix check to keep it safe.

## 6. POSIX sh Pattern: Read Synthetic File Only and Print Summary

Below is `summarize-lab.sh`. It takes **one argument—the lab root produced by `setup-lab.sh`**—reads a fixed filename, validates the synthetic schema/values, and prints only the aggregate:

```sh
#!/bin/sh
set -eu
umask 077

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s LAB_ROOT\n' "$0" >&2
    exit 64
fi

lab_root=$1
marker="$lab_root/.lab-marker"
input="$lab_root/input/observations.csv"

if [ ! -d "$lab_root" ] ||
   [ -L "$lab_root" ] ||
   [ ! -f "$marker" ] ||
   [ -L "$marker" ] ||
   [ ! -f "$input" ] ||
   [ -L "$input" ]; then
    printf 'ERROR: invalid lab structure\n' >&2
    exit 66
fi

if [ "$(cat "$marker")" != 'synthetic-shell-lab-v1' ]; then
    printf 'ERROR: unexpected lab marker\n' >&2
    exit 66
fi

if ! command -v awk >/dev/null 2>&1; then
    printf 'ERROR: awk is required\n' >&2
    exit 69
fi

if summary=$(awk -F, '
  NR == 1 {
    if ($0 != "id,environment,result") invalid = 1
    next
  }
  (NF != 3 || $1 !~ /^DEMO[0-9][0-9][0-9]$/ || $2 !~ /^(stage|test)$/ || $3 !~ /^(ALLOW|DENY)$/) {
    invalid = 1
    next
  }
  $3 == "ALLOW" { allowed++ }
  $3 == "DENY"  { denied++  }
  END {
    if (NR < 2 || invalid) exit 65
    printf "allowed=%d denied=%d\n", allowed, denied
  }
' "$input"); then
    printf '%s\n' "$summary"
else
    printf 'ERROR: invalid or unreadable synthetic input\n' >&2
    exit 65
fi
```

This program accepts no **arbitrary filename** option; it joins fixed names beneath the lab root and uses neither recursive search, `eval`, output writes, nor network I/O. `cat`/`awk` can be replaced with verified executables if elevated workflows ever required them, though labs never run elevated.

### 6.1. Expected Output

```text
allowed=3 denied=1
```

**This is expected output when running on the fixture generated in Section 5, not verified execution output from a learner's host.** If the file fails schema validation or is absent, the script exits with an error code and prints no fake summary.

### 6.2. Why Markers and `-L` Are Not a Sandbox

`.lab-marker` prevents **accidental mix-ups**, not malicious attacks: anyone with write access to the directory can copy it. POSIX `[ -L "$input" ]` checks whether the leaf is a symlink at check time, yet an ancestor directory can be swapped for a symlink, a hard link can share an inode, and a **TOCTOU** race remains between checking and opening.

Never reuse this pattern to handle paths from attackers who can modify directories or protect ultra-sensitive live data. Real multi-tenant boundaries require directory-handle-relative APIs (`openat`/`openat2` with appropriate flags on supporting OSes), strict directory ownership/ACLs, and application-layer authorization.

### 6.3. Never Mask Data Errors as Success

Check exit status immediately after operations; never end a script with `echo done` that could overwrite an analysis step's exit code. In POSIX `sh`, a pipeline `awk ... | tee report` normally returns the last stage's exit code, masking producer errors. Capture producer status and inspect output before reporting PASS.

## 7. Learner Scenario: Create Lab Then Run via Non-Interactive Shell

Once both sample scripts live inside a private folder, run:

```sh
# Run under the intended shell; never use sudo.
lab_root=$(sh ./setup-lab.sh) || exit $?

# Print path only inside your private terminal to verify;
# never post raw paths/real data to public CI logs.
printf 'Lab root: %s\n' "$lab_root"

sh ./summarize-lab.sh "$lab_root"
```

If `setup-lab.sh` fails, step two never executes. If `summarize-lab.sh` succeeds, it prints only the aggregate counts. Quoting `"$lab_root"` preserves paths containing spaces; never pass command substitution containing untrusted data into constructed shell code.

### 7.1. Small Non-Destructive Tests

- Run with missing argument: expect usage message + nonzero exit.
- Run against another demo folder **lacking the marker**: expect nonzero without enumerating its contents.
- Edit a copy of the synthetic lab fixture to add `result=UNKNOWN`: expect schema failure, no bogus aggregate output.
- Place the workspace under a parent name containing spaces where supported: expect clean reads thanks to quoting.
- Run with closed stdin: `sh ./summarize-lab.sh "$lab_root" </dev/null` on Unix; script must not hang asking for Enter.

All negative tests stay strictly inside the freshly created lab. Never test by altering real file modes, moving others' data, or requesting root.

## 8. PowerShell Pattern: Create Synthetic Data in a Fresh Session Folder

Windows PowerShell 5.1 and PowerShell 7 handle files and paths differently from POSIX `sh`. The pattern below keeps the same CSV lab contract without Bash aliases, `chmod`, or `rm`. Run under your normal account, never elevated.

### 8.1. Initialization via .NET and PowerShell APIs

Hypothetical `New-PrivateLab.ps1`:

```powershell
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

try {
    $parent = [System.IO.Path]::GetTempPath()
    $suffix = [guid]::NewGuid().ToString('N')
    $labRoot = Join-Path -Path $parent -ChildPath "shell-private-lab-$suffix"

    # Avoid -Force: do not silently reuse an existing directory.
    New-Item -ItemType Directory -Path $labRoot -ErrorAction Stop |
        Out-Null
    $inputDir = Join-Path -Path $labRoot -ChildPath 'input'
    $outputDir = Join-Path -Path $labRoot -ChildPath 'output'
    New-Item -ItemType Directory -Path $inputDir -ErrorAction Stop |
        Out-Null
    New-Item -ItemType Directory -Path $outputDir -ErrorAction Stop |
        Out-Null

    $marker = Join-Path -Path $labRoot -ChildPath '.lab-marker'
    $csv = Join-Path -Path $inputDir -ChildPath 'observations.csv'
    $utf8NoBom = [System.Text.UTF8Encoding]::new($false)

    [System.IO.File]::WriteAllText(
        $marker, 'synthetic-shell-lab-v1', $utf8NoBom
    )
    $lines = @(
        'id,environment,result'
        'DEMO001,stage,ALLOW'
        'DEMO002,stage,DENY'
        'DEMO003,test,ALLOW'
        'DEMO004,test,ALLOW'
    )
    [System.IO.File]::WriteAllText(
        $csv,
        ($lines -join [Environment]::NewLine) + [Environment]::NewLine,
        $utf8NoBom
    )

    # Return only the lab path to caller; print no records or secrets.
    Write-Output $labRoot
}
catch {
    [Console]::Error.WriteLine('ERROR: could not create synthetic lab')
    exit 73
}
```

**Limits to understand:** `Guid.NewGuid()` makes name collisions unlikely, yet creates neither a sandbox nor private single-user read locks. `New-Item` inherits permissions/ACLs from the parent folder per platform rules. On Windows, inspect real directory ACLs; on Linux/macOS running PowerShell, Unix permissions govern instead of Windows ACLs.

This lesson assumes **the temp parent resides in a user-trusted environment** without adversaries swapping paths mid-step. Runners facing untrusted inputs/adversaries need handle-safe directory creation/opening APIs with explicit identity and ACL enforcement.

### 8.2. Reading and Validating Synthetic Data Without Printing Records

Hypothetical `Get-LabSummary.ps1`:

```powershell
param(
    [string]$LabRoot
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($LabRoot)) {
    [Console]::Error.WriteLine('Usage: Get-LabSummary.ps1 -LabRoot PATH')
    exit 64
}

try {
    $markerPath = Join-Path -Path $LabRoot -ChildPath '.lab-marker'
    $csvPath = Join-Path -Path $LabRoot -ChildPath 'input'
    $csvPath = Join-Path -Path $csvPath -ChildPath 'observations.csv'

    if (-not (Test-Path -LiteralPath $markerPath -PathType Leaf) -or
        -not (Test-Path -LiteralPath $csvPath -PathType Leaf)) {
        throw 'Invalid synthetic lab'
    }

    $marker = [System.IO.File]::ReadAllText($markerPath)
    if ($marker -ne 'synthetic-shell-lab-v1') {
        throw 'Unexpected lab marker'
    }

    $file = Get-Item -LiteralPath $csvPath -Force -ErrorAction Stop
    if (($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Refusing reparse-point input'
    }

    $rows = @(Import-Csv -LiteralPath $csvPath -Encoding UTF8)
    if ($rows.Count -eq 0) {
        throw 'Empty or invalid CSV'
    }

    $columns = @($rows[0].PSObject.Properties.Name)
    if ($columns.Count -ne 3 -or
        $columns[0] -ne 'id' -or
        $columns[1] -ne 'environment' -or
        $columns[2] -ne 'result') {
        throw 'Unexpected CSV columns'
    }

    $allow = 0
    $deny = 0
    foreach ($row in $rows) {
        if ($row.id -cnotmatch '^DEMO[0-9]{3}$' -or
            $row.environment -cnotmatch '^(stage|test)$' -or
            $row.result -cnotmatch '^(ALLOW|DENY)$') {
            throw 'Invalid synthetic record'
        }
        if ($row.result -ceq 'ALLOW') { $allow++ } else { $deny++ }
    }

    Write-Output "allowed=$allow denied=$deny"
    exit 0
}
catch {
    [Console]::Error.WriteLine('ERROR: invalid or unreadable lab input')
    exit 65
}
```

Here `-LiteralPath` stops PowerShell from interpreting wildcards in path parameters. `Import-Csv` parses CSV per PowerShell semantics, while additional checks enforce headers and synthetic values. Complex malformed CSVs or duplicate headers can still behave differently in the parser; this lesson **does not claim this snippet is a complete security-hardened CSV validator**.

`ReparsePoint` and `Test-Path` checks do not defeat links on **parent directories**, hard links, filesystem redirection, or races between check and open. In adversarial environments, validate path chains and rely on handle/ACL APIs.

### 8.3. Running Headlessly Without Profiles or Prompts

PowerShell CLI example:

```powershell
# Inside the folder containing your two demo scripts:
$labRoot = & ./New-PrivateLab.ps1
if (-not $labRoot) { throw 'Lab setup failed' }

# Run strictly on the newly created lab; never scan Documents/Home.
& ./Get-LabSummary.ps1 -LabRoot $labRoot
```

For CI or Scheduled Tasks, launch PowerShell with `-NoProfile -NonInteractive -File`, pass explicit paths, and check the **process exit code**. Calling demo scripts in-process here does not substitute for end-to-end launcher exit-code verification.

### 8.4. Inspect Windows Lab ACLs in Real Context

```powershell
# Read ACLs strictly on the directory you created on Windows:
Get-Acl -LiteralPath $labRoot |
    Select-Object Owner, AccessToString
```

Do not treat `Get-Acl` on an arbitrary path as proving full effective access: real access also reflects tokens, group memberships, deny ACEs, share permissions, inheritance, and policies. Never run broad `icacls` edits on shared folders just to complete a lab.

## 9. CMD Batch: Keep Scope Small and Acknowledge Parser Limits

CMD expansion and quoting rules differ from both Bash and PowerShell. Characters like `%`, `!`, `^`, `&`, `|`, `<`, and `>` shift meaning depending on batch context.

A safe CMD exercise should start from a **known learner-created path**, inspect a single demo file, and never accept arbitrary filenames from the Internet, email, or untrusted users. Basic illustration `Check-Lab.cmd`:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

if "%~1"=="" (
  1>&2 echo Usage: Check-Lab.cmd LAB_ROOT
  endlocal & exit /b 64
)

if not exist "%~1\.lab-marker" (
  1>&2 echo ERROR: not a demo lab
  endlocal & exit /b 66
)

if not exist "%~1\input\observations.csv" (
  1>&2 echo ERROR: demo input missing
  endlocal & exit /b 66
)

echo Lab input exists
endlocal & exit /b 0
```

This is **neither a sandbox for untrusted paths** nor a CSV content validator. CMD percent expansion can distort filenames containing special characters, and quotes do not neutralize all metacharacters. For arbitrary Windows paths or real security boundaries, switch to PowerShell `-LiteralPath` or a programming language's path APIs.

**DOSKEY macros are not reliable batch dependencies**, and CMD `AutoRun` can alter process behavior. In automation, `cmd /d /c` avoids some startup customization without isolating data; batch scripts must explicitly check tool exit codes.

## 10. Controlling Path Scope: Quoting Does Not Grant Access Scope

Paths are among the highest-risk inputs in shell automation. Proper quoting preserves argument boundaries, yet **never restricts which files a program can open**.

### 10.1. Four Distinct Failure Modes to Separate

| Failure mode | Conceptual example | Fixed by quoting? |
|---|---|---|
| **Word splitting** | Unquoted `$path` splits into multiple arguments | Usually yes, with `"$path"` |
| **Wildcard expansion** | `*.csv` expands to multiple files | Quoting blocks globbing when literal is wanted |
| **Path traversal** | `subdir/../../outside.txt` | **No** |
| **Symlink/reparse point** | File inside lab points outside | **No** |
| **Option injection** | Filename `--output=/other` parsed as flag | Not necessarily |
| **TOCTOU** | File swapped after validation | **No** |
| **Authorization** | User requests file outside their rights | **No** |

Input checks must therefore separate **argument syntax**, **filesystem limits**, **business permissions**, and **opened-object integrity**.

### 10.2. Why String-Prefix Checks Fail

```text
Allowed directory: /work/private-lab
Proposed path:     /work/private-lab/../other-team/file.txt

String prefix:     YES
Actually inside:   NO
```

`path.StartsWith(root)` would also match `/work/private-lab-copy`. Path comparison must evaluate separators, normalized segments, canonical targets, and filesystem case sensitivity. **Even then**, a point-in-time `realpath`/`Resolve-Path` faces races if an attacker can swap symlinks between check and open.

In self-created single-user labs without filesystem adversaries, constrain inputs to **fixed filenames** like `input/observations.csv` instead of accepting arbitrary path strings. In services processing untrusted data, use directory-handle-relative APIs with OS no-follow/resolve-beneath semantics plus per-object authorization.

### 10.3. Symlinks Pointing Outside the Lab

A symbolic link inside `input` can point to a file in `$HOME` or another volume. `cat "$lab_root/input/file.csv"` typically follows the link and **reads the target**, even though the path string starts with `$lab_root`. Copy/backup tools may also carry flags following directory links during recursion.

**Exercise design:** never create links targeting real sensitive files just to "test hacking." To teach symlinks safely, link between **two synthetic fixtures** inside an isolated workspace and observe how tools behave. For aggregation labs, it is cleaner to **reject symlink inputs** and disable recursive link following.

### 10.4. Hard Links and Directory Swaps

`-L` or `ReparsePoint` detects only link entries of those types. **Hard links** can share an inode/file object with an external file on supported filesystems; write access on a parent directory can swap a file or parent directory between checks. Whenever directories may be edited by others, enforce directory ownership/ACLs and handle-safe APIs.

### 10.5. Never Treat Environment Variables as Trusted Paths

Variables like `HOME`, `TMPDIR`, `PWD`, `PATH`, or `$env:TEMP` vary by runner, user, and process. They help supply defaults, yet **never constitute an authorization boundary**. For critical jobs, the launcher must provision workspace roots/permissions and pass **trusted references** into scripts.

## 11. Quoting and Argument Separation: Keep Data From Turning Into Code

A core shell-course objective is separating **data inputs** from **control syntax**. This prerequisite underpins every private-data boundary.

### 11.1. POSIX sh: Pass Explicit Separate Arguments

```sh
# Two distinct arguments even when the filename has spaces:
some-tool --input "$lab_root/input/my report.csv"

# Never run against out-of-scope globs:
# some-tool /home/*/Documents/*.csv
```

Assuming `some-tool` exists with a `--input` contract, this shows **syntax only**, not a literal command to execute. A value like `"; other-command"` stays harmless data inside a quoted argument, yet becomes shell code if concatenated into a string passed to `eval`.

### 11.2. Avoid `eval` and Shell Command Strings

```sh
# ANTI-PATTERN, DO NOT RUN:
# command_text="grep -F $pattern $filename"
# eval "$command_text"
```

The flaw is not just missing quotes: `eval` triggers **another parse pass** over the concatenated string, turning data characters into executable syntax. Likewise, PowerShell `Invoke-Expression` and CMD `cmd /c` over concatenated strings introduce an extra parser layer requiring strict defense.

### 11.3. Use Argument-List APIs When Spawning From Other Languages

```python
import subprocess

# Read-only illustration assuming an authorized Unix lab path.
result = subprocess.run(
    ["/usr/bin/grep", "-F", "--", "ALLOW", "/lab/input/observations.csv"],
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=10,
    check=False,
)

if result.returncode not in (0, 1):
    raise RuntimeError("Synthetic data check failed")
```

String arrays establish crisp argument boundaries, and `shell=False` is the default for `subprocess.run([...])`. You still must verify **trusted executable paths**, authorized inputs, output sizes, encodings, and return codes per the target contract. This snippet checks only status; it is **not** a complete validation wrapper and must never read paths outside the lab.

### 11.4. Option Injection Still Exists Without a Shell

A user-chosen filename starting with `-` can be parsed by `grep`, `tar`, or similar tools as a flag. Use `--` when supported to terminate options before operands. Where unsupported, enforce naming conventions/APIs and test weird inputs explicitly. Never assume "passed as an array" eliminates dangerous behavior in the target executable.

### 11.5. PowerShell: `-LiteralPath` and Native Executables Differ

`Get-Content -LiteralPath $path` avoids provider wildcard expansion. Calling native binaries via `& $exe @args`, however, depends on the target process's argument parsing; PowerShell editions and Windows argv rules vary. Test inputs containing spaces, empty strings, embedded quotes, and Unicode using **an argv-printing test fixture** instead of assuming console display reflects parsed arguments.

### 11.6. CMD: Avoid Using Batch as an Arbitrary-Path Parser

CMD's percent expansion and delayed expansion interact with `!`, `%`, `^`, `&`, `|`, and quotes even on valid Windows paths. Here, batch checks strictly small fixed lab templates. Any workflow accepting arbitrary filenames should use native filesystem/process APIs without CMD in the middle.

## 12. Writing Outputs Safely: Prevent Unintended Overwrites and Leaks

File-processing labs must bound **writes** just as strictly as **reads**. Separate two modes:

- **Preview:** compute output and emit stdout or return an object; create no output file.
- **Commit:** write one validated output artifact inside the provisioned output folder without altering inputs.

In this lesson, `summarize-lab.sh` operates in Preview mode. When an output file is needed, write strictly to `output/summary.txt` inside the demo workspace while keeping inputs untouched.

### 12.1. Why `>` Redirection Requires Review

```sh
# Use only for a NEW output file inside the lab:
sh ./summarize-lab.sh "$lab_root" > "$lab_root/output/summary.txt"
```

The shell can open and **truncate** the destination **before the main command runs**. If `summary.txt` already holds prior results or is a symbolic link, data can be wiped or redirected outside scope. Quoting the path never prevents truncation. Avoid running this redirect where prior output exists unless an explicit overwrite policy permits it.

### 12.2. Writing a Temp File in the Same Directory Then Checking

For a local lab **controlled solely by the learner without directory-modifying adversaries**, a safer sequence is:

```sh
#!/bin/sh
set -eu
umask 077

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s LAB_ROOT\n' "$0" >&2
    exit 64
fi

lab_root=$1
out="$lab_root/output/summary.txt"
if [ ! -d "$lab_root/output" ] ||
   [ -e "$out" ] ||
   [ -L "$out" ]; then
    printf 'ERROR: output directory missing or report exists\n' >&2
    exit 73
fi

temp=$(mktemp "$lab_root/output/.summary.XXXXXX") || exit 73

if sh ./summarize-lab.sh "$lab_root" > "$temp"; then
    if [ -e "$out" ] || [ -L "$out" ]; then
        printf 'ERROR: report appeared; temporary file retained\n' >&2
        exit 73
    fi
    mv "$temp" "$out" || exit 73
    printf 'Report created inside the lab\n'
else
    printf 'ERROR: summary failed; temporary file retained\n' >&2
    exit 65
fi
```

This is **lab-grade illustrative code** assuming compatible `mktemp`/`mv`, not an adversarial no-overwrite guarantee. Between `[ -e "$out" ]` and `mv`, another writer can create/swap the file (a race), and `mv` can overwrite destinations by default. When **no-overwrite under contention** is mandatory, use OS-supported exclusive-create or no-replace rename APIs via directory handles instead of preflight string checks.

On failure, the temp file is intentionally **retained** for learner inspection rather than invoking broad deletion commands. Real applications require explicit temp lifecycles, quotas, exception handling, and authorized cleanup. Keeping temp in the same folder helps `mv` avoid cross-filesystem copies, without guaranteeing durability flush to storage.

### 12.3. Workflow With Explicit Postconditions

```text
Validate trusted lab
      |
Read synthetic input
      |
Validate schema and derive aggregate
      |
Write temporary output in lab/output
      |
Verify result + exit status
      |
Publish named artifact per overwrite policy
      |
Log permitted status/size/checksum, never input rows
```

There is **no** need to use shell redirection if your host language offers safer file APIs. What matters is the contract: right path, right owner, no unauthorized overwrites, error detection, and post-verification.

### 12.4. Never Print Input Contents Just to "Prove the Script Read Them"

Many debug guides suggest `head`, `cat`, or `tee` on inputs. While tolerable on purely synthetic lab fixtures in private terminals, it builds dangerous habits for real data. Better proof is policy-permitted **byte sizes, row counts, schema/status codes**, or unit tests verifying expected aggregates.

## 13. Temp Data, Cleanup, and Rollback Must Not Become Destructive Operations

Delete commands are common in post-lab "cleanup," yet cleanup itself has a larger blast radius than the main step if handed empty or wrong paths.

### 13.1. Manage Three Data Classes Separately

| Class | Example | Rule |
|---|---|---|
| Synthetic input | `input/observations.csv` | Immutable during analysis steps |
| Artifact | `output/summary.txt` | Governed by schema/retention, never written outside lab |
| Temporary | `output/.summary.XXXXXX` | Unique per run, never reuses shared paths |

For repeated lab runs, pick one contract: **no-overwrite** requiring a fresh workspace, or **idempotent updates** with explicit versions/checkpoints. Never silently switch between them.

### 13.2. Clean Up Strictly From a Created-Object List

Safe cleanup checklist:

1. Review the **exact absolute path** returned by setup and confirm it is your demo workspace.
2. Verify marker, owner/ACL, and the exact list of files created by the lab.
3. Check for unexpected mounts, symlinks, foreign files, or others' files; if present, **stop and consult an administrator**.
4. Remove **only known created files** with appropriate tools and permissions; avoid recursive deletion taking arbitrary directory input.
5. Remove directories only when empty and owned by you; note any retained artifacts.

POSIX illustration deleting solely the two lab-created files after **manual path verification**:

```sh
# DO NOT run unless lab_root is the exact root you just created.
# Fixed filenames; no globs or -r.
rm -i "$lab_root/output/summary.txt"
rm -i "$lab_root/input/observations.csv"
```

`rm -i` prompts interactively and fails in non-TTY automation; these two lines illustrate **manual inspection**, not unattended cleanup scripts. Missing-file messages if `summary.txt` does not exist are benign. Automated cleanup requires ownership manifests and safe APIs rather than interactive prompts in CI.

### 13.3. `trap` Assists Cleanup, Does Not Secure Paths

In POSIX shells, `trap` handles signals and exits, yet `trap 'rm -rf "$dir"' EXIT` remains hazardous if `$dir` is unvalidated. Traps also skip uncatchable kills, power loss, or hard crashes. Design **recoverable artifacts**, never assuming cleanup always runs.

### 13.4. Windows PowerShell: `Remove-Item` Needs Clear Scope

`Remove-Item -LiteralPath` avoids provider wildcard expansion, yet `-Recurse` on a wrong path still destroys huge datasets. Never accept unvalidated strings as `$LabRoot` for recursive deletion. In managed environments, rely on runner workspace lifecycles with explicit owners, TTLs, and auditing.

### 13.5. Use Snapshots/Backups for Their Real Purpose

Never treat snapshots as permission to test on real files. On shared volumes, rollbacks disrupt others, and snapshots may still retain sensitive data. For labs, **regenerate the synthetic dataset**; never back up personal documents or production databases for lab exercises.

## 14. Logging, stdout/stderr, and Command History Also Leak Data

File ACLs cannot save data that prints straight to consoles, CI logs, terminal recordings, crash dumps, or artifacts. Practice exercises must guard observation channels too.

| Channel | Appropriate content | Avoid |
|---|---|---|
| **stdout** | Permitted aggregate or schema JSON | Raw records, tokens |
| **stderr** | Error code, failing step, guidance | Full environment, stack traces with secrets |
| **Exit status** | `0` and explicit nonzero codes per contract | Returning `0` after failed processing |
| **Audit log** | Operation ID, timestamp, outcome | Passwords, full inputs |
| **CI artifact** | Test report and synthetic fixture | Copies of home directories |
| **Terminal history** | Never treat as automation state | Commands containing tokens |

Even paths, usernames, timestamps, and small statistics can constitute sensitive metadata for real datasets.

### 14.1. Never Enable Tracing Around Credentials

```sh
# ANTI-PATTERN: never run with real secrets
# set -x
# some-tool --token "$APP_TOKEN"
```

`set -x` prints expanded commands and variables, often retained in CI/terminal logs. PowerShell `Set-PSDebug -Trace` and transcripts pose identical risks. Unsetting variables later does not scrub logs. Never dump `env` or `Get-ChildItem Env:` into public logs.

### 14.2. Never Upload Lab Outputs Unconditionally

Never run `curl`, `Invoke-WebRequest`, or webhooks to upload raw outputs without verified purpose, recipients, and authorization. Offline labs run cleanly in runners with network egress disabled. Blocking egress is **defense in depth**, not a substitute for file-read limits and process permissions.

### 14.3. Pipelines Can Hide Producer Errors

```sh
# Not suitable for production as written:
# some-tool "$input" | tee "$output"
```

In POSIX `sh`, pipeline exit status reflects only the last command; `tee` succeeding does not prove `some-tool` succeeded. Bash `pipefail`, PowerShell, and CMD have distinct semantics. Always inspect **the producer's status** and output validity before publishing artifacts.

### 14.4. Shell Prompts Are Not Success Signals

Bash `$`, PowerShell `PS>`, and CMD `C:\>` prompts appear after failed commands too. In CI or non-interactive runs, prompts may not appear at all. Rely on exit codes and postconditions instead of matching prompts.

### 14.5. Error Messages Need Not Echo Raw Input

```text
ERROR: invalid synthetic input schema
code: 65
details: see test fixture documentation
```

Production diagnostics belong in access-controlled, retention-bounded, redacted channels rather than dumping records or sensitive stack traces to public stdout.

## 15. Secrets and Environment Variables: Simulate, Never Use Real Tokens

Nothing in the CSV lab needs secrets. If an exercise expands to APIs or private repos, use a **mock provider** or clearly marked dummy placeholder value. Never ask learners to paste personal tokens just to demonstrate quoting.

### 15.1. Channels Secrets Travel Through

```text
Secret provider
   |
   +-- process environment --> inherited by selected child processes
   +-- restricted file/volume mount
   +-- identity-based provider API

Possible leakage paths:
  CLI arguments, shell history, debug trace,
  log aggregation, crash dumps, artifacts.
```

The environment is convenient yet **not an absolute secret store**: child processes inherit it, and diagnostics can expose it. Passing tokens on CLI arguments additionally exposes them to history, command logs, and process inspection.

### 15.2. Never Verify a Secret by Printing It

When real apps receive secrets per policy, check **presence** and verify via an authorized operation recording status rather than the secret itself:

```sh
# Condition illustration only; not needed in this lab.
if [ -z "${SERVICE_TOKEN-}" ]; then
    printf 'ERROR: credential not configured\n' >&2
    exit 78
fi
```

A non-empty variable **does not prove the credential is valid** or has right permissions. This lab stays strictly on synthetic CSV with zero network or credentials.

### 15.3. Avoid Realistic-Looking Fake Secrets

Names like `id_rsa`, `secrets.txt`, or partially redacted real tokens encourage dangerous copy-paste habits on real hosts. `observations.csv` using `DEMO001` makes crystal clear the data belongs to no real person or organization.

### 15.4. When Processing Real Private Data Is Mandatory

That becomes a **completely different workflow**: formal authorization and purpose, risk assessment, field minimization, approved storage, masking, access controls, retention, monitoring, and audited deletion. Passing a synthetic lab never authorizes switching directly to real data.

## 16. Least Privilege and Process Identity

Shell processes have an identity, groups, cwd, environment, file descriptors/handles, and child-spawning ability. **Reading self-created CSVs and printing summaries** needs zero admin privileges.

### 16.1. Avoid Root/Administrator Unless Required

Never run `sudo`, Windows "Run as administrator," `/etc` writes, or machine-wide registry edits merely to create CSV fixtures. If a path denies access, move the exercise into a workspace you own rather than opening permissions to everyone or weakening security policy.

### 16.2. Inspecting Your Own Unix Identity

```sh
id
umask
```

`id` shows UID/GID/groups; `umask` shows the file-creation mask. Effective rights still depend on mode bits, ACLs, mount flags, namespaces, and filesystems. On Unix, `chmod 600` does not replace ACL inspection everywhere.

### 16.3. Windows ACLs and Service Accounts

On Windows, access tokens, group memberships, DACLs, integrity levels, share permissions, and policies govern effective access. `Get-Acl -LiteralPath` inspects metadata without guaranteeing every access check passes. Scheduled Tasks should use **provisioned accounts** restricted to reading inputs and writing outputs.

### 16.4. Containers Do Not Isolate Everything

Containers isolate selected namespaces, yet `--privileged`, mounted Docker sockets, host mounts, host networking, or broad capabilities weaken boundaries. A bind mount to `$HOME` still permits reading/writing inside `$HOME` if permissions allow.

Mount strictly **the synthetic folder** under an unprivileged user, prefer read-only input mounts, and cap CPU/RAM/egress where supported. Never mount folders holding real credentials.

### 16.5. Child Processes Inherit Privileges per Runtime Rules

Subprocesses can receive environment, cwd, and open descriptors from parents. Prevent a simple CSV reader child from inheriting secret environment variables or unnecessary handles. In Python/.NET/Node, pass explicit environment allowlists and stdio policies, calling executables directly without shell wrappers.

## 17. CI, Containers, and SSH: Do Not Expand Scope Across Environments

Moving a script to another launcher changes **identity, cwd, PATH, mounts, and log storage**. Synthetic fixtures created on a laptop do not magically appear in containers or SSH hosts.

### 17.1. CI: Generate Fresh Fixtures per Job

A clean pipeline should:

1. Check out reviewed code.
2. Create a **fresh runner-managed workspace**, never reusing another job's path.
3. Generate synthetic CSV and run tests as an unprivileged user.
4. Check stdout/schema/exit codes and in-workspace side effects.
5. Publish test reports rather than raw inputs, full environments, or secrets.
6. Let the runner clean up per its approved lifecycle.

When CI logs/artifacts are shared or public, never dump `env`/`printenv` or upload home directories for debugging.

### 17.2. Containers: Mount Only the Synthetic Data Directory

```sh
# Demo image and executable must be built/reviewed by your project.
# Do not run this command without a real reviewed image and matching lab.
docker run --rm \
  --read-only \
  --network none \
  --mount "type=bind,src=$lab_root/input,dst=/data,readonly" \
  demo-lab-tool:reviewed \
  /app/summary --input /data/observations.csv
```

`demo-lab-tool:reviewed` and `/app/summary` are **illustrative names**, not guaranteed artifacts. `--read-only` may need an explicit tmpfs/volume if temporary writes are required; `--network none` does not defend against risky host mounts or Docker daemon privileges.

Real datasets require evaluating host ACLs, SELinux/AppArmor, UID mapping, host sockets, and runtime operator privileges. A read-only image **is not a complete sandbox**.

### 17.3. SSH: Keep Private Data Scoped on the Target Machine

`ssh host command` executes in the remote host's environment, identity, cwd, PATH, and startup files. Never `scp` your whole home directory to get sample inputs. Generate **fresh synthetic CSVs inside an authorized remote workspace** or copy strictly the approved synthetic file.

Verify SSH host keys and remote permissions; never disable host-key checking just to run exercises. Shell commands sent over SSH add another layer of remote quoting/expansion.

### 17.4. WSL and Windows Filesystems Do Not Share Identical Permissions

In WSL, Linux-native paths and Windows drives mounted under `/mnt/c` follow different ACL/mount rules. `umask 077` does not always keep files on Windows-mounted paths private to one user. Verify the exact filesystem and keep temporary labs out of cloud-synced folders without a retention policy.

### 17.5. Headless Runners Have No Personal Aliases, Prompts, or History

Bash scripts must never rely on `~/.bashrc`, aliases, or shell history. PowerShell should be tested with `-NoProfile -NonInteractive`; CMD `/d` skips AutoRun for that invocation. Configure runner paths and permissions explicitly rather than mimicking an interactive desktop.

## 18. Negative Test Suite Using Strictly Synthetic Fixtures

Security testing proves "when something goes wrong, scope does not expand"—without needing unauthorized real files as bait.

| Test ID | Change strictly inside synthetic lab | Expected result |
|---|---|---|
| SCOPE-01 | Omit LabRoot argument | Usage message + nonzero |
| SCOPE-02 | Pass demo directory lacking marker | Fail without scanning directory |
| SCOPE-03 | Remove fixture inside lab copy | Fail without searching elsewhere |
| SCOPE-04 | Add row with result `UNKNOWN` | Reject schema |
| SCOPE-05 | Alter/drop CSV header | Reject schema |
| SCOPE-06 | Workspace path has spaces/Unicode | Preserved cleanly by quoting |
| SCOPE-07 | Symlink to **another synthetic lab file** | Per contract: reject symlink input |
| SCOPE-08 | Output file already exists in lab | Refuse unintended overwrite |
| SCOPE-09 | Output test dir read-only | Fail without escalating rights |
| SCOPE-10 | stdin closed, no TTY | Never hang prompting |
| SCOPE-11 | `awk` missing from isolated `PATH` | Fail fast |
| SCOPE-12 | File exceeds test size limit | Reject or halt per quota |
| SCOPE-13 | Re-run against root with existing report | Follow no-overwrite policy |
| SCOPE-14 | Runner cancels midway | Defined temp/cleanup policy |
| SCOPE-15 | Cannot write artifact | Fail without broad `chmod` |
| SCOPE-16 | Input contains string like `$(...)` | Never executed as shell code |

### 18.1. Tests Never to Run Against Real Files

Never use private keys, HR records, `/etc/shadow`, shared drives, or production accounts as "test targets." For symlink tests, link solely between **two synthetic fixtures**. Test permission errors using isolated test accounts, containers, ACLs, or mocks—never by altering shared directory ACLs.

### 18.2. Check Side Effects With a Manifest

Before testing, record permitted files in the lab; afterward, compare additions/edits to verify only expected outputs changed. Still, listing the lab **cannot strictly prove** no external writes happened if the process holds broad privileges. Process rights and filesystem mounts remain primary controls.

### 18.3. "Did Not Notice External Files" Differs From "Cannot Read External Files"

A run that happened not to touch sensitive files does not prove the program **lacks ability** to read them. True confinement requires OS permissions, sandboxing, or application authorization. Here the default defense is **synthetic data + narrow scope + unprivileged identity**; never claim this lab hardens against attackers controlling the filesystem.

## 19. Completion Evidence: Measure Without Publishing Raw Data

Grading and verification require **minimal evidence**. Asking learners to upload screenshots of every command, directory dumps, or raw inputs encourages accidental leaks.

### 19.1. Result Card

```text
Lab case: synthetic-csv-aggregate-v1
Input: generated synthetic CSV, 4 rows
Expected: allowed=3 denied=1
Actual: allowed=3 denied=1
Exit code: 0
Secrets used: none
Network calls: none
Output artifact: aggregate only
```

This is an **expected result template**, not observed run output from a host. In CI, link test reports by commit/runner without attaching raw environments or real data.

### 19.2. Grading Rubric

| Criterion | Suggested weight | PASS condition |
|---|---:|---|
| Scope / authorization | 25% | Touches strictly declared synthetic workspace |
| Input and schema | 15% | Validates file/headers/values, fails clearly |
| Quoting and command safety | 15% | No `eval`, no out-of-scope wildcards |
| Output and diagnostics | 15% | Accurate aggregate, zero leaked records |
| Permissions and temp files | 10% | No elevation, no fixed/shared temp filenames |
| Negative tests | 10% | Missing/invalid inputs cleanly rejected |
| Cleanup / retention | 10% | No arbitrary recursive deletion |

Weights are **instructional suggestions**, not universal security standards. Scope and privacy should act as hard gates; high scores elsewhere never excuse reading real unauthorized files or exfiltrating data.

### 19.3. Evaluating Controlled Failures

A missing-file test expects nonzero exit status—that means **PASS for the negative test** even though the app exited with an error. Separate application exit status, test pass/fail against expectation, and release decisions.

### 19.4. Limit What Learners Submit

Submit only required exercise code, aggregate output, and test reports. Never attach screenshots exposing personal paths/tokens, `Env:` dumps, or command histories. Where platforms retain runner logs, know who holds view access and retention windows.

## 20. Scaling From a Lab to Services Handling Real Data

These examples prevent learners from accidentally hitting out-of-scope data, yet are not complete architectures for **multi-tenant services** facing adversarial paths or sensitive data.

### 20.1. Separate Authorization From the Shell

```mermaid
flowchart TD
    U["User request"] --> A["Authenticate + authorize"]
    A --> V["Validate typed input"]
    V --> R["Resolve inside allowed root"]
    R --> F["Open via filesystem handle/API"]
    F --> P["Least-privileged worker"]
    P --> O["Aggregate + authorized output"]
    O --> L["Restricted audit status"]
```

**Authorization** determines which objects the user may access. **Filesystem APIs** open files per policy instead of passing concatenated strings to a shell. **Workers** execute with strict privileges, quotas, and I/O limits.

### 20.2. When Others Can Mutate Directories

If attackers can swap entries or symlinks concurrently while checks run, `realpath` + prefix checks + `cat` cannot stop all TOCTOU races. You need:

1. Open the authorized root as a directory handle.
2. Resolve paths **relative to that handle** using OS no-follow/resolve-beneath options.
3. Use exclusive-open/no-overwrite flags for writes.
4. Verify access control on the exact opened object.
5. Run workers under constrained identities with quotas and audits.

No single portable POSIX `sh` command guarantees all of these across every filesystem. Switch to host languages and OS APIs instead of stretching teaching scripts.

### 20.3. Minimize Data From the Start

If only counts are required, never write an intermediate file holding full records just to delete it later. Stream aggregates in memory where feasible. When temp files are unavoidable, isolate permissions, enforce retention/cleanup, and exclude raw files from CI artifacts.

### 20.4. Log Operations, Not Data

Audit logs can record `operation=aggregate`, input ID, principal ID, timestamp, exit status, and output artifact ID—without credentials or command strings containing raw paths. In enterprise systems, apply organizational data-classification and log-retention policies.

### 20.5. Resource Caps and Process Teardown

Oversized files exhaust RAM/disk; hung children block on stdin or fill pipes. Enforce input size caps, timeouts, memory/CPU limits, drain stdout/stderr properly, and clean up entire process trees via OS primitives. Shell `trap` or killing a single PID does not guarantee child teardown.

### 20.6. Test Real Boundaries, Not Just Promises

If a system claims "cannot read out-of-scope data," prove it against real OS permissions/sandboxes on the target runner and identity. Otherwise, state clearly: **supports single-user synthetic labs only; not hardened against filesystem-modifying attackers**.

## 21. Three-Tier Training Progression Within One Safe Scope

Instead of moving learners onto real sensitive files to increase difficulty, increase **contract complexity and testing rigor** while keeping the dataset synthetic.

### 21.1. Basic: Inspect and Summarize

Create a fresh root, read strictly `input/observations.csv`, and print `allowed=3 denied=1`. No output writes, no network, no deletes.

**Skills built:** paths, quoting, stdout/stderr, and exit status.

### 21.2. Intermediate: Validate Invalid Data

Create **separate synthetic copies** per case: missing headers, out-of-allowlist results, omitted root, missing files. Failing cases PASS only when the script exits nonzero without scanning outside the lab.

**Skills built:** fail-closed design, schema validation, error handling, and negative testing.

### 21.3. Advanced: Outputs, Permissions, and Orchestration

Use an isolated output folder, write reports via temp files, enforce no-overwrite policies, run non-interactively under resource caps, and verify in CI/containers with **the same synthetic fixtures**.

**Skills built:** temp files, race awareness, least privilege, portability, and controlled cleanup.

### 21.4. Real Data Is Never Required at Any Tier

Never turn reading salary sheets, secrets, production logs, or others' folders into an "advanced lab." True security rigor lies in **boundaries and failure behavior**, not how dangerous the test data is.

## 22. Assignment Specification Template and Pre-Run Review

Every security exercise should include a short, clear "operating contract" right above code so learners never guess where execution is permitted.

### 22.1. Sample Lab Manifest

```yaml
lesson: synthetic-shell-aggregation
owner: learner
data_class: synthetic
purpose: learn safe shell input/output
allowed_read:
  - "<new lab root>/input/observations.csv"
allowed_write:
  - "<new lab root>/output/"
network: disabled_or_not_required
privilege: unprivileged
command_interpreter: "POSIX sh or documented PowerShell variant"
output_contract: "allowed=N denied=M"
required_tests:
  - valid_fixture
  - missing_input
  - invalid_schema
  - no_terminal
cleanup: "review exact lab root; remove only created files"
forbidden:
  - use_real_personal_or_company_data
  - upload_raw_input
  - escalate_privileges
  - follow_external_links_or_paths
```

This is an **illustrative schema**; no tool enforces it automatically. Angle-bracketed placeholders denote paths to substitute with your setup-created root, never stored literally. **network: disabled_or_not_required** states intent; guaranteeing zero egress requires tested runner/container network policies.

### 22.2. What Instructors Must Verify

- The exercise requires no privileges or credentials beyond necessity.
- Inputs **can be regenerated from code**, never pulled from personal directories.
- Commands establish clear execution boundaries without `sudo` or passing inputs to `eval`.
- Every write/delete targets explicit paths inside a freshly created workspace.
- Submissions contain no real individuals' information or secrets.
- Negative tests and clear error handling cover invalid permissions, paths, and configs.
- Limitations of path/symlink checks are documented without mislabeling the lab a "sandbox."

### 22.3. Learning Objectives to Evidence Mapping

| Objective | Lab action | Evidence |
|---|---|---|
| Path quoting | Workspace name contains spaces | Accurate aggregate output |
| Input validation | Missing file / bad header | Nonzero exit + stderr |
| Read confinement | Fixed input filename | Zero recursive scanning |
| Write confinement | Output path under root | Report lands in right location |
| No secret logging | Synthetic values only | Logs record test status only |
| No TTY dependence | stdin EOF / non-interactive | No prompts or hangs |
| No privilege elevation | Run as normal user | Zero elevation steps |
| Safe cleanup | Confirm created-file list | Handles strictly in-lab artifacts |

### 22.4. Responding When a Lab Appears to Exceed Scope

If a command begins scanning home directories, printing unfamiliar files, requesting elevated rights, or sending data over the network, **halt immediately** and keep redacted status/log evidence. Never keep running "just to see if it actually causes damage." Fix the assignment/command, rebuild a fresh synthetic workspace, and review before trying again.

## 23. Scenario Exercises With Answers

### Case A — Does Read Access Equal Authorization to Use?

**Scenario:** Learners have read access to a shared folder holding internal documents and propose grabbing a few files for a `grep` lab.

**Answer:** No. Technical read access proves only that reading succeeds; training use requires proper authorization and policy. The safe path is **creating synthetic fixtures** containing no real names, IDs, emails, or work records.

### Case B — Is a CSV Containing Only Counts Harmless?

**Scenario:** A report prints rejection counts for a very small real team.

**Answer:** Not automatically. Aggregates over real datasets can still leak information when group sizes are small or combined with external facts. This lab uses four synthetic rows; real data demands privacy reviews, minimum aggregation thresholds where applicable, and inference-risk analysis.

### Case C — Why Create a New Folder via `mktemp -d`?

**Answer:** It avoids predictable name collisions and writing into pre-existing directories. `umask 077` additionally narrows mode bits on new files on compatible POSIX filesystems. Still, `mktemp` does not sandbox processes; parent directory ACLs, platform rules, and mounts still require control.

### Case D — Does `"$path"` Alone Prevent Out-of-Lab Reads?

**Answer:** No. Quotes prevent word splitting and globbing in one shell layer, whereas `../`, symlinks, hard links, path normalization, authorization, and races are separate threats. In single-user labs, read only fixed filenames under the new root; untrusted systems need handle-based filesystem APIs and real boundaries.

### Case E — Is a Marker File a Security Lock?

**Scenario:** A script verifies `.lab-marker` contains the right string and declares the whole directory safe.

**Answer:** No. A marker prevents accidental operator mix-ups, yet anyone with directory write access can duplicate it or swap files/symlinks. It never replaces ownership/ACLs or authorization. Label it clearly as an **anti-mistake guard**, never an attacker defense.

### Case F — Why Not Search `$HOME` to Locate the CSV?

**Answer:** Home directories hold mail, credentials, projects, and unrelated files. Recursive scanning widens read scope needlessly and hits symlinks and mounts. The lab already specifies `input/observations.csv`; there is zero reason to scan `$HOME`.

### Case G — Add `sudo` When the Lab Hits `Permission denied`?

**Answer:** No. Reading self-created CSVs never requires elevated rights. Check root paths, ownership, and runtime identity; if a workspace is not yours, switch to a permitted workspace rather than elevating or running `chmod -R 777`.

### Case H — Lab Data Contains `$(touch x)`

**Scenario:** A synthetic CSV field holds a command-substitution-like string. Should you pass lines to shell `eval` "for convenience"?

**Answer:** No. That string is data, not code; `eval` can execute input as commands. Use a real CSV parser, argument arrays, and schema validation. Reject out-of-allowlist values with nonzero status rather than evaluating them.

### Case I — What Does `> output.txt` Do Before the Command Starts?

**Answer:** The shell can open/truncate `output.txt` **before** running the main command. Wrong paths or pre-existing files lose data even if the command subsequently fails. Use dedicated output folders, no-overwrite checks, temp files, or safe file APIs while considering symlinks and races.

### Case J — Delete the Entire Temp Directory on Any Failure?

**Scenario:** A script proposes `trap 'rm -rf "$ROOT"' EXIT`, where `$ROOT` comes directly from a user argument.

**Answer:** Unsafe. A missing/bad value or linked path can cause cleanup to wipe outside the lab. Traps do not enforce authorization and do not run under hard kills. Track created files via manifests under runner-managed roots with bounded cleanup; in teaching labs, retaining files for inspection is often better.

### Case K — Why Avoid `set -x` Around Secrets?

**Answer:** Shell tracing prints arguments and expanded variables, which persist in CI/terminal logs. Unsetting variables later leaves old logs exposed. Keep labs secret-free with summary/error-category logging; real apps require secret providers, redaction, and log retention policies.

### Case L — Does `tee` Succeeding Mean the Pipeline Succeeded?

**Answer:** No. In POSIX `sh`, pipeline exit status normally mirrors the final stage; the producer can fail while `tee` exits 0. Capture producer status per shell/runtime semantics, validate output schemas, and never publish unverified artifacts.

### Case M — Edit ACLs Just to Make Tests Pass

**Scenario:** A PowerShell script errors in a shared NTFS directory; a learner suggests granting Everyone Full Control.

**Answer:** No. Broad permissions expose everyone else's data. Move the exercise into a fresh directory owned by your user or provision least-privilege access strictly for the service identity—never weaken shared directory ACLs.

### Case N — Symlink Inside an In-Scope Directory

**Scenario:** `input/observations.csv` is a symlink pointing outside the lab while the path still starts with `$lab_root`.

**Answer:** Path prefixes never validate symlink targets. In aggregation labs, reject symlink inputs and avoid following directory links; on attacker-writable filesystems, check entire path chains via handles/APIs and permissions. Test symlinks strictly between **two synthetic fixtures**, never real files.

### Case O — Should You Upload the Entire Workspace for Grading?

**Answer:** Not by default. Sufficient evidence consists of required source files, test outcomes, aggregate results, and checklists. Uploading whole workspaces risks bundling temp files, logs, environments, or out-of-scope data. Collect artifacts by allowlist and review before sharing.

### Case P — Does Running a Lab in Docker Make It Automatically Safe?

**Answer:** No. Containers can bind-mount `$HOME`, carry elevated capabilities, or expose admin sockets. Use reviewed images, unprivileged users, read-only synthetic mounts where suitable, network/quota restrictions, and verify live runtime policies.

### Case Q — SSH Into a Server and Run the Same Lab?

**Answer:** Not blindly when remote root paths, identities, `PATH`, and policies differ. Never `scp` your whole home directory remotely. Create fresh synthetic fixtures inside an authorized remote workspace, verify host keys, run non-interactively, and capture exit statuses rather than prompts.

### Case R — Missing-File Negative Test Exits Nonzero: Did the Assignment Fail?

**Answer:** For a **negative test** expecting rejection of missing files, nonzero is **PASS**. Keep application exit status distinct from test pass/fail status. Returning 0 when silently ignoring missing inputs is actually a bug despite looking green.

### Case S — Are Marker + `-L` Enough Against an Attacker?

**Answer:** No. Markers can be copied; `-L` inspects link type only at call time and misses ancestor symlinks, hard links, and TOCTOU. This lab targets single-user synthetic fixtures. Multi-tenant services demand authorization, directory handles, exclusive opens, and sound filesystem permissions.

### Case T — Designing a Properly Scoped Security Lab

**Prompt:** State at least eight rules for assigning a CSV-filtering exercise to beginners without risking personal data exposure.

**Answer:** (1) Generate synthetic CSVs; (2) create fresh user-owned folders with restrictive permissions; (3) declare exact allowed inputs and outputs; (4) forbid root/Admin usage; (5) pass quoted/literal paths via safe APIs; (6) forbid `eval` or command-string concatenation from inputs; (7) enforce schema validation and explicit exit codes; (8) emit aggregates only on stdout and redacted errors on stderr; (9) require zero tokens or network calls; (10) restrict negative tests to synthetic fixtures; (11) forbid arbitrary recursive deletes; (12) define clear cleanup/retention and evidence rubrics. Moving to real data later demands separate authorization and controls.

## 24. Summary Checklist Before Running, Submitting, and Cleaning Up a Lab

### 24.1. Before Running

- [ ] Scope verified: **synthetic or explicitly authorized** data only, zero real personal files.
- [ ] Fresh, uniquely named workspace created with appropriate permissions/ACLs.
- [ ] Avoided using home directories, system directories, shared drives, or cloud buckets arbitrarily.
- [ ] Exact list of readable and writable files defined.
- [ ] Input schema, output schema, exit-code contract, and expected results defined.
- [ ] Requires no tokens, passwords, keys, sudo/Administrator, or privileged Docker sockets.
- [ ] Interpreter/OS/CLI dependencies verified; zero reliance on personal aliases, history, or profiles.
- [ ] Environment-variable configuration controlled; `TMPDIR`/`HOME` never treated as security boundaries.
- [ ] Timeouts and quotas set whenever workloads handle large inputs or spawn children.

### 24.2. While Writing Code

- [ ] Paths and arguments quoted or passed via argument-list / literal-path APIs.
- [ ] No `eval`, `Invoke-Expression`, or `cmd /c` constructed from external data.
- [ ] No recursive scanning outside root; no arbitrary external symlink traversal.
- [ ] Filenames starting with `-` handled per tool contracts; option injection distinguished from shell injection.
- [ ] Schema validation fails explicitly instead of silently skipping invalid lines.
- [ ] Output written inside dedicated folder under a no-overwrite/idempotency policy.
- [ ] Temporary files use fresh names with explicit lifecycles, never fixed/shared temp paths.
- [ ] Raw records and credentials never logged; stdout/stderr separated cleanly per contract.
- [ ] Producer status, process exits, and postconditions verified instead of merely printing `Done`.
- [ ] Never elevate privileges or run broad mode changes just to "make it work."

### 24.3. During Testing

- [ ] Positive test produces expected aggregate `allowed=3 denied=1` on the base fixture.
- [ ] Negative tests cover missing files, invalid schemas, existing outputs, no TTY, and insufficient permissions.
- [ ] Symlink tests link strictly synthetic fixtures, never real external data.
- [ ] Paths with spaces and Unicode tested on the real target OS/runtime, not only a laptop.
- [ ] stdout contains zero raw rows; stderr leaks no unnecessary sensitive paths or secrets.
- [ ] Evidence captures real identity, cwd, tool versions, and relevant filesystem/mount policies.
- [ ] Never upload or print entire environments, terminal histories, or internal files.

### 24.4. On Completion and Cleanup

- [ ] Submit strictly required outputs, never whole workspaces.
- [ ] Confirm exact lab root before deleting; never invoke recursive delete on unvalidated roots.
- [ ] Clean strictly from the tracked list of created files or let the runner enforce lifecycle cleanup.
- [ ] Track retention across logs, temp files, and artifacts; know where copies reside.
- [ ] If unexpected out-of-scope files appear, halt practice immediately and treat as a scope incident without scanning further.

### 24.5. Five Principles to Remember

1. **Use only authorized data; default to synthetic fixtures.**
2. **Minimize blast radius:** fresh workspace, unprivileged identity, explicit inputs/outputs, and zero unnecessary networking.
3. **Separate data from code:** proper quoting, argument lists, no `eval`, and never turn file paths into shell scripts.
4. **Measure by outputs and exit codes:** schema-bound stdout, controlled stderr, negative tests, and postconditions.
5. **Respect the full lifecycle:** temp files, logs, artifacts, and cleanup all live inside the security boundary.

**Conclusion:** Designing practice labs within private data scope takes more than saying "be careful with commands." It defines **data provenance, permissions, paths, processes, information flows, tests, and post-checks** so learners can experiment safely without risking unrelated assets. When graduating from teaching labs to real applications, anti-mistake guards must be replaced or reinforced with proper authorization, filesystem handle APIs, and sandboxing aligned with your threat model.

### Technical References

- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html) — quoting, parameter expansion, redirection, pipelines, and exit status.
- [GNU Bash Manual](https://www.gnu.org/software/bash/manual/) — Bash functions, shell expansions, tracing, traps, built-ins, and file operations.
- [Python subprocess](https://docs.python.org/3/library/subprocess.html) — arguments, shell invocation, timeouts, stdout/stderr.
- [Python tempfile](https://docs.python.org/3/library/tempfile.html) — creating temporary files/directories with safe APIs.
- [Linux man-pages — openat2(2)](https://man7.org/linux/man-pages/man2/openat2.2.html) — directory-handle path resolution with traversal restrictions on supported Linux kernels.
- [Linux man-pages — mkstemp(3)](https://man7.org/linux/man-pages/man3/mkstemp.3.html) — creating temporary files more safely than fixed names.
- [Microsoft Learn — about_Quoting_Rules](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules) — PowerShell quoting and expansion rules.
- [Microsoft Learn — about_Locations](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_locations) — location and current-directory semantics.
- [Microsoft Learn — Get-ChildItem](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-childitem) — `-LiteralPath` and providers.
- [Microsoft Learn — Import-Csv](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/import-csv) — CSV parsing in PowerShell.
- [Microsoft Learn — Get-Acl](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.security/get-acl) — reading ACLs and limitations.
- [Microsoft Learn — about_Pwsh](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh) — running scripts without profiles or interaction.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — bind mounts, writability, and host data sources.
- [Docker Docs — Security](https://docs.docker.com/engine/security/) — Docker runtime security principles.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — identity, permissions, and `securityContext`.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal) — traversal hazards when handling user-supplied paths.
- [OWASP — OS Command Injection Defense](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html) — argument separation, validation, and restricting command execution.
