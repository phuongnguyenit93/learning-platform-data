# File Permissions, Directory Permissions, and OS Access Policies

## 1. Nginx Can Locate a File Yet Still Fail to Read It

In the **Static Content** chapter of the **NETWORK_PROXY_NGINX** module, Nginx serves websites and acts as a reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. Extended topics include caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends. When serving static files, `root` or `alias` only defines the filesystem path. The operating system still decides whether the Nginx process is permitted to reach and read that file.

A request can map accurately to `/srv/www/site/assets/app.css`, and the file genuinely exists, yet Nginx still returns 403 because the worker lacks read permission on the file or traverse permission on a parent directory. Conversely, a file with valid Unix permissions can still be blocked by SELinux, AppArmor, systemd sandboxing, or container mount policies.

Two questions must be separated:

1. **Where is Nginx looking for the file?** Check `location`, `root`, `alias`, and `$request_filename`.
2. **Is the worker permitted to access that file?** Check user/group, mode, ACLs, permissions on every parent directory, and operating system policies.

After this lesson, you will be able to:

- Identify the actual user/group of Nginx worker processes.
- Explain file read permissions and directory traverse permissions on Unix/Linux.
- Design an appropriate owner/group/mode model for static web content.
- Use `chmod`, `chown`, setgid, umask, and POSIX ACLs properly.
- Recognize restrictions imposed by SELinux, AppArmor, systemd, and containers.
- Distinguish 403 caused by filesystem permissions from 404 caused by mapping or missing files.
- Design public, upload, and private directories following least-privilege principles.
- Practice checking permissions using `namei`, `stat`, `getfacl`, Nginx logs, and an isolated lab.

## 2. Under Which Identity Does Nginx Access Files?

### 2.1. Master Process and Worker Processes

In a standard Linux Nginx setup, the master process may run as `root` to bind privileged ports, read configs, and manage workers. Worker processes handling requests normally run under a lower-privileged user. The `user` directive in the `main` context declares the user/group workers use:

```nginx
user nginx nginx;

worker_processes auto;
```

On some operating systems or packages, the common name is `www-data`; on others it is `nginx`. Do not guess the username solely from the distro. Some containers or unprivileged environments run the master process itself as a regular user; in those cases, behavior differs from traditional host setups.

File read permissions are evaluated under the identity of the **worker handling the request**, not the SSH login user or the master process's `root` privileges. Therefore, running `cat file` successfully as an admin account does not prove the worker can read the file.

### 2.2. Identifying the Running Worker User

Inspect processes:

```bash
ps -eo pid,ppid,user,group,args | grep '[n]ginx'
```

The output typically shows a master process and one or more `nginx: worker process` lines. Record the worker's user/group.

You can check the loaded Nginx configuration:

```bash
sudo nginx -T 2>&1 | grep -E '^[[:space:]]*user[[:space:]]'
```

`nginx -T` prints the full configuration; filter only what you need and avoid sharing the output if configs contain sensitive data.

Inspect the identity of a specific worker:

```bash
ps -o pid,user,group,comm -p <WORKER_PID>
grep -E '^(Uid|Gid|Groups):' /proc/<WORKER_PID>/status
```

The `Uid`, `Gid`, and `Groups` fields show the process's UID, GID, and supplementary groups. This matters when access relies on group ownership or ACLs.

### 2.3. Do Not Confuse the Nginx User with the Deploy User

A common separation model:

| Role | Example User/Group | Responsibility |
| --- | --- | --- |
| Source/deployment manager | `deploy` | Updates website files |
| Nginx worker | `www-data` or `nginx` | Reads and delivers content to clients |
| Upload backend | Dedicated app user | Writes uploaded files to an authorized area |
| System administrator | `root` or `sudo` | Manages owners, groups, services, and policies |

Nginx workers usually need only read access to static content. They do not need to own the entire website or have write access to deployment directories. Separating the deploy user and web-serving user limits blast radius if a web process is compromised.

## 3. Unix Permissions: Owner, Group, and Others

### 3.1. Three Basic Permission Classes

A Unix file or directory has an owner, a group, and permission bits:

