# Keeping Behavior Consistent Across Reruns

> **Chapter:** Automation
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment through the shell, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, testable task automation.

A job fetches data and builds a report successfully in the morning. In the afternoon, an operator re-runs it after failing to see a confirmation log; the second run creates a duplicate report, doubles rows in the summary file, or overwrites manually updated results. In another scenario, the first run halts mid-write, and the next run sees the file exists and declares "already done" even though only half the content was written. When a scheduler auto-retries or two pipelines touch the same object, bugs grow even harder to spot.

**A sound automation workflow must define an explicit contract for reruns.** In many problems, the right property is *idempotence*: executing the same operation multiple times leaves the target state unchanged beyond the result of one successful run. Alongside this sit *repeatability* and *determinism*: using the same inputs, tool versions, working directory, environment, and preconditions to yield consistent results. These properties do not mean "every run prints identical log line counts" or "no file is ever written again".

This lesson examines how to structure Bash/POSIX shell, CMD, and PowerShell scripts for **intentional, safe, verifiable reruns**, even when the prior run failed. The focus is state boundaries, pre-mutation checks, staging temp files before publishing, exit-code handling, concurrency limits, avoiding blind retries, and writing tests that prove stability. Hands-on examples operate solely within **learner-owned test directories**; they require no `sudo`, modify no system files, and never advise deleting production data for testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish repeatable, idempotent, deterministic, reentrant, and atomic.
2. Describe input states, desired states, and script side effects.
3. Write a *rerun contract*: when to skip, update, retry, fail, or require manual intervention.
4. Recognize operations that are normally idempotent—such as `mkdir -p`—within their contextual limits.
5. Explain why `>>`/append or `echo >> ~/.profile` can introduce duplicate entries.
6. Avoid treating "file exists" as sole proof a task completed.
7. Verify content, checksums, metadata, or manifests before skipping.
8. Design file output via temp files and controlled rename/replace operations.
9. Understand atomicity limits of renames, filesystems, and crash durability.
10. Distinguish concurrency locks from rerun state checks.
11. Use `flock` on Linux where supported; understand portability limits.
12. Use `mkdir` locks intentionally without blindly deleting "stale" locks.
13. Avoid time-of-check-to-time-of-use (TOCTOU) bugs.
14. Capture exit codes accurately around logging, cleanup, pipelines, and retries.
15. Use trap cleanup without masking the original error in the shell.
16. Understand why `set -e`, `pipefail`, and `ERR` traps are not complete transaction models.
17. Use PowerShell `try`/`catch`/`finally` and `-ErrorAction Stop` with accurate semantics.
18. Write state-checked create/update logic in CMD/batch.
19. Distinguish `robocopy` ExitCodes from zero-only conventions.
20. Manage `PATH`, `HOME`, `LANG`, `TZ`, `umask`, `cwd`, and external tools.
21. Choose retry/backoff per error type without infinitely looping side-effecting tasks.
22. Understand idempotency keys in API calls and the limits of "exactly once".
23. Test run 1, run 2, mid-run failures, and two parallel runs.
24. Design observability and auditing without altering business outcomes.
25. Write a checklist before putting a recurring script into cron, Task Scheduler, or CI.

## 2. Opening Scenario: Duplicated Report Files

Suppose a script needs to write a summary line to a file:

```sh
printf '%s\n' 'daily-total=42' >> summary.txt
```

Run twice, the file becomes:

```text
daily-total=42
daily-total=42
```

If the business requirement is **a single snapshot**, appending is wrong. Yet if the requirement is an **event log** where each run genuinely produces a new event, appending may be right. Thus "safe to re-run" **cannot be deduced from shell syntax alone**.

### Questions to Ask First

- Is the target object a *snapshot*, *set*, *queue*, or *event log*?
- May a job with the same ID create multiple records?
- If the previous run completed partially, should the next run resume, overwrite, or fail?
- Does the task mutate state outside the filesystem?
- Who or what else can execute the same job concurrently?

Idempotent design starts from the **business contract**, not a trick wrapping an `if` around a command.

## 3. What Is Idempotence?

Let `F` be an operation on system state `S`. Conceptually, idempotence requires:

\[
F(F(S)) = F(S)
\]

meaning applying the operation a second time to the first run's outcome causes no change to the **meaningful observable state**.

Example:

```text
Requirement: ensure directory /srv/app/cache exists.
After run 1: directory exists.
After run 2: directory still exists, no duplicate directory created.
```

In practice, however, attributes like permissions, ownership, content, and behavior when the path is already a file or symlink also matter. `mkdir -p` is idempotent **with respect to directory existence** under appropriate conditions, not proof that an entire workflow is idempotent.

### Distinguish "Business State" From Logs

A script can print `already up to date` on every run and remain idempotent regarding its target data. Yet if audit events or billing records count as business state, every emitted event is a **side effect** needing its own controls.

## 4. Repeatable, Deterministic, Idempotent, and Atomic Differ

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Repeatable** | Can it be re-run intentionally and verified? | Rerun the same job ID after an error. |
| **Deterministic** | Do identical inputs and pinned environments yield predictable results? | Sorting inputs with a fixed locale. |
| **Idempotent** | Does repeating leave the target state identical to one success? | Upserting by a stable key. |
| **Atomic** | Can others observe a half-finished intermediate state? | Publishing a file via same-filesystem rename. |
| **Reentrant** | Can it be re-invoked/concurrent without corrupting shared state? | Each job has isolated workspace and locks. |
| **Crash-safe** | After power loss/process kill, can state recover per contract? | Temp files and designed recovery steps. |

**Not interchangeable:** An operation can be idempotent when run sequentially yet still race when two processes run concurrently. A rename can be atomic at entry replacement without turning a multi-file workflow into a transaction.

## 5. Control Flow Diagram of a Repeatable Task

```mermaid
flowchart TD
    A["Receive job ID and inputs"] --> B["Verify inputs, cwd, env, tool versions"]
    B --> C["Determine key and desired state"]
    C --> D{"Target state meets contract?"}
    D -->|Already met| E["Verified skip\nclear status"]
    D -->|Not yet met| F["Synchronize access / acquire lock as needed"]
    F --> G["Build temporary output in controlled area"]
    G --> H{"Validation passed?"}
    H -->|No| I["Preserve old target\ncontrolled cleanup\nreturn error"]
    H -->|Yes| J["Controlled commit / publish"]
    J --> K["Verify post-conditions\nmark completed"]
    K --> L["Collect status, logs, release lock"]
    E --> L
    I --> L
```

In real workflows, state can change between check and commit; hence **locks, transactions, compare-and-swap, or server-side mechanisms** must match the resource type. The diagram illustrates the mental model and does not guarantee concurrency safety by itself.

## 6. Start From a "Before" and "After" Contract

Before writing a shell script, draft a table:

| Component | Before Run | After Successful Run |
| --- | --- | --- |
| Input | JSON file supplied and validly formatted. | Unchanged. |
| Output | May be absent or an older version. | Contains report matching the input version. |
| Metadata | Job ID, input checksum. | Manifest matches the published version. |
| Logs | May contain prior attempts. | Records current attempt info, zero secrets. |
| Temp | May contain old temp files from other jobs. | Exposes no temp files as complete output. |
| Exit code | Undefined. | `0` if post-conditions hold; nonzero otherwise. |

Without **verifiable post-conditions**, scripts merely guess success from "the command ran".

### Add a Failure Contract

Specify clearly: prior state is preserved, temp files may be cleaned, errors are returned, and subsequent runs can regenerate outputs from the original inputs. If irreversible external side effects exist, include an idempotency key or compensation logic.

## 7. Classify Side Effects

A job can create side effects in many places:

1. **Filesystem:** create/delete/write/rename files, change permissions.
2. **Process state:** alter `PATH`, `cwd`, `umask`, shell variables.
3. **Network:** API calls, sending emails, pushing artifacts.
4. **Database:** inserts, updates, increments.
5. **Infrastructure:** starting services, deploying versions, changing firewall rules.
6. **Observability:** writing logs, emitting metrics, creating audit events.
7. **External tools:** a CLI may spawn caches, locks, or daemons of its own.

Writing a snapshot file may be idempotent while **sending an email** right afterward is not. Retrying the whole job can resend the email even though the report didn't change.

**Inspect all side effects**, not just the primary output file.

## 8. Design Desired State Rather Than Unconditional Command Sequences

Two contrasting mindsets:

```text
Imperative: on each run, append a new line to config.
Desired state: ensure config contains the exact required setting once.
```

Pattern prone to duplication:

```sh
printf '%s\n' 'APP_MODE=production' >> app.env
```

Conceptually better pattern:

