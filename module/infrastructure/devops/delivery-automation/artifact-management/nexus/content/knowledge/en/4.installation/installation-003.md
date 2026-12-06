# Installing from Official Distributions and Verifying Integrity

## 1. Objectives and Scope

**Sonatype Nexus Repository** is an artifact storage, distribution, and management server for build, test, and release workflows. In a DevOps system, Nexus can provide hosted, proxy, and group repositories for Maven, npm, Docker/OCI, and other formats supported by the installed version.

This lesson explains how to **obtain official distributions**, **verify downloaded files before execution**, **install Nexus Repository on Linux**, and **verify the service after startup**. This is the foundational step before configuring repositories, CI/CD, access controls, cleanup policies, or backups.

After this lesson, you will be able to:

1. Choose the right version/architecture and identify official Sonatype download sources.
2. Distinguish between HTTPS, SHA-256 hashes, and digital signatures when verifying installation packages.
3. Check actual checksums, detect corrupted or wrong files, and abort installation when verification fails.
4. Separate the application directory from persistent data storage and run Nexus with a dedicated service account.
5. Verify HTTP endpoints, logs, permissions, and storage after the first startup.

The operational examples focus on a Linux host and a Nexus Repository 3 compressed archive. **Filenames, paths, Java requirements, databases, CPU architectures, and packaging may change across releases.** In real deployments, review the release notes and installation guide for your **exact version and edition** before executing commands.

## 2. Where Are Official Distributions Published?

Sonatype publishes product information, documentation, and download links for Nexus Repository through its official channels, such as:

- Product page: <https://www.sonatype.com/products/sonatype-nexus-repository>.
- Documentation hub: <https://help.sonatype.com/>.
- Specific download URLs linked from Sonatype's official download/release pages; files may be served via CDN or download services used by the vendor.

**Never pick an installation package just because its filename contains "nexus."** Package repositories, shortened URLs, blog posts, or unverified mirrors may serve outdated versions, tampered files, or unofficial repacks.

### Factors to Verify Before Downloading

| Factor | Questions to Answer | Impact |
|---|---|---|
| Nexus version | Is this release still vendor-supported and aligned with upgrade plans? | Compatibility, security vulnerabilities, data format changes |
| Edition/license | Are required features supported in the intended edition? | Repository formats, databases, HA, blob storage, entitlements |
| OS/architecture | Which package matches the current OS and CPU? | Cannot run properly if the wrong platform is downloaded |
| Java/runtime | Does the distribution bundle a compatible runtime or require separate Java? | Prevents startup failures from incompatible JDKs |
| Database and storage | Which data backends and blob stores does this version support? | Determines persistent deployment, backup, and recovery design |
| Release notes | Are there breaking changes or known issues affecting your environment? | Reduces risk in upgrades and fresh installs |
| Capacity/resources | Do RAM, CPU, disk, I/O, and file descriptors meet sizing needs? | Nexus may boot but fail when pushing/pulling large artifacts |

No single fixed resource spec fits every artifact volume, user count, or Docker registry scale. Pull sizing and support matrices from documentation for the actual release.

## 3. Package Integrity and Authenticity

Downloading over HTTPS is necessary but **not the complete verification process**. Operators must distinguish three layers:

| Mechanism | What It Verifies | Limitation |
|---|---|---|
| **HTTPS/TLS** | Connection reaches an endpoint authenticated via a trusted certificate chain and protects data in transit | Does not guarantee the release is vulnerability-free; does not replace file-level checks |
| **SHA-256 checksum** | Downloaded bytes match the published reference hash value | If an attacker replaces both the package and the hash at the same source, a match can still pass |
| **Digital signature (if published)** | File content was signed by a key with a verified identity | Must verify key fingerprint/trust chain; running <code>gpg --verify</code> alone is insufficient if trusting the wrong key |

