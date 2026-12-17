# Directory Layout for Configuration, Logs, Static Content, and Temporary Files in Nginx

When installing Nginx, learners often see paths like `/etc/nginx/nginx.conf`, `/var/log/nginx/`, `/usr/share/nginx/html/`, or `/var/cache/nginx/`. They do not serve the same function: some paths hold **configuration**, some hold **content returned to clients**, some hold **request processing trails**, and some hold **temporary data or caches**. Understanding this separation helps you deploy virtual hosts, reverse proxies, TLS/HTTPS, and caching, and troubleshoot issues without editing the wrong directory.

This lesson belongs to the **Installation** chapter of the `NETWORK_PROXY_NGINX` module, aimed at practicing Nginx as a web server and reverse proxy in front of backends, covering `location` routing, `upstream`, load balancing, TLS, WebSocket, gRPC, access control, rate limiting, and logging. The main scope of this lesson is **file and directory layout and operations on Linux systems**; paths vary depending on distribution, package, build options, and containers.

After this lesson, you will be able to:

- Identify exactly **where Nginx reads configuration from** using built-in tools.
- Distinguish `nginx.conf`, virtual host files, `include`d files, certificates, and PID files.
- Organize, inspect, and protect **static content** directories mapped via `root` or `alias`.
- Locate access/error logs, explain rotation, and observe requests flowing through a reverse proxy.
- Distinguish **request body/response temporary files** from **response-storing caches**; recognize permission errors and full-disk issues.

## 1. First: There Is No Single Directory Tree for Every Nginx

Nginx installed via `apt` or `dnf`, compiled from source, or run in Docker may use the exact same directives while carrying **different default paths**. The following table shows **common conventions**, not a mandatory contract:

| Deployment Type | Common Main Config | Virtual Hosts / Includes | Common Default Static Content | Common Logs |
| --- | --- | --- | --- | --- |
| Debian/Ubuntu, OS package | `/etc/nginx/nginx.conf` | `/etc/nginx/sites-available/`, `sites-enabled/`, `conf.d/` | `/var/www/html/` depending on package/site | `/var/log/nginx/` |
| RHEL/Fedora and similar RPM packages | `/etc/nginx/nginx.conf` | `/etc/nginx/conf.d/*.conf` | `/usr/share/nginx/html/` | `/var/log/nginx/` |
| Official Nginx container image | `/etc/nginx/nginx.conf` | `/etc/nginx/conf.d/*.conf` | `/usr/share/nginx/html/` | Usually mapped to stdout/stderr; check actual config and image |
| Compiled from source with default prefix | `/usr/local/nginx/conf/nginx.conf` | Designed by the installer | `/usr/local/nginx/html/` | `/usr/local/nginx/logs/` |

Several conditions cause the table above to vary:

- Third-party packages may choose different paths from OS packages.
- Launch commands can override the config path with `-c` and the prefix with `-p`.
- `root`, `alias`, `access_log`, `error_log`, and temp paths can be placed **anywhere appropriate** given process permissions.
- `sites-available` and `sites-enabled` are **packaging/distribution conventions**, not two directories Nginx scans automatically.
- Temporary data may live under `/var/lib/nginx/`, `/var/cache/nginx/`, or another path depending on build and configuration.

Therefore, **investigate the actual running Nginx instance**, instead of guessing solely from the OS name.

### 1.1. Three Essential Commands

```bash
# Inspect version, modules, and compile-time paths
nginx -V

# Validate syntax and basic validity of the loaded configuration
sudo nginx -t

# Print the main configuration and contents of all read include files
sudo nginx -T
```

The `nginx -V` command typically prints a `configure arguments` section, where you may see:

```text
--prefix=/usr/share/nginx
--conf-path=/etc/nginx/nginx.conf
--error-log-path=/var/log/nginx/error.log
--http-log-path=/var/log/nginx/access.log
--pid-path=/run/nginx.pid
--http-client-body-temp-path=/var/lib/nginx/body
--http-proxy-temp-path=/var/lib/nginx/proxy
```

**This is an example of output format**, not a set of values present on every machine. Read your system's actual values; some packages only print options passed at build time.

`nginx -T` is helpful for finding out exactly which files are included and which directives sit in `http`, `server`, or `location`. It may display private paths, static headers, or sensitive information appearing in config files; share only inspected output with sensitive details redacted.