```text
1. Read current configuration.
2. Parse in proper format and check permissions.
3. Build new configuration from trusted source.
4. Compare with desired state.
5. If different, write new version safely; if identical, leave untouched.
```

For structured data, prefer an **official parser/serializer** over `grep` plus line appending. Substring checks easily misfire on comments, formatting, or duplicate keys.

## 9. `mkdir -p`: Useful Yet Limited

In POSIX shell:

```sh
mkdir -p "$workdir"
```

Normally safe to re-run when `$workdir` already exists as a directory with suitable permissions for the caller.

### Details Not to Ignore

- If the path is already a **regular file**, the command can fail.
- An existing directory may lack your expected **owner/mode/ACLs**.
- The path might contain symlinks.
- Mid-creation can hit permissions errors or read-only filesystems.
- If `$workdir` is empty or outside allowed roots, the script may act on the wrong place.
- In multi-user environments, check who can alter parent directories.

**Idempotent does not mean silently ignoring all errors.** After `mkdir -p`, check post-conditions such as `[ -d "$workdir" ]` and verify ownership/modes when part of the contract.

## 10. Existence Checks Do Not Confirm Completion

An unreliable pattern:

```sh
if [ -e "$output" ]; then
    printf 'Already done\n'
    exit 0
fi
```

Suppose the previous run wrote 30% of the file before the process was killed: the file exists yet is **corrupt**.

### What Should Be Verified?

Depending on the task:

- Does the file have the right type and reasonable size?
- Does the JSON/CSV parse cleanly?
- Are schema/version compatible?
- Do checksums or content hashes match the expected input?
- Does the manifest record the right job ID, input version, and output generation?
- Is there evidence the output was **committed**, not a temp file mid-write?
- Were external side-effect steps confirmed?

Never treat a self-created non-atomic marker file as "proof" if the marker could be written **before** real data finished.

## 11. Skip, Update, Retry, Fail, and Manual Recovery

A workflow should distinguish five decisions:

| Decision | When Appropriate | Return Status |
| --- | --- | --- |
| **Skip** | Post-conditions already satisfied and input version matches. | Success, noting reason "unchanged". |
| **Update** | New input or output does not yet meet contract. | Run controlled commit workflow. |
| **Retry** | Transient error and operation permits retries. | Bounded attempts/time limits. |
| **Fail** | Corrupt input, missing permissions, policy error, or non-recoverable failure. | Nonzero + diagnostics. |
| **Manual recovery** | Cannot determine whether an external side effect occurred. | Halt, require reconciliation instead of guessing. |

A "stable" script need not return `0` on every run. **Returning nonzero cleanly when the contract is unmet** helps schedulers/CI make the right decision.

## 12. Avoid Depending on Current Working Directory

A script invoked from:

```text
Terminal: /home/dev/project
Cron:     /home/dev
CI:       /workspace/job-42
Service:  /
```

can resolve `./config.json` to four completely different files.

### Mitigations

- Specify input/output paths explicitly via arguments or config.
- For files bundled with the script, locate the **script directory** using the active shell/OS mechanism.
- For workspace files, require callers to supply `cwd`/workspace.
- Quote paths containing spaces.
- Avoid unconditional `cd` without restoring when a script is sourced.
- Log workspace per redaction rules for troubleshooting.

**Never assume the rerun environment matches a development terminal session.**

## 13. PATH and Executable Versions Are Part of the Inputs

Two runs invoking:

```sh
python --version
java -version
git --version
```

can resolve through PATH to **different executables** if profiles, shims, or container images change.

### Contract Items to Document

- Which tools and versions are allowed?
- Command names or absolute executable paths?
- Are version-manager shims involved?
- Where does `PATH` come from?
- Are aliases/functions present in interactive shells yet missing in non-interactive shells?
- Are shell caches (`hash`) or symlink alternatives involved?
- Does the tool read configs from HOME or cwd?

When output depends on versions, pinning executables/container images and verifying `--version` matters far more than merely checking PATH contains a directory.

## 14. Environment and Locale Alter Results

Variables:

```text
LANG
LC_ALL
LC_COLLATE
TZ
HOME
PATH
TMPDIR
JAVA_HOME
PYTHONPATH
NODE_OPTIONS
```

can change how tools sort text, parse numbers/dates, read configs, select runtimes, or store temp files.

Example:

```sh
LC_ALL=C sort input.txt > output.txt
```

gives deterministic byte-order sorting under locale `C`, yet should be chosen only when the **product specification** wants that ordering. If a report needs human-language collation, forcing `C` breaks business logic.

### Pinning Inputs Means What?

For determinism, saving input file contents is not enough; declare **locale, timezone, encoding, and tool versions** whenever they affect output.

## 15. Do Not Rely on Arbitrary Filesystem Ordering

Listing files via globs, `find`, `Get-ChildItem`, directory iterator APIs, or object enumeration **is not guaranteed to return identical order** across filesystems and runtimes.

If a job builds output by concatenating files, enforce deterministic ordering:

```sh
find "$input_dir" -type f -print
```

does not guarantee desired sort order by itself.

### When Data Uses Normal Filenames

```sh
find "$input_dir" -type f -print | LC_ALL=C sort
```

sorts text lines, yet filenames containing newlines break **line-based** protocols. For arbitrary Unix filenames, use **NUL-delimited** pipelines or filesystem APIs depending on tool support. Never assume a simple `sort` handles all possible filenames.

## 16. Time and Randomness Are Hidden Inputs

Two runs of:

```sh
date
```

produce different outputs because the clock advances. Generating random UUIDs or fresh temp filenames also changes outputs.

**That alone does not make a job wrong.** Distinguish:

- **Business output:** does it need to be stable for given inputs?
- **Run metadata:** run IDs, timestamps, and temp names may vary.
- **Idempotency key:** must stay constant for **the same business request**.
- **Generated timestamp:** if it is business data, determine the authoritative time; if metadata only, never use timestamps for deduplication.

Never generate a fresh random idempotency key **on each retry of the same operation**, or the server will treat them as distinct requests.

## 17. Umask and File Permissions on Reruns

One run under `umask 022` creates `0644` files; another under `umask 077` creates `0600`. If an older file already exists, overwriting in place may **preserve the old mode**, whereas creating a fresh file yields a different mode.

### Contract Details to Check

- Must output files be owner-readable only?
- Which group may access them?
- Does the parent directory have setgid or default ACLs?
- Under which UID/GID does the job run?
- Are temp files created with overly broad permissions?
- Does rename/replace alter output owner/mode/ACLs?

**Identical file content does not mean identical security posture.** Never use `chmod 777` to patch rerun errors; enforce identity and permissions explicitly.

## 18. Avoid Unkeyed Appends

Non-idempotent example when repeated:

```sh
printf '%s\n' 'export TOOL_HOME=/opt/tool' >> "$HOME/.profile"
```

Every run adds another line. A common "fix" is `grep`ping a substring before appending, yet:

- The line may already appear inside a comment.
- A similar variable name may exist on another line.
- Quoting/escaping may vary.
- A race exists between check and append.
- The profile file may be managed by another tool.

### Sustainable Alternatives

- Isolate automation-owned config into a **dedicated file**.
- Use explicitly managed include/source syntax when appropriate.
- Manage an **identifier-delimited block**, using proper parsers or config tools.
- Perform controlled full replacement rather than blind appending.
- Do not modify a user's profile at all if automation only needs environment variables in a single process.

## 19. Do Not Use `grep -q` Then Append as a Transaction

Race-prone pattern:

```sh
if ! grep -q '^APP_MODE=production$' "$config"; then
    printf '%s\n' 'APP_MODE=production' >> "$config"
fi
```

Two processes can both see "not present" and both append. Moreover, `! grep` conflates **status 1 (not found)** with **status 2 (read/regex error)**. Finding one matching line also fails to ensure no conflicting line exists elsewhere in the config.

### Takeaways

- Checking beforehand is not a lock.
- Check-command exit codes must be classified.
- Do not edit structured configs via raw appends when uniqueness is required.
- When concurrent writers exist, use locks, transactions, or atomic compare-and-swap on the backing store.

## 20. Even "Overwrite" Is Not Idempotent in Every Sense

A script writes:

```sh
printf '%s\n' 'result=42' > report.txt
```

Two runs produce identical **content** under stable inputs, yet:

- `mtime` changes every time.
- Owner/mode can change if deleted and recreated.
- Consumers can briefly observe an empty file during truncation.
- If killed mid-write, the file can remain half-written.
- Backup/sync watchers may trigger on every rewrite.
- Pre-existing files may hold manual edits worth protecting.

Thus define **which state properties must stay stable** and **how output is published**. When `mtime`, content, and atomic visibility matter, use conditional compare-then-publish instead of unconditional overwrites.

