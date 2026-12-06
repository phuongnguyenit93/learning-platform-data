# Running with an Appropriately Scoped System Account

> **Chapter:** Installation. **Scope:** Sonatype Nexus Repository 3 in artifact build/release pipelines. This lesson focuses on the OS account running the Nexus process, file permissions, and service configuration on Linux, Docker/Kubernetes, and Windows. Example paths are illustrative; cross-check against your actual Nexus version and deployment layout.

## 1. Why Is the Nexus Execution Account a Security and Operational Decision?

Sonatype Nexus Repository typically sits between CI/CD systems and external package registries: receiving internal releases via hosted repositories, caching dependencies via proxy repositories, and serving teams through group repositories. Consequently, the Nexus process accesses **artifacts, metadata, configuration data, upstream credentials, logs, and sometimes sensitive corporate assets**.

If Nexus runs as `root` on Linux or overly privileged `LocalSystem` on Windows, an application vulnerability or operator mistake can impact broad host resources. Conversely, if permissions are overly restrictive or directory ownership is inconsistent, Nexus fails to write logs, upload artifacts, update metadata, or start. The goal is a **dedicated service account with sufficient permissions for Nexus to operate, without unnecessary OS administrative privileges**.

Sonatype recommends using a dedicated OS account and **never running Nexus Repository as `root`**. For archive installations on Linux, the account running Nexus must also have a **valid shell**; do not default to `/usr/sbin/nologin` when using the Nexus launcher without verifying compatibility. You can lock password login, restrict SSH, and omit sudo while retaining the shell needed by the launcher.

### Three Identities That Must Not Be Confused

| Identity | Examples | What Can It Do? |
| --- | --- | --- |
| **OS service account** | Linux user `nexus`, Windows `svc-nexus`, container UID `200` | Runs the Java process, reads/writes Nexus directories, and makes OS-permitted network calls |
| **Nexus application user/role** | `admin`, `ci-publisher`, `ci-reader` | Logs into the UI/API, uploads Maven/npm/Docker packages, reads repositories per Nexus roles |
| **CI/CD or external service account** | GitLab Runner, Jenkins, PostgreSQL account, upstream credentials | Connects to Nexus or the database with its own identity and permissions |

For example, `ci-publisher` with deploy rights to `maven-releases` **does not need** to be the Linux account running Nexus. Likewise, switching the OS user from `root` to `nexus` **does not fix** RBAC rules inside Nexus. Permissions must be set properly at every layer.

## 2. Minimum Required Permissions Matrix

Consider a Linux archive installation with two illustrative paths:

- **Installation directory** `$install-dir`: `/opt/sonatype/nexus` (possibly a symlink to a versioned folder), containing `bin/nexus`, `bin/nexus.vmoptions`, configuration, and binaries.
- **Data directory** `$data-dir`: `/opt/sonatype-work/nexus3`, containing application data and usually `log/`, `tmp/`, blob stores, configuration, and initial admin password. Actual locations can differ; check runtime configuration before granting permissions.

| Object | Permissions for OS User `nexus` | Notes |
| --- | --- | --- |
| Installation directory and launcher | Read, execute, and write where required by the version/launcher | Sonatype docs state the service account needs read/write access to `$install-dir`; scope strictly to that tree |
| `$data-dir` and subdirectories | Read/write/create/delete within Nexus data scope | Critical for embedded DB, blob stores, metadata, config, logs, and tasks |
| `$data-dir/log` and `$data-dir/tmp` | Create/write files, traverse directories | JVM uses `tmp` to unpack or load native libraries; avoid `noexec` mounts for `java.io.tmpdir` |
| Parent directories | **Traverse** (`x` on Linux) to target directories | `rw` on a file does not work if a parent directory lacks execute/traverse rights |
| Required truststores/certs/secrets | Read target files; write only when workflows require | Never leave `admin.password`, TLS private keys, or tokens world-readable |
| Service ports and networking | Bind application port and permitted outbound targets | Use unprivileged ports like `8081`; terminate TLS/443 at a reverse proxy or load balancer |
| External DB, object storage | Use dedicated scoped credentials | Separate OS rights from PostgreSQL and bucket rights; avoid cluster-wide superusers |
| OS admin tools | **No** sudo, root rights, or global write access | Limits blast radius if errors or compromises occur |

