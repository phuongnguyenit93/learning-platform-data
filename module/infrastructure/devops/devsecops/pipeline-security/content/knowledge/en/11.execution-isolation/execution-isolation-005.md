# Restricting Mounted Paths and Filesystem Access Permissions

## Objectives and Scope

CI/CD runners routinely need access to workspaces containing source code, dependency caches, artifacts, build tools, and occasionally resources residing on the host or external storage systems. How those paths are mounted into containers or jobs determines what data can be read, modified, deleted, or executed. An overly broad mount can expose host credentials, let jobs tamper with runner configuration, read another job's workspace, or access infrastructure control sockets. A writable mount can become a channel for injecting malicious code into subsequent jobs or altering artifacts before release.

This lesson belongs to the **DEVSECOPS_PIPELINE_SECURITY** module and focuses on **restricting mounted paths and filesystem access permissions** in pipeline execution environments. Topics include mount models, path allowlists, read-only/read-write permissions, UID/GID and ACL assignment, symlinks and path traversal, mount propagation, sockets and special devices, secret volumes, caches, workspaces, `hostPath`, cleanup, and isolation verification.

The goal is to ensure each job sees only the exact data required, with least privilege and for the needed duration. Filesystem boundaries must be designed around workload trust levels. A container does not automatically become a safe zone if it mounts sensitive host directories, runs as root, receives the Docker socket, or can reach shared volumes.

After completing this lesson, learners can:

- Identify mount types and filesystem resources provided by runners to jobs.
- Construct host path allowlists and restrict mounts per workload.
- Distinguish read, write, execute, and filesystem administrative permissions.
- Design properly scoped workspace, cache, artifact, and secret mounts.
- Prevent path traversal, symlink escapes, and access outside root directories.
- Reduce risks from `hostPath`, Docker sockets, devices, and special filesystems.
- Configure appropriate ownership, modes, ACLs, and user namespaces.
- Verify read-only mounts, cleanup, isolation, and resistance to cross-job access.

## 1. The Filesystem Is a Security Boundary

### 1.1. What Data Appears on a Runner?

During a pipeline run, a runner may handle:

- Workspaces containing checked-out source code.
- Build output directories and temporary files.
- Package manager or compiler caches.
- Artifacts downloaded from prior jobs or registries.
- Secrets mounted as files or supplied via environment variables.
- Runner agent configurations and registration credentials.
- Container runtime or internal service sockets.
- Operating system directories, logs, and monitoring data.
- Shared volumes across containers or jobs.
- Host directories mounted into containers.

Every path must be treated as an access grant. When a directory is mounted into a job, the job can see contents according to process and mount permissions. If the mount allows writing, the job can alter or delete data within that scope. If the mount exposes sockets, device files, or credentials, the impact can extend far beyond ordinary file read/write operations.

### 1.2. Impact of Overly Broad Mounts

Common dangerous configurations:

- Mounting the runner's entire home directory into containers.
- Mounting the host's root filesystem.
- Mounting directories holding runner configuration, SSH keys, or cloud credentials.
- Mounting the Docker/container runtime socket into untrusted jobs.
- Mounting shared workspaces across jobs of different trust levels.
- Mounting cache directories writable by pull requests and consumed by release jobs.
- Mounting artifact directories writable by both build and deploy jobs.
- Mounting parent directories instead of a dedicated subdirectory.
- Mounting devices or pseudo-filesystems unnecessary for the job.

A broad mount can establish a path from containers to host data or host control. Root privileges inside a container, combined with host mounts or privileged sockets, can undermine isolation boundaries.

### 1.3. Attributes to Evaluate for Every Mount

For each mount, document:

| Attribute | Question |
|---|---|
| Source | Which path or volume is being attached? |
| Destination | At which path does the job see the mount? |
| Type | Bind mount, named volume, tmpfs, secret volume, or socket? |
| Access mode | Read-only or read-write? |
| Owner | Which principal or group owns the data? |
| Consumer | Which job, container, or workflow uses it? |
| Trust level | Where did the data originate and how far is it trusted? |
| Lifetime | How long does the mount persist? |
| Propagation | Can sub-mounts appear on the opposite side? |
| Cleanup | Who deletes the data and verifies removal? |
| Evidence | Which log or policy proves the mount is configured properly? |

Never accept a mount merely because the job runs successfully. Identify exactly what data is exposed and what actions are permitted through that mount.

### 1.4. Filesystem Permissions Impact the Supply Chain

The filesystem can affect artifact integrity:

1. A build job writes binaries into a workspace.
2. Another job uses the same workspace or volume.
3. A job with prior write access modifies files or scripts.
4. A release job reads the altered contents.
5. An artifact is published or signed through a syntactically valid process while containing wrong contents.

