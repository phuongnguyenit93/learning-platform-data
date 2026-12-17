# Removing the Default Configuration and Preparing a Minimal Practice Setup

## 1. Why Standardize the Configuration Before Practicing?

After installing Nginx, many distributions automatically enable a default virtual host. Visiting the server address may display the **Welcome to nginx!** page, yet that page does not prove your exercise configuration is being used. When you add a new `server` block while leaving the default config active, requests may keep hitting the old virtual host, causing confusion when testing `server_name`, `location`, `upstream`, or TLS.

This lesson belongs to the **Installation** chapter of the **NETWORK_PROXY_NGINX** module. The module's long-term goal is configuring Nginx as a web server and reverse proxy, organizing virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and error handling in front of backends. Before moving on to those features, we need an environment that is **minimal, runnable, easy to inspect, and easy to restore**.

In this lesson, "removing the default configuration" means **preventing the unwanted default virtual host from loading**, not uninstalling Nginx, deleting all of `nginx.conf`, or disabling needed modules.

### Expected Outcomes

Upon completion, learners will be able to:

1. Identify the exact main configuration file and active `include` files.
2. Distinguish common configuration layouts on Debian/Ubuntu, `conf.d`-based systems, and official Docker images.
3. Properly disable the default virtual host while keeping recovery straightforward.
4. Create an isolated practice server listening on **`127.0.0.1:8080`**, serving an HTML page and a `/healthz` endpoint.
5. Validate syntax, reload safely, verify HTTP responses and access logs, and troubleshoot common issues.
6. Understand why this minimal config is the starting point for adding reverse proxying, TLS, and advanced features in later lessons.

**Scope:** illustrative shell commands run in a Linux environment with Nginx installed and appropriate `sudo` privileges. If using containers or Nginx managed by another tool, apply equivalent principles using actual paths. Never copy file-modifying commands onto a production machine without clearly identifying which configs serve live traffic.

## 2. Right Mindset: How Does Nginx Load Configuration?

### 2.1. Main File and Included Files

On many Linux installations, the main file is `/etc/nginx/nginx.conf`. This file typically contains `events` and `http` blocks, where `http` in turn `include`s files defining virtual hosts.

