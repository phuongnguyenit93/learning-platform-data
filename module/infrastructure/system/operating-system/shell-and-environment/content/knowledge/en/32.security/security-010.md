# Verifying Path Scope Before Delete or Move Operations

> **Chapter:** Security
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment across shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing scripting, process control, PATH configuration, and distinguishing Bash from PowerShell to automate safely and inspectably.

A build-cleanup job receives `workspace=/srv/jobs/task-42` and intends to delete the `cache` subdirectory. When joining path strings without validation, it can accept a `../` value and escape the workspace. The first attempted fix is usually verifying that `target` **starts with** `/srv/jobs`; that still accepts `/srv/jobs-backup`, which does not belong under the authorized root at all. The second attempted fix is calling `realpath` and checking; that improves certain cases, yet **does not eliminate races by itself**: another actor can swap a symlink or directory between check time and operation time.

**Deletions and moves have lasting side effects, so you must verify the right object, right scope, right permissions, and right moment.** Mistakes can destroy data, expose files in an unprotected destination, alter ownership/ACLs during cross-volume copies or source removals, or disrupt services. Even a properly quoted command can delete **the exact path passed while deleting the wrong logical directory**.

This lesson teaches how to design **safe path boundaries** in Bash/POSIX shells, PowerShell, CMD, and Python APIs. It emphasizes *root allowlists*, separating lexical checks from filesystem checks, handling symbolic links/junctions, `..`, Windows drives/UNC, path traversal, race conditions, and **fail-closed** policies. Hands-on labs create only dummy data in a learner-owned temporary directory and default to **preview/no deletion**. There is no requirement to run `sudo`, change system permissions, or test deletion commands against real data.

## 1. Learning Objectives

After this lesson, you can:

1. Explicitly state the **allowed root** and operation type before accepting any path.
2. Distinguish **user input**, workspace root, source, destination, and outcome.
3. Explain why prefix checks using `startswith`/`-like "$root*"` can fail.
4. Distinguish **path-component** checks from arbitrary string comparisons.
5. Identify absolute paths, relative paths, `.`, and `..`.
6. Distinguish *lexical normalization* from *filesystem canonicalization*.
7. Understand symlinks, hard links, junctions, and Windows reparse points at a security level.
8. Recognize how trailing slashes and tool-specific symlink handling affect the target object.
9. Distinguish **unlinking a symlink** from **following a symlink to affect target data**.
10. Understand why `realpath`/`Resolve-Path` cannot be trusted as complete authorization.
11. Verify **target is not the allowed root itself** prior to recursive operations.
12. Choose destination paths with appropriate parents, filesystems, and policies.
13. Distinguish same-filesystem `rename` from cross-volume **copy-then-delete**.
14. Understand that atomic directory-entry rename does not equal a multi-file transaction.
15. Apply *least privilege* for cleanup/migration service accounts.
16. Implement dry-runs and preflight manifests to review scope.
17. Avoid parsing arbitrary paths via `ls`, `for f in $(find ...)`, or newline-delimited text.
18. Use quoting, `--`, and tool-specific options without mistaking them for path authorization.
19. Know the limits of `rm -rf`, `mv`, `find -delete`, `Remove-Item`, and `Move-Item`.
20. Validate paths with Python `pathlib`/`os.path` at the appropriate layer.
21. Validate paths in PowerShell without relying solely on string prefix matching.
22. Recognize parser and expansion traps when operating in CMD/batch.
23. Understand TOCTOU between checking and deleting/moving.
24. Know when directory-handle/file-descriptor-relative APIs are required.
25. Choose fail-closed behavior when symlinks, permissions, or volumes cannot be verified.
26. Plan write permissions, backups, rollbacks, and auditing before high-impact changes.
27. Test edge-case paths, spaces, Unicode, symlinks, races, and I/O failures.
28. Write a security checklist for CI/cron cleanup and file-moving scripts.

## 2. Start From a Policy, Not a Command

A command by itself does not define what locations are valid:

```sh
rm -r "$path"
```

If `$path` evaluates to `/`, a system directory, or an unintended path caused by an empty variable, the fallout is severe. Although proper quoting keeps the value from splitting into multiple arguments, it **never checks whether `$path` is authorized for deletion**.

Instead, write an explicit policy:

```text
Operation: delete generated cache only
Allowed root: /srv/myapp/jobs
Allowed type: leaf directory "cache" under a valid job ID
Forbidden: allowed root itself, parent, home, mount point,
           symlink/junction, or unverifiable path
Identity: service account restricted to this workspace
Mode: preview by default; apply requires explicit authorization
Expected effect: remove exactly one cache directory for one job
```

A well-designed tool refuses an operation **even when the path is syntactically valid** if it falls outside business policy.

## 3. Defense-in-Depth Flow Diagram

```mermaid
flowchart TD
    A["Receive job ID and request"] --> B["Validate schema, operation type, allowlist"]
    B --> C["Construct path from trusted root\nreject arbitrary raw absolute paths"]
    C --> D["Check lexical components\n.., absolute, root equality"]
    D --> E["Inspect actual filesystem\nsymlink, junction, kind, parent, volume"]
    E --> F{"Scope definitely valid?"}
    F -->|No| G["Stop safely\nno delete/move"]
    F -->|Yes| H["Preview target list and impact"]
    H --> I["Enforce permission/approval policy, concurrency guard"]
    I --> J["Execute via appropriate API\ncapture status and errors"]
    J --> K["Verify postconditions, audit\nrecovery/backup policy"]
```

This is a **mental model**, not a promise that two check commands followed by one delete command are race-free. If another process can mutate the directory concurrently, stronger OS-level primitives may be required.

## 4. Path Inputs Carry Different Trust Levels

| Value | Source | Risk |
| --- | --- | --- |
| Allowed root | Operator/deployment-managed configuration. | If root is altered, every downstream check fails. |
| Job ID | API, CLI, scheduler, Git branch name. | May contain separators, `..`, metacharacters. |
| File name | Artifact manifest or user list. | May contain spaces, newlines, Unicode, leading `-`. |
| Source path | Existing filesystem entry. | May be a symlink, mount, or unexpected file type. |
| Destination path | Workflow-generated or user-chosen. | May overwrite other data or escape to another root. |
| Environment | `HOME`, `TMPDIR`, `WORKSPACE`, `PATH`. | May be empty, wrong, or caller-controlled. |
| Discovered path | `find`, file watcher, filesystem API. | May change after discovery. |

**Do not promote trust automatically** simply because a value came from an environment variable or an existing filename on disk. Trust must reflect *who controls the source*, not merely data format.

## 5. Clearly Defining "Inside the Root"

Suppose the authorized root is:

```text
/srv/jobs
```

Consider several candidates:

| Candidate | Component-wise inside root? | Notes |
| --- | --- | --- |
| `/srv/jobs/task-42` | Yes | Still requires symlink, ownership, and file-type checks. |
| `/srv/jobs` | **Must not be deleted** if only children are allowed. | Target equals root. |
| `/srv/jobs-backup/task-42` | No | String prefix matches, yet path component differs. |
| `/srv/jobs/../secrets` | No after resolving `..`. | Can escape the root. |
| `/srv/jobs/task-42/../task-43` | Lexically yes after normalization. | Yet job policy may authorize only task-42. |
| `/srv/jobs/task-42/link/file` | Undetermined from text alone. | `link` may point outside. |
| `task-42/cache` | Insufficient information. | Depends on the resolved base directory. |

**Filesystem scope** and **business scope** are separate layers: a path belonging to `task-43` sits inside `/srv/jobs`, yet still falls outside the authorized job.

## 6. Why `startswith(root)` Is Not Enough

Common flawed pseudocode:

```text
if candidate.startswith("/srv/jobs"):
    delete(candidate)
```

It allows:

```text
/srv/jobs-archive
/srv/jobs-old
/srv/jobs2
```

The bug is comparing **raw strings** instead of **path structure**.

### Improving at the Lexical Level

Parse root and candidate using OS path APIs, verifying:

- Root and target are normalized under the same platform rules.
- Root is genuinely a **component-wise ancestor**, not just a character prefix.
- Target **differs from root** when operations are limited to children.
- Absolute/relative paths and drive/UNC forms are handled accurately.
- No symlink/reparse point leads outside policy.
- The final target does not change between check and use when concurrent adversaries exist.

Lexical comparison is necessary yet insufficient when links or races can occur on the filesystem.

## 7. Lexical Normalization Does Not Access the Filesystem

*Lexical normalization* simplifies path syntax tokens:

```text
root/a/./b        → root/a/b
root/a/../b       → root/b
```

It can run **without existing files**. Its output reflects string-path structure only.

### The Symlink Trap

Suppose:

```text
root/a → symlink to /etc
root/a/../b
```

How the actual filesystem resolves each component across a symlink may not match simple string collapse of `a/..`.

**Never confuse `normpath`, `GetFullPath`, or `abspath` with proof that the real path lies inside the root.**

## 8. Canonicalization and Its Limits

*Filesystem canonicalization* traverses existing components to resolve symlinks and determine the real path or underlying object identity.

Example APIs:

- Python `Path.resolve(strict=True)` or `os.path.realpath` per version semantics.
- POSIX `realpath` utility when available with known behavior.
- .NET/Windows APIs handling reparse points and handle-based final paths.
- Java `Path.toRealPath` with explicit link options.

### What Remains Unsolved

1. If the target **does not exist yet**, not every API canonicalizes all the way to the end.
2. A link can be swapped **after inspection**.
3. Filesystems involve bind mounts, junctions, hard links, and mount points.
4. Case sensitivity/normalization differs across volumes.
5. Authorization also depends on **job ID and action policy**.
6. A verified path string might be parsed differently by another command receiving it.

**Canonicalization is a tool for inspecting an object, not a complete authorization protocol.**

## 9. `..` Does Not Appear Only at the Start of a Path

An input such as:

```text
task-42/cache/../../task-99
```

can escape the job root even though it **does not begin** with `../`.

### Stronger Approach