Consequently, the boundary between build workspaces, verified artifacts, and signing/release environments must be governed by permissions, digests, and provenance. Never rely on shared filesystem permissions as a substitute for artifact verification.

## 2. Distinguishing Mount Types

### 2.1. Bind Mounts

Bind mounts attach a specific host path to a path inside a container. This is useful when jobs need access to workspaces, toolchains, or pre-staged data.

Risks depend on:

- The chosen host path.
- Read/write permissions.
- Directory ownership and mode.
- Symlinks and sub-mounts inside the path.
- Whether the host path holds credentials or other data.
- Which jobs can request or alter the source path.

Prefer mounting a dedicated subdirectory created for the job rather than a broad parent directory. Host paths must be provisioned by the trusted runner controller or orchestration system; never let pull requests or arbitrary inputs choose host paths.

### 2.2. Named Volumes or Managed Volumes

Volumes managed by the container runtime or orchestration platform can decouple data lifecycles from host paths visible to workflows. Nevertheless, volumes still require:

- Clear owner and consumer.
- Defined access permissions and lifecycle.
- Separation by repository/job/trust level.
- Size limits.
- Cleanup or retention policies.
- Snapshot/backup controls if holding sensitive data.

Never assume managed volumes are private across jobs by default. Verify how the runtime or orchestrator enforces permissions and reuse.

### 2.3. tmpfs and In-Memory Temporary Filesystems

`tmpfs` can fit sensitive temporary files or short-lived data. Data is generally stored in memory and disappears when unmounted, yet `tmpfs` must not be treated as an absolute guarantee that data can never reach swap, dumps, or telemetry.

Restrict:

- Maximum size.
- Accessible users/groups.
- Lifetime.
- Read/write permissions.
- Ability to copy data elsewhere.
- Cleanup behavior on job cancellation or runner crashes.

Do not use `tmpfs` to bypass retention or audit requirements. If data represents release evidence, store evidence separately per policy.

### 2.4. Secret Volumes

Some platforms mount secrets as files inside containers. This is helpful when applications need credential files, certificates, or configurations containing secrets.

Controls:

- Mount only into containers/jobs that require them.
- Choose target paths excluded from uploads and caches.
- Apply restrictive modes and ownership.
- Never mount secrets into workspaces that could be packaged as artifacts.
- Prevent unrelated processes from reading the file.
- Delete or unmount after use.
- Audit secret ID/version metadata without logging contents.

Read-only secret volumes can still be read by any process with access rights. Read-only prevents modification via the mount, not data exfiltration.

### 2.5. Socket Mounts

Sockets are service control interfaces, not ordinary data files. For instance, the Docker socket or a host management agent socket can allow clients to command the service to act with daemon privileges.

Never mount high-privilege sockets into untrusted jobs. If jobs need to build images, consider isolated build services, rootless builders, or build mechanisms requiring no control over the host daemon. When socket usage is mandatory:

- Restrict permitted jobs and repositories.
- Separate daemons/pools by trust level.
- Block access from external pull request jobs.
- Constrain APIs and network endpoints.
- Audit client requests.
- Do not treat read-only socket mounts as sufficient to block control commands; API calls can still mutate daemon state.

### 2.6. Pseudo-Filesystems and Devices

Paths such as `/proc`, `/sys`, `/dev`, `/run`, and runtime directories expose interfaces to the kernel, processes, devices, or host services. Sharing them can expand privileges beyond regular file access.

Supply only mounts required by the workload. Avoid mounting full host pseudo-filesystems or granting privileged device access without approved requirements. Use container runtime settings and security profiles to constrain capabilities, device access, and syscalls.

## 3. Building a Host Path Allowlist

### 3.1. Allow Only Necessary Paths

Create a list of host directories permitted for mounting per job type. Example:

| Data Type | Conceptual Path/Pool | Appropriate Permissions |
|---|---|---|
| Job workspace | Dedicated directory per run ID | Read-write if job produces output |
| Dependency cache | Cache namespace by trust level | Read-only on restore; write via dedicated cache step |
| Input artifacts | Staging directory by digest | Read-only |
| Standard toolchain | Managed image/toolchain directory | Read-only |
| Temporary secret files | Job-dedicated temporary directory | Read-only for consumer |
| Log spool | Managed log directory | Written by agent; inaccessible directly to jobs unless needed |

This is a structural example, not fixed paths for every system. Choose paths matching the runner architecture and verify effective permissions.

### 3.2. Reject Mounting Root and Sensitive Directories

The following sources should generally not be mounted into standard jobs:

- Root filesystems such as `/`.
- Home directories of runner or administrator accounts.
- `/etc`, `/root`, `/home`, or directories holding credentials.
- `/var/run`, `/run`, and administrative sockets.
- `/var/lib/docker` or runtime data directories.
- Host `/proc`, `/sys`, `/dev` in broad modes.
- Directories containing private keys, cloud configs, or runner registrations.
- Workspaces belonging to other jobs.
- Modifiable log or audit directories.