## 21. Write a Temporary File Before Publishing

A commonly effective model:

```text
1. Derive final output path from job ID, not arbitrary dynamic paths.
2. Create temp file inside a job-owned directory.
3. Write full content to temp file.
4. Validate content, status, and checksums.
5. If current output already matches, leave it untouched.
6. If replacement is needed, publish via appropriate rename/replace.
7. After commit, verify post-conditions.
8. Clean up temp and return exit status.
```

### Why Temp on the Same Filesystem?

A file **rename** within the same filesystem generally provides atomicity at **entry replacement**; moving across filesystems can turn into copy + delete and lose that property.

**Never equate atomic rename with crash durability.** Surviving power loss may require `fsync` on both file data and parent directory plus compatible storage protocols. Shell `mv` does not automatically guarantee all of this across every OS/filesystem.

## 22. Distinguish Create-Only From Replace-Existing

Two distinct problems:

- **Create-only:** if final output does not exist, publish a new result; if it exists, never overwrite.
- **Replace:** if output exists, swap in the validated new generation.

Default `mv` can overwrite existing outputs depending on OS/options. Checking `if [ ! -e "$output" ]` before `mv` **does not eliminate races** with another process creating the file in between.

### Solutions by Requirement

- Create-only under contention: use **exclusive-create** APIs or transactions, not test-then-write.
- Replace: use platform-appropriate atomic replace with backup/rollback when needed.
- Multi-file transactions: single-file renames do not bundle multiple files into one atomic unit.
- Remote storage: read the server/object-store/DB contract rather than assuming local POSIX rename semantics.

## 23. POSIX Shell: Idempotent Output Example in a Private Lab

This example **operates strictly inside a learner-created temp directory**, touching no production files. Uses `mktemp` and `cmp` where available on Unix-like systems:

```sh
#!/bin/sh
set -eu
umask 077

lab=$(mktemp -d "${TMPDIR:-/tmp}/stable-run.XXXXXXXX") || exit 1
printf 'LAB_DIR=%s\n' "$lab"

output="$lab/report.txt"
candidate="$lab/candidate.txt"

make_report() {
    printf '%s\n' 'report-version=1' 'count=42'
}

make_report > "$candidate"

if [ -f "$output" ] && cmp -s "$candidate" "$output"; then
    printf 'UNCHANGED\n'
else
    mv -- "$candidate" "$output"
    printf 'PUBLISHED\n'
fi

if [ -f "$candidate" ]; then
    printf 'Candidate remained; inspect before cleanup\n' >&2
fi

printf 'Output:\n'
cat -- "$output"
```

### Limitations and Purpose

- This example creates a **new directory** each time to illustrate `mktemp`; to test rerunning **against the same state**, reuse the **same lab directory** or pick a fixed learner-owned lab path. Creating a new lab each run does not test rerunning on the same target.
- `mv --` and `cat --` are not guaranteed options on every Unix; GNU/BSD generally support them. Adjust for the target platform.
- This illustrates sequential execution and is **not concurrency-safe** if multiple processes write the same output.
- The candidate path is fixed inside the private directory; concurrent jobs need unique temp names and synchronization.
- `cmp -s` returns nonzero for both differing contents and read errors; strict scripts must classify exit codes.
- Omits auto-cleanup `trap` so learners can inspect the lab; delete only the exact path you created safely.
- File writes here do not guarantee power-loss durability.

**The goal is recognizing the commit steps**, not providing a drop-in production template.

## 24. Lab Rerunning in the Same Directory

To observe run 1 vs. run 2, create **one** learner-owned lab directory and reuse its path:

```sh
lab=$(mktemp -d "${TMPDIR:-/tmp}/rerun-check.XXXXXXXX") || exit 1
printf 'Use this LAB for both runs: %s\n' "$lab"
```

Then run **the same logic** twice inside `$lab`:

```sh
output="$lab/status.txt"
temp="$lab/status.new"

printf '%s\n' 'version=1' 'ready=true' > "$temp"

if [ -f "$output" ]; then
    if cmp -s "$output" "$temp"; then
        printf 'UNCHANGED\n'
    else
        mv "$temp" "$output"
        printf 'UPDATED\n'
    fi
else
    mv "$temp" "$output"
    printf 'CREATED\n'
fi
```

### Reading Results Properly

- Run 1: expects `CREATED`.
- Run 2: expects `UNCHANGED` when output wasn't altered and no I/O errors occurred.
- `$temp` remains on disk after run 2, so **explicit cleanup** or unique temp naming is needed; skipping the output update does not complete housekeeping.
- Do not run two copies concurrently and assume concurrency safety.
- Fixed temp names inside a private lab are valid only for **single-writer** learning exercises.

Production workflows need unique temp naming, error branches, locking, and complete cleanup.

## 25. The `cmp` Utility: Separating Differences From Errors

On many POSIX/GNU systems, `cmp` returns:

- `0`: files are identical.
- `1`: files differ.
- `2` (or other nonzero per implementation): an error occurred.

Pattern:

```sh
if cmp -s "$candidate" "$output"; then
    printf 'Same content\n'
else
    rc=$?
    case "$rc" in
        1) printf 'Different content\n' ;;
        *) printf 'Cannot compare files (rc=%s)\n' "$rc" >&2; exit "$rc" ;;
    esac
fi
```

Assuming **both files exist**, this distinguishes outcomes cleanly. Never write `if ! cmp ...; then rc=$?` expecting `rc` to preserve `cmp`'s error code, since `!` inverts exit status in the `then` branch.

**Important:** A successful comparison is not a lock. Inputs can still change before publish.

## 26. Leaving Valid Output Untouched

Suppose `report.txt` already holds valid contents. Not rewriting the file on rerun brings real benefits:

- Preserves `mtime` unnecessarily changing.
- Avoids triggering redundant watchers/backups.
- Avoids spurious history diffs.
- Avoids unintended inode/mode/owner shifts.
- Reduces I/O and consumer contention.

Yet if **file permissions are wrong** per contract, "identical content" is insufficient to skip. Desired state may encompass `mode`, `owner`, `group`, ACLs, and checksums.

**Rule:** Compare every state property required by the contract, not merely one convenient indicator.

## 27. Atomicity Does Not Fully Solve Concurrency

Two processes A and B:

```text
A: reads old output version
B: reads old output version
A: prepares output A
B: prepares output B
A: renames output A to final
B: renames output B to final
```

Each rename may be atomic for **visibility**, yet the final file belongs to B while A reports success even though B immediately overwrote it. When inputs differ, this is a *lost update* bug.

### Depends on the Problem

- If all processes build identical content for **the same version**, duplicates may be harmless yet wasteful.
- To serialize writers, use locks.
- To detect competing updates, use version/checksum + conditional writes or transactions.
- With DBs/object stores, leverage CAS/ETag/unique constraints rather than local file locks.
- Avoid coarse system-wide locks when locking **by job key** suffices.

## 28. Locks Differ From Completion Markers

Two state categories:

| Type | Meaning | Lifetime |
| --- | --- | --- |
| **Lock** | A process currently holds exclusive mutation rights. | Critical section only; must be released. |
| **Completion marker** | A version of the work satisfied post-conditions. | Can persist across multiple runs. |

A `.lock` file **is not a safe lock** if written via:

```sh
[ ! -e .lock ] && touch .lock
```

because a race sits between the two commands. Likewise, seeing `.done` does not prove results remain valid if inputs or outputs changed afterward.

**Never use a completion marker as a lock, and never treat a leftover lock as proof of completion.**

## 29. `flock` on Linux: Locking via File Descriptors

On systems with util-linux `flock`, a typical pattern is:

```sh
flock -n /path/to/job.lock command args
```

or in Bash/Linux:

```bash
exec 9>"$lock_file"
if ! flock -n 9; then
    printf 'Another instance is running\n' >&2
    exit 75
fi

# Critical section: read state then update.
```

**The lock path must reside in a controlled directory**; never take paths from untrusted inputs. `exec 9>` can create the lock file and alter metadata; review that in your design.

### Limitations

- `flock` is not a mandatory POSIX tool present on every Unix-like OS.
- Lock semantics on network filesystems depend on protocol/mount options.
- All writers must **cooperate using the same locking mechanism**.
- The lock attaches to the open file description/file descriptor, not "file existence".
- Crash behavior, fork/exec inheritance, and FD lifetimes depend on the runtime.
- Locks do not automatically make file commits atomic or API calls transactional.

**Do not rely on `flock` if competing writers bypass the lock protocol.**

## 30. Locking With `mkdir`: Contended Directory Creation

On filesystems with atomic directory creation semantics, two processes calling:

```sh
mkdir -- "$lock_dir"
```

