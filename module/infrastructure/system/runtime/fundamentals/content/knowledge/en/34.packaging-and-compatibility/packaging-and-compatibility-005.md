# Configuration Files, Data, and Permissions Required for Distribution

Software may run well on a development machine yet fail after being installed elsewhere. Often the root cause lies not in program logic but in what accompanies distribution: missing configuration files, placing data in unsuitable directories, missing dependent libraries, incorrect read/write permissions, or the process running under a different account than originally assumed.

When packaging and distributing, explicitly determine **which files belong to the program**, **which files are configuration**, **which files are data to preserve**, and **which components may read or write each area**. These groups have different lifecycles. Executables are typically updated with software versions; configuration may be tuned by administrators; user data must survive upgrades; logs and caches may be rotated or regenerated; and secrets must be provisioned via a separate security mechanism.

A well-designed distribution package describes the files to install, their locations, dependencies, execution account, least-privilege permissions, and upgrade/uninstall behavior. The runtime must use stable locations rather than relying on an accidental working directory or administrator/root privileges to operate normally.

This lesson belongs to the **Packaging and Compatibility** chapter of **RUNTIME_FUNDAMENTALS**: understanding the runtime of programs and software in general, not tied to a single programming language. The focus is organizing configuration files, data, dependencies, and access permissions so software can be installed, operated, upgraded, and uninstalled safely across environments.

## Learning Objectives

After this lesson, learners can:

1. Distinguish program files, configuration, user data, state, caches, logs, temporary files, and secrets.
2. Design installation and data directory layouts suited to each file type's lifecycle.
3. Identify files to package, files to create at install time, and files created at runtime.
4. Describe read, write, execute, and directory access permissions across operating systems.
5. Apply least privilege to installers, service accounts, and runtime processes.
6. Design default configs, sample files, overrides, and secret provisioning.
7. Manage schemas, migrations, backups, and data compatibility across versions.
8. Handle path resolution, working directories, symbolic links, and temporary directories.
9. Describe dependencies, runtime prerequisites, architecture, and ABI to declare in a package.
10. Design upgrade, rollback, uninstall, and retention policies.
11. Test packages in clean environments with realistic privileges.
12. Diagnose distribution failures caused by missing files, bad permissions, wrong paths, or missing dependencies.

## 1. File Groups with Different Lifecycles

A package may contain many files, yet not every file should be treated identically. Before choosing locations, classify them by purpose and lifecycle.

### 1.1. Program Files

Program files are components needed to install and execute the software:
- Executables or service binaries.
- Shared libraries and runtime modules.
- Default plugins.
- Immutable resources such as bundled templates, schemas, or data tables.
- Runtime support files.
- Manifest, version, and metadata files.
- Package-provided scripts or helpers.

These files are typically managed by the package manager or installer. Operating accounts usually only need read and execute access; only the installer/update process needs write access to the installation area.

### 1.2. Configuration Files

Configuration files describe how the software operates in an environment:
- Endpoints and ports.
- Timeouts, retries, and concurrency limits.
- Feature flags or policies.
- Resource paths.
- Locale/timezone policies.
- Log levels.
- TLS configuration or identity references.

Configuration may include developer-provided defaults and deployer-managed overrides. Configuration files installed by a package should not be treated as arbitrary runtime data rewritten on every startup.

### 1.3. User Data and Application Data

This is data that must persist across runs and typically across upgrades:
- User documents.
- Databases or embedded stores.
- Uploaded content.
- Saved jobs.
- Business-critical indices.
- Account or workspace data.
- User-created files.

Data's lifecycle is usually longer than a single executable version. Uninstalling the software does not imply permission to delete data by default.

### 1.4. Runtime State

Runtime state is data supporting current execution or resumability:
- PID files or lock files.
- Unix domain sockets or named pipe endpoints.
- Leases, checkpoints, and recovery markers.
- Internal queues or spools.
- Session state.
- Worker coordination files.
- Transient state preserved across restarts.

Some state can be deleted after a clean process stop; other state must be kept for crash recovery. Define this explicitly rather than wiping the entire state directory out of habit.

### 1.5. Cache, Logs, Temporary Files, and Secrets

**Cache** holds regenerable data: compiled artifact caches, download caches, parsed metadata caches, query result caches, thumbnails, or derived indices. The runtime must tolerate an empty or corrupted cache; cache should never be the sole store of business-critical data.

**Logs and diagnostic output** include application logs, audit events, traces, crash dumps, and profiling output. Logs need appropriate retention, rotation, quotas, and access permissions. Crash dumps may contain secrets or user data, so do not make them readable by arbitrary accounts by default.

