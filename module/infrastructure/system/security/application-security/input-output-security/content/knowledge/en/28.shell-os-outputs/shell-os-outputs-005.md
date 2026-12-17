# Restricting Process Privileges and Working Directories

A process running on behalf of an application can read files, write data, open network connections, spawn child processes, and invoke system programs within the privileges of its running identity. If a process handling untrusted data runs under an overly privileged account or operates inside an uncontrolled directory, an injection bug, parser flaw, or malicious file can escalate into unauthorized access on the server.

Restricting process privileges and working directories provides an operating system defense layer for shell processing, uploads, document conversion, archive extraction, file scanning, report generation, and background tasks. Applications should run under a dedicated least-privileged identity, use an explicitly configured working directory, separate read-only regions from writable regions, and constrain resources. These controls limit the blast radius when a command or library processing untrusted data is exploited.

## 1. Why Do Process Privileges Matter?

A process inherits its identity and access rights from how it is launched. On Linux/Unix, privileges typically depend on UID, GID, supplementary groups, capabilities, and MAC policies such as SELinux/AppArmor. On Windows, privileges depend on service accounts, access tokens, group memberships, ACLs, and isolation mechanisms such as restricted tokens or Job Objects.

If a web application runs as `root`, `LocalSystem`, or an administrator account, any command execution, file handling, or native library flaw can have a broad impact. A worker that only needs to read uploaded files and write conversion results should never have permission to read another service's secrets, modify application code, or administer the operating system.

Least privilege principles:

- Run each service or workload group under a dedicated identity whenever possible.
- Grant read/write/execute permissions only on directories and resources required for the task.
- Never grant administrative rights, write access to application code directories, or access to unrelated secrets.
- Separate privileges among web/API processes, file-processing workers, schedulers, and administrative tasks.
- Restrict network, device, socket, database, and child-process creation rights to actual needs.
- Review group memberships, ACLs, capabilities, and inherited permissions after every deployment change.

Input validation and avoiding shell injection remain mandatory controls. Least privilege is a damage-containment layer if another layer fails; it does not make string-concatenated commands safe.

## 2. Use Dedicated Identities; Do Not Run Services Under Privileged Accounts

For a document-processing worker, you can create a dedicated OS account such as `document-worker`. This account only needs permission to read input files in the staging area, write output files into the job directory, and invoke the specific deployed executable.

Avoid sharing a broadly privileged account across multiple services. If an API server and a worker share the same identity, a flaw in the worker inherits the API server's permissions, including reading configurations or credentials the worker does not need.

On Linux:

- Choose a UID/GID with no interactive login and no membership in privileged groups.
- Do not add workers to `sudo`, `docker`, `disk`, or system groups merely for operational convenience.
- If no special capabilities are needed, run with an empty capability set; if needed, grant only the specific capability.
- Do not run setuid binaries or invoke `sudo` with request-derived parameters.

On Windows:

- Use virtual service accounts, service SIDs, gMSAs, or dedicated service accounts per deployment model.
- Grant NTFS ACLs only on the specific directories needing read/write; avoid `Modify`/`Full Control` across entire drives.
- Never run services as `LocalSystem` or an Administrator account unless the feature explicitly requires those privileges.
- Consider restricted service tokens, AppContainer, or Windows Job Objects when suited to the workload.

Service accounts must have clear lifecycle management: owner, permissions, secrets, rotation, logs, and revocation procedures. Never embed service account passwords in scripts or configuration files readable by application users.

## 3. The Working Directory Is Part of the Trust Boundary

The working directory (CWD) is the current directory a process uses to resolve relative paths. It affects opening files, creating files, loading configs, locating modules, writing logs, and launching child programs.

If CWD is unspecified, a process can inherit a directory from the service manager, launching shell, or a prior request/job's directory. This behavior easily varies across local, staging, and production environments.

Risks when CWD is uncontrolled:

- The program accidentally reads config or data files from an unexpected directory.
- Output is written into source code directories, public directories, or locations that can be downloaded directly.
- A user-created file shares a name with a file the program looks up relatively, causing shadowing or loading unintended content.
- Extraction or conversion tasks write files outside the workspace.
- Child processes inherit an inappropriate CWD and use unintended relative paths.

