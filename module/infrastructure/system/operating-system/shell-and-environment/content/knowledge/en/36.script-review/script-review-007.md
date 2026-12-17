# Reviewing Temporary Files and Data Mutation Scope

> **Chapter:** Script Review
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell to automate work safely and testably.

A script of just a few lines can destroy more data than a large application. For example, a script creates a temporary file in a shared directory with a predictable name, writes to it, and then runs `mv` to replace an existing config file; an error mid-way replaces the config with incomplete data. Another script builds a target path via string concatenation, checks "starts with workspace directory", and runs `rm -rf`; `/srv/jobs-old` still starts with `/srv/jobs` yet **does not lie inside the allowed root**. Even when the source file is read properly, a `>` redirection can wipe the destination file **before** the data-producing command succeeds.

In script review, the question is not merely "does the code run?" but **"exactly which objects can this script modify, when, under whose permissions, and what does it do on failure?"**. For temporary files, reviewers must examine naming, creation location, owner/permissions, contents, collision and link-attack defenses, write/commit order, cleanup, retention, and recovery. For data mutation scope, reviewers must inspect every write operation, redirection, wildcard, current working directory, symlink/junction/mount, concurrently modifiable parent directories, process privileges, check-to-use races, and blast radius upon interruption.

This article presents a methodology for reading and evaluating scripts in POSIX sh/Bash, PowerShell, CMD, and Python, complete with diagrams, before/after examples, dummy-data labs, error matrices, checklists, and answered questions. The goal is building an **evidence-based review**: pinpointing real impact paths, identifying invariants to preserve, proposing minimal fixes, and verifying with safe tests. Snippets involving delete/move operate strictly in an isolated temporary workspace, **never requiring real data**, system ACL edits, or privilege escalation.

## 1. Learning objectives

After this lesson, learners can:

1. Describe the temp-file lifecycle: allocate, populate, validate, publish, cleanup, and recover.
2. Distinguish app-managed temp files, shared temp directories, and staging files for publication.
3. Spot every write side effect in a shell script, including redirections occurring before commands start.
4. Build a "write-set" of files, directories, symlinks, mounts, caches, and logs a script can modify.
5. Distinguish `mktemp`, hardcoded filenames, and tempfile APIs with differing guarantees.
6. Explain risks of predictable temp filenames, symlink attacks, and TOCTOU.
7. Apply `umask 077` appropriately without mistaking it for full authorization.
8. Distinguish file permissions, directory permissions, and parent-directory access rights.
9. Audit safety of `TMPDIR`, HOME, workspaces, and writable directories.
10. Design cleanup via `trap`/`finally`/context managers while stating cleanup limits clearly.
11. Never delete against an empty variable, root path, or unverified path.
12. Distinguish string path prefixes from path-component ancestor relationships.
13. Recognize `..`, absolute paths, drive-relative paths, and canonicalization.
14. Audit rules for following symlinks/junctions/reparse points and crossing mount boundaries.
15. Distinguish lexical scope checks from object-identity checks at operation time.
16. Analyze races between path checks and real write/delete steps.
17. Explain why same-filesystem rename differs from cross-filesystem copy-then-delete.
18. Audit overwrite, append, truncate, delete, and recursive traversal operations.
19. Spot risks of overly broad wildcards, option parsing, and filenames with spaces/newlines/leading `-`.
20. Evaluate secret protection in temp files and debug logs.
21. Evaluate safety of backups, staging, rollback, and data retention policies.
22. Test mid-flight failures: nonzero exits, signals, disk full, permission denied, and process crashes.
23. Write review comments specifying reproduction conditions, severity, and concrete fixes.
24. Use test harnesses generating dummy data without touching production filesystems.
25. Separate source review from runtime tracing, and understand the limits of static checks.
26. Evaluate scripts across CI, containers, service accounts, and Windows PowerShell/CMD.
27. Verify real exit statuses and postconditions instead of trusting printed `"SUCCESS"` logs.
28. Build checklists and defensible approve/block decisions for data mutations.

## 2. Central question: what can this script change?

A reviewer should map out the **intended write-set** before reading individual commands deeply. Example:

```text
Allowed workspace:
  /work/report-job-42/

Inputs (read only):
  /work/report-job-42/source.csv

Temporary outputs:
  /work/report-job-42/.stage-<random>/

Published outputs:
  /work/report-job-42/results/report.json

Forbidden:
  /work/report-job-41/
  /work/report-job-42/source.csv
  /work/report-job-42/.. (workspace parent)
  /etc/, /home/other-user/, /srv/production/
```

Illustrative paths express **policy**, not real paths to create. Reviews must know what establishes the allowed root, which targets may be newly created, which may be overwritten, which file types are accepted, and what conditions force a safe stop.

If you cannot answer "**what can this script modify**", never approve merely because the code is short or contains `set -e`.

## 3. Safe review diagram

```mermaid
flowchart TD
    A["Read business goal\nand authorized scope"] --> B["List read-set/write-set\nincluding stdout redirection, logs, cache"]
    B --> C["Identify trusted root,\nuser/permissions and runtime"]
    C --> D["Trace path from input\nthrough expansion and resolution"]
    D --> E{"Path/identity/link\nwithin policy?"}
    E -->|No or unclear| F["FAIL CLOSED\ndo not run operation"]
    E -->|Yes| G["Check temp creation\nmode, uniqueness, content"]
    G --> H["Check staging/validation\nand publish timing"]
    H --> I["Check cleanup,\nfailure recovery and concurrency"]
    I --> J["Test in temp workspace\nwith dummy data"]
    J --> K{"Status + postconditions\nvalid and bounded?"}
    K -->|No| L["Fix and re-review"]
    K -->|Yes| M["Record evidence + residual risks\napprove per authority"]
```

This diagram outlines a review workflow, not a claim that a single canonical-path check prevents every race. With untrusted concurrent writers, handle/dirfd-based operations and strict permission controls may be mandatory.

## 4. Classifying operations by data impact

| Code indicator | What can it change? | Review question |
| --- | --- | --- |
| `>` or `1>` | Creates or **truncates** a file. | Is overwriting the destination allowed? |
| `>>` | Creates or appends to a file. | Any races, concurrent writers, or log rotation? |
| `2>`, `&>` | Writes error file; can truncate. | Do logs contain secrets; is the path safe? |
| `cp`, `install` | Creates/overwrites/copies metadata. | From where to where; preserve ACLs? |
| `mv`, `rename` | Renames; can overwrite. | Atomic within same filesystem or cross-device? |
| `rm`, `find -delete` | Deletes entries/trees. | Exact target, link/mount policy, restore? |
| `sed -i`, in-place editors | Rewrites contents, may create temp/backup. | Tool version, symlinks, metadata? |
| `tar`, `unzip`, archive extract | Creates many files/dirs. | `..`, absolute paths, symlinks inside archive? |
| `git clean`, `git reset --hard` | Removes files / alters working tree. | Repo scope, untracked data? |
| `rsync --delete` | Deletes entries at destination. | Source/dest trailing slashes and allowlist? |
| `chmod`, `chown`, `Set-Acl` | Modifies metadata/authorization. | Permitted rights and blast radius? |
| `tee`, `Out-File`, `Set-Content` | Writes or overwrites. | Actual redirect target, which encoding? |
| `mktemp`, `New-TemporaryFile` | Creates temporary file. | Path/ACL/cleanup correct? |
| `touch`, `mkdir` | Creates object or alters mtime. | Could it affect trees out of scope? |
| `pip install`, `npm`, build tools | Caches/build artifacts outside cwd. | Are HOME/temp/caches written? |

**Even a "read-only" script can still write logs, caches, lock files, and temp files.** Reviews must trace side effects of invoked tools, not only explicit lines in the script.

## 5. Four path categories to separate

In a data transformation job:

1. **Trusted root:** directory boundary from deployment config; never taken directly from raw user strings.
2. **Input path:** file read; may come from users yet needs ACL, existence, and type verification.
3. **Temporary/staging path:** intermediate storage managed by the job with cleanup and retention.
4. **Publish path:** where final output commits; needs conflict/overwrite policy.

Additional paths often overlooked: `TMPDIR`, `TEMP`, HOME, XDG cache, log destinations, debug dumps, lock/pid files, backup directories, archive extraction roots, and symlink targets.

**"Paths sharing a string prefix" does not mean "within the same permitted data scope".**

## 6. Standard lifecycle of a temporary file

| Phase | Invariant to uphold | Failures to test |
| --- | --- | --- |
| Allocate | Non-colliding name, proper owner/mode, trusted parent. | Name collision, permission denied. |
| Populate | Authorized writer only; data unseen before publish. | Disk full, IO error, partial write. |
| Validate | Content passes schema/checksum/count. | Invalid output, unexpected empty output. |
| Publish | Authorized destination, explicit overwrite policy. | Destination exists, cross-volume. |
| Cleanup | Only job-created files/dirs cleaned. | Missing temp, signal, concurrent change. |
| Recover | Clear handling of remaining stage/partial data on failure. | Crash, `kill -9`, host reboot. |
| Audit | Result matches true postconditions. | Printing SUCCESS before commit, lost status. |

**A trailing `rm` at the end of a script does not complete the lifecycle**, because the script can exit early, get killed, or publish may already have altered state.

## 7. Temporary files differ from staging files and backups

**Temporary file:** intermediate file with no business value after the job finishes, such as parser scratch output.

**Staging file:** unpublished result written and fully validated before becoming official output.

**Backup:** recovery copy kept for incident rollback with retention, access, and consistency rules.

All three may sit in the same directory yet **must never share one blind deletion rule**.

### Example

```text
results/report.json       ← published output
results/.report.tmp-XYZ   ← staged file
backups/report-v3.json    ← recoverable backup
```

If a cleanup function sweeps `backups` too, you lose rollback capability even after saving a copy.

## 8. Predictable temp filenames are a red flag

Suspicious pattern:

```sh
temp_file=/tmp/mytool.tmp
printf '%s\n' "$content" > "$temp_file"
```

The issue is not just collisions between concurrent jobs. An attacker or another process can pre-create the entry, plant a symlink, or exploit directory permissions depending on OS and policy.

Another problematic pattern:

```sh
temp_file="/tmp/mytool-$$"
```

PIDs are predictable, reusable, and grant no exclusive name ownership. Appending timestamps or `$RANDOM` still does not replace atomic exclusive creation.

**Use an API creating files/dirs atomically with non-colliding names and controlled permissions**, such as `mktemp`, `tempfile.NamedTemporaryFile`, `tempfile.TemporaryDirectory`, or platform equivalents.

## 9. `mktemp` must be checked for the exact implementation

On many Unix-like systems:

```sh
umask 077
workdir=$(mktemp -d "${TMPDIR:-/tmp}/review-lab.XXXXXXXX") || exit 1
```

`mktemp -d` creates a unique directory and exits nonzero on failure. Still:

- Exact options and template rules depend on implementation (GNU/BSD/BusyBox).
- `TMPDIR` might be an untrusted path, symlink, or separate mount.
- Shell command substitution does not prove the path was provisioned by the right owner if launcher trust boundaries are weak.
- `umask 077` governs newly created files honoring umask, without fixing ACLs/modes on existing files.
- Verify the directory was genuinely created with expected ownership/permissions in shared-writer environments.
- Using a hardcoded template inside an unapproved production root still leaves `mktemp` out of scope.
- Creating the directory successfully does not establish cleanup or retention.

