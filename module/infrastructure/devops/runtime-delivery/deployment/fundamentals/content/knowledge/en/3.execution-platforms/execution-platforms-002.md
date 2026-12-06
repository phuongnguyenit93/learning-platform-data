# Deploying Processes via a Service Manager

An application that runs fine when started manually in a terminal is not guaranteed to keep operating reliably after a server reboots, the deployer logs out, or the process crashes. In real environments, applications typically need to run in the background, start automatically with the operating system, be monitored, stop gracefully, and restart according to a defined policy.

The operating system's service manager handles that lifecycle. On Linux, the common tool is **systemd**; on Windows, the corresponding role is handled by the **Service Control Manager (SCM)**. When deploying an application as a service, the team declares how to run the application, its execution identity, configuration, dependencies, startup policy, and how to handle process termination. The service manager uses this declaration to manage processes consistently across reboots and releases.

## 1. What Problem Does a Service Manager Solve?

A process is a running program with its own address space, resources, and state. If an operator runs a command directly in a terminal, the process lifecycle is usually tied to that session. When the session ends, the machine reboots, or the process exits abnormally, the application can stop running without an appropriate recovery mechanism.

A service manager is an operating system component that manages background services and processes. Depending on the platform, it can provide the following capabilities:

- Start services when the OS boots or when a dependency condition is met.
- Stop, restart, and track processes using a unified definition.
- Restart a process when it exits with an error, with rate limits to prevent continuous restart loops.
- Configure the user account, group, access permissions, working directory, and environment variables.
- Coordinate startup order among services.
- Enforce resource limits or security constraints supported by the platform.
- Collect status and forward logs to the OS logging system.
- Send stop signals or control messages so the application closes resources gracefully.

As a result, how the application runs is described as manageable, verifiable configuration that can be integrated into the deployment pipeline. Teams do not need to rely on an open terminal session or startup commands remembered by individuals.

### Service, Process, and Service Manager

These three concepts are related but distinct:

- **Process:** An active execution instance of a program on the operating system.
- **Service:** A software component provided to perform background work or serve requests from other components; it is typically managed with a long-term lifecycle.
- **Service manager:** The operating system component that manages registering, starting, monitoring, and stopping services.

A service may spawn a primary process or multiple child processes. The service manager needs to know exactly which process belongs to the service to determine its status and apply stop policies. If an application self-daemonizes, forks, and lets the parent process exit, an improperly configured supervisor may track the wrong process. Therefore, foreground mode should be used when supported by the platform, with the service type declared accurately.

## 2. Service Lifecycle During Deployment

A service typically transitions through states such as unregistered, installed, stopped, starting, active, and failed. Exact state names depend on the operating system, but the deployment workflow can be divided into the following stages:

1. **Prepare the artifact:** Build the binary, package, or image from a specific version; verify integrity and provenance.
2. **Place the artifact in a stable location:** Deploy into a versioned release directory, or install the package according to host conventions.
3. **Prepare configuration:** Define the executable path, arguments, working directory, environment variables, secrets, and access permissions.
4. **Register or update the service definition:** Create or modify the unit/service definition so the service manager knows how to run the version.
5. **Reload management configuration:** Instruct the service manager to read the new definition if the platform requires this step.
6. **Start or restart:** Bring the process into operation according to policy.
7. **Verify:** Check process status, readiness, logs, endpoints, and critical business flows.
8. **Record results:** Save the version, configuration, timestamp, verification results, and the decision to proceed or recover.

Registering a service and running a service are two separate actions. For instance, in systemd, `enable` configures the service to be invoked on appropriate boots; `start` launches the service immediately. The `enable --now` command performs both. An enabled service is not necessarily running, and a running service will not necessarily start automatically after a reboot.

## 3. Declaring Services on Linux with systemd

systemd manages units. A unit can represent a service, mount, socket, timer, target, and many other types of system resources. A service unit is typically placed in a configuration directory such as `/etc/systemd/system/` when managed by administrators or deployment teams.

A unit file usually has three configuration sections:

- `[Unit]`: Describes the service and its dependencies and ordering relationships with other units.
- `[Service]`: Defines how to start, execution identity, restart behavior, timeouts, and limits.
- `[Install]`: Defines how the service links to a target when enabled.

Example of a unit file for an ordering API:

```ini
[Unit]
Description=Orders API
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders-api/current
ExecStart=/opt/orders-api/current/Orders.Api --urls=http://127.0.0.1:8080
EnvironmentFile=/etc/orders-api/orders-api.env
Restart=on-failure
RestartSec=5
TimeoutStartSec=60
TimeoutStopSec=30
KillSignal=SIGTERM
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
StateDirectory=orders-api
ReadWritePaths=/var/lib/orders-api

[Install]
WantedBy=multi-user.target
```