Explicitly set CWD in the service configuration and on every child process spawn. Use absolute paths for executables and critical config files. Never use an upload directory or user-writable directory as the CWD of a privileged process.

## 4. Separate Code, Input, Temporary, and Output Directories

A typical layout isolates regions by permissions:

~~~text
/srv/app/
  bin/                 # executables and code; not writable at runtime
  config/              # configuration; modifiable only by admin identity
  staging/             # received input files; restricted read permissions
  jobs/
    <job-id>/          # isolated directory per job, never shared
  output/              # verified results, read permissions per application
  logs/                # system-managed logs
~~~

Goals of this separation:

- Code and configuration cannot be overwritten by data-processing processes.
- Input files cannot be executed or served directly from the web root.
- Each job has its own directory, preventing one job from reading/writing another job's files.
- Temporary data can be cleaned up upon completion or expiration.
- Output is moved to the publishing region only after verifying content and permissions.

Parent directories must have appropriate ownership and permissions. For example, on Linux, the job region may belong to the worker identity with owner-only access; the configuration directory belongs to the deployment account and grants the worker read access only if needed. On Windows, use equivalent ACLs rather than relying on directory naming.

Never place temporary write areas inside executable directories or public web directories. If output downloads are needed, use an authorized endpoint to stream files from private storage.

## 5. Create an Isolated Working Directory Per Job

Never use a single shared writable directory across all requests if jobs can run concurrently or have different trust levels. Create a randomized directory, restrict access permissions, and clean up after the job finishes.

Node.js example on POSIX systems:

~~~js
import { mkdtemp, chmod, rm } from 'node:fs/promises';
import { join } from 'node:path';

const jobsRoot = '/srv/app/jobs';
const jobDir = await mkdtemp(join(jobsRoot, 'job-'));

try {
  await chmod(jobDir, 0o700);
  // Place input/output for this specific job inside jobDir.
  await runJob({ cwd: jobDir });
} finally {
  await rm(jobDir, { recursive: true, force: true });
}
~~~

`jobsRoot` must be a fixed directory created by administrators with appropriate permissions; never take it from requests. `mkdtemp` generates a unique directory name, while effective permissions must be verified per runtime/OS. Cleanup must run only on the created job path confirmed to be under the jobs root; never construct deletion paths from user input.

If a job needs to retain output, move the verified file to destination storage via a controlled operation before cleaning up the working directory. Quotas and maximum lifetimes can be enforced on job directories to prevent temporary file accumulation.

## 6. CWD Does Not Replace Path Validation

Setting CWD to a safe directory does not prevent all path traversal. Absolute paths like `/etc/...` or `C:\...` can still point outside CWD if the process has permissions; `..` can traverse up parent directories; symbolic links or reparse points can lead elsewhere.

When receiving filenames or relative paths from users:

- Prefer generating random internal filenames and storing original names separately as metadata.
- Accept only a required character set/naming format; reject separators and control characters if the field is strictly a filename.
- Resolve the intended path under a fixed base directory and verify the result remains inside the permitted boundary.
- Never follow symbolic links/reparse points against policy; use platform-appropriate safe file-opening APIs when race conditions are a risk.
- Use exclusive file-creation operations to avoid overwriting existing files.
- Keep filesystem permissions minimal so even if path checks fail, the process cannot write to sensitive areas.

Basic containment check example in Node.js:

~~~js
import path from 'node:path';

function resolveUnder(baseDir, relativeName) {
  if (typeof relativeName !== 'string' || path.isAbsolute(relativeName)) {
    throw new Error('Expected a relative path');
  }

  const base = path.resolve(baseDir);
  const target = path.resolve(base, relativeName);
  const relative = path.relative(base, target);

  if (relative === '' || relative === '..' ||
      relative.startsWith(`..${path.sep}`) || path.isAbsolute(relative)) {
    throw new Error('Path escapes the allowed directory');
  }

  return target;
}
~~~

This is a containment check at the normalized-path level; it does not completely solve symbolic links, reparse points, or races between check and file open. For untrusted files, combine server-generated names, isolated directories, OS permissions, and platform-appropriate symlink-resistant file-open APIs. Do not treat `path.resolve` as a sandbox.

## 7. Launch Child Processes with Fixed CWD and Environment

