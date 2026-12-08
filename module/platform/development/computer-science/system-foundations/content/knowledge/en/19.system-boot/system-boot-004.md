# The First Process and the Service Manager

After firmware and the bootloader complete their initial tasks, the kernel is loaded into memory and begins initializing the CPU, memory, drivers, and operating system structures. Yet an initialized kernel is not enough for users to log in or for applications to run. The system still needs a first process to continue initializing user space, mount required filesystems, and start background services.

On Linux, the first process in user space usually has PID 1 and is typically an **init system** such as systemd. This process has special responsibilities: adopting orphaned processes that need reparenting, reaping the status of terminated child processes, and coordinating service lifecycles. A modern **service manager** also manages dependencies, startup ordering, process supervision, restart on failure, sockets, timers, and the shutdown process.

## 1. From the kernel to the first process

The Linux boot chain can be summarized as follows:

1. BIOS/UEFI firmware initializes basic hardware and selects the boot device.
2. The bootloader loads the kernel along with boot parameters; it usually also loads initramfs/initrd if the system requires it.
3. The kernel decompresses (if needed) and initializes memory, scheduler, drivers, and critical subsystems.
4. The kernel mounts initramfs as a temporary root filesystem if provided and runs the `/init` program inside initramfs; or it directly locates and runs the init program on the real root filesystem.
5. The init process sets up the user-space environment, locates the real root filesystem, switches to that root if needed, and starts the main init system.
6. The init system starts required services to bring the machine to the desired operational state.

```mermaid
flowchart TD
    A[BIOS / UEFI] --> B[Bootloader]
    B --> C[Kernel + boot parameters]
    C --> D[Kernel and driver initialization]
    D --> E{Has initramfs?}
    E -->|Yes| F[Run /init in initramfs]
    F --> G[Discover and mount real root filesystem]
    G --> H[switch_root / pivot_root and run main init]
    E -->|No| H
    H --> I[Init system, typically PID 1]
    I --> J[Mounts, devices, network, and services]
    J --> K[Login, desktop, or server workload]
```

This is a common model; not every distribution or device uses initramfs. Some embedded systems use an already-available root filesystem and the kernel can run init directly. Root-switching details also depend on how initramfs is packaged and which user-space tools are used.

### Initramfs and the main init

**initramfs** is an initial filesystem placed in RAM to provide required tools before the real root filesystem is ready. It can contain drivers, modules, tools to unlock encrypted drives, RAID/LVM logic, or programs to locate a root filesystem over the network.

If the kernel runs `/init` in initramfs, that program becomes the first process in the early user-space environment. After finding and mounting the real root filesystem, initramfs can use `switch_root` or `pivot_root` depending on the implementation to switch to the new root and run the main init system. PID 1 persists across this transition if the program transitions via `exec`; an entirely new PID 1 process does not necessarily get created.

If initramfs is not used, the kernel looks for an init program via the `init=` parameter or default paths depending on the kernel and configuration. If no valid init program is found, the boot process typically halts with an error indicating it could not execute init.

## 2. What is PID 1?

In Linux, a **PID (process identifier)** is a numeric identifier for a process within a PID namespace. The first process of the initial system has PID 1. When a new PID namespace is created, the first process inside that namespace also sees itself as PID 1 within its namespace.

On typical Linux machines, PID 1 is an init system such as systemd, SysV init, or a minimal init. PID 1 is not an ordinary application process because the kernel and process management rules assign it special behaviors.

Common responsibilities include:

- Launching and managing background processes/services.
- Adopting orphaned processes under reparenting rules.
- Reaping the exit status of terminated child processes by calling `wait()` or an equivalent API.
- Coordinating shutdown and requesting services to stop in an appropriate order.
- Maintaining system state and providing service administration tools.

Not every PID 1 provides the full feature set of a large service manager. Inside containers or embedded systems, PID 1 may simply be a small program tasked with launching a single application and reaping child processes.

## 3. Why must PID 1 reap child processes?

When a process terminates, the kernel releases most of its resources but retains a minimal status record so the parent process can learn how the child exited. This record is kept until the parent calls `wait()`, `waitpid()`, or an equivalent API. During that time, the process is called a **zombie**.