**Temporary files** are needed only for a single operation or short duration: intermediate export files, buffer spills, incomplete downloads, or staging files prior to atomic rename. Temp files should live in a process-private directory with unpredictable names and restricted permissions; clean them up when operations fail and sweep stale leftovers after crashes.

**Secrets** include passwords, API tokens, private keys, client secrets, and database credentials. Secrets should never be packaged as shared values in binaries or sample configs. They must be supplied from a secret manager, OS credential store, protected file, or appropriate provisioning mechanism.

### 1.6. Classification and Lifecycle Table

| Group | Examples | Who usually writes? | Kept across upgrades? |
| --- | --- | --- | --- |
| Program files | Binaries, libraries, immutable resources | Installer/updater | Replaced per version |
| Default config | Samples, default policies | Package/installer | Updated under control |
| Local config | Operator-managed overrides | Admin/deployment | Yes |
| User data | Documents, databases | Application/user | Yes, must be protected |
| Runtime state | Checkpoints, locks, sockets | Process/service | Depends on state type |
| Cache | Derived data | Process/service | Usually regenerable |
| Logs | Operational/audit records | Process/log agent | Per retention |
| Temporary | Intermediate files | Process | No long-term retention |
| Secrets | Credentials, private keys | Secret provisioning | Per secret lifecycle |

## 2. Installation Layout and Data Locations

File placement should reflect ownership and lifecycle. Putting everything next to the executable may look convenient during development, but rarely suits shared installs, read-only installations, or multi-user/multi-process deployments.

### 2.1. Logical Areas

A conceptual layout might include:

```text
application/
    bin/                 # executable and launch helpers
    lib/                 # private shared libraries
    share/               # immutable resources and schemas
    defaults/            # packaged default configuration

system-config/
    application/         # administrator-managed configuration

user-data/
    application/         # persistent user/application data

runtime-state/
    application/         # sockets, pid, checkpoints, transient state

cache/
    application/         # regenerable data

logs/
    application/         # operational logs

temporary/
    application/         # short-lived files
```

This is a logical grouping, not mandatory fixed paths. Operating systems and packaging ecosystems have their own path conventions.

### 2.2. Install, Config, Data, and State Directories

**Install directory** typically holds executables, libraries, and resources belonging to the software version. For system installs, this area is usually owned by the administrator or package manager, and the runtime process needs no write access. If the application self-updates, the updater should be a separate component with appropriate privileges.

**Configuration directory** contains administrator-managed system-wide config or per-user config in user profiles. You can separate defaults, local overrides, environment overlays, and secret references. Upgrades should not overwrite local config with new defaults.

**Data directory** holds valuable data to preserve. It should be writable by the application's runtime identity, sit outside the install directory, and have backup/restore policies, quotas, schemas/versions, and a migration strategy.

**State/runtime directory** holds sockets, PIDs, checkpoints, or operational state. Do not place socket/PID files into the long-term data directory if they only have meaning for a single run. Do not wipe recovery-critical state simply because its directory name contains the word "runtime".

**Cache and temp directories** should be separated from user data so caches can be cleared without affecting primary data, separate quotas can be enforced, and access permissions can be restricted.

### 2.3. Operating System Conventions

Operating systems have differing location conventions:
- Unix-like systems typically distinguish executable areas, system configuration, variable data, caches, and temporary directories.
- Windows typically provides Program Files, ProgramData, user profiles, LocalAppData, and Temp with distinct ACLs.
- macOS uses application bundles, user Library, Application Support, and container/sandbox locations depending on application type.

The runtime should use OS APIs or an application directory service to obtain proper paths. Avoid hardcoding paths valid only on a development machine.

### 2.4. Per-User and System-Wide Installs

An application may be installed for a single user, for all users, as a service/system daemon, inside a container or immutable image, or in a user-chosen portable directory. Each mode has different identities, config/data locations, and permissions. The package must declare supported modes and how paths resolve per mode.

## 3. Path Resolution and Working Directory

A common mistake is assuming files reside in the current working directory. When launched from a terminal, service manager, shortcut, or container, the working directory can differ.

### 3.1. Do Not Rely on the Current Working Directory

The current working directory is a property of the process and can be set by the launcher or caller. It is not necessarily the directory containing the executable.

Instead of opening a relative path such as `config/settings.json` against an ambiguous root, the runtime should determine the config directory by policy and resolve paths from there.

### 3.2. Path Types to Distinguish

- Install path: location of installed binaries/resources.
- Config path: location of configuration.
- Data path: location of persistent data.
- State path: location of operational state.
- Cache path: location of regenerable data.
- Temp path: location of short-lived files.
- User home/profile path: user-private area.
- External resource path: location configured by operator or user.

