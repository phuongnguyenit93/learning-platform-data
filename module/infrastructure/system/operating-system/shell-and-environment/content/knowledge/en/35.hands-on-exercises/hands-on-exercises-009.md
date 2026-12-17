# Running the Same Task with a Minimal Environment and in CI

> **Chapter:** Hands-On Exercises
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing scripting, process control, `PATH` configuration, and distinguishing Bash from PowerShell for safe, verifiable automation.

A script that passes on a developer's machine yet fails in CI does not automatically mean CI is broken. In a terminal, a script might accidentally rely on a `PATH` added by `.bashrc`, CWD sitting at the project root, an activated venv, a familiar locale, config files already inside `HOME`, exported tokens, or implicitly installed utilities. A CI runner starts from a different process tree where those assumptions fail. Conversely, CI might PASS while a clean machine fails because the CI image already pre-installed undeclared dependencies.

The goal of this hands-on exercise is to **run the exact same task, with the same input and output contract, in two contexts**: (1) locally with an intentionally constrained environment, and (2) in CI with an explicitly declared toolchain. We will neither copy a laptop's entire environment into CI, dump secrets into logs, nor force every OS to execute the same command syntax. Instead, we design a narrow interface, control process launch, stdin/stdout/stderr, CWD, code, and exit status. When cross-platform coverage is needed, use appropriate POSIX `sh`, Bash, PowerShell, or runtime-API adapters while preserving **identical acceptance criteria**.

All examples use dummy data, operating on strings or temporary files created by the lab itself. **No `sudo`, no persistent `PATH` edits, no service restarts, and no deletion of project data are needed.** Workflow YAML samples are reference templates to understand CI structure; cross-check runner/action versions and organizational policies before real adoption.

## 1. Learning objectives

After this lesson, learners can:

1. Write a **task contract** specifying inputs, outputs, exit codes, and side effects.
2. Identify which environment entries are genuinely required versus accidentally present.
3. Distinguish the parent shell environment from the child process environment.
4. Use `env -i` carefully to construct a constrained environment on supporting POSIX-like systems.
5. Distinguish a **minimal environment** from an **empty environment** and from a security sandbox.
6. Pin the executable/interpreter without relying on interactive shells.
7. Use a restricted `PATH` and verify actual command lookup.
8. Avoid relying on `HOME`, `PWD`, `USER`, `SHELL`, or `TMPDIR` unless covered by contract.
9. Control `LC_ALL`, encoding, and timezone when outputs depend on them.
10. Design inputs via stdin, arguments, or fixture files as appropriate.
11. Write a POSIX `sh` script without accidentally depending on Bash features.
12. Preserve boundaries of arguments and payloads containing spaces/backslashes.
13. Verify results via both output **and** exit status.
14. Prevent `tee`, pipelines, or wrappers from masking errors.
15. Re-run the exact same tests under a declaratively configured CI runner.
16. Distinguish runner image, `run` shell, toolchain, and container.
17. Design tests independent of network access, private data, or personal accounts.
18. Pin tool versions and document sources of variance.
19. Design tests covering success, empty input, and failure injection.
20. Use Python `subprocess.run(env=..., cwd=...)` to construct child contexts cross-platform.
21. Explain why PowerShell/Windows should not blindly copy `env -i` syntax.
22. Avoid passing host/CI secrets to child processes that do not need them.
23. Distinguish reproducibility from security hardening and isolation.
24. Build a local/CI matrix with equivalent acceptance criteria across adapters.
25. Classify failures by missing environment, shell, filesystem, dependency, or logic.
26. Log concise diagnostics without dumping the full environment.
27. Use a checklist to standardize automation exercises inside projects.
28. Know when testing requires containers or real service identities rather than local runs alone.

## 2. What does “the same task” mean?

A solid test does not require local and CI to share the same hostname, username, absolute path, or PID. It requires **business-significant properties** to match.

Suppose the application is a record counter. It reads text from stdin, skips blank lines, counts non-blank lines, and prints one summary line:

```text
Input:
alpha
beta

gamma

Expected output:
records=3
```

“The same task” means given equivalent input:

- Same line-counting rule.
- Same output format.
- Same failure definitions.
- No file writes or network calls when unneeded.
- Results independent of checkout path.
- Same script revision under test.
- No accidental reads from the runner user's home config.

**We compare measurable behavior, without forcing two environments to have identical variables across the board.**

## 3. Contract of the running problem

| Field | Contract |
| --- | --- |
| Task name | `count-records` |
| Interpreter | POSIX-compatible `sh` |
| Input | stdin, one record per line; blank lines skipped |
| Success output | stdout exact `records=N` followed by newline |
| Success stderr | Empty for standard fixtures |
| Success exit | `0` |
| Side effects | No file create/delete, no network calls |
| Data | Sample text; no secrets |
| CWD | Must not affect result |
| Required env vars | No business env vars required |
| External tools | No extra CLI tools beyond the interpreter needed for processing |
| Locale | Fixed locale in tests when stability requires |
| Boundary conditions | Record count must fit target shell integer limits |

The lesson defines **blank line** strictly as zero characters before newline. Lines containing spaces/tabs are **not** blank—an explicit contract decision. If business rules want whitespace-only lines skipped, change the logic and add tests.

## 4. Sample project layout

Hypothetical layout only, not a requirement to create extra files beyond your assigned work:

```text
sample-project/
├── scripts/
│   └── count-records.sh
├── tests/
│   └── count-records-tests.sh
└── .github/
    └── workflows/
        └── verify.yml
```

`count-records.sh` is the main source; `count-records-tests.sh` is an illustrative test runner; `verify.yml` illustrates CI integration. Snippets provide reference code learners can assemble inside a safe workspace **they control**.

Never confuse **source file location** with **runtime working directory**. CI checkout might sit at `/home/runner/...`, a container at `/workspace`, Windows at `D:\...`; a stdin/stdout interface does not care about absolute checkout paths.

## 5. Local and CI flow diagram

```mermaid
flowchart TD
    A["count-records contract\ninput/output/status"] --> B["Fixed text fixture"]
    B --> C["Local launcher\nconstrained env"]
    B --> D["CI launcher\ndeclared env"]
    C --> E["Same POSIX sh parser\ncount-records.sh"]
    D --> E
    E --> F["stdout, stderr,\nexit status"]
    F --> G{"Matches expected output\nand code 0?"}
    G -->|No| H["Report failure\nand redacted context"]
    G -->|Yes| I["PASS: contract satisfied\nin tested context"]
```

In practice, the two launchers run **two separate executions**, never sharing a process. The diagram highlights that both must execute *the same source revision and input contract* before comparing results.

## 6. Minimal environment is a deliberate design

A minimal environment is not necessarily an environment with **zero variables**. It is the smallest set sufficient for the task and OS/runtime.

Example:

```text
PATH=/usr/bin:/bin
LC_ALL=C
HOME=/tmp/an-isolated-lab-home
```

This can fit a POSIX-like shell exercise, though it is not universal. Windows may require `SystemRoot`, `WINDIR`, and other process/loader variables; macOS, containers, and shells resolve executables differently. An app needing certificate stores or timezones will have a different minimal set.

### Rules

- Start from **requirements**, never copy every variable off a laptop.
- Supply values explicitly whenever they affect behavior.
- Never hardcode production home/root paths.
- Never strip system variables required by the target OS merely to launch.
- Minimize **privileges and secrets** independently of env-key count.
- Test empirically to verify whether a variable is truly required.

## 7. Process inheritance: what local runs often mask

An interactive shell typically executed startup files:

```text
Terminal launcher
    └── Interactive Bash: PATH expanded by profile
          └── ./scripts/count-records.sh
```

CI may look like:

```text
CI runner
    └── noninteractive shell: PATH provided by image/runner
          └── /bin/sh scripts/count-records.sh
```

The task should specify its interpreter explicitly to avoid depending on the parent's interactive shell. A variable `export`ed in Terminal A can never retroactively update a CI service, IDE, or running process.

**Measure the environment inside the real child**, rather than concluding from a passing interactive terminal.

## 8. Writing complete POSIX `sh` source

Contents of `scripts/count-records.sh`:

```sh
#!/bin/sh
# Count non-empty text records from standard input.
# Output: records=N, followed by one newline.
# No external commands, file writes or network I/O.

set -eu

count=0

while IFS= read -r line || [ -n "$line" ]; do
    if [ -n "$line" ]; then
        count=$((count + 1))
    fi
done

printf 'records=%s\n' "$count"
```

### Why does this design fit the objective?

- `#!/bin/sh`: states the interpreter contract.
- `set -eu`: catches some errors/unset variables, without replacing explicit error handling.
- `IFS= read -r`: preserves spaces and backslashes in line data.
- `|| [ -n "$line" ]`: handles a final record **lacking a trailing newline**.
- Avoids piping into `while`, preventing subshell scoping from losing `count` in some shells.
- `count=$((count + 1))`: POSIX `sh` arithmetic expansion.
- `printf` is typically a shell builtin, needing neither `echo -e`, `awk`, `wc`, nor `sed`.
- Independent of relative files, `HOME`, or external tools on `PATH`.
- For small lab inputs, integer overflow/size/resource exhaustion are absent; production still requires input limits.

**Note:** The loop reads stdin, so callers must feed input on invocation; the script reads no files from `HOME`.

## 9. Handling a final record lacking a trailing newline

A fixture:

```text
alpha
beta
```

may be saved without a trailing newline. Writing only:

```sh
while IFS= read -r line; do
    ...
done
```

can skip the last record because `read` sees EOF and returns nonzero even while populating `line` with the remaining text.

Writing:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    ...
done
```

handles that case. Still, input is **line-oriented text**, not arbitrary binary; NUL bytes or malformed encodings sit outside the contract. Binary or arbitrary filenames need another protocol.

## 10. Foundational input test cases

| Input representation | Expected count | Reason |
| --- | ---: | --- |
| `alpha\nbeta\n` | 2 | Two non-empty lines. |
| `alpha\n\nbeta\n` | 2 | Blank line skipped. |
| `alpha\nbeta` | 2 | Captures final record without newline. |
| `\n\n` | 0 | Blank lines only. |
| Completely empty input | 0 | Zero lines. |
| `  \n` | 1 | Spaces do not count as blank. |
| `a\\b\n` | 1 | Backslash kept literally; does not alter count. |
| `x y\n` | 1 | Spaces stay inside one record. |

`\n` in the table denotes newline, `\\` denotes one literal backslash; when using shell `printf`, mind format-string escaping rules. If a real app receives CRLF, `\r` becomes part of the record; declare CRLF policy and test explicitly rather than assuming POSIX `read` strips `\r`.

## 11. Running locally in the current environment first

In a POSIX-like shell, after creating `scripts/count-records.sh`:

```sh
printf 'alpha\nbeta\n\ngamma\n' |
    /bin/sh ./scripts/count-records.sh
