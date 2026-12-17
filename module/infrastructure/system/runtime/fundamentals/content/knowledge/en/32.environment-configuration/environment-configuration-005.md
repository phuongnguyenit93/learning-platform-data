# Working Directory, Temporary Directory, and Resource Search Paths

A program may run fine on a development machine yet fail to find configuration files, templates, certificates, or data when launched by a service manager, container, or from another directory. A common cause is relying on relative paths without explicitly defining a root directory. Similarly, a task may write temporary files successfully on a personal machine yet fail in a deployment environment because the temporary directory does not exist, lacks write permissions, or has exhausted its quota.

Runtimes use several types of paths for different purposes: **working directory** defines the context for relative paths; **temporary directory** holds short-lived intermediate data; **resource search path** specifies where to look for modules, libraries, configurations, or resources. Failing to distinguish these concepts makes programs brittle and dependent on launch method, search order, or an accidental machine filesystem layout.

Within the **RUNTIME_FUNDAMENTALS** module, this lesson explains environment configuration at the level of programs and software in general, independently of any specific programming language. Specific APIs and path rules vary across operating systems, runtimes, and deployment environments; the principles regarding context, permissions, search order, and lifecycles apply broadly.

## 1. Paths in the runtime

### 1.1. What is a path?

A **path** is a way to identify the location of a file, directory, or resource within a namespace. A path can:

- Point to a file or directory on a filesystem.
- Point to a resource inside a package or archive.
- Point to a module within a runtime loader.
- Point to a resource provided via a virtual filesystem.
- Be a logical address mapped by an application to another data source.

Not every resource path is a filesystem path. A runtime may locate classes, modules, plugins, or resources inside packages, archives, caches, or custom providers.

### 1.2. Absolute paths and relative paths

- An **absolute path** identifies a location from a root defined by the system or namespace.
- A **relative path** is interpreted relative to a current context, typically the working directory or an application-chosen base path.

Conceptual example:

~~~text
Working directory:
  /srv/app

Relative path:
  config/settings.json

Resolved path:
  /srv/app/config/settings.json
~~~

The result is only correct if the base path truly is /srv/app. If the process is launched from /tmp, the same relative path points to a different location.

### 1.3. Paths are not durable resource identifiers

A path can change when:

- An application is installed in a different directory.
- A container mounts a volume at a different location.
- Symlinks change.
- The current working directory changes.
- A package is updated or re-extracted.
- A resource moves to a different provider.

If long-term identification is needed, use IDs, URIs, or stable metadata suited to the system rather than persisting a machine-dependent absolute path.

### 1.4. Paths have platform-specific semantics

Operating systems can differ on:

- Directory separators.
- Root and drive rules.
- Case sensitivity.
- Valid characters in names.
- Unicode normalization and encoding.
- Symlinks, junctions, or mount points.
- Access permissions and rename/delete semantics.

Do not construct paths using arbitrary string concatenation. Use the runtime or platform path API to join, normalize, and inspect paths.

## 2. Working directory

### 2.1. What is the working directory?

The **current working directory (CWD)** is the current directory that a process uses as the base when interpreting many relative filesystem API paths.

If an application opens a file using a relative path, the path is normally resolved from the process's CWD at the time of the operation, unless the application or API specifies a different base.

### 2.2. CWD is typically inherited at launch

When a process is created, it usually starts with a working directory passed in or inherited from the launch environment according to OS mechanisms.

Launch sources can include:

- Terminal or shell.
- IDE or debugger.
- Service manager.
- Scheduler.
- Container entrypoint.
- Test runner.
- A parent process spawning a subprocess.

Two ways of launching the same executable can have different CWDs. Therefore, a program must never assume CWD is always the directory containing the executable.

### 2.3. CWD differs from executable directory

These are distinct concepts:

| Concept | Meaning |
|---|---|
| Working directory | Default base for many relative filesystem paths |
| Executable directory | Directory containing the executable file on the filesystem |
| Application/resource root | Directory or provider chosen by the application as its resource base |
| Source directory | Directory of source code in a development environment |
| User data directory | Location storing user/application-specific data |

