# Recording Support Conditions and Test Evidence

A script succeeding on its author's machine is not enough to claim it is supported on every machine, shell, or CI environment. It may rely on a specific Bash version, a GNU `sed` flag, a PATH added in a personal profile, file permissions, terminal encoding, or an executable installed only on that laptop. At handoff, reviewers need to know **where the script is designed to run, under which conditions it was tested, what evidence proves the result, and which limits remain unverified**.

This lesson belongs to the **Script Review** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module aims to master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practice writing scripts, controlling processes, configuring `PATH`, and distinguishing Bash from PowerShell for safe, testable automation. Its direct topic is **"Recording Support Conditions and Test Evidence"**.

> **Review principle:** Support claims must tie to identifiable conditions; tested claims must tie to traceable runs. Record **what was tested, where, on which versions, with which data, what happened, and what remains untested**. Never turn "saw no errors yet" into "officially supported".

## 1. Learning outcomes

After this lesson, you can:

1. Write a script support contract: OS, shell, version, dependencies, permissions, encoding, and launch method.
2. Distinguish **supported**, **tested**, **not tested**, **unsupported**, and **best effort**.
3. Build a test matrix grounded in genuinely committed environments and features.
4. Collect evidence across success paths, failure paths, boundary cases, and portability.
5. Record command invocations, exit statuses, stdout/stderr, artifacts, and postconditions.
6. Capture execution environments without exposing credentials or sensitive data.
7. Use proper status-capture mechanics in Bash, PowerShell, and CMD.
8. Separate tests run on laptops, CI runners, containers, SSH remotes, and service schedulers.
9. State bounded, evidence-based conclusions instead of generalizing from a single run.
10. Produce review records sufficient for others to reproduce, audit, and maintain the script.

## 2. Four concepts that must be separated

| Concept | Meaning | Example |
| --- | --- | --- |
| Supported | Environments the script commits to operating on | Bash 5.x on Linux x86-64 with GNU coreutils |
| Tested | Has concrete test evidence in a specific environment | Ubuntu CI runner with Bash 5.2 and GNU awk |
| Not tested | Lacks sufficiently reliable verification runs | macOS runner not yet added to the matrix |
| Unsupported | Excluded from the contract | Direct Windows CMD when script requires Bash |
| Best effort | May work without full commitment | POSIX-like shell not yet covered in CI |

An environment can be **supported yet not tested on the current release** if allowed by policy and technically justified, provided that gap is explicitly documented. Previously tested environments whose dependencies or runner images changed also lose current evidence validity automatically.

### 2.1. "Ran once" does not equal "supported"

An author may run a script cleanly inside WSL Ubuntu with Bash 5.2. That proves only that single run. It does not prove the script works on Windows PowerShell 5.1, default macOS shells, Alpine BusyBox, or Bash 3.2.

### 2.2. "Tests passed" requires knowing which tests

A log line saying `PASS` without test IDs, inputs, runner, and command leaves others guessing what was verified. A passing test proves only the **assertions actually executed**.

### 2.3. "No errors" is incomplete evidence

A job might show zero errors merely because it never hit paths with spaces, `-`-prefixed filenames, alternate locales, or failing upstream pipeline stages. Evidence must state both what tests covered and what they left untouched.

## 3. Define support scope before testing

Do not start by listing every OS in existence. Start with **the users and how they execute the script**.

### 3.1. Identify the script's purpose

A script typically fits one of these roles:

- Developer tool run interactively in a terminal.
- Build/test script run non-interactively in CI.
- Scheduled job run via cron or Task Scheduler.
- Service helper invoked by systemd or a service manager.
- Remote automation run over SSH.
- Container entrypoint or init script.
- Administrative script needing elevated privileges.
- Script targeting multiple OSes and multiple shells.

Each role has distinct conditions. A script needing interactive prompts cannot run in a TTY-less CI job by default. A script relying on a user profile's PATH cannot assume cron receives the same PATH.

### 3.2. Identify who owns the environment

| Component | Typically managed by | Evidence to record |
| --- | --- | --- |
| OS and architecture | IT/platform/runner provider | OS release, architecture, image |
| Shell/interpreter | Developer/platform | Executable path, version |
| System utilities | OS image/package manager | Implementation and version |
| Runtime/libraries | Application/platform | Runtime version, package lockfile |
| PATH and environment | Launcher/job config | Redacted required values |
| Filesystem/permissions | OS/platform/security | Path class, access mode, identity |
| Network/proxy/DNS | Network/platform team | Endpoint category and connectivity result |
| Test fixtures | Project/test owner | Fixture ID, checksum/version |
| CI workflow | Repository/platform owner | Workflow/job/runner revision |

When users install a component themselves, the support contract must state who owns version selection and updates. Never write "needs Python" when the script actually requires **Python 3.11+ and specific packages**.

### 3.3. Separate runtime host from where commands execute

A local terminal can invoke SSH, Docker, WSL, child PowerShell, or remote APIs. The local terminal's OS is not the OS of every process in the workflow. Record separately:

- Client/host environment.
- Interpreter/launcher environment.
- Remote/container/service environment.
- Each child process's environment where differences affect outcomes.

## 4. Write a clear support contract

The support contract tells users how to run the script and where the project's responsibility stops.

### 4.1. Minimum sections

| Item | What to specify |
| --- | --- |
| OS | Supported operating systems and release families/versions |
| Architecture | x86-64, ARM64, or other architectures |
| Shell | Bash, POSIX `sh`, PowerShell, CMD... |
| Shell version | Minimum and tested range |
| Runtime | Python/Node/.NET/Java if applicable |
| Dependencies | Required tool names, versions, or features |
| Launch method | Command line, shebang, scheduler, CI |
| Permissions | Account, read/write/execute rights |
| Filesystem | Path styles, symlinks/UNC/network mounts if relevant |
| Encoding | Input/output encoding, BOM, line endings |
| Locale/timezone | Assumptions affecting parsing, sorting, or dates |
| Network | Proxy, DNS, endpoints, or offline capability |
| Limits | Input size, timeout, memory/disk, concurrency |
| Exclusions | Uncommitted or untested environments |

### 4.2. Example of a strong support statement

```text
Supported:
- Linux x86-64 images based on the project's pinned runtime image.
- Bash >= 5.1.
- GNU awk and GNU coreutils versions provided by the pinned image.
- Non-interactive execution with a readable input file and a writable output directory.

Tested:
- CI image "example-linux-runner:2026.12" at digest <recorded digest>.
- Bash version <captured version>.
- GNU awk version <captured version>.
- Fixture suite revision <commit or artifact ID>.

Not currently claimed:
- macOS default Bash 3.2.
- Windows CMD direct execution.
- BusyBox-only containers.
- Network filesystems with concurrent writers.
```

This is an **illustrative template**; replace placeholders with real evidence before releasing. Never copy sample versions into product claims without testing.

### 4.3. Example of an overly vague statement

```text
Works on Linux and Windows.
Requires common command-line tools.
Tested successfully.
```

This fails to state which Linux distros, which Windows shells, which tool implementations, which versions, or which tests ran. It invites false expectations.

### 4.4. State exact bounds instead of generic "portable"

A script may be portable **across Bash 5.x on Linux** yet non-portable to POSIX `sh`. A PowerShell script may run on both Windows and Linux while still calling a Windows-only native executable. Describe portability **piece by piece and conditionally**, never with blanket labels lacking evidence.

## 5. Environment matrix: where to test and what to record

A test matrix exposes gaps between claimed support and verified coverage.

### 5.1. Sample matrix for a Bash script