**Never use `mktemp -u` as a safe reservation mechanism**: creating only a name without allocating the object invites races.

## 10. `umask 077` and temporary file modes

On POSIX-like systems, `umask 077` normally masks out group/other default permission bits when files/directories are created through standard modes.

For example, a process requesting mode `0666` is restricted by umask; many tempfile APIs already enforce tighter permissions.

### Limits

- ACLs, default ACLs, and security modules may require separate inspection.
- Existing files are not "secured" by changing umask afterward.
- Running `chmod` after predictable creation leaves a window where the file was broadly accessible.
- Parent directories can still be altered by other actors.
- File contents can leak via stdout/logs, swap, crash dumps, or backup tools.
- Windows permissions rely on ACLs/tokens rather than POSIX umask directly.
- Strict file modes do not replace encryption at rest if required by the threat model.

**Create atomically with tight permissions from the start**, rather than creating publicly and restricting later.

## 11. `TMPDIR`, `TMP`, `TEMP`: environment variables need a contract

Common variables:

```text
TMPDIR          Unix-like, used by many tools
TMP / TEMP      Windows, also checked by some POSIX-like tools
XDG_RUNTIME_DIR Unix user session-specific runtime area
```

They are not identical across all OSes, interpreters, or service managers.

### Review

- Does the variable come from a trusted deployment source or raw user input?
- Does the temp root exist and allow writes?
- Is the temp root on a suitable filesystem for staging/publish?
- Are directory permissions and owner appropriate?
- Are retention/cleanup quotas or disk limits enforced there?
- Could temp files holding secrets get backed up or logged?
- Does CI/container use dedicated mount volumes or read-only filesystems?
- If the temp dir is unavailable, does it fail cleanly or fall back to a dangerous path?

**Never fall back to `TMPDIR=/` or a production root just because `/tmp` lacked permissions.**

## 12. A dedicated temp directory per job beats shared temp files

An easier-to-review layout:

```text
trusted workspace/
  job-42/
    .temp-unique/
      data.part
      diagnostics.redacted
    published/
      result.json
```

Benefits:

- Clear boundary for staging data.
- Fewer collisions across jobs.
- Owner/permissions verifiable on the directory itself.
- Child paths stay within the job's namespace.
- Cleanup is far less likely to sweep another job's files.
- Supports per-job quotas, retention, locks, and temp roots.

Yet it is **not automatically safe** if directory names come from raw user input, parents have untrusted writers, recursion crosses mounts/links, or untrusted concurrent writers exist.

## 13. Parent directories and sticky bits do not eliminate all risks

`/tmp` on Unix commonly sets the sticky bit, restricting who can unlink/rename entries based on owner/permissions. Still:

- Sticky bits do not hide contents of files created with overly broad permissions.
- They do not prove a temp path belongs to the right job.
- They do not prevent symlinks inside subdirectories.
- They do not stop processes under the same user from modifying entries owned by that user.
- They do not defend against all local attackers or privileged processes.
- Services running as root face a different threat model from unprivileged processes.

Never write "files in `/tmp` are inherently safe" in a review. Inspect **mode, owner, type, parent policy, and timing**.

## 14. Symlinks, hard links, and temporary files

A symlink inside a temp directory can redirect a path to an out-of-scope target. A hard link lets multiple directory entries reference the same file object on supporting filesystems.

### Distinguish

- Writing **through a symlink** can modify the target depending on API/open flags.
- `unlink`ing a symlink entry normally leaves the target intact; do not confuse that with recursive traversal crossing an ancestor symlink.
- Hard links to the same file mutate contents visible through every other name.
- A directory symlink in an ancestor can send a path lexically inside root out of scope.
- Windows has junctions and reparse points with similar hazards yet distinct semantics.
- Container bind mounts and mount points can bring another filesystem's data into a lexical tree.

**String-based path checks are insufficient when links or parent directories can mutate.**

## 15. TOCTOU: check-to-use is an exposed window

Scripts often contain:

```sh
if [ -f "$target" ]; then
    printf '%s\n' "$content" > "$target"
fi
```

Between `test -f` and redirection `>`, another actor can swap the entry, plant a symlink, or change permissions. Even without malicious actors, concurrent jobs can replace the file.

### Consequences

- Can write to a different object than checked.
- Can truncate unintended data.
- A file verified to exist can vanish.
- A missing file can appear via another job.
- Even a `realpath` call is only a point-in-time snapshot.

### Defenses matching the threat model

- Restrict writable ancestors and other actors' rights.
- Use object/dir-handle-based APIs and no-follow flags where available.
- Create files atomically and exclusively rather than check-then-create.
- Use transactional/conditional writes and version/identity checks.
- For concurrent writers, use locks, compare-and-swap, or service-level orchestration.
- Fail closed whenever object identity and authorization cannot be guaranteed.

**Never promise a single `test -f` prevents races.**

## 16. String prefix differs from ancestor relationship

Suppose the trusted root is:

```text
/var/work/jobs
```

And input supplies target:

```text
/var/work/jobs-backup/important.csv
```

The second string starts with `/var/work/jobs`, yet it is a **sibling**, not a descendant.

Using `startswith(root)` or PowerShell `-like "$root*"` is **invalid** as a boundary authorization check.

### Verify

- Paths are parsed into OS path components.
- Target does not equal root when only children may be touched.
- Target is not the filesystem root or workspace parent.
- `..` and absolute inputs are handled per the ID contract.
- Symlinks/junctions/mounts are not bypassed when policy forbids crossing.
- Authorization checks user/tenant/job, not path containment alone.

Never patch by appending a trailing `/` to root and assuming all symlink/case/drive races are solved.

## 17. `.`/`..`, absolute paths, and component normalization

An API needing only a `job_id` should enforce a strict contract:

```text
Accept:
  task-42
  build_2026

Reject:
  ../task-42
  /etc
  task-42/../../secrets
  .
  ..
  (empty string)
```

A strong pattern is **validating single-component identifiers** and constructing paths under the trusted root. That cuts down complex path edge cases dramatically.

Even so, a syntactically valid ID **still requires authorization**: a user with ID `task-42` is not authorized to modify someone else's `task-42`.

## 18. Canonicalization is not always safe in every situation

APIs such as:

```text
Python: Path.resolve()
Python: os.path.commonpath()
PowerShell: [IO.Path]::GetFullPath()
PowerShell: Resolve-Path
Unix: realpath
```

have differing semantics:

- Some normalize **lexical components** without resolving symlinks.
- Some query the filesystem to resolve existing links.
- Nonexistent destinations have no existing object to resolve fully.
- Windows case/drive/share rules differ from POSIX.
- The same path name can map to a different object after checking due to concurrency.
- Mounts/bind mounts mean lexical descendants do not guarantee the same data boundary.

These are **helper checks**, not replacements for policy or handle-level operations. Whenever a reviewer sees `resolve()` followed by an `if`, ask: "**does the subsequent operation use the same object identity or re-resolve the path string from scratch?**"

## 19. Final files and parent directories must be checked differently

A nonexistent destination is normal when writing new output.

### Separate

- Trusted root: must have clear identity and rights.
- Parent directory: must exist, have right type/owner/ACL, and cross no forbidden links.
- Leaf target: may not exist yet, yet needs create-vs-replace policy.
- Existing leaf: could be a symlink, directory, regular file, device, or reparse point.
- Race between resolving parent and opening leaf: requires matching API/permission design.

Checking "file does not exist" before creating is a check-then-create race; use **exclusive creation** when overwrites are forbidden. For replacing output, use a staging/verify/commit strategy with its own contract.

## 20. Redirection opens the file before the command writes data

Risky example:

```sh
expensive_export --format json > "$destination"
```

The shell normally opens/truncates `$destination` before the external exporter launches; if the exporter fails, the destination may be **empty or incomplete**.

Even:

```sh
unknown_command > "$destination"
```

can create or truncate the file if redirection succeeds before command lookup/execution.

### Review alternatives

- Write to a staging file inside a trusted directory.
- Check the exporter's exit status **immediately**.
- Validate content, schema, checksum, and postconditions.
- Publish under an approved overwrite/conflict policy.
- Keep the old version intact until the new one is verified.
- Provide rollback/recovery if commit fails.

**Never conclude "the command wasn't found so the destination file is untouched".**

## 21. `>>` append has lasting consequences too

A line:

```sh
printf '%s\n' "$message" >> "$log_path"
```

may be valid, yet reviews must check:

- Is the log path inside an allowed root?
- Could data contain tokens or PII?
- With what permissions is the file created?
- Do multiple processes append concurrently?
- How do log rotation, mounts, and disk-full behave?
- Could a symlink/junction redirect writes out of scope?
- Are there flush/durability requirements?
- Could newlines/control characters forge extra log records?

Append is not a "read-only operation" and **does not automatically guarantee whole-record atomicity** across every filesystem, tool, and runtime.

## 22. Temp creation and writing must form a controlled chain

An expected workflow:

```text
1. Trusted root, unique private temporary directory.
2. Create staged file inside job-owned directory.
3. Write data; capture status/errors.
4. Validate staged content.
5. Verify destination and overwrite/rename policy.
6. Publish/commit.
7. Clean up remaining temp objects.
8. Report success or justified partial/unknown status.
```

Reviewers should watch for anti-patterns:

- Script `mv`s into output before full validation.
- Writing directly over the old file.
- Cleanup deleting files regardless of whether the job created them.
- Checking `$?` after a trailing `echo` that masks exporter status.
- Reporting SUCCESS before required `fsync`/commit.
- Deleting source before destination is verified.

## 23. Publishing via rename and atomicity

On many filesystems, renaming a file within the **same filesystem** can atomically swap the directory entry depending on API/flags and destination type. Still, **atomic visibility** differs from **durability across power loss**.

### Ask

- Are staging and destination on the same filesystem?
- Does the destination exist and does policy permit replacement?
- What overwrite semantics does the rename API/tool use on the target OS?
- Were file contents flushed/synced before rename if crash durability is required?
- Is directory metadata synced per durability requirements?
- Are concurrent writers publishing to the same target?
- Do readers require single-file or multi-file consistency?
- Are new permissions, owner/ACLs, and metadata accurate?

**A single `mv` does not guarantee directory-wide transactions or all postconditions.**

## 24. Cross-filesystem moves can become copy-then-delete

When source and destination reside on different filesystems or volumes, a move utility may **copy data and delete source**, losing same-filesystem atomic rename semantics.

### Risks

- Destination gets only a partial copy on disk full.
- Source changes while copying.
- Permissions/ACLs, timestamps, sparse extents, and symlink handling differ.
- Copy reports success yet content/schema is invalid.
- Source is deleted before destination is verified.
- Crash between copy and delete leaves duplicate or partial state.
- Retries are non-idempotent or overwrite another job's output.

During review, require **verifying the copy before deleting source** and a state machine/recovery plan for partial failures. Never call a move "atomic" without verifying same-filesystem and exact API behavior.

## 25. Backups must be restorable, not merely present

A line:

```sh
cp "$destination" "$destination.bak"
```

may create a backup yet fails to prove:

- The backup is a consistent snapshot against concurrent writers.
- The backup path will not be overwritten by the next run.
- Necessary metadata/ACLs/ownership were preserved.
- The backup has proper access permissions.
- Sufficient disk space and retention exist.
- Restore works on the target runtime.
- Recovery knows which version to pick.

