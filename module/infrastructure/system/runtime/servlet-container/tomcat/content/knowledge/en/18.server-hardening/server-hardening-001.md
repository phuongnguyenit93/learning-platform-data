# Running Tomcat with a Least-Privilege Account

Apache Tomcat is a Java process that can accept network connections, read configurations, load WARs, spawn threads, write logs, and access databases through JNDI or application libraries. If this process runs under an account with overly broad privileges, a vulnerability in a Servlet, library, or Tomcat configuration can lead to modifying system files, stealing secrets belonging to other services, or taking over server administration. Therefore, **running Tomcat under a dedicated service account with least privilege** is a fundamental step of server hardening.

This lesson focuses on three practical decisions: **which OS identity Tomcat runs under, which paths that identity is permitted to read/write, and whether additional privileges are genuinely necessary**. The content covers Linux/systemd, Windows Service, the `CATALINA_HOME`/`CATALINA_BASE` model, permissions on WARs, TLS private keys, network ports, containers, testing, and production operational procedures.

Least privilege **does not replace** patching Tomcat/JDK, authorization checks in Servlets, HTTPS, monitoring, or network controls. It limits the blast radius when another defense layer fails.

## 1. What is least privilege in the context of Tomcat?

The principle of least privilege states that a process is granted only the permissions necessary to perform its assigned function, for the duration needed. For Tomcat, this usually means:

- Running with a **dedicated UID/GID or service identity**, not under root/Administrator/LocalSystem.
- Being able to **read** the necessary binaries, configurations, WARs, and trust material.
- Only being allowed to **write** logs, temporary directories, JSP compilation directories, and permitted runtime data.
- Not being able to modify binaries, startup scripts, security configurations, or approved WARs.
- Not being implicitly allowed to listen on privileged ports, manage other services, alter kernel settings, or read secrets of other applications.
- Having only the network ingress/egress, certificates, and databases genuinely required for its task.

Permission boundary diagram:

```mermaid
flowchart TB
    ADMIN["Deploy / ops account<br/>manages binaries, config, WAR"]
    TOMCAT["Service account tomcat<br/>runs JVM and handles requests"]
    BIN["CATALINA_HOME/bin, lib<br/>read + execute"]
    CONF["CATALINA_BASE/conf<br/>read"]
    WAR["CATALINA_BASE/webapps<br/>read in immutable model"]
    RUNTIME["logs, temp, work<br/>read + write"]
    SECRET["Assigned TLS keystore / secret<br/>read as needed"]
    OTHER["/root, SSH keys, other service secrets<br/>no access"]
    ADMIN -->|"manages artifacts"| BIN
    ADMIN -->|"deploys"| CONF
    ADMIN -->|"deploys"| WAR
    TOMCAT -->|"r-x"| BIN
    TOMCAT -->|"r--"| CONF
    TOMCAT -->|"r--"| WAR
    TOMCAT -->|"rw-"| RUNTIME
    TOMCAT -->|"r--"| SECRET
    TOMCAT -. "no access" .-> OTHER
```

For directories, the `x` flag also means permission to traverse the directory to open files inside. Therefore, having read permission on a file while lacking traverse permission on a parent directory can still cause a `Permission denied` error.

## 2. Why should Tomcat not run as root?

Root on Linux can bypass many DAC (discretionary access control) restrictions, change file permissions, and perform system administration operations. If a web application suffers remote code execution and the Java process is running as root, an attacker can gain privileges far beyond the scope of the application's data.

Common mistakes include:

- Using `sudo ./catalina.sh run` simply because Tomcat cannot read a file yet.
- Changing the entire `CATALINA_BASE` to `777` to avoid write errors.
- Running Tomcat as root in order to bind directly to TCP 443.
- Placing Tomcat in a group with read access to all private keys or backups.
- Running multiple applications with different trust levels under one account that can modify each other's files.

The right solution is to identify **the exact file or port lacking permission** and fix the corresponding permission boundary. Do not elevate the entire process to root to resolve a local access error.

On Windows, the same principle applies: avoid using LocalSystem or Administrator for the service unless there is a mandatory, evaluated requirement.

## 3. Dedicated service account model on Linux

A Tomcat instance usually fits an account without interactive login, such as user `tomcat` and group `tomcat`. This account must not be used as a deployment account, must not have general sudo privileges, and must not own configuration files managed by operators.

A sample user creation on Linux with `useradd` (requires administrative privileges; syntax may vary across distros):

```bash
# Check before creating to avoid duplicating user/group.
getent group tomcat
getent passwd tomcat

# Only execute if the group/user does not already exist.
sudo groupadd --system tomcat
sudo useradd --system \
  --gid tomcat \
  --home-dir /var/lib/tomcat \
  --shell /usr/sbin/nologin \
  tomcat
```

