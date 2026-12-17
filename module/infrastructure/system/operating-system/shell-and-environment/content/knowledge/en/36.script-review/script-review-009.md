# Reviewing Rerunnability and Non-Interactive Execution

A script may succeed once while a developer sits at the terminal, yet fail when CI re-runs it, a job retries, it runs over SSH, or stdin is no longer a keyboard. Another script may finish cleanly on the first run, yet every subsequent run **creates extra directories, appends duplicate data, resends notifications, or overwrites results**. These are two core questions during script review: **is re-running safe, and can it run with nobody present to answer prompts?**

Within the **Script Review** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson covers reviewing rerunnability (*idempotency/rerun safety*) and non-interactive execution (*non-interactive execution*). We distinguish final state from side effects, build a sample script safe for repeated runs, control prompts/stdin, define execution environments, test dry-run modes, handle mid-flight errors, and design repeat-execution tests. Primary examples use **Bash**, contrasted with **PowerShell** and other shells.

> **Practice safety:** the sample script only ensures a target directory exists; it does not delete, rename, or modify file contents. Use paths inside an authorized test directory. Never use `sudo`/Administrator just to run examples. Never place passwords, tokens, or real data into argv, history, or logs. Examples writing temp files or performing atomic replacements are marked separately; test only in a sandbox.

## 1. Learning objectives

After this lesson, you can:

- Explain idempotency using the state model \(f(f(S)) = f(S)\), distinguishing it from "rerunnable" or "zero side effects".
- Review a script across **before/after state**, run counts, retries, interruptions, and concurrent executions.
- Spot operations prone to duplicate side effects such as appends, increments, emails/API calls, resource creation, publishing, and credential rotation.
- Design scripts around "ensure desired state" rather than unconditionally creating anew.
- Specify non-interactive contracts: never block on key presses, prompts, GUIs, passwords, or unexpected confirmations.
- Distinguish stdin as **pipeline data** from stdin as **keyboard/confirmation**.
- Understand limits of TTY detection; never treat `[[ -t 0 ]]` as absolute proof of an interactive environment.
- Use `--no-input`, `--dry-run`, `--check`, and `--yes` with distinct meanings.
- Control `PATH`, working directory, locale, timezone, `umask`, environment, and config dependencies.
- Handle temp files, atomic replacement, locks, and cleanup without leaking data or introducing races.
- Design retries using idempotency keys/transactions for external operations.
- Test first runs, second runs, post-midway-failure reruns, concurrent runs, and terminal-less runs.
- Review a Bash/PowerShell script against a checklist usable in code reviews and CI.

## 2. Two properties to review separately

### 2.1. Rerun safety

A script can be invoked multiple times because:

- A user re-runs it after a terminal closed.
- CI retries a job after a network glitch or runner restart.
- A scheduler runs the same task daily or hourly.
- A deployment tool reconciles state repeatedly.
- A process was killed after completing part of the work.
- An operator does not know whether the prior run finished.

"Rerunnable" means the script handles **already-existing state** and **already-executed effects**. It does not automatically mean the second run performs zero changes.

### 2.2. Non-interactive execution

A non-interactive script must complete or fail **without human answers**. It must never hang indefinitely waiting on:

- `read`, `select`, `pause`, `Read-Host`, or input prompts.
- Confirmation prompts from external tools.
- Password/credential prompts.
- SSH host-key confirmation prompts.
- GUI/browser sign-in dialogs.
- Unexpectedly opening a terminal editor like `vi`/`nano`.

Non-interactive does not mean "always auto-approve". When a required choice or authorization is missing from the caller, the script should **fail clearly** with a nonzero exit code rather than guessing for the user.

### 2.3. Comparison matrix

| Script | Rerun-safe? | Non-interactive? | Why |
| --- | --- | --- | --- |
| `mkdir -p "$dir"` | Generally yes for directory existence | Yes | Ensures directory exists, no prompts |
| `printf '%s\n' x >> log` | No | Yes | Appends another line each run |
| `count=$((count + 1))` saved to state | No if retried for the same job | Yes | Increments by one each run |
| `ensure-config` compares content and updates only on diff | Possibly yes | Yes if unprompted | Reconciles desired state |
| `rm -i "$file"` | Possibly not for final state | No | Waits for confirmation |
| Sends email every run | Not by default | Possibly | Each retry sends another email |
| API `POST /resources` without idempotency key | Not by default | Possibly | Retries can create duplicates |
| `Read-Host` asking environment name | Unclear | No | No answers exist in CI |

**Reviews must ask both:** If invoked again, what are the outcome and side effects? Without a terminal/keyboard, does the script proceed with explicit inputs or stop cleanly?

## 3. What is idempotency?

Let system state be \(S\), and the script's operation be \(f\). An idempotent operation satisfies:

\[
f(f(S)) = f(S)
\]

That means after the first run reaches the desired state, running the operation again does not change the **target state** further. For example, `mkdir -p "$target"` ensures a directory exists; if it already exists, the next call leaves it in the "exists" state.

### 3.1. Idempotent does not mean zero side effects

Even a command ensuring directory existence can still:

- Log `"directory is present"` on every run.
- Emit an audit event.
- Update a metric or last-run timestamp.
- Verify access permissions.

Those side effects may be valid, yet must be separated from the **managed resource state**. Therefore during review, define precisely which parts must be idempotent: file contents, resource count, account membership, schema, deployment version, or all observable effects.

### 3.2. Rerunnable differs from idempotent

A job may be **rerunnable** yet create a new timestamped report each time. That is intentionally rerunnable, not idempotent on report count. Conversely, an idempotent operation can still be hard to rerun after a crash if intermediate state was neither saved nor recognizable.

### 3.3. Idempotency differs from "exactly once"

In distributed systems, a client can send a request, the server commits it, and the response gets lost. The client sees a timeout without knowing whether the server committed; a retry can trigger a second effect. Checking a client exit code alone does not prove the request ran only once.

Common designs:

- Use a stable **idempotency key** for the same logical operation.
- Enforce unique constraints or deduplication keys in state storage.
- Record operation IDs and outcomes so retries read back the earlier result.
- Use transactions/atomic commits where supported.
- Check postconditions before retrying side-effecting calls.

### 3.4. State questions

Before reviewing, write down:

1. What are the valid initial states?
2. What is the desired target state?
3. Which resources does the script modify?
4. When state is already right, can the script exit without extra mutations?
5. If stopped midway, can the next run recognize what already finished?
6. If two instances run concurrently, can they create duplicates or overwrite each other?

## 4. Operations that are usually non-idempotent

| Command/operation pattern | Why reruns cause further changes | Review direction |
| --- | --- | --- |
| `>> file` | Appends duplicate lines | Generate desired content then compare/replace |
| `count=$((count + 1))` | Increments every run | Write desired value or track operation ID |
| `cp source target` | Rewrites file, alters timestamps/metadata | Compare contents first, handle metadata intentionally |
| `touch file` | Updates modification time | Touch only when needed |
| `POST /resource` | Retries can create new resources | Idempotency key / unique identity |
| Sending email/webhooks | Retries resend notifications | Delivery key / receiver deduplication |
| Unchecked `useradd` | Can error or cause logic divergence | Check desired state first |
| `chmod`/`chown` | Can alter metadata every run | Reconcile only diverging permissions |
| Unversioned schema migrations | Re-applying can fail or corrupt | Migration ledger, transactional migrations |
| `git commit` in automation | Can create duplicate commits | Check diff/state before committing |
| `kubectl apply` | Reconciles desired state, yet hooks/controllers cause side effects | Inspect manifests, admission hooks, and downstream effects |
| `rm -rf` | Destroys state, possibly unrecoverable | Verify target, bound scope, backup/approval |