If the machine runs multiple instances, the `nginx` command in `PATH` may not be the binary or configuration file of the traffic-serving instance. In that case, cross-check **binary, startup flags, PID, and service configuration** of the target instance before concluding.

## 2. Map of On-Disk Data Areas

A typical layout on a Linux machine can be pictured as follows:

```text
/etc/nginx/                     ← configuration (read at startup/reload)
├── nginx.conf                  ← main configuration
├── mime.types                  ← file extension → Content-Type map
├── conf.d/                     ← included *.conf files
│   ├── app.conf
│   └── static.conf
├── sites-available/            ← present on some distros; stores site configs
├── sites-enabled/              ← present on some distros; usually contains symlinks
├── snippets/                   ← shared config snippets (if organized this way)
└── certs/                      ← illustrative location for TLS cert/key; may be elsewhere

/srv/nginx-lab/public/          ← static content selected via root
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
└── images/
    └── logo.svg

/var/log/nginx/                 ← access/error logs if configured to write to files
├── access.log
├── error.log
├── nginx-lab-access.log
└── nginx-lab-error.log

/var/lib/nginx/                 ← example temporary area; path varies
├── body/
└── proxy/

/var/cache/nginx/               ← example proxy cache storage if enabled
└── api-cache/

/run/nginx.pid                  ← runtime PID file; some systems use another path
```

Four categories easily confused:

1. **Configuration** controls how Nginx handles traffic; saving a config file does not automatically take effect for workers.
2. **Static content** consists of resources Nginx reads to send to clients, mapped by `root`/`alias`. It does not need to live under `/etc/nginx/`.
3. **Logs** are operational data written during processing; they typically grow with requests/errors and require rotation or shipping to a log collector.
4. **Temp/cache files** are runtime-generated data; they have different lifecycles, size limits, and write permissions from static content. Do not treat them as long-term document storage.

## 3. Configuration: Main File and Include Chain

### 3.1. `nginx.conf` Does Not Have to Hold Every Virtual Host

Nginx configuration is organized into **contexts**. The following example illustrates structure without requiring you to overwrite the installed package's `nginx.conf`:

```nginx
# Illustrative excerpt of nginx.conf structure
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    access_log /var/log/nginx/access.log combined;
    error_log  /var/log/nginx/error.log warn;

    include /etc/nginx/conf.d/*.conf;
}
```

Here:

- The **main** context (top level) holds `worker_processes` and may hold `pid`.
- The **events** context controls connections and events, e.g., `worker_connections`.
- The **http** context holds global HTTP settings, `log_format`, cache zones, `upstream` blocks, and `server` blocks.
- The **server** context defines listening ports, hostnames, TLS, logging, and routing.
- The **location** context selects how URI groups are handled: serving files, reverse proxying, access control, caching, etc.

A `/etc/nginx/conf.d/app.conf` file included **inside `http`** can contain `upstream` and `server`. Placing a directive in an invalid context causes `nginx -t` to fail with an error like "directive is not allowed here".

Nginx only processes files **actually reached in the include chain**. Creating `/etc/nginx/conf.d/app.conf` has no effect if `nginx.conf` does not include that path or matching glob. Likewise, files placed in `sites-available` are not enabled automatically; on systems using that convention, there usually must be a corresponding symlink in `sites-enabled` and an `include` pointing to it.

### 3.2. Splitting Configuration for Maintainability

You can organize files by responsibility:

| File/Directory | Suitable Responsibility | Example |
| --- | --- | --- |
| `nginx.conf` | Global settings, `events`, `http`, `include` paths | `worker_processes`, `log_format`, `include conf.d/*.conf` |
| `conf.d/app.conf` | Dedicated virtual host/app and upstreams | `server_name`, `location /api/`, `proxy_pass` |
| `snippets/*.conf` | Reusable config fragments, intentionally included | Common proxy headers or TLS settings |
| `mime.types` | Maps resource MIME types | `.css` → `text/css`, `.js` → appropriate MIME type |
| Certificate directory | Certificate chain and private key for HTTPS | `fullchain.pem`, `privkey.pem` |

Paths and filenames in the table are organizational conventions. Splitting files **does not change the scope** of directives: an `include` snippet is still evaluated in **the context where it is invoked**.

### 3.3. Relative Paths and the Nginx Prefix

