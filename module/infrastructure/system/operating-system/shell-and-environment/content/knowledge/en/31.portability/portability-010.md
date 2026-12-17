# Capability testing instead of guessing by operating system name

> **Chapter:** Portability
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, testable automation.

A script runs cleanly on a developer's Linux machine because it uses `date -d`, `sed -i`, and `sort -V`. When moved into an Alpine container, it is still on Linux yet utilities may be BusyBox, missing options or differing in semantics. On macOS, default `date` may use BSD syntax, yet the user might have installed GNU coreutils. A Windows job running under Git Bash, PowerShell, or WSL faces different shells, PATHs, and tools. **Operating system name alone is insufficient to conclude which features exist in the actual running process.**

When a job needs version sorting, the right question isn't "is this Linux?" but "does the available `sort` interface **return versions in the right order** for sample data?" When atomic file writes are required, the question isn't "is this Unix?" but "do the filesystem, permissions, and API actually perform the required operation?" When needing a PowerShell parameter, don't infer from Windows version alone; inspect the **cmdlet and parameters of the running PowerShell process**.

This lesson teaches **capability detection** and **behavioral probing** as techniques for writing portable scripts. It does not reject OS/version detection: some tasks genuinely depend on kernel, ABI, or platform APIs. The core point is **testing at the right layer** and picking fallbacks with an identical business contract rather than assuming OS names represent every installed utility.

Lab snippets only run read-only observation commands, process strings in memory, or create test files inside an invocation-owned temporary directory. There is no need to touch the Registry, alter `/bin/sh`, run `sudo`, or test write/delete commands on real data.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **OS detection**, feature detection, and behavioral probing.
2. Specify required capabilities, sample inputs, expected outputs, and exit statuses explicitly.
3. Distinguish "command resolves," "parser accepts," "runs without crashing," and "correct business behavior."
4. State the limitations of `uname -s`, `$OSTYPE`, `$SHELL`, distro metadata, and version strings.
5. Identify differences between kernel, shell, userland, containers, and toolchains.
6. Separate shell features from external utility options.
7. Use `command -v` and `Get-Command` appropriately.
8. Probe options with small, side-effect-free operations.
9. Distinguish "no match" from syntax/permission/IO errors when a probe fails.
10. Test capabilities by **real results**, rather than relying solely on `--help`.
11. Probe `pipefail` without mutating the parent process's shell options.
12. Keep Bash-only grammar out of POSIX sh scripts where the parser rejects it beforehand.
13. Recognize GNU/BSD/BusyBox differences in `sort`, `date`, `stat`, `sed`, `grep`, and `find`.
14. Explain why `--version` is useful yet does not guarantee behavior.
15. Handle PATH, aliases/functions/shims, and executable provenance.
16. Pick fallbacks with identical output contracts without silently changing algorithms.
17. Know when **failing explicitly** is safer than using a non-equivalent fallback.
18. Design temporary-file probes with strict ownership, cleanup, and bounded side effects.
19. Understand TOCTOU and why a passing probe does not guarantee the subsequent operation succeeds.
20. Use PowerShell to inspect cmdlets, parameters, editions, and runtime behaviors.
21. Know that Python, Node.js, and .NET provide capability/path APIs independent of OS names.
22. Distinguish availability checks from permission checks and security policies.
23. Design CI matrices around real shells, images, and utility implementations.
24. Log probe/adapter choices adequately without leaking environments or secrets.
25. Choose appropriate probe timings across build, startup, and runtime.
26. Build a portability review checklist aligned with system contracts.

## 2. One right question beats many OS branches

Compare two designs:

```text
Guessing by OS:
  if Linux -> use stat -c %s
  if Darwin -> use stat -f %z
  otherwise -> error

Capability probing:
  need: regular file size in bytes
  try interface A on sample file of size=3
    status=0 and output=3 -> select A
  otherwise, try interface B on the same sample
    status=0 and output=3 -> select B
  if neither satisfies -> fail clearly, or use a standard filesystem API
```

The second approach tests **what the job actually needs**. Still, a test on a three-byte file does not prove every race, permission, symlink, large file, or network filesystem works cleanly. **Probes reduce wrong assumptions; they do not replace validation and error handling on real operations.**

## 3. Target contract: mandatory environments and behaviors

Before writing probes, document the contract:

| Component | Example requirement |
| --- | --- |
| Interpreter | POSIX sh tested on dash and BusyBox ash. |
| Utility | A version sort putting `2` before `10`, not just lexical sort. |
| Input | UTF-8; filenames with spaces; version field in specified format. |
| Environment | Trusted PATH, `C` locale for ASCII probes. |
| Filesystem | Output inside authorized workspace, never operating outside root. |
| Process | Non-interactive; no password prompts; explicit timeouts and exit codes. |
| Fallback | Must preserve business meaning or reject the task. |
| Validation | Tests covering shell parser, behavior, statuses, permissions, and failure modes. |

There is no "universal portability"; there is only **correctness within a declared and verified target set**.

## 4. Capability selection flowchart

```mermaid
flowchart TD
    A["Business & data requirements"] --> B["Identify layer: shell, utility, runtime, filesystem"]
    B --> C{"Standard API available and meets contract?"}
    C -->|Yes| D["Check preconditions and use API"]
    C -->|No| E["Probe with harmless input"]
    E --> F{"Status 0 and right output?"}
    F -->|Yes| G["Select compatible adapter"]
    F -->|No| H{"Equivalent fallback exists?"}
    H -->|Yes| G
    H -->|No| I["Report unsupported capability"]
    G --> D
    D --> J["Run real operation and check postconditions"]
    J --> K{"Completed?"}
    K -->|Yes| L["Return success and log adapter"]
    K -->|No| M["Return error, recover per contract"]
```

There is no step saying "probe PASSED so skip all subsequent error checks." Filesystems, process permissions, binaries on PATH, configs, and input states **can change** after a probe.

## 5. Four levels of verification

| Level | Question asked | Example | Does not prove |
| --- | --- | --- | --- |
| **Presence** | Does the command/API name resolve? | `command -v sort`. | That `sort -V` works. |
| **Syntax** | Does the parser accept source/options? | `dash -n script.sh`. | That the script runs accurately. |
| **Execution** | Does the command launch and exit cleanly? | `tool --version`. | That business logic works. |
| **Behavior** | On a controlled fixture, are output/status right? | Sorts `10`, `2` into `2`, `10`. | All inputs, security, and concurrency. |

An independent axis is **trust**: does the resolved executable come from a trusted source/version with appropriate permissions? A malicious binary could still print an expected `--version` or probe answer.

## 6. `uname -s` is informative yet insufficient

A common observation command:

```sh
uname -s
```

Knowing the OS family helps when picking ABI-specific binaries, syscalls, or genuinely OS-dependent config paths.

It **does not prove**:

- `/bin/sh` is Bash.
- `grep -P` supports PCRE.
- `date -d` uses GNU semantics.
- `sed -i` takes identical syntax across machines.
- `sort -V` exists.
- `find -printf` exists.
- `timeout` is installed.
- The current working directory is writable.

A `Linux` label covers wildly varied userlands; a `Darwin` label does not prevent GNU tools from being installed via a package manager.

## 7. Kernel, distro, userland, shell, and container differ

Consider environments that can all report a Linux kernel:

```text
Linux host -> Bash + GNU coreutils
Alpine container -> BusyBox ash + BusyBox applets
Debian container -> dash + GNU utilities
Minimal container -> lacks grep or sort
WSL -> Linux userland running atop Windows
```

The OS name **never tells you** which packages are installed, which binary PATH resolves, which rights your user holds, or which program parses shell code. Containers share a host kernel while isolating filesystems, accounts, mounts, executables, and configs.

### Rule

**Verify inside the actual job execution environment.** Probes on a developer laptop do not replace running inside Docker/CI/services/remote SSH. With digest-pinned images, capabilities can be tested during build/CI and re-verified against key runtime conditions.

## 8. `$SHELL`, `$OSTYPE`, and env variables do not prove the interpreter

In Bash, `$OSTYPE` describes the platform per Bash's conventions. `$SHELL` usually holds the user's configured login shell.

However:

```text
Parent: interactive Bash
Child:  /bin/sh script.sh
```

The child script is parsed by `/bin/sh`, even though `$SHELL` in the environment says `/bin/bash`.

`$BASH_VERSION` or familiar variables **can also be assigned or inherited** in unusual setups; never treat environment variables as security proof.

### When genuine Bash is required

- Explicitly declare interpreter and minimum version.
- Invoke via the right launcher/shebang.
- Never run `sh bash-script.sh` expecting the shebang to take effect.
- Test using a Bash version within the target set.
- Never alter the system-wide `/bin/sh` symlink just to fix one script.

## 9. `command -v` checks presence, not behavior

POSIX shell:

```sh
if command -v sort >/dev/null 2>&1; then
    printf 'sort can be resolved\n'
else
    printf 'sort is unavailable here\n' >&2
fi
```