A zombie is no longer running and does not continue consuming CPU like an active process, yet it still occupies an entry in the process table. If the parent fails to reap terminated children, zombies can accumulate and exhaust available PIDs or process limits.

Simple C example:

```c
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void)
{
    pid_t pid = fork();

    if (pid == 0) {
        _exit(0);              /* child process exits */
    }

    if (pid > 0) {
        waitpid(pid, NULL, 0); /* parent reaps child status */
    }

    return 0;
}
```

If a parent process exits before its child, the child becomes an **orphan process**. On Linux, an orphan process is transferred to an appropriate process for adoption: normally the init of the PID namespace managing it, or the nearest process registered as a child subreaper.

When the orphan process later exits, its adopting process must reap its exit status. This is why an init system must run a `wait()`/`waitpid()` loop or equivalent mechanism to handle terminated child processes.

### Distinguishing zombie and orphan

| State | Meaning | What handling is needed? |
| --- | --- | --- |
| Orphan | A process is still running, but its original parent process has exited | The kernel reparents it to init or an appropriate subreaper. |
| Zombie | A process has exited, but its status has not been reaped by its parent | The parent process must call `wait()` to reap it. |

Orphan does not mean zombie. An orphan process can continue running normally; it only becomes a zombie after it exits and before its adopting process reaps its status.

## 4. PID 1 has special signal behavior

In Linux, the init process of a PID namespace plays a special role in managing that namespace. Certain signals whose default action is to terminate a process will not kill PID 1 in the usual way; PID 1 can still handle signals if it installs an appropriate handler and the sender has permission to send the signal. This rule helps prevent accidentally depriving a namespace of its sole managing process.

This means `kill -9 1` is not a reliable standard way to shut down a system. With a real init system, use its administrative interface to request a halt or reboot. In containers, PID 1 should be designed to handle termination signals, forward the request to the application process, and reap child processes.

A simple program running as PID 1 in a container may not handle signals and zombies as expected. Therefore, container images often use a lightweight init such as `tini` or run an application capable of handling the PID 1 role properly; the choice depends on the workload and runtime.

## 5. Init system and service manager

The **init system** is the user-space component that starts after the kernel and maintains system processes. The **service manager** is the part that manages service lifecycles: starting, monitoring, stopping, restarting, and managing dependencies.

The two terms are often used almost synonymously in modern Linux because systemd serves as both PID 1 and the service manager. However, some designs separate a minimal init from another supervisor or service manager.

Common examples:

| System | Typical Organization |
| --- | --- |
| systemd | Integrated init system and service manager managing units, dependency graphs, sockets, timers, mounts, and many other resources. |
| SysV init | Runs service scripts according to runlevels and configured ordering. |
| OpenRC | Service and dependency manager, often used alongside different init systems depending on distribution. |
| BusyBox init | Compact init commonly used in embedded systems; simple configuration via `/etc/inittab`. |

Not every Linux distribution uses systemd. When administering a machine, first identify which init system is running and then use the corresponding tool such as `systemctl`, `service`, `rc-service`, or the platform's own tool.

Other operating systems have their own models. macOS uses `launchd` to manage daemons and agents; Windows uses the Service Control Manager (SCM) to manage Windows services. Concepts of dependencies, supervision, and service lifecycles remain conceptually similar, though APIs and configurations differ from Linux.

## 6. How does a service manager manage services?

A service is typically a background process providing functionality to the system or other applications, such as an SSH server, time synchronization, logging, networking, or a database.

A service manager commonly performs these tasks:

1. Reading service configuration and determining the launch command.
2. Preparing the environment such as environment variables, working directory, user permissions, and resource limits.
3. Launching the process and tracking the PID or cgroup containing the service.
4. Determining whether the service started successfully according to suitable criteria.
5. Collecting exit status, logs, and error information.
6. Restarting when policy permits or stopping dependent services.
7. Sending termination signals and waiting for the service to exit during shutdown.

Managing by process group helps the service manager control child processes spawned by a service rather than tracking only an initial PID. systemd uses cgroups to group and manage the resources of processes belonging to a unit.

## 7. Dependency graphs and startup ordering

Services often depend on other resources or services. For example, an application may require filesystems to be mounted, networking configured, and a database ready.