**Never run `chmod -R 777` to fix access errors.** It grants excessive permissions and masks root causes such as wrong ownership, missing parent directory traverse bits, SELinux, ACLs, or mount flags.

## 3. Linux Hands-On: Creating the Account and Preparing Directories

### 3.1. Assumptions before starting

In this example, an administrator has downloaded and extracted a supported Nexus Repository 3 release, `/opt/sonatype/nexus` points to the real installation, and data will reside in `/opt/sonatype-work/nexus3`. Creating the user, setting ownership, and installing `systemd` require admin privileges **during setup**; afterward, the **Nexus process** must run under `nexus`.

For running systems, **stop Nexus, verify paths, and take a consistent backup before changing ownership**. Never run recursive ownership changes on `/opt` or `/opt/sonatype` if other applications live there.

Create the account in a way compatible with most Linux distributions using `useradd`:

```bash
sudo groupadd --system nexus
sudo useradd --system --gid nexus \
  --home-dir /home/nexus --create-home --shell /bin/bash nexus
sudo passwd --lock nexus

id nexus
getent passwd nexus
```

Run account creation commands **only once**; if the user/group already exists, inspect existing UID/GID and permissions rather than recreating them. `passwd --lock` disables password login, though it does not replace SSH key restrictions under corporate policy. Never add `nexus` to `sudo` or `wheel`.

### 3.2. Verify paths before changing permissions

In archive installations, `/opt/sonatype/nexus` is often a symlink. `chown -R` on a symlink may not behave as expected, so resolve the **real path** and verify it first:

```bash
NEXUS_INSTALL_REAL="$(readlink -f /opt/sonatype/nexus)"
NEXUS_DATA_DIR=/opt/sonatype-work/nexus3

printf 'Install: %s\nData: %s\n' "$NEXUS_INSTALL_REAL" "$NEXUS_DATA_DIR"
test -n "$NEXUS_INSTALL_REAL"
test -f "$NEXUS_INSTALL_REAL/bin/nexus"
test -d "$NEXUS_INSTALL_REAL/etc"
```

**Mandatory gate before proceeding:** all three `test` checks must pass and the resolved path must be within the administrator-verified Nexus install directory. If any check fails, stop and inspect the directory layout. For the data path, inspect `-Dkaraf.data` and `-Djava.io.tmpdir` in `bin/nexus.vmoptions` or your version's runtime config; never assume data always lives at the example path.

### 3.3. Grant exact permissions on the exact directory trees

Once Nexus is confirmed stopped, paths are verified, and no other service shares those directories:

```bash
sudo install -d -o nexus -g nexus -m 0750 "$NEXUS_DATA_DIR"

# Apply ONLY to the REAL install tree and verified Nexus data tree.
sudo chown -R nexus:nexus "$NEXUS_INSTALL_REAL" "$NEXUS_DATA_DIR"
sudo chmod 0750 "$NEXUS_DATA_DIR"

# Inspect permissions along the paths and parent directories.
namei -l "$NEXUS_INSTALL_REAL/bin/nexus"
namei -l "$NEXUS_DATA_DIR"
ls -ld "$NEXUS_INSTALL_REAL" "$NEXUS_DATA_DIR"
```

`chown` only changes owner/group; **it does not restore execute bits** on the launcher if missing. Preserve the distribution's read/execute modes and adjust only files actually affected. If `NEXUS_DATA_DIR` sits on NFS, an object-backed filesystem, or special storage, evaluate UID/GID, ACLs, `root_squash`, and filesystem support rather than running `chown` blindly.

Test baseline permissions as the actual account that will run Nexus:

```bash
sudo -u nexus /bin/bash -c \
  'test -r /opt/sonatype/nexus/bin/nexus && \
   test -x /opt/sonatype/nexus/bin/nexus && \
   test -w /opt/sonatype-work/nexus3 && \
   echo "OK: launcher and data dir have appropriate permissions"'
```