| ID | Environment | Shell | Dependencies | Evidence status |
| --- | --- | --- | --- | --- |
| M01 | Pinned Linux CI image | Bash 5.x | GNU awk/coreutils | Tested if run artifact exists |
| M02 | Debian/Ubuntu host | Bash within support range | GNU utilities | Tested only with run record |
| M03 | Alpine container | BusyBox ash | BusyBox applets | Record Not tested until run |
| M04 | macOS | Default Bash/zsh | BSD utilities | Requires separate test if claimed |
| M05 | Windows PowerShell | PowerShell 7+ | Native tools | Supported only with matching implementation |
| M06 | Windows CMD | cmd.exe | Batch builtins | Unsupported if script requires Bash |
| M07 | WSL | Linux Bash in WSL distro | Linux utilities | Separate environment; test explicitly |
| M08 | SSH remote | Remote shell on target host | Remote utilities | Record test on remote host |

This matrix is an **organizational structure**, not real project test output. Flip a cell to Tested only once concrete evidence exists.

### 5.2. Trim combinations thoughtfully

Reduce combinations by choosing environments representing distinct risks:

- Minimum supported version.
- Current pinned production image.
- Latest committed version.
- Differing implementations (GNU/BSD/BusyBox) if supported.
- Differing platforms (Windows/macOS/Linux).
- Interactive vs non-interactive where behavior differs.

This is deliberate equivalence partitioning. Record why environments are treated as equivalent rather than dropping matrix coverage solely for CI cost.

### 5.3. Minimal smoke tests vs full tests

A smoke test confirms interpreter launch, dependency lookup, and one happy path. It does not replace integration suites covering quoting, error handling, permissions, and side effects. Record which test tier ran in the matrix, not merely a green checkmark.

### 5.4. Per-row statuses

Recommended labels:

- `PASS`: all mandatory assertions for that row passed.
- `FAIL`: at least one assertion failed.
- `BLOCKED`: test could not run due to an external harness prerequisite.
- `NOT_RUN`: not executed yet.
- `SKIP_APPROVED`: skipped under documented policy rationale.
- `FLAKY`: inconsistent results needing investigation.
- `UNSUPPORTED`: excluded from the support contract.

Never mark a skipped test as `PASS`. Never promote `BLOCKED` to `PASS` just because a similar environment succeeded.

## 6. Shell versions and launch methods

### 6.1. Record executable path and version

`bash --version` is helpful yet insufficient if the script actually runs via `/bin/sh` or a different Bash on PATH.

```bash
printf 'shell=%s\n' "${BASH_VERSION:-not-bash}"
printf 'shell_path=%s\n' "$(command -v bash 2>/dev/null || true)"
bash --version | sed -n '1p'
```

This snippet inspects the test environment; if `command -v` fails, do not let `true` hide Bash's absence. In evidence records, state **the exact command launching the script**, such as `bash script.sh`, `./script.sh` via shebang, or `sh script.sh`.

### 6.2. Shebang and explicit interpreter can differ

```sh
#!/usr/bin/env bash
```

`/usr/bin/env bash` resolves Bash via the launching process's PATH. Meanwhile:

```sh
/bin/bash ./script.sh
```

invokes a specific path. Both can pick different versions. Tests should cover the production launch mode and record the resolved interpreter.

### 6.3. Bash 3.x and Bash 5.x do not share all features

If a script uses associative arrays, namerefs, `mapfile`, `globstar`, `wait -n`, or newer syntax, pin the minimum version by actual feature requirements. Never casually write "Bash 4+" if a flag requires a newer release; check exact options/syntax and test at the minimum.

### 6.4. POSIX `sh` is a distinct contract

A `.sh` extension does not make a script POSIX. Common Bashisms include:

- `[[ ... ]]` and `(( ... ))`.
- Arrays and `PIPESTATUS`.
- `source` instead of the POSIX dot command `. file`.
- Process substitution `<(...)`.
- `shopt`, `mapfile`, `local` (not standard POSIX).
- `set -o pipefail`, not guaranteed by POSIX `sh`.

When the contract specifies POSIX `sh`, lint and test on real target shells like `dash`; never test only Bash in POSIX mode and generalize.

### 6.5. PowerShell edition and version

Distinguish Windows PowerShell 5.1 from PowerShell 7.x. Cmdlet parameters, default encodings, native argument passing, and native-command error handling differ. Read `$PSVersionTable` for edition/version without dumping the whole environment.

### 6.6. CMD and PowerShell are not interchangeable

If provided as `.bat`/`.cmd`, test with `cmd.exe`. If calling `pwsh.exe` from CMD, record versions of both CMD/Windows and the child PowerShell. Never mark "Windows tested" after testing only a batch wrapper calling PowerShell.

## 7. Recording dependencies and feature assumptions

### 7.1. Reproducible dependency list

| Dependency | Role | Support condition | Verification |
| --- | --- | --- | --- |
| `awk` | Parse/filter TSV | Specific GNU/BSD/implementation | Version/feature probe |
| `sort` | Sort records | Locale/option contract | Version + fixture output |
| `mktemp` | Staging files | Implementation template syntax | Unique file creation test |
| `python3` | Helper runtime | Minimum version and packages | Version + import smoke |
| `pwsh` | PowerShell host | Specific edition/version | `$PSVersionTable` |
| `git` | Revision/metadata | Minimum version if new flags used | `git --version` |

This list is illustrative, not a real product dependency list. Dependency records should separate **tool name**, **implementation**, **minimum version**, **optional features**, and **provisioning owner**.

### 7.2. Check command lookup in the target process

POSIX/Bash:

```bash
for name in awk sort mktemp; do
  if command -v "$name" >/dev/null 2>&1; then
    printf 'FOUND %s\n' "$name"
  else
    printf 'MISSING %s\n' "$name" >&2
    exit 20
  fi
done
```

PowerShell:

```powershell
foreach ($name in 'git', 'python') {
    $command = Get-Command -Name $name -CommandType Application -ErrorAction SilentlyContinue
    if ($null -eq $command) {
        throw "Required application not found: $name"
    }
    Write-Output "FOUND $name"
}
```

CMD:

```bat
@echo off
where.exe git.exe >nul 2>nul
if errorlevel 1 (
    echo MISSING git.exe 1>&2
    exit /B 20
)
echo FOUND git.exe
```

Lookup is only preflight. A binary can be found yet fail to run, miss shared libraries, lack execute permission, or lack a required option.

## 8. Recording exit statuses and output per shell

### 13.1. Bash/POSIX-like shells

Save status right after the command:

```bash
if bash ./run-check.sh; then
    script_status=0
else
    script_status=$?
fi
printf 'script_exit=%s\n' "$script_status"
```

For Bash pipelines, save `PIPESTATUS` immediately:

```bash
set -o pipefail
producer | filter | sort
stage_codes=( "${PIPESTATUS[@]}" )
printf 'producer=%s filter=%s sort=%s\n' "${stage_codes[0]}" "${stage_codes[1]}" "${stage_codes[2]}"
```

This is Bash-specific. On POSIX `sh`, never claim `$?` captured every pipeline stage; split stages or use a supporting harness.

### 13.2. PowerShell cmdlets

PowerShell uses error streams/records and terminating vs non-terminating errors. For mandatory steps, use `-ErrorAction Stop` where appropriate and log redacted exceptions/error categories. `$?` is a Boolean success indicator per PowerShell semantics and does not replace native process exit codes.

### 13.3. PowerShell native executables

Capture `$LASTEXITCODE` immediately after native commands:

