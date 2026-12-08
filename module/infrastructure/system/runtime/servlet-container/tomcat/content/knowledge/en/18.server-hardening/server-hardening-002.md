# Permissions on conf, webapps, logs, temp, and work

An Apache Tomcat server with proper HTTPS and authentication can still be severely compromised if the account running the server is allowed to edit `server.xml`, replace WARs, or write JSPs into the application directory. Conversely, locking every directory to read-only can prevent Tomcat from starting, writing logs, compiling JSPs, or handling file uploads. Protecting the filesystem is therefore a problem of **granting the right permissions for each data type and each actor**, rather than picking a single `chmod` number and applying it to everything.

The `conf`, `webapps`, `logs`, `temp`, and `work` directories have distinct roles: configuration, executable code, logs, temporary files, and scratch/cache. This lesson explains trust boundaries, owner/group policies, POSIX permissions and Windows NTFS ACLs, coordination with `CATALINA_HOME`/`CATALINA_BASE`, `autoDeploy`, `unpackWARs`, systemd sandboxing, immutable deployment workflows, and troubleshooting permission errors in production.

The examples target Apache Tomcat 11, though many principles apply to Tomcat 9/10.1. In Tomcat 11, configuration support for the Java Security Manager has been removed; application isolation must rely on process identity, OS mechanisms, containers/VMs, and suitable deployment architecture.

## 1. Why partition permissions by directory?

Suppose a Servlet has an arbitrary file write vulnerability. The service account's permissions determine the extent of the damage:

| Written area | Possible consequences |
|---|---|
| `conf` | Modify Connectors, Realms, policies; alter configuration on restart; leak secrets |
| `webapps` | Add WARs/JSPs, replace classes/JARs, or alter application code |
| `logs` | Delete/alter logs, cover tracks, fill the disk |
| `temp` | Create large files, expose uploaded data, or cause exhaustion |
| `work` | Corrupt cache/JSP compilation, write generated data, or fill the disk |

The hardening goal is: if an application is exploited, the Tomcat process **must not modify running configurations or software**, unless the deployment policy intentionally requires that permission. Places that must remain writable still need quotas, monitoring, and restricted read permissions.

~~~mermaid
flowchart TD
    D["Admin / CI deployer"] -->|"Writes on release"| S["conf + webapps"]
    T["Tomcat service account"] -->|"Read-only"| S
    T -->|"Runtime write"| L["logs"]
    T -->|"Runtime write"| P["temp"]
    T -->|"Runtime write"| W["work"]
    U["HTTP request"] --> A["Web application"]
    A -->|"Executes with Tomcat permissions"| T
    S -.-> Z["Restricts config/code changes if app is compromised"]
~~~

The diagram depicts an **immutable deployment** model. If Tomcat receives WARs via Manager, `autoDeploy=true`, or unpacks WARs itself with `unpackWARs=true`, it may need write permission on `webapps`. In that case, choose a different permission design rather than creating contradictory settings.

### Two types of permissions to distinguish

**Filesystem permissions** (Linux UID/GID/mode/ACL, Windows NTFS ACL) determine whether a process can read/write a file or directory. **HTTP permissions** (Servlet authentication, authorization, roles, security constraints) determine whether a client request can access an endpoint. They complement, rather than replace, each other.

The `WEB-INF` path cannot be accessed directly by clients over HTTP, yet it can still be modified via a file write vulnerability if the Tomcat UID has write permission. Conversely, a securely chmodded `server.xml` does not automatically protect an administrative endpoint if the application has an authorization bug.

## 2. CATALINA_HOME and CATALINA_BASE

Tomcat uses:

- `CATALINA_HOME`: installation directory for Tomcat binaries, scripts, and JARs.
- `CATALINA_BASE`: configuration and data directory for a running instance.

By default both variables may point to the same location. In production, consider separating them so binaries can be upgraded independently of application configuration.

~~~text
/opt/tomcat-11/                 # CATALINA_HOME
├── bin/
└── lib/

/srv/tomcat/instance-a/         # CATALINA_BASE
├── conf/
├── webapps/
├── logs/
├── temp/
└── work/
~~~

These are examples, not mandatory paths. `Host.appBase` may differ from `webapps`; `Host.workDir`/`Context.workDir` may relocate scratch storage; `java.io.tmpdir` and logging handlers may point outside `BASE`. Identify the instance's **effective paths** before changing owners/modes.

### Checking service identity and base directory

On Linux with systemd:

~~~bash
sudo systemctl cat tomcat
sudo systemctl show tomcat -p User -p Group -p Environment
~~~