on the same pathname let only **one** process succeed in creating the new directory. This differs from checking `test -d` before `mkdir`.

### Must Still Design Release and Stale States

- The lock directory must live in an owned/controlled area.
- After crashes, the directory can remain on disk.
- Never auto-delete locks after a timeout unless certain the owner stopped; the other job might still be running.
- Avoid deleting another process's lock during recovery.
- Verify real semantics on NFS/object storage.
- Never use unvalidated dynamic inputs in the path.

A simple lab illustrates **acquire success/fail**, while production needs explicit ownership tokens/protocols and recovery.

## 31. Never Delete "Stale" Locks Simply Because an Old PID Is Gone

Some scripts write a PID into a lock file and delete the lock if that PID doesn't exist. The flaws:

- The OS can reuse PIDs.
- Another process holding that PID may not be the original owner.
- Checking the PID and deleting the lock has a race window.
- On shared storage, the lock may belong to another host.
- Clock skew breaks timestamp-based timeouts.
- The lock file might be an older artifact used by a different mechanism.

### Better Mindset

- Use OS/runtime-native locking primitives whenever possible.
- For distributed leases, use storage supporting **leases/conditional updates**.
- Record token/owner metadata for diagnostics without treating PID text as an absolute lock.
- Document manual recovery procedures for uncertain states.

**Never run `rm -rf "$lock_dir"` based solely on timestamp guesses.**

## 32. Never Use `sleep 1` to "Wait for Data to Settle"

A job might do:

```sh
some-producer &
sleep 1
read-the-result
```

This depends on machine speed, load, and OS scheduling. Fast machines may pass while slower CI runners break.

### Replace With Explicit Conditions

- Wait for the producer process to exit via `wait`.
- Wait for a protocol-defined **readiness condition**.
- Use bounded timeouts and distinguish failure modes.
- Verify the file has been **committed**, not merely created.
- Where APIs/events exist, use them instead of arbitrary polling.

**Elapsed time is never proof of completion.**

## 33. Child Processes and `wait` in Bash

Example:

```bash
#!/usr/bin/env bash
set -u

some_tool --check &
child_pid=$!

if wait "$child_pid"; then
    printf 'Child completed successfully\n'
else
    child_rc=$?
    printf 'Child failed with rc=%s\n' "$child_rc" >&2
    exit "$child_rc"
fi
```

This is a status-handling pattern; `some_tool` is a placeholder.

### Key Points

- `$!` captures the PID/job ID per shell rules after background launch.
- `wait` retrieves the child's exit status in context.
- Waiting for a file to appear **does not replace** collecting the exit code.
- If the producer spawns grandchild processes and exits, waiting on the direct child does not guarantee grandchildren finished.
- With multiple children, track each status or use a proper supervisor/collection mechanism.

Reruns should start only once the producer's state is verified per contract.

## 34. Cleanup Must Preserve Exit Status

A script creating temp files and cleaning up can encounter:

```sh
work_command
cleanup_command
```

If `cleanup_command` succeeds, the final status can look like `0` even though `work_command` failed; if cleanup fails, it can also mask the original error.

### Explicit POSIX Shell Pattern

```sh
#!/bin/sh
set -u

work_rc=0

if do_work; then
    work_rc=0
else
    work_rc=$?
fi

if do_cleanup; then
    cleanup_rc=0
else
    cleanup_rc=$?
fi

if [ "$work_rc" -ne 0 ]; then
    exit "$work_rc"
fi

exit "$cleanup_rc"
```

`do_work`/`do_cleanup` are **hypothetical functions** to be defined in a real script. Exit-code precedence is a business choice: here work failures take priority, while cleanup failures are returned if work succeeded.

**Never run `! do_work` and read `$?` expecting the original status.** Always capture status at the exact measurement point.

## 35. `trap` Helps Clean Temp Files Yet Does Not Turn Workflows Into Transactions

In POSIX shell:

```sh
#!/bin/sh
set -u
temp_file=''

cleanup() {
    rc=$?

    trap - 0

    if [ -n "$temp_file" ] && [ -f "$temp_file" ]; then
        rm -f -- "$temp_file"
    fi

    exit "$rc"
}

trap 'cleanup' 0

# Temp writing and publishing steps go here.
```

### Pattern Limitations

- `rm --` works on GNU/BSD but is not universal POSIX syntax; verify on target systems.
- `temp_file` must be created and bound inside a trusted directory; never accept arbitrary user paths.
- `EXIT`/`0` traps do not run on `SIGKILL`, power loss, or kernel crashes.
- Never delete an already-published path just because the temp variable was not cleared.
- If cleanup logs messages, ensure `exit "$rc"` still preserves the business error.
- INT/TERM signal traps need separate handling to reflect signal exit conventions.

**Traps support housekeeping; they do not replace atomic commits, recovery, or durability.**

## 36. Be Cautious With `set -e`

Many scripts start with:

```sh
set -e
```

assuming all errors are handled. However, `errexit` has exceptions in `if`, `while`, `&&`, `||`, pipelines, subshells, functions, and other contexts; details vary across shells.

Unsuitable pattern:

```sh
set -e
do_work
rc=$?
```

If `do_work` fails in a context where `set -e` triggers, the shell may **exit before assigning `rc`**.

### When Exact Handling Is Required

```sh
if do_work; then
    rc=0
else
    rc=$?
fi
```

The `if` pattern captures status cleanly even under `set -e`, though `do_work` must still handle internal errors according to its context. Never treat `set -e` as a replacement for designing every failure path.

## 37. `pipefail` and Mid-Pipeline Failures

In default POSIX shell:

```sh
producer | transform | consumer
```

pipeline exit status normally reflects **the last command**, revealing nothing about whether `producer` or `transform` failed.

Bash and some other shells support:

```bash
set -o pipefail
```

to change pipeline exit-status rules. Yet **`pipefail` is not universally portable POSIX** across every `/bin/sh`.

### When Precision Matters

- Run stages individually with controlled intermediate temp files.
- Collect each process's exit status via shell/runtime mechanisms.
- In Bash, understand `PIPESTATUS` and `pipefail` in exact context.
- Never let `tee`, `echo`, `cat`, or loggers mask work exit statuses.
- Validate produced outputs as well, not just exit code `0`.

A pipeline can exit `0` from its final stage while producing incomplete output because the first stage failed.

## 38. Do Not Treat `tee` as Proof of Success

Example:

```sh
important_command | tee run.log
```

Without `pipefail`, the pipeline can report `tee`'s status rather than `important_command`'s.

### Platform-Specific Mitigation

In Bash:

```bash
set -o pipefail
important_command | tee run.log
rc=$?
```

Here `$?` is the **pipeline status under `pipefail`**, not an array of every individual command's code; if you need to distinguish stages, capture per-stage statuses immediately.

**Never add redirection/logging and assume CI still sees errors accurately.** Re-test error propagation after any I/O change.

## 39. Retries Must Depend on Error Type

Not every failure should be retried:

| Error | Usual Action |
| --- | --- |
| Transient network timeout | Retryable with backoff and idempotency. |
| HTTP 429 / rate limit | Honor `Retry-After` or approved policy. |
| HTTP 400 / invalid input | Fail clearly; do not retry the same bad input forever. |
| Missing file from wrong path | Fix contract/path; do not sleep and blindly retry. |
| Permission denied | Fix identity/ACLs; do not auto-sudo. |
| Output already exists with right version | Verified skip; do not retry writes. |
| External side effect with uncertain commit | Reconcile via key/server state before retrying. |
| Disk full / read-only filesystem | Fail/alert; do not loop writes endlessly. |

Unbounded retries can overload services, trigger duplicate requests, or inflate costs.

## 40. Bounded Backoff, Never Busy Loops

A retry loop should include:

- Maximum attempt cap.
- Increasing/reasonable delay intervals.
- Optional jitter to avoid synchronized retry storms.
- Overall deadline.
- Retryable error classification.
- Preserving **the same idempotency key** across retries of the same request.
- Logging attempt numbers and final outcomes.

### Conceptual Example

```text
Attempt 1 → transient connection error
Wait per policy
Attempt 2 → transient connection error
Wait per policy
Attempt 3 → succeeded
→ verify post-conditions, finish
```

Never write unbounded `while true; do ...; done` loops around side-effecting operations. **Backoff manages load; it does not prevent duplicates.**

## 41. At-Least-Once and Exactly-Once

Many schedulers, queue consumers, and webhooks provide **at-least-once delivery**: a job or event may be delivered multiple times, especially when acknowledgments drop.

Example:

```text
Client sends update request.
Server processes successfully.
Response is lost on the network.
Client retries the exact same request.
```