Do not use a single base path for every group.

### 3.3. Path Precedence and Relative Paths

Paths may be determined via explicit command-line options, environment variables, OS application directory services, system configuration, per-user profiles, or application defaults. Precedence must be documented and recorded in diagnostics.

Absolute paths do not depend on the working directory, though they may not be portable across machines. Relative paths need an explicit base directory. When storing a path in config, define whether it resolves relative to the config file, install directory, user home, or working directory.

### 3.4. Symbolic Links and Path Traversal

When an application accepts paths from config or user input, check:
- Could a symbolic link point outside the permitted area?
- Could a symlink be swapped between validation and opening the file?
- Does the path contain parent traversal or unusual separators?
- Does case sensitivity differ across filesystems?
- Could a junction/reparse point redirect the target?
- Should the file be opened with flags preventing symlink following when necessary?

Checking the path string before opening is not always enough because the filesystem can change between check and use. For sensitive operations, use safe file-opening APIs anchored to directory handles and inspect the actual opened object.

### 3.5. Encoding and Path Limits

Filenames can have varying encodings, normalization rules, and length limits. Do not assume all paths are ASCII or that all systems compare filenames identically. The runtime should use native path APIs and handle encoding errors explicitly.

## 4. Filesystem Permissions: Read, Write, Execute, and Traverse

Access permissions dictate which operations a process can perform on a file or directory. Permissions should be designed by role rather than ad hoc per filename.

### 4.1. File Permissions and Directory Permissions

For files, permissions commonly include:
- Read: read contents.
- Write: modify contents.
- Execute: execute the file if the platform supports this semantic.

For directories, permissions may include:
- List/read entries.
- Create/delete/rename entries.
- Traverse/search to access child files when their names are known.

On Unix-like systems, the execute bit on a directory generally permits traverse/search. On Windows, ACLs provide finer-grained permissions for listing folders, traversing, creating, deleting, and inheritance.

### 4.2. Least-Privilege Permissions by File Group

| Group | Runtime identity | Admin/installer |
| --- | --- | --- |
| Executables and libraries | Read/execute | Install/update |
| Immutable resources | Read | Write during install/update |
| System config | Read | Read/write |
| User config | Read, sometimes write per policy | Per user ownership |
| User/application data | Required read/write | Per backup/admin policy |
| State/runtime | Read/write within service scope | Service management |
| Cache | Read/write | May purge |
| Logs | Append/write per logging mechanism | Rotate/archive |
| Temp | Create/read/write in private directory | Cleanup per policy |
| Secrets | Read-only when needed | Provision/rotate |

Do not grant the process write permission on the entire install directory merely because it needs to write logs or caches. Move those files to a separate writable area.

### 4.3. File Mode, ACLs, and Ownership

Unix-like systems typically use owner, group, and mode bits such as read/write/execute. Windows typically uses Access Control Lists (ACLs) with principals, allow/deny entries, and inheritance. The two models do not map cleanly one-to-one.

Define owner/group for install files, config, data, state, logs, and secret files. Services typically run under a dedicated service account. The installer can create directories and set ownership before the service starts.

Avoid leaving files created by root/admin that the service cannot read/write, or letting the service own installation files such that it could overwrite executables.

### 4.4. Umask and Permission Inheritance

On Unix-like systems, umask can mask away permissions on newly created files compared to the mode requested by the application. On Windows, ACL inheritance from parent directories can affect child file permissions. Consequently, actual permissions on created files may differ from code intent.

Applications should verify the resulting permissions when sensitive secrets or state must be created with restricted access.

### 4.5. Execute Permission Is More Than a File Bit

On some systems, execution also depends on mount options, code signing, application control policies, sandbox entitlements, or executable memory policies. Having the execute bit set does not guarantee the OS will permit execution.

## 5. Least Privilege for Installers and Runtimes

**Least privilege** means granting only the minimum permissions needed for each component and operation.

### 5.1. Installers and Runtimes Have Different Roles

An installer may need elevated privileges to create system directories, install binaries/libraries, register services, create service accounts, set ACLs/ownership, or install certificates per policy.

The runtime process usually only needs to read executables/resources/config, write application data, state, caches, and logs in its own areas, and open granted network/device/IPC resources.

Do not run the service as administrator/root merely because the installer needed those privileges.

### 5.2. Dedicated Service Accounts

A dedicated service account limits which files and resources the service can access. This account should:
- Not allow interactive login unless required.
- Lack admin/root privileges.
- Have read access to required install/config files.
- Have write access only to proper data/state/log directories.
- Not own installed executables or libraries.
- Have its own credential and rotation policy.