The service name `tomcat` is illustrative; it may be `tomcat11` or an instance-specific name. `EnvironmentFile`, startup scripts, and systemd drop-ins can also alter variables at runtime, so do not rely solely on a single `Environment=` line.

On Windows:

~~~powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat11'" |
    Select-Object Name, StartName, PathName
~~~

Check `StartName` before evaluating NTFS ACLs: the service may run as a local account, domain account, or virtual service account distinct from the logged-in user.

## 3. Permission matrix under the immutable model

In a Tomcat instance that only reads applications and does not self-deploy:

| Location | Tomcat read | Tomcat write | Owner to consider | Risk if write is too broad |
|---|---|---|---|---|
| `HOME/bin` and `HOME/lib` | Yes | No | Admin/root | Modifying scripts or runtime JARs |
| `BASE/conf` | Yes | No | Admin/root; service group reads | Altering policies, leaking credentials |
| `BASE/webapps` | Yes | No if immutable deploy | Admin/deployer | Adding WARs/JSPs, code execution |
| `BASE/logs` | Depends on handler | Yes | Tomcat account | Altering logs, leaking data, filling disk |
| `BASE/temp` | Yes | Yes | Tomcat account | Sensitive temporary/uploaded data |
| `BASE/work` | Yes | Yes | Tomcat account | Jasper/JSP scratch and generated classes |
| External persistent storage | Per application | Per application | Dedicated identity | Loss or exposure of business data |

No single set of modes fits every system. In particular, **do not grant write permission on `webapps` unless truly needed**, yet do not lock it read-only while still expecting Tomcat Manager to upload WARs or `unpackWARs` to create directories.

Every accessed path needs execute/traverse permission on parent directories. A config file with `0640` still cannot be read if `/srv/tomcat` or `instance-a` does not let the service group traverse.

## 4. Service account and permission boundaries

Do not run Tomcat as `root`/Administrator to work around low-port or permission errors. Create or use a dedicated least-privilege service account; if ports 80/443 are needed, consider a reverse proxy, limited socket/capability grants, or another architecture rather than running the entire JVM with root privileges.

A common Linux policy:

~~~text
Runtime UID: tomcat
Runtime GID: tomcat
conf/ owner: root, group: tomcat (read/traverse, no write)
webapps/ owner: root or deployer, group: tomcat (read/traverse)
logs/ owner: tomcat
temp/ owner: tomcat
work/ owner: tomcat
~~~

The service account should not have sudo privileges, modify systemd units, replace the JDK/JRE, install packages, write to `CATALINA_HOME/bin`, or log in via remote SSH. If another application runs under the same UID, file permissions alone do not create isolation: processes sharing a UID can access resources permitted to that UID.

**Tomcat 11 no longer includes Java Security Manager configuration support** as before. To isolate applications with different trust levels, prefer separate instances/UIDs/containers/VMs rather than relying solely on Context paths or webapp classloaders.

## 5. conf: read-only for runtime

The `conf` directory typically contains:

- `server.xml`: Connectors, Realms, Engine/Host/Context, JNDI resources.
- `web.xml`: default Servlet/filters and related policies.
- `context.xml` and Context descriptors under `conf/Catalina/localhost/`.
- `logging.properties`: JULI configuration.
- `tomcat-users.xml` if using UserDatabase/Realm.
- Files referencing keystores, certificates, credentials, or internal integrations.

**Configuration is Tomcat's source of trust**, not application data written at runtime. The service needs to read it but generally should not be allowed to modify it. `tomcat-users.xml`, backup files, and files containing connection credentials require the same protection level as the main configuration files.

Suggested modes in the immutable model:

| Component | Owner/group | Sample mode |
|---|---|---|
| `conf/` and subdirectories | `root:tomcat` | `0750` |
| `server.xml`, `web.xml`, `logging.properties` | `root:tomcat` | `0640` |
| Dedicated secret files | Admin and narrowest group | `0640` or stricter |
| `conf/*.bak`, backup copies | Separate backup store | Not world-readable |

`0750` for a directory means the owner has full rights, the group can list/traverse, and others have no permissions. `0640` for a file means the owner can read/write and the group can read only. These modes are only a **baseline**; add ACLs or specific policies if files have higher confidentiality requirements.

### Keystores and private keys

Private keys used for TLS can be stored in secret mounts or dedicated directories, not necessarily inside `conf`. The service must be able to read **only the required keys** and parent paths, without opening read access to all secrets.