If this check fails, inspect parent directory permissions, symlinks, and actual user/group membership. You do not need to run Nexus under `sudo` to test write access.

## 4. Configuring Nexus as a `systemd` Service

Nexus should run under a service manager so it starts automatically on reboot and operators can monitor its state. For Linux archive installs, Sonatype documents using `systemd` with `bin/nexus`.

### 4.1. Configuring `nexus.rc` and version differences

In `bin/nexus.rc`, you can specify:

```bash
run_as_user="nexus"
```

From **Nexus Repository 3.80 onward**, `nexus.rc` **is no longer bundled by default**; if needed, create the file inside `bin/`. The `systemd` unit example below also specifies `User=nexus`, which determines the OS user when `systemd` launches the process. Never change the user in one place while leaving conflicting settings in the other. For Docker images, use container user/UID controls rather than editing `nexus.rc` on the host.

### 4.2. Service unit file

Create `/etc/systemd/system/nexus.service` with the sample content below after verifying that `ExecStart` and `ExecStop` paths exist:

```ini
[Unit]
Description=Sonatype Nexus Repository
Wants=network-online.target
After=network-online.target

[Service]
Type=forking
User=nexus
Group=nexus
LimitNOFILE=65536
ExecStart=/opt/sonatype/nexus/bin/nexus start
ExecStop=/opt/sonatype/nexus/bin/nexus stop
Restart=on-abort
TimeoutSec=600
UMask=0027

[Install]
WantedBy=multi-user.target
```

Here `User` and `Group` pin the process identity, `LimitNOFILE` raises the file descriptor cap (Nexus opens many files/sockets), `UMask` restricts default permissions on newly created files, and `TimeoutSec` allows adequate startup/shutdown time. `Restart=on-abort` reflects Sonatype's official example; if switching to a more aggressive restart policy, test how the app behaves during shutdowns and storage faults. `systemd` offers additional sandboxing directives, but enable them one by one only after verifying compatibility with Nexus's writable directories and runtime.

Enable and start the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now nexus.service
sudo systemctl status nexus.service --no-pager
```

On a fresh install, startup may take some time to initialize baseline data. Avoid declaring "startup failed" just because HTTP does not answer in the first few seconds. Check logs and system state to confirm the app is accepting requests.

### 4.3. Verify Nexus is actually running under the right user

Do not stop at `systemctl active`; cross-check **service config**, **live process identity**, and **actual read/write permissions**:

```bash
systemctl show nexus.service -p User -p Group -p MainPID
sudo systemctl status nexus.service --no-pager

# Use MainPID or locate the Java process belonging to Nexus.
ps -eo user,group,pid,comm | grep -E '(^USER|java|nexus)'

# Illustrative data dir log; use your system's actual path.
sudo journalctl -u nexus.service -n 80 --no-pager
sudo tail -n 80 /opt/sonatype-work/nexus3/log/nexus.log