Nginx has the concept of a **prefix path** (see `--prefix` at build time and `-p` at runtime). Many directives accept relative paths, such as `logs/error.log` or `html`, in which case the path is resolved relative to the prefix or the directive's specific rules. Conversely, paths starting with `/` are absolute paths on Linux.

Example:

```nginx
# Relative path form: affected by prefix
error_log logs/error.log warn;

# Absolute path form: location explicitly specified
error_log /var/log/nginx/error.log warn;
```

For predictable operations, use **absolute paths for site content, logs, certificates, and temp/cache** in deployment examples, and verify which prefix the running binary uses. Do not copy relative paths from one machine to another assuming they point to the same location.

## 4. Organizing Virtual Hosts and Reverse Proxies in Config Files

Suppose you want Nginx to accept requests for `nginx-lab.example`, serve static files under `/static/`, and forward `/api/` to two internal backends. In an environment with `include /etc/nginx/conf.d/*.conf;` inside the `http` context, you can place the following in a **site configuration file**.

```nginx
# Example: /etc/nginx/conf.d/nginx-lab.conf
# This file is included inside the http {} context

upstream app_pool {
    server 127.0.0.1:8081;
    server 127.0.0.1:8082;
    keepalive 16;
}

server {
    listen 80;
    server_name nginx-lab.example;

    root /srv/nginx-lab/public;
    index index.html;

    access_log /var/log/nginx/nginx-lab-access.log combined;
    error_log  /var/log/nginx/nginx-lab-error.log warn;

    location / {
        try_files $uri $uri/ =404;
    }

    location /static/ {
        try_files $uri =404;
    }

    location /api/ {
        proxy_pass http://app_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

The paths in this example perform **very different** jobs:

- `root /srv/nginx-lab/public;` is where **files are read for static content requests**. For instance, `GET /static/app.css` looks up `/srv/nginx-lab/public/static/app.css`.
- `access_log` and `error_log` are where **runtime events are recorded**, not sources of content returned to browsers.
- `proxy_pass http://app_pool;` routes `/api/` over the network to the backend. Backend content does not have to live inside `/srv/nginx-lab/public`.
- `keepalive 16` in `upstream` defines a per-worker cache of idle upstream connections, not a disk path or maximum concurrent connection limit.

In this example, `proxy_pass` has **no trailing URI part**; Nginx typically forwards the original `/api/...` URI to the backend (unless rewrite/internal redirect handling alters the URI). Do not infer prefix stripping merely by looking at folder names.

### 4.1. Separating Config Files, Source Code, and Application Data

A manageable deployment structure might look like:

```text
/etc/nginx/conf.d/nginx-lab.conf      # Nginx reads configuration
/srv/nginx-lab/public/index.html      # Nginx reads to serve file
/srv/nginx-lab/public/static/app.css  # Nginx reads to serve file
/srv/nginx-lab/private/               # Not mapped directly via root/alias
/var/log/nginx/nginx-lab-access.log   # Nginx writes logs if configured
```

Do not place private keys, passwords, `.env` files, backup files, or internal configs inside the document root. If clients do not need to download a resource, avoid placing it under the publicly served directory tree. Filesystem permissions are still necessary even when URI blocking rules exist.

## 5. Static Content: Understanding `root` and `alias` Precisely

This is the source of many "I copied the file to the right folder but Nginx still returns 404" errors.

### 5.1. `root`: Appending URI to the Root Path

Example:

```nginx
server {
    listen 80;
    server_name static.example;
    root /srv/web/public;

    location /images/ {
        try_files $uri =404;
    }
}
```

Mapping:

| Request URI | File Nginx Looks Up via `root` |
| --- | --- |
| `/index.html` | `/srv/web/public/index.html` |
| `/images/logo.png` | `/srv/web/public/images/logo.png` |
| `/images/icons/menu.svg` | `/srv/web/public/images/icons/menu.svg` |

With `root`, the URI portion remains part of the filesystem path.

### 5.2. `alias`: Replacing the URI Prefix with Another Path

Example:

```nginx
location /downloads/ {
    alias /srv/releases/;
}
```

When a client requests `/downloads/app.zip`, Nginx looks for `/srv/releases/app.zip`, **not** `/srv/releases/downloads/app.zip`. In a prefix location like this, the matching trailing `/` on `/downloads/` and `/srv/releases/` keeps the mapping clear.

