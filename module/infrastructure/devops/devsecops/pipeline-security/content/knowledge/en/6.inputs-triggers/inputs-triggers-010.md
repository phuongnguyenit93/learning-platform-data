# Preventing path injection when reading, writing, or extracting files

CI/CD pipelines regularly read repository-supplied files, download artifacts, extract build archives, generate reports, and transfer data between jobs. File paths are sometimes constructed from branch names, tags, pull requests, webhooks, manifests, or manual inputs. If that data is used directly to pick files or directories, a submitter can make the job read outside the workspace, overwrite critical files, or extract contents outside the target directory.

This vulnerability is commonly called path traversal or path injection. In pipelines, consequences extend beyond reading a single wrong file: a job can read configs holding secrets, overwrite scripts executed in later steps, alter build configurations, poison caches, or produce artifacts from the wrong source. Therefore, any path originating from untrusted data must be treated as a security-sensitive input. Pipelines must confine paths to an authorized area, verify actual files after resolving symlinks, and perform only required operations within that area.

## 1. How paths become trust boundaries

A path is how a program selects filesystem resources. Whenever an external value influences a path, that value can change which resource a job reads, writes, or extracts. Risks appear across many CI/CD steps:

- A pull request check job reads a config file chosen from a name or path in the payload.
- A build script writes reports to a location built from a branch name or manual input.
- A job downloads an artifact and extracts contents produced by another workflow.
- A packaging tool consumes paths from a manifest or file list controlled by contributors.
- A job restores a cache whose key or directory is constructed from input data.
- A deployment step reads a manifest to select configs or scripts for the target environment.
- A runner reuses a workspace where a prior job left symlinks or special files behind.

A path like `../../secrets/deploy-token` illustrates escaping the current directory via `..` components. Yet checks looking solely for `../` strings are insufficient. Absolute paths, differing separators, drive prefixes, UNC paths, symlinks, hardlinks, special filenames, and OS normalization rules can all redirect paths outside expected locations.

The boundary to protect is the root directory where the job is authorized to operate, such as an isolated staging directory for artifacts. Every operation must prove the real target remains inside that area. Never assume a path is safe simply because the initial string lacks an obvious pattern or the file resides inside a runner workspace.

## 2. Common attack patterns and implementation flaws

| Flaw type | How it occurs | Potential pipeline impact |
|---|---|---|
| Relative path traversal | `..` components escape the root directory | Read configs/secrets, overwrite scripts or build files outside the working area |
| Absolute path | Input directly specifies an absolute path | Bypass intended root and access system files or other workspaces |
| Windows drive or UNC path | Uses drive letters, network shares, or Windows separators | Access different volumes, shares, or locations missed by POSIX-only checks |
| Symlink traversal | A path component is a symlink pointing outside the directory | String checks appear valid while actual I/O hits files outside the boundary |
| Archive path traversal (Zip Slip) | Entry names in ZIP/TAR contain paths escaping the extraction folder | Write files outside staging, overwriting runner scripts or configs |
| Hardlinks or symlinks in archives | Archive creates links pointing to another file or location | Write through links or cause later steps to read unintended content |
| TOCTOU | File or directory changes between check and open | Attacker swaps a symlink or path component after verification |
| Confusable filenames | Unicode, trailing dots/spaces, casing, or reserved names | Two names interpreted differently across tools, OSes, or registries |
| Option injection | Filename starting with `-` parsed by CLI tools as a flag | Tool executes unintended flags even though the path lies inside a valid directory |

Not every system is vulnerable to all of these patterns. For instance, drive paths carry meaning on Windows differently than on Linux. Pipelines running heterogeneous runners or handling artifacts created on another OS must enforce rules matching the target OS, not just the data producer's machine.

## 3. Do not use simple string checks to validate paths

A common flawed check joins the root directory with the input and checks whether the resulting string starts with the root directory string. This fails when paths share similar prefixes, use differing separators, or traverse symlinks. For instance, prefix-checking `C:\build\workspace` can mistakenly accept `C:\build\workspace-old\secret.txt` if directory boundaries are ignored.

Likewise, simply rejecting strings containing `..` is insufficient. A path can lack `..` yet still be an absolute path, resolve through a symlink, or be interpreted differently by the OS. URL-decoding or decoding characters multiple times can also transform a checked string into a different path downstream.

Validation should follow this sequence:

1. Define the trusted root directory the job is permitted to use.
2. Validate input format and reject absolute paths, drive prefixes, UNC paths, or disallowed platform components.
3. Normalize and resolve the path using exact OS rules.
4. Verify the resolved path lies inside the root directory with exact directory-component boundaries.
5. Check file type, symlinks, and access permissions matching the intended operation.
6. Open the file safely and handle errors if files or directories change.

For data traversing multiple layers, decode or normalize once under an explicit contract. Never check one representation and let a downstream library decode or normalize again. Know the exact final value passed to filesystem APIs.

## 4. Prefer logical identifiers over arbitrary paths

A simple and strong defense is never letting senders dictate relative or absolute paths directly. If an input merely selects a report type, package, or environment, accept a logical identifier from an allowed set and map it to fixed paths in code.

For example, instead of accepting an arbitrary `output_path`, a workflow can accept `report_type` with values `unit-test`, `dependency`, or `security`. The program maps each value to a fixed file inside the staging directory. For packages, accept a validated package ID and look up paths from a trusted manifest. For branches or tags, name directories using commit SHAs or internal IDs rather than raw user-entered names.

| Needed input | Recommended design | Avoid |
|---|---|---|
| Select report type | Enum mapped to fixed files | Caller-supplied file paths |
| Select package | Allowlisted package ID, lookup in trusted manifest | Arbitrary filenames or directories |
| Select environment | `dev`, `staging`, `production` enum and dedicated policy | Environment config paths from payloads |
| Identify run | Verified run ID/commit SHA creating dedicated staging folder | Raw branch names or tags as sole folder names |
| Downloaded artifact name | Artifact ID from authenticated API, then digest verification | Arbitrary filenames or URLs from webhooks |

If business requirements genuinely demand a relative path, accept only relative paths inside a fixed root directory. Never let callers override the root directory. Reject empty values, absolute paths, traversal components, and unsupported path forms.

## 5. Normalizing and verifying paths after resolution

Paths must be resolved against the real filesystem. Resolution handles `.` and `..` segments, separators, existing directories, and symlinks. Once resolved, compare the target path against the resolved root using the language's path-aware APIs rather than string prefix matching.

Python example for reading an existing file:

```python
from pathlib import Path, PurePosixPath, PureWindowsPath

def resolve_input_file(root_dir: str, supplied_path: str) -> Path:
    root = Path(root_dir).resolve(strict=True)
    if "\x00" in supplied_path:
        raise ValueError("NUL byte in path")

    normalized = supplied_path.replace("\\", "/")
    posix_path = PurePosixPath(normalized)
    windows_path = PureWindowsPath(supplied_path)
    if not posix_path.parts:
        raise ValueError("Empty path is not allowed")
    if posix_path.is_absolute() or windows_path.is_absolute() or windows_path.drive:
        raise ValueError("Absolute or drive-qualified path is not allowed")
    if any(part == ".." or ":" in part for part in posix_path.parts):
        raise ValueError("Traversal or alternate data stream is not allowed")

    candidate = (root / Path(*posix_path.parts)).resolve(strict=True)

    try:
        candidate.relative_to(root)
    except ValueError:
        raise ValueError("Path is outside the allowed directory")

    if not candidate.is_file():
        raise ValueError("Expected a regular file")

    return candidate
```

This function illustrates resolving paths and verifying directory containment before reading. Production systems must also reject unsupported forms or absolute inputs, enforce file size limits, control permissions, and decide whether symlinks inside the root are allowed. `resolve()` catches existing symlinks, yet cannot eliminate all race conditions if another process can mutate the filesystem between verification and file opening.

For nonexistent destination paths intended for writing, `resolve(strict=False)` can resolve existing parent directories, yet containment checks and directory creation controls remain required. Never assume everything checked stays immutable until write time. In multi-process environments or when handling untrusted job data, use safe directory-handle filesystem APIs to open files without following unintended symlinks.

## 6. Symlinks, hardlinks, and race conditions

Symlinks are special files pointing to other paths. A file named inside staging can still point to a home directory, another workspace, or a credential location. Thus, checking filenames or entry placement is insufficient; check actual resolved destinations.

For artifacts and extraction directories, safe policy typically rejects symlinks and hardlinks unless formats or workflows genuinely require them. When permitted, verify link targets reside within the root and carefully manage creation order. In particular, never extract a symlink and then write a subsequent file through that symlink before verifying the entire archive.