There is no universal rule that these directories must match. In deployments, the executable may reside in a read-only directory, data on a separate volume, and CWD in a separate operational directory.

### 2.4. CWD can change

Some runtimes or OSes allow a process to change its CWD. If one thread changes CWD while another thread opens a file using a relative path, the outcome becomes timing-dependent and creates a race.

In multithreaded applications, the safe approach is usually setting CWD once at startup and keeping it stable, or avoiding CWD dependence by resolving paths from explicit base paths.

### 2.5. Subprocesses and working directory

When spawning a subprocess, the parent process can choose a working directory for the child. If unspecified, the child typically inherits the parent's CWD according to platform mechanics.

A command that works in a terminal can fail when invoked from a service because the subprocess inherits a different CWD. Set the working directory explicitly when launching tools or helpers that rely on relative paths.

### 2.6. CWD should not be an implicit configuration

If an application depends on a specific directory, put the base path into configuration or determine it via an explicit rule. Do not rely on operators always launching from the exact right directory.

## 3. Designing base paths for an application

### 3.1. Choose explicit roots

An application should define the roots it needs:

- Application root: holds immutable deployment components.
- Resource root: holds templates, schemas, models, or assets.
- Config root: where configuration is read.
- Data root: where persistent data is stored.
- Temp root: where temporary data is stored.
- Log root: where logs are stored if the application manages log files.

They do not all have to be subdirectories of the executable. In container or service environments, they may be mounted from separate volumes.

### 3.2. Resolve once at startup

A useful pattern is reading base path configuration, checking permissions, and resolving to absolute paths during startup. Subsequent components use the resolved paths instead of resolving relative paths against CWD everywhere.

~~~text
Startup
  |
  +-- read environment/config
  +-- determine resource root
  +-- determine data root
  +-- determine temp root
  +-- check permissions and availability
  |
  v
Immutable path configuration
  |
  v
Runtime services
~~~

This ensures all modules share one rule and prevents unexpected CWD changes from breaking things.

### 3.3. Do not hard-code development machine paths

Paths like specific user directories, development drives, or repository checkouts should not be assumed to exist in production.

Put variable paths into deployment configuration, environment variables, or appropriate platform APIs. Defaults should be safe and documented.

### 3.4. Distinguish read-only and writable directories

Some deployment directories should be read-only:

- Executables and libraries.
- Immutable resources.
- Released templates/schemas.

Locations requiring writes should be configured separately:

- User data.
- Caches.
- Temporary files.
- Logs.
- Runtime state.

Do not attempt to write into the installation directory if the deployment environment denies permission or requires that directory to remain immutable for integrity.

### 3.5. Path configuration can be layered/inherited

Environment variables, command-line arguments, config files, or host APIs can supply base paths. Define precedence among sources and how conflicting values are handled.

An example policy:

1. Command-line override explicitly provided for operations.
2. Deployment environment variable.
3. Explicitly specified config file.
4. Safe application default.

This is only an example; the application must publish its actual precedence and avoid silent overrides across sources.

## 4. Temporary directory

### 4.1. What is a temporary directory?

A **temporary directory** holds short-lived intermediate data, such as:

- In-progress uploads.
- Files extracted prior to inspection.
- Intermediate outputs.
- Regenerable caches.
- Socket files or temporary IPC artifacts.
- Files used for atomic replacement.
- Temporary data during export/import operations.

A temporary directory is not inherently durable storage.

### 4.2. Sources for determining temp directory

The temp path can come from:

- An OS API providing the temporary directory.
- Environment variables.
- Runtime configuration.
- An application-specific temporary directory.
- An ephemeral volume mounted by a container.

Applications should use platform-recommended mechanisms or explicit deployment configuration rather than guessing a fixed path.

### 4.3. Temp directory may not exist or be writable

Before using it, verify:

- Does the directory exist?
- Does the process have permission to create files?
- Is the filesystem read-only?
- Is there sufficient quota?
- Are there file size or inode limits?
- Is the volume wiped when the instance is replaced?

