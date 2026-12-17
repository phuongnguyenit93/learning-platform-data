# Installing Nginx from the OS Repository and the Official Nginx Package Repository

## 1. Objectives and Scope

In the **NETWORK_PROXY_NGINX** module, Nginx is the component that accepts HTTP/HTTPS traffic, serves web content, and forwards requests to backends. Before practicing virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, and logging, you must install an Nginx build from a clear package source, know how to start the service, and verify the running version.

This lesson walks through two methods for installing Nginx on Linux:

1. **Operating system software repository**: Ubuntu/Debian use APT; RHEL/Rocky/AlmaLinux and compatible distributions typically use DNF.
2. **Official Nginx package repository**: fetches packages published by the Nginx project, allowing you to choose the stable or mainline branch depending on the repository.

The examples focus on systems using `systemd`. Package names, available versions, configuration paths, and service management commands may vary by distribution. Confirm your exact operating system before running commands.

After this lesson, learners will be able to explain the differences between the two package sources, choose the appropriate source, install Nginx, verify package signatures and versions, start the service, verify the HTTP port, and read logs when installation encounters errors.

## 2. How Do the Two Package Sources Differ?

### 2.1. Linux Distribution Repository

The OS distributor packages Nginx and includes it in their software repositories. Administrators install and update it using the system's familiar package manager.

**Advantages**

- Installation and update workflow is consistent with other system packages.
- Packages are typically integrated with the distribution's security mechanisms, service management, and policies.
- Can receive security patches backported by the distributor without necessarily upgrading to the latest upstream version.
- Well-suited for servers prioritizing consistency and the OS support lifecycle.

**Considerations**

- The version may be older than upstream Nginx releases.
- Package splitting, compiled-in modules, and default options depend on the distribution.
- Some newer features or directives may not be present in the provided version.

### 2.2. Official Nginx Package Repository

Nginx provides dedicated package repositories for supported distributions. This repository allows installing releases packaged by the Nginx project, using either the stable or mainline branch depending on the chosen repository and configuration.

**Advantages**

- Access to newer upstream releases than the OS default repository.
- Packaging aligns closely with Nginx's official documentation and release lifecycle.
- Suitable when an application requires a specific version or feature released in the corresponding branch.

**Considerations**

- Must verify that the Linux distribution and OS version are on the repository's supported list.
- Administrators must manage APT/DNF sources, package signing keys, and update policies.
- Switching package sources may replace existing packages or alter default modules and configurations.

### 2.3. Stable and Mainline

- **Stable** is the steady release branch intended for environments prioritizing interface stability and controlled changes.
- **Mainline** receives new features and changes earlier. It is appropriate when new features are needed and a testing process is in place before deploying to production.

Mainline does not mean an unstable experimental build. However, choosing which branch to use should be based on feature needs, update policies, and system test results. Do not enable both stable and mainline sources simultaneously for the same package without clear intent.

### 2.4. Choosing a Source by Requirements

| Criterion | OS Repository | Official Nginx Repository |
| --- | --- | --- |
| Goal | Align with distro lifecycle | Follow upstream Nginx releases |
| Version | May lag behind upstream | Regularly updated per Nginx branch |
| System integration | Follows distributor policies | Follows Nginx packaging conventions |
| Operations | Fewer external sources | Must track dedicated keys and repo |
| Best suited when | Prioritizing OS standardization and distro support | Needing a specific Nginx version or feature |

No single option is best for every system. Before choosing, answer three questions: what is the minimum Nginx version required by the application, how long does the distribution support that version, and from which source does the operations team manage updates?

## 3. Surveying the System Before Installation

First, identify the distribution, version, CPU architecture, and package manager:

```bash
cat /etc/os-release
uname -m
command -v apt
command -v dnf
command -v yum
```

Common values:

- Ubuntu/Debian: uses APT; the release codename can be found in `/etc/os-release` under the `VERSION_CODENAME` variable.
- RHEL, Rocky Linux, AlmaLinux, Fedora, and many compatible systems: typically use DNF; some older systems still use YUM.
- Architecture is usually `x86_64` or `aarch64`. You must choose a repository with packages matching the architecture.

Check whether Nginx already exists:

```bash
nginx -v
nginx -V
systemctl status nginx
```