The client **cannot infer from a timeout that the server never executed the request**.

### Consequences

- Side-effecting requests need stable identifying keys or transactions.
- End-to-end "exactly once" is hard; it is usually achieved as **at-least-once + idempotent effect / deduplication** within a defined data scope.
- Never generate a new ID on every retry of the same logical operation.
- Never confuse **message delivery** with **business effect**.
- Define behavior when the same key arrives with a different payload.

For payment, notification, or provisioning APIs, use the service's official idempotency mechanism whenever supported.

## 42. Idempotency Keys and Input Fingerprints

A key can bind together:

```text
job-type + tenant-id + business-period + input-version
```

Conceptual example:

```text
monthly-report:tenant-42:2026-11:dataset-v3
```

On retries of the same job, **keep the key**. If input genuinely advances to v4, that is a new logical operation.

### Avoid Arbitrary Keys

- Never build keys purely from the current timestamp.
- Never concatenate uncanonicalized/unvalidated user input.
- Keys must be collision-free within the defined task scope.
- Define retention and lifecycle for deduplication records.
- When a server sees the same key with a different payload, reject or follow an explicit contract.
- In multi-tenant systems, namespace keys by authorization scope.

**Content hashes** can help, though they cannot replace business identity when two distinct operations legitimately carry identical payloads.

## 43. Databases: Upserts and Unique Constraints

A database-writing task might use:

```text
INSERT event WHERE key unique
```

or a conditional upsert per the database API.

### Why Better Than Check-Then-Insert?

Two processes can both check "not present" and then both attempt to insert. **Database unique constraints or transactions** arbitrate contention under server-enforced rules.

Conceptual example:

```text
Unique key: (tenant_id, report_period, input_version)
Repeated insert: database rejects duplicate or returns existing row
```

Yet an upsert **is not automatically idempotent** if its update branch runs:

```text
counter = counter + 1
```

or always bumps `updated_at=now()`, altering meaningful business state.

Inspect the entire mutation logic, not just the keyword "upsert".

## 44. Email or Webhook Side Effects

A workflow:

```text
1. Generate report.
2. Send report email.
3. Write "done" marker.
```

If the email goes out and the process crashes before step 3, a rerun can **send the email again**.

### Right Design Approach

- Store state keyed by job ID and version.
- Use an outbox pattern or transactional queue suited to the architecture.
- If the external provider supports idempotency keys, follow its contract.
- If not, design for at-least-once delivery and downstream deduplication.
- Distinguish **send requested**, **accepted by provider**, and **received by recipient**.
- Never write a "sent" marker before policy-defined post-conditions are confirmed.

Never claim "exactly once" solely because a `.sent` file sits next to the script.

## 45. Artifacts and Checksums: Do Not Trust Filenames Alone

A build produces:

```text
dist/app.tar.gz
```

and skips if the file already exists. When source code changes, the output keeps the same filename yet holds stale contents.

### Tie Outputs to Inputs

- Source revision/tag.
- Config version.
- Toolchain/container image digest.
- Dependency lockfile.
- Build options.
- Input content hash.
- Output artifact hash.

A manifest can store a **fingerprint** proving the output matches the target input version. However, the manifest must update **atomically with commit logic**; writing it before the artifact lets crashes leave lying markers.

**"latest" is not a cache key** when the environment cannot tell which "latest" it refers to.

## 46. Reproducible Builds and Byte-for-Byte Repeatability

Two builds from the same source can yield different archive bytes due to:

- File entry timestamps.
- File traversal ordering.
- Owner/group metadata.
- Random build IDs.
- Embedded absolute source paths.
- Toolchain/dependency versions.
- Locale/timezone.
- Nondeterministic parallel execution.

### Design Practices

- Pin toolchains and dependencies.
- Stabilize sort order.
- Normalize timestamps/metadata where supported by the archive format.
- Omit personal paths from artifacts when unnecessary.
- Enable build flags supporting reproducible output.
- Compare hashes across independent builds.
- Record environment metadata to explain any differences.

An **idempotent deploy** does not automatically require byte-identical archives; if artifact reproducibility is required, engineer for it explicitly.

## 47. PowerShell: `Test-Path` Is Only an Existence Check

In PowerShell:

```powershell
if (Test-Path -LiteralPath $target) {
    Write-Output 'Target exists'
}
```

This does not prove the target has the **right content, schema, or version**.

### Distinctions to Remember

- `Test-Path -PathType Leaf` vs. directory paths.
- Files may be symlinks/reparse points depending on filesystem.
- Races exist between test and write.
- `Get-Content` encoding/line-ending behavior differs across PowerShell versions.
- `Set-Content`/`Out-File` mutate content and `mtime`; they are not automatically atomic.
- `-Force` is an operation option, **not a concurrency-safety guarantee**.

For JSON data, use `ConvertFrom-Json`/appropriate parsers and validate schema rather than grepping substrings as proof of state.

## 48. PowerShell: Creating Desired Content in a Lab Directory

PowerShell example (strictly on a **new test directory**, never production):

```powershell
$lab = Join-Path ([IO.Path]::GetTempPath()) (
    'stable-run-' + [guid]::NewGuid().ToString('N')
)

[IO.Directory]::CreateDirectory($lab) | Out-Null

$target = Join-Path $lab 'status.txt'
$desired = "version=1`nready=true`n"

[IO.File]::WriteAllText(
    $target,
    $desired,
    [Text.UTF8Encoding]::new($false)
)

$actual = [IO.File]::ReadAllText(
    $target,
    [Text.Encoding]::UTF8
)

Write-Output "Lab=$lab"
Write-Output "ContentMatches=$($actual -ceq $desired)"
```

### Notes

- This creates a **dedicated directory** and lab file without altering system settings.
- **Not an atomic write pattern**: direct `WriteAllText` can truncate on interruption.
- On Windows PowerShell 5.1, `.new()` constructor syntax and certain .NET type behaviors vary; run this example on PowerShell 7+ or use `New-Object Text.UTF8Encoding $false` on older environments.
- Re-running the entire snippet creates a **new lab** each time and does not prove idempotence on the same target.
- To test reruns, keep `$lab` and execute the compare/update logic against **the exact same path**.

## 49. PowerShell: Write Only When Content Differs

Given `$target` and `$desired` from the lab above:

```powershell
if (Test-Path -LiteralPath $target -PathType Leaf) {
    $existing = [IO.File]::ReadAllText(
        $target,
        [Text.Encoding]::UTF8
    )
}
else {
    $existing = $null
}

if ($existing -cne $desired) {
    [IO.File]::WriteAllText(
        $target,
        $desired,
        [Text.UTF8Encoding]::new($false)
    )
    Write-Output 'UPDATED'
}
else {
    Write-Output 'UNCHANGED'
}
```

**This remains a single-writer example.** Test-then-direct-write has races and is non-atomic on process kill. Production workflows need temp + commit and concurrency control when multiple writers exist.

### Takeaways

- Run 1 updates content to match the desired value.
- Run 2 skips rewriting if text matches.
- File `mtime` stays unchanged when state is already right.
- Mode/ACLs, concurrent updates, and crash durability are still separate concerns.

## 50. PowerShell: Do Not Confuse `try/finally` With Commit

PowerShell skeleton:

```powershell
$completed = $false

try {
    # Perform controlled operation.
    $completed = $true
}
catch {
    Write-Error -ErrorRecord $_
    throw
}
finally {
    # Clean up invocation-owned resources.
    # Never delete already-committed output.
}

if (-not $completed) {
    throw 'Operation did not complete'
}
```

`finally` runs on normal exits from the block, yet is not guaranteed when a process is stopped with `Stop-Process -Force`, loses power, or suffers a runtime crash.

### `-ErrorAction Stop` Matters for Cmdlets

Many PowerShell cmdlet errors are **non-terminating errors** by default and skip `catch`. When fail-fast is required by contract, pass:

```powershell
Get-Content -LiteralPath $path -ErrorAction Stop
```

to promote eligible errors to terminating errors. For **native executables**, capture `$LASTEXITCODE` and check per contract; `try/catch` does not automatically convert every nonzero native exit code into an exception across all PowerShell versions/settings.

## 51. PowerShell: Return Native Command Exit Codes Accurately

Example with a trusted native executable:

```powershell
& $exe '--check'
$rc = $LASTEXITCODE

Write-Output "Tool exit code: $rc"

if ($rc -ne 0) {
    exit $rc
}
```

Read `$LASTEXITCODE` immediately after the command under test. Never run another native command before reading status, as it can overwrite `$LASTEXITCODE`.

### When Using `Start-Process`

```powershell
$p = Start-Process -FilePath $exe -ArgumentList '--check' `
    -Wait -PassThru