### 5.3. Privilege Separation

A system may use a privileged installer, an unprivileged main service, a small helper with specific elevated rights, a sandboxed parser process, or a separate updater with write access to the install path.

If a helper requires elevated privileges, its interface should be small, validate all inputs, and perform only specific operations.

### 5.4. Do Not Use Broad chmod to Fix Errors

When a service cannot read a file, granting write access to all users across an entire directory hides the root cause and widens the attack surface. Inspect the process identity, owner, group, ACL inheritance, and actual path before applying fixes.

### 5.5. Runtime Permissions on Other Resources

Beyond the filesystem, a package/deployment may need to declare network ports or outbound endpoints, device access, IPC endpoints, shared memory, OS capabilities, sandbox entitlements, certificate trust, process limits, and resource quotas.

Request only the permissions actually needed. Avoid requesting system-wide privileges when only a specific resource is required.

## 6. Default Configuration, Local Overrides, and Secrets

A software package should provide usable starter configuration without overwriting operational decisions or bundling real secrets.

### 6.1. Default and Sample Config

Default config specifies safe, sensible behavior when no overrides exist: bounded timeouts, appropriate log levels, worker/queue sizes within default capacity, features enabled only when dependencies are ready, and security policies that do not arbitrarily widen permissions.

Sample config helps operators discover configurable keys. It should provide clear descriptions and types, use placeholders for secrets, list defaults and units, distinguish required/optional keys, include a schema version, and update with the package without overwriting local config.

### 6.2. Local Config and Upgrades

Local config is managed by the administrator or deployment. The installer may create it initially if absent. Upgrades should:
- Preserve local overrides.
- Provide a separate updated sample file if needed.
- Warn about deprecated/unknown keys.
- Run controlled migrations.
- Never replace operator-configured secrets or endpoints.

### 6.3. Secret Provisioning

Secrets should be provided via a secret manager, OS credential store, protected file with restricted ACL/mode, workload identity or short-lived tokens, or a hardware-backed key store where appropriate.

Do not put secrets into sample configs, command lines if process lists can expose them, logs, crash reports, or package artifacts.

### 6.4. Config Permissions and Startup Behavior

Config containing endpoints or policies may need read for the service and write for admins. Config containing secrets may need even tighter permissions. Separating secrets from regular config lets you apply distinct ACLs, rotation, and auditing.

If config is invalid, the runtime should report the key name and reason clearly, omit secret values, never silently fall back to weaker settings, never overwrite the original file with normalized values unless authorized by policy, and keep the service unready.

## 7. Data Ownership, Schemas, and Migrations

Data requires its own owner, format, and upgrade policy. Package updates should not treat every file in the data directory as replaceable.

### 7.1. Data Schemas and Versions

Persistent data may depend on database schema versions, file format versions, encryption/key versions, index versions, serialization schemas, or application feature versions.

The runtime needs to know the current data version and which versions the running software supports.

### 7.2. Migrations

Migrations may add fields/tables, convert formats, build indices, rebuild derived data, re-encrypt, or relocate data across directories.

Migrations need:
- Precondition checks.
- Appropriate backups or checkpoints.
- Version markers.
- Interruption tolerance where possible.
- Protection against running concurrently on multiple instances.
- Progress logging without sensitive data.
- Rollback or forward-fix policies.

### 7.3. Atomic File Updates

When writing important config or state:
1. Write a temporary file in the same appropriate filesystem/directory.
2. Flush contents per durability requirements.
3. Validate the new file.
4. Rename/replace atomically if supported by the platform.
5. Sync directory metadata when needed.
6. Only then mark the new generation active.

This reduces the risk of half-written files if the process crashes. Atomic rename and durability guarantees vary by filesystem/OS, so verify platform semantics.

### 7.4. Backups, Restores, and Rollbacks

Backups should include a data snapshot, schema/version, key references or key retrieval procedure, redacted config snapshot, compatible application version, checksum, and timestamp.

Code may roll back to an older version after the schema was upgraded. If the schema migration is not backward compatible, rolling back the binary may fail. Use expand/contract migrations, pre-migration backups, multi-schema-version support during transitions, or forward-only migrations with a recovery plan.

### 7.5. Multi-Instance Access

If multiple processes/instances access the same data, define file/database locking, transaction and isolation semantics, shared directory permissions, ownership of created files, migration leader/coordination, and how to prevent two instances from running migrations simultaneously.

## 8. Dependencies and Runtime Prerequisites in Packages

A runnable package requires the dependencies actually used at runtime, not just the main executable.

### 8.1. Dependency Categories

