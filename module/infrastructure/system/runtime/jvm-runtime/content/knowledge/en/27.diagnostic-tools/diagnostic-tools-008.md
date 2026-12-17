# Attach Conditions by Account, Permissions, and Process Namespace

Tools such as `jcmd`, `jstack`, and certain Attach API clients must connect directly to a running JVM process on the same operating system. This mechanism is commonly called local attach. Seeing a PID in a process listing does not mean attach will succeed: the tool must also have the appropriate user identity and permissions, see the exact process in the same PID namespace, reach the JVM's communication channel, and the target must permit attach.

In Linux/container environments, errors commonly occur when commands run under a different account, host PIDs are confused with container PIDs, user namespaces map UIDs differently, or temporary directories/attach sockets are not shared. On Windows, process access rights, account identity, sessions, and named pipe mechanisms also play a role. Additionally, a JVM may be launched with its attach mechanism disabled, or a hardened environment may block the required operations.

This lesson explains attach conditions across accounts, permissions, and namespaces; how to verify the right PID and user; differences between host and container; platform-specific constraints; how to troubleshoot errors without over-broadening permissions; and alternative observation options when attach is unavailable.

## Learning Objectives

After this lesson, you will be able to:

1. Explain local attach and the role of the Attach API in JVM tools.
2. Distinguish process discovery from permission to attach to a process.
3. Identify the account, UID/GID, and permissions of a target JVM.
4. Understand the roles of PID namespaces and user namespaces in containers.
5. Inspect accessibility of temporary directories and attach channels on Linux/Unix.
6. Recognize permission and session factors on Windows.
7. Distinguish errors caused by wrong PID, wrong user, disabled attach, and OS/container restrictions.
8. Understand the effect of `-XX:+DisableAttachMechanism`.
9. Use `jcmd` with the right user and namespace to verify attach.
10. Safely resolve permission, socket, and timeout errors.
11. Choose alternative telemetry when attach is disabled.
12. Design production diagnostic permissions following the least-privilege principle.

## 1. What Is Local Attach?

### 1.1. Tools Send Requests Directly to the JVM

`jcmd` uses the JVM's attach mechanism to ask the target process to execute diagnostic commands. Requests can include:

- Returning VM version, uptime, and JVM flags.
- Listing supported diagnostic commands.
- Printing thread dumps.
- Viewing heap information or class loader statistics.
- Controlling certain JFR recordings.
- Performing other diagnostic tasks advertised by the runtime.

The tool runs in a separate process. It must locate and open the target JVM's communication channel, send the command, and receive the result.

### 1.2. Attach Is Local OS-Level Access

Local attach is not a network connection like remote JMX. The tool requires process access and local OS IPC mechanisms. Accordingly, the following factors can determine success:

- Identity of the user running the tool.
- Identity and permissions of the target JVM.
- PID visible in the current namespace.
- IPC/socket/named pipe channel created by the JVM.
- JVM attach configuration.
- Security policies of the OS, container, or runtime.

A remote JMX endpoint may work while local attach fails, because the two mechanisms use different access paths and policies.

### 1.3. Attach Does Not Mean Root Privilege

In typical setups, tools should run under the same service account that launched the JVM. Running as root or administrator is not the default fix for every attach error.

Broadening privileges expands the scope of actions possible on the process and diagnostic data. First determine the exact condition blocking attach.

### 1.4. Discovery Differs from Attach

`jcmd -l` or `jps -l` can list JVM processes visible to the tool. That is the discovery step. Only an actual command like `jcmd <pid> help` tests the ability to communicate with the target process.

Several cases can occur:

- The PID appears, yet attach is rejected.
- The PID does not appear due to namespace or discovery permissions, even though the process exists.
- The PID has been reused for another process.
- The tool and target observe different PIDs.

Therefore, do not use discovery output as sole proof that attach permission is granted.

## 2. Components of Attach Conditions

### 2.1. Four Layers to Check

Attach can be analyzed across four layers:

