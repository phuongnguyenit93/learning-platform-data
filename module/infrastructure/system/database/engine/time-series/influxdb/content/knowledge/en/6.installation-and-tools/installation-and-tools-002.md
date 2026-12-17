# Installing InfluxDB Using Binaries or OS Packages

> **Chapter:** Installation and Tools  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Goal:** Install InfluxDB for the correct generation, understand when to choose a standalone binary or DEB/RPM package, verify the service and test-written data; prepare the configuration to continue learning measurements/tables, tags, fields, timestamps, InfluxQL/Flux/SQL, Telegraf, retention, alerting, and operations.

## 1. Why Must You Choose the InfluxDB Generation Before Downloading?

The name “InfluxDB” refers to a **product family across multiple generations**, not a single identical set of installation commands. Picking the wrong package easily causes configuration and query failures even when the process starts successfully. For example, the `influx` command is typically the 1.x/2.x CLI, whereas `influxdb3` is the InfluxDB 3 CLI; Flux is used in 2.x, **not** as the query language for InfluxDB 3.

| Component | InfluxDB 1.x OSS | InfluxDB 2.x OSS (TSM) | InfluxDB 3 Core |
|---|---|---|---|
| Server process | `influxd` | `influxd` | `influxdb3 serve` |
| Common CLI | `influx` (InfluxQL shell) | `influx` version 2.x, may require separate installation | `influxdb3` integrates administration and query commands |
| Typical default HTTP port | **8086** | **8086** | **8181** |
| Data organization | Database + retention policy | Organization + bucket | Database + table |
| Primary query language | InfluxQL | Flux; InfluxQL if the corresponding compatibility mode is configured | SQL and InfluxQL; Flux not supported |
| Installation format | DEB/RPM, binary tarball on released platforms | DEB/RPM, binary tarball on released platforms | InfluxDB 3 Core binary/installer; OS package availability must be confirmed on the release page of the exact version |
| Post-install initialization | Configure database, users, and auth | Initial user/org/bucket/token setup | Run server with node ID and storage; create tokens/databases via 3.x CLI |

**Example scope:** Linux x86_64 (amd64) environment with systemd; shell commands use Bash syntax. For Linux ARM64, macOS, Windows/WSL, or Enterprise/Cloud editions, select the corresponding artifacts and guides. Patch versions, packaging, and administrative endpoints may change; therefore steps use `VERSION` or `ARTIFACT_URL` variables where you must substitute the **actual URL from the official release page**.

This lesson focuses on **binary or OS package** installation. Containers, Kubernetes, managed Cloud, and backup/HA are separate deployment topics; do not assume a single-node lab setup is production-ready.

## 2. Binary or OS Package?

| Criterion | Binary/Tarball | DEB/RPM Package or APT/DNF Repository |
|---|---|---|
| Distribution method | Extract and place binaries into a chosen directory | Package manager installs executables, metadata, and possibly services/configs |
| Best suited when | Labs, environments avoiding extra repos, needing exact path control or testing multiple versions | Long-lived Linux servers using systemd, standardized inventory, automated package management |
| Version management | Manually download/place binaries per version | Managed via package names and repository policies |
| Boot-time startup | Usually requires creating a systemd unit or managing the process manually | Many packages ship a systemd unit; **must verify the actual unit name** |
| Data storage location | Determined by flags/config and the runtime user | Often has default paths; check configuration and permissions |
| Upgrade/uninstall | Replace binary manually, preserve data dir/config, manage rollback | Use APT/DNF/RPM, still requires backups and migration checks |
| Common risks | Wrong architecture binary, missing libraries, accidentally running as root, data loss from choosing temp directories | Wrong-generation repo, unintended major version upgrade, unexpected service name, overwriting config |

**Starting recommendation:** on standard Linux servers where official packages exist for the target generation, using the package manager simplifies lifecycle management. For InfluxDB 3 Core, if your chosen release provides an official binary/installer without a suitable distro package yet, install the binary and create a dedicated systemd unit. Never assume every generation uses the same package name.

## 3. Preflight: Verify OS, Architecture, and Permissions

On the target host, run these read-only checks:

```bash
cat /etc/os-release
uname -s
uname -m
getconf LONG_BIT
command -v systemctl
id
df -h
free -h
```

Explanation:

- `uname -m` returning `x86_64` typically maps to `amd64` artifacts; `aarch64` typically maps to `arm64`. Do not run an ARM64 binary on x86_64 or vice versa.
- `/etc/os-release` identifies the distro and version so you pick the right package: Debian/Ubuntu typically use DEB/APT; RHEL/Rocky/Alma/Fedora typically use RPM/DNF.
- Distros using glibc, musl, or different system libraries may require different artifacts; **do not** infer compatibility from CPU architecture alone.
- `systemctl` indicates whether systemd is present on the host; containers or WSL without systemd enabled must manage processes differently.
- `df -h` and `free -h` catch insufficient disk space/RAM; minimum resource requirements still depend on ingest rate, cardinality, queries, and engine version.

Check commonly used ports:

```bash
sudo ss -lntp | grep -E ':8086|:8181' || true
```

A port in use is not necessarily InfluxDB: check the PID/process before changing configuration. If the host already runs InfluxDB, read the version from the running binary and know its data dir before installing another version; never share a single data directory between two generations.

### 3.1. Details to Record in the Deployment Sheet

| Field | Example | Reason |
|---|---|---|
| Engine | InfluxDB 3 Core or 2.x OSS | Determines commands, storage, and querying |
| Release version | Exact version from official artifact | Reproducible and avoids accidental major jumps |
| OS/architecture | Ubuntu x86_64 | Choose the right tarball/DEB |
| Bind address | `127.0.0.1:8181` in lab if configurable | Minimizes exposure surface |
| Service user | `influxdb3` or `influxdb` | Avoid running as root unnecessarily |
| Data dir | `/var/lib/influxdb3` | Persists across restarts |
| Port, TLS, auth | Version-appropriate ports and mechanisms | Connectivity and security |
| Artifact source and checksum | InfluxData page + verified SHA-256 | Integrity traceability |
| Backup/rollback | Snapshot before upgrade | Protects data |

## 4. Downloading Binaries from Official Sources, Verifying, and Extracting

The general workflow applies to tarballs of 1.x, 2.x, or 3 Core, with different filenames. Obtain the **URL for the exact OS, architecture, and version** from InfluxData's official downloads page: <https://www.influxdata.com/downloads/> or the Install page of the product line.

### 4.1. Shell Workflow with Artifact Verification

The example below **intentionally uses input variables** so it does not hardcode a version or URL that may become outdated:

```bash
# Bash/Linux. Replace URL and SHA256 with published values for the EXACT artifact version.
ARTIFACT_URL='https://<official-influxdata-download-url>/<artifact>.tar.gz'
EXPECTED_SHA256='<64-hex-digits-from-official-checksum>'
ARCHIVE='influxdb-release.tar.gz'

curl --fail --location --show-error \
  --output "$ARCHIVE" "$ARTIFACT_URL"

# Compare downloaded hash against checksum from a trusted release channel.
printf '%s  %s\n' "$EXPECTED_SHA256" "$ARCHIVE" | sha256sum --check -

# Only extract when checksum PASSES.
mkdir -p ./influxdb-extracted
tar -tzf "$ARCHIVE" | head -n 20
tar -xzf "$ARCHIVE" -C ./influxdb-extracted
```

If the release page provides a **checksum file** or **PGP signature**, verify the exact file and fingerprint/key confirmed from the official channel. SHA-256 detects mismatches against the checksum; it **does not** prove the source is trustworthy if the checksum itself came from an untrusted source. Never execute a downloaded script directly via `curl | sh` without inspecting its contents and origin first.

**Do not run the example verbatim with `<...>`:** those values are placeholders and must be replaced with the real URL/checksum. Check the exit code: if `sha256sum --check` does not PASS, stop, re-download, and verify the source.

### 4.2. Locating the Actual Binary Path Inside the Tarball

Directory structures inside archives **vary by generation/release**. Locate the binary inside the extracted folder:

```bash
find ./influxdb-extracted -type f \
  \( -name 'influxd' -o -name 'influx' -o -name 'influxdb3' \) \
  -print
```

After identifying the right file and testing its version, you can install it:

```bash
# Principle example: replace the path with the actual file just found.
sudo install -m 0755 \
  /absolute/path/to/extracted/influxd \
  /usr/local/bin/influxd

command -v influxd
influxd version
```

For 3 Core, the server/CLI binary is named `influxdb3`; for example, install to `/usr/local/bin/influxdb3` and verify:

```bash
# Replace /absolute/path/to/extracted/influxdb3 with the verified binary.
sudo install -m 0755 \
  /absolute/path/to/extracted/influxdb3 \
  /usr/local/bin/influxdb3

command -v influxdb3
influxdb3 --version
influxdb3 serve --help
```

