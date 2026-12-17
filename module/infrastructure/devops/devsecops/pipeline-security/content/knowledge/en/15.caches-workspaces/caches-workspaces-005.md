# Validating Paths and Links When Extracting Reused Data

CI/CD pipelines frequently store caches, workspaces, build outputs, and intermediate data as archives so subsequent jobs can download them. Archives can originate from another job, an earlier runner, an artifact store, a dependency proxy, or a shared cache system. During extraction, filenames and metadata inside the archive are processed as inputs. If the pipeline trusts them without validation, an entry can write files outside the target directory, create links pointing to sensitive data, or alter files that a privileged step will consume.

An archive does not need to contain executable programs to create risk. A single misplaced path, a symlink pointing outside the workspace, or an improperly handled hard link can cause files to be overwritten, misread, or placed in unintended locations. These issues are commonly known as path traversal or Zip Slip, though they appear across many formats and tools: ZIP, TAR, package caches, artifact bundles, and other archive formats.

Safe extraction requires validating paths, entry types, links, metadata, and resource limits. Validation must occur before writing data; write operations must ensure links or altered paths are not followed; and data must move into official caches/workspaces only after the entire archive passes checks. For data reused in higher-privilege jobs, add origin, digest, provenance, and trust-tier verification.

## Learning objectives

After this lesson, learners can:

- Explain path traversal, Zip Slip, and risks from symlinks/hardlinks in archives.
- Normalize and validate paths before creating files or directories.
- Detect absolute paths, parent-traversal segments, differing separators, and confusing names across Linux/Windows.
- Handle symlinks, hard links, and special files according to safe policies.
- Prevent writing files through symlinks or path changes between check time and write time.
- Limit entry counts, extracted sizes, nesting depth, and compression ratios to defend against archive bombs.
- Extract into isolated staging, verify the entire output, and only then promote into cache/workspace.
- Design testing and monitoring for archives reused across jobs of differing trust tiers.

## 1. Why reused data must be treated as untrusted input

### Caches and workspaces can carry data across job boundaries

Caches accelerate builds by storing downloaded packages, compiler outputs, dependencies, generated files, or tool directories. Workspace artifacts can transfer files from build jobs to scan or deploy jobs. When data is packaged and extracted in another job, the receiving job processes data produced by a separate process.

Data sources can include:

- Caches written by pull request jobs or unreviewed branches.
- Archives created by an earlier runner whose host may have been compromised.
- Artifacts from other repositories or reusable workflows.
- Package bundles fetched from registries or proxies.
- Workspace snapshots stored in object storage.
- Archives produced by build tools or third-party plugins.

A valid cache key does not prove cache contents are safe. Filenames, checksums, or metadata can be poisoned if the cache writer is not authenticated. Classify the origin and permissions of the producing job before letting another job consume the data.

### Risks during extraction

An archive entry typically carries a path name relative to a root directory. If the name contains parent-traversal segments like `../outside.txt`, absolute paths, or drive/UNC syntax, an extraction library can write outside the target directory if unchecked. This is path traversal.

Links add another layer of complexity:

- A symlink can point to a location outside the extraction tree.
- A subsequent entry can write through a symlink created earlier.
- A symlink chain can lead somewhere different from the initial path.
- A hard link can reference another file in the archive or on the system, depending on format and handling.
- Reparse points on Windows can alter how paths resolve.
- A directory already checked can be replaced with a link before the file-write step uses it.

Beyond writing outside, archives can create special files, overwrite existing files, create colliding names after normalization, or exhaust disk space with compressed data that expands massively.

### Pipeline consequences

If an archive is extracted on a high-privilege runner, consequences can include:

- Overwriting the runner agent, build scripts, or workflow configuration.
- Replacing binaries in `PATH` invoked by release jobs.
- Writing files into credential or cloud configuration directories.
- Poisoning caches reused by privileged jobs.
- Altering artifacts or test reports before security gates.
- Corrupting another job's workspace or causing denial of service by exhausting disk space.
- Creating links that trick later steps into reading files outside the expected data area.

## 2. Safe path model

### Choosing a fixed root directory

Every extraction requires a separate, fresh destination root not controlled by the archive. For example, a job can create a staging directory inside its own workspace:

```text
/runner/work/job-123/staging/
/runner/work/job-123/staging/cache-data/
```

The root directory must be created by the job management process with proper permissions. Never derive the destination root from entry names, archive metadata, or variables set by a pull request. Never extract directly into home directories, tool install directories, agent directories, or shared caches.

### Validating paths component by component

For each entry, inspect the path name before joining it to the destination root:

- Reject NUL bytes and invalid empty names.
- Reject absolute paths.
- Reject UNC paths, drive prefixes, or Windows device syntax.
- Normalize separators consistently; never let `\` and `/` be interpreted differently across platforms.
- Split into path segments and reject `..` segments.
- Handle `.` segments and repeated separators according to a consistent policy.
- Reject names containing syntax that can alter interpretation on the target platform.
- Verify the path after canonicalization remains beneath the destination root.
- Detect duplicate names after normalization or case-insensitive comparison.

Do not use naive string checks like `candidate.StartsWith(root)`. Two paths can share the same text prefix while sitting in different directories. Compare by path segment structure or use APIs that guarantee the path stays beneath the root directory.

### Cross-platform normalization

An archive may be created on Linux and extracted on Windows, or vice versa. A name valid on one platform can be interpreted differently on another.

Cases to examine:

| Case | Risk |
|---|---|
| `../outside.txt` | Segment traversing out of destination directory |
| `/etc/config` | Absolute path on Unix |
| `C:\Tools\file.exe` | Drive path on Windows |
| `\\server\share\file` | UNC path |
| `folder\..\outside` | Backslash may be interpreted as separator |
| `name:stream` | Alternate data stream on NTFS |
| `CON`, `NUL`, `COM1` | Reserved device names on Windows |
| `folder.` or `folder ` | Trailing dots/spaces may be stripped on normalization |
| Two names differing only in case | May collide on case-insensitive filesystems |
| Two equivalent Unicode forms | May render identically yet create distinct names or collisions |

Choose a canonicalization rule matching the target platform. For cross-platform systems, reject names that cannot be represented consistently. Normalize Unicode for comparison and collision detection; never silently rename files in ways that alter contents or break paths expected by later steps.

### Checking name collisions

Even if individual paths stay inside the root, two entries can resolve to the same name after normalization. For instance, an archive contains `Readme` and `README`; on a case-insensitive filesystem, the entries can overwrite each other. Also detect:

- Entries repeating the same path.
- One entry declaring `a` as a file while another requires `a/b` as a directory.
- Unicode names with different encodings that become equivalent after normalization.
- Names with trailing dots or spaces stripped by Windows.
- File and directory entries sharing the same name.
- Names distinct in the archive that collide under destination filesystem rules.

Build a canonical key for every path and reject collisions before writing any data.

## 3. Checking symlinks, hard links, and special files

### Rejecting links from untrusted archives by default

For reused caches and workspaces, a simple, safe policy typically accepts only directories and regular files. Reject symlinks, hard links, junctions, reparse points, and unnecessary entry types.

Reasons:

- Symlinks can redirect reads or writes outside the destination root.
- Hard links can make two paths reference the same file content, complicating overwrite controls.
- Junctions/reparse points can redirect paths via Windows mechanisms.
- Link chains can make an initially safe path point elsewhere once another link is created.
- Archives rarely need link creation to restore most common build caches.

If a valid data format requires symlinks, handle them under a dedicated policy with a safe library; never enable all link types automatically just to preserve metadata.

### If symlinks must be allowed

Allow only with a clear, controllable requirement:

1. Target must be a relative path, never an absolute/UNC/drive path.
2. Resolve the target relative to the link's location, not the current working directory.
3. Resolve the entire link chain and confirm the final target sits inside the destination root.
4. Reject self-referential links, loops, or unresolvable link chains.
5. Never allow another entry to write files through a created symlink.
6. Create links only after regular files and directories are extracted, if format and use case permit.
7. Never follow links when auditing inventory or performing cleanup.
8. Test on the actual target filesystem and platform.

Checking only the immediate target is insufficient if that target is itself another symlink. Resolve the entire chain in an environment that cannot be altered by another job.

### Hard links require dedicated policy

A hard link differs from a symlink: it adds another name for the same file object. Some archive formats allow hard links referencing other entries. If permitted, verify the target is an already-accepted regular file inside the same extraction tree; reject absolute targets or targets outside the root. For typical caches/workspaces, rejecting hard links simplifies controls.

### Rejecting special files and dangerous metadata

Accept only regular files and directories unless otherwise required. Reject:

- FIFOs, sockets, and block/character devices.
- Entries with unknown types or types unsupported by the library.
- Setuid/setgid files or extended permissions outside policy.
- Archive-specified owner/group IDs.
- Unnecessary ACLs, extended attributes, or alternate streams.
- Sparse files or metadata capable of causing abnormal storage consumption without controls.

Never restore owner, group, or privileged permissions from untrusted archives. Apply pipeline-defined permissions after writing files.

## 4. Preventing symlink traversal and race conditions during file writes

### Checking first then joining paths is insufficient

A naive workflow checks a path, confirms it lies within root, and opens the file by path. Between those two steps, a directory could be swapped for a symlink or reparse point. This is a time-of-check/time-of-use (TOCTOU) race condition.

The issue is especially severe when:

- Multiple processes or jobs can write to the same staging directory.
- Runners reuse workspaces.
- Another parallel step can alter the directory tree.
- Cleanup or extraction does not lock directory ownership.
- The extraction library creates links and continues writing subsequent entries.

### Using root-bound file write APIs

Prefer safe libraries or platform-supported APIs:

- On Linux, use APIs opening files relative to a directory handle without following symlinks and guaranteeing resolution stays beneath root; where suitable, mechanisms like `openat2` with `RESOLVE_BENEATH`/`RESOLVE_NO_SYMLINKS` help.
- With other POSIX APIs, relative operations via directory file descriptors and no-follow flags reduce risk, though each segment and file type must be checked.
- On Windows, open by handle, inspect reparse points, and use APIs that do not automatically follow links in sensitive steps.
- Use extraction libraries with maintained, verified safe-extraction modes; never assume every `extract` function is safe.

Do not build security merely by concatenating strings, calling `realpath` once, and opening a normal path. Checking and writing must bind to the same root directory protected from modification by other processes.

### Isolating the staging directory

Create a fresh staging directory for every extraction:

- Parent directory owned by the runner manager.
- Permissions allowing writes only by the job or extractor account.
- Never shared with other jobs.
- Never placed inside privileged directories holding protected files.
- Never let the archive dictate staging name or parent path.
- Destroy staging if checks fail.
- Promote only after all verification steps finish.

If jobs can run concurrently, use a unique ID for staging and never reuse old directories.

## 5. Safe extraction workflow

### Phase 1: verify archive origin

Before extracting:

- Identify the producing job/repository/workflow.
- Verify read permissions and origin trust tier.
- Verify digest or checksum against trusted metadata.
- Check signature/provenance if the archive is a trusted artifact.
- Confirm the archive belongs to the right run, commit, or build ID.
- Never use mutable tags or filenames as the sole content identifier.

Checksums detect altered contents when reference values are trusted; they do not prove a publisher is safe if the checksum came from the same compromised source.

### Phase 2: enumerate and validate all entries

Before writing data, read archive metadata and verify:

- Paths are normalized, non-absolute, and free of parent-traversal segments.
- No path collisions or duplicate entries exist.
- Entry types are permitted.
- Link targets satisfy policy or are rejected.
- Sizes, file count, directory depth, and total size are within limits.
- Permission/owner metadata does not escalate privileges.
- No special names or syntax incompatible with the destination filesystem exist.

If one entry fails, reject the entire archive. Do not skip a dangerous entry and continue using the rest unless the format and business logic have an explicitly designed, logged, reviewed filtering mechanism.

### Phase 3: extract into isolated staging

- Create a fresh staging directory with restricted permissions.
- Use a safe-extraction API with a fixed destination root.
- Do not follow symlinks or reparse points.
- Create only allowlisted regular files and directories.
- Do not restore owners, groups, ACLs, or privileged permissions from the archive.
- Use create-new file semantics to avoid overwriting existing files.
- Enforce quotas on file count, size, CPU, and time.
- Log canonical paths, entry types, and check results; never log secrets inside file contents.

### Phase 4: inspect the post-extraction tree

After extraction:

- Walk the tree without following symlinks.
- Confirm every file sits beneath the staging root.
- Confirm no links, reparse points, or special files outside policy exist.
- Check actual file count and total size.
- Check permissions and ownership against baseline.
- Scan for malware/secrets if appropriate.
- Compare inventory/digest against a verified manifest if available.
- Ensure no unexpected files sit in tool directories or sensitive locations.

Post-extraction inspection is an additional verification layer. It does not replace pre-write checks because once a file is written outside root, post-checks inside staging cannot undo that impact.

### Phase 5: atomic promotion

Only when all checks pass:

- Move staging into a new versioned cache/workspace location.
- Perform an atomic rename/move on the same filesystem where supported.
- Never overwrite a cache currently in use by another job.
- Attach metadata including digest, source run, trust tier, timestamp, and extractor version.
- Mark the cache immutable after promotion if the model allows.
- Grant read permissions to the appropriate job group.

If promotion fails, retain the prior version per policy and delete invalid staging. Never let subsequent jobs read a partially extracted tree.

## 6. Defending against archive bombs and resource abuse

### Limiting extracted size

A small archive can decompress into enormous data. Limiting archive file size alone is insufficient. Check and enforce:

- Maximum total extracted size.
- Maximum size per entry.
- Maximum entry count.
- Maximum directory depth.
- Ratio between extracted size and compressed size.
- Extraction time and CPU budget.
- Count of empty files or anomalous metadata entries.
- Staging disk quota limit.

When streaming archives, count actual bytes written; never trust header-declared sizes alone because metadata can be wrong or deliberately forged.

### Controlling nested archives

An archive can contain other archives. If the pipeline extracts recursively, layer counts and total volume can grow sharply. Set depth limits and an overall budget across the entire chain. Extract nested archives only when the workflow requires it, enforcing the same path/link policies and quotas at every layer.

### Failing safely when limits are exceeded

When quotas or timeouts are exceeded:

- Halt extraction.
- Delete staging without following links.
- Do not promote the cache.
- Log the reason and archive digest.
- Alert if the archive originated from a low-trust job/repository.
- Do not retry infinitely on the same archive.

## 7. Platform- and format-specific archive controls

### ZIP

ZIP can store paths, external attributes, symlink metadata, and duplicate entries. Ensure:

- Inspect entry names before calling extraction APIs.
- Never assume every library treats backslashes identically.
- Check Unix modes/external attributes to detect symlinks or special files.
- Reject duplicate entries and post-normalization collisions.
- Prevent entries from overwriting existing files in staging.
- Check actual extracted sizes and compression ratios.
- Never trust archive-specified destination directories.

### TAR and variants

TAR can store symlinks, hard links, device entries, owner/group, permissions, and extended headers. Ensure:

- Check the type flag of each member.
- Reject links and special files by default.
- Check both member names and link targets.
- Never restore owner/group or setuid/setgid from the archive.
- Control PAX/GNU long-name and extended metadata.
- Use safe extraction modes from updated libraries where available.
- Limit sparse files and actual sizes.

### Windows and reparse points

When extracting on Windows:

- Reject drive paths, UNC paths, device paths, and out-of-policy alternate data streams.
- Check reserved device names and trailing dots/spaces.
- Check case-insensitive collisions.
- Detect reparse points, junctions, and symlinks.
- Never run with Administrator privileges just to extract archives.
- Create staging on a volume with dedicated ACLs and space limits.
- Use handle-based APIs to reduce path substitution risks.

### Linux and Unix

On Linux/Unix:

- Reject absolute paths and `..` segments.
- Reject FIFOs, sockets, block devices, and character devices.
- Never restore owner/group, setuid/setgid, or capabilities from archives.
- Inspect symlinks and hard links.
- Use directory handles and symlink-traversal-resistant APIs.
- Apply restrictive default umask/permissions.
- Control staging mounts, filesystems, and quotas.

## 8. Keeping caches/workspaces isolated by trust tier

### Never share writable data across differing trust levels

Cache keys need enough information to prevent low-trust jobs from writing data consumed by privileged jobs. Dimensions may include:

- Repository or project identity.
- Branch/ref and commit.
- Trust tier or trigger source.
- Toolchain/image digest.
- OS and architecture.
- Lockfile hash or dependency manifest.
- Cache schema version.

Never put secrets in cache keys; keys can appear in logs. Caches from fork pull requests must not write into release/deploy namespaces.

### Read-only caches for consuming jobs

After a cache is verified and promoted, grant read-only access to consuming jobs. Jobs should not modify approved caches. If updates are needed, create a new cache version in staging and promote through the pipeline.

Never rely on cache names like `trusted` or `release` to prove origin. Metadata must link to system-controlled source run, artifact digest, and trust tier.

### Workspace artifacts must carry manifests

For artifacts passed across jobs:

- The manifest lists path, size, digest, and file type.
- The manifest is created by a trusted builder identity.
- The consumer verifies digests before use.
- Artifacts are stored by immutable digest.
- Consumers extract only into isolated staging.
- Security gates verify provenance and scan results.
- Deploy jobs download the exact approved digest.

A manifest self-declared inside an untrusted archive is insufficient proof. Fetch manifests/attestations from an authenticated channel tied to the run ID.

## 9. Example verification flow before reusing a cache

Suppose a build job produces a cache archive containing compiler outputs and downloaded packages. A subsequent scan or build job downloads the archive from object storage. Handling sequence:

1. Verify the object belongs to an authorized repository, workflow run, and trust tier.
2. Verify digest/signature against metadata stored outside the archive.
3. Enumerate all entries, normalize paths, and detect collisions.
4. Reject absolute paths, `..`, UNC/drive paths, links, and special files.
5. Enforce limits on file count, per-file size, total size, and depth.
6. Extract into fresh staging with restricted permissions and no-follow-symlink APIs.
7. Re-walk the staging tree, confirming no links, special files, or out-of-root files exist.
8. Scan contents and verify file hashes against a trusted manifest if available.
9. Promote staging to a versioned, read-only cache attached to source run/digest.
10. Let downstream jobs read the cache by digest; prevent low-trust jobs from overwriting.

Flow model:

```mermaid
flowchart TD
    A["Download cache archive"] --> B["Verify origin and digest"]
    B --> C["Enumerate entries and normalize paths"]
    C --> D{"Paths, links, types, and quotas valid?"}
    D -->|No| X["Reject, delete staging, log audit"]
    D -->|Yes| E["Extract safely into isolated staging"]
    E --> F["Post-check file tree and contents"]
    F --> G{"Meets policy?"}
    G -->|No| X
    G -->|Yes| H["Promote immutable cache"]
    H --> I["Subsequent jobs read by digest"]