```powershell
& git --version
$nativeExit = $LASTEXITCODE
Write-Output "native_exit=$nativeExit"
```

This assumes `git` is a resolved native application. In reviews, record the real executable path and version rather than substituting version text for exit status.

### 13.4. Windows CMD

Capture `%ERRORLEVEL%` immediately after the command:

```bat
@echo off
tool.exe --check
set "tool_exit=%ERRORLEVEL%"
echo tool_exit=%tool_exit%
exit /B %tool_exit%
```

Inside parenthesized blocks, `%ERRORLEVEL%` can expand before commands execute. `if errorlevel N` checks "N or greater", not exact equality. Evidence must match the exact shell/command structure.

### 13.5. Capture stdout and stderr separately where needed

If a tool emits machine output on stdout and diagnostics on stderr, capture both streams separately. Never merge `2>&1` before parsing JSON/TSV. Redact tokens, user data, and internal hostnames before sharing logs.

## 9. Test coverage: what is tested and what is missing?

Test matrices should map directly to behaviors and risks.

| Test category | Question | Example |
| --- | --- | --- |
| Smoke | Do interpreter and entrypoint start? | `--help`, minimal fixture |
| Positive | Do valid inputs produce right output? | Standard input, expected artifact |
| Negative | Are errors caught and propagated? | Missing tool, permission denied |
| Boundary | Are limits handled cleanly? | Empty file, max size, zero records |
| Portability | Do differing shells/OS utilities work? | GNU/BSD utilities |
| Integration | Do real child/FS/network flows work? | Temp files, SSH sandbox |
| Security | No input-as-code or secret leaks? | Untrusted filenames/paths |
| Performance | Within time/resource limits? | Representative dataset |
| Recovery | Cleanup/rollback sound on failure? | Mid-pipeline stage failure |
| Regression | Does an old bug stay fixed? | Test ID tied to issue |

### 14.1. Test cases need preconditions and oracles

A good test states:

- Given: initial state/fixture.
- When: exact command or workflow.
- Then: expected status, streams, artifacts, and side effects.

Never write merely "script worked well". For example: "Given a valid 8-row TSV, command exits 0, produces a 4-row report + header sorted ascending by ID, byte-identical to expected fixture."

### 14.2. Negative tests must assert postconditions

When a validator fails, asserting nonzero exit is insufficient; confirm prior output stayed intact, temp files cleaned up, zero partial results published, and no success notification fired. Exit status alone does not prove side effects were verified.

### 14.3. Skipped/blocked tests must be documented explicitly

Without a macOS runner, record `NOT_RUN` or `BLOCKED` with reason. Never fold it into pass counts or claim portability is proven.

### 14.4. Preserve flaky test history

Never erase failed attempts and keep only the final green retry. Record retries, failure patterns, runner IDs, and root causes when found. Tests passing only on retry should be marked `FLAKY` or per policy.

## 10. Recording evidence for commonly missed shell conditions

### 15.1. Quoting and argument boundaries

Test filenames with spaces, Unicode, quotes, wildcards, and leading dashes. Evidence should record fixture names and asserted argument counts/values—not just visually inspected command strings.

### 15.2. Environment variables

Record required variable names, scopes, sources, and presence or redacted values. Verify inside the actual launched child process when inheritance matters. Never log the whole environment.

### 15.3. PATH resolution

Record the resolved executable path and version, or feature probe. When aliases, functions, or shims exist, record the resolved command kind. Two executables sharing a name in different directories can behave differently.

### 15.4. Streams and pipelines

Test empty inputs, large outputs, broken pipes, stage failures, `pipefail` behavior, and stdout/stderr separation. Record per-stage status where supported by the shell; document limits where unsupported.

### 15.5. Exit codes

Record expected vs observed status, capture site, and wrapper exit. Avoid reading `$?` after logging commands, `$LASTEXITCODE` after another native command, or early-expanded `%ERRORLEVEL%`.

### 15.6. Processes, signals, and cleanup

When scripts spawn background processes, test completion, wait/reaping, cancellation, timeouts, and cleanup. Evidence must confirm no job-owned child processes or temp resources linger when required by contract.

### 15.7. Startup configuration

Record login/non-login, interactive/non-interactive, profile-loaded vs `-NoProfile`, service manager, or scheduler mode. Never use an interactive terminal's PATH as proof for cron, systemd, or Task Scheduler.

## 11. Reproducibility: from command line to environment

### 16.1. Record the actual command run, not just the intended one

Log invocations with secret placeholders:

```text
bash ./scripts/check.sh --input <fixture-path> --output <artifact-path>
PowerShell: pwsh -NoProfile -File ./scripts/check.ps1 -InputPath <fixture> -OutputPath <artifact>
CMD: cmd.exe /D /C run-check.cmd <fixture> <artifact>
```

These are format examples. Real evidence must record commands/arguments redacted per policy under the exact launcher.

### 16.2. Record working directory

Relative paths depend on current working directory. Record cwd relative to workspace or project root rather than just `./input.tsv`. If cwd holds usernames or sensitive internal paths, redact sensitive parts while retaining reproducible structure.

### 16.3. Record environment via allowlist

A safe way is collecting only relevant variables:

```bash
for name in LANG LC_ALL TZ CI; do
  if printenv "$name" >/dev/null 2>&1; then
    printf '%s=present\n' "$name"
  else
    printf '%s=unset\n' "$name"
  fi
done
```

This records presence only, not values. When actual locale/timezone values are needed, allowlist strictly non-sensitive keys rather than expanding to full `env`.

### 16.4. Record identity minimally

Permission tests require knowing which identity ran the process, without necessarily publishing full usernames or emails into public artifacts. Record role/service-account class, UID/GID in authorized environments, or redacted Windows token context.

### 16.5. Record version and provenance

Version output should accompany the resolved executable path or image digest when multiple copies share a name. `python --version` does not prove a service uses that Python if the service invokes a separate interpreter path.

## 12. CI evidence and artifacts

### 17.1. What a CI run record should include

- Repository, revision, and commit.
- Workflow, job, step, and run ID.
- Runner OS/image label and image digest if available.
- Shell executable and version.
- Dependency versions and feature probes.
- Test IDs and pass/fail/skip counts.
- Start/end times, timezone, and duration.
- Test harness exit status.
- Artifact references, checksums, or report IDs.
- Retry/flaky annotations.
- Redaction and retention policy.

### 17.2. Logs and artifacts serve different roles

Logs narrate execution; artifacts hold outputs and test reports for review or reuse. Never upload an entire workspace by default. Save only necessary files, stripping secrets, temp files, raw customer data, and excess debug dumps.

### 17.3. Retention and access control

Document artifact retention periods, read permissions, link expiration, and deletion policies. Test reports can expose paths, usernames, or sensitive snippets; never assume CI artifacts are automatically safe for public access.

### 17.4. Tie evidence to the exact revision

A green CI run on commit A does not prove commit B passes. Bind commit SHA or immutable revision into review records; whenever source, tests, or runner images change, check whether prior evidence stays valid or needs re-running.

### 17.5. Never rely on a green badge as full evidence

A status badge summarizes only the latest configured job status. Reviewers need run links, revisions, test matrices, and artifacts to see what actually ran.

## 13. Classifying review outcomes

