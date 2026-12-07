# Managing Processes with systemd and a Service Account

When running Prometheus long-term on a Linux host, simply launching `./prometheus --config.file=prometheus.yml` in a terminal is not sufficient. The process can terminate when the SSH session ends; automatic startup after reboot, log collection, data access control, and configuration reloads become difficult to manage. **systemd** handles the process lifecycle, while a **dedicated service account** limits the privileges Prometheus can exercise on the machine.

This lesson belongs to the **Installation** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. It focuses on a **Prometheus Server mode** deployment on Linux: protecting the service account and TSDB data, configuring a systemd unit, operating, reloading, monitoring scrapes, and troubleshooting failures. This provides the foundation for subsequent topics on service discovery, relabeling, PromQL, recording/alerting rules, Grafana integration, performance, and cardinality.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why Prometheus should run under a **non-login service account** and how to assign permissions for binaries, configurations, secrets, and TSDB.
2. Create directory structures following Linux conventions and write a `prometheus.service` unit using `User=`, `Group=`, `StateDirectory=`, `ExecStart=`, and `ExecReload=`.
3. Manage the service with `systemctl`: start, stop, restart, reload, enable, disable, status, and inspect logs with `journalctl`.
4. Distinguish between **configuration reload** and **process restart**, verify health/readiness, and confirm Prometheus scrapes itself.
5. Diagnose common errors: `203/EXEC`, `217/USER`, unreadable YAML, unwritable TSDB, port conflicts, service crash loops, and failed configuration reloads.
6. Apply appropriately scoped systemd hardening constraints for Prometheus while preserving required write access to the data directory.

## 2. Scope and Deployment Model

Examples in this lesson assume an **Ubuntu/Debian or equivalent Linux system with systemd**, administrative privileges via `sudo`, Prometheus installed from an **official checksum-verified binary**, and data stored on a local filesystem. Paths, account names, and ports are illustrative and can be adapted to your distribution or organizational policy.

| Component | Illustrative Path or Identifier | Role |
|---|---|---|
| Prometheus binary | `/usr/local/bin/prometheus` | Runs Server, scrapes metrics, stores TSDB, serves PromQL |
| Validation tool | `/usr/local/bin/promtool` | Validates configuration and rules |
| Primary configuration | `/etc/prometheus/prometheus.yml` | Scrape jobs, rules, storage retention, and integrations |
| Dedicated account | `prometheus`, group `prometheus` | Runs the process without root privileges |
| TSDB and WAL | `/var/lib/prometheus` | Writes time-series data, indexes, and WAL |
| systemd unit | `/etc/systemd/system/prometheus.service` | Manages startup, stop, restart, reload, privileges, and sandboxing |
| Operational logs | systemd journal | Startup, scrape, TSDB, reload, and error warning logs |
| Local API/UI | `http://127.0.0.1:9090` | Queries, target inspection, health/readiness |

```mermaid
flowchart LR
    D["systemd / PID 1"] -->|"start / stop / restart / reload"| P["Prometheus process<br/>User=prometheus"]
    C["/etc/prometheus<br/>root-owned, service readable"] -->|"read config"| P
    P -->|"write WAL, head, blocks"| T["/var/lib/prometheus<br/>service writable"]
    P -->|"HTTP GET /metrics"| E["Exporters / targets"]
    P -->|"PromQL API"| G["Grafana / local operator"]
    P -->|"stdout/stderr"| J["journald"]
```

**Key takeaway:** systemd can initialize the process with root privileges **to set up the environment**, then execute Prometheus itself under the `prometheus` account via `User=`. Prometheus does not need root privileges merely to listen on port 9090 or write TSDB inside a properly permissioned directory.

### Do Not Confuse Three Mechanisms

- **Service account** is the Linux identity (UID/GID), governing who can read/write files and consume system resources.
- **systemd unit** describes how the process runs, when it starts automatically, how failures are handled, and what privilege limits apply.
- **Prometheus configuration** describes scrape/discovery, rule files, remote write, and runtime-supported options; several immutable settings remain in startup flags.

