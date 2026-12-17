# Temporary Files, Resource Paths, and Cleanup on Program Exit

During execution, a program may need to store intermediate data, create drafts, extract content, write temporary logs, or stage a file before replacing a primary file. Such data is usually not long-term user data. Runtimes and operating systems provide mechanisms to create **temporary files**, select suitable directories, resolve paths to resources, and reclaim data when work finishes.

Common mistakes include creating temporary files in a location lacking write permission, building paths based on the current working directory without knowing what it is, assuming packaged resources are always physical files, or relying solely on cleanup handlers when the program exits normally. A solid design must clearly define storage location, file ownership, lifetime, access permissions, and handling when the program terminates abnormally.

In the **RUNTIME_FUNDAMENTALS** module, this lesson addresses program and software runtimes in general, independent of any specific programming language. Concepts apply to desktop applications, services, command-line tools, workers, packaged applications, and programs running in restricted environments; specific APIs depend on the operating system and runtime.

## 1. What is a temporary file?

### 1.1. Purpose of temporary files

A **temporary file** is a file created to serve an operation or a bounded usage window. Examples:

- Large buffers that must be written to disk instead of kept entirely in RAM.
- Downloaded content awaiting verification before moving into an official location.
- Intermediate files during format conversion, compression, or decompression.
- Draft files when updating configurations or data.
- Interchange files between processes.
- Cache data that can be regenerated when needed.
- Reports or artifacts existing only during a single session.

Temporary files may reside in the OS temporary directory, an application-specific temporary directory, or a session-managed working directory.

### 1.2. Temporariness is a lifecycle property

A file does not become "temporary" simply by having tmp in its name. Temporariness comes from ownership and retention rules:

- Which component creates the file?
- Which components are permitted to read/write it?
- How long is the file kept?
- What condition triggers deleting the file?
- If the program terminates abnormally, who cleans up leftovers?

Without defining these rules, temporary files can persist indefinitely and become stale junk or a disk-space leak.

### 1.3. Distinguishing temporary, cache, and persistent data

| Data Category | Purpose | Deletable and Regenerable? | Typical Location |
|---|---|---|---|
| Temporary file | Intermediate storage for an operation/session | Usually yes, once no longer in use | Temp directory or private workspace |
| Cache | Speed up execution by retaining regenerable results | Usually yes, accepting cache misses | Application/user cache directory |
| User data | Store user-created or persistent content | Must not be deleted arbitrarily | User data directory |
| Configuration | Control application behavior | Must not be treated as temporary data | Appropriate configuration directory |
| Packaged resource | Content needed by the application to run | Typically belongs to the installation version | Bundle, package, or resource directory |

Never store unique user data inside temporary or cache directories. System temp/cache cleanups could wipe out that data.

## 2. Choosing a temporary directory

### 2.1. Use the environment-provided temporary directory

Operating systems or runtimes typically provide an API to locate an appropriate temporary directory. This source may be configured by environment, user account, container, or administrative policy.

Use the runtime/OS API to find the temporary directory rather than guessing a hardcoded path. Paths like /tmp, C:\Temp, or the current directory might not exist, lack write permission, or be unsuitable for the deployment environment.

### 2.2. Criteria for choosing storage location

- **Access permissions:** can the current process create, read, write, and delete files?
- **User scope:** does the file belong to one user or is it shared across accounts?
- **Capacity:** does the partition have enough free space and quota?
- **Privacy:** can other users read the file?
- **Lifecycle:** might the system auto-clean this directory upon reboot or logout?
- **Persistence:** does the data need to survive a restart?
- **Executability:** is executing programs or scripts blocked in this directory?

The temp directory suits regenerable intermediate data. Data needing longer persistence should use a data or cache directory matching application policy.

### 2.3. Creating a dedicated subdirectory per application or session

Instead of placing hundreds of loose files in a shared temp directory, an application can create a dedicated subdirectory:

~~~text
<system-temp>/
  my-application/
    session-<unique-id>/
      input.part
      decoded.data
      output.tmp
~~~

Benefits:

- Easy to identify which session owns a file.
- Can clean up all data for a session upon completion.
- Reduces risk of accidentally deleting files belonging to other processes.
- Easier to apply permissions and quotas per data group.
- Can record metadata about owner, creation time, and purpose.

Session directory names must be unique enough so multiple application instances do not collide.

### 2.4. Do not assume the temp directory is private

A shared temp directory can be used by multiple processes or users. Files containing sensitive data require restricted access permissions as supported by the system. Do not rely on hard-to-guess filenames as the sole protection.