1. **Process identity:** Is the PID right and is the target still running?
2. **User identity and permission:** Does the tool have appropriate OS permissions to communicate with the target?
3. **Namespace and IPC visibility:** Can the tool see the target's PID and attach channel?
4. **JVM policy and support:** Does the target support and permit attach?

A command succeeds only when all required conditions are satisfied.

### 2.2. Condition Matrix

| Layer | Condition | Failure Symptoms |
|---|---|---|
| Process | Exact PID, process alive | No such process, wrong process |
| User/permission | Matching account and permissions | Operation not permitted, permission denied |
| Namespace/IPC | Same PID view and visible socket/pipe | Socket not found, process not listed |
| JVM policy | Attach supported and not disabled | AttachNotSupportedException, attach disabled |
| Runtime/tool | Compatible tool and command available | Command not supported, protocol error |
| Process health | Target still responsive | Attach timeout, listener unresponsive |

Not every error message points uniquely to a single layer. Use process metadata, logs, and low-impact tests to narrow down the cause.

## 3. JVM Account and jcmd Account

### 3.1. Same User Identity Principle

On many Unix-like HotSpot setups, attach is designed for tools running under the same user identity as the target JVM. This usually means the same effective UID or a permission relationship allowed by the OS.

Example:

- JVM runs under account `appsvc`.
- Operator runs a shell under account `operator`.
- `operator` lacks permission to access `appsvc`'s IPC.
- `jcmd <pid> help` may be denied even though the PID is visible.

The appropriate approach is usually to run the command under the service account that started the JVM following an approved procedure.

### 3.2. Identifying the JVM User on Linux

You can inspect the owner and UID of a process:

~~~bash
ps -o pid=,ppid=,user=,uid=,group=,gid=,comm= -p <pid>
~~~

Check current user:

~~~bash
id
whoami
~~~

Compare the shell's user/UID against the process. Do not compare display names alone; container user namespaces can map UIDs differently between container and host.

### 3.3. Running jcmd Under the Service Account

If permitted by organizational policy, run commands as the user owning the JVM:

~~~bash
sudo -u appsvc -- jcmd <pid> help
~~~

Account names and sudo syntax depend on the system. Some environments require setting `PATH`/`JAVA_HOME` to invoke the right JDK tool. Use the absolute path to `jcmd` if multiple JDKs exist.

Do not use `sudo jcmd` as a knee-jerk reaction. Root may bypass certain checks yet will not solve wrong PID namespaces, unshared sockets, disabled attach, or unsupported targets.

### 3.4. Effective UID and Real UID

On Unix, a process can have a real UID, effective UID, and saved UID. OS policies and the attach mechanism may inspect these identities. Setuid programs or processes switching users may behave differently.

In complex cases, inspect OS process details and platform-specific documentation. Do not try changing the owner or permissions of attach sockets to force a command to work.

### 3.5. Group Membership Is Not Always Enough

An operator belonging to the same group as the service does not guarantee attach permission. IPC sockets/files may allow owner-only access; the OS may also verify process credentials or signal permissions.

Do not add group memberships or widen socket file modes without understanding the mechanism and policy.

## 4. Operating System Permissions

### 4.1. Permissions on Unix-like Systems

On Linux/macOS and other Unix-like OSes, attach typically relies on OS-specific mechanisms to locate the target and communicate via IPC. Relevant permissions can include:

- Permission to read process information.
- Permission to send signals or wake up the listener.
- Permission to access the attach socket/file.
- Permission to access the temporary directory.
- Kernel process-protection policies.

Details differ between Linux, macOS, and other Unix variants. Do not apply one single permission rule across all platforms.

### 4.2. Do Not Open Permissions for All Users

Do not use commands like:

~~~bash
chmod 777 /tmp
chmod 666 /tmp/.java_pid<pid>
~~~

These are examples of overly broad permissions that can weaken process protection. Never modify attach socket or system directory permissions to force attach to succeed.

Instead, verify user, namespace, ownership, and OS policies. If configuration changes are needed, perform them via controlled administrative procedures.

### 4.3. Process Visibility and `/proc`