Editing YAML while forgetting to reload leaves the system running with the old configuration. Editing `ExecStart` or swapping the binary while only reloading YAML will not change how the process was launched.

## 3. Preparing Binaries and Verifying Versions

Download the release matching your OS and CPU architecture from the [official download page](https://prometheus.io/download/). Select a **stable/LTS release meeting support requirements**, read release notes, and verify the archive's **SHA-256** against the published value before use. Do not pull download/install scripts from unverified sources or copy checksums from another version.

Example commands to verify an archive after downloading and checking the official checksum:

```bash
sha256sum prometheus-VERSION.linux-amd64.tar.gz
# Compare the printed value with the corresponding SHA-256 on the release page.

tar -xzf prometheus-VERSION.linux-amd64.tar.gz
cd prometheus-VERSION.linux-amd64

./prometheus --version
./promtool --version
```

`VERSION` is a placeholder for the **actual version** you selected; `linux-amd64` applies only if the host uses AMD64 architecture—do not use it verbatim on ARM64. The binary installation commands below assume you are inside the extracted archive directory containing both `prometheus` and `promtool`.

```bash
sudo install -o root -g root -m 0755 prometheus /usr/local/bin/prometheus
sudo install -o root -g root -m 0755 promtool /usr/local/bin/promtool

/usr/local/bin/prometheus --version
/usr/local/bin/promtool --version
```

**Why does root own the binaries?** The Prometheus service account only needs **read/execute** permissions; it should never be able to modify its own executable. When updates arrive, the administrator deliberately installs a verified version.

If installed via a distribution package, binaries and units may reside in different paths. Check `command -v prometheus` and `systemctl cat prometheus` before applying the example paths, avoiding duplicate unit names or overwriting package-manager-managed configurations.

## 4. Creating a Service Account and Least-Privilege Permissions

### 4.1. Non-Login Account

On Linux with `useradd` and `groupadd`, create the system account:

```bash
# Create only if the account/group does not already exist.
sudo groupadd --system prometheus
sudo useradd --system \
  --no-create-home \
  --home-dir /nonexistent \
  --shell /usr/sbin/nologin \
  --gid prometheus \
  prometheus

id prometheus
getent passwd prometheus
```

Before running, check `getent group prometheus` and `id prometheus`; if the account was already created by a package, use the existing account instead of recreating it. The `/usr/sbin/nologin` path may vary across distributions (e.g., `/sbin/nologin`); verify with `command -v nologin`.

This account has a dedicated UID/GID, no real home directory, and no interactive shell. This configuration reduces the likelihood that an incident inside the process spreads to unrelated data and processes. **Do not add `prometheus` to the `sudo` group or grant write access to all of `/etc`.**

There is no need to run Prometheus with `sudo` from the service account. systemd automatically sets the UID/GID per `User=prometheus` and `Group=prometheus`.

### 4.2. Access Permissions by File Type

Set up the configuration and data directories:

```bash
sudo install -d -o root -g prometheus -m 0750 /etc/prometheus
sudo install -d -o prometheus -g prometheus -m 0750 /var/lib/prometheus
```

| Object | Owner / Group | Sample Mode | Rationale |
|---|---|---|---|
| `/usr/local/bin/prometheus`, `promtool` | `root:root` | `0755` | Service can execute, cannot modify binary |
| `/etc/prometheus` | `root:prometheus` | `0750` | Service can traverse directory and read authorized files |
| `/etc/prometheus/prometheus.yml` | `root:prometheus` | `0640` | Service reads YAML, only admin modifies |
| Rule files, `file_sd` configs | Usually `root:prometheus` | `0640` | Read to evaluate rules/discovery |
| Secret files for auth/TLS | Usually `root:prometheus` | `0640` or stricter | Service needs read access to the specific secret, no broad grants |
| `/var/lib/prometheus` | `prometheus:prometheus` | `0750` | Service can write WAL, chunks, blocks |
| Unit `/etc/systemd/system/prometheus.service` | `root:root` | `0644` | Only administrators alter startup definition |

Example installing the YAML file after authoring it locally as `./prometheus.yml`:

```bash
sudo install -o root -g prometheus -m 0640 \
  ./prometheus.yml /etc/prometheus/prometheus.yml

stat -c '%U:%G %a %n' \
  /usr/local/bin/prometheus \
  /etc/prometheus/prometheus.yml \
  /var/lib/prometheus
```

**Do not run `chmod -R 777` on the TSDB directory**, and do not run Prometheus as root merely to bypass `permission denied`. Instead, identify the exact object needing read/write access, its owner, group, parent directory traverse permissions, and systemd sandbox constraints.

If secrets or rule files live in subdirectories, every parent directory along the path also needs **execute/traverse** permission for the service account. Never store plaintext secrets in publicly visible environment variables or YAML files committed to Git.

## 5. Creating a Minimal Prometheus Configuration

Example `/etc/prometheus/prometheus.yml` for **Prometheus Server mode**, self-scraping to verify the data pipeline works:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

storage:
  tsdb:
    retention:
      time: 15d

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

`scrape_interval` controls how often Prometheus actively fetches HTTP metrics; `storage.tsdb.retention.time` is an example retaining data for **15 days**, which should be chosen based on actual capacity. In current Prometheus versions, retention can be set in YAML; the `--storage.tsdb.retention.time` and `--storage.tsdb.retention.size` flags have been marked **deprecated** in command-line documentation. Verify syntax/support against your installed version.

After saving the file with `root:prometheus` ownership and mode `0640`, validate it using the service's own UID:

```bash
sudo -u prometheus /usr/local/bin/promtool check config \
  /etc/prometheus/prometheus.yml
```

Running `promtool` under the `prometheus` account is valuable because, beyond syntax, it can uncover **some read-permission errors** on YAML or rule files at their system paths. `promtool check config` does not replace testing live targets, DNS, TLS, or disk capacity.

Note: the example config only scrapes Prometheus on the same host via loopback. If Prometheus runs in a container or uses multiple network namespaces, `127.0.0.1` may not point where you expect. The unit in this lesson runs directly on the Linux host.

## 6. Writing the `prometheus.service` Unit

Create `/etc/systemd/system/prometheus.service` owned by `root:root` with contents:

```ini
[Unit]
Description=Prometheus Metrics Server
Documentation=https://prometheus.io/docs/introduction/overview/
Wants=network-online.target
After=network-online.target

[Service]
Type=exec
User=prometheus
Group=prometheus
UMask=0027

ExecStartPre=/usr/local/bin/promtool check config /etc/prometheus/prometheus.yml
ExecStart=/usr/local/bin/prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --web.listen-address=127.0.0.1:9090
ExecReload=/bin/kill -HUP $MAINPID

StateDirectory=prometheus
StateDirectoryMode=0750

Restart=on-failure
RestartSec=5s
TimeoutStopSec=120s
LimitNOFILE=65536

NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict

[Install]
WantedBy=multi-user.target
```

Paths in `ExecStart` and `ExecStartPre` are **absolute paths** because systemd executes units in an environment different from an interactive shell. `Type=exec` exists on modern systemd systems; if a very old distribution does not support it, consult that distribution's docs and consider `Type=simple`. The configuration omits `WorkingDirectory` to avoid relying on a current directory; all data paths are absolute.

### Explaining Key Directives

| Directive | Specific Effect |
|---|---|
| `Wants=network-online.target`, `After=...` | Orders startup after `network-online` when available; **does not guarantee all exporters or remote backends are ready** |
| `Type=exec` | systemd verifies the binary's `execve` step; **not equivalent to Prometheus health/readiness** |
| `User=` / `Group=` | Executes Prometheus under the service account's UID/GID |
| `UMask=0027` | Restricts default permissions of files created by the process; does not replace owner/ACL checks |
| `ExecStartPre=promtool check config` | Prevents starting Prometheus if the configuration fails pre-start validation |
| `ExecStart=prometheus ...` | Points to the exact binary, YAML file, TSDB storage path, and API address |
| `ExecReload=/bin/kill -HUP $MAINPID` | Sends `SIGHUP` so Prometheus reloads configuration/rules |
| `StateDirectory=prometheus` | systemd manages `/var/lib/prometheus` for the service |
| `StateDirectoryMode=0750` | Default permissions for newly created state directory |
| `Restart=on-failure` | Automatically restarts on process failure; does not auto-restart after a normal `systemctl stop` |
| `RestartSec=5s` | Delay before attempting a restart |
| `TimeoutStopSec=120s` | Gives the process time for a clean shutdown; afterward systemd may force-stop per policy |
| `LimitNOFILE=65536` | Raises file descriptor limit if appropriate for deployment scale |
| `NoNewPrivileges=true` | Prevents the process and child processes from gaining new privileges via exec |
| `PrivateTmp=true` | Provides a private `/tmp` namespace for the service |
| `ProtectHome=true` | Hides home directories from the process, preventing dependencies on files under `/home` |
| `ProtectSystem=strict` | Mounts most of the filesystem read-only inside the service namespace; writable paths must be explicitly allowed |
| `WantedBy=multi-user.target` | Enables the service during standard system boot |

**Why isn't `ReadWritePaths=/var/lib/prometheus` specified?** systemd permits paths declared via `StateDirectory=` to remain writable even when `ProtectSystem=strict` is set. With this configuration, `/var/lib/prometheus` serves both as a systemd-managed directory (owner/group) and as a write exception. If you move TSDB to `/mnt/metrics`, you must manually verify ownership, mount permissions, declare appropriate writable paths (e.g., `ReadWritePaths=...`), and manage mount ordering.

**Hardening in practice:** some systemd restrictions require specific kernel features or systemd versions. If hardening prevents the service from starting, inspect the logs and adjust the **specific directive related to the error**; do not disable all protections before identifying the root cause.

## 7. Enabling the Service and Verifying Across Three Layers

After installing the unit file with owner `root:root` and mode `0644`:

```bash
# Verify unit syntax and instruct systemd to reload unit definitions.
sudo systemd-analyze verify /etc/systemd/system/prometheus.service
sudo systemctl daemon-reload

# Start immediately and enable on future reboots.
sudo systemctl enable --now prometheus

# Check service status and recent logs.
sudo systemctl status prometheus --no-pager
sudo journalctl -u prometheus -n 100 --no-pager
```

`systemd-analyze verify` checks unit structure and references at the systemd level; it **does not guarantee** the binary can run or Prometheus is ready. You may need to omit unsupported directives on older systemd versions; do not ignore path and permission errors just because syntax verification succeeds.

### Layer 1 — Process PID and Identity

```bash
systemctl is-active prometheus
systemctl is-enabled prometheus
systemctl show prometheus -p MainPID -p User -p Group -p ExecMainStatus
ps -o pid,user,group,cmd -C prometheus
```

Verify the `USER` and `GROUP` columns show `prometheus`. `systemctl is-active` reports process status according to systemd; it **does not prove Prometheus finished loading TSDB or succeeded at scraping**.

### Layer 2 — HTTP Health and Readiness

```bash
curl -fsS http://127.0.0.1:9090/-/healthy
curl -fsS http://127.0.0.1:9090/-/ready
```

`/-/healthy` is designed by Prometheus to return HTTP 200 when the health endpoint is serving; `/-/ready` returns HTTP 200 when **ready to serve requests/queries**. Do not interpret these two signals as meaning all targets are UP or that alerts, recording rules, and Grafana are working correctly. If the API binds to loopback, test from that Linux host or through a properly secured access path.

### Layer 3 — Data Scraped and Written to TSDB

Wait at least one scrape interval (`15s` in this example), then query:

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="prometheus"}' \
  http://127.0.0.1:9090/api/v1/query