When storing sensitive data, assess directory/file permissions, encryption policies, retention duration, and whether data appears in backups, snapshots, or journals.

## 3. Creating temporary files safely

### 3.1. Avoid choosing a name first and opening later

A common design flaw is generating a filename from time or random numbers, checking that the name does not exist, and then opening it:

~~~text
name = temp_directory + random_name()

if file_exists(name) == false:
    open(name)
~~~

Between the check and the open, another process can create a file with the same name or replace the path with a symbolic link. This is a time-of-check to time-of-use (TOCTOU) race condition.

### 3.2. Use exclusive creation operations

Prefer temporary-file creation APIs that pick a name and open/create the file in one safe operation, typically using exclusive create mode. The system fails if the name already exists instead of accidentally opening or overwriting another process's file.

Principles:

1. Select an appropriate temp directory.
2. Use a temp-file API with unique naming and exclusive creation.
3. Keep the opened handle for reading/writing.
4. Do not close and reopen solely by name unless necessary.
5. Close and delete the file when its lifecycle ends.

Some temp-file APIs can automatically delete the file when the last handle closes or the process exits; do not assume this behavior without checking the contract.

### 3.3. Least-privilege access permissions

Temporary files should be created with appropriate permissions, typically accessible only to the owner or required group. Avoid creating files containing private data with overly broad read/write permissions.

Parent directory permissions also matter. If other users can replace entries in the directory, the program must use platform-safe APIs resistant to symlinks/races.

### 3.4. Filename and content are separate concerns

Unpredictable random names reduce collisions and certain guessing risks, yet do not replace:

- Exclusive creation.
- Restricted access permissions.
- Path and handle validation.
- Ownership controls.
- Data encryption when security requires it.

Never put passwords, tokens, or sensitive data into filenames because filenames can appear in logs, process listings, telemetry, or diagnostic tools.

## 4. Resource paths in programs

### 4.1. What is a path?

A **path** is a way to identify an object's location within a file system namespace or resource system. It may represent:

- A file or directory on a file system.
- A resource inside an installation package.
- A resource embedded inside a binary.
- A virtual resource provided by a runtime or framework.
- An object in a remote storage system if an API represents it as a URI or resource identifier.

Not every resource path is a physical file path that can be passed to an OS file-opening API.

### 4.2. Absolute and relative paths

- **Absolute path:** identifies a location starting from the root of a path namespace.
- **Relative path:** identifies a location relative to a chosen base directory.

~~~text
Illustrative example:

Absolute:
  /srv/app/config/settings.json

Relative:
  config/settings.json
~~~

A relative path only makes sense when the base directory used to resolve it is known. If the base is unclear, the same string can point to different files.

### 4.3. Current working directory (CWD)

The **current working directory** is the process's active working directory. Many APIs resolve relative paths against the CWD.

Example:

~~~text
CWD = /home/user
relative path = data/input.bin
resolved path = /home/user/data/input.bin
~~~

If an application is launched from different terminals, shortcuts, service managers, or test runners, the CWD can differ. Therefore, never assume relative paths are always resolved from the source code or executable directory.

### 4.4. Different base directories

An application may require multiple path roots:

| Base Directory | Purpose |
|---|---|
| Current working directory | Resources specified by the caller relative to the working directory |
| Executable/application directory | Files bundled alongside the binary or deployment directory |
| Resource/package root | Packaged content, bundles, or resource archives |
| User data directory | User data or long-lived application state |
| User cache directory | Regenerable data for accelerating operations |
| Temporary directory | Short-lived intermediate data |
| Configuration directory | Configuration supplied by user or administrator |

Do not use a single base for every purpose. Configuration files, read-only resources, caches, and temporary files have distinct lifecycle policies.

## 5. Resource paths and packaged resources

### 5.1. Resources are not necessarily external files

Applications can package images, fonts, templates, schemas, certificates, or default data inside packages, archives, or binaries. The runtime provides APIs to access these resources by name or ID.

~~~text
Application package
  ├── executable
  ├── resources/
  │     ├── templates/
  │     ├── images/
  │     └── schemas/
  └── metadata

Resource API ──► read content by resource ID/path
~~~

Resources inside a package may be read-only and lack an independent physical path. APIs may return streams, buffers, or resource handles instead of filenames.

### 5.2. Do not write runtime state to the installation directory

The installation directory may be read-only, protected by administrators, or replaced during application updates. User-created data, caches, and temporary files should be placed in appropriate data/cache/temp directories.