| Outcome | When to use | Example entry |
| --- | --- | --- |
| PASS | Required assertions passed | T01–T12 pass on pinned runner |
| FAIL | At least one assertion failed | T07 output ordering mismatch |
| BLOCKED | Cannot run due to external prerequisite | ARM64 runner unavailable |
| NOT_RUN | Not yet executed | macOS matrix row pending |
| SKIP_APPROVED | Skipped per documented policy | Network integration disabled on forks |
| FLAKY | Unstable outcomes | T09 passed 2/3 runs |
| WAIVED | Risk accepted by authorized approver | Legacy shell waived until target date |
| UNSUPPORTED | Outside contract scope | Native CMD unsupported |

Never merge `WAIVED`, `SKIP_APPROVED`, or `NOT_RUN` into PASS. If an environment is unsupported, mark it out of scope rather than pretending it is blocked.

### 18.1. PASS must specify scope

Write `"PASS: T01–T12 on Linux CI image digest X"` rather than `"Script passed"`. A passing test never expands support claims beyond verified environments and behaviors.

### 18.2. FAIL must pinpoint the assertion

Record test ID, expected, actual, runner/revision, status/diagnostics, and impact. Avoid saying only `"CI red"` or pasting thousands of unindexed log lines.

### 18.3. BLOCKED is neither FAIL nor PASS

If a test cannot run because a runner is unavailable, record blocker, owner, and next action. If blocked because the script fails a prerequisite it should provide itself, that is a product failure rather than an environment exemption.

### 7.3. Version strings alone are not always enough

Tools can carry vendor patches or feature flags while sharing the same version string. When relying on a specific feature, record a **feature probe** against a non-sensitive fixture with expected behavior. Never assert only a version string and assume identical capabilities across builds.

### 7.4. Lock dependencies for reproducibility

CI image digests, package lockfiles, toolchain files, and pinned container tags make environments reproducible. A `latest` tag drifts over time; if used, evidence must capture the exact resolved digest/version of that run.

## 14. PATH, environment variables, and shell startup

### 8.1. Record variables directly affecting behavior

Examples:

- `PATH`: executable resolution.
- `HOME`/`USERPROFILE`: config/cache locations.
- `TMPDIR`/`TEMP`: temporary files.
- `LANG`/`LC_ALL`: parsing, sorting, and message locale.
- `TZ`: timestamp and date handling.
- `CI`: non-interactive/CI detection.
- App-specific variables: feature flags, config paths, output modes.

Never dump the entire environment. Log only **relevant variable names, presence states, redacted values, or normalized values** per policy.

### 8.2. Keep secret values out of review records

Variables can hold tokens, passwords, proxy credentials, cloud keys, or internal endpoints. Good evidence records:

```text
APP_TOKEN: present (value redacted)
PROXY_URL: configured (credentials redacted)
PATH: required tool directories present; full path omitted by policy
LANG: C.UTF-8
TZ: UTC
```

Never dump full `env`/`printenv`/PowerShell `Get-ChildItem Env:` into tickets or CI artifacts when secrets exist.

### 8.3. Login, interactive, and non-interactive shells

Startup files can set PATH, aliases, functions, and variables. CI, cron, systemd, SSH remote commands, and schedulers generally do not read the same profile set as interactive terminals. Record the invocation mode and verify inside the job's own process.

### 8.4. Parent and child environments

Processes typically inherit an environment snapshot at launch. Changing variables in another terminal does not update running processes. When scripts spawn subprocesses, verify required variables inside the real child rather than in the developer's shell.

### 8.5. PATH caches and aliases

Interactive Bash can have command hashing, aliases, or functions; PowerShell has aliases/functions; CMD has AutoRun and PATH/PATHEXT. Reviews must separate **shell-resolved names** from the **executable path actually invoked by the job**.

## 15. Filesystem, paths, and permissions as support conditions

A script working on local ext4 can fail on SMB shares, NFS, NTFS, case-insensitive volumes, or Unicode paths.

### 9.1. Path conditions to document

- Absolute/relative paths and working directory.
- Paths containing spaces, Unicode, quotes, wildcards, or special characters.
- Filenames starting with `-`.
- Symlinks, junctions, reparse points, and hardlinks if used.
- UNC/network paths on Windows.
- Case sensitivity / case preservation.
- Maximum path/component lengths if relevant.
- Temporary directories and same-filesystem requirements for rename.
- File locks, concurrent writers, and atomic replacement expectations.

### 9.2. Access rights must tie to identity

Document the account/service identity at the necessary level (e.g. `appworker`, CI service account), along with read rights on inputs, execute rights on scripts/dependencies, temp creation rights, and output write rights. Never say "ran as admin" when production runs as a standard user.

### 9.3. Read-only vs writable directories

If a script only reads source and writes an output directory, the support contract must not demand write rights across the whole workspace. Test with an appropriate user and fixture directory rather than letting root/Admin stand in for every permission model.

### 9.4. Symlinks and path traversal

If input paths come from users or job parameters, test symlinks, `..`, absolute paths, and race conditions per threat model. State whether the script rejects or accepts them. Never claim safety from a single `-f` check.

### 9.5. Temp files and renames

When staging output and renaming, document filesystem conditions: must temp live on the same filesystem as destination, is overwrite behavior verified, and can multiple writers collide? Atomic rename and crash durability are separate guarantees.

## 16. Encoding, locale, and timezone

### 10.1. Input/output encoding

Specify:

- Accepted input encodings: UTF-8, UTF-8 BOM, UTF-16, or others.
- Output encoding and BOM policy.
- Line endings: LF, CRLF, or both accepted.
- Unicode normalization/case folding if affecting comparisons.
- Whether NUL and control characters are permitted or rejected.
- Read/write handling across PowerShell 5.1 and 7+ if both are supported.

### 10.2. Locale affects outputs

`sort` orders differently by locale; date/number parsing treats commas/periods differently. When deterministic machine output is needed, document locale and how the script sets it (such as `LC_ALL=C` in an appropriate scope). Never rely implicitly on the developer's locale.

### 10.3. Timezone and clock

Scripts generating timestamps, expiry dates, or date-based filenames must record timezone. CI runners and laptops often differ in timezone; DST and clock skew can also affect tests. Use UTC where contracted and record clock source/precision when needed.

### 10.4. Terminal display encoding differs from file encoding

A terminal may render bytes poorly while the file itself is right; conversely, nice terminal output does not prove the file uses the contracted encoding. Verify raw file bytes or strict decoding per contract.

## 17. Network, proxies, and remote execution

Document network dependencies whenever scripts call APIs, package registries, SSH hosts, SMB/NFS shares, or proxies.

| Condition | Appropriate evidence |
| --- | --- |
| DNS resolution | Hostname category + lookup result, omitting sensitive internal details |
| TLS/certificates | Handshake/validation result, trust store context |
| Proxy | Configured/present, credentials redacted |
| SSH | Client/server versions, auth method category, remote OS/shell |
| Network shares | Protocol, mount type, permissions, failure behavior |
| Offline mode | Tested inside a network-restricted runner |
| Retries | Attempts, backoff, deadline, idempotency evidence |

### 11.1. Local success does not prove remote success

If a script runs `ssh host command`, record both local client and remote environment. A tool installed locally does not guarantee the remote host has the same version or PATH.

### 11.2. Never store private keys or tokens in artifacts

Record `"authentication succeeded using managed key identity"` or the credential category per policy—never attach private keys, access tokens, or full connection strings.

### 11.3. Network failures must be classified

DNS, timeouts, TLS validation, authentication, authorization, and remote command exits are separate failure categories. Test evidence should distinguish them to guide retry vs abort decisions.

## 18. Test evidence: what proof is required?

A sound review record links every claim to matching evidence.