- **Owner:** user owning the inode.
- **Group:** group attached to the inode.
- **Others:** all remaining users.
- **Read (`r`):** read file contents; on a directory, read the list of entry names.
- **Write (`w`):** modify file contents; on a directory, create, delete, or rename entries (also depends on directory permissions).
- **Execute (`x`):** run an executable file; on a directory, traverse/search to access known entries inside it.

Example:

```bash
ls -l /srv/www/site/index.html
```

Illustrative output:

```text
-rw-r----- 1 deploy www-data 2450 Dec  6 10:00 index.html
```

`rw-r-----` means the owner has read/write, the group has read-only, and others have no permissions. If the worker belongs to group `www-data`, it can read the file; if it matches neither owner nor group, `others` is `---` and access is denied.

### 3.2. Directory Permissions Differ from File Permissions

This is a frequent point of confusion:

| Directory Permission | Meaning |
| --- | --- |
| `r` | Read the list of filenames/entries inside the directory |
| `w` | Create, delete, rename entries (usually requires `x` as well) |
| `x` | Traverse/search: access a known entry inside the directory |

To read `/srv/www/site/index.html`, the worker needs:

1. `x` permission on `/srv`.
2. `x` permission on `/srv/www`.
3. `x` permission on `/srv/www/site`.
4. `r` permission on `index.html`.

A worker does not necessarily need `r` permission on every parent directory just to access a known filename. However, listing directory contents requires both `r` and `x` on that directory itself. Nginx `autoindex` requires list-read ability; serving a specific file does not imply directory listing must be permitted.

Diagram:

```text
/                         x required to enter /srv
└── srv/                  x required to enter /srv/www
    └── www/              x required to enter /srv/www/site
        └── site/         x required to look up index.html
            └── index.html   r required to read contents
```

If even one parent directory lacks `x`, the child file may still show `-rw-r--r--` yet the worker cannot open it by full path.

### 3.3. Octal Permission Notation

Each permission class is represented by the sum:

| Bit | Value |
| --- | ---: |
| `r` | 4 |
| `w` | 2 |
| `x` | 1 |

Examples:

| Mode | Meaning |
| --- | --- |
| `0644` | Owner read/write; group and others read |
| `0640` | Owner read/write; group read; others none |
| `0755` | Owner full access; group/others read and traverse |
| `0750` | Owner full access; group read and traverse; others none |
| `0700` | Owner full access only |
| `0777` | All users read/write/traverse; generally unsuitable for web content |

The leading `0` denotes octal mode. `0640` reads as `rw-r-----`.

### 3.4. What Permissions Does Nginx Need Per Task?

| Task | Typical OS Permissions Required |
| --- | --- |
| Serve a named static file | `x` on each parent directory and `r` on the file |
| Serve `index.html` | Traverse to directory and `r` on the index file |
| List directory via `autoindex` | `r` and `x` on the directory |
| Write uploaded files | `w` and `x` on target directory, plus needed file permissions |
| Delete/rename files in a directory | `w` and `x` on the containing directory |
| Read-only website serving | No write permission on files or directories |

For static content, grant workers least-privilege read access. If an application needs to write uploads, grant write permission to the application user inside a dedicated upload directory rather than making the whole document root writable.

## 4. A Safe Owner/Group/Mode Model

### 4.1. Separating the Deploy Owner from the Worker

Common deployment layout:

```text
/srv/www/site/
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
└── images/
    └── logo.png
```

Suppose the deploy user is `deploy` and Nginx's read group is `www-data`. You can use:

- Directories: owner `deploy`, group `www-data`, mode `0750`.
- Files: owner `deploy`, group `www-data`, mode `0640`.
- Worker is a member of group `www-data`.
- Worker has no write permission on website directories or files.

Sample commands:

```bash
sudo chown -R deploy:www-data /srv/www/site
sudo find /srv/www/site -type d -exec chmod 0750 {} \;
sudo find /srv/www/site -type f -exec chmod 0640 {} \;
```

This is an example for a deploy-managed content tree. Before applying to a live system, verify the exact path and current owner; never run `chown -R` on directories outside the application.

### 4.2. Why Not Use chmod 777?

`chmod -R 777` grants read, write, and traverse permissions to every user across the entire tree. If another process on the machine is compromised, it can modify or replace web content. This can escalate a read-permission issue into unauthorized content tampering.