**A checksum is a reference value independent of the version name.** Two files with the same filename can have different contents and produce different SHA-256 hashes. A SHA-256 value is 64 hexadecimal characters; verify every character, not just a prefix or file size.

If Sonatype publishes checksum and/or signature files for your exact package, obtain them from the official channel and verify per vendor instructions. **Never invent a SHA-256 hash, a <code>.sha256</code>/<code>.asc</code> URL, or a signing key fingerprint** if the vendor has not published one for that release.

### Pre-Installation Decision Flowchart

~~~mermaid
flowchart TD
    A["Select release and package from Sonatype channel"] --> B["Download file over HTTPS"]
    B --> C{"Official SHA-256 available?"}
    C -- "Yes" --> D["Compute file SHA-256"]
    D --> E{"Exact match?"}
    E -- "No" --> X["STOP: do not extract or run"]
    E -- "Yes" --> F["Verify signature if provided by release"]
    C -- "No" --> Y["Review release guide and verification source"]
    Y --> F
    F --> G{"Source and checks pass?"}
    G -- "No / unverified" --> X
    G -- "Pass" --> H["Extract and install as service user"]
~~~

Not every release necessarily publishes both a checksum and a signature; **available verification steps depend on the official release channel**. If source and content cannot be sufficiently verified under organizational policy, stop and investigate rather than bypassing checks.

## 4. Preparing the Linux Host and Storage Layout

Before downloading, record system baseline details:

~~~bash
uname -s
uname -m
df -h
free -h
command -v curl
command -v tar
command -v sha256sum
~~~

These commands check the baseline platform and basic tools; **they do not prove the machine is sized for production**. Before real deployment, cross-check OS/kernel, CPU, JVM/JDK, and storage/DB requirements against release notes.

Suggested directory layout for an archive installation:

~~~text
/opt/sonatype/
  nexus-<version>/        extracted application containing bin/nexus
  nexus -> nexus-<version>/  symlink for stable service references
  sonatype-work/
    nexus3/               common runtime data path in many Nexus 3 releases

/etc/systemd/system/nexus.service  (if using systemd)
~~~

**Separate program files from data files.** Directories holding the database, blob stores, logs, and stateful configuration must sit on persistent storage and be backed up consistently. Some versions/deployments locate data differently from this illustrative layout, so always verify active configuration before going live. If using external PostgreSQL or object storage, backing up the Nexus host directory alone does not cover all data.

In the examples, the operator has <code>sudo</code> privileges to install software and create a dedicated service account. Never run Nexus long-term as <code>root</code>.

## 5. Downloading Packages from the Official Source

Visit Sonatype's download page and select the exact release, architecture, and distribution format. **Copy the exact provided HTTPS URL verbatim**, rather than guessing a URL from naming conventions, as packaging conventions can change across releases.

On Linux with Bash:

~~~bash
# Paste the real HTTPS URL obtained from Sonatype's official channel.
read -r -p 'Nexus distribution HTTPS URL: ' DOWNLOAD_URL

mkdir -p "$HOME/nexus-downloads"
ARCHIVE="$HOME/nexus-downloads/nexus-official.tar.gz"

curl --fail --location --show-error --silent \
  --proto '=https' --tlsv1.2 --retry 3 \
  --output "$ARCHIVE" "$DOWNLOAD_URL"

# File must exist and be non-empty.
test -s "$ARCHIVE"
ls -lh "$ARCHIVE"
~~~

The example uses the local filename <code>nexus-official.tar.gz</code> to keep commands below consistent; this **is not an official release filename**. If the distribution comes in another format, such as <code>.zip</code> or a different archive layout, use the verification and extraction steps documented for that release.

**Never add <code>-k</code> or <code>--insecure</code> to <code>curl</code>.** That option skips TLS certificate verification. If the host lacks a trusted CA or goes through a corporate TLS-intercepting proxy, fix the CA/proxy trust configuration properly and re-download.

Inspect the file format preliminarily without executing anything:

~~~bash
file "$ARCHIVE"
tar -tzf "$ARCHIVE" | head -n 30
~~~

The expected output is a readable tar/gzip archive listing a sensible distribution directory tree. **Extract only after integrity and provenance checks pass.** Listing archive contents does not replace SHA-256 or signature verification.

## 6. Verifying SHA-256 Properly

### Method 1 — Visual comparison and saving evidence

On Linux:

~~~bash
sha256sum "$ARCHIVE"
~~~

Output takes the form:

~~~text
<64-hex-chars-computed-by-tool>  /home/user/nexus-downloads/nexus-official.tar.gz
~~~

Copy the computed 64-character string and compare **every character** against the SHA-256 published by Sonatype for that **exact file and release**. If even one character differs, do not extract or attempt to run the package. Re-check the filename/version, download transfer, and reference checksum, then re-download from a valid source.

### Method 2 — Automated verification command

Once you have obtained the **official reference value**, enter it manually to verify and return a pass/fail exit code:

~~~bash
# Paste the exact artifact's SHA-256 value from Sonatype.
read -r -p 'Reference SHA-256 (64 hex chars): ' EXPECTED_SHA256

printf '%s  %s\n' "$EXPECTED_SHA256" "$ARCHIVE" | sha256sum --check -
~~~

On match, the tool prints <code>OK</code> and exits with code 0. On mismatch, it prints <code>FAILED</code> and exits non-zero. In CI scripts, **abort the pipeline** if checksum verification fails, for example:

~~~bash
printf '%s  %s\n' "$EXPECTED_SHA256" "$ARCHIVE" | sha256sum --check - \
  || { echo 'Checksum mismatch: aborting installation' >&2; exit 1; }
~~~

Do not hardcode a fixed checksum in this guide: every release or artifact has its own SHA-256. If Sonatype provides a checksum file formatted for <code>sha256sum --check</code>, you may use it after confirming it matches the exact filename and bytes of your downloaded package.

### On macOS and Windows

On macOS, compute the same hash using:

~~~bash
shasum -a 256 /path/to/nexus-package.tar.gz
~~~

PowerShell on Windows:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\Downloads\nexus-package.tar.gz'
~~~

These commands **verify downloaded files**; they do not imply every Nexus release supports native installation on macOS or Windows. Supported platforms must be checked in release documentation.

### If a digital signature is provided

Some software channels publish detached signatures. **Only when a release actually includes a signature file and Sonatype publishes instructions and the corresponding public key**, verify following this pattern:

~~~bash
# Syntax example only; the .asc file must be published by Sonatype for this package.
gpg --verify /path/to/official-package.tar.gz.asc "$ARCHIVE"
~~~

Cross-check the signing key fingerprint against officially published trust details. A "Good signature" message for a key is **not enough** unless you have verified the key truly belongs to the publisher. If the vendor does not provide a signature for your release, do not guess a <code>.asc</code> filename or create self-signed keys to force validation.

## 7. Extracting the Archive and Isolating the Service User

The steps below illustrate a fresh Linux installation using a common Nexus Repository 3 archive layout. **Proceed only after download verification above has passed.**

### Step 1 — Create the service account

On Linux distributions with <code>groupadd</code>/<code>useradd</code> and the appropriate <code>nologin</code> path:

~~~bash
# Run only once on a fresh machine.
sudo groupadd --system nexus
sudo useradd --system --gid nexus \
  --home-dir /var/lib/nexus --shell /usr/sbin/nologin nexus
sudo install -d -o nexus -g nexus -m 0750 /var/lib/nexus
~~~

If the user or group already exists, **verify its existing UID/GID and permissions** and adjust intentionally; never blindly re-run account creation commands. Some distros use <code>/sbin/nologin</code> instead of <code>/usr/sbin/nologin</code>.

### Step 2 — Extract into the application directory

