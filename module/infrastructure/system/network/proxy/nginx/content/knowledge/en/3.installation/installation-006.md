# Master User, Worker User, and File Access Permissions

Nginx can accept an HTTP request successfully yet still fail to read static files, write cache, open logs, or connect to a backend Unix socket. The root cause usually lies in **which process identity actually performs the operation** and **the permissions on every component along the path**, rather than merely whether Nginx started or not.

Within the **NETWORK_PROXY_NGINX** module, this knowledge is foundational when configuring a web server and reverse proxy with virtual hosts, `location`, `upstream`, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, and logging. This lesson focuses on deploying Nginx on Unix/Linux-style operating systems. Account names, paths, and service configurations may vary across distributions; verify the running environment before applying commands.

After this lesson, you will be able to:

- Identify which users run the **master** and **worker** processes and the effect of the `user` directive.
- Explain why the master can run as `root` while workers are still denied file reads or Unix socket connections.
- Assign proper permissions for web directories, TLS keys, logs, caches, temporary files, and backend sockets following least privilege.
- Diagnose `Permission denied` errors using filesystem permissions, actual worker identity, `systemd`, and additional security policies.
- Organize a non-root Nginx instance where supported by the environment.

## 1. Which Identity Do Master and Worker Actually Run As?

### 1.1. Process Model

In normal operation, Nginx runs one coordinating **master** process and multiple **worker** processes that handle connections. The master reads configuration, spawns workers, receives control signals, and manages startup or configuration reloads. Workers accept requests, serve static content, communicate with backends, and perform request-related I/O.

~~~mermaid
flowchart TD
    A["systemd / launch command"] --> B["Nginx master"]
    B --> C["Nginx worker 1"]
    B --> D["Nginx worker 2"]
    B --> E["Other workers"]
    C --> F["Read web files, process HTTP"]
    D --> G["Connect to upstream, write temp/cache files"]
    E --> H["Read/write sockets and build responses"]
    B --> I["Reload, reopen logs, manage workers"]
~~~

When Nginx is launched in the common Linux model via a privileged service:

- **Master** typically has UID 0 (`root`), needed for certain startup or administrative operations, such as binding privileged ports where required, loading TLS keys, and managing workers.
- **Workers** are switched by the master to a low-privilege user, commonly `nginx` or `www-data` depending on the package.
- Workers generally do not need root privileges to serve files, proxy HTTP, or write data into properly permissioned directories.

This is a **common** model, not a mandatory rule. In containers or `systemd` units running the entire service under an unprivileged account, **both master and workers may be non-root**.

### 1.2. Configuring the `user` Directive

The `user` directive is placed in the **main context** of the Nginx configuration, outside `events`, `http`, `server`, and `location`:

~~~nginx
user nginx nginx;
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    server {
        listen 8080;
        server_name example.test;

        location / {
            root /srv/www/site;
            index index.html;
        }
    }
}
~~~

`user nginx nginx;` means: when the master has sufficient privileges, workers run with the **UID of account `nginx`** and the **GID of group `nginx`**. If the group name is omitted, Nginx defaults to a group matching the specified username. This user and group must exist on the system.

**Two common points of confusion:**

1. The `user` directive **does not determine the master's UID**. The master inherits its identity from how the service or Nginx command was launched; if the master already lacks root privileges, Nginx cannot switch workers to an arbitrary UID via this directive alone. In that case Nginx may emit a warning that the `user` directive is meaningful only when the master runs with superuser privileges.
2. There is no per-virtual-host `user`. **All `server` and `location` blocks within the same instance share the same pool of workers.** Placing two websites into two `server` blocks does not automatically isolate them by Unix account.

Normally, operators **should not** change workers to `root` to bypass permission errors. The right fix is identifying which resource workers need to access and granting narrowly scoped permissions to that resource.

### 1.3. Verify Processes Instead of Guessing from Config

On Linux, check the actual identities:

~~~bash
ps -eo pid,ppid,user,group,args | grep '[n]ginx'
~~~