When invoking system programs, use APIs accepting separate executable and argument arrays; avoid building a command string for a shell to parse. Specify the executable via an absolute path, `shell: false`, fixed CWD, and an environment allowlist.

Node.js example:

~~~js
import { spawn } from 'node:child_process';

const child = spawn(
  '/usr/local/libexec/document-worker',
  ['--input', inputPath, '--output', outputPath],
  {
    cwd: jobDir,
    shell: false,
    env: {
      PATH: '/usr/bin:/bin',
      LANG: 'C.UTF-8',
      HOME: '/var/empty/document-worker',
      TMPDIR: jobDir
    },
    stdio: ['ignore', 'pipe', 'pipe']
  }
);
~~~

`inputPath`, `outputPath`, and `jobDir` must be generated/validated from server-side job state, never concatenated arbitrarily from requests. `PATH`, `HOME`, `TMPDIR`, and locale are set explicitly to reduce influence from inherited environments. Depending on the tool, additional fixed environment variables may be required; add only genuinely necessary variables.

On POSIX, Node.js `spawn` supports `uid` and `gid` options in appropriate environments, though changing identity may require parent process privileges. Prefer starting the service from the beginning under an unprivileged account via the service manager; if workers need distinct identities, use a supervisor or explicitly managed OS mechanism. On Windows, configure service/task identities and ACLs instead of relying on POSIX `uid`/`gid`.

Never pass `PATH`, `LD_PRELOAD`, `PYTHONPATH`, `NODE_OPTIONS`, `HOME`, or runtime-control variables from requests. Inherited environments can change which executable is resolved, which modules load, native libraries, or configuration files.

## 8. Restrict Write Permissions and umask

A process typically does not need write access everywhere it has read access. Grant write permissions only to specific job, output, or cache areas. Code, binaries, libraries, configurations, and secrets should remain read-only to the runtime.

On POSIX, `umask` restricts default permissions when creating files/directories. A service can set a strict umask such as `077` so new files are accessible only by the owner according to the requested mode, then configure deliberate group access if needed. `umask` does not alter existing file permissions and does not replace `chmod`/ACLs.

Example systemd configuration for a dedicated worker:

~~~ini
[Service]
User=document-worker
Group=document-worker
WorkingDirectory=/srv/app/jobs
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/srv/app/jobs /srv/app/output
CapabilityBoundingSet=
~~~

This is a hardening example that must be adapted to the actual service. Directories must exist with proper ownership/permissions; `ReadWritePaths` opens only the necessary writable areas when `ProtectSystem=strict` is enabled. An empty `CapabilityBoundingSet=` drops Linux capabilities; if the application needs a specific capability, grant only that capability rather than dropping all controls. Test the service after enabling sandboxing because some applications need access to additional sockets, libraries, or runtime directories.

## 9. Restrict Process and Child Process Capabilities

A compromised process can spawn additional processes, open many files, exhaust CPU/memory, or hold connections open. Filesystem permissions alone are insufficient to prevent resource exhaustion.

Consider restricting:

- CPU time or CPU quota.
- Memory and swap.
- Process/thread count and file descriptor/handle count.
- Job runtime and I/O wait time.
- Input/output file sizes and total job directory storage.
- Concurrent jobs per user/tenant.
- Network egress and socket access.

On Linux, cgroups/systemd can limit CPU, memory, tasks, and I/O; seccomp can reduce the system call surface; SELinux/AppArmor can restrict resource access by policy. On Windows, Job Objects can enforce process, memory, and CPU time limits; ACLs and token restrictions constrain accessible resources.

Application timeouts must terminate the entire process group/job tree when tools spawn subprocesses. Killing only the parent process can leave child processes running. Use platform-appropriate supervisor mechanisms and confirm termination status before cleaning up the job directory.

## 10. Containers and Sandboxes Are Additional Layers

Containers help isolate filesystems, process namespaces, networking, and resource limits, but do not automatically guarantee security. Never run containers as root unnecessarily; drop capabilities, use a read-only root filesystem, mount only the specific job directory, limit CPU/memory/PIDs, and enforce network policies.

Avoid mounting the Docker socket, broad host filesystems, or host secrets into untrusted workers. Containers share the kernel with the host; for high-risk workloads or where stronger boundaries are needed, consider sandboxes/VMs or isolated processing services.