Never use `777` to "fix" 403 errors. Identify the worker user, group, parent directories, and MAC policies, then grant only the required permissions.

### 4.3. Setgid on Deploy Directories

The setgid bit on a directory causes newly created files/subdirectories inside it to typically inherit the parent directory's group instead of the creator user's primary group.

Example:

```bash
sudo chgrp -R www-data /srv/www/site
sudo find /srv/www/site -type d -exec chmod 2750 {} \;
```

The leading `2` is setgid. The owner retains write access; group `www-data` retains read/traverse access under mode `2750`. This keeps web-serving group ownership consistent when files are deployed by multiple users.

Setgid alone does not grant group read access if new files are created without the group-read bit. Combine it with an appropriate umask or default ACL.

### 4.4. Umask Affects New Files

Umask strips permission bits from the mode requested by a program when creating files. For example, for programs requesting common modes `0666` for files and `0777` for directories:

| Umask | New File Typical Mode | New Directory Typical Mode |
| --- | --- | --- |
| `0022` | `0644` | `0755` |
| `0027` | `0640` | `0750` |
| `0077` | `0600` | `0700` |

Actual results also depend on the mode the creating program requests and any default ACL on the directory. Nginx does not control the umask of the deploy pipeline or backend creating files. If workers fail to read new files after every deploy, check the umask of the artifact-creating pipeline.

## 5. POSIX ACLs: Granting Worker Access Without Changing Ownership

### 5.1. When Group Mode Is Not Enough

Sometimes files belong to a deploy user and project group that cannot be changed just for Nginx to read. POSIX ACLs allow granting targeted permissions to an additional user or group.

Inspect ACLs:

```bash
getfacl /srv/www/site
getfacl /srv/www/site/index.html
```

Grant read access to the worker on a file:

```bash
sudo setfacl -m u:www-data:r-- /srv/www/site/index.html
```

For the worker to reach the file, parent directories must still permit traversal. For example, grant `--x` to the worker on specific parent directories:

```bash
sudo setfacl -m u:www-data:--x /srv /srv/www
```

For directories requiring listing, `r-x` is typically needed, though grant it only if listing is genuinely required. Apply ACLs to the application's tree; avoid modifying shared system directories arbitrarily.

### 5.2. The ACL Mask Can Limit Effective Permissions

POSIX ACLs include a `mask`, which caps the maximum effective permissions for named users, named groups, and the group class. Therefore, `getfacl` may display `user:www-data:rwx` while effective permissions are only `r-x` due to the mask.

Example output:

```text
user::rwx
user:www-data:r-x
group::r-x
mask::r-x
other::---
```

Read both the entry, the mask, and any `effective` column. Never draw conclusions from a single ACL line alone.

### 5.3. Default ACLs for Future Files

A default ACL on a directory is inherited when applications create new entries inside it:

```bash
sudo setfacl -m d:u:www-data:rx /srv/www/site
```

In practice, choose default ACLs tailored to files and directories, and verify newly created files with `getfacl`. A default ACL cannot grant permissions exceeding the mode requested by the creating program, and the mask can still cap effective permissions.

If a deploy pipeline deletes and recreates the entire directory, old ACLs may be lost. Bake required ACL setup into release creation and verify after deployment.

### 5.4. When Should You Choose ACLs?

Use standard group mode when the owner/group model is clean and sufficient. Use ACLs when an additional worker or read group needs access without changing the owning group. ACLs add policy complexity; document their purpose and audit with `getfacl` so future operators understand effective permissions.

## 6. Policy Layers Beyond Unix Permissions

Unix permissions are not the sole control layer. A request can be allowed by owner/group/mode yet still be denied by the system.

```mermaid
flowchart TD
    A["Nginx worker opens file"] --> B{"DAC: owner/group/mode/ACL permits?"}
    B -->|No| X["Permission denied"]
    B -->|Yes| C{"SELinux/AppArmor permits?"}
    C -->|No| X
    C -->|Yes| D{"systemd sandbox permits?"}
    D -->|No| X
    D -->|Yes| E{"Container mount/UID mapping permits?"}
    E -->|No| X
    E -->|Yes| F["Read file and return response"]
```

### 6.1. SELinux