Illustrative output:

~~~text
PID   PPID USER  GROUP  COMMAND
1000     1 root  root   nginx: master process /usr/sbin/nginx
1002  1000 nginx nginx  nginx: worker process
1003  1000 nginx nginx  nginx: worker process
~~~

`PPID` shows the parent–child relationship; `USER`/`GROUP` shows the displayed process identity. To inspect exact UID/GID and supplementary groups, check the status of a **worker PID**:

~~~bash
cat /proc/1002/status
~~~

The `Uid:`, `Gid:`, and `Groups:` lines are helpful when a process belongs to supplementary groups. Replace `1002` with the real worker PID; do not assume workers share the example's UID/GID.

For services managed by `systemd`, also inspect the unit:

~~~bash
systemctl cat nginx
systemctl show nginx -p User -p Group -p DynamicUser \
  -p RuntimeDirectory -p StateDirectory
~~~

A `User=` setting in `systemd`, if present, applies when **launching the master itself** per the unit configuration. It has a different meaning from the `user` directive inside Nginx. An empty `User=` field in the unit usually indicates `systemd` does not force a different user, though the final identity must still be verified from running processes.

## 2. Linux Permissions: Who Can Read, Write, and Traverse Paths?

### 2.1. Owner, Group, and Mode

Each traditional Unix file/directory has an **owner**, a **group**, and permission bits for three classes: owner, group, and others.

| Permission | For Regular Files | For Directories |
|---|---|---|
| `r` (read) | Read file contents | List entry names inside the directory |
| `w` (write) | Modify file contents | Create/delete/rename entries in the directory under matching conditions |
| `x` (execute/search) | Execute program if applicable | **Traverse the directory**, look up entries by name |
| `-` | Corresponding permission absent | Corresponding permission absent |

Example:

~~~text
drwxr-x--- root nginx /srv/www/site       # 0750
-rw-r----- root nginx /srv/www/site/index.html  # 0640
~~~

- Directory `0750`: owner has `rwx`, group has `r-x`, others have no permissions.
- File `0640`: owner has `rw-`, group has `r--`, others have no permissions.
- A worker belonging to group `nginx` can **enter the directory** and **read `index.html`**, without being able to modify the file.

A frequent source of errors is the `x` bit on directories: for a worker to open `/srv/www/site/index.html`, it must be able to **traverse every parent directory**: `/`, `/srv`, `/srv/www`, and `/srv/www/site`. Mode `0644` on the final file still will not help if a parent directory is locked at `0700` to another account.

Permission to read directory listings (`r`) differs from permission to access a known filename (`x`). When serving static files by specific path, workers typically need `x` on parent directories and `r` on the target file; they do not necessarily need permission to list entire directories.

### 2.2. Inspecting Effective Path Permissions

Useful commands:

~~~bash
namei -l /srv/www/site/index.html
ls -ld /srv /srv/www /srv/www/site
ls -l /srv/www/site/index.html
stat /srv/www/site/index.html
id nginx
~~~

`namei -l` breaks down every path component and shows owner, group, and mode. `id nginx` shows the account's system groups, though the effective groups of a running worker should still be checked if service configuration or session state differs.

To approximate testing as the worker account:

~~~bash
sudo -u nginx test -x /srv/www/site
sudo -u nginx test -r /srv/www/site/index.html
sudo -u nginx head -c 64 /srv/www/site/index.html
~~~

Running commands via `sudo -u nginx` is a helpful practical test. However, it does not replicate all worker constraints: supplementary groups, namespaces, chroot, `systemd` sandboxing, SELinux/AppArmor, or ACLs can introduce differences.

### 2.3. ACLs and Mandatory Policies

Beyond standard `rwx` bits, access can be governed by:

- **POSIX ACLs:** grant permissions to specific users/groups, inspectable via `getfacl /path/to/file` where supported.
- **SELinux:** access control policies can deny access even when owner/group/mode appear valid.
- **AppArmor:** profiles can restrict accessible paths or network capabilities.
- **`systemd` sandboxing:** options like `ProtectSystem=`, `ReadWritePaths=`, `RootDirectory=`, or separate namespaces can make paths inside the service differ from an interactive shell.
- **Mount options, container volumes, read-only root filesystems:** can prevent writes or cause paths to be absent.

Therefore, "I ran `chmod` and it still fails" does not prove Nginx is buggy: you must also inspect policies and the process execution context.

## 3. Assigning Permissions by Nginx Resource Type

Do not apply the same mode to every directory. Resources read at startup differ from resources workers need to write while handling requests.

| Resource | Who Typically Needs Access | Permission Pattern to Consider |
|---|---|---|
| Nginx config and `include` files | Master at startup/reload; admins when editing | Owned by root/admin; scoped read access; no worker write access |
| Static content files (`root`, `alias`) | Workers when serving requests | Directories with `x` and files with `r` for worker UID/GID; normally no `w` |
| TLS private keys | Key loader: usually master while reading config; dynamic cert loading may differ | Readable only by the user that genuinely needs it; protect as a secret, never world-readable |
| Access/error logs | Master may open/reopen files, workers write via opened file descriptors | Permissions matching startup/rotation mechanism; normally no world-write needed |
| Proxy cache, body/upload temp files | Workers and related Nginx processes handling requests | Directories writable by the process creating/modifying/deleting data |
| Backend Unix sockets | Workers connect to socket; backend creates and listens on socket | Connect permissions on the socket and `x` on parent directories |
| PID/runtime files | Master or process managed by service manager | Paths writable by the actual master identity |
| App directories with source code, sensitive configs | Only required services | Do not broaden permissions just to make Nginx start |

Permissions are checked **at the time of the operation**. For example, a root master can open logs before dropping privileges to workers; workers then write through the already-open file descriptors. That does not mean workers have permission to arbitrarily open, create, or delete files inside `/var/log/nginx`.

Some modules or configurations change when files are opened compared to the common pattern. When uncertain, observe which process receives `Permission denied` in logs and run targeted tests.

## 4. Example: Serving a Static Website with Low-Privilege Workers

Suppose Nginx runs workers as `nginx:nginx` and the website lives at `/srv/www/site`. The goal is for workers to **read** HTML without being able to **modify** content deployed by administrators.

First, verify the `nginx` group exists and workers belong to it; on commonly packaged Debian/Ubuntu systems, the equivalent name may be `www-data`.

Example creating a test website:

~~~bash
sudo install -d -m 0755 /srv/www
sudo install -d -o root -g nginx -m 0750 /srv/www/site

printf '<h1>Nginx permission demo</h1>\n' |
  sudo tee /srv/www/site/index.html >/dev/null

sudo chown root:nginx /srv/www/site/index.html
sudo chmod 0640 /srv/www/site/index.html
~~~

Also check `x` permissions on `/srv` and `/srv/www`. These commands do not intentionally alter bulk permissions of other system directories.

Example server configuration placed inside `http`:

~~~nginx
server {
    listen 8080;
    server_name example.test;

    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

Verification:

~~~bash
sudo nginx -t
curl -i -H 'Host: example.test' http://127.0.0.1:8080/
~~~

`nginx -t` validates config syntax and attempts to open certain required resources; it **does not** replace runtime worker permission checks for every file accessed during request handling. After editing configuration, reload using the appropriate operational mechanism (e.g., `sudo systemctl reload nginx` if the unit supports it) before sending requests. If the configuration is only illustrative and not installed on the machine, `curl` naturally will not yield the expected result.

### 4.1. Why Can a `0644` File Still Return 403?

Example permissions:

~~~text
drwx------ deploy deploy /srv/www
-rw-r--r-- root   root   /srv/www/site/index.html
~~~

Worker `nginx` lacks `x` on `/srv/www`, so it cannot traverse to `site/index.html` regardless of the final file being readable by others. The error log may record:

~~~text
open() "/srv/www/site/index.html" failed (13: Permission denied)
~~~

In this situation, grant **appropriate directory traverse permission** to the worker or its group; do not fix it with `chmod -R 777 /srv/www`. For read-only resources, broad write permissions are both unnecessary and introduce content-tampering risks.

### 4.2. Application Write Permissions Differ from Nginx Read Permissions

If a deployment system or application creates new files for the website, separate roles clearly:

- **Deploy/application account:** creates and updates content, holding write permissions where required.
- **Nginx worker account:** needs only read access or backend connectivity.
- **Upload directories:** if Nginx directly buffers body temp files, grant write permissions on the corresponding temp path; if the application stores uploads in its own backend, do not give Nginx write access to the entire application directory by default.

`umask` or default ACLs govern the mode of **newly created files**. Running `chmod` once on existing files does not guarantee future files will share the exact same permissions; design the deployment workflow so new files remain readable by workers.

## 5. TLS Keys and Differences Between Startup and Runtime

HTTPS example:

~~~nginx
server {
    listen 443 ssl;
    server_name secure.example.test;

    ssl_certificate     /etc/nginx/tls/site.crt;
    ssl_certificate_key /etc/nginx/tls/site.key;

    location / {
        root /srv/www/site;
    }
}
~~~

With certificates/keys specified via **static paths** in the privileged-master model, the master typically loads key material while reading configuration. You can protect the private key as follows if the root master is the process opening it:

~~~bash
sudo chown root:root /etc/nginx/tls/site.key
sudo chmod 0600 /etc/nginx/tls/site.key
~~~

Note two important exceptions:

1. If the **master runs non-root**, the master account must have read permission on the key at startup or reload. A `0600 root:root` file prevents that process from reading it.
2. With configurations using **variables in certificate/key paths** (for instance, selecting certificates by hostname at handshake), loading may happen **inside workers at runtime**. In that case, the worker user also needs appropriate access to the paths and secret files.

Never fix TLS errors by setting a private key to `0644` or copying keys into a public directory. Choose owner, group, or ACLs based on the process **that actually reads the key**. Also protect backups, volume mount permissions, and secret injection in containers; keys loaded into memory remain sensitive secrets.

Key permission failures typically appear **during `nginx -t`, startup, or reload**, before any client receives an HTTP response. If the TLS handshake succeeds yet the site returns 403, inspect web file permissions and access rules; those are two separate issues.

## 6. Reverse Proxy: TCP and Unix Sockets Have Different Permission Requirements

### 6.1. Backend over TCP

~~~nginx
upstream app_tcp {
    server 127.0.0.1:9000;
}

server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://app_tcp;
    }
}
~~~

Workers open network connections to the backend over TCP. Web file `rwx` permissions do not directly govern this connection; if blocked, inspect the backend process, address/port, firewall, network namespaces, and relevant SELinux/AppArmor policies. Nginx may return 502 when unable to connect, so read the error log to find the specific cause.

### 6.2. Backend over Unix Socket

With socket `/run/myapp/app.sock`, connectivity also depends on permissions of the socket and its parent directories.

~~~nginx
upstream app_unix {
    server unix:/run/myapp/app.sock;
}

server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://app_unix;
    }
}
~~~

An appropriate permission state on Linux might be:

~~~text
drwxr-x--- app nginx /run/myapp
srw-rw---- app nginx /run/myapp/app.sock
~~~

A worker in group `nginx` has permission to traverse the parent directory and connect to the socket per the configured mode. Set **owner/group/mode on the backend side that creates the socket** (or in a `systemd` socket unit) so permissions remain correct after every backend restart. Changing modes manually on a running socket is only a temporary fix and is lost when the socket is recreated.

Typical error in the error log:

~~~text
connect() to unix:/run/myapp/app.sock failed (13: Permission denied) while connecting to upstream
~~~

This is a **socket permission error**; do not change web directory permissions or remove `proxy_pass`. Conversely, `(111: Connection refused)` usually indicates no process is accepting connections on the socket even though the path exists. Distinguish the two cases.