```

A value of `up{job="prometheus"} == 1` confirms a successful self-scrape. You can open `http://127.0.0.1:9090/targets` in an authorized environment to inspect scrape schedules and errors. For a broader readiness view, also monitor `prometheus_tsdb_head_series`, disk capacity, and logs.

## 8. Daily Lifecycle Management Commands

| Purpose | Command | Notes |
|---|---|---|
| Start service | `sudo systemctl start prometheus` | Does not enable on boot if not yet enabled |
| Stop gracefully | `sudo systemctl stop prometheus` | systemd sends stop signal; Prometheus flushes/closes TSDB/WAL |
| Restart | `sudo systemctl restart prometheus` | PID changes; usually causes a brief scrape/query interruption |
| Reload YAML/rules | `sudo systemctl reload prometheus` | Invokes `ExecReload` sending `SIGHUP`; does not change flags/binary |
| Enable on boot | `sudo systemctl enable prometheus` | Does not necessarily start immediately |
| Disable on boot | `sudo systemctl disable prometheus` | Does not stop the currently running process |
| Enable and start | `sudo systemctl enable --now prometheus` | Useful for initial deployment |
| View status | `sudo systemctl status prometheus --no-pager` | Checks `active`, exit status, recent log lines |
| Follow logs | `sudo journalctl -u prometheus -f` | Real-time log stream from systemd journal |
| Logs by time window | `sudo journalctl -u prometheus --since '1 hour ago'` | Investigating before/after an incident |
| View merged unit | `sudo systemctl cat prometheus` | Includes overrides/drop-ins if present |
| Inspect startup failures | `sudo systemctl show prometheus -p Result -p ExecMainStatus` | Use alongside `journalctl` to find root cause |