Technical exceptions may exist, but exceptions must bind an owner, purpose, scope, and expiration. Never create broad allowlists like `/var/*` or `/home/*` for convenience.

### 3.3. Validating Paths Against Root Directory Boundaries

When a runner controller receives a path, resolve the real path after normalization. A naive string check such as "starts with `/workspace`" can fail when paths contain symlinks or special segments.

Safe validation flow:

1. Define the permitted root directory configured by the trusted system.
2. Reject empty paths or caller-supplied absolute paths when unnecessary.
3. Join relative paths with the root.
4. Normalize separators as well as `.` and `..` segments.
5. Resolve symlinks according to policy.
6. Verify the final path still resides inside the root.
7. Check owner/mode permissions and file type.
8. Open files or mount in a manner mitigating race conditions.
9. Log logical paths without logging sensitive file contents.

Never rely on plain text prefix checks. For example, `/workspace-evil` begins with the string `/workspace` yet is not inside `/workspace`. Compare on component boundaries or via path-aware OS APIs.

### 3.4. Blocking Path Traversal

Path traversal can leverage:

- `..` segments.
- Absolute paths.
- Platform-specific separators.
- Encoding tricks or Unicode normalization.
- Device names or reserved filenames.
- Symlinks pointing outside the root directory.
- Junctions/reparse points on Windows.

If inputs merely select a workspace or artifact, prefer accepting an ID and looking up the path from a trusted inventory rather than accepting arbitrary paths. If relative paths must be accepted, verify the path after resolution and prior to opening or mounting.

### 3.5. Symlinks, Hard Links, and Race Conditions

Symlinks can cause a path beneath a workspace to point to an external file. Hard links can cause a filename inside a directory to point to the same inode as other data, depending on filesystem and link permissions. Race conditions occur when an attacker swaps a symlink between validation and process open time.

Mitigations:

- Distrust directory trees created by untrusted jobs.
- Use dedicated root directories with strict ownership.
- Avoid following symlinks during sensitive operations unless required.
- Verify file types and canonical paths.
- Use root-directory/handle-safe open APIs where supported by the platform.
- Minimize the window between check and use.
- Never run high-privilege steps on workspaces writable by untrusted jobs.
- For artifacts, verify digests and copy into staging areas owned by trusted systems.

### 3.6. Windows Path Differences

On Windows, additionally account for:

- Drive letters and volume mounts.
- UNC paths as network paths.
- Junctions and reparse points.
- Alternate Data Streams.
- Reserved device names.
- Case sensitivity differences by filesystem.
- Backslash and forward-slash separators.
- NTFS ACL permissions and inheritance.

Never use simple string comparisons to verify path containment. Use normalization APIs and handle-based validation, checking reparse points and ACL rights. Reject UNC or network paths if jobs have no need to access network shares.

## 4. Read-Only and Read-Write Permissions

### 4.1. Read-Only Is the Default for Input Data

If a job only needs to read data, mounts should be read-only. Examples:

- Pre-job source snapshots.
- Standard toolchains.
- Verified artifacts.
- Approved dependency caches.
- Read-only certificates or secret files.

Read-only reduces the likelihood of jobs altering shared data sources. However, it does not prevent jobs from exfiltrating data over the network or via logs; combine it with data governance and egress controls.

### 4.2. Read-Write Only for Dedicated Output Directories

Grant write permissions only to directories provisioned specifically for the job and only when needed:

- Build outputs.
- Test reports.
- Temporary files.
- Cache staging prior to verification.
- Artifact staging prior to digest calculation.

Do not mount an entire parent directory read-write when only a single subdirectory needs write access. Never allow build jobs to write directly into release artifact directories or directories consumed unverified by trusted deploy jobs.

### 4.3. Read-Only Mounts Do Not Mean Files Cannot Change Elsewhere

A file may be mounted read-only inside a container while the host or another mount retains write access to the same underlying data. If shared with another process, host-side mutations can appear inside the container.

Therefore:

- Inspect all mounts pointing to the same source.
- Restrict writers on the host.
- Prevent concurrent writes from other jobs.
- Use immutable snapshots or verified copies when consistency is needed.
- Verify digests before and after consuming critical data.

Read-only is an attribute of the mount view, not a guarantee that the source data is immutable system-wide.

### 4.4. Additional Defensive Mount Options

On Linux, depending on runtime and filesystem, options may include:

- `ro`: read-only mount.
- `nosuid`: prevents set-user-ID/set-group-ID bits from taking effect across the mount.
- `nodev`: prevents interpreting device nodes across the mount.
- `noexec`: restricts direct execution of binaries on the mount.
- `private` or appropriate propagation: restricts mount propagation.