# Local HTTP check; HTTP 200/3xx only confirms the endpoint responds.
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8081/
```

In `ps`, the Java process for Nexus must belong to `nexus`, not `root`. `User=nexus` in the unit file reflects intent, whereas **inspecting the live process** proves it is actually running as expected. If multiple JVMs exist on the host, confirm the exact Nexus PID before drawing conclusions. OS permissions and HTTP readiness must be verified separately: receiving an HTTP code is one step, while testing Maven/npm/Docker uploads and downloads under scoped roles proves the distribution path works.

## 5. Special Notes on Data, Log, and `tmp` Directories

Data paths account for most permission errors. Common subdirectories in `$data-dir` include:

| Relative Path | Purpose | Misconfiguration Symptoms |
| --- | --- | --- |
| `log/` | `nexus.log`, `request.log`, and application logs | Logs not created/rotated; startup error details missing |
| `tmp/` | Temporary files, downloads, file processing, native libraries | Temp file creation failures, `UnsatisfiedLinkError` if mounted `noexec` |
| `blobs/` or custom blob store | Binary artifact payloads | Upload/download failures, blob operation errors |
| `db/` and metadata/data areas (by version) | Repository state, indexes, and storage configs | Nexus fails to open data, lock/database errors, or metadata write errors |
| `admin.password` (at initialization) | Initial admin password | Unreadable during setup; leaks if permissions are too broad |

Directory names and locations vary by database/blob store type and Nexus version. With external PostgreSQL, DB access is governed by a separate PostgreSQL account; OS user `nexus` does not need PostgreSQL admin privileges. With S3 or external object blob stores, separate cloud credentials/roles from local directory rights.

**Warning about `tmp`:** Sonatype explicitly notes that the partition hosting Java's temp directory must not use the `noexec` mount option, because Nexus may map/execute native libraries during startup. Check with:

```bash
findmnt -T /opt/sonatype-work/nexus3/tmp -o TARGET,OPTIONS
df -h /opt/sonatype-work/nexus3
```

If `tmp` does not exist yet, verify the active `-Djava.io.tmpdir` path and create the directory under the proper data dir with matching ownership **before** inspecting the mount. Never delete files inside `tmp` while Nexus is running as a shortcut for fixing permissions. Sonatype also requires sufficient free space in the temp area; disk exhaustion can resemble permission failures.

## 6. Running Non-Privileged in Docker and Kubernetes

### 6.1. Docker: image UID must be able to write `/nexus-data`

The official `sonatype/nexus3` Docker image uses `/nexus-data` for persistent storage and **runs the process as UID 200** per Sonatype guidance. Maintain a persistent volume; if the container is removed while data lives only in the container's ephemeral writable layer, repository data can be lost.

Example using a **named volume** (replace the version tag with a verified official release; never use `latest` in production):

```bash
docker volume create nexus-data

docker run -d \
  --name nexus \
  --restart unless-stopped \
  -p 127.0.0.1:8081:8081 \
  -v nexus-data:/nexus-data \
  sonatype/nexus3:3.98.3

docker exec nexus id
docker exec nexus ls -ld /nexus-data
docker logs --tail 100 nexus
```

Tag `3.98.3` is illustrative at the time of writing; verify tag existence, compatibility, and patch policy before use. Binding only to loopback illustrates placing Nexus behind a reverse proxy/TLS gateway; without a proxy, remote clients cannot connect directly.

For host **bind mounts**, host directory ownership must match the container's UID/GID; pre-create it after verifying the path:

```bash
sudo install -d -o 200 -g 200 -m 0750 /srv/nexus-data

# Use only after preparing the host path and suitable SELinux policy.
docker run -d --name nexus \
  -p 127.0.0.1:8081:8081 \
  -v /srv/nexus-data:/nexus-data \
  sonatype/nexus3:3.98.3
```

On SELinux-enabled hosts, you may also need proper volume labels (such as Docker's `:Z` option for private bind mounts) alongside Unix permissions. Incorrect `chown` or disabling SELinux indiscriminately is not controlled remediation. The image's numeric UID is distinct from any host user named `nexus`: **the kernel checks numeric UID/GID** on bind mounts.

These two `docker run` examples are **alternatives**: run only one container named `nexus` with your chosen volume mode, never both sequentially while the first container still exists.

### 6.2. Kubernetes: `runAsUser`, `fsGroup`, and PVCs

With an official image running as UID 200, an illustrative Pod spec fragment:

```yaml
spec:
  automountServiceAccountToken: false
  securityContext:
    fsGroup: 200
    fsGroupChangePolicy: OnRootMismatch
  containers:
    - name: nexus
      image: sonatype/nexus3:3.98.3
      securityContext:
        runAsNonRoot: true
        runAsUser: 200
        runAsGroup: 200
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      ports:
        - containerPort: 8081
      volumeMounts:
        - name: nexus-data
          mountPath: /nexus-data
  volumes:
    - name: nexus-data
      persistentVolumeClaim:
        claimName: nexus-pvc