SELinux enforces policies based on security contexts of processes and files. On systems using common web server policies, static content files typically require an appropriate type such as `httpd_sys_content_t` for the web server to read them. `httpd_sys_rw_content_t` is for content the web process must write per policy; do not apply writable types to the entire document root when serving read-only static files.

Inspect contexts:

```bash
ls -Zd /srv/www/site
ls -Z /srv/www/site/index.html
```

Restore contexts to policy defaults:

```bash
sudo restorecon -Rv /srv/www/site
```

If custom paths need persistent contexts, administrators can register file contexts with `semanage fcontext`, then run `restorecon`:

```bash
sudo semanage fcontext -a -t httpd_sys_content_t '/srv/www/site(/.*)?'
sudo restorecon -Rv /srv/www/site
```

Type names and policies depend on distribution, service domain, and installed policy. Before assigning a type, check which domain Nginx runs in and which policy is active. Never disable SELinux or switch the entire system to permissive mode to work around a single access error.

Find recent denials:

```bash
sudo ausearch -m AVC -ts recent
```

If `ausearch` is unavailable, inspect audit logs or the journal per your distribution's management tools.

### 6.2. AppArmor

AppArmor confines processes by profile and file path. Nginx may have Unix permissions to read a file while its AppArmor profile disallows that path.

Check status/profiles:

```bash
sudo aa-status
```

Search for `DENIED` messages in the kernel journal or security logs:

```bash
sudo journalctl -k --since "15 minutes ago" | grep -i apparmor
```

If a profile blocks a path, update the Nginx profile appropriately and reload the profile following administrative procedures. Grant read access only to the needed content tree; avoid leaving profiles in complain/disable mode as a permanent production fix.

### 6.3. systemd Sandbox

The Nginx service may run under filesystem restrictions set by systemd, such as `ProtectSystem`, `ReadOnlyPaths`, `InaccessiblePaths`, or `ReadWritePaths`. A path may exist on the host yet be hidden or inaccessible inside the service's mount namespace.

Inspect effective service properties and unit configuration:

```bash
systemctl cat nginx
systemctl show nginx -p User -p Group -p ProtectSystem -p ReadOnlyPaths -p ReadWritePaths -p InaccessiblePaths
```

The service name may be `nginx` or differ by distribution. If systemd sandboxing blocks a path, update a unit override per host policy to expose only the required path. `ReadOnlyPaths` allows reading while blocking writes; `InaccessiblePaths` makes paths completely inaccessible.

### 6.4. Containers and Volume Mounts

When Nginx runs in a container, examine both the container's internal filesystem and host mounts:

- Worker UID/GID inside the container may differ from UID/GID on the host.
- Bind mounts may be read-only.
- User namespaces or rootless containers may remap UIDs/GIDs.
- Volumes may lack expected files or mount the wrong directory.
- SELinux labels on bind mounts may not permit container access.
- `readOnlyRootFilesystem` or security contexts may restrict writes.

Inspect from inside the target container/process namespace, not solely on the host. In Kubernetes, check `runAsUser`, `runAsGroup`, `fsGroup`, volume mounts, and security contexts. Never solve mismatches by running the container as `root` or opening entire volumes to every user without justification.

## 7. Symlinks, Network Filesystems, and Path Permissions

### 7.1. Symbolic Links

A file inside the document root can be a symlink pointing elsewhere. When that happens, check traverse/read permissions on the resolved target path as well as Nginx's symlink policy.

Inspect links and resolved paths:

```bash
ls -l /srv/www/site/current
readlink -f /srv/www/site/current
namei -l /srv/www/site/current/index.html
```

Nginx offers the `disable_symlinks` directive to restrict symlink access:

```nginx
location /public/ {
    root /srv/www/site;
    disable_symlinks on;
}
```

This directive can impact performance and requires compatible filesystem support. Enable it only after checking whether your deployments use release symlinks; `disable_symlinks on` can break intentional symlink-based atomic releases.

### 7.2. NFS and Shared Filesystems

With NFS or network filesystems, access also depends on UID/GID mapping, export options, server-side ACLs, and behaviors like `root_squash`. Root privileges on the Nginx host do not necessarily equal root on the NFS server.

When an error happens on only one node:

- Compare worker UID/GID across nodes.
- Check mount options and mount health.
- Check ACLs/ownership on the filesystem server.
- Confirm all nodes see the same release/path.
- Check kernel logs for NFS errors.

### 7.3. Uploads Should Not Write Into the Document Root

Static content should be deployed as a release that is read-only to workers. If the application permits uploads, store them in a dedicated directory owned by the application user, and validate file types and permissions before serving.

Never grant the Nginx worker write access across the whole document root just because one endpoint saves files. Separate upload, public, and private areas; when serving private files, rely on application authorization and an appropriate internal redirect mechanism.

## 8. Diagnosing 403 and Permission Denied

### 8.1. Read the Error Log Before Changing Permissions

A common error:

```text
open() "/srv/www/site/assets/app.css" failed (13: Permission denied)
```

This message indicates Nginx tried to open a path and the operating system denied it. Do not rush to change the whole tree to `777`. First verify the worker user, file mode, every parent directory, and MAC/sandbox layers.

Common symptoms:

| Symptom | Conditions to Check |
| --- | --- |
| 403 and `Permission denied` | File lacks `r`, parent lacks `x`, ACL mask, or MAC policy blocks |
| 403 `directory index ... is forbidden` | Request targets a directory without an index and `autoindex` is off |
| 404 `No such file or directory` | Wrong path computed, missing file, broken symlink target, or missing mount |
| File readable by `root` yet Nginx returns 403 | Worker user/group differs from `root`; ACL/SELinux/AppArmor/systemd/container |
| Only one node returns 403 | Inconsistent owner/group, UID mapping, mounts, or policies across nodes |
| 403 appears after a new deploy | Umask, group inheritance, ACLs, or context on newly deployed files changed |

### 8.2. Checking Every Path Component

Use `namei -l`:

```bash
namei -l /srv/www/site/assets/app.css
```

This displays permissions and ownership for every component in the path. Look for any parent directory missing `x` for the worker.

Inspect file and directory metadata:

```bash
stat /srv/www/site
stat /srv/www/site/assets
stat /srv/www/site/assets/app.css
```

Test whether the worker user can read the file. Replace `www-data` with the actual worker user:

```bash
sudo -u www-data test -r /srv/www/site/assets/app.css
echo $?
```

Exit code `0` means the read check succeeded; a non-zero exit code means that user cannot read the file under the DAC/ACL checks performed by the command. If this command succeeds yet Nginx still returns 403, investigate SELinux, AppArmor, systemd sandboxing, container namespaces, and Nginx logs.

Check the user's groups:

```bash
id www-data
```

If you just added the user to a group, running worker processes may not have picked up the new supplementary group yet. Reload/restart the service per standard procedures so new workers spawn with updated group memberships.

### 8.3. Verifying the Path Nginx Computed

If you suspect `root` or `alias`, log temporarily:

```nginx
log_format static_access_debug
    '$remote_addr "$request" status=$status '
    'uri="$uri" file="$request_filename" '
    'root="$document_root"';

server {
    access_log /var/log/nginx/static-debug.log static_access_debug;
    # Static content locations here.
}
```

If `file` is not the intended path, fix the URI mapping first. If the path is right yet the worker cannot open it, investigate OS permissions. Do not leave debug logs containing sensitive data running longer than necessary.

### 8.4. Short Investigation Sequence

1. Record the URI, status, and error log entry with timestamp.
2. Verify `location`, `root`/`alias`, and `$request_filename`.
3. Identify the worker's actual user/group.
4. Use `namei -l` to check `x` permission on every parent directory.
5. Use `stat`, `getfacl`, and `id` to check file mode, groups, and ACLs.
6. Check SELinux AVC, AppArmor DENIED, and systemd sandboxing.
7. If using containers/NFS, verify mounts, UID/GID mappings, and host-side policies.
8. Fix only the missing owner/group/mode/ACL or policy; resend the request to confirm.

## 9. Lab: Reproducing and Fixing a File Read Permission Error

This lab creates a small site readable via group permissions, then intentionally removes directory traverse permission to observe a 403. Run in a Linux lab with Nginx; replace `www-data` with your system's actual worker user/group. Some SELinux or AppArmor policies block Nginx from reading inside `/tmp`; if a policy denial occurs, move the lab to a policy-permitted test directory and apply appropriate contexts rather than disabling security protections.