| Claim | Minimum evidence |
| --- | --- |
| Script runs on shell X | Interpreter path/version + exact invocation |
| Dependency Y available | Resolved path/version or feature probe |
| Valid inputs handled right | Fixture ID + expected/actual results |
| Errors propagate | Child exit + wrapper exit + assertion |
| stdout/stderr clean | Redacted captured streams |
| Outputs accurate | Artifact path/ID + size/hash/schema |
| No side effects on failure | Before/after state assertions |
| Runs in CI | Workflow/job/run ID + runner/image identity |
| Portable across OSes | Dedicated test record per OS/shell target |
| Meets performance threshold | Input size, runner, duration, resource measure, threshold |

### 12.1. Evidence must answer "who, what, where, when"

Helpful fields include:

- Test ID/name and purpose.
- Commit/revision of script and test suite.
- Run date/time and timezone.
- Non-sensitive runner/host/container identity.
- OS, architecture, shell, and version.
- Dependencies and versions/features.
- Exact command invocation (sensitive arguments redacted).
- Fixture/input ID and checksum where relevant.
- Exit status, assertion outcome, diagnostics.
- Output artifact ID/path, size, checksum/schema.
- Executor/system and link/run ID to source evidence.
- Known limitations and untested scope.

### 12.2. Evidence must be grounded in real sources

Never invent run IDs, versions, checksums, or sample logs and present them as real runs. When teaching how to write evidence, mark mock values as **example/mock**. In real reviews, link to accessible CI runs, artifacts, or test reports.

### 12.3. Evidence must suffice for reproduction

Writing `bash script.sh` alone fails if cwd, arguments, environment variables, shell version, and fixtures are missing. Record a normalized invocation, such as:

```text
Working directory: <workspace>/tests
Interpreter: /usr/bin/bash (version captured in environment record)
Invocation: bash ./run-check.sh fixtures/orders.tsv artifacts/report.tsv
Mode: non-interactive CI process
Input fixture: orders-good.tsv (fixture revision recorded)
Expected: exit 0; report matches expected TSV
```

Replace placeholders with real values when writing actual reports.

### 12.4. Evidence is a structured set, not a single screenshot

A terminal screenshot can illustrate output yet cannot replace exact exit codes, machine-readable test reports, artifact hashes, or CI run records. Redact internal paths/secrets before sharing screenshots.

## 19. Creating structured review records

A review record can follow this template:

```text
SCRIPT REVIEW RECORD

Script:
Revision:
Review date/time (UTC):
Reviewer / CI run:

Support contract:
- OS / architecture:
- Shell / version:
- Runtime:
- Dependencies:
- Launch mode:
- Identity / permissions:
- PATH / environment assumptions:
- Encoding / locale / timezone:
- Filesystem / network:
- Input / size / concurrency limits:

Test evidence:
- Test matrix reference:
- Test IDs executed:
- Passed:
- Failed:
- Blocked:
- Not run / skipped:
- Expected vs actual exit codes:
- stdout/stderr evidence:
- Output artifact references:
- Side-effect / cleanup assertions:

Conclusion:
- Supported environments:
- Tested environments:
- Unsupported / not tested:
- Known limitations:
- Risks accepted / waiver:
- Follow-up owner and due date:
```

### 19.1. Separate facts from conclusions

- Fact: "Bash 5.2.26, exit 0, 12/12 assertions passed."
- Conclusion: "Script fits the pinned Linux runner in the support contract."
- Limit: "Not yet tested on BusyBox ash or default macOS Bash."

Never phrase reviewer opinions as machine log output. Distinguish observations from inferences.

### 19.2. Link to source evidence

Provide CI run URLs, artifact IDs, immutable test reports, or commit references. When internal links cannot be shared externally, record reference IDs and an authorized owner. Never keep screenshots detached from revisions and runs.

### 19.3. Record reviewer decisions

If a script needs a waiver for an untested environment, record the authorizing approver, rationale, scope, expiration date, and closure criteria. Authors must never self-assign `WAIVED` just to push a review through.

## 20. Example of a completed review record (dummy data)

```text
SCRIPT REVIEW RECORD — EXAMPLE ONLY

Script: scripts/filter-orders.sh
Revision: <example-commit>
Review run: <example-ci-run-id>
Date: <example-UTC-timestamp>

Support contract:
- OS: pinned Linux x86-64 CI image
- Shell: Bash 5.x (exact version captured in CI artifact)
- Utilities: GNU awk/coreutils from pinned image
- Mode: non-interactive
- Permissions: read fixture; write isolated artifact directory
- Input: UTF-8 without BOM, LF, tab-delimited schema
- Locale: LC_ALL=C for deterministic sort
- Limits: fixture dataset only; production scale not claimed

Evidence:
- T01 success: PASS, expected report matches actual
- T02 no-match: PASS, header-only output
- T03 invalid header: PASS, expected nonzero, previous output preserved
- T04 invalid row: PASS, no partial publish
- T05 missing utility: PASS, child-scoped PATH, no global PATH mutation
- T06 sort failure: PASS, private stub, output unchanged
- Output: <artifact-reference>, checksum <recorded-checksum>
- Harness: PASS

Conclusion:
- Supported: pinned Linux/Bash environment described above
- Tested: only the exact environment/run recorded here
- Not tested: macOS, Windows CMD, BusyBox ash, network filesystem
- Limitations: concurrency and crash durability require separate review
- Follow-up: add ARM64 runner before claiming ARM64 support

This record is illustrative. None of its run IDs, hashes, versions or results are claims about a real repository run.
```

### 20.1. Never copy sample conclusions into real reviews

If you ran only a smoke test, never leave `"T01–T06 PASS"` in place. Replace with actual observed results, remove unexecuted tests from pass counts, and list them under `Not run`.

## 21. Reviewing when the support matrix changes

Support contracts have lifecycles; a small dependency change can invalidate old evidence.

### 21.1. Raising the minimum shell version

If a script introduces Bash 5.1 syntax, Bash 3.2 or 4.x may no longer work. Steps required:

1. Identify the new feature and the first version supporting it.
2. Update minimum version and installation/setup docs.
3. Test on the new minimum version.
4. Add negative tests or clear version guards for older runtimes.
5. Update the support matrix, review record, and release notes.

### 21.2. Changing runner images or dependencies

A mutable CI image tag can shift package versions over time. Record image digests/revisions and dependency provenance; if behavior could change, re-run affected tests.

### 21.3. Adding a new platform

Never copy a Linux PASS onto Windows or macOS. Add a dedicated row, test exact shell/launcher/encoding/filesystem behavior, and document exclusions. If supported only via WSL, specify WSL/Linux userland explicitly rather than calling it native Windows CMD support.

### 21.4. Changing the test suite

If assertions are deleted, renamed, or altered, pass counts are no longer comparable to prior runs. Record the test suite revision/version in the evidence record.

### 21.5. After security patches or OS updates

Updates can change permission policies, TLS defaults, script execution policies, or utility flags. Select the test subset to re-run using a dependency/risk map instead of assuming old evidence lasts forever.

## 22. Evidence of portability and compatibility

### 22.1. Test the exact implementation

GNU `sed`, BSD `sed`, BusyBox `sed`, and PowerShell cmdlets are not identical implementations. When relying on options, record implementation/version and test the feature.

### 22.2. Check shell syntax with the target shell

`bash -n script.sh` checks Bash grammar; it does not prove compatibility with `dash` or PowerShell. For POSIX `sh` contracts, test on target shells; for Bash contracts, invoke Bash explicitly in CI.

### 22.3. Test paths and quoting cross-platform