~~~bash
sudo install -d -m 0755 /opt/sonatype
sudo tar -xzf "$ARCHIVE" -C /opt/sonatype
sudo ls -la /opt/sonatype
~~~

Inspect the actual extracted directory names and layout. In many Nexus 3 distributions, the archive extracts a <code>nexus-3.x.y-...</code> directory containing <code>bin/nexus</code>, alongside a <code>sonatype-work</code> data directory. **Never assume the versioned directory name is a fixed string.**

After confirming the application path from extraction output:

~~~bash
# Example input: /opt/sonatype/nexus-3.x.y-z
# Must replace with the ACTUAL extracted directory name.
read -r -p 'Nexus application directory (absolute path): ' NEXUS_APP_DIR
test -x "$NEXUS_APP_DIR/bin/nexus"

sudo ln -s "$NEXUS_APP_DIR" /opt/sonatype/nexus
sudo install -d -o nexus -g nexus -m 0750 \
  /opt/sonatype/sonatype-work/nexus3
sudo chown -R nexus:nexus "$NEXUS_APP_DIR" \
  /opt/sonatype/sonatype-work
~~~

The <code>ln -s</code> command is for a **fresh host where <code>/opt/sonatype/nexus</code> does not yet exist**. For upgrades, manage symlinks, stop the service, and take backups according to the vendor's upgrade procedure; never overwrite legacy data.

If the selected release places its data directory elsewhere, adjust the path and ownership to match that release's configuration. **Do not place the database/blob store on an ephemeral container filesystem layer or a partition likely to be wiped during application package updates.**

### Step 3 — Check Java and runtime configuration

Depending on the distribution, Nexus may use a bundled runtime or require compatible system Java. Before starting:

~~~bash
java -version
ls -l /opt/sonatype/nexus/bin/nexus
ls -l /opt/sonatype/nexus/bin/nexus.vmoptions
~~~

If <code>java</code> is missing from `PATH`, **that is not necessarily an error** when the package ships its own JDK. Verify the version's requirements and runtime selection rules in official documentation. Do not force Nexus onto the newest JDK out of habit when documentation specifies a particular version.

Manage JVM heap parameters, HTTP port settings, database connections, and data directory paths according to the exact release guide. Avoid changing all parameters at once without evaluating RAM, I/O, and actual blob store format.

## 8. Trial Startup and Creating a systemd Service

### Foreground startup for observation

In a test environment, run as the service user:

~~~bash
sudo -u nexus /opt/sonatype/nexus/bin/nexus run
~~~

The <code>run</code> command keeps the service in the foreground on Nexus versions supporting it, allowing you to watch startup messages and stop cleanly. Initial startup may take time to initialize directories and the database. Only conclude the service is healthy after checking endpoints and logs. If write permission, Java/runtime, or DB errors occur, fix the root cause and retry.

### Illustrative systemd configuration

On systemd-based operating systems, you can apply a unit template like the one below after verifying paths and supported execution modes:

~~~ini
[Unit]
Description=Sonatype Nexus Repository
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=nexus
Group=nexus
WorkingDirectory=/opt/sonatype/nexus
ExecStart=/opt/sonatype/nexus/bin/nexus run
Restart=on-failure
RestartSec=10
TimeoutStopSec=120
LimitNOFILE=65536

[Install]
WantedBy=multi-user.target
~~~

Save the file at <code>/etc/systemd/system/nexus.service</code> with admin privileges, then run:

~~~bash
sudo systemctl daemon-reload
sudo systemctl enable --now nexus
sudo systemctl status nexus --no-pager
sudo journalctl -u nexus -n 100 --no-pager
~~~

This template applies to foreground execution via <code>bin/nexus run</code>. If release documentation provides a different unit file or startup mode, use the supported method rather than copying blindly. **Never run a manual foreground instance and systemd concurrently against the same data directory**, as two processes will contend for ports or data resources.

## 9. Post-Install Checks: Service, Access, and Data

### Local HTTP check on the server