The working directory inside a container must still be explicitly configured. A container with a safe CWD but a broad read-write `/host` mount can still write to the host according to the mount and UID mapping.

## 11. Safe File and Job Operation Workflow

A file-processing pipeline can follow these steps:

1. API authenticates the sender and verifies upload permissions.
2. File is written to staging with a server-generated name outside the web root.
3. Dedicated worker receives a job ID, verifies ownership, and reads the exact staging file.
4. Worker runs under an isolated identity, isolated CWD, restricted filesystem write scope, and resource quotas.
5. Output is written to an isolated job directory, then verified for format, size, and outcome.
6. Publishing service moves verified output to destination storage.
7. Temporary input/output files are cleaned up per retention policy and required audit events are logged.

Separating workers from the API server reduces the privileges of components parsing complex formats. If a worker is compromised, the attacker remains constrained by the worker's identity, mounts, CWD, network policy, and quotas.

## 12. Logging and Error Handling

Logs should record the job ID, configured executable, duration, exit code, triggered resource limits, and processing outcome. Never log full environments, commands containing secrets, file contents, or tokens. Child process output is untrusted data; when displayed on dashboards, render as text and bound length.

Do not include stack traces, secret paths, or ACL details in client responses. When a process fails, record an internal error code and return a generic message with a request/job ID. Clean up temporary directories using the paths originally created and never use paths from logs or requests to delete files.

Monitor anomalies such as workers attempting to write outside job directories, spawning excessive processes, opening unnecessary network connections, consuming excessive CPU/memory, or repeatedly failing file access. Audit permissions and working directory configurations after service account or deployment changes.

## 13. Common Implementation Mistakes

| Mistake | Risk | Appropriate Fix |
|---|---|---|
| Running web/worker as `root` or `LocalSystem` | A single flaw can seize broad host privileges | Dedicated identity, least privilege |
| Sharing an identity across services | A flaw in one service accesses another service's resources | Separate service accounts and ACLs |
| Not setting CWD | Behavior depends on where the service manager/shell starts | Configure `WorkingDirectory` explicitly |
| Using upload directory as CWD | User files can shadow configs/modules or affect relative files | Dedicated server-managed CWD |
| Writing output into code/web root | Can overwrite code or serve unverified files | Separate code, staging, job, and output |
| Assuming CWD blocks `../` or absolute paths | Path traversal and symlinks can still escape directories | Containment checks, symlink protection, and OS permissions |
| Inheriting full environment | `PATH`/runtime variables can alter executables or modules | Environment allowlist |
| Killing only parent process | Child processes can keep running | Manage process groups/job trees |
| Treating containers as absolute boundaries | Broad mounts, capabilities, or sockets can expose the host | Drop privileges, read-only mounts, and appropriate sandboxes |

## 14. Implementation Checklist

- [ ] Run each service/worker under a dedicated, unprivileged identity.
- [ ] Review UID/GID, supplementary groups, Windows tokens, service SIDs, and ACLs.
- [ ] Do not grant administrative privileges, `sudo`, capabilities, or unnecessary secret access.
- [ ] Configure an absolute, pre-existing, system-managed working directory.
- [ ] Separate read-only code/configs from writable staging, job temp, and output directories.
- [ ] Create an isolated directory per job with owner-only permissions or equivalent ACLs.
- [ ] Use server-generated filenames; check path containment and handle symlinks/reparse points.
- [ ] Use absolute executables, argument arrays, `shell: false`, and environment allowlists.
- [ ] Limit files, CPU, memory, process counts, runtime duration, and network egress.
- [ ] Ensure timeouts terminate the entire process tree before cleaning up the job directory.
- [ ] Consider systemd hardening, SELinux/AppArmor, seccomp, Windows Job Objects, or container sandboxes.
- [ ] Never mount broad host filesystems/sockets/secrets into workers.
- [ ] Log job IDs and redacted results; treat `stdout`/`stderr` as untrusted data.
- [ ] Test actual permissions under the runtime identity rather than checking configs only on paper.

Restricting process privileges and working directories narrows the resources an untrusted-data handling flaw can reach. Run workloads under dedicated identities, set explicit CWDs and job directories, keep code/configs read-only, constrain filesystems and resources, and manage child processes too. Combining these OS controls with input validation, parameterized command execution, and file checks significantly reduces the impact of injection or parser vulnerabilities.