Creating the directory on demand can help, but permissions and concurrent initialization by multiple processes must be handled.

### 4.4. Temp data can be deleted

The temp directory can be cleaned up by:

- The application.
- An OS cleanup service.
- The container runtime.
- Host reboots or ephemeral volume replacements.
- Periodic system jobs.

Never assume temporary files survive across restarts or remain intact until the next run.

### 4.5. Temp file lifecycle

~~~text
Create unique temp file
        |
        v
Write intermediate data
        |
        v
Flush/close as required
        |
        v
Consume or atomically publish
        |
        v
Delete temporary artifact
~~~

If a process crashes mid-step, temporary files may be left behind. The application needs rules to identify and clean up stale files without accidentally deleting active files belonging to other processes.

### 4.6. Temp filenames must avoid collisions

Do not use a fixed filename across requests or rely solely on low-resolution timestamps. Multiple processes can create files concurrently and overwrite one another.

Use secure platform temp-file APIs or unpredictable names combined with exclusive create operations. Do not follow a non-atomic check-then-create pattern.

### 4.7. Permissions and sensitive data

Temp files may contain uploads, tokens, personal data, or decrypted contents. Ensure:

- Access permissions restricted by user/process.
- Sensitive files are not placed in insecure shared temp directories.
- Predictable names are avoided if pre-creation squatting is a risk.
- Secrets are not put in path names or logs.
- Data is deleted or expired per retention policies.
- Encryption is considered when data and the threat model require it.

Deleting a file does not always guarantee physical erasure from storage media; understand filesystem, snapshot, and storage layer semantics.

### 4.8. Temp quota and disk pressure

The temp directory may reside on a separate filesystem or share a partition with other data. Large uploads or intermediate files can fill the volume, exhaust inodes, or exceed quotas.

Set:

- Per-file size limits.
- Total temp quota per process/tenant.
- Concurrent file limits.
- TTL or cleanup policies.
- Backpressure when space runs low.
- Metrics tracking bytes and inodes.

### 4.9. Atomic file replacement

A common pattern writes to a temp file on the same filesystem, flushes per durability requirements, and renames/replaces to the target name per platform semantics. This reduces the chance of readers seeing a partially written target file.

However, atomic rename does not automatically mean data is durable across power loss. Durability may require flushing both file data and directory metadata per OS/filesystem contracts.

## 5. Resource search paths

### 5.1. What is a search path?

A **resource search path** is an ordered list of locations or providers that a runtime/application checks sequentially to locate a resource by name or identifier.

Resources can be:

- Shared libraries.
- Plugins or modules.
- Configuration files.
- Templates, schemas, or locale data.
- Models or assets.
- Executables/helper tools.
- Runtime packages or class/module resources.

### 5.2. Search paths are ordered

If multiple locations contain the same resource name, search order decides which resource is selected.

~~~text
Lookup "settings.json"
        |
        v
1. Application config directory
        |
        v
2. Deployment override directory
        |
        v
3. Packaged default resources
        |
        v
Return first matching resource
~~~

This is an example policy. A specific runtime might use a different order or merge multiple sources.

### 5.3. Precedence must be documented

If a config override is searched before packaged defaults, operators can customize configuration without rebuilding. However, if an untrusted directory precedes an application directory, an attacker can place a same-named file to replace the real resource.

Search order is part of behavior and the security boundary; never leave it as an accidental byproduct of the environment.

### 5.4. Resource paths differ from library paths

A shared library loader may use a different search path than the application's resource loader. Executable search paths, plugin paths, config paths, and data paths can also be independent.

Do not assume a single environment variable or single directory controls every type of resource.

### 5.5. First-match and merge semantics

A resolver can:

- Pick the first matching file.
- Merge multiple files in order.
- Overlay configuration by environment.
- Search packages/archives and fall back to the filesystem.
- Consult a cache before reading the source.

You must know the exact semantics. Being in the search path does not tell you whether a resource is selected outright or merged.

### 5.6. Duplicate resources and shadowing