TOCTOU (time-of-check to time-of-use) occurs when a program validates a path, yet the filesystem object changes before the operation runs. For instance, a checked subdirectory appears normal, then another process swaps it for a symlink before a file is created. Checking `resolve()` followed by `open()` on an absolute path remains vulnerable to races if other processes can modify path components.

For sensitive operations on shared runners or directories writable by other jobs:

- Use isolated per-job workspaces and never share writable directories across trust levels.
- Create fresh staging directories with minimal permissions; never reuse folders containing prior-run leftovers.
- On supported OSes, open the root directory as a directory handle and perform relative operations through that handle.
- Use no-follow flags such as `O_NOFOLLOW` or equivalent APIs when opening sensitive files, and inspect the opened descriptor.
- Create new files exclusively when preventing overwrites, rather than opening existing paths in standard write mode.
- Avoid running untrusted and privileged jobs concurrently on the same shared writable filesystem.

API names and protection guarantees vary by OS. On Unix-like systems, `openat`/directory-descriptor APIs anchor operations to a root directory. On Windows, use handle and reparse-point APIs appropriately. Do not claim portable code is fully race-proof if it only validates paths using high-level string or path wrappers.

## 7. Preventing Zip Slip and malicious paths in archives

ZIP or TAR archives carry entry names controlled by the archive creator. If a program joins an entry name directly onto a destination directory and extracts, an entry can write outside the directory. This flaw is widely known as Zip Slip, though the principle applies across archive formats.

When extracting artifacts from untrusted sources:

1. Create a fresh, empty staging directory inside a permitted working area.
2. Enumerate entries before writing; inspect names, entry types, sizes, and counts.
3. Reject absolute paths, drive prefixes, UNC paths, `..` components, and invalid names for the target OS.
4. Normalize separators per archive format; never allow backslashes to be interpreted inconsistently between creator and extractor OSes.
5. Compute resolved destination paths and verify containment within the staging root.
6. Reject symlinks, hardlinks, device files, FIFOs, and special entry types unless explicitly required.
7. Create files via safe APIs without overwriting unintended files or following symlinks.
8. Limit total extracted size, individual entry sizes, entry counts, and compression ratios.
9. Post-extraction, inspect the actual file inventory and advance data only after verification.

Basic Python check for ZIP entry names:

```python
from pathlib import Path, PurePosixPath

def archive_member_target(staging_root: Path, member_name: str) -> Path:
    if "\x00" in member_name:
        raise ValueError("NUL byte in archive member name")

    normalized = member_name.replace("\\", "/")
    member = PurePosixPath(normalized)

    if not member.parts:
        raise ValueError("Empty archive member path is not allowed")
    if member.is_absolute():
        raise ValueError("Absolute archive path is not allowed")
    if any(":" in part for part in member.parts):
        raise ValueError("Drive prefix or alternate data stream is not allowed")
    if any(part == ".." for part in member.parts):
        raise ValueError("Parent traversal is not allowed")

    root = staging_root.resolve(strict=True)
    target = (root / Path(*member.parts)).resolve(strict=False)

    try:
        target.relative_to(root)
    except ValueError:
        raise ValueError("Archive member escapes staging directory")

    return target
```

This handles only name and containment checks, not full safe extraction. It does not inherently address race conditions, archive-created hardlinks/symlinks, special files, overwrites, archive bombs, or filesystem-specific quirks. Production implementations must read entry metadata to reject links and use safe file creation flows. Prefer extraction libraries with proven protections; never assume `extractall` in any library is safe across all versions and formats.

## 8. Resource limits and archive bombs

An archive might stay within the staging root yet still exhaust runner disk or memory. Archive bombs exploit extreme compression ratios, vast numbers of small entries, or nested archives to consume resources. Sparse files or forged size metadata can also mislead tools.

Enforce explicit limits on:

- Total entry count and directory nesting depth.
- Maximum decompressed size per entry.
- Total post-extraction disk footprint.
- Ratio between compressed size and declared/extracted size.
- Processing time and CPU/memory usage if supported by the platform.
- File counts, filename lengths, and path lengths.

Do not rely solely on archive-declared metadata. Where possible, count actual bytes written and abort if thresholds are exceeded. Extract inside isolated runners, enforce disk quotas, and wipe staging on job exit. When an archive violates policy, reject it and log the reason rather than partially extracting and proceeding with incomplete content.