### 4.1. Append differs from replace

```bash
# Non-idempotent: each run adds another record.
printf 'ready\n' >> status.log
```

When a file should reflect only the current state `ready`, append is wrong. Compute the **desired content**, compare with current content, and replace safely only on difference. If the log is meant as event history, appending matches business intent, yet each event needs **identity/deduplication** if retries can replay it.

### 4.2. Incrementing a counter differs from setting a counter

```bash
# Non-idempotent if the job retries:
counter=$((counter + 1))

# More idempotent concept when desired value is known:
counter=5
```

These are illustrative shell variables only. For database state, even "set to 5" needs transactions or conditional checks under concurrent writers. Never treat in-process variable assignment as a distributed state guarantee.

### 4.3. Creating resources requires stable identity

If each script run calls an API to create a new resource, retries create extras. Using deterministic names/IDs or server-side idempotency keys lets the server recognize the same logical operation. **Matching names alone is insufficient** if the API permits duplicates; read the contract and check uniqueness enforcement.

## 5. Designing around "ensure desired state"

Instead of writing:

> "Every time it runs, create a new directory."

Describe:

> "After a successful run, the target path must exist and be a directory."

This is *declarative/reconciliation* thinking: inspect current state, compare against desired state, and perform only needed changes.

### 5.1. Model

```text
         Receive desired state
                  |
                  v
         Check current state
                  |
         +--------+--------+
         |                 |
     Matches            Differs
         |                 |
         v                 v
     No change        Apply change
         |                 |
         |                 v
         |           Verify again
         |                 |
         +--------+--------+
                  |
                  v
          Report clear status
```

### 5.2. Update only when changed

For a configuration file, an approach can be:

1. Build desired content from validated inputs.
2. Read current state with appropriate permissions.
3. If content already matches, skip rewriting.
4. If different, write to a safe temporary file on the same filesystem.
5. Verify the temp file is complete.
6. Rename/replace atomically where platform and filesystem support it.
7. Re-verify postconditions.

Thus a second run avoids altering file contents or timestamps. Still, atomic rename **is not a multi-file transaction**, does not ensure power-loss durability without proper flushing, and does not stop competing writers without locking.

### 5.3. `mkdir -p` as an easy example

```bash
mkdir -p -- "$target_dir"
```

Given a valid target path, it ensures the directory and needed parents exist. Re-running does not create duplicate directories. However, it **does not**:

- Guarantee existing permissions/owner match policy.
- Fix permissions on an already-existing directory.
- Solve symlinks or path traversal across every threat model.
- Replace locks when multiple writers coordinate on a resource.
- Prevent the path from changing between check and use.

### 5.4. Pre-checking state does not eliminate races

`if [[ ! -e $path ]]; then mkdir ...; fi` leaves a window between **check** and **use**. Another process can create a file or directory in between. Prefer OS-atomic/idempotent operations like `mkdir -p`, catch errors on conflicting states, and assert postconditions.

## 6. Bash practice: `ensure-dir.sh` script

Let us build a small CLI ensuring a directory exists. It takes an explicit path, reads no stdin, prompts for nothing, and supports `--dry-run`.

### 6.1. Contract

```text
ensure-dir.sh --path DIR [--dry-run]
ensure-dir.sh --help
```

| Input / state | Behavior |
| --- | --- |
| Valid `--path DIR`, directory absent | Creates directory and parent directories |
| `--path DIR` already a directory | Succeeds, mutates no state |
| `--path` missing value or empty | stderr + exit `2` |
| Path exists yet is not a directory | stderr + exit `2` |
| `--dry-run` and path absent | Creates nothing; prints `would-create` |
| `--dry-run` and path present | Changes nothing; prints `present` |
| Directory creation fails (permissions, FS, race...) | stderr + nonzero exit |
| `--help` | Prints usage, exit `0` |

**stdout** emits one status line:

```text
status=present path=/example/work
```

Or in dry-run when the target does not exist:

```text
status=would-create path=/example/work
```

**stderr** is strictly for errors. The script prints no progress/debug to stdout, reads no path from stdin, never calls `read`, and asks for no user confirmation.

### 6.2. Complete Bash source

```bash
#!/usr/bin/env bash
# ensure-dir.sh - ensure one directory exists without prompting.

set -u

usage() {
    printf '%s\n' \
        'Usage: ensure-dir.sh --path DIR [--dry-run]' \
        '       ensure-dir.sh --help' \
        '' \
        'Ensures that DIR exists as a directory.' \
        'Does not read stdin or prompt for confirmation.'
}

usage_error() {
    printf 'error: %s\n' "$1" >&2
    return 2
}

main() {
    local target=''
    local dry_run=0

    while (( $# > 0 )); do
        case "$1" in
            -h|--help)
                usage
                return 0
                ;;
            --path)
                if (( $# < 2 )); then
                    usage_error '--path needs a value'
                    return 2
                fi
                target=$2
                shift 2
                ;;
            --path=*)
                target=${1#--path=}
                shift
                ;;
            --dry-run)
                dry_run=1
                shift
                ;;
            *)
                usage_error 'unknown argument'
                return 2
                ;;
        esac
    done

    if [[ -z $target ]]; then
        usage_error '--path must be non-empty'
        return 2
    fi

    if [[ $target == *[[:cntrl:]]* ]]; then
        usage_error '--path contains a control character'
        return 2
    fi

    # Treat an existing directory (including a symlink to one) as present.
    if [[ -d $target ]]; then
        printf 'status=present path=%s\n' "$target" || return 1
        return 0
    fi

    # A file or dangling symlink at the target path is not a directory.
    if [[ -e $target || -L $target ]]; then
        usage_error 'target exists and is not a directory'
        return 2
    fi

    if (( dry_run )); then
        printf 'status=would-create path=%s\n' "$target" || return 1
        return 0
    fi

    if command mkdir -p -- "$target"; then
        if [[ -d $target ]]; then
            printf 'status=present path=%s\n' "$target" || return 1
            return 0
        fi
    fi

    printf 'error: could not ensure directory exists\n' >&2
    return 1
}

main "$@"
```

### 6.3. Why does the second run avoid creating new resources?

On the first run, if absent, `mkdir -p` creates target and needed parents. On the second run, `[[ -d $target ]]` holds true so the script returns `status=present` **before calling `mkdir`**. Desired state is "directory exists"; it creates no new names or appended records.

### 6.4. Idempotency here has a defined scope

The script ensures **the directory exists**. It does not enforce owner, permissions, ACLs, mount options, or directory contents. If those properties belong to desired state, add explicit checks and reconciliation; never call this example idempotent for entire filesystem configuration.

### 6.5. Why error when the target exists as a file?

If the path already exists as a regular file, the script does not delete or rename it to "make room". It reports a usage/state conflict. This is sound review practice: **never resolve state conflicts destructively** unless explicitly authorized by the caller.

### 6.6. Dry-run does not prove creation will succeed

`--dry-run` only reports the planned action at inspection time. It does not prove:

- The caller has write permission in the parent directory.
- The filesystem has remaining space/inodes.
- Another process will not create a conflicting entry before real execution.
- ACLs, symlinks, mounts, or security policies will permit creation.

A **race** can occur between dry-run and execution. Treat dry-run as a preview tool, not a transaction or reservation.

## 7. Running twice and verifying state

Save the Section 6 code as `ensure-dir.sh` in an isolated practice directory, or run in a separate test shell. These examples assume Git Bash/Linux/WSL with `mktemp`, `mkdir`, and `rmdir`.

### 7.1. Run dry-run first

```bash
base=$(mktemp -d) || exit 1
target="$base/work/ready"

bash ./ensure-dir.sh --path "$target" --dry-run
```

Expect `status=would-create ...`; then check:

```bash
if [[ -d $target ]]; then
    printf 'FAIL: dry-run changed filesystem\n' >&2
else
    printf 'PASS: dry-run left target absent\n'
fi
```

### 7.2. Run twice for real

```bash
bash ./ensure-dir.sh --path "$target"
first_status=$?

bash ./ensure-dir.sh --path "$target"
second_status=$?

printf 'first=%s second=%s exists=%s\n' \
    "$first_status" "$second_status" "$([[ -d $target ]] && printf yes || printf no)"
```

Expect both exit statuses `0`, the directory present, and both runs printing `status=present`. This tests **rerun safety**. Real scripts should also compare other important attributes beyond `-d`.

### 7.3. Clean up strictly test resources

Once done and certain `target` holds only empty directories created by the exercise:

```bash
rmdir "$target" "$base/work" "$base"
```

`rmdir` removes only empty directories; if data or unexpected state exists, it errors instead of deleting recursively. Avoid replacing it with `rm -rf "$base"` unnecessarily. In CI, use a dedicated test fixture directory with harness-managed cleanup.

### 7.4. Verify no-input behavior

Non-interactive invocations can redirect stdin:

```bash
bash ./ensure-dir.sh --path "$target" </dev/null
```

The script does not read stdin so it needs no keyboard input. This test matters more than staring at a terminal: with stdin closed, the script must finish per contract or fail fast, never blocking on `read`.

### 7.5. Running twice sequentially is not enough

Two back-to-back runs test only part of idempotency. Also evaluate:

- First run succeeded yet caller lost the response.
- Process killed after creating parent yet before creating target.
- Two instances executing concurrently.
- Target changing from directory to file/symlink between runs.
- Parent permissions changing.
- Retries launched from a different working directory if paths are relative.

## 8. Reviewing non-interactive execution

### 8.1. Default rule: automation scripts do not prompt

An automation CLI should:

- Accept every mandatory choice via defined options or config.
- Have documented, stable defaults.
- Fail and exit nonzero when required input is missing.
- Never trigger hidden prompts.
- Never block on stdin unless the contract declares stdin as data input.
- Document any external commands that might prompt or launch an editor.

### 8.2. `stdin` may be data, not a terminal

Example:

```bash
producer | ./process-items.sh
```

Here stdin is a **data stream**. If the script calls `read -p 'Continue?'` to ask confirmation, it eats the first data line or hangs when the pipe empties. Never share one stream for both input data and interactive confirmation.

If a program genuinely needs an interactive mode, use a dedicated input channel (terminal/device/API) and let callers select that mode explicitly. In non-interactive mode, **never read from the terminal**.

### 8.3. `[[ -t 0 ]]` is only a hint

In Bash:

```bash
if [[ -t 0 ]]; then
    printf 'stdin is attached to a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi
```

This checks whether file descriptor `0` is connected to a terminal under the current check. It does not prove a human is waiting to answer, can see prompts, or that CI did not allocate a pseudo-terminal. Conversely, stdin may be a data pipe while the process still has a controlling terminal.

**Never use TTY detection to silently switch to destructive auto-confirm.** If the script needs input and stdin is not a terminal, fail with instructions showing which flag to pass.

### 8.4. Never use `read` to prompt on unattended paths

```bash
# ANTI-PATTERN for CI scripts:
read -r -p 'Continue? [y/N] ' answer
```

In an interactive terminal, this waits for a user. In CI, cron, or terminal-less SSH, it can hit EOF, read empty values, or hang depending on usage. Replace with **explicit options** like `--dry-run`, `--no-input`, or validated config; fail if the caller omitted a required decision.

### 8.5. When stdin is data, use `read` strictly under the data contract

A line-stream processor may use:

```bash
while IFS= read -r line || [[ -n $line ]]; do
    printf '%s\n' "$line"
done
```

This is **data processing**, not a prompt. When preserving bytes/NUL or ultra-long lines matters, shell text `read` is not a binary protocol; use suitable tools/APIs. Never embed confirmation prompts inside a data pipeline.

## 9. Designing explicit non-interactive modes

### 9.1. `--no-input` does not mean `--yes`

These two flags are often confused:

| Option | Sound meaning |
| --- | --- |
| `--no-input` | Do not prompt/read terminal; fail clearly if a required decision is missing |
| `--yes` | Caller explicitly approves **a specified set of actions** |
| `--force` | Typically bypasses certain guardrails; needs its own semantics and carries high risk |
| `--dry-run` | Describes planned changes without applying controlled mutations |
| `--check` | Checks state/compliance without necessarily printing a change plan |

`--no-input` prevents hangs; it **does not** grant permission for destructive actions. `--yes` applies only when the caller knows the exact action and scope; never make it mean "blindly answer yes to every question from every child tool".

### 9.2. Safe defaults when information is missing

If an operation needs an environment name, account, region, or confirmation, the script should:

1. Read values from options/config/environment with documented precedence.
2. Validate values before acting.
3. If missing in non-interactive mode, print a stderr error naming the required flag.
4. Return a stable nonzero exit code.

Never default to `production`, `default account`, or `yes` just to keep CI from hanging.

### 9.3. Use TTY detection for formatting, not guessing decisions

A CLI might check terminal attachment to format usage/colors or offer hints:

```bash
if [[ -t 0 ]]; then
    interactive_hint=yes
else
    interactive_hint=no
fi
```

Yet **policy must stay explicit**. If a decision is needed, callers pass `--environment staging` or `--no-input`; never treat `interactive_hint=yes` as permission to auto-confirm.

### 9.4. `CI=true` is not a single standard

Many CI providers set variables like `CI`, yet names, values, and semantics vary. A script may treat it as a **hint** for diagnostics, without relying solely on it to disable prompts. Provide an explicit flag/contract and test with closed stdin.

### 9.5. Prevent prompts from external tools

A script lacking `read` can still hang inside a child process. For Git:

```bash
GIT_TERMINAL_PROMPT=0 git fetch
```

This asks Git not to prompt on the terminal for credentials; if credentials are missing, it fails instead of waiting. For SSH:

```bash
ssh -o BatchMode=yes example-host true
```

`BatchMode=yes` disables interactive SSH client prompts; keys and host trust must already be provisioned. It does not install host keys or grant access. For sudo:

```bash
sudo -n some-command
```

`-n` asks sudo never to prompt and fail if interactive authentication is needed. Never use `sudo -S` to sneak passwords via stdin without an approved credential-channel design.

These examples depend on tools, OSes, and real permissions; never run against production solely to test. The goal is **failing fast when credentials/config are absent**, not bypassing security boundaries.

### 9.6. Editors, pagers, and browsers are interactive too