This only answers whether the current shell can **resolve the name**. It does not guarantee `sort` is an external binary rather than a function/alias, does not prove `-V` works, and does not verify trusted provenance or version.

`which` is an external utility with inconsistent behavior that may miss shell aliases/functions. For critical executable selection, control PATH, executable paths, provenance, and real versions.

## 10. PATH and shims make probes time-sensitive

A job:

```text
Startup: PATH=/usr/bin:/bin
After tool setup: PATH=/opt/toolchain/bin:/usr/bin:/bin
```

may resolve two completely different `java`, `sort`, or `python` binaries.

### Consequences

- Probing before modifying PATH proves nothing about tools selected after setup.
- Version-manager shims may dispatch dynamically by cwd or config files.
- Shell hash caches, aliases, and functions alter lookup.
- Non-interactive CI shells may skip terminal profile files.
- Child processes may receive custom env/cwd from their caller.

**Bind probes to the exact executable/adapter you intend to run**, not OS name or a `command -v` run in another session.

## 11. Controlled inputs and expected outputs

Weak probe:

```sh
sort -V </dev/null >/dev/null 2>&1
```

This only tells you an invocation didn't error on empty input.

A stronger probe uses inputs that distinguish behaviors:

```sh
actual=$(printf '10\n2\n' | LC_ALL=C sort -V 2>/dev/null)
rc=$?

if [ "$rc" -eq 0 ] && [ "$actual" = "$(printf '2\n10')" ]; then
    printf 'Version-sort example works\n'
else
    printf 'Version-sort example did not work\n'
fi
```

Lexical sort normally puts `10` before `2`, whereas version sort yields `2` before `10`.

### Limitations

- This is a **tiny fixture**—it does not verify all semver/epoch/prerelease rules.
- Command substitution strips trailing newlines; comparison here checks the string afterward.
- The probe uses the `C` locale and says nothing about collation in other locales.
- If strict version sorting is required, prefer a specification-compliant version library/parser.

## 12. Exit statuses must be interpreted semantically

A probe can yield:

| Status | Possible meaning |
| --- | --- |
| `0` | Operation or test pattern succeeded. |
| `1` | No match, different input outcome, or ordinary failure. |
| `2` or other | Parse error, unsupported option, I/O error, permission error, or runtime failure. |
| No process status | Failed to spawn executable or bad cwd. |
| Timeout | Outcome unknown; partial side effects may have occurred. |

**Never read every nonzero code as "missing feature"** while ignoring infrastructure failures. For `grep`, status 1 means *no match*, distinct from error statuses. Design fixtures that **definitely match when the feature exists** and capture stderr for diagnostics.

## 13. `grep -E` vs. `grep -P`

When POSIX extended regex suffices:

```sh
printf 'a2\n' | LC_ALL=C grep -Eq '^a[0-9]$'
```

may be enough. If PCRE features like lookahead are genuinely needed, probe specifically:

```sh
if printf 'ab\n' | LC_ALL=C grep -Pq 'a(?=b)' 2>/dev/null; then
    printf 'Required PCRE example works\n'
else
    printf 'Required PCRE example unavailable or failed\n'
fi
```

### What cannot be inferred

- That all PCRE syntax, Unicode modes, or performance characteristics are supported.
- That regexes are safe against ReDoS across all inputs.
- That another utility also accepts `-P`.
- That failing to match an arbitrary input means the option is missing.

Before requiring an extension, check whether `grep -F`, `grep -E`, or a string API satisfies a simpler contract.

## 14. `--help` is not a capability certificate

Help text may fail to reflect actual runtime behavior:

- Build-time options compiled out.
- Wrappers printing help on behalf of an underlying binary.
- Localized help text.
- Option accepted with differing semantics.
- Same flag meaning different things on GNU/BSD/BusyBox.
- `--help` rejected by the tool even when the feature works.

When needing a specific option, **test that exact option with harmless data and compare outputs**. When safe probing is impossible (e.g., deployment or data deletion), pin dependencies/versions, test in staging, and verify production preconditions via safe APIs.

## 15. `--version` is helpful yet doesn't replace behavioral tests

Version detection makes sense when:

- An ABI/protocol or language feature starts at a known version.
- A security fix or bug workaround ties to a version.
- A vendor-published support matrix applies.
- Packaging/installing controlled builds.

Yet vendors backport patches, disable compile flags, wrap binaries with misleading strings, or alter behavior via configs. Therefore **version is supplemental evidence**, not absolute proof.

Good practice combines **dependency pinning + capability testing + runtime error handling** for critical features.

## 16. Classifying probes by side effects

| Probe type | Example | Safe approach |
| --- | --- | --- |
| Pure observation | Sort sample text in a pipe. | No files created; check status/output. |
| Read-only | Read metadata of a lab file. | Path within authorized scope. |
| Temporary write | Create a single temp file and measure size. | Isolated workspace, restricted perms, cleanup. |
| Network | Query protocol/version endpoint. | Auth/rate-limited; never hit unknown endpoints. |
| Data mutation | `sed -i`, deploy, permission changes. | Never probe directly on production. |
| Elevated privilege | `sudo`, Registry, system configs. | Never elevate just to probe capabilities. |

**The best probe has the smallest possible footprint** that still distinguishes the behaviors your contract cares about.

## 17. TOCTOU: capabilities can change after checking

Example:

```sh
[ -w "$dir" ] && some_writer "$dir/output"
```

Even if `[ -w "$dir" ]` succeeds, the filesystem may be remounted read-only, hit quota, change ACLs, or have the directory swapped between check and write.

### Principles

1. Probes only guide adapter selection.
2. Actual operations must still check statuses and errors.
3. Verify postconditions on real data.
4. Under concurrency, use locks/transactions/conditional writes where required.
5. Never treat permission failure as an excuse to invoke `sudo`.
6. Never treat test-then-delete/overwrite as an atomic transaction.

**A passing probe is not a guarantee that resources will remain available.**

## 18. Shell parser vs. shell runtime

Three separate layers:

```text
Script has unparseable syntax -> fails before any branch runs.
Parser accepts command -> builtin/option can still fail at runtime.
Command exits 0 -> output may still violate the contract.
```

For example, a Bash array:

```bash
items=("first" "second")
```

is not POSIX sh syntax. You cannot place it inside an `if` branch in a `/bin/sh` script thinking the runtime condition protects the parser.

### Right approach

- Write genuine POSIX sh if the contract demands it.
- Or use a POSIX launcher containing only portable syntax that invokes a **separate** Bash script.
- Test syntax with the target shell itself, not just `bash -n`.
- When probing Bash capabilities, run **static** test code inside a separate Bash process.

## 19. Probing `pipefail` inside a subshell

`pipefail` is widespread in Bash and several shells, yet not guaranteed across every shell/version a job may encounter.

Lightweight probe:

```sh
if ( set -o pipefail ) >/dev/null 2>&1; then
    printf 'pipefail option is recognized\n'
else
    printf 'pipefail option is unavailable here\n'
fi
```

Wrapping in `(...)` prevents the option from leaking into the parent shell.

### Verifying actual behavior

```sh
if (
    set -o pipefail || exit 1
    ( exit 7 ) | cat >/dev/null
    [ "$?" -eq 7 ]
) 2>/dev/null; then
    printf 'Required pipeline behavior observed\n'
else
    printf 'Required pipeline behavior unavailable\n'
fi
```

This code **modifies no files**; `(exit 7)` is an intentionally failing producer.

**Never treat this result as proof that every pipeline returns identical statuses in all contexts**; if a job requires per-stage statuses, design an explicit collection mechanism.

## 20. An `if` branch cannot rescue unsupported shell syntax

Anti-pattern:

```sh
#!/bin/sh
if command -v bash >/dev/null 2>&1; then
    # Never put real Bash arrays in sh source:
    # values=(one two)
    :
fi
```

Uncommenting that array line can prevent a POSIX shell from **parsing the compound command/function** before the `if` condition ever runs.

### Safer thin launcher

```sh
#!/bin/sh

if ! command -v bash >/dev/null 2>&1; then
    printf 'Bash required but not available\n' >&2
    exit 127
fi

exec bash /opt/myapp/trusted-bash-script.sh "$@"
```

The path is illustrative—that file must be deployment-managed code, never user input. Ensure the Bash binary comes from a trusted source under strong threat models.

## 21. `date -d` and time-related probes

GNU `date` supports epoch syntax:

```sh
date -u -d '@0' '+%Y-%m-%d'
```

Some BSD `date` builds use a different interface, such as `-r` for epoch seconds. Never infer purely from `uname`.

A fixed-input read-only probe:

```sh
actual=$(LC_ALL=C date -u -d '@0' '+%Y-%m-%d' 2>/dev/null)
rc=$?

if [ "$rc" -eq 0 ] && [ "$actual" = '1970-01-01' ]; then
    printf 'GNU-style epoch interface works\n'
fi
```

### Limitations

- Verifies **only that exact input form**, not the full natural-language parser.
- ISO 8601, timezones, DST, and leap seconds may require a dedicated library.
- A `date` version might accept `-d` yet reject other expressions.
- `TZ`/locale affect output; testing `-u` and `C` only verifies that specific context.