## 9. Rules specific to Windows and cross-platform systems

Windows runners interpret paths differently than Linux/macOS. Beyond `..`, account for drive letters (`C:`), UNC paths (`\\server\share`), backslashes, reserved device names, trailing dots or spaces, and case insensitivity. An archive built on Linux can contain two names differing only by case that map to a single file on a case-insensitive filesystem.

Rules when artifacts cross platforms:

- Standardize on one supported archive member naming convention, usually `/` separators and relative paths.
- Reject drive prefixes, UNC paths, leading separators, and Windows reserved device names whenever targets may include Windows.
- Detect name collisions after applying target filesystem case-folding and normalization rules.
- Reject or safely handle trailing dots/spaces if target filesystems strip or alter them.
- Bound filename and path lengths per OS, build tools, and target registries.
- Never rely solely on POSIX checks to decide whether a path is safe on Windows.

Unicode also matters. Two visually identical strings can have different code point sequences; some filesystems or tools normalize them. For identifiers requiring stability, prefer system-generated ASCII IDs. When Unicode names must be supported, apply uniform normalization, detect collisions, and store both logical and normalized filesystem names.

## 10. Controlling file read operations

File reads can leak secrets, internal configs, or data from other jobs. Never let inputs from pull requests, webhooks, or manifests specify arbitrary files on a runner. Restrict reads to staging directories or approved file lists.

Before reading:

- Establish a fixed root and resolve real paths.
- Verify the file lies within the root and has the expected file type.
- Check symlinks, hardlinks, and access rights per policy.
- Enforce size, encoding, and format limits; parsers must handle malformed data safely.
- Never read secret-bearing config files simply because a manifest requests them.
- Never display sensitive file contents in logs or error messages.

If a tool must read a list of files, build that list from a verified directory rather than letting callers pass arbitrary globs or paths across the runner. When reading manifests, validate schemas and re-check every sub-path against the same root; syntactic manifest validity does not prove embedded paths are safe.

## 11. Controlling file write operations and artifact creation

File writes can corrupt workspaces, modify scripts executed later, or overwrite release configurations. Jobs should write into private staging directories with least privilege and system-controlled filenames. If inputs influence filenames, convert them into allowlist-compliant identifiers or use random IDs/commit digests.

Required safeguards:

- Never write directly to absolute paths or user-chosen directories.
- Create new files exclusively without overwriting existing files, unless overwriting is an explicitly controlled requirement.
- Write to temporary files on the same filesystem, verify contents, and atomically rename into final locations where suitable.
- Set minimal file and directory permissions; never mark files generated from untrusted data as executable.
- Inspect symlinks and path components before writing, using anti-symlink/anti-race APIs when concurrent processes pose interference risks.
- Record manifests containing normalized names, sizes, and digests of generated artifacts.
- Separate output directories of untrusted jobs from directories read by release or deploy jobs.

Atomic renames prevent consumers from seeing half-written files, yet do not prove a file is safe or contained within the root. Digests and provenance must still bind to final content. When publishing artifacts, use immutable identifiers or overwrite protection so another run cannot swap content under the same name.

## 12. Using command-line tools safely with filenames

Even when a path lies inside an allowed directory, a filename can be interpreted as a tool flag. For example, a name beginning with `-` can be parsed by a CLI as an option. When supported by the tool, use `--` to indicate subsequent arguments are filenames, or pass validated paths via API mechanisms.

```sh
# Use -- if the tool supports ending options
file-inspector -- "$VALIDATED_FILE"
```

Not every program supports `--`, so verify tool documentation. Avoid building a single shell command string from multiple arguments. Use process-spawning APIs accepting separate argument lists, or pass validated parameters via safe runner mechanisms. For commands running on Windows, watch shell quoting and argument-passing behavior; quoting rules in PowerShell, `cmd.exe`, and POSIX shells differ.

## 13. Organizing workspaces and artifacts across jobs

Workspaces should mirror trust boundaries. Pull request test jobs need isolated temporary directories; protected branch builds need dedicated staging; deployment jobs should download verified artifacts into read-only directories or clean areas free of scripts left by untrusted upstream jobs.

Reference structure:

```text
runner-work/
  job-<run-id>/
    source/          # checkout of verified commit
    input/           # verified input data
    staging/         # directory for creating or extracting files
    output/          # artifacts awaiting verification and publishing
    logs/            # logs scrubbed of secrets
```