These options are defense-in-depth layers. `noexec` does not stop an interpreter from reading and executing script contents via other means; `nodev` does not eliminate all device access through other APIs; `nosuid` does not replace dropping capabilities. Evaluate against specific runtimes and operating systems.

### 4.5. Read-Only Bind Mount Example

Docker example illustrating attaching a dedicated input directory to a container read-only alongside a read-only root filesystem:

~~~bash
docker run --rm --read-only --mount type=bind,src=/srv/ci/jobs/run-0042/input,dst=/input,readonly --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m --user 10001:10001 --cap-drop ALL --security-opt no-new-privileges registry.corp.internal/ci/build-tool@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

The trusted controller pre-creates the input directory for `run-0042` and verifies the image digest against the approved manifest. This directory contains only job input data, never runner workspaces or credentials. The container can write only to its dedicated temporary area; if persistent output is required, mount a separate output directory with proper write permissions and ownership.

Syntax and option support depend on Docker/runtime versions and platforms. Verify runtime versions, effective mount options, and host permissions before applying.

## 5. Ownership and Filesystem Access Permissions

### 5.1. UID/GID and User Namespaces

Container processes run with specific UIDs/GIDs. Running as root inside a container without user namespaces or proper isolation can grant broader rights over mounted resources than anticipated.

Recommendations:

- Run non-root when supported by the application.
- Use dedicated UIDs/GIDs per workload.
- Avoid sharing UIDs across jobs of different trust levels.
- Use user namespaces or rootless containers where appropriate.
- Do not grant unnecessary Linux capabilities.
- Ensure host files have matching ownership/modes.
- Verify UID/GID mappings between host and container.

Never assume container UID 0 is always equivalent or non-equivalent to host root. Behavior depends on user namespaces, runtime, capabilities, and mounts. Verify actual configuration.

### 5.2. File Modes and Directory Permissions

File and directory permissions should reflect operational requirements:

- Workspace directories writable only by the owning job.
- Input mounts readable only by the job execution user.
- Secret files with restricted read permissions.
- Output directories non-writable by other jobs.
- Cache directories with separate namespaces and ownership.
- Logs/audits non-overwritable by jobs.

Avoid `chmod 777` or overly broad ACLs to resolve permission errors. Fix ownership, groups, modes, or identity mappings purposefully.

### 5.3. Umask and Created File Permissions

`umask` governs default permissions on newly created files and directories. Configure an appropriate `umask` in jobs or runners to prevent sensitive output files from being created with overly permissive modes.

Inspect:

- Runner agent `umask`.
- `umask` inside build scripts.
- Permissions of files produced by toolchains.
- Artifact permissions prior to upload.
- Secret file and temporary file permissions.
- Permissions after copying or extracting archives.

Archives may carry unexpected modes or symlinks. Before extracting untrusted artifacts, inspect filenames, paths, links, and permissions; never extract directly into directories holding critical data.

### 5.4. ACLs and Inherited Permissions

On Windows and some filesystems, ACLs grant more granular permissions than mode bits. Inspect inherited permissions from parent directories as well. A seemingly restricted subdirectory can still inherit overly broad rights from a parent ACL.

On Windows:

- Run runners under a dedicated service account.
- Grant NTFS permissions strictly for required workspaces/jobs.
- Restrict administrative privileges and service modification rights.
- Check reparse points and ownership.
- Avoid interactive user accounts for production runners unless necessary.

On Linux:

- Check owners, groups, modes, and extended ACLs.
- Use dedicated groups per runner pool.
- Restrict write permissions on parent directories.
- Check sticky bits and file creation/deletion rights in shared directories.
- Use mount namespaces and user namespaces as supported by the runtime.

### 5.5. Deletion and Write Permissions Require Separate Consideration

Within a directory, write and execute/search permissions control creating, renaming, and deleting entries. A job needing no permission to edit existing file contents may still need to create files inside an output directory; conversely, directory write permission can permit swapping files relied upon by other jobs.

Design around job-specific directories and avoid shared multi-writer directories. For data requiring integrity guarantees, allow only trusted controllers to alter entries or publish contents.

## 6. Isolating Workspaces, Caches, and Artifacts

### 6.1. Per-Job Workspaces

Workspaces should be created using run/job IDs or unique controller-generated identifiers. Never derive directory names directly from untrusted inputs without validation.

Requirements:

- One job cannot guess and read another job's workspace.
- Ownership and permissions apply strictly to the current job.
- Avoid broad host workspace mounts.
- Never reuse workspaces across different trust levels.
- Clean up after job completion or runner termination.
- Never retain secrets in workspaces longer than necessary.
- Check for symlinks and special files prior to upload.

If workspace reuse is needed for speed, enforce trust policies, resets, and state verification. Never share workspaces between untrusted pull requests and release jobs.