Git, package managers, cloud CLIs, and other tools can launch editors, pagers, or browsers. Review variables such as `GIT_EDITOR`, `GIT_PAGER`, `PAGER`, `BROWSER`, and flags `--no-pager`/`--no-edit` where supported. Never set these globally in profiles to fix one job; scope them to the invocation and test the target version.

### 9.7. Closed `stdin` is not the only failure path

A script can still receive inputs via environment, config files, sockets, secret managers, or GUIs even when stdin is `/dev/null`. Non-interactive tests must check **all input paths**, not just `read`. Conversely, scripts processing stdin data must continue reading streams per contract even when stdin is not a TTY.

## 10. Environment and working directory affect rerunnability

An apparently idempotent script can break when invoked with a **different cwd, PATH, or config**.

### 10.1. Relative paths depend on CWD

```bash
mkdir -p -- ./output/cache
```

This path is relative to the **current working directory**, not necessarily the script's directory. If run one executes in `/workspace/project` and a retry runs in `/workspace`, it creates a second `output/cache`. Reviews must specify whether paths resolve relative to cwd, script location, or an explicit config root.

### 10.2. PATH can select a different executable

A script calling:

```bash
mkdir -p -- "$target"
```

relies on command lookup. Different aliases, functions, or PATH entries can invoke another utility from the same source text. Using `command mkdir` bypasses a shell function named `mkdir`, yet still relies on PATH. In controlled environments, pin dependencies/versions; avoid hardcoding arbitrary paths if cross-platform portability is required.

### 10.3. Environment inputs to document in contracts

| Input | Impact |
| --- | --- |
| `PATH` | Which executable is found and which version runs |
| `HOME` | User config/cache/credential locations |
| `LANG`, `LC_ALL` | Encoding, sorting, parsing, and error messages |
| `TZ` | Timestamps, schedules, and run dates |
| `umask` | Default permissions on newly created files/directories |
| CWD | Relative paths and file discovery |
| Shell options | `errexit`, `nounset`, globbing, `pipefail` |
| Config/profiles | Aliases, functions, defaults, and credentials |
| User/group/ACLs | Read, write, create, and delete rights |

Never dump the full environment to logs for diagnostics. Log only **necessary non-sensitive names/values**, or record presence without printing credentials.

### 10.4. Locale and timezone must stay deterministic

If a script compares strings, sorts, or parses numbers/dates, locale changes alter outcomes. For machine-readable formats, use locale-independent formats or set locale in **process scope** per contract. Never assume `date`, `sort`, or `awk` share identical extensions/formats across every OS.

### 10.5. Umask and artifact permissions

`umask` can give temp files and artifacts different permissions on developer machines vs CI. For sensitive data, narrow umask **before creating files**, and verify platform ACLs/owners. Never create a file with broad permissions containing secrets and run `chmod` afterward.

### 10.6. Never `source` profiles automatically to "sync environments"

Profiles can run aliases, prompts, interactive code, network calls, or secret loading. Automation scripts should receive explicit dependencies from launchers/configs rather than sourcing user profiles. When a deterministic environment is needed, construct variable allowlists and pin runtime/tool versions in the deployment setup.

## 11. Dry-run, check mode, and preview

### 11.1. Three distinct modes

- **Dry-run:** describes planned changes without applying those mutations.
- **Check:** verifies whether current state complies with policy; may exit nonzero on drift.
- **Apply:** performs reconciliation to reach target state.

Never offer a `--dry-run` option that still calls mutating APIs, creates cloud resources, or writes temp files to public locations undocumented. Read operations needed for previewing may still run; describe the exact scope clearly.

### 11.2. Previews must mirror apply logic

If dry-run and apply use two disconnected code branches, displayed plans diverge from real actions. Prefer:

1. Build a **plan** from current state and desired state.
2. Render the plan for dry-run.
3. Apply that exact plan or re-verify preconditions immediately before applying.
4. Check postconditions after apply.

In fast-changing systems, plans can go stale; enforce optimistic concurrency/version checks or appropriate locks.

### 11.3. Dry-run must never pretend to have applied

A CLI should output `status=would-create`/`would-update` instead of `status=done`. When CI needs the resource to actually exist, dry-run **cannot** replace apply or check. Define dry-run exit status explicitly: "valid plan" does not mean the resource was created.

### 11.4. `--force` is not the opposite of dry-run

`--force` typically bypasses guardrails like overwrite warnings or confirmations; it does not mean "apply plan". Review every force flag per operation: which resources get overwritten, are backups taken, is the target verified, and is the caller authorized? Avoid a global `--force` flag covering unrelated side effects.

### 11.5. Test dry-run by postconditions

Do not assert only that stdout says `would-create`. Verify:

- Target remains absent after dry-run.
- Files and metadata did not change.
- Zero external mutating API calls/write events occurred.
- Zero unexpected prompts or credential requests occurred.
- The plan accurately reflects current state at test time.

## 12. Temporary files, atomic replacement, and cleanup

### 12.1. Avoid partially overwriting destination files

Pattern prone to partial state:

```bash
# RISK: process killed mid-write leaves destination truncated.
printf '%s\n' "$desired_content" > "$destination"
```

The shell opens/truncates the file before writing. If disk fills, the process is killed, or writing errors out, destination retains only partial contents.

### 12.2. Write a temp file in the same directory and rename

The sample below illustrates updating **one text file**. Run only inside an authorized test directory; calling it writes a file:

```bash
write_if_changed() (
    set -u
    local destination=$1
    local desired_content=$2
    local directory
    local temporary

    directory=${destination%/*}
    [[ $directory == "$destination" ]] && directory=.

    if [[ ! -d $directory ]]; then
        printf 'error: parent directory does not exist\n' >&2
        exit 2
    fi

    if [[ -L $destination ]]; then
        printf 'error: refusing to replace a symbolic link\n' >&2
        exit 2
    fi

    umask 077
    temporary=$(mktemp "$directory/.write.tmp.XXXXXX") || exit 1
    trap 'rm -f -- "$temporary"' EXIT

    printf '%s\n' "$desired_content" > "$temporary" || exit 1

    if [[ -f $destination ]] && cmp -s "$temporary" "$destination"; then
        exit 0
    fi

    mv -f -- "$temporary" "$destination" || exit 1
    trap - EXIT
)
```

### 12.3. Why keep the temporary file on the same filesystem?

Same-filesystem rename normally offers **atomic visibility**: observers see either the old file or the new file, never a half-copied file. Across filesystems, `mv` may fall back to copy-then-unlink, losing atomic rename semantics. Network filesystems and certain storage layers follow custom semantics; check platform docs.

### 12.4. Compare before replacing

If destination already has identical contents, the function exits without renaming the temp file over it. That preserves destination modification time and metadata. Note that a temp file was still allocated; the cleanup trap deletes it on exit.

### 12.5. File permissions after atomic replacement

`umask 077` paired with `mktemp` normally creates a temp file readable/writable only by the current user on Unix-like systems. On rename, the target inherits the temp file's mode and owner, **not automatically preserving** old ACLs, owner, or permissions. If the destination requires specific permissions, set and verify them on the temp file prior to publish. Never write secrets into a broadly readable temp file and tighten permissions afterward.

### 12.6. Atomic rename is not a full transaction