If a parameter **is strictly a job ID**, forbid slashes, backslashes, and dot components outright. For example, allow only:

```text
[a-zA-Z0-9_-]+
```

with bounded length and a defined namespace.

If the input truly must be a **multi-component relative path**, use a path parser, evaluate all `..` segments per policy, and verify the resolved target sits under root. Never rely on a regex saying merely "does not start with `..`."

**Narrowing input freedom to match business needs shrinks the attack surface.**

## 10. Absolute Paths Require Explicit Policy

If an API is meant to delete files inside a workspace, clients should never supply arbitrary absolute paths such as:

```text
/etc
/home/another-user
C:\Windows
\\server\share
```

### Safe Design

- Clients send an **ID/relative name** instead of a raw absolute path.
- The server pulls the root from trusted configuration.
- Construct paths with path APIs rather than shell string concatenation.
- Reject any absolute-path input when the contract expects relative identifiers.
- Validate component/ancestor rules and link policy.
- Never allow users to switch drives/shares via a string "claiming to be relative."

An administrative tool genuinely requiring absolute paths needs its own allowlist/capabilities/approvals rather than sharing routine cleanup policies.

## 11. Never Let an Empty Variable Redefine the Root

Consider:

```sh
target="$WORKSPACE/$JOB"
```

If `WORKSPACE` or `JOB` is empty, `target` can become `/`, a path near the filesystem root, or an existing directory that is **far too broad**.

### Check Before Building Paths

```sh
: "${WORKSPACE:?WORKSPACE must be set}"
: "${JOB:?JOB must be set}"
```

This POSIX parameter-expansion pattern fails when a variable is unset/empty, yet **does not verify the value is valid or authorized**.

Next validate `JOB` as an identifier, take `WORKSPACE` from trusted policy, and reject `target == root`. Never treat "non-empty" as sufficient authorization for destructive commands.

## 12. Symlinks: Name Inside Root, Target Outside

Suppose:

```text
/workspace/build/cache -> /home/operator/documents
```

If a tool follows the symlink prior to a recursive operation, the impact can hit `/home/operator/documents` even though the link name starts with `/workspace`.

### Questions to Ask

- Is the target a symlink or a real directory?
- Is there a symlink in **an ancestor component**?
- Will the command unlink the link, follow the link, or reject it?
- Does a trailing slash alter how resolution behaves?
- Does the tool expose `-L`, `-H`, `-P`, or specific recursive link semantics?
- Can another process swap the link between check and deletion?

There is no single symlink rule shared identically across all `rm`, `find`, PowerShell, Windows reparse points, and programming-language APIs.

## 13. Do Not Equate Unlinking a Symlink With Deleting Target Contents

On many Unix-like systems, removing **the symbolic link itself** differs from following it into the target directory.

Conceptual illustration:

```text
link → /outside
unlink(link)             → removes directory entry "link"
recursive_delete(target) → deletes real data at /outside
```

The danger is that an API/tool might resolve the link and run recursive deletion on **the destination**, or a path might have a symlink **parent** leading to a real directory outside root.

### Rules

- State policy explicitly: is unlinking a symlink entry allowed, or are all links rejected?
- Distinguish a target symlink from an ancestor symlink.
- When recursive deletion inside a root is required, strongly consider **not following links**.
- Never assume one tool's behavior applies to another.
- Under concurrent threat models, use descriptor-relative APIs rather than path-string pre-checks alone.

## 14. Hard Links Are Not Symlinks

A hard link is multiple directory entries referencing the same inode/file object on supported filesystems. It has no target path string like a symlink.

### Why They Still Matter

- A file may have another hard link outside the root; deleting one entry leaves the object intact while another entry exists.
- If an app **overwrites contents through a hard link**, changes appear through the outside entry as well.
- Permissions/ownership operate at the object level.
- Link counts, filesystem types, and backup policies may require review.

**Blocking symlinks does not eliminate shared object references outside the root.** In untrusted writable areas, govern permissions and hard-link restrictions per your threat model.

## 15. Bind Mounts and Mount Points

On Linux/Unix, a directory inside a valid prefix may be a **mount point** or bind mount exposing another filesystem:

```text
/workspace/external-mounted-data
```

Recursive deletion does not automatically know "this belongs outside workspace administration" from the path string alone.

### Policy Decisions Required

- Is crossing filesystem boundaries permitted?
- Is removing a mount point or mounted data permitted?
- Should traversal be restricted by device ID?
- What do `find -xdev`/equivalent options mean on the target?
- Do network mounts introduce different semantics?
- Who holds mount/remount privileges inside the namespace?
- Does the mounted data carry separate backup/retention obligations?

**A resolved path under the root can still reside on storage managed by another domain.**

## 16. Windows Drives, UNC Paths, and Roots Differ From Unix

Windows path formats:

```text
C:\Workspace\jobs\task-42
D:\Archive
\\fileserver\share\project
C:relative-to-drive-cwd
\relative-to-current-drive-root
```

Distinguish `C:\path` from `C:path`: the latter is relative to the working directory of drive `C:` under Windows path semantics.

### Critical Details

- Comparing root and target must respect **drives/volumes** and the Windows path parser.
- UNC shares carry distinct identities and permissions.
- Any folder could be a junction/symlink/reparse point.
- Case-insensitivity does not mean every filesystem shares identical rules.
- `\\?\` extended-length paths and special device namespaces need explicit policy.
- Never join Windows paths by blindly converting `\` to `/` and claiming normalization.
- WSL paths (`/mnt/c/...`) and Win32 paths lack a guaranteed 1:1 security equivalence across tools.

Never port POSIX path comparisons straight into PowerShell/CMD.

## 17. Windows Junctions and Reparse Points

Windows supports reparse-point mechanisms where junctions and symbolic links redirect access to a different target.

### Threat Model

```text
C:\Workspace\jobs\task-42\cache
    → junction to D:\CompanyData