On Linux, policies such as the `hidepid` mount option on `procfs` can restrict viewing processes of other users. Kernel policies, LSMs like SELinux/AppArmor, or sandboxes can further restrict process-related operations.

A process missing from discovery tools may be hidden by visibility restrictions rather than stopped.

### 4.4. Signal and ptrace Policies

Some attach operations may require OS-level interaction with the target process. Signal permissions, ptrace policies, Yama, or security modules can affect this depending on implementation path and version.

Do not assume every attach error is caused by `ptrace_scope`; use error messages and OS evidence to identify the exact policy blocking access.

### 4.5. SELinux, AppArmor, and Sandboxes

SELinux/AppArmor profiles or sandbox policies can block IPC, signals, filesystem access, or process metadata. If suspected, check audit logs and policy denials from the security subsystem.

Do not disable SELinux/AppArmor system-wide to run a single diagnostic command. If an exception is needed, make a narrow, reviewed, time-bounded change following platform procedures.

## 5. Attach Mechanism on Linux and Unix

### 5.1. Local Communication Channel

HotSpot on Unix-like systems typically uses files/sockets in the temporary directory to support attach. Exact names and locations depend on implementation, OS, and runtime configuration.

On many Linux HotSpot builds, you may encounter sockets such as `/tmp/.java_pid<PID>` and trigger files such as `.attach_pid<PID>`. These are common implementation details, not a stable interface for applications to manipulate directly.

### 5.2. Attach Listener May Start On Demand

Some HotSpot JVMs initialize the attach listener upon receiving the first request. Consequently, the first attach can be slower than subsequent ones.

Trigger files or listener activity may occur during initialization. The tool is responsible for executing the protocol; do not manually create, delete, or edit trigger/socket files to control the listener.

### 5.3. Temporary Directory Must Be Visible

If the tool and JVM live in different filesystem namespaces, they may see two different `/tmp` directories. If the target has its socket in a private `/tmp` while the tool looks in the host's `/tmp`, attach can fail.

Check:

- Do the target and tool share the same mount namespace?
- Is the temporary directory shared?
- Does the user have access permissions to the directory and socket?
- Is there a read-only mount or cleanup policy deleting sockets?
- Is the process using a different temp directory per its implementation?

Do not assume the socket always sits at one fixed path. Inspect paths only when justified and do not modify them directly.

### 5.4. Stale Sockets or Process Restarts

If a process terminates abnormally, stale IPC files may remain in some situations. The PID can later be reused. A stale socket does not prove the target is alive or belongs to the same JVM.

Verify PID, process start time, and owner before drawing conclusions. Do not delete sockets based solely on filename; let the tool/runtime or administrative procedures handle stale artifacts.

### 5.5. StartAttachListener and DisableAttachMechanism

Some HotSpot builds support listener-related startup options such as `-XX:+StartAttachListener`. This option can request the listener to be ready earlier, though it should be confirmed in the documentation of the JDK in use.

`-XX:+DisableAttachMechanism` disables the attach mechanism. When this option is enabled, local attach tools like `jcmd` may not work. This is a startup decision; it cannot be overcome by changing socket permissions.

## 6. PID Namespaces in Containers

### 6.1. One Process Can Have Multiple Visible PIDs

Containers typically use PID namespaces. The same JVM can appear as:

- PID 1 inside the container.
- A different PID on the host.
- Another PID inside a nested namespace.

`jcmd` needs the PID identifiable within its own environment/namespace. Using a host PID inside a container or a container PID from the host can lead to "no such process" or targeting the wrong process.

### 6.2. Checking PIDs from the Right Perspective

On the host:

~~~bash
ps -ef | grep '[j]ava'
~~~

Inside the container:

~~~bash
docker exec <container> ps -ef
docker exec <container> jcmd -l
~~~

These commands are Docker examples; other runtimes have equivalent syntax. Confirm the PID in the exact namespace before attaching.

### 6.3. Running jcmd Inside the Container

A common approach is running the tool in the same container/namespace as the JVM:

~~~bash
docker exec -u <uid>:<gid> <container> jcmd <pid-in-container> help
~~~

Conditions:

- The image contains `jcmd` or compatible JDK diagnostic tools.
- The user inside the container has permissions matching the JVM.
- Tool and target see the same process namespace.
- Filesystem/temp IPC is aligned.
- The JVM permits attach.

Do not assume every container image includes a JDK; minimal production images often contain only a runtime.

### 6.4. Diagnostic Sidecars

Some platforms use sidecars or ephemeral debug containers to provide diagnostic tools. A sidecar can attach only if configured to share the required namespaces/IPC and permissions.

Merely being in the same pod does not guarantee seeing the same PIDs or sockets. Check settings such as process namespace sharing, mounts, and user mappings per platform.

### 6.5. PID Namespace Alone Does Not Solve User Namespace

Even when the tool and target see the same PID, UIDs may be mapped differently across user namespaces. Identical usernames in two containers do not guarantee identical numeric UIDs on the host.

Compare UID/GID mappings and actual permissions. Never rely solely on account names.

## 7. User Namespaces and UID Mapping

### 7.1. UID Inside Container vs. on Host

A container can map an internal UID to a different UID on the host. For instance, UID 1000 inside a container might map to UID 101000 on the host.

If `jcmd` runs on the host as UID 1000 while the JVM corresponds to host UID 101000, the OS may treat them as two distinct users even if the account names look the same in both environments.

### 7.2. Checking the Mapping

Inside the container, you can inspect:

~~~bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

On the host, check process credentials and user namespace configuration using platform administration tools. Do not alter mappings just for a single attach attempt.

### 7.3. Root Inside Container Is Not Root on Host

Root inside a user namespace may lack root privileges on the host. Therefore, running `jcmd` as UID 0 inside a container does not guarantee permission to access processes or IPC outside the namespace.

Conversely, host root has broader privileges yet can still be restricted by container boundaries, security policies, or disabled attach. Do not use host root as a default workaround.

## 8. Mount Namespaces, `/tmp`, and Filesystem Boundaries

### 8.1. Same PID Does Not Guarantee Same IPC

A tool may see a target PID via one namespace yet not see the filesystem path or socket the JVM uses for attach. PID namespaces and mount namespaces are separate concepts.

For attach to succeed, you need both the right process identity and the right IPC channel per implementation. Sharing the PID namespace without sharing required filesystem resources can still fail.

### 8.2. Checking Mount Namespaces

On Linux you can compare namespace links:

~~~bash
readlink /proc/<pid>/ns/pid
readlink /proc/<pid>/ns/mnt
readlink /proc/self/ns/pid
readlink /proc/self/ns/mnt
~~~

Use this information solely to understand the environment. Permission to read `/proc` depends on policy. Do not arbitrarily alter namespaces or mounts in production.

### 8.3. Isolated Temp Directories

If the JVM uses an isolated temp directory, the attach socket may reside in a location invisible to the tool. The right solution is to run the tool in a compatible environment or use a debug mechanism supported by the platform.

Do not copy socket files across namespaces; IPC sockets do not behave like regular data files.

### 8.4. Read-Only Filesystems and `tmpfs`

A container may mount its root filesystem read-only while using a private `tmpfs` for `/tmp`. The attach listener needs to be able to create its IPC channel per implementation. If the temp path is unwritable or sockets cannot be created, attach can fail.

Inspect runtime/container configuration and error logs. Do not open permissions across the entire filesystem; only adjust mount/temp policies when approved and justified.

## 9. Attach Conditions on Windows

### 9.1. Process Identity and Access Rights

On Windows, HotSpot uses platform IPC mechanisms typically involving named pipes and ACLs. The account running `jcmd` requires appropriate permissions to communicate with the target JVM.

Check current account:

~~~powershell
whoami
whoami /user
~~~

Check process:

~~~powershell
Get-CimInstance Win32_Process -Filter "ProcessId = <pid>" |
    Select-Object ProcessId, ParentProcessId, Name, ExecutablePath, CommandLine
~~~

Command lines can contain sensitive information; avoid saving or sharing unreviewed output.

### 9.2. Same User and Session