```

This is an **illustrative Pod spec snippet**, not a complete deployment manifest: production needs `apiVersion`, `kind`, `metadata`, resource limits, probes, networking, PVC, and environment-specific settings. `runAsUser` sets the process UID; `fsGroup` can apply group permissions on the volume. Effectiveness depends on the CSI driver, StorageClass, NFS/ACLs, and cluster `fsGroup` handling; some environments require pre-provisioned volume permissions or a controlled init step. Do not default to adding a root `initContainer` to fix permissions without checking storage platform capabilities first.

A **Kubernetes ServiceAccount** is an identity for calling the Kubernetes API, distinct from the **Linux UID of the container process**. If Nexus does not query the Kubernetes API, disabling automatic token mounting reduces unnecessary privilege. For HA deployments, follow a Sonatype-supported architecture and edition; **never** raise `replicas: 2` over a shared volume and treat it as HA.

## 7. Windows: Running the Service Under a Dedicated Account

When installing Nexus Repository 3 on Windows, scripts and service launchers differ from Linux. Sonatype provides `bin\install-nexus-service.bat` on current releases for managing the service via Windows Services. The execution account should be a **dedicated local service account or an appropriate domain service account/gMSA** per organizational policy; avoid Domain Admin or `LocalSystem` unless strictly required.

General workflow:

1. Install the service following the **Run as a Service** guide for your running version.
2. In **Services → Properties → Log On**, set the service account and grant **Log on as a service** if local/domain policy requires it.
3. Grant **Read/Execute** and the required **Modify/Write** permissions on the Nexus install and data directories per Sonatype guidance; avoid granting Modify on an entire drive.
4. Check ACLs on parent folders, config files, certificates, logs, and temp directories; restart the service to verify its active identity.
5. On modern Windows service installers, if you modify `nexus.vmoptions` after installing the service, check Sonatype docs because you may **need to reinstall the service** for changes to take effect.

Use **Task Manager → Details** or Process Explorer (*User name* column) to verify the Nexus process runs under the intended account; inspect Event Viewer and `nexus.log` to diagnose service errors. Never place service account passwords in shell commands, PowerShell history, or unprotected text files.

## 8. Troubleshooting When Migrating from `root` to a Service Account

Changing ownership on a system that previously ran as `root` can expose files created under the old UID. When errors appear, check the **exact path in the error message**, UID/GID, and effective permissions before bulk changes.

| Symptom | Common Causes | Verification and Remediation |
| --- | --- | --- |
| Nexus fails to create logs or start | `$data-dir` or a parent folder owned by `root`; missing traverse bit | Run `namei -l`, `ls -ld`, and check `journalctl`; stop service, fix ownership/modes **strictly on Nexus trees** |
| `Permission denied` writing blobs or uploading Maven/npm/Docker | Blob store on a separate mount; UID/GID/ACL mismatch | Check blob store location, mount/ACLs/SELinux; test writes as the active UID |
| `java.lang.UnsatisfiedLinkError ... Operation not permitted` | Mount hosting Java temp has `noexec` | Check `-Djava.io.tmpdir`, run `findmnt -T`, switch to a policy-compliant mount |
| `systemd` fails to start or runs as wrong user | Wrong `User=` in unit, wrong launcher path, inconsistent `nexus.rc` | Run `systemctl cat nexus`, `systemctl show -p User -p Group -p MainPID`, verify exact launcher version |
| Docker/container cannot write `/nexus-data` | Bind mount owner does not match UID 200; PVC driver handles `fsGroup` unexpectedly | Run `docker exec nexus id`, check host/volume ownership, inspect SELinux/CSI policy |
| Permissions break after upgrade | Deployed under another user, updated symlink, or extracted files with wrong owner | Stop service, locate **new** install path and active data dir, apply scoped permissions, re-verify |
| HTTP returns `401/403` while logs/process look healthy | Incorrect Nexus user role or CI credential | Inspect RBAC/realms/tokens inside Nexus; this is usually **not** an OS service account issue |
| Cannot bind ports `80/443` when running non-root | Privileged ports require elevated rights outside service account scope | Place a separate reverse proxy/load balancer on `443` forwarding to Nexus's unprivileged port |

Useful Linux investigation commands:

```bash
systemctl cat nexus.service
systemctl show nexus.service -p User -p Group -p MainPID
sudo journalctl -u nexus.service --since '30 minutes ago' --no-pager