These settings reflect several important decisions:

- `Type=simple` suits foreground applications and lets systemd track the launched process. If the program needs to explicitly signal when it is ready, `Type=notify` can be considered when the application integrates systemd's notification protocol.
- `User` and `Group` run the application under a dedicated account. Services should not run as root unless specifically required.
- `WorkingDirectory`, `ExecStart`, and `EnvironmentFile` specify the working directory, startup command, and configuration source.
- `Restart=on-failure` instructs systemd to restart the process when it exits with an error. `RestartSec` sets a pause before the next attempt.
- `TimeoutStopSec` gives the application time to close connections and finish work before the service manager forcibly terminates the process.
- `NoNewPrivileges`, `PrivateTmp`, `ProtectSystem`, and `ProtectHome` are access-restriction layers; verify that the application retains write permissions to required data directories.
- `Wants` and `After` express desired dependency relationships and startup ordering, respectively. `After` only orders startup; by itself it does not guarantee that the unit is started.

`network-online.target` also does not guarantee that an external service like a database is ready to accept queries. If an application depends on a database or message broker, the application still needs to handle retries, timeouts, and connection drops at runtime. Boot ordering alone does not replace application-level resilience.

### Installing and Operating the Unit

Suppose the file is saved as `orders-api.service`. Illustrative workflow:

```bash
sudo install -o root -g root -m 0644 orders-api.service /etc/systemd/system/orders-api.service
sudo systemd-analyze verify /etc/systemd/system/orders-api.service
sudo systemctl daemon-reload
sudo systemctl enable --now orders-api.service
sudo systemctl status orders-api.service
```

What each command does:

- `install` copies the unit to the configuration directory with explicit owner and mode.
- `systemd-analyze verify` checks syntax and certain issues in the unit definition.
- `daemon-reload` instructs systemd to re-read unit files after they are added or modified.
- `enable --now` both configures auto-start on the target and starts the service immediately.
- `status` displays the state, process information, and a portion of recent logs.

Common inspection commands:

```bash
sudo systemctl is-enabled orders-api.service
sudo systemctl is-active orders-api.service
sudo systemctl restart orders-api.service
sudo systemctl stop orders-api.service
sudo journalctl -u orders-api.service --since "15 minutes ago"
sudo journalctl -u orders-api.service -f
```

Distinguish between three easily confused operations:

- `systemctl daemon-reload` reloads systemd's unit definitions.
- `systemctl reload orders-api` asks the running application to reload its configuration if the unit declares an `ExecReload` mechanism or supports reloading accordingly.
- `systemctl restart orders-api` stops and then starts the service again.

Not every application supports reload. If a unit does not define a reload action, the reload command may fail. When changing the unit file, run `daemon-reload`; when changing binaries or configurations that the application cannot hot-reload, perform a restart following a tested procedure.

### Restart Policies and Failure Loops

Automatic restarts help services recover from transient process errors, but infinite restarts with too short a delay can overload the system and mask the root cause. systemd provides restart limits such as `StartLimitIntervalSec` and `StartLimitBurst` to cap the number of attempts within a time window.

Choose the policy based on application characteristics:

- `Restart=on-failure` is usually appropriate for long-running services that need to recover when exiting with an error.
- `Restart=always` may suit processes that must always stay alive, even when exiting with code 0; consider how it behaves when an administrator intentionally stops the service.
- `Restart=no` is appropriate when an external monitoring system or orchestrator is responsible for deciding restarts.

A service that restarts continuously is a sign requiring investigation. Inspect exit codes, logs, configuration, permissions, dependencies, and resource limits rather than simply increasing retry counts.

## 4. Managing Services on Windows with Service Control Manager

The Windows Service Control Manager (SCM) is the OS component responsible for managing Windows services. SCM stores service registration information, starts and stops services, tracks the status reported by services, and supports configured recovery actions.

A Windows service must be built to integrate with Windows' service control mechanism. A standard console application does not automatically become a service simply by being registered with SCM. For .NET Worker Service applications, Windows Service hosting lifetime integration can be used so the application receives and handles control commands properly.

Example of creating and operating an executable already prepared to be Windows Service compatible:

```powershell
New-Service -Name "OrdersApi" `
  -DisplayName "Orders API" `
  -BinaryPathName "C:\Services\OrdersApi\Orders.Api.exe" `
  -StartupType Automatic