**A critical distinction:** `systemctl daemon-reload` only tells systemd to **re-read unit files**; it **does not tell Prometheus to reload `prometheus.yml`**. Conversely, `systemctl reload prometheus` runs the unit's `ExecReload` so Prometheus reloads YAML/rules, but it **does not reload `ExecStart=` contents**.

## 9. Editing Configuration Without Unnecessary Disruption

Suppose we add a new scrape job:

```yaml
scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: node
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

This is a **replacement `scrape_configs` section** for the example YAML, not the complete config file. Add the `node` job only if node exporter is actually running on the host and exposing `/metrics` on port 9100.

Follow these steps:

1. Edit `/etc/prometheus/prometheus.yml` with admin privileges while keeping owner/group `root:prometheus` and mode `0640`.
2. Validate config under the **service UID**: `sudo -u prometheus /usr/local/bin/promtool check config /etc/prometheus/prometheus.yml`.
3. If validation PASSES, run `sudo systemctl reload prometheus`.
4. Check logs `sudo journalctl -u prometheus -n 50 --no-pager` and the metric `prometheus_config_last_reload_successful`.
5. Query `up{job="node"}` or visit the Targets page to verify the new target appears in the list.

```promql
prometheus_config_last_reload_successful{job="prometheus"}
```

A value of `1` means Prometheus recorded the configuration reload as successful; `0` indicates the last reload failed. You can track the timestamp of the last successful reload via `prometheus_config_last_reload_success_timestamp_seconds`. Also inspect logs and the new job; `systemctl reload` status alone **may return success as soon as `SIGHUP` is sent**, before the application finishes processing YAML.

If the new YAML file is invalid, Prometheus rejects the new configuration and continues running with the old configuration. That is why **pre-validation** and **post-reload verification** are both essential.

### Changes That Require a Restart

- Replacing the Prometheus/`promtool` binary or changing immutable flags in `ExecStart` such as `--web.listen-address` or `--storage.tsdb.path`.
- Adding/editing unit directives: `User=`, `Group=`, `ProtectSystem=`, `StateDirectory=`, `LimitNOFILE=`.
- Changing other system settings that Prometheus reads only at startup.

When **editing the unit file**, first run `sudo systemd-analyze verify ...` and `sudo systemctl daemon-reload`, then `sudo systemctl restart prometheus` in an appropriate maintenance window. For systems requiring HA, maintain redundant collectors to avoid scrape gaps. **Do not assume every YAML edit requires a restart**; scrape configs and rules can be reloaded with `SIGHUP`.

## 10. Reading Logs and Diagnosing Service Failures

If the service is not running:

```bash
sudo systemctl status prometheus --no-pager -l
sudo journalctl -u prometheus -b -n 150 --no-pager
systemctl show prometheus -p ExecMainStatus -p Result -p MainPID
sudo -u prometheus /usr/local/bin/promtool check config /etc/prometheus/prometheus.yml
```

| Symptom | Common Cause | Diagnostic Check and Fix |
|---|---|---|
| `status=203/EXEC` | Binary missing, wrong path/architecture, missing execute permission | `ls -l /usr/local/bin/prometheus`, `file /usr/local/bin/prometheus`, `--version`; fix binary/`ExecStart` |
| `status=217/USER` | Service account missing or invalid | `id prometheus`, `getent passwd prometheus`, check `User=` |
| `permission denied` on YAML | Wrong file permissions or missing parent directory traverse permission | `namei -l /etc/prometheus/prometheus.yml`, `sudo -u prometheus promtool check config ...` |
| `permission denied` on TSDB | Wrong data directory owner or sandbox blocking writes | `stat`, `namei -l /var/lib/prometheus`, `StateDirectory=`, `ProtectSystem=`, and write path |
| `bind: address already in use` | Port 9090 occupied by another process | `sudo ss -ltnp '( sport = :9090 )'`; stop conflicting process or choose another port |
| `active` but `/-/ready` fails | TSDB not ready yet, startup in progress, or internal error | Read `journalctl`; monitor resources, health, and readiness over time |
| `up=0` for a target | Target not returning metrics or scrape error | Test URL from Prometheus host, check DNS, firewall, TLS, auth, timeout, `Status → Targets` |
| Reload called yet new job missing | Invalid YAML, unreadable rules, service didn't reload, or wrong file edited | Check `prometheus_config_last_reload_successful`, logs, actual `--config.file`, and config API |
| Service continuously restarting | Config failure, missing permissions, resource exhaustion, or TSDB error | `journalctl -u prometheus`, `ExecMainStatus`; fix root cause before resetting failure state |
| TSDB fills disk | Improper retention, rising series/cardinality, undersized volume | Check filesystem, head series, retention; expand disk or optimize ingestion |

`systemctl reset-failed prometheus` only **clears the systemd failed state / restart limit counter**—it does not fix startup errors. Use it only after fixing the root cause and needing to request a restart.

### TSDB Permission Errors Must Be Handled Carefully

When migrating from a root-run process to a service account, existing data may still be owned by `root`. **Do not hastily run `chown -R` on a large TSDB actively being written to**; changing ownership can take a long time, affect maintenance windows, and leave state hard to reason about. Stop the process cleanly, check backups/snapshots, verify the exact directory, ownership, and migration plan. `StateDirectory=` can adjust ownership if existing data has mismatched owners, so evaluate it before going to production.

Similarly, if `/var/lib/prometheus` is a separate disk mount, ensure the filesystem is mounted **before Prometheus starts** and has appropriate write permissions. For non-default volume paths, consider `RequiresMountsFor=` and matching sandbox directives.

## 11. Choosing Resource Limits and Protections for Production

### 11.1. Securing the HTTP Path

The example unit uses `--web.listen-address=127.0.0.1:9090` to **listen on loopback only**. This is easy to control for labs or servers running a reverse proxy on the same host. **Grafana on another host will not be able to access this port directly.** Appropriate options:

- Use an SSH tunnel when operating from a workstation, e.g., `ssh -L 19090:127.0.0.1:9090 ops@prometheus-host`, then open `http://127.0.0.1:19090`.
- Use a reverse proxy or configure `--web.config.file` to provide TLS/authentication and permit only required networks and users.
- Use network policies/firewalls/VPNs to restrict the API within the monitoring infrastructure.