```

Recursive operations can behave differently depending on the API, PowerShell version, filesystem provider, and flags.

### Rules

- Never assume a directory-looking entry is an ordinary directory.
- Detect/reject link-like entries where policy requires.
- Inspect all ancestor components a user could replace.
- Never treat `-Force` as "do not follow junctions."
- Use handle-safe APIs and final-path checks when defending against concurrent attackers.
- Test on the exact target Windows build, PowerShell version, and filesystem.

Never test recursive deletion across junctions on real folders just to guess tool behavior.

## 18. Case Sensitivity and Unicode Normalization

Path comparisons can be affected by:

- Case-sensitive filesystems on Linux.
- Configured case-insensitive volumes on Windows/macOS.
- Per-directory case sensitivity or mounted shares.
- Filesystem Unicode normalization.
- Windows Alternate Data Streams and naming rules.
- Unicode homoglyphs/confusables in display names.

### What to Avoid

```text
lowercase(path).startswith(lowercase(root))
```

as a "universal safe check." Unicode case folding, separators, and volume rules vary.

**Use platform-native path/file-identity APIs** and authorize against real objects for high-stakes operations. Never replace filesystem semantics with ad-hoc string lowercasing.

## 19. Slashes, Backslashes, Trailing Slashes, and Leading Hyphens

A target name could be:

```text
-name
folder with spaces
folder/
folder\name
```

On Unix, `-name` can be parsed as a flag without `--` or an explicit path prefix. On Windows, backslash is the primary separator; in standard POSIX paths, a backslash can be a literal filename character.

### Caution

- `--` terminates options in many GNU/BSD utilities, **not guaranteed in every tool**.
- Prefix `./-name` when a command lacks `--` and relative paths apply.
- Trailing slashes can change how APIs resolve directories vs symlinks.
- Quoting keeps one argument intact; it never prevents root paths or traversal.
- Never pass raw input into command strings via `eval`, `sh -c`, `cmd /c`, or `Invoke-Expression`.

**Quoting, option parsing, and path authorization are three separate layers.**

## 20. `rm -rf`: A Purpose-Built Tool, Not a Validator

On Unix-like systems, `rm -r`/`rm -rf` removes directory trees. Given the wrong input, it causes data loss. `-f` suppresses missing-file errors, which **does not mean the operation was authorized**.

### Minimum Checklist Before Considering It

- Allowed root comes from trusted configuration.
- Target is non-empty, not equal to root, and not `/`.
- Target matches the **permitted object type** per policy.
- Does not follow unexpected symlinks/junctions/mounts.
- Stays within business scope even under root.
- Includes preview/backup/approval when required.
- Running identity has strictly necessary permissions.
- Error handling, auditing, and recovery plans exist.
- If an adversary can mutate targets concurrently, check-then-`rm` alone is insufficient.

**Never paste `rm -rf "$target"` into production scripts believing quoting solves security.**

## 21. What Does `rm -rf -- "$target"` Actually Protect Against?

Across many GNU/BSD implementations:

```sh
rm -rf -- "$target"
```

- Quotes keep the target as a single argument.
- `--` typically terminates option parsing, helpful if `$target` starts with `-`.

Yet it **does not**:

- Verify `$target` sits under an allowed root.
- Stop `$target` from pointing at the root itself.
- Verify owner, mount boundaries, or symlinks.
- Prevent `$target` from changing between check and use.
- Provide backups or rollback.
- Guarantee every embedded `rm` implementation supports `--`.

**Do not equate argument safety with authorization.** In this lesson, this snippet is shown strictly for flag analysis, never to run on real data.

## 22. `find -delete`: Traversal Order and Link Policy Matter Greatly

`find` can filter objects before deleting, yet constructs like:

```text
find ROOT ... -delete
```

carry several pitfalls:

- Overly broad impact if `ROOT` is wrong.
- Mistakes in file type, patterns, and `-o`/`-a` precedence.
- Flag/behavior differences across implementations.
- Symlink and mount traversal behavior.
- Objects changing between enumeration and deletion.
- Filenames containing newlines distorting line-based previews.
- Stale results when concurrent processes create entries.

### Safer Approach

- Run `find` in **list-only mode** first.
- Verify the root and exact tool's traversal policy.
- Never include `-delete` during verification stages.
- Do not treat a preview listing as a multi-file transaction.
- When concurrent adversaries exist, use safer descriptor-based APIs.
- Never pipe `find` output into `xargs rm` under default word splitting.

## 23. Moving Files Is Also a Security-Sensitive Operation

`mv` or `Move-Item` may look safer than deletion, yet:

- The source file disappears from where another component may expect it.
- The destination may get overwritten or placed in the wrong directory.
- Permissions/ACLs/ownership can change across volumes or copy operations.
- Relative destination paths depend on cwd.
- Symlinks/junctions at source or destination can redirect the operation.
- Moving a directory tree can sweep in unexpected files outside scope.
- Cross-filesystem moves may silently degrade into **copy-then-delete**.
- A mid-run crash can leave data in both places or cause inconsistency.

**Verify both source scope and destination scope**, not merely the source path.

## 24. Same-Filesystem `rename` vs Cross-Volume Move

On filesystems supporting POSIX rename, renaming a directory entry within the same filesystem can provide **atomic name visibility** under defined OS rules.

However:

```text
source: /volume-A/jobs/task-42
target: /volume-B/archive/task-42
```

cannot rely on a single atomic rename. The `mv` utility may fall back to copying and removing the source.

### Contract Decisions Needed

- Are cross-device moves permitted?
- Must ACLs, xattrs, ownership, and timestamps be preserved?
- Is overwriting an existing destination permitted?
- If copying fails midway, should source stay intact or partial target roll back?
- If source is a symlink, copy the link or the target contents?
- If destination contains a link or existing directory, what final path results?
- Do consumers require instantaneous consistent state visibility?

**Never market `mv` as a universally safe transaction across every filesystem and goal.**

## 25. Do Not Use Target Existence as Proof of Completion

If a script checks:

```text
archive/task-42 exists
```

and immediately deletes the source, it can destroy the sole complete copy if the destination holds an **incomplete** copy or a stale version.

### Verified Move Sequence

1. Derive source and destination from trusted identifiers.
2. Verify both lie within their respective allowed roots.
3. Verify the **exact source object/version**.
4. Check destination conflict/overwrite policy.
5. Execute copy/move via the chosen mechanism.
6. Verify postconditions: size/checksum/schema/manifest and permissions.
7. Delete source only after copy contracts pass (for copy-then-delete).
8. Capture errors and recovery state on interruption.

This is a **workflow-level design**, not encouragement to cobble together a "transaction" out of `cp`, `cmp`, and `rm` while ignoring races.

## 26. Protect the Root Directory Itself From Replacement

Even if the target passes validation, if an untrusted user can modify the root's **parent directory entry** or swap an ancestor into a symlink, earlier checks become invalid.

### Safeguards

- Root created/managed by a trusted service/administrator.
- Parent directories non-writable by untrusted actors.
- Least-privilege service account.
- Never take workspace roots straight from incoming requests.
- Where untrusted concurrent writers exist, use directory-handle-relative APIs.
- Use version/object identity to detect replacement when supported.
- Log root identity sufficiently for diagnostics without dumping sensitive paths to public logs.

**A trusted path string with untrusted parent entries remains a weak boundary.**

## 27. File Ownership, ACLs, and Service Identity

A path may be inside scope while the process lacks permission to delete it. That reflects **policy**, not a bug to bypass by escalating rights.

### Questions to Ask

- Under which UID/GID (Unix) or token/identity (Windows) does the job run?
- Who owns the parent directory?
- Do ACLs grant delete-object / delete-child permissions?
- Is the path on a mounted volume with special permission semantics?
- Does the file carry immutable/readonly/system attributes?
- Does a background process still hold an open file handle?
- Do retention/compliance policies prohibit deletion even when permissions allow it?

Never run `sudo`, `chmod -R 777`, `takeown`, or broad ACL edits solely to force cleanup commands to succeed.

## 28. Previews and Dry-Runs Must Be Readable and Honest

A minimal preview should record:

```text
operation = DELETE_CACHE
job_id = task-42
trusted_root = /srv/myapp/jobs
selected_target = /srv/myapp/jobs/task-42/cache
target_kind = directory
link_policy = reject symlink ancestors
expected_count / bytes = computed if feasible
apply_mode = false
```

### Common Gaps

- Displayed paths can contain control characters/newlines that forge log lines.
- Previews are point-in-time snapshots; data can change before apply.
- Previews do not prove permissions, disk space, or durability.
- Per-utility dry-runs have limits and do not always avoid every side effect.
- For destructive actions, require approval tied to **operation ID + object identity/version**, not an arbitrary screenshot.

**Previews assist human review, yet never replace runtime authorization.**

## 29. Encoding and Hard-to-Display Filenames

Filenames can include:

- Spaces and tabs.
- Newlines (on many Unix filesystems).
- Quotes and `&`, `;`, `$`.
- Leading hyphens.
- Unicode and visually confusable characters.
- Terminal control characters.
- Windows-specific path component rules.

If a preview prints "one file per line," a newline inside a filename can **mislead item counts and displayed targets**.

### Rules

- Use structured manifests or safe escaping in logs.
- Never feed `ls` output as a deletion list.
- For binary-safe filename streaming, use proven NUL-delimited toolchains or filesystem APIs.
- Never `eval` log/manifest contents to reconstruct commands.
- Display and verify paths with their exact namespace/volume context.

**Filenames are data, never shell source code.**

## 30. Fail Closed When Verification Fails

Conditions requiring immediate refusal:

```text
root path does not exist / not in trusted config
target equals root
target lies outside root
target is an unpermitted link/reparse point
ancestor can be modified by untrusted actor
file kind cannot be determined
destination exists against policy
source and destination not in expected namespaces
permissions/volume identity unverifiable
preview mismatches apply-time object identity
```

### Clear Failure Reporting

A good refusal message:

```text
DENIED: target is outside allowed job workspace.
Requested job ID: task-42
Operation: delete-cache
No files were modified by this request.
```

Claim "No files were modified" strictly when halting **before any mutation**. If copy/delete already started and failed midway, report **partial/unknown** state honestly.

## 31. Python `pathlib`: Check Path Structure First

In Python applications, never build shell commands by string concatenation. `pathlib.Path` makes root, child, and path components explicit:

```python
from pathlib import Path

root = Path("/srv/jobs")
job_id = "task-42"

if not job_id or not all(
    c.isascii() and (c.isalnum() or c in "_-")
    for c in job_id
):
    raise ValueError("Invalid job ID")

candidate = root / job_id / "cache"
print("Candidate:", candidate)
```

### What This Example Does

- Constructs only **a path object** and prints it.
- Deletes or moves nothing.
- Accepts no arbitrary user absolute path.
- Constrains `job_id` to a single component with an explicit character set.
- **Does not yet** check the root on disk, symlinks, permissions, or real objects.

**Path construction is a data-preparation step, not final authorization.**

## 32. Python `Path.resolve` and `is_relative_to`

Within a controlled workspace, you can separate checks like this:

```python
from pathlib import Path

trusted_root = Path("/srv/jobs")
target = Path("/srv/jobs/task-42/cache")

root_real = trusted_root.resolve(strict=True)
target_real = target.resolve(strict=True)

if target_real == root_real:
    raise ValueError("Refuse root itself")

if not target_real.is_relative_to(root_real):
    raise ValueError("Target resolves outside allowed root")
```

### Important Limits

- `is_relative_to` requires Python 3.9+; it compares **path-object components**, without defending against races.
- `resolve(strict=True)` requires the path to exist on disk and typically follows symlinks.
- After checking, symlinks or directories can still be swapped.
- If **unlinking a symlink entry itself**, resolving to its target alters semantics: inspect the entry itself rather than deleting the resolved destination.
- Root and candidate must reside in the same filesystem namespace used by the operation.
- When the target **does not yet exist**, inspect parents under an appropriate creation protocol rather than pretending `strict=True` proves a future object.

**This illustrates scope analysis, not a race-free production deletion function.**

## 33. Python: Lexical `relative_to` Is Not Symlink-Proof

Consider:

```python
from pathlib import Path

root = Path("/srv/jobs")
target = Path("/srv/jobs/task-42/cache")

try:
    relative = target.relative_to(root)
    print("Relative path:", relative)
except ValueError:
    print("Not under lexical root")
```

`relative_to()` here does not access the filesystem or resolve symlinks. If `task-42` is a link to `/home/user`, a path lexically beneath root can escape during filesystem lookup.

### Distinctions to Keep

- `relative_to` on raw paths checks primarily **lexical structure**.
- `resolve(strict=True)` beforehand inspects where existing links currently point.
- **Directory-handle-relative** APIs offer stronger guarantees against concurrent adversaries on supported platforms.
- Job-ID / file-ID authorization remains a separate layer.

Never write `try: candidate.relative_to(root)` and allow recursive deletion unconditionally.

## 34. Python `os.path.commonpath` vs `commonprefix`

An anti-pattern:

```python
import os

root = "/srv/jobs"
target = "/srv/jobs-backup"

# Wrong when used for authorization:
print(os.path.commonprefix([root, target]))
```

`commonprefix` compares **character-by-character**, returning `/srv/jobs`.

A better API for lexical path components:

```python
import os

root = os.path.abspath("/srv/jobs")
target = os.path.abspath("/srv/jobs-backup")

print(os.path.commonpath([root, target]) == root)
```

### Do Not Treat This as Complete

- `abspath`/`commonpath` do not resolve symlinks.
- `commonpath` raises an error for paths on different drives on Windows.
- Case sensitivity and normalization vary by OS/volume.
- You still must block root equality and enforce job-level authorization.
- Handle TOCTOU whenever untrusted concurrent writers exist.

**`commonpath` fixes character-prefix bugs; it does not eliminate all path-traversal hazards.**

## 35. Python: Previewing Candidates in a Lab Directory

This example **creates dummy fixtures inside a `TemporaryDirectory`** without calling `unlink`, `rmtree`, or `move` on the candidates:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="scope-lab-") as temporary:
    allowed = Path(temporary, "jobs")
    allowed.mkdir()

    valid = allowed / "task-42"
    valid.mkdir()

    sibling = Path(temporary, "jobs-backup")
    sibling.mkdir()

    real_root = allowed.resolve(strict=True)

    for candidate in (valid, sibling, allowed):
        real = candidate.resolve(strict=True)
        within = real != real_root and real.is_relative_to(real_root)

        print({
            "candidate": str(candidate),
            "within_child_scope": within,
        })
```