```

Expected output:

```text
records=3
```

This is a **baseline** in the current environment, not yet proving independence from user profiles or `PATH`. It confirms script source and basic I/O before applying a minimal environment.

### What to record

- Exit status of the shell running the script.
- Exact stdout.
- Empty/error-free stderr.
- `/bin/sh` exists on target.
- No extra noise from shell startup/wrappers.

## 12. Launching with `env -i` on supporting systems

On many Unix-like distributions, `env` accepts `-i` to start a child with an empty environment and add only specified variables:

```sh
printf 'alpha\nbeta\n\ngamma\n' |
    env -i PATH=/usr/bin:/bin LC_ALL=C \
        /bin/sh ./scripts/count-records.sh
```

Expected result remains:

```text
records=3
```

### Limits to keep in mind

- Verify the target's `env` utility supports `-i`; never assume identical flags across all platforms.
- `/bin/sh` is a POSIX-like target path, not Windows PowerShell/CMD.
- The `env` executable itself is resolved via parent `PATH` before the child environment is built. For provenance, use a verified path.
- Default pipeline status can reflect only the last stage; the producer here is a fixed `printf` fixture, whereas production pipelines must track errors across all stages.
- Here `HOME` is unset; `count-records` does not need it.
- An empty environment does not mean the OS process is sandboxed.

**Never use `env -i` as a “security check” and conclude a process cannot touch files or the network.**

## 13. Syntax checks before smoke tests

For POSIX `sh` source:

```sh
/bin/sh -n ./scripts/count-records.sh
```

When targeting `dash` or BusyBox `ash`, verify against the matching parser/image. Add linting if your toolchain includes ShellCheck:

```sh
shellcheck -s sh ./scripts/count-records.sh
```

### Distinctions

- Parser PASS does not prove output equals `records=N`.
- ShellCheck PASS does not guard against binary/CRLF input or permissions.
- Missing tools on a runner are a test-environment failure, never skipped silently if it is a required gate.
- Never invoke `bash` just because a developer uses Bash when the contract specifies POSIX `sh`.
- Run behavioral tests on fixtures **after** static checks pass.

## 14. Comparing output and exit status

Sample POSIX `sh` harness run from project root:

```sh
#!/bin/sh

set -eu

if actual=$(printf 'alpha\nbeta\n\ngamma\n' |
    env -i PATH=/usr/bin:/bin LC_ALL=C \
    /bin/sh ./scripts/count-records.sh); then
    :
else
    printf 'FAIL: count-records execution returned nonzero\n' >&2
    exit 1
fi

expected='records=3'

if [ "$actual" = "$expected" ]; then
    printf 'PASS: output matches\n'
else
    printf 'FAIL: expected <%s>, got <%s>\n' \
        "$expected" "$actual" >&2
    exit 1
fi
```

### Why not check stdout alone?

A process can print `records=3` and still error/exit nonzero. Conversely, a process can exit `0` while printing extra debug text that breaks consumers. **Check both status and output.**

### Harness limitation

Command substitution strips trailing newlines from stdout. Because the contract demands one newline, string comparison **misses a missing or extra trailing newline**. When exact newlines are strict, compare bytes via temp/fixture files or a byte-capable language. This sample harness checks text content and status, not the complete byte-level contract.

## 15. When byte-for-byte comparison is needed, make it explicit

A stricter check verifies:

```text
stdout bytes = 72 65 63 6f 72 64 73 3d 33 0a
```

That is UTF-8/ASCII for `records=3` with a single trailing newline.

### Approaches

- In Python, use `subprocess.run(..., stdout=PIPE)` and compare `result.stdout` bytes.
- In CI with Bash/POSIX utilities, write expected/actual into a **private temp workspace** and compare with `cmp` and byte counts.
- Avoid command substitution when trailing newlines or NUL bytes matter.
- Never use `echo` to build byte-exact fixtures because `-n`/escape handling varies across implementations.
- Lock encoding and newline policy when comparing text.
- Keep secret data out of assertion failure logs.

## 16. Why choose `printf` over `echo -e`?

Shells/tools interpret `echo` differently when data begins with `-n` or contains backslashes. `printf` enforces a **fixed format string**:

```sh
printf 'alpha\nbeta\n'
```

Never pass user input as the format string:

```sh
# Do not do this:
# printf "$untrusted_input"
```

Instead:

```sh
printf '%s\n' "$untrusted_input"
```

Here, fixture inputs sit in literal formats controlled by the author. For file/user inputs, use `'%s'` so data never acts as formatting directives.

## 17. Minimal `PATH` does not mean empty `PATH`

`PATH` is the directory list searched by shells and process-launch APIs for executables. Some workflows set:

```text
PATH=/usr/bin:/bin
```

to avoid accidentally picking tools from a user's home directory.

### Things to verify

- Does `/bin/sh` exist in the target image?
- Can `env` itself be resolved **before switching environments**?
- Does the script invoke external commands?
- Do tools in `/usr/bin`/`/bin` share the expected implementation/behavior?
- If `PATH` is empty, does the child runtime apply a default search path?
- macOS/Homebrew/BusyBox may require different directories.
- On Windows, never apply colon-separated `PATH` syntax.

**Safer for reproducibility:** invoke verified absolute executable paths or pin the toolchain image rather than trusting a single `PATH` string alone.

## 18. `HOME` and personal configs: hidden dependencies

Many CLIs read dotfiles inside `$HOME`: Git configs, cloud profiles, language version managers, shell startup scripts.

A small task needing no `HOME` should **read nothing in `HOME`**. Other tasks may need a writable directory for caches.

### When `HOME` must be provided

- Use a **test-managed temporary directory**, never the runner user's real `HOME`.
- Apply tight permissions; never share across untrusted jobs.
- Never copy real-home credentials into temp `HOME`.
- Check whether the app consults `XDG_CONFIG_HOME`/`XDG_CACHE_HOME` or other profile paths.
- With Python `TemporaryDirectory`, the context manager cleans up the directory it created.
- On Windows, processes also consult `%USERPROFILE%`, `%APPDATA%`, and profile APIs.

**`HOME` is not a “harmless” variable to pass implicitly into every test.**

## 19. `PWD` and working directory are two separate layers

`PWD` is a shell variable tracking working directory, not a substitute for the OS keeping a process's current directory.

Example:

```sh
env -i PWD=/tmp /bin/sh -c 'pwd'
```

The output is not necessarily `/tmp`: the child inherits CWD from the launcher via process APIs, not from an arbitrary `PWD` environment string.

### Rules

- In shells, `cd` or launcher `cwd` sets process CWD.
- In `systemd`, use `WorkingDirectory=` where needed.
- In IDE/CI, use run/task working-directory settings.
- In Python `subprocess.run`, pass `cwd=...`.
- Never assume `PWD` or the source file's location equals the project root.
- Prefer stdin or explicit config paths when the job does not need CWD.

## 20. Locale and encoding: pin what must stay fixed

Common variables:

```text
LANG
LC_ALL
LC_CTYPE
TZ
```

`LC_ALL=C` stabilizes text/byte behavior in many POSIX utilities for ASCII fixtures. However, **it is not a universal rule for Unicode applications**.

### In this lesson

- Output is ASCII only.
- Lines are delimited by newline; text containing Unicode passes intact within shell limits.
- No locale-dependent sorting or regexes are used.
- When moving to Vietnamese-processing apps, establish proper encoding and locale contracts instead of forcing `LC_ALL=C`.

**Do not set extra variables merely “for completeness”; pin only what affects results or runtime needs.**

## 21. Timezone, wall-clock time, and randomness

A job reading the current timestamp can differ between local and CI even when code is bug-free.

### When determinism is required

- Inject a clock via parameter/test fixture instead of calling uncontrolled “now.”
- Standardize timezone (e.g., UTC) if business logic allows.
- Lock output formats (`YYYY-MM-DD`, verifying library/locale rules).
- Seed PRNGs when deterministic logic is tested; never use seeded PRNGs to fake cryptographic secrets.
- Never assert exact elapsed milliseconds under varying CI loads.
- Separate deterministic tests from timing/performance benchmarks.

`count-records` **uses neither clock nor randomness**, the simplest way to avoid non-deterministic dependencies.

## 22. Inputs and fixtures must not depend on personal accounts

Never write tests reading:

```text
/home/alice/project/orders.csv
C:\Users\Alice\Documents\sample.csv
```

because those paths will not exist on CI/other runners.

### Alternatives

- Small inline text fixtures inside tests.
- Version-controlled fixture files free of secrets, resolved relative to checkout/workspace.
- Inputs generated inside a unique temporary directory.
- Stubs/mocks for network/service APIs.
- Synthetic data matching production schemas without PII.
- Deliberate error cases verifying nonzero exits.

**A reproducible lab must be independent of the learner's personal data.**

## 23. Minimal environment is not synonymous with security isolation

`env -i` blocks most inherited environment entries, yet the process can still:

- Read files accessible to the user account.
- Open network connections if unsandboxed.
- Invoke system calls permitted to its identity.
- Access CWD and mounted volumes.
- Spawn child processes.
- Read secrets from config files, credential helpers, or metadata services if present.
- Inherit open file descriptors from the parent depending on launch API.

### Distinctions

| Goal | Suitable mechanism |
| --- | --- |
| Strip out-of-contract env vars | Environment allowlist. |
| Restrict tool versions | Toolchain pinning/image digests. |
| Restrict file access | Account permissions, mounts, sandboxes. |
| Block network | Container/network policies or isolation. |
| Block secrets | Do not grant secrets; use least-privilege identity. |
| Bound process resources | Timeouts, quotas, resource limits. |

**Environment hygiene is one defensive layer; it never replaces an OS sandbox.**

## 24. Resource limits for this exercise

Even a stdin-reading script can run indefinitely if input never reaches EOF or grows unboundedly.

### In tests

- Keep fixtures small and fixed.
- Configure runner timeouts (CI job timeout or subprocess timeout).
- Bound byte/record sizes when reading from networks.
- Avoid subprocesses blocking on interactive prompts.
- Close stdin or deliver explicit EOF.
- Grant neither secrets nor admin rights to tests.
- Treat timeouts as **fail/unknown**, never PASS.

This simple counter loop does not bound byte volume; production deployments need explicit limits and error handling suited to the data source.

## 25. Diagnostic table for local vs CI discrepancies

| Discrepancy | Symptom | Verification target |
| --- | --- | --- |
| Different shell | Bash arrays fail under `sh`. | Exact entrypoint interpreter/version. |
| Different `PATH` | Tool not found / wrong version. | Resolved executable, without dumping full `PATH`. |
| Different CWD | Relative file missing. | `pwd`/runtime CWD in child. |
| Different `HOME` | Missing configs/credentials. | Home/config lookup policy. |
| Different locale | Sort/regex/date mismatch. | `LANG`, `LC_ALL`, fixture. |
| Different timezone | Shifted timestamps. | UTC/TZ contract. |
| Different user | Permission denied. | Effective identity, ACL/mounts. |
| Different container | Host has tool, image lacks it. | In-container toolchain. |
| Different stdin/TTY | Prompt hangs/EOF. | Input contract and non-interactive mode. |
| Missing secret | Auth fails. | Secret provider / redacted set-unset check. |
| Different network | API/DNS/TLS fails. | Network namespace/CA/proxy. |
| Runner image updated | Suddenly fails post-update. | Image/tool versions/digests. |
| Different line endings | Shebang/parse errors. | Encoding, LF/CRLF, checkout settings. |
| Different CPU/arch | Binary refuses to execute. | Architecture/ABI. |
| Different working tree | Uncommitted local files missing in CI. | Checkout revision and artifact manifest. |
| Different cache | Stale package used. | Cache key/version lock. |

**Start by measuring inside the exact process with a narrow hypothesis; avoid global `PATH` edits, blanket `chmod`, or disabling TLS on a hunch.**

## 26. Controlling the work source: identical revision locally and in CI

A local run executing unsaved or uncommitted files can differ from CI even with identical environment variables.

### What to record

- Source commit/revision.
- Interpreter/toolchain hash or version.
- Test fixture / expected output version.
- CI image/runner identity.
- CWD and exact executed source path.
- Any uncommitted generated or cached files?
- Is the entrypoint pointing to the right checkout directory?

**Never compare an uncommitted local tree against an older CI commit and blame the environment.** Verify source revision first.

## 27. Designing the CI gate: syntax, smoke, and artifact checks

A minimal workflow has three layers:

```text
1. Check out the exact source.
2. Run /bin/sh -n and designated static checks.
3. Run the same stdin fixture; verify stdout/stderr/exit status.
```

Key notes:

- If a required interpreter or checker is missing, **fail**, never skip.
- If syntax PASSes yet output is wrong, **fail**.
- If output looks right yet the process exits nonzero, **fail**.
- If stderr contains unexpected errors, log and fail per contract.
- If retaining logs, store only dummy data, never exported secrets.
- If the job times out, never assume PASS.
- If enabling `set -e`, remember exceptions in `if`, pipelines, and functions.

## 28. Illustrative GitHub Actions example

Reference YAML workflow for a Linux runner:

```yaml
name: minimal-environment-smoke

