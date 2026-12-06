# AppArmor or SELinux in Mandatory Access Control

Because containers share the kernel with the host, separating filesystem, process, and network namespaces alone is not enough to restrict every action a process might attempt. A process running inside a container can still try to read unauthorized files, write to sensitive areas, load kernel modules, or invoke dangerous system calls if other protection layers do not stop it. AppArmor and SELinux add kernel-level Mandatory Access Control (MAC) to constrain behavior according to policy.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers are isolated by namespaces, cgroups, and Linux security mechanisms. This lesson explains the role of AppArmor and SELinux, how Docker applies profiles, how to handle SELinux labels for bind mounts, and how to investigate operations denied by policy.

## 1. How Do DAC and MAC Differ?

Linux has multiple access control layers. Traditional Unix permissions are known as Discretionary Access Control (DAC): the file owner or administrator decides read, write, and execute permissions based on UID, GID, mode bits, and ACLs. MAC adds system-managed policies; a process cannot elevate its own privileges simply by changing file ownership or running `chmod`.

| Mechanism | Primary Question | Example |
|---|---|---|
| DAC | Does the process's UID/GID have permission to read the file? | File mode is `0640`, process belongs to the matching group |
| Linux capabilities | Which special capabilities does the process hold? | `CAP_NET_BIND_SERVICE` allows binding low ports |
| Seccomp | Which system calls are allowed? | Blocks uncommon or dangerous syscalls |
| AppArmor | Which paths and behaviors does the profile attached to the process permit? | Allows reading `/etc/app/config.yaml`, denies writing to `/etc` |
| SELinux | Which subject security context is allowed to act on which labeled object? | Container domain can only access files carrying an appropriate type |

MAC operates alongside DAC, capabilities, seccomp, namespaces, and cgroups. An operation typically succeeds only if it passes all relevant checks. Even if DAC permits access, if AppArmor or SELinux denies it, the kernel can still return `Permission denied`.

## 2. What Are AppArmor and SELinux?

AppArmor and SELinux are Linux Security Modules (LSM) providing MAC. Both allow administrators to define policies restricting processes according to security identity.

**AppArmor** attaches profiles to programs or processes. A profile describes which file paths may be read, written, or executed, along with certain permissions or capabilities. AppArmor is typically managed with text-based profiles that can switch between `enforce` and `complain` modes.

**SELinux** attaches security contexts to subjects (typically processes/domains) and objects (files, sockets, ports, etc.). Policies determine which domains may perform which operations on objects carrying specific types or labels. SELinux commonly uses a type enforcement model, combined with user, role, and sensitivity levels depending on the policy.

| Criterion | AppArmor | SELinux |
|---|---|---|
| Common model | Profile bound to executable/process | Context bound to subject and object |
| Policy representation | Path rules and access permissions | Domain, type, class, and permissions |
| Common tools | `aa-status`, `aa-enforce`, `aa-complain`, `apparmor_parser` | `getenforce`, `sestatus`, `ls -Z`, `restorecon`, `ausearch` |
| Diagnostics | AppArmor logs in kernel/journal | AVC denials in audit logs |
| Docker integration | Can apply an AppArmor profile to containers | Can apply labels/domains and label volumes per platform policy |

There is no single universal choice for all hosts. Ubuntu and several Debian-based distributions typically use AppArmor; RHEL, Fedora, and similar systems typically use SELinux. Check which mechanism is active on your host before deciding how to configure it.

## 3. Checking MAC on a Linux Host

Before running containers, determine whether the host has AppArmor or SELinux:

~~~bash
cat /sys/kernel/security/lsm
~~~

The list of loaded LSMs may include `apparmor`, `selinux`, `capability`, `yama`, and other modules. Not every host mounts `securityfs` at the same location or permits reading this file.

Checking AppArmor:

~~~bash
sudo aa-status
~~~

This command shows whether AppArmor is enabled and which profiles are loaded/enforcing/complaining. If the command does not exist, install the AppArmor admin tools for your distribution or check LSM status using OS utilities.

Checking SELinux:

~~~bash
getenforce
sestatus
~~~

Common states:

- `Enforcing`: policy is enforced and violating operations are denied.
- `Permissive`: policy is evaluated and denials are logged, but operations are generally not blocked.
- `Disabled`: SELinux does not enforce policy; some systems require a reboot or boot config changes to re-enable it.

Do not conclude a host lacks SELinux just because `getenforce` is not in `PATH`. Check installed tools, kernel config, and distribution configuration.

## 4. Docker's Default AppArmor Profile

On Linux hosts with AppArmor and Docker Engine support, Docker typically applies a default profile named `docker-default` to containers if no other profile is specified. This profile restricts several common behaviors and access paths for container workloads.