- Shared libraries.
- Runtime engine or VM.
- Native system libraries.
- Plugins/modules.
- Data files and schemas.
- CA certificates/trust stores.
- Locale/timezone data.
- Fonts or codecs if needed.
- OS services/helpers.
- External service/protocol dependencies.

### 8.2. Bundled and System Dependencies

**Bundled dependencies** are packaged with the application, giving version control at the cost of larger size and update responsibility.

**System dependencies** are provided by the OS, reducing duplication but requiring version/capability declarations and environmental testing.

Do not arbitrarily copy a system shared library into a package if doing so could cause ABI conflicts or bypass OS security updates.

### 8.3. Dependency Manifests and Target ABI

A manifest can record package name/version, version range or exact version, architecture/ABI, required/optional status, source/repository identity, digest/signature, runtime capabilities, and license/provenance per policy.

The package must declare CPU architecture, 32/64-bit, OS/ABI, minimum OS/runtime version, instruction set requirements, and native dependency compatibility. A binary built for one ABI does not run automatically on every machine of the same CPU family.

### 8.4. Dynamic Library Search Paths

The runtime/loader must locate shared libraries. Uncontrolled search paths can cause a program to load libraries from directories writable by attackers.

Packages should use standard loader mechanisms, avoid searching the current working directory unless required, restrict private library paths, verify package sources, avoid relying on untrusted environment variables for privileged services, and log diagnostics when dependencies are missing or mismatched.

### 8.5. Optional Dependencies

If a feature relies on an optional module, the runtime should detect capabilities at startup, disable or report the feature unavailable if the dependency is missing, avoid crashing the whole process over a non-essential feature, and never pretend the feature is working.

## 9. Package Manifests and File Ownership

A manifest describes which files are installed, where they go, and with what permissions and ownership. It is the contract among the build system, installer, package manager, and runtime.

### 9.1. Manifest Information

A file entry may describe relative install path, file type, digest, version, owner/group or install principal, permission intent, mutable/immutable flag, replacement policy, uninstall policy, and architecture/OS constraints.

### 9.2. Conceptual Manifest Example

```json
{
  "package": "document-service",
  "version": "4.2.0",
  "target": {
    "os": "supported-os",
    "architecture": "x86_64",
    "abi": "platform-abi"
  },
  "files": [
    {
      "path": "bin/document-service",
      "kind": "executable",
      "mutable": false,
      "permission": "owner-read-execute"
    },
    {
      "path": "share/defaults/service.yaml",
      "kind": "default-config",
      "mutable": false,
      "permission": "admin-write-service-read"
    },
    {
      "path": "config/service.yaml",
      "kind": "local-config",
      "mutable": true,
      "permission": "admin-write-service-read",
      "preserve_on_upgrade": true
    }
  ]
}
```

This is an illustrative example, not a standard schema for any specific package manager. Real manifests must define owner, group, ACLs, directory creation, and file replacement semantics appropriate to the platform.

### 9.3. Package-Owned and Generated Files

The package manager must know which files belong to the package for updates and uninstalls. If the application writes into the install directory itself, the package manager may hit conflicts or accidentally delete data during upgrades.

Keeping mutable data outside package file ownership enables updating executables independently, preserving local config/user data, detecting out-of-band modifications to package files, and uninstalling without deleting retained data.

Generated files such as initial config, database schemas, certificate enrollment requests, cache directories, service state directories, or machine identities must be tracked separately with defined owner, permissions, migration, and cleanup rules. Do not include per-machine generated data inside a shared package.

## 10. Installers and the Installation Process

The installer turns a package into a working installation on the target machine. It must run steps in order and handle mid-way failures.

### 10.1. General Installation Steps

1. Verify package signature/digest and target compatibility.
2. Check prerequisites and dependencies.
3. Create service accounts or users/groups if needed.
4. Create install/config/data/state/log directories.
5. Install program files and libraries.
6. Set owners and permissions.
7. Generate config from templates if not already present.
8. Initialize schemas or data directories if required by policy.
9. Register the service/launcher.
10. Run validation/smoke checks.
11. Enable the service only when readiness is met.

### 10.2. Privileged Installation

An installer may require admin/root privileges. Verify package origins, restrict install scripts, never execute payloads from directories writable by untrusted users, validate paths before creating/deleting, omit secrets from command lines/logs, log system changes, and support rollback on install failure.

### 10.3. Unprivileged Installation

Some applications can install inside a user profile without admin privileges. In this mode, installed files and data belong to the user; service integration may be limited; privileged ports/devices/system resources may be unavailable; and config and updater paths differ from system installs.

### 10.4. Idempotent and Interrupted Installers