This is an illustrative layout. Directory names should be system-generated from run IDs or IDs callers cannot alter. Never share `staging` or `output` across jobs of differing trust levels. Once a job ends, destroy ephemeral runners or wipe data reliably; delete only inside verified roots, avoiding wildcards or payload-derived paths during cleanup.

Artifacts passed across jobs require IDs and digests, with fresh download directories created per consumer. Consumers verify producer source, run, and digest before reading or extracting. Never treat a successful download from an internal artifact store as proof that paths inside the archive are safe.

## 14. Example safe artifact handling flow

The following example is platform-independent pseudocode illustrating step separation. Function names are not concrete APIs of a specific CI provider.

```text
1. Receive artifact ID from trusted workflow metadata.
2. Verify repository, producer workflow, run ID and commit.
3. Download artifact into a new per-job staging directory.
4. Verify artifact digest, signature and provenance.
5. Enumerate archive entries without extracting them.
6. Reject absolute paths, traversal, links and special file types.
7. Enforce entry count, per-file size and total expanded size limits.
8. Resolve every destination beneath the staging root.
9. Extract using safe file creation relative to the root directory handle.
10. Verify the resulting file inventory and expected manifest.
11. Pass only approved files to the next build or deployment step.
12. Record artifact digest, file inventory and validation result.
```

This sequence catches errors before data reaches high-privilege jobs. If any entry is invalid, reject the entire artifact and retain needed evidence logs. Do not skip invalid entries and continue if missing files could alter package meaning or integrity.

## 15. Error handling and investigation on path traversal detection

When a path escapes root, a disallowed symlink appears, an archive carries special entries, or extraction limits are exceeded, the pipeline must halt the affected operation. Never auto-repair paths by guessing and continuing, because stripping segments can cause programs to touch an unintended file.

Handling process:

1. Reject the file or archive and log which validation check failed.
2. Record run ID, producer, artifact ID, digest, and safely formatted entry name.
3. Quarantine the artifact if signs point to deliberate escape paths or malicious links.
4. Inspect whether runners, workspaces, caches, or downstream jobs already ingested files.
5. If files outside root could have been written, scope the modifications and restore from trusted sources.
6. Revoke or rotate secrets if the job might have read sensitive data.
7. Rebuild artifacts from verified commits and workflows after resolving root causes.

Logs should avoid printing raw filenames containing control characters or sensitive data. Store escaped values, digests, or metadata needed for investigation. Never log secret contents or erroneously read files.

## 16. Pipeline path control checklist

Before reading, writing, or extracting data in a job, verify:

- [ ] Root directories are fixed by trusted workflows and never decided by external inputs.
- [ ] Path inputs are format-checked; absolute paths, drive/UNC paths, and traversal are rejected.
- [ ] Paths are normalized and resolved per exact target operating system rules.
- [ ] Containment checks use path-aware APIs and exact directory boundaries, never string prefix matching.
- [ ] Symlinks, hardlinks, reparse points, and special files are handled per policy.
- [ ] Sensitive operations defend against TOCTOU or run strictly in private workspaces unreachable by untrusted processes.
- [ ] Archives are entry-checked before extraction; entries cannot escape the staging root.
- [ ] Entry counts, individual file sizes, total footprint, compression ratios, and path lengths are bounded.
- [ ] Files are created inside private staging with minimal permissions and overwrite controls.
- [ ] Filenames passed to CLIs cannot be mistaken for options; appropriate argument APIs are used.
- [ ] Manifests and job outputs undergo schema checks; all embedded sub-paths are re-verified.
- [ ] Artifacts bind to verifiable producers, runs, commits, digests, and provenance.
- [ ] Logs capture validation outcomes without exposing secrets or sensitive data.

## 17. Implementation principles

Treat every path originating from pull requests, webhooks, manifests, archives, or manual inputs as untrusted data. Prefer logical identifiers mapped onto fixed paths. When relative paths are necessary, anchor them to a fixed root, normalize and resolve paths, verify containment via appropriate APIs, and open files using mechanisms limiting symlinks and race conditions.

For archives, inspect every entry before writing, reject absolute paths and traversal, enforce link and special-file policies, and bound extraction resources. Each job needs an isolated workspace and forwards only verified files. These steps prevent input data from causing jobs to read secrets, overwrite executable code, or smuggle unexpected content into release artifacts.