```

If an archive fails, the job must fail or create a fresh cache from trusted sources. Never proceed using a partial extraction.

## 10. Testing path and link safety

Run tests on staging runners with accounts and filesystems matching production. Use dedicated test archives; never test by writing to system directories or production data.

| Test case | Expected result |
|---|---|
| Entry contains `..` segment | Archive rejected before writing |
| Entry is an absolute path or drive/UNC path | Archive rejected |
| Entry uses backslashes as separators | Normalized consistently or rejected |
| Symlink points outside staging root | Rejected |
| Symlink chain escapes root or loops | Rejected |
| Hard link points to file outside extraction tree | Rejected |
| Entry is a FIFO, socket, or device | Rejected |
| Two paths collide after case folding/Unicode normalization | Archive rejected for collision |
| File and directory conflict on the same name | Archive rejected |
| Archive entry exceeds size or count limit | Stopped by quota; not promoted |
| Compression ratio exceeds threshold | Stopped and recorded |
| Directory replaced with symlink between check and write | Safe API prevents writing outside root |
| Archive attempts to overwrite existing file | Create-new/policy rejects |
| Archive carries setuid permissions or privileged owner | Metadata stripped or archive rejected |
| Cache from PR requested by release job | Trust tier policy rejects |
| Archive digest mismatches trusted metadata | Not extracted or promoted |

### Acceptance criteria

- Every entry is validated before writing.
- Paths are normalized for the target filesystem and cannot escape the destination root.
- No path collisions exist after normalization.
- Symlinks/hardlinks/reparse points are rejected or handled per verified policy.
- No special files are created and no privileged permissions are restored from archives.
- Write operations resist symlink traversal and TOCTOU races.
- Staging is isolated, quota-bound, and never shared across jobs.
- Post-extraction tree check completes before promotion.
- Caches are bound to origin, digest, and trust tier.
- Logs record rejected archives, quota violations, and provenance mismatches.
- Path, link, collision, race, and archive bomb tests all pass.

## 11. Monitoring and responding to unsafe archives

### Fields to log

Each extraction should record:

- Job/run ID, repository, ref, and actor.
- Archive source, object ID, and digest.
- Trust tiers of producing and consuming jobs.
- Archive format and extractor library version.
- Entry count, file count, and total extracted size.
- Count of rejected entries by reason.
- Staging ID and promotion outcome.
- Cache key/version and post-promotion artifact digest.

Never log secret contents or full file data. For rejected archives, preserve digest and metadata needed for investigation; protect samples if they may contain malware or sensitive data.

### Anomaly detection

Alert when:

- An archive contains absolute paths, parent-traversal segments, or out-of-root links.
- High numbers of path collisions or duplicate entries occur.
- Archives exceed quotas or exhibit anomalous compression ratios.
- Caches created by low-trust tiers are requested by privileged jobs.
- Digests or provenance mismatch.
- Unapproved extractor versions are used.
- Promoted files have out-of-baseline permissions, ownership, or file types.
- A job extracts into a location outside its assigned staging root.

### Incident response

When an archive with unsafe paths/links is detected:

1. Stop the job and prevent archive promotion.
2. Delete staging without following symlinks or reparse points.
3. Identify archive source, run ID, producer, and consumer.
4. Check whether any files were written outside root.
5. If out-of-root writes are possible, quarantine the runner and inspect host/workspace/related credentials.
6. Revoke affected cache keys or object versions.
7. Inspect artifacts and jobs that consumed data from that cache.
8. Rebuild caches from trusted source using an updated extractor.
9. Revoke or rotate credentials if the runner could have been impacted.
10. Document root cause and add regression tests.

If host modification on the runner is suspected, do not just delete the archive. Rebuild the runner from a verified image and inspect other jobs that ran on that host.

## 12. Cache and workspace extraction review checklist

- [ ] Archive origin, run ID, trust tier, and digest are verified before extraction.
- [ ] Destination root is created by the runner manager, fixed, and not taken from the archive.
- [ ] Every path is validated before writing; absolute paths, UNC/drive paths, and `..` segments are rejected.
- [ ] Separators, Unicode, case folding, and reserved names follow destination filesystem rules.
- [ ] Duplicate paths and post-normalization collisions are rejected.
- [ ] Symlinks, hard links, and junctions/reparse points are rejected by default.
- [ ] If links are allowed, targets and full link chains are verified inside root.
- [ ] FIFOs, sockets, devices, and disallowed entry types are rejected.
- [ ] Owners, groups, setuid/setgid, ACLs, and extended attributes from archives are not arbitrarily restored.
- [ ] File writes use symlink-traversal- and TOCTOU-resistant APIs.
- [ ] Extraction occurs in isolated staging, never shared with other jobs.
- [ ] Quotas exist for file count, file size, total size, depth, compression ratio, and time.
- [ ] Nested archives have depth and budget limits.
- [ ] Post-extraction tree check completes before promotion.
- [ ] Caches/artifacts are promoted by version/digest and read-only for consumers.
- [ ] Cache keys separate repository, trust tier, toolchain, and lockfile.
- [ ] Logging/auditing and response procedures exist when paths, links, digests, or quotas fail.

Validating paths and links when extracting reused data prevents archives from controlling write locations or creating references outside the workspace. Safety boundaries must be enforced from origin verification, full metadata validation, and link-traversal-resistant staging writes through post-checks and atomic promotion. When caches/workspaces are also partitioned by trust tier and digest, data created by one job cannot implicitly become trusted input for higher-privilege jobs.