A service manager represents those relationships as a **dependency graph**. Nodes are services or system targets; edges represent dependency or ordering relationships.

```mermaid
flowchart TD
    A[Local filesystems] --> B[Network configuration]
    B --> C[Database service]
    C --> D[Application service]
    D --> E[API endpoint]
    F[Logging service] --> C
    F --> D
```

If dependencies are independent, the service manager can start them in parallel to shorten boot time. If there is a dependency cycle or conflicting ordering configuration, services may fail to start as expected.

### Dependency and ordering are two separate things in systemd

In systemd, several important directives exist:

- `Wants=`: pulls listed units into the same transaction as weak dependencies; if a pulled-in unit fails, the current unit does not necessarily fail as well.
- `Requires=`: creates a stronger dependency; if the required unit fails to activate, the current unit generally cannot activate successfully within that transaction.
- `After=`: specifies startup ordering after the listed unit if both are included in the transaction; by itself it does not pull the other unit in.
- `Before=`: specifies ordering before the listed unit; also does not create a dependency by itself.

For example, `After=network.target` does not mean systemd automatically starts the network service. It only orders startup if `network.target` is already part of the transaction. For applications that need the network to actually be operational, understand the distribution's target and the active network manager; `network-online.target` has different semantics than merely `network.target`.

Do not treat `After=` as a check that an application is ready. A database service may have started without finishing data recovery or accepting connections yet. Applications still need appropriate readiness checks, bounded retries, or health checks.

## 8. systemd units and unit types

systemd describes managed resources using **units**. Units are configured in files with corresponding extensions:

| Unit Type | Purpose |
| --- | --- |
| `.service` | Manages a service or process. |
| `.target` | Groups units and represents a system state/milestone. |
| `.socket` | Opens a socket and can activate a service when connections or data arrive. |
| `.timer` | Triggers a unit on a schedule or after a time interval. |
| `.mount` | Manages a filesystem mount point. |
| `.automount` | Triggers mounting when a path is accessed. |
| `.path` | Watches changes at a path to activate a unit. |
| `.device` | Represents a device recognized by systemd. |
| `.slice` | Organizes unit groups in a cgroup hierarchy and applies resource limits. |

Units can depend on one another. A target such as `multi-user.target` typically pulls required server services into the boot transaction. A target does not necessarily correspond to a dedicated process; it is an organizational group/milestone.

## 9. Example systemd service configuration

Suppose a web application is located at `/opt/example/bin/server`. A simple service unit might be:

```ini
[Unit]
Description=Example web service
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=example
Group=example
WorkingDirectory=/opt/example
ExecStart=/opt/example/bin/server --config /etc/example/server.yaml
Restart=on-failure
RestartSec=3s
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
```

Meaning of each section:

- `[Unit]` describes the service and relationships with other units.
- `Description=` provides a human-readable name.
- `Wants=` pulls `network-online.target` into the transaction as a weak dependency.
- `After=` orders this service after that target if both are starting.
- `[Service]` defines how to run the process.
- `Type=simple` suits a program running in the foreground; systemd tracks the main process.
- `User=` and `Group=` run the service under a dedicated account instead of root privileges.
- `ExecStart=` is the startup command.
- `Restart=on-failure` instructs systemd to attempt restarting when the service exits abnormally according to the service type's rules.
- `RestartSec=` sets the wait duration before retrying.
- `NoNewPrivileges=true` prevents the process from gaining additional privileges through certain execution mechanisms.
- `[Install]` specifies links created when enabling the unit.
- `WantedBy=multi-user.target` indicates which target pulls the service in when enabled via the install mechanism.

The example assumes the application supports running in the foreground and can be launched with that command. Real configurations must adjust paths, accounts, file permissions, readiness, resource limits, and security policies.

### Differences between start, enable, and restart

```bash
sudo systemctl daemon-reload
sudo systemctl start example.service
sudo systemctl enable example.service
sudo systemctl enable --now example.service
sudo systemctl restart example.service
sudo systemctl stop example.service
```