| Directive | URI `/downloads/app.zip` | File Path |
| --- | --- | --- |
| `root /srv/releases;` in `location /downloads/` | Keeps the `/downloads/` prefix | `/srv/releases/downloads/app.zip` |
| `alias /srv/releases/;` in `location /downloads/` | Replaces `/downloads/` with the alias directory | `/srv/releases/app.zip` |

`alias` is a convenient mechanism, but requires care when combined with regex locations, variables, and access control rules. Start with clear prefix locations, test each real URI, and never point a broad alias at a directory containing confidential data.

### 5.3. Read Permissions, Parent Paths, and 403

Nginx workers must have **file read** permission and **traverse permission through every parent directory** along the path to read static content. Read permission on `app.css` does not help if the worker cannot traverse `/srv/nginx-lab/public`.

Factors to inspect when seeing `403 Forbidden`:

- Filesystem permissions and owner/group on the file **and its parent directories**.
- The actual user/group the Nginx worker runs as; could be `www-data`, `nginx`, or another UID.
- SELinux/AppArmor or sandbox constraints if used by the system.
- Whether a matching index file exists; Nginx may return 403 when a directory is requested without an index file and directory listing is off.
- Whether `deny`, `auth_basic`, access control rules, or another location overrides access.

You can check on a Linux machine:

```bash
# Replace paths with actual resources
ls -ld /srv /srv/nginx-lab /srv/nginx-lab/public
ls -l /srv/nginx-lab/public/index.html
namei -l /srv/nginx-lab/public/index.html

# Inspect Nginx processes; worker account may differ from master account
ps -eo user,pid,ppid,comm | grep nginx
```

Avoid fixing this with `chmod -R 777`. Set proper read and traverse permissions for the worker account, keep write permissions for the content deployment account, and avoid giving the web server write access to all code/configs unnecessarily.

## 6. Logs: Access, Error, Actual Destinations, and Lifecycle

### 6.1. Access Log Records Requests; Error Log Records Events and Errors

```nginx
http {
    log_format upstream_trace
        '$remote_addr "$request" status=$status '
        'rt=$request_time upstream=$upstream_addr '
        'urt=$upstream_response_time';

    server {
        listen 80;
        server_name logs.example;

        access_log /var/log/nginx/logs-example-access.log upstream_trace;
        error_log  /var/log/nginx/logs-example-error.log warn;

        location /api/ {
            proxy_pass http://127.0.0.1:8081;
        }
    }
}
```

`log_format` belongs in the `http` context; `access_log` can be placed in `http`, `server`, or `location` (with corresponding scope). `error_log` can be placed in appropriate contexts and specifies the log level.

The two log types answer different questions:

| Data | What Is It For? | Example Indicators |
| --- | --- | --- |
| **Access log** | Who called which URL, response status, timings, which upstream was used | `GET /api/users`, `200`, `$request_time`, `$upstream_addr` |
| **Error log** | File, upstream, socket, timeout, runtime config errors, warnings | `permission denied`, `no live upstreams`, `upstream timed out` |

An HTTP 404 may still appear in the access log; that does not mean Nginx necessarily writes a matching error log entry. Logging depends on `log level`, directive placement, and request conditions.

### 6.2. Logs Might Not Reside in `/var/log/nginx`

In containers, the official Nginx image commonly uses symlinks from access/error log paths to `/dev/stdout` and `/dev/stderr`. The container runtime/orchestrator then collects them, e.g. via:

```bash
docker logs <nginx-container-name>
```

On `systemd`-managed hosts, service start/stop information can also be retrieved using:

```bash
journalctl -u nginx
```

However, `journalctl` **does not automatically replace** access logs configured to write to files. Deployments may also send logs to `syslog` or a centralized pipeline. When "no logs appear," check directives and the collection environment before concluding Nginx is not recording requests.

### 6.3. Log Rotation and Write Permissions

Logs grow continuously with traffic. On many Linux distributions, `logrotate` or a log collection service manages retention and file size. When rotating logs by renaming the old file, Nginx may still hold a **file descriptor** pointing to the renamed file. After rotation, Nginx can be instructed to reopen log files:

```bash
sudo nginx -s reopen
```

The exact method must align with the active `logrotate`/service setup. Do not manually delete or rename log files and assume workers will immediately start writing to a new file.