If two directories share the same resource name, one resource can shadow the other. This can be an intentional override feature or a configuration/security bug.

Diagnostics should log the resource identity and the actual resolved source, not merely the logical name.

## 6. Search paths per component type

### 6.1. Executable search path

When an application invokes another program by name rather than absolute path, the system may search for the executable via the environment search path. If the search path order or contents change, a different executable can be run.

For sensitive operations, specify trusted executables via configured and verified paths, and pass arguments separately rather than assembling unsafe command strings.

### 6.2. Shared library search path

Dynamic loaders locate shared libraries according to OS rules, binary metadata, loader configuration, and environment. Search order varies across platforms.

Do not rely on a single generic environment variable across all OSes. Consult the target loader's contract and verify which libraries are actually loaded.

### 6.3. Plugin/module search path

A plugin manager may scan one or more directories. Each plugin should be verified for:

- Origin and integrity.
- Format and architecture.
- ABI/API version.
- Dependency closure.
- Capabilities and permissions.
- Initialization/unload rules.

Do not automatically load every file with a matching extension in a directory writable by untrusted users.

### 6.4. Configuration search path

Configuration can come from command lines, environments, files, secret providers, or remote config services. Define precedence, merge behavior, and validation.

A missing configuration can be a startup error if required, or fall back to a default if optional. Never silently use a default when doing so alters security or business semantics.

### 6.5. Resource/package search

Resources can be packaged in archives or embedded in binaries. In that case, logical resource names are mapped by the runtime to package entries rather than filesystem paths.

This makes artifacts more self-contained, though versions, missing entries, integrity, and resource sizes still require handling.

## 7. Path normalization and verification

### 7.1. Join paths using proper APIs

Path separators and root semantics differ across platforms. Use path APIs to join components instead of concatenating strings with arbitrary separators.

### 7.2. Normalize and canonicalize

- **Normalize** generally standardizes path representation, such as resolving separators or current/parent directory segments.
- **Canonicalize/resolve** determines the actual path across symlinks, mounts, or the filesystem.

The two operations are not always equivalent. A normalized string does not guarantee the final file destination if symlinks or mount points exist.

### 7.3. Current and parent directory components

Paths can contain components denoting the current or parent directory. When combining user-supplied paths with a base directory, prevent escaping the allowed region if business rules restrict directories.

Simply stripping traversal strings with naive string replacement is unsafe because of encodings, alternative separators, symlinks, and races.

### 7.4. Symlinks and path traversal

A path that looks nested beneath an allowed directory as a string can point outside via a symlink. When enforcing containment within a trusted root, validate according to filesystem semantics and avoid races between checking and opening.

APIs that open files relative to a directory handle or platform no-follow/sandbox features can reduce risk, provided their contracts are followed properly.

### 7.5. TOCTOU

**Time-of-check to time-of-use (TOCTOU)** occurs when a program checks a path or permission before opening a file, and filesystem state changes in between.

~~~text
Check: path points to a safe file
          |
          v
Attacker swaps symlink or entry
          |
          v
Use: opens a different file
~~~

When protection is needed, combine checking and opening in an appropriate API/transaction, or verify handle identity after opening.

### 7.6. Case sensitivity and Unicode

Two path names differing only in letter case may refer to the same file on one filesystem yet two different files on another. Unicode can also have multiple visually equivalent representations with different byte sequences.

Do not use naive string comparisons to conclude whether two paths always refer to the same or different resources across platforms.

### 7.7. Path encoding

Filenames can contain non-ASCII characters. OS/runtime APIs may use Unicode strings or platform byte sequences. Use proper encodings and avoid lossy conversions when receiving paths from configs or the network.

## 8. Environment variables and path configuration

### 8.1. Environment as process input

Environment variables are name/value pairs supplied to a process at launch or via runtime mechanisms. They are commonly used to pass:

- Working directory or base path.
- Temporary directory.
- Resource/plugin paths.
- Runtime mode.
- Endpoints and timeouts.
- Locale or timezone.
- Feature flags.

The environment is a configuration source, not a secure secret store by default. Values can be inherited, logged, or exposed through diagnostics without care.