If a packaged resource must be materialized as a physical file for an external library, extract it into cache or temp using a versioned/hashed name, verify its content, and manage lifecycle cleanup.

### 5.3. Resource path, filesystem path, and URI

Three concepts can look alike yet follow different contracts:

- Filesystem paths are interpreted by the file system.
- Resource paths are interpreted by a package manager or runtime resource loader.
- URIs identify resources by scheme, such as https:, file:, or custom schemes.

Do not convert arbitrarily between them via string concatenation. Use appropriate APIs to open or convert when supported by the runtime.

### 5.4. Versioned resources

Resources can change between application versions. If a cache stores extracted copies, attach a version, hash, or revision to avoid serving stale content after an application update.

A common strategy:

1. Identify resource ID and version.
2. Check the corresponding cache.
3. If missing or hash mismatches, extract the new copy to a temporary file.
4. Verify the content.
5. Move the new copy into the official cache location.
6. Clean up older versions once no longer in use.

## 6. Joining and normalizing paths

### 6.1. Use path APIs instead of arbitrary string concatenation

Paths have specific separator, root, drive, encoding, and normalization rules. Do not construct paths by manually inserting separators everywhere.

~~~text
Wrong conceptually:
  full = base + "/" + child

Better:
  full = path_join(base, child)
~~~

Path APIs handle separators and cases where base already ends with a separator. However, path join does not automatically verify whether child remains inside base.

### 6.2. Normalization does not equal security validation

Path normalization can remove dot segments or resolve certain parent-directory segments, yet does not solve every issue:

- Symbolic links can point outside the intended directory.
- Mount points can alter where a path leads.
- Files can be replaced after the check step.
- Case sensitivity and Unicode normalization differ across file systems.
- Relative paths may be resolved against a changing CWD.

If an application must confine access within a root directory, validate using OS security mechanisms, preferably based on handles and root-confined open operations rather than string comparison alone.

### 6.3. Path traversal

**Path traversal** occurs when input data contains path segments causing a program to access outside the intended directory, such as dot-dot segments or variants resolved equivalently by the system.

If filenames are supplied by users, never join them directly into a storage directory. Instead:

- Use IDs or mapped names rather than accepting arbitrary paths.
- Restrict allowed characters and components.
- Use root-safe resolution/open APIs.
- Guard against symlinks and races per platform.
- Do not rely solely on pre-open string checks.

### 6.4. Case sensitivity, separators, and Unicode

Some file systems are case-sensitive, others are case-insensitive. Path separators also differ across environments. Names with Unicode characters can have visually equivalent representations with different byte sequences.

Cross-platform applications should use path APIs and never assume simple string comparisons always reflect file identity.

## 7. Cleanup on normal program termination

### 7.1. What is cleanup?

**Cleanup** is the process of closing handles, flushing necessary data, deleting intermediate files, unregistering events, and releasing resources when work or the program finishes.

A conceptual sequence:

~~~text
Stop accepting new work
        │
        ▼
Wait for or cancel running work
        │
        ▼
Complete/flush data to keep
        │
        ▼
Close streams and handles
        │
        ▼
Delete session-owned temp files/directories
        │
        ▼
Record exit status
~~~

Actual ordering depends on resource relationships. For instance, file handles must be closed before deleting files on some systems, or workers must finish before cleaning up directories they use.

### 7.2. Scope-based cleanup

Do not defer all cleanup operations to a single handler running at process exit. Resources should be reclaimed at the end of their tightest scope:

- Temporary buffers: right after processing data.
- Intermediate files: right after final outputs are produced and verified.
- Session directories: once all child tasks finish.
- Connections: when no further work needs them.
- Cache files: per eviction policy, not necessarily on program exit.

Scope-based cleanup minimizes held resource footprint and makes ownership clear.

### 7.3. Scope guards, finally, and defer

Runtimes or languages often provide mechanisms guaranteeing cleanup on scope exit:

~~~text
create_temp_file()
register_cleanup(delete_temp_file)

perform_work()

on scope exit:
  close_handle()
  delete_temp_file()
~~~

Mechanism names may be RAII, destructors, finally, defer, or cleanup guards. The shared idea is binding resources to an ownership scope so cleanup runs on both success and error paths.

### 7.4. Cleanup order depends on dependencies

If a worker is writing to a file, you cannot clean up the file before the worker stops or finishes. If a stream wrapper depends on an underlying handle, close wrappers in the API-defined order. When multiple resources depend on one another, cleanup usually runs in reverse creation order.

