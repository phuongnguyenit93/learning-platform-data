# Nginx Fails to Start: Syntax Errors, Missing Modules, Busy Ports, and Permissions

## 1. Identifying the Exact Error Type Before Fixing

When Nginx fails to start, systemd may report `service failed`, a container may exit immediately after creation, the master process may fail to appear, or Nginx may run without listening on the expected port. These manifestations have different causes. Before modifying the system, determine whether the process can start, whether the configuration loads, whether the listener can bind, and whether the process has sufficient permissions to access resources.

Four core failure categories:

1. **Syntax and context:** missing semicolons, mismatched block braces, misspelled directive names, directives placed in the wrong context, or wrong file includes.
2. **Modules:** binary missing a module, dynamic module not loaded, wrong module file path, or version/ABI incompatibility.
3. **Ports and addresses:** another process is listening, another Nginx instance is running, binding the wrong IP, or conflicting IPv4/IPv6 listeners.
4. **Permissions and resources:** unable to read configs/certificates/keys, unable to open log/PID/temp/cache paths, lacking privileges to bind privileged ports, or blocked by SELinux/AppArmor/systemd/container policies.

A service can pass syntax validation and still fail to start because the port is occupied or systemd runs a different binary/config than the manual test command.

```mermaid
flowchart TD
    A["Nginx fails to start"]
    B["Collect exit status and error log"]
    C{"Does nginx -t succeed?"}
    D["Fix syntax, include, context, or module"]
    E{"Bind/listener error?"}
    F["Identify process holding port and bind address"]
    G{"Permission/open/read/write error?"}
    H["Check user, path, ACL, and security policy"]
    I["Check binary, service unit, and resources"]
    J["Start via the proper service manager"]
    K["Verify process, listener, and request"]
    A --> B --> C
    C -->|No| D --> C
    C -->|Yes| E
    E -->|Yes| F --> E
    E -->|No| G
    G -->|Yes| H --> G
    G -->|No| I --> J --> K
```

This lesson belongs to the **Troubleshooting** chapter of the **NETWORK_PROXY_NGINX** module. The module covers configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and error diagnostics in front of backends.

**Learning Objectives:**

- Collect the right logs, exit status, and configuration actually used by the service.
- Read and fix syntax, include, directive, and context errors.
- Distinguish unbuilt modules, unloaded modules, and binary-incompatible modules.
- Identify the process or listener occupying a port/IP.
- Diagnose read permissions for certificates/keys and access to log, PID, cache, and temporary paths.
- Distinguish Unix permissions from SELinux/AppArmor and systemd/container restrictions.
- Restore the service with verification and a rollback plan.

## 2. Collecting Evidence Before Making Changes

Do not start by deleting PID files, killing processes, or arbitrarily changing ports. Record the time of failure, command executed, exit code, and the first meaningful message in the error log.

### Identifying the Service and Binary

On Linux using systemd:

```bash
sudo systemctl status nginx --no-pager -l
sudo systemctl cat nginx
sudo journalctl -u nginx -b --no-pager -n 100
command -v nginx
nginx -v
nginx -V
```

These commands show whether the service is active/failed, unit configuration, `ExecStart`/`ExecStartPre`/`ExecReload`, `PIDFile`, overrides, and the binary in `PATH`. The unit name may vary depending on package or environment.

`nginx -v` prints the version; `nginx -V` prints configure arguments and build options, which helps identify modules, prefixes, and default paths. If the unit invokes the binary by absolute path, use that exact binary for testing.

### Testing the Configuration

```bash
sudo nginx -t
sudo nginx -T
```

- `nginx -t` checks syntax and attempts to open files referenced in the configuration.
- `nginx -T` performs the same check and prints the configuration along with loaded include files.
- `nginx -T` output may contain secrets written directly in the config; inspect before sharing.

If the service uses a custom config file or prefix, pass the exact flags from `ExecStart`:

```bash
sudo /usr/sbin/nginx -t -c /etc/nginx/nginx.conf -p /etc/nginx/
```

Do not conclude the service uses the default config simply because `nginx -t` without arguments succeeded.