If the backend application uses WebSocket or gRPC, backend access permissions remain part of the requirement even though protocol forwarding differs: WebSocket requires proper HTTP connection upgrade headers, while gRPC typically uses `grpc_pass`/HTTP/2. Getting protocol configuration right does not substitute for OS-level permissions.

## 7. Logs, Caches, and Temporary Directories: Where Workers Need Write Access

### 7.1. Access Log and Error Log

~~~nginx
http {
    log_format brief '$remote_addr "$request" $status $request_time';

    access_log /var/log/nginx/access.log brief;
    error_log  /var/log/nginx/error.log warn;

    server {
        listen 8080;
        # ...
    }
}
~~~

`access_log` and `error_log` paths may be opened by a privileged master, with workers writing through the inherited file descriptors. Thus, **workers writing logs does not prove the log directory grants write permissions to workers**.

When logs rotate, ensure the workflow creating new files and instructing Nginx to **reopen logs** is properly configured (e.g., via a reopen signal or `logrotate` integration). Changing owner/mode of the new log file without verifying the reopen mechanism can cause lost logs. Use the log management method suited to your package instead of setting `0777` on the log directory.

In containers, many setups set `error_log stderr` and `access_log /dev/stdout` for container log collection, avoiding the need for a filesystem-writable log directory.

### 7.2. Proxy Cache and Temporary Files

**Proxy caching**, request body buffering, and upstream response buffering can create files on the filesystem. Example:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/proxy
        levels=1:2
        keys_zone=appcache:10m
        max_size=256m
        inactive=30m;

    client_body_temp_path /var/lib/nginx/client_body;
    proxy_temp_path /var/lib/nginx/proxy_temp;

    upstream app {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_cache appcache;
            proxy_pass http://app;
        }
    }
}
~~~

In this configuration, request handling needs to create/write/delete files under those directories; ensure the user performing those operations has appropriate permissions, parent directories are traversable, and volumes are not mounted read-only. A `proxy_cache` config might not create files for every request, such as when responses are not cacheable.

With the illustrative `nginx` master/worker model, one option is provisioning dedicated cache/temp directories for that account:

~~~bash
sudo install -d -o nginx -g nginx -m 0750 /var/cache/nginx/proxy
sudo install -d -o nginx -g nginx -m 0750 /var/lib/nginx/client_body
sudo install -d -o nginx -g nginx -m 0750 /var/lib/nginx/proxy_temp
~~~

Parent directories must exist and allow traversal; exact structure also depends on packaging and sandboxing. In production, do not overwrite existing permissions of shared directories without knowing which processes use them.

**Grant write access selectively:** static site files may be `root:nginx` with mode `0640`; cache may belong to `nginx:nginx` with directory mode `0750`. This distinction is intentional: workers need to **read** one type of resource and **write** another.

## 8. When Master Does Not Run as Root: `systemd`, Containers, and Ports

### 8.1. Running Nginx Under an Unprivileged Account

A deployment can intentionally run **both master and workers** under a normal UID via `systemd` or containers. In that case:

- The `user` directive is no longer used to drop privileges from root; it is usually omitted from configs intended for non-root environments.
- The master must be able to read configurations and required TLS files.
- The master must be able to write the PID file and required startup resources; workers must be able to write cache/temp files and read web files.
- Prefer unprivileged ports such as `8080` or `8443`. Permission to bind privileged ports depends on kernel/capability settings in the environment; do not assume permission exists just because Nginx previously worked on port 443.
- If the container filesystem is read-only, writable runtime directories must be provided via appropriate volumes or mounts.

A minimal illustrative config for an environment with pre-created, properly permissioned directories:

~~~nginx
worker_processes auto;
pid /run/nginx/nginx.pid;
error_log stderr warn;

events {
    worker_connections 1024;
}