- `daemon-reload` instructs systemd to reload unit files after configuration changes.
- `start` starts the service immediately.
- `enable` configures symlinks so the service is pulled in at the appropriate boot target; this command itself does not necessarily start the service immediately.
- `enable --now` both enables and starts.
- `restart` stops and starts the service again.
- `stop` requests the service to stop.

`disable` removes the enable symlinks without necessarily stopping a running service. To stop immediately, use `stop` or an appropriate combined command.

## 10. Service types in systemd

The `Type=` directive tells systemd how to determine a service's startup state. Common types include:

- **`simple`:** systemd considers the service started as soon as the process is created; the process runs in the foreground and is tracked.
- **`exec`:** similar to simple, but verifies that executing the binary succeeded before considering the start command complete; support depends on systemd version.
- **`forking`:** intended for daemons that fork themselves and exit the initial parent process; often requires `PIDFile=` to clearly identify the main process.
- **`oneshot`:** runs a short command to perform a task and then exits; can use `RemainAfterExit=yes` so the unit remains considered active after the command finishes.
- **`notify`:** the application sends a readiness notification over the notify protocol, typically using `sd_notify()`, to report when it is ready to serve.
- **`idle`:** delays executing the command until other jobs finish; rarely used for ordinary services.

For new applications, prefer running in the foreground and letting the service manager handle the lifecycle. Forking into a daemon yourself can complicate PID and status tracking if not configured carefully.

## 11. Process monitoring and restart policies

The service manager can detect when the main process exits, record the exit status, and apply a restart policy. In systemd, common options for `Restart=` include:

- `no`: do not restart automatically.
- `on-success`: restart when the process exits cleanly.
- `on-failure`: restart on error exit, abnormal signal, or timeout as defined by systemd.
- `always`: always restart when the process exits, except for certain intentional stop cases per systemd rules.

Automatic restarts help with transient errors, but can create continuous restart loops if configuration is wrong or an error is unrecoverable. systemd provides restart rate-limiting mechanisms such as `StartLimitIntervalSec=` and `StartLimitBurst=` to prevent a failing service from consuming resources by restarting too frequently.

Restarting a process does not replace fixing the root cause. Services need clear logging, proper shutdown handling, and safe state re-initialization. If a service performs transactions or updates data, it must be designed to handle being stopped mid-operation.

## 12. Socket activation and timer activation

A service manager can activate services on demand rather than running them continuously from boot.

### Socket activation

With systemd, a `.socket` unit can open a socket and hold it ready. When a connection or data arrives, systemd activates the corresponding `.service` and passes the open socket to the service. This helps:

- Delay launching the service until there is demand.
- Keep the port/socket stable while the service restarts.
- Separate socket ownership from the serving process.

Socket activation requires the application to support receiving passed-in file descriptors or using a compatible library. Not every application works automatically with socket activation.

### Timer activation

A `.timer` unit can activate a service on a schedule, similar to cron but integrated with systemd dependencies and state. Timers can use monotonic time (relative to a system event) or realtime (wall-clock calendar), depending on need.

Timers suit periodic tasks such as cleaning temporary files, syncing data, or generating reports. If the machine is powered off at the scheduled time, an option such as `Persistent=true` can trigger a catch-up run when the timer is reactivated, depending on timer type and configuration.

## 13. Targets and boot states

In systemd, a **target** is a unit that groups other units into an operational state. Common targets on Linux include:

- `basic.target`: basic system milestone after essential foundational components are ready.
- `multi-user.target`: multi-user environment with system services, typically without automatically starting a graphical interface.
- `graphical.target`: environment with a graphical interface, typically pulling in `multi-user.target` first.
- `rescue.target`: rescue environment with a restricted set of services.
- `emergency.target`: minimal environment for handling severe failures.

The default target can be checked and changed with commands such as:

```bash
systemctl get-default
sudo systemctl set-default multi-user.target
systemctl list-dependencies multi-user.target
```

Target names and how they are configured can vary across distributions. Do not assume every Linux machine uses the same targets or the same set of services.

## 14. Shutdown: stopping services in order

Booting brings resources and services into a ready state; shutdown is the reverse process carried out in a controlled manner.

Upon receiving a shutdown or reboot request, the init system/service manager typically:

1. Prevents or restricts starting new jobs.
2. Stops services in an order respecting dependency relationships.
3. Sends termination request signals to processes, typically starting with `SIGTERM`.
4. Waits for a configured period so services can close connections, flush data, and release resources.
5. If a process does not stop, may send `SIGKILL` according to timeout policy.
6. Unmounts filesystems, syncs data, and executes the poweroff/reboot action.

Applications should handle termination signals, stop accepting new requests, complete or cancel in-flight work per policy, flush data, and exit within the allotted time. If signals are ignored or shutdown is too slow, the service manager may forcibly terminate the process.

## 15. Diagnosing a service that fails to start

When a service is not working, inspect its status and logs rather than restarting it repeatedly.

```bash
systemctl status example.service
journalctl -u example.service -b
journalctl -u example.service -b -p warning
systemctl cat example.service
systemctl list-dependencies example.service
```

Questions to check:

- Is the unit file syntax valid and did systemd run `daemon-reload` after edits?
- Does the binary in `ExecStart=` exist and have execute permissions?
- Are `User=`, `Group=`, directory permissions, and configuration read permissions correct?
- Can the service bind to the required port, open files, or access needed devices?
- Has a required dependency failed or is the startup ordering inappropriate?
- Does the process exit immediately upon launch, fork improperly, or report a configuration error?
- Was the restart limit hit because the service repeatedly failed?

On systems not using systemd, use the corresponding init system tools, such as `service`, `rc-service`, or logs according to the distribution's configuration.

## 16. PID 1 in containers

Containers usually have their own PID namespace. The first process inside the namespace has PID 1 and is responsible for managing processes within that namespace. If a container runs only one application, that application may become PID 1.

This creates two important requirements:

- The PID 1 application must handle stop signals from the container runtime to exit properly.
- If the application spawns child processes or creates orphans, PID 1 must reap zombie states or use a lightweight init as the adopting process.

For example, a container running a shell script as PID 1 that launches a server in the background may fail to forward signals properly or fail to reap child processes. Use `exec` in the script to replace the shell with the server process, or use a dedicated minimal init if multiple processes must be managed.

Dockerfile example:

```dockerfile
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["/app/server"]
```

`tini` acts as PID 1 inside the container, forwarding signals and reaping orphaned child processes by design. If the image or runtime already provides a suitable init, there is no need to add another init layer.

## 17. Combined example: a server starting an API service

Suppose a Linux server needs to provide an API that depends on a data filesystem, networking, and a database:

1. Firmware and bootloader launch the kernel.
2. The kernel initializes devices and runs initramfs to find the root filesystem.
3. Initramfs mounts the real root and transitions to the main init system.
4. systemd (PID 1) initializes foundational targets and required units.
5. Filesystems are mounted; devices and the network manager are started.
6. The database service is started and reports readiness via its mechanism.
7. The API service is activated according to its dependencies; the process runs under a dedicated account and is supervised by systemd.
8. If the API exits abnormally, its restart policy may relaunch it; logs are preserved for diagnosis.
9. On shutdown, the API stops before the database if the API still depends on the database; afterward, remaining services and filesystems are stopped in the proper order.

Crucially, the dependency graph describes both pulling units into a transaction and startup ordering. To know whether the database is truly ready to accept queries, the API should still use health checks or bounded retries instead of relying solely on unit ordering.

## Takeaways

- After the kernel, the init system is the user-space component that continues starting services; on standard Linux, it is PID 1.
- Initramfs can run a temporary `/init` to locate the real root filesystem and then transition to the main init.
- PID 1 adopts orphaned processes and reaps the exit status of terminated child processes; orphan and zombie are two different states.
- The service manager handles service lifecycles, dependencies, startup ordering, restarts, logs, and shutdown.
- In systemd, `Wants=`/`Requires=` describe dependencies; `After=`/`Before=` only describe ordering and do not automatically pull in other units.
- systemd units include service, target, socket, timer, mount, path, device, and other types.
- `start` runs immediately, `enable` configures automatic startup at the appropriate boot target; `enable --now` does both.
- Hardening, dedicated service accounts, restart limits, and readiness make services safer and easier to monitor.
- PID 1 inside containers also needs to forward signals and reap child processes; do not assume every application handles this role properly by default.