### 9.1. Identify Worker and Group

```bash
ps -eo pid,user,group,args | grep '[n]ginx: worker'
id www-data
```

If the worker is not `www-data`, substitute the right user/group in the following steps. Examples below assume read group `www-data` and `sudo` privileges.

### 9.2. Create Content and Grant Least-Privilege Permissions

Create directories:

```bash
sudo install -d -o root -g www-data -m 0750 /tmp/nginx-permission-lab
sudo install -d -o root -g www-data -m 0750 /tmp/nginx-permission-lab/site
```

Create file and grant read access to the group:

```bash
printf 'permission lab works\n' | sudo tee /tmp/nginx-permission-lab/site/index.html
sudo chown root:www-data /tmp/nginx-permission-lab/site/index.html
sudo chmod 0640 /tmp/nginx-permission-lab/site/index.html
```

In this example, group `www-data` has `0750` directory traverse and `0640` file read permissions. `root` owns the content; workers only read.

### 9.3. Standalone Lab Nginx Configuration

Create `/tmp/nginx-permission-lab.conf`:

```nginx
user www-data www-data;
worker_processes 1;
pid /tmp/nginx-permission-lab.pid;
error_log /tmp/nginx-permission-lab-error.log info;

events {
    worker_connections 128;
}

http {
    log_format permission_lab
        '$time_iso8601 "$request" status=$status '
        'file="$request_filename"';

    access_log /tmp/nginx-permission-lab-access.log permission_lab;

    server {
        listen 127.0.0.1:18083;
        server_name localhost;

        root /tmp/nginx-permission-lab/site;
        index index.html;

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
```

The `user` directive must match your host's worker user/group. If the current Nginx environment does not allow running a separate instance under that user, run the lab inside a test VM or container instead of modifying the production service.

Validate and start the lab instance:

```bash
sudo nginx -t -c /tmp/nginx-permission-lab.conf
sudo nginx -c /tmp/nginx-permission-lab.conf
```

### 9.4. Verify a Successful Request

```bash
curl -i http://127.0.0.1:18083/
```

Expected result: HTTP 200 and body `permission lab works`.

Check permissions under the worker's identity:

```bash
sudo -u www-data test -r /tmp/nginx-permission-lab/site/index.html
echo $?
namei -l /tmp/nginx-permission-lab/site/index.html
```

### 9.5. Intentionally Remove Traverse Permission

Remove group execute permission on the `site` directory:

```bash
sudo chmod 0740 /tmp/nginx-permission-lab/site
```

Resend the request:

```bash
curl -i http://127.0.0.1:18083/
tail -n 20 /tmp/nginx-permission-lab-error.log
```

Workers in group `www-data` no longer have `x` permission on `site`, so they cannot traverse to `index.html`. Nginx returns 403 and the error log records `Permission denied`.

### 9.6. Restore Proper Permissions

```bash
sudo chmod 0750 /tmp/nginx-permission-lab/site
curl -i http://127.0.0.1:18083/
```

The request must return HTTP 200 again. This lab demonstrates that a `0640` file can still be unreadable if a parent directory lacks traverse permission.

### 9.7. Stop the Lab Instance

```bash
sudo nginx -s quit -c /tmp/nginx-permission-lab.conf
```

Do not use `systemctl restart nginx` to stop a lab instance with a separate PID. Clean up `/tmp/nginx-permission-lab` only after confirming it is lab data and no process still uses it.

## 10. Practice Exercises

### Exercise A — File Has Read Permission Yet Returns 403

`/srv/www/site/index.html` has mode `0644`. Directory `/srv/www/site` has mode `0700`, owner `deploy`, and worker runs as `www-data`.

**Question:** Why can the worker not read the file?

**Answer:** The worker lacks `x` permission on directory `site`, so it cannot traverse to the file. The file's `0644` read permission cannot compensate for missing permission on the parent directory. Grant appropriate group/ACL traverse access after checking owner and group.

### Exercise B — Choosing Modes for a Read-Only Website

User `deploy` owns the files; the worker belongs to group `nginx`. Choose modes for directories and files so `deploy` manages content while the worker only reads.

