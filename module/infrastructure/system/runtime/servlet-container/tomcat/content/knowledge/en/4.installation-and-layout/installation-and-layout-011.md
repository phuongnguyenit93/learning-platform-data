# OS Accounts, Working Directories, and Access Permissions

A Tomcat instance runs inside a JVM yet remains subject to operating system controls: the process runs under an OS account, reads configs and libraries, opens sockets, writes logs, creates temporary files, and accesses application data. If permissions are too broad, a bug or vulnerability in a web application can impact many other files and services on the host. If permissions are too restrictive or misapplied, Tomcat may fail to start, fail to deploy WARs, or fail to write required data.

Secure operation starts with using a dedicated service account, separating installation directories from runtime directories, and granting read/write rights strictly where needed. These principles apply to both Linux and Windows.

## 1. What Role Does the Tomcat Service Account Play?

Tomcat typically runs continuously as a service. The OS account running that process is called the **service account**. All file, directory, socket, and OS resource access by the process is bounded by this account along with its groups and associated security policies.

Create a dedicated account, such as `tomcat` on Linux or `DOMAIN\svc_tomcat` on Windows. This account should serve only Tomcat and applications deployed in that instance.

The account running Tomcat should have these characteristics:

- No system administrator or `root` privileges.
- Not used for interactive logins unless strictly required.
- Not shared with deployer accounts, operator accounts, or unrelated applications.
- Read access only to necessary config files, libraries, and artifacts.
- Write access only to designated runtime directories or application data areas.
- Permission to open network ports and reach downstream services solely as required.

Never run Tomcat as `root` on Linux or `LocalSystem`/Administrator on Windows just to avoid permission errors. If a web application suffers a code-execution vulnerability, the Tomcat process's privileges are the privileges that exploit inherits.

## 2. Distinguishing `CATALINA_HOME` and `CATALINA_BASE`

Two key environment variables separate the Tomcat installation from per-instance configuration and data:

- `CATALINA_HOME`: Tomcat installation directory holding startup scripts, libraries, and distribution files.
- `CATALINA_BASE`: configuration and runtime data directory of a single Tomcat instance, containing `conf`, `logs`, `temp`, `webapps`, `work`, and optionally `lib`.

Example layout:

```text
/opt/apache-tomcat/                 # CATALINA_HOME
├── bin/
├── lib/
├── LICENSE
└── NOTICE

/srv/tomcat/instance1/              # CATALINA_BASE
├── conf/
│   ├── server.xml
│   ├── web.xml
│   └── ...
├── logs/
├── temp/
├── webapps/
│   ├── ROOT/
│   └── orders/
└── work/
```

A single installation in `CATALINA_HOME` can be shared across multiple instances, each with its own `CATALINA_BASE`. Instances then keep isolated configs, logs, ports, and runtime data while sharing one Tomcat library version. If core libraries need independent upgrades or changes, manage separate `CATALINA_HOME` versions or deploy each instance in its own release directory.

The table below outlines typical required permissions:

| Directory | Purpose | Typical Tomcat Account Permissions |
|---|---|---|
| `CATALINA_HOME/bin` | Startup and shutdown scripts | Read and execute |
| `CATALINA_HOME/lib` | Tomcat JARs | Read-only |
| `CATALINA_BASE/conf` | Server and application config | Read-only |
| `CATALINA_BASE/logs` | Runtime logs | Read/write |
| `CATALINA_BASE/temp` | Temporary files | Read/write |
| `CATALINA_BASE/work` | Container-generated working data | Read/write |
| `CATALINA_BASE/webapps` | WARs or exploded apps | Often read-only; write needed if Tomcat unpacks WARs or auto-deploys artifacts |
| App-specific data directory | Uploads, exports, business files | Read/write strictly per app requirements |