Nexus Repository 3 typically uses HTTP port <code>8081</code> in default/example setups. On the host, test:

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  http://127.0.0.1:8081/
~~~

You should receive an HTTP response from the service. Status <code>200</code>, login redirects, or auth prompts vary by endpoint, version, and configuration; **do not assume every non-200 code means the service is broken**. Connection failures, timeouts, or <code>000</code> indicate you should check whether Nexus is listening on the port or has finished starting.

In production deployments, route external traffic over **HTTPS** via a reverse proxy/load balancer per security design. Restrict direct access to administrative ports from public networks. Configure the public URL, forwarded headers, and Docker registry connectors if using Docker repositories.

### Status verification in the UI

After opening the UI from an authorized admin network:

1. Confirm the Nexus Repository page loads and displays the exact intended version.
2. Complete initial administrator account setup. In many Nexus 3 releases, the initial password is written to <code>admin.password</code> inside the **data directory**; confirm the actual location from logs/release notes. **Never print or send passwords to CI logs or commit them to Git.**
3. Change the initial password, configure authentication and proper access roles, and disable unnecessary anonymous access.
4. Inspect repository management and blob stores; confirm data is written to persistent storage.
5. Inspect startup logs and critical background tasks rather than relying solely on a "running" indicator.

### Verifying artifact serving

An appropriate smoke test is creating a test hosted repository via a supported UI/API flow, uploading a small sample artifact with a properly scoped account, and downloading it back through the **repository endpoint**. Compare the downloaded file's checksum against the source file. This proves the **Nexus app → metadata DB → blob store → client** path works end-to-end.

Maven, npm, and Docker formats differ in upload/download workflows and authentication. Do not use a Maven path as a substitute for testing a Docker registry endpoint. Test the exact formats your real pipelines will use.

## 10. Hardening the Installation and Preparing Operations

Even after installing from a trusted source, integrity must be protected during ongoing operations:

| Area | Configuration and Rationale |
|---|---|
| OS account | Nexus runs under a least-privilege service user, writing only to required data and app directories |
| UI/API admin access | Rotate initial credentials, enforce role-based access; CI/CD accounts use dedicated tokens or secrets |
| Network | Serve UI and API over TLS; restrict admin ports; assign dedicated connectors/ports for Docker if used |
| Persistent data | Host database and blob store on supported volumes/backends; monitor free space and I/O |
| Backups | Take consistent backups of metadata DB, blob stores, configs, and secrets; test restores |
| Versions | Track security advisories, release notes, and regular upgrade schedules |
| Artifacts | Separate hosted/proxy/group repos, control redeployments, and set cleanup/retention without deleting rollback artifacts |
| CI/CD | Use HTTPS and secret stores; avoid hardcoded credentials; verify published artifact digests/checksums |

**Never directly edit or delete blob/database files** to "clean up" after installation. Repository management, cleanup, repair, and backup must use tools/tasks supported by Sonatype for that version.

### Why early backups matter

During initial setup, source code and test configs may seem easy to recreate. Once Nexus becomes CI/CD's artifact store, losing the DB or blob store can make already-tested releases **impossible to re-fetch for deployment or rollback**.

Right after creating real repositories, establish **RPO** (acceptable data loss) and **RTO** (target recovery time). Backups must cover both metadata and payloads plus external configs, and restore procedures must be tested in an isolated environment.

## 11. Common Download and Installation Issues