Processes running under a service account, scheduled task, or Windows service may belong to a different session/security context than an operator's terminal. Running a tool from a desktop session does not necessarily grant permission to attach to a service process.

Follow administrative procedures to run diagnostics under the proper identity. Do not change service accounts or run an elevated terminal purely to try your luck.

### 9.3. Integrity Level and Elevation

Windows enforces privilege boundaries such as standard user, elevated administrator, and service accounts. A higher-integrity process may disallow manipulation by a lower-integrity process. However, elevation will not fix causes like wrong PID, disabled attach on the target JVM, or tool/runtime mismatches.

If elevated privileges are required, follow policy, record the purpose, and limit duration.

### 9.4. Named Pipes and Local Endpoints

The Windows attach implementation uses different IPC mechanisms from Unix sockets. Do not apply instructions about checking `/tmp/.java_pid<PID>` to Windows.

Do not manually create, delete, or alter named pipe ACLs by guesswork. Verify process identity, session, permissions, and the JVM/JDK tool's error messages.

## 10. JVM Policy Can Disable Attach

### 10.1. DisableAttachMechanism

HotSpot provides the option:

~~~bash
-XX:+DisableAttachMechanism
~~~

When enabled at JVM startup, the attach mechanism is disabled. Tools relying on local attach such as `jcmd` may fail to connect.

This can be a deliberate hardening choice in sensitive environments where organizations disallow dynamic diagnostic attach.

### 10.2. Cannot Be Re-Enabled with `chmod`

If attach is disabled by a JVM option, changing permissions, switching users, or touching sockets will not make the listener work. You must change startup configuration and restart through a controlled procedure, if policy allows.

Before restarting, identify alternative telemetry and how to preserve needed evidence.

### 10.3. Dynamic Attach and Dynamic Agent Loading Are Distinct Concepts

Local attach can be used for many diagnostic commands. Dynamic agent loading is a separate capability that allows loading agents into a running JVM.

JDKs may enforce separate warnings or policies for dynamic agent loading. Do not infer that agent-loading warnings mean all of `jcmd` is disabled, or vice versa. Check options and messages for your exact JDK.

### 10.4. Attach Listener Startup

Some HotSpot builds initialize the listener on demand; some can be configured to start the listener earlier. The fact that a listener is not yet initialized right after startup does not necessarily mean attach is disabled.

If the first attach times out, inspect process health, logs, and configuration before retrying. Do not hammer attach continuously while the process is overloaded.

## 11. Tools and Runtime Versions

### 11.1. Use Compatible Tools

Use a JDK toolchain compatible with the target JVM, especially across major versions or vendors. Differences in protocols, command sets, and implementations can affect diagnostic capabilities.

Check:

~~~bash
jcmd -h
jcmd <pid> VM.version
jcmd <pid> help
~~~

If attach has not succeeded yet, `VM.version` cannot run; use OS/process metadata or startup logs to identify the target.

### 11.2. Minimal JDK Without `jcmd`

Production containers may include only a runtime image without diagnostic tools. Do not copy an arbitrary binary from the host into the container and assume compatibility.

Options:

- Use a debug image built from the same JDK distribution.
- Use an ephemeral diagnostic container per platform standards.
- Use JDK tools approved by the organization.
- Rely on pre-configured telemetry such as GC logs/JFR startup recordings.

### 11.3. Unsupported Command Differs from Attach Failure

If `jcmd <pid> help` succeeds yet a specific command is missing from the list, that is a command availability issue, not necessarily an attach permission issue.

Distinguish:

- Attach transport error: failed to communicate with the JVM.
- Unknown diagnostic command: communicated, yet the target does not advertise that command.
- Invalid argument: command exists, yet syntax/options are invalid.
- Command execution failure: JVM received the request, yet execution failed.

Accurate classification prevents unnecessary permission changes.

## 12. Safe Attach Verification Workflow

### 12.1. Step 1 — Identify the Process

Get the PID from the service manager/container runtime or OS. Confirm executable, start time, owner, and instance.

Linux:

~~~bash
ps -o pid=,ppid=,user=,uid=,comm= -p <pid>
~~~