## 8. Cleanup on abnormal program termination

### 8.1. Exit hooks are not absolute guarantees

Normal-exit cleanup handlers may fail to run when:

- The process is forcefully killed.
- Power fails or the OS halts abruptly.
- The runtime hits a fatal error.
- The process crashes or is terminated by a container supervisor.
- The user powers off or the system reboots.

Therefore, never rely on exit hooks as the sole mechanism for deleting temporary files or keeping data consistent.

### 8.2. Designing to tolerate leftover files

A resilient system expects temporary files can remain after a crash:

- Create a dedicated directory per session/process.
- Record owner ID, timestamp, data type, and version in metadata where needed.
- Use names under an application-specific namespace.
- Implement a stale-file cleanup policy on subsequent startup.
- Never delete files merely because their names look temporary.
- Ensure cleanup never impacts active sessions.

### 8.3. Cleaning up stale files on startup

An application can inspect its own temporary directory at startup:

1. Find session directories belonging to the application namespace.
2. Check age, owner markers, and session status.
3. Verify no valid active process/session is using them.
4. Clean up only sessions confirmed to be stale.
5. Log cleanup counts and outcomes.

Relying solely on a PID in a filename may be insufficient because PIDs can be reused. You may need process start time, lock files, leases, random session IDs, or other metadata to verify ownership.

### 8.4. Do not delete directories currently in use

If multiple instances run concurrently, one instance might be actively using files that another treats as old. Cleanup must distinguish ownership and active status.

A straightforward approach is for each run to create its own directory with a unique ID and delete only its own session directory on exit. Background cleanup handles old directories only with solid evidence that the owning session ended.

## 9. Deleting temporary files and directories properly

### 9.1. File deletion does not always succeed

Deletion can fail because:

- Handles remain open or the file is in use per OS policy.
- Delete permission is missing on the file or parent directory.
- The file was already deleted by another component.
- The path no longer exists or was replaced.
- The storage device failed or went offline.

Cleanup should produce clear outcomes and log enough context for investigation.

### 9.2. Recursive directory deletion must bound scope

When deleting an entire session directory, delete only the root created and owned by that session. Never feed an externally controlled path into recursive deletion without validation.

If the directory tree contains symbolic links, know whether the API deletes the link or follows it. Safe cleanup must never follow symlinks outside the owned directory tree.

### 9.3. Bounded retries

Some systems may temporarily deny file deletion while handles close or antivirus/indexers scan the file. Retrying with backoff and a retry limit can help, but never loop infinitely or mask permanent permission errors.

### 9.4. Secure deletion is not guaranteed by unlink

Deleting a file entry typically only removes the name from the file system or marks blocks reusable. Data may persist in journals, snapshots, backups, copy-on-write layers, SSD remapping, or other copies.

When protecting sensitive data, minimize sensitive data written to disk, use encryption with proper key management, and enforce retention policies. Never promise that overwriting or deleting a file once physically erases all copies.

## 10. Writing to a temporary file then replacing the main file

### 10.1. Why not write directly to the main file?

If a program overwrites a critical configuration or data file and crashes mid-way, the file may become truncated or hold partially written content.

A safer pattern is writing to a temporary file, verifying, and replacing the main file via an appropriate rename/replace operation:

~~~text
Create temp file next to target file
          │
          ▼
Write complete new content
          │
          ▼
Flush / sync as required
          │
          ▼
Close and verify temp file
          │
          ▼
Rename/replace temp to main file
          │
          ▼
Clean up remnants on failure
~~~

### 10.2. Why place temp on the same file system?

Rename is atomic under certain conditions when source and destination reside on the same file system and use supporting APIs. If the temp file sits on another volume, an atomic rename may be impossible; the system may have to copy and delete.

Therefore, when atomic replacement is required, create the temporary file in the same directory or at least the same file system as the target file.

### 10.3. Atomicity and durability are two distinct guarantees

- **Atomicity:** observers see the filename pointing to either the old copy or the new copy, without partial replacement states per rename contract.
- **Durability:** data and filename changes survive crashes/power loss per storage system guarantees.

Atomic rename does not automatically guarantee data is durable. When high durability is needed, sync file contents and directory metadata per OS/file system APIs.

### 10.4. Multiple concurrent writers

If two processes concurrently build new versions and replace the same file, the later writer can overwrite the earlier writer's result. Atomic replace prevents torn file states yet does not resolve business conflicts.

To prevent lost updates, use locks, version checks, metadata compare-and-swap, transactions, or controlled write protocols.