Test spaces, Unicode, slashes/backslashes, UNC paths, drive letters, leading dashes, wildcards, empty arguments, and quotes per OS/parser. Record fixtures and exact argv assertions rather than relying on visual command inspection.

### 22.4. Test streams and newlines

Windows consoles, PowerShell redirection, and POSIX file descriptors behave differently. Document output file encodings/newlines and stdout/stderr contracts, and run consumer parser tests.

### 22.5. Never claim host portability from a container alone

A container can run a Linux userland on a Windows/macOS host. Container tests do not prove native host OS compatibility. Record container image, runtime engine, host factors affecting mounts/paths/networks, and internal container environment.

## 23. Security and privacy when storing evidence

### 23.1. Evidence must never become a secret dump

Never attach:

- Full environments when credentials exist.
- Private keys, access tokens, or session cookies.
- Raw command arguments holding passwords.
- Process environment dumps from services outside review scope.
- Inputs/outputs containing unauthorized customer data.
- Logs exposing restricted internal hostnames/IPs per policy.

### 23.2. Redaction must preserve diagnostic value

Replace secrets with `<redacted>` while keeping variable names and presence status. For paths, replace sensitive roots with placeholders while retaining relative structure needed to diagnose failures. Never redact exit codes, test IDs, or versions—those are core facts.

### 23.3. Evidence can contain hostile content

Logs and script artifacts from untrusted branches can embed terminal escape sequences, HTML/Markdown injection, or malicious filenames. Render inside safe viewers rather than executing artifacts to "preview". Escape content when rendering into review UIs.

### 23.4. Never demand elevated privileges just for clean-looking evidence

If a test hits permission denied, record identity and the permission failure. Never re-run the suite as root/Admin just to force PASS; doing so masks permission bugs and alters the threat model.

### 23.5. Retention and integrity

Retain evidence per policy, restrict access, and use immutable artifacts/checksums for integrity. A hash proves bytes match the recorded digest, not that contents are functionally right or produced from trusted code.

## 24. Common review mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| "Works on my machine" | Personal setup is not a support contract | Record OS/shell/deps and CI evidence |
| "Tested on Linux" | Omits distro/image/shell/version | Record runner identity and toolchain |
| "Windows supported" via WSL only | WSL is not native CMD/PowerShell | Document WSL separately |
| Recording only `PASS` | Hides which test IDs/assertions ran | Link reports and run IDs |
| Saving only screenshots | Lacks machine-readable status/artifacts | Save logs, reports, and run IDs |
| Dumping full `env` | Risks leaking credentials | Allowlist and redact |
| Recording version without path | May have measured wrong binary | Record resolved executable |
| Omitting cwd | Relative paths not reproducible | Record workspace-relative cwd |
| Merging stdout/stderr | Diagnostics corrupt data parsing | Capture separately |
| Checking only exit 0 | Output can still be wrong | Validate schema/content/side effects |
| Folding skip into pass | Inflates coverage | Keep statuses separate |
| Dropping flaky failures | Hides instability | Keep retry/failure history |
| Using `latest` without digest | Environment drifts over time | Pin or record digest |
| Testing as root | Masks permission bugs | Test under real identity |
| Reusing stale evidence after edits | Old runs do not reflect new revisions | Bind commit and test suite versions |

## 25. Eight-step playbook for recording support and evidence

**Step 1 — Lock down the review target.** Record script path/revision, purpose, users, launcher, and target processes.

**Step 2 — Write the support contract.** List OS/architecture, shell/version, dependencies/features, permissions, filesystem, encoding/locale/timezone, network, and limits.

**Step 3 — Build the matrix.** Give each environment an ID, test scope, runner identity, and status. Claim support only for explicitly decided conditions.

**Step 4 — Prepare fixtures and expected outputs.** Dummy data, checksums/revisions, negative cases, and clear preconditions.

**Step 5 — Run tests under the real launcher.** Non-interactive/interactive, login/profile, CI/service/SSH/container per contract. Record commands and cwd.

**Step 6 — Collect evidence.** Versions, resolved tool paths, per-process/stage statuses, redacted stdout/stderr, artifacts, checksums, and postconditions.

**Step 7 — Assess gaps.** Separate PASS/FAIL/BLOCKED/NOT_RUN/SKIP/FLAKY. Never extrapolate one test to another OS/shell.

**Step 8 — Conclude and track follow-ups.** Record supported/tested/not-tested/unsupported, limitations, waiver owners, follow-ups, and re-review triggers.

## 26. Mapping claims → evidence → valid conclusion level

| Desired claim | Required evidence | Valid conclusion level |
| --- | --- | --- |
| Runs on Bash 5.1 | Test run with Bash 5.1 and expected assertions | Tested on that specific environment |
| Supports Bash >=5.1 | Feature analysis + minimum-version test + matrix | Supported within stated range |
| Runs on Windows | Tests on stated native Windows launcher/shell | Claim limited to tested shells |
| POSIX portable | Syntax/behavior tests on target shell implementations | Portable within matrix scope |
| No secrets leaked in logs | Logging review + dummy-secret fixtures/scans per policy | Evidence for audited paths/logs |
| No partial output published | Failure injection + before/after artifact assertions | Verified in tested scenarios |
| Completes under 10 seconds | Dataset size, runner identity, repeated measures, threshold | Valid only under stated input/resource bounds |
| Safe for two concurrent writers | Concurrency tests, locking/publication evidence | Never inferred from single-run rename |
| Cleans up after cancel | Timeout/cancel tests, process/resource checks | Only across executed cancel scenarios |

### 26.1. Use precise wording in conclusions

- **Tested:** Test evidence exists for a specific environment/revision.
- **Supported:** Project commits to support in contract; requires rationale and test strategy.
- **Verified:** Use only while naming the specific verified assertion/property.
- **Compatible:** Can operate, provided compatibility scope and evidence are stated.
- **Untested:** Lacks test evidence.
- **Unsupported:** Excluded from contract.
- **Unknown:** Insufficient data to classify.

## 27. Practice exercise: writing a review record for a hypothetical script

You are asked to review `backup.sh`. It uses Bash, `tar`, and `gzip` to write archives to an output directory. The author says "ran on Linux and macOS", attaching only a terminal screenshot showing neither versions nor exit codes.

### 27.1. Tasks

1. Write questions for the author covering OS releases, shell/versions, GNU/BSD utilities, launch method, permissions, and filesystems.
2. Build a matrix covering a pinned Linux image, macOS target, and an unsupported target like direct Windows CMD.
3. Define success/negative tests: valid input, missing input, permission denied, simulated disk full, missing tool, interrupted process.
4. Specify evidence to capture: command/cwd, shell version, `tar`/`gzip` paths/versions, exit codes, stderr, archive checksum/listing, and cleanup.
5. Write a support conclusion separating Tested/Not tested/Unsupported without extrapolating the screenshot.

### 27.2. Reference answer

```text
Review conclusion (example structure):
- Linux pinned image: Tested only if a CI run and artifact are linked.
- macOS: Claimed by author, but NOT VERIFIED until a reproducible run
  records macOS release, shell, BSD/GNU tool variants and archive checks.
- Windows CMD: Unsupported if backup.sh requires Bash and no Bash runtime
  is part of the contract.
- Evidence gap: screenshot alone lacks exit status, tool versions,
  exact command, fixture identity and archive integrity verification.
- Next action: add CI matrix rows and attach machine-readable test report.
```

This answer demonstrates phrasing. Actual results must come from collected evidence; never mark macOS Tested solely on the author's word.

### 27.3. Why is a screenshot insufficient?