Exact permissions depend on the deployment model. For instance, if `unpackWARs="true"`, Tomcat needs write access to `appBase` to extract WARs. If exploded application directories are pre-deployed and runtime writes are locked down, the Tomcat account may only need read access there. Design the deployment workflow clearly before assigning permissions on `webapps`.

## 3. Creating a Service Account on Linux

On Linux, create a dedicated system group and account:

```bash
sudo groupadd --system tomcat
sudo useradd --system \
  --gid tomcat \
  --home-dir /var/lib/tomcat \
  --create-home \
  --shell /usr/sbin/nologin \
  tomcat
```

Some distributions place `nologin` at `/sbin/nologin`. Check the actual path on your OS before creating the account.

Verify the account and group:

```bash
id tomcat
getent passwd tomcat
getent group tomcat
```

System accounts normally do not need a login password. If service management tooling expects a specific user or group name, use the exact created name and record it in deployment configs.

## 4. Setting Directory Permissions on Linux

Assume:

```bash
CATALINA_HOME=/opt/apache-tomcat
CATALINA_BASE=/srv/tomcat/instance1
```

### Permissions for the Tomcat Installation

The installation should belong to an administrator or software management account, while the `tomcat` group holds required read and execute access:

```bash
sudo chown -R root:tomcat "$CATALINA_HOME"
sudo find "$CATALINA_HOME" -type d -exec chmod 0750 {} +
sudo find "$CATALINA_HOME" -type f -exec chmod 0640 {} +
sudo chmod 0750 "$CATALINA_HOME"/bin/*.sh
```

Scripts in `bin` require the execute bit. If the distribution includes extra executables beyond shell scripts, preserve appropriate execute bits during installation. Do not apply a single uniform permission mode mechanically across every file type.

### Permissions for `CATALINA_BASE`

Configuration is typically administrator-managed and read-only for the Tomcat account. Runtime directories require write permissions for the service account:

```bash
sudo install -d -o root -g tomcat -m 0750 \
  "$CATALINA_BASE/conf" \
  "$CATALINA_BASE/webapps"

sudo install -d -o tomcat -g tomcat -m 0750 \
  "$CATALINA_BASE/logs" \
  "$CATALINA_BASE/temp" \
  "$CATALINA_BASE/work"
```

After copying configuration files, set appropriate read permissions:

```bash
sudo chown -R root:tomcat "$CATALINA_BASE/conf"
sudo find "$CATALINA_BASE/conf" -type d -exec chmod 0750 {} +
sudo find "$CATALINA_BASE/conf" -type f -exec chmod 0640 {} +
```

If applications are pre-deployed as exploded directories, ownership can belong to a deployment account with group read access for Tomcat. For example:

```bash
sudo chown -R deploy:tomcat "$CATALINA_BASE/webapps"
sudo find "$CATALINA_BASE/webapps" -type d -exec chmod 0750 {} +
sudo find "$CATALINA_BASE/webapps" -type f -exec chmod 0640 {} +
```

`deploy` is an example account name; substitute your actual deployment account. This configuration lets the `tomcat` group read application contents while deployers retain file management rights. If Tomcat must unpack WARs itself, intentionally grant write access to the target directory or unpack during a pre-start step.

Never run `chmod -R 777` to resolve permission errors. That gives every local user read, write, and access rights, exposing configs, keys, and application data.

## 5. Read, Write, and Execute Permissions on Linux

Basic Unix permissions consist of:

- `r` (*read*): read file contents; on directories, list entry names.
- `w` (*write*): modify file contents; on directories, create, delete, or rename entries when combined with proper access.
- `x` (*execute/search*): run executable files; on directories, traverse and access known child entries.

Permissions apply to *owner*, *group*, and *others*. Examples:

| Mode | Meaning |
|---|---|
| `0750` | Owner read/write/execute; group read/execute; others none |
| `0640` | Owner read/write; group read; others none |
| `0755` | Owner full; group and others read/execute |
| `0600` | Owner read/write only |