- Do not store passwords/keystores inside WARs or public repositories.
- Only operational accounts may replace files and rotate secrets.
- Grant read-only access to the service, limiting modify/rename ability.
- Check owner/group of symlinks and real targets when using secret mounts.
- Assess the restart/TLS-reload impact of the active Connector.

Do not use `chmod 644` on a private key just so Tomcat can read it. If you encounter `Permission denied`, identify the exact UID/GID and grant minimal permissions.

## 6. webapps: two deployment strategies that cannot be mixed

`webapps` is commonly `Host.appBase`. Applications are packaged as WARs or exploded directories. If the process has write permission here, a vulnerability in a webapp could add malicious JSPs/WARs or replace classes/JARs.

### A. Immutable deployment: Tomcat read-only

CI/deployer builds and verifies the artifact, deploys during a controlled window, and runs Tomcat under a read-only account. Example Host:

~~~xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="false"
      unpackWARs="false" />
~~~

This example fits **pre-prepared exploded directories** or compressed WARs served by Tomcat without self-unpacking. In that case, Tomcat does not need write permission on `webapps`. `autoDeploy=false` means replacing files while the JVM runs will not be continuously scanned; there must be a separate release/restart or deployment mechanism.

If choosing exploded directories, avoid leaving a WAR with the same base name in `appBase` uncontrollably. If choosing compressed WARs with `unpackWARs=false`, test the impact on JAR scanning and frameworks that require file-backed resources.

### B. Runtime deployment: Tomcat has write access to appBase

Example Host:

~~~xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="true"
      unpackWARs="true" />
~~~

If Tomcat unpacks `shop.war` into `webapps/shop/`, **it must have permission to create files/directories at that location**. Tomcat Manager and runtime deployment features may also need write access to `webapps`. You cannot expect both: locking `webapps` strictly read-only while still deploying/unpacking into it automatically.

When using approach B, mitigate risk by protecting Tomcat Manager, restricting source IPs, requiring strong credentials, auditing deployments, trusting only approved artifacts, separating applications across trust domains, and avoiding write grants on `conf`/`bin`/`lib`.

### Do not store user data in webapps

Do not store invoices, uploaded images, durable caches, or long-lived session state in `webapps/shop/uploads`. When a WAR is updated, Tomcat may delete/recreate the exploded directory. Business data should live in object storage, a database, or a dedicated volume with appropriate quotas, backups, and identity controls.

## 7. logs: writable but not public-read

`logs` typically contains JULI logs, Catalina, localhost, and access logs, depending on configuration. Logs can record IPs, URIs, users, session metadata, exceptions, and internal table/host names; a buggy application might also log tokens or user data.

Starting point on Linux:

~~~text
logs/              tomcat:tomcat  0700 or 0750
logs/*.log         tomcat:tomcat  0600 or 0640
~~~

Grant read access to log collector/ops groups only when genuinely required; do not grant write access just because a collector needs to read. If the log collector runs under a different UID, use a dedicated group or explicit ACL.

### Rotation, retention, and integrity

- Log files after rotation must have proper owner/group/mode, not become world-readable.
- Coordinate JULI/AccessLogValve rotation properly with external logrotate tools.
- Do not use `copytruncate` without evaluating potential log loss during copy/truncate.
- Cap capacity, retention, and store backups where equivalent permissions apply.
- Ship logs centrally or store remotely in immutable storage if tamper-evident records are required.

Logs writable by Tomcat **cannot be tamper-proof against a compromised Tomcat process itself**. Filesystem DAC is insufficient to guarantee tamper-proof logs; use an independent/append-only log pipeline or remote collection.

A common mistake: the initial log file is created when an admin runs Tomcat as root, after which the service account cannot append. Check and fix the owner of the **specific file** or rotation policy rather than opening all of `logs` to `0777`.

## 8. temp: temporary files can hold sensitive data

`CATALINA_BASE/temp` is usually the instance's default temporary directory, though applications/JVM may use another path via `java.io.tmpdir`. Sources of temporary data include:

- Multipart file uploads.
- Files created by libraries via Java temporary-file APIs.
- Resource copies when using mechanisms like `antiResourceLocking`.
- Intermediate data for reports, exports, or media processing.

Reference policy:

~~~text
temp/    tomcat:tomcat    0700
~~~

Permission `0700` prevents other OS users from browsing and reading temporary files. If multiple WARs run under the same UID, `0700` does not isolate between WARs; separate processes/UIDs/containers are needed if data belongs to different trust domains.

### Size limits and cleanup

- Configure request/file upload limits and temporary storage capacity.
- Use secure temp-file creation APIs with unpredictable names; never concatenate paths from untrusted input.
- Delete files on success, failure, cancelled requests, or TTL expiration.
- Monitor quotas, bytes/inodes, and stale file counts.
- Do not periodically delete `temp` recursively while the process is using it without verification.

A shared `/tmp` directory with sticky bit `1777` does not replace Tomcat's dedicated temp area. The sticky bit restricts deleting others' files in the directory, but does not prevent all cases of reading mis-moded files or race/symlink attacks.

## 9. work: JSP compiler and scratch directory

Tomcat uses `work` as a Context workspace. Jasper can translate JSPs into Java code and compile them into classes, for example:

~~~text
$CATALINA_BASE/work/
└── Catalina/
    └── localhost/
        └── shop/
            └── org/apache/jsp/
                ├── index_jsp.java
                └── index_jsp.class
~~~

`jakarta.servlet.context.tempdir` is the ServletContext attribute holding the scratch directory; `Host.workDir` and `Context.workDir` can change its location. Normally, runtime requires read and write access:

~~~text
work/    tomcat:tomcat    0700 or equivalent permissions
~~~

If `work` is locked read-only while Jasper still compiles JSPs, the first request may hit `JasperException`, `FileNotFoundException`, or `Permission denied`. If JSPs are precompiled and you want to lock down `work`, test **every** other runtime write path before reducing permissions.

### work is not for durable data

Java/class files generated by Jasper are derived caches/artifacts that can be regenerated. Do not store session state, long-term uploads, or business data requiring backups here. Do not delete `work` while the application is live just because JSP responses look stale; verify caching, deployment, and proper cleanup procedures first.

## 10. Permissions on parent directories and real paths

File mode does not tell the whole policy. If `conf/server.xml` is `0640` and the group has read permission, yet a parent directory denies execute/traverse, Tomcat still cannot read it. Conversely, an owner of a directory with write permission can rename/delete a file inside even if the file's mode is read-only.

On Linux:

~~~bash
namei -l /srv/tomcat/instance-a/conf/server.xml
stat -c '%A %U:%G %n' /srv/tomcat/instance-a/conf/server.xml
getfacl /srv/tomcat/instance-a/conf
~~~

`getfacl` is useful when extended ACLs exist; `ls -l`/`stat` do not always show every user/group granted permissions.

Paths may be symlinks, bind mounts, or secret mounts. Inspect targets, filesystems, SELinux/AppArmor policies, and all parent directories. Do not arbitrarily enable mechanisms allowing web applications to follow symlinks outside `docBase` just to fix a file-not-found error.

## 11. Illustrative Linux permission configuration

This section describes only the **immutable deployment model** with these assumptions:

~~~text
CATALINA_HOME=/opt/tomcat-11
CATALINA_BASE=/srv/tomcat/instance-a
Service user/group=tomcat:tomcat
conf/webapps: owned by root, read-only for Tomcat
logs/temp/work: owned by Tomcat, writable
Deployment: managed separately, requires no write access to appBase
~~~

The commands below are learning examples; **do not run them wholesale in production**. First verify paths, service account, symlinks/mounts, WAR deployment behavior, and actual file write requirements. In particular, if Tomcat uses `unpackWARs=true` and needs to unpack WARs itself, setting `webapps` read-only can break deployment.

### Step 1: Inventory and back up baseline

~~~bash
id tomcat
stat -c '%A %U:%G %n' /srv/tomcat/instance-a
stat -c '%A %U:%G %n' /srv/tomcat/instance-a/conf
stat -c '%A %U:%G %n' /srv/tomcat/instance-a/webapps
stat -c '%A %U:%G %n' /srv/tomcat/instance-a/logs
stat -c '%A %U:%G %n' /srv/tomcat/instance-a/temp
stat -c '%A %U:%G %n' /srv/tomcat/instance-a/work
~~~

On systems using extended ACLs, you can save a snapshot with `getfacl` through an approved configuration procedure. Check permissions on `/srv`, `/srv/tomcat`, and `instance-a` before evaluating child files.

### Step 2: Grant read-only runtime access on conf and webapps

~~~bash
# APPLY ONLY after verifying paths and deployment mode.
sudo chown -R root:tomcat /srv/tomcat/instance-a/conf
sudo chown -R root:tomcat /srv/tomcat/instance-a/webapps

# Directories need traverse (x); regular files normally do not need executable bit.
sudo find /srv/tomcat/instance-a/conf -type d -exec chmod 0750 {} +
sudo find /srv/tomcat/instance-a/conf -type f -exec chmod 0640 {} +
sudo find /srv/tomcat/instance-a/webapps -type d -exec chmod 0750 {} +
sudo find /srv/tomcat/instance-a/webapps -type f -exec chmod 0640 {} +
~~~

These `find` commands do not intentionally follow symlinks. For bind mounts, hard links, files with special ACLs, or native executables needed by the app, evaluate exceptions before applying. Do not run `chmod -R 0750` across the entire tree to avoid adding the executable bit to files that do not need it.

`chown -R` should also not be applied to a `webapps` area shared with another deployment system without coordination. Unintended ownership changes can break release pipelines or prevent rollbacks from writing artifacts.

### Step 3: Grant write access to exactly the three runtime directories

~~~bash
sudo install -d -o tomcat -g tomcat -m 0700 \
    /srv/tomcat/instance-a/logs \
    /srv/tomcat/instance-a/temp \
    /srv/tomcat/instance-a/work
~~~

`install -d` creates or sets the owner/mode of the target directories; **it does not automatically adjust the owner of all existing child files**. If a log file was created during a previous run as root, inspect and fix the specific file/rotation policy rather than running `chown -R` blindly on all data outside the reviewed scope.

Ensure parent directory `instance-a` lets the service UID/GID traverse. A `0700` directory owned by `tomcat` inside a `0750` parent owned by `root:tomcat` is a valid layout if higher parent levels also permit traversal.

### Step 4: Verify using the service account itself

~~~bash
# Must succeed: reading configuration.
sudo -u tomcat test -r /srv/tomcat/instance-a/conf/server.xml
echo "conf readable exit code: $?"

# Must fail under immutable model: writing conf/webapps.
sudo -u tomcat test -w /srv/tomcat/instance-a/conf
echo "conf writable exit code (expect nonzero): $?"

sudo -u tomcat test -w /srv/tomcat/instance-a/webapps
echo "webapps writable exit code (expect nonzero): $?"

# Must succeed: writing runtime areas.
sudo -u tomcat test -w /srv/tomcat/instance-a/logs
echo "logs writable exit code: $?"

sudo -u tomcat test -w /srv/tomcat/instance-a/temp
echo "temp writable exit code: $?"

sudo -u tomcat test -w /srv/tomcat/instance-a/work
echo "work writable exit code: $?"
~~~

With `test`, exit code `0` means the condition is true; non-zero means false. Under the chosen model, `conf`/`webapps` must be **not writable**, while `logs`/`temp`/`work` must be writable.

This only tests UID permissions outside the service process. When using systemd sandboxing, SELinux/AppArmor, or container mount namespaces, results under `sudo -u` may differ from Tomcat's effective permissions. Continue testing inside the actual service environment.

### Step 5: Smoke test real behaviors

- Tomcat starts and reads `server.xml`/`logging.properties`.
- WARs or exploded applications deploy from the prepared source.
- JSPs compile when needed without write errors in `work`.
- JULI and `AccessLogValve` create new logs and rotation works.
- Multipart uploads and temporary files are created and deleted properly.
- If Tomcat terminates TLS itself, keystores/private keys are read successfully.
- The service cannot modify `conf`/`webapps` when forbidden by the immutable policy.

Do not conclude hardening is complete merely because `stat` displays the desired modes.

## 12. umask: permissions for newly created files

`chmod` alters existing permissions; **umask** governs which permission bits are masked off when a process creates future files/directories.

| umask | File created from base mode 0666 | Directory created from base mode 0777 |
|---|---|---|
| `0022` | `0644` | `0755` |
| `0027` | `0640` | `0750` |
| `0077` | `0600` | `0700` |

Tomcat 11 security documentation notes that the Unix `.tar.gz` distribution defaults to umask `0027` so files such as logs and unpacked WARs are not world-readable. The documentation also describes an ASF-specific operational model using umask `0007`. **Do not infer the effective umask of every system solely from general guides**: OS packages, systemd units, container entrypoints, or custom startup scripts may set a different value.

Example with systemd:

~~~ini
[Service]
UMask=0027
~~~

This setting must reside in the real service's unit/override, not merely be typed as `umask 0027` in an administrator's terminal. `UMask` does not change owners/modes of previously created files, nor does it replace NTFS ACLs or Linux ACLs.

If log collectors do not need group-read, `0077` may be considered; however, test log collection and any backup/rotation procedures that rely on group permissions.

## 13. Additional hardening with systemd and containers

Filesystem owner/mode is the baseline layer. With systemd, process-level sandboxing can be added to prevent writing to unapproved locations even if Unix modes are accidentally too broad.

**Reference snippet** example, not a complete service unit:

~~~ini
[Service]
User=tomcat
Group=tomcat
UMask=0027
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/srv/tomcat/instance-a/logs
ReadWritePaths=/srv/tomcat/instance-a/temp
ReadWritePaths=/srv/tomcat/instance-a/work
~~~

Meaning:

- `ProtectSystem=strict` mounts most of the filesystem read-only inside the service's mount namespace.
- `ReadWritePaths` lists areas **permitted** to be written inside the sandbox; it does not grant permissions if ACLs/modes still deny them.
- `NoNewPrivileges=true` restricts privilege escalation via exec.
- `ProtectHome=true` restricts certain home paths; test if keystores, JDK, or app data live there.
- `PrivateTmp=true` creates dedicated `/tmp`/`/var/tmp` areas for the service; it does not automatically protect `CATALINA_BASE/temp` if the JVM uses that path.

If the service uses `autoDeploy`/`unpackWARs` or Manager WAR uploads, the example sandbox will likely **block the deployment workflow itself** because `webapps` is not in `ReadWritePaths`. Choose the architecture before applying the sandbox; do not open all of `/srv` just to make errors go away.

A production unit also requires `ExecStart`, `ExecStop`, Java environment, `WorkingDirectory`, PID/runtime directories, logging, networking, and other resources. Paths for JFR, heap dumps, JMX agents, instrumentation, or app caches must also be verified.

### If Tomcat runs in containers/Kubernetes

Corresponding principles:

- Run as a non-root UID/GID.
- Keep image layers and deployed code read-only whenever possible.
- Mount writable volumes/tmpfs only for `logs`/`temp`/`work` and required durable data.
- Mount secrets read-only with an appropriate identity.
- Use quotas/`sizeLimit` for temporary data volumes if supported by the platform.
- Test `readOnlyRootFilesystem` with Jasper, file uploads, and `java.io.tmpdir`.
- Restrict container privileges; do not mount the Docker socket or host filesystems unnecessarily.

If logs go straight to stdout/stderr, separate log files per handler may not be needed; still verify that JULI/the application does not attempt to write files into a read-only directory.

## 14. Windows: managing via NTFS ACLs

Windows does not use `chmod 0750`. Access is controlled by NTFS ACLs and the identity the service actually runs under.

Some Tomcat services run under:

- A dedicated local or domain account.
- Built-in `LocalService`/`NetworkService` as configured.
- A virtual service account if properly configured.

Do not assume a service named `Tomcat11` necessarily uses `NT SERVICE\Tomcat11`; check `StartName` first.

| Directory | Runtime permissions under immutable model | Admin/deployer permissions |
|---|---|---|
| `conf` | Read / Read & Execute | Modify or Full Control per policy |
| `webapps` | Read / Read & Execute | Modify |
| `logs` | Modify | Read/audit/rotation |
| `temp` | Modify | Cleanup management |
| `work` | Modify | Cleanup management |

Inspection:

~~~powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat11'" |
    Select-Object Name, StartName

Get-Acl 'C:\Tomcat\instance-a\conf' | Format-List
icacls 'C:\Tomcat\instance-a\webapps'
icacls 'C:\Tomcat\instance-a\logs'
icacls 'C:\Tomcat\instance-a\temp'
icacls 'C:\Tomcat\instance-a\work'
~~~

Before using `icacls /grant` or `/remove`, inspect ACL inheritance, `SYSTEM`, backup accounts, admins, and the service identity. **Do not run `icacls /reset` or `/inheritance:r` across an entire tree without a snapshot and recovery plan**, as it can strip permissions from the service or administrators.

If Tomcat runs as a Windows service, test business operations under the service account itself; succeeding from an Administrator PowerShell session does not prove the service account has sufficient permissions.

## 15. When Unix mode bits look right yet Permission denied occurs

Several other mechanisms can determine the outcome:

| Layer | Example issue | How to verify |
|---|---|---|
| Parent directory | File readable, parent lacks execute | `namei -l` |
| Linux ACL | A user/group is denied or effective ACL differs | `getfacl` |
| SELinux | Label or policy blocks Tomcat read/write | Audit log, `getenforce`, `ls -Z` |
| AppArmor | Profile denies a path | Kernel/audit logs and profile |
| systemd sandbox | `ProtectSystem` or `ReadWritePaths` blocks | Effective unit/override, journal |
| Container mount | Volume read-only or wrong UID/GID mapping | Mount config, `securityContext` |
| Filesystem | Read-only remount, quota, out of inodes | `mount`, `df -h`, `df -i` |
| Log rotation | New file owned by root, different mode | File owner, logrotate, JULI |
| Symlink | Target lies outside allowed path | `readlink`, `namei`, target ACL |

Do not disable SELinux/AppArmor system-wide to fix a single error. Inspect audit logs and adjust labels/policies via supported, approved configurations.

### Tomcat symptom table

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Startup fails reading `server.xml` | `conf` or parent not readable/traversable | Check identity and `namei` |
| TLS Connector fails to start | Keystore/private key unreadable | Check exact file, owner, and secret mount |
| Cannot create JULI log | `logs` not writable or old file root-owned | Check log destination and file mode |
| WAR not unpacked | `webapps` read-only when `unpackWARs=true` | Choose deploy mode or grant controlled permissions |
| Manager WAR upload fails | `appBase` locked or service lacks permission | Verify Manager mode and `webapps` |
| JSP compile error | `workDir`/`scratchdir` not writable | Check Jasper stack trace and work path |
| File upload fails | `temp`/`java.io.tmpdir` not writable or full | Check quotas, limits, and temp path |
| Works as admin, fails as service | Different UID/GID/ACL/systemd sandbox | Confirm service identity |
| Log collector loses logs after rotation | New file has unsuitable group/mode | Fix rotation/umask/ACL |
| Container fails to start with read-only rootfs | Writable runtime paths not mounted | Add volumes where needed |
| Disk full or out of inodes | Unbounded growth in logs/temp/work | Retention, quotas, safe cleanup |

### Ordered troubleshooting procedure

1. Record the failing operation: read, create, write, rename, delete, execute, or traverse.
2. Identify the exact path from the stack trace/log rather than guessing from default directory names.
3. Identify the UID/GID/service account, `CATALINA_BASE`, and actual mounts.
4. Check owner/mode/ACLs on both the file and all parent directories.
5. Check SELinux/AppArmor policies, systemd sandboxing, or container mounts.
6. Check disk space, inodes, quotas, and read-only filesystem status.
7. Apply the **smallest-scope** fix possible; do not open permissions on the entire instance.
8. Run smoke tests and negative permission tests after the change.

Example:

~~~bash
sudo journalctl -u tomcat --since '1 hour ago'
namei -l /srv/tomcat/instance-a/work/Catalina/localhost
df -h /srv/tomcat/instance-a
df -i /srv/tomcat/instance-a
~~~

`journalctl` and `namei` may require administrative privileges or may be unavailable on some distributions. Substitute equivalent tools when needed.

## 16. Two particularly dangerous anti-patterns

### Anti-pattern 1: chmod 777 on all of Tomcat

~~~bash
# DO NOT RUN: any user can modify configuration and application code.
chmod -R 777 /srv/tomcat/instance-a
~~~

This erases the boundary between immutable config/code and runtime scratch, and can enable other users to modify WARs or admin-level content.

### Anti-pattern 2: letting Tomcat own all configs and binaries

~~~bash
# DO NOT RUN: the application account can alter the Tomcat software itself.
chown -R tomcat:tomcat /opt/tomcat-11 /srv/tomcat/instance-a
~~~

After this operation, a file-write bug in the application can escalate into much broader code and configuration tampering. If a system is already in this state, restore each subtree against a backed-up and tested baseline rather than applying another chmod command to mask the problem.

## 17. Auditing and drift detection

A sound permission policy needs post-deployment monitoring:

- Unusual owner/group/mode/ACL changes on `conf`/`webapps`.
- Changes to checksums of `server.xml`, Context descriptors, and WAR artifacts outside the pipeline.
- Unexpected new JSP/WAR/JAR files in `webapps`.
- A new symlink/mount pointing outside expected areas.
- Stale files or sudden disk growth in `temp`/`work`.
- Logs stopping, disappearing, rotating incorrectly, or changing ownership to another user.
- Service account added to privileged groups or running as root.
- Changes to systemd sandbox/SELinux/AppArmor/container mounts.

Example finding world-writable files/directories within a specified filesystem:

~~~bash
sudo find /srv/tomcat/instance-a -xdev -perm -0002 -print
~~~

Example quick check of owner/mode:

~~~bash
stat -c '%a %U:%G %n' /srv/tomcat/instance-a/conf
stat -c '%a %U:%G %n' /srv/tomcat/instance-a/webapps
stat -c '%a %U:%G %n' /srv/tomcat/instance-a/logs
stat -c '%a %U:%G %n' /srv/tomcat/instance-a/temp
stat -c '%a %U:%G %n' /srv/tomcat/instance-a/work
~~~

For `logs/temp/work`, new files are normal behavior; distinguish legitimate growth from anomalies using baselines, retention, and metrics. For `conf/webapps` under the immutable model, changes outside deployment windows require investigation.

## 18. Permission rollout procedure in production

Suggested rollback-capable rollout steps:

1. **Inventory:** record Tomcat version, `CATALINA_HOME`/`BASE`, `Host.appBase`, `workDir`, `tempdir`, and log destinations.
2. **Identity:** confirm the account running the process; do not infer from directory names or the logged-in account.
3. **Deployment mode:** explicitly choose immutable, `autoDeploy`, Manager upload, and WAR unpacking policies.
4. **Data classification:** classify config/code, writable runtime, secrets, and durable data.
5. **Baseline:** save owner/mode/ACLs, mount labels, systemd settings, and artifact checksums.
6. **Staging:** apply the new policy in a production-equivalent environment.
7. **Positive tests:** startup, app deployment, HTTPS, JSP, logging, upload, and cleanup all succeed.
8. **Negative tests:** the Tomcat account cannot write to `conf`/`webapps` where disallowed by design.
9. **Rollback check:** test restoring previous permissions and artifacts if the service fails.
10. **Progressive rollout:** drain one node from the load balancer, apply changes, health check, and return it to service.
11. **Monitor:** journal, access logs, permission denials, disk usage, and deployment drift.
12. **Handover:** document in runbooks who may write to each directory, how logs rotate, and how secrets are managed.

Hardening is only meaningful when **the server still functions properly and cannot write outside approved boundaries**.

## 19. Five-directory permission hardening checklist

- [ ] Tomcat does not run under root/Administrator; uses a dedicated service identity.
- [ ] `CATALINA_HOME`, `CATALINA_BASE`, and effective `appBase` paths are correctly identified.
- [ ] `CATALINA_HOME/bin` and `lib` cannot be modified at runtime.
- [ ] `conf` is read-only at runtime; passwords, keystores, and backups have restricted access.
- [ ] `webapps` is read-only when immutable deployment is chosen.
- [ ] If `autoDeploy`/`unpackWARs`/Manager are used, reasons are documented and permissions minimized to what is necessary.
- [ ] `logs` is writable, not world-readable, and has suitable retention/rotation.
- [ ] Log collector has required read access without write access to logs.
- [ ] `temp` is private, with upload size limits, quotas, and cleanup.
- [ ] `work` is writable when Jasper/JSP or Context scratch requires it.
- [ ] Durable business data resides outside `webapps/temp/work`.
- [ ] Parent directories, symlink targets, and bind mounts are verified.
- [ ] Umask of the **actual process** is verified, not just in an admin terminal.
- [ ] systemd sandbox/SELinux/AppArmor/container policies do not grant unintended privileges.
- [ ] Windows NTFS ACLs are checked against the actual `StartName` and inheritance.
- [ ] `chmod 777` or `chown -R tomcat` is not applied across the entire instance/binaries.
- [ ] Startup, JSP compile, TLS certificate read, log rotation, upload, and rollback have been tested.
- [ ] Owner/mode/ACL baseline and file-change monitoring on `conf`/`webapps` are in place.
- [ ] Applications across different trust boundaries use separate processes/UIDs/instances when needed.

## Conclusion

Protecting Tomcat's filesystem starts by separating **deployed configuration and code** from **runtime-generated data**. `conf` and `webapps` should be read-only for Tomcat under an immutable deployment model; `logs`, `temp`, and `work` typically require write access while restricting readers, enforcing quotas, retention, and cleanup. The Tomcat account needs the fewest privileges possible, not root.

No single `chmod` command fits every environment. `autoDeploy` and `unpackWARs` may need write access to `webapps`; read-only systemd/container setups can block `temp`/`work` paths that genuinely need writes; Windows uses ACLs rather than POSIX modes. A sound policy is one grounded in the specific topology, tested across application paths, and backed by rollback and drift monitoring.

## References

- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Introduction: CATALINA_HOME and CATALINA_BASE](https://tomcat.apache.org/tomcat-11.0-doc/introduction.html)
- [Apache Tomcat 11 — Host Container Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Context Container Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Web Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — Logging](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Manager App How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Windows Service How-To](https://tomcat.apache.org/tomcat-11.0-doc/windows-service-howto.html)
- [Apache Tomcat — Migration Guide: Tomcat 11](https://tomcat.apache.org/migration-11.0.html)