Windows:

~~~powershell
Get-Process -Id <pid>
~~~

### 12.2. Step 2 — Identify Tool Identity

Linux:

~~~bash
id
whoami
~~~

Windows:

~~~powershell
whoami
whoami /user
~~~

If identity differs from the target, use the service account via an approved procedure.

### 12.3. Step 3 — Confirm Namespace

If the target is in a container:

- Determine both the container PID and host PID.
- Determine which namespace the tool is running in.
- Check user namespace/UID mappings.
- Check mount/temp IPC visibility.
- Use `container exec` or a properly configured diagnostic sidecar.

Do not use a PID from a different namespace's viewpoint.

### 12.4. Step 4 — Confirm JVM Permits Attach

Check startup arguments or runtime configuration for `-XX:+DisableAttachMechanism`. If you cannot view the command line, consult deployment configuration and accessible startup logs.

Do not try to bypass policy by editing IPC files or escalating privileges outside procedure.

### 12.5. Step 5 — Run a Low-Impact Command

Once the exact PID and identity are confirmed:

~~~bash
jcmd <pid> help
~~~

If successful, verify version and command set. Only then select specific commands, read help, and evaluate impact.

### 12.6. Step 6 — Record Results

Record:

- PID/namespace.
- Target user and tool user.
- JDK vendor/version.
- Command and exit status.
- Timestamp.
- Full error message.
- Permission or configuration changes if any.
- Output path and collected data.

Do not log secrets or unfiltered command lines into public tickets.

## 13. Diagnosing Common Attach Errors

### 13.1. Process Does Not Appear in `jcmd -l`

Possible causes:

- Different user.
- Different PID namespace.
- Process discovery restricted.
- Target is not a JVM supported by the tool.
- JDK tool cannot see the process's environment.
- Process has terminated.

Remediation: verify the process with the OS/container runtime, run discovery in the right namespace, and use the exact PID. Do not conclude the process does not exist solely from `jcmd -l`.

### 13.2. No Such Process

Often seen when the PID is wrong, the process has exited, or the PID was taken from a different namespace. Check PID mapping and process start time. PIDs can be reused, so confirm command/executable, not just the PID number.

### 13.3. Operation Not Permitted / Permission Denied

Check:

- Tool user and target user.
- UID/GID mappings.
- IPC/socket permissions.
- OS policies, SELinux/AppArmor, or sandboxes.
- Platform process/signal permissions.
- Container user namespaces.

Only adjust permissions after identifying the specific policy. Never use `chmod 777` or disable security modules system-wide.

### 13.4. Unable to Open Socket File

On Unix-like systems, causes may include:

- Tool cannot see the target's temp directory.
- Socket does not exist or is unreachable.
- User lacks permission.
- Different namespaces.
- Attach listener not yet initialized.
- Process stopped or stale IPC artifacts exist.

Confirm environment and permissions; let the JVM/tool manage socket lifecycles. Do not manually copy or modify sockets.

### 13.5. AttachNotSupportedException

The target JVM may not support the Attach API, attach mechanism may be disabled, platform may lack support, or the process lives in an environment the provider cannot reach.

Verify JDK/vendor, startup flags, and platform. If attach is disallowed by policy, fall back to pre-configured telemetry.

### 13.6. Attach Timed Out

Can be caused by:

- JVM is overloaded or unresponsive.
- Attach listener is initializing.
- IPC channel blocked.
- Incompatible tool.
- Timeout too short in a slow environment.
- Process shutting down or hung.

Do not send repeated attach requests rapidly. Collect CPU/process state and retry under control after confirming the target is alive.

### 13.7. jcmd Succeeds Yet Specific Command Fails

If `help` works but a specific command errors out, check command support, syntax, prerequisites, impact, and file write permissions. This is a command execution error after attach, not necessarily an attach transport failure.

## 14. Hardening and Granting Diagnostic Permissions

### 14.1. Dedicated Service Account

Run each service under its own dedicated account, not shared admin/root. This helps distinguish process owners and limits who can attach.

### 14.2. Least Privilege