### 8.2. Precedence and validation

Applications must define source precedence and validate values:

- Is the path properly formatted?
- Does it exist or can it be created?
- Does the process have necessary permissions?
- Is it within an allowed root?
- Is the filesystem read-only?
- Does it point to an untrusted location?

If a required value is invalid, report a clear error at startup rather than continuing with an unintended default path.

### 8.3. Environment inheritance

Subprocesses typically inherit the environment from the parent process. A misconfigured path variable in a service manager or shell can propagate to all child processes.

When spawning subprocesses, construct a minimal environment, strip unneeded variables, or set critical variables explicitly.

### 8.4. Do not store secrets in paths

Paths should identify locations. Do not embed passwords, access tokens, or secrets in directory names, query strings, or log paths. Secrets should come from a secret manager or appropriate security mechanism.

## 9. Working directories across deployment environments

### 9.1. Terminal

When launched from a terminal, CWD is normally the shell's current directory. Changing directories before running can alter relative paths.

### 9.2. IDE and test runner

IDEs can configure separate working directories per run configuration. Tests run from an IDE may locate resources while CI runs fail because CWD differs.

Tests should explicitly set working directories or use resource fixtures with deterministic base paths.

### 9.3. Service manager

A service manager can set its own working directory, environment, and permissions. Services do not necessarily run from the installation directory. An application running under a service account may also lack permissions to read user directories.

### 9.4. Container

A container image can define a default working directory, yet orchestrators, entrypoints, or runtime overrides can change it. Container filesystems can also be read-only except for mounted volumes.

Container temp directories may sit on ephemeral storage and be wiped when the container is replaced.

### 9.5. Scheduled job

Schedulers may launch jobs with minimal CWD and environments. A job succeeding when run manually by an operator does not prove the scheduler provides the same context.

### 9.6. Subprocess

The parent process must specify:

- Executable path.
- Working directory.
- Environment.
- User/permissions.
- Timeout and cancellation.
- How stdout/stderr are captured.

Omitting any of these can cause the subprocess to locate the wrong files or lack access rights.

## 10. Resource paths and configuration precedence

### 10.1. A typical policy

An application may search for resources in this order:

1. Explicit override specified by an operator.
2. Environment/deployment-specific resource.
3. Resource packaged with the application.
4. Safe internal default.

This order must be documented and fit the threat model. Do not search an untrusted current directory ahead of application directories if resources can affect code or security policies.

### 10.2. Merge vs. replace

When multiple config files exist, specify whether subsequent files:

- Completely replace earlier files.
- Override only specified fields.
- Merge maps/lists per specific rules.
- Supplement new resources without overwriting.

Without clear rules, outcomes can depend on load order or implementation quirks.

### 10.3. Defaults can hide errors

If a required config file is missing yet the application silently uses defaults, the service may run with wrong endpoints, permissions, or policies. Defaults should only be used when designed and safe.

### 10.4. Recording effective configuration sources

Diagnostics should show whether a value came from the command line, environment, which file, or which default. You do not have to log entire values if secrets are involved; log sources and key names.

## 11. Security of working directories and search paths

### 11.1. Current-directory attacks

If an application searches CWD before trusted directories for executables, libraries, or configs, a same-named file placed in CWD can be picked instead. This is a risk whenever CWD can be controlled by other users or processes.

### 11.2. Search path injection

An attacker can prepend an untrusted directory to a search path so the runtime loads counterfeit modules or resources. Risk is especially high when resources are executables, libraries, plugins, or policy files.

### 11.3. Least privilege

A process should only hold write access to directories it needs to write. Directories containing executables and libraries should be protected from untrusted users if loaders search there.

### 11.4. Validate paths while avoiding TOCTOU

String prefix checks are insufficient to protect file boundaries. Account for symlinks, mounts, case semantics, and races. Prefer APIs that open relative to directory handles or filesystem sandboxes when supported by the platform.

### 11.5. Temporary file security