## 11. Paths and deployment environments

### 11.1. Running from terminal, service, container, and test runner

Applications can be launched from diverse environments:

- Terminals with user-chosen CWDs.
- Service managers with dedicated working directories.
- Containers with isolated file system namespaces and mounts.
- Test runners using dedicated temporary directories.
- Desktop apps launched from shortcuts.

Relative paths based on CWD can thus vary across environments. Bundled resources should be located via application/resource root APIs, whereas user-generated data belongs in appropriate user data/cache/temp directories.

### 11.2. Environment variables

Some environments use environment variables to point to temp, home, or data locations. They are useful for configuration, though check whether runtime APIs apply precedence rules and validation.

Never blindly trust path values from the environment when running with untrusted inputs. Check permissions, path types, and bounds before use.

### 11.3. Containers and sandboxes

In containers or sandboxes:

- Temp directories may reside on ephemeral file systems or separate mounts.
- Space may be capped by quotas.
- Data may vanish when containers are replaced.
- Some host paths are invisible from inside.
- Access rights may be restricted by namespaces or policies.

Applications should treat directories provided by the runtime/container as a contract, never assuming arbitrary write access everywhere.

## 12. Temporary files and protecting sensitive data

### 12.1. Minimize sensitive data on disk

For short-lived processing, consider memory buffers or streams instead of creating files. Still, data in RAM can also be swapped, dumped, or included in crash reports depending on the environment.

If writing to disk is unavoidable:

- Restrict read permissions.
- Store only necessary data.
- Delete promptly once no longer needed.
- Avoid putting secrets in filenames or logs.
- Consider encrypting before storing.
- Manage encryption keys separately from data files.

### 12.2. Temporary files may be backed up or snapshotted

Do not assume temp directories are excluded from backups, snapshots, or collection. Policies of the OS, container platform, or administrative tools vary.

If sensitive data carries retention rules, examine the entire data path: temp, cache, logs, backups, snapshots, crash dumps, and copies in other systems.

### 12.3. Cleanup and privacy

Prompt cleanup shortens the window data persists, yet does not guarantee every copy has disappeared. For policy-driven data erasure, design storage and encryption appropriately rather than relying solely on delete calls.

## 13. Comprehensive example: downloading and installing a resource

Suppose an application downloads a resource package, verifies integrity, and replaces the current cached version:

~~~text
cache_root = get_user_cache_directory()
temp_root = get_temp_directory()

session_dir = create_private_session_dir(temp_root)
download_file = create_exclusive_temp_file(session_dir)

try:
    download_data(download_file)
    flush_and_close(download_file)

    if hash(download_file) mismatches:
        raise_error

    staged_file = create_temp_file_next_to(cache_root)
    copy_and_verify(download_file, staged_file)

    sync_if_required(staged_file)
    atomic_replace(staged_file, cache_file)

finally:
    close_open_handles()
    delete_session_dir(session_dir)
~~~

This pseudocode outlines the workflow. In production, check errors at every step, ensure the staged temp file next to cache resides on the same file system as the target when atomic replace is needed, and use platform path-safety APIs.

### 13.1. What if the program crashes mid-download?

The session directory may remain. Subsequent runs can identify it as stale via owner markers and age, then clean it up once confident no active session owns it.

### 13.2. What if the hash mismatches?

Do not promote the file into official cache. Delete or quarantine the temporary file, log the error, and optionally retry download within bounded policies.

### 13.3. What if atomic replace fails?

Preserve the old cache copy if possible, log the error, clean up the staged file safely, and do not report update success. Never delete the old copy before the new copy is verified and successfully swapped in.

## 14. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Hardcode temp directory | Lacks permission or doesn't exist in other environments | Use API to retrieve temp directory |
| Pick name then check existence before create | Race condition / TOCTOU | Use exclusive creation API |
| Store user data in temp | Data may be purged by system cleanup | Use user data directory |
| Use relative paths without defining base | Finds wrong file when CWD changes | Choose an explicit base directory |
| Assume packaged resource is a physical file | File-open API fails to read resource | Use resource loader/stream API |
| Write to installation directory | Permission errors or data loss on updates | Use data/cache/temp directories |
| Clean up only in exit hooks | Leftover files after crash or kill | Startup cleanup with ownership/age checks |
| Delete entire shared temp directory | Deletes another process's data | Clean only owned namespace/session directory |
| Rely solely on PID to identify stale sessions | PIDs can be reused | Use session IDs and additional metadata |
| Join paths from untrusted input | Path traversal or escaping root | Path APIs and root-safe open operations |
| Rename across filesystems expecting atomicity | Copy/delete or failure | Create temp on the same filesystem as target |
| Confuse atomic replace with durability | Data loss after crash/power loss | Sync data and metadata as required |
| Ignore flush/close errors | Miss deferred write errors | Check completion of every step |
| Multiple instances writing same cache uncoordinated | Lost updates or old overwriting new | Locks / version checks / transactions |
| Treat delete as secure erase | Data may remain in snapshots/backups/SSDs | Minimize storage, encrypt, manage retention |