### Expected Output

- `task-42`: `True`.
- `jobs-backup`: `False`.
- Root `jobs` itself: `False`.

A temp context scopes the lab; upon exit, Python removes **only the temp directory created by the lab**. Never turn `allowed` into a production path or tack on recursive deletion from this example.

## 36. Python: What Should You Check When the Path Does Not Exist Yet?

During moves or output creation, the destination may **not yet exist**, causing `target.resolve(strict=True)` to fail.

Sound approach:

1. Fix the trusted destination root, verifying it exists with the expected identity.
2. Parse the relative path, forbidding absolute paths and `..` per contract.
3. Verify existing **real parent directories** or create them via a safe mechanism.
4. Check link/reparse policies at each component.
5. Use exclusive-create/rename/transaction APIs appropriate to the operation.
6. Detect whether another process created the destination first.
7. Handle conflicts instead of overwriting blindly.
8. Verify postconditions.

**Never call `resolve(strict=False)` alone and treat a future path as authorized.** When a path does not exist, the API cannot verify a nonexistent object.

## 37. Python: `shutil.move` Is Not a Universal Atomic Rename

Python provides:

```python
import shutil

# Do not run on real data in labs:
# shutil.move(source, destination)
```

Depending on source, destination, filesystem, and platform, `shutil.move` may perform `os.rename` or fall back to copying and deleting.

### Questions to Decide Yourself

- Are cross-filesystem moves permitted?
- Must metadata and ACLs be preserved?
- How are existing destinations handled?
- Are source/destination symlinks, directories, or regular files?
- Must the operation be **atomic**?
- If copying fails, what state remains intact?
- Are checksums/manifests and recovery required?

When a move requires a multi-step transaction, build an explicit workflow rather than assuming `shutil.move` covers every failure mode.

## 38. Python: Avoid Recursive Deletion Based Solely on `resolve`

Python provides:

```python
from pathlib import Path
import shutil

# Do not put these into production without guards:
# shutil.rmtree(target)
# target.unlink()
```

### Distinct Risks

- `unlink` usually removes a single directory entry (file or symlink depending on platform), not a recursive directory tree.
- `rmtree` traverses and deletes trees, crossing more trust boundaries.
- Some Python builds use a `shutil.rmtree` implementation resistant to symlink attacks on platforms with FD APIs (inspectable via `shutil.rmtree.avoids_symlink_attacks`), yet that never proves **the root path itself was authorized**.
- `rmtree` can still cause data loss if the caller passes the wrong target.
- Trees with symlinks/junctions on Windows require checking exact Python/platform version behavior.

**Language-level APIs do not automatically solve authorization.** Policies and tests remain just as mandatory as with CLI tools.

## 39. POSIX/Bash: Quotes and Arguments Do Not Validate Scope

The shell snippet:

```sh
printf 'Candidate: <%s>\n' "$candidate"
```

uses `"$candidate"` to prevent word splitting and pathname globbing in **the current shell**.

Writing:

```sh
some_tool "$candidate"
```

still requires verifying that:

- The tool will not interpret `$candidate` as an option.
- The command resolved from a trusted `PATH`.
- The path lies inside an allowed root.
- The tool handles symlinks according to policy.
- The tool's semantics match the intended action.
- The file object cannot change between steps.

**Quoting is necessary for argument safety, never proof of scope authorization.**

## 40. POSIX Shell: Reject Arbitrary Identifiers Up Front

Example validating a **business ID** without touching the filesystem:

```sh
#!/bin/sh
set -u

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s JOB_ID\n' "$0" >&2
    exit 2
fi

job_id=$1

case $job_id in
    '' | *[!A-Za-z0-9_-]*)
        printf 'Invalid job ID\n' >&2
        exit 2
        ;;
esac

printf 'Accepted job ID: %s\n' "$job_id"
```

### Significance

- Rejects separators, whitespace, quotes, and `.` in the ID.
- Prevents `..` at the source via a simpler contract.
- Requires no `eval` or external regex utilities.
- Rejects raw paths where an ID is required.

### Limits

- `case` character ranges can depend on locale; if strict ASCII is required, pin and test locale and encoding.
- A syntactically valid ID does not prove the caller **is authorized for that job ID**.
- Server-side namespace/authorization checks are still required.
- No files are deleted or moved in this lab.

## 41. POSIX Shell: Physical Paths Require Proper APIs

Authors often write:

```sh
cd "$candidate" && pwd -P
```

to obtain the physical directory path. This can help when **`$candidate` is an existing directory**.

### Yet It Is Not a Deletion Validator

- `cd` mutates cwd unless wrapped in a subshell.
- `pwd -P` checks the physical directory per shell/OS rules without telling whether a leaf file path is a symlink.
- The candidate might not exist yet.
- Shell path resolution varies across implementations.
- Cwd/dirs can still be changed by another actor.
- Untrusted inputs still require checking against allowed IDs.
- No race-free guarantee exists.

To inspect a directory path for debugging, run inside a subshell:

```sh
if physical=$(cd "$candidate" 2>/dev/null && pwd -P); then
    printf '%s\n' "$physical"
else
    printf 'Directory could not be resolved\n' >&2
fi
```

While this command deletes nothing, **its output reflects only the moment of observation**.

## 42. Bash Arrays Preserve Argument Boundaries

In Bash, filenames with spaces can be kept intact using an array:

```bash
candidates=(
  "task-42/cache"
  "task-43/cache files"
)

for relative in "${candidates[@]}"; do
    printf 'Candidate: <%s>\n' "$relative"
done
```

### Yet Arrays Are Not Security Checks

- Arrays keep entries intact without validating scope.
- They do not strip `../` supplied by users.
- They do not inspect symlinks or mounts.
- They do not verify job ownership.
- Elements must never be fed straight into `rm -rf`.
- Bash arrays do not exist in baseline POSIX `sh`.

**Using boundary-preserving data structures is necessary, not a substitute for action policies.**

## 43. Never Parse `ls` or Line-Delimited `find` Output to Delete

An unsafe pattern with arbitrary filenames:

```sh
for file in $(find "$root" -type f); do
    printf '%s\n' "$file"
done
```

Shell command substitution, word splitting, and pathname expansion can:

- Split a filename containing spaces into multiple words.
- Corrupt names containing newlines/tabs.
- Expand glob characters inside data.
- Strip trailing newlines.
- Mix error text into output if streams are uncontrolled.

### Better Approaches

- `find -exec` where semantics fit.
- NUL-delimited producers/consumers when both support it.
- Filesystem APIs keeping filenames as native objects/strings rather than line protocols.
- Never turn preview listings into executable command strings.
- For recursive deletion, constrain traversal by root and link policy from the start.

**An inaccurate preview can trick humans into approving the wrong targets.**

## 44. `find` With Symbolic Links: Understand `-P`, `-H`, and `-L`

Many `find` implementations provide traversal modes:

- `-P`: do not follow symbolic links per tool policy.
- `-H`: special behavior only for links named on the command line in certain cases.
- `-L`: follow symbolic links during traversal.

### Warnings

- Option position and ordering rules apply.
- Parent symlinks may already have been resolved by the shell or OS earlier.
- Mounted filesystems follow distinct traversal rules.
- `-xdev`/`-mount` constrain filesystem crossings per tool behavior, not as formal authorization.
- Never slap `-delete` onto `find` solely because a preview looked right.
- With concurrent untrusted writers, name-based traversal faces races.

Read the manual for **your exact `find` implementation** and test in a lab rather than trusting snippets copied across systems.

## 45. PowerShell: Lexical Screening With .NET Path APIs

In PowerShell 7+ / .NET supporting `[IO.Path]::GetRelativePath`, you can run **lexical screening**:

```powershell
$root = 'C:\Workspace\jobs'
$candidate = 'C:\Workspace\jobs-old'

$rootFull = [IO.Path]::GetFullPath($root)
$targetFull = [IO.Path]::GetFullPath($candidate)

try {
    $relative = [IO.Path]::GetRelativePath($rootFull, $targetFull)
}
catch {
    throw 'Could not compare paths in the current platform context'
}

$sep = [IO.Path]::DirectorySeparatorChar
$alt = [IO.Path]::AltDirectorySeparatorChar

$isRoot = ($relative -eq '.')
$isOutside = (
    [IO.Path]::IsPathRooted($relative) -or
    $relative -eq '..' -or
    $relative.StartsWith("..$sep") -or
    $relative.StartsWith("..$alt")
)

Write-Output "IsRoot=$isRoot; LexicallyOutside=$isOutside"
```

### What This Snippet Does **Not** Do

- Performs no deletion or move.
- Does not touch the filesystem to detect junctions/symlinks.
- Does not prove volume-path canonical identity across Windows namespaces.
- Does not prove the user holds permissions on the target.
- Does not protect against path changes occurring afterward.

This sample demonstrates **the prefix-comparison bug**, not a complete production deletion validator.

## 46. PowerShell: `Resolve-Path` Is Useful Yet Limited

In PowerShell:

```powershell
$resolved = Resolve-Path -LiteralPath $candidate -ErrorAction Stop
Write-Output $resolved.Path
```

This helps when the path exists and the provider resolves it per its semantics.

### Avoid Confusion

- `-LiteralPath` suppresses wildcard expansion unlike `-Path`.
- Resolved text is not automatically the **final filesystem object identity** when junctions/reparse points exist.
- When the target does not exist yet, `Resolve-Path` fails; inspect parents and creation policy instead.
- Providers like `Registry:` or `Cert:` differ from filesystems and have distinct deletion semantics.
- A resolved path can still change right after checking.
- `$PSVersionTable`/PowerShell edition affects API details.
- For high-value NTFS data protection, consider reparse-point and handle-based APIs.