Do not enable `--web.enable-lifecycle` or `--web.enable-admin-api` by default. Administrative endpoints can cause significant mutations; this lesson reloads via `SIGHUP` from systemd and does not need the HTTP reload API enabled.

### 11.2. Memory, CPU, and File Descriptor Limits

Prometheus requires RAM and disk proportional to series count, scrape interval, labels, histograms, and PromQL query load. `LimitNOFILE=65536` raises the file descriptor limit for a service opening many connections/files, but it **does not solve** high cardinality or a full TSDB disk.

systemd supports `MemoryMax=`, `CPUQuota=`, and other resource limits, though you should measure a real workload profile first. If memory limits are set too low, the kernel may OOM-kill Prometheus; with `Restart=on-failure`, the service restarts repeatedly, increasing the risk of observability gaps.

For local storage, use a filesystem with proper POSIX semantics and durability; **do not use NFS/EFS for local TSDB storage** per Prometheus recommendations. Choose retention based on data budget; monitor disk usage, ingestion rate, and leave headroom for compaction. In current versions, retention settings can be placed under `storage.tsdb.retention` in YAML.

### 11.3. Self-Monitoring Metrics Worth Tracking

| Metric or Indicator | Why It Matters |
|---|---|
| `up{job="prometheus"}` | Prometheus self-scrape succeeded; distinct from HTTP readiness |
| `prometheus_config_last_reload_successful` | Detects failed config reloads after systemd sent the reload signal |
| `prometheus_tsdb_head_series` | Number of series in TSDB head; correlates with RAM/cardinality |
| `process_resident_memory_bytes` | Resident memory footprint of the process |
| `process_start_time_seconds` | Timestamp of process start/restart |
| `scrape_duration_seconds` | Whether scrapes approach timeouts or hit slow targets |
| `node_filesystem_avail_bytes` from node exporter | Available filesystem space on the TSDB volume (when exporter is present) |
| `systemctl` / `journalctl` | PID, exit codes, restart loops, filesystem permissions, and startup errors |