For directories, the `x` bit is crucial. The Tomcat account may have read permission on a file yet still fail to open it if a parent directory in the path lacks search (`x`) permission. Therefore, when encountering `Permission denied`, inspect the entire directory chain from root down to the file.

Use these commands to inspect permissions:

```bash
namei -l /srv/tomcat/instance1/conf/server.xml
stat /srv/tomcat/instance1/conf/server.xml
ls -ld /srv/tomcat/instance1/{conf,logs,temp,work,webapps}
```

Use `getfacl` when the system enforces extended ACLs beyond standard owner/group/others modes:

```bash
getfacl /srv/tomcat/instance1/logs
```

## 6. Running Tomcat Under systemd with a Dedicated Account

When Tomcat is managed by systemd, explicitly specify the service user and group. Example key lines in the unit:

```ini
[Service]
User=tomcat
Group=tomcat
UMask=0027
Environment="CATALINA_HOME=/opt/apache-tomcat"
Environment="CATALINA_BASE=/srv/tomcat/instance1"
ExecStart=/opt/apache-tomcat/bin/catalina.sh run
```

`User` and `Group` establish process identity. `UMask=0027` restricts default permissions on new files and directories created by the process, preventing access by users outside the group. With this umask, new files normally cap at `0640` and new directories at `0750`, depending on modes requested by the application.

Using `catalina.sh run` keeps the JVM in the foreground for direct supervision by systemd. The full unit still needs tuning for installation layout, shutdown handling, PIDs, logging, and host hardening policies. If enabling options such as `ProtectSystem=strict`, explicitly declare writable runtime paths, or Tomcat may fail to create logs, temporary files, or working data.

After editing the unit:

```bash
sudo systemctl daemon-reload
sudo systemctl restart tomcat
sudo systemctl status tomcat
sudo journalctl -u tomcat -n 100 --no-pager
```

Verify which account the process actually runs as rather than only reading the unit file:

```bash
ps -o user,group,pid,cmd -C java
systemctl show tomcat -p User -p Group -p UMask
```

## 7. Service Accounts and NTFS Permissions on Windows

On Windows Server, Tomcat commonly runs as a Windows Service installed by a service wrapper (such as Apache Commons Daemon/procrun). The service can run under a system account or an account specified on the service's **Log On** tab.

In production, create a dedicated local or domain account, such as `DOMAIN\svc_tomcat`, with least privilege:

- Has **Log on as a service** right.
- Not a member of `Administrators`.
- Does not need Remote Desktop or interactive local logon rights.
- Granted Read & Execute on installation and config directories.
- Granted Modify strictly on runtime directories requiring writes.

Change the service identity via the Services management console or service configuration utility. Afterward, restart the service and verify the Log On As field. Do not run `startup.bat` from an administrator terminal and assume the Windows Service has the same permissions; the service process may run under a completely different identity.

### Example Granting Permissions with `icacls`

Assume installation is at `C:\Tomcat\home`, instance data at `D:\Tomcat\instance1`, and the service runs as `DOMAIN\svc_tomcat`.

Grant Read & Execute on the installation:

```powershell
icacls "C:\Tomcat\home" /grant "DOMAIN\svc_tomcat:(OI)(CI)RX"
```

Grant read access to configuration:

```powershell
icacls "D:\Tomcat\instance1\conf" /grant "DOMAIN\svc_tomcat:(CI)(RX)" "DOMAIN\svc_tomcat:(OI)(R)"
```

Grant read access to deployed applications:

```powershell
icacls "D:\Tomcat\instance1\webapps" /grant "DOMAIN\svc_tomcat:(CI)(RX)" "DOMAIN\svc_tomcat:(OI)(R)"
```

Grant Modify on writable runtime directories:

```powershell
icacls "D:\Tomcat\instance1\logs" /grant "DOMAIN\svc_tomcat:(OI)(CI)M"
icacls "D:\Tomcat\instance1\temp" /grant "DOMAIN\svc_tomcat:(OI)(CI)M"
icacls "D:\Tomcat\instance1\work" /grant "DOMAIN\svc_tomcat:(OI)(CI)M"
```

Common flags:

| Flag | Meaning |
|---|---|
| `(OI)` | Inherit down to child files (*Object Inherit*) |
| `(CI)` | Inherit down to child directories (*Container Inherit*) |
| `RX` | Read and Execute |
| `R` | Read |
| `M` | Modify, covering read/write/edit/delete within the granted ACL scope |
| `F` | Full Control |

The examples above add permissions for the service account; they do not automatically strip pre-existing inherited permissions. Inspect current ACLs before changing them:

```powershell
icacls "D:\Tomcat\instance1"
icacls "D:\Tomcat\instance1\conf"
icacls "D:\Tomcat\instance1\logs"
```

Never grant `Everyone:Full Control` or Full Control to the service account across an entire drive. Grant Modify strictly on directories the process genuinely needs to write.

## 8. Managing WARs, `appBase`, and Application Write Permissions

Permissions on `webapps` should be decided alongside the deployment workflow:

**Pipeline- or Administrator-Controlled Deployment Model**

- Deployment account writes the WAR or application directory.
- Tomcat reads artifacts at startup.
- Tomcat account cannot modify application contents.
- Artifact updates happen within controlled deployment windows.

This model fits immutable deployments. If the app is pre-exploded, Tomcat only needs to read the app directory. If placing a WAR for Tomcat to unpack, `unpackWARs` and deployment behavior determine whether Tomcat needs write rights on `appBase`.

**Tomcat Self-Deployment Model**

When `autoDeploy` is enabled or Tomcat monitors and extracts artifacts at runtime, the process may require write access to `appBase` and related areas. Understand the risk that a compromised application process could alter artifacts or deploy rogue apps in the same Host.

For business files such as uploaded images, exported reports, or user submissions, never store them inside the WAR or exploded app directory. Configure a separate data directory—such as `/var/lib/myapp/uploads` on Linux or `D:\AppData\MyApp\uploads` on Windows—and grant minimal necessary permissions to the runtime account.

## 9. Protecting Config Files, Passwords, and Keystores

Files in `conf` may hold sensitive details such as database connections, resource passwords, keystore paths, or security settings. TLS keystores also contain private keys that must be protected.

Principles to apply:

- Keep config ownership with administrative accounts or configuration management tooling.
- Allow only the Tomcat account and authorized operations groups to read required files.
- Do not grant the Tomcat account write rights on configs unless the app explicitly needs to modify them.
- Place keystores and secret files in locations with dedicated ACLs; avoid publicly served directories or bundling inside WARs.
- Never commit passwords, private keys, or tokens to Git.
- When rotating secrets, update files, permissions, and restart/reload procedures; confirm logs do not leak secret values.

Example on Linux, if a secret file needs to be readable by group `tomcat`:

```bash
sudo chown root:tomcat /etc/tomcat/instance1/db.properties
sudo chmod 0640 /etc/tomcat/instance1/db.properties
```

For private keys or keystores, tighter permissions such as owner-only read may be needed. If the Tomcat account must read them, grant read access specifically to that account or a dedicated group; never open permissions to all users.

## 10. Working Directories and Relative Paths

Tomcat and applications may create files across different directories:

- `CATALINA_BASE/temp`: temporary file area used by Tomcat.
- `CATALINA_BASE/work`: container-generated working data, such as compiled outputs or internal caches.
- `CATALINA_BASE/logs`: Tomcat logs and application logs if configured to write here.
- Dedicated data directory: uploads, exports, or long-lived business data managed by the application.

Never assume the JVM's *current working directory* is always the script folder or project root. Under systemd or Windows Service, the working directory can differ from manual terminal runs. Use absolute paths or configure explicit data directories in the deployment environment.

