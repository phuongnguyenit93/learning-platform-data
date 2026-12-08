# File Permissions and Access Errors During Deployment

Tomcat requires read access to configurations and applications, while also requiring write access to certain runtime directories to start up, deploy, and serve requests. If the account running Tomcat cannot read a WAR, cannot traverse parent directories, cannot create `work` or `temp` directories, or cannot write logs, applications may fail to deploy or the instance may start incompletely.

When investigating access errors, distinguish the artifact deployment account from the account running Tomcat. A CI/CD account or administrator may need write access to `webapps` to copy WARs; the runtime account typically only needs read access to artifacts and write access to directories that Tomcat or the application actually uses. Granting overly broad permissions like `777` or running Tomcat as `root` masks configuration errors and increases the blast radius if the application is exploited.

## 1. What types of files does Tomcat access?

A Tomcat instance typically has the following key directories under `CATALINA_BASE`:

```text
CATALINA_BASE/
├── bin/        # instance-specific scripts or tools if present
├── conf/       # server.xml, context.xml, logging.properties...
├── lib/        # instance-level libraries if used
├── logs/       # Tomcat logs and access logs
├── temp/       # JVM/container temporary files
├── webapps/    # WARs and unpacked applications
└── work/       # working data generated while running applications
```

Tomcat and applications have different access needs:

| Path / resource | Permissions typically needed for runtime account | Reason |
|---|---|---|
| `conf/` and config files | Read; write only when operational workflows require runtime modification | Tomcat reads config at startup or deploy |
| `lib/` | Read and traverse directories | JVM/Tomcat loads instance-level libraries |
| `webapps/*.war` | Read and traverse parent directories | Tomcat reads archive to deploy application |
| Unpacked application directory | Read and traverse directories; write only when the app genuinely needs to | Tomcat/app reads classes, resources, and static content |
| `work/` | Write, read, and create subdirectories | Tomcat generates working data such as compiled JSP output |
| `temp/` | Write, read, and create/delete temp files | Container, JVM, or app may create temporary files |
| `logs/` | Write, create files, and rotate logs per config | Tomcat needs to write runtime and access logs |
| Upload or app data directory | Per exact function; usually needs write | App stores files, reports, or temporary data |
| Keystore/private key | Restricted read | Tomcat needs to read certificates and keys for TLS termination |

Not every instance uses every directory or requires the same permission level. For example, if an application does not accept file uploads, the runtime account does not need write access to `webapps` just to serve requests. An application writing files to a dedicated storage area needs permissions in that area rather than turning the entire deployment directory into a business data store.

## 2. Distinguishing the deploy account and runtime account

In production, there are usually at least two identities:

- **Deployment account:** used by the CI/CD agent or operator to copy WARs, update approved configurations, or invoke deployment procedures.
- **Runtime account:** the user/service account used by systemd, Windows Service, or a container to run the Tomcat JVM.

These two identities do not need to be the same. A least-privilege model typically looks like:

| Task | Deployment account | Tomcat runtime account |
|---|---|---|
| Read artifact prior to deployment | Yes | Not necessarily |
| Write WAR to staging/deploy directory | Yes | Not necessarily |
| Read deployed WAR | Optional | Yes |
| Write `conf/` | Only via approved configuration workflow | Usually not needed |
| Write `logs/`, `temp/`, `work/` | Not needed | Yes |
| Write `webapps/` | Yes if deploying by copying artifacts | Only if deploy/unpack mechanism requires |
| Stop/start service | Restricted operational privilege | Process runs under service account |

If using Tomcat Manager to deploy remotely, deployment permissions are granted via Manager accounts and administrative endpoints. That does not mean the Tomcat process should run under an account with system-wide write permissions. Protect the Manager endpoint, restrict source access, and use least-privilege roles.

## 3. File read and directory traverse permissions on Linux/Unix

On POSIX systems, `r`, `w`, and `x` permissions have different meanings for files vs. directories:

| Permission | For files | For directories |
|---|---|---|
| `r` | Read file contents | List entry names inside the directory |
| `w` | Modify file contents | Create, delete, or rename entries inside, given required directory permissions |
| `x` | Execute file if format and permissions allow | Traverse/access child entries when path names are known |

For Tomcat to read `/srv/tomcat/orders/webapps/orders.war`, the runtime account needs read permission on the WAR file and `x` permission on every parent directory in the path, such as `/srv`, `/srv/tomcat`, `/srv/tomcat/orders`, and `webapps`. Granting `r` on the file without traverse permission on parent directories still results in `Permission denied`.

Verification example:

```bash
namei -l /srv/tomcat/orders/webapps/orders.war
ls -ld /srv /srv/tomcat /srv/tomcat/orders/webapps
ls -l /srv/tomcat/orders/webapps/orders.war
```

`namei -l` is helpful because it displays permissions on every path component. If one parent directory prevents the service account from traversing it, Tomcat cannot read the file even if the final file has `644` permissions.

## 4. Common POSIX permission model

A straightforward organization is using a dedicated group for operators and a dedicated service account for Tomcat. Example:

```bash
sudo groupadd tomcat
sudo useradd --system --home-dir /srv/tomcat --shell /usr/sbin/nologin --gid tomcat tomcat
```

These commands only illustrate creating a user/group on certain Linux distributions; depending on your OS, use `adduser`, system user management, or standardized accounts.

Basic permissions can be set as follows:

```bash
sudo chown -R root:tomcat /opt/apache-tomcat
sudo find /opt/apache-tomcat -type d -exec chmod 750 {} \;
sudo find /opt/apache-tomcat -type f -exec chmod 640 {} \;

sudo chown -R tomcat:tomcat /srv/tomcat/orders
sudo chmod 750 /srv/tomcat/orders
sudo chmod 750 /srv/tomcat/orders/logs
sudo chmod 750 /srv/tomcat/orders/temp
sudo chmod 750 /srv/tomcat/orders/work
```

These are illustrative examples, not commands to apply verbatim across every installation. If scripts in `CATALINA_HOME/bin` must be executed directly, preserve execute permissions on those scripts; the `find ... -type f -exec chmod 640` command above removes execute bits, so in real installations restore execute permissions for invoked scripts. Example:

```bash
sudo chmod 750 /opt/apache-tomcat/bin/*.sh
```

If `CATALINA_HOME` is owned by `root` and readable only by the `tomcat` group, the runtime account can load libraries and run scripts without modifying the installation binaries. `CATALINA_BASE` can belong to `tomcat:tomcat` or have permissions split by directory. Separate read-only configurations from writable runtime areas to reduce risk.

Never use `chmod -R 777` as a "quick fix" for deployment errors. World-writable permissions can allow modifying WARs, altering configuration, injecting code, or deleting logs. Identify the actual user/group of the process and grant permissions to the right directories.

## 5. Write permissions on `work`, `temp`, and `logs`

Tomcat typically needs write permissions on runtime directories:

- `work/`: Context working data, such as files generated when compiling JSPs.
- `temp/`: temporary files created by the container, JVM, or applications.
- `logs/`: Catalina, localhost, access logs, or loggers configured to write here.

If these directories do not exist, Tomcat or startup scripts/service managers may create them depending on installation method. In production, pre-create them with explicit owner/group and permissions to avoid startup errors.

Example:

```bash
sudo install -d -o tomcat -g tomcat -m 0750 \
  /srv/tomcat/orders/logs \
  /srv/tomcat/orders/temp \
  /srv/tomcat/orders/work
```

If logs go to journald or stdout, Tomcat may not need to write log files in `CATALINA_BASE/logs` for certain loggers; however, verify every handler and access log. If the application writes files itself, pinpoint the exact paths and grant permissions in the application data area.

When `work/` or `temp/` fills up, failures can manifest as inability to compile JSPs, write multipart files, create temporary files, or deploy applications. Check both permissions and disk space/inodes, as `Permission denied` and `No space left on device` have different root causes.

## 6. Permissions on `webapps`, WARs, and application directories

Required permissions depend on the deployment method:

### 6.1. Copying WARs into `appBase`

If CI/CD copies `orders.war` into `CATALINA_BASE/webapps`, the deploy account needs write permission on the destination directory. The runtime account needs to read the WAR and traverse parent directories.

If `unpackWARs="true"`, Tomcat unpacks the WAR into an application directory. In this model, the runtime account usually needs permission to create and write inside `appBase` to create the unpacked content. Without permission, the WAR may exist yet fail to unpack or deploy properly.

If `unpackWARs="false"`, Tomcat can run directly from the WAR as supported by the version; write access to `appBase` for unpacking is no longer needed in the same way. However, Tomcat still needs read access on the archive and write access on runtime directories such as `work`/`temp`.

### 6.2. Deploying an unpacked application directory

If the artifact is deployed as a directory, runtime needs read access on classes, resources, and static content. Grant write access on that directory only when the application or deployment mechanism truly requires writing. Many applications should treat deployed content as immutable post-release.

### 6.3. Deploying via Manager