Grafana can use Prometheus running in Server mode as a data source; recording/alerting rules run according to Prometheus configuration. Resource limits should be chosen based on real measurements. When Prometheus goes completely down, dashboards querying **only that Prometheus** may also stop working; to alert on Prometheus's own availability, add independent external monitoring suited to your architecture.

## 12. Upgrade and Recovery: Procedures to Prepare

A binary upgrade requires a **process restart**, because YAML reload cannot load a new executable. Preparation flow:

1. Check the running version with `/usr/local/bin/prometheus --version` and read release notes—especially changes to TSDB, configuration, CLI flags, and `remote_write`.
2. Back up configs, rules, the unit file, and **ensure a valid TSDB backup/snapshot mechanism** matching retention and data-preservation requirements. Do not treat arbitrarily copying an active WAL directory as a consistent backup.
3. Verify checksums and test the binary, `promtool check config`, and `promtool check rules` with the new version in a test environment.
4. Schedule maintenance or perform rolling updates if running a Prometheus HA pair; avoid upgrading both replicas simultaneously.
5. Stop/restart the service cleanly when swapping the binary. Ensure binary ownership is `root:root` and permissions are `0755`.
6. After restarting, check `/-/ready`, `up`, WAL/TSDB logs, series count, rules, and Grafana. If rollback is needed, evaluate **TSDB data compatibility between versions** before reverting to the old binary.