Running an installer multiple times should not create duplicate services, reset config, or wipe data. The installer should detect existing installations, compare versions, and modify only what is needed.

If an installer stops mid-way, do not leave the service running with missing files or incomplete config. Use markers to detect pending installations, clean up staging or safely resume, and retain old data until the new installation is ready.

## 11. Upgrades, Rollbacks, and Uninstalls

Upgrades and uninstalls touch files with different lifecycles. Packages need explicit policies for each.

### 11.1. Upgrading Program Files

A safe strategy:
1. Stage new version files in a temporary location.
2. Verify digests and dependencies.
3. Stop or drain the service as required.
4. Replace files using the package manager's atomic/transactional mechanism.
5. Run required migrations.
6. Start and verify readiness.
7. Clean up the old version only after success or after the rollback window.

### 11.2. Preserving Local Configuration

Upgrades should not overwrite local config. Retain the current file, create a versioned new sample file, run config migrations, report new/deprecated keys, let operators review diffs, and never automatically replace secrets or endpoints.

### 11.3. Data Migration and Rollback

Data migrations need version markers and dedicated policies. If a migration fails, the runtime must know whether it can retry, roll back, or must restore a backup. Never let the new binary read partially migrated data as if the migration succeeded.

Code rollback does not automatically mean data rollback. Check compatibility among the old binary, new schema, new config, and current dependencies.

### 11.4. Uninstalls and Orphaned Files

Uninstalls should generally stop the service, remove service registrations, delete package-owned program files, delete caches/temp per policy, preserve user data and local config by default or prompt the operator, keep logs/audit trails per retention, and delete user data only upon explicit choice.

Leftover files may be user data, local config, state, files no longer in the manifest, files lacking delete permissions, or files held open by a process. Report leftover files rather than recursively deleting an unclassified data directory.

## 12. Containers and Immutable Deployments

In container or image-based deployments, install files are typically treated as immutable. Writable data is directed to volumes or bounded writable layers.

### 12.1. Read-Only Root Filesystems

A container may run with a read-only root filesystem. The application must write to explicitly provided writable volumes, temporary filesystems, state volumes, log streams, or socket/IPC mounts.

If the application tries to write next to the executable or inside the install directory, it will fail.

### 12.2. Volume Mounts and Non-Root Containers

Volumes can provide persistent data, config, secrets, runtime sockets, caches, or temporary scratch space. Define ownership, UID/GID mappings, ACLs, mount modes, and lifecycles.

Running processes as non-root reduces privileges. Prepare matching owners/permissions on images and volumes before the process starts. Do not work around errors by running containers as privileged or making the entire filesystem writable.

### 12.3. Separating Images and Runtime Config

Container images hold program files and defaults. Environment variables, mounted configs, and secrets are injected at deploy time. Persistent data lives in volumes. This lets the same image run across multiple environments with different configurations.

## 13. Package Integrity and File Provenance

Distributed software can be altered during build, upload, mirroring, or installation. Verify packages and critical files.

### 13.1. Digests and Signatures

Digests detect content differing from a known artifact. Digital signatures verify the publisher along a trust chain. Package repositories may sign metadata or manifests; runtimes may verify plugins/modules per policy.

A digest alone does not prove who built an artifact; signatures require a trust root and proper key management processes.

### 13.2. Provenance and Post-Install Integrity

Provenance may include source revision, build system identity, toolchain/compiler versions, dependency versions, artifact digests, signing identity, and release channel.

Some systems verify installed files using the package manager database, file digest inventories, code signing, immutable image digests, or runtime module signature checks. Distinguish immutable program files from config/data that are permitted to change.

## 14. Testing Distribution Packages

Testing from a source tree or running from an IDE does not prove the package has complete files and proper permissions. Test the packaged artifact in an environment close to the deployment target.

### 14.1. Clean Install

- Install on a clean machine or image.
- No leftover files from prior runs.
- Only dependencies declared by the package are present.
- Use the exact install mode.
- Run under the real service account.
- Verify config/data/state directories are created properly.

### 14.2. Permission Tests

- The runtime can read required executables and configs.
- The runtime cannot write to the install directory.
- The runtime can write to granted data/state/log paths.
- Secrets cannot be read by unauthorized users.
- Directory traversal/ACL inheritance does not widen permissions unexpectedly.
- Read-only root filesystems still work if that is a deployment target.

### 14.3. Upgrade, Uninstall, and Compatibility Tests

- Upgrades preserve local config and user data.
- Migrations run once or are idempotent.
- Rollbacks handle compatible schemas.
- Uninstalls do not delete data by default.
- Caches/temp clean up per policy.
- Orphaned files are reported.
- Interrupted installers can recover.
- Test OS versions, CPU architectures, ABI/runtime versions, package formats, dependency versions, install modes, and permission models.