# Adjust paths to match error messages or actual runtime configuration.
namei -l /opt/sonatype-work/nexus3/log
ls -ld /opt/sonatype-work/nexus3 /opt/sonatype-work/nexus3/log
findmnt -T /opt/sonatype-work/nexus3 -o TARGET,FSTYPE,OPTIONS
```

**Remediation safeguards:** never revert Nexus to `root` just to "make it work," never delete the database, and never disable SELinux or remount the entire server without understanding the cause. Before changing ownership on existing data, stop the process and protect recoverability since the database and blob store may have concurrent writes.

## 9. Hands-On Lab with Acceptance Criteria

**Context:** An enterprise is setting up a new Nexus instance so CI/CD can publish Java libraries to `maven-releases`, npm packages to `npm-hosted`, and Docker images to `docker-hosted`, while proxying Maven Central and the npm registry. The platform team must prove Nexus operates under a least-privilege service account.

Perform these steps in order on an authorized VM/lab or staging host:

1. **Inventory:** record Nexus version, install and data paths, current launcher, process user, network ports, blob store type, and backup status.
2. **Create identity:** create Linux user/group `nexus` (or select the equivalent container UID), confirm no sudo rights, and verify the account can execute the launcher.
3. **Set permissions:** check every path—install, `data`, `log`, `tmp`, blob stores, certificates; fix ownership/ACLs strictly within scope.
4. **Configure service:** set up `systemd` with `User=nexus`, `Group=nexus`, enabled at boot; inspect PID/UID and logs.
5. **Test functionality:** from CI or a client, pull Maven/npm dependencies, upload a test artifact with a publisher account, and pull a Docker image; confirm an unauthorized user is denied write access.
6. **Test lifecycle:** restart the service, reboot the lab VM, and verify data/blobs, config, and logs persist; check status, disk capacity, and alerts.

| PASS Criterion | Evidence to Archive |
| --- | --- |
| Nexus process runs under the designated service account | `systemctl show`, `ps`/process UID, or `docker exec id` |
| Account lacks sudo/root and holds only required rights | `id`, role/ACL output, per-path permission table |
| Nexus starts and writes logs/tmp/blobs under proper ownership | Startup logs, new file ownership, data dir access check |
| Maven/npm/Docker work per RBAC policy | Publish/consume pipeline logs and negative permission test results |
| Restart does not lose artifacts or configuration | Re-download artifact results and pre/post checksum/digest match |
| Clear runbook and ownership for upgrades/restores | Owner checklist, backups, mount points, unit config, permission procedure |

**Verification questions:** (1) Why avoid running Nexus as `root` even though directory permissions seem simpler? (2) How do Linux user `nexus` and Nexus user `admin` differ? (3) If `docker exec nexus id` reports UID 200 while a host bind mount is owned by root and writable only by root, why does the container still fail? (4) On `Permission denied`, why must you inspect parent directories, `tmp`, ACLs/SELinux, and actual blob store paths?

Once PASS criteria are verified, the environment has a clear privilege boundary ready for setting up hosted/proxy/group repositories, CI/CD tokens, retention policies, backups, and troubleshooting without relying on root execution.

## 10. Official References

- [Sonatype — Run as a Service](https://help.sonatype.com/en/run-as-a-service.html): service accounts, `systemd`, `nexus.rc`, and Windows service setup.
- [Sonatype — System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): OS account, valid shell, non-root recommendation, and file descriptor limits.
- [Sonatype — Securing Nexus Repository](https://help.sonatype.com/en/securing-nexus-repository-manager.html): least-privilege principles and service account read/write permissions.
- [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): `$data-dir`, `nexus.vmoptions`, Java temp, and `noexec`.
- [Sonatype — Docker image `sonatype/nexus3`](https://github.com/sonatype/docker-nexus3): UID 200, `/nexus-data`, and persistent volume mounting.