## 22. GNU/BSD `stat`: must compare real output

GNU-style:

```sh
stat -c %s file
```

Common BSD-style:

```sh
stat -f %z file
```

A flag like `-f` **can exist in GNU `stat` with a totally different meaning**, so "exit 0 on `stat -f`" does not prove BSD size formatting works.

### Meaningful probe

- Create a sample regular file containing **exactly three ASCII bytes**.
- Try `stat -c %s` and verify output equals `3`.
- Otherwise, try `stat -f %z` and verify output equals `3`.
- If neither works, fall back to a runtime filesystem API or fail.
- Real job files must still handle permissions and races.

**Never write to production files to run probes.** Labs later in this lesson use an invocation-created temp directory.

## 23. `sed -i`: never probe by editing real configs

A command:

```sh
sed -i 's/old/new/' production.conf
```

is unacceptable as a probe. `-i` differs on backup suffixes and file-rewrite semantics between GNU and BSD.

### Right evaluation approach

1. Confirm whether in-place editing is truly needed.
2. If only transforming text, stream `sed` stdout into an isolated temp file.
3. If in-place mode is required, test on a **lab file**.
4. Verify content, status, and owner/mode/ACLs against contract.
5. Account for crashes, overwrites, symlinks, and concurrency.
6. Maintain tested OS adapters or use a parser/runtime API.

A probe that alters critical files **is no longer harmless observation**.

## 24. `readlink -f`: path normalization has multiple meanings

`readlink -f` may exist in GNU utilities, yet not in all BSD/macOS/BusyBox builds. Even when present, symlink loops, missing files, and directory permissions vary by implementation.

### Before probing

- Distinguish lexical normalization from **filesystem** realpath.
- If a runtime API like Python `Path.resolve()` or Node `fs.realpath()` is available, consider using it.
- Never use raw string prefixes to guard workspaces (`/srv/jobs-evil` differs from `/srv/jobs`).
- Never treat canonicalization as a complete TOCTOU defense.
- Never create symlinks or delete real paths in automated probes.

Feature detection never replaces **path authorization and identity checks**.

## 25. `find -printf`, `-print0`, and `xargs -0`

`find -printf` is a common GNU find extension. `-print0` and `xargs -0` are valuable when filenames contain newlines, yet must be checked against **target utility implementations**.

### Two distinct contracts

1. **Per-file argv dispatch:** POSIX `find -exec ... {} +` or a filesystem API avoids line-based path parsing.
2. **NUL-delimited filename streaming:** verify both producer `-print0` and consumer `-0`, not just one end.

Avoid:

```sh
for f in $(find "$root" -type f); do
    ...
done
```

for arbitrary filenames. Word splitting and globbing corrupt data boundaries.

## 26. Empty `xargs` and the `-r` option

Some `xargs` builds support `-r`/`--no-run-if-empty`; empty-input behavior varies across implementations.

**Question to ask:** "When stdin is empty, is the target program invoked?"

Never use `rm`, `chmod`, `deploy`, or side-effecting commands to probe default behavior. Pick a harmless observation binary in a lab, or restructure the workflow to skip `xargs` on empty lists.

Accepting the same flag name does not guarantee **exactly-once invocation** across edge cases.

## 27. `mktemp` and safe temporary directories

`mktemp` is widespread, yet options/template rules differ slightly across platforms. When creating a temp directory:

1. Select an authorized temp root.
2. Use `mktemp` syntax matching the target implementation/version.
3. Capture exit status and path.
4. Verify the created directory exists and belongs to the invocation.
5. Never treat empty output as a valid path.
6. Restrict permissions to avoid data exposure.
7. Clean up strictly the created directory, never parents or others' data.
8. Never assume `/tmp` is writable or on the same filesystem as output.

In Python/Node/.NET applications, using the runtime's temp-directory API gives a clearer contract than multi-layer CLIs.

## 28. Never treat `test -w` as a write guarantee

Example:

```sh
[ -w "$dir" ]
```

gives an advisory snapshot at check time, yet quotas, ACLs, mounts, symlinks, or races can still cause subsequent file creation to fail.

### Proper design

- Use advisory checks only to catch misconfigurations early.
- Perform the real **create/write** inside the job scope with appropriate flags/APIs.
- Check errors and postconditions.
- Under multiple writers, use locks/transactions/atomic creates per contract.
- Never auto-run `sudo` or `chmod 777` because a test failed.

**A probe answers "seems available right now," not a system-wide guarantee.**

## 29. Probes must not mutate parent shell state

Side-effecting examples:

```sh
set -o pipefail
cd /tmp
export PATH=/opt/new-tool/bin:$PATH
umask 077
```

These alter options, cwd, environment, or file creation masks for every subsequent step in the current shell.

### Safeguards

- Use subshells `(...)` when probing shell state.
- Spawn child processes with isolated env/cwd via application APIs.
- Never write persistent User/Machine environment settings for a capability probe.
- For file probes, use isolated lab workspaces.
- To check privileged APIs, use proper policy APIs; never self-elevate.
- Never `eval` dynamically built input strings to test parsers.

**Probes must have smaller impact than the real task**, unless running in an isolated sandbox/staging environment.

## 30. Probe locale is part of the fixture

Example:

```sh
LC_ALL=C sort
```

ensures consistent ASCII bytewise behavior.

Yet if the task requires Vietnamese collation or Unicode regexes, an `LC_ALL=C` probe **proves nothing** about production locale behavior.

### Document clearly

- Input encoding (bytes vs. text).
- Probe locale/timezone.
- Expected line counts, newlines, and whitespace.
- Whether shell command substitution strips trailing newlines.
- Whether output must match byte-for-byte or semantically.
- Whether Unicode case folding, grapheme clusters, or special regex modes are expected.

When multilingual text correctness matters, a versioned Unicode library fits better than chained shell utilities.

## 31. Fallbacks must preserve business semantics

A semantically broken fallback:

```text
sort -V missing -> use plain sort
```

If a job selects the "latest version," lexical sorting can pick the wrong version.

### Valid fallbacks

- An approved version-comparison library under a documented contract.
- Another utility passing equivalent behavioral fixtures.
- A pinned and tested OS-specific adapter.
- Or fail explicitly with: **required version sorting capability unavailable**.

Never call an alternative a fallback if its only virtue is **"the command didn't crash"** while business output changed.

## 32. Log why an adapter was chosen

When startup selects between interfaces:

```text
adapter=gnu-stat
adapter=bsd-stat
adapter=runtime-api
```

logs should capture:

- Operation ID.
- Selected adapter.
- Capability fixture pass/fail (without raw secret inputs).
- Executable path/version if policy permits.
- Relevant locale/mode.
- Exit status and error category.
- Date/runner image version for debugging.

**Never dump the entire environment, tokens, or command arguments containing secrets.** Logging `"Linux"` rarely explains why `stat -f` gave strange output.

## 33. PowerShell: probe cmdlets inside the active session

Never assume "modern Windows has this cmdlet." The active PowerShell process could be Windows PowerShell 5.1, PowerShell 7.x, or a session with constrained modules/commands.

A **presence** check:

```powershell
$command = Get-Command Get-FileHash -ErrorAction SilentlyContinue

if ($null -ne $command) {
    Write-Output 'Get-FileHash resolves in this session'
}
else {
    Write-Output 'No Get-FileHash command found'
}
```

### What remains unproven

- Whether the resolved command is the official cmdlet or a shadowing function/alias.
- Whether the caller has read permission on the target file.
- Whether the required hash algorithm is supported.
- Whether module/constrained-language/JEA policies allow execution.
- Whether output satisfies specific security requirements.

To compute a file hash, **call the API on an authorized file** and handle exceptions. Presence probes are only an initial signal.

## 34. PowerShell: check parameters, never guess from OS

To check whether `Start-Process` in this session has `-Environment`:

```powershell
$cmd = Get-Command Start-Process -ErrorAction Stop

$hasEnvironmentParameter = $cmd.Parameters.ContainsKey(
    'Environment'
)

Write-Output "Environment parameter available: $hasEnvironmentParameter"
```

This beats checking Windows build numbers.

### Still insufficient alone

- Parameter handling of PATH/null/empty values varies across PowerShell versions.
- Features may appear only under specific parameter sets/contexts.
- `ProcessStartInfo`/`.NET` still enforce OS and permission limits.
- Parameter presence does not prove child spawning succeeds.
- Custom modules/functions can shadow default commands.

**When per-child environments are required**, prefer APIs with clear contracts, tested on the exact PowerShell process running the job.

## 35. PowerShell: check command source

PowerShell resolves command names by precedence (alias, function, cmdlet, application). Inspect the real command:

```powershell
Get-Command git -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

This only observes; it does not run Git.

### Why does this matter?

- An alias can share a name with an application.
- A function can override a command.
- Git Bash, MSYS2, and native Windows git may sit at different PATH entries.
- `.cmd` wrappers parse arguments differently than `.exe` binaries.
- Returning a path from `Get-Command` does not verify signatures or detect tampering.
- Execution policies may block a PowerShell command when invoked.

Never turn command discovery into proof of **trust**. For trusted automation, pin executable paths and restrict write access to containing directories.

## 36. PowerShell: checking .NET method or property features

Some PowerShell code needs newer .NET members. Instead of inferring from `$PSVersionTable.OS`, inspect the type/member metadata directly:

```powershell
$psi = [Diagnostics.ProcessStartInfo]::new()

$hasArgumentList = $null -ne (
    $psi.PSObject.Properties['ArgumentList']
)

Write-Output "ProcessStartInfo.ArgumentList: $hasArgumentList"
```

### Warnings

- `PSObject.Properties` observes PowerShell ETS and reflection; where custom type adapters exist, verify the actual method/property invocation.
- Windows PowerShell 5.1 runs on .NET Framework; PowerShell 7+ runs on modern .NET; API surfaces differ.
- If an API is absent, code needs a fallback or minimum runtime requirement.
- Even if an API exists, invalid inputs or missing permissions can fail at call time.

**Checking member availability does not replace testing real behavior.**

## 37. PowerShell: inspect filesystems via APIs, never guess Windows

Read-only example:

```powershell
$path = (Get-Location).ProviderPath

$exists = Test-Path -LiteralPath $path -PathType Container

[pscustomobject]@{
    Directory = $path
    Exists    = $exists
}
```

### Do not over-conclude

- `Test-Path` only checks at call time.
- `Get-Location` can reflect a non-filesystem provider; verify provider paths.
- Path existence does not guarantee writability or read access to targets.
- UNC paths, mapped drives, ACLs, and network credentials have distinct semantics.
- `-Force` does not make an operation transactional.
- For sensitive paths, never print full paths to public logs.

Verify **real operation capabilities** via APIs and exception handling rather than guessing from Windows/macOS/Linux.

## 38. CMD: no standard parameter-probing framework across executables

In CMD, scripts often use:

```cmd
where.exe git
```

to find executables on PATH, or:

```cmd
if exist "C:\Tools\tool.exe" echo Found
```

These only check location/existence, **not tool behavior**.

### Limitations

- `where.exe` is not a CMD builtin `where` in every context.
- `.bat`/`.cmd` files go through CMD's parser; native `.exe` binaries use their own parsers.
- `%ERRORLEVEL%`/`if errorlevel` require exact syntax.
- `%`, `!`, `^`, `"`, `&`, and `|` in untrusted data can be parsed by CMD.
- `setlocal DisableDelayedExpansion` may be needed to protect `!` in batch sections.
- Existence never proves policy or permissions allow execution.

For cross-platform scripts, build **dedicated CMD/PowerShell adapters** instead of assembling OS-branched command strings hoping quoting holds.

## 39. CMD `if errorlevel` and status classification

In CMD:

```cmd
tool.exe --check
if errorlevel 1 (
    echo Tool reported nonzero status. 1>&2
    exit /b 1
)
```

`if errorlevel 1` checks **exit status >= 1**, not strictly equal to `1`.

### Read utility contracts carefully

- Some tools use code `1` for "no match," not "missing option."
- `robocopy` defines its own status codes; several codes under 8 do not indicate fatal copy failures per docs.
- Subsequent batch commands overwrite `ERRORLEVEL`.
- Snapshot statuses immediately if needed later.
- Never retry infinitely on invalid inputs or missing permissions.

A probe without contract-defined **success statuses** easily misclassifies outcomes.

## 40. Python: API-based feature checks instead of `sys.platform`

Python exposes interfaces like:

```python
import os
import shutil
import sys

print("platform:", sys.platform)
print("python:", sys.version_info[:3])
print("git location:", shutil.which("git"))
print("cwd:", os.getcwd())
```

These help diagnostics, yet **`shutil.which("git")` does not prove Git works or supports a specific option**.

### When tool behavior is needed

Use `subprocess.run` with a trusted executable, separate `args`, a fixture input, a timeout, and check status/output. If the task is merely reading sizes or paths, prefer `pathlib`/`os.stat` over invoking OS-varying `stat` CLIs.

Distinguish **spawn failures** from processes that started and returned nonzero.

## 41. Python: a purely in-memory behavioral probe

Using the active Python interpreter as a child to verify argv and Unicode without touching a shell:

```python
import json
import subprocess
import sys

value = "Báo cáo & dữ liệu"

code = (
    "import json,sys; "
    "print(json.dumps(sys.argv[1:], ensure_ascii=False))"
)

run = subprocess.run(
    [sys.executable, "-c", code, value],
    shell=False,
    capture_output=True,
    text=True,
    check=True,
    timeout=5,
)

received = json.loads(run.stdout)
assert received == [value], "Argument round-trip failed"
```

### Purpose

- Verifies an **in-runtime process invocation property**.
- Creates no files; runs no dynamic shell strings.
- `sys.executable` avoids PATH ambiguity.
- Does not imply other applications share Python's argv parser.
- Does not act as security proof for privileged children.
- May fail if policy blocks spawning subprocesses; report that explicitly as a **runtime capability** gap.

## 42. Node.js: never infer features from `process.platform`

Node.js provides:

```javascript
console.log(process.platform);
console.log(process.versions.node);
console.log(process.execPath);
```

Yet platform strings do not tell whether a filesystem mount is writable, and Node version says nothing about flags supported by external binaries.

### Runtime feature detection

```javascript
const fs = require("node:fs");

const canReadFile = typeof fs.readFileSync === "function";
console.log({ canReadFile });
```

This checks only API presence. When reading real files, use `try/catch` or promise rejections for permissions, missing paths, and I/O errors.

Never treat `process.platform === "linux"` as guaranteeing `grep`, `sed`, or Bash exist.

## 43. Node.js: probing external executables with real argv

A Node.js structuring example using a **provenance-verified executable**:

```javascript
const { spawnSync } = require("node:child_process");

function runProbe(exe, args, expected) {
  const result = spawnSync(exe, args, {
    shell: false,
    encoding: "utf8",
    timeout: 5000,
    maxBuffer: 1024 * 1024
  });

  if (result.error) return false;
  return result.status === 0 &&
    result.stdout.trim() === expected;
}
```

### Do not overlook

- `exe` must come from a trusted source, never arbitrary user input.
- `args` must stay separate array elements.
- `shell: false` eliminates the **local** shell, not the target tool's parser.
- `.cmd`/`.bat` files on Windows can still invoke CMD, requiring wrapper-aware testing.
- Timeouts do not guarantee all grandchild processes terminate.
- `trim()` fits only when trailing whitespace **is outside the contract**; for exact byte checks, compare Buffers.

Never pass production files or side-effecting commands into this function just to "see if it works."

## 44. .NET: API discovery and real permissions

A .NET application can check:

- Whether a type/member API exists.
- `RuntimeInformation.IsOSPlatform` when **OS-specific APIs** genuinely require branching.
- File/Directory APIs for metadata.
- `ProcessStartInfo` for executable/args/cwd/env.
- Exceptions raised by real operations.

### Distinguish

```text
OSPlatform = Windows
```

does not prove:

```text
ProcessStartInfo.ArgumentList works on the active runtime
Target directory is writable
PowerShell 7 is installed
Tool.exe on PATH is the right version
```

Even when startup checks pass, handle errors **at the point of call**. Across runtime targets (.NET Framework vs. modern .NET), pin a **minimum runtime** or build explicit adapters instead of checking OS name alone.

## 45. Network feature detection requires authorization

An API client needs to know which protocol version a server supports. A sound approach is querying a server-provided **protocol negotiation/capabilities endpoint**.

A poor approach:

```text
Attempt a create/delete mutation just to see whether the server supports it.
```

### Principles

- Use standard read-only/metadata endpoints where available.
- Authenticate and verify server identity.
- Never guess protocol support from server hostnames or OSes.
- Never send arbitrary commands/SQL as a "probe."
- Enforce timeouts, rate limits, and retry policies.
- Distinguish network failures from the server reporting "feature unsupported."
- Never use production state-mutating APIs as health checks.
- Record protocol versions/capabilities from structured responses.

**Even probes that touch no local files can trigger billing, audit logs, or rate limits.**

## 46. Permissions, policies, and features are separate axes

An application may see `docker` or `Restart-Service` while the running process **lacks authorization** to execute it.

Distinguish:

```text
Feature exists
Executable starts
Current identity is authorized
Target resource is accessible
Operation succeeds
```

If a job needs administrative capabilities, provision service accounts/tokens/capabilities per policy. **Never auto-retry with `sudo` or alter ACLs** as a fallback for a failed probe.

Missing permissions indicate misconfiguration, not a missing OS feature.

## 47. Trusted executable provenance matters as much as capabilities

A plugin, wrapper, or untrusted binary can return the expected probe output on dummy fixtures and behave maliciously on real inputs.

### Trust boundaries to enforce