The `/usr/sbin/nologin` path varies by distribution; verify on the actual host. If the machine already has a Tomcat package that created a service user, **reuse the package-managed account** instead of creating a second account.

Verify the identity:

```bash
id tomcat
getent passwd tomcat
getent group tomcat
```

This account should:

1. Have no interactive login password.
2. Not belong to administrative groups such as `sudo`, `wheel`, or `docker` unless strictly necessary.
3. Not be shared with other web/app services that have different data zones.
4. Only have read/write access to the listed set of resources.
5. Have clear ownership, lifecycle, and revocation procedures.

**Do not rely solely on the `nologin` shell.** It reduces one avenue of interactive login, but it does not prevent processes from running under that UID, nor does it replace ACLs or sandboxing.

## 4. Separating the runtime account from the deployment account

A sound defensive design separates two roles:

| Role | Appropriate permissions | Should not do |
|---|---|---|
| **Service account `tomcat`** | Read binaries/configs/WARs, write permitted runtime data | Modify WARs, `server.xml`, startup scripts |
| **Deployment operator/CI** | Install new artifacts per process, update approved configs | Use this identity to handle HTTP requests |
| **System administrator** | Manage systemd, users/groups, SELinux/ACLs, backups | Routinely run Java webapps as root |
| **Secret manager/PKI operator** | Issue/rotate keys and certificates per policy | Distribute private keys without control |

Diagram:

```mermaid
flowchart LR
    CI["CI / deployment identity"]
    ART["Verified WAR artifact"]
    READONLY["Deployment directory<br/>managed by root/deployer"]
    TOMCAT["JVM running as user tomcat"]
    DATA["logs / temp / work"]
    CI --> ART --> READONLY
    TOMCAT -->|"read-only"| READONLY
    TOMCAT -->|"read-write"| DATA
```

When a service account can modify its own JARs/WARs or startup scripts, an application exploit can become **persistence**: modifying artifacts so malicious code survives restarts. Separating deploy write permissions from runtime permissions reduces that risk.

However, if the application intentionally allows file uploads or plugin management, design a dedicated data storage area rather than opening write permissions on all of `webapps`.

## 5. CATALINA_HOME and CATALINA_BASE: clear permission partitioning

Tomcat supports separating the installation from an instance's data.

| Path | Contents | Permissions `tomcat` typically needs |
|---|---|---|
| `CATALINA_HOME/bin` | Launch scripts, bootstrap components | Read and execute; no write |
| `CATALINA_HOME/lib` | Tomcat JARs and container APIs | Read; no write |
| `CATALINA_BASE/conf` | `server.xml`, `web.xml`, `context.xml`, and configs | Read; no write |
| `CATALINA_BASE/webapps` | WARs or deployed applications | Read; write model depends on deployment policy |
| `CATALINA_BASE/logs` | Logs when file logging is configured | Write to required directories/files |
| `CATALINA_BASE/temp` | Tomcat/application temporary files | Read/write |
| `CATALINA_BASE/work` | JSP compilation and work cache | Read/write |
| External upload/runtime directory | User files or application data | Write only to assigned scope |
| Keystore / truststore | Keys/certificates needed for TLS | Read only the required files |

Example layout:

```text
/opt/tomcat/                    CATALINA_HOME
  bin/                          managed by root, tomcat read/execute
  lib/                          managed by root, tomcat read

/srv/tomcat/                    CATALINA_BASE
  conf/                         managed by root, tomcat read
  webapps/                      managed by root/deployer
  logs/                         writable by tomcat
  temp/                         writable by tomcat
  work/                         writable by tomcat

/etc/tomcat-secrets/            scoped secrets
  server-identity.p12           managed by root, readable by tomcat
```

If multiple Tomcat instances share the same `CATALINA_HOME` but have separate `CATALINA_BASE` directories, each instance should have runtime permissions matching its own identity. Do not let one instance write to another instance's configuration or runtime data without a legitimate requirement.

## 6. Example of setting directory ownership and permissions

The example below illustrates an **immutable Tomcat deployment**, where the service does not modify configs, WARs, or libraries. Administrative commands must be evaluated against the exact machine and paths; **do not run wholesale on a live server without inspecting existing files**.