~~~text
nginx (master process)
└── reads nginx.conf
    ├── process/events settings
    └── http { ... }
        ├── include .../conf.d/*.conf
        │   └── server { ... } blocks
        └── include .../sites-enabled/*
            └── server { ... } blocks
~~~

This diagram only illustrates **a common organization**. Nginx does not require every distribution to have both directories; which paths load depends on the actual `include` directives in the main file. Some installs omit `sites-available`, some use both groups, and some store configs at custom paths passed via `-c`.

Example of a virtual host file **included inside `http`**:

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name localhost;

    location / {
        return 200 "Hello from nginx\n";
    }
}
~~~

The snippet above contains only a `server` block. **Do not** wrap an extra `http { ... }` around it if the file is already included from inside `http`; doing so causes a configuration context error.

### 2.2. Why Does the Default Virtual Host Cause Confusion?

Nginx selects a `server` block based on the receiving IP/port, `listen`, request hostname, and default rules. When no hostname matches, Nginx uses the **default server** for the corresponding IP/port pair. A default server can be designated via `default_server`; otherwise, the first server loaded for that IP/port pair can assume the default role.

This creates three common situations:

- You add `lab.conf`, yet the browser still shows the Nginx welcome page: requests may be hitting the default virtual host on port 80.
- You configure `server_name example.test` yet access by IP: the hostname does not match, so requests fall into that port's default server.
- You add a duplicate `default_server` for the same IP/port pair: `nginx -t` may report duplicate default server.

**Never solve this by bulk-deleting files under `/etc/nginx`.** Always inspect the effective configuration and include paths before editing.

## 3. Identifying the Current State

### 3.1. Check Installation and Processes

Before making changes, run:

~~~bash
nginx -v
nginx -V 2>&1
sudo nginx -t
systemctl status nginx --no-pager
~~~

- `nginx -v` displays the Nginx version.
- `nginx -V` shows build options, which may include `--conf-path=...` pointing to the main file, as well as related modules/paths.
- `nginx -t` validates syntax and certain file/certificate conditions per the read config; it does not prove every request will route as desired.
- `systemctl status nginx` is helpful on Linux running `systemd`. Minimal containers may not use `systemd`.

A command to check listening HTTP ports on Linux:

~~~bash
sudo ss -ltnp
~~~

Look for ports `80`, `443`, and `8080` if present. If another process already uses `127.0.0.1:8080`, choose a different practice port and update your config and `curl` commands consistently.

### 3.2. Identify Which Files Are Actually Loaded

~~~bash
sudo nginx -T
~~~

`nginx -T` tests and prints the processed configuration along with included files, usually annotating the source path of each file. Look for `include`, `server {`, `listen`, and files defining the default virtual host.

**Note:** configuration output may contain sensitive details such as paths, secret headers, or tokens hardcoded in configs. Never post raw `nginx -T` output publicly.

You can read `/etc/nginx/nginx.conf` and inspect the `http` section to see where new files belong. Do not assume every machine includes both `sites-enabled/*` and `conf.d/*.conf`.

### 3.3. Common Path Map

| Environment | Common Location | Notes |
|---|---|---|
| Debian/Ubuntu with standard Nginx package | `/etc/nginx/sites-available/default` and symlink `/etc/nginx/sites-enabled/default` | Only files/symlinks under included paths participate in config; `sites-available` is usually a repository of inactive configs |
| Packaging using `conf.d` | `/etc/nginx/conf.d/*.conf` | Default filename may be `default.conf` or another name; check `nginx -T` |
| Official Docker Nginx image | `/etc/nginx/conf.d/default.conf` | Usually the image's default server; mount or replace the file within container scope |
| Self-built or custom deployments | Determined by `--conf-path` and `include` | Do not mechanically apply Debian/Ubuntu commands |

These locations are common patterns, **not guarantees for every version**. A host may run multiple Nginx instances or have another tool generating files; identify the right instance and configuration owner.

## 4. Choosing a Safe Strategy to Disable the Default Config

Before modifying anything:

1. Identify which default virtual host is loaded and whether it serves any real application.
2. Record/back up the current configuration to preserve a recovery path.
3. Prepare a new standalone server on port `8080`, avoiding collisions with ports `80/443` already in use.
4. Validate the new config and service status before opening external access.

### 4.1. Debian/Ubuntu: Removing the Symlink in `sites-enabled`

On machines where `/etc/nginx/sites-enabled/default` **is a symbolic link** to a file in `sites-available`, check:

~~~bash
ls -l /etc/nginx/sites-enabled/default
ls -l /etc/nginx/sites-available/default
~~~

Once confirmed this is the default virtual host to disable and the entry under `sites-enabled` is a symlink, remove the symlink:

~~~bash
sudo unlink /etc/nginx/sites-enabled/default
~~~

This removes only **one symlink path**, without deleting `/etc/nginx/sites-available/default`. To restore it later:

~~~bash
sudo ln -s /etc/nginx/sites-available/default /etc/nginx/sites-enabled/default
~~~

Recreate the symlink only if the target path does not already exist; if config was changed by another management tool, reconcile before restoring.

**Common mistake:** renaming the symlink to `default.disabled` while leaving it inside `sites-enabled`. If `nginx.conf` includes `sites-enabled/*`, the renamed file **still loads**. To disable it, remove the symlink or move it outside the included path.

If `sites-enabled/default` is a regular file instead of a symlink, **do not run the commands above by assumption**. Back up the file and verify the deployment setup before moving it out of the include area.

### 4.2. Systems Using `conf.d/*.conf`: Moving the File Out of the Include Directory

On systems where the active config contains `include /etc/nginx/conf.d/*.conf;`, the default file is often named `default.conf`. First confirm that exact name via `nginx -T` or direct path inspection.

Once certain the file is an unneeded sample virtual host, move it outside the included directory:

~~~bash
sudo mkdir -p /etc/nginx/lab-backup
sudo mv /etc/nginx/conf.d/default.conf /etc/nginx/lab-backup/default.conf
~~~

To restore the default config if needed:

~~~bash
sudo mv /etc/nginx/lab-backup/default.conf /etc/nginx/conf.d/default.conf
~~~

The `lab-backup` path lies outside the `conf.d/*.conf` glob, so the moved file will not be loaded by that include pattern. If `default.conf` does not exist, **do not create a dummy file or move another config based on guesswork**; locate the real file.

Keep an independent backup copy of the configuration before acting, especially on servers used in practice. On SELinux-enabled systems, moved files and new directories may require verifying or restoring appropriate security contexts before serving content.

### 4.3. Containers: Thinking Differently from a Linux Host

Nginx containers are frequently recreated from images. Editing files inside a running container can be lost when the container is replaced. In container environments, prefer managing config files in deployment source and mounting the right files into included paths, or building a controlled custom image.

If using the official image containing `/etc/nginx/conf.d/default.conf`, one approach is **replacing the config at that exact path in the image/container** with your practice server instead of letting two default servers compete for ports.

Another note: `127.0.0.1` **inside a container** listens only on that container's loopback. If access via Docker port publishing is needed, the server inside the container must listen on an interface reachable from the container network, e.g., `listen 8080;`, while the host port can be restricted via `-p 127.0.0.1:8080:8080`. The config example in the next section uses loopback to protect a lab on a **Linux host**, so adjust it when moving into a container.

## 5. Creating a Minimal Practice Setup on a Linux Host

The goal is creating a stable Nginx instance with:

- HTTP port **`127.0.0.1:8080`**: accessible only directly from the machine running Nginx.
- Static page served from `/srv/nginx-lab/www`.
- Endpoint `/healthz` returning plain text `ok` without needing a backend.
- Zero reliance on TLS certificates, public DNS, upstreams, or external services.

This setup is sufficient to learn how `server` and `location` work; reverse proxy, TLS, caching, and WebSocket/gRPC configs will be added gradually in later lessons.

### 5.1. Create the Directory and Test Page

On the Linux practice machine:

~~~bash
sudo mkdir -p /srv/nginx-lab/www

sudo tee /srv/nginx-lab/www/index.html >/dev/null <<'HTML'
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Nginx Lab</title>
</head>
<body>
  <h1>Nginx lab sẵn sàng</h1>
  <p>Trang này được phục vụ bởi virtual host thực hành.</p>
</body>
</html>
HTML

sudo chmod 755 /srv/nginx-lab /srv/nginx-lab/www
sudo chmod 644 /srv/nginx-lab/www/index.html
~~~

These commands set standard read/traverse permissions on the lab directories so Nginx workers can locate and serve the file. The parent directory `/srv` must also permit path traversal; inspect existing permissions and avoid altering shared directory permissions unnecessarily. In environments with ACLs or SELinux, Unix modes may not be the only condition; also check policies and contexts if encountering `403 Forbidden`.

Never use `chmod 777` to solve permission errors. Never place secrets, tokens, or internal files inside public directories.

### 5.2. Practice Virtual Host Content

Create **one** configuration file with the following content:

~~~nginx
server {
    listen 127.0.0.1:8080 default_server;
    server_name localhost;

    root /srv/nginx-lab/www;
    index index.html;

    access_log /var/log/nginx/nginx-lab.access.log;
    error_log  /var/log/nginx/nginx-lab.error.log warn;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

Explanation:

| Directive | Role |
|---|---|
| `listen 127.0.0.1:8080 default_server` | Listens on loopback port 8080; this server is the default for that IP/port pair |
| `server_name localhost` | Declares the intended hostname for this server |
| `root /srv/nginx-lab/www` | Root directory for mapping requests to file paths |
| `index index.html` | File served when a request targets a directory containing an index |
| `location = /healthz` | Exact match; returns response directly from Nginx without backend or reading `index.html` |
| `location /` | Prefix location for remaining URLs; checks file, directory, and returns 404 if missing |
| `access_log`, `error_log` | Separates practice logs for easier correlation of responses and errors |

`server_name` is **not** an access control mechanism; access restriction in this example comes primarily from `127.0.0.1` used in `listen`.

**Why omit `upstream`, TLS, WebSocket, or gRPC for now?** The goal of this baseline step is confirming Nginx reads the right server block and serves static HTTP. Adding too many dependencies now makes it harder to distinguish setup errors from backend or certificate issues.

### 5.3. Placing the File on Debian/Ubuntu

If `nginx.conf` includes `/etc/nginx/sites-enabled/*` inside `http`, create the file in `sites-available` and activate it via symlink:

~~~bash
sudo tee /etc/nginx/sites-available/nginx-lab.conf >/dev/null <<'NGINX'
server {
    listen 127.0.0.1:8080 default_server;
    server_name localhost;

    root /srv/nginx-lab/www;
    index index.html;

    access_log /var/log/nginx/nginx-lab.access.log;
    error_log  /var/log/nginx/nginx-lab.error.log warn;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
NGINX

sudo ln -s /etc/nginx/sites-available/nginx-lab.conf \
    /etc/nginx/sites-enabled/nginx-lab.conf
~~~

Create the symlink once; if the destination path already exists, inspect/compare it before deciding to replace it. Nginx loads the file only when `sites-enabled/*` is indeed the included path.

### 5.4. Placing the File on `conf.d/*.conf` Systems

On systems with `include /etc/nginx/conf.d/*.conf;`, create **one file** `/etc/nginx/conf.d/nginx-lab.conf` containing the exact `server` block from Section 5.2.

Example opening the file with an editor:

~~~bash
sudoedit /etc/nginx/conf.d/nginx-lab.conf
~~~

Paste the config snippet from Section 5.2, save, and validate syntax before reloading. Do not use both `sites-enabled` and `conf.d` on the same machine if doing so loads **the same server block** twice.

If the machine uses a configuration management system (Ansible, Helm, package hooks, container builds, etc.), update the config source managed by that system so changes are not overwritten on the next deployment.

## 6. Validating Syntax and Applying Configuration

### 6.1. Validate Before Reloading

~~~bash
sudo nginx -t
~~~

A successful result typically contains lines with similar meaning to:

~~~text
nginx: the configuration file ... syntax is ok
nginx: configuration file ... test is successful
~~~

These two lines confirm Nginx can read and parse the configuration. They **do not guarantee** port `8080` is free when binding, HTML files are readable under all security policies, or HTTP responses match expectations. Always verify after applying.

If `nginx -t` fails, **do not reload**. Read the exact error message and path/line number first.

### 6.2. Reload If Nginx Is Already Running

On `systemd`-based systems:

~~~bash
sudo systemctl reload nginx
~~~

If the service is not yet running, once config validation passes, start it with:

~~~bash
sudo systemctl start nginx
~~~

In environments without `systemd` where the right Nginx instance is already running, use `nginx -s reload` with appropriate privileges. Avoid launching a second Nginx instance accidentally when the port is already held by the current process.

**Reload** asks Nginx to re-read config and gradually transition requests to new workers via its built-in mechanism. If config is invalid, Nginx typically refuses to apply the new config; still inspect messages and verify the service after reloading. **Restart** affects active connections differently and is unnecessary for this routine config step.

### 6.3. Test Directly with `curl`

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/khong-ton-tai
~~~

Expected:

- `GET /`: HTTP **200**, containing title `Nginx Lab` and string `Nginx lab sẵn sàng` in the HTML.
- `GET /healthz`: HTTP **200**, body `ok`.
- `GET /khong-ton-tai`: HTTP **404**.
- Requests to another port, such as `80`, are **not** testing this virtual host.

To explicitly test the `Host` header and avoid confusion with another named virtual host:

~~~bash
curl -i -H 'Host: localhost' http://127.0.0.1:8080/healthz
~~~

Check the process listening on the port:

~~~bash
sudo ss -ltnp '( sport = :8080 )'
~~~

The `ss` filter syntax above can vary by tool version. If the filter fails, run `sudo ss -ltnp` and search for `:8080`.

### 6.4. Inspect Logs When Needed

~~~bash
sudo tail -n 30 /var/log/nginx/nginx-lab.access.log
sudo tail -n 30 /var/log/nginx/nginx-lab.error.log
~~~

The access log usually records entries after the `curl` commands. The error log may remain empty if no errors at level `warn` or higher occurred; that is normal. In containers, logs are commonly directed to `stdout`/`stderr` instead of these files.

Do not assume failure just because the error log has no new lines. Conversely, HTTP 200 alone does not prove you hit the right server if multiple virtual hosts exist. Cross-check **port, `Host`, response body, and access log** together.

## 7. Troubleshooting Common Errors

| Symptom | Likely Cause to Inspect | Resolution |
|---|---|---|
| Still seeing "Welcome to nginx!" | Hitting port 80/default server; lab file not included; different `Host` header | Use exact URL `http://127.0.0.1:8080/`; check `nginx -T`, `listen`, symlinks, and response |
| `nginx -t` reports `unknown directive` or `directive is not allowed here` | Typo or `server` placed in wrong context | Check reported line; snippet file must be included inside `http` |
| `duplicate default server` | Two `server` blocks declare `default_server` for the same IP/port | Find duplicate `listen` directives in active config and remove unintended duplicates |
| Reload reports `bind() ... address already in use` | Port already occupied by a process, or competing `listen` configs | Run `ss -ltnp`; pick another port and update test commands |
| `403 Forbidden` on `/` | Directory/file permissions, SELinux/ACL, missing index, or another policy | Check error log, verify per-directory permissions, `index`, and security contexts |
| `404 Not Found` on `/` | Wrong `root`, missing `index.html`, or request entered another server | Check `/srv/nginx-lab/www/index.html`, `location`, and `nginx -T` |
| `curl: (7) Failed to connect` | Nginx not running / not bound to 8080, or wrong network namespace | Check service status and `ss`, especially when Nginx runs in a container |
| `curl` works on host but fails from other machines | `listen 127.0.0.1:8080` accepts loopback only | Intended for local lab; redesign listen/firewall/TLS before exposing on network |
| Edited file yet response unchanged | Edited non-included file, forgot reload, or deployment overwrote it | Check `nginx -T` and reload time; identify authoritative config source |
| `nginx -t` reports unable to create log | Log directory missing or invalid permissions/SELinux | Check path, master/worker write access, and log directory context |
| `No such file or directory` on symlink | Target file deleted/renamed or broken symlink | Check `ls -l` and real path, recreate symlink once original file is verified |

### Case 1: Disabled File Still Gets Loaded

Suppose the main configuration contains:

~~~nginx
include /etc/nginx/sites-enabled/*;
~~~

You rename `sites-enabled/default` to `sites-enabled/default.bak`. Because `*` matches **`.bak` files too**, Nginx still reads it. The fix is moving the file outside the included directory or removing the symlink, then running `nginx -t` and reloading. Renaming the extension only works if the `include` pattern actually excludes it—for example, `*.conf` will not match `.bak`.

### Case 2: Running Right Config Yet Missing HTML

`nginx -t` can pass when the config points to `root /srv/nginx-lab/www;` even if `index.html` does not exist yet. With `location / { try_files $uri $uri/ =404; }`, directory URI resolution interacts with `index`; if index is absent, depending on processing flow it may return 403 instead of 404. Therefore, inspect the error log and actual files rather than deducing a single status code solely from `try_files`.

### Case 3: Two Environments Both Listening on `127.0.0.1`

An Nginx service on the Linux host and an Nginx instance inside a container live in **different network namespaces**. `127.0.0.1:8080` inside the container is not the host's `127.0.0.1:8080`. Access from the host requires configuring port publishing and an appropriate `listen` address inside the container. This issue is often mistaken for a `location` or firewall error.

## 8. How to Roll Back to the Previous Configuration

In labs, rollback should be planned from the very beginning.

**If using Debian/Ubuntu with the default symlink** and the original file was not modified:

1. Verify `/etc/nginx/sites-enabled/default` currently does not exist.
2. Remove the symlink `/etc/nginx/sites-enabled/nginx-lab.conf` **if it is indeed the symlink you created**.
3. Recreate the symlink `/etc/nginx/sites-available/default` → `/etc/nginx/sites-enabled/default`.
4. Run `sudo nginx -t`; reload only if validation passes.

**If using `conf.d`** and you moved `default.conf` to `/etc/nginx/lab-backup/`:

1. Move `nginx-lab.conf` outside the include pattern or remove it after confirming it is indeed the lab file you created.
2. Move `/etc/nginx/lab-backup/default.conf` back to `/etc/nginx/conf.d/default.conf`.
3. Run `sudo nginx -t` and reload when valid.

If the server previously served another website before the lab, restore **the exact initial state**, including ports, domains, symlinks, and tool-managed files. Never delete real application content just to make Nginx "clean."

The static page in `/srv/nginx-lab/www` can be kept for subsequent lessons. Removing that directory is separate and not required to roll back configuration.

## 9. Expanding from the Minimal Setup

Once the three requests `/`, `/healthz`, and a non-existent path return expected results, you have a reliable baseline to extend layer by layer:

~~~text
Current step
  localhost:8080
       │
       ├─ /healthz → Nginx returns 200
       └─ /        → files in /srv/nginx-lab/www
                         │
Next steps              ├─ add location /api/ → proxy_pass to backend
                        ├─ add upstream → load balance multiple backends
                        ├─ enable HTTPS with valid certificates
                        ├─ configure access control / limit_req / logging
                        └─ test caching, WebSocket, and gRPC as needed
~~~

**Optional configuration example for a later lesson**, to be added only when an HTTP backend is running on `127.0.0.1:9000`:

~~~nginx
# Place inside the active server block.
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

In this example, since `proxy_pass` has **no URI appended after the address**, original URIs like `/api/users` are normally forwarded intact to the backend. To strip the `/api/` prefix, understand the URI rewrite rules when `proxy_pass` includes a path component rather than guessing trailing slashes.

Do not add this snippet into the minimal lab before a backend exists: it introduces unnecessary `502 Bad Gateway` errors for an installation verification goal.

## 10. Self-Check Exercises

### Exercise 1: Identify the Actually Effective Path

A machine has `/etc/nginx/sites-available/nginx-lab.conf`, yet `nginx -T` does not display its contents. The browser still shows the default page.

**Question:** What might be missing? Which steps should you check?

**Answer hint:** Files in `sites-available` are not necessarily included. Check the `include` pattern in `nginx.conf`, symlinks in `sites-enabled`, and reload status; do not edit `server_name` before confirming the file is loaded.

### Exercise 2: Distinguish Listener Errors from Location Errors

`curl http://127.0.0.1:8080/healthz` fails to connect, whereas `curl http://127.0.0.1:80/` returns the Nginx page.

**Question:** What should you check first?

**Answer hint:** Check processes and listening ports via `ss -ltnp`, effective configuration, `nginx -t` output, and reload/start state. The request has not reached `location` matching yet, so do not jump to editing `location = /healthz` logic.

### Exercise 3: Default Config Still Loads

`nginx.conf` uses `include /etc/nginx/sites-enabled/*;`. You rename `default` to `default.off` inside the same directory.

**Question:** Why are you still getting the default page?

**Answer hint:** The `*` pattern still matches `default.off`. Remove the symlink or move the file outside the include path, then test/reload.

### Exercise 4: Verifying Results

One learner runs only `sudo nginx -t` and concludes the lab is complete. Another runs `curl` requests and inspects logs as well.

**Question:** Why does the second approach provide stronger evidence?

**Answer hint:** `nginx -t` validates the config being read, whereas `curl` verifies runtime behavior: ports, server selection, served files, status codes, and endpoints. Access logs confirm requests reached the intended server.

### Exercise 5: Planning Rollback

You prepare to move `/etc/nginx/conf.d/default.conf` to a backup directory and load `nginx-lab.conf`. Write down the sequence of steps to take if `nginx -t` reports an error.

**Answer hint:** Do not reload; read the error message and fix the new file first. If restoration is needed, move the lab file outside the include path, restore the default file to its original path, run `nginx -t`, and reload when valid. Do not delete the backup before finishing verification.

## 11. Takeaways

- "Removing the default configuration" means **disabling the included sample virtual host**, not deleting the main config file or uninstalling Nginx.
- Paths and file loading behavior **depend on distribution/instance**; use `nginx -V` and `nginx -T` to confirm the actual config sources.
- With `sites-enabled/*`, renaming a file to `.disabled` may **fail** to disable it; remove the symlink or move it outside the include path.
- A good lab starts on a dedicated loopback port without backends/TLS; verify with `nginx -t`, reload, `curl`, and logs.
- Always have a rollback path before modifying virtual hosts. Only after the minimal baseline runs reliably should you add `location` proxying, `upstream`, TLS, caching, and more complex operational policies.