These commands may report not found if Nginx is not yet installed. If Nginx is already present, identify which package installed it and from which source before making changes. Do not blindly install from a new source over an existing setup because the package manager may upgrade, downgrade, or replace the existing package.

On Ubuntu/Debian, check package candidates:

```bash
apt-cache policy nginx
```

On systems using DNF:

```bash
dnf info nginx
dnf list --showduplicates nginx
```

These commands show the version and the repository providing the package. If no candidate is found, check repository metadata, OS version, architecture, and repository name before installing.

Before switching sources or reinstalling on a machine that already has configuration, back up the config directory and record the running version:

```bash
sudo cp -a /etc/nginx /etc/nginx.backup-before-install
nginx -v
```

Only run the backup command if `/etc/nginx` already exists. Store the backup in a protected location and apply appropriate access permissions; configurations may contain sensitive information.

## 4. Installing from the OS Repository

### 4.1. Ubuntu and Debian with APT

Update the package index:

```bash
sudo apt update
apt-cache policy nginx
```

Read the `Candidate` field and repository source in the output. Then install the package:

```bash
sudo apt install nginx
```

Verify the version and package details:

```bash
nginx -v
nginx -V
dpkg -s nginx
```

`nginx -v` prints the short version; `nginx -V` also prints build parameters and compiled-in modules. `dpkg -s nginx` shows the version and status of the installed package.

### 4.2. RHEL, Rocky Linux, AlmaLinux, and Compatible Systems with DNF

Refresh metadata and inspect the package:

```bash
sudo dnf makecache
dnf info nginx
```

Install:

```bash
sudo dnf install nginx
```

Verify:

```bash
nginx -v
nginx -V
rpm -q nginx
```

If an older OS uses YUM, the syntax is generally similar with `yum install nginx`; prefer the package manager supported by the distribution.

### 4.3. Inspecting the Transaction Before Confirming

The package manager will display new packages, upgraded packages, removed packages, and disk space changes. Read that list before confirming. If it proposes removing another web server package, changing many libraries, or switching package sources unexpectedly, stop and investigate why.

Do not run `apt remove`, `apt purge`, or `dnf remove` from a generic guide without knowing the machine's configuration and package dependencies. If migrating from one Nginx flavor to another, plan the transition and preserve configurations beforehand.

## 5. Installing from the Official Nginx Package Repository

The official repository should only be added after confirming that your distribution, codename/release, and architecture are supported. Read Nginx's current installation instructions for your exact OS at [NGINX Linux packages](https://nginx.org/en/linux_packages.html). Repository structure and supported distributions can change over time.

### 5.1. Debian and Ubuntu: Adding the Package Signing Key

Install required tools:

```bash
sudo apt update
sudo apt install curl gnupg2 ca-certificates
```

Download the package signing key from the official server:

```bash
curl -fsSLo /tmp/nginx_signing.key https://nginx.org/keys/nginx_signing.key
gpg --show-keys --with-fingerprint /tmp/nginx_signing.key
```

Compare the entire displayed fingerprint against the fingerprint published in the official Nginx documentation over an HTTPS connection. Proceed only when the key matches. Downloading a key over HTTPS alone is not sufficient to confirm the key belongs to the rightful publisher.

After verifying, create a dedicated keyring for the repository:

```bash
gpg --dearmor < /tmp/nginx_signing.key | sudo tee /usr/share/keyrings/nginx-archive-keyring.gpg >/dev/null
sudo chmod 644 /usr/share/keyrings/nginx-archive-keyring.gpg
```

Using `signed-by` restricts which key is allowed to authenticate packages from this repository, rather than adding the key to the system-wide trust store.

### 5.2. Debian and Ubuntu: Declaring the Stable Repository

Load the system's codename information and declare the stable source:

```bash
. /etc/os-release
echo "deb [signed-by=/usr/share/keyrings/nginx-archive-keyring.gpg] https://nginx.org/packages/$ID $VERSION_CODENAME nginx" | sudo tee /etc/apt/sources.list.d/nginx.list
```

The example above is for Debian or Ubuntu systems whose `ID` and `VERSION_CODENAME` are supported by Nginx. On Linux Mint, Ubuntu derivatives, or systems with custom codenames, do not assume the current `ID` has a corresponding repository; use the instructions for the base distro and release supported by Nginx.