```bash
# Tomcat installation directory: owned by system administration.
sudo chown -R root:root /opt/tomcat
sudo chmod -R go-w /opt/tomcat

# Instance root, configuration, and deployment directories.
sudo install -d -o root -g tomcat -m 0750 /srv/tomcat
sudo install -d -o root -g tomcat -m 0750 /srv/tomcat/conf
sudo install -d -o root -g tomcat -m 0750 /srv/tomcat/webapps

# Runtime areas: writable only by the service account.
sudo install -d -o tomcat -g tomcat -m 0750 /srv/tomcat/logs
sudo install -d -o tomcat -g tomcat -m 0750 /srv/tomcat/temp
sudo install -d -o tomcat -g tomcat -m 0750 /srv/tomcat/work

# Config / WAR files after deployment.
sudo chown root:tomcat /srv/tomcat/conf/server.xml
sudo chmod 0640 /srv/tomcat/conf/server.xml
sudo chown root:tomcat /srv/tomcat/webapps/orders.war
sudo chmod 0640 /srv/tomcat/webapps/orders.war
```

**Assumptions of the example:** `/opt/tomcat` and its files already exist with sensible execute permissions; `/srv/tomcat` has no unusual ACLs or symlink structures. `chmod -R go-w` removes group/other write permissions but does not replace verifying the owner/mode of individual files.

Verify whether parent directories (`/srv`, `/opt`, `/etc`) have traverse permission for the account. Do not use `chmod 777` to avoid configuring proper owner/group.

**The feasibility of read-only `webapps` depends on the deployment method.** If Tomcat is configured with `unpackWARs="true"` and needs to unpack WARs directly inside `webapps`, it may need write permission on `appBase` during deployment. Under an immutable model, you can deploy an already-unpacked application via CI/deployer or serve the WAR directly with `unpackWARs="false"` (if the application is compatible), while keeping `work`/`temp` writable. Do not simultaneously lock `appBase` and assume all auto-deploy strategies will continue working.

## 7. Linux mode bits and the principle of not over-granting permissions

On Linux/Unix, each file has **owner/group/other** permissions and three basic bits:

- `r`: read file contents or list entries in a directory.
- `w`: modify a file; on a directory, allows creating/deleting/renaming entries subject to other conditions.
- `x`: execute a file; for a directory, traverse permission.

Common modes:

| Mode | Example | General meaning |
|---|---|---|
| `0750` | conf/secret directory | Owner has rwx; group has r-x; others have none |
| `0755` | Public read-only script/directory | Owner rwx; group/other r-x |
| `0640` | Config/keystore file `root:tomcat` | Owner rw; group r; others have none |
| `0600` | Private key owned directly by service owner | Only owner r/w |
| `027` | umask | Strips group-write and other permissions on newly created files (based on initial mode) |

A `server.xml` file normally does not need the executable bit. The `catalina.sh` script needs read and execute, but Tomcat does not need permission to write to that script.

POSIX permissions can also be governed by ACLs, SELinux/AppArmor, and mount policies. If mode bits look right yet the process is still denied, inspect all enforcement layers.

## 8. Verifying permissions before startup

Before starting the service, use the account configured as the Tomcat service identity to test the exact paths.

```bash
# Files Tomcat must read.
sudo -u tomcat test -r /srv/tomcat/conf/server.xml &&
  echo "server.xml readable"

sudo -u tomcat test -r /srv/tomcat/webapps/orders.war &&
  echo "WAR readable"

# Locations where Tomcat needs to write.
sudo -u tomcat test -w /srv/tomcat/logs &&
  echo "logs writable"

sudo -u tomcat test -w /srv/tomcat/work &&
  echo "work writable"

# Configs and binaries must not be writable by the runtime account.
sudo -u tomcat test ! -w /srv/tomcat/conf/server.xml &&
  echo "server.xml protected"

sudo -u tomcat test ! -w /opt/tomcat/bin/catalina.sh &&
  echo "catalina.sh protected"
```

These tests check read/write capability under the specified user, not yet all paths created at runtime by JSPs, third-party libraries, or the app.

You can inspect paths and permissions via:

```bash
namei -l /srv/tomcat/conf/server.xml
stat -c '%U:%G %a %n' /srv/tomcat/conf/server.xml
getfacl /srv/tomcat/conf/server.xml
```

`getfacl` may require installing the appropriate package. When permissions appear different from expected, check both ACLs and the process's current group memberships; changes to group membership usually require restarting the process to take effect.

## 9. Running Tomcat with systemd under a dedicated User/Group

Instead of starting manually in a root terminal, you can create a unit that runs in the foreground under the service user. **Illustrative** example:

```ini
[Unit]
Description=Apache Tomcat - least privilege
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
WorkingDirectory=/srv/tomcat

Environment=JAVA_HOME=/usr/lib/jvm/java-21-openjdk
Environment=CATALINA_HOME=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat

ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure
RestartSec=5
UMask=0027

[Install]
WantedBy=multi-user.target
```

Key points:

- `User=tomcat` / `Group=tomcat` is the execution identity.
- `catalina.sh run` runs the JVM in the foreground via Tomcat's script method; better suited than self-daemonizing if using `Type=simple`.
- `CATALINA_BASE` identifies the instance; `CATALINA_HOME` identifies the installation.
- `UMask=0027` reduces default permissions on newly created files.
- `Restart=on-failure` is the restart policy when the process fails, which needs to be paired with readiness and shutdown strategies.
- The `JAVA_HOME` path must be replaced with the JDK actually present on the host.

The path containing the unit is usually managed by OS administration (for example `/etc/systemd/system/tomcat.service`). The unit file must be managed by root and **not writable by the `tomcat` account**; otherwise, a Tomcat compromise could alter the startup command to execute different code on the next restart.

Do not put keystore passwords, database passwords, or API tokens in plaintext in the unit file or unprotected environment variables merely for convenience. Environment variables have security limitations and can be observed by anyone with appropriate privileges; use secret/credential mechanisms appropriate for the OS and application.

## 10. Adding systemd sandboxing

`User=tomcat` is the first layer. systemd also offers options that restrict the filesystem and kernel privileges a service can use. A hardened configuration can add to the `[Service]` section:

```ini
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/srv/tomcat/logs /srv/tomcat/temp /srv/tomcat/work

CapabilityBoundingSet=
AmbientCapabilities=
RestrictSUIDSGID=true
LockPersonality=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
```

Meaning:

| Option | Purpose |
|---|---|
| `NoNewPrivileges=true` | Reduces the ability to gain privileges via exec |
| `PrivateTmp=true` | Isolates the service's tmp area from the host environment |
| `ProtectSystem=strict` | Sets most of the filesystem read-only in the service's mount namespace |
| `ProtectHome=true` | Restricts access to `/home`, `/root`, and certain user data areas |
| `ReadWritePaths=...` | Allows the service to write precisely to the required runtime directories |
| `CapabilityBoundingSet=` | Grants no Linux capabilities from the bounding set |
| `AmbientCapabilities=` | Grants no ambient capabilities |
| `RestrictSUIDSGID=true` | Restricts related setuid/setgid behavior |
| `ProtectKernelTunables=true` | Protects kernel configuration paths |
| `ProtectKernelModules=true` | Restricts operations related to loading kernel modules |
| `ProtectControlGroups=true` | Restricts modifying cgroups |

**Do not copy this exact configuration into every environment without testing.** Applications may need upload areas, external data directories, mounted truststores, native library directories, UNIX sockets, or other resources. A missing `ReadWritePaths` entry can let an application start up successfully yet fail when executing a rarely used feature.

`ReadWritePaths` does not grant write permissions under DAC by itself: the service must still have appropriate owner/group/ACLs. Conversely, a path writable under DAC can be made read-only by the sandbox mount. Both layers must be verified independently.

## 11. Ports 80/443 and CAP_NET_BIND_SERVICE

On Linux, listening on low ports typically requires appropriate privileges or capabilities (by default ports below 1024, though the kernel can be configured otherwise). This is why some run Tomcat as root to open HTTPS 443. This approach expands privileges unnecessarily.

Recommended architecture in many environments:

```mermaid
flowchart LR
    INTERNET["External Internet client"]
    EDGE["Nginx / Apache httpd / LB<br/>bind :443"]
    TOMCAT["Unprivileged Tomcat user<br/>listen 127.0.0.1:8080"]
    INTERNET -->|"HTTPS"| EDGE
    EDGE -->|"Internal HTTP or HTTPS"| TOMCAT
```

Tomcat can listen on `8080` or `8443` under a regular user; a reverse proxy/load balancer handles port 443. If the proxy → Tomcat hop uses HTTP, the network path must be protected and the trust boundary clearly defined; in untrusted topologies, protect it with TLS/mTLS.

If Tomcat must bind directly to 443, you may consider granting the `CAP_NET_BIND_SERVICE` capability **only to the service** via an OS-supported mechanism; evaluate the impact and trim the bounding set accordingly. Avoid applying `setcap` directly to a Java binary shared by multiple services, as it can extend privileges to other Java processes.

Do not grant broad capabilities such as `CAP_SYS_ADMIN` merely to resolve port or file permission issues.

## 12. TLS certificates and private keys: allow reading, forbid modification

A Tomcat HTTPS Connector needs to read the private key/keystore at startup (and upon certificate reload, if applicable). However, the account running Tomcat does not need permission to replace certificates or copy private keys elsewhere.

Example permissions on PKCS#12:

```bash
sudo install -d -o root -g tomcat -m 0750 /etc/tomcat-secrets

sudo chown root:tomcat /etc/tomcat-secrets/server-identity.p12
sudo chmod 0640 /etc/tomcat-secrets/server-identity.p12

sudo -u tomcat test -r /etc/tomcat-secrets/server-identity.p12 &&
  echo "Keystore readable"
```