**Check before running:** if the host already has a binary with the same name in `/usr/bin` or `/usr/local/bin`, `command -v` and `type -a` reveal which one is invoked. Never overwrite a binary serving production without a maintenance window and rollback plan. In lab environments, you can place binaries in versioned paths such as `/opt/influxdb3/<version>/bin` and point systemd explicitly to the executable.

### 4.3. A Binary Is Not an Auto-Starting Service by Default

Extracting/copying a binary only makes the command **executable**. It does not create a service user, persistent data dir, systemd unit, API security, or backups. That is why OS packages are often more convenient when official packaging exists. With standalone binaries, complete the service lifecycle setup in Section 7.

## 5. Installing via DEB Packages on Debian/Ubuntu

For 1.x and 2.x, the official release page provides DEB packages for supported platforms. **The package name is a crucial distinction**:

- InfluxDB **1.x** typically uses the `influxdb` package.
- InfluxDB **2.x** uses the `influxdb2` package; the 2.x `influx` CLI may be a separate package/artifact depending on release and distro.
- InfluxDB **3 Core**: do not assume an `influxdb3` package exists for every distro; check the Install page of the exact version. If only a binary/installer is available, use Sections 4 and 7.

### 5.1. Directly Installing a Downloaded and Checksum-Verified DEB

This is an **InfluxDB 2.x** example, assuming you downloaded the official DEB for the exact version into the current directory:

```bash
# Replace the package name below with the actual .deb file downloaded from InfluxData.
ls -lh ./influxdb2_*.deb

# APT can resolve dependencies for a local package.
sudo apt install ./influxdb2_<version>_amd64.deb

# Verify package and binary after installation.
dpkg-query -W influxdb2
command -v influxd
influxd version
```

For 1.x, the file/package is usually named `influxdb`; substitute according to the downloaded artifact:

```bash
# Only apply when intentionally installing InfluxDB 1.x with a compatible package.
sudo apt install ./influxdb_<version>_amd64.deb
dpkg-query -W influxdb
influxd version
```

**Note:** the shell treats `<version>` as redirection syntax if run literally. **Replace with the actual filename** before running. Installing a local package does not automatically guarantee the file is safe: verify the source and checksum/signature beforehand.

### 5.2. Using the APT Repository for Managed Updates

If your organization wants updates through APT, use only the repository and signing key from the **Install guide for your chosen version**. The administrative workflow includes:

1. Verify the repository URL belongs to InfluxData and fetch the GPG public key per current documentation.
2. Verify the key fingerprint against information published independently on official channels.
3. Save the key in `/etc/apt/keyrings/` and configure the source with `signed-by=...`.
4. Run `sudo apt update` and inspect `apt-cache policy influxdb2` (for 2.x) to confirm origin and version.
5. Only run `sudo apt install influxdb2` once the candidate matches the intended **generation/version**. Pin/hold versions according to your release policy.

Example checks after the **official repository is configured**:

```bash
sudo apt update
apt-cache policy influxdb2
sudo apt install influxdb2
dpkg-query -W influxdb2
```

Do not copy source lists, GPG keys, or repositories meant for another product line or OS. Do not use the deprecated `apt-key` to add keys globally; prefer the `signed-by` approach documented for your distro.

**Do not confuse `influxdb` and `influxdb2` packages**, or allow the dependency resolver to silently remove a running version when trying to install side by side. If you need to compare multiple generations, use separate VMs/containers or independent instances and data directories.

## 6. Installing RPMs on RHEL/Rocky/Alma/Fedora

Similarly to DEB, use RPM packages published by InfluxData for the exact distro/architecture or a verified DNF repository. 1.x and 2.x packages have distinct names; do not guess the package name for 3 Core.

Example for **InfluxDB 2.x** after verifying the downloaded RPM file:

```bash
# Replace placeholder with the actual RPM filename.
sudo dnf install ./influxdb2-<version>.x86_64.rpm

rpm -qi influxdb2
command -v influxd
influxd version
```

On systems that only have `yum`, use the package manager native to the OS release; do not install extra tools just to run a command verbatim. With an official repository configured, check:

```bash
sudo dnf info influxdb2
sudo dnf list --installed influxdb2
```

**Before installing**, verify the package is signed by the legitimate source key. `rpm -K ./file.rpm` is useful once the proper signing key is imported, though an “OK” result is only meaningful if you trust the verified key. If package/SELinux/service conflicts arise, inspect logs and distro policies; avoid disabling SELinux or the firewall globally just to “make it work quickly.”

