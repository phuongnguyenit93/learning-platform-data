# Running as a Service and Verifying Nexus Repository Startup

## 1. Lesson Objectives

Nexus Repository is the central hub where developers and **Maven, npm, and Docker** pipelines pull dependencies through proxy/group repos and publish artifacts into hosted repositories. When a server reboots or Nexus hits an issue, build, publish, and deploy pipelines can halt even though artifact data remains intact. Operators must therefore know how to **place Nexus under a service manager** and verify that the application is genuinely ready after startup.

By the end of this lesson, you will be able to:

- Distinguish foreground test runs, background runs, and managed OS services.
- Configure a `systemd` service for Nexus Repository 3 on Linux with a dedicated account, paths, and resource limits.
- Understand Windows Service installation and container lifecycle management in Docker/Kubernetes.
- Verify readiness across four layers: **service → process/port → readiness API → live repository operations**.
- Read `journalctl`, `nexus.log`, `jvm.log`, and `request.log` to diagnose startup failures.
- Distinguish a clean startup from read-only mode, write failures, database/blob store faults, or reverse proxy errors.

> **Scope:** Examples apply to **self-hosted Sonatype Nexus Repository 3**. Filenames, integrations, Java runtimes, and service syntax can change across releases. In Sonatype Cloud, the vendor manages process lifecycles so direct OS service actions do not apply.

## 2. A Running Process Does Not Mean the Service Is Ready

In Linux archive distributions, `bin/nexus` supports standard commands:

| Command / Mechanism | Meaning | When Appropriate |
|---|---|---|
| `bin/nexus run` | Runs in the foreground attached to a terminal; stop with Ctrl+C interactively | Controlled testing and troubleshooting |
| `bin/nexus start` | Invokes launcher to start the app in the background | Manual startup or service-manager invocation |
| `bin/nexus stop` | Requests graceful shutdown | Controlled stops |
| `systemctl start nexus` | systemd runs `ExecStart` from the unit file | Linux production operations |
| Windows Services | Service Control Manager manages the service | Windows operations |
| Docker/Kubernetes | Container runtime and orchestrator manage container/Pod lifecycle | Containerized deployments |

Sonatype recommends running Nexus Repository as a **service that starts automatically with the OS** in production. Terminal commands are handy for diagnostics but are not sufficient for availability and recovery management.

~~~mermaid
flowchart TD
  A["OS or container runtime boots"] --> B["Service manager starts Nexus"]
  B --> C["JVM and Nexus process running"]
  C --> D["Application initializes services, config, and storage"]
  D --> E["HTTP listener opens"]
  E --> F{"Status read returns 200?"}
  F -->|Not yet| W["Continue watching logs and timeouts"]
  F -->|Yes| G{"Status writable returns 200?"}
  G -->|Yes| H["Run read and publish smoke tests as needed"]
  G -->|No| I["Allow read-only traffic if appropriate; investigate write state"]
~~~

This flowchart illustrates **verification checkpoints**, not a fixed physical sequence of all internal components. `systemctl is-active` returning `active` or Windows reporting `Running` only reflects the service manager's view of the process. It **does not** guarantee HTTP is serving Maven/npm/Docker traffic yet.

### 2.1. Four verification layers

| Layer | Command / Source | What It Proves | Limitation |
|---|---|---|---|
| Service manager | `systemctl status`, Windows `Get-Service` | Unit/service exists and is managed | Does not verify app readiness |
| Process & listener | PID, `ss -ltnp`, Event Viewer/JVM log | Process exists, port may be listening | Does not verify repository logic |
| Readiness API | `/service/rest/v1/status` and `/status/writable` | Nexus reports read/write readiness | Does not replace hardware, external DB, and disk checks |
| Repository smoke test | Maven resolve, npm install, Docker pull, publish to lab hosted repo | Business workflow works end-to-end | Proves only the tested repo/credential/route |

## 3. Verifying Installation Prerequisites Before Creating the Service