A screenshot shows terminal output at a glance, yet cannot confirm archive readability, checksums, shell version, exact command, input fixtures, or failure behavior. Request CI runs/test reports and inspectable artifacts.

## 28. Exercises with answers

### Exercise A — Does one local run prove support?

**Answer:** No. It proves only a single run in the observed environment. Support contracts and test evidence across committed conditions are required.

### Exercise B — What is missing from `"Tested on Linux"`?

**Answer:** Distro/release or image digest, architecture, shell/version, dependencies, launcher, test IDs, and artifact/run references.

### Exercise C — How do Supported and Tested differ?

**Answer:** Supported is the committed scope; Tested is a specific environment with test evidence. An environment can be supported yet currently untested on the latest revision, and that gap must be recorded.

### Exercise D — Can a skipped matrix row count as PASS?

**Answer:** No. Record `SKIP_APPROVED` or `NOT_RUN` along with reason and owner.

### Exercise E — Why document the minimum shell version?

**Answer:** Scripts can rely on syntax, builtins, or flags introduced in newer releases. Users need to know the lower threshold.

### Exercise F — Does `.sh` guarantee POSIX compliance?

**Answer:** No. Inspect syntax/features and test on committed target shell implementations.

### Exercise G — Why record resolved executable paths?

**Answer:** Multiple binaries sharing a name can exist on PATH. A version printed by one binary does not prove the real process invoked that same binary.

### Exercise H — Does passing `command -v` prove the tool works?

**Answer:** No. Permissions, dynamic loaders, architecture, runtime dependencies, and feature support still matter.

### Exercise I — Why record working directory?

**Answer:** Relative paths and lookups depend on cwd. Without cwd, invocations are hard to reproduce.

### Exercise J — Should the full environment be attached to CI artifacts?

**Answer:** Not when tokens/passwords may be present. Use allowlists and redaction.

### Exercise K — Where should environment variables be measured during tests?

**Answer:** Inside the actual process, child, or launcher the script relies on—not solely an interactive terminal.

### Exercise L — Can locale affect sorting?

**Answer:** Yes. Document `LANG`/`LC_ALL` or locale policies; enforce a deterministic locale when required by contract.

### Exercise M — Does clean terminal rendering prove right file encoding?

**Answer:** No. Inspect raw file bytes or use strict decoding per contract.

### Exercise N — Does testing in WSL prove native Windows CMD support?

**Answer:** No. WSL runs a Linux userland; document WSL as its own environment.

### Exercise O — Can PowerShell 5.1 and 7+ share one matrix row?

**Answer:** Only when contract and evidence verify equivalent behavior for the relevant features; split rows whenever native argv, encoding, or cmdlets differ.

### Exercise P — Can screenshots replace exit codes?

**Answer:** No. Record numeric statuses from processes/harnesses and link machine-readable reports.

### Exercise Q — Should a test exiting 0 with schema-invalid output PASS?

**Answer:** No. Exit status is only one assertion; validate artifacts, schemas, and semantics.

### Exercise R — When should BLOCKED be used?

**Answer:** When tests cannot execute due to a prerequisite outside the harness, such as an unavailable runner; assign an owner/next action and do not count as PASS.

### Exercise S — Should a flaky test passing on the last retry be recorded as PASS?

**Answer:** Record flaky/retry history per policy; never hide earlier failures to manufacture false stability.

### Exercise T — Does a new commit inherit the previous commit's CI PASS?

**Answer:** Not automatically. Tie evidence to revisions; code, test, or dependency edits can invalidate prior results.

### Exercise U — What does an artifact hash prove?

**Answer:** Confirms bytes match the recorded digest; does not prove contents are functionally right or originated from trusted code.

### Exercise V — Why record the test suite revision?

**Answer:** Assertions and fixtures evolve; without test versions, pass counts cannot be compared accurately.

### Exercise W — Can Bash `pipefail` appear in a support contract?

**Answer:** Yes, if the script requires a supporting shell; name the interpreter and test at the minimum version.

### Exercise X — Does PowerShell `$?` replace `$LASTEXITCODE`?

**Answer:** No. One is a Boolean PowerShell success indicator, the other is a native executable's numeric exit code.

### Exercise Y — Does CMD `if errorlevel 1` mean strictly exit 1?

**Answer:** No; it checks status 1 or greater. Specify exact capture/comparison logic in batch scripts.

### Exercise Z — Can "no secrets leaked" be concluded from a clean screenshot?

**Answer:** No. Review logs/artifacts and run redaction tests; screenshots offer very limited evidence.

### Exercise AA — Why record runner image digests?

**Answer:** Tags can drift; digests uniquely identify the exact image that produced test results.

### Exercise AB — When should network filesystems be tested?

**Answer:** Whenever the support contract allows them or the script relies on locking, renames, or permissions there.

### Exercise AC — If a script times out yet cleanup succeeds, can it PASS?

**Answer:** Only if timeout was the expected negative scenario and assertions verify process termination, clean cleanup, and zero side effects. If a happy path timed out, it FAILS.

### Exercise AD — Do root tests prove service permissions are right?

**Answer:** No. Test under the real service identity or a representative identity with matching rights.

### Exercise AE — Without an ARM64 runner, how should ARM64 support be recorded?

**Answer:** Record `NOT_TESTED`/`UNKNOWN` when unverified. Never mark Tested; any support claim needs rationale and an explicit test plan.

### Exercise AF — Do minor dependency updates require retesting?

**Answer:** Assess via feature/risk maps. If implementation or flag behavior could shift, re-run relevant tests and update evidence validity.

### Exercise AG — When is a waiver valid?

**Answer:** With an approver, rationale, scope, expiration, and follow-up. Authors cannot self-grant `WAIVED` to bypass tests.

### Exercise AH — What is required to reproduce a test?

**Answer:** Revision, runner, shell/version, dependencies, cwd, command/arguments, fixtures, environment allowlist, expected outputs, and exit status.

### Exercise AI — Why log exact commands while redacting secrets?

**Answer:** Reviewers need the exact argv/launcher structure without leaking credentials. Keep structure intact and substitute placeholders for secrets.

### Exercise AJ — When can a script be called "portable"?

**Answer:** Once portability scope is defined and tested across representative implementations/platforms in the contract—never inferred from a single environment.

## 29. Self-check questions