## 7. Starting and Managing systemd

### 7.1. 1.x/2.x Packages: Find the Actual Unit, Don't Guess the Name

In many InfluxDB packages, the systemd unit is named `influxdb.service`, but **do not** treat this as invariant across all packages/versions. After installing:

```bash
systemctl list-unit-files 'influx*'
systemctl list-units --all 'influx*'
```

If the host has `influxdb.service` as in the example:

```bash
sudo systemctl enable --now influxdb
sudo systemctl status influxdb --no-pager
sudo journalctl -u influxdb -b --no-pager -n 80
systemctl cat influxdb
```

If the unit has a different name, **replace `influxdb` in the commands with the actual name** found. `enable --now` both enables boot startup and starts it immediately. `status` and `journalctl` distinguish failures caused by the binary, data dir permissions, config parsing, missing libraries, port binding, or storage.

Many packages pre-create a service user and config/data directories; read `systemctl cat`, version configuration files, and unit paths **before** changing them. Never copy a 1.x/2.x data directory to 3 Core and start it as if the storage formats were identical.

### 7.2. Manually Installed Binaries: Principles for Creating a Service

When installing a standalone binary, manage it as a service:

- Create a non-login **system account** to run the binary.
- Choose a data directory on persistent disk owned by the service account.
- Place the binary in a versioned or controlled fixed path.
- Point `ExecStart` to the binary and flags **for the exact generation**.
- Restrict filesystem/network permissions; implement auth, TLS/proxy, and backups as required.

Example for **InfluxDB 3 Core**, assuming the installed build accepts `serve --node-id --object-store file --data-dir`; verify with `influxdb3 serve --help` before use:

```bash
# Create service account and data directory (may already exist).
sudo useradd --system --home-dir /var/lib/influxdb3 \
  --shell /usr/sbin/nologin influxdb3

sudo install -d -o influxdb3 -g influxdb3 -m 0750 /var/lib/influxdb3
```

Illustrative contents for `/etc/systemd/system/influxdb3.service`:

```ini
[Unit]
Description=InfluxDB 3 Core time-series database
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=influxdb3
Group=influxdb3
ExecStart=/usr/local/bin/influxdb3 serve --node-id node01 --object-store file --data-dir /var/lib/influxdb3
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/var/lib/influxdb3

[Install]
WantedBy=multi-user.target
```

After **intentionally saving this unit on the target machine**, run:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now influxdb3
sudo systemctl status influxdb3 --no-pager
sudo journalctl -u influxdb3 -b --no-pager -n 80
```

This is an **illustrative** unit, not a default file for all InfluxDB 3 Core builds. Depending on the build, you may need extra flags for authentication, bind restrictions, write-ahead log configuration, or other directory permissions. `--node-id` must remain stable across restarts; do not change it arbitrarily while reusing the same data dir. If filesystem protections are enabled, verify all required writable paths via logs and CLI. Never place databases on `/tmp` or ephemeral storage wiped on reboot.

**Do not apply the 3.x `ExecStart` to 1.x/2.x:** the `influxd` binary of 1.x/2.x uses different flags/configs/env vars. For 1.x, you can generate a default config with `influxd config` and pass `-config`; for 2.x, check `influxd --help` to choose appropriate config/environment options.

### 7.3. Network and Port Configuration

By default, many examples run over HTTP at `localhost:8086` (1.x/2.x) or `localhost:8181` (3 Core). On production hosts:

1. Never expose the database service to the public Internet.
2. Bind to localhost or a private network when supported by the product; enforce firewall/network policies.
3. Enable authentication and TLS, or place behind a securely configured reverse proxy/TLS gateway.
4. Separate write-scoped users/tokens for Telegraf from read-scoped ones for dashboards; never use admin tokens inside collectors.
5. Confirm actual listening ports/endpoints with `ss -lntp` and logs rather than assuming port numbers from documentation examples.

## 8. Initializing and Verifying InfluxDB 1.x After Installation

**Applies only to InfluxDB 1.x.** Assumes the `influxd` server is running and the matching 1.x `influx` client is available. In a localhost lab without auth enabled, check:

```bash
influxd version
influx -execute 'SHOW DATABASES'
```

Create a lab database using InfluxQL:

```bash
influx -execute 'CREATE DATABASE lab_v1'
influx -execute 'SHOW DATABASES'
```

Write a point via the v1 HTTP API:

```bash
curl --fail --show-error \
  --request POST \
  'http://127.0.0.1:8086/write?db=lab_v1&precision=ns' \
  --data-binary \
  'environment,site=hn_plant,device_id=s07 temperature_c=28.5 1735689600000000000'