$rc = $p.ExitCode
```

Difference: reads `.ExitCode` on the process object, rather than `$LASTEXITCODE` from direct invocation.

When a tool defines special exit codes (e.g., success-with-warnings), **do not treat every nonzero code as failure** if the contract states otherwise.

## 52. CMD/Batch: Check Deliberately Before Creating

In batch, a snippet:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

set "LAB_DIR=C:\Work\LabOnly"

if not exist "%LAB_DIR%\." (
    mkdir "%LAB_DIR%"
    if errorlevel 1 (
        echo Cannot create lab directory. 1>&2
        exit /b 2
    )
)

if not exist "%LAB_DIR%\." (
    echo Lab directory is missing. 1>&2
    exit /b 3
)

echo Directory is available.
endlocal & exit /b 0
```

**Illustrative example only**; swap the path for a directory you own if trying it. Never create/alter production paths during lab exercises.

### Limitations

- Two processes can race between `if not exist` and `mkdir`.
- `%LAB_DIR%` expands at parse time in CMD; untrusted paths with `%`, `!`, `"`, `&`, `(`, `)` can break or alter the command.
- `if errorlevel N` means **status >= N** for eligible codes, not exact equality with `N`.
- `setlocal` scopes batch variables yet does not roll back filesystem changes.
- Never use check-then-create as a concurrency lock.

For arbitrary paths/data, PowerShell or process/filesystem APIs offer cleaner data boundaries than CMD command strings.

## 53. CMD: Avoid `echo` Append on Repeated Config Files

A common line:

```bat
echo APP_MODE=production>>C:\Work\app.env
```

Appends on every run, causing duplicates if the file is a **snapshot configuration**.

### Better Handling

- Own a dedicated config file and generate complete contents from trusted sources.
- Use official config tools instead of `echo >>`.
- Verify version/content before replacing.
- Write via controlled temp/replace instead of truncating production files in place.
- Control code pages/Unicode/newlines.
- Never splice untrusted data into CMD source.

Adding `if not exist` prevents duplicates in trivial cases yet cannot prove the file is **complete or at the right version**.

## 54. Windows `robocopy`: Status Must Be Read Per Contract

A Windows file-sync job may use `robocopy`, whose exit codes do not follow the "only `0` is success" rule.

Under Robocopy's standard contract, codes **below 8** typically indicate copy status, differences handled, or non-fatal notices, whereas codes **8 and above** indicate copy failures. Always consult docs and options for your version.

### Avoid Destructive Settings

- Never run `/MIR` in labs or on unreviewed targets: mirroring can **delete destination files** absent from the source.
- Never assume a rerun is harmless merely because Robocopy returned `0`.
- Depending on options, the tool can recopy files, update timestamps/ACLs, or overwrite targets.
- Validate source/target paths, exclusions, and symlink policies.
- In batch files, capture `%ERRORLEVEL%` right after `robocopy` before any logging command.

**Never copy production data with a short snippet** without verified backups and dry-run flags supported by the tool.

## 55. Schedulers Can Trigger Overlapping Runs

Cron, systemd timers, Windows Task Scheduler, CI schedules, and Kubernetes CronJobs can hit:

- New run starts before previous run finished.
- Retries after runner interruption.
- Two nodes picking up the same job.
- Manual rerun colliding with scheduled trigger.
- Runtime spikes under system load.
- Schedule shifts from DST/timezone or host sleep/resume.

### Never Assume "Hourly Schedule" Means Single Instance

- Configure overlap policies where the scheduler supports them.
- Use locks/idempotency on **shared resources** when multiple nodes exist.
- Define behavior while busy: skip, queue, or fail.
- Log job identity and attempt numbers.
- Enforce timeouts and cancellation.
- Reconcile external side-effect state after uncertain failures.

Schedulers only trigger execution; **safe rerun behavior is the workflow's responsibility**.

## 56. Name Outputs Using Logical Job Keys

If every run names its output after the current timestamp:

```text
report-2026-12-04T09-01-00.csv
report-2026-12-04T09-02-00.csv
```

then two runs on identical data generate two distinct outputs.

### Based on Requirements

- For a single daily snapshot: use `report-2026-12-04.csv` and update/replace per contract.
- For attempt history: store `attempt-001`, `attempt-002` under a stable job ID, marking only **one** as current/success.
- For input-versioned jobs: key outputs by input version rather than `date` alone.
- For immutable outputs: name artifacts by content hash and update a manifest/pointer to the published version.

Do not rely on date-only names if business logic must distinguish two valid datasets within the same day.

## 57. Logging Should Not Dictate Business State

Logging should record:

```text
job_id
attempt
input_version
action=SKIP|UPDATE|RETRY|FAIL
output_version
duration
exit_code
```

Never print secrets, tokens, or entire environments.

### Risks When Logs Are a Side Effect

Appending to a log file makes the log differ across reruns. That **does not necessarily break business idempotence**, provided the contract does not demand byte-identical logs.

However, if downstream billing or alerting triggers off every `SUCCESS` log line, reruns can trigger duplicate actions. Separate **attempt events** from **completed operation events**, and enforce deduplication keys in consumers.

## 58. Testing "Two Consecutive Runs" Is Insufficient

A naive test:

```text
Run 1: pass
Run 2: pass
```

proves nothing about rerun safety unless states are compared.

### Check After Every Run

- Output content/hash.
- Owner/mode/ACLs where significant.
- DB record counts.
- Count of emails/webhooks/messages emitted.
- `mtime` on files expected to remain untouched.
- Leftover temp/lock files.
- Exit codes and skip/update logs.
- Artifact version/manifest.
- No unintended config or PATH changes.

Checking only exit code `0` misses many duplicate side effects.

## 59. Test Failures at Exact Interruption Points

A workflow can fail at multiple boundaries:

1. Before reading inputs.
2. After creating temp yet before finishing writes.
3. After validating temp yet before publishing.
4. After publishing yet before updating markers.
5. After an external API side effect yet before receiving the response.
6. During cleanup.
7. While locks remain held.

### Decide Recovery at Each Point

- Is invalid temp ignored/cleaned?
- Is the old output preserved?
- Do marker and output share the same version?
- If the API side effect occurred, which key reconciles it next run?
- If a lock remains, how are ownership and recovery verified?

**Never kill production processes to test.** In labs, simulate via controlled error branches at safe checkpoints and inspect state after rerun.

## 60. Concurrency Testing Must Check for Lost Updates

Sequential reruns may pass while two parallel runs race cleanly into corruption.

### Test Matrix

| Case | What to Verify |
| --- | --- |
| First run of job | Produces expected output once. |
| Rerun of same job | Creates no duplicate business effects. |
| Concurrent calls to same job | Locks/transactions/conditional commits hold. |
| Two jobs with different keys in parallel | No unnecessary system-wide blocking. |
| Same output path with different inputs | Detects conflicts/version mismatches. |
| Mid-run crash | Leaves clear recoverable state. |
| Permission error or disk full | Fails clearly without faking success. |

**Never test concurrency by deleting/copying real data.** Use isolated workspaces/temp dirs or staging systems with synthetic data.

## 61. Timeouts and Cancellations Must Not Orphan Partial Side Effects

A process API may hit timeout and send a termination signal. Yet:

- The child may have already written output before timeout.
- Grandchildren may still be running.
- A network request may already have committed on the server.
- `trap`/`finally` may be skipped on forced kills.
- Locks may require recovery.
- An immediate retry may overlap a still-running old child.

### Appropriate Design

- Enforce operation deadlines.
- Use tool-supported cancellation mechanisms.
- Wait for/reconcile children or resource ownership before retrying.
- Never kill processes indiscriminately by generic name.
- After timeout, **inspect target state** before retrying.
- Use idempotency keys on external APIs where available.

Timeout means **uncertain completion state**, never "nothing happened".

## 62. Shell Scripts Should Validate Preconditions Once Clearly

At script startup:

```sh
#!/bin/sh
set -u

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s INPUT_FILE OUTPUT_DIR\n' "$0" >&2
    exit 2
fi

input=$1
output_dir=$2

if [ ! -f "$input" ]; then
    printf 'Input file missing or not regular\n' >&2
    exit 3
fi

if [ ! -d "$output_dir" ]; then
    printf 'Output directory missing\n' >&2
    exit 4
fi
```

This is a **basic validation step** for a sample contract; it does not prevent symlink target swaps on input paths, guarantee permissions, or prove valid content.

### Why Not Auto-Create Everything?

If `output_dir` has a typo, calling `mkdir -p` on arbitrary paths creates broken directory trees. Production jobs must define **which roots may be created**, failing loudly on anything outside scope.

## 63. Consistent State Across Multi-File Updates

A job producing:

```text
report.csv
summary.json
manifest.json
```

updating each file one by one creates windows where consumers see `report.csv` v2 alongside `summary.json` v1.

### Organizing by "Generations"

A common architecture:

```text
runs/
  generation-001/
      report.csv
      summary.json
      manifest.json
  generation-002/
      report.csv
      summary.json
      manifest.json

current -> generation-002
```

Build a **complete new generation directory**, validate it, then update a `current` pointer/manifest via the storage layer's commit mechanism.

### Things to Verify

- Is the pointer update atomic on the target OS/filesystem?
- Do consumers read a consistent generation?
- If the pointer is a symlink, does Windows handle it differently?
- Is there garbage collection for old generations per retention policy?
- Could the pointer save while data is lost in a crash?
- Never delete a generation currently being read by consumers.

**Do not assume a directory rename is a multi-file transaction across all filesystems/network stores.**

## 64. Sample Rerun Decision Table

| Input Version | Output Version | Output Valid? | Job Running? | Decision |
| --- | --- | --- | --- | --- |
| v1 | None | — | No | Build and validate v1. |
| v1 | v1 | Yes | No | Skip, status `0`. |
| v2 | v1 | Yes | No | Build and publish v2 per policy. |
| v1 | v1 | No | No | Rebuild or fail depending on recovery rules. |
| v1 | v1 | Yes | Yes | Join/skip/fail per policy; never write blindly in parallel. |
| v2 | v3 | Yes | No | Do not auto-downgrade; enforce version contract. |
| v2 | Unknown | Unknown | Unknown | Halt and reconcile state before retrying. |

This table assumes versioned artifacts. Append-only logs or databases follow different state machines. Writing this table upfront aligns the team on rerun behavior across every case rather than leaving outcomes to accidental command ordering.

## 65. Real-World Scenario: Build/Deploy Pipeline Retried

A pipeline:

```text
Checkout source
  → Build binary
  → Upload artifact
  → Deploy
  → Send notification
```

If the whole pipeline retries after a timeout:

- Checkout/build can repeat safely if inputs and toolchains are pinned.
- Uploading the same artifact name may overwrite or create a new version depending on provider.
- Deploy may already have completed despite response timeout.
- Notification may fire a second time.

### Split Into Keyed Operations

1. Build artifacts keyed by source revision + toolchain version.
2. Upload using artifact digests/immutable versions.
3. Deploy the **desired version** rather than issuing an unkeyed "deploy again" command.
4. Inspect live service state before retrying.
5. Send notifications bound to a deduplicated deployment operation ID.
6. Log attempts separately from business completion.

Never wrap an entire pipeline in one coarse retry loop without distinguishing side-effect classes.

## 66. Symptom and Cause Table

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Profile has duplicate PATH lines. | Used `>>` on every run. | Manage config idempotently / avoid editing profiles unnecessarily. |
| Output file empty after crash. | Direct write/truncate before finishing. | Temp + validate + controlled publish. |
| Output exists yet contains wrong data. | Used `-e`/`Test-Path` as sole skip condition. | Validate content/schema/version. |
| Job reports success though producer failed. | Pipeline/`tee`/cleanup masked status. | Capture status on site; use `pipefail` where valid. |
| Two jobs insert duplicate records. | Check-then-insert race. | Unique constraints/transactions/idempotency keys. |
| Jobs stuck on old lock. | Crash left lock marker behind without recovery design. | OS lock primitive + stale-recovery protocol. |
| Deleted another job's lock. | Trusted PID/timestamp without ownership guarantee. | Never delete blindly; use leases/tokens/OS locks. |
| CI passes on dev laptop yet fails on runner. | Different PATH, locale, cwd, env, tool version. | Pin and verify environment. |
| `mkdir -p` succeeds yet app cannot write. | Wrong mode/ACL/owner. | Verify permission post-conditions. |
| `grep -q` misbehaves and script appends on read error. | Negating status lost distinction between 1 and 2. | Capture original `rc` and classify. |
| Rerun sends duplicate emails. | External side effect lacked key/dedup. | Outbox/provider idempotency and reconciliation. |
| Infinite retries on permission denied. | Permanent error treated as transient. | Fail and fix root cause; never auto-sudo. |
| Output hash changes every build. | Timestamps/ordering/toolchain drift. | Reproducible build policy. |
| File `mtime` shifts though content matches. | Unconditional overwrite. | Compare and skip when state already matches. |
| PowerShell `catch` misses cmdlet error. | Non-terminating error. | Use `-ErrorAction Stop` where needed. |
| Native PowerShell command fails yet script exits `0`. | `$LASTEXITCODE` unchecked. | Capture exit code immediately. |
| Robocopy returns `3` yet CI marks fail. | Applied wrong zero-only rule. | Follow Robocopy exit contract. |
| Two writers overwrite each other. | Atomic rename without concurrency control. | Locks/conditional commits/version checks. |
| Cron writes files in unexpected path. | Cwd/HOME differs from interactive shell. | Specify explicit paths and job environment. |
| Process killed then retry duplicates side effects. | Treated timeout as "not committed". | Reconcile real state before retrying. |
| `done` marker exists yet artifact missing. | Wrote marker before completion. | Commit artifact and marker under clear protocol. |
| Lab test deletes real data. | Unverified paths or recursive commands. | Isolated temp directory; avoid destructive commands. |

## 67. Self-Check Exercises

### Exercise 1 — Definition

**Question:** What relationship expresses idempotence for operation `F` and state `S`?

**Answer:** Conceptually, `F(F(S)) = F(S)` regarding **meaningful observable state**.

### Exercise 2 — Determinism

**Question:** If a script runs twice and prints different timestamps, does that automatically prove it is not idempotent?

**Answer:** No. Determine whether the timestamp is part of **preserved business state** or merely per-attempt metadata/logs.

### Exercise 3 — Appending

**Question:** Why is `echo KEY=value >> file` usually unsuitable for maintaining a single unique configuration line?

**Answer:** Every run appends another line; there is no mechanism to recognize or update existing state.

### Exercise 4 — `mkdir -p`

**Question:** Does this command alone guarantee the directory has the desired owner/mode/ACLs?

**Answer:** No. It mainly ensures directory existence; verify other attributes per contract.

### Exercise 5 — Skipping

**Question:** Is seeing an output file exist enough to conclude the task completed?

**Answer:** No. The file may be half-written or from a different input version.

### Exercise 6 — Atomicity

**Question:** Does writing temp then renaming automatically make a multi-file workflow atomic?

**Answer:** No. Rename atomicity applies within narrow bounds, typically one directory entry on the same filesystem; multi-file sets need generation/manifest protocols.

### Exercise 7 — Durability

**Question:** Does atomic rename always mean data is crash-durable after power loss?

**Answer:** No. Crash durability also depends on `fsync`, storage behavior, and filesystem semantics.

### Exercise 8 — Races

**Question:** Does `if ! exists; then create; fi` prevent two processes from creating the same resource?

**Answer:** No. Checking and creating are two steps with a race window; use atomic primitives/locks/transactions.

### Exercise 9 — `cmp`

**Question:** Does a nonzero return from `cmp` always mean the two files differ?

**Answer:** No. It can indicate a read/metadata/I/O error; classify codes per tool contract.

### Exercise 10 — `!` in the Shell

**Question:** After `if ! some_command; then`, does `$?` inside the branch hold the original status of the failing command?

**Answer:** No. It reflects the negated status of `!`; capture original status in the `else` branch of `if some_command`.

### Exercise 11 — Locks

**Question:** Does an existing `.lock` file prove a process currently holds the lock?

**Answer:** No. It could be a stale marker; real locks require primitives/ownership protocols.

### Exercise 12 — PIDs

**Question:** If a PID recorded in a lock file no longer exists, can you immediately delete the lock?

**Answer:** No. PIDs get reused or state may be distributed/racy; follow a recovery protocol.

### Exercise 13 — `set -e`

**Question:** Why might `do_work; rc=$?` never reach the `rc` assignment when `set -e` is active?

**Answer:** The shell can exit immediately in contexts where `errexit` applies.

### Exercise 14 — `pipefail`

**Question:** In Bash, what does `set -o pipefail` do?

**Answer:** Changes pipeline status computation so errors from commands before the last stage propagate to the overall status; it does not return individual per-stage statuses by itself.

### Exercise 15 — Timeouts

**Question:** Does an API call timing out prove the server never executed the request?

**Answer:** No. The server may have committed while the response was lost; reconcile via key/state.

### Exercise 16 — Idempotency Keys

**Question:** Should you generate a new key on every retry of the same logical request?

**Answer:** No. Retries of the same operation must keep a stable key per contract.

### Exercise 17 — DBs