Nexus separates the **installation directory** (program binaries) from the **data directory** (data, config, logs, and persistent state). An archive installation typically looks like:

~~~text
/opt/sonatype/
  nexus -> /opt/sonatype/nexus-<version>/   # symlink to active version
  nexus-<version>/
    bin/nexus
    bin/nexus.vmoptions
    bin/nexus.rc                           # may need to be created manually

/opt/sonatype-work/nexus3/                 # example data directory
  log/
    nexus.log
    jvm.log
    request.log
  ...
~~~

In real setups, the data directory may live elsewhere or on a dedicated volume/mount. Never confuse the **installation directory** with the **data directory**: upgrading binaries is no reason to delete published data. For backup/restore, keep the database, blob stores, and configuration consistent.

Before promoting the service to production, verify:

1. **Service account:** dedicated user such as `nexus` with least privilege; never `root`.
2. **Filesystem permissions:** user can read/execute scripts and write data/log/temp/blob stores; inspect mounts and actual ACLs.
3. **Runtime:** Sonatype-supported Java; official packages from **Nexus 3.87.0** onward include **bundled Java 21**, usually needing no separate system Java. For external JVMs, verify the version compatibility matrix.
4. **Resources:** RAM, I/O, disk space, inodes, and file descriptor limits. Low file descriptor limits can risk data loss; set appropriate limits.
5. **Connectivity:** HTTP/HTTPS ports, reverse proxy, DNS, external PostgreSQL settings, and paths to blob/object storage if used.
6. **Recovery:** verified backup plan and rollback/restore procedure for CI/CD workloads.

**Never execute** example paths containing literal `<version>` in shell commands; replace them with your real installed paths. Consult [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) and [Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html) when Java changes.

## 4. Linux: Running Nexus Under systemd

This section assumes Nexus is extracted in `/opt/sonatype` with symlink `/opt/sonatype/nexus` and data directory `/opt/sonatype-work/nexus3`. Paths are **illustrative**. Never run a manual foreground Nexus instance alongside the service against the same data or port.

### 4.1. Prepare the OS account

Check account and paths:

~~~bash
id nexus
readlink -f /opt/sonatype/nexus
ls -ld /opt/sonatype/nexus /opt/sonatype-work/nexus3
~~~

If the account does not exist on a fresh host, create it using OS user tools, for example:

~~~bash
sudo useradd --system --create-home --shell /bin/bash nexus
~~~

Run `useradd` **only once when the user does not yet exist**, choosing shell and home settings per organizational standards. Grant the user access to the installation directory and write access to the actual data directory. On a **new data directory confirmed to belong exclusively to Nexus**, set ownership:

~~~bash
sudo chown -R nexus:nexus /opt/sonatype-work/nexus3
~~~

On existing systems, check ownership, ACLs, and mounts before modifying anything. Never run `chmod -R 777`; never `chown` all of `/opt` or shared directories. Permissions on **symlink targets** must also be accurate.

### 4.2. Configure the account in `nexus.rc`

In `/opt/sonatype/nexus/bin/nexus.rc`, set:

~~~bash
run_as_user="nexus"
~~~

From **Nexus 3.80**, `nexus.rc` is no longer included in distributions; **create the file** if using this setting. On older releases, inspect the existing file. `run_as_user` and systemd's `User=` must match. Never copy legacy configs blindly without checking compatibility.

### 4.3. Create the unit file

In `/etc/systemd/system/nexus.service`, an example aligned with Sonatype guidance:

~~~ini
[Unit]
Description=Sonatype Nexus Repository
After=network.target

[Service]
Type=forking
LimitNOFILE=65536
ExecStart=/opt/sonatype/nexus/bin/nexus start
ExecStop=/opt/sonatype/nexus/bin/nexus stop
User=nexus
Restart=on-abort
TimeoutSec=600

[Install]
WantedBy=multi-user.target
~~~