Logs can also contain IP addresses, URL queries, cookies, or sensitive headers if configured to log them. Only log data needed for diagnostics, restrict read access on logs, and set reasonable retention policies.

## 7. Temporary Directories: Request Body and Response Buffering

Nginx may need to write temporary data to disk, particularly when requests or responses **exceed buffer sizes** or when specific features require it.

### 7.1. Common Temporary Path Types

| Directive | Corresponding Data | When Usually Relevant |
| --- | --- | --- |
| `client_body_temp_path` | Client request body needing temporary storage | Large file uploads, request buffering, body exceeding buffer |
| `proxy_temp_path` | HTTP upstream response buffered by Nginx to disk | Reverse proxy, large responses, slow clients |
| `fastcgi_temp_path` | FastCGI temporary responses | Nginx in front of PHP-FPM/FastCGI |
| `uwsgi_temp_path` | uWSGI temporary responses | uWSGI applications |
| `scgi_temp_path` | SCGI temporary responses | SCGI backends |

Nginx can process data **entirely in memory**, depending on size, buffers, and configuration. You should not claim every request creates a temporary file.

Example configuration setting two separate temporary areas:

```nginx
http {
    client_body_temp_path /var/lib/nginx/body 1 2;
    proxy_temp_path       /var/lib/nginx/proxy 1 2;

    client_max_body_size 20m;

    server {
        listen 80;

        location /upload/ {
            proxy_pass http://127.0.0.1:8081;
        }
    }
}
```

The `1 2` arguments specify the subdirectory hierarchy depth used for temporary files, not the number of bodies or retention hours. You must ensure the partition exists, has sufficient free space, and Nginx has appropriate permissions; creating subdirectories also depends on startup and instance permissions.

Note the differences:

- `client_max_body_size 20m` controls the maximum request body size and can result in **413 Request Entity Too Large** when exceeded.
- `client_body_buffer_size` controls the buffer threshold for request bodies before Nginx needs to write to a temp file, depending on request handling.
- `proxy_buffering` and related buffer/temp directives affect how Nginx receives and holds upstream responses; when `proxy_buffering` is turned off, the response stream is forwarded in streaming mode and does not use the normal proxy response temp file mechanism.
- `proxy_max_temp_file_size` limits the size of the proxy temp file for response buffering; setting it to `0` can disable writing **proxy responses** to temp files, which does not mean disabling all Nginx temp files.

Under heavy upload loads, body limits, temp partition capacity, timeouts, and backend throughput must be considered together. Increasing `client_max_body_size` alone will not resolve an out-of-disk error in the body temp location.

### 7.2. Temporary Directories Are Not Caches

Temporary files assist short-lived request/response processing. **Proxy cache** stores responses that can be reused across other requests and has cache key policies, expiration rules, and size limits.

Example cache zone:

```nginx
http {
    proxy_cache_path /var/cache/nginx/api-cache
        levels=1:2
        keys_zone=api_cache:10m
        max_size=1g
        inactive=30m
        use_temp_path=off;

    upstream app_pool {
        server 127.0.0.1:8081;
    }

    server {
        listen 80;

        location /public-api/ {
            proxy_pass http://app_pool;
            proxy_cache api_cache;
            proxy_cache_valid 200 1m;
        }
    }
}
```

Explanation:

- `proxy_cache_path` defines the **on-disk cache location** and shared metadata zone in shared memory; `keys_zone=api_cache:10m` does not mean the cache can only store 10 MB on disk.
- `max_size=1g` sets a cache size threshold for the cache manager to evict items; it does not replace disk partition monitoring.
- `inactive=30m` sets the unaccessed duration after which a cached item may be removed; this differs from response freshness lifetime.
- `proxy_cache_valid 200 1m` sets the cache duration for 200 responses within the example's scope, unless governed by other rules.
- `use_temp_path=off` instructs Nginx to place temporary files used when writing cache entries inside the same cache directory tree, avoiding renaming files across two different filesystems.
- `proxy_cache` inside `location` actually enables **using the defined cache** for matching requests.

This configuration is strictly for learning the mechanism and assumes the endpoint serves public cacheable data. For APIs with per-user data, cookies, `Authorization` headers, sensitive content, or `Cache-Control` policies, design proper cache keys, bypass/no-cache conditions, and header behavior before enabling caching.