Inspect the profile currently used by a process:

~~~bash
docker run -d --name aa-check alpine:3.20 sleep 3600
docker exec aa-check cat /proc/1/attr/current
~~~

The path and output depend on the host, runtime, and profile. On systems with AppArmor, output typically shows the profile attached to the process; do not assume identical output strings across all distributions.

You can inspect Docker's default profile on the host if the profile file is installed at your distribution's corresponding location. Do not edit Docker-managed profiles directly without understanding package/Engine update mechanics.

Docker can apply a custom AppArmor profile via:

~~~bash
docker run -d --name api \
  --security-opt apparmor=api-profile \
  example/api:1.0
~~~

The `api-profile` profile must be loaded on the host before creating the container. If the profile does not exist or is invalid, Docker may refuse to create the container.

Avoid using `apparmor=unconfined` as a workaround for `Permission denied` errors. That option removes AppArmor restrictions for the container and weakens the protection layer.

## 5. Reading and Writing a Basic AppArmor Profile

An AppArmor profile typically carries a name associated with an application and declares the required permissions. Abbreviated example:

~~~text
#include <tunables/global>

profile api-profile flags=(attach_disconnected,mediate_deleted) {
  #include <abstractions/base>

  /usr/local/bin/api ix,
  /etc/api/** r,
  /var/lib/api/** rwk,
  /tmp/ r,
  /tmp/** rw,
  network inet stream,
  network inet6 stream,
  deny /etc/shadow r,
  deny /proc/sys/** w,
}
~~~

This example illustrates syntax and the principle of least privilege, not a complete ready-to-use profile for every application. Rules must match actual behavior, loaded libraries, config files, data directories, and socket types needed by the application.

Common symbols:

| Symbol | General Meaning |
|---|---|
| `r` | Read |
| `w` | Write |
| `k` | File locking |
| `x` | Execute according to an appropriate profile transition |
| `ix` | Execute and inherit the current profile |
| `Px` | Execute under a separate profile per transition rules |
| `deny` | Explicitly deny a permission |

AppArmor rules involve many details regarding globs, links, mounts, capabilities, and networking. When writing real profiles, consult your distribution's AppArmor documentation and test against complete workloads.

Save the profile in an OS-managed location, such as the host's AppArmor profile directory. Then load or reload the profile:

~~~bash
sudo apparmor_parser -r -W /etc/apparmor.d/api-profile
sudo aa-status
~~~

Create a container using the profile:

~~~bash
docker run -d --name api \
  --security-opt apparmor=api-profile \
  example/api:1.0
~~~

If you modify a profile while a container is running, re-application behavior depends on how the profile is loaded and process state. Verify which profile is attached to the process; for other container config changes, recreate the container per deployment procedures.

## 6. Enforce, Complain, and Investigating AppArmor

AppArmor has three primary modes:

- **Enforce:** violating operations are blocked and logged.
- **Complain:** violating operations are logged, but generally not blocked by that profile.
- **Unconfined:** the process is not constrained by a corresponding AppArmor profile.

Check status:

~~~bash
sudo aa-status
~~~

Switch a profile to complain mode to observe behavior in a test environment:

~~~bash
sudo aa-complain api-profile
~~~

Switch back to enforce once the policy is finalized:

~~~bash
sudo aa-enforce api-profile
~~~

Do not leave profiles in complain mode in production simply to avoid errors. Complain mode aids observation, but does not prevent actions flagged by policy.

Inspect kernel/journal logs for denials:

~~~bash
sudo journalctl -k --since "10 minutes ago" | grep -i apparmor
~~~

On some systems, events may be recorded in audit logs or separate log files. Look for fields such as `profile`, `operation`, `name`/`path`, `requested_mask`, and `denied_mask`. For example, a denial may indicate that `api-profile` was denied write access to a path.

When resolving:

1. Confirm the denial actually belongs to the process/container under investigation.
2. Determine whether the application genuinely requires that permission.
3. If needed, add the narrowest permission for the exact path/operation.
4. Reload the profile and re-run tests.
5. Switch the profile back to enforce and confirm denials no longer occur.

Do not add broad permissions such as writing to the entire filesystem or accessing all capabilities just to get an application running.

## 7. SELinux Contexts and Type Enforcement

SELinux assigns security contexts to processes and objects. Contexts usually follow the format:

~~~text
user:role:type:level
~~~

Illustrative example:

~~~text
system_u:system_r:container_t:s0:c123,c456
system_u:object_r:container_file_t:s0
~~~

In the example, the process has domain/type `container_t`, while the file has type `container_file_t`. The level portion may contain MCS categories to separate individual containers according to policy.

Check process and file contexts:

~~~bash
ps -eZ | grep container
ls -Z /var/lib/app
id -Z
~~~

Results depend on the policy and how Docker/the runtime launched the container. Do not manually assign the example context strings onto real files or processes; the SELinux policy determines valid types and categories.

SELinux type enforcement decides whether a process's domain is permitted to perform an operation on an object carrying a specific type. A file whose DAC mode permits writing can still be denied by SELinux if its label does not match policy.

## 8. SELinux and Docker Bind Mounts

A common issue on SELinux-enabled hosts is a container mounting a host directory yet failing to read or write even when Unix permissions look right. The cause is often that the file's SELinux label does not allow the container domain to access it.

Docker supports suffixes for bind mounts on SELinux systems:

- `:z`: labels content in a way that lets multiple containers share the data area.
- `:Z`: applies a private label for a specific container, isolating that data area from other containers per policy.

Example using volume syntax:

~~~bash
docker run -d --name web \
  -v /srv/web-data:/usr/share/nginx/html:ro,Z \
  nginx:alpine
~~~

Example using `--mount`:

~~~bash
docker run -d --name worker \
  --mount type=bind,src=/srv/shared,dst=/data,readonly \
  example/worker:1.0
~~~

Note: the `:z` and `:Z` relabel suffixes are normally used with `-v`/`--volume`; do not assume every Docker version supports identical relabel syntax within `--mount`. Check your Engine's documentation. If relabeling is required, use supported syntax or manage labels on the host according to distribution policy.

Do not use `:Z` on broad system directories or directories actively used by multiple host services. Private relabeling can alter labels across the directory tree and break access for other services. Relabel only dedicated data directories intended for the workload.

With Compose on an SELinux host, volumes can be declared using short syntax:

~~~yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - /srv/web-data:/usr/share/nginx/html:ro,Z
~~~

For data shared among multiple containers, consider the shared `:z` label if supported by policy and drivers. When each container needs a private area, `:Z` is usually more appropriate. Base the decision on the actual data-sharing model and policy.

## 9. Docker SELinux Options

On hosts with SELinux, Docker can attach labels to containers and volumes according to runtime-integrated policy. Inspect security option settings:

~~~bash
docker inspect --format '{{json .HostConfig.SecurityOpt}}' web
docker inspect --format '{{.ProcessLabel}} {{.MountLabel}}' web
~~~

Field names and displayed content depend on the Docker version. The process label describes the context applied to the process; the mount label relates to the label used for container mounts.

Docker provides SELinux-related options, for example:

~~~bash
docker run -d --name web \
  --security-opt label=level:s0:c100,c200 \
  nginx:alpine
~~~

The level example is only meaningful if the host's SELinux policy accepts those categories and the runtime applies them properly. Do not manually choose MCS categories that collide with other containers; letting Docker/the runtime allocate categories automatically is normally safer.

The `label=disable` option can disable SELinux label separation for a container in certain configurations:

~~~bash
docker run --security-opt label=disable example/debug:1.0
~~~

This example is for recognizing the option, not as a default fix. Disabling label separation weakens MAC isolation; consider it only in narrowly scoped situations with clear justification and accepted risk review.

## 10. Distinguishing DAC Errors from MAC Errors

When an application receives `Permission denied`, do not immediately run the container as root or disable AppArmor/SELinux. Identify which layer denied the operation:

| Sign | Possible Cause | How to Check |
|---|---|---|
| Owner/group or mode does not permit access | DAC | `id`, `ls -ln`, `stat` |
| AppArmor audit shows profile and denied operation | AppArmor | `aa-status`, kernel journal |
| Audit log shows AVC denial | SELinux | `ausearch`, `journalctl`, `ls -Z` |
| Missing capability | Linux capabilities | `docker inspect`, `cap_add`/`cap_drop` config |
| System call blocked | Seccomp | Security options and syscall audit if available |
| Path or mount does not exist | Mount/filesystem config | `docker inspect`, check path on host/container |

An operation can be denied by multiple layers simultaneously. After fixing one policy, the next error may come from DAC, capabilities, or seccomp. Diagnose layer by layer and keep unrelated protection layers intact.

## 11. Investigating SELinux AVC Denials

SELinux records denials as AVC (Access Vector Cache) denials. On systems with `auditd`, you can search:

~~~bash
sudo ausearch -m AVC,USER_AVC -ts recent
~~~

Or check kernel logs:

~~~bash
sudo journalctl -k --since "10 minutes ago" | grep -i 'avc:.*denied'
~~~

An AVC record typically contains:

- `scontext`: context of the process performing the operation.
- `tcontext`: context of the target object being accessed.
- `tclass`: object class, such as `file`, `dir`, `tcp_socket`.
- `denied`: denied permissions, such as `read`, `write`, `execute`.
- `comm` or `pid`: process name and process ID if available.

Cross-check paths, processes, and container IDs to confirm the denial belongs to the workload under investigation. Logs may contain sensitive paths or application names; share them only per organizational policy.

Do not immediately run `audit2allow` and install every generated module. The tool suggests rules from logs without understanding the application's security intent. Auto-generated rules may grant overly broad privileges or legitimize behavior that ought to remain blocked.

Safe workflow:

1. Read the AVC and identify the operation the application needs.
2. Check file labels with `ls -Z`.
3. Check expected file context with `matchpathcon` if available.
4. Restore standard labels with `restorecon` when files were mislabeled.
5. Build custom policy only if standard labels do not fit the architecture.
6. Test policies in staging before deploying.

## 12. Restoring SELinux Labels Properly

If files belong to a standard system directory and labels were accidentally altered, `restorecon` can restore labels according to file context policy:

~~~bash
sudo restorecon -Rv /srv/web-data
~~~

Use this command only after confirming the path and expected policy. For custom data directories dedicated to containers, identify the appropriate type from your distribution and container runtime documentation.

`chcon` changes labels directly, but changes can be overwritten by `restorecon` or a system-wide relabel. If you need persistent configuration for a custom path, use SELinux file context management, for example:

~~~bash
sudo semanage fcontext -a -t container_file_t '/srv/web-data(/.*)?'
sudo restorecon -Rv /srv/web-data
~~~

The `container_file_t` type is a common example across some container policies; verify valid types on your host distribution and runtime. Do not apply this rule broadly to directories or data requiring specialized types.

If multiple containers must share data, evaluate MCS/label behavior and Docker's relabeling mechanisms. Do not merely change the type while ignoring category isolation if the policy relies on MCS to separate containers.

## 13. Choosing AppArmor or SELinux in Deployment

The decision usually depends on the operating system, existing policies, and operational requirements:

- If hosts standardize on AppArmor, use AppArmor profiles per workload and manage profiles alongside host configurations.
- If hosts standardize on SELinux, keep SELinux in `Enforcing` mode and use appropriate labels/container policies.
- Do not attempt to apply AppArmor syntax to an SELinux-only host or vice versa.
- Do not disable MAC across an entire host just to fix one container.
- In multi-distro environments, standardize profiles/policies per platform and validate in matching CI or staging environments.

AppArmor is often more approachable when policies primarily restrict paths and behaviors of an executable. SELinux provides a deep label/type enforcement model suited for systems already enforcing host-wide SELinux policies. Both require design, testing, and change tracking.

## 14. Combining MAC with Other Container Protection Layers

MAC is one part of defense in depth. A container configuration should simultaneously account for:

~~~bash
docker run -d --name api \
  --read-only \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --pids-limit=128 \
  --memory=512m \
  --cpus=1.0 \
  --security-opt apparmor=api-profile \
  example/api:1.0
~~~

The example above illustrates combining a read-only filesystem, dropped capabilities, no-new-privileges, PID/CPU/RAM limits, and an AppArmor profile. It works only if the application genuinely needs none of the dropped privileges and the profile matches. If the host uses SELinux instead of AppArmor, omit the AppArmor option and apply corresponding SELinux policies/labels.

Additional protection layers:

- Run processes under non-root UID/GID.
- Drop all capabilities, then add back only truly necessary capabilities.
- Use an appropriate seccomp profile.
- Use a read-only root filesystem with dedicated mounts for writable areas.
- Limit CPU, memory, PIDs, and I/O.
- Do not mount the Docker socket into normal workloads.
- Do not use `privileged: true` without an assessed special requirement.

A strong MAC profile cannot compensate for granting `privileged`, broad host filesystem mounts, or exposing the Docker socket to a container. Evaluate the entire runtime configuration.

## 15. Practicing AppArmor in a Test Environment

On a Linux host with AppArmor, lab workflow:

1. Confirm AppArmor is active with `aa-status`.
2. Create a lab app that reads a config file and writes to a dedicated data directory.
3. Author a profile allowing only the needed executable, config path, and data path.
4. Load the profile with `apparmor_parser`.
5. Create a container with `--security-opt apparmor=<profile-name>`.
6. Run smoke tests for valid operations.
7. Attempt an out-of-policy operation and verify it is denied.
8. Read denial logs and adjust minimal permissions if genuinely needed by the app.
9. Set the profile to `enforce` and re-run tests.

Do not read sensitive host system files or write to real host directories to create failure tests. Use dedicated lab directories and dummy data.

## 16. Practicing SELinux with Bind Mounts

On an SELinux `Enforcing` host, create a test data directory:

~~~bash
sudo mkdir -p /srv/container-lab
sudo chmod 0755 /srv/container-lab
sudo sh -c 'printf "hello from host\n" > /srv/container-lab/index.html'
~~~

Run a web container with a read-only mount and private relabel:

~~~bash
docker run -d --name selinux-web \
  -p 8080:80 \
  -v /srv/container-lab:/usr/share/nginx/html:ro,Z \
  nginx:alpine
~~~

Check the response:

~~~bash
curl --fail http://localhost:8080/
~~~

Inspect labels on the host:

~~~bash
ls -Zd /srv/container-lab
ls -Z /srv/container-lab/index.html
~~~

Try creating a second container with the same data area and observe the difference between private and shared labels per policy. Do not run relabeling commands on directories shared with important host services.

After the lab, stop and remove the container:

~~~bash
docker rm -f selinux-web
~~~

Removing the container does not automatically restore the host directory's original label. If restoration is needed, use a verified file context management workflow, such as `restorecon` for paths with appropriate default policies.

## 17. Common Errors and Troubleshooting

| Symptom | Possible Cause | Investigation Step |
|---|---|---|
| Container reports `Permission denied` even though `chmod` looks right | AppArmor or SELinux denial | Inspect kernel/audit logs |
| Docker refuses to create container with AppArmor profile | Profile not loaded or misspelled | `aa-status`, `apparmor_parser` |
| AppArmor profile blocks app from writing files | Missing rule for the exact data path | Inspect denial and add only required permission |
| SELinux AVC when reading bind mount | Host path label is incompatible | `ls -Z`, audit log, relabel the exact path |
| Second container cannot access volume mounted with `:Z` | Private label bound to a specific container | Consider `:z` if sharing is needed and permitted by policy |
| App works when SELinux is permissive, fails when enforcing | Unaddressed denials exist | Read AVCs and fix policy/labels |
| `restorecon` wipes out `chcon` changes | Custom label lacks a persistent file-context rule | Manage with `semanage fcontext` if appropriate |
| Profile runs in complain mode so operations still succeed | Complain logs without enforcing | Switch to enforce after completing the policy |
| Disabling labels/profiles makes the error disappear | MAC was blocking the operation | Find the exact denial and fix the policy; do not keep `unconfined` as default |

When troubleshooting, record container ID, process, path, denied operation, and security context/profile. This helps distinguish policy errors from UID/GID or mount errors.

## 18. Checklist for Deploying MAC on Containers

- [ ] Identify whether the host uses AppArmor, SELinux, or another LSM policy.
- [ ] Confirm enforce status and loaded policies.
- [ ] Know the profile or domain applied to the workload.
- [ ] List file paths, networks, and capabilities the application truly needs.
- [ ] Run the application with minimal privileges in a test environment.
- [ ] Collect denials from kernel/audit logs and classify by cause.
- [ ] Add only necessary permissions; avoid overly broad rules.
- [ ] Check bind mount labels and use `:z`/`:Z` matching the sharing model.
- [ ] Verify policy remains enforced after updating/recreating containers.
- [ ] Combine MAC with non-root, capabilities, seccomp, and read-only filesystems.
- [ ] Record profile/policy versions alongside releases for traceability and rollback.

## 19. Key Takeaways

- AppArmor and SELinux provide Mandatory Access Control at the kernel level.
- DAC relies on UID/GID, modes, and ACLs; MAC enforces system policies that processes cannot self-modify to bypass.
- AppArmor binds profiles to processes and typically expresses rules by path/behavior.
- SELinux uses security contexts, domains, and types to govern subject access to objects.
- Docker normally applies a default AppArmor profile on supported hosts; custom profiles are specified with `--security-opt apparmor=<profile>`.
- SELinux can govern bind mounts using labels; `:z` serves sharing, while `:Z` applies container-private labels.
- AVC denials and AppArmor audit logs pinpoint the exact blocked operation.
- Grant minimal permissions; never disable MAC or use `unconfined` as a default fix.
- Combine MAC with non-root, capabilities, seccomp, read-only filesystems, and resource limits.
- Test policies in staging and re-verify after every runtime change.

AppArmor and SELinux narrow what container processes are permitted to do even when running inside separate namespaces. By properly reading profiles, security contexts, and audit denials, operators can refine policies within narrow boundaries, keep MAC in enforcing mode, and preserve host isolation.