on:
  push:
  pull_request:

jobs:
  count-records:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - name: Syntax check
        shell: bash
        run: /bin/sh -n scripts/count-records.sh
      - name: Isolated smoke test
        shell: bash
        run: |
          set -euo pipefail
          if actual="$(
            printf 'alpha\nbeta\n\ngamma\n' |
            env -i PATH=/usr/bin:/bin LC_ALL=C \
              /bin/sh scripts/count-records.sh
          )"; then
            test "$actual" = 'records=3'
          else
            echo 'Process failed' >&2
            exit 1
          fi
```

### How to read this

- This is a **learning template**, not a guarantee that the image/action versions meet your organization's policy.
- `ubuntu-24.04` names a hosted runner image that still receives updates; stricter pinning uses container digests or self-hosted images.
- `actions/checkout@v4` references a major tag. In real CI, verify supported action versions and **pin commit SHAs** when policy requires preventing silent drift.
- The step shell uses `bash` to enable `set -euo pipefail`; **the target script itself** still runs under `/bin/sh`.
- `env -i` is assumed present on the runner; verify target capability or use a subprocess harness otherwise.
- This snippet checks stdout content post-command-substitution; for strict byte and stderr checks, use the harness shown later.
- Grant no secrets to this job; it only checks out code and runs a dummy fixture.

## 29. Do not copy your entire local shell onto the runner

Some developers attempt:

```text
Local:
  interactive Bash → aliases + functions + nvm hook

CI:
  Bash with startup profiles disabled
```

The wrong fix added in CI:

```sh
. ~/.bashrc
```

### Risks

- The runner may not even have `.bashrc`.
- The file may print banners onto stdout.
- Many commands expect an interactive TTY.
- Startup files might `cd`, mutate `PATH`, or read secrets.
- Config varies across runner images and containers.
- Tests pass via undeclared hidden dependencies.

**Fix the task so it requires no interactive profile**, or declare toolchains explicitly in CI setup steps.

## 30. Distinguishing CI job environment from isolated child environment

A CI job needs several variables for orchestration:

```text
GITHUB_WORKSPACE / CI_PROJECT_DIR
checkout/auth-related variables
runner temp directories
tool-cache paths
job metadata
```

That **does not mean** `count-records` needs any of them.

### Model

```text
CI runner environment (needed for orchestration)
    └── test harness (knows checkout path)
          └── child env allowlist + explicit argv/stdin
                └── count-records
```

**Minimize the tested child's environment** without breaking runner variables needed for checkout, logging, and cleanup.

## 31. CI checkout path is not necessarily the child's CWD

In the workflow template, `run` defaults to the checkout working directory, yet a child process can be launched with a different CWD.

### Principles

- For scripts doing no file reads, CWD must not affect output.
- For fixture files, pass checkout-anchored or explicit paths.
- Never hardcode `/home/runner/work/...` in source.
- For hermetic tests, set `cwd` to a **private temporary directory** to expose hidden project-root dependencies.
- When changing CWD while running a script by path, resolve the script's absolute path beforehand.

**Deliberately changing CWD in tests exposes hidden assumptions—just ensure the source script remains resolvable.**

## 32. Python harness: byte-exact stdout verification

Where Python 3 is available in a managed test toolchain, a harness can check exact byte outputs. POSIX-like template:

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

script = Path("scripts/count-records.sh").resolve(strict=True)
input_bytes = b"alpha\nbeta\n\ngamma\n"
expected = b"records=3\n"

with TemporaryDirectory(prefix="minenv-") as directory:
    child_env = {
        "PATH": "/usr/bin:/bin",
        "LC_ALL": "C",
        "HOME": directory,
        "TMPDIR": directory,
        "TZ": "UTC",
    }

    result = subprocess.run(
        ["/bin/sh", str(script)],
        input=input_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=directory,
        env=child_env,
        timeout=5,
        check=False,
    )

    assert result.returncode == 0, (
        f"exit status {result.returncode}"
    )
    assert result.stdout == expected, "stdout bytes differ"
    assert result.stderr == b"", "unexpected stderr"

print("PASS: exact output and exit status")
```

### What the harness verifies

- Supplies a **caller-constructed** child environment instead of copying the parent's environment.
- Feeds known stdin and sends EOF immediately after.
- Invokes `/bin/sh` via absolute path.
- CWD is isolated from the project root.
- Compares stdout bytes including the trailing newline.
- Checks stderr and exit status.
- Timeout catches hung tools.
- `TemporaryDirectory` creates/cleans only its own test directory.

### Limitations

- This is a **POSIX-like** harness; Windows has no `/bin/sh` by default.
- The Python harness runs under an available interpreter and does not prove Python-version portability.
- If `TemporaryDirectory` cleanup fails (open handle/permission), surface the failure rather than silently marking PASS.
- Never run the harness from the wrong working directory assuming relative source paths; `Path(...).resolve(strict=True)` must locate the file.
- Testing other input bytes or source revisions requires additional fixtures.
- Never print raw captured stderr if real runs might emit secrets.

## 33. `subprocess.run(env=...)` differs from mutating `os.environ`

In Python:

```python
subprocess.run(
    ["/bin/sh", "/path/to/script.sh"],
    env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
    check=True,
)
```

sets the child's environment from the supplied mapping **without mutating** the parent Python process's `os.environ`.

### Do not confuse

- `env=None`: child normally inherits the Python process's environment.
- `env={}`: requests an empty environment at the API level, though OS/runtimes may require base variables and fail to launch without them.
- `env={"PATH": ...}`: passes only the specified keys when the child needs no others.
- `cwd=...`: sets CWD independently of any `PWD` env variable.
- `shell=False` is the default for `argv` lists; avoid building shell command strings.
- `check=True` raises on nonzero exit; `check=False` lets you inspect and classify status.
- `timeout` bounds hung processes, yet must be handled and never counted as PASS.

**Use structured process APIs when passing `argv`/`env`/`cwd` across multiple variants.**

## 34. Caution on Windows when shrinking the environment too far

On Windows, child launch and Win32/CRT/.NET runtime behavior depend on core system variables. Thus:

```python
subprocess.run(["pwsh", "-File", "script.ps1"], env={})
```

cannot be assumed portable or guaranteed to launch.

### When testing on Windows

1. Pin the managed `pwsh.exe` or `powershell.exe` **executable path**.
2. Pass the absolute path to `subprocess.run` rather than relying on an empty `PATH`.
3. Retain **verified required** platform variables such as `SystemRoot` where applicable.
4. Point `TEMP`/`TMP` to a test temp directory if needed.
5. Omit tokens, cloud credentials, and personal profile paths when unneeded.
6. Specify a real `cwd`.
7. Pass `-NoProfile` and `-NonInteractive` where suitable.
8. Check stdout/stderr/exit status rather than only checking `${env:PATH}`.
9. Test on the exact Windows build and PowerShell version.
10. Never alter persistent Machine/User `PATH`.

**Aim for an OS-appropriate environment allowlist, rather than forcing Unix assumptions onto Windows.**

## 35. PowerShell: solving the same problem via `.ps1`

To demonstrate the **same input/output contract** when a Windows runner lacks POSIX `sh`, write a dedicated PowerShell script:

```powershell
# scripts/count-records.ps1
# Read standard input until EOF; count non-empty lines.
$count = 0

while ($true) {
    $line = [Console]::In.ReadLine()

    if ($null -eq $line) {
        break
    }

    if ($line.Length -gt 0) {
        $count++
    }
}

[Console]::Out.WriteLine("records=$count")
```

### Running in managed PowerShell (`pwsh`)

```powershell
'alpha', 'beta', '', 'gamma' |
    pwsh -NoProfile -NonInteractive -File ./scripts/count-records.ps1
```

### Key limitations

- PowerShell pipelines pass text/arrays to native executables differently than POSIX shells, especially around newlines; for byte-exact testing, pass `stdin` bytes via a process API harness.
- The PowerShell script is a **different source adapter** obeying the same contract; it is no longer “the exact same script file.”
- `.NET Console.In.ReadLine` has platform/process text decoding and newline rules; ASCII fixtures form the initial test scope.
- PowerShell execution may face execution-policy or host restrictions; never bypass them improperly.
- Never swap in PowerShell `Get-Content` on a hardcoded path to fake stdin when the contract defines stdin.

## 36. Never confuse “same task” with “same cross-platform source code”

Two architectural options:

**Option A — Same source:** run `count-records.sh` across Linux, macOS, or Windows runners with a managed POSIX environment. Tests identical code.

**Option B — Same contract:** POSIX `sh` on Unix, PowerShell script on Windows. Different source files sharing equivalent I/O/status contracts and fixtures.

### What to document in reports

- Which source file/commit was tested?
- Which runtime/interpreter version?
- Is the test matrix same-source or same-contract?
- Do fixture encodings and newlines match?
- Does each adapter handle EOF and blank lines identically?
- Does one runtime silently handle CRLF differently?
- Is there a policy for maintaining and testing both adapters?