| Symptom | Possible Cause | Controlled Remediation |
|---|---|---|
| <code>curl</code> TLS certificate error | Untrusted CA, TLS proxy substitution, DNS, or wrong system clock | Check hostname, CA chain, system time, proxy settings; never use <code>--insecure</code> |
| Checksum reports <code>FAILED</code> | Incomplete download, wrong edition/build, wrong reference hash, or tampered file | Abort install, verify official URL/version/digest, delete bad file, re-download |
| <code>tar</code> extraction error | File is not tar.gz, corrupted download, or wrong platform archive | Run <code>file</code>, <code>tar -tzf</code>, verify checksum before extracting |
| <code>Permission denied</code> writing logs/blobs | Service user lacks permissions or volume mounted read-only | Check UID/GID, filesystem/volume mount, data paths, write permissions |
| <code>bin/nexus</code> fails to run | Wrong path, missing execute bit, incompatible Java/JDK | Inspect archive layout and release runtime requirements |
| UI unreachable | Startup incomplete, wrong port, firewall, or reverse proxy | Check <code>journalctl</code>/logs, listening ports, and localhost access |
| UI accessible but upload fails | Missing repo permissions, hosted config, full disk, or DB/blob error | Check HTTP status, logs, account privileges, disk space, DB/blob health |
| Reinstall loses repositories and artifacts | Deleted/replaced data directory or wrong volume mount | Stop changes, locate original data path, restore from consistent backup |
| Launching a second instance causes errors | Two processes sharing ports or data directory; improper multi-node setup | Inspect running processes/units; deploy HA only per supported architecture |

Never react to startup errors by deleting `db`, `blobs`, or system data directories. Preserve logs first and diagnose the root cause—especially if production artifacts already exist.

## 12. Hands-On Scenario: Vetting a Distribution Before Opening to CI/CD

**Context:** A DevOps team is preparing to introduce Nexus Repository for Java, npm, and Docker builds. An engineer receives an archive file shared over chat along with a SHA-256 hash pasted in the same message. The filename looks like Nexus Repository 3, but no official release URL is included.

**Procedure:**

1. Visit official Sonatype channels to confirm the target release, OS, architecture, and runtime/DB requirements. Record the URL and version details.
2. Download the matching package directly over HTTPS from the official link rather than trusting an unverified chat attachment.
3. Obtain the vendor-published checksum for that exact package if available; compare it against local <code>sha256sum</code> output. If the vendor publishes a signature, verify it using a verified key fingerprint.
4. Extract only after source and integrity checks pass; inspect the application directory and target persistent data mount.
5. Run Nexus under the service user, access localhost, complete initial setup, create a test repository, and upload/download an artifact to compare checksums.
6. Confirm a backup plan is in place, restrict privileges, enable TLS at external entry points, and prepare CI/CD pipeline configurations.

**Completion criteria:**

- Recorded evidence of **download source, version, architecture, and applicable SHA-256/signature checks**.
- Nexus starts under a properly scoped service account.
- Data resides on persistent storage; database, blob store, and backup targets are identified.
- Artifacts can be downloaded via Nexus endpoints and byte-verified.
- No admin credentials or secret-bearing internal URLs appear in the verification report.

## 13. Self-Check Questions

1. Why can file size or version filenames not prove a Nexus distribution has not been modified?
2. What verification element is missing when checking SHA-256 against a checksum file fetched from the same untrusted source as the archive?
3. If <code>sha256sum --check</code> returns <code>FAILED</code>, should you extract anyway to see "if it runs"? Why or why not?
4. In an archive installation, what is the difference between the application directory and the data directory?
5. Why do running Nexus as <code>root</code> and exposing the admin port directly to the Internet elevate risk?
6. When the UI loads but Maven uploads fail, what should you check beyond the application process itself?
7. Why is backing up program files alone insufficient to recover releases stored in Nexus?

## 14. Summary

The Nexus Repository installation workflow can be broken into the sequence: **select exact release → download from Sonatype channel → verify integrity/authenticity → extract → configure user and storage → start service → verify upload/download → harden security and backups**.

The most critical control before running any binary is **verifying package provenance and content**. SHA-256 is only useful with a trusted reference value; digital signatures only authenticate the publisher when the signing key itself is verified. After installation, Nexus is ready to serve builds and releases once the service responds reliably, data is persistently stored, access is controlled, and artifacts can be downloaded intact.