Tomcat Manager writes WARs or executes deployments under the privileges of the Tomcat process. Thus, if Manager deploys artifacts, the runtime account may need write access to `appBase` and unpacking rights depending on deployment mode. This is one reason to weigh deploying directly via Manager against a pipeline copying artifacts under separated privileges.

## 7. `autoDeploy`, `deployOnStartup`, and `unpackWARs`

Three Host attributes influence how Tomcat discovers and deploys applications:

| Attribute | Operational meaning | Permission implications |
|---|---|---|
| `deployOnStartup` | Deploys existing apps in `appBase` when the Host starts | Runtime needs to read WARs/directories; if unpacking, needs write on unpack target |
| `autoDeploy` | Watches and deploys changes while Tomcat runs per Host mechanism | Requires checking read, file creation/deletion, and write permissions if deploy unpacks |
| `unpackWARs` | Unpacks WARs into app directories or runs from WARs | When enabled, needs write ability in `appBase` to create unpacked contents |

Example:

```xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="true"
      unpackWARs="true" />
```

These values are illustrative. When designing production, evaluate whether hot deployment is truly needed. If a deployment pipeline controls restarts/rollouts and immutable artifacts, `autoDeploy` can be disabled to minimize unplanned filesystem changes. Disabling an attribute does not solve all access issues; you must still ensure Tomcat can read configurations and applications.

## 8. Permissions for configuration, libraries, and keystores

The runtime account usually only needs read access to configuration files and libraries:

- `conf/server.xml`, default `context.xml`, `web.xml`, and `logging.properties`.
- Application config files supplied via the filesystem.
- Tomcat-level libraries in `lib/` and application libraries.
- Keystores/truststores referenced by Connectors or applications.

Never let the service account modify `server.xml` or security config files if runtime does not require it. If an application is compromised, write access to configuration or libraries can allow attackers to persist across restarts.

Keystores holding private keys require tightly restricted read permissions. For example, on Linux, set `root` ownership with a Tomcat-specific group, granting read only to that group:

```bash
sudo chown root:tomcat /etc/tomcat/tls/server.p12
sudo chmod 640 /etc/tomcat/tls/server.p12
```

Parent directories of the keystore must also allow Tomcat to traverse them without being readable by all users. Keystore passwords should be supplied via proper secret/configuration management; never commit them to repositories or write them into logs.

## 9. Windows NTFS ACLs and Windows Service accounts

On Windows, permissions are enforced via NTFS ACLs. A Tomcat Windows Service typically runs under a specific service account; the permissions of an interactive logged-in user do not necessarily match the service's permissions.

When encountering access denied errors, verify:

1. Which account the service runs under in the Log On tab of Windows Services or Procrun configuration.
2. Whether that account has Read & Execute permissions on `CATALINA_HOME`, `CATALINA_BASE/conf`, WARs, and application directories.
3. Whether that account has Modify permissions on `logs`, `temp`, `work`, and writable data areas.
4. Whether all parent directories have appropriate traverse/list permissions.
5. Whether keystore, certificate, and secret files have ACLs restricted to the right account.

You can inspect ACLs with PowerShell:

```powershell
Get-Acl 'D:\Tomcat\orders\webapps\orders.war' | Format-List
Get-Acl 'D:\Tomcat\orders\work' | Format-List
icacls 'D:\Tomcat\orders\webapps\orders.war'
icacls 'D:\Tomcat\orders\work'
```

Example granting Modify permission to the service account on runtime directories:

```powershell
icacls 'D:\Tomcat\orders\logs' /grant 'NT SERVICE\TomcatOrders:(OI)(CI)M'
icacls 'D:\Tomcat\orders\temp' /grant 'NT SERVICE\TomcatOrders:(OI)(CI)M'
icacls 'D:\Tomcat\orders\work' /grant 'NT SERVICE\TomcatOrders:(OI)(CI)M'
```

The service account name in the example is illustrative; substitute your Windows Service's actual identity. `(OI)(CI)` applies inheritance to files and subdirectories; `M` is Modify. Do not grant `Full Control` if the service only needs runtime read/write.

Never run the service as `LocalSystem` just to bypass ACL errors. Use a dedicated service account or virtual service account with least-privilege permissions on the exact paths.

## 10. SELinux and AppArmor can block access even when mode bits look right

On Linux, POSIX permissions are not the only control layer. SELinux or AppArmor can deny access even when `ls -l` shows valid owner/group and mode bits.

With SELinux, check contexts and audit logs:

```bash
ls -Z /srv/tomcat/orders/webapps/orders.war
ls -Zd /srv/tomcat/orders/logs
getenforce
sudo ausearch -m AVC -ts recent
```