- Does the executable sit in a directory with proper ownership/permissions?
- Which `PATH` resolved the name?
- Are symlinks, aliases, functions, or shims interposed?
- Are build artifacts pinned by hash/signature per policy?
- Can unprivileged users write into the service's `PATH`?
- Does a config file allow command overrides?
- Do child processes inherit unnecessary secrets?

**Behavioral probing checks compatibility, not executable trustworthiness.**

## 48. Never run destructive actions as probes

Commands unsuitable for casual probing:

```text
rm -rf ...
rsync --delete ...
robocopy /MIR ...
chmod/chown on real paths
sed -i on real configs
systemctl restart ...
database migrations
deploy/rollback
```

These operations can cause side effects **even when returning errors**.

### Alternatives

- Read official docs, versions, and protocol contracts.
- Use **tool-supported** dry-runs while understanding dry-run limits.
- Test inside a sandbox/test workspace using dummy data.
- Use staging/CI with clearly isolated permissions and volumes.
- When safety cannot be proven, **never auto-probe**.

Never assume `--dry-run` is universally harmless or shares identical semantics across all CLIs.

## 49. Filesystem probes inside an isolated temp workspace

To probe a size-reporting interface, create a **known sample file** inside a job-owned temporary directory:

```sh
#!/bin/sh
set -eu
umask 077

lab=$(mktemp -d "${TMPDIR:-/tmp}/capability.XXXXXXXX") || exit 1
sample=$lab/sample

cleanup() {
    rc=$?
    trap - 0

    if [ -f "$sample" ]; then
        rm -f "$sample" || :
    fi

    rmdir "$lab" 2>/dev/null || :
    exit "$rc"
}

trap 'cleanup' 0

printf 'abc' > "$sample"

gnu_out=$(stat -c %s "$sample" 2>/dev/null) || gnu_out=
bsd_out=$(stat -f %z "$sample" 2>/dev/null) || bsd_out=

if [ "$gnu_out" = 3 ]; then
    printf 'GNU-style size format verified\n'
elif [ "$bsd_out" = 3 ]; then
    printf 'BSD-style size format verified\n'
else
    printf 'No size adapter matched the fixture\n' >&2
    exit 2
fi
```

### Lab boundaries

- This script **creates and cleans up a temporary file**; run only where `mktemp` is permitted.
- Never run `stat` probes on production files.
- `rm -f`/`rmdir` target strictly lab-created paths; no recursive deletion.
- `mktemp -d template`, `stat` flags, and `rm -f` are lab dependencies; if missing, the lab fails cleanly.
- `stat` output is verified against a **known expected value**, not just exit status.
- Empty `gnu_out`/`bsd_out` could stem from tool errors, so production code should log error categories rather than treating every failure as unsupported.
- `trap` does not run on `SIGKILL` or power loss; leaked temp dirs still need a recovery policy.
- `set -e` has control-flow exceptions and does not replace explicit error handling.
- On real changing files, point-in-time size is not a transactional snapshot.

## 50. Capability probes should enforce timeouts

Not every observation command finishes promptly. Utilities can:

- Hang on network filesystems.
- Block reading stdin if the caller omitted EOF.
- Hit deadlocks or non-exiting subprocesses.
- Stall on pathological regexes.
- Wait on wrapper prompts.
- Block on locks held by other jobs.

### Design

- Use tiny input fixtures with explicit EOF.
- Do not allocate a PTY unless required by protocol.
- Enforce timeouts in the **process launcher** when supported by the runtime.
- If using external `timeout`, verify the utility exists with compatible semantics.
- Never retry infinitely on probe timeouts.
- Never kill processes by generic name (e.g., all `grep` processes).
- Distinguish timeouts from unsupported features.

**Probes exist to reduce risk, not to hang jobs.**

## 51. Caching capabilities: performance and invalidation

A workflow may invoke the same capability thousands of times. Re-probing `sort -V` 10,000 times is wasteful.

### When caching makes sense

- Executable path and version are pinned.
- PATH/env stay fixed during the job lifecycle.
- Commands run in the same runtime/namespace.
- Feature behavior doesn't depend on short-lived inputs.
- Probe results carry explicit scope metadata.

### When to invalidate

- Toolchain was installed or upgraded.
- PATH or symlink targets changed.
- New container/process with a different image.
- Different remote server.
- Locale/config changes altering semantics.
- Different build flags or runtime environments.

**Never cache "Linux supports option X."** Cache "adapter for specific executable/version/context passed fixture Y."

## 52. Build-time tests and runtime tests complement each other

| Timing | Value | Limitation |
| --- | --- | --- |
| **Build/CI** | Broad matrix, catches incompatibilities early. | Runners cannot match every production environment. |
| **Package/install** | Verifies dependencies/capabilities pre-rollout. | Runtime permissions/volumes may differ. |
| **Startup** | Fails fast when minimum capabilities are absent. | State can change after startup. |
| **Just before operation** | Reflects current inputs/permissions. | Subject to TOCTOU and overhead. |
| **After operation** | Verifies postconditions and real state. | Cannot always roll back side effects. |

Strong systems combine **early tests, clear contracts, and runtime error handling**. Never pick one stage and dismiss the rest.

## 53. CI matrices should mirror userlands and shells, not just OSes

Example matrix:

| Runner | Interpreter | Utilities | Focus |
| --- | --- | --- | --- |
| Ubuntu container | dash | GNU coreutils/grep | POSIX syntax; GNU option behavior. |
| Alpine container | BusyBox ash | BusyBox applets | Missing flags and differing statuses. |
| macOS runner | Verified sh/Bash | BSD tools + optional GNU | `sed`, `date`, `stat`, PATH. |
| Windows runner | PowerShell 7 | Native Windows + modules | Cmdlet parameters, .NET runtime. |
| Windows runner | Windows PowerShell 5.1 | .NET Framework | Legacy APIs/native arguments. |
| Windows Git Bash/WSL | Bash/Unix-like tools | MSYS2 or Linux userland | Path conversion, executable lookup. |

**Never label something "Linux tested" after testing only Ubuntu with GNU tools.** The matrix must cover every environment officially supported. Mark untested targets clearly as unverified.

## 54. Pin container images used for testing

A test referencing:

```text
alpine:latest
```

shifts whenever base images or BusyBox versions update. For reproducible capability evidence:

- Pin image digests/versions per policy.
- Record interpreter and utility versions.
- Test using the job's real entrypoint/env/cwd.
- Run under representative user/permissions.
- Never equate host kernel with container image.
- Test read-only mounts and temp writes properly.
- Never run destructive probes against production volumes.
- Schedule periodic image updates and matrix re-runs.

Image pinning is not total security; it provides **a consistent dependency baseline for verification**.

## 55. Choose explicit "minimum versions" when probing is impractical

Some requirements span complex behavior that cannot be fully probed:

- Runtime-specific JSON parser behavior.
- TLS/certificate negotiation.
- Full Unicode collation.
- Complex regex semantics.
- Filesystem durability/transactions.
- Toolchain compiler flags.

Rather than writing hundreds of incomplete probes, **pin minimum supported versions/API contracts** and test key behaviors.

### Decision rules

- Small, observable, side-effect-free feature → probe directly.
- Broad, documented API version feature → pin dependency + tests.
- Security-critical feature → use platform-supported security APIs, never homegrown probes.
- Requires destructive verification → test in staging or fail clearly, never on live data.

## 56. Feature flags do not replace capability tests

A config might state:

```text
USE_GNU_SED=true
```

Yet a flag only expresses **intent** or selects an adapter. It does not prove GNU sed exists on PATH.

### Required checks

1. Did the flag come from a trusted configuration?
2. What executable actually resolves?
3. Do version and features meet the contract?
4. Do inputs/outputs honor semantics?
5. On failure, is fallback permitted or must it halt?
6. Was the chosen adapter logged?

Conversely, if policy **forbids** a tool despite presence, a passing capability probe grants no permission to use it.

**Capability, configuration, and authorization are three separate axes.**

## 57. Probes mislead when the shell environment is tampered with

A shell defining aliases/functions matching utility names:

```text
sort
grep
date
stat
```

can divert `command -v` and test invocations to unexpected implementations.

### Mitigations

- Invoke explicit executables from trusted toolchains where required.
- Avoid `eval` or dynamic shell command strings.
- Never accept PATH from untrusted input.
- In apps, use direct process APIs with separated argv.
- Re-check executable lookup after setup scripts run.
- Inspect symlinks/wrappers/aliases and permissions when verifying binaries.
- Never log full `env` dumps containing secrets.

`type` or `Get-Command -All` aid debugging without proving integrity.

## 58. Never turn untrusted input into probe commands

Avoid:

```text
request["flag"] -> "tool " + flag + " --help"
```

fed into `sh -c`, `cmd /c`, or PowerShell `Invoke-Expression`.

If users may select an action:

```text
validate
preview
export
```

map an **allowlisted ID** to a fixed executable and fixed args. Pass data strictly through separate argument APIs.

Probes are safe only over **fixed code/fixtures**; interpolating external input creates command injection even if the original intent was "checking capabilities."

## 59. Never log secrets while probing