Temp files need unpredictable names, atomic creation, restricted permissions, and proper cleanup. Avoid predictable file naming patterns that allow attackers to pre-create files and trick the application into writing sensitive data into them.

### 11.6. Do not load arbitrary modules

Plugin paths or library search paths must be protected. Load modules only from authorized sources, verifying integrity, ABI/version, and required permissions. ABI compatibility does not prove a module is trustworthy.

## 12. Resource resolution and caching

### 12.1. Resource cache

Runtimes can cache resource lookup results to avoid repeated filesystem lookups or parsing. Caches must be tied to resource identity/version and define invalidation rules.

### 12.2. Path cache and CWD changes

If relative path resolution results are cached and CWD changes, cached paths may no longer reflect the new context. Good designs resolve relative paths against explicit bases and keep those bases stable.

### 12.3. File replacement

Resources can be updated while a process runs. The runtime needs rules:

- Use the old snapshot until the request finishes.
- Reload upon detecting a new version.
- Atomically replace and reopen files.
- Cache by version or content hash.

Do not assume an unchanged path guarantees unchanged file contents.

### 12.4. Open handles and paths

An open file handle generally references the underlying file object opened by the system, whereas a path is the name resolved at open time. If the file is renamed or replaced later, the path and handle may no longer point to the same object.

When identity guarantees are needed, track appropriate handles/metadata rather than comparing path strings alone.

## 13. Resource paths in packages and virtual filesystems

### 13.1. Packaged resources

Applications can embed templates, schemas, locales, or models inside packages/archives. The runtime looks up resources by logical name rather than necessarily by filesystem path.

### 13.2. URIs and providers

Resources can be supplied via URIs or providers:

- Package entry.
- Archive member.
- Embedded resource.
- Remote object store.
- Virtual filesystem.
- In-memory resource provider.

A unified API can abstract the actual source, but error handling must distinguish not found, permission denied, unavailable, and corrupt data.

### 13.3. Portability

Logical resource identifiers avoid dependence on separators or installation paths. However, providers must still define encoding, casing, versioning, and access rights.

### 13.4. Do not assume every resource is writable

Resources inside binaries or packages may be read-only. If the application needs to modify them, copy them to a data root or user data directory rather than writing back into the package.

## 14. Managing temp file lifecycles and intermediate data

### 14.1. Associate temp files with operations

A temp artifact should carry sufficient metadata to tie it to an operation or job, without containing secrets. This aids cleanup when jobs cancel or processes restart.

### 14.2. Cleanup on failure

Cleanup should execute on:

- Operation success.
- Operation failure.
- Timeout or cancellation.
- Client disconnection.
- Graceful process shutdown.

Forced termination may bypass cleanup. Therefore, a startup janitor or TTL is needed to handle stale files.

### 14.3. Do not delete files currently in use

The janitor must determine which files are truly stale. Use leases, locks, operation state, age thresholds, or per-instance directories. Relying solely on filenames or creation times can accidentally delete files from long-running jobs.

### 14.4. Atomic publish

For outputs where readers must not see incomplete data, write to a temp file then publish via rename/replace per filesystem contracts. Verify same-filesystem placement, overwrite semantics, and durability.

## 15. Diagnostics and observability

### 15.1. Record resolved paths

On file-not-found errors, logs should reveal:

- Logical resource name.
- Relevant base path/CWD.
- Applied search path.
- Actual selected provider or file, if any.
- Relevant runtime/user/container context.
- Specific OS error.

Do not log secrets or sensitive file contents.

### 15.2. Useful metrics

| Category | Metric or Information |
|---|---|
| Working directory | Effective CWD at startup |
| Resource resolution | Lookup count, misses, source/provider, duration |
| Temp storage | File count, bytes, quota, stale file count |
| File operations | Open failures, permission errors, handle count |
| Search path | Path entries, duplicate resources/shadowing |
| Cleanup | Success/failure, duration, stale artifacts removed |
| Deployment | Image/version, mounts, read-only filesystem state |

### 15.3. Do not rely on generic file-not-found logs