| Directive | Role | Notes |
|---|---|---|
| `Type=forking` | Matches `nexus start` backgrounding the app | Does not replace HTTP readiness |
| `ExecStart` / `ExecStop` | Points to scripts of the exact Nexus installation | Paths must exist and be executable |
| `User=nexus` | Runs under dedicated account | Data/log/blob permissions must match |
| `LimitNOFILE=65536` | Raises file descriptor limit for the unit | Verify OS/container limits too |
| `Restart=on-abort` | Restart policy from Sonatype example | Does not restart every failure type; test in real environments |
| `TimeoutSec=600` | Service operation timeout | Large datasets can slow startup |
| `WantedBy=multi-user.target` | Target for boot auto-start | Requires `systemctl enable` |

`After=network.target` only orders systemd units; it **does not guarantee** remote PostgreSQL, object storage, or external networks are reachable yet. If using network mounts or remote DBs, configure explicit dependencies and readiness checks rather than expecting the unit file to act as a health check.

### 4.4. Enable, start, and verify at the service level

~~~bash
sudo systemctl daemon-reload
sudo systemctl enable nexus.service
sudo systemctl start nexus.service

systemctl is-enabled nexus.service
systemctl is-active nexus.service
systemctl status nexus.service --no-pager --full
~~~

`enable` configures boot-time start **without starting the service right away**. `start` launches it now **without enabling boot auto-start**. Verify both independently.

When troubleshooting:

~~~bash
sudo journalctl -u nexus.service -b -n 120 --no-pager
sudo journalctl -u nexus.service -f
~~~

If `start` fails before the JVM and application logger initialize, `journalctl` is usually more informative than `nexus.log`. Inspect exit codes, `ExecStart` failures, user identity, `permission denied`, or `No such file` messages.

## 5. Verifying Startup via Logs and HTTP

### 5.1. Watch application logs

Using the example data directory:

~~~bash
sudo tail -n 120 -f /opt/sonatype-work/nexus3/log/nexus.log
sudo tail -n 120 /opt/sonatype-work/nexus3/log/jvm.log
~~~

`nexus.log` records startup/shutdown events, operational notices, and application errors. `jvm.log` captures JVM stdout/stderr and diagnostics. Never hardcode a single log phrase as a readiness gate, because messages can change across releases. If log files are empty, check the journal, directory creation rights, and JVM prerequisites first.

Check listening ports on Linux:

~~~bash
sudo ss -ltnp | grep ':8081'
~~~

Port **8081** is the typical default UI/API port, though it can be customized. A listening socket only proves the port is open; it **does not prove** Nexus can handle read/write requests.

### 5.2. Official readiness endpoints

Sonatype provides two critical endpoints for Nexus Repository:

- `GET /service/rest/v1/status`: indicates whether the instance can serve **reads**.
- `GET /service/rest/v1/status/writable`: indicates whether it can serve **reads and writes** (not in read-only mode).

Example checks **run directly on the server**:

~~~bash
curl -sS --max-time 10 -o /dev/null -w 'read=%{http_code}\n' \
  http://127.0.0.1:8081/service/rest/v1/status

curl -sS --max-time 10 -o /dev/null -w 'write=%{http_code}\n' \
  http://127.0.0.1:8081/service/rest/v1/status/writable
~~~

| Result | Interpretation |
|---|---|
| **HTTP 200** on `/status` | Application reports ready for reads |
| **HTTP 200** on `/status/writable` | Application reports ready for reads and writes |
| **HTTP 503** | Application is not yet ready for the respective operation |
| **`000` from curl** | No HTTP response received, typically connection refused, timeout, or network/TLS failure; not a standard HTTP code |
| **401/403/404/redirect** | May reflect wrong proxy/base path, ACLs, or a different endpoint; inspect response body and routing config |

In automation, check **curl's exit code**, the HTTP status, and timeouts together. Avoid fixed `sleep 10` delays or infinite waits to judge startup completion. Getting `200` locally on the server also does not prove remote clients have working routes and credentials.