### Reading the Error Log

A common location is `/var/log/nginx/error.log`, though `error_log` may point elsewhere or to stderr/syslog:

```bash
sudo tail -n 100 /var/log/nginx/error.log
sudo journalctl -u nginx -b --no-pager -n 100
```

Read the first error line related to the current startup attempt, then inspect surrounding lines. If the log file has no new entries, check the `error_log` path, journal, and service stderr. Errors opening the error log itself may appear in the journal instead of the expected file.

| Message | Investigation Direction |
| --- | --- |
| `unexpected }` / `unexpected end of file` | Block braces or include file structure |
| `directive is not allowed here` | Directive placed in the wrong context |
| `unknown directive` | Misspelled name, missing module, version, or edition |
| `dlopen() ... failed` | Dynamic module failed to load |
| `bind() ... address already in use` | Port/IP is already used by another process |
| `permission denied` | File/path permissions, ACLs, or security policy |
| `cannot load certificate` | Certificate, key, format, path, or permissions |
| `open() ... failed` | File does not exist or cannot be accessed |
| `getpwnam() failed` | Configured user does not exist |

## 3. Syntax, Include, and Context Errors

Nginx uses a block structure. Directives end with a semicolon; blocks open with curly braces and close with curly braces. A single missing character can cause subsequent lines to be parsed incorrectly.

### Missing Semicolon or Brace

Example error:

```nginx
server {
    listen 80
    server_name app.example.test;

    location / {
        root /var/www/app;
}
```

This example is missing a semicolon after `listen 80` and missing the closing brace for `server`. The parser may report where the error was detected rather than the exact line that caused it.

How to fix:

1. Run `nginx -t`.
2. Read the file name and line number in the message.
3. Inspect several lines before and after that position.
4. Balance blocks and check semicolons.
5. Re-run `nginx -t` after fixing.

Valid configuration:

```nginx
server {
    listen 80;
    server_name app.example.test;

    location / {
        root /var/www/app;
    }
}
```

### Directive Placed in the Wrong Context

Main contexts include `main`, `events`, `http`, `server`, `location`, and `stream`. Each directive is only permitted in specific contexts.

For example: `worker_processes` belongs in the `main` context; `worker_connections` belongs in `events`; `upstream` and `log_format` belong in `http`; `proxy_pass` usually resides in `location`.

Incorrect:

```nginx
http {
    server {
        location / {
            worker_processes auto;
        }
    }
}
```

Correct:

```nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    server {
        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

When encountering `directive is not allowed here`, look up the directive's valid context in the corresponding module documentation. Do not move directives around by guessing.

### Wrong or Duplicate Includes

Example:

```nginx
http {
    include /etc/nginx/conf.d/*.conf;
}
```

Check the include path, master read permissions, whether the glob matches files, whether a file is included twice, and whether blocks in child files are in the right context. Do not declare the same server block in both `nginx.conf` and `conf.d` if the main file already includes that directory. Two `default_server` directives on the same listener can cause `nginx -t` to fail.

If `nginx -t` succeeds but the service still fails, compare the binary in `PATH` against `ExecStart`, the config file against `-c`, the `-p` prefix, PID path, user/group, and service environment.

## 4. Missing Modules or Binary-Incompatible Modules

A directive may be valid in one Nginx build yet report `unknown directive` in another binary because the module was not built or not loaded.

### Distinguishing Module Types

- **Static modules:** compiled into the binary; do not require `load_module`.
- **Dynamic modules:** separate `.so` files; must be loaded via `load_module` before using their directives.
- **Modules absent from the package/binary:** require installing a compatible module package or building a binary that includes that module.

Use `nginx -V` to inspect configure arguments. Common build options include:

```text
--with-http_ssl_module
--with-http_v2_module
--with-http_stub_status_module
--with-stream
--with-stream_ssl_module
--add-module=...
--add-dynamic-module=...
```

Do not assume every package builds the same set of modules. Check the directive documentation to determine the required module and version.

### Loading Dynamic Modules

Example:

```nginx
load_module modules/ngx_http_image_filter_module.so;

worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # HTTP configuration
}
```

`load_module` must be in the `main` context, outside `events`/`http`/`server`, and declared before configurations using the module's directives. Relative paths resolve against the Nginx prefix; use absolute paths if ambiguity must be eliminated.

Verify:
- Whether the `.so` file exists.
- Whether the master process has read permissions on the file and traverse permissions on parent directories.
- Whether the module matches the CPU architecture and ABI/build version.
- Whether the module has shared library dependencies.
- Whether the configuration file is actually loaded by the service.

### Binary-Incompatible Module Errors

The message `module is not binary compatible` typically indicates the module was built with a different version/configuration than the running binary. Do not rename files or copy modules from an arbitrary machine.

1. Record `nginx -v` and `nginx -V` of the running binary.
2. Identify the package/repository or build pipeline providing Nginx.
3. Install the module from the matching compatible package/version/build.
4. If building from source, use the matching source version and configure arguments.
5. Run `nginx -t` using the exact binary/config.
6. Only start/reload after validation succeeds.

`unknown directive` can also come from typos, wrong context, an older version, or directives belonging to NGINX Plus. For instance, active upstream `health_check` belongs to NGINX Plus; it cannot be enabled by adding an arbitrary OSS module.

## 5. Port Already in Use or Bind Address Does Not Exist

Bind errors often appear in the error log:

```text
bind() to 0.0.0.0:80 failed (98: Address already in use)
still could not bind()
```

Error codes and wording depend on the operating system. Common causes:
- Apache, Caddy, HAProxy, or another service is listening on port 80/443.
- Another Nginx master is already running.
- Two services/containers publish the same host port.
- Nginx binds an IP no longer assigned to the machine.
- Overlapping IPv4/IPv6 or wildcard listeners.
- An old process has not stopped or the service was started twice.

### Identifying the Process Holding the Port

On Linux:

```bash
sudo ss -ltnp
sudo ss -ltnp 'sport = :80'
sudo ss -ltnp 'sport = :443'
```

If `lsof` is available:

```bash
sudo lsof -nP -iTCP:80 -sTCP:LISTEN
sudo lsof -nP -iTCP:443 -sTCP:LISTEN
```

Read the PID/process name and identify the service owning the process:

```bash
ps -fp <PID>
sudo systemctl status <service-name> --no-pager
```

Do not kill a process just because it holds a port. Determine whether it is a valid service and which service is designed to own the port.

### Choosing a Remediation

- If the other service is no longer needed, stop it via its service manager and confirm the port is released.
- If both services must run, separate ports/IPs or place one reverse proxy/LB as the entry point.
- If Nginx runs in a container, inspect host port mappings.
- If Nginx listens on a specific IP, verify the IP is assigned to an interface.
- If running multiple Nginx instances, each instance needs its own config, prefix, PID, and log paths.

Multiple server blocks declaring `listen 80` to serve multiple hostnames is normal. A duplicate default server error differs from a bind conflict: `nginx -t` can detect duplicate default servers before opening sockets; `address already in use` typically appears at start/reconfigure when actually opening listeners.

### IPv4 and IPv6

Example:

```nginx
server {
    listen 0.0.0.0:80;
    server_name app.example.test;
}

server {
    listen [::]:80;
    server_name app.example.test;
}
```

Inspect listeners with `ss -ltnp` and interface addresses with `ip address`. IPv6 socket behavior depends on `ipv6only` and the operating system. Avoid blindly adding IPv4/IPv6 wildcards when a service already occupies one side.

If the log records `Cannot assign requested address`, check whether the IP in `listen` exists on the host and is ready at service startup time. For dynamically assigned IPs, coordinate `network-online` and service startup ordering.

## 6. File, Directory, and Certificate Permission Errors

Nginx needs different permissions at different stages. The master typically reads configurations, opens listeners, certificates, logs, and PID files; workers read static content and write temporary/cache files when needed. Identify which process is accessing the file and which read/write operation is denied.

### Unix Permissions and Parent Directories

Common errors:

```text
open() "/var/log/nginx/error.log" failed (13: Permission denied)
cannot load certificate "/etc/nginx/tls/site.pem": BIO_new_file() failed
mkdir() "/var/cache/nginx/proxy_temp" failed (13: Permission denied)
```

Check owner/group, mode, ACLs, symlinks, and execute/search permissions on every parent directory:

```bash
namei -l /etc/nginx/tls/site-fullchain.pem
namei -l /etc/nginx/tls/site-key.pem
ls -l /etc/nginx/tls/
id nginx
```

The username `nginx` is an example; distributions may use `www-data` or another user. The `user` directive sets the user/group for worker processes, not necessarily meaning the master runs as that user.

### Certificates and Private Keys

The master must read certificates and private keys when starting or loading TLS configs. Private keys must be protected while still allowing the right master/service to read them.

Check:
- `ssl_certificate` points to the right PEM and has the proper leaf/intermediate chain.
- `ssl_certificate_key` points to the matching private key.
- Files exist, are in valid format, and are not truncated.
- Master read permission and parent directory traverse permissions.
- Whether the key has a passphrase and how the deployment supplies it.
- Whether SELinux/AppArmor permits reading the path.

Do not fix with `chmod -R 777`. Do not make private keys readable by all users. Grant least-privilege permissions and keep secrets out of repositories/logs.

### Log, PID, and Temporary/Cache Paths

Related directives:
- `error_log`/`access_log`: master opens log files as configured.
- `pid`: master must create/update the PID file and write to its parent directory.
- `client_body_temp_path`, `proxy_temp_path`, `fastcgi_temp_path`: workers must write temporary files during buffering.
- `proxy_cache_path`: requires permissions to create/write cache files and directories.
- `root`/`alias`: workers must read files and traverse static content directories.

Example creating cache directories after verifying the actual worker user/group and paths:

```bash
sudo install -d -o nginx -g nginx -m 0750 /var/cache/nginx/proxy_temp
sudo install -d -o nginx -g nginx -m 0750 /var/cache/nginx/proxy_cache
```

Do not mechanically apply example owners/modes to system directories.

If the log reports `getpwnam("nginx") failed`, the user in the `user` directive does not exist or NSS cannot resolve it:

```bash
getent passwd nginx
getent group nginx
```

Replace `nginx` with the configured user/group. Use the standard package account instead of creating arbitrary users.

## 7. SELinux, AppArmor, and Operating System Policies

Unix permissions may allow access while SELinux/AppArmor still denies it. When logs show `Permission denied` despite correct owner/mode, inspect policy enforcement.

### SELinux

```bash
getenforce
sudo ausearch -m AVC -ts recent
sudo journalctl -t setroubleshoot --since '-10 min' --no-pager
ls -Z /etc/nginx/tls/
ls -Zd /var/cache/nginx
```

If AVC records Nginx being blocked from reading certificates, binding ports, or writing cache, check file contexts/types against the distribution's policy. For custom paths, you may need to define a file context and run `restorecon`. Do not disable SELinux as a default fix.

### AppArmor

```bash
sudo aa-status
sudo journalctl -k --since '-10 min' --no-pager
```

Look for denials related to the Nginx executable/profile and blocked paths. Update the profile with least-privilege permissions and reload the profile per distribution procedures. Do not disable production profiles just to bypass errors.

### systemd Sandboxing

The unit may restrict filesystems/capabilities via `ProtectSystem`, `ReadWritePaths`, `PrivateTmp`, `NoNewPrivileges`, or `CapabilityBoundingSet`. Paths with valid Unix permissions can still be blocked by the sandbox.

```bash
sudo systemctl cat nginx
sudo systemctl show nginx -p User -p Group -p ProtectSystem -p ReadWritePaths -p CapabilityBoundingSet
```

If cache writes are needed in a read-only path, add only the exact path to `ReadWritePaths` in an appropriate drop-in. After editing a unit, run `daemon-reload` then restart per procedure; prefer overrides rather than editing vendor units.

## 8. Privileged Ports and Resource Limits

### Ports Below 1024

On Linux, binding ports below 1024 typically requires special privileges. Common Nginx packages run the master as root to bind ports 80/443 and drop privileges for workers. If running Nginx entirely as an unprivileged user, logs may report `permission denied` on bind.

Options:
- Run the service via the standard unit/package with appropriate master privileges.
- Use an unprivileged port like 8080 and let an LB/container runtime publish the public port.
- Grant `CAP_NET_BIND_SERVICE` if architecture permits and package upgrade handling of capabilities has been evaluated.

Do not run workers as root just to fix binding. Master and workers have distinct roles and privilege levels.

### File Descriptor and Process Limits

When a machine exhausts file descriptors or process limits, Nginx may fail to open logs/sockets/files or spawn workers. Signs include `Too many open files` or `fork() failed`.

```bash
ulimit -n
sudo systemctl show nginx -p LimitNOFILE -p TasksMax
sudo journalctl -u nginx -b --no-pager -n 100
```

If limits need raising, adjust the unit override or OS limits based on actual connection/file descriptor counts. `worker_connections` cannot usefully exceed the process file descriptor limit; account for client sockets, upstream sockets, logs, and open files.

### Stale PID Files and Multiple Masters

Do not delete a PID file just because it exists. First verify whether the PID corresponds to a live process:

```bash
cat /run/nginx.pid
ps -fp "$(cat /run/nginx.pid)"
pgrep -a nginx
```

If the PID file points to a running master, the service may already be active and another start command creates a conflict. If the PID does not exist, verify no other master shares the same prefix/config/PID path before cleaning up the stale file per procedure.

Do not run `systemctl start nginx` concurrently with manual `nginx` commands sharing the same listeners/PID file. When multiple instances are needed, each must have its own ports, config, prefix, PID, and log paths.

## 9. Starting Nginx in systemd

Systemd may report `service start failed` even though the root error lies inside Nginx. Check both Nginx and the unit:

```bash
sudo systemctl cat nginx
sudo systemctl status nginx --no-pager -l
sudo journalctl -xeu nginx --no-pager
sudo nginx -t
```

Cross-check:
- Which binary `ExecStart` calls and whether `-c`/`-p` are set.
- Whether `ExecStartPre` runs `nginx -t` with the right config.
- Whether `Type` and `PIDFile` match how Nginx runs.
- Whether the unit has drop-in overrides.
- Which user/group the service runs as.
- Whether writable paths are blocked by a read-only sandbox.

After fixing the root cause:

```bash
sudo nginx -t
sudo systemctl start nginx
sudo systemctl status nginx --no-pager -l
sudo journalctl -u nginx --since '-2 min' --no-pager
```

If the service is already active, use reload per procedure instead of starting another instance. If start fails, do not loop restarts repeatedly; collect fresh logs and address the cause.

If `LimitNOFILE`, `ReadWritePaths`, or capabilities must change, create a drop-in with `systemctl edit nginx`. After changing the unit:

```bash
sudo systemctl daemon-reload
sudo systemctl restart nginx
sudo systemctl status nginx --no-pager -l
```

Restarting can disrupt active connections; production should use reload or appropriate rolling maintenance.

## 10. Starting in Docker and Kubernetes

### Docker

An Nginx container often exits immediately when the config is invalid or the main process terminates. Check:

```bash
docker ps -a
docker logs --tail 100 nginx-container
docker inspect nginx-container
docker exec nginx-container nginx -t
```

`docker exec` only works while the container is running. If the container has exited, you can inspect the same image with corresponding config/secret mounts in an isolated environment without accidentally running the live service.

Common causes:
- A bind mount overwrites `nginx.conf` with a malformed or empty file.
- Certificates/keys mounted at the wrong path or with wrong permissions.
- Host ports 80/443 already published by another process/container.
- Container runs non-root yet tries to bind a privileged port.
- Read-only root filesystem while Nginx needs to write PID, logs, or temp/cache.
- Entrypoint/command overrides fail to launch Nginx as expected.

Fix the source of truth such as the image, volume, or deployment manifest; do not temporarily edit files inside a container if they will be overwritten.

### Kubernetes

```bash
kubectl get pods -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --previous
kubectl logs <pod-name> -n <namespace>
```

Check Events, exit code, `CrashLoopBackOff`, ConfigMap/Secret mounts, `securityContext`, container ports, and readiness/liveness probes. If the Pod has not created the container yet, `describe` and Events are more informative than logs.

Common causes:
- ConfigMap contains invalid content or mounts the wrong key/path.
- Secret is missing or the private key is unreadable by the container user.
- `runAsNonRoot` is set while the image tries to bind a privileged port or write restricted paths.
- `readOnlyRootFilesystem: true` while PID/temp/cache/log paths have not been moved to writable volumes or `/tmp`.
- Liveness/startup probes hitting the wrong path/port can cause kubelet to restart the container; failing readiness probes normally only mark the Pod Not Ready and remove it from traffic endpoints without restarting the container.
- `securityContext`/Pod Security policies block capabilities or filesystem access.

Distinguish between a container failing to start because the Nginx process exits and a running container failing its readiness probe.

## 11. Lab: Diagnosing Four Common Startup Failures

The lab uses Linux/staging with administrative privileges. Create a separate config copy and do not modify production files. The lab config must have dedicated PID and log paths so it does not collide with production Nginx masters or logs. Introduce one fault at a time, record the message, fix the cause, and re-run `nginx -t`.

Example standalone lab skeleton:

```nginx
pid /tmp/nginx-lab.pid;
error_log /tmp/nginx-lab-error.log;

events {
    worker_connections 128;
}

http {
    access_log /tmp/nginx-lab-access.log;

    server {
        listen 127.0.0.1:18080;
        server_name lab.example.test;
        location / {
            return 200 "lab ok\n";
        }
    }
}
```

### Step 1 — Syntax Error

In the lab file, remove the semicolon after a directive:

```nginx
server {
    listen 8080
    server_name lab.example.test;
    return 200 "ok\n";
}
```

Run:

```bash
sudo nginx -t -c /etc/nginx/nginx-lab.conf
```

Read the reported file/line, restore the semicolon, and re-validate.

### Step 2 — Directive from an Unavailable Module

Use a directive from a module not built/loaded in the lab binary. Run `nginx -t` and record `unknown directive`. Then:
- Inspect `nginx -V`.
- Confirm the required module and edition/version.
- If it is a dynamic module, check the `.so` file and `load_module`.
- Only install/build a compatible module and re-test.

Do not intentionally load `.so` files of unknown origin or copy them from another binary/version.

### Step 3 — Port Already Busy

Start a lab HTTP server on port 18080, then configure lab Nginx to also listen on that port:

```bash
sudo ss -ltnp 'sport = :18080'
sudo nginx -t -c /etc/nginx/nginx-lab.conf
sudo nginx -c /etc/nginx/nginx-lab.conf
```

`nginx -t` may still succeed because ports are usually only bound when Nginx actually starts. On start, observe `bind() ... address already in use`. Stop the lab service holding the port properly or change the lab Nginx port, then retry.

### Step 4 — Access Permissions

In the lab config, reference a certificate or log path that does not exist or cannot be read. Run `nginx -t` and observe `cannot load certificate` or `open() failed`. Fix the path and least-privilege permissions. If Unix permissions are correct yet access is still denied, check SELinux/AppArmor.

### Step 5 — Verifying Final State

```bash
sudo nginx -t -c /etc/nginx/nginx-lab.conf
sudo ss -ltnp
curl -i http://127.0.0.1:18080/
```

Confirm the right process, port, and response. After the lab, stop only the lab instance with `sudo nginx -s quit -c /etc/nginx/nginx-lab.conf`, verify the lab PID has exited, and revert test files/ports. Do not stop production Nginx running on other ports.

## 12. Quick Diagnostic Reference Table

| Symptom/Log | Common Cause | Next Check |
| --- | --- | --- |
| `unexpected }` | Extra brace or mismatched closing block | Inspect structure upward from the reported line |
| `unexpected end of file` | Missing brace or incomplete include file | Inspect blocks and include files |
| `directive is not allowed here` | Wrong context | Look up valid contexts for the directive |
| `unknown directive` | Typo, missing module, unsupported version/edition | `nginx -V`, `load_module`, and directive docs |
| `dlopen() ... failed` | Missing dynamic module, wrong path, or missing dependency | Check `.so`, parent directories, dependencies, and permissions |
| `module is not binary compatible` | Module build does not match binary | Use package/build with matching version and configure arguments |
| `bind() ... address already in use` | Port/IP bound by another process | `ss -ltnp`, `lsof`, and port-owning service |
| `Cannot assign requested address` | Listen IP does not exist on host | `ip address` and network startup order |
| `permission denied` binding 80/443 | Process lacks privileges/capabilities | Master identity, service unit, and capabilities |
| `open() ... Permission denied` | Unix permissions, ACLs, SELinux/AppArmor, or sandbox | `namei -l`, audit logs, unit restrictions |
| `cannot load certificate` | Wrong path, PEM format, key, chain, or permissions | `openssl x509`, `namei -l`, and key/cert files |
| `getpwnam() failed` | User/group in config does not exist | `getent passwd` and `getent group` |
| `mkdir() ... failed` | Temp/cache path missing or unwritable | Owner, mode, ACLs, and filesystem policy |
| `Too many open files` | File descriptor limit too low or exhausted | `ulimit -n` and `LimitNOFILE` |
| `fork() failed` | Process/task limit or resource exhaustion | `TasksMax`, memory, and process limits |
| Service active but not listening | Wrong port/address, different config, or listener undeclared | `nginx -T`, `ss -ltnp`, and `curl` |
| PID/process conflict | Master already running or overlapping instances | `pgrep -a nginx`, PID file, and service manager |
| Container exits immediately | Nginx test/start failed, wrong config mount or entrypoint | `docker logs` and `inspect` |
| Pod `CrashLoopBackOff` | Process exited, config/secret/probe/securityContext error | `describe`, `logs`, and Events |

### Standard Handling Sequence

1. Record the command, timestamp, exit status, and service/container identity.
2. Read the journal/error log before editing.
3. Confirm the binary, config path, and prefix actually used by the service.
4. Run `nginx -t` with the exact binary and flags.
5. Fix syntax/context/include errors first.
6. Check static/dynamic modules, version, and edition for `unknown directive` or `dlopen`.
7. Check port/IP binds if config test passes but start fails.
8. Check permissions on files, directories, certificates, keys, PID, logs, and temp/cache paths.
9. Check SELinux/AppArmor, systemd sandboxes, or container security contexts.
10. Start via the proper service manager and verify process/listener/response.

## 13. Self-Check Exercises and Suggested Answers

**Exercise 1.** What is `nginx -t` used for?

*Hint:* Validates syntax and tries opening referenced files. It does not prove Nginx can bind every port at startup.

**Exercise 2.** Why can `nginx -t` succeed while `systemctl start nginx` still fails?

*Hint:* Port occupied, bind IP does not exist, service uses a different binary/config, missing privileges, or blocked by systemd/container policy.

**Exercise 3.** Does `unknown directive` always mean a missing module?

*Hint:* No. It can be a typo, wrong context, older version, or a directive belonging to NGINX Plus.

**Exercise 4.** Distinguish static modules from dynamic modules.

*Hint:* Static modules are built into the binary; dynamic modules are separate files requiring a compatible `load_module`.

**Exercise 5.** Why should you not copy `.so` files from another Nginx machine?

*Hint:* Version, configure arguments, ABI, architecture, or dependencies may differ, making the module incompatible.

**Exercise 6.** How do you find the process occupying port 443?

*Hint:* Use `ss` or `lsof`, then identify the service owning that PID.

**Exercise 7.** Do two server blocks both declaring `listen 80` necessarily cause a port-busy error?

*Hint:* No. That is normal for serving multiple virtual hosts; errors could be a duplicate default server or an external process holding the socket.

**Exercise 8.** Why is `chmod -R 777 /etc/nginx` the wrong fix?

*Hint:* Overly broad permissions can expose private keys and allow unauthorized config modification; apply least-privilege permissions.

**Exercise 9.** Unix permissions are right, yet Nginx still gets `Permission denied`. What do you check?

*Hint:* SELinux AVCs, AppArmor denials, systemd sandboxing, container read-only filesystems, and ACLs.

**Exercise 10.** Which process must read the private key when Nginx starts?

*Hint:* The master process loads TLS configs and opens certificates/keys; permissions must be granted to the appropriate master/service context.

**Exercise 11.** Why should you not immediately delete the PID file when service start fails?

*Hint:* The PID may point to a running master; deleting the file can make the service manager lose track of the process and spawn overlapping instances.

**Exercise 12.** What should you check first for a container in `CrashLoopBackOff`?

*Hint:* `kubectl describe`, Events, current/previous logs, ConfigMap/Secret mounts, command/entrypoint, and `securityContext`.

**Exercise 13.** Nginx cannot write proxy cache even though the process is running. Where do you check?

*Hint:* `proxy_cache_path`, cache directory owner/mode, worker user, ACLs, and filesystem policies.

**Exercise 14.** When `nginx -t` succeeds, what is the next verification step?

*Hint:* Start/reload via the proper service manager, inspect journal/process/listener, and send real requests to endpoints.

## 14. Service Recovery Checklist and Conclusion

- [ ] Recorded command, exit code, timestamp, and first error message.
- [ ] Confirmed actual service name, binary, config path, and prefix.
- [ ] Read `systemctl status`, `journalctl`, or container/Pod logs.
- [ ] Ran `nginx -t` using the exact binary and flags the service uses.
- [ ] Checked syntax, braces, semicolons, includes, and directive contexts.
- [ ] Checked static/dynamic modules, version, edition, build flags, and ABI.
- [ ] Used `ss`/`lsof` to identify the process owning ports and listener addresses.
- [ ] Distinguished multiple virtual hosts on the same port from duplicate default servers or bind conflicts.
- [ ] Checked owner, group, mode, ACLs, and directory traverse permissions.
- [ ] Verified certificate, private key, log, PID, cache, and temp paths.
- [ ] Checked SELinux/AppArmor and systemd/container sandboxes if permission is still denied.
- [ ] Checked privileged ports, capabilities, file descriptors, and process limits.
- [ ] Avoided killing processes, deleting PID files, or widening permissions before identifying the cause.
- [ ] Started via the proper service manager and verified master/workers and listeners.
- [ ] Sent test requests, read access/error logs, and kept a rollback plan.

**Conclusion:** Nginx failing to start is usually caused by invalid configuration, missing/incompatible modules, unbindable sockets, or insufficient permissions to access required resources. `nginx -t` is the first step to rule out config syntax issues, but it must be combined with verifying the service's exact binary/config, reading journal/error logs, checking listeners, and inspecting runtime permissions. Address each cause individually with minimal changes, then verify master/worker processes, ports, and live requests before considering the service restored.

### Official References

- [NGINX — Command-line parameters](https://nginx.org/en/docs/switches.html): `-t`, `-T`, `-c`, `-p`, and command-line flags.
- [NGINX — Core functionality](https://nginx.org/en/docs/ngx_core_module.html): `load_module`, `error_log`, `pid`, `user`, processes, and worker settings.
- [NGINX — Building nginx from Sources](https://nginx.org/en/docs/configure.html): configure arguments and building modules.
- [NGINX — Installing nginx](https://nginx.org/en/docs/install.html): installing and managing binaries.
- [NGINX — Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): configuration structure, server blocks, and processes.
- [systemd — systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html): `status`, `cat`, `show`, `start`, `reload`, and `daemon-reload`.
- [systemd — systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): user, filesystem sandboxes, and process restrictions.
- [Docker — Troubleshoot containers](https://docs.docker.com/engine/containers/troubleshoot/): inspecting container logs and status.
- [Kubernetes — Debugging Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/): `describe`, events, and container logs.