This assumes `server-identity.p12` has already been created/deployed securely; the commands do not generate a new key. Parent directories must also permit traversal. If the `tomcat` group contains other accounts, every member of the group could read the key: it is best to use a dedicated group containing only the appropriate service account.

**Important:** permission `0640` restricts reading by users outside the group, yet the Tomcat process itself **must be able to read the private key** to serve TLS. If a webapp suffers RCE under the same UID, an attacker may be able to access keys the service is permitted to read. Therefore, least privilege does not replace application security, hardening, and HSM/non-exportable key architectures if required by the threat model.

Do not store keystore passwords in plaintext inside WARs, source repositories, world-readable scripts, or logs. With systemd, credential/secret manager mechanisms can reduce the risk of leaking secrets via unit files and environment variables, though practical integration with how Tomcat receives password configs is required.

## 13. Write permissions when deploying WARs and unpackWARs configuration

Least privilege only works when paired with a compatible deployment strategy. There are at least three models:

| Model | Who writes WARs and app directories? | Consequence |
|---|---|---|
| Immutable deploy by CI/ops | Deployer/root writes; Tomcat only reads | Reduces the chance of the process modifying its own artifacts |
| Tomcat unpacks WARs on startup | Tomcat needs write access to `appBase` or configured unpack location | Increases writable surface; requires precise management |
| Runtime Manager/web deployment | Tomcat/Manager can write or replace WARs per policy | Requires strict endpoint, credential, role, and filesystem permission protection |

Example of a Host favoring non-unpacked WARs and no hot-deploy:

```xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="false"
      autoDeploy="false"
      deployOnStartup="true">
</Host>
```

This is only a configuration example for suitable environments, not a guarantee that every application will run without unpacking WARs. Some applications/libraries assume resources have real filesystem paths, whereas `ServletContext.getRealPath()` may return `null` in packaged deployments.

If an application needs to write uploads/temp files, **do not write into the WAR or library directories**. Provide a dedicated data path with quotas, backups, and path validation; `getResourceAsStream()` is preferable to `getRealPath()` when only reading packaged resources.

## 14. Permissions on logs, work, and temp

These areas need to be handled differently from binaries and configurations:

- `logs`: the container or logging handler may create and rotate log files. Even when using `journald` or stdout, file logging may still exist depending on configuration.
- `work`: holds JSP-generated sources/classes and work/manager data depending on version/configuration.
- `temp`: used for container and application temporary files/directories.

Grant write permission to the service account with minimal scope and a strict `UMask`. However, writable does not mean no hardening is needed: if an attacker can modify generated JSP classes or library files loaded by a classloader, that area can become a code execution surface.

Recommendations:

1. Place logs and temp on a filesystem/volume with capacity controls.
2. Restrict read access to logs, especially logs containing user information.
3. Use rotation/retention to prevent disk exhaustion and downtime.
4. Do not place public upload directories where Tomcat could auto-deploy/execute code.
5. Do not grant write permission to an account shared by mutually untrusted applications without additional boundaries.
6. Clean up temporary files through an appropriate lifecycle; do not run `rm -rf` on paths constructed from unvalidated input.

For Java, `java.io.tmpdir` must point to an area where the JVM can actually write when systemd sandboxing or a container read-only filesystem is enabled.

## 15. Isolating multiple instances and multiple applications

If multiple Tomcat instances serve different roles and trust levels, a single shared user named `tomcat` for all instances can create issues: a process in instance A could read or modify instance B's runtime files if they share the same UID.

A more isolated model:

```text
Instance A: tomcat-orders
  UID: tomcat-orders
  CATALINA_BASE: /srv/tomcat-orders
  Secrets: /etc/tomcat-orders-secrets

Instance B: tomcat-reports
  UID: tomcat-reports
  CATALINA_BASE: /srv/tomcat-reports
  Secrets: /etc/tomcat-reports-secrets

CATALINA_HOME can be shared binaries, read-only for both.
```

Within **one** Tomcat instance, multiple WARs have separate Webapp ClassLoaders but typically still run under **the same OS process/UID**. Classloader isolation **is not an OS security boundary**. A compromised application can access OS resources that the Tomcat process is permitted to read/write, including files of another application sharing the same UID if no additional restrictions exist.

If WARs belong to untrusted tenants or have strict data isolation requirements, consider **separate Tomcat processes, service accounts, containers, or VMs** instead of relying solely on Webapp ClassLoaders.

## 16. Running Tomcat as a least-privilege Windows Service account

Windows has its own Service Control Manager (SCM), accounts, tokens, and ACL model. Do not leave the Tomcat service running as `LocalSystem` by default if the application does not require those privileges.

Options may include:

- A **virtual service account** tied to the exact service name (depending on installation method).
- A **dedicated local user** configured with permission to run the service.
- A **domain account or gMSA** when centrally managed network identity is required.

Grant the `Log on as a service` right via the appropriate Windows/Group Policy mechanism, while restricting interactive logon and unnecessary privileges. Do not add the service account to local Administrators just to avoid file-open errors.

Check the service identity (PowerShell):

```powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat10'" |
    Select-Object Name, StartName, State, PathName
```

The name `Tomcat10` is illustrative; use the actual service name. Inspect NTFS permissions:

```powershell
icacls "C:\Tomcat\conf\server.xml"
icacls "C:\Tomcat\logs"
icacls "C:\Tomcat\webapps"
```

Desired ACL matrix:

| Location | Windows service identity |
|---|---|
| Tomcat `bin`, `lib` | Read & Execute |
| `conf`, required keystores | Read |
| Deployed WARs | Read & Execute per file type/workflow |
| `logs`, `temp`, `work` | Modify within required scope |
| Deployment source credentials, other service files | No access |

NTFS ACLs have inheritance and group-based permissions; verify the service account's **effective access**. Do not run `icacls /reset` or strip inheritance wholesale in production without knowing current ACLs and the organization's management mechanisms.

## 17. Permissions for databases, JNDI, and external resources

The OS account running Tomcat and the database account are **two different identities**. Even though the Java process runs under the OS user `tomcat`, the application can still connect to the database using datasource credentials.

Apply least privilege at both layers:

- The OS account can only read the necessary config/JNDI secrets.
- The DB principal is granted only `SELECT`/`INSERT`/`UPDATE` or the privileges actually needed on assigned schemas/tables.
- Avoid giving the runtime DB user `CREATE USER`, `DROP DATABASE`, or schema administration privileges when unnecessary.
- Use a separate account for migrations/schema deployments if DDL privileges are required.
- Do not share a single DB credential across all applications if they can be separated.

If using a Tomcat-managed JNDI DataSource, the JDBC driver may be needed in the Common loader, but that **does not increase OS privileges** of the service account. Class loading privileges, filesystem permissions, and database permissions are three independent surfaces.

A compromised process can exercise the DB permissions granted to the application, so separating database privileges remains critical even when the OS account is already restricted.

## 18. Network ingress, egress, and sockets

An OS account is not a firewall mechanism. An unprivileged process can still typically open many outbound connections and bind unprivileged ports if network policy allows it.

Define:

| Flow | Control |
|---|---|
| Internet → proxy | Only approved public ports |
| Proxy → Tomcat | Only proxy/trusted subnet to backend 8080/8443 |
| Tomcat → database | Only permitted DB host/port |
| Tomcat → internal API | Only required endpoints/services |
| Tomcat → DNS/PKI/OCSP | Per policy and actual need |
| Tomcat → arbitrary Internet | Restricted by default if architecture permits |
| Tomcat JMX/management | Not public; authenticated, TLS, firewall/SSH tunnel when needed |

You can combine systemd network sandboxing, host firewalls, Kubernetes NetworkPolicy, and cloud VPC policies. However, blocking all egress can break DNS, CRL/OCSP, external authentication, or telemetry. Inventory dependencies before tightening.

If Tomcat only receives requests from a proxy on the same host, binding the Connector to loopback (when topology permits) reduces direct access surface.

## 19. SELinux, AppArmor, and supplementary ACLs

Least privilege via Unix user/group can be reinforced with **mandatory access control (MAC)**, such as SELinux or AppArmor.

- **SELinux** can confine processes by domain and file/socket labels.
- **AppArmor** can restrict access according to a profile bound to an executable/process.
- **Filesystem ACLs** allow finer-grained permissions than owner/group/other, though they remain discretionary access control.

An example incident: the service has POSIX permission to read `/etc/tomcat-secrets/server.p12` but is denied by SELinux because the file has an improper label. Do not disable SELinux machine-wide to fix it. Inspect audit logs, check policies, and adjust labels/rules per administrative procedure.

Do not assume systemd `ProtectSystem=strict` replaces SELinux/AppArmor or vice versa. Each layer enforces different restrictions.

In containers, AppArmor/SELinux/seccomp may be controlled by the runtime and platform; combine platform policies with internal file permissions.

## 20. Tomcat in containers: runAsNonRoot and read-only filesystem

With Docker/Kubernetes, do not assume a container is secure simply because the JVM runs inside a container. A container can run as root internally, mount host directories, or hold unnecessary Linux capabilities.

Example Kubernetes fields to pay attention to:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: tomcat-example
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: tomcat
      image: example-registry/tomcat-app:approved-tag
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: tomcat-work
          mountPath: /usr/local/tomcat/work
        - name: tomcat-temp
          mountPath: /usr/local/tomcat/temp
  volumes:
    - name: tomcat-work
      emptyDir: {}
    - name: tomcat-temp
      emptyDir: {}