**Suggested answer:** directories `0750`, files `0640`, owner `deploy`, group `nginx`. The worker has no write access. You can set setgid on directories so new files inherit the group and configure an appropriate umask.

### Exercise C — Readable with sudo Yet Nginx Returns 403

An administrator runs `sudo cat /srv/www/site/app.js` successfully. Nginx returns 403.

**Question:** What are the first three things to check?

**Answer:** identify the actual worker user/group; run `namei -l` to check traverse permissions on every directory and read permission on the file; read the error log to inspect `Permission denied` and the path Nginx tried to open. Afterward, check ACLs, SELinux/AppArmor, and sandboxing.

### Exercise D — ACL Appears to Permit Yet Still Denied

`getfacl` shows `user:www-data:rwx` yet `effective` is `r-x`.

**Question:** Why?

**Answer:** The ACL `mask` caps the effective permissions of named users/groups. Read `mask::` as well and adjust the ACL/mask intentionally; never rely on a single entry line alone.

### Exercise E — New Files Return 403 After Deploy

Older files are readable, but new files created by the pipeline are not.

**Question:** What should be compared?

**Answer:** owner/group, mode, pipeline umask, parent directory setgid, default ACLs, and SELinux contexts on the new files. The pipeline may be creating files with a different group or overly restrictive mode.

### Exercise F — Unix Mode Allows Access Yet SELinux Denies

The worker belongs to the right group and the file is `0640`, yet the error log reports Permission denied. Audit logs show an AVC denial for the Nginx domain.

**Question:** How should this be handled?

**Answer:** identify the process and file contexts, apply the appropriate policy type for static content, declare a persistent file context if needed, then run `restorecon`. Never disable SELinux system-wide.

### Exercise G — Distinguishing Read Permission and List Permission

A worker has `x` but not `r` on a directory. Can it read a file whose name is already known? Can it list the directory via `autoindex`?

**Answer:** If it has `x` on the directory and `r` on the file (along with parent directories), the worker can access the known filename. To list entries, both `r` and `x` are required on the directory; `autoindex` cannot work without directory read permission.

## 11. Pre-Production Access Permission Checklist

- [ ] Identified the user, primary group, and supplementary groups of running Nginx workers.
- [ ] Distinguished master process privileges from worker process privileges.
- [ ] Verified paths produced by `root`/`alias` match intended files.
- [ ] Workers have `x` on every parent directory and `r` on served files.
- [ ] Granted `r` on directories only when listing is needed; `autoindex` is off unless intentional.
- [ ] Files and directories have clear ownership/groups; workers do not own or write across the entire document root.
- [ ] Never used `chmod -R 777` to fix 403 errors.
- [ ] Aligned setgid, umask, and default ACLs so new files preserve proper group/mode.
- [ ] Verified ACL masks and effective permissions using `getfacl`.
- [ ] Verified SELinux contexts match Nginx domain/policy; never disabled SELinux to bypass errors.
- [ ] Verified AppArmor profiles permit reading the intended content tree.
- [ ] Verified systemd sandboxing allows access to needed paths.
- [ ] Verified container UID/GID, supplementary groups, volume mounts, and read-only policies are consistent.
- [ ] Checked symlinks and network filesystems against actual policy.
- [ ] Isolated uploads/private files outside the document root with application authorization.
- [ ] Used error logs, `namei`, `stat`, and `$request_filename` to isolate 403 causes.
- [ ] Tested valid files, missing files, and missing permissions in a lab environment.
- [ ] Modified only the needed user/group/mode/ACL/policy and re-tested.

---

### Key Takeaways

The Nginx worker requires `r` permission on the file and `x` permission on **every parent directory** to open a file by path. `r` on a directory primarily permits reading entry names; `w` on a directory permits modifying entries when combined with `x`. Thus, a `0644` file can still return 403 if any parent directory denies worker traversal.

Identify the true worker user/group, apply least-privilege owner/group/mode, use ACLs when supplemental access is needed, and inspect SELinux, AppArmor, systemd, or container layers. When troubleshooting, verify `$request_filename` first, then use `namei -l`, `stat`, `getfacl`, and the error log to pinpoint the exact layer denying access. Never apply `777` or disable system-wide security mechanisms to hide a local permission error.