Diagnostic commands like:

```sh
env
set
printenv
```

can print tokens, passwords, private configs, and internal layout.

### Alternative

Log strictly relevant metadata:

```text
shell implementation/version
selected adapter
required feature pass/fail
exit status/error category
cwd class (workspace, not full sensitive path)
executable provenance
```

If exact paths/versions are needed for debugging, protect logs per policy and redact sensitive values. Probing `stat -c` never justifies dumping all environment secrets.

## 60. Never make "did it run without crashing?" the sole criterion

For example, `sed` might accept an option while:

- Writing unintended backup files.
- Stripping ACLs/ownership.
- Changing line endings.
- Using a different encoding/locale.
- Following symlinks or altering overwrite policies.
- Exiting 0 while corrupting business data.

### Verify postconditions

On real operations, check:

- Content/schema validity.
- Permissions and ownership.
- File written in the intended location.
- No stray extra files.
- Clear failure/retry state.
- No lost updates under concurrent writers.

**Capability detection and acceptance testing are distinct**, yet must connect in a verified workflow.

## 61. Fail explicitly and cleanly

When a capability **mandatory for correctness or safety** is missing, proper behavior looks like:

```text
Error: version-aware sort unavailable.
Required: supported version-sort adapter or configured library.
Detected: lexical sort only.
No data modified.
```

Instead of:

```text
sort -V failed -> run sort -> print SUCCESS
```

### Traits of clear failure

- Exits nonzero per contract.
- Leaves production data untouched.
- States the missing capability, not just the OS name.
- Guides dependency/adapter configuration.
- Never auto-installs packages or escalates privileges.
- Never retries deterministic errors infinitely.
- Enables accurate CI/service alerting.

A trustworthy portable script **knows how to reject an unqualified environment**.

## 62. Pre-deployment review workflow

1. **Define the task:** size in bytes, version sort, safe temp directory, PCRE support, or another API.
2. **Pick the layer:** shell grammar, builtin, external utility, runtime, filesystem, service.
3. **Define the data contract:** fixture input, encoding, expected stdout/stderr/status.
4. **Pick the minimal probe:** skip network, admin, or deletion if simpler checks work.
5. **Bound the scope:** subshell, child env/cwd, or isolated temp workspace.
6. **Verify fallbacks:** confirm identical semantics, not just exit code 0.
7. **Control executables:** PATH, trust, wrappers, versions/builds.
8. **Run the target matrix:** shells, userlands, OSes, images, identities.
9. **Log adapter/conditions:** support debugging and reproducibility.
10. **Handle runtime errors:** passing probes never eliminate permissions/TOCTOU checks.
11. **Check postconditions:** verify real business state.
12. **Fail clearly as unsupported** when mandatory capabilities are absent.

Operationally, good feature detection is a **scoped, purposeful check**, not dozens of OS-guessing branches.

## 63. Practical scenarios: picking adapters by behavior

| Problem | Common wrong guess | Capability to verify | Safe decision |
| --- | --- | --- | --- |
| Version sort | "Linux -> `sort -V`." | Fixture sorted accurately by version. | Use tested adapter or fail. |
| File size | "Darwin -> BSD stat." | Exact byte count on sample file. | Filesystem API or tested adapter. |
| Date parsing | "BSD lacks `-d`." | Parser handles the exact input format. | Pin runtime/date library if complex. |
| Regex | "GNU grep has PCRE." | Specific pattern passes sample fixture. | `grep -E`/library if contract fits. |
| Edit config | "`sed -i` works so it's safe." | Content and mode/ACLs after update. | Temp + validate + publish. |
| Traverse files | "All Linux has `find -printf`." | Producer/consumer match record framing. | `-exec` or filesystem API. |
| Parallel jobs | "Bash always has `wait -n`." | Real interpreter/version/options. | Runtime process API or pinned Bash version. |
| Read NUL lines | "`read -d` in sh suffices." | Real shell builtin and data protocol. | NUL-safe toolchain or runtime API. |
| Spawn programs | "Windows always uses CMD." | Job's actual shell/launcher. | Direct process API with argv. |
| Edit PATH | "Need admin on Windows." | Process env + policy needs. | Per-child env, avoid persistent PATH. |
| Transfer files | "SSH to Linux uses legacy scp." | Version/protocol/remote capabilities. | SFTP/API on verified host. |
| Write output | "`test -w` passed so write works." | Real create/write and postconditions. | Error handling + locks/transactions. |

Method: **phrase questions as "can it perform X returning Y?"**, then pick tests and fallbacks. Keep OS names out of decision trees unless requirements truly depend on OS internals.

## 64. Lab 1 — Observe platform and command resolution

This lab is **read-only**, for POSIX-like shells:

```sh
printf 'Current shell variable SHELL=<%s>\n' "${SHELL-}"
printf 'Current PATH=<%s>\n' "${PATH-}"

if command -v uname >/dev/null 2>&1; then
    uname -s
fi

for tool in sh bash sort grep sed stat; do
    if command -v "$tool" >/dev/null 2>&1; then
        printf '%s: resolvable\n' "$tool"
    else
        printf '%s: not resolved\n' "$tool"
    fi
done
```

### Questions

1. Does `uname -s` prove `sort -V` works?
2. Does `$SHELL` guarantee the current shell interpreter?
3. Does "resolvable" prove the executable is trusted?

**Answer:** No to all three. You need behavioral tests, invocation context, and executable provenance/permissions.

**Note:** PATH may reveal internal directory paths; in CI, avoid exposing full outputs in public logs if policy restricts them.

## 65. Lab 2 — Probe `sort` behavior without modifying files

In a POSIX-like shell with `sort`:

```sh
expected=$(printf '2\n10')

if actual=$(printf '10\n2\n' | LC_ALL=C sort -V 2>/dev/null); then
    if [ "$actual" = "$expected" ]; then
        printf 'PASS: version-like ordering\n'
    else
        printf 'FAIL: output does not meet contract\n'
    fi
else
    printf 'FAIL: sort invocation did not succeed\n'
fi
```

### Results

- If the feature works on the fixture, prints `PASS`.
- If `-V` is unsupported or `sort` errors, prints `FAIL`.
- If `-V` is accepted yet produces the wrong order, also prints `FAIL`.

### Limitations

- In `printf | sort`, default pipeline status reflects the **last stage**, not always catching producer errors; here the producer is tiny static `printf`.
- Does not verify every semver edge case.
- Falling back to plain lexical `sort` produces **different ordering**; never treat it as a fallback when version ordering is required.

## 66. Lab 3 — Regex extensions and no-match status

Using POSIX-style ERE:

```sh
if printf 'ab\n' | grep -Eq '^a[b]$'; then
    printf 'ERE fixture matches\n'
else
    printf 'ERE fixture failed or cannot be matched\n'
fi
```

A PCRE lookahead probe (only when target `grep` supports `-P`):

```sh
if printf 'ab\n' | grep -Pq 'a(?=b)' 2>/dev/null; then
    printf 'PCRE fixture matches\n'
else
    printf 'PCRE fixture did not succeed\n'
fi
```

### Question

If you run:

```sh
printf 'cd\n' | grep -Eq '^ab$'
```

and get status `1`, can you conclude `grep -E` is unsupported?

**Answer:** No. The pattern simply **did not match** the input. Design fixtures guaranteed to match when the feature works, and inspect error codes/diagnostics if needed.

## 67. Lab 4 — Probe `pipefail` without mutating the parent shell

In a POSIX-like shell:

```sh
printf 'Probe starts\n'

if ( set -o pipefail ) >/dev/null 2>&1; then
    printf 'Option accepted by this shell\n'
else
    printf 'Option unavailable in this shell\n'
fi

printf 'Probe ends\n'
```

### Why use a subshell?

`set -o pipefail` executes inside `( ... )`; even if supported, it does not enable the option in the **parent shell**.

### Question

If the option is accepted, does that prove your job handles all pipeline statuses properly?

**Answer:** No. You must still verify behavior and status collection on real pipelines. Some workflows should split stages or collect individual process exit codes.

## 68. Lab 5 — Inspecting features and policies in PowerShell

File-free lab:

```powershell
$cmd = Get-Command Start-Process -ErrorAction Stop

[pscustomobject]@{
    PSVersion            = $PSVersionTable.PSVersion.ToString()
    PSedition            = $PSVersionTable.PSEdition
    StartProcessFound    = ($null -ne $cmd)
    HasEnvironmentParam = $cmd.Parameters.ContainsKey('Environment')
}
```

### Observations

- Inspects the **running PowerShell process**.
- Parameter presence reflects command resolution and active session.
- Leaves User/Machine environments untouched.
- If shadowed by a function or restricted session, inspect source and policy.
- Never spawn children with real secrets just to probe parameters.

**Exercise:** why isn't checking the Windows build number enough? Because the same Windows host can run different PowerShell/.NET versions or restricted sessions.

## 69. Lab 6 — Python API instead of OS-branched `stat`