### 7.3. Failure Symptoms from Temp/Cache Directories

| Symptom | Possible Filesystem Involvement | How to Check |
| --- | --- | --- |
| Large uploads fail while small requests work | Body exceeds limit or body temp directory unwritable/full | `client_max_body_size`, error log, disk space, temp permissions |
| Error log reports `No space left on device` | Out of disk space or inodes on temp/cache/log partition | `df -h`, `df -i`, actual temp/cache path |
| Error log reports `Permission denied` opening temp file | Worker lacks required permissions | Worker user, path and parent permissions, SELinux |
| Continuous cache MISSes | Cache not enabled, differing keys, invalid cacheability, or unwritable | `proxy_cache`, upstream headers, cache log/status if configured, cache permissions |
| Large responses cause disk I/O spikes | Buffering or cache writing to disk | `proxy_buffering`, `proxy_temp_path`, `proxy_cache_path`, and target partition |

Monitor **disk space, inodes, and I/O** on filesystems holding temp/cache; HTTP requests can fail when these areas run out of resources, even if the document root partition still has plenty of space.

## 8. TLS/HTTPS: Certificate Files Belong to the Security Config Area

Nginx on port 443 typically needs certificate and private key files:

```nginx
server {
    listen 443 ssl;
    server_name secure.example;

    ssl_certificate     /etc/letsencrypt/live/secure.example/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/secure.example/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8081;
    }
}
```

The paths above are just an example when using Let's Encrypt. Other machines may use `/etc/nginx/certs/`, container secret mounts, or another certificate management mechanism.

Operational principles:

- **Private key** files must be strictly protected and never placed in the document root or public repositories.
- Nginx must be able to read certificate/key paths during startup or reload based on process privileges and deployment mode.
- Some certificate files in `/etc/letsencrypt/live/` are **symlinks**; permissions and existence of the symlink target also matter.
- When replacing or renewing certificates on disk, ensure Nginx reloads the certificates via the proper workflow; replacing file contents does not guarantee existing workers immediately use the new version.
- Cert/key directories are **not** proxy cache, static content, or log directories.

Filesystem layout does not alter reverse proxy TLS fundamentals: clients can connect via HTTPS/HTTP/2 to Nginx, while the backend uses a separate HTTP/1.1 connection or another protocol per `proxy_pass`, `grpc_pass`, and corresponding configuration.

## 9. Permissions by Purpose

Different data areas require different permissions:

| Area | What Nginx Typically Needs | Desired Administrative Permissions |
| --- | --- | --- |
| `/etc/nginx/` and config files | Read at startup/reload; sensitive config files protected | Editable only by admins/deployment pipelines |
| TLS private key files | Readable by the sufficiently privileged context at startup/reload | Restrict read permissions to as few users as possible |
| Document root | Worker reads files, traverses directories | Managed by deploy account; restrict worker write access |
| `/var/log/nginx/` | Nginx must be able to open/write logs per startup & permission model | Logs protected, rotated, and retained |
| Temp/cache | Worker and related Nginx processes must create/read/write data | Grant only to needed account, manage capacity |
| PID/runtime | Managing process creates/updates PID, sockets if any | Aligned with service manager and runtime directory permissions |

On common Linux systems, the Nginx **master** may run with elevated privileges to bind low ports and open certain resources, while **workers** run under a low-privilege account per `user`. Do not rely on the assumption "master is root so workers can read every file."

When running containers, UID/GID, bind mounts, read-only root filesystems, tmpfs, and orchestrator policies can determine whether Nginx can read configs/static files or write temp/cache/logs. For instance, a container with a read-only root filesystem typically needs writable volumes or tmpfs for essential runtime paths, along with suitable config if running unprivileged Nginx.

## 10. Directory Layout in Containers and Volume Mounts

In containers, distinguish **the image filesystem**, **the running container filesystem**, and **mounted host filesystems**.

Illustrative example:

```yaml
services:
  nginx:
    image: nginx:stable
    ports:
      - "8080:80"
    volumes:
      - ./nginx/conf.d:/etc/nginx/conf.d:ro
      - ./site/public:/usr/share/nginx/html:ro
```

With this setup:

- `./nginx/conf.d/*.conf` files on the Compose host appear in `/etc/nginx/conf.d/` inside the container as a **read-only mount**.
- `./site/public/index.html` is mapped to `/usr/share/nginx/html/index.html` inside the container.
- Mounting a host directory onto `/etc/nginx/conf.d` **masks existing contents of the target directory in the image**. Ensure the mounted directory contains all needed config files.
- Site configuration must use the exact `root` path **inside the container**. If the site config states `root /srv/nginx-lab/public;` while Compose mounts only to `/usr/share/nginx/html`, Nginx will not automatically locate the files.
- The example does not separately configure temp/cache; actual locations and writability depend on the image/container runtime.

In containers, logs are typically viewed via `docker logs` or a centralized log system; do not arbitrarily alter the image's log symlinks without a log collection plan. Static resources and configs can be mounted read-only, while temp and cache directories (if used) need appropriate write permissions.

## 11. Post-Installation Inspection Checklist on Linux

This is an educational inspection sequence on a Linux host. You do not need to run system-changing commands if just reading; in real deployments, substitute your instance's paths and domains.

### Step 1. Determine Which Files Nginx Actually Uses

```bash
nginx -V
sudo nginx -t
sudo nginx -T
```

Check `--conf-path`, `--prefix`, `--error-log-path`, and `--http-...-temp-path` flags. In `nginx -T`, look for `include`, `root`, `alias`, `access_log`, `error_log`, `proxy_cache_path`, `client_body_temp_path`, and `proxy_temp_path`.

### Step 2. Map Out Site Paths

For example, from the running configuration:

| Question | Sample Path to Confirm |
| --- | --- |
| Where is the main config? | `/etc/nginx/nginx.conf` |
| Where is the site included from? | `/etc/nginx/conf.d/nginx-lab.conf` |
| Which file does URI `/static/app.css` resolve to? | `/srv/nginx-lab/public/static/app.css` |
| Where are logs for this site written? | `/var/log/nginx/nginx-lab-access.log` and `nginx-lab-error.log` |
| Where are temporary request bodies written? | Result of `client_body_temp_path` or build default path |
| Is proxy cache enabled, and where is it stored? | Corresponding `proxy_cache_path` and `proxy_cache` pair |

### Step 3. Check Existence, Permissions, and Disk Space

```bash
ls -ld /etc/nginx /var/log/nginx /srv/nginx-lab/public
ls -l /srv/nginx-lab/public/index.html
namei -l /srv/nginx-lab/public/index.html

# Check disk space and inodes on relevant filesystems
df -h /var/log/nginx
df -i /var/log/nginx

# If /var/lib/nginx exists, inspect usage in the runtime area
du -sh /var/lib/nginx
```

Do not apply `du -sh /var/lib/nginx` if the actual path differs. In particular, do not bulk-delete temp/cache files while the instance is serving traffic without understanding the impact on active requests and caching.

### Step 4. Validate Config and Test HTTP

```bash
sudo nginx -t

# Using the server_name from the earlier example:
curl -i -H 'Host: nginx-lab.example' http://127.0.0.1/static/app.css
curl -i -H 'Host: nginx-lab.example' http://127.0.0.1/api/health
```

The first `curl` checks **document root and URI mapping**. The second checks **reverse proxy routing and the backend**. Outcomes depend on deployment contents: 404 may mean missing file, 403 relates to permissions or policy, and 502/504 typically points toward checking the upstream.

When modifying config, reload only after `nginx -t` passes and via the appropriate service workflow, for example:

```bash
sudo systemctl reload nginx
# Or on an instance managed directly via nginx signals:
sudo nginx -s reload
```

These two are **alternative methods depending on how Nginx is managed**; there is no need to run both back-to-back.

### Step 5. Cross-Check Access/Error Logs

```bash
# Use these files only if they match the actual configuration
tail -n 30 /var/log/nginx/nginx-lab-access.log
tail -n 30 /var/log/nginx/nginx-lab-error.log
```

Compare URI, HTTP status, response time, upstream address, and error message (if any). If running in a container, refer to the actual log source of the image/orchestrator.

## 12. Common Diagnostic Scenarios