Update metadata and check the package source:

```bash
sudo apt update
apt-cache policy nginx
```

In the output, check whether the candidate version and repository URL are `nginx.org` as expected. Only after confirming the right source should you install:

```bash
sudo apt install nginx
nginx -v
nginx -V
```

If you want to use **mainline**, replace the stable repository path with the corresponding mainline path from the official guide, formatted as `https://nginx.org/packages/mainline/ubuntu` or `https://nginx.org/packages/mainline/debian` depending on the distro. Choose strictly one branch for the Nginx package and re-verify with `apt-cache policy nginx`.

### 5.3. RHEL and Compatible Systems: Adding the RPM Repository

Ensure file download and key inspection tools are available:

```bash
sudo dnf install curl gnupg2
```

Download the signing key and inspect the fingerprint:

```bash
curl -fsSLo /tmp/nginx_signing.key https://nginx.org/keys/nginx_signing.key
gpg --show-keys --with-fingerprint /tmp/nginx_signing.key
```

Compare the fingerprint against the official Nginx documentation before trusting it. After verification, install the key into the RPM key location:

```bash
sudo install -m 0644 /tmp/nginx_signing.key /etc/pki/rpm-gpg/RPM-GPG-KEY-nginx
sudo rpm --import /etc/pki/rpm-gpg/RPM-GPG-KEY-nginx
```

Create the repository file for a supported RHEL system:

```bash
sudo tee /etc/yum.repos.d/nginx.repo >/dev/null <<'EOF'
[nginx-stable]
name=nginx stable repo
baseurl=https://nginx.org/packages/rhel/$releasever/$basearch/
gpgcheck=1
enabled=1
gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-nginx
module_hotfixes=true
EOF
```

`$releasever` and `$basearch` are variables substituted by DNF/YUM when accessing the repository. This example uses the RHEL path; for CentOS or other compatible distros, choose the exact repository branch and release per the Nginx documentation. Do not guess path edits if the repository returns 404.

Refresh metadata, inspect source and version:

```bash
sudo dnf clean metadata
sudo dnf makecache
dnf info nginx
dnf list --showduplicates nginx
```

After confirming the right repository and package, install:

```bash
sudo dnf install nginx
nginx -v
nginx -V
rpm -q nginx
```

For **mainline**, use the mainline repository name and `baseurl` from the official guide, such as paths containing `/packages/mainline/`. Ensure only the desired branch is enabled for the Nginx package. On RHEL systems with same-named module streams, module filtering may affect packages from external repositories; read DNF messages and the distribution's corresponding documentation before adjusting modules.

### 5.4. Verifying Package Signatures and Sources

- With APT, the `signed-by` option binds the repository to the verified keyring. If `apt update` reports an invalid signature, missing key, or unverifiable metadata, do not bypass the error by disabling signature verification.
- With RPM, `gpgcheck=1` enforces package signature verification. Do not set `gpgcheck=0` to force installation to proceed.
- Check `apt-cache policy nginx`, `dnf info nginx`, or installed package details to know where the package originated.
- Do not mix multiple repositories providing the same package without clearly defining priority ordering and upgrade policies.

## 6. Starting and Verifying the Service

After installing, enable the service to start at boot and start it immediately:

```bash
sudo systemctl enable --now nginx
systemctl status nginx --no-pager
```

If the command reports unit not found, check the package name, service packaging, and the distribution's init system. On environments not using `systemd`, use the corresponding service management tool.

Check configuration syntax:

```bash
sudo nginx -t
```

A successful result typically shows two messages confirming syntax is OK and configuration test succeeded. If it fails, read the filename and line number in the error message, fix the error, and re-run `nginx -t`. Do not reload an untested configuration.

Check running processes and listening sockets:

```bash
ps -ef | grep '[n]ginx'
sudo ss -lntp
```

Under default configuration, Nginx usually listens for HTTP on port 80. Send a request from the server itself:

```bash
curl -i http://127.0.0.1/
```

If you receive an HTTP response, you have proof that a client can connect to Nginx. The default page may return `200 OK`, though the exact content and page shown depend on the package, configuration, and distribution.