Grant diagnostic access to on-call operators or incident responders who need it. Do not grant permission to inspect processes across all users when only one service is needed.

### 14.3. Restricting Host/Container Access

Anyone permitted to exec into a container or host may be able to access processes and diagnostic artifacts. Control container exec, debug sidecar, host shell, and namespace-sharing permissions.

### 14.4. Disabling Attach When Appropriate

Environments with strict hardening requirements may choose `-XX:+DisableAttachMechanism`. Understand the trade-off: local diagnostics via attach will be unavailable during an incident.

Before enabling it, prepare:

- GC logging from startup.
- JFR startup/continuous recording if appropriate.
- Secured JMX or management endpoints.
- Metrics and tracing.
- Controlled restart/diagnostic procedures.

### 14.5. Do Not Disable Protections to Debug

Do not disable SELinux/AppArmor, open filesystem permissions globally, or run every diagnostic tool as root just to get past one error. If an exception is needed, make a narrow, audited, time-limited change.

### 14.6. Attach Can Perform Operations Affecting the Process

Once attached, an operator can invoke high-impact diagnostic commands such as heap dumps or GC operations depending on runtime. Attach access is therefore an operational privilege worth protecting.

Use allowlists/runbooks for sensitive commands, log who executed them, and assess impact before running.

## 15. Alternatives When Attach Is Unavailable

### 15.1. Startup Logging

Enable Unified Logging at startup:

~~~bash
-Xlog:gc*=info,safepoint=info:file=runtime.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Select tags/levels per question and verify disk rotation/retention.

### 15.2. JFR Startup or Continuous Recording

You can configure JFR recordings from startup as supported by the JDK, or use pre-deployed continuous recordings. This is useful when local attach is disabled.

Settings, filenames, repositories, and retention must be verified on the exact JDK.

### 15.3. Secured JMX

JMX can provide heap, memory pool, thread, and runtime metrics remotely if configured. Protect with authentication, TLS, firewall/network policies, and least privilege. Never expose public unauthenticated JMX.

JMX is a separate mechanism; it does not make local attach work automatically.

### 15.4. Application Metrics and Tracing

Metrics/tracing observe latency, queues, error rates, downstreams, and request paths. This is telemetry that should be configured upfront, independent of whether operators can attach to the JVM during an incident.

### 15.5. Controlled Restart with Diagnostic Config

If attach is disabled and an unenabled log type is required, you may need to update startup options and restart per procedure. Evaluate availability, state preservation needs, and reproducibility before proceeding.

## 16. Environment-Specific Examples

### 16.1. Linux Service Running Under `appsvc`

Suppose JVM PID 2401 runs under user `appsvc`, while the operator logs in as user `ops`.

Check:

~~~bash
ps -o pid=,user=,uid=,comm= -p 2401
id
~~~

If policy allows, run under the service account:

~~~bash
sudo -u appsvc -- /opt/jdk/bin/jcmd 2401 help
~~~

If it still fails, check namespace, temp IPC, OS policies, and attach configuration. Never change socket ownership manually.

### 16.2. Docker Container

Identify process inside the container:

~~~bash
docker exec app-container ps -ef
docker exec app-container id
docker exec app-container jcmd -l
~~~

Then attach using the container PID:

~~~bash
docker exec -u 10001:10001 app-container jcmd 1 help
~~~

UID/PID numbers are illustrative only. Use actual values and confirm the image has JDK tools. If the container has only a minimal runtime, use a debug mechanism approved by the platform.

### 16.3. Kubernetes Pod with Ephemeral Debug Container

An ephemeral debug container can supply tools, yet it must be configured to see the necessary processes/IPC. Sharing a pod does not automatically mean sharing a PID namespace or temp filesystem.

Check pod configuration, process namespace sharing, user mappings, and security contexts. Use debug privileges only in accordance with cluster policy.

### 16.4. Windows Service

Identify the service process and account:

~~~powershell
Get-CimInstance Win32_Service -Filter "Name = 'MyService'" |
    Select-Object Name, StartName, State, ProcessId
~~~