**Do not delete `/var/lib/prometheus` simply because the server fails to start.** That directory holds historical data, WAL, and indexes; deleting it destroys queryability across past time ranges. When corruption is suspected, follow official backup/restore guidance, pinpoint the exact damaged block/WAL, and assess data loss before intervening.

## 13. Lab Exercise: Turning Prometheus into an Auto-Starting Service

**Prerequisites:** A Linux VM with systemd and `sudo` access, checksum-verified Prometheus binaries, port 9090 free, and sufficient local disk. Run only in a lab; if Prometheus already exists on the host, inventory the service and data first to avoid overwriting.

### Part A — Account and Filesystem

1. Check `id prometheus`; if absent, create the account/group as in Section 4.
2. Install root-owned binaries in `/usr/local/bin` and verify both `prometheus --version` and `promtool --version`.
3. Create `/etc/prometheus` and `/var/lib/prometheus` with permissions per the table in Section 4.
4. Place the self-scrape YAML at `/etc/prometheus/prometheus.yml`; run `sudo -u prometheus promtool check config ...`.

**Expected outcome:** the `prometheus` account can read config and write to the data directory, but cannot modify binaries or root-owned YAML.

### Part B — systemd Unit and API

1. Create `/etc/systemd/system/prometheus.service` per Section 6, keeping `User=prometheus` and `Group=prometheus`.
2. Run `sudo systemd-analyze verify`, `sudo systemctl daemon-reload`, and `sudo systemctl enable --now prometheus`.
3. Verify `systemctl is-active` returns `active`, `is-enabled` returns `enabled`, and `ps` shows USER=`prometheus`.
4. Verify `/-/ready` returns HTTP 200 once Prometheus is ready; after at least one scrape cycle, `up{job="prometheus"}` returns `1`.
5. Inspect `journalctl -u prometheus` to recognize startup lines and TSDB load messages.