- Does not atomically update multiple files together.
- Does not roll back side effects already sent over network/APIs.
- Does not guarantee power-loss durability unless flush/`fsync` is handled per requirements.
- Does not stop two processes from racing to replace the same file; locks or version checks are needed.
- Does not replace checking symlinks, parent directories, and permissions.

### 12.7. Cleanup when scripts are interrupted

`trap` cleans up temp files on normal exit and certain signals:

```bash
temporary=''
cleanup() {
    if [[ -n $temporary ]]; then
        rm -f -- "$temporary"
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
```

This is a **cleanup template**, not a guarantee against every signal/kill. `SIGKILL`, power loss, kernel crashes, and filesystem errors skip traps. Subsequent runs must identify and handle stale temp files by **naming, owner, age, locks, and policy** rather than blindly deleting anything that looks temporary.

## 13. Locks and concurrent execution

Sequential idempotency does not prove safety when **two instances run simultaneously**. Both can see a missing target and create/update it together, or fire duplicate requests.

### 13.1. Check-then-act races

```text
Process A: sees resource does not exist
Process B: sees resource does not exist
Process A: creates resource
Process B: creates resource again
```

An `if` before a command is not a lock. Use atomic operations, unique constraints, optimistic concurrency/versions, or proper locking at the state owner.

### 13.2. `flock` on Linux/Unix where supported

```bash
# Illustrative example; parent directory/lock path must be properly managed.
exec 9>"/var/lock/example-job.lock"
if ! flock -n 9; then
    printf 'error: another instance is running\n' >&2
    exit 75
fi

# Critical section: audited, rerunnable operations.
```

`flock` is not a POSIX builtin and is unavailable on some OSes/filesystems. Locks attach to open file descriptors; **the mere existence of a lock file does not prove a lock is held**. Never delete lock files casually afterward, as another process may be locking that inode.

### 13.3. Lock directories

`mkdir "$lockdir"` can serve as an atomic lock-directory primitive on some filesystems. Yet a crash leaves a stale lock directory; PIDs get reused; separate hosts do not share PID namespaces. Owner metadata, timeouts, stale-lock policies, and controlled recovery are required.

### 13.4. Lock must wrap the exact state transition

Wrapping only the check and not the update leaves the race open. Overly wide locks serialize jobs needlessly. Scope locks to **resource/operation identity**, hold across the critical transition, and ensure automatic release on exit when supported by the primitive.

### 13.5. Distributed locks add extra assumptions

Single-host locks do not coordinate across two hosts. Distributed locks rely on clocks, leases, consensus, timeouts, and failure detection. Whenever the state owner supports **unique constraints, compare-and-swap, transactions, or idempotency keys**, those stay far closer to true state semantics than hand-rolled file locks.

## 14. Retries, interruptions, and partial state

### 14.1. Retries are safe only when you know what happened

Suppose a script sends a resource-creation request, the server commits, and the response times out. The client sees a timeout without knowing whether the server committed. Retrying with a fresh request creates a duplicate.

Before retrying:

1. Determine whether the operation is idempotent.
2. Is there a stable operation ID / idempotency key?
3. Can you query server state to check postconditions?
4. If outcome is unknown, can retrying cause duplicates or data loss?
5. Does the backoff/retry policy cap attempts and total duration?

### 14.2. Idempotency keys must stay stable for the same logical operation

Generating a fresh UUID per retry makes the server see a brand-new operation. Derive the key from **job/run/resource/operation identity** and preserve it across retries; avoid embedding raw secrets or personal data in the key. The server must store key, scope, outcome, and appropriate retention.

### 14.3. Do not retry every error code

| Outcome category | Appropriate handling |
| --- | --- |
| Validation/usage error | Do not retry; fix input |
| Authn/authz error | Do not retry infinitely; fix credentials/permissions |
| Rate limit / transient network | Retry per server guidance with backoff and jitter |
| Timeout after side-effecting request | Query operation ID/state before retrying |
| Disk full / permissions | Normally do not retry immediately; fix environment |
| Conflict / concurrent update | Read state/version then decide whether to retry |
| User cancellation | Never auto-retry |

Specific exit codes depend on the program's contract; never assume `1` is always transient or `2` is always permanent across tools.

### 14.4. Bounded backoff

A retry loop should enforce:

- Max attempt count or deadline.
- Exponential backoff with jitter when multiple clients retry together.
- Classification of retryable errors.
- Idempotency/deduplication for side effects.
- Logging operation ID and attempt number without secrets.
- Cleaning up/canceling child processes on deadline expiration.

Unbounded retries cause load storms and prolong outages.

### 14.5. Interruption between steps

Multi-step scripts need state/markers to track completed steps. Update markers **after** a step commits; writing markers early tricks reruns into skipping unfinished work after a crash. Writing markers afterward still leaves a crash window between commit and marker update requiring transactions, idempotency keys, or reconciliation.

### 14.6. `trap` does not cover every termination mode

`trap` can run cleanup on `INT`/`TERM` depending on shell/context. `SIGKILL`, power loss, OOM kills, and runtime crashes skip cleanup. Design so **stale state can be detected and recovered**, instead of assuming traps always fire.

## 15. PowerShell: `-WhatIf`, `ShouldProcess`, and prompt-free execution

PowerShell provides a built-in pattern for mutating functions/cmdlets: `SupportsShouldProcess` and `$PSCmdlet.ShouldProcess()`.

### 15.1. Function ensuring a directory exists

```powershell
function Ensure-Directory {
    [CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'Medium')]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateNotNullOrEmpty()]
        [string] $Path
    )

    if (Test-Path -LiteralPath $Path) {
        if (-not (Test-Path -LiteralPath $Path -PathType Container)) {
            throw [System.IO.IOException]::new(
                'Target exists but is not a directory.'
            )
        }
        "status=present path=$Path"
        return
    }

    if ($PSCmdlet.ShouldProcess($Path, 'Create directory')) {
        New-Item -ItemType Directory -Path $Path -Force -ErrorAction Stop |
            Out-Null
        "status=present path=$Path"
    }
    else {
        "status=would-create path=$Path"
    }
}
```

This PowerShell function runs in the current session. `New-Item -Force` executes only when `ShouldProcess` returns true; `-WhatIf` makes the function report planned action without creating the directory. `Out-Null` keeps `New-Item`'s returned object out of the success stream so the output contract stays clean.

### 15.2. Testing `-WhatIf` and then running twice

```powershell
$target = Join-Path ([System.IO.Path]::GetTempPath()) 'demo-rerun-parent\ready'

Ensure-Directory -Path $target -WhatIf
Test-Path -LiteralPath $target

Ensure-Directory -Path $target
Ensure-Directory -Path $target
```

Expected results:

- `-WhatIf` run: reports `would-create`; `Test-Path` returns `$false` if target was absent.
- First apply: creates directory and reports `present`.
- Second apply: creates no new resource, still reports `present`.

**Note:** This uses a name under the temp directory. If that name already exists from prior runs, pick a distinct test name rather than deleting an unknown target. `-WhatIf` is a preview and does not guarantee apply will succeed.

### 15.3. `-Confirm` can trigger prompts

`SupportsShouldProcess` also enables `-Confirm`, letting callers request interactive confirmation. In unattended jobs, never pass `-Confirm`, and design functions/entrypoints to need no prompts. `-WhatIf` is preview mode. Never disable `ConfirmImpact` or bypass `ShouldProcess` just to silence warnings on destructive actions.