Then verify the process and run the tool in the matching security context per administrative procedure. If attach is denied, inspect session/ACL/runtime policy instead of defaulting to running the whole terminal as administrator.

## 17. Checklist Before Attaching to a Production JVM

- [ ] Exact service and process identity confirmed.
- [ ] PID taken from the right namespace.
- [ ] Target is alive and has not restarted / experienced PID reuse.
- [ ] Tool user and target user compared.
- [ ] UID/GID mappings checked if user namespaces are active.
- [ ] Tool sees the exact IPC/temp namespace.
- [ ] JDK tool compatible with target.
- [ ] JVM does not disable attach via startup policy.
- [ ] OS security policy does not block the operation.
- [ ] Started with a low-impact command such as `help`.
- [ ] Specific command's help read.
- [ ] Impact assessed before dump/GC/profiling.
- [ ] Output path and sensitive data protected.
- [ ] Audit record maintained for operator and command.
- [ ] Alternative telemetry available if attach fails.

## 18. Pitfalls to Avoid

1. **Assuming seeing a PID means you can attach.** Discovery and attach are two distinct steps.
2. **Assuming running `jcmd` as root fixes every error.** Namespaces, IPC, and JVM policies can still block it.
3. **Assuming the same username inside a container equals the same UID on the host.** User namespaces can map UIDs differently.
4. **Assuming a host PID works inside a container.** PID namespaces can produce different PIDs.
5. **Assuming the same pod means the same process namespace.** Debug/namespace settings must be verified.
6. **Assuming the same PID namespace is sufficient.** Mount/temp IPC visibility and user permissions matter too.
7. **Assuming every JVM creates its socket at the exact same path.** Paths depend on OS and implementation.
8. **Assuming you can copy an attach socket into another namespace.** IPC sockets are not regular data files to copy.
9. **Assuming `chmod 777` or `chmod 666` is a valid attach fix.** It weakens security and misses the root cause.
10. **Assuming the attach listener is always running from startup.** Some runtimes initialize it on demand.
11. **Assuming attach timeout proves the JVM is hung.** Listener, IPC, CPU pressure, or namespaces can also cause timeouts.
12. **Assuming `DisableAttachMechanism` only blocks agent loading.** It disables the attach mechanism and affects tools relying on attach.
13. **Assuming dynamic agent loading warnings mean all `jcmd` is disabled.** The two mechanisms must be distinguished.
14. **Assuming JMX and local attach use the same protocol.** They have different access paths and security models.
15. **Assuming an unsupported command is a permissions error.** Attach may succeed while the command does not exist.
16. **Assuming `jcmd -l` missing a process means it stopped.** Discovery can be restricted by user/namespace.
17. **Assuming one service account can be shared across all JVMs.** Dedicated identities limit access scope.
18. **Assuming attach is purely read-only.** Some diagnostic commands can cause pauses, GC, dumps, or heavy I/O.
19. **Assuming you can disable SELinux/AppArmor to debug.** Identify the denial and apply a narrow, audited policy fix.
20. **Assuming when attach is disabled you cannot observe the JVM.** Startup logging, JFR, secured JMX, metrics, and tracing can still provide data.

## Conclusion

Attaching to a JVM depends simultaneously on the exact process, user identity, OS permissions, namespace/IPC visibility, and JVM policy. On Unix-like systems, user identity and sockets/temp directories are often key factors; in containers, you must inspect PID namespaces, user namespaces, and mount namespaces. On Windows, process security contexts, sessions, and IPC permissions must likewise be verified.

The safe workflow is to identify the PID from the right environment, compare tool user with target user, verify UID/GID mappings, check namespaces and attach policies, and test a low-impact command such as `jcmd <pid> help`. Never modify sockets, open global permissions, or escalate privileges by default to force attach to succeed.

If attach is disabled or blocked by policy, rely on pre-configured telemetry such as Unified Logging, JFR startup/continuous recordings, secured JMX, metrics, and tracing. Attach permissions must be governed like production operational privileges because once connected, operators can invoke diagnostic actions that impact the process and access sensitive data.