Start-Service -Name "OrdersApi"
Get-Service -Name "OrdersApi"
Restart-Service -Name "OrdersApi"
Stop-Service -Name "OrdersApi"
```

Important attributes to define when configuring a service include:

- **Binary path and arguments:** Executable file along with startup parameters.
- **Startup type:** Automatic, Automatic (Delayed Start), Manual, or Disabled per policy.
- **Service account:** The identity running the service and its resource permissions. Prefer a service account with least-privilege permissions.
- **Dependencies:** Other services that must be running before or while the service runs.
- **Recovery actions:** Actions when the service fails, such as attempting restarts according to configured counts and intervals.
- **Service description and display name:** Information helping operators accurately identify the service.

SCM may report a service in the `Running` state, but that only indicates the service has reported an active status. It does not confirm that endpoints return valid results or that business logic completes properly. The application must report valid state to SCM while also exposing health endpoints, logs, or metrics for deeper monitoring checks.

When stopping, the service must handle the stop request, stop accepting new work, complete or cancel in-flight work according to policy, close connections, and report a stopped state. If the application does not respond within the timeout, stopping can be delayed or forcibly terminated, increasing the risk of losing in-flight work.

## 5. Designing Applications for Safe Service Manager Management

A service manager can only orchestrate effectively when the application adheres to the lifecycle contract. A background application must clearly define initialization, readiness signaling, error handling, and shutdown.

### Startup and Readiness

Process startup does not equate to readiness to serve requests. An application may need to load configuration, create connection pools, check schemas, connect to message brokers, or warm caches before serving traffic.

Distinguish between:

- **Process started:** The process has been created and is executing.
- **Application initialized:** Required internal components have finished initializing.
- **Ready:** The application can handle its assigned request types.
- **Healthy:** The application continues to operate within defined operational conditions.

With systemd, `Type=notify` can help a service signal completed initialization if the application supports the corresponding protocol. On other systems, readiness is typically checked via an endpoint or dedicated mechanism. Do not mark an application as ready solely because a TCP port is open if mandatory dependencies are not yet usable.

### Graceful Shutdown

Upon receiving a stop request, an application should:

1. Stop accepting new requests or work items.
2. Withdraw from traffic-receiving mechanisms if behind a load balancer or service discovery.
3. Complete in-flight work within the allotted time limit.
4. Commit or release resources with proper transactional semantics.
5. Close database connections, broker connections, sockets, and thread pools.
6. Exit the process before the service manager's timeout expires.

On Linux, systemd typically sends a stop signal such as `SIGTERM` and waits for `TimeoutStopSec`; if the process has not exited, it may be forcibly killed. On Windows, the application receives a stop control command from SCM and must report appropriate status updates. The timeout must be long enough for normal draining yet bounded to prevent a service from hanging indefinitely.

### Separating Configuration and Protecting Secrets

Binary paths, arguments, environment-specific configuration, and secrets must be managed deliberately:

- Keep environment-specific configuration outside the artifact so the same artifact can be deployed across multiple environments.
- Store secrets in a secret manager or appropriate credential mechanism; restrict read permissions to the service identity.
- Avoid putting secrets on command lines, in logs, unit files, or repositories.
- Set explicit owner, group, and file permissions on configuration files.
- Verify that the service can read its configuration without having write permissions to modify deployment files or secrets outside its required scope.

If misconfiguration prevents the service from starting, error logs should indicate the missing configuration key or component without leaking secret values.

## 6. Artifact Layout and Recoverable Version Releases

A manageable deployment layout stores each version in its own directory, for example:

```text
/opt/orders-api/
  releases/
    2026.12.01/
    2026.12.02/
  current -> releases/2026.12.02/

/etc/orders-api/
  orders-api.env

/var/lib/orders-api/
  ...