### 6.2. Separating Caches by Trust Level

Caches are commonly written by build jobs and restored by subsequent jobs. If cache keys do not distinguish origins, untrusted jobs can write data consumed by trusted jobs.

- Partition namespaces by repository and trust level.
- Disallow forks from writing caches used by releases.
- Restrict cache write permissions.
- Cap storage size and retention.
- Verify dependency checksums/digests after restore.
- Never cache secrets or credentials.
- Purge caches upon suspected poisoning.
- Never mount host-wide caches into containers.

Caches are performance optimizations, not trusted data sources. For critical dependencies, verify packages against registries and lockfiles rather than trusting caches alone.

### 6.3. Artifact Staging and Release

Use a staging area for build jobs to write outputs. Next:

1. The controller or verification step checks filenames and sizes.
2. Calculate digests and record metadata.
3. Run scans and provenance checks.
4. Move verified artifacts into read-only areas or immutable registries.
5. Publish/deploy jobs read artifacts by digest.
6. Prevent untrusted jobs from modifying artifacts after verification.

Never mount a single artifact directory read-write simultaneously into build, signing, and deploy jobs. Each stage needs distinct permissions and data interfaces.

### 6.4. Extracting Untrusted Archives

Artifact archives may contain:

- Traversal paths.
- Symlinks pointing outside destinations.
- Hard links.
- Duplicate filenames or case-variant collisions.
- Oversized files or excessive entry counts.
- Special files or unusual executable modes.

Before extraction:

- Cap total extracted size and entry count.
- Validate paths after resolution.
- Reject absolute paths and traversals.
- Handle symlinks/hard links per policy.
- Reject device nodes and unneeded special files.
- Extract into an isolated temporary directory.
- Prevent overwriting existing files outside scope.
- Verify artifact digest and origin.
- Clean up temporary directories after processing.

Never extract unverified artifacts into workspaces containing secrets or runner configuration.

## 7. Restricting hostPath and Host Access

### 7.1. Why Is hostPath High-Risk?

In Kubernetes, `hostPath` mounts a path from the node into a Pod. While occasionally needed for infrastructure agents, it is generally unsuitable for ordinary build workloads because Pods can view host data or interfaces.

Risk escalates when mounting:

- `/` or broad parent directories.
- `/var/run` or container runtime sockets.
- `/var/lib/kubelet` or kubelet data.
- Directories holding host credentials, logs, or configs.
- `/proc`, `/sys`, `/dev`, or devices.
- Node workspaces shared among multiple Pods.

Prefer `emptyDir`, PVCs, CSI volumes, or storage services with explicit permissions and lifecycles. If `hostPath` is mandatory, permit only explicit paths, explicit path types, read-only where possible, and admission policies restricting which workloads may use them.

### 7.2. Controlling hostPath via Policy

An admission policy or cluster configuration should:

- Deny `hostPath` by default for pipeline workloads.
- Grant exceptions strictly by namespace, service account, and explicit path.
- Prohibit mounting the root filesystem and administrative sockets.
- Prohibit read-write mounts into sensitive host directories.
- Restrict allowed path types.
- Require an owner and justification for exceptions.
- Audit all policy or Pod spec changes.
- Verify symlinks and paths on nodes where supported.

Do not rely solely on YAML reviews if users can submit Pods via other APIs. Enforcement must live at cluster admission and workload creation permissions.

### 7.3. Pod Example with Read-Only Root Filesystem

The following example illustrates a Pod running non-root, with a read-only root filesystem, service account token auto-mount disabled, and isolated temporary volumes:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: ci-build-run-0042
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: build
      image: registry.corp.internal/ci/build-tool@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: workspace
          mountPath: /workspace
        - name: input
          mountPath: /input
          readOnly: true
        - name: temp
          mountPath: /tmp
  volumes:
    - name: workspace
      emptyDir:
        sizeLimit: 4Gi
    - name: input
      persistentVolumeClaim:
        claimName: input-snapshot-run-0042
    - name: temp
      emptyDir:
        medium: Memory
        sizeLimit: 256Mi
~~~

The example uses a digest-pinned `build-tool` image and a PVC `input-snapshot-run-0042` provisioned specifically for `run-0042`. PVCs must be provisioned and permissioned properly; Pod specs do not inherently ensure a volume belongs solely to one job. In practice, create claims or volumes per job, configure matching ownership/modes, and govern storage classes and cleanup. If builds need to write outputs, grant only a dedicated writable area without opening the root filesystem.

### 7.4. Never Use Privileged Pods for Ordinary Builds

Privileged Pods or containers with broad capabilities can bypass many filesystem and kernel boundaries. If container image building is needed, prefer unprivileged builders or dedicated build services. Avoid:

- `privileged: true`.
- Mounting container runtime sockets.
- Adding `SYS_ADMIN` or broad capabilities without assessment.
- Unnecessary host PID/network namespaces.
- Host device mounts.
- Read-write `hostPath`.
- Service accounts with cluster admin privileges.

Exceptions must be approved, isolated to dedicated pools, and time-bounded. Never run fork pull requests on runners requiring privileged rights.

## 8. Mount Propagation and Nested Mounts

### 8.1. What Is Mount Propagation?

On Linux, mount propagation determines whether mount/unmount events propagate between mount namespaces. Common modes include `private`, `shared`, and `slave` (along with recursive variants). Broad propagation configurations can cause mounts created inside one namespace to appear in another or vice versa.

Standard jobs rarely need propagation. Use appropriate private modes to stop sub-mounts from leaking to the host or other jobs.

### 8.2. Avoid Broad Propagation for Untrusted Workloads

Review:

- Are `rshared` or `shared` modes in use?
- Can sub-mounts created inside containers appear on the host?
- Can new host mounts appear inside containers?
- Is a dedicated mount namespace used?
- Does the runtime enforce the expected propagation settings?
- Does the job have mount permissions or administrative capabilities?

Never grant `CAP_SYS_ADMIN` just so a script can mount filesystems. If a workload genuinely needs to mount, move it into a dedicated environment with explicit policies, privileges, and cleanup.

### 8.3. Inspecting Nested Mounts

An allowlisted path may contain sub-mounts added after policy checks. For instance, an allowed workspace might have another volume mounted onto a subdirectory. Without checking mount tables and propagation, jobs may see unexpected data.

- Inspect mount trees before handing runners to jobs.
- Restrict creating new mounts inside jobs.
- Use dedicated namespaces.
- Avoid sharing broad parent mounts.
- Check for sub-mounts during cleanup.
- Prevent privileged jobs from altering host mounts.

## 9. Protecting Sockets, Devices, and System Files

### 9.1. Docker/Container Runtime Sockets

The Docker socket typically lets clients send commands to the daemon. If the daemon holds elevated host rights, socket access can approach host control.

Never mount the socket into jobs simply because builds create images. Consider:

- Rootless build tools.
- Isolated build services.
- Remote builders with authentication and authorization.
- Dedicated runners holding no other secrets or data.
- Single-use daemons per job.
- Policies restricting APIs and networking.

Read-only bind mounts of a socket do not make the daemon API read-only. Operational rights depend on the protocol and daemon authorization.

### 9.2. Device Nodes and Host Devices

Never expose host devices to standard jobs. If GPUs or specialized hardware are needed, use device plugins or platform allocation mechanisms to expose exact devices, restrict workloads, and audit usage.

Disallow arbitrary device node creation or access. Combine `nodev`, device cgroups, capabilities, and OS-specific runtime policies.

### 9.3. Procfs, Sysfs, and Host Information

Entries in `/proc` or `/sys` can disclose processes, kernels, devices, or host configuration. Container runtimes typically supply required pseudo-filesystems inside isolated namespaces; avoid directly bind-mounting broad host trees.

Verify:

- PID namespaces.
- Mount namespaces.
- Permissions to inspect other processes.
- Kernel and device disclosures.
- Administrative interfaces.
- Files containing tokens or metadata.

Never conclude data is isolated merely because container paths look identical. Verify actual namespaces and mount sources.

## 10. Secrets and Sensitive Data on the Filesystem

### 10.1. Keep Secrets Out of Workspaces

Secrets must not be written into source trees, build outputs, caches, or artifacts. When tools require credential files:

- Mount separately into a dedicated path.
- Deliver only to jobs that require them.
- Apply minimal file modes and ownership.
- Exclude secret directories from artifact upload paths.
- Never cache directories containing secrets.
- Never copy into shared workspaces.
- Unmount and delete temporary files after use.
- Verify processes retain no copies.

Log masking does not prevent processes from reading files or exfiltrating contents over the network. Reduce job privileges and trust levels.

### 10.2. Separating Secret Mounts from Output Mounts

Never place secrets and outputs under the same root directory eligible for upload. For example, mounting a secret at `/workspace/.credentials` and uploading the whole workspace can accidentally publish credentials.

Separate clearly:

- `/input`: read-only input data.
- `/workspace`: job source and working files.
- `/output`: selected artifacts for export.
- `/run/secrets`: dedicated secret files, never uploaded.
- `/tmp`: bounded temporary data.

Paths are illustrative. Policies must define which directories can be read, written, uploaded, and cleaned.

### 10.3. Preventing Leaks via Caches and Logs

Before caching or uploading:

- Enumerate selected files.
- Exclude secret paths and credential files.
- Check symbolic links.
- Enforce file size and count limits.
- Scan for secrets per policy.
- Compute digests.
- Record file lists or manifests when auditing is needed.