### 15.4. PowerShell non-interactive invocation

Automation can invoke `pwsh -NoProfile -NonInteractive -File ...` on PowerShell 7, or `powershell.exe -NoProfile -NonInteractive -File ...` on Windows PowerShell. Verify the real executable, version, and supported flags. `-NonInteractive` blocks interactive prompts rather than supplying missing parameters automatically.

### 15.5. Error handling and exit status at the entrypoint

In PowerShell, library functions can `throw`, while the `.ps1` entrypoint maps errors to contracted exit codes:

```powershell
try {
    Ensure-Directory -Path $Path
    exit 0
}
catch [System.ArgumentException] {
    [Console]::Error.WriteLine('error: invalid input')
    exit 2
}
catch {
    [Console]::Error.WriteLine('error: operation failed')
    exit 1
}
```

This is an **entrypoint structural pattern**; declare `$Path`/parameters before use. `exit` terminates the process/script host; avoid running directly in an interactive session unless you want the session to close. In PowerShell object pipelines, never confuse success output streams with native stdout bytes.

### 15.6. `-Force` is not `-WhatIf`

`-Force` alters how a cmdlet handles certain conditions/confirmations; it never previews. `-WhatIf` describes changes without applying them. In reviews, distinguish each switch and check cmdlet help; semantics vary across commands.

## 16. Layered review checklist

### 16.1. Inputs and defaults

- Does every required input have an explicit option or config key?
- Are unset and empty string distinguished?
- Is precedence across CLI, environment, config files, and defaults documented?
- Are inputs bounded for size, encoding, path traversal, and control characters?
- When input is missing in non-interactive mode, does the script **fail fast** instead of prompting?

### 16.2. Side effects and reruns

- List every file, directory, account, resource, API, message, and database the script can mutate.
- For each side effect, identify its identity and desired state.
- Does a second run create duplicates, appends, increments, or metadata updates?
- If the process crashes mid-step, how does the next run detect and reconcile?
- Do retries use operation IDs, idempotency keys, or transactions?
- Can two concurrent instances race or overwrite each other?
- When locks are used, are they properly scoped and paired with stale-lock recovery?

### 16.3. Non-interactive behavior

- Are there any `read`, `select`, `Read-Host`, `pause`, editors, pagers, or browser dialogs?
- Can child tools prompt for credentials, host keys, confirmations, or package configs?
- Is stdin a data stream or interactive input? Could it be misread?
- Is `--no-input` enforced along all execution paths?
- Is `--yes` narrowly scoped, explicit, and caller-supplied?
- When a required choice is missing, does the script return a clear error code and message?

### 16.4. Outputs and observability

- Does stdout follow a stable schema free of progress/debug noise?
- Does stderr hold diagnostics without mixing data?
- Are exit statuses documented and captured right after commands?
- Do logs include operation ID, attempt, stage, and resource identity without secrets?
- Does dry-run clearly report `would-*` instead of pretending to have applied?

### 16.5. Runtime and environment

- Are interpreter and version explicit?
- Do PATH/CWD/config/profiles introduce hidden dependencies?
- Do locale/timezone/umask alter outputs or permissions?
- Do permissions/ACLs/identities follow least privilege?
- Does the script run cleanly in a sanitized environment or matching CI runner?

### 16.6. Recovery and cleanup

- Are temp files, locks, child processes, and file descriptors cleaned up?
- If cleanup cannot run (SIGKILL/crash), how does the next run handle stale state?
- Are partial outputs prevented from publishing?
- Could retries duplicate side effects?
- Is there rollback, compensation, or recovery if the final step fails?

## 17. Reproducible review workflow

### 17.1. Static review

Read the script end to end, marking:

1. Entry point, interpreter, version, and options.
2. Input sources: argv, stdin, environment, config, network.
3. Every command creating, modifying, deleting, sending, or committing.
4. Prompts and external tools capable of interaction.
5. Exit points, `set -e`, `pipefail`, traps, and error handlers.
6. Temporary paths, lock files, and background processes.
7. Output channels and log fields.

Searching keywords like `read`, `select`, `Read-Host`, `pause`, `>>`, `touch`, `mkdir`, `rm`, `mv`, `cp`, `curl`, `ssh`, `sudo`, `git`, `trap`, `flock`, and `eval` helps orient you, yet **never replaces reading control flow**. A differently named helper function can still prompt or mutate state.

### 17.2. Testing in isolated fixtures

- Use a test-created, test-owned temp directory.
- Snapshot initial state for comparison.
- Run once and verify postconditions.
- Run a second time and verify state stays unchanged aside from documented effects.
- Run `--dry-run` and verify zero mutations.
- Run with closed stdin and a timeout to catch prompts/hangs.
- Test missing, invalid, empty, space-containing, and control-character inputs.
- Inject failures strictly into test-owned helpers/processes.
- Clean up strictly test resources without broad wildcards.

### 17.3. Testing reruns after interruption

You do not need to kill production processes to test. Design fixtures that pause/stop cleanly after each phase:

| Stop point | State to inspect | What the next run must do |
| --- | --- | --- |
| Before side effects | Zero changes | Run normally |
| After creating parent directory | Parent exists | Continue creating/checking child |
| After creating temp file | Temp unpublished | Safely clean/reconcile temp |
| After atomic rename | New destination exists | Verify content, skip rewrite if matching |
| After server commit, before response | Server may have committed | Query operation ID, do not create duplicate |
| After publish, before marker write | Output already published | Deduplicate or verify publication |

### 17.4. Testing concurrency

When concurrent runs are supported, launch two instances against a fixture and verify:

- Only one resource per identity exists.
- Output files are never interleaved or truncated.
- Lock losers return documented status or wait per timeout.
- No stale lock blocks forever after process failure without recovery.
- Zero duplicate API events occur.

Never inject concurrency on production resources. If test filesystem/DB/service semantics differ from production, document the limitation.

### 17.5. Non-interactive test with closed stdin and timeout

On systems with GNU `timeout`:

```bash
timeout 10s bash ./ensure-dir.sh --path "$target" </dev/null
```

If the command blocks waiting for input, the timeout catches it. `timeout` is not a universal POSIX utility; on Windows use an appropriate runner timeout or job control. Timeouts prove only **no hang past the threshold**, not absence of hidden logic picking bad defaults silently.

### 17.6. Verifying zero unwanted change on the second run

Tests can capture:

- Target directory exists with the expected resource type.
- Listing of child items.
- File contents and checksums.
- Preserved metadata (mode/owner/mtime) where required by contract.
- Resource/event counts in service tests.
- stdout/stderr/status.

Never inspect only `mtime`: a script can rewrite identical contents while changing metadata. Conversely, log/audit timestamps can legitimately update even when resource state is idempotent.

### 17.7. Reporting review results

A strong review comment includes:

1. **Finding:** exact repeatable mutation or prompt/hang behavior.
2. **Trigger:** condition causing the failure.
3. **Impact:** duplicates, partial state, hung job, data loss, or wrong status.
4. **Evidence:** test, line, function, or process contract.
5. **Recommendation:** idempotent operation, explicit inputs, locking, transactions, or output contract.
6. **Validation:** tests executed, runtime/version, and unverified limits.

Never write "script is safe" broadly without defining the threat model, state, and environment.