### 14.4. Test with Low Privileges and Real Packages

Run tests under a regular user or service account. Testing only as administrator/root masks many path and permission bugs.

Install from the built and signed package rather than running straight from the source tree. Verify complete file manifests, resource resolution, loader library discovery, config paths, data persistence across restarts, proper log/temp placement, and clean service start/stop/restart.

## 15. Diagnosing Common Distribution Failures

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Runs from terminal but service won't start | Different working directory or environment. | Inspect service identity, effective config, and absolute paths. |
| Permission denied writing logs | Log path is inside install directory or wrong owner. | Check process identity, ACL/mode, and log directory. |
| Config not found | Path depends on current directory or install mode. | Log resolved config path and source precedence. |
| File reset after upgrade | Local config replaced by package. | Check manifest replacement policy and config ownership. |
| Data lost after reinstall | Data stored in install directory or deleted by uninstall policy. | Check data path and lifecycle. |
| Wrong library version loaded | Unclear search paths or dependency manifest. | Check loaded module paths, versions, and ABI. |
| Container crashes on startup | Read-only root filesystem while app writes to install path. | Check writable mounts and runtime paths. |
| Service only works when run as admin | Misdesigned permissions/ownership. | Identify exact files needing read/write and grant least privilege. |
| Upgrade incompatible with database | Schema migration does not support the upgrade path. | Check schema version, backups, and migration logs. |
| Secrets appear in logs | Unredacted config dumps. | Review logging, diagnostics, and snapshot policies. |
| Uninstall leaves untracked files | Generated data/config outside package manifest. | Use ownership inventory and cleanup reports. |
| Package runs on build machine but not clean machine | Implicit dependency or unpackaged file. | Run clean install tests and dependency scans. |

## 16. Comprehensive Example: Distributing a Service

Suppose a service handles requests, processes files, and stores state in a local database. The distribution package needs a binary, libraries, default config, and schemas. At installation, the installer creates a service account, config directory, data directory, state/log directories, and sets permissions.

### 16.1. Conceptual File Layout

```text
install/
    bin/service
    lib/runtime-library
    share/schema/document-v2.json
    defaults/service.example.yaml

config/
    service.yaml

data/
    service.db
    documents/

state/
    checkpoint
    service.sock

logs/
    service.log

cache/
    parsed-metadata/

tmp/
    request-<unique-id>.part
```

### 16.2. Permission Intent

- Runtime identity only reads `install/bin`, `lib`, `share`, and required configs.
- Installer/update identity writes `install/`.
- Administrator manages `config/service.yaml`.
- Service account writes `data/`, `state/`, `logs/`, `cache/`, and `tmp/` within its own scope.
- Secrets are provisioned separately and readable only by the service identity.
- Unrelated users cannot read the database or secrets.
- No RWX regions per the platform's W^X policy.

### 16.3. Upgrade Flow

1. Stage new binaries and libraries.
2. Validate package and dependencies.
3. Back up database/config per policy.
4. Drain requests and stop the service.
5. Run schema migrations.
6. Activate new program files.
7. Start the service and verify readiness.
8. Retain the rollback point for the defined window.
9. Clean up old files only after confirming success.

Actual ordering depends on the package manager and downtime requirements. If the new binary cannot read the old schema, migration and activation must be designed as a deployment transaction with a recovery plan.

### 16.4. Uninstall Flow

1. Stop the service.
2. Remove service registration and program files.
3. Delete caches/temp per policy.
4. Retain data and local config by default.
5. Retain logs/audit trails per retention policy.
6. Clearly report remaining directories and how to remove them if requested by the operator.

## 17. Common Misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "Just package the executable." | The runtime also needs libraries, config, schemas, resources, and matching dependencies. |
| "Every file should live next to the binary." | Config, data, state, caches, and logs have distinct lifecycles and permissions. |
| "The current working directory is always the app directory." | Launchers/services/containers may set a different working directory. |
| "If the service can't write files, just grant admin rights." | Place files in proper data/state/log paths and grant least privilege. |
| "Upgrades can just replace the entire app directory." | Local config and user data must be preserved per their lifecycles. |
| "Uninstall must delete everything to keep things clean." | Data, config, and audit records may need preservation; cleanup requires clear policies. |
| "Sample config can contain shared example credentials." | Samples should use placeholders; secrets need separate provisioning. |
| "Broad chmod fixes permissions on every OS." | Windows ACLs, directory traversal, mount policies, and service identities require platform-specific handling. |
| "File mode 0644 is enough to protect any file." | Permissions must consider owner, group, ACLs, directories, inheritance, and secret sensitivity. |
| "Running containers as root avoids all permission issues." | It elevates privileges and hides bugs; prepare proper writable mounts for non-root. |
| "Same digest proves the package came from a trusted publisher." | A digest checks contents; signatures and trust chains authenticate the publisher. |
| "If the package runs on the build machine, it is compatible." | Requires clean install, OS/architecture/ABI matrix, and testing with declared dependencies. |
| "Cache and data can be deleted identically." | Caches are usually regenerable; valuable data requires backups and retention. |
| "The runtime can modify install files whenever needed." | Install files should be managed by the installer/updater; the runtime writes to separate mutable areas. |