A not-found error can stem from wrong CWD, wrong search path, missing mount, case mismatch, permissions masked as not-found, or deleted resources. Logging the resolved context narrows down the cause.

### 15.4. Diagnosing cross-environment differences

Compare:

- Actual CWD.
- Relevant environment variables.
- User and permissions.
- Filesystem mounts.
- Search paths and order.
- Runtime/OS versions.
- Path casing and encoding.
- Temp quotas and cleanup policies.

Comparing effective configuration matters more than comparing source config files alone.

## 16. Comprehensive example: a report generation service

A service generates reports from templates, writes intermediate files, and delivers outputs to storage.

### 16.1. Path configuration

The service uses:

- A read-only application/resource root for reading templates.
- A config root for reading policies.
- A dedicated temp root for files being generated.
- A data/output provider for publishing final reports.

CWD is set explicitly in deployment and is not used as an implicit base for all resources.

### 16.2. Startup

Startup resolves base paths, verifies required templates, confirms the temp root is writable, and checks the output provider. If templates are missing, the service does not report READY for reporting capabilities.

### 16.3. Request processing

Each request creates a unique temp file inside the temp root. The service writes in chunks to bound memory, flushes as required, and publishes to the output provider.

### 16.4. When a request is canceled

The service closes handles and deletes the temp artifact. If cleanup fails, it logs the operation ID and marks it for janitor cleanup.

### 16.5. Deploying to containers

The image holds immutable templates; config is mounted separately; the temp volume has a quota; outputs are written to durable storage. Working directory can differ from executable directory and the service still runs properly because base paths are configured explicitly.

### 16.6. When a resource is shadowed

If an override directory contains a template with the same name, the resolver must apply published precedence and log the chosen source. Never let an accidental CWD decide which template is used.

## 17. Common design mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Assuming CWD is executable directory | Files not found when run via service/IDE | Choose explicit base paths |
| Using relative paths across modules | Each place resolves against different context | Resolve paths centrally at startup |
| Changing CWD with multiple active threads | Races in path resolution | Keep CWD stable or use absolute/base paths |
| Writing to installation directory | Permission denied or breaks immutability | Separate data/temp/log roots |
| Hard-coding temp paths | Non-portable and may not be writable | Use OS APIs or configuration |
| Using fixed temp filenames | Collisions and overwrites across requests | Create unique files atomically |
| Checking existence then creating | TOCTOU/race | Exclusive create |
| Storing long-lived data in temp | Data loss on restart/cleanup | Use persistent data storage |
| Temp directory lacking quotas/cleanup | Disk or inode exhaustion | Budgets, TTL, janitor, and metrics |
| Search path puts untrusted directory first | Resource/library hijacking | Trusted-order search paths |
| Assuming one path applies to all resources | Loaders and resource providers search differently | Configure each path type separately |
| Normalizing strings only to stop traversal | Symlinks and TOCTOU still remain | Use filesystem-aware validation |
| Not logging resolved resource source | Hard to detect shadowing | Log effective provider/path |
| Using defaults when required config is missing | Service runs with wrong policy | Fail startup explicitly |
| Janitor deletes files by age alone | Accidentally deletes active job files | Leases/operation state plus age threshold |

## 18. Workflow for configuring and verifying paths

1. **List path categories.** CWD, executable root, config, resource, data, temp, log, and plugin.
2. **Identify owners and purposes.** Is the path for reading, writing, or loading code?
3. **Select config sources.** OS API, command line, environment, config file, or host provider.
4. **Define precedence.** Which source overrides which, and how do they merge?
5. **Resolve base paths.** Produce clear absolute paths or logical resource identifiers.
6. **Validate.** Check existence, permissions, type, quotas, root boundaries, and integrity.
7. **Keep context stable.** Avoid mutating CWD while multiple tasks run.
8. **Design temp lifecycle.** Unique creation, permissions, quotas, cleanup, and recovery.
9. **Design search paths.** Trust order, first-match/merge semantics, and versioning.
10. **Check security.** Symlinks, traversal, TOCTOU, path injection, and module trust.
11. **Record diagnostics.** Log configuration sources and resolved resources.
12. **Test target deployment environments.** Services, containers, read-only filesystems, user permissions, and temp quotas.