| Symptom | Possible Cause | How to Confirm / Resolve |
| --- | --- | --- |
| Added `conf.d/new.conf` but virtual host is not active | File not in `include` chain; not reloaded; wrong instance | Check `nginx -T` on the right instance, inspect includes, `nginx -t` and reload |
| File `/srv/web/public/app.js` exists, yet `/assets/app.js` returns 404 | `root` joins URI into a different path | Remap actual path; consider `alias` to strip URL prefix |
| Returns 403 for static content | Missing traverse/read permissions; missing index; deny rule; SELinux | Check error log, `namei -l`, worker user, access rules |
| Access log file created, yet no requests appear | `access_log` uses another path, logging off, container logs to stdout, or requests hit another server | `nginx -T`, inspect server/location match, log pipeline |
| Renamed `access.log` but Nginx still writes to old file | Workers hold old file descriptor | Apply proper logrotate/reopen workflow |
| Large uploads receive 413 | `client_max_body_size` lower than body | Check setting at `http`/`server`/`location` |
| Large requests fail to write temporary file | Temp path lacks permissions or out of space/inodes | Check actual path, `df -h`, `df -i`, error log |
| Cache has no files on disk | `proxy_cache` not enabled, ineligible for caching, or different cache path | Check cache directive pair, response policy, cache logging |
| Container returns 404 despite host having file | Wrong mount directory, wrong path inside container, host path replaced | Compare actual mounts against `root` inside container |
| Nginx fails to start after adding TLS | Wrong cert/key path, broken symlink, or improper read permissions | `nginx -t`, error log, path existence and permissions |
| Logs show `upstream timed out` | Backend slow, unresponsive, or wrong route/network | Analyze upstream addr/time, inspect backend process and sockets; don't rush to edit document root |
| Placing `log_format` inside `server` throws error | Directive placed in wrong context | Move `log_format` up to the corresponding `http` context |

## 13. Practice Exercises

### Exercise 1: Classify Paths

Inspect the following list and identify each functional group:

```text
/etc/nginx/conf.d/app.conf
/srv/app/public/logo.svg
/var/log/nginx/app-error.log
/var/lib/nginx/body
/var/cache/nginx/api-cache
/run/nginx.pid
/etc/letsencrypt/live/site.example/privkey.pem
```

**Answer:** Respectively: site configuration; static content; error log; temporary request body; proxy cache; runtime PID; TLS private key. Each group has distinct security, lifecycle, and permission requirements.

### Exercise 2: Trace Paths When Using `root`/`alias`

Given:

```nginx
location /media/ {
    root /srv/site;
}

location /downloads/ {
    alias /srv/releases/;
}
```

Questions:

1. What file does `GET /media/a.jpg` look up?
2. What file does `GET /downloads/a.zip` look up?

**Answer:** `/srv/site/media/a.jpg` and `/srv/releases/a.zip`, respectively. `root` retains the full URI; `alias` replaces the matching location prefix.

### Exercise 3: Find the Cause of an Upload Error

Nginx returns 500/502 when uploading very large files. Small files still work. The error log shows `No space left on device` at the body temp directory, while `/srv/site/public` still has 50 GB free. Explain and propose how to handle it.

**Answer:** The document root and body temp directory can reside on **two different filesystems**. Inspect the exact `client_body_temp_path`, free space/inodes, write permissions, and upload limits; resolve capacity on the temp filesystem per operational procedures. Adding space to the document root or simply increasing `client_max_body_size` will not fix an out-of-disk condition on the temp partition.

### Exercise 4: Nginx Running in Docker

You mount `./public` to `/usr/share/nginx/html`, yet the site configuration keeps `root /srv/app/public;`. The browser receives 404 for `/index.html`. Why?

**Answer:** Nginx maps URIs using `root` **within the container's filesystem namespace**. The files were mounted at `/usr/share/nginx/html`, whereas the configuration looks for `/srv/app/public/index.html`. Update `root` to match the mount or mount the data at the expected path.

## 14. Operational Principles to Keep

When approaching an unfamiliar Nginx setup, always trace **running binary → main configuration file → include chain → virtual host/location → actual file paths**. From there, separate areas that are **read-only to serve clients**, places **writing logs**, places **writing temporary data to process requests/responses**, and places **caching under policy**.

A reliably operating Nginx site requires more than valid syntax: it also needs accurate paths, proper worker permissions, sufficient disk space for logs/temp/cache, TLS certificate workflows, and proper log rotation. These checks build the foundation for continuing on to reverse proxying, load balancing, caching, and troubleshooting in front of backends.