**Never call two distinct implementations “the same script/binary”** simply because they implement the same business rule.

## 37. PowerShell: avoid profile dependencies

Interactive PowerShell loads profiles adding aliases, functions, and `PATH`. CI runs should launch explicitly:

```powershell
pwsh -NoProfile -NonInteractive -File ./scripts/count-records.ps1
```

If hosting Windows pipelines, `powershell.exe` (Windows PowerShell) and `pwsh` (PowerShell 7+) differ in parser, runtime, and encoding. State minimum versions explicitly.

### Diagnostics

- `$PSVersionTable.PSVersion` inside the right process.
- Executable path from `Get-Command pwsh`.
- Launched via `-File` or dot-sourced?
- CI/IDE task working directory.
- Supply extra env vars via runner/job/process APIs.
- Check whether any profile/module import injects extra stdout text.

**Never source `$PROFILE` just to make minimal environments mimic your interactive terminal.**

## 38. PowerShell environments: Process, User, and Machine

On Windows/PowerShell, common scopes are:

```powershell
[Environment]::GetEnvironmentVariable('APP_MODE', 'Process')
[Environment]::GetEnvironmentVariable('APP_MODE', 'User')
[Environment]::GetEnvironmentVariable('APP_MODE', 'Machine')
```

### Reading accurately

- `Process` scope is the active environment.
- `User`/`Machine` scopes reflect OS-persisted settings; running processes are not automatically updated.
- A CI service account has a different `User` scope than a developer.
- Never print sensitive env key values for diagnostics.
- `setx` and `[Environment]::SetEnvironmentVariable` on persisted scopes modify long-term config; never use them in the lab.
- Minimum-env scenarios build controlled child blocks without touching global Windows settings.

## 39. `env -i` is not a native Windows script primitive

On native Windows CMD/PowerShell, there is no guarantee an `env` utility exists supporting Unix syntax:

```sh
env -i VAR=VALUE command
```

A Windows runner might have Git Bash/MSYS/WSL installed, yet that is an **extra environment** with different command lookup and paths.

### Better practices

- In PowerShell, launch children with .NET APIs or Python `subprocess` passing an explicit environment mapping.
- In CI runners, use official job/step-level `env` configuration.
- For POSIX `sh` scripts, pick real Linux/macOS/container runners providing that shell.
- For cross-platform apps, use Python, Node, or .NET runtime libraries to control child environments.
- Never mistake CMD `set VAR=value` for machine-wide environment isolation.

## 40. GitHub Actions: job `env` and step `env` have different scopes

A workflow may look like:

```yaml
jobs:
  smoke:
    runs-on: ubuntu-24.04
    env:
      APP_MODE: test
    steps:
      - name: Step-only marker
        env:
          LAB_ONLY: yes
        run: |
          printf 'running test\n'
```

### Distinctions

- Job `env` spans the job per CI engine rules.
- Step `env` applies to that step only.
- Steps normally run in separate shells/processes; `export` in an earlier step does not become process env in the next step.
- Workflow expression interpolation and shell `$VAR` expansion are **two distinct parsing layers**.
- Unquoted YAML `yes` can be parsed as a non-string depending on YAML parser version; quote `"yes"` when a string is intended in real configs.
- CI metadata and secrets are not business inputs unless part of the contract.

**Prefer built-in CI environment mechanisms; never invent inter-step persistence via shell profiles.**

## 41. GitLab CI example running a shell script under the same contract

Illustrative example assuming the image includes `/bin/sh`, `env -i`, `printf`, and required tools:

```yaml
stages:
  - test

check-count-records:
  stage: test
  image: alpine:3.21
  script:
    - /bin/sh -n scripts/count-records.sh
    - |
      actual="$(
        printf 'alpha\nbeta\n\ngamma\n' |
        env -i PATH=/usr/bin:/bin LC_ALL=C \
          /bin/sh scripts/count-records.sh
      )"
      test "$actual" = "records=3"
```

### Conditions

- The image tag is an example; stricter reproducibility pins digests or team-managed images.
- Verify `env` inside the chosen image actually supports `-i`.
- The runner shell may not enable `pipefail` by default; acceptable for a simple demo fixture, whereas production gates must capture every stage's exit code.
- If a CI wrapper generates step scripts, verify how nonzero exits propagate.
- This snippet skips stderr and byte-exact newline assertions; use a Python harness or temp artifacts for strict checks.
- Grant neither credentials nor unneeded network permissions to such jobs.

## 42. Preserving status in pipelines

In a POSIX shell, a pipeline:

```sh
producer | consumer
```

normally returns the last command's exit status. If `producer` fails, `consumer` may still succeed and return `0`.

### Checks to perform

- Does the production pipeline need error propagation across all stages?
- Does the target shell support `pipefail`?
- Does the CI runner execute Bash or `sh`?
- Is `tee` logging output while masking a checker failure?
- Could failed producer output look like valid input to `consumer`?
- Should stages be split and captured individually?

Bash provides `set -o pipefail` on supporting versions, whereas portable POSIX `sh` must not assume it exists. In Python harnesses, pass inputs via `input=...` instead of pipelines to reduce tracked stages.

## 43. Output normalization: do not “normalize away” errors

Some harnesses do:

```sh
actual=$(job | tr -d '\r\n')
```

and compare against expected. That strips all newlines, letting structurally broken output falsely pass.

### Better strategies

- If the contract specifies bytes: compare bytes.
- If the contract specifies JSON: parse JSON and verify structure, while still checking stderr and exit status.
- If the contract allows `\r\n` or `\n`: normalize **only the documented rule**.
- Never `strip()` arbitrary whitespace when spaces carry meaning.
- Never filter stderr and claim zero errors occurred.
- Never let differing default encodings skew comparisons.
- Use reviewed, version-controlled snapshot/golden files.

**A good quality gate never passes by throwing away failure evidence.**

## 44. Caution on `stderr`: non-empty is not always a failure

A CLI may emit warnings to stderr while exiting `0` with valid output; another CLI may emit errors to stdout and exit nonzero.

In `count-records`, the contract specifies empty `stderr`. For external tools:

- Document stderr policy per task.
- Always check exit status.
- Never assume non-empty stderr universally means failure across all CLIs.
- Never assume empty stderr guarantees success.
- Redact diagnostic logs.
- Never mask errors with `2>/dev/null` just to turn CI green.
- When comparing bytes, keep secrets out of assertion failure messages.

## 45. Version pinning: what must be locked for reproducibility?

A CI job depends on:

```text
OS/runner image
shell/interpreter executable
interpreter version
external utilities
dependency lockfiles
runtime configuration
fixture data
source revision
```

### Pinning granularity

- Specific OS/runner labels reduce variance, though not completely.
- Container image digests lock filesystem/userland contents; host kernel/runner can still vary.
- Dependency lockfiles/hashes lock package resolution per ecosystem.
- Pinning hosted CI actions to commit SHAs is stronger than mutable major tags.
- Absolute executable paths fix binary location without locking internal version changes.
- Logging tool versions/digests at test time aids reproducing failures.
- Never freeze vulnerable versions forever; pinning enables **controlled upgrades**, not ignoring patches.

## 46. Caches and dependency state make CI “remember” stale environments

Pipelines commonly cache:

```text
pip cache
npm cache
Gradle daemon/cache
tool version manager cache
Docker layers
test result cache
```

### Common pitfalls

- Cache keys omitting dependency lockfile hashes.
- Caches shared across incompatible branches/trust boundaries.
- Tool versions change while old caches stay active.
- Local caches mask undeclared packages that fail on clean CI.
- CI caches pass builds missing proper lockfiles.

### Verification

Run periodic cold-cache tests where critical; never wipe shared runner caches recklessly. For builtin-only shell tasks like `count-records`, keep tests **completely independent of package caches**.

## 47. Containers isolate, yet are not automatically hermetic

Container images stabilize userland, paths, and tool versions compared to local laptops, yet:

- The kernel is typically shared with the Linux host.
- Mounted volumes can introduce mutable state.
- Network access may still be active.
- Secrets can be injected at runtime.
- UID/GID/permissions vary across runners.
- Host architecture and CPU flags affect binaries.
- Mutable container tags can update silently.
- CWD, entrypoints, and shells can differ.

**Hermetic** means controlling every input affecting output. Running inside a container **does not automatically prove** all inputs are locked.

## 48. CI matrix: not every cell needs the same operating system

A sample matrix:

| Job | Runtime | Same source? | Objective |
| --- | --- | --- | --- |
| Ubuntu runner | `/bin/sh` | Yes | Primary POSIX implementation. |
| Alpine/BusyBox image | `/bin/sh`/ash | Yes | Verify BusyBox shell/userland. |
| macOS runner | `/bin/sh` | Yes | Catch path/tool differences. |
| Windows runner with `pwsh` | PowerShell adapter | No | Same-contract behavior. |
| Windows WSL/managed POSIX image | Matching `/bin/sh` | Yes, if managed | Test POSIX source in separate namespace. |

### Notes

- No need to test every OS on earth; match the matrix to **actually supported platforms**.
- If a target lacks a runner, report a coverage gap rather than claiming PASS.
- When adapters differ in source, share fixtures/expected outputs and add adapter-specific tests.
- When pipelines hold production privileges, isolate test jobs from deploy jobs.
- Passing on Ubuntu proves nothing about native Windows CMD/PowerShell behavior.

## 49. Checking command provenance when constraining `PATH`

A minimal environment can still pick an untrusted executable if an untrusted directory sits on `PATH`.

### Defenses

- For critical tests, invoke executables from managed toolchains.
- Never include current directory (`.`) in `PATH`.
- Restrict writable directories on `PATH`.
- Verify file permissions/provenance where threat models require.
- Never use `which` alone as proof an executable is trustworthy.
- For interpreters, prefer verified absolute paths.
- For untrusted PRs in CI, never let repository source write into a directory ahead of system `PATH` when secrets exist.

**Fewer `PATH` entries do not automatically make every entry trustworthy.**

## 50. Secret minimization: never test by printing real values

CI jobs may carry cloud tokens, DB URLs, or registry credentials. `count-records` needs none of them.

### Policy

- Declare zero secrets for smoke-test jobs.
- Never run `env`, `printenv`, or `Get-ChildItem Env:` to dump environments.
- When debugging key availability, log `present/absent` or redacted states, never raw values.
- Never forward secrets to child environments by default.
- Never inject production credentials merely to make integration tests pass.
- Review PR actions/plugins/configs before exposing secrets.
- Audit logs and artifacts for leaked paths, tokens, or sensitive fixtures.

**Minimal environments reduce leakage and coupling, yet never replace secret policies and sandboxes.**

## 51. Designing tests that can fail meaningfully

Happy-path-only tests miss bugs. For `count-records`, cover at least:

| Case | Input | Expected stdout | Exit | Reason |
| --- | --- | --- | ---: | --- |
| Normal | `a\nb\n` | `records=2\n` | 0 | Two records. |
| Blank line | `a\n\nb\n` | `records=2\n` | 0 | Skips blank lines accurately. |
| Empty | Zero bytes | `records=0\n` | 0 | Handles EOF cleanly. |
| Missing final newline | `a\nb` | `records=2\n` | 0 | Keeps final record. |
| Whitespace line | `  \n` | `records=1\n` | 0 | Does not trim spaces out of contract. |
| Backslash | `a\\b\n` | `records=1\n` | 0 | Does not decode escapes. |
| Launcher missing script | Wrong file path | No valid output | Nonzero | Tests infrastructure error. |
| Missing interpreter | Wrong binary path | No valid output | Nonzero | Prevents fake PASS. |

Where `\n` appears in the table, it denotes newline bytes rather than literal backslash+`n`. Passing bytes in Python avoids ambiguity.

## 52. Negative test for a missing executable

A smoke test must prove **it fails when the program cannot run**, not just succeed when it runs.

POSIX-like shell example:

```sh
if /bin/sh ./scripts/file-khong-ton-tai.sh >/dev/null 2>&1; then
    printf 'FAIL: missing script was reported as success\n' >&2
    exit 1
else
    printf 'PASS: missing script returns nonzero\n'
fi
```

### Limitations

- Pick a fixture name **guaranteed not to exist** in the lab workspace to avoid running an unintended file.
- The snippet intentionally suppresses failing output; in real suites, suppress diagnostics only after capturing status and confirming failure is expected.
- This tests **launcher/error propagation**, not line-counting logic.
- If a script path comes from user input, validate it and prevent arbitrary paths from executing.

## 53. Negative test for insufficient `PATH`

For a task relying strictly on shell builtins, a tiny `PATH` can still PASS—which is **the expected result**, not a broken test.

Testing `python3` lookup in an environment lacking directories:

```sh
env -i PATH=/no-such-tool-directory \
    /bin/sh -c '
        if command -v python3 >/dev/null 2>&1; then
            printf "python3 found\n"
        else
            printf "python3 unavailable in child PATH\n"
        fi
    '
```

### Why run this test?

- Demonstrates child environment differs from parent environment.
- `/bin/sh` launches by absolute path even when `PATH` cannot locate it.
- `command -v` depends on shell implementation and builtins/functions; never treat it as security proof.
- If the main task needs no Python, **do not add Python to `PATH`** merely to make an unrelated check pass.
- In CI, never treat an uninstalled optional tool as “source code error.”

## 54. Detecting hidden `HOME` dependencies

Another script might read:

```text
$HOME/.config/myapp/config.json
```

and accidentally PASS on a laptop while failing in CI.

### Test method

1. Create a temporary `HOME` **for the test only**, without copying the real home directory.
2. Launch the child with `HOME=<temp>`.
3. Run the same input fixture.
4. If the script fails, inspect the error class and check whether the config is an official requirement.
5. If required, supply an explicit fixture config in temp `HOME` or pass the config path via argument.
6. If not required, remove the `HOME` read.
7. Never let scripts fall back silently to personal home directories.

In section 32's Python harness, `HOME=directory` exposes such dependencies without touching developer `HOME`.

## 55. Detecting hidden CWD dependencies

A program reading `./settings.json` may PASS only because the terminal happened to sit at the repo root.

### Simple check

In the Python harness, `cwd=directory` places the child inside an empty temp directory while calling the script via **absolute source path**.

- If `count-records` still PASSes: matches the CWD-independent contract.
- If another program fails: inspect config/fixture path logic.
- If business logic genuinely depends on CWD, declare CWD explicitly in the launcher/CI.
- Never fix by `cd`ing to a hardcoded path in a developer's home directory.
- Never treat `$PWD` in the environment as a substitute for process `cwd`.
- When scripts load sibling files, use the target shell/dialect's explicit path-discovery pattern.

## 56. Injection test: adding unrelated variables

To catch scripts accidentally reading ambient global variables, inject:

```sh
printf 'alpha\nbeta\n' |
    env -i PATH=/usr/bin:/bin LC_ALL=C \
        APP_MODE=unexpected \
        /bin/sh ./scripts/count-records.sh
```

Result must still be `records=2`, because the contract ignores `APP_MODE`.

### Meaning

- Out-of-contract environment variation must not alter output.
- Never make tests dump all env keys.
- Avoid picking variables with special OS/shell semantics when testing “unrelated noise.”
- If a real app reads `APP_MODE`, that variable **belongs to the contract** and needs tests for every valid value.
- Never use real secrets as “noise variables.”

## 57. Clear input contracts prevent divergent tests

CRLF, missing final newlines, and differing encodings can be decoded inconsistently across runtimes. Here, the illustrative contract specifies **LF-terminated text lines**.

### Boundary tests to design

- Completely blank lines.
- Space-only lines.
- Final line missing a newline.
- Literal tabs and backslashes.
- Unicode records if supported by the project.
- Invalid UTF-8 if real apps must reject it.
- CRLF and mixed line endings if Windows files must be supported.
- Very long lines / size limits for production deployment.

**Without defining CRLF/Unicode behavior upfront, never claim two adapters are equivalent for all inputs.** Compare only contract-defined payloads, or expand the contract first.

## 58. Checking output with golden bytes, not “looks right”

An output:

```text
records=3
```

can correspond to multiple byte streams:

```text
records=3\n
records=3\r\n
records=3
records=3\n\n
```

In a terminal, they can **look virtually identical**.

### Choosing a strategy

- Byte-level protocols: match `b"records=3\n"` exactly as in the Python harness.
- Text protocols supporting CRLF: use an **explicit** normalizer with its own tests.
- JSON: parse and assert schema/values while checking for invalid JSON or extra noise.
- Human-readable CLIs: allow minor whitespace variance where irrelevant to usage.
- Logs with timestamps: inject a clock/pattern instead of raw snapshots.
- Sensitive payloads: avoid saving raw snapshots into CI logs.

Never use command substitution and claim you verified exact newline counts.

## 59. Check exit status before printing PASS

In POSIX `sh`, an easy trap producing fake passes:

```sh
/bin/sh ./scripts/count-records.sh
printf 'PASS\n'
```

Without a guard, the wrapper prints `PASS` even when the preceding command failed.

### Better pattern

```sh
if /bin/sh ./scripts/count-records.sh </dev/null; then
    printf 'Process returned zero\n'
else
    printf 'Process returned nonzero\n' >&2
    exit 1
fi
```

This tests **status** on empty input without yet asserting stdout. Full tests combine expected output and stderr/byte checks as in section 32.

**A wrapper exiting `0` must reflect real test results, not the exit code of a trailing `printf`.**

## 60. Timeouts are failures to classify explicitly

Python `subprocess.run(..., timeout=5)` raises `TimeoutExpired`. Catching it and continuing to PASS makes the test unreliable.

A harness should distinguish:

```python
try:
    result = subprocess.run(
        ["/bin/sh", str(script)],
        input=b"a\n",
        capture_output=True,
        timeout=5,
        check=False,
    )
except subprocess.TimeoutExpired:
    raise AssertionError("FAIL: child timed out")
```

### Notes

- On POSIX, Python manages child timeout handling; if the child spawns **grandchildren**, handle the process tree separately.
- Do not assume every process dies immediately across all OSes on timeout.
- Size timeouts to fixtures and CI load so tests don't flake.
- A timeout does not prove a feature is “missing”; it shows execution failed to finish within budget.

## 61. Testing order: fast and informative

For this task:

1. **Static syntax:** `/bin/sh -n`.
2. **Single local fixture:** `records=3`.
3. **Minimal child env:** `env -i ...` or Python `env={...}`.
4. **Edge inputs:** empty, missing newline, spaces.
5. **Byte/status harness:** stdout, stderr, exit, timeout.
6. **CI job:** identical revision/inputs.
7. **Matrix:** real target shells/OSes.
8. **Security/reliability:** permissions, secrets, sandboxing, resource bounds.
9. **Deployment verification:** only if the task has a deployment lifecycle.

If step 2 fails, don't run a 20-OS matrix yet; fix the contract/source bug locally first.

## 62. When real jobs must read files

The core exercise reads stdin; many production jobs read files.

### Clean interfaces

```text
count-records --input /path/to/fixture
```

or keep the script reading stdin and redirect from an authorized file:

```sh
/bin/sh ./scripts/count-records.sh < ./tests/fixture.txt
```

### What to verify

- The path exists, stays within scope, and is readable by the child identity.
- Does the CLI actually implement `--input`? The snippet above is a **proposed** interface, not present in section 8's script.
- With relative paths, CWD must be explicit.
- Input files are not mutated mid-run.
- Never read from personal `HOME` or production files.
- Quote arguments/redirections if filenames have spaces.
- Avoid public CI artifacts if inputs carry sensitive data.

Using stdin as the boundary keeps the core script simple while letting the launcher manage data origin.

## 63. When real jobs must write output files

The lab counter prints to stdout. Real jobs may save results to files.

### Risks

- Wrong destination path due to CWD drift.
- Directory outside authorized workspace.
- Overwriting pre-existing files.
- Symlinks/junctions pointing outside scope.
- Two jobs writing the same path concurrently.
- Disk full/quota, permission denied.
- Partial files on crash.
- Cleanup deleting source or workspace root by mistake.

### Appropriate design

- Write only to test-owned temporary workspaces.
- Stage to a safely created temp file in the **destination directory/volume**.
- Verify schema/checksum/size/postconditions.
- Publish via atomic/conditional mechanisms suited to the filesystem.
- Enforce source/destination scope with path authorization.
- In CI test jobs, never touch production data or run blind `rm -rf "$SOME_ROOT"` cleanups.

**Succeeding under a minimal env does not replace protecting filesystem side effects.**

## 64. Minimal environment and least privilege are two distinct dimensions

A process with a tiny environment might still run as administrator. Conversely, a process with many variables might run inside a strict OS sandbox.

### Matrix

| Control target | Environment allowlist | OS sandbox / identity |
| --- | --- | --- |
| Does process see env tokens? | Can restrict. | Does not hide tokens once passed. |
| Reading files outside workspace? | Does not directly prevent. | Permissions/mounts can block. |
| Network egress? | Does not directly prevent. | Network policies/isolation block. |
| Interpreter version? | Partially, if `PATH` is pinned. | Toolchain/image pinning needed too. |
| CPU/memory/time? | Does not directly prevent. | Resource limits/timeouts enforce. |
| CWD? | Does not decide. | Process launch `cwd`/namespace sets. |

**“Passes under `env -i`” only evidences the test's environment dependencies**, not a security audit.

## 65. Should you strip the entire `PATH` inside containers?

Not by default. Container images place tools in various directories:

```text
/bin
/usr/bin
/usr/local/bin
/opt/tools/bin
```

Stripping a needed tool directory from `PATH` fails because of launcher config rather than a source bug.

### Workflow

1. Pin image digest/toolchain.
2. Verify executable paths/versions inside the image.
3. Determine the exact env variables required by the task.
4. Strip only unneeded/disallowed variables.
5. Use absolute executable paths for critical children.
6. Run fixtures and verify output/status.
7. If dependency setup needs network/secrets, split setup jobs from isolated smoke jobs.
8. On failure, report `tool unavailable` separately from `logic incorrect`.