## 18. Quick diagnostic table

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| First run passes, second errors "already exists" | Script ignores pre-existing desired state | Check prior state and postcondition handling |
| Every rerun appends another line | Append used instead of replace/upsert | Audit `>>`, API inserts, event deliveries |
| Retry creates duplicate resources | Request lacks idempotency key | Check operation ID / server-side uniqueness |
| CI hangs at `"Continue?"` | `read`/child prompt waiting on stdin | Close stdin, add timeout, inspect child tools |
| Script eats first record from pipe | Used stdin for confirmation | Separate data stream from interaction channel |
| `[[ -t 0 ]]` false yet job hangs | Child/GUI/another TTY prompted | Inspect all external tools and descriptors |
| Dry-run still creates resources | Preview branch performs side effects | Assert postconditions and mock API/write calls |
| Dry-run says `would-create`, apply fails | Preview skipped permission/quota/race checks | Inspect apply errors; previews are not guarantees |
| Works on laptop, wrong path in CI | Relative path / CWD mismatch | Pin cwd or resolve roots explicitly per contract |
| Same script picks different binary | Different PATH/aliases/functions/profiles | Inspect executable resolution and versions |
| File truncated on crash | Direct write to destination | Temp + verify + atomic replace where supported |
| Temp files remain after crash | SIGKILL/power loss skipped traps | Stale-temp policy, age/owner/lock validation |
| Two instances overwrite each other | Check-then-act race | Locks, versions, or unique constraints |
| Lock file remains after job | Lock existence differs from active lock | Check descriptor/primitive, never delete blindly |
| Job picks `production` on missing input | Dangerous fallback default | Require explicit environment, fail fast |
| `--yes` approves too many actions | Unbounded global confirmation flag | Scope confirmations per action |
| Rerun resends emails/webhooks | Non-deduplicated side effect | Idempotency keys / receiver dedupe |
| Second run changes mtime on same content | Unconditionally rewrites file | Compare contents before replacing |
| New file has different permissions | Atomic replace swaps inode/metadata | Set/verify mode, owner, ACLs before publish |
| Sourced script leaks vars/functions | Sourcing is not process execution | Run executable/process or design clean library |
| `-WhatIf` output mistaken for apply | Planned vs actual states blurred | Emit `would-*` and explicit exit contracts |

## 19. Exercises with worked solutions

Exercises use `ensure-dir.sh` from Section 6 and `Ensure-Directory` from Section 15. If you have not saved the files, answer by reading the code; never create or delete real resources just for the exercises.

### Exercise 1 — Definition of idempotency

**Prompt:** Write the formula for an idempotent operation and explain it in one sentence.

**Solution:** \(f(f(S)) = f(S)\). Once the operation brings state to the desired state, applying the same operation again makes no further change to the target state.

### Exercise 2 — Is `mkdir -p` rerunnable?

**Prompt:** Does running `mkdir -p -- "$target"` twice on a valid directory path create two separate directories?

**Solution:** No. The same path still points to the existing directory; the command ensures existence. However, permissions/owner/ACLs are not reconciled and races/symlinks still need review.

### Exercise 3 — Is append idempotent?

```bash
printf 'ready\n' >> state.log
```

**Solution:** No if each run adds another line. The second run creates a duplicate record. If the log is intentional event history, event identity/deduplication is needed across retries.

### Exercise 4 — Re-running `ensure-dir.sh`

**Prompt:** Target is absent on run 1 and present on run 2. What are both expected outcomes?

**Solution:** Both exit `0` with stdout `status=present path=...`. Run 1 runs `mkdir -p`; run 2 detects the existing directory and creates no new resources.

### Exercise 5 — Did dry-run create the directory?

**Prompt:** `ensure-dir.sh --path "$target" --dry-run` prints `status=would-create`. Can we conclude the target exists?

**Solution:** No. That is only a plan. Check `[[ -d $target ]]` after dry-run to confirm the filesystem stayed untouched.

### Exercise 6 — Target path is already a file

**Prompt:** Why does the script return `2` instead of deleting the file and creating a directory?

**Solution:** An existing file is a state conflict. Auto-deleting it would be an unauthorized destructive side effect. The script fails clearly so the caller decides.

### Exercise 7 — Does non-interactive mean auto-confirm?

**Prompt:** CI has no terminal. Should every prompt default to `yes`?

**Solution:** No. `--no-input` means do not prompt; fail if a required decision is missing. `--yes` is explicit authorization for a described action, not bypassing all guardrails.

### Exercise 8 — `stdin` carrying records

**Prompt:** A script runs `producer | process-items.sh` and then calls `read -p 'Continue?'`. What is the risk?

**Solution:** `read` can consume the first data record or block; stdin is the data channel. Separate confirmation from data stdin or disallow prompts in non-interactive mode.

### Exercise 9 — TTY detection

**Prompt:** `[[ -t 0 ]]` returns false. Are we certain nothing in the process tree can prompt?

**Solution:** No. A child might open `/dev/tty`, a GUI, or another input channel, or hold another pseudo-terminal. TTY checks are only hints; audit all external tools too.

### Exercise 10 — Why is `CI=true` insufficient?

**Solution:** `CI` is a convention lacking uniform semantics across runners and tools. Provide explicit `--no-input`/contracts, test closed stdin, and configure child tools directly.

### Exercise 11 — API timeout after server commit

**Prompt:** The client misses the response. What can retrying with a fresh POST cause?

**Solution:** The server may already have committed; a fresh request creates a duplicate. Use a stable idempotency key and inspect operation state before retrying.

### Exercise 12 — Temp file on a different filesystem

**Prompt:** Why does creating a temp file in `/tmp` and calling `mv` to the destination mount not guarantee an atomic rename?

**Solution:** Both paths may live on different filesystems; `mv` falls back to copy-then-unlink rather than an atomic rename. Create temp files in the destination directory/filesystem whenever atomic replacement is required.

### Exercise 13 — Does a cleanup trap handle SIGKILL?

**Solution:** No. SIGKILL, power loss, and kernel crashes bypass shell traps. Design stale-state recovery on subsequent runs rather than counting on cleanup always finishing.

### Exercise 14 — Two processes check path absence together

**Prompt:** Both pass `if [[ ! -e $target ]]`. What can happen?

**Solution:** Check-then-act race; both attempt creation or one hits a conflict. Use atomic operations, locks/version checks, or unique constraints at the state owner.

### Exercise 15 — `flock` and lock files

**Prompt:** `/var/lock/job.lock` remains after a job exits. Does that mean the job is still running?

**Solution:** No. `flock` normally locks an open file descriptor/inode; the path can remain on disk while unlocked. Never delete lock files recklessly, or you risk races across inodes.

### Exercise 16 — How do PowerShell `-WhatIf` and `-Confirm` differ?

**Solution:** `-WhatIf` previews without applying changes guarded by `ShouldProcess`. `-Confirm` requests interactive confirmation; never pass `-Confirm` in unattended jobs unless a defined confirmation mechanism exists.

### Exercise 17 — Why does `New-Item` need `Out-Null`?

**Solution:** The cmdlet emits an object onto the success stream. When a CLI promises a strict `status=...` line, extra objects break the output contract; `Out-Null` suppresses that object.

### Exercise 18 — Same content yet mtime changes

**Prompt:** A script rewrites a file with identical contents on every run. Is it idempotent?

**Solution:** It may be idempotent on **file content**, yet not on observable metadata like modification times, audit events, or downstream rebuild triggers. When `mtime` must stay stable, compare before replacing.