### Part C — Reload and Status Checks

1. Make a valid YAML edit (e.g., adjust `scrape_interval` on a test job) and validate with `promtool` under the service UID.
2. Run `sudo systemctl reload prometheus` and confirm `prometheus_config_last_reload_successful == 1`.
3. Compare PID before and after reload via `systemctl show ... -p MainPID`: PID should remain **unchanged**.
4. Practice `sudo systemctl restart prometheus`; verify PID and `process_start_time_seconds` change, then `/-/ready` recovers.
5. Practice `sudo systemctl stop prometheus` then `start` in the lab; observe status and logs, confirming historical data within retention remains queryable.

### Part D — Controlled Fault Diagnosis

In the lab, **temporarily alter a path or YAML in a test copy** to induce an error and then restore it; do not edit TSDB files to induce corruption. Answer:

- Why can't a unit with `status=203/EXEC` be fixed by `promtool check config`?
- Why does a command succeed under `sudo` yet fail under `User=prometheus`?
- Why can `systemctl reload` return a zero exit code while Prometheus keeps using the old YAML?
- Why doesn't `systemctl daemon-reload` reload `scrape_configs` when the unit hasn't changed?
- Why do `systemctl status active` and `/-/ready` not prove `up` equals 1 for every target?

Each answer should pinpoint the **responsible layer**: binary/systemd path, UID/filesystem permissions, Prometheus config, API readiness, or scrape.

## 14. Pre-Production Checklist

| Item | Completion Criteria |
|---|---|
| Binary | Trusted release source, right CPU/OS, checksum verified, version recorded |
| Account | `prometheus` has dedicated UID/GID, no login shell, process never runs as root |
| Filesystem | Binaries and YAML owned by root; service has read-only config access and write access only to TSDB |
| systemd | Unit verified, `enable --now`, sensible restart policy, no crash loops |
| Hardening | `NoNewPrivileges`, `ProtectSystem`, `ProtectHome`, `PrivateTmp` work alongside data paths |
| HTTP | Appropriate listen address, firewall/TLS/auth; lifecycle/admin APIs disabled unless needed |
| Scrape | `/-/ready` OK, self-scrape `up=1`, target discovery/rules tested |
| Reload | Documented check config → `systemctl reload` → reload metric/log verification flow |
| Storage | Appropriate local POSIX volume, disk/RAM/cardinality monitored, deliberate retention |
| Operations | Journal logs, designated owner, upgrade/rollback/backup plan, and independent alerting |

## 15. Official References

- [Prometheus — Download](https://prometheus.io/download/): choose release/architecture and verify SHA-256.
- [Prometheus — Installation](https://prometheus.io/docs/prometheus/latest/installation/): binary installation and execution options.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--config.file`, `--storage.tsdb.path`, `--web.listen-address`, and retention.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): YAML, reloading via `SIGHUP`, and storage.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready`, and reload.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB/WAL, filesystems, retention, and backups.
- [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): `User=`, `Group=`, `StateDirectory=`, `ProtectSystem=`, and namespaces.
- [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): `ExecStart=`, `ExecStartPre=`, `ExecReload=`, restart/stop.
- [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html), [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): service management and logging.

**Remember:** Prometheus is lifecycle-managed by systemd, runs under a **least-privilege service account**, reads config from `/etc/prometheus`, and writes WAL/TSDB into `/var/lib/prometheus`. Before every start or reload, validate YAML with `promtool` under the exact service UID; afterward, verify **process → readiness → scrape → PromQL data**. Securing data and permissions from the start makes downstream discovery, rules, Grafana, and cardinality management far more reliable.