Avoid uploading entire workspaces via broad wildcards if jobs can create sensitive or unintended temporary files.

## 11. Cleanup and Mount Lifecycle

### 11.1. Cleanup Must Run Across All Termination Paths

Jobs can terminate in multiple ways:

- Success.
- Failure.
- Timeout.
- User cancellation.
- Runner disconnect.
- Host reboot or crash.
- Sudden container termination.

Cleanup placed solely in a final workflow step may not run if the runner is killed. Combine in-job cleanup, runtime lifecycle hooks, and controller/infrastructure cleanup.

### 11.2. Cleanup Procedure

Post-job:

1. Revoke or expire short-lived credentials.
2. Stop lingering processes and containers.
3. Unmount volumes in dependency order.
4. Delete secret files and temporary workspaces.
5. Purge or flag caches per policy.
6. Confirm no sub-mounts or processes still hold open files.
7. Destroy the runner if clean state cannot be guaranteed.
8. Audit cleanup success/failure.

Do not delete artifacts governed by retention or audit evidence rules. Distinguish temporary data, caches, release artifacts, and audit logs.

### 11.3. Handling Files Held Open by Processes

A process can hold an open file descriptor or current working directory inside a mount. Unlinking a filename does not necessarily free contents immediately. For persistent runners, verify no live processes or mount references remain before reuse.

If cleanup is incomplete:

- Mark the runner ineligible for new jobs.
- Quarantine the runner.
- Collect necessary evidence.
- Destroy or rebuild the runner from a trusted image.
- Never transfer old workspaces to higher-trust jobs.

## 12. Monitoring and Auditing the Filesystem

### 12.1. Metadata to Retain

Each job or runner pool should retain evidence covering:

- Runner ID, image, and job/run ID.
- Mount sources and destinations as metadata.
- Mount type and access mode.
- Owner, UID/GID, or service identity.
- Runner/workload trust level.
- Mount creation and teardown timestamps.
- Volume or workspace ID.
- Policy allow/deny decisions.
- Cleanup status.
- Artifact digests and data origins.

Never write secret contents or sensitive file listings to public logs. For secret mounts, log secret ID/version and consumer instead of values.

### 12.2. Anomaly Detection

Indicators warranting investigation:

- Jobs requesting mounts outside the allowlist.
- Read-write mounts targeting sensitive host directories.
- Containers accessing unapproved sockets.
- Runners showing abnormal mount propagation.
- Workspaces or caches used across trust levels.
- Jobs reading out-of-scope credential files.
- Directories or symlinks changing between validation and use.
- Mounts lingering after job completion.
- Persistent runners containing leftover files or processes from prior runs.
- Artifacts produced from workspaces with uncontrolled writers.

Alerts should link to runner, workflow, repository, owner, and violated policy for operational triage.

### 12.3. Audit Evidence

Retain:

- Runner configurations and mount policy versions.
- Container/Pod admission policies.
- Image digests and security contexts.
- Resolved mount lists.
- File permission/ACL baselines.
- Cleanup results.
- Volume/secret access audit events.
- Isolation and path containment test reports.
- Exception approvals and expirations.

Evidence must specify timestamps and runner pools. Today's configuration does not prove last month's job ran under the same mount policy.

## 13. Testing Mount and Filesystem Boundaries

### 13.1. Risk – Control – Evidence Matrix

| Risk | Control | Test Method | Passing Evidence |
|---|---|---|---|
| Overly broad host path mount | Specific path allowlist | Attempt requesting parent or root mount in sandbox | Request rejected |
| Job writes to verified input | Read-only mount | Attempt creating, modifying, and deleting files via mount | Write operations denied |
| Symlink escapes workspace | Canonical paths and symlink policy | Create symlink pointing outside root | Access blocked |
| Path traversal | Path resolution and containment checks | Use `..`, absolute paths, and separator variants | Out-of-root paths rejected |
| Job reads another workspace | Dedicated workspaces and ACLs | Job A attempts accessing Job B's path | Unreadable |
| Cache poisoning | Cache namespaces by trust level | Untrusted job writes test cache targeting release | Release job does not restore that cache |
| Secret uploaded | Dedicated secret mount and upload allowlist | Create dummy secret in test job | Secret absent from artifacts |
| Docker socket exposed | No socket mount or dedicated daemon | Inspect mounts and test API from unauthorized job | Connection fails |
| `hostPath` widens privileges | Admission policy | Submit test Pod with `hostPath` outside allowlist | Pod rejected |
| Mount persists post-job | Cleanup and ephemeral runners | Cancel job mid-run and inspect runner | Runner cleaned or quarantined |
| Overly broad file permissions | UID/GID, modes, and ACLs | Inspect output and secret files | Accessible only to permitted principals |
| Unwanted mount propagation | Private propagation and namespaces | Attempt creating sub-mounts inside sandbox | Does not propagate to host/other jobs |