http {
    access_log /dev/stdout;
    client_body_temp_path /var/lib/nginx/client_body;
    proxy_temp_path /var/lib/nginx/proxy_temp;

    server {
        listen 8080;
        server_name localhost;
        root /srv/www/site;

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
~~~

In `systemd`, you can use **corresponding unit or override settings**, such as:

~~~ini
[Service]
User=nginx
Group=nginx
RuntimeDirectory=nginx
StateDirectory=nginx
~~~

`systemd` can create `/run/nginx` and `/var/lib/nginx` owned by the service identity. Real configurations must be coordinated with the distribution-provided unit, TLS, logging, sandbox options, and paths used by Nginx. Do not copy an illustrative override into a production service before verifying all needed paths and reload behavior.

### 8.2. Ports 80/443 Do Not Mean All Workers Must Run as Root

In the privileged-master model, the master can open listening sockets on 80/443 and let unprivileged workers accept and serve connections. In non-root environments, binding low ports depends on OS, namespaces, and capabilities like `CAP_NET_BIND_SERVICE`. Such mechanisms must be granted minimally and tested in the actual deployment environment.

Therefore, when HTTPS on 443 is needed, a suitable choice may be keeping startup privileges for the master while dropping worker privileges, or running Nginx completely non-root behind a load balancer/proxy forwarding 443 to 8443. Which approach to choose depends on the security and deployment model.

## 9. Permission Troubleshooting Workflow

When encountering 403, 502, or startup errors, pinpoint **the failing operation and the process performing it** before changing owner/mode.

### Step 1: Identify Process Identity and Constraints

~~~bash
ps -eo pid,ppid,user,group,args | grep '[n]ginx'
systemctl show nginx -p User -p Group -p ProtectSystem \
  -p ReadWritePaths -p RuntimeDirectory -p StateDirectory
~~~

`systemctl` applies when Nginx is managed by `systemd`; containers may not use `systemd`. If workers appear under an unexpected user, check both Nginx `user` and how the service was launched.

### Step 2: Read the Real Error Message

~~~bash
sudo nginx -t
sudo journalctl -u nginx -n 80 --no-pager
sudo tail -n 80 /var/log/nginx/error.log
~~~

Log paths vary by config, and running `nginx -t` with `sudo` may have different privileges from a non-root master launched by `systemd`. Cross-check logs from the actual failing run.

Example error groups:

| Symptom | Primary Suspect | What to Check |
|---|---|---|
| `open() ".../index.html" failed (13: Permission denied)` | Worker cannot read file or traverse parent directory | `namei -l`, owner/group/mode, ACLs, policies |
| 403 when accessing a directory | Missing index, blocked by access rule, or file/dir permissions | Error log, `index`, `autoindex`, `allow`/`deny`, `root`/`alias` |
| `connect() to unix:... failed (13: Permission denied)` | Worker cannot connect to backend socket | Socket mode/group, parent `x`, SELinux/AppArmor |
| `connect() ... failed (111: Connection refused)` | Backend not listening on socket/port | Backend status, socket/port, backend logs |
| `cannot load certificate key ... Permission denied` | Key-loading process cannot read TLS file | Master/worker UID per load mechanism, key and parent permissions |
| `mkdir() ... failed (13: Permission denied)` | Temp/cache/runtime parent directory lacks create permissions | Owner/group, parent mode, mounts, sandbox |
| `open() "...nginx.pid" failed (13: Permission denied)` | Master cannot write PID file | Master UID, `pid`, `RuntimeDirectory`, and sandbox |
| Logs stop recording after logrotate | New file/reopen lacks permissions or wrong reopen mechanism | New file owner, logrotate, reopen signal, error log |

**HTTP status codes are insufficient to classify the error.** 403 can also be caused by Nginx access rules or returned by the backend; 502 can result from malformed backend responses, dropped connections, or other errors. Always read the error log and compare `$upstream_status`/`$upstream_addr` if configured.

### Step 3: Inspect the Path and Verify Against Worker Identity

~~~bash
namei -l /srv/www/site/index.html
ls -ld /run/myapp
ls -l /run/myapp/app.sock
sudo -u nginx test -r /srv/www/site/index.html
~~~

If traditional permissions all look right yet `EACCES` persists, inspect ACLs and mandatory controls. On SELinux systems, check enforcement status and denial logs; on AppArmor systems, review active profiles and kernel/system logs. **Adjust policies or assign proper labels** per system documentation rather than disabling protections wholesale to hide errors.

### Step 4: Fix Only the Specific Resource and Reproduce the Request

For example, if workers lack `x` on a web directory, grant only appropriate traverse permission. If a socket is created by the backend with the wrong group, fix the backend configuration or socket unit. If non-root Nginx lacks temp write permissions, provision a dedicated runtime directory. After changes, re-test with **the exact same URI/Host and request path** that failed; for configuration changes, run syntax checks and reload via the appropriate mechanism.

Avoid three common wrong fixes: running all workers as root, running `chmod -R 777` on project directories, or granting broad read permissions to TLS private keys. Those approaches can make symptoms disappear while dangerously over-privileging access.

## 10. Real-World Scenarios to Distinguish

**Scenario A — Static files return 403 after a deploy.** `/` worked last week, but returns 403 after a new deployment. Workers are still `nginx`; new files belong to `deploy:deploy` with mode `0600`. Fix the deployment workflow's file creation rules or grant scoped read access to workers via group/ACLs. Merely running `chmod` on current files without fixing file creation causes the error to recur on the next deploy.

**Scenario B — HTTP backend is running, yet Nginx returns 502 over socket.** The app runs normally, but workers cannot connect to `/run/myapp/app.sock`. Error log shows `(13: Permission denied)`; the socket is recreated on every restart as `app:app` with `0600`. Fix owner/group/mode on the backend or socket-creating unit, ensuring parent directory permissions are suitable. Web files do not need touching.

**Scenario C — Moving Nginx into a non-root container.** Previously, a root master loaded a `0600 root:root` TLS key and wrote its PID to `/run/nginx.pid`. After running the container as a regular UID, startup fails because it cannot open the key or write the PID. Grant key read access to the appropriate permitted identity and place PID/runtime directories in writable paths, while also reviewing port and temp configs. Having `user nginx;` in the container's config does not automatically grant the master access permissions it needs.

**Scenario D — Access logs write normally, yet cache reports errors.** The log file may have been opened by the master at startup; writing logs via an open descriptor does not prove workers have permissions to create files under `/var/cache/nginx`. Inspect the cache directory, filesystem, and sandbox separately.

## 11. Self-Check Exercises

1. The master runs as `root` and workers run as `nginx`. Who typically reads `/srv/www/site/index.html` when an HTTP request arrives? Why does having a root master not automatically solve a worker's 403 error?
2. `index.html` has mode `0644`, but a parent directory is `0700 deploy:deploy`. What happens, and which command inspects it?
3. If two different `server` blocks run inside one Nginx instance, can you set a separate `user` for each server to isolate websites? Explain the limitation of the worker model.
4. Why does `sudo nginx -t` pass while a service running with `User=nginx` fails to start when reading a TLS key?
5. Compare `(13: Permission denied)` and `(111: Connection refused)` on a backend Unix socket. In which case do you inspect mode/owner first, and in which do you inspect the listening process first?
6. A config enables `proxy_cache`, yet workers lack write permissions on `/var/cache/nginx/proxy`. Which object's permissions will you change, and why do workers not need write permissions on the web directory?
7. After logrotate, the new access log file is owned by `root:root`. Can you immediately conclude workers will fail to write logs? Relate this to how the master opens/reopens file descriptors.
8. Design a least-privilege permission set for three paths: `/srv/www/site` (read-only content), `/var/cache/nginx/proxy` (writable cache), and `/etc/nginx/tls/site.key` (TLS key). Specify which process needs which operation and one practical verification method.

When practicing, record **master and worker UID/GID**, **modes of each path component**, **the denied operation**, **error log lines**, and **the adjusted permissions**. Those facts explain the root cause far more accurately than repeatedly guessing with `chmod`.