If you want to test from another machine, ensure the host firewall, network firewall, and cloud provider security groups allow the corresponding port. Only open ports when the service needs to be accessed from that network.

Example with UFW on Ubuntu, if HTTP needs to be exposed:

```bash
sudo ufw status
sudo ufw allow 'Nginx HTTP'
```

Example with `firewalld` on RHEL systems:

```bash
sudo firewall-cmd --get-active-zones
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --reload
```

Open HTTPS separately once TLS is configured and port 443 needs to be served. Do not open all ports to troubleshoot an HTTP connection failure.

## 7. Understanding the Post-Installation Directory Layout

Packages typically place the main configuration at:

`/etc/nginx/nginx.conf`

Common directories and files:

| Path | Role |
| --- | --- |
| `/etc/nginx/nginx.conf` | Main configuration, declaring contexts and includes |
| `/etc/nginx/conf.d/` | Additional configuration files, usually included from `http` |
| `/etc/nginx/sites-available/` | Storage for site configs on some Debian/Ubuntu packages |
| `/etc/nginx/sites-enabled/` | Sites enabled via symlinks or include mechanisms on some Debian/Ubuntu packages |
| `/var/log/nginx/access.log` | Common default access log |
| `/var/log/nginx/error.log` | Common default error log |

Not all packages create `sites-available` and `sites-enabled`. Inspect the actual configuration instead of assuming all distributions are identical:

```bash
sudo nginx -T
```

`nginx -T` tests and prints the merged configuration, including included files. The output may contain internal hostnames, certificate paths, auth headers, or sensitive data; do not post the full output publicly.

View the worker user, PID, and build paths with:

```bash
nginx -V
```

The worker user may be `www-data`, `nginx`, or another name depending on the package. When granting permissions on web directories, grant only the necessary read permissions for the actual user; avoid using `chmod -R 777`.

## 8. Reading Logs and Troubleshooting Common Installation Errors

### 8.1. Package Not Found

**Symptom:** `apt install nginx` or `dnf install nginx` reports package not found.

Check:

- Have you run metadata update (`apt update`, `dnf makecache`)?
- Is the repository enabled and reachable?
- Are the OS release and architecture supported by the repository?
- Is the package name correct for the distribution?

Do not add a repository from a different release just to find the package. Incompatible packages can pull in unsuitable libraries.

### 8.2. Repository Returns 404 or Cannot Download Metadata

**Symptom:** `apt update` or `dnf makecache` fails to download `InRelease`, `repomd.xml`, or metadata.

Check `ID`, `VERSION_CODENAME`, `$releasever`, `$basearch`, repository URL, and DNS/HTTPS connectivity to the server. On derivative distros, use the base distro's repository only if that version is supported by Nginx. Fix the source definition first, then refresh metadata.

### 8.3. Key or Signature Errors

**Symptom:** APT reports `NO_PUBKEY`, `EXPKEYSIG`, or verification errors; RPM reports invalid signature.

Check the key download source, fingerprint, keyring read permissions, `signed-by`, or `gpgkey` in the repo file. Verify the system clock is accurate if HTTPS certificates report time errors. Do not use options to skip verification or disable `gpgcheck`/signature checks to bypass errors.

### 8.4. Conflict with Already Installed Nginx

**Symptom:** the package manager wants to replace/remove an older package flavor or reports file conflicts.

Inspect installed Nginx packages, repository sources, and the transaction plan before confirming. Back up configurations and custom files; compare `nginx -V` before and after to note module changes. Do not manually delete files under `/etc/nginx` to force installation.

### 8.5. Service Fails to Start

Check service status and journal:

```bash
sudo systemctl status nginx --no-pager
sudo journalctl -u nginx -n 100 --no-pager
sudo nginx -t
```

Common causes include syntax errors, ports 80/443 already occupied by another process, referenced certificate files that do not exist, or improper file permissions. Fix the specific root cause and retry.

Check occupied ports:

```bash
sudo ss -lntp
```

If another service is using port 80, identify whether it is Apache, another proxy, or another Nginx instance. Adjust the architecture/ports according to deployment goals; do not stop a traffic-serving service without a cutover plan.

### 8.6. Nginx Runs but Other Machines Cannot Connect

Distinguish three layers:

1. Is Nginx listening on the address/port the client needs to reach?
2. Does the host firewall allow that port?
3. Do network firewalls, NAT, security groups, or routing allow the connection?

Use `curl http://127.0.0.1/` on the server first. If local succeeds while another machine fails, check the bind address and network layers. Do not conclude the problem is in Nginx simply because a client browser cannot connect.

## 9. Updates and Package Lifecycle Management

Update Nginx from the same chosen source to keep signatures, dependencies, and support policies consistent.

Ubuntu/Debian:

```bash
sudo apt update
apt-cache policy nginx
sudo apt upgrade nginx
```

RHEL and compatible systems:

```bash
sudo dnf check-update nginx
sudo dnf upgrade nginx
```

`dnf check-update` may return a non-zero exit code when updates are available; interpret results according to DNF conventions. In production environments, check changelogs, configuration compatibility, maintenance windows, and rollback plans before deploying updates.

After updating, verify:

```bash
nginx -v
sudo nginx -t
systemctl status nginx --no-pager
curl -i http://127.0.0.1/
```

Updating a package does not replace application testing. A valid configuration can still change behavior across versions or after module changes.

Do not pin versions indefinitely without a process to monitor and apply security patches. If a version lock is needed for controlled rollouts, document the reason, expiration, owner, and review schedule.

## 10. Practice Exercise: Install, Verify, and Compare Both Sources

Perform this in a VM or recoverable lab machine. Choose one of the two OS families: Ubuntu/Debian or RHEL-compatible. If you need to directly compare both sources, use two VMs of the same OS version or separate snapshots to avoid mixing repositories on a single machine.

**Part A — OS Repository**

1. Record `cat /etc/os-release` and `uname -m`.
2. Update metadata, inspect package candidates using `apt-cache policy nginx` or `dnf info nginx`.
3. Install Nginx from the distro repository.
4. Record `nginx -v`, `nginx -V`, package source, and package version.
5. Enable the service, verify `nginx -t`, systemd status, sockets, and `curl http://127.0.0.1/`.

**Part B — Official Nginx Repository**

1. Use a separate VM/snapshot or a backed-up source migration procedure.
2. Cross-check distro, codename/release, and architecture against the supported list.
3. Download the key, verify the fingerprint per official docs, then declare the repository with signature verification.
4. Inspect the candidate version and repository using the OS package tool.
5. Install the package, record the version, build options, service status, and HTTP request result.

**Part C — Compare and Explain**

| Item to Record | OS Repo Build | Official Nginx Repo Build |
| --- | --- | --- |
| Package version | Record actual result | Record actual result |
| Providing repository | Source name/URL | Source name/URL |
| Build options | Output of `nginx -V` | Output of `nginx -V` |
| Config paths | Check `nginx -T` | Check `nginx -T` |
| Service status | systemd and sockets | systemd and sockets |
| Local HTTP | Status code and body | Status code and body |
| Update method | Command and repo | Command and repo |

Do not fill in assumed results beforehand. Both sources can have the same version number yet differ in build options or packaging; observe actual outputs on the lab machine.

**Completion Criteria**

- Correctly identified OS, codename/release, and architecture.
- Able to explain which package source is being used and why it was chosen.
- Verified the package signing key before trusting the Nginx repository.
- Successfully installed, identified version and build options.
- Service is running, `nginx -t` succeeds, and local HTTP requests receive responses.
- Know how to find journal/error logs and identify the failing layer when clients cannot connect.

## 11. Connecting to Upcoming Configuration Lessons

After installation, keep a record of your lab machine's version, repository, build options, and configuration layout. This forms the baseline for understanding why a directive or module may appear on one system and not on another.

The upcoming roadmap uses this installed Nginx to:

- Create web servers and virtual hosts with `server`/`server_name`.
- Route URIs with `location`, `root`, `alias`, and `try_files`.
- Forward requests to backends using `proxy_pass`, `upstream`, and load balancing.
- Configure TLS/HTTPS and verify certificates.
- Practice caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting.

When encountering differences in syntax, modules, or behavior, inspect versions and build options before copying configurations from another machine. Official installation and package docs: [NGINX Linux packages](https://nginx.org/en/linux_packages.html), [NGINX documentation](https://nginx.org/en/docs/).