```

Query data using a time range covering the point:

```bash
influx -database lab_v1 \
  -execute "SELECT temperature_c FROM environment WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-02T00:00:00Z'"
```

If writing returns **HTTP 204 No Content**, that is typically the v1 API's success response; when using `curl --fail` with no body, check the exit code or run `curl -i` in the lab. If the query returns no rows, check timestamp precision, database/RP, and the time range; do not assume data sits in the current hour.

**Security:** 1.x authentication differs from 2.x/3.x; before allowing network access, configure users/passwords and enable HTTP authentication per 1.x docs, and check firewall/TLS. Never treat the default lab state as safe for production.

## 9. Initializing and Verifying InfluxDB 2.x After Installation

**Applies only to InfluxDB 2.x OSS.** The server is still usually `influxd` on HTTP 8086, but the model uses organizations, buckets, and tokens.

Check binary and health:

```bash
influxd version
curl --fail --show-error http://127.0.0.1:8086/health
```

On first open, visit the UI at `http://127.0.0.1:8086` to run setup: create the **operator**, **organization**, **bucket**, and **token**. The 2.x CLI also supports `influx setup`, though you should read `influx setup --help` and avoid passing passwords/tokens directly on the command line or into shell history. For production, restrict UI access via a private network/TLS.

### 9.1. Writing Data via API v2

Assuming setup created `lab-org`, bucket `lab_raw`, and a token permitted to write to that bucket. Supply the token via a secret manager or protected environment variable:

```bash
# Example: INFLUX_TOKEN is already set in the shell environment; do not print tokens to logs.
test -n "$INFLUX_TOKEN"

curl --fail --show-error \
  --request POST \
  'http://127.0.0.1:8086/api/v2/write?org=lab-org&bucket=lab_raw&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary \
  'environment,site=hn_plant,device_id=s07 temperature_c=28.5 1735689600000000000'
```

If you receive 401/403, check the token, token permissions, org, bucket, and URL. Some environments require the **organization ID** instead of the display name; verify details against the API/CLI version in use.

### 9.2. Querying Flux on InfluxDB 2.x

Example query you can enter into the Data Explorer (Flux) UI or a connected 2.x CLI:

```flux
from(bucket: "lab_raw")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-02T00:00:00Z)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.device_id == "s07"
  )
```

If the machine only has `influxd` and the `influx` command does not exist, that does not mean the server installation failed: InfluxDB 2.x may require the **separate 2.x CLI**. Install the proper CLI artifact from the release page and check `influx version`. Never assume a 1.x client supports 2.x commands like `influx setup`/`influx query`.

## 10. Initializing and Verifying InfluxDB 3 Core After Installation

InfluxDB 3 Core uses the `influxdb3` server/CLI and **database/table**. Once the binary is installed, first verify the exact version and flags:

```bash
influxdb3 --version
influxdb3 serve --help
```

Example running a **single lab node** with a local file object store:

```bash
# Run under the prepared service account and persistent data dir.
influxdb3 serve \
  --node-id node01 \
  --object-store file \
  --data-dir /var/lib/influxdb3
```

This is a **foreground server command**; if run directly in a terminal, the process holds the terminal until stopped. For long-running operation, use a dedicated systemd unit as in Section 7.2. The typical HTTP port is **8181**; check logs and `ss -lntp` since bind/port may vary by configuration. Never reuse an InfluxDB 1.x/2.x data dir.

### 10.1. Creating Tokens, Databases, and Querying with the 3.x CLI

InfluxDB 3 Core releases provide administrative commands of the form `influxdb3 create ...`. On builds supporting these commands:

```bash
# Check actual help before granting permissions.
influxdb3 create --help
influxdb3 create token --help
influxdb3 create database --help
influxdb3 query --help
```

Once the CLI confirms syntax and the server is running, the typical lab flow is:

1. Create the initial **admin token** via `influxdb3 create token --admin` per the **exact version's** documentation; store the token securely when displayed and avoid sharing it in terminal logs. Tokens are not 2.x passwords.
2. Use an appropriate token to create database `lab_v3`, e.g., `influxdb3 create database lab_v3` if supported by the running CLI build.
3. Write line protocol via `influxdb3 write` or HTTP v3; check syntax, token flags, and authentication modes with `--help`.
4. Query with SQL, not Flux.