**Question:** Why is a unique constraint better than `SELECT` before `INSERT` to prevent duplicates under concurrency?

**Answer:** The database enforces uniqueness inside its transaction/constraint engine, eliminating the client-side check-then-insert race.

### Exercise 18 — PowerShell

**Question:** Does passing `Test-Path` prove a file holds valid JSON for the current input version?

**Answer:** No. Parse/validate schema and version/content.

### Exercise 19 — PowerShell `catch`

**Question:** Why do some cmdlet errors bypass `catch`?

**Answer:** They may be non-terminating errors; pass `-ErrorAction Stop` when they must be caught as terminating errors.

### Exercise 20 — `$LASTEXITCODE`

**Question:** When invoking a native executable directly, when should `$LASTEXITCODE` be read?

**Answer:** Immediately after the command under test, before another native command runs.

### Exercise 21 — Robocopy

**Question:** Is `robocopy` exit code `3` always a failure?

**Answer:** No, per Robocopy's standard code convention, codes below 8 reflect non-fatal copy/status states. Consult the real contract.

### Exercise 22 — Cron

**Question:** Why might a script in cron write output to a different path than in a terminal?

**Answer:** Cron's `cwd`, `HOME`, `PATH`, locale, and environment can differ from an interactive shell.

### Exercise 23 — Crashes

**Question:** If a process crashes after publishing an artifact yet before writing its completion marker, what should the next run do?

**Answer:** Verify the published post-condition/version/artifact first; never blindly duplicate external side effects.

### Exercise 24 — Output Generations

**Question:** How do you keep consumers from seeing a multi-file report with mixed versions?

**Answer:** Consider building a complete generation directory first and then updating a pointer/manifest with commit semantics, while managing atomicity and consumer lifecycles.

### Exercise 25 — Rerun Testing

**Question:** Do two runs exiting `0` prove idempotence?

**Answer:** No. Compare business state, duplicate records, outputs, permissions, and external side effects.

### Exercise 26 — Concurrency

**Question:** Why can a script that is idempotent sequentially fail when two jobs run in parallel?

**Answer:** Races between check and write, lost updates, or competing commits; apply appropriate synchronization/transactions.

### Exercise 27 — Secrets

**Question:** Should you log all environment variables to verify repeatability in CI?

**Answer:** No. That can leak secrets; log only sanitized required metadata.

### Exercise 28 — Error Classification

**Question:** Why shouldn't you retry infinitely on `Permission denied`?

**Answer:** That is usually a configuration/privilege error needing a fix, not a transient error; infinite retries waste resources and obscure root causes.

## 68. Checklist Before Scheduling Automation

- [ ] Defined **logical job ID** and input version?
- [ ] Defined desired state after one successful run?
- [ ] Distinguished idempotence from determinism/repeatability/atomicity?
- [ ] Listed all side effects, not just output files?
- [ ] Defined rules for skip/update/retry/fail/manual recovery?
- [ ] Built checks on **content/schema/version**, not just file existence?
- [ ] Avoided appending config on every run without deduplication?
- [ ] Avoided treating substring `grep` as a transaction?
- [ ] Verified owner/mode/ACLs if part of the contract?
- [ ] Staged temp output and validated before publishing when needed?
- [ ] Verified temp and output share the same filesystem before relying on rename?
- [ ] Distinguished atomic visibility from crash durability?
- [ ] For multi-file outputs, designed a generation/manifest protocol?
- [ ] Added concurrency locks/transactions/conditional updates if multiple writers exist?
- [ ] Avoided relying on file existence as the sole lock primitive?
- [ ] Avoided deleting stale locks by PID/timestamp without a protocol?
- [ ] Ensured all relevant writers/consumers obey the synchronization mechanism?
- [ ] Locked down cwd, executable paths, PATH, and tool versions?
- [ ] Locked down locale, timezone, encoding, and sort order where needed?
- [ ] Avoided `.` or untrusted directories at the front of PATH?
- [ ] Specified umask/identity/permissions for newly created files?
- [ ] Eliminated reliance on interactive shell state in cron/CI?
- [ ] Enforced timeouts and cancellation policies?
- [ ] Accounted for "committed side effect with lost response"?
- [ ] Bounded retries and classified retryable errors?
- [ ] Preserved idempotency keys across retries of the same operation?
- [ ] Used DB unique constraints/transactions where applicable?
- [ ] Used provider idempotency keys for external APIs where supported?
- [ ] Prevented duplicate emails/notifications once an operation finished?
- [ ] Captured original exit status before logging/cleanup?
- [ ] Understood `set -e`, `pipefail`, or PowerShell `catch` semantics?
- [ ] Checked exit codes against **the tool's own contract**?
- [ ] Prevented `tee`, `echo`, cleanup, or wrappers from masking errors?
- [ ] Cleaned up temp files without deleting committed outputs?
- [ ] Distinguished locks from completion markers?
- [ ] Logged job ID, input version, attempt, action, and status?
- [ ] Avoided logging secrets/credentials or sensitive paths?
- [ ] Tested initial run and rerun against **the exact same state**?
- [ ] Tested interruptions after staging and after publishing?
- [ ] Tested two competing writers in an isolated environment?
- [ ] Documented rollback/manual recovery for uncertain states?
- [ ] Verified zero side effects outside authorized scope?

## 69. References

Consult documentation for **your exact OS, shell, and tools** before deploying:

1. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): expansion, redirection, exit status, `trap`, and control-flow contexts.
2. [GNU Bash Manual](https://www.gnu.org/software/bash/manual/): `set -e`, `pipefail`, `trap`, `wait`, command execution.
3. [GNU Coreutils — `mkdir`](https://www.gnu.org/software/coreutils/manual/html_node/mkdir-invocation.html): directory creation and `-p`.
4. [GNU Coreutils — `mv`](https://www.gnu.org/software/coreutils/manual/html_node/mv-invocation.html): move/rename and cross-filesystem behavior.
5. [GNU Coreutils — `cmp`](https://www.gnu.org/software/diffutils/manual/html_node/Invoking-cmp.html): file comparison and exit status.
6. [Linux man-pages — `rename(2)`](https://man7.org/linux/man-pages/man2/rename.2.html): rename atomicity and limitations.
7. [Linux man-pages — `fsync(2)`](https://man7.org/linux/man-pages/man2/fsync.2.html): syncing data and metadata to storage.
8. [Linux man-pages — `flock(2)`](https://man7.org/linux/man-pages/man2/flock.2.html): advisory file locks and process semantics.
9. [util-linux — `flock(1)`](https://man7.org/linux/man-pages/man1/flock.1.html): command-line locking.
10. [Microsoft Learn — `about_Trap`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_trap): trap handling in PowerShell.
11. [Microsoft Learn — `about_Try_Catch_Finally`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_try_catch_finally): exception handling.
12. [Microsoft Learn — `Test-Path`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/test-path): path checks.
13. [Microsoft Learn — `robocopy`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy): exit codes and high-impact options.
14. [Microsoft Learn — `cmd`](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd): CMD parser and exit handling.
15. [Python documentation — `subprocess`](https://docs.python.org/3/library/subprocess.html): status, timeouts, and process lifecycle.
16. [Kubernetes — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): scheduling, concurrency policy, and duplicate-job conditions.
17. [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): retries, request IDs, and side-effect deduplication.

**Limitations:** POSIX, Bash, CMD, PowerShell, local filesystems, NFS, object stores, DBs, and job schedulers all carry **different semantics**. An atomic operation on one filesystem is not automatically atomic on another store. Examples here teach concepts and safe labs; before production rollout, review permissions, concurrency, error handling, durability, and rollback.

## 70. Summary

**Keeping behavior consistent across reruns is a state-design requirement, not merely wrapping an `if` around a command.** A sound script knows its input version, desired state, side effects, and completion conditions. When results are already valid, it skips without rewriting files or duplicating records; when not yet valid, it builds output safely, validates, publishes, and returns accurate exit codes.

To achieve that, distinguish **idempotence, determinism, atomicity, and concurrency**. `mkdir -p` and content comparisons help in narrow scopes yet do not replace locks or transactions; temp + rename reduces half-written files yet does not guarantee durability or multi-file transactions. For APIs, databases, emails, or job queues, apply idempotency keys/unique constraints and reconciliation to prevent duplicate processing when retrying after timeouts.

Finally, pin **cwd, PATH, environment, locale, timezone, tool versions, identity, and file permissions**, capture exit statuses before logging/cleanup, design bounded retry/backoff, and test **run 1, run 2, mid-run failure, crashes, and concurrent runs** in isolated workspaces. A truly operable workflow can explain clearly: *what it will change this time, why, where it can stop, and how the next run knows what already completed*.