## 18. Self-Check Exercises

### Exercise 1. File Classification

A service has an executable, YAML file, database, cache, logs, and socket.

- Which file belongs to program files?
- Which files must survive upgrades?
- Which files can be purged by policy?
- Where should the socket reside?

**Hint:** The executable belongs to install; the local YAML config should be preserved; the database is user/application data; cache can be regenerated; logs follow retention; the socket belongs to runtime state.

### Exercise 2. Permission Design

A service runs under a dedicated account. It needs to read binaries/config and write the database/logs.

- Why should the service not write to the install directory?
- Which directories need write permission?
- What permissions should admins and the service account have on config?

**Hint:** Separate install from mutable data. The service writes data/logs/state/cache; the installer writes install; admins edit config, while the service reads only unless dynamic writing is required.

### Exercise 3. Path Resolution

An application runs from an IDE, yet the service manager cannot find a relative config file.

- Why does the current working directory change?
- Which sources should determine the config path?
- What should diagnostics record?

**Hint:** The launcher determines the working directory. Use an explicit config path or OS config directory policy; log resolved path, source, and access errors.

### Exercise 4. Upgrades and Local Config

A new package changes default config and adds two keys. A production machine already has a config file edited by an operator.

- What should the installer do?
- How do you detect deprecated or new keys?
- Why not overwrite the old file?

**Hint:** Preserve local config, provide a new sample or migration/diff; validate schema and warn the operator. Overwriting would discard operational decisions.

### Exercise 5. Secret Provisioning

A database password is needed by the service.

- Why not embed the password in the package?
- Which provisioning methods are suitable?
- What should snapshots/logs record?

**Hint:** Packages are shared artifacts and may be distributed widely. Use a secret manager, credential store, or protected file; log references/versions, never plaintext.

### Exercise 6. Read-Only Containers

A container runs with a read-only root filesystem, yet the service tries to create a file next to the executable.

- What is the issue?
- Which mounts may need write access?
- Why is running privileged not the default fix?

**Hint:** The app assumes a writable install path. Move state/data/cache/tmp to granted volumes or tmpfs; privileged mode grants excessive permissions.

### Exercise 7. Data Migration and Rollback

A new version upgrades the database schema, but health checks subsequently fail and the binary must be rolled back.

- Why might rolling back the binary be insufficient?
- What should be prepared before migrating?
- How does expand/contract help?

**Hint:** The old binary may not read the new schema. Backups/checkpoints and a compatibility plan are needed; expand/contract lets multiple versions operate during the transition.

### Exercise 8. Clean-Install Testing

A package runs fine on a developer machine yet misses a library on a customer machine.

- Why didn't source-tree tests catch it?
- How should it be tested?
- What should the manifest describe?

**Hint:** The developer machine has implicit dependencies. Install the package in a clean image, inspect the loader and runtime; the manifest declares dependency versions/architectures/ABIs.

## Takeaways

- Program files, config, user data, runtime state, caches, logs, temp files, and secrets have distinct lifecycles and permissions.
- The install directory should hold package-owned files and should normally not be writable by the runtime identity.
- Local config and user data must be preserved across upgrades according to policy.
- Paths must be resolved per install mode and OS APIs; never rely on an accidental current working directory.
- File permissions and directory permissions differ; directory traverse/search is required to access child files.
- Installers may require elevated privileges, but runtime services should run under dedicated least-privilege identities.
- Secrets must be provisioned separately, redacted in logs, and restricted in read access.
- Data schemas/migrations require versions, backups, interruption handling, and rollback strategies.
- Package manifests should describe files, dependencies, target ABI, permission intent, and replacement/uninstall policies.
- Read-only containers need explicit writable mounts for data/state/cache/temp; never run privileged to mask path bugs.
- Package testing must use clean environments and permissions matching real deployments.
- These principles apply to **program and software runtimes in general**, not tied to any single programming language.