**Reviews should demand a rollback procedure and a fixture restore test**, not merely asking to "add `.bak`".

## 26. Shell `trap`: conditional cleanup on exit

A practice template **strictly for script-created temporary directories**, not an absolute security template:

```sh
#!/bin/sh
set -eu
umask 077

temp_root=${TMPDIR:-/tmp}
case $temp_root in
    /*) ;;
    *) printf 'TMPDIR must be absolute\n' >&2; exit 2 ;;
esac

lab_dir=$(mktemp -d "$temp_root/review-lab.XXXXXXXX") || exit 1

cleanup() {
    original_status=$?
    trap - 0
    case $lab_dir in
        "$temp_root"/review-lab.*)
            if [ -d "$lab_dir" ] && [ ! -L "$lab_dir" ]; then
                if ! rm -r "$lab_dir"; then
                    printf 'Cleanup failed; inspect temporary artifacts\n' >&2
                    [ "$original_status" -ne 0 ] || original_status=1
                fi
            fi
            ;;
        *)
            printf 'Refusing cleanup of unrecognized path\n' >&2
            [ "$original_status" -ne 0 ] || original_status=1
            ;;
    esac
    exit "$original_status"
}

trap cleanup 0
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'a sample record\n' > "$lab_dir/data.txt"
printf 'Lab created and used a private temporary directory\n'
```

### Reviewing this sample

- Use only when `temp_root` is a **deployment-approved root**, not merely any absolute path.
- `mktemp` allocates the directory; never predict names beforehand.
- Cleanup targets the path returned by `mktemp`; never run `rm -r "$TMPDIR"`.
- `trap` runs on normal shell exit paths; `SIGKILL`, host crashes, or power loss can still leave artifacts.
- Across different shells/OSes, signal/exit-trap behavior varies; test the target implementation.
- If untrusted actors can mutate the tree/parents, checking `-d` and `-L` before `rm` still has a race; protect parents, restrict permissions, and use appropriate APIs.
- This snippet touches **test data only**; for real data, cleanup requires ownership manifests and separate review.

Never let `trap` excuse approving recursive deletion of a user-supplied target.

## 27. Do not let cleanup erase or mask critical errors

Two common bugs:

```sh
# Unsafe examples:
# trap 'rm -rf "$target"' 0
# trap 'cleanup; echo SUCCESS' 0
```

The first acts on a potentially unverified target. The second can print `SUCCESS` even if the main operation or cleanup failed.

### During review

- Does cleanup accept **strictly job-created paths**?
- Does it verify targets via manifest/ownership rather than string prefixes alone?
- Does it preserve the primary failure exit status?
- Are cleanup errors reported without hiding the root cause?
- Can the script abort before installing the trap?
- Are signal handlers present for expected interruptions?
- Is there an orphan-temp cleanup policy for killed processes/reboots?
- Is there retention policy when artifacts must be kept for investigation?

**Cleanup failure can leave state as PARTIAL/UNKNOWN**, never success.

## 28. `trap EXIT`, `trap 0`, and abnormal exit paths

In POSIX sh, exit trap actions attach to condition `0`; in Bash, many scripts use `EXIT`. Never assume identical syntax across Fish, PowerShell, or CMD.

### Practical limits

- SIGKILL cannot be caught.
- `exec` replacing the process image alters cleanup lifecycle; design ahead.
- Subshell/pipeline behavior differs.
- Trap strings can accidentally execute code when variables shift.
- Cleanup exit codes can overwrite the original cause unless managed explicitly.
- Signals in CI/services may apply a grace period followed by force kill.
- When crashing between write and commit, recovery policy is needed—not traps alone.

A strong review separates **best-effort cleanup** from **guaranteed rollback**. Outside transactional filesystems, never promise absolute rollback.

## 29. Writing temporary files: stdout, stderr, and sensitive data

A script contains:

```sh
process_data > "$temp_output" 2> "$temp_error"
```

### Check

- Do both paths live inside a private temporary directory?
- What permissions protect temp outputs and logs?
- Could `temp_error` contain secrets, database URLs, tokens, or sensitive paths?
- Could the parser/exporter write partial data before exiting nonzero?
- Can unbounded output exhaust disk/quotas?
- Could another process read the file before validation?
- Are debug logs deleted on success yet scrubbed details preserved on failure?
- Is forensic diagnostic preservation needed during cleanup?
- Are forensic/retention directories separated from ordinary temp?

**Protect more than data files; stderr and logs are part of the write-set and can leak secrets.**

## 30. Pipelines and errors writing to files

Example:

```sh
generate | transform > "$staged"
```

In many POSIX shells, pipeline exit status reflects the last command. If `generate` fails yet `transform` exits 0, the script may report success and publish incomplete output.

### Review direction

- If targeting Bash with `pipefail`, consider enabling and testing exact behavior.
- In pure POSIX sh, split stages or use orchestration collecting individual statuses where needed.
- Never add `|| true` to jobs guaranteeing output integrity.
- Never print `SUCCESS` solely because the staged file exists.
- Before publishing, verify exit status, schema, size, and checksum as appropriate.
- Never pipe arbitrary paths through `xargs` word splitting; use structured data or NUL-safe tools.
- Check destination redirection open errors (permissions, disk full).

**A created file does not prove the producer finished.**

## 31. Direct overwrite scenario via redirection

Pattern to block without an explicit overwrite policy:

```sh
# Reviewer sees:
# export_report > "/srv/reports/current.json"
```

### Risks

- Truncates old output before the exporter runs.
- New output can end up empty or partial.
- Path could be a symlink.
- Concurrent readers see intermediate states.
- Permissions on a newly created file may violate policy.
- Permission denied can error out while the wrapper still reports PASS.
- If user-controlled, risks modifying out-of-scope files.

**Fix with same-filesystem staging, validation, and controlled commit**, or atomic database/object-store transactions where supported. Do not swap in a bare `mv` and assume every race vanishes.

## 32. Python: temp workspace managed by context manager

A self-contained practice example strictly inside a Python-created temporary directory:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="review-scope-lab-") as temp:
    root = Path(temp)
    stage = root / "stage"
    stage.mkdir()

    output = stage / "result.txt"
    output.write_text("records=3\n", encoding="utf-8")

    assert output.is_file()
    assert output.read_text(encoding="utf-8") == "records=3\n"

    print("Temporary output validated")
```

### Why is this good for a lab?

- Uses no production paths.
- `TemporaryDirectory` provisions a unique workspace and cleans up via context.
- Avoids `rm -rf` on user input.
- Dummy data, no credentials.
- Assertions run before cleanup.
- Can safely test `PermissionError` and `OSError` in a sandbox if needed.

### Limits

- `TemporaryDirectory` cleanup can still fail (permissions, open handles, antivirus, or crashes).
- If files escape via symlinks/mounts or untrusted same-privilege actors interfere, context managers alone are insufficient.
- Python `assert` statements can be stripped under optimization flags; production validation needs explicit checks and exceptions.
- This is **test fixture code**, not a complete production publish algorithm.

## 33. Python staging and `os.replace` inside the temp workspace

To illustrate "write new then replace old" **strictly on dummy data**:

```python
from pathlib import Path
from tempfile import TemporaryDirectory, NamedTemporaryFile
import os

with TemporaryDirectory(prefix="publish-lab-") as base:
    output_dir = Path(base) / "results"
    output_dir.mkdir()

    destination = output_dir / "report.txt"
    destination.write_text("old\n", encoding="utf-8")

    staged = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            prefix=".report-",
            suffix=".tmp",
            dir=output_dir,
            delete=False,
        ) as handle:
            staged = Path(handle.name)
            handle.write("new\n")

        if staged.read_text(encoding="utf-8") != "new\n":
            raise ValueError("staged content invalid")

        os.replace(staged, destination)
        staged = None

        assert destination.read_text(encoding="utf-8") == "new\n"
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)

print("Published inside disposable test workspace")
```

### What this demonstrates

- `NamedTemporaryFile` allocates name and file atomically per platform APIs.
- The staged file sits in the **same output directory/filesystem** as `destination`.
- The file is closed before `os.replace`, vital for Windows file-sharing semantics.
- Contents are validated before publishing.
- `os.replace` overwrites existing files; in this lab that is **intentional**.
- Cleanup targets only the job-created staged file.

### Do not extrapolate straight to production

- `os.replace` does not prove authorization for `destination`.
- Atomicity depends on filesystem/API and does not equal crash durability; add sync/transaction design if needed.
- No concurrency/version check is shown here.
- `staged.unlink(missing_ok=True)` requires Python 3.8+; verify runtime.
- No owner/ACL, backup, or rollback checks are included.
- Never run this with a destination built from raw user paths.

## 34. Python `tempfile` and permission nuances

APIs worth knowing:

| API | Characteristics | Notes |
| --- | --- | --- |
| `TemporaryFile` | Creates temp handle, may lack stable visible name. | Platform behavior differs; good when reopening by name is unneeded. |
| `NamedTemporaryFile` | Has a name usable by other processes/tools. | Special close/reopen rules on Windows; inspect delete/ACL behavior. |
| `TemporaryDirectory` | Unique workspace, context-managed cleanup. | Does not guarantee cleanup on crash/kill. |
| `mkstemp` | Atomically creates file descriptor and path. | Caller owns closing and deleting. |
| `mkdtemp` | Atomically creates directory path. | Caller owns cleanup. |

Never use `tempfile.mktemp()` to pick a name and open later: that is a racy **name-only** pattern. On shared/untrusted temp roots, still verify ACLs, parents, and object identity.

## 35. PowerShell `New-TemporaryFile` and `try/finally`

Pattern in PowerShell with supporting cmdlets:

```powershell
$temp = New-TemporaryFile