### 5.3. Detailed status check endpoint

In **Nexus 3.81+**, use:

~~~http
GET /service/rest/v1/status/check
~~~

Before 3.81, the equivalent endpoint was `/service/metrics/healthcheck`. The newer endpoint requires admin privileges or **`nx-metrics-all`**. It returns a set of internal checks and can return **HTTP 200 even if individual checks inside are unhealthy**; inspect each `healthy` and `message` field. Never put admin credentials into unauthenticated public probes.

Sample states:

| Service | Read Status | Writable Status | Action |
|---|---|---|---|
| inactive/failed | Unreachable | Unreachable | Inspect journal, scripts, JVM, permissions |
| active | 503 or timeout | 503 or timeout | Wait within timeout bounds or investigate bootstrap error |
| active | 200 | 503 | Can serve reads; pause publishing and investigate write/read-only state |
| active | 200 | 200 | Proceed to test repositories and external dependencies |
| active | 200 | 200, smoke test OK | Verified ready for the tested workflows |

Status endpoints report **internal Nexus state**; they do not replace disk, remote database, or external object storage monitoring. Combine them with resource telemetry and smoke tests.

### 5.4. Testing the CI/CD access path

Once localhost passes readiness checks, query the official HTTPS endpoint:

~~~bash
curl -sS --max-time 10 -o /dev/null -w 'read=%{http_code}\n' \
  https://nexus.example.org/service/rest/v1/status
~~~

If localhost returns `200` while HTTPS from a runner fails, check DNS, TLS certificates, reverse proxy, firewalls, ports, and load balancers. If the status endpoint returns `200` while `mvn deploy` fails, investigate credentials, hosted repository permissions, deployment policy, and storage. For Docker, also inspect registry connectors, token realms, and host/port endpoints.

## 6. Windows: Installing and Managing the Windows Service

On Windows, recent Nexus releases include `bin\install-nexus-service.bat`. Example (from an elevated Command Prompt, substituting real paths):

~~~bat
cd C:\nexus\bin
install-nexus-service.bat

REM If customizing the data directory per the installer:
REM install-nexus-service.bat C:\my-sonatype-work
~~~

Monitor via Services Control Panel (`services.msc`) or PowerShell:

~~~powershell
Get-Service -Name SonatypeNexusRepository
Start-Service -Name SonatypeNexusRepository
Get-Service -Name SonatypeNexusRepository

# Use curl.exe because "curl" in older Windows PowerShell is an alias.
curl.exe -sS --max-time 10 -o NUL -w "read=%{http_code}\n" http://127.0.0.1:8081/service/rest/v1/status
~~~

For modern Windows services, Sonatype also documents `nexus.exe` service commands:

~~~bat
nexus.exe //ES//SonatypeNexusRepository
nexus.exe //SS//SonatypeNexusRepository
~~~

**Version note:** `nexus.exe /start ...` and `/stop ...` belonged to versions **prior to 3.78.0**; use the installer and commands for your current version. With modern Windows installers, editing `nexus.vmoptions` after service installation may **not take effect on a simple restart**: Sonatype instructs reinstalling the service to apply changes.

When the Windows service fails to start:

1. Check **Event Viewer** and service status in `services.msc`.
2. Confirm the service Log On account has proper rights on the application/data directories, Java, and log files.
3. Inspect `<data-dir>\log\nexus.log` and `jvm.log` to see whether the JVM/application initialized.
4. Test `curl.exe` against the local status endpoint, then test HTTPS through the reverse proxy.

Never launch Nexus manually in another terminal sharing the same data directory to "work around" a failing service.

## 7. Docker and Kubernetes: Runtime-Managed Lifecycles

In Docker and Kubernetes, the runtime handles process restarts; you generally **do not install systemd inside containers**. Attach **persistent storage** for the data directory and configure resource limits, write permissions, backups, and health probes properly.