**`Resolve-Path` is a diagnostic and normalization helper, never an operation authorization.**

## 47. PowerShell: `-LiteralPath` Does Not Guarantee Authorization

Compare:

```powershell
Get-Item -Path $candidate
Get-Item -LiteralPath $candidate
```

If `$candidate` contains wildcard characters (`*`, `?`, `[ ]` per provider), `-Path` can expand patterns and match multiple items.

`-LiteralPath` helps treat the path value **as literal data**, yet:

- A literal path can still point outside the root.
- It can contain junctions or symlinks.
- A literal pointing at a system root remains catastrophic.
- `-Recurse` behavior varies across cmdlets, providers, and versions.
- `-Force` neither overrides policy nor stops races.

**Choosing `-LiteralPath` enforces the data boundary, yet scope/type/link/identity guards remain mandatory.**

## 48. PowerShell: Read-Only Preview Without Deleting

An **observation-only** example on an operator-controlled path:

```powershell
$root = 'C:\Workspace\jobs'

try {
    $item = Get-Item -LiteralPath $root -ErrorAction Stop

    [pscustomobject]@{
        FullName    = $item.FullName
        IsDirectory = $item.PSIsContainer
        Attributes  = $item.Attributes.ToString()
        LinkType    = $item.LinkType
    }
}
catch {
    Write-Error "Cannot inspect configured root: $_"
}
```

### Significance

- Calls neither `Remove-Item` nor `Move-Item`.
- Metadata reveals item type and certain link-like attributes.
- `LinkType` availability and completeness vary across providers and versions.
- The root is a hardcoded example, not a path being created.
- In production, inspect **both ancestors and the target**, not a single item.
- If the directory does not exist, fail with an error rather than creating an arbitrary root.

**Never place `Remove-Item -Recurse -Force` inside a `catch` block when inspection fails.**

## 49. PowerShell `Remove-Item`: Recursive Execution Must Be the Final Step

Commonly seen syntax:

```powershell
# Syntax illustration only; DO NOT EXECUTE on real paths:
# Remove-Item -LiteralPath $target -Recurse -Force
```

### Questions Before Using

- Is `$target` strictly one authorized object?
- Why is `-Recurse` needed?
- Are there links/reparse points inside the tree?
- With `-Force`, how are readonly/hidden/system files affected?
- Is the cmdlet operating strictly on the FileSystem provider?
- Are files currently open in other processes?
- Can two jobs run concurrently?
- Are backups/retention and auditing established?
- If the cmdlet emits a **non-terminating error**, could the caller falsely report success?

When code must halt on errors, many PowerShell cmdlets support `-ErrorAction Stop`. That makes errors catchable; **it does not make deletion scope safe**.

## 50. PowerShell `Move-Item`: Check Both Source and Destination

Commented illustration:

```powershell
# Do not run before guards are complete:
# Move-Item -LiteralPath $source -Destination $destination
```

### Verify First

- Source genuinely belongs under the allowed source root.
- Destination genuinely belongs under the allowed destination root.
- Never move the root itself.
- Target destination either does not exist or follows an overwrite policy.
- Assess whether cross-volume moves alter ACLs/ownership/attributes.
- Ensure reparse points and links behave per policy.
- Account for exact cmdlet version and PSProvider semantics.
- Define which copy survives if a move fails halfway.

**PowerShell cmdlets do not eliminate the need to design transactions/recovery for data migrations.**

## 51. CMD: `%VAR%` and Delayed Expansion Introduce Extra Risks

A batch script might write:

```bat
set "ROOT=C:\Workspace\jobs"
set "JOB=task-42"
set "TARGET=%ROOT%\%JOB%"
```

Yet an untrusted job ID containing `%`, `!`, `"`, `&`, `|`, `^`, or parentheses can alter parsing when interpreted as **batch source**, especially through `call` or `cmd /c`.

### Safer Mindset

- Never build dynamic CMD command strings for deletion.
- Accept strictly **allowlisted job IDs** or invoke process APIs passing explicit argument vectors.
- Keep root paths in trusted configuration.
- Never execute `del`/`rmdir` on unvalidated input.
- For complex operations, move to PowerShell/.NET or runtime libraries with proper path APIs.
- Never use `if exist` alone as a guard: races and links still apply.

**CMD's parser limits make building a safe production path validator in pure batch text very difficult.**

## 52. CMD `rmdir` and PowerShell `Remove-Item` Are Not Equivalent

CMD provides:

```text
rmdir /s
del
move
```

PowerShell provides:

```text
Remove-Item -Recurse
Move-Item
```

They differ in parsers, quoting, options, providers, error handling, and filesystem semantics.

### Never Port Blindly

- CMD quoting rules are not PowerShell escaping syntax.
- `del` in PowerShell may resolve to an alias with different behavior than CMD's `del`.
- Recursive handling of junctions/reparse points varies by implementation and version.
- CMD exit codes differ from PowerShell exceptions and non-terminating errors.
- Wildcard expansion happens at different layers.
- Directory and read-only file handling differ.

When porting scripts, verify **operation semantics**, not merely similar command names.

## 53. Never Use Wildcards for an Explicitly Identified Target

Code meant to delete one job's cache can accidentally become:

```text
root/task-*
```

If a command evaluates wildcards, it can match multiple jobs beyond authorized scope.

### Correct Approach

- Clients supply an exact job ID.
- The server maps ID → exact directory.
- Use literal-path APIs wherever available.
- If a batch deletion is genuinely needed, build an explicit selection query/manifest.
- Preview every object ID and item count.
- Authorize **each individual item**, not just a shared prefix.
- Never derive wildcards from unvalidated usernames or Git branch names.

**Any string containing `*` is no longer an exact target once passed through globbing.**

## 54. Operations on the Same Filesystem Are Not Automatically Authorized

A relative target like:

```text
/srv/jobs/task-42/cache
```

may sit path-wise beneath the root yet actually be:

- Another task's directory via symlink or permissions.
- A mounted volume belonging to another system.
- An output folder actively held by another process.
- A directory under legal hold/retention.
- An artifact referenced by an object store or backup.

### Business Scope

Beyond root paths, check:

- Job ownership.
- Task state/version.
- Object type and provenance.
- Retention policy.
- Concurrency policy.
- Approval thresholds.
- Account and service access controls.

**Proper business authorization can reject a path that filesystem checks place inside the root.**

## 55. TOCTOU: Check Passes Yet the Object Changes

A classic race timeline:

```text
Process A: checks /workspace/job/cache is an ordinary directory
Process B: swaps cache or a parent into a symlink/junction
Process A: operates on the old path string
```

If A's operation performs a fresh path lookup, it can strike **a completely different object** than the one verified.

### Key Takeaways

- `realpath`, `Resolve-Path`, `test -d`, and `Get-Item` are point-in-time observations.
- Advisory locks work only if **all writers** obey them.
- File descriptors/handles stay bound to the opened object, reducing reliance on repeated path lookups.
- Structure directories with clear ownership so untrusted actors cannot swap ancestors.
- Multi-step operations still require transactions/protocols and error handling.

**When an active adversary can mutate the filesystem concurrently, never claim safety from a text-path validator alone.**

## 56. Descriptor-Relative APIs on POSIX

Operating systems expose primitives such as:

```text
openat(...)
unlinkat(...)
renameat(...)
```

and on Linux, resolution-constrained mechanisms like `openat2` depending on kernel/API support.

### Core Concept

Instead of:

```text
check absolute path
later delete same string
```

an application can:

1. Open the **trusted directory** and hold its file descriptor.
2. Resolve child components relative to that descriptor.
3. Pass flags restricting symlink/mount traversal where available and appropriate.
4. Inspect file identity/type directly on the open descriptor.
5. Perform unlink/rename relative to directory handles.
6. Check statuses and update metadata/audits.

### Limits

- `openat2` is Linux-specific with kernel/version requirements, not a generic POSIX API.
- Flags like `O_NOFOLLOW`, `AT_SYMLINK_NOFOLLOW`, `RESOLVE_BENEATH`, and `RESOLVE_IN_ROOT` have distinct scopes/semantics.
- Holding a parent descriptor does not by itself verify an entire recursive subtree.
- APIs still require proper permissions, race handling, mount policies, and hard-link awareness.
- Never write an untested custom native "secure delete" library from conceptual examples alone.

**This is an architectural defense against TOCTOU, not a one-line shell drop-in.**

## 57. Windows: Handle-Based and Final-Path Inspection

On Windows NTFS/reparse points, Win32 APIs can open handles to files/directories, inspect attributes/object identities, and query final paths from open handles depending on open flags and permissions.

### Why This Matters

- A path string may traverse junctions or reparse points.
- Resolved text paths can go stale.
- Volume identity can matter more than matching drive-letter prefixes.
- Files can be reopened via alternate path aliases.
- Handles hold references to the actual object even if pathnames change.

### Design Direction

- Use trusted libraries/SDKs supporting path-traversal constraints.
- Verify `FILE_FLAG_OPEN_REPARSE_POINT`, final-path APIs, and delete/rename-by-handle semantics per documentation and target Windows version.
- Avoid custom native interop unless your team can thoroughly review it.
- Restrict user/service permissions in the workspace.
- Never treat `Resolve-Path` as a full substitute for OS-level object identity verification.

**No single text string captures every facet of object identity on Windows.**

## 58. Locks and Concurrency: Do Not Treat Check-Then-Delete as a Transaction

Two processes can simultaneously try to move/delete a task:

```text
A: path valid, no archive yet
B: path valid, no archive yet
A: starts move
B: starts delete
```

Even when both validate path scope correctly, state consistency breaks.

### Handling Concurrency

- Lock on job ID / object ID in a store with suitable semantics.
- Use database transactions, unique constraints, or leases when workflows track metadata.
- Verify object version before committing.
- With same-host file locks, remember many are **advisory**, requiring every participant to cooperate.
- Across multiple hosts, never assume local file locks suffice.
- After timeouts, reconcile state before retrying.
- Never use plain PID text or lock-file existence as a sole synchronization primitive.