A minimal environment must be a **deliberate working configuration**, not “delete everything until it breaks.”

## 66. Comparing dev machines and CI without leaking information

When local PASSes and CI FAILs, never paste:

```text
env
printenv
set
Get-ChildItem Env:
```

into issues. Outputs can leak secrets and private paths.

### Safe diagnostic fingerprint

```text
Source revision: ...
Runtime: /bin/sh, verified implementation/version
CWD role: checkout root / temp workspace
PATH: tool `sh` selected from trusted location
HOME: set to isolated temp (value redacted)
LC_ALL: C
stdin fixture: fixture-id test-001
output match: false
exit status: 1
stderr class: missing-command (content redacted)
```

### Rules

- Collect only directly relevant variables.
- Redact paths and token-like substrings.
- Never log raw `HTTP_PROXY`/`DB_URL`.
- Never send CI diagnostics to external services without organizational approval.
- Exit status 1 can have many causes; keep error category and revision for triage.

## 67. CI flakes: outcomes changing across runs

If identical source/input sometimes PASSes and sometimes FAILs, inspect:

- Is a tool image/version auto-updating?
- Does the test use wall-clock time, randomness, or network?
- Is filesystem traversal order non-deterministic?
- Are there races in shared temp directories or caches?
- Is there concurrency between multiple CI jobs?
- Are runners running low on disk/quota or getting preempted?
- Are timeouts set too tight?
- Are secrets/tokens expiring mid-run?
- Is hidden state sitting in `HOME`/profiles or build daemons?

### Method

Preserve toolchain/revision metadata and failure classes, reproduce on an equivalent runner with isolated temp workspaces, and never hit rerun until PASS while discarding failure evidence. For pure stdin, file-free `count-records`, flakiness almost always points to the launcher, runner, fixture, or test harness.

## 68. Evaluating reproducibility: more than matching output once

Good criteria:

| Dimension | Question |
| --- | --- |
| Determinism | Re-running the same input yields identical output? |
| Runtime identity | Exact expected interpreter/tool version? |
| Environment dependency | Which variables are required vs optional? |
| File dependency | Any out-of-contract reads from config/home/CWD? |
| Time/network dependency | Any hidden clock, network, or service calls? |
| Error propagation | Does child nonzero fail the test? |
| Data boundary | Does stdout match schema/bytes, stderr match policy? |
| Security | Does the job receive unnecessary secrets/privileges? |
| CI equivalence | Same source/revision and fixtures used? |
| Diagnostics | Are failures classified and logged safely? |

Passing on one runner proves **only the tested scope**. Larger inputs, different encodings, or new environments require new tests.

## 69. Writing an investigable result report

Minimal report:

```text
TEST=count-records
SOURCE_REV=<reviewed revision>
TARGET=linux-posix-sh
FIXTURE=three-records-with-empty-line
CHILD_ENV=allowlisted (PATH, LC_ALL, HOME, TMPDIR, TZ)
CWD=isolated-temp
EXPECTED_STDOUT_BYTES=10
EXPECTED_EXIT=0
ACTUAL_EXIT=0
STDOUT_MATCH=true
STDERR_EMPTY=true
RESULT=PASS
```

For `records=3\n`, 10 ASCII bytes is exact. In a real failure, set `RESULT=FAIL` and retain enough safe metadata to diagnose without printing secret contents.

### Do not report like this

```text
Works on my machine.
CI is broken.
Everything safe.
```

because revision, target, criteria, and evidence are all missing.

## 70. Triage workflow for local PASS / CI FAIL

1. Verify the **exact source revision** and fixtures in both runs.
2. Read CI exit status and stderr class instead of guessing from one output line.
3. Verify the child's interpreter/executable/version.
4. Compare CWD, stdin/EOF, env allowlist, locale, and line endings.
5. Check tool availability and `PATH` precedence if external commands are used.
6. Check permissions/UID/account and sandbox/container mounts.
7. For network/TLS failures, check proxy/CA/secret providers on the exact runner.
8. Check runner image, build caches, dependencies, and process lifecycle.
9. Build a minimal reproduction in a temp workspace using the exact input.
10. Fix **one** root cause in source or launcher config, then re-run the exact failing CI job.
11. For genuine OS design differences, use platform adapters or narrow the support matrix.
12. Document root cause and update docs/tests to prevent regression.

**Never “copy the laptop's whole environment into CI” to mask symptoms.** That widens dependencies and risks leaking secrets.

## 71. Lab 1 — Running a baseline from the current terminal

**Purpose:** confirm `count-records` satisfies its contract before modifying environments.

**Prerequisites:** POSIX-like system with `/bin/sh`, learner-owned workspace, and `scripts/count-records.sh` placed per section 8.

Run:

```sh
/bin/sh -n ./scripts/count-records.sh

printf 'alpha\nbeta\n\ngamma\n' |
    /bin/sh ./scripts/count-records.sh
```

**Expected output:** `records=3` with trailing newline.

### Questions

1. Does the first command execute the script body?
2. Is the second command isolated from the current environment?
3. If syntax were invalid yet a wrapper masked pipeline status, what must be fixed?

**Answers:** (1) No, `-n` is parse-only per the target shell. (2) Not yet; the child can inherit the terminal's environment. (3) Check exit status explicitly, rather than printing PASS unconditionally after a command or relying on a pipeline status that hides earlier stages.

## 72. Lab 2 — Running the same source with `env -i`

**Purpose:** strip out-of-contract env variables while keeping shell source and fixture identical to Lab 1.

```sh
printf 'alpha\nbeta\n\ngamma\n' |
    env -i PATH=/usr/bin:/bin LC_ALL=C \
        /bin/sh ./scripts/count-records.sh
```

**Expected output:** still `records=3`.

### Questions

1. Why write `/bin/sh` as an absolute path?
2. Does `env -i` block filesystem or network access?
3. Why omit the developer's `HOME`?

**Answers:** (1) Avoids relying on the child's restricted `PATH` to locate the interpreter, assuming `/bin/sh` exists on target. (2) No; it governs environment entries only, while permissions/mounts/network belong to other layers. (3) The task needs no `HOME`; passing it risks hidden dependencies or exposing personal configs/credentials.

## 73. Lab 3 — Byte-exact test suite across multiple fixtures

Create a file **strictly inside the lab workspace** at `tests/check-count-records.py`. Sample uses Python 3 to verify *the POSIX script itself*:

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

project = Path(__file__).resolve().parents[1]
script = project / "scripts" / "count-records.sh"

cases = [
    ("normal", b"a\nb\n", b"records=2\n"),
    ("blank", b"a\n\nb\n", b"records=2\n"),
    ("empty", b"", b"records=0\n"),
    ("no_final_newline", b"a\nb", b"records=2\n"),
    ("whitespace_line", b"  \n", b"records=1\n"),
]

with TemporaryDirectory(prefix="count-lab-") as temp:
    child_env = {
        "PATH": "/usr/bin:/bin",
        "LC_ALL": "C",
        "HOME": temp,
        "TMPDIR": temp,
    }

    for name, data, expected in cases:
        result = subprocess.run(
            ["/bin/sh", str(script)],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=temp,
            env=child_env,
            timeout=5,
            check=False,
        )

        assert result.returncode == 0, (name, result.returncode)
        assert result.stdout == expected, (name, result.stdout)
        assert result.stderr == b"", (name, result.stderr)

        print(f"PASS {name}")
```

### Expected output

Five `PASS ...` lines, creating no output files outside Python's managed temporary directory.

### What this lab teaches

- Invokes the exact source revision resolved relative to `__file__`.
- Gives the child an isolated temp CWD/`HOME` separate from project root.
- Supplies an explicit environment instead of copying `os.environ`.
- Checks stdout byte-for-byte including trailing newline, plus stderr and exit code.
- Tests inputs lacking a trailing newline.
- Fails loudly on `timeout` instead of swallowing errors.

**Limitations:** Targets POSIX-like environments with `/bin/sh`; native Windows requires its own adapter or runner. Does not test streaming gigabyte-scale volumes; intended for small fixtures.

## 74. Lab 4 — Deliberately changing CWD to expose hidden dependencies

Lab 3's suite used:

```python
cwd=temp
```

**Task:** Replace `cwd=temp` with `cwd=str(project)` in a copy of the lab and re-run; `count-records` results must stay **identical** because the source uses no relative paths.

### Question

If another program PASSes only when `cwd=project`, where is the bug?

**Answer:** It likely relies on a config/input file via relative path. If intentional, declare working directory in the launcher; if accidental, pass config/fixture paths explicitly/absolutely. Never force services to `cd` into a developer's home directory.

## 75. Lab 5 — `HOME` and unrelated variables must not alter output

Keep the script unchanged and compare two environments differing only in an unrelated variable:

```sh
printf 'a\nb\n' |
    env -i PATH=/usr/bin:/bin LC_ALL=C \
        /bin/sh ./scripts/count-records.sh

printf 'a\nb\n' |
    env -i PATH=/usr/bin:/bin LC_ALL=C \
        APP_MODE=unexpected \
        /bin/sh ./scripts/count-records.sh
```

Both must output `records=2`.

### Question

If the two outputs differ, is `APP_MODE` definitely the root cause?

**Answer:** It is strong evidence that some code/launcher branch depends on `APP_MODE`, though you must still confirm matching source/fixture/interpreter and check whether the app or a child tool reads the variable. Use narrow probes rather than dumping the full environment.

## 76. Lab 6 — Handling launcher failures without false PASSes

A test intentionally pointing to a nonexistent file in the lab workspace:

```sh
if /bin/sh ./scripts/nonexistent-lab-fixture.sh >/dev/null 2>&1; then
    printf 'FAIL: missing source unexpectedly succeeded\n' >&2
    exit 1
fi

printf 'PASS: launcher failure detected\n'
```

### Meaning

- When the OS reports a missing script, `/bin/sh` normally exits nonzero.
- The wrapper checks status and reports PASS only when the expected failure occurs.
- It executes no contents of a nonexistent script.
- **Before running, confirm the chosen path truly does not exist**; if a file exists there, pick another name inside the temp workspace.
- This exercise never deletes or modifies files to induce errors.

### Question

Does `if ! command; then rc=$?; fi` capture the original command's status?

**Answer:** No. `$?` inside that branch holds the status inverted by `!`. Capture the original status without negating when exact error codes matter.

## 77. Lab 7 — Distinguishing ShellCheck from runtime smoke checks

Assuming ShellCheck is installed in your practice environment:

```sh
/bin/sh -n ./scripts/count-records.sh
shellcheck -s sh ./scripts/count-records.sh
```

Then run **Lab 3** to verify outputs.

### Questions

- Does ShellCheck PASS prove the script counts a final line lacking a newline?
- Does Lab 3 PASS prove the script works on another BusyBox `ash` version?
- What if ShellCheck is missing in a required CI job?

**Answers:** (1) No; you need the `no_final_newline` fixture. (2) No; you need a target matrix. (3) Report an infrastructure failure rather than skipping a mandatory gate and reporting PASS.

## 78. Lab 8 — Comparing POSIX source and PowerShell adapter

Use ASCII input `a`, `b`, blank, `c`.

POSIX side:

```sh
printf 'a\nb\n\nc\n' |
    /bin/sh ./scripts/count-records.sh