## 19. Pre-deployment checklist

- Is the working directory explicitly set in every launch mode?
- Does the application confuse CWD with executable directory?
- Do modules share unified base paths?
- Are config/resource/data/temp/log roots separated?
- Which directories are read-only and which are writable?
- Does the temp directory exist, accept writes, and have sufficient quota?
- Are temp filenames generated uniquely and atomically?
- Are temp files cleaned up on success, error, and cancellation?
- Is there a mechanism to clean stale files after crashes?
- Are resource search path ordering and precedence published?
- Are there shadowing or path injection risks?
- Are symlinks, traversal, and TOCTOU checked?
- Are path encoding/casing tested on target OSes?
- Do subprocesses have explicit executable paths, CWD, and environments?
- Are container volumes and ephemeral storage used appropriately?
- Do diagnostics record effective paths/providers without exposing secrets?

## 20. Self-check questions

**Question 1.** What is the working directory?

**Answer:** It is the process's current directory used as the base for resolving many relative filesystem paths.

**Question 2.** Why is CWD not synonymous with the executable directory?

**Answer:** CWD is supplied by the launch environment and can be changed; the executable directory is where the executable file lives. The two do not have to match.

**Question 3.** Why can a relative path work on a dev machine yet fail in production?

**Answer:** IDEs, terminals, service managers, or containers may launch the process with different CWDs.

**Question 4.** Why should base paths be resolved explicitly at startup?

**Answer:** It establishes a stable context so modules do not depend on an accidental or mid-run changing CWD.

**Question 5.** What is the temporary directory for?

**Answer:** Holding short-lived intermediate data such as in-progress uploads, temporary outputs, or regenerable caches.

**Question 6.** Why shouldn't fixed temp filenames be used?

**Answer:** Multiple requests/processes can overwrite one another; unique files should be created via atomic operations.

**Question 7.** Why are temp files not durable storage?

**Answer:** OSes, containers, or cleanup jobs may wipe the temp directory; data can be lost across restarts or instance replacements.

**Question 8.** Why does resource search path order matter?

**Answer:** When multiple locations share a resource name, ordering decides which source is picked and can introduce shadowing.

**Question 9.** How do resource paths differ from library search paths?

**Answer:** They may be managed by different resolvers/loaders with distinct precedence and security policies.

**Question 10.** Is path normalization enough to prevent path traversal?

**Answer:** No. Symlinks, mount points, and TOCTOU can still lead an actual path outside the root even if the string is normalized.

**Question 11.** What is TOCTOU?

**Answer:** A race between checking a path/resource and using it, where state can change in between.

**Question 12.** Why record the resolved resource source?

**Answer:** To detect shadowed files, wrong search paths, or the environment supplying an unexpected resource.

**Question 13.** Why do containers need separate temp and data volume configurations?

**Answer:** Temp is typically ephemeral with separate quotas; data that must survive container replacements must reside on appropriate persistent storage.

**Question 14.** When should startup fail due to missing resources?

**Answer:** When the resource is a hard dependency required to fulfill functional or security contracts; never silently fall back to unsafe defaults.

## 21. Conceptual summary

The working directory provides the context for resolving relative paths; it is not implicitly the directory containing executables or resources. Applications should define clear base paths for config, resources, data, temp, and logs, resolve them under a stable policy, and validate permissions/availability before use.

The temporary directory is meant for short-lived intermediate data. Temp files need unique creation, proper permissions, quotas, cleanup, and post-crash stale-file recovery. Resource search paths have order and precedence; finding the same name in multiple locations can lead to shadowing or path injection from untrusted sources.

Paths must be handled according to filesystem and platform semantics. String normalization alone cannot solve symlinks, traversal, or TOCTOU. Diagnostics should record context and resolved resource sources, while deployments must verify CWD, environment, mounts, permissions, and quotas. This forms the foundation for managing working directories, temporary directories, and resource search paths in the runtime of programs and software in general.