Example SQL query after ingesting into table `environment` inside database `lab_v3`:

```sql
SELECT time, site, device_id, temperature_c
FROM environment
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z'
ORDER BY time DESC
LIMIT 20;
```

From the CLI (once endpoint/token are configured per the running version's guide):

```bash
influxdb3 query \
  --database lab_v3 \
  --language sql \
  "SELECT time, site, device_id, temperature_c FROM environment WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-02T00:00:00Z' LIMIT 20"
```

**Compatibility note:** InfluxDB 3 Core supports SQL and InfluxQL; **Flux is not supported**. The v3 CLI has a different command structure from 1.x/2.x. Do not run `influx setup` to initialize InfluxDB 3, and do not use `/api/v2/write` without understanding that release's compatibility mode.

### 10.2. HTTP Write v3 and Timestamp Precision

Example native InfluxDB 3 endpoint: `/api/v3/write_lp`. Once the database/token are created, a command like the following illustrates HTTP v3:

```bash
# Token is provided securely via shell environment.
test -n "$INFLUXDB3_AUTH_TOKEN"

curl --fail --show-error \
  --request POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=lab_v3&precision=ns' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary \
  'environment,site=hn_plant,device_id=s07 temperature_c=28.5 1735689600000000000'
```

The example fixes the timestamp to **nanoseconds**; do not pass a Unix timestamp in seconds and let the endpoint interpret it as nanoseconds. Depending on the version, native v3 may infer/default precision differently from v1/v2 compatibility APIs; always pass explicit units for reproducibility. If the server uses TLS, a proxy, or a different address, update the URL accordingly. For 401, 404, or 400 errors, distinguish token permissions, database name, API version, and line protocol issues.

**Operational limits:** InfluxDB 3 Core has query limits based on file/data range and retention policies that differ from 2.x; do not assume multi-year data can be queried in a single query under default settings. Capabilities of Core, Enterprise, and Cloud are not identical.

## 11. Choosing Package or Binary for Telegraf and Verifying the Pipeline

The InfluxDB server does not collect all system metrics on its own. **Telegraf** is an agent with numerous input plugins (CPU, memory, disk, MQTT, SNMP, HTTP, etc.) and output plugins sending to InfluxDB. Telegraf also has its own binary/package; check Telegraf's version and corresponding output support.

Pipeline flow:

```mermaid
flowchart LR
    S["Device / application / OS"] --> C["Telegraf input + parser"]
    C --> M["Measurement / tags / fields / timestamp"]
    M --> O["Version-appropriate output plugin"]
    O --> I["InfluxDB 1.x / 2.x / 3 Core"]
    I --> Q["InfluxQL / Flux / SQL"]
    Q --> D["Dashboards and alert rules"]
```

| Target | Typical Telegraf Output | Notes |
|---|---|---|
| InfluxDB 1.x | `outputs.influxdb` | Database, retention policy, HTTP auth per 1.x |
| InfluxDB 2.x | `outputs.influxdb_v2` | URL, organization, bucket, write-scoped token |
| InfluxDB 3 Core | `outputs.influxdb_v3` if Telegraf is recent enough; or v1/v2 compatibility if supported by the version | Database name, token, and native v3 API; check plugin and Telegraf version docs |

Telegraf example **specifically for InfluxDB 2.x**:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  collect_cpu_time = false

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "lab-org"
  bucket = "lab_raw"
```

After saving the Telegraf config and setting the token, test syntax/inputs:

```bash
telegraf --version
telegraf --config /path/to/telegraf.conf --test
```

`--test` shows collected and parsed metrics, and generally **is not** a verification of long-running output pipeline writes. To test end-to-end, run the agent as a service, inspect logs, and query new points from the target bucket/database. CPU metrics produced by `inputs.cpu` normally use measurement `cpu` and field `usage_idle`: do not expect them to appear in the `environment` table/measurement of the sensor example unless you configured a different mapping.

**Never embed hardcoded tokens in public files/repositories.** Protect environment variables/secret files and service account read permissions. In containerized hosts or segmented networks, `127.0.0.1` from Telegraf does not always point to the InfluxDB server; verify the actual topology.

## 12. Layered Verification of a Successful Installation

A binary returning `--version` is **not enough** to conclude the database is operational. Verify across layers:

| Verification Layer | How to Perform | Expected Result |
|---|---|---|
| Artifact | Checksum/signature, matching OS/arch | Valid hash, compatible binary |
| Binary/CLI | `influxd version` or `influxdb3 --version` | Reports expected generation/version |
| Service | `systemctl status ...`, `journalctl` | Process runs stably without restart loops |
| Bind/API | `ss -lntp`, version-appropriate health endpoint | Correct port, reachable |
| Authentication | Role-appropriate token/user | Valid requests accepted; unauthorized ones rejected |
| Write | Line protocol to target database/bucket | No schema, timestamp, or auth errors |
| Read | InfluxQL 1.x, Flux 2.x, SQL 3.x | Returns written points within the time range |
| Post-restart | Restart service, query again | Persistent data remains intact |
| Telemetry | Telegraf writes new points, dashboard reads | Complete metrics, no abnormal gaps |
| Operations | Capacity, logs, retention, backups | Observable and recoverable |

**Post-restart checks in the lab** can use `sudo systemctl restart <unit>` with the proper unit; in production, plan for downtime windows, alerts, and rollback. Avoid unexpectedly restarting an instance actively serving users.

## 13. Troubleshooting Common Installation Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `Exec format error` | Binary for wrong CPU/OS architecture | Run `uname -m`, re-download matching artifact |
| `command not found` | Binary not in PATH, CLI/server installed separately | Run `type -a influxd influx influxdb3`; check path and name |
| `Permission denied` on startup | Missing execute bit or directory read/write permission | Check `ls -l`, `namei -l`, and runtime account |
| Service `failed` or continuously restarting | Missing data dir, invalid config, unsupported flag | Check `systemctl status`, `journalctl`, and `--help` of the exact binary |
| `Address already in use` | Port 8086/8181 already occupied | Run `sudo ss -lntp`, identify process, then change bind/port |
| HTTP 401/403 | Wrong token/user, setup incomplete, missing scope | Check generation-specific auth and read/write permissions |
| HTTP 404 | Wrong API endpoint/version, database, or route | Verify server version and corresponding endpoint |
| HTTP 400 on write | Invalid line protocol, wrong timestamp/precision, field type conflict | Send a minimal point, check schema and Content-Type |
| Write succeeds but no data appears | Query time range mismatch; wrong bucket/database; wrong field filter | Query the exact time window of the sent timestamp |
| 2.x `influx` does not exist | 2.x CLI not installed even though `influxd` is running | Install matching CLI or use UI/API |
| Flux fails on 3 Core | Flux is unsupported on InfluxDB 3 | Use SQL/InfluxQL instead |
| Telegraf `--test` shows metrics but DB stays empty | Output config/auth/network is wrong | Check agent logs and test end-to-end connectivity |
| Data disappears after restart | Data dir is in temp storage/unmounted or purged by retention | Check storage path, permissions, retention, backups |
| `dpkg`/`dnf` reports conflict | Wrong package/version or existing conflicting package | Check inventory and upgrade plan; do not uninstall recklessly |

With Linux packages, never fix errors using `chmod -R 777` on the data dir or disabling auth/firewalls system-wide. Identify the exact ownership, SELinux/AppArmor context, socket, network policy, or credential needed.

## 14. Controlled Upgrades, Generation Transitions, and Uninstallation

Installing binaries/packages is simpler than migrating data across generations. **Patch upgrades within the same major version** and **migrating from 1.x/2.x to 3.x** are completely different classes of change.

Before upgrading:

1. Record server version, CLI version, package version, configuration, data directory, service unit, and permissions.
2. Review release notes, compatibility matrices, migration guides, and required intermediate versions.
3. Take a backup/snapshot and **test restoring** it in an isolated environment.
4. Check Telegraf/SDK write paths, query languages, and dashboards/alert rules.
5. Schedule a change window, prepare a consistent rollback path, and plan point-count/time-range reconciliation.

**Never run InfluxDB 3 directly on a 1.x/2.x data directory.** The storage engines and data concepts differ (1.x database/RP, 2.x org/bucket, 3.x database/table); use migration/export/import tools or a data pipeline documented for **that exact version pair**. InfluxQL 1.x, Flux 2.x, and SQL 3.x do not share syntax; rewrite queries and validate results.

When removing packages, `apt remove`/`dnf remove` may keep or delete different files depending on package scripts. **Never delete the data directory before backing up and verifying.** When removing binaries, stop the service and clean up the unit and binary path carefully; do not delete the data folder at the same time simply because the server binary is no longer needed.

## 15. Practice Exercises with Answers

### Exercise 1 — Choosing an Installation Method for the Environment

Given three scenarios:

**A.** Internal Ubuntu server managed with APT, running InfluxDB 2.x long-term, requiring controlled updates.  
**B.** Lab host testing InfluxDB 3 Core where the chosen release only ships a matching binary.  
**C.** RHEL host under policy requiring RPM management, running InfluxDB 1.x for legacy data.

**Selection:**

- **A:** use the `influxdb2` package via the official DEB/repo, pin versions according to the change schedule, verify the actual systemd unit, initialize org/bucket/token, and test API v2.
- **B:** download the official `influxdb3` binary, verify its checksum, place binary/data dir separately, run `influxdb3 serve` with node ID and storage, create tokens/databases, and query with SQL.
- **C:** use only the compatible **1.x** RPM per organizational policy; verify support/security lifecycle, keep database/RP and InfluxQL, and do not upgrade directly to 2.x/3.x.

### Exercise 2 — Why Does a Written Point Not Appear?

You send:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5 1735689600000000000
```

The write API returns success, but the “last 1 hour” dashboard shows no data.

**Answer:** the point's timestamp is **2025-01-01T00:00:00Z**, outside the current one-hour window. The query must cover 2025-01-01, while also confirming the right database/bucket, measurement/table, and field. During hands-on practice, you can use the current timestamp in the unit expected by the API, noting that timestamp so you can query it back.

### Exercise 3 — Distinguishing Three Write Configurations

Match the components properly:

| Server | CLI/Output/Query | Answer |
|---|---|---|
| InfluxDB 1.x | `influx`, `outputs.influxdb`, InfluxQL | Correct |
| InfluxDB 2.x | `influx` 2.x, `outputs.influxdb_v2`, Flux | Correct |
| InfluxDB 3 Core | `influxdb3`, `outputs.influxdb_v3` when supported, SQL/InfluxQL | Correct |
| InfluxDB 3 Core | `influx setup` and Flux | Wrong generation |

### Exercise 4 — Acceptance Checklist for a Single-Node Installation

- [ ] Selected the right generation, release, architecture, and official artifact.
- [ ] Verified checksum/signature from a trusted source.
- [ ] Binary/CLI `--version` matches, with no legacy binary shadowing PATH.
- [ ] Actual service unit and data dir confirmed, running under a least-privilege account.
- [ ] API/port/health and auth function on the intended network.
- [ ] Successfully wrote a point and queried it back using the **right language** and time range.
- [ ] Data survives restart; Telegraf writes and queries new metrics.
- [ ] Config/retention, logging/monitoring, backups, and upgrade plans are in place.
- [ ] Recorded sufficient parameters for another engineer to reproduce the setup.

## 16. Official Reference Documentation

The links below separate **product lines** clearly; confirm your deployed version and OS/arch before copying commands:

- [InfluxData — Official Downloads](https://www.influxdata.com/downloads/).
- [InfluxDB 1.x — Installation](https://docs.influxdata.com/influxdb/v1/introduction/install/).
- [InfluxDB 1.x — InfluxQL and Statements](https://docs.influxdata.com/influxdb/v1/query_language/).
- [InfluxDB 2.x — Installation](https://docs.influxdata.com/influxdb/v2/install/).
- [InfluxDB 2.x — Setup](https://docs.influxdata.com/influxdb/v2/install/#set-up-influxdb).
- [InfluxDB 2.x — Write Data Using API v2](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/).
- [InfluxDB 3 Core — Install](https://docs.influxdata.com/influxdb3/core/install/).
- [InfluxDB 3 Core — Get Started](https://docs.influxdata.com/influxdb3/core/get-started/).
- [InfluxDB 3 Core — Write Data via HTTP API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/).
- [InfluxDB 3 Core — SQL Query](https://docs.influxdata.com/influxdb3/core/query-data/sql/).
- [Telegraf — Installation](https://docs.influxdata.com/telegraf/v1/install/).

**Key takeaway:** installing via **binary** gives control over versions and paths; installing via **DEB/RPM** provides consistent package and service management when official packages exist. Either way, verify **the exact generation, checksum, user/data dir, ports, auth, write–query round trip, and restart persistence**. Only once those pass is the system a reliable foundation for learning data modeling, Telegraf, retention, alerting, and InfluxDB optimization.