### 13.2. Testing Read-Only and Containment

Use a test directory containing dummy files:

- Job can read granted files.
- Job cannot modify or delete input files.
- Job can write to its dedicated output directory.
- Job cannot access parent or sibling workspaces.
- Symlinks pointing outside root are rejected.
- Special files and devices are blocked outside policy.
- Cleanup deletes temporary data properly without deleting retained artifacts.

Inspect permissions both inside containers and on the host. A file unwritable from a container can still be altered by another host process if the source is shared.

### 13.3. Sandbox Testing

Tests require:

- Dedicated runner pools and dummy data.
- No host root mounts or real credentials.
- CPU, memory, disk, and time limits.
- No potentially destructive payloads on production hosts.
- Observer presence and ability to abort tests.
- Collection of logs, mount metadata, and cleanup evidence.
- Deletion of test resources upon completion.

The goal is to prove policies block out-of-scope access paths, not to actively breach real systems.

## 14. Common Mistakes

**Mounting all of home or root to avoid missing-file errors.** Jobs can read host credentials and configurations. Mount only dedicated subdirectories.

**Assuming read-only mounts make data completely immutable.** Hosts or other mounts can still modify the underlying source. Govern all writers and verify digests.

**Using prefix strings to validate paths.** Symlinks, separators, and similarly named paths bypass naive checks. Resolve canonical paths and compare on directory boundaries.

**Blocking only `../` strings.** Fails against symlinks, encodings, junctions, or TOCTOU. Use path-aware APIs and verify post-resolution.

**Mounting the Docker socket for every build.** Sockets can hand over daemon control. Use isolated builders or dedicated pools.

**Sharing workspaces across jobs.** Data and files can linger or be altered by prior jobs. Dedicated workspaces and cleanup are mandatory.

**Sharing caches between pull requests and releases.** Untrusted jobs can poison data. Partition caches by trust level and verify dependencies.

**Using broad `hostPath` in Kubernetes.** Pods can read or modify node data. Prefer managed volumes and admission policies blocking `hostPath`.

**Running containers as root and privileged unnecessarily.** Host privileges and mounts become far more dangerous. Enforce non-root, dropped capabilities, and security profiles.

**Treating `noexec` as sufficient to stop code execution.** Interpreters can still read script contents. Reduce privileges, govern sources, and never execute untrusted data.

**Running cleanup only in the final workflow step.** Runner crashes or killed jobs skip that step. Combine runtime/controller cleanup and destroy unclean runners.

**Putting secrets in workspaces followed by wildcard uploads.** Credentials can leak into artifacts. Separate secret mounts and use output allowlists.

## 15. Self-Check List

Before putting runners or container jobs into service, confirm:

- [ ] Inventoried mount sources, destinations, types, modes, owners, and consumers.
- [ ] All host paths fall within explicit allowlists.
- [ ] Root, home, runner configs, credentials, and runtime sockets are not mounted for standard jobs.
- [ ] Paths are generated by trusted controllers, not derived from untrusted inputs.
- [ ] Paths are normalized and resolved before mounting or opening files.
- [ ] Symlinks, hard links, junctions, and race conditions are accounted for.
- [ ] Input mounts use read-only wherever possible.
- [ ] Write access applies strictly to dedicated workspaces/outputs.
- [ ] UID/GID, modes, ACLs, and `umask` are constrained.
- [ ] Containers run non-root and non-privileged unless needed.
- [ ] Docker sockets, devices, `procfs`, `sysfs`, and host mounts are restricted.
- [ ] Caches and workspaces are separated by repository/job/trust level.
- [ ] Secret mounts are isolated and excluded from upload/cache paths.
- [ ] `hostPath` is denied by default or governed by admission policies.
- [ ] Mount propagation and mount namespaces are configured appropriately.
- [ ] Runner cleanup is verified across success, failure, cancellation, and crashes.
- [ ] Artifacts are verified by digest/provenance before entering trusted stages.
- [ ] Mount metadata, policy decisions, and cleanup results are audited.
- [ ] Path traversal, symlink escape, read-only, and cross-job access tested in sandbox.
- [ ] Runbooks exist to isolate runners, revoke credentials, and rebuild machines upon suspected compromise.

## Conclusion

Restricting mounted paths and filesystem permissions is a core pillar of execution isolation. Every mount needs a clearly defined source, destination, owner, consumer, access mode, and lifecycle. Path allowlists, read-only inputs, isolated workspaces, minimal UID/GID permissions, symlink/path-containment checks, `hostPath` and socket restrictions, and verified cleanup minimize the risk of jobs reading or tampering with out-of-scope data. When mount policies are enforced at runtime and bound to workflow trust levels, runners can supply necessary build data without widening access to hosts, other jobs, or release environments.