Illustrative Docker setup for a lab using an organization-verified image tag/digest:

~~~bash
docker run -d \
  --name nexus \
  --restart unless-stopped \
  -p 8081:8081 \
  -v nexus-data:/nexus-data \
  sonatype/nexus3:YOUR_APPROVED_TAG
~~~

Inspection commands:

~~~bash
docker ps --filter name=nexus
docker logs --tail 100 nexus
docker inspect --format '{{.State.Status}} {{.RestartCount}}' nexus

curl -sS --max-time 10 -o /dev/null -w '%{http_code}\n' \
  http://127.0.0.1:8081/service/rest/v1/status
~~~

A container in `running` state is not readiness proof, just like `systemctl active`. If a new volume lacks proper permissions, the process may start and immediately exit when trying to write data or logs. Never delete the volume while troubleshooting startup failures.

In Kubernetes, distinguish:

- **startupProbe:** gives bootstrap enough time, especially after upgrades or with large datasets.
- **readinessProbe:** removes the Pod from Service endpoints until `/service/rest/v1/status` returns 200; add writable checks if your architecture requires them.
- **livenessProbe:** detects hung processes; avoid aggressive thresholds that turn temporary DB hiccups into restart loops.

Basic probe template assuming HTTP on 8081:

~~~yaml
startupProbe:
  httpGet:
    path: /service/rest/v1/status
    port: 8081
  periodSeconds: 10
  failureThreshold: 60

readinessProbe:
  httpGet:
    path: /service/rest/v1/status
    port: 8081
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 3
~~~

Delay and timeout figures are **examples**; measure real startup times and tune by version, data volume, database, and load profile. In HA clusters, monitor each node, database, and load balancer independently.

## 8. Locating the Right Logs and Root Causes of Startup Failure

Sonatype stores logs in `<data-dir>/log/`:

| Source | Primary Contents | When to Inspect |
|---|---|---|
| `journalctl -u nexus.service` | Unit errors, exit codes, start/stop/restart history | Service fails to start or crash-loops |
| `nexus.log` | Application startup, shutdown, errors, and warnings | Process is running but not yet ready |
| `jvm.log` | JVM stdout/stderr and JVM diagnostic messages | Suspected JVM, heap, crash, or runtime error |
| `request.log` | Inbound HTTP requests, response codes, timings | UI/API responds yet clients report errors |
| `outbound-request.log` | Outbound HTTP to upstreams (where supported) | Maven/npm/Docker proxy sees upstream failures |
| Windows Event Viewer / `docker logs` / `kubectl logs` | Platform-level process output | Windows service or container fails |

~~~mermaid
flowchart TD
  S{"Did Nexus process start?"}
  S -->|No| J["Service journal / Event Viewer / docker logs"]
  J --> K["Scripts, user, file permissions, JVM, memory"]
  S -->|Yes| R{"GET /status = 200?"}
  R -->|No| L["nexus.log and jvm.log; check bootstrap, DB, storage"]
  R -->|Yes| W{"GET /status/writable = 200?"}
  W -->|No| O["Check read-only mode, database, disk/volume"]
  W -->|Yes| A["Smoke test Maven/npm/Docker"]
  A --> B{"Artifact flows pass?"}
  B -->|No| C["request.log, repo config, auth, cache, Docker connector"]
  B -->|Yes| D["Ready for verified workflows"]
~~~

### 8.1. Troubleshooting table