## 15. Checklist for managing temporary files and resource paths

1. **Classify the data.** Temporary, cache, user data, configuration, or packaged resource?
2. **Choose the base directory.** Temp, user data, cache, application/resource root, or CWD?
3. **Define ownership.** Which component creates, uses, closes, and deletes the file?
4. **Create safely.** Use exclusive creation APIs, least-privilege permissions, and unique names.
5. **Bound scope.** Give each session a dedicated directory; never clean up outside owned scope.
6. **Use path APIs.** Do not concatenate strings arbitrarily or trust input paths.
7. **Manage state.** Handle partial writes, flush, close, and errors.
8. **Clean up by scope.** Reclaim files immediately when done rather than waiting for process exit.
9. **Tolerate crashes.** Identify and clean up stale files on subsequent startup.
10. **Control multiple instances.** Do not delete or overwrite another session's files.
11. **Meet security requirements.** Limit sensitive data, permissions, retention, and backups.
12. **Distinguish atomicity from durability.** Use appropriate sync mechanisms if data must survive failures.

## 16. Self-check questions

**Question 1.** How do temporary files differ from caches?

**Answer:** Temporary files usually serve a single short-lived operation or session; caches retain regenerable data to accelerate work and can persist longer under eviction policies.

**Question 2.** Why should you use the runtime/OS API to obtain the temp directory?

**Answer:** Because the right location depends on environment, account, permissions, containers, and administrative policy; hardcoded paths may not exist or be writable.

**Question 3.** Why shouldn't you check that a name does not exist before creating a file?

**Answer:** Another process can create or swap the entry between the two steps. Exclusive creation in a single operation avoids TOCTOU race conditions.

**Question 4.** What are relative paths typically resolved against?

**Answer:** Usually the current working directory, unless the API or application explicitly selects another base directory.

**Question 5.** Is a packaged resource necessarily a file system path?

**Answer:** No. Resources can reside inside archives or binaries and only be accessible via resource IDs, streams, or package/runtime APIs.

**Question 6.** Why aren't cleanup hooks enough to guarantee temporary files are always deleted?

**Answer:** Hooks may not run when a process is killed, crashes, the OS halts, or power fails. Startup identification and cleanup of leftover files is needed.

**Question 7.** Why should each session have its own temporary directory?

**Answer:** To clarify ownership, avoid name collisions, scope cleanup accurately, and avoid deleting another process's data by mistake.

**Question 8.** Does renaming a temporary file over the main file always guarantee durability?

**Answer:** No. Rename atomicity and crash/power-loss durability are distinct guarantees; syncing contents and metadata may be required per platform.

**Question 9.** Why isn't a PID sufficient to verify a file belongs to a living process?

**Answer:** PIDs can be reused by the operating system after a process exits. Session IDs, start times, leases, or other verification metadata are needed.

**Question 10.** Does deleting a file guarantee sensitive data disappears physically?

**Answer:** No. Data may persist in journals, snapshots, backups, copy-on-write layers, or SSD-managed storage blocks. Minimize persistence, encrypt, and apply proper retention.

## 17. Summary

Temporary files serve intermediate data with bounded lifecycles; caches hold regenerable data; user data and packaged resources require separate locations and policies. Choose directories via environment-appropriate APIs, create files using exclusive operations, restrict permissions, and tie every file to a clear owner/session.

Relative paths need a defined base directory; the CWD can change based on launch method. Resource paths may be IDs or streams inside packages rather than physical files. Use path/resource APIs instead of naive string concatenation and string checks.

Cleanup should happen as soon as resources leave scope and be ensured along normal exit paths via scope-management mechanisms. Because crashes or kills can bypass cleanup hooks, applications need safe startup stale-file cleanup policies. When writing replacement files, distinguish atomicity from durability; when handling sensitive data, never mistake delete for secure erase. This forms the foundation for managing temporary files, resource paths, and cleanup in program and software runtimes in general.