If files reside in a custom directory, the SELinux context may not match the service policy. Configure persistent file contexts with `semanage fcontext` and apply them using `restorecon` per your distribution's policy. Never disable SELinux or run `setenforce 0` as a production fix.

With AppArmor, check the profile attached to the Java/Tomcat process and kernel/audit logs for denials. Update the profile to permit the exact required paths; avoid leaving profiles in complain/disable mode long-term just to ignore errors.

## 11. Permissions in containers and volume mounts

When running Tomcat in Docker or Kubernetes, file permissions depend on both the image and volume mounts:

- The image may declare a non-root runtime user.
- Host bind mounts preserve host filesystem ownership/mode/ACLs.
- Persistent volumes may mount with a UID/GID different from the image user.
- `readOnlyRootFilesystem` can make default paths non-writable.
- `runAsUser`, `runAsGroup`, and `fsGroup` affect volume access in Kubernetes depending on volume type and driver.

Example Pod security context:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: tomcat
      image: example/tomcat-app:1.0
      securityContext:
        readOnlyRootFilesystem: true
```

This example requires writable volumes mounted at paths Tomcat needs to write to, such as `logs`, `temp`, `work`, or upload directories. `fsGroup` does not guarantee every volume/CSI driver changes ownership identically; check the storage driver's behavior and effective permissions inside the container.

When `readOnlyRootFilesystem: true`, do not write into the image filesystem. Separate writable areas into appropriate volumes or `emptyDir`. Do not mount a broad writable volume over all of `CATALINA_BASE` if only a few subdirectories require write access.

## 12. File permissions do not replace application access control

Filesystem permissions govern whether the Tomcat process can read, write, or execute files on the machine. Web application authentication and authorization govern which HTTP users may access which endpoints or data. These two layers enforce different boundaries.

Examples:

- Tomcat can read `WEB-INF/classes` to load classes; that does not mean clients can download class files directly over HTTP.
- A user allowed to access `/admin` via security constraints does not imply Tomcat's OS account has machine administration privileges.
- HTTP 403 can result from application authorization denial, a Valve/`RemoteAddrValve` blocking IPs, proxy policies, or static resource restrictions; do not assume it is an NTFS/POSIX error.
- `Permission denied` in JVM logs usually points to filesystem or OS security policies; read the exception and exact path.

Never fix authorization errors by loosening directory `chmod` permissions. Conversely, never fix filesystem errors by granting extra Manager roles to HTTP users.

## 13. Procedure for investigating `Permission denied` during deployment

When Tomcat reports it cannot read a WAR, create a directory, or write a file, follow this order:

1. **Identify the exact process:** PID, service name, user/group, or Windows service account.
2. **Identify the exact instance:** `CATALINA_HOME`, `CATALINA_BASE`, `appBase`, `docBase`, and absolute paths in logs.
3. **Identify the denied operation:** open/read, create/write, rename/delete, execute, or traverse.
4. **Inspect the path level by level:** permissions on the file and every parent directory.
5. **Inspect additional policy layers:** SELinux, AppArmor, NTFS ACLs, container security context, read-only mounts.
6. **Check disk space and inodes:** avoid confusing full filesystems with permission errors.
7. **Inspect deployment method:** copying WAR, `unpackWARs`, `autoDeploy`, Manager, or deployment tooling.
8. **Grant least privilege to the exact user and directory:** avoid changing the entire directory tree unnecessarily.
9. **Test using the exact runtime account:** do not test only as an interactive admin user.
10. **Verify deployment and post-deploy access:** read logs, check Context state, and call health endpoints.

On Linux, useful diagnostic commands:

```bash
ps -o user,group,pid,cmd -p <TOMCAT_PID>
namei -l /srv/tomcat/orders/webapps/orders.war
stat /srv/tomcat/orders/webapps/orders.war
df -h /srv/tomcat/orders
df -i /srv/tomcat/orders
```

Replace `<TOMCAT_PID>` with the actual PID. Never run `chmod` or `chown` before identifying the paths and owning accounts; wrong permission changes can impact multiple instances.

## 14. Common errors and root causes

| Symptom | Possible cause | What to check |
|---|---|---|
| `Permission denied` reading WAR | Runtime lacks file read or parent directory traverse permission | Check process user, `namei -l`, owner/group, and ACLs |
| WAR is in `webapps` yet not deployed | Wrong `appBase`, missing read permission, XML error, or deploy scan hasn't run | Read Host/Context logs; confirm `appBase`, permissions, and WAR name |
| Cannot unpack WAR | `unpackWARs=true` yet runtime cannot write to `appBase` | Check directory creation permission and filesystem space |
| Cannot create JSP work files | `work/` not writable or disk full | Check owner, mode, ACL, `df -h`, inodes, and Jasper logs |
| Tomcat starts yet writes no logs | `logs/` not writable or logger points elsewhere | Check handlers, log paths, and runtime account permissions |
| Multipart upload fails | `temp/` or multipart `location` not writable/full | Check Servlet multipart config, temp directory, quotas, and disk |
| Runs manually yet fails as Windows Service | Service runs as a different account than interactive user | Check Log On tab, Procrun, and NTFS ACLs |
| Mode bits look right yet Linux still denies | SELinux/AppArmor policy blocks access | Check audit logs and security contexts |
| Container reports read-only filesystem | `readOnlyRootFilesystem` or read-only volume mount | Check mounts, `securityContext`, and writable volumes |
| Deploy fails after changing permissions | Files/dirs changed owner, lost execute bit, or broken ACL inheritance | Compare permissions before/after and restore per resource type |
| HTTP 403 loading resources | May be security constraints, proxy/Valve, or file access | Check access logs, app security, and filesystem logs before concluding |

## 15. File permissions and safe deployment workflows

A controlled deployment workflow should separate staging from live serving directories:

1. CI/CD builds the WAR and verifies checksum/signature.
2. The artifact is transferred to a staging directory writable only by the deploy account.
3. The deployment workflow verifies the artifact, version, and configuration.
4. The WAR moves into the deploy location via the chosen mechanism; replacement operations should prevent Tomcat from reading a partially copied archive.
5. Tomcat deploys the artifact and creates the unpacked directory if configured.
6. Health checks confirm the Context is operational.
7. Retain the prior artifact for rollback according to procedure.

When copying files into `appBase`, copy to a temporary file on the same filesystem and atomically rename when supported by the operation and platform. Never overwrite a live archive being read by Tomcat byte by byte. Atomic rename and file-locking semantics differ across filesystems, Windows, and network shares; test in the real deployment environment.

Do not let the runtime account modify deployed source code or libraries after the application starts. If the application needs to write data, create a separate area such as `/var/lib/myapp/data` and grant explicit permissions to the service user. This keeps immutable code separate from mutable data.

## 16. Least-privilege production checklist

- Tomcat runs under a dedicated service account, not `root`/`Administrator` unless specially required.
- `CATALINA_HOME` and runtime libraries are read/execute only; not writable by untrusted users.
- `conf/` is modifiable only by the operations group; the service account mainly needs read.
- WARs and application directories are readable by runtime; grant write on `appBase` only when the deploy/unpack mechanism requires it.
- `logs/`, `temp/`, and `work/` have write permissions for the exact service account.
- Upload/data directories are separated from web root with quotas/retention.
- Keystores/private keys are readable only by the required account or group.
- All parent directories allow traverse for the right user/group.
- SELinux/AppArmor and NTFS ACLs are configured properly instead of disabled.
- Containers mount writable volumes at exact locations; image filesystem can stay read-only.
- Never use `chmod 777`, `Full Control`, or tree-wide write permissions as a default fix.
- Deploy, redeploy, restart, rollback, and log rotation are tested under the exact service account.

## 17. Knowledge self-check

1. Distinguish the permissions of the deployment account and the Tomcat runtime account.
2. Why can reading a WAR file still fail if a parent directory lacks execute/traverse permission?
3. Why does Tomcat need write permission on `work`, `temp`, and `logs`?
4. When `unpackWARs=true`, why might runtime need write permission on `appBase`?
5. What differs permission-wise between deploying a WAR and deploying an unpacked application directory?
6. Why is `chmod 777` not a safe fix for deployment errors?
7. Tomcat runs fine in a terminal yet fails as a Windows Service. What details must you inspect?
8. Why can SELinux deny access even when POSIX mode bits allow it?
9. When enabling `readOnlyRootFilesystem` in Kubernetes, which directories need writable mounts?
10. Distinguish HTTP 403 from authorization versus `Permission denied` from the filesystem.

## 18. Conclusion

File permissions for Tomcat deployment must be designed around the actual identity running the process and the operations each directory serves. Runtime generally needs to read configurations, libraries, and applications; and write to `logs`, `temp`, `work`, and designated data areas. Write access on `appBase` is needed only when the deployment mechanism or WAR unpacking requires it. On Linux, account for parent directory traverse permissions and SELinux/AppArmor; on Windows, check NTFS ACLs for the exact service account; in containers, account for UID/GID and volume mounts. Applying least privilege, separating artifacts from data, and testing with the exact service account ensures reliable deployments while preserving security boundaries.