### Exercise 19 — Relative paths in CI

**Prompt:** `mkdir -p ./output` builds the expected path locally yet the wrong path on a runner. Why?

**Solution:** Different CWD. Resolve roots from configuration/launchers or explicit paths rather than assuming scripts run from their own directory.

### Exercise 20 — Reviewing a deployment script

**Scenario:** A script prompts for environment, creates a resource via API, writes a config file, and sends a notification. The job may retry on timeouts.

**Proposed solution:**

1. Replace prompts with mandatory parameters/config; fail in non-interactive mode when missing.
2. Derive stable operation IDs and idempotency keys for the API; server must deduplicate.
3. Read existing resource state and reconcile desired state instead of blindly creating anew.
4. Write config to a safe same-filesystem temp file, validate, compare, and atomically replace where supported.
5. Set explicit permissions/owner/ACLs; keep secrets out of logs and broadly readable temp files.
6. Send notifications using event IDs/deduplication policies; never resend solely on client timeout.
7. Guard concurrency with proper transactions/locks and stale-lock recovery.
8. Verify postconditions after each phase; commit markers only at the right moment.
9. Test no-mutation dry-run, closed stdin, timeouts, retry after partial failure, and concurrent runs.
10. Log stage status, operation ID, attempt, and error category without credentials.
11. Publish deployment/config only after all validations pass; define compensation/rollback per contract.
12. Run regression suite against exact target shell, OS, runtime, and permissions before production.

**Acceptance criteria:** Reruns after timeouts create zero duplicate resources or notifications, leave zero partial configs, never hang on prompts, and emit verifiable per-phase evidence.

## 20. Takeaways and handoff checklist

### 20.1. Core principles

- **Rerun safety and non-interactive execution are distinct properties.** A script can skip prompts yet still emit duplicates; or stay idempotent yet hang waiting for a user.
- **Idempotency tracks target state:** \(f(f(S)) = f(S)\). Define which state must stay stable and which side effects may repeat.
- **Prefer reconciling desired state.** Inspect current state, change only differences, and assert postconditions.
- **Appends, increments, creates, sends, and publishes usually need identity/deduplication.** Never retry blindly without checking whether the server committed.
- **Non-interactive does not mean auto-approve.** Fail clearly on missing inputs; `--no-input` differs from `--yes`.
- **Stdin can carry data.** Never share the data stream for confirmations; TTY detection is only a hint.
- **Audit child tools for prompts too.** Git, SSH, sudo, editors, pagers, package managers, and cloud CLIs can block for input even if your script lacks `read`.
- **Dry-run is a preview, not a transaction.** It does not prove permissions, quotas, or race-freedom, and must never report "applied".
- **Environment affects outcomes.** Specify CWD, PATH, HOME, locale, timezone, umask, profiles, and identity.
- **Temp + compare + atomic replace reduces partial files.** Allocate temp on the same filesystem, manage modes/ACLs, check symlinks, and understand atomicity limits.
- **Traps have limits.** SIGKILL, power loss, and crashes skip cleanup; include stale-state recovery.
- **Idempotency does not remove concurrency hazards.** Use atomic ops, locks, version checks, unique constraints, or state-owner transactions.
- **Retries need caps and error classification.** Use stable idempotency keys, backoff/jitter, and postcondition checks.
- **Measure state rather than logs alone.** Verify content, checksums, counts, and metadata instead of trusting `"success"`.
- **Test first run, second run, dry-run, closed stdin, timeout, partial failure, and concurrent runs** in controlled fixtures.
- **Keep secrets out of argv, prompt transcripts, temp files, and logs.** Use secret managers, credential providers, and redaction.

### 20.2. Short code review checklist

| Group | PASS criteria |
| --- | --- |
| Contract | Inputs, defaults, outputs, statuses, and side effects documented |
| Rerun | Second run creates no unintended duplicates |
| Retry | Post-commit timeouts can recognize the prior operation |
| Partial failure | Next run reconciles intermediate state |
| Concurrency | Two instances cannot overwrite or double-commit |
| Non-interactive | Zero undocumented prompts; closed stdin terminates |
| Explicit decisions | Missing inputs fail; no auto-yes |
| Dry-run | Zero mutations and never pretends to apply |
| Environment | CWD/PATH/locale/umask/identity explicit |
| Files | Temp files, permissions, atomicity, symlinks, cleanup reviewed |
| Child tools | Prompts, editors, pagers, credential flows controlled |
| Logs | Operation/stage IDs logged without secrets |
| Validation | First run, second run, failure, timeout, CI tested |
| Recovery | Locks, temp files, partial outputs have stale-state policies |

### 20.3. Sample review questions

When reading any script, ask:

1. "If this job re-runs right after succeeding, **what else changes**?"
2. "If the server committed yet the client timed out, **how do we know before retrying**?"
3. "If stdin is closed with no TTY, **how does the script exit**?"
4. "If `--environment` is omitted, **does it guess production**?"
5. "If killed after writing temp yet before rename, **how does the next run clean up**?"
6. "If two instances run simultaneously, **what protects the critical section**?"
7. "Does dry-run truly mutate nothing, and does its output state it is only a plan?"
8. "Which statuses, data contracts, and stages does the caller verify?"

## References

Consult official references matching the specific OS, shell, and version:

- [GNU Bash Reference Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): `read`, `shift`, `getopts`, `trap`, and builtins.
- [GNU Bash Reference Manual — Bash Conditional Expressions](https://www.gnu.org/software/bash/manual/html_node/Bash-Conditional-Expressions.html): file/directory tests, symbolic links, and file descriptors.
- [GNU Coreutils — `mkdir` invocation](https://www.gnu.org/software/coreutils/manual/html_node/mkdir-invocation.html): creating directories and `-p`.
- [GNU Coreutils — `cmp` invocation](https://www.gnu.org/software/diffutils/manual/html_node/Invoking-cmp.html): comparing file contents.
- [Linux man-pages — `rename(2)`](https://man7.org/linux/man-pages/man2/rename.2.html): Linux rename semantics and filesystem limits.
- [Linux man-pages — `flock(2)`](https://man7.org/linux/man-pages/man2/flock.2.html): advisory file locks and file descriptors.
- [The Open Group — POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): shell environment, redirections, traps, and command execution.
- [Microsoft Learn — `SupportsShouldProcess`](https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/adding-shouldprocess-support-to-cmdlets): `ShouldProcess`, `-WhatIf`, `-Confirm`.
- [Microsoft Learn — `about_Preference_Variables`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): `ConfirmPreference`, error preferences, and related behavior.
- [Microsoft Learn — PowerShell command-line options](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe): Windows PowerShell launch flags.
- [Microsoft Learn — `about_Pwsh`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh): PowerShell 7+ launch flags.
- [RFC 9110 — HTTP Semantics, Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#name-idempotent-methods): HTTP method idempotency.
- [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): idempotency tokens and retries in distributed systems.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting secret lifecycles and limiting exposure.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): designing logs, excluding sensitive data, and controlling access.

**Conclusion:** A well-reviewed script proves **the next run is safe** and **it needs nobody standing by to proceed**. Define desired state, handle retries/concurrency/partial failures, build explicit non-interactive contracts, control the environment, and test with fixtures. Whenever a required choice or side effect lacks caller authorization, stop cleanly with a clear error rather than guessing.