| Symptom | Causes to Investigate | Appropriate Checks |
|---|---|---|
| `systemctl start` fails immediately, no new `nexus.log` | Wrong `ExecStart`, non-executable script, wrong user, Java fails to launch | `systemctl status`, `journalctl`, verify actual paths |
| Service restarts repeatedly | JVM crash, out of RAM, storage or config error, restart policy | Exit code, `nexus.log`, `jvm.log`, kernel/container OOM logs |
| Process active yet status 503 | Bootstrap still in progress or internal service fault | Track logs over time, verify reasonable startup timeouts |
| Read 200, write 503 | Read-only mode or not ready for writes | Inspect application state, database, and disk free space |
| Status `000` / connection refused | Wrong host/port, no listener, firewall, or stopped service | `ss -ltnp`, HTTP settings, proxy logs |
| `Address already in use` | Another process holds the port | Identify PID/owner and resolve conflict cleanly |
| `Permission denied` on data/log | Wrong service user, ACL, or volume mount | Check live process user and write rights on target path |
| `Too many open files` | Low file descriptor limit | Check `LimitNOFILE` and OS limits |
| Wrong Java runtime | Incompatible external JDK or bad override | Check distribution/JVM and compatibility matrix |
| PostgreSQL or blob store unavailable | External DNS/network/TLS/credentials/mount failure | Test connectivity and dependency health from host/container |
| UI loads yet Maven/npm/Docker fail | Wrong repo, permissions, upstream, cache, or connector | Cross-check endpoint URLs and `request.log` |
| Publish fails while reads succeed | Missing hosted write rights, immutable version, read-only, or disk full | `/status/writable`, roles, deployment policy, free space |

**Common trap from outdated guides:** PID files named `i4jdaemon_...` belong to Sonatype releases **up to 3.77.2**. Starting in **3.78.0**, that mechanism changed. Never delete an "old PID file" based on an old blog post without verifying your version and confirming no active process is running.

### 8.2. Scenario: read status succeeds, yet Maven deploy fails

Suppose after a reboot:

- `systemctl is-active nexus` → `active`.
- `GET /status` → 200.
- `GET /status/writable` → 503.
- `mvn deploy` to `maven-releases` fails.

Check **writable status before suspecting a bad Maven password**. Inspect read-only mode, application logs, database, blob store, and disk space. Once writable returns 200, test publishing to a **lab hosted repository** with a least-privilege account. If the lab succeeds while the real release still fails, inspect `distributionManagement`, publisher roles, existing version conflicts, and redeployment policies on the target repository.

Another scenario: local status returns 200, yet CI cannot download npm packages via `https://nexus.example.org/repository/npm-all/`. Here inspect reverse proxy/TLS/routing, scoped registry settings, runner credentials, cache, and upstream connectivity first. Do not restart Nexus just because one registry endpoint fails.

## 9. Post-Maintenance Restarts and Verification

Because Nexus is central to CI/CD, restarts can interrupt Docker layer uploads, Maven deployments, npm tarball fetches, or background tasks. Maintenance procedures should include:

1. Define a maintenance window and pause/drain active publish jobs; in HA, drain nodes properly.
2. Record pre-change baseline: version, read/write status, disk space, DB/volume health, and logs.
3. Verify backup/restore readiness, especially consistency between database, blob stores, and config.
4. Stop cleanly via the service manager: `sudo systemctl stop nexus.service` or runtime equivalent; wait for completion. Avoid `kill -9` as routine practice.
5. Start back up, watch service journal and `nexus.log`, and verify readiness endpoints.
6. Test dependency resolution via proxy/group and sample publishing to a dedicated hosted repo (if required). Re-enable write pipelines only after checks pass.
7. Document root cause/deltas and verify auto-start across a reboot in an appropriate test environment.

Example:

~~~bash
sudo systemctl restart nexus.service
systemctl status nexus.service --no-pager
sudo journalctl -u nexus.service -b -n 80 --no-pager

curl -sS --max-time 10 -o /dev/null -w 'read=%{http_code}\n' \
  http://127.0.0.1:8081/service/rest/v1/status
curl -sS --max-time 10 -o /dev/null -w 'write=%{http_code}\n' \
  http://127.0.0.1:8081/service/rest/v1/status/writable
~~~

In automation, use a polling loop **with a clear timeout, explicit failure exit, and reasonable interval** to wait for readiness. Never assume that a process staying alive for 10 seconds means it is ready to serve artifacts.