```

This is an illustrative excerpt only. Real images may also need to write logs, `java.io.tmpdir`, session persistence, caches, uploaded files, or runtime directories outside Tomcat. Volumes and permissions must match the chosen UID/GID; `fsGroup` does not automatically fix every permission issue in an image or volume plugin.

Do not use floating image tags in production when reproducibility is needed; pin image digests/approved releases, apply image scanning, and keep patches updated. Do not bake private keys or database passwords into images.

If logging is needed, consider writing logs to stdout/stderr and letting the platform manage storage, but verify that Tomcat/JULI and the application actually write through that channel.

## 21. Resource limits and preventing cascading impact

A dedicated OS account is a boundary, yet a process can still exhaust CPU, RAM, disk, file descriptors, and threads.

Additional measures include:

- Limit JVM heap according to host/container capacity and required native/JVM memory.
- Set limits for file descriptors, processes/threads, memory, and CPU at the service/container level as appropriate.
- Configure `maxThreads`, `maxConnections`, backlog, and Connector timeouts according to actual load.
- Cap log, temp, upload, and session attribute sizes.
- Design deliberate readiness/liveness probes to avoid restart loops during transient dependency outages.
- Monitor GC, pools, request latency, file descriptors, and connection counts.

Example systemd properties to consider after load testing:

```ini
# Illustrative values only; must be measured and tuned.
LimitNOFILE=65535
TasksMax=2048
MemoryMax=4G
```

Do not set limits from examples and treat them as optimal; limits set too low can prevent Tomcat from opening enough sockets or creating enough threads. Account for both JVM native memory and native/JNI library memory.

## 22. Verifying the actual process user and service permissions

After starting via systemd, confirm the Java process is running under the right identity:

```bash
systemctl show tomcat.service -p User -p Group
systemctl status tomcat.service