```

PowerShell side (with PowerShell 7+ installed):

```powershell
'a', 'b', '', 'c' |
    pwsh -NoProfile -NonInteractive -File ./scripts/count-records.ps1
```

### Expected

Both emit **content** `records=3`. To prove byte-exact equivalence, use a harness feeding identical stdin bytes to both children and inspecting output/encoding/newlines rather than judging from terminal display.

### Question

Is this a same-source test or a same-contract test?

**Answer:** Same-contract, because the shell script and PowerShell script are two separate implementations. Review and test CRLF, encoding, EOF, and PowerShell pipeline differences independently.

## 79. Lab 9 — Designing a CI job with fault injection

A minimal CI plan:

```text
Job A: parse target source
Job B: run normal fixture with allowlisted child env
Job C: run five byte-exact fixtures
Job D: negative test missing source/executable
Job E: repeat in second supported shell/image if required
```

### Tasks

Define rules ensuring:

- When a mandatory tool is missing, the job FAILs.
- When stdout differs from expected by one byte, the job FAILs.
- When the child exits nonzero, the job FAILs.
- When a test times out, the job reports FAIL/UNKNOWN.
- When logs forbid secrets, the job never dumps env.
- When tests add a new dependency, the source-of-truth toolchain updates too.

### Sample answer

Add a dependency preflight check, run the Python harness with assertions and timeouts, pin runner images/tool versions per policy, isolate test jobs from deploy jobs, use PII-free fixtures, and propagate test-runner exit status. **Never use `|| true` to hide failures.**

## 80. Lab 10 — Capstone: proving “not just working on my machine”

**Prompt:** A team runs `count-records` in Terminal A, Linux CI B, and BusyBox container C. The terminal gives the right output; CI B FAILs due to checking out the wrong source revision; container C FAILs because `/bin/sh` runs a different shell.

### Report requirements

1. Input fixture and expected output/exit status.
2. Source commit/revision in A, B, and C.
3. Shell executable, version/implementation.
4. Environment allowlist and CWD per context.
5. Results of syntax checks and byte-exact harness.
6. Error classifications for B and C.
7. Targeted fixes for source/launcher/toolchain.
8. CI acceptance criteria post-fix.
9. Security risks and log redactions.
10. What **remains unverified** even after all jobs PASS.

### Guided answers

- Fix B by checking out the right revision rather than patching code that isn't broken.
- Fix C by fixing syntax for POSIX `sh` or confirming an appropriate target shell and updating the launcher; do not quietly demand Bash everywhere if the contract requires portable `sh`.
- Re-run tests with identical fixtures, checking stdout bytes, stderr, exit, and timeout.
- Confirm env/CWD are declared and tool versions pinned.
- Grant neither secrets nor admin rights to a line-counting job.
- Note that huge binary inputs, resource exhaustion, and untested OS/locale combinations remain outside verified coverage.

**The capstone passes when every conclusion ties to a measured piece of evidence**, not “fix PATH and move on.”

## 81. Diagnostic table when the same task behaves differently

| Symptom | Possible cause | Evidence to gather | Appropriate action |
| --- | --- | --- | --- |
| Local PASS, CI `sh: not found`. | Runner lacks shell or path differs. | `/bin/sh` executable, image/version. | Pick runner/toolchain matching contract. |
| CI finds `sh` yet syntax fails. | Source uses Bash-only syntax. | Target parser and shebang/invocation. | Write POSIX `sh` or pin Bash. |
| Bash passes, BusyBox `ash` fails. | Shell extension/implementation differs. | Parser + runtime matrix. | Fix portable syntax and behavior. |
| Local has `grep -P`, CI lacks it. | External utility implementation differs. | Feature-specific behavior probe. | Use adapter/library or pin dependency. |
| `env -i` rejects option. | `env` utility lacks `-i`. | Runner utility version/help. | Use process API/env mapping instead. |
| `env -i` cannot find `sh`. | Interpreter looked up via narrowed `PATH`. | Absolute interpreter path. | Use verified absolute path. |
| `env -i` local PASS, CI misses tool. | Different `PATH`/userland. | Child binary version/path. | Declare dependency and toolchain setup. |
| Output text matches, byte test fails. | CRLF/newline/encoding difference. | Hex/byte diff. | Lock encoding and newline contract. |
| Output matches yet status nonzero. | Wrapper/app still errored. | Process exit status. | Fix root cause, never ignore exit. |
| `tee` logs output yet CI falsely passes. | Pipeline dropped upstream failure. | Shell/`pipefail` settings. | Capture checker status explicitly. |
| Test prints PASS after failing command. | Wrapper prints final line and exits 0. | Control flow and exit propagation. | Explicit assertions and nonzero exit. |
| Same input gives varying counts. | Differing source, input stream, or race. | Revision, fixture hash, stdin source. | Pin inputs and pipeline. |
| Missing final record without newline. | `read` loop dropped EOF line. | No-final-newline fixture. | `read ... || [ -n "$line" ]`. |
| Space-only lines get skipped. | Out-of-contract trimming. | Whitespace fixture. | Define and test exact blank-line policy. |
| Empty input hangs process. | Waiting on TTY/prompt or open stdin. | stdin/TTY, timeout, process tree. | Close stdin/send EOF, non-interactive mode. |
| Local has `python3`, CI lacks it. | Undeclared test harness dependency. | Tool availability and version. | Pin/install Python or pick another harness. |
| Harness matches text yet misses newline bug. | Used `.strip()` instead of bytes. | `result.stdout` bytes. | Assert exact `b"records=N\n"`. |
| Harness cannot find source file. | Run from wrong CWD or un-checked-out. | `__file__`, source path/revision. | Resolve paths relative to test/source. |
| CI source differs from local. | Uncommitted edits or wrong checkout. | Git commit/content checksum. | Test identical source revision. |
| Passes with real `HOME`, fails with temp. | Hidden dotfile/config dependency. | `HOME`/context/set-unset probes. | Use explicit config fixture or drop dependency. |
| Passes at repo root, fails with `cwd=temp`. | Relative path dependency. | CWD and opened config paths. | Explicit CWD/path contract. |
| Passes with empty `PATH`. | Script uses shell builtins only. | Source/command lookup. | Note external tools aren't needed. |
| Windows lacks `env -i`. | Unix syntax is not Win32 native. | Shell/OS/runtime. | Use process API and Windows env allowlist. |
| Windows `pwsh` errors with `env={}`. | Missing OS-required env/runtime keys. | Launch exception, platform keys. | Retain actually required system variables. |
| PowerShell adapter prints extra text. | Profile, host stream, or script output. | `-NoProfile`, stdout bytes. | Separate diagnostics/adapter output. |
| `.ps1` fails only on Windows PowerShell 5.1. | Different engine/version from `pwsh` 7+. | Actual PS engine/version. | Pin target engine and compatibility. |
| GitHub Actions PASSes, GitLab FAILs. | Different runner/image/shell semantics. | Interpreter/CWD/env versions. | Align contract, never copy YAML blindly. |
| Runner image update breaks tests. | Tool versions/dependencies shifted. | Image release/digest and tooling. | Pin and upgrade under control. |
| Deleting cache breaks tests. | Undeclared dependency. | Cold-cache run/lockfiles. | Declare and lock dependencies. |
| Tests pass while writing production data. | Missing sandbox/side-effect policy. | File operations/identity/mounts. | Restrict permissions, use temp workspaces, review effects. |
| CI leaks tokens in logs. | Env dump or unredacted diagnostics. | Audit access/logging config. | Minimize secrets, redact, rotate per policy. |
| Passes minimal-env test, fails in prod. | Permissions/network/scale differ. | Integration environment evidence. | Add deployment-context tests. |
| CI jobs time out sporadically. | Runner load, deadlocks, contention. | Timing distribution, process tree. | Fix timeouts/cleanup and concurrency control. |

**A symptom table only suggests hypotheses.** Conclusions are reliable only once verified across source revision, child environment, executable, CWD, and outputs/status on the exact fixture.

## 82. Thirty self-assessment questions and answers

### Question 1 — Same task

**Ask:** Must two environments share `HOME`, username, and hostname to count as running the same task?

**Answer:** No. What matters is sharing the input/output/status contract, verified source or adapters, and managed dependencies.

### Question 2 — Environment inheritance

**Ask:** Does exporting a variable in a terminal automatically update a running CI service?

**Answer:** No. CI runners/processes have separate contexts and lifecycles; shell exports never propagate across unrelated processes.

### Question 3 — `env -i`

**Ask:** What does `-i` on `env` do on many POSIX-like systems?

**Answer:** Starts the command with an empty inherited environment and adds only specified assignments; verify the target utility supports the flag.

### Question 4 — Empty environment

**Ask:** Does fewer environment variables always mean stronger security?

**Answer:** No. Environment minimization does not restrict filesystem/network access or account privileges; required OS base variables must still remain.

### Question 5 — `PATH`

**Ask:** Why write `/bin/sh` instead of `sh` in the examples?

**Answer:** To pick the interpreter without depending on the child's restricted `PATH`, assuming `/bin/sh` exists on target.

### Question 6 — `HOME`

**Ask:** Why keep the developer's `HOME` out of smoke tests?

**Answer:** To prevent hidden dependencies on personal dotfiles/configs/credentials and reduce data exposure risk.

### Question 7 — CWD

**Ask:** Does setting `PWD=/tmp` reliably change the child's working directory?

**Answer:** No. CWD is a process property set by the launcher/`chdir`, distinct from an environment string.

### Question 8 — stdin

**Ask:** Where does `count-records` read data from?

**Answer:** Standard input; it never reads relative files or personal environments on its own.

### Question 9 — Output

**Ask:** Given `a\n\nb\n`, what must stdout be?

**Answer:** `records=2` followed by a newline, skipping the blank line accurately.

### Question 10 — Spaces

**Ask:** Is a line containing only two spaces counted?

**Answer:** Yes. The contract skips only zero-length lines; spaces are not blank under this definition.

### Question 11 — EOF

**Ask:** Why does the loop use `read ... || [ -n "$line" ]`?

**Answer:** So the final record is not dropped when input ends without a trailing newline.

### Question 12 — Backslashes

**Ask:** What does `read -r` prevent?

**Answer:** Default backslash-escape interpretation in `read`, preserving record text literally.

### Question 13 — Quoting

**Ask:** Why quote `"$line"`?

**Answer:** To avoid unintended word splitting and globbing wherever a single string argument is expected.

### Question 14 — Locale

**Ask:** Should every Unicode application force `LC_ALL=C`?

**Answer:** No. Pick locale/encoding per data and contract; the ASCII fixture here is one specific case.

### Question 15 — Empty input

**Ask:** What must empty stdin return?

**Answer:** `records=0\n` and exit code `0`.

### Question 16 — Syntax

**Ask:** Does `/bin/sh -n` passing prove the line count output is right?

**Answer:** No. It checks syntax only under that interpreter; fixtures must still be executed.

### Question 17 — Command substitution

**Ask:** Does `actual=$(command)` preserve all trailing newlines from stdout?

**Answer:** No. It strips trailing newlines; use byte comparisons when exact trailing newlines matter.

### Question 18 — Bytes

**Ask:** How many ASCII bytes is `records=3\n`?

**Answer:** 10 bytes.

### Question 19 — Exit status

**Ask:** If stdout matches yet the child exits `1`, is that a PASS?

**Answer:** No, if the contract requires exit `0`.

### Question 20 — stderr

**Ask:** Is non-empty stderr always an error in every CLI?

**Answer:** Not automatically; each CLI sets its own policy. Here, success stderr is required to be empty.

### Question 21 — Python env

**Ask:** Does `subprocess.run(env={...})` alter the machine's persistent environment?

**Answer:** No. It supplies an environment mapping for the spawned child; the OS may still require certain entries to launch.

### Question 22 — Python cwd

**Ask:** Does `cwd=temp` in `subprocess.run` change the parent Python process's CWD?

**Answer:** No. It sets only the child's CWD; the parent retains its own context.

### Question 23 — Timeout

**Ask:** Should a timed-out child count as PASS if it printed the expected output first?

**Answer:** No. The process failed to finish within budget; report FAIL/UNKNOWN and clean up the process tree.

### Question 24 — CI step scope

**Ask:** Does `export A=1` in one CI step automatically carry into the next step?

**Answer:** No. Use the CI engine's official cross-step mechanism when steps run in separate processes.

### Question 25 — Same source vs same contract

**Ask:** Do POSIX `sh` and PowerShell implementations counting identically count as the same source code?

**Answer:** No. They share only business behavior/contract and must be tested and maintained separately.

### Question 26 — Windows

**Ask:** Is `env -i PATH=... /bin/sh` a standard native CMD/PowerShell invocation?

**Answer:** No. Use OS/runtime process APIs or targets with managed POSIX environments.

### Question 27 — Image pinning

**Ask:** Does a specific CI runner label guarantee the entire toolchain never changes?

**Answer:** No. Hosted images update over time; pin/record versions or digests per reproducibility needs.

### Question 28 — Secrets

**Ask:** When a test needs no token, should CI still pass tokens to the child “to match production”?

**Answer:** No. Never grant unneeded secrets; run with least privilege and avoid environment dumps.

### Question 29 — Negative tests

**Ask:** If a required interpreter is absent, should the test skip and report PASS?

**Answer:** No. Report an infrastructure failure or unsupported target explicitly.

### Question 30 — Completion criteria

**Ask:** When can you say a task runs reproducibly in a minimal environment and CI?

**Answer:** When identical source/fixtures or verified same-contract adapters are used, child env/CWD/toolchain are locked, normal and boundary cases PASS, stdout/stderr/exit status are checked, CI catches real failures, and coverage limits are documented.

## 83. Exercise preparation and acceptance checklist

- [ ] Described the task with an input/output/status contract?
- [ ] Specified the interpreter and minimum version?
- [ ] Distinguished the local shell from the spawned child?
- [ ] Used the same source revision locally and in CI?
- [ ] Version-controlled or embedded fixed fixtures?
- [ ] Used zero private/production data as test inputs?
- [ ] Specified blank lines, whitespace, EOF, and trailing newlines?
- [ ] Locked encoding/CRLF policy where needed?
- [ ] Avoided interactive prompts and unbounded stdin waits?
- [ ] Executed both syntax and behavioral tests?
- [ ] Classified missing tools as FAIL rather than skipping silently?
- [ ] Avoided Bash-only syntax in POSIX scripts?
- [ ] Prevented accidental interpreter switches between local and CI?
- [ ] Confirmed `env -i` is supported by the target utility?
- [ ] Built child environments via allowlist rather than copying full env?
- [ ] Included only needed tools on child `PATH`, with zero untrusted directories?
- [ ] Managed paths/versions of key executables?
- [ ] Avoided treating a `PATH` string as proof an executable is trusted?
- [ ] Prevented real user `HOME` from leaking implicitly when unneeded?
- [ ] Used isolated temp `HOME` without copying secrets when `HOME` was needed?
- [ ] Declared or switched CWD intentionally?
- [ ] Kept scripts independent of project root unless contracted?
- [ ] Controlled locale and timezone when they affect output?
- [ ] Avoided wall-clock time or unseeded randomness when determinism matters?
- [ ] Avoided network calls when the task needs none?
- [ ] Fed bounded stdin data with explicit EOF?
- [ ] Verified stdout against schema/bytes?
- [ ] Defined and verified stderr policy?
- [ ] Failed tests on nonzero exit status?
- [ ] Preserved upstream status in pipelines/`tee` where needed?
- [ ] Avoided `|| true` after mandatory checkers/tests?
- [ ] Tested empty input?
- [ ] Tested final records without newlines?
- [ ] Tested spaces/backslashes and Unicode where applicable?
- [ ] Included negative tests for missing source/interpreter/tool?
- [ ] Enforced timeouts and resource budgets?
- [ ] Treated timeouts as failure/unknown with cleanup?
- [ ] Used `subprocess.run` with an `argv` list instead of a shell string in Python harnesses?
- [ ] Used child `env` and `cwd` parameters instead of altering global settings?
- [ ] Confined `TemporaryDirectory` strictly to test data?
- [ ] Performed zero delete/move/chmod operations on production data?
- [ ] Matched Windows adapter to actual runtime, OS env requirements, and encoding?
- [ ] Distinguished same-source from same-contract tests?
- [ ] Reviewed GitHub/GitLab CI YAML against the target engine?
- [ ] Managed hosted runner/action/container versions?
- [ ] Scoped CI jobs to minimal permissions with no unneeded secrets?
- [ ] Prevented untrusted PR configs/plugins from running with production credentials?
- [ ] Checked cache keys/lockfiles when tests rely on packages?
- [ ] Ran cold-cache/reproducibility tests when warranted?
- [ ] Reported source revision, fixture, runtime, and failure class?
- [ ] Redacted logs and artifacts per policy?
- [ ] Distinguished “minimal environment” from “security sandbox”?
- [ ] Tested on supported target shells/images/OSes?
- [ ] Documented untested targets without claiming full coverage?
- [ ] Cross-checked source, interpreter, env, CWD, and stdin before fixing local-PASS/CI-FAIL issues?
- [ ] Verified fixes on the exact CI job that previously failed?
- [ ] Recorded root causes and verification limits for maintainers?

## 84. References

Verify documentation **against the exact tool version, CI engine, and OS** before applying in real projects:

1. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): grammar, expansions, variables, exit status, shell behavior.
2. [POSIX `env`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/env.html): environment for command execution; verify implementation-supported options.
3. [POSIX `read`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/read.html): reading stdin and backslash/`IFS` handling.
4. [POSIX `printf`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/printf.html): controlled output formatting.
5. [GNU Coreutils `env`](https://www.gnu.org/software/coreutils/manual/html_node/env-invocation.html): `env -i` and assignment semantics on GNU implementations.
6. [GNU Bash Manual — Shell Parameters](https://www.gnu.org/software/bash/manual/html_node/Shell-Parameters.html): special parameters and environment.
7. [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html): pipeline status and `pipefail`.
8. [Python `subprocess`](https://docs.python.org/3/library/subprocess.html): `run`, `env`, `cwd`, `input`, `timeout`, captured output.
9. [Python `tempfile`](https://docs.python.org/3/library/tempfile.html): temporary workspaces and cleanup.
10. [Python `os`](https://docs.python.org/3/library/os.html): process environment, `os.environ`, filesystem context.
11. [PowerShell `about_Environment_Variables`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): scopes and inheritance.
12. [PowerShell `about_Pwsh`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh): version-specific process launch flags.
13. [Microsoft .NET `ProcessStartInfo`](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo): child arguments/environment/working directory.
14. [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): runners, jobs, steps, permissions, environment.
15. [GitHub Actions security hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions): token permissions, third-party actions, and untrusted inputs.
16. [GitLab CI YAML reference](https://docs.gitlab.com/ci/yaml/): jobs, images, stages, and scripts.
17. [GitLab CI/CD variables](https://docs.gitlab.com/ci/variables/): variable scopes and secrets.
18. [Dockerfile reference](https://docs.docker.com/reference/dockerfile/): image instructions, `ENV`, `WORKDIR`, `ENTRYPOINT`.
19. [Docker Compose environment variables](https://docs.docker.com/compose/how-tos/environment-variables/): variable interpolation and container environments.
20. [Kubernetes environment variables](https://kubernetes.io/docs/tasks/inject-data-application/define-environment-variable-container/): injected Pod variables.
21. [ShellCheck](https://www.shellcheck.net/): shell static checks; does not replace runtime tests.
22. [OpenSSF Scorecard](https://scorecard.dev/): reference for broader supply-chain checks; does not replace specific workflow verification.

**Document scope:** YAML workflows here are illustrative templates for learners' own sandboxes/repos and are not guaranteed to match every hosted runner, image tag, action version, or organization. POSIX examples use `/bin/sh`, `env -i`, and `LC_ALL=C` for small verification runs rather than claiming they fit every application. Native Windows requires corresponding process APIs and base variables. Any passing test applies strictly to the recorded target versions, fixtures, policies, and environments.

## 85. Summary

**Running the same task in a minimal environment and in CI is an exercise in verifying a program's true dependencies.** Start with a small, measurable contract: stdin input, `records=N` output, exit `0`, zero file writes. Execute the source with an explicit interpreter, then construct an allowlisted child environment via `env -i` on supporting targets or via process APIs with explicit `env`/`cwd`. Keep `HOME`/configs isolated, pin locales when needed, and avoid copying personal environments or secrets. Verify stdout/stderr and exit status; check exact bytes instead of command substitution when newlines matter.

In CI, the goal is not recreating a laptop terminal, but **declaring the origin of every dependency**: source revision, runner/image, interpreter, tools, test fixtures, permissions, CWD, and environment. Quality gates must fail on missing tools, wrong source, mismatched output, nonzero child exits, or timeouts. On Windows/PowerShell, pick platform-appropriate adapters under the same contract instead of assuming POSIX `env -i` works natively everywhere. Containers stabilize userland without automatically blocking network, secret, or filesystem access.

When local PASSes and CI FAILs, measure the **exact child and context** before fixing anything: executable/version, environment allowlist, CWD, stdin, source file, outputs, and errors. A good test lets anyone reproduce failures on dummy data with identical results; a good fix is proven by **re-running the exact failing CI job cleanly**, not by opening a fresh terminal or tweaking `PATH` on intuition. That foundation keeps shell automation reliable, transparent, and maintainable across environments.