Python script operating solely inside a runtime-created temp directory:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="capability-") as tmp:
    sample = Path(tmp) / "sample.bin"
    sample.write_bytes(b"abc")

    actual_size = sample.stat().st_size

    print("expected bytes:", 3)
    print("observed bytes:", actual_size)
    print("contract met:", actual_size == 3)
```

### Why is this a strong example?

- Eliminates guessing GNU vs. BSD `stat` syntax.
- Python's filesystem API returns byte size per runtime contract.
- Operates strictly on the invocation-created lab file.
- `TemporaryDirectory` cleans up normally; cleanup can still fail on permissions or open file handles.
- Does not turn a lab-file pass into a guarantee across all network filesystems.
- On real files, still handle `OSError`, permissions, symlinks, and concurrency.

## 70. Lab 7 — Designing a probe for a possibly absent utility

Requirement: "The script needs `jq` to parse JSON."

### Thought process

1. `command -v jq` checks **name resolution**.
2. Check version/build if mandated by the team.
3. Send a **static JSON fixture** to `jq` via stdin.
4. Compare output and exit status against expectations.
5. Never turn user-supplied JSON into arbitrary filter expressions.
6. If `jq` is absent, use a **managed** JSON parser in Python/Node if the target contract permits.
7. If no compliant parser exists, fail clearly.

Example `jq` probe **only when the command is trusted**:

```sh
if command -v jq >/dev/null 2>&1 &&
   [ "$(printf '{"a":1}\n' | jq -r '.a' 2>/dev/null)" = 1 ]; then
    printf 'Required JSON parse fixture works\n'
else
    printf 'JSON parser capability unavailable\n'
fi
```

### Limitations

A tiny JSON fixture does not validate schema rules, Unicode, or arbitrary numeric precision. In production, check `jq`'s **exit status** separately from stdout; the probe above is condensed for illustration.

## 71. Lab 8 — Analyzing weak OS branching logic

Pseudo-code:

```text
if osName == "Linux":
    use "sed -i"
else:
    use "sed -i ''"