# Check the account attached to the Java process managed by the unit.
ps -eo pid,euser,egroup,comm | grep java
```

Do not rely solely on `User=tomcat` in the unit file; a second Tomcat started manually as root could be running, or an old process may not have restarted after editing the unit.

If the PID to inspect is known:

```bash
ps -o pid,euser,egroup,comm -p <PID>
grep -E '^(Uid|Gid|CapEff|NoNewPrivs):' /proc/<PID>/status
```

`<PID>` is a placeholder to be replaced with the actual numeric PID; do not type the angle brackets literally into the shell. `CapEff` is the effective capabilities bitmask, which must be decoded or cross-referenced with capability tooling for details. Some `/proc` details may be restricted depending on distro/kernel.

You can use `systemd-analyze security tomcat.service` if supported by systemd to review sandboxing suggestions, though this is **not a certification that the application is secure** and does not replace runtime verification.

## 23. Testing "allowed" and "denied" operations in staging

A least-privilege configuration is only considered sound when it passes both test groups:

**Operations that must succeed:**

1. Reading `server.xml`, applications, and Tomcat libraries.
2. Reading keystores/truststores required for TLS Connectors.
3. Creating logs (if using file logging).
4. Compiling JSPs in `work`.
5. Creating temp/upload files in **the assigned area**.
6. Connecting to permitted databases/internal APIs.
7. Stopping/restarting via systemd or orchestrator in a controlled manner.

**Operations that must be denied:**

1. Modifying `CATALINA_HOME/bin`, `CATALINA_HOME/lib`.
2. Modifying `server.xml`, service units, and security policies.
3. Replacing deployed WARs in an immutable model.
4. Reading secrets belonging to other services or tenants.
5. Writing files outside the assigned runtime area.
6. Using unapproved administrative capabilities/privileges.
7. Connecting to network endpoints blocked by network policy.

It is not necessary to exploit vulnerabilities or craft malicious payloads to test. You can use permission check commands, controlled integration tests, sandbox tests, and audit log observation in staging.

An `AccessDeniedException` after hardening does not necessarily indicate a need to grant new permissions. It may signal that the application is writing to the wrong place (e.g., saving uploads into `webapps`), and storage architecture should be fixed instead of loosening ACLs.

## 24. Troubleshooting access permissions and service startup

| Symptom | Possible cause | Resolution |
|---|---|---|
| Service starts manually but fails via systemd | Different User/Group, Environment, WorkingDirectory | Inspect unit, journal, and provided env |
| Tomcat reports `Permission denied` on `server.xml` | File or parent directory lacks read/traverse permission | `namei -l`, `stat`, ACL |
| TLS Connector fails to load keystore | Service cannot read file/key, wrong password, or sandbox blocks | Check keystore, `ReadWritePaths` if write is needed, filesystem permissions |
| JSP returns compile or cache error | `work` is not writable | Owner, group, systemd sandbox, volume |
| Session persistence fails on shutdown | State storage directory not writable or Manager type differs from expected | Check Manager path and logs |
| Cannot unpack WAR | `appBase` is read-only while `unpackWARs=true` | Adjust deploy model or permissions during deploy phase |
| 8080 works but 443 fails to bind | Privileged port or already used by another process | Reverse proxy, capability policy, port listener |
| Logs appear in terminal but no log file exists | JULI handler, journald, and logs directory differ | Logging path and unit stdout/stderr |
| Denied even though mode bits look right | SELinux/AppArmor, ACL, or systemd sandbox | Audit log, profile, namespace, and path |
| Service restarts repeatedly | App error, unsuitable limits/health/restart policy | `journalctl`, exit code, OOM/cgroup status |
| Fails only on Kubernetes | Different UID, `readOnlyRootFilesystem`, volume ownership, `securityContext` | Pod events, mounts, `fsGroup`, startup logs |
| WAR A can read WAR B's files | Both share JVM/UID or overly broad permissions | Separate instances/UIDs or trust boundaries |
| Cannot reach database | DB privilege, firewall, or unreadable secret | Distinguish OS, network, and DB auth errors |
| Upload succeeds but is not persisted | Written to temp/container ephemeral filesystem | Move to explicitly provisioned persistent storage |

Diagnose by root cause: **OS permissions**, **MAC policy**, **systemd/container sandbox**, **network**, then **database/API permissions**. Do not immediately switch to root upon seeing an access error.

## 25. Permission change process and rollback control

Hardening can cause a rarely used feature to stop working. Therefore, permission changes should follow a process:

1. Inventory processes, ports, directories, JDK, WARs, TLS keys, and DB/network dependencies.
2. Record current permissions, owner/group, and the list of service accounts.
3. Create a new service account or standardize an existing one.
4. Grant read/write permissions per the approved matrix.
5. Separate deploy permissions from runtime permissions.
6. Test in staging with the same app, workload, and configuration.
7. Enable sandboxing incrementally, watching for deny errors in logs/audits.
8. Deploy rolling/canary if multi-node; preserve the unit file and ACLs from before the change.
9. Verify real requests, TLS, sessions, JNDI, JSP, uploads, logs, and shutdown.
10. On failure, roll back **the clearly scoped configuration change**; do not use `chmod 777` or root as a default emergency workaround.
11. Document the owner, approved exceptions, and permission review schedule.

Any exception — such as Tomcat needing write access to `webapps` because the application uses Manager — should have a technical justification, an accountable owner, and corresponding compensating controls.

## 26. Least-privilege Tomcat account checklist

- [ ] Tomcat runs under a dedicated non-root Linux user or dedicated Windows service identity.
- [ ] Account does not belong to administrative groups, has no general sudo, and has no unnecessary interactive rights.
- [ ] Deploy/ops account is separate from the JVM runtime account.
- [ ] `CATALINA_HOME/bin` and `lib` are not writable by the runtime account.
- [ ] `CATALINA_BASE/conf` and service unit files are not writable by the runtime account.
- [ ] WARs/artifacts are protected from modification by the process when using the immutable model.
- [ ] `logs`, `temp`, `work` have exact write permissions and sufficient capacity.
- [ ] Upload/runtime directories are provisioned separately, outside executable deploy areas.
- [ ] TLS private keys/keystores are readable only by the accounts and groups strictly required.
- [ ] Passwords/secrets are not stored in world-readable files, Git, or logs.
- [ ] Root is not used just to bind port 443; prefer a reverse proxy or controlled capability if mandatory.
- [ ] Appropriate systemd `User`/`Group`, `UMask`, `NoNewPrivileges`, and sandboxing are verified.
- [ ] If multiple mutually untrusted instances/tenants exist, evaluate separating UIDs/processes/containers.
- [ ] Webapp ClassLoader is not treated as a security boundary between applications.
- [ ] SELinux/AppArmor, ACLs, firewall/egress, and container policies have been reviewed.
- [ ] DB principal/JNDI credentials apply least privilege separately.
- [ ] Verified the actual Java process runs under the expected user, with no leftover root instance.
- [ ] Tested both operations that must succeed and operations that must be denied.
- [ ] Monitoring, audit logs, rollback plan, and periodic permission reviews are in place.

**The account running Tomcat should only have enough permissions to read the application and configuration, use assigned secrets, listen on permitted ports, and write designated runtime data.** When binaries, configurations, and artifacts belong to the deployer, while runtime is constrained by the service account, filesystem ACLs, systemd sandbox, and network policy, the system greatly reduces the chance of an application bug escalating into a host-wide incident.