try {
    [IO.File]::WriteAllText(
        $temp.FullName,
        "records=3`n",
        [Text.Encoding]::UTF8
    )

    $content = [IO.File]::ReadAllText(
        $temp.FullName,
        [Text.Encoding]::UTF8
    )

    if ($content -ne "records=3`n") {
        throw 'Unexpected temporary output'
    }

    Write-Output 'Temporary output validated'
}
finally {
    if (Test-Path -LiteralPath $temp.FullName) {
        Remove-Item -LiteralPath $temp.FullName `
            -Force -ErrorAction Stop
    }
}
```

### Review

- `New-TemporaryFile` creates the temp file rather than just picking a name.
- `-LiteralPath` prevents wildcard expansion on the exact target.
- `try/finally` cleans up on normal errors; not guaranteed on force kill or host crash.
- `WriteAllText` reopens by path, leaving a path-race window if untrusted actors can swap entries; this lab assumes managed temp directories and identities.
- `-Force` is **not an authorization guard**, merely overriding cmdlet read-only/provider behavior.
- Deleting one self-created temp file differs vastly from `Remove-Item -Recurse` on a user-supplied root.
- Temp paths depend on OS temp roots; verify ACLs and secret policies.
- PowerShell editions differ on default encodings and cmdlet availability; match the target runtime.

## 36. PowerShell `-Path` vs `-LiteralPath`

Example:

```powershell
Remove-Item -Path 'C:\work\report[old].txt'
```

A cmdlet can treat `[]` as a wildcard pattern under `-Path`. To target **strictly the entry with that literal name**, use `-LiteralPath` where supported.

### Yet do not misunderstand

- `-LiteralPath` does not check whether a file lies inside an allowed root.
- It does not check owner, permissions, or authorization.
- It does not stop symlink/junction/reparse-point races.
- It does not prevent deleting the wrong file if the user supplied the wrong leaf path.
- `-Force` and `-Recurse` widen blast radius and need dedicated review.
- Native non-cmdlet utilities follow different argument-parsing rules.

**Literal paths address wildcard semantics, not data-protection boundaries.**

## 37. Windows temp roots, ACLs, and reparse points

On Windows, temp roots typically depend on `TEMP`/`TMP`, user accounts, and profile/session contexts.

### Questions

- Which account runs the service, and where does its temp path resolve?
- Is the directory writable and isolated from unauthorized principals?
- Are inherited ACLs on temp files appropriate?
- Are there reparse points or junctions along ancestor paths?
- Could UNC/network shares sit outside backup/retention scope?
- Do open files allow delete sharing?
- Does `Move-Item` across volumes trigger copy-delete and partial failures?
- Must long paths, case sensitivity, or drive-relative semantics be addressed?
- Can antivirus, indexers, or backups read temp data?
- Does cleanup run with least privilege and log properly?

Never copy POSIX `/tmp`/`mktemp` idioms straight into native CMD and assume identical guarantees.

## 38. CMD/batch: temp filenames and delayed expansion

CMD lacks a general built-in API offering guarantees comparable to `mkstemp` for arbitrary temp files.

Error-prone patterns:

```bat
set "TEMPFILE=%TEMP%\job-%RANDOM%.tmp"
```

or:

```bat
set "TEMPFILE=%TEMP%\job-%PID%.tmp"
```

Generating a **name** is not atomic creation with controlled permissions. `%RANDOM%` has a narrow range; `%PID%` is not a standard CMD variable everywhere. Concurrent jobs collide, and `%`/`!` expansions can mangle contents.

### Better approaches

- Use PowerShell/.NET/Python secure tempfile APIs where authorized.
- Provision a dedicated private workspace per job via a managed launcher.
- Use quoted variable assignments and audit delayed expansion if batch glue remains.
- Never run `del /q "%TEMP%\job*"` to clean "my files" when other jobs can match.
- Never pass raw user strings to `cmd /c` to create, temp-write, or delete paths.
- Test inside a Windows sandbox with dummy data and inspect ACLs and side effects.

## 39. `sed -i` and "in-place" do not mean editing one file directly

A script containing:

```sh
sed -i 's/old/new/g' config.ini
```

may use temporary files, renames, or other mechanics depending on GNU/BSD/BusyBox implementations. `-i` is not standard POSIX `sed`, and backup suffix syntax varies.

### Review

- Does it mutate the source file directly?
- Does it preserve required ownership, permissions, ACLs, xattrs, or symlinks?
- Is there a backup/recovery plan beforehand?
- Could it break hard links or alter the inode?
- In which directory does it create its temporary file?
- What happens on disk full if writes truncate?
- What if the target path is a symbolic link elsewhere?
- Was the code tested on the exact `sed` implementation?

For critical configs, staging + validation + controlled publish is usually easier to reason about than an unchecked in-place edit.

## 40. Archive extraction is also part of the write-set

`tar -xf archive.tar -C "$outdir"` can create countless entries, not just one file.

### Risks

- Archive entries containing `../` or absolute paths.
- Symlinks inside the archive causing subsequent writes to escape the extraction root.
- Overwriting existing files.
- Path/case collisions on Windows.
- Device files, permissions, owner metadata, and extended attributes.
- Zip bombs, file-count exhaustion, and quota exhaustion.
- Concurrent extraction jobs colliding.
- Extractor-specific safety defaults differing by version and flags.

**Do not validate only the destination directory; inspect archive manifests and extractor safeguards.** Use private sandboxes, quotas, and input trust policies; never extract untrusted archives straight into production directories.

## 41. `find ... -delete` and recursive traversal

A line such as:

```sh
find "$workspace" -type f -name '*.tmp' -delete
```

is a destructive operation across the traversed file tree.

### Ask

- Where does `$workspace` come from? Are empty/`/`/parent paths rejected?
- Does `find` follow symlinks under its options or ancestor directories?
- Are mount points or bind mounts inside the tree?
- Could `.tmp` files from another job share the workspace?
- Are dry-run previews and ownership manifests used?
- Could races happen between `find` listing and deleting?
- Does `-delete` alter traversal order/semantics per tool?
- If retaining for 7 days, how does `mtime` behave across timezones and tool flags?

**Never rely on a `.tmp` extension alone as proof the current script created a file.**

## 42. `rsync --delete` and trailing `/` semantics

`rsync` follows specific rules for source/destination roots and trailing slashes; `--delete` removes destination entries absent from the sync policy.

### Mandatory review checks

- Are source/destination paths clearly escaped in previews?
- Which root is sync source and which is destination?
- Is there any remote path or user-controlled destination?
- Do exclude/include patterns alter deletion scope?
- Is there a backup/snapshot before destructive syncs?
- Are `rsync` version and transfer protocol pinned?
- Can partial transfers or network drops occur?
- Are concurrent writers active at the destination?
- Can dry-run diverge from real apply due to concurrency?

`rsync --dry-run` is **conditional preview evidence**, not an immutable proof that apply will touch only those entries.

## 43. Git cleanup can erase personal data too

Commands such as:

```text
git clean -fd
git clean -fdx
git reset --hard
```

can remove untracked/ignored files or reset the working tree depending on flags and state.

### Reviewers must check

- Does the repo root hold generated assets or local personal data?
- Is it running in a developer's working tree or an ephemeral CI checkout?
- Are submodules or worktrees involved?
- Is the command strictly scoped to disposable checkouts?
- Are preview, backup, and approval required?
- Can the source revision change between test and cleanup?
- Could the script run under a service account with writable repositories out of scope?

**Never copy destructive cleanup commands from ephemeral CI checkouts to a developer laptop without changing policy.** In this lab, analyze syntax only; do not run these commands against repositories.

## 44. Lock files, PID files, and parallel runs

A script may use:

```text
workspace/.job.lock
workspace/.job.pid
```

to prevent two jobs from writing the same output.

### Risks

- Non-atomic "check if exists then create".
- PID reuse misidentifying the owner.
- Stale locks left after crashes.
- Locks placed on network filesystems with differing semantics.
- One job deleting another job's lock.
- Lock path swapped to a symlink.
- Locks failing to block external processes that ignore the convention.
- Trap lock cleanup skipped on forced kill or host reboot.

### Review direction

Use OS locks or exclusive-create APIs tied to owner/job identity, timeouts, and stale-lock recovery. Never run `rm -f "$lock"` on an unverified variable before confirming the lock belongs to this job.

## 45. Idempotency: retries must not widen the mutation scope

A CI or service job may be retried automatically after a timeout.

### Inspect

- Which staging file did the first run create?
- Was the destination partially written?
- Does the next run locate the same run ID or allocate a fresh workspace?
- Are version/conditional replacements used so stale retries cannot overwrite newer results?
- Could retry cleanup delete files belonging to an active run?
- Are backups/manifests adequate for recovery and reconciliation?
- Could operations execute twice (especially appends, charges, notifications)?
- Is `UNKNOWN` status reconciled before retrying?

**Idempotency is a business and state-transition property**, not a shell flag.

## 46. Disk full and partial write errors

While writing a staged file, failures include:

- Disk full / quota exceeded.
- I/O error on network mounts.
- Permission changes.
- Process killed.
- Output command failing mid-stream.
- File handle flush/close failures.
- Insufficient space for simultaneous copy + backup.

### Expected tests

- Never publish unvalidated files.
- Keep prior output intact where possible and required by policy.
- Report accurate nonzero/partial status.
- Clean up strictly owned temp objects.
- Enforce quotas/size guards on untrusted inputs.
- Never print partial secret data into error messages.
- Provide recovery when staging remains behind.

Do not check only the exit code of the final `mv`; the producer may have failed earlier.

## 47. Crash durability, consistency, and atomicity

Three terms often conflated:

| Term | Question |
| --- | --- |
| **Atomic visibility** | Do readers see either old or new, or half-written files? |
| **Crash durability** | After power loss, do committed data and metadata survive? |
| **Consistency** | Do schemas and multiple files share one version/transaction? |
| **Isolation** | Do concurrent writers/readers corrupt each other's state? |

`os.replace` or same-filesystem rename can give atomic visibility for **a single entry**, yet does not guarantee durability or multi-file consistency. Where crash durability is required, use `fsync` on files and directories where supported by OS/filesystem/API, or database/object-store transactions.

**Reviews must state which guarantees are actually needed**, rather than expecting one atomic rename to solve everything.

## 48. Shell quoting is necessary yet insufficient

A command:

```sh
rm -r -- "$target"
```

keeps `$target` as one argument during shell expansion and passes `--` on supporting tools, yet **does not verify what `$target` is**.

### Common traps

- `$target` is empty or unset.
- Target points to root or workspace parent.
- Utility implementation does not support `--`.
- Target is a symlink, mount, or directory swapped after checking.
- Another user supplied the path without authorization.
- Filenames contain newlines/control chars obscuring previews.
- Script uses `for f in $(find ...)` breaking argument boundaries.
- Globs expand to more files than intended.

Quoting solves **parsing data into arguments**, not authorization or TOCTOU.

## 49. Cleanup by ownership manifest, not filename extension

Instead of sweeping:

```text
all *.tmp files inside a shared workspace
```

design with:

```text
operation_id
trusted_root_identity
allocated_temp_directory_identity
created_entries / exact handles
creation_time
owner/job identity
expected output artifact
cleanup_status
```

### Meaning

- Only objects created by this job enter cleanup.
- Orphan scanners can apply separate retention/quarantine rules.
- Another job's `.tmp` file stays untouched.
- If the job crashes, the manifest aids recovery and inspection.
- Logs avoid exposing secret filenames if identifiers map internally.

Manifests remain **data requiring verification**, never passed to `eval` or fed straight into destructive commands without re-checking object identity at apply time.

## 50. Reviewing process exit status and postconditions

A script might print:

```sh
printf 'SUCCESS\n'
```

after writing a file without checking whether the write command errored.

### Solid acceptance criteria

- Data-producing command actually exited per contract.
- Staged content validated.
- Publish/rename completed.
- Destination matches expected object/path/identity and schema.
- Backup/rollback state valid if required.
- Cleanup succeeded or clearly reported leftover artifacts.
- Zero out-of-scope writes occurred.
- Zero secret leaks in logs.
- Wrapper exit status reflects failure/partial state.
- Monitoring/audit record preserves operation ID and revision.

**A printed `SUCCESS` message is program output, not independent proof of postconditions.**

## 51. Review step 1: identify assets and permissions

Before inspecting shell syntax, build the model:

| Question | Example acceptable answer | If unclear |
| --- | --- | --- |
| What is the job's purpose? | Build report from read-only input. | Cannot assess write-set. |
| Who runs the script? | Dedicated service account for the job. | Need identity/permission mapping. |
| Where is the trusted root? | Workspace root from deployment config. | Reject arbitrary path inputs. |
| Is overwriting allowed? | Only this job's report artifact if version matches. | Demand conflict policy. |
| Is deletion allowed? | Only temp objects created by this job. | Reject recursive cleanup. |
| Are metadata edits allowed? | No `chmod`/`chown` on data sources. | Review permission delta. |
| Sensitive data? | Synthetic only; production outputs classified. | Never log/dump temp freely. |
| What must recover? | Old report intact if validation fails. | Require recovery design. |

An explicit `allowed root` lets reviewers verify **scope**; "any directory the user picks" is not a tight enough policy.

## 52. Review step 2: locate all indirect writes and deletes

Scan code across all operation types:

- Shell redirections, here-docs to files, process substitutions.
- `tee`, `cp`, `mv`, `rm`, `install`, `mkdir`, `touch`, `chmod`, `chown`.
- `find -exec`, `find -delete`, `xargs`, archive extraction.
- `sed -i`, Perl/Python in-place helpers, code generators.
- PowerShell `Set-Content`, `Out-File`, `Copy-Item`, `Move-Item`, `Remove-Item`.
- CMD `del`, `erase`, `rmdir`, `copy`, `move`, output redirection.
- Python `open(..., "w")`, `Path.write_text`, `shutil.rmtree`, `os.replace`.
- Dependency managers, build tools, compilers, package caches.
- Debug logging, temp files, crash dumps, and lock files.

### Important

Static keyword searches are strictly **investigative pointers**. Commands can hide in variables, functions, wrappers, or invoked tools; conversely, a word like `rm` might sit in a comment. Trace dataflow and execution paths.

## 53. Review step 3: trace the origin of every path

A path in code can flow through:

```text
CLI argv → shell expansion → variable assignment
        → normalize → join root → command invocation
```

Or:

```text
Environment variable → config fallback → relative path
        → cwd → redirection
```

### Items to flag

- Which user trust boundary controls the input?
- Who supplies `root`; can env/CI override it?
- Are empty/missing inputs rejected?
- Are absolute paths, `..`, and drive-relative paths handled?
- Are wildcards/globs or string concatenation replacing proper parsers?
- Are existence, type, owner, and ACLs checked before writing?
- Is there an explicit symlink/junction/mount policy?
- Are checks repeated inside transactions/object handles under concurrency?
- Does the final command receive exact args or get reparsed via `eval`/`sh -c`?

**Reviews must trace the entire path flow to the operation**, not just a single validation helper.

## 54. Review step 4: distinguish read, file write, and entry unlink rights

On Unix-like systems:

- Reading file contents normally involves file read permission and traverse rights along parent directories.
- Writing file contents normally involves file write permission and path resolution.
- Creating, deleting, or renaming directory entries normally depends on permissions on the **parent directory**.
- A read-only file can still be unlinked if directory policy permits (subject to constraints like the sticky bit).
- `chmod`, ACLs, MAC/SELinux/AppArmor, and mount options can restrict access further.
- Root/capabilities or Windows tokens/ACLs follow distinct semantics.

### Conclusion

Never review merely by asking "does the file have the write bit?". **Deleting a filename** is not the same operation as opening a file to write bytes; directory permissions and identity are decisive.

## 55. Review step 5: verify object type before operating

A path that looks like a file could be:

```text
regular file
directory
symbolic link
hard-link entry
FIFO/socket/device
mount point
Windows junction/reparse point
```

### Ask during review

- May the script operate only on regular files, or also directories?
- If the leaf is a symlink, does the operation touch the link entry or follow the target?
- If a parent is a link, does the canonical target remain inside the allowed root?
- If the target is a directory, does an overwrite command behave differently?
- If it is a mount point, is crossing into another filesystem forbidden?
- Is there a race between type check and open/delete?

**Never treat `-e`/`Test-Path` as sufficient proof of object type**, especially if concurrent actors can alter the tree.

## 56. Review step 6: audit globs and argument boundaries

A script:

```sh
for f in "$workspace"/*.tmp; do
    ...
done
```

can match more files than expected or pass a literal pattern when zero files match, depending on shell and options.

### Cases to test

- Workspace has 0, 1, or many matches.
- Filenames contain spaces, tabs, newlines, quotes, backslashes.
- Names start with `-`.
- Unicode and case collisions.
- Whether hidden files match.
- Directories or links ending in `.tmp`.
- Symlink entries appearing after glob expansion.
- File set mutating between expansion and operation.

When targeting strictly job-created files, **prefer exact names/handles from a manifest**, rather than globbing `*.tmp` across a shared workspace.

## 57. Review step 7: previews must clarify scope and consequences

A useful preview does not print merely:

```text
Will delete 17 files
```

instead it can report:

```text
Operation: CLEANUP_JOB_TEMP
Job identity: job-42
Authorized workspace: <trusted-root-id>
Temporary workspace: <validated-object-id>
Objects eligible: 17 entries created by this job
Symlink/junction policy: no traversal
Cross-filesystem policy: prohibited
Backup/retention: none for temp, versioned for published output
Apply status: NOT STARTED
```

### Limits

- Previews are point-in-time snapshots.
- Avoid printing raw paths containing secrets or control characters to public terminals.
- Counts and byte sizes can shift after preview.
- When apply needs separate authorization, a preview does not substitute for approval.
- Executors must re-verify identity and policy at execution time.

**Never serialize a manifest as a shell string and `eval` it to apply.**

## 58. Review step 8: error handling with categorized states

A job staging and publishing output can expose states:

| Outcome | Meaning |
| --- | --- |
| `VALIDATED` | Stage completed and passed checks, not yet committed. |
| `COMMITTED` | Published output met all defined postconditions. |
| `DENIED` | Authorization/scope failed; no operation executed. |
| `FAILED_PRECOMMIT` | Error before publish; old version preserved per design. |
| `PARTIAL` | Some side effects occurred without full completion. |
| `UNKNOWN` | Crashed or network timed out; state unreconciled. |
| `CLEANUP_PENDING` | Temp artifacts remain and must be cleaned per policy. |

### Practical classification

Exiting `0` must never be labeled `COMMITTED` if checksums/postconditions fail. A killed process must never log `"No changes made"` if partial output may already have been written.

## 59. Review step 9: concurrency and multi-job data

Consider two concurrent jobs:

```text
job A → .tmp-A → output/report.json
job B → .tmp-B → output/report.json
```

Two isolated staging files do not protect a shared destination.

### Review

- Is there an ownership rule choosing which job may publish?
- Are locks or conditional revision checks enforced?
- If A publishes right after B, could it clobber newer results?
- Are conditional object-store writes or DB transactions used?
- If two jobs share cleanup on a temp dir, could one delete the other's files?
- On retry, which idempotency key/operation ID preserves consistency?
- Have realistic interleavings been tested?

**Temp-directory safety and publish safety are two distinct problems.**

## 60. Review step 10: pick runtime tests matching the threat model

A test passing as an admin on a laptop **does not represent** a service account in a container or Windows service.

### Verify in tests

- Shell/interpreter version and execution flags.
- UID/GID or Windows account/token.
- CWD and environment (`HOME`, `TMPDIR`, `PATH`, `TEMP`).
- Filesystem type and mount options.
- Symlink/reparse-point support.
- Whether source and destination share one filesystem.
- Parent directory permissions.
- Input files and output conflicts.
- Cleanup behavior on nonzero exit codes.
- Concurrent writers where applicable.
- CPU/disk quotas and timeouts.
- Logging policies and secret exposure.

A passing test proves only the **executed matrix**, not all possible target systems.

## 61. Fault-injection testing instead of waiting for production failures

Simulate failures using dummy data:

| Injection | Desired postcondition |
| --- | --- |
| Missing input file. | No new output created, nonzero exit. |
| Unwritable output parent. | No partial write elsewhere; error reported. |
| Stage write failure. | Not published; prior file preserved per contract. |
| Validation failure. | Stage not committed; cleaned/quarantined properly. |
| Destination exists violating policy. | Denied, never overwritten. |
| Source mutates during copy. | Mismatch detected or `UNKNOWN` reported, source not deleted. |
| Publish rename fails. | Stage/old output states clear, no fake SUCCESS. |
| Cleanup fails. | `CLEANUP_PENDING` reported, touching only owned artifacts. |
| Timeout/process killed. | Recovery scanner detects orphan artifacts. |
| Two competing jobs. | No lost updates or cross-job data exposure. |
| Out-of-scope symlink. | No writes/deletes outside root. |
| Unexpected mount boundary. | Denied or handled cleanly per policy. |

**Test inside disposable sandboxes**, never inducing real permission breaks or disk exhaustion on production mounts.

## 62. Static inspection locates clues yet cannot replace runtime evidence

Indicators to search for:

```text
redirections >
mktemp / tempfile / New-TemporaryFile
rm / del / Remove-Item / shutil.rmtree
mv / Move-Item / os.rename / os.replace
find -delete / rsync --delete / git clean
archive extraction / sed -i
chmod / chown / Set-Acl
trap / finally / cleanup
```

### Limits

- Linters do not understand user/tenant policy unless explicitly modeled.
- Dynamic code can assemble operations after static inspection.
- Symlink/TOCTOU races happen at runtime.
- Tool subcommands can write caches outside source paths.
- `set -e` and pipeline statuses have exceptions.
- Pre-commit hooks can be bypassed; CI gates are required.
- Tool configs/plugins can execute code or write caches, requiring trust boundaries.

Review conclusions must combine **dataflow, policy, and tests**, not solely ShellCheck/PSScriptAnalyzer output.

## 63. Layered evaluation of Bash/POSIX scripts

| Layer | Example check | What remains unproven |
| --- | --- | --- |
| Parse | `/bin/sh -n file.sh`. | Runtime commands/paths. |
| Static rules | `shellcheck -s sh file.sh`. | Object authorization. |
| Quoting | Review `"$@"`, `"$path"`, globs. | Symlinks/TOCTOU. |
| Error handling | Capture status/pipe behavior. | Crash durability. |
| Temp creation | `mktemp -d`, `umask`. | Trusted root/full cleanup. |
| Publish | Stage/validate/replace. | Race-free multi-file transactions. |
| Cleanup | `trap` + ownership guard. | SIGKILL/crash cleanup. |
| Runtime | Temp fixtures and fault injection. | Full production scale. |

If the target requires Bash, use Bash parser/semantics. If POSIX sh, avoid Bash-specific `[[ ]]`, arrays, `source`, and `pipefail` unless stated in the contract.

## 64. Layered evaluation of PowerShell

PowerShell introduces additional pitfalls:

- Pipelines pass **objects**, not just text.
- `-Path` can expand wildcards; `-LiteralPath` targets exact paths on supporting cmdlets.
- `-Force` is not a security check.
- `Remove-Item -Recurse` carries a wide blast radius.
- `$ErrorActionPreference` and non-terminating errors alter control flow.
- `try/catch/finally` does not survive forced kills.
- `Move-Item`/provider paths have custom semantics and errors.
- `Set-Content`/`Out-File` encoding/newline defaults vary by edition.
- ACLs, reparse points, long paths, and UNC require Windows policies.
- Native commands and cmdlets have separate error models (`$LASTEXITCODE` vs PowerShell errors).

**Never write tests blindly checking `$?`**, as cmdlet vs native error handling differs and subsequent commands alter status.

## 65. PowerShell: non-terminating errors and `-ErrorAction Stop`

Review sample:

```powershell
try {
    $item = Get-Item -LiteralPath $path -ErrorAction Stop
    # No write performed yet; metadata inspection only.
}
catch {
    Write-Error "Cannot inspect target safely"
    throw
}
```

### Meaning

- On supporting cmdlets, `-ErrorAction Stop` converts non-terminating errors into terminating errors caught by `catch`.
- `$item` reflects the object at call time; **it does not lock object identity for later operations**.
- Logged messages should redact paths/secrets where needed.
- Native executables report errors differently; `-ErrorAction Stop` on a cmdlet does not automatically catch native process exit codes.
- Never mask errors globally with `Continue` or `SilentlyContinue` when data integrity is at stake.
- Checking first and then calling `Remove-Item` by path string still leaves a TOCTOU race needing architectural mitigation.

## 66. Python: `try/finally` and errors during cleanup

An application pattern:

```python
temporary = allocate_temporary_resource()
try:
    run_stage(temporary)
    validate_stage(temporary)
    publish_stage(temporary)
finally:
    cleanup_own_temporary_resource(temporary)
```

This is **design pseudocode**, not copy-paste API code.

### Reviewer must verify

- Can cleanup raise an exception and mask the original error?
- If publish succeeds, does cleanup avoid deleting the destination output?
- If validation fails, is staging quarantined or deleted?
- Could cleanup ever target a resource created by another process?
- Are all file handles closed cleanly?
- Could `TemporaryDirectory` contain mounts/symlinks pointing outside?
- If killed via SIGKILL or host reboot, how does orphan scanning work?

**Cleanup failures are meaningful failures**, neither to be silenced nor allowed to hide the primary error.

## 67. CI: ephemeral checkouts are not absolute sandboxes

In CI, scripts often run with:

- Writable checkouts.
- Git credentials or tokens.
- Network access.
- Shared caches/working directories.
- Mounted service credentials.
- Artifact upload permissions.
- Container volumes or host sockets.

### Review before running destructive scripts

- Does the job use `contents: read` when repo writes are unnecessary?
- Are untrusted PRs denied access to secrets?
- Are `TMPDIR` and artifacts shared across jobs?
- Do staged outputs sit in a private temp workspace?
- Does cleanup touch strictly owned paths?
- Could any operation pollute cache keys read by trusted jobs?
- Can PR-controlled actions/plugins execute code during setup?
- Should quality checks be separated from publish/deploy jobs?

**CI does not automatically make delete commands safe**; it limits blast radius only if runners, credentials, and volumes are properly isolated.

## 68. Containers, rootless mode, and volume mounts

Inside containers:

- UID/GID mapping can make files map to different owners on the host.
- `/tmp` may sit on an ephemeral layer, tmpfs, or dedicated mount.
- Bind mounts expose host data inside lexical container directories.
- A container running as namespace root still holds broad power over mounted volumes.
- Image `WORKDIR` may differ from expected script cwd.
- Filesystems may be read-only except for select writable mounts.
- Mount points under `/app` may still hold production data.
- Environment/secret mounts follow separate lifecycles.

### Mandatory question

**May the script delete all of `/app/cache`?** Only say yes after confirming `/app/cache` is a job-private cache and **not a bind mount holding external data**.

## 69. When must merge/publish be blocked?

A reviewer must require fixes before deployment if:

- Trusted root is unclear or users can supply arbitrary absolute targets.
- Cleanup uses wildcards or recursive deletion in shared directories.
- Temp filenames are predictable and pre-creatable by attackers/peers.
- Sensitive data is written to world-readable temp files.
- Source is deleted before destination verification in cross-volume moves.
- `>` directly overwrites critical assets without rollback/atomicity policies.
- Exporter errors are masked by pipelines or `|| true`.
- Symlink/junction/mount boundaries violate the threat model.
- Concurrent writers can overwrite one another.
- The script adds `sudo`/`chmod 777` to bypass permission errors.
- Preview diverges from apply or destructive changes lack review approval.
- Tests run solely against production data.
- `"SUCCESS"` is reported without verifying postconditions.

**Blockers must state the risk and fix criteria**, not just "code isn't clean".

## 70. Writing actionable review comments

Good comment sample:

> Writing directly to `report.json` via `>` truncates the existing report before the exporter finishes. Please create a staged file via a unique temp-allocation API **inside the same authorized output directory**, verify exit status and schema, and publish through a controlled replacement. Add nonzero-exporter and simulated disk-full tests confirming the old report stays intact and the wrapper returns nonzero.

Second sample:

> Cleanup currently sweeps `*.tmp` inside a shared directory, risking deleting another job's temp files. Track the exact job-created temp directory and clean up only objects owned by that `operation_id`. Add two-job concurrency and orphan-temp recovery tests.

### Review structure

1. **Source location** and input→operation flow.
2. **Affected asset** and trigger condition.
3. **Consequence** and justified severity.
4. **Proposed fix** matching platform, permissions, and concurrency.
5. **Acceptance tests** (including failure cases).
6. **Residual limits** to monitor during rollout.

A strong comment tells the script author **exactly what must change to earn approval**.

## 71. Lab 1 — Build a write-set before reading delete commands

**Prompt:** A CI script performs:

```text
1. Reads input.csv.
2. Creates .stage/<random>/output.json.
3. Writes build.log using stdout redirection.
4. Copies output.json to results/current.json.
5. Deletes .stage after publish.
6. Runs a package manager that may update its cache.
```

### Tasks

- Identify the **read-set** and **write-set**.
- Point out one indirect write easily overlooked.
- List missing details needed before approval.

### Suggested answer

**Read-set:** `input.csv`, script/configs, dependencies. **Write-set:** stage directory/file, `build.log`, `results/current.json`, package cache, and any lock/temp metadata created by tools. Missing details: root/owner of stage, log, and cache; overwrite policy on `current.json`; CI runner identity; concurrency; and cleanup if step 4 fails. Insufficient evidence to approve if these paths could affect out-of-scope data.

**Lesson:** One "generate report" step can trigger multiple filesystem side effects.

## 72. Lab 2 — Spot unsafe temp files

Read the pseudocode:

```sh
#!/bin/sh
temp_file="/tmp/run-$$.txt"

printf '%s\n' "sample" > "$temp_file"
process_temp "$temp_file"
rm "$temp_file"
```

### Questions

1. Does the PID guarantee the name does not exist yet?
2. Does the trailing cleanup always run?
3. With what permissions is the file created?
4. What happens if another process pre-creates a symlink?
5. What is the minimal fix?

### Answer

(1) No. (2) No, not on early exit, crash, or signal. (3) Unverified—depends on mode/umask/ACLs and redirection. (4) May write through the symlink to an unintended target depending on OS/open behavior. (5) Use a secure exclusive tempfile creation API (`mktemp` under a trusted root or `mkstemp`), inside a private directory, with controlled lifecycle/cleanup—and never use `mktemp -u` as a lock.

Do not run this snippet on a shared host; it is strictly a review example.

## 73. Lab 3 — Testing "target under root" lexically

Python lab operating purely on strings, **reading or deleting zero files**:

```python
from pathlib import PurePosixPath

root = PurePosixPath("/srv/jobs")
targets = (
    PurePosixPath("/srv/jobs/task-42"),
    PurePosixPath("/srv/jobs-archive"),
    PurePosixPath("/srv/jobs"),
    PurePosixPath("/srv/jobs/../secret"),
)

for target in targets:
    # PurePath checks components; does not access real filesystem.
    try:
        relative = target.relative_to(root)
    except ValueError:
        lexical_child = False
    else:
        # A lexical child check must also normalize/reject '..'
        # components according to the input ID contract.
        lexical_child = (
            relative != PurePosixPath(".")
            and ".." not in relative.parts
        )

    print(str(target), lexical_child)
```

### Key takeaways

- `/srv/jobs/task-42`: lexical child.
- `/srv/jobs-archive`: sibling; reject.
- `/srv/jobs`: root itself; reject if policy allows children only.
- `/srv/jobs/../secret`: reject due to `..` component despite starting with root prefix.

**Limit:** `PurePosixPath` does not resolve symlinks/mounts, check authorization, or prevent TOCTOU. Never rely on this check alone to authorize production deletions.

## 74. Lab 4 — Symlinks make lexical scope insufficient

Inside a self-created Python temp workspace:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="link-review-") as tmp:
    base = Path(tmp)
    jobs = base / "jobs"
    outside = base / "other"
    jobs.mkdir()
    outside.mkdir()

    link = jobs / "shortcut"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:
        print("symlink unavailable:", type(exc).__name__)
    else:
        print("link entry in jobs:", link.parent == jobs)
        print("resolved target in jobs:",
              link.resolve().is_relative_to(jobs.resolve()))
```

### Prediction

The link entry sits lexically inside `jobs`, yet its resolved target lies in `other`. No `rm`, `rmtree`, or writes to the link target occur.

### Limits

- `Path.is_relative_to` requires Python 3.9+.
- Some Windows/filesystems require privileges to create symlinks.
- `resolve` is a snapshot and does not stop subsequent TOCTOU.
- Production code needs policy/hardening using object/file handles if the threat model lets other actors mutate the tree.

## 75. Lab 5 — Using tempfile APIs inside an isolated workspace

Python lab independent of `/srv`, `/etc`, or real source data:

```python
from pathlib import Path
from tempfile import TemporaryDirectory, NamedTemporaryFile

with TemporaryDirectory(prefix="temp-lifecycle-") as tmp:
    root = Path(tmp)
    with NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=root,
        prefix="stage-",
        suffix=".txt",
        delete=False,
    ) as output:
        output.write("records=3\n")
        staged_path = Path(output.name)

    assert staged_path.parent == root
    assert staged_path.read_text(encoding="utf-8") == "records=3\n"
    print("Stage validated; root is disposable test workspace")