```

### Questions

- What if a Linux container uses BusyBox sed?
- What if macOS has GNU sed ahead of BSD sed on PATH?
- What if the file is a symlink or must preserve owner/mode?
- What if the process lacks write permission?

### Answer

OS name alone guarantees nothing. For simple transforms, use a parser or output-to-temp in a trusted workspace, check contents/mode, and publish per policy. When `-i` is truly needed, test the adapter **on lab files** and pin the utility implementation rather than probing real configs.

## 72. Lab 9 — Choosing failure vs. fallback

A tool must pick the **latest semantic version** from:

```text
1.9.0
1.10.0
1.10.0-rc.1
```

It detects `sort -V` is unavailable.

### Options

A. Use lexical `sort` and assume the result is fine.

B. Use an approved semver parser handling prereleases per contract.

C. If no compliant parser exists, return `unsupported capability` before modifying output.

**Answer:** B or C, depending on managed dependencies. A is unacceptable when semver ordering is a business requirement. Even `sort -V` does not automatically follow every detail of the Semantic Versioning specification; test or pick a true semver parser.

## 73. Quick diagnostic table

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| `sort -V` fails on Alpine. | Utility lacks GNU flag. | Probe behavior in image; adapter/library. |
| `stat -f` runs yet gives wrong output. | GNU/BSD flag collision. | Verify output against known-size fixture. |
| `grep -P` errors. | No PCRE or differing build/locale. | Use `grep -E` if enough or regex library. |
| `grep` returns `1` yet treated as unsupported. | Pattern didn't match. | Use matching fixture and classify statuses. |
| `date -d` fails only on macOS runner. | BSD/GNU date semantics differ. | Feature probe or date API. |
| `sh script.sh` fails on Bash syntax. | Caller overrode shebang. | Invoke right interpreter / write POSIX sh. |
| `pipefail` test alters script behavior. | Probe mutated parent shell option. | Run inside a subshell. |
| `dash -n` passes yet script fails. | Runtime utility/builtin behavior. | Test execution, output, and status. |
| `which git` finds an odd binary. | PATH/shim/alias/wrapper. | Verify command provenance. |
| `--help` lists flag yet output is wrong. | Differing semantics or build option. | Specific behavioral probe. |
| Probe passes pre-setup, fails post-setup. | PATH/env/toolchain changed. | Probe exact process at right time. |
| Passes on host, fails in container. | Differing userland/permissions. | Test inside real image/runtime. |
| `$SHELL` is Bash yet arrays fail. | Script runs under `/bin/sh`. | Inspect launcher and shebang. |
| PowerShell parameter missing. | Differing edition/version/module. | Check `Get-Command ... Parameters` in session. |
| `Test-Path` passes, write fails. | ACL/quota/read-only mount/TOCTOU. | Handle errors on the real write. |
| Temp probe leaks files. | Cleanup/trap skipped or failed. | Isolated workspace and recovery policy. |
| Probe hangs. | Waiting on stdin/network/lock/regex. | Small fixture, timeout, no-PTY, explicit EOF. |
| CI reports success yet output is wrong. | Checked only exit status. | Assert outputs and postconditions. |
| Fallback runs yet picks wrong version. | Changed business semantics. | Equivalent parser or explicit fail. |
| Probe leaks tokens. | `env` dump / verbose logs. | Log redacted metadata only. |
| Binary passes fixture yet isn't trustworthy. | Executable hijacking. | Pin source, directory perms, and policy. |
| Write-check probe passed yet production fails. | State changed after check. | Perform real op with error handling. |

## 74. Self-check exercises with answers

### Exercise 1 — OS name

**Question:** Two hosts both report `Linux`; are both guaranteed to have `sort -V`?

**Answer:** No. Userland, implementations, and PATH can differ; probe the specific capability.

### Exercise 2 — Verification level

**Question:** Is `command -v stat` a presence check or a behavioral test?

**Answer:** Presence/command-resolution check; it does not prove output or semantics.

### Exercise 3 — Checking output

**Question:** Why doesn't `stat -f` returning status 0 prove BSD-style size formatting?

**Answer:** GNU `stat -f` means something else; compare output against a known-size sample file.

### Exercise 4 — Kernel vs. container

**Question:** Why can a container on the same Linux kernel lack `date -d`?

**Answer:** Containers have independent userlands, packages, and PATHs from the host.

### Exercise 5 — PATH

**Question:** Does probing `grep` before modifying PATH verify the `grep` used afterward?

**Answer:** No. A different executable may resolve afterward.

### Exercise 6 — `$SHELL`

**Question:** Does `$SHELL=/bin/bash` prove `sh script.sh` runs under Bash?

**Answer:** No. `sh` invoked by the caller chooses the parser.

### Exercise 7 — Syntax

**Question:** Can you put a Bash array inside an `if` branch of a POSIX sh script and only enter it when Bash exists?

**Answer:** Unsafe at parse time; the shell can reject syntax before running the condition. Separate the Bash script or launcher.

### Exercise 8 — `pipefail`

**Question:** Why wrap `set -o pipefail` in a subshell when probing?

**Answer:** To avoid mutating option state in the parent shell.

### Exercise 9 — No-match vs. error

**Question:** Does `grep` returning `1` mean PCRE is unsupported?

**Answer:** No. `1` usually means no match; probe with a guaranteed-matching fixture and inspect error codes.

### Exercise 10 — Help

**Question:** Does `--help` listing an option prove its behavior matches expectations?

**Answer:** No; build flags, semantics, or wrappers can differ.

### Exercise 11 — Versions

**Question:** Should you eliminate all version checks and use probes exclusively?

**Answer:** No. Version/API constraints matter for bug fixes, security, and broad behaviors; combine both where sensible.

### Exercise 12 — Sorting

**Question:** When `sort -V` is absent, does default `sort` accurately pick the latest semver?

**Answer:** No. It can misorder versions; use a semver parser or fail.

### Exercise 13 — `sed -i`

**Question:** Should you run `sed -i` on a production config to "test the option"?

**Answer:** No. Use lab files or verified API/temp+publish patterns.

### Exercise 14 — Date

**Question:** Does `date -u -d '@0'` succeeding prove every GNU date parsing expression works?

**Answer:** No. It verifies only that specific interface/fixture.

### Exercise 15 — Filesystems

**Question:** Does `[ -w "$dir" ]` passing guarantee subsequent file creation succeeds?

**Answer:** No. Quotas, ACLs, mounts, races, or permissions can intervene.

### Exercise 16 — Temporary files

**Question:** Why use an isolated temp directory for write/rename probes?

**Answer:** To bound side effects, avoid real data, control ownership, and simplify cleanup.

### Exercise 17 — Readlink

**Question:** Does `command -v readlink` prove `readlink -f` is supported?

**Answer:** No. Check the option/behavior or use a path API.

### Exercise 18 — `xargs -r`

**Question:** Is the real capability to test the option name or that the target command does not run on empty input?

**Answer:** The behavior of skipping execution on empty input, if that is the business contract.

### Exercise 19 — Locale

**Question:** Does an ASCII regex probe under `LC_ALL=C` verify Unicode matching under production locales?

**Answer:** No. It only tests that fixture in the `C` locale.

### Exercise 20 — PowerShell

**Question:** Should you check `Start-Process -Environment` by OS name or cmdlet parameters?

**Answer:** Check the command's parameters in the running PowerShell session, and test the real operation when used.

### Exercise 21 — Node

**Question:** Does `process.platform === "linux"` guarantee `sed` exists?

**Answer:** No. Node's platform string says nothing about installed packages or PATH.

### Exercise 22 — Python

**Question:** Why can Python `Path.stat().st_size` be better than GNU/BSD `stat` branching?

**Answer:** It uses the runtime's filesystem API rather than parsing differing CLI flags and outputs.

### Exercise 23 — Security

**Question:** Does an executable returning the expected probe output prove it is trustworthy?

**Answer:** No. Provenance, permissions, path safety, and authorization must be verified separately.

### Exercise 24 — Probe timeout

**Question:** Does a probe timing out prove the feature does not exist?

**Answer:** No. The command may have hung due to environment/network issues; classify separately.

### Exercise 25 — CI matrix

**Question:** Does passing on an Ubuntu runner prove support across all Linux distributions?

**Answer:** No. Test a representative matrix covering BusyBox/GNU, shells, permissions, and real images.

### Exercise 26 — Fallbacks

**Question:** When no **equivalent** fallback exists, should you run one producing roughly similar output and exit 0?

**Answer:** Not if it violates business semantics; failing clearly is safer.

### Exercise 27 — Time-sensitivity

**Question:** Does a probe passing yesterday guarantee today's new container process passes?

**Answer:** No, if images, PATH, tools, permissions, or configs changed.

### Exercise 28 — Postconditions

**Question:** Why still verify outputs/statuses of the real operation after a probe passes?

**Answer:** Probes test one small fixture at one instant; real inputs, quotas, races, and permissions can differ.

### Exercise 29 — Command injection

**Question:** Should you construct a probe via `sh -c ("tool " + userOption)`?

**Answer:** No. Keep command/args structured statically and validate inputs per contract.

### Exercise 30 — General rule

**Question:** Which question is better: "Is this macOS?" or "Is there a safe interface returning file size in exact bytes?"

**Answer:** The second, when the real need is file byte size; OS metadata is only for justified OS-specific branches.

## 75. Capability-based portability checklist

- [ ] Identified the exact **operation/capability** needed?
- [ ] Documented the input/output/status contract before probing?
- [ ] Separated shell, utility, runtime, filesystem, and service layers?
- [ ] Tested inside the real target process/container/runner?
- [ ] Avoided using `uname` as proof of GNU/BSD options?
- [ ] Avoided using `$SHELL` as proof of the current interpreter?
- [ ] Verified resolved executables after PATH/toolchain setup?
- [ ] Checked provenance, symlinks/wrappers, and directory permissions?
- [ ] Avoided treating `command -v`/`which` as behavioral tests?
- [ ] Avoided treating `--help`/`--version` as sole proof?
- [ ] Built probes with small, fixed, harmless inputs and expected outputs?
- [ ] Checked both exit code **and** output data?
- [ ] Distinguished "no match" from syntax/IO/permission errors?
- [ ] Restricted read probes to authorized paths?
- [ ] Isolated write probes inside dedicated temp workspaces?
- [ ] Avoided testing `sed -i`, `rm`, deploy, or ACL changes on real data?
- [ ] Avoided recursive deletion when cleaning up lab fixtures?
- [ ] Planned cleanup/failure recovery even if traps don't run?
- [ ] Enforced probe timeouts and disabled interactive prompts?
- [ ] Kept secrets out of command arguments, env dumps, and logs?
- [ ] Used subshells for temporary shell options/cwd/env?
- [ ] Guaranteed Bash is actually the parser for Bash-only syntax?
- [ ] Never placed unsupported grammar inside POSIX sh `if` branches?
- [ ] Tested `pipefail` behavior rather than just option acceptance?
- [ ] Compared GNU/BSD `stat` outputs on known-size sample files?
- [ ] Used fixtures separating lexical vs. version sorting for `sort -V`?
- [ ] Used guaranteed-matching fixtures and handled status `1`/`2` for `grep`?
- [ ] Specified timezone/locale explicitly for `date` probes?
- [ ] Checked record framing and empty-input behavior for `find`/`xargs`?
- [ ] Avoided line-by-line filename parsing for arbitrary filenames?
- [ ] Checked PowerShell cmdlets/parameters inside the live session?
- [ ] Distinguished Windows PowerShell 5.1 from PowerShell 7+ where needed?
- [ ] Preferred runtime filesystem APIs in Python/Node/.NET?
- [ ] Handled exceptions on spawn failures and nonzero exits?
- [ ] Distinguished network/auth failures from unsupported features?
- [ ] Verified fallbacks preserve **identical semantics**?
- [ ] Failed explicitly without mutating data when no fallback exists?
- [ ] Tested across GNU, BSD, BusyBox, and target matrix shells?
- [ ] Pinned container images/toolchains when reproducibility matters?
- [ ] Defined cache invalidation policies when PATH/version/config change?
- [ ] Verified errors/postconditions of **real operations** after probing?
- [ ] Logged chosen adapter and rationale rather than just OS labels?
- [ ] Reviewed untrusted inputs, permissions, and TOCTOU?
- [ ] Documented manual recovery steps when state is uncertain?

## 76. References

Consult documentation for the **exact interpreter, utility, and runtime versions** before deploying:

1. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): shell syntax, exit status, expansions, and redirections.
2. [POSIX `command`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/command.html): `command -v` and command resolution.
3. [POSIX `test`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/test.html): file tests and conditional limits.
4. [GNU Bash Manual](https://www.gnu.org/software/bash/manual/): shell options like `pipefail`, command invocation, and POSIX mode.
5. [GNU Coreutils Manual](https://www.gnu.org/software/coreutils/manual/): `sort`, `date`, `stat`, `mktemp`, and options.
6. [GNU grep Manual](https://www.gnu.org/software/grep/manual/): POSIX vs. PCRE regexes and exit statuses.
7. [GNU sed Manual](https://www.gnu.org/software/sed/manual/): in-place options and sed semantics.
8. [BusyBox documentation](https://busybox.net/downloads/BusyBox.html): applets, build-dependent features, and command implementations.
9. [Open Group Base Specifications](https://pubs.opengroup.org/onlinepubs/9799919799/): standard-edition shell/utility contracts.
10. [Microsoft Learn — `Get-Command`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-command): command resolution and parameter metadata.
11. [Microsoft Learn — `Start-Process`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): startup parameters and version-dependent behavior.
12. [Microsoft Learn — `about_Environment_Variables`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): environment scopes.
13. [Python documentation — `shutil.which`](https://docs.python.org/3/library/shutil.html#shutil.which): executable lookup.
14. [Python documentation — `subprocess`](https://docs.python.org/3/library/subprocess.html): argv, env, cwd, timeout, and status.
15. [Python documentation — `pathlib`](https://docs.python.org/3/library/pathlib.html): filesystem path APIs.
16. [Node.js documentation — `child_process`](https://nodejs.org/api/child_process.html): spawn, process errors, and streams.
17. [Node.js documentation — `fs`](https://nodejs.org/api/fs.html): filesystem operations and error handling.
18. [.NET — `ProcessStartInfo`](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo): process startup API.
19. [ShellCheck](https://www.shellcheck.net/): static analysis for shell dialects, quoting, and portability.

**Limitation:** Features vary with utility build flags, shell version, OS, locale, filesystem, and policy. A small-fixture probe cannot prove total correctness, safety, or transactional semantics. Operations unsafe to probe against real resources must be validated in test/staging environments or governed by team-managed dependency contracts.

## 77. Summary

**Capability testing designs portability around observed behavior rather than machine labels.** `uname`, `$OSTYPE`, `sys.platform`, or Windows version are helpful when kernels/APIs genuinely differ. Yet they **do not prove** `sort -V`, `date -d`, `grep -P`, `stat -c`, `sed -i`, `pipefail`, or specific PowerShell parameters exist in the live process. To decide accurately, target the **feature at the right layer**, run harmless probes on known inputs, inspect both exit status and output, and select adapters/fallbacks honoring the same contract.

**Good probes do no harm while checking.** Prefer reading and processing sample data in memory; when files are needed, use an isolated temp workspace with restricted permissions and cleanup. Use subshells or child processes so parent `cwd`, `PATH`, and shell options remain untouched. Never probe destructive operations, never self-elevate, and never turn untrusted data into command strings. A passing probe never eliminates checking permissions, TOCTOU, and outcomes of the real operation.

The desired outcome is not a script stuffed with `if Linux / if Darwin / if Windows` branches, but a workflow with **clear contracts, targeted capability probes, managed dependencies, equivalent fallbacks, and a test matrix representing real environments**. When a mandatory capability is absent and no equivalent alternative exists, **failing explicitly beats silently returning wrong results**. That is the foundation of reliable automation from interactive terminals and CI to containers and cross-platform systems.