```

The service unit points to the stable path `/opt/orders-api/current`. When releasing, the team:

1. Copies the new artifact into a dedicated release directory.
2. Verifies files, execute permissions, checksums, and required configuration.
3. Runs pre-start checks if possible.
4. Switches the `current` symlink to the new release.
5. Restarts the service so the new process uses the newly selected artifact.
6. Checks status, readiness, logs, and critical flows.
7. Cleans up old releases only after the observation window and retention policy allow.

This organization keeps previous versions available for rapid recovery. If the new version fails, point `current` back to a known-good release and restart the service. However, swapping binaries back does not automatically revert schema or data changes. Migrations must be designed to be backward-compatible or have a separate recovery plan.

On Windows, versioned directories can be used with controlled updates to the binary path or installation directory contents. Ensure executables are not replaced while the service is locking or actively using those files in a way that corrupts the next startup; typically stop or drain the service on a schedule before replacing files, then start and verify.

## 7. Verification After the Service Manager Reports Running

A `Running` or `Active` status is a signal at the process-management layer. To confirm a deployment, deeper verification is needed at each layer:

| Layer | Question | Appropriate Evidence |
|---|---|---|
| Service manager | Is the service registered, enabled, and running? | `systemctl status`, `Get-Service` |
| Process | Are the executable, arguments, and identity correct? | PID, process command line, service configuration |
| Startup | Has the application initialized and become ready? | Readiness endpoint, startup logs, notify state |
| Dependency | Are the database, broker, and required services reachable? | Connection checks, dependency metrics |
| Application | Does the API or worker process requests properly? | Smoke tests, synthetic requests, queue processing |
| Business | Are the business outcomes accurate? | Transaction verification, data reconciliation |

On Linux, `systemctl status` and `journalctl -u` help inspect status alongside logs. On Windows, status can be checked with `Get-Service`, viewing Event Viewer, and application logs. Correlate timestamps, versions, and correlation IDs to link application errors with the corresponding deployment.

For queue-processing workers, checking an HTTP endpoint alone may not be sufficient. Verify that the worker has connected to the broker, received an appropriate test message, and recorded proper processing results. For APIs, test sample requests along the real path, including authentication, dependencies, and data outputs.

## 8. Common Issues When Deploying Services

| Symptom | Possible Causes | Investigation Approach |
|---|---|---|
| Service fails to start | Wrong binary path, missing execute permission, config error, or missing library | Check service definition, exit code, and startup logs |
| Starts and immediately stops | Application exits early, wrong arguments, or not running in foreground | Run controlled test, check process type and logs |
| Continuous restarts | Config error, unavailable dependency, crash, or health watchdog timeout | Check logs per restart attempt, exit status, and restart limits |
| Runs manually but fails as a service | Different user, working directory, PATH, environment, or file permissions | Compare execution environments and grant least-privilege permissions |
| Service Active but API unusable | Application not ready, bound to wrong address/port, or failing dependency | Check readiness, sockets, logs, and dependencies |
| Service takes too long to stop | Work not drained, deadlock, or inappropriate timeout | Check shutdown handler, in-flight work, and stop timeout |
| New version is not being used | Service not restarted, unit not reloaded, or release path unchanged | Verify PID, executable path, and version reported by application |
| Binary rolled back but errors persist | Schema or data changed in an incompatible way | Check migrations, data state, and version compatibility |

When investigating, record timestamps and state before changing configurations. Repeated restarts or clearing logs can destroy evidence of the initial failure. If a service hits a start limit, only reset the failure state after addressing the root cause and preparing a retry plan.

## 9. Service Managers and Container Orchestrators

The OS service manager manages processes on a single machine or operating system. Container orchestrators such as Kubernetes manage workloads at cluster scope, including placement, replicas, rollouts, service discovery, and pod recovery.

Both layers can coexist:

- On Linux hosts, systemd manages the container runtime or host background daemons.
- Kubernetes manages Pods and containers through controllers, kubelet, and the container runtime.
- Applications inside containers typically run in the foreground as the main process so the runtime and orchestrator can track them; running an additional full service manager inside a container is unnecessary unless there is a clear architectural requirement.

Avoid creating two competing supervision layers that restart the same process without understanding their relationship. For example, if an application in a container self-daemonizes and exits its main process, the container runtime may conclude the container has exited even though child processes remain. Designing a clear main process ensures container status, logs, and stop signals propagate accurately.

## 10. Checklist for Deploying Processes via a Service Manager

Before releasing, confirm:

- [ ] The artifact has a defined version, matches the OS architecture, and is placed at the expected installation path.
- [ ] The service definition specifies the correct executable, arguments, working directory, and environment.
- [ ] The service account has least-privilege permissions to read configuration and write data.
- [ ] Dependencies and startup order are declared appropriately; the application still handles unavailable dependencies gracefully.
- [ ] Startup type, enablement, and restart policy match the service's role.
- [ ] The application supports readiness signaling and graceful shutdown within the configured timeout.
- [ ] Secrets are not exposed via command line, repositories, or logs.
- [ ] Logs and status are accessible for post-deployment investigation.
- [ ] Smoke tests confirm the application operates properly along the real path.
- [ ] Previous versions and a rollback plan are prepared; data migrations have a separate plan.

A service manager keeps processes running reliably across the server lifecycle and provides a consistent operational interface. A deployment is only complete when the service definition, artifact, permissions, configuration, and lifecycle behavior align, and the application passes post-startup checks. A service reporting Active or Running is the starting point of verification, not final proof that the application is ready to serve users.