Never store long-lived data inside `temp` or `work`: these directories can be wiped on startup, upgrade, or redeployment. For persistent data, use dedicated managed directories or storage services.

## 11. Testing Permissions Using the Actual Tomcat Runtime Account

A file that looks properly permissioned under an administrator account may still be inaccessible to the service account. Test under the actual runtime identity.

On Linux:

```bash
sudo -u tomcat test -r /srv/tomcat/instance1/conf/server.xml \
  && echo "config readable" \
  || echo "config NOT readable"

sudo -u tomcat test -w /srv/tomcat/instance1/logs \
  && echo "logs writable" \
  || echo "logs NOT writable"

sudo -u tomcat test -w /srv/tomcat/instance1/temp \
  && echo "temp writable" \
  || echo "temp NOT writable"

sudo -u tomcat test -w /srv/tomcat/instance1/webapps \
  && echo "webapps writable" \
  || echo "webapps NOT writable"
```

Expected results depend on deployment model: configs should be readable, logs and temp writable; `webapps` returning `NOT writable` is right when artifacts are pre-staged and Tomcat does not unpack WARs itself.

On Windows, verify the service account and ACLs:

```powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat10'" |
  Select-Object Name, StartName, State

icacls "D:\Tomcat\instance1\conf"
icacls "D:\Tomcat\instance1\logs"
icacls "D:\Tomcat\instance1\temp"
icacls "D:\Tomcat\instance1\work"
```

Replace `Tomcat10` with the actual service name. `StartName` reveals the identity the service is configured to use.

## 12. Diagnosing Common Permission Errors

| Symptom | Common Cause | Inspection Steps |
|---|---|---|
| Tomcat cannot read `server.xml` | Missing file read right or parent directory search right | Check owner/group, mode, ACLs, and full path |
| Cannot create logs | `logs` directory denies service writes or disk full | Check permissions, free disk space, and service logs |
| Cannot create temporary files | `temp` has wrong owner, wrong ACL, or read-only mount | Check `CATALINA_BASE/temp`, filesystem, and umask |
| WAR is not unpacked | Tomcat lacks write permission on `appBase` while `unpackWARs` is on | Check `appBase`, deploy settings, and deployment logs |
| App cannot read keystore | Service account lacks read rights or wrong path | Check file permissions, parent directories, and TLS config |
| Manual launch works but service fails | Two launch modes use different accounts or working directories | Compare identities, environments, working directories, and ACLs |
| App cannot save uploaded files | App writes into WAR directory or unpermissioned path | Move to dedicated data directory with least-privilege rights |

When investigating, inspect Tomcat logs and service logs first. `AccessDeniedException`, `Permission denied`, or `The system cannot find the path specified` errors normally point directly to the failing path. Never fix it by opening write rights across the whole Tomcat tree; pinpoint the exact file or directory the process needs to access.

## 13. Permissioning Checklist Before Putting Tomcat into Production

A practical workflow can follow these steps:

1. Create a dedicated service account and confirm it lacks admin privileges.
2. Assign `CATALINA_HOME` for the installation and separate `CATALINA_BASE` per instance.
3. Grant read/execute rights on the installation, and read rights on configs and applications.
4. Grant write rights on `logs`, `temp`, `work`, and approved app data directories.
5. Decide whether Tomcat unpacks WARs or auto-deploys artifacts to determine `webapps` rights.
6. Protect secrets, keystores, and config files holding sensitive data.
7. Configure systemd or Windows Service to run under the right account.
8. Verify permissions as the actual service account, start Tomcat, and test required read/write actions.
9. Monitor logs, disk space, and ACL changes after every upgrade.

A well-designed setup lets Tomcat read what it needs to execute, write strictly to designated runtime areas, and operate without administrative privileges. Separating operational, deployment, and runtime accounts makes upgrades, audits, and incident response safer and more predictable.