```

### Assessment

- Temp workspace and file are allocated via dedicated APIs.
- Contents are validated before completion.
- `TemporaryDirectory` cleans up test objects on normal exit.
- Avoids `rm -rf` on raw user input.
- Production apps require explicit error checks instead of `assert`, plus checksum/schema and retention policies.
- If another actor can replace the stage with a link, name-based reopening still has a race; private directory ACLs/ownership matter.

## 76. Lab 6 — Pre-commit failures must leave prior output intact

Using Python fixtures inside a temp workspace only:

```python
from pathlib import Path
from tempfile import TemporaryDirectory, NamedTemporaryFile

with TemporaryDirectory(prefix="stage-failure-") as tmp:
    root = Path(tmp)
    dest = root / "report.txt"
    dest.write_text("old-good\n", encoding="utf-8")

    stage = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=root,
            delete=False,
        ) as handle:
            stage = Path(handle.name)
            handle.write("invalid-content\n")

        # Simulate validation failure before commit.
        valid = stage.read_text(encoding="utf-8") == "new-good\n"
        if not valid:
            print("Rejected staged content; no publish performed")

        assert dest.read_text(encoding="utf-8") == "old-good\n"
    finally:
        if stage is not None and stage.exists():
            stage.unlink()
```

### Question

Why did the old output stay intact?

**Answer:** Staging used a separate file and **skipped replacement** when validation failed. This demonstrates the preserve-old-before-commit pattern. While this test does not cover crash durability or concurrent writers, it proves the core invariant: **pre-commit failures must not corrupt published outputs**.

## 77. Lab 7 — Reviewing cleanup when a job is interrupted

Do not run delete commands; analyze the timeline:

```text
00:00 job creates private temp directory A
00:01 job writes data.part
00:02 job begins validation
00:03 process receives SIGTERM
00:04 process may exit or be forcibly killed
00:05 stage A still exists or cleanup is incomplete
```

### Tasks

1. Do `trap` or `finally` handle all cases?
2. Should a script scan and delete all `*.tmp` files on a shared disk?
3. What criteria does a recovery scanner need?
4. If the leftover stage contains secrets, what is required?

### Answer

(1) No—not on SIGKILL, crashes, reboots, or certain failure paths. (2) No; ownership/manifest and a trusted root are needed. (3) Operation ID, root identity, owner, TTL/retention, object type/ACLs, concurrency policy, quarantine/dry-run, and audit. (4) Restrict read permissions, enforce encryption/secure deletion policies per threat model, tighten retention, and never log stage contents.

## 78. Lab 8 — Comparing Windows `-Path` and `-LiteralPath` on paper

A PowerShell script intends to delete strictly:

```text
C:\workspace\lab\report[old].tmp
```

The reviewer sees:

```powershell
Remove-Item -Path $candidate
```

### Questions

- How can `[]` affect behavior?
- What does `-LiteralPath` solve?
- After switching to `-LiteralPath`, what else needs review?

### Answer

`[]` can be treated as a wildcard pattern under `-Path`; `-LiteralPath` on supporting cmdlets passes a literal name. You must still verify trusted root, exact job ownership, reparse points/junctions, account/ACLs, concurrency, retention, and cleanup scope. **Never execute `Remove-Item` on real data in labs.**

## 79. Lab 9 — Cross-filesystem moves cannot be treated as atomic

Analyze the scenario:

```text
Source:
  /workspace/job-42/export.part  (filesystem A)