**Path validation and concurrency control are complementary layers.**

## 59. Cross-Filesystem Moves: Copy-Then-Delete Needs a State Machine

Conceptual flow:

```mermaid
flowchart TD
    A["Source + destination authorized"] --> B["Check conflicts / free space / policy"]
    B --> C["Copy to temp in allowed destination area"]
    C --> D{"Checksum/schema/metadata valid?"}
    D -->|No| E["Keep source\nreport partial, clean temp per policy"]
    D -->|Yes| F["Publish destination per commit protocol"]
    F --> G{"New destination verified?"}
    G -->|No| H["Stop and reconcile; keep source intact"]
    G -->|Yes| I["Mark committed / verify source version"]
    I --> J["Delete source if policy & identity still valid"]
    J --> K["Audit result and recovery state"]
```

### What the Diagram Does Not Guarantee Automatically

- "Copy" is not atomic.
- Checksums do not replace authorization.
- ACLs/ownership/xattrs may not be preserved automatically.
- Destination publication needs its own collision/atomicity policy.
- Source may be modified after checksum verification.
- Crashes can leave partial states requiring reconciliation.
- When object stores or databases are available, use native versioned/transactional APIs instead of mimicking them via CLI commands.

**Never delete the source solely because the destination path exists or `cp` exited 0.**

## 60. Backups and Rollback Must Exist Before Destructive Actions

Any cleanup job should determine:

- Can this data truly be regenerated?
- Are appropriate retention/backups configured?
- What recovery time is acceptable?
- Do restores preserve permissions and ownership?
- Are snapshots consistent while services actively write?
- Are audit logs/approvals required before deletion?
- Should items go to "quarantine" before permanent deletion?

### Quarantine / Soft-Delete

Instead of immediate deletion, some workflows move artifacts to a managed quarantine area and purge after a retention window.

**Yet quarantine is still a move operation**: validate source, destination, ACLs, volumes, symlinks, overwrites, and concurrency. Never claim "moving to trash is always safe."

## 61. Match Confirmation Controls to Risk Level

Not every action needs manual approval per file. Match safeguards to risk:

| Risk tier | Example | Controls |
| --- | --- | --- |
| Low | Removing regenerable cache inside an isolated job workspace. | Automated guards + logging. |
| Medium | Moving artifacts between two backed-up zones. | Manifest, checksum/version, retry/recovery. |
| High | Deleting multiple projects, source data, user documents. | Clear dry-run, approval, backup, narrow privileges. |
| Very high | Removing filesystem roots/shared data or altering system config. | Separate policy, excluded from routine cleanup, expert review. |

Consider not just tree byte size, but **recoverability, authority, and business impact**. A tiny file holding recovery keys can matter far more than gigabytes of cache.

## 62. Audit Logs Must Never Mask Real Errors

A script structured like:

```text
perform_delete
write_log_success
exit 0
```

falsely reports success if deletion fails while logging succeeds.

### Accurate Status Recording

- Capture exit codes/exceptions **directly at the operation**.
- Log operation ID, account, job ID, root policy, object ID/version, and scope decision.
- Never print full secrets/PII.
- On partial runs, record `PARTIAL`/`UNKNOWN`, never `SUCCESS`.
- Check postconditions per contract.
- If the logger itself fails, policy should define how business errors vs audit errors take priority.
- Avoid logging raw paths with unencoded control characters.

**Auditing only has value when it reports true state, not merely that a command was invoked.**

## 63. Lab 1 — Comparing String Prefixes vs Path Components in Python

This lab computes strings only, **without touching the filesystem**:

```python
import os

root = "/srv/jobs"
samples = [
    "/srv/jobs/task-42",
    "/srv/jobs-archive",
    "/srv/jobs/../secrets",
    "/srv/jobs",
]

for raw in samples:
    normalized_root = os.path.normpath(root)
    normalized_target = os.path.normpath(raw)

    prefix_test = normalized_target.startswith(normalized_root)

    try:
        ancestor_test = (
            os.path.commonpath([normalized_root, normalized_target])
            == normalized_root
        )
    except ValueError:
        ancestor_test = False

    child_only = ancestor_test and normalized_target != normalized_root

    print({
        "input": raw,
        "prefix_only": prefix_test,
        "lexical_child": child_only,
    })
```

### Expected Output

- `/srv/jobs/task-42` is a lexical child.
- `/srv/jobs-archive` is rejected by component comparison.
- `/srv/jobs/../secrets` falls outside root after normalization.
- `/srv/jobs` is refused if policy allows only child deletions.

**Never use this snippet as a production deletion function.** It checks neither symlinks, mounts, object identity, permissions, TOCTOU, nor Windows path differences. Its goal is to prove **character-prefix checks fail even before filesystem effects enter the picture**.

## 64. Lab 2 — Building Targets From IDs Instead of Raw Paths

A tool may manage caches only for jobs owned by the caller. Valid inputs:

```text
task-42
feature_A
build_123
```

Inputs that must be rejected:

```text
../task-99
/var/log
task-42/../../home
C:\Windows
.
..
(empty string)
```

### Python Validation Simulation

```python
import re

def valid_job_id(raw):
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", raw))

examples = [
    "task-42",
    "feature_A",
    "../task-99",
    "/var/log",
    "task-42/../../home",
    "C:\\Windows",
    ".",
    "..",
    "",
]

for item in examples:
    print(repr(item), valid_job_id(item))
```

### Lessons

- This validates **an identifier**, not a general-purpose path sanitizer.
- A valid ID still requires **authorization** per user/tenant/job.
- If IDs allow Unicode, adopt a dedicated Unicode security contract and policy.
- No files are created or deleted in this example.

Constraining input freedom is far stronger than trying to escape arbitrary user paths.

## 65. Lab 3 — Symlinks Show How Lexical Scope Can Mislead

This Python lab creates a temporary workspace and a test link **only when the platform permits symlink creation**. It calls neither `shutil.rmtree` nor delete commands on candidates:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="scope-links-") as tmp:
    base = Path(tmp)
    root = base / "jobs"
    outside = base / "outside"

    root.mkdir()
    outside.mkdir()

    link = root / "external"

    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:
        print("Symlink feature unavailable in this lab:", exc)
    else:
        lexical_inside = link.parent == root
        resolved = link.resolve(strict=True)
        physical_inside = (
            resolved != root.resolve(strict=True)
            and resolved.is_relative_to(root.resolve(strict=True))
        )

        print("Lexically inside:", lexical_inside)
        print("Resolves inside:", physical_inside)
        print("Link target:", resolved)
```

### Expected Result

- The link entry sits lexically inside `jobs`.
- Its resolved target is `outside`, outside the jobs root.
- Neither the link nor destination contents are deleted via separate commands; the temp context removes **strictly the lab directory it created** upon exit.

### Limits

- Windows may require elevated privileges or Developer Mode to create symlinks.
- Some filesystems lack symlink support.
- If concurrent actors edit the lab directory, resolution reflects only a snapshot.
- Never apply `TemporaryDirectory` cleanup patterns to arbitrary production roots.

## 66. Lab 4 — Blocking the Allowed Root Itself

Suppose policy permits deleting only **children** of the workspace:

```python
from pathlib import PurePosixPath

root = PurePosixPath("/srv/jobs")
targets = [
    PurePosixPath("/srv/jobs"),
    PurePosixPath("/srv/jobs/task-42"),
]

for target in targets:
    try:
        relative = target.relative_to(root)
    except ValueError:
        allowed = False
    else:
        allowed = relative != PurePosixPath(".")

    print(target, "lexical child:", allowed)
```

### Question

Why require `target != root` instead of checking only whether `target.relative_to(root)` succeeds?

**Answer:** Because the root **is itself relative to the root**, yet routine cleanup should delete only children; lacking an equality guard permits wiping the entire workspace. `PurePosixPath` performs no filesystem access, so symlinks and permissions remain unchecked here.

## 67. Lab 5 — PowerShell Read-Only Preview Without Deletion

On PowerShell 7+ on Windows or sessions with matching .NET APIs, test two paths *lexically*:

```powershell
$root = 'C:\Workspace\jobs'
$candidates = @(
    'C:\Workspace\jobs\task-42',
    'C:\Workspace\jobs-backup',
    'C:\Workspace\jobs'
)

$rootFull = [IO.Path]::GetFullPath($root)

foreach ($candidate in $candidates) {
    $full = [IO.Path]::GetFullPath($candidate)
    $rel  = [IO.Path]::GetRelativePath($rootFull, $full)

    $sep = [IO.Path]::DirectorySeparatorChar
    $alt = [IO.Path]::AltDirectorySeparatorChar

    $outside = (
        [IO.Path]::IsPathRooted($rel) -or
        $rel -eq '..' -or
        $rel.StartsWith("..$sep") -or
        $rel.StartsWith("..$alt")
    )

    $child = -not $outside -and $rel -ne '.'

    Write-Output "Candidate=$candidate; LexicalChild=$child"
}
```

### Do Not Over-Claim

- The code deletes or moves no files.
- Run on the matching platform's path semantics; do not use Linux PowerShell to draw conclusions about `C:\...`.
- `[IO.Path]::GetRelativePath` does not resolve junctions/reparse points.
- Never authorize `Remove-Item -Recurse` from `$child` alone.
- Targets might not exist; the check ignores permissions.
- If the API is absent in your .NET runtime, handle the missing capability explicitly instead of assuming a newer Windows build.

## 68. Lab 6 — Analyzing Harm From a Wrong-Destination Move

Do not execute commands; analyze this workflow:

```text
Source root:
  /srv/jobs/task-42/outputs

Destination root:
  /srv/archive

User supplies:
  destination_relative = "../finance"