1. **What does a support contract describe?** Environments and conditions the script commits to supporting.
2. **What does test evidence describe?** Concrete test runs, environments, assertions, and observed results.
3. **Does Supported mean Tested?** No.
4. **Does Tested automatically expand the support contract?** No.
5. **Why separate Not tested from Unsupported?** One lacks evidence; the other is excluded from scope.
6. **Can a skipped test count as PASS?** No.
7. **Is a blocked test always a failure?** Not necessarily; record cause/owner and exclude from PASS.
8. **Which OS details should be recorded?** Release/distro, architecture, and image/host identity within scope.
9. **Which shell details should be recorded?** Shell executable/path, edition/version, and invocation mode.
10. **Why record runtime/dependencies?** They shape syntax, available features, and outputs.
11. **Why record the exact launch method?** Shebangs, explicit interpreters, and profiles can select different environments.
12. **Why record working directory?** Relative paths depend on cwd.
13. **What does PATH control?** Command resolution and which executable runs.
14. **Does `command -v` verify execution?** No.
15. **Why record locale?** Sorting, parsing, and diagnostics can vary.
16. **Which scripts are affected by timezone?** Scripts handling dates, times, expirations, and timestamps.
17. **How should file encoding be verified?** Byte inspection or strict decoding per contract.
18. **Does right terminal display prove right file bytes?** No.
19. **Why do WSL tests not prove native Windows support?** WSL runs a Linux userland inside.
20. **Which PowerShell editions must be distinguished?** Windows PowerShell 5.1 and PowerShell 7.x.
21. **How does CMD `if errorlevel N` evaluate?** Status greater than or equal to N.
22. **When must Bash `PIPESTATUS` be read?** Immediately after the pipeline.
23. **Why separate stdout and stderr?** To keep machine-readable data free of diagnostic noise.
24. **Does exit 0 prove an artifact is valid?** No.
25. **What does artifact evidence need?** Reference/path, size/hash/schema, and expected vs actual checks.
26. **Does a hash prove content correctness?** No; it only checks byte match against a digest.
27. **Which revision does CI evidence need?** Exact code and test commit/revision.
28. **Are runner image tags always immutable?** No; digests pin identity.
29. **Why record test suite version?** Assertions and fixtures can change.
30. **How should flaky tests be recorded?** Retain retry history and mark flaky.
31. **What does a waiver require?** Approver, rationale, scope, expiration, and follow-up.
32. **Should the entire environment be logged?** No; allowlist and redact.
33. **Why inspect the child process environment?** Parent/terminals can differ from real launchers.
34. **Do root tests prove service permissions?** No.
35. **How should network failures be categorized?** DNS, timeout, TLS, authn, authz, and remote exit.
36. **What must portability tests compare?** Shell implementations, utilities, paths/encodings/streams, and semantics.
37. **Is one screenshot sufficient evidence?** No.
38. **What must negative tests check besides exit code?** Output, cleanup, side effects, and diagnostics.
39. **When do we record Not run?** When the test has not been executed yet.
40. **When do we record Blocked?** When execution cannot proceed due to external prerequisites or owner dependencies.
41. **Can an environment be supported yet untested?** Yes, provided the gap and rationale are documented clearly.
42. **Does a small code change automatically keep old evidence valid?** No; assess impact and re-run needed tests.
43. **Why record dependency paths?** Multiple executables sharing a name can exist.
44. **Why test interactive and CI separately?** Profiles, TTYs, and environments can differ.
45. **What does performance evidence need?** Input size, runner, duration, resource usage, and threshold.
46. **Why test concurrency separately?** Single-run renames do not prove multi-writer safety.
47. **How long should logs be retained?** Per retention policy and access classification.
48. **What must good redaction preserve?** Error IDs, test IDs, status, versions, and diagnostic structure.
49. **Why keep skips out of pass counts?** It distorts coverage and support claims.
50. **What three parts belong in a solid review conclusion?** Supported/tested scope, evidence, and limitations/follow-up.

## 30. Checklist for reviewing support conditions and test evidence

### 30.1. Support contract

- [ ] Are script purpose and user groups documented?
- [ ] Are supported OS/releases and architectures specified?
- [ ] Are shell/interpreter and minimum versions identified?
- [ ] Are mandatory and optional runtimes/dependencies listed?
- [ ] Are utility implementations/versions or feature assumptions documented?
- [ ] Are launch method and shebang specified?
- [ ] Are interactive/non-interactive and login/non-login modes distinguished?
- [ ] Are required identity and permissions defined?
- [ ] Are PATH and environment assumptions allowlisted?
- [ ] Are filesystem/path/symlink/network-mount assumptions specified?
- [ ] Are encoding, BOM, line endings, and locale specified?
- [ ] Are timezone/network/proxy assumptions stated if relevant?
- [ ] Are input size, runtime, disk, memory, and concurrency limits defined?
- [ ] Are unsupported/excluded environments listed?
- [ ] Are overly broad phrases like "portable" or "Windows/Linux supported" avoided?

### 30.2. Test matrix and coverage

- [ ] Does every environment have an ID and runner description?
- [ ] Was the minimum supported shell/runtime version tested?
- [ ] Was the pinned production/CI image tested?
- [ ] Were alternate utility implementations tested if in support scope?
- [ ] Were both interactive and non-interactive modes tested when behavior differs?
- [ ] Are smoke, positive, negative, and boundary tests included?
- [ ] Are integration tests included for child processes/filesystems/network where needed?
- [ ] Are portability/security/recovery tests included per risk?
- [ ] Does every test define Given/When/Then and a clear oracle?
- [ ] Are statuses recorded as PASS/FAIL/BLOCKED/NOT_RUN/SKIP_APPROVED/FLAKY?
- [ ] Are skip/blocked/not-run cases kept out of PASS counts?
- [ ] Is flaky/retry history preserved instead of erasing failures?
- [ ] Is the rationale for matrix equivalence classes documented?
- [ ] Are remaining coverage gaps identified?

### 30.3. Evidence and reproducibility

- [ ] Is evidence tied to the script commit/revision?
- [ ] Is evidence tied to the test suite/fixture revision?
- [ ] Are date/time and timezone recorded?
- [ ] Are OS, architecture, and shell path/version recorded?
- [ ] Are dependency paths/versions/feature probes recorded?
- [ ] Are exact invocation and working directory recorded?
- [ ] Are arguments redacted while preserving structure?
- [ ] Is an allowlisted environment recorded instead of dumping the full env?
- [ ] Are exit codes captured for every key command/stage?
- [ ] Is the wrapper/test harness exit code recorded?
- [ ] Are stdout/stderr captured separately per contract?
- [ ] Are artifact references, sizes/hashes/schemas saved where needed?
- [ ] Are before/after side-effect assertions recorded?
- [ ] Is an accessible CI run ID/link or source report attached?
- [ ] Are observed facts clearly separated from reviewer inferences?
- [ ] Were all placeholder/example values replaced with real evidence in actual reviews?

### 30.4. Security and privacy

- [ ] Are tokens, passwords, and private keys absent from logs/artifacts?
- [ ] Are internal paths/hostnames redacted per policy?
- [ ] Does redaction keep test IDs, error IDs, versions, and statuses intact?
- [ ] Are full process environment dumps and raw customer data avoided?
- [ ] Did tests avoid running as root/Admin just to pass permission checks?
- [ ] Did reviewers avoid running untrusted branch artifacts just to "preview"?
- [ ] Are artifact retention and access controls explicit?
- [ ] Are hashes/checksums treated strictly as integrity checks rather than correctness proof?
- [ ] Are unescaped terminal escapes and HTML injections kept out of review UIs?

### 30.5. Conclusion and follow-up

- [ ] Are supported, tested, not tested, and unsupported clearly separated?
- [ ] Does every PASS state a concrete scope?
- [ ] Does every FAIL cite test ID, expected vs actual, and impact?
- [ ] Does every BLOCKED item name an owner and next action?
- [ ] Does every waiver record approver, rationale, scope, and expiration?
- [ ] Are known limitations and residual risks listed?
- [ ] Are re-test triggers specified for dependency, runner, or code changes?
- [ ] Are follow-up owners and due dates assigned?
- [ ] Are conclusions strictly bounded within available evidence?

**Takeaway:** Script reviews never stop at "works on my machine". Every review needs a **readable support contract**, a **test matrix reflecting real environments**, and an **evidence record bound to specific revisions and test runs**. Document shells, versions, executable paths, dependencies, PATH, permissions, filesystems, encodings, locales, timezones, and launchers; capture exit statuses, streams, artifacts, side effects, and CI links; redact secrets; and separate PASS from skips, blocks, flakiness, and waivers. Conclusions must never stretch wider than committed scope and real evidence. When an environment is untested, mark it untested; when unsupported, mark it out of scope; when broken, preserve the evidence so others can reproduce and fix it.