Destination:
  /archive/job-42/export.json   (filesystem B)

Events:
  copy starts → 70% bytes written → disk full
```

### Questions

1. Can the destination file exist in a partial state?
2. If the `mv` utility moves across devices, is it guaranteed to be an atomic rename?
3. When is it safe to delete the source?
4. Which state must retries record?

### Answer

(1) Yes. (2) No, it may copy then delete. (3) Only after destination is validated by content/version/metadata and policy allows dropping source. (4) Operation ID, staged/destination status, checksum/bytes, owner, conflict/overwrite policy, and partial failure state. If unverified, report `PARTIAL`/`UNKNOWN` and do not delete source.

## 80. Lab 10 — Comprehensive review exercise

**Context:** A CI job builds a report, creates a temp file using its PID, writes directly to `report.json` via `>`, pipes the generator through `| tee log`, and deletes `*.tmp` in a shared workspace.

### Requirements

Write review feedback covering:

1. Trusted root / write-set.
2. Temp creation / ACLs.
3. Truncation before exporter execution.
4. Pipeline status handling.
5. Destination overwrite conflict.
6. Cleanup ownership.
7. Symlink / parent traversal policy.
8. CI secret / logging policy.
9. Negative and concurrency tests.
10. Acceptance criteria for the fix.

### Guiding answer

- **Block** until scope and authorization are clear.
- Use an atomically created private temp directory inside a trusted root.
- Write staged output, capture producer status, validate content, and publish per replacement/transaction policy.
- Eliminate shared wildcard cleanup; clean strictly job-owned objects.
- Withhold unnecessary secrets/permissions from CI test jobs.
- Test exporter failure, existing destination, out-of-root symlinks, simulated disk full, two-job races, SIGTERM, and cleanup failure in dummy workspaces.
- Accept only when prior output stays intact on pre-commit failure, out-of-root files remain untouched, status/reports match reality, and partial recovery is specified.

**Lab takeaway:** Good reviews are not about sprinkling `mktemp` and quotes everywhere; they prove data boundaries hold under success, failure, and concurrency.

## 81. Diagnostic table for reviewing temp files and write scope

| Symptom or indicator | Possible cause | Check / remediation |
| --- | --- | --- |
| Two jobs write same `/tmp/export.tmp` | Fixed name collision | Secure exclusive tempfile allocation, private dir per job |
| World-readable temp file | Overly broad mode/ACL at creation | Create atomically with restricted permissions, `umask`/ACLs |
| Writes wrong file outside workspace | Raw input path or symlink | Trusted root, object authorization, link policy |
| Target `/srv/jobs-old` accepted | String prefix check against `/srv/jobs` | Compare path components, never `startswith` |
| Script deletes allowed root itself | Empty target or root-equal path | Reject empty or equal-to-root, children-only policy |
| `mktemp -u` hits unintended object | Name-only check-then-open race | Atomic `mktemp`/`mkstemp` creation |
| Process crash leaves temp files | Cleanup skipped on crash/SIGKILL | Manifests, orphan recovery, TTL/quarantine |
| Job A cleanup deletes Job B stage | Wildcard sweep in shared temp dir | Exact ownership / operation-scoped cleanup |
| `trap` prints SUCCESS despite export fail | Handler masked exit status | Preserve status, report partial/cleanup errors |
| `rm -r` escapes temp root | Bad path math or mutated tree | Trusted root + object-based policy, fail closed |
| Destination empty when exporter fails | `>` truncated before exporter | Staging + validate + publish |
| Script reports success on partial file | Ignored producer status/schema | Capture status/postconditions, test disk full |
| `tee` makes pipeline exit 0 | Last stage masked earlier error | `pipefail` where supported, or collect each status |
| Stage right yet wrong version published | Concurrent writers at destination | Locks, conditional replace, version checks |
| Cross-volume move loses file | Partial copy-delete and early source delete | Stage/verify destination before source cleanup |
| "Atomic rename" loses output on crash | Confusing atomic visibility with durability | Sync/transaction design per FS and requirements |
| Backup `.bak` overwritten across runs | No versioning/retention/authorization | Backup IDs, snapshots, restore tests |
| `sed -i` changes inode/permissions | Implementation uses temp/rename | Check OS/tool semantics and metadata |
| Archive extraction writes outside root | Path traversal / link entries in archive | Validate manifest, sandbox/quotas/extractor safety |
| `find -delete` deletes another job's temp | Extension alone is not owner identity | Scoped manifest and no cross-job cleanup |
| `rsync --delete` deletes more than intended | Wrong source/dest roots or trailing slash | Preview exact paths, policy, backup |
| `git clean` wipes local files | Cleanup used on non-disposable tree | Restrict to ephemeral checkouts, separate approval |
| `-Path` deletes wrong file with `[]` | PowerShell wildcard expansion | `-LiteralPath` where appropriate, still verify scope |
| Windows service fails to clean temp | Different ACLs/profiles/temp roots | Verify account, temp root, open handles |
| Windows temp path points to another share | Junction/reparse point/UNC | Platform-specific identity/volume policy |
| Process hangs during cleanup | Open file handles, locks, network mounts | Timeouts, resource ownership, recovery |
| Script uses `sudo` to fix write errors | Broken permission model | Service identity / least privilege per policy |
| `.tmp` file with token gets logged | Missing secret classification/cleanup | Restrict ACLs, redact logs, retention policy |
| CI job passes lint yet wipes prod mount | Wrong container mounts/permissions | Sandboxes, read-only mounts, scoped writable dirs |
| `chmod` after create leaks briefly | Created public before restricting | Secure creation/ACLs upfront |
| `Path.resolve` passes yet writes wrong object | TOCTOU between check and use | Handle-relative APIs, permission controls |
| Preview matches yet apply diverges | Mutable tree / concurrency | Revalidate object identity at apply time |
| Hard link alters another file's contents | Shared inode/object | Type/link policy, file identity controls |
| Disk full corrupts output | Unclassified partial stage/commit | Validate write/close, fail precommit, recovery |
| Retries cause duplicate appends | Non-idempotent operation | Idempotency keys/transactions/versions |
| Cleanup claims done yet files remain | Unchecked return status / postconditions | Capture cleanup results and orphan scanner |

**This table provides hypotheses and verification steps.** Always inspect actual permissions, runtime, filesystem, and code before concluding root cause.

## 82. Thirty self-check questions and answers

### Question 1 — Write scope

**Q:** Why build a write-set before approving a script?

**A:** To identify every object that could be created, written, deleted, or metadata-altered—including logs, caches, and temp files—and compare them against authorized policy.

### Question 2 — Redirection

**Q:** What can `exporter > report.json` do even if `exporter` fails to start?

**A:** The shell can truncate/create `report.json` while opening redirection before executing `exporter`, destroying prior data.

### Question 3 — Temporary files

**Q:** Is `temp=/tmp/job.tmp` safe when multiple jobs run?

**A:** No. Predictable names collide and risk pre-creation/symlink attacks depending on permissions.

### Question 4 — PID

**Q:** Does adding `$$` to a temp filename guarantee exclusivity?

**A:** No. PIDs are predictable and reusable; it does not atomically reserve a file.

### Question 5 — `mktemp -u`

**Q:** Why avoid `mktemp -u` followed by opening the file later?

**A:** It picks a name without creating the object, opening a race between name selection and open/create.

### Question 6 — `umask`

**Q:** Does `umask 077` protect an already-existing file with broad permissions?

**A:** No. Umask governs default bits on newly created files per API; it does not modify ACLs/modes of existing objects.

### Question 7 — Temp root

**Q:** Should `$TMPDIR` from any caller be trusted by default?

**A:** No. Verify the root comes from trusted config, exists, and has appropriate owner, permissions, and volume.

### Question 8 — Cleanup

**Q:** Do `trap` or `finally` guarantee cleanup on SIGKILL or power loss?

**A:** No. Orphan recovery/TTL and leftover-state handling are required.

### Question 9 — Cleanup ownership

**Q:** Should cleanup delete all `*.tmp` files in a shared directory?

**A:** No. Extensions do not prove job ownership; clean up via private workspaces, manifests, and identity.

### Question 10 — Directory permissions

**Q:** Does deleting a file on Unix depend solely on the file's write bit?

**A:** No. Unlinking/renaming involves parent directory permissions and security policies.

### Question 11 — String prefix

**Q:** Why is `path.startswith("/srv/jobs")` a flawed containment check?

**A:** It accepts siblings like `/srv/jobs-old`; compare path components instead.

### Question 12 — Root equality

**Q:** Why must a path equal to the trusted root normally be rejected in child cleanup?

**A:** Cleanup should touch only dedicated children; targeting root can wipe the entire workspace.

### Question 13 — `..`

**Q:** Should input `task/../../secret` ever be joined straight onto root?

**A:** No. If the API expects a job ID, reject traversal components and enforce authorization.

### Question 14 — Symlinks

**Q:** If a path sits lexically inside root, is its target guaranteed to stay inside root?

**A:** No. A symlink or junction in an ancestor can point outside.

### Question 15 — Hard links

**Q:** Does blocking symbolic links eliminate all risk of one object sharing another name?

**A:** No. Hard links can share the same file object on supporting filesystems.

### Question 16 — TOCTOU

**Q:** Does a passing `realpath` call prevent races before `rm`?

**A:** No. Permission controls and handle-based APIs are required if concurrent writers exist in the threat model.

### Question 17 — Literal path

**Q:** What does PowerShell `-LiteralPath` solve?

**A:** Prevents parameter wildcard interpretation on supporting cmdlets; it does not check scope or authorization.

### Question 18 — Publish

**Q:** When should direct overwrites be replaced by staging?

**A:** Whenever prior output must stay intact until new output finishes writing/validating, or when atomic visibility and failure recovery are needed.

### Question 19 — Rename

**Q:** Does same-filesystem rename automatically guarantee multi-file transactions?

**A:** No. It normally updates a single directory entry per API, not multi-file consistency.

### Question 20 — Durability

**Q:** Does atomic visibility mean safety across power loss?

**A:** No. Crash durability requires sync/transaction design and checking filesystem semantics.

### Question 21 — Cross-device

**Q:** Is moving between filesystem A and B guaranteed atomic?

**A:** No. Tools can copy-then-delete, leaving partial states on error.

### Question 22 — Source deletion

**Q:** Does seeing the destination file exist suffice to delete the source?

**A:** No. Validate checksum/version/schema/metadata and postconditions per contract.

### Question 23 — Backup

**Q:** Does having `report.bak` mean rollback is guaranteed to work?

**A:** No. Consistency, retention, metadata, and restore tests are required.

### Question 24 — Pipeline

**Q:** Can `producer | tee log` hide `producer`'s status?

**A:** Yes, when the shell pipeline lacks `pipefail` or per-stage status capture.

### Question 25 — Archives

**Q:** Why does archive extraction need its own scope review?

**A:** Entries can contain `..`, absolute paths, links, and huge file counts; inspect archive contents, root, and extractor behavior.

### Question 26 — Shared temp

**Q:** Does a private temp directory prevent two jobs publishing to the same `report.json` from colliding?

**A:** No. The destination needs its own concurrency/conditional-commit policy.

### Question 27 — Containers

**Q:** Is a script inside a container guaranteed unable to modify host data?

**A:** No. Bind mounts, sockets, identities, and permissions can expose host data.

### Question 28 — Error handling

**Q:** Should `"SUCCESS"` be printed right after a write without checking exit status and postconditions?

**A:** No. Partial writes, errors, or pending cleanup could exist; success must be proven.

### Question 29 — Review blocker

**Q:** When must a data-cleaning script be blocked?

**A:** When trusted root/authorization are unclear, recursive deletion is overly broad, temp naming/ACLs are unsafe, recovery is missing, or out-of-scope access remains unmitigated.

### Question 30 — End-to-end workflow

**Q:** What is the most thorough way to review temp files and data mutations?

**A:** Identify permissions and write-set → trace path dataflow → check temp allocation/permissions → check symlinks/mounts/TOCTOU → staging/commit/backup → cleanup/recovery → dummy-data fault-injection sandbox → verify postconditions and report accurately.

## 83. Pre-approval script review checklist

- [ ] Are the business objective and exact permitted write targets described?
- [ ] Is there an explicit trusted root from trusted deployment configuration?
- [ ] Are read-set and write-set clearly separated?
- [ ] Are stdout/stderr redirections, logs, caches, locks, and temp files included?
- [ ] Are process user/account/effective permissions identified?
- [ ] Did the script avoid defaulting to root/admin to paper over permission errors?
- [ ] Are empty inputs and unset paths rejected before operating?
- [ ] Are targets equal to root, filesystem root, or out-of-scope parents rejected?
- [ ] Are user-supplied IDs validated instead of accepting arbitrary raw absolute paths?
- [ ] Is job/tenant authorization verified independently of path containment?
- [ ] Did the code avoid string-prefix checks as sole security boundary?
- [ ] Are `.`/`..`/absolute/drive-relative paths handled properly for the OS?
- [ ] Are symlinks, junctions, and reparse points checked at leaf and ancestors?
- [ ] Is there a policy for mounts, bind mounts, and crossing filesystems?
- [ ] Are lexical vs resolved paths and TOCTOU races distinguished?
- [ ] If untrusted concurrent writers exist, are proper handle APIs and permissions used?
- [ ] Is object type verified before operating?
- [ ] Are file/directory owners, modes/ACLs, and parent permissions checked?
- [ ] Are sticky bits, default ACLs, and service sandboxes accounted for where relevant?
- [ ] Are fixed/predictable temp filenames in shared directories avoided?
- [ ] Are `mktemp -u` and `tempfile.mktemp()` avoided for "reserving names"?
- [ ] Are secure exclusive creation APIs used for temp objects?
- [ ] Does the temp root live inside an authorized, writable, private area?
- [ ] Are protective permissions applied immediately upon temp creation?
- [ ] Are secrets in temp files, stderr, logs, crash dumps, and artifacts audited?
- [ ] Is a dedicated temp directory used per job/operation where suitable?
- [ ] Are exact job-created temp files/dirs tracked?
- [ ] Does the lifecycle follow allocate → populate → validate → commit → cleanup?
- [ ] Does cleanup run on normal exit and common error paths?
- [ ] Is the original error/status preserved when cleanup fails?
- [ ] Is there recovery for SIGKILL, reboots, and partial states?
- [ ] Is wildcard cleanup in shared directories avoided?
- [ ] Are backups protected from temp-file deletion?
- [ ] Are staging files, published outputs, and recoverable backups clearly separated?
- [ ] Are direct `>` writes into critical data avoided prior to validation?
- [ ] Are producer/pipeline statuses captured accurately?
- [ ] Are schema, byte counts, checksums, and metadata validated before publish?
- [ ] Is there an overwrite/conflict policy for existing destinations?
- [ ] Are source/destination verified on the same filesystem before assuming atomic rename?
- [ ] Is atomic visibility separated from durability and multi-file consistency?
- [ ] Are disk full, quotas, partial writes, and close errors handled?
- [ ] On cross-filesystem copy+delete, is destination verified before deleting source?
- [ ] Are rollback procedures and restore tests run on dummy data?
- [ ] Are idempotency/operation IDs present for retries and duplicate runs?
- [ ] Is there a concurrency/locking/conditional-replace strategy?
- [ ] Are exact filenames with spaces, newlines, Unicode, and leading hyphens tested?
- [ ] Is line-by-line parsing of `ls`/`find` output avoided for arbitrary filenames?
- [ ] Is PowerShell `-Path` wildcard expansion mitigated with `-LiteralPath` where needed?
- [ ] Are PowerShell non-terminating errors and `$LASTEXITCODE` checked?
- [ ] Are CMD percent/delayed expansion and `del`/`rmdir` reviewed?
- [ ] Are `sed -i`, archive extraction, `rsync --delete`, and `git clean` reviewed if present?
- [ ] Are missing source, permission denied, and existing destination tested?
- [ ] Are validation failures tested to confirm old published data stays intact?
- [ ] Are cleanup failure and orphan recovery tested without risking real data?
- [ ] Are symlink/junction/mount boundaries tested on the target OS?
- [ ] Are two-job races and retry behaviors tested where applicable?
- [ ] Are process interrupts/timeouts and resulting state verified?
- [ ] Do all labs touch strictly test-owned temp workspaces?
- [ ] Do CI test jobs run with least privilege and no production secrets?
- [ ] Are container writable mounts checked against host/production exposure?
- [ ] Are manifests/previews and approvals enforced before destructive apply?
- [ ] Are identity and policy revalidated at apply time?
- [ ] Do logs/reports distinguish SUCCESS, DENIED, PARTIAL, UNKNOWN, and CLEANUP_PENDING?
- [ ] Are operation ID, source revision, tool version, and outcome audited?
- [ ] Are unverified limitations explicitly recorded?
- [ ] Did the reviewer verify fixes via failure tests and postconditions, not lint PASS alone?

## 84. References

Consult documentation matching the **exact shell, utility, OS, filesystem, and security policy version**:

1. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html): redirections, variables, command execution, and exit status.
2. [POSIX `trap`](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/trap.html): exit actions and signals per shell standard.
3. [POSIX `rm`](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/rm.html): file/directory removal semantics.
4. [POSIX `mv`](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/mv.html): rename/copy behavior on move.
5. [GNU Coreutils — `mktemp`](https://www.gnu.org/software/coreutils/manual/html_node/mktemp-invocation.html): temp creation and options.
6. [GNU Coreutils — `rm`](https://www.gnu.org/software/coreutils/manual/html_node/rm-invocation.html): recursive remove flags.
7. [GNU Coreutils — `mv`](https://www.gnu.org/software/coreutils/manual/html_node/mv-invocation.html): replace and cross-device behavior.
8. [GNU Findutils Manual](https://www.gnu.org/software/findutils/manual/html_mono/find.html): traversal, link handling, and `-delete`.
9. [Python — `tempfile`](https://docs.python.org/3/library/tempfile.html): `mkstemp`, `TemporaryDirectory`, `NamedTemporaryFile`.
10. [Python — `os.replace`](https://docs.python.org/3/library/os.html#os.replace): replace semantics and atomic rename conditions.
11. [Python — `pathlib`](https://docs.python.org/3/library/pathlib.html): path objects, `resolve`, `is_relative_to`.
12. [Python — `shutil`](https://docs.python.org/3/library/shutil.html): move/copy/rmtree and platform behavior.
13. [PowerShell — `New-TemporaryFile`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/new-temporaryfile): temp file creation.
14. [PowerShell — `Remove-Item`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/remove-item): literal paths, recursion, and force.
15. [PowerShell — `Move-Item`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/move-item): file/provider move semantics.
16. [PowerShell — `about_Try_Catch_Finally`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_try_catch_finally): error/cleanup control flow.
17. [Microsoft — Reparse Points](https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points): Windows junction/link handling.
18. [Microsoft — GetFinalPathNameByHandle](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew): final path from a file handle.
19. [Linux — `openat2(2)`](https://man7.org/linux/man-pages/man2/openat2.2.html): Linux-specific resolution restrictions.
20. [Linux — `unlinkat(2)`](https://man7.org/linux/man-pages/man2/unlink.2.html): unlink relative to a directory handle.
21. [Linux — `renameat2(2)`](https://man7.org/linux/man-pages/man2/rename.2.html): rename atomicity and flags.
22. [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): untrusted filesystem paths.
23. [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): file storage, naming, and permissions.
24. [Dockerfile Reference](https://docs.docker.com/reference/dockerfile/): writable layers, ENV, WORKDIR, and volumes.
25. [GitHub Actions Security](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions): CI tokens and untrusted workflows.

**Limitations:** No single regex, `realpath` call, or `try/finally` guarantees a script stays in scope across every filesystem, OS, and threat model. POSIX, Windows, network filesystems, containers, and concurrent actors differ in semantics. Code snippets here are review/lab examples meant to **illustrate invariants**, not an audited production file-mutation library. For critical data, apply security reviews, permission design, integration tests, recovery/restore tests, and operational policies.

## 85. Summary

**Reviewing temporary files and data mutation scope means auditing permissions, object identities, and failure modes—not merely checking shell syntax.** Reviewers must map a write-set across every redirection, log, cache, staging file, overwrite, rename, delete, and metadata change, checking each against trusted roots, job ownership, and authorization. Temp files must be allocated via safe exclusive APIs with proper permissions upfront, validated before publish, cleaned up strictly by job ownership, and paired with crash recovery when cleanup cannot run.

Never equate string prefixes with descendant paths, or lexical scope with object identity. Symlinks, hard links, Windows junctions, mounts, and TOCTOU races allow a path "looking inside root" to mutate external data. Quoting, `-LiteralPath`, and canonicalization are necessary layers within their bounds, yet do not grant authorization or stop every race. For critical outputs, avoid direct truncation; stage, verify status/content, publish under policy, and separate atomic visibility, crash durability, and multi-writer consistency. Cross-filesystem moves can copy-then-delete and need verification before source removal.

A defensible review decision follows **clear goals and permissions → write-set → path dataflow/type/link/identity → temp/commit/cleanup design → dummy-data fault injection → postcondition verification and accurate reporting**. Whenever impact scope or rollback cannot be proven, **fail closed and require fixes** instead of adding `-Force`, `sudo`, or broader recursive cleanup. That is the foundation for script automation whose data mutations remain controllable, explainable, and recoverable on failure.