```

### Questions

1. Should you concatenate the destination root with the relative string and invoke `mv`?
2. If source and destination sit on different filesystems, is `mv` guaranteed to be an atomic rename?
3. If the archive path already exists, is that sufficient proof data transferred successfully?
4. If copying succeeds yet the source changes during the copy, what should you do?

**Answers:** (1) No; validate relative components, root allowlists, and business policy. (2) No; cross-device moves can degrade to copy+delete. (3) No; verify version/checksum/schema and postconditions. (4) Reconcile object/version and concurrency policy; never delete source based on an unverified copy.

## 69. Lab 7 — Spotting Ancestor Symlink Risk

Given a hypothetical tree:

```text
/safe/jobs/task-42/cache
/safe/jobs/task-42/logs
/safe/jobs/task-42/external -> /outside
```

A process intends to delete:

```text
/safe/jobs/task-42/external/reports
```

### Questions

- Does the path string start with `/safe/jobs`?
- Does `reports` definitely belong under the authorized filesystem root?
- If `external` is swapped after one `realpath` call, is that check still valid?
- Should you run `rm -rf` simply because the path string looks right?

**Answers:** (1) Yes. (2) No, an ancestor links outside. (3) Not guaranteed due to TOCTOU. (4) No. When the threat model allows tree mutation by others, enforce directory-ownership controls and safer handle-based APIs rather than string check-then-delete.

## 70. Lab 8 — Designing a Preview Manifest

An operation plans to delete three cache directories. Instead of logging a raw command string:

```text
rm -rf A B C
```

design a structured manifest:

| Attribute | Example |
| --- | --- |
| Operation ID | `cleanup-2026-12-04-42` |
| Account/tenant | `team-alpha` |
| Operation | `DELETE_GENERATED_CACHE` |
| Root policy ID | `jobs-cache-v2` |
| Target IDs | `task-42`, `task-43`, `task-44` |
| File kinds | Directory, no link traversal |
| Root identity | Root managed by deployment |
| Preview time | Observation timestamp |
| Count/bytes | Estimated values, subject to change |
| Approval | Policy-based permission/quota |
| Apply result | Pending, success, partial, or denied |

### Question

Can a manifest be executed directly as a shell command?

**Answer:** No. A manifest is structured data for authorization and auditing. The runner must parse the schema, authorize each object ID, and revalidate live state at apply time. Never `eval`/`sh -c` strings from a manifest.

## 71. Lab 9 — Non-Destructive Test Matrix

Design a test matrix:

| Case | Expected outcome |
| --- | --- |
| `target == root` | Reject. |
| `target` one level beneath root | Accept **only after** all remaining checks pass. |
| `root-old` or `root2` | Reject. |
| Relative path containing `..` | Reject per ID contract. |
| User-supplied absolute path | Reject if API accepts IDs only. |
| Leaf symlink pointing outside | Reject when link policy forbids it. |
| Ancestor symlink | Reject or process with handle-safe API. |
| Windows junction/reparse point | Reject or require tested platform adapter. |
| Mount point inside root | Apply explicit cross-filesystem policy. |
| Different Windows drive | Reject if source/destination volume is unauthorized. |
| Name with spaces | Keep as one argument while still enforcing scope. |
| Name starting with `-` | Never interpret as an option flag. |
| Name with newline/control char | Escape in previews; never parse line-by-line. |
| Destination already exists | Apply explicit conflict/overwrite policy. |
| Quota exceeded | Fail/partial; never delete source if copy failed. |
| File disappears after preview | Fail/reconcile; never delete a replacement path. |
| Two jobs operate concurrently | Enforce lock/transaction/ownership policy. |

**Never use production files as test fixtures.** In automated tests, create a fresh isolated temp root with dummy data, default to preview APIs, and clean up strictly the lab fixture.

## 72. Incident Diagnostic Table

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| Accidentally deleted `/srv/jobs-old` when root is `/srv/jobs`. | Used `startswith` ignoring path components. | Use path parser/ancestor component checks. |
| Re-run wiped entire workspace. | Target was empty or equaled root. | Fail closed on empty or root-equal targets. |
| Child inside root affected outside data. | Symlink/junction in an ancestor. | Link policy and handle-safe APIs. |
| Link vanished while target contents stayed. | Unlinked symlink entry without following. | Clarify semantics before acting. |
| Cleanup traversed into mounted storage. | Missing mount-boundary policy. | Restrict filesystem traversal and ownership. |
| `realpath` passed yet wrong target deleted. | TOCTOU / path swapped afterward. | Directory handles, block writable ancestors. |
| Windows path case mismatch. | String comparison ignored volume rules. | Platform path APIs and object identity. |
| `C:foo` treated as absolute `C:\foo`. | Misunderstood drive-relative path. | Parse Win32 paths per platform semantics. |
| UNC path accepted outside policy. | Skipped share/volume checks. | Allowlist roots by namespace. |
| `Remove-Item` matched multiple files. | Wildcard expansion via `-Path`. | Exact IDs and `-LiteralPath` where applicable. |
| `Move-Item` landed in wrong folder. | Relative destination/cwd or provider mismatch. | Resolve destination under trusted root. |
| Move stopped midway leaving missing files. | Cross-filesystem copy-delete/partial failure. | Stage, verify, commit, recover. |
| CLI parsed `-foo` filename as flag. | Conflated data and options. | `--` where supported, path APIs, validated operands. |
| Script split spaces into multiple targets. | Unquoted expansion or line-based list parsing. | Preserve structured data, `"$@"`, NUL-safe APIs. |
| Preview showed one line, deleted two items. | Filename held newline/control characters. | Structured escaped manifests. |
| Deletion succeeded for unauthorized user. | Checked path only, skipped ownership check. | Per-tenant/job authorization. |
| "Permission denied" fixed with automatic `sudo`. | Mistook policy enforcement for bug. | Configure service account per least privilege. |
| `rm -rf` succeeded when file was absent. | `-f` suppresses missing-path errors. | Postconditions and status contracts. |
| Destination existed so source deleted early. | Checked existence only without verifying copy. | Checksum/version/manifest before source removal. |
| Two jobs overwrote the same archive. | Missing concurrency control. | Locks/transactions/conditional commits. |
| `Resolve-Path` failed on nonexistent destination. | Future target does not exist yet. | Inspect parent and creation policy. |
| Python `relative_to` passed yet link escaped. | Lexical check ignores symlinks. | Never use alone for deletion. |
| `commonprefix` produced dangerous match. | Character comparison instead of components. | `commonpath` plus filesystem policy. |
| Readonly file altered under `-Force`. | Mistook Force for a safety guard. | Authorization and explicit apply policy. |
| Logs showed `SUCCESS` after delete failed. | Logger/cleanup overwrote exit status. | Capture status immediately, report partial honestly. |
| Backup restore lost modes/ACLs. | Never tested restores. | Backup/restore drills. |
| Worked in staging, failed in production. | Differing permissions/filesystems/load. | Test representative environments, handle errors. |

## 73. Self-Check Exercises and Answers

### Exercise 1 — Policy

**Question:** When a script deletes cache, where should the allowed root come from?

**Answer:** From deployment configuration / trusted policy; users should normally supply only a validated, authorized ID.

### Exercise 2 — Prefix

**Question:** Why is `candidate.startswith("/srv/jobs")` unsafe?

**Answer:** It allows siblings such as `/srv/jobs-old`; compare path components and inspect the real filesystem.

### Exercise 3 — Root Equality

**Question:** Why must a target equal to root be rejected in child-cleanup jobs?

**Answer:** The root is the administrative boundary, not a deletable child; omitting this guard allows wiping the entire workspace.

### Exercise 4 — `..`

**Question:** Is rejecting inputs starting with `../` enough?

**Answer:** No. `..` can appear mid-path; ideally accept single-component IDs only when business logic permits.

### Exercise 5 — Absolute Paths

**Question:** Should an API expecting a job ID accept `/home/user`?

**Answer:** No. That is an out-of-contract absolute path and must be rejected.

### Exercise 6 — Lexical Normalization

**Question:** Does `normpath` resolve symlinks?

**Answer:** No. It normalizes text/components without verifying actual targets on the filesystem.

### Exercise 7 — Canonicalization

**Question:** Does `Path.resolve(strict=True)` passing make subsequent deletion race-free?

**Answer:** No. Objects or ancestors can change after inspection.

### Exercise 8 — Symlinks

**Question:** Does a link entry located beneath root mean its target also lies beneath root?

**Answer:** No. A symlink can point outside.

### Exercise 9 — Unlink

**Question:** Is removing a symlink entry identical to recursively deleting its target?

**Answer:** No. Distinguish operation semantics and tool flags.

### Exercise 10 — Hard Links

**Question:** Does blocking symlinks guarantee no object is referenced elsewhere?

**Answer:** No. Hard links can point to the same underlying file object.

### Exercise 11 — Mounts

**Question:** Does a resolved path inside root guarantee data is not on another mounted volume?

**Answer:** No. Bind mounts/mount points can appear inside the tree.

### Exercise 12 — Windows Drives

**Question:** Do `C:foo` and `C:\foo` mean the same thing?

**Answer:** No. `C:foo` can be relative to drive `C:`'s current working directory; `C:\foo` is rooted.

### Exercise 13 — UNC

**Question:** Is a UNC path automatically allowed under a local `C:` allowlist?

**Answer:** No. Shares/volumes are distinct namespaces needing explicit policy.

### Exercise 14 — Junctions

**Question:** Are `Resolve-Path` or `GetFullPath` enough to stop every Windows reparse-point race?

**Answer:** No. Enforce link policies and object/handle-based APIs when needed.

### Exercise 15 — Quoting

**Question:** Does `rm -rf -- "$target"` prove the target lies inside the root?

**Answer:** No. Quotes/`--` govern argument/option parsing, not authorization.

### Exercise 16 — Leading Hyphens

**Question:** Why can a filename like `-report` fail in CLI tools?

**Answer:** Tools may parse it as an option flag; use supported option terminators or path APIs.

### Exercise 17 — `find`

**Question:** Should `for f in $(find ...)` be used to delete arbitrary filenames?

**Answer:** No. Word splitting and globbing break filename boundaries.

### Exercise 18 — PowerShell Wildcards

**Question:** What problem does `-LiteralPath` solve?

**Answer:** Stops the cmdlet from treating the parameter as a wildcard pattern, without validating path scope.

### Exercise 19 — PowerShell Force

**Question:** Is `-Force` a safety permission guard?

**Answer:** No. It alters cmdlet override behavior, not authorization.

### Exercise 20 — Python Relative

**Question:** Is `Path.relative_to()` on an unresolved path a physical or lexical check?

**Answer:** Primarily lexical; it does not follow symlinks.

### Exercise 21 — `commonpath`

**Question:** How does `commonpath` improve on `commonprefix`?

**Answer:** It compares path components instead of raw characters, though symlink and TOCTOU checks remain necessary.

### Exercise 22 — Moving

**Question:** Is a cross-filesystem move guaranteed to be an atomic rename?

**Answer:** No. It may degrade to copy-then-delete with partial failure states.

### Exercise 23 — Destination Exists

**Question:** Does destination existence suffice to delete the source?

**Answer:** No. Verify version, contents, metadata per contract, and permissions first.

### Exercise 24 — TOCTOU

**Question:** Another process swapping a directory after inspection causes what class of failure?

**Answer:** A time-of-check-to-time-of-use race; mitigate with handle-based APIs and concurrency controls.

### Exercise 25 — File Descriptors

**Question:** Why can directory-handle-relative APIs outperform path-string check-then-delete?

**Answer:** Operations act relative to an already-open object, reducing fresh path lookups and enabling resolution flags where supported.

### Exercise 26 — Backups

**Question:** Does simply having a backup guarantee recoverability?

**Answer:** No. Verify restores, ACL/metadata retention, consistency, and recovery times.

### Exercise 27 — Dry-Runs

**Question:** Does a passing preview guarantee apply touches the exact same file?

**Answer:** No. State can change; use revalidation, object identity/version checks, or transactions.

### Exercise 28 — Authorization

**Question:** Should a path under the allowed root automatically be deletable if owned by another user's job?

**Answer:** No. Authorization must enforce tenant/job ownership and operation policies.

### Exercise 29 — Status Reporting

**Question:** If a move partially copies and then fails, should it report "No changes made"?

**Answer:** No. Report `PARTIAL`/`UNKNOWN` and honest recovery status.

### Exercise 30 — Synthesis

**Question:** What is the most important principle prior to deleting or moving data?

**Answer:** Establish exact target identity, authorization, scope, and failure behavior at operation time; whenever proof fails, **fail closed and report clearly** rather than guessing, adding `-Force`, invoking `sudo`, or unleashing recursive cleanup on uncertain paths.

## 74. Pre-Operation Checklist for Delete or Move Scripts

- [ ] Explicit operation name and purpose: delete-cache, archive-artifact, or cleanup?
- [ ] Deployment-managed trusted root allowlist/namespace?
- [ ] Refuses raw user absolute paths when only an ID is needed?
- [ ] Validates IDs upfront, including length and allowed characters?
- [ ] Checks authorization per user/tenant/job, not merely filesystem prefixes?
- [ ] Rejects empty/unset inputs?
- [ ] Rejects targets equal to the root or filesystem root when only children are allowed?
- [ ] Distinguishes absolute, relative, and drive-relative paths?
- [ ] Never uses `startsWith`/`-like "$root*"` as the sole guard?
- [ ] Compares paths component-wise with proper platform path APIs?
- [ ] Checks `..` at every position per policy?
- [ ] Verifies root and parent directory identity/ownership?
- [ ] Checks target object kind: file, directory, symlink, junction, mount?
- [ ] Enforces clear policy for leaf symlinks and ancestor symlinks?
- [ ] Handles Windows reparse points and UNC paths where applicable?
- [ ] Accounts for real filesystem case sensitivity/normalization?
- [ ] Distinguishes lexical normalization from resolved/final paths?
- [ ] Mitigates TOCTOU if untrusted actors can alter the directory tree?
- [ ] Uses locks/transactions/directory handles where required?
- [ ] Restricts user/service permissions under least privilege?
- [ ] Never edits ACLs/`chmod 777`/invokes `sudo` just because an action was denied?
- [ ] Separates option parsing, quoting, and path authorization?
- [ ] Uses `-LiteralPath`/path APIs for exact targets where applicable?
- [ ] Avoids wildcards when targeting a specific named job?
- [ ] Avoids line-by-line parsing of `ls`/`find` output for arbitrary filenames?
- [ ] Provides clear previews/manifests, encoding paths containing newlines/control chars?
- [ ] Evaluates item counts/byte sizes/risk before apply?
- [ ] Requires approval for irreversible or wide-scope operations?
- [ ] Verifies both source and destination belong to their allowed roots?
- [ ] Enforces clear destination conflict/overwrite policy?
- [ ] Checks whether source and destination share a filesystem or cross volumes?
- [ ] If cross-volume, handles copy-delete and partial states?
- [ ] Verifies checksum/schema/version before deleting source?
- [ ] Preserves required ACLs/ownership/metadata?
- [ ] Maintains appropriate backups/snapshots/quarantine/retention?
- [ ] Has tested restores for critical data?
- [ ] Fails closed when file kind/identity/link policy cannot be verified?
- [ ] Captures exit status/exceptions immediately after operations?
- [ ] Verifies postconditions and reports `SUCCESS`/`DENIED`/`PARTIAL`/`UNKNOWN` accurately?
- [ ] Avoids logging secrets, tokens, and unescaped paths with control chars?
- [ ] Minimizes race windows between preview and apply?
- [ ] Tests root equality, sibling prefixes, `..`, symlinks, mounts, and Windows junctions?
- [ ] Tests filenames with spaces, quotes, leading `-`, newlines, Unicode?
- [ ] Tests permission denied, disk full, destination exists, process crash?
- [ ] Tests concurrent move/delete using dummy data?
- [ ] Supports cancellation and timeout reconciliation procedures?
- [ ] Runs first inside an **isolated temp lab**, never against production data?
- [ ] Requires dedicated code review for recursive or cross-filesystem handlers?

## 75. References

Verify against **your exact shell, utility, runtime, and filesystem versions**:

1. [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): untrusted path inputs and file-access boundaries.
2. [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): filename handling, scope, storage, and permissions.
3. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): quoting, expansions, command execution, and exit status.
4. [POSIX `rm`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/rm.html): removal semantics and recursion.
5. [POSIX `mv`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/mv.html): move and cross-filesystem behavior.
6. [GNU Coreutils — `rm`](https://www.gnu.org/software/coreutils/manual/html_node/rm-invocation.html): options and recursive operation risks.
7. [GNU Coreutils — `mv`](https://www.gnu.org/software/coreutils/manual/html_node/mv-invocation.html): rename/copy behavior and options.
8. [GNU Findutils manual](https://www.gnu.org/software/findutils/manual/html_mono/find.html): traversal, symlink handling, and actions.
9. [Python `pathlib`](https://docs.python.org/3/library/pathlib.html): `resolve`, `relative_to`, `is_relative_to`, path components.
10. [Python `os.path`](https://docs.python.org/3/library/os.path.html): `commonpath`, `commonprefix`, `realpath`, and platform semantics.
11. [Python `shutil`](https://docs.python.org/3/library/shutil.html): `move`, `rmtree`, and platform-specific behavior.
12. [Python `tempfile`](https://docs.python.org/3/library/tempfile.html): temporary directories/files and cleanup.
13. [Microsoft Learn — `Remove-Item`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/remove-item): PowerShell removal parameters.
14. [Microsoft Learn — `Move-Item`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/move-item): PowerShell move semantics.
15. [Microsoft Learn — `Resolve-Path`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/resolve-path): resolving filesystem/provider paths.
16. [Microsoft Learn — `.NET Path.GetRelativePath`](https://learn.microsoft.com/en-us/dotnet/api/system.io.path.getrelativepath): lexical relative path resolution per runtime.
17. [Microsoft Learn — Reparse Points](https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points): Windows links/junctions mechanics.
18. [Microsoft Learn — `GetFinalPathNameByHandle`](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew): identity/final path from handles.
19. [Linux man-pages — `openat2(2)`](https://man7.org/linux/man-pages/man2/openat2.2.html): Linux-specific path resolution restrictions.
20. [Linux man-pages — `unlinkat(2)`](https://man7.org/linux/man-pages/man2/unlink.2.html): unlink operations relative to directory FDs.
21. [Linux man-pages — `renameat2(2)`](https://man7.org/linux/man-pages/man2/rename.2.html): rename and atomicity conditions.

**Scope limits:** No universal "isSafePath" string function exists across all Unix/Windows systems, filesystems, containers, and threat models. POSIX tools, PowerShell providers, Python versions, Windows reparse points, mounts, and concurrency all differ in semantics. Labs teach **understanding boundaries and testing on dummy data**, never drop-in production deletion scripts. Real data demands thorough review of TOCTOU defense, permissions, backups, transactions, and tested recovery.

## 76. Summary

**Verifying path scope prior to deleting or moving is an object-authorization problem on the filesystem, not merely a string-quoting problem.** A path starting with the root string can be a sibling directory; a path lexically beneath root can traverse symlinks or Windows junctions; a cleanly resolved target can still change between check and use. Roots must come from trusted policy, user inputs should be contract-bound IDs/relative names, targets equal to the root must be rejected when operating on children, and every object must pass **job, account, and operation** authorization.

At the operation layer, distinguish **unlinking a link entry** from following it, **atomic rename** from **copy-then-delete** across filesystems, and point-in-time previews from live state at apply time. Against race hazards from untrusted concurrent writers, design strict directory-ownership boundaries and handle/descriptor-relative APIs where platforms support them; never claim a single `realpath`, `Path.resolve`, or `Resolve-Path` defeats every scenario.

A trustworthy workflow follows **allowed root → validate ID → check components/kind/links/volume → authorization → preview → concurrency/approval → error-handled operation → verify postconditions → audit/restore plan**. Whenever object identity or recovery state cannot be proven, **fail closed and report explicitly** instead of guessing, adding `-Force`, invoking `sudo`, or running recursive cleanup on uncertain data. That is the foundation for shell automation that can be inspected, explained, and trusted to protect real data.