## 10. Practice Lab: Proving the Startup Lifecycle

**Environment:** a lab host running Nexus Repository 3 under systemd or Docker, with at least one test repository. Never restart production outside an approved maintenance window.

### Exercise A — Measuring startup milestones

1. Verify the service and user: `systemctl cat nexus.service`, `id nexus`, and application/data paths.
2. After a controlled start or restart, record the exact timestamp when `systemctl is-active` turns `active`.
3. Read `journalctl` and `nexus.log` to trace bootstrap phases.
4. Watch the HTTP port and query `/status` and `/status/writable`.
5. Record milestones in the table:

| Milestone | Timestamp or Elapsed Time | Evidence |
|---|---|---|
| Service manager accepts start | ... | journal/systemctl |
| JVM/process present | ... | PID/status |
| HTTP listener open | ... | ss/netstat |
| Readiness read 200 | ... | curl /status |
| Writable 200 | ... | curl /status/writable |
| Client successfully pulls package | ... | Maven/npm/Docker + request log |

**Question:** If the service reports `active` at second 5 while HTTP becomes ready at second 80, which health probe prevents CI/CD traffic from arriving too early?

### Exercise B — Simulating recoverable failures safely

- Target a **dummy closed port** in your lab curl command (e.g., 18081) to observe `000/Connection refused`. Do not alter Nexus's real port.
- Query `/status/check` (on a supported Nexus version) with an unprivileged identity, then compare against an account holding the proper privilege. Never store credentials in public scripts.
- From a read-only account, attempt to write to a **lab hosted repo** to distinguish authorization errors from startup failures. Do not alter production roles or redeploy production releases.
- Clean up test state and perform a final read/write and log check.

### Completion criteria

The lab **PASSES** when you have evidence that the service starts automatically under the OS/runtime, the app reports accurate read/write status, logs pinpoint failures, and at least one real artifact flow succeeds through an appropriate repository. A screenshot of `systemctl active` alone is **insufficient**.

## 11. Common Mistakes to Avoid

1. **"Service active means Nexus is ready."** Always check HTTP readiness and test repositories.
2. **"HTTP 200 on the home page means all registries are healthy."** Maven, npm, and Docker rely on separate credentials, routes, and connectors.
3. **"Nexus always needs system Java installed."** Recent official distributions bundle Java 21; check your release.
4. **"Every Nexus distribution includes `nexus.rc`."** From 3.80 onward you must create it yourself if needed.
5. **"`status/check` returning 200 means every check is healthy."** Parse the payload and authenticate appropriately.
6. **"Restarting the service fixes every publish error."** If read/write status is healthy yet uploads fail, inspect the hosted repo, permissions, policies, and storage.
7. **"Delete cache, lock, PID, or data files to speed up startup."** That can corrupt or destroy data; act only after verifying version and root cause.
8. **"Container running means data is safe."** You still need persistent volumes, backups, and verified restore procedures.

## Official References

- [Sonatype: Run as a Service](https://help.sonatype.com/en/run-as-a-service.html) — systemd unit, `nexus.rc`, Windows, and PID changes.
- [Sonatype: Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html) — startup scripts, Windows service, and post-install steps.
- [Sonatype: Status API](https://help.sonatype.com/en/status-api.html) — `status`, `status/writable`, and `status/check`.
- [Sonatype Support: System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository) — interpreting HTTP codes and permissions for status checks.
- [Sonatype: Logging](https://help.sonatype.com/en/logging.html) — `nexus.log`, `jvm.log`, `request.log`.
- [Sonatype: System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) — Java runtime, resources, OS, and file limits.
- [Sonatype: Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html) — runtime/database changes and upgrade guidance.

*All paths, service names, ports, tags, and probe thresholds in examples must be cross-checked against your actual version, edition, OS, and deployment method; this guide focuses on process management and startup verification for Nexus Repository.*
