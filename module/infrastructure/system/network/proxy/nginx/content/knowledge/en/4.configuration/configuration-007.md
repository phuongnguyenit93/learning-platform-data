# Meaning of sites-available, sites-enabled, and conf.d Across Packaging Layouts

## 1. Objectives and Opening Scenario

You just installed Nginx to serve `app.example.test`. One guide tells you to create a file in `/etc/nginx/sites-available/` and symlink it into `sites-enabled/`; another guide says to put `app.conf` in `/etc/nginx/conf.d/`. Your machine only has `conf.d` and no `sites-available` at all. Which approach is right?

**Both can be right in their respective environments.** Nginx assigns no special built-in meaning to the directory names `sites-available`, `sites-enabled`, or `conf.d`. Nginx reads its main configuration file and whatever paths are brought in via the **`include`** directive. Those directories are primarily **file-organization conventions** chosen by package maintainers, administrators, or container images.

This lesson belongs to the **Configuration** chapter of the **NETWORK_PROXY_NGINX** module. Understanding file loading is essential before configuring virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and reverse-proxy troubleshooting.

After this lesson, learners can:

1. Explain accurately the roles of `sites-available`, `sites-enabled`, and `conf.d`.
2. Distinguish typical configuration layouts across Debian/Ubuntu packages, RHEL/Fedora derivatives, official nginx.org packages, and Nginx containers.
3. Verify **which files Nginx actually loads** instead of guessing from directory names.
4. Enable/disable a virtual host via symlink when the `sites-enabled` convention is used, or manage `*.conf` files when using `conf.d`.
5. Place configurations in the proper `main`, `events`, `http`, `server`, and `location` contexts and apply changes safely.

> Paths in this lesson reflect **common packaging patterns**, not guarantees for every version or host. In operations, treat the existing configuration and service unit on the machine as the source of truth.

## 2. Core Principle: Nginx Loads Files Only When Configured to Do So

Typically Nginx starts from a main configuration file, commonly `/etc/nginx/nginx.conf`. From there, the `include` directive can pull other files into the configuration being parsed.

Partial illustration of `nginx.conf`:

~~~nginx
# Directives in main context.
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;

    # If both lines exist, both groups of files can be loaded.
    include /etc/nginx/conf.d/*.conf;
    include /etc/nginx/sites-enabled/*;
}
~~~

Diagram:

~~~mermaid
flowchart TD
    A["nginx.conf (entry point)"] --> H["http block"]
    H --> B["include conf.d/*.conf"]
    H --> C["include sites-enabled/*"]
    B --> D["conf.d/app.conf"]
    B --> E["conf.d/api.conf"]
    C --> F["sites-enabled/shop"]
    F -. "symlink points to" .-> G["sites-available/shop"]
    Z["sites-available/old-site\nNot included"] -. "Not loaded automatically" .-> H
~~~

In the diagram, `sites-available/old-site` is not loaded merely by existing. `sites-enabled/shop` is read by Nginx when the `sites-enabled/*` pattern matches that link, and the link must point to a readable file.

### What Does `include` Mean?

- `include /etc/nginx/conf.d/*.conf;`: loads files matching `*.conf` inside that exact directory.
- `include /etc/nginx/sites-enabled/*;`: loads entries matching `*`, usually symlinks created by the administrator inside the directory.
- `include /path/to/site.conf;`: specifies one exact file.
- Without a matching `include` line, a directory may exist yet **never participate in the running configuration**.
- A single file may be loaded through multiple `include` paths, causing duplicate declarations or conflicts.

These wildcards match files per Nginx's loading rules; `*.conf` does not mean "every config file in every subdirectory." Do not assume it recurses into subdirectories.

**The placement of `include` determines which directive contexts are allowed.** If `include` sits **inside `http { }`**, the contents of loaded files must be valid in the `http` context. A file containing another `http { ... }` or `events { ... }` cannot simply be dropped into `conf.d/*.conf` here.

### Where Is the Main Configuration File?

`/etc/nginx/nginx.conf` is a common path, but Nginx can be compiled with a different default path or launched with `-c` for another file or `-p` for another prefix. Check build details:

~~~bash
nginx -V
~~~

In the output, look for flags like `--conf-path=...` and `--prefix=...`. However, **the compiled path is not necessarily the path used by the running service**, because the service unit may pass startup flags. If Nginx is managed by systemd:

~~~bash
systemctl cat nginx.service
~~~

Compare `ExecStart` and configuration arguments before concluding you are editing the active instance.

## 3. Three Common Directories and Their Actual Functions

| Common path | Conventional role | Effective automatically? |
| --- | --- | --- |
| `/etc/nginx/sites-available/` | Stores **site configurations**, including disabled sites. | **No**; must be referenced via `include`/symlink or another load path. |
| `/etc/nginx/sites-enabled/` | Holds **symlinks** to sites meant to be active; usually included by `nginx.conf` via `*`. | Only if the corresponding path is actually `include`d. |
| `/etc/nginx/conf.d/` | Holds configuration fragments, usually `*.conf` files included from `nginx.conf`. | Only if the corresponding path is actually `include`d. |

There is no Nginx directive named `sites-enabled` or `sites-available`. Those two directories are a filesystem-based way to manage a **list of configurations**; `conf.d` is another widespread convention.

The name `conf.d` does not restrict contents to virtual hosts. Valid contents depend on where it is included. When included inside `http`, this directory may contain:

- `server { ... }` blocks defining virtual hosts or reverse proxies.
- `upstream { ... }` blocks defining backends and load-balancing policies.
- `map`, `log_format`, `limit_req_zone`, or `proxy_cache_path` directives in the `http` context, if supported by modules.
- Further `include` lines to share configuration fragments.

Conversely, not every directive is valid in `conf.d`: `worker_processes` belongs in `main`; `worker_connections` belongs in `events`; `proxy_pass` normally sits inside an HTTP reverse-proxy `location`; `server_name` belongs in an HTTP `server`.

## 4. Debian and Ubuntu: The sites-available / sites-enabled Convention

On many Debian or Ubuntu Nginx packages, the typical layout is:

~~~text
/etc/nginx/
├── nginx.conf
├── conf.d/
│   └── *.conf
├── sites-available/
│   ├── default
│   └── app.example.test
├── sites-enabled/
│   ├── default -> /etc/nginx/sites-available/default
│   └── app.example.test -> /etc/nginx/sites-available/app.example.test
├── snippets/
└── ...
~~~

**Assumption in this example:** `nginx.conf` includes `/etc/nginx/conf.d/*.conf` and `/etc/nginx/sites-enabled/*` inside `http`, as commonly packaged. Not every image or package on Debian/Ubuntu uses this exact layout.

The idea:

1. The **source** file of a site is stored in `sites-available`. Having a file here alone **does not enable the site**.
2. To enable the site, create a **symlink** in `sites-enabled` pointing to the source file.
3. Nginx loads the symlink's target because `nginx.conf` has `include /etc/nginx/sites-enabled/*;`.
4. To disable the site, delete the corresponding **symlink** in `sites-enabled` and reload; keep the source file in `sites-available` so it can be re-enabled later.

Standalone site configuration example:

~~~nginx
# /etc/nginx/sites-available/app.example.test
upstream app_backend {
    server 127.0.0.1:3000;
    server 127.0.0.1:3001;
}

server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://app_backend;
    }
}
~~~

This snippet is valid **when included inside `http`** and both backends exist at the declared addresses. It is an HTTP lab setup; public services require TLS, security hardening, and monitoring per deployment requirements.

### Enabling a Site with a Symlink

Before acting, verify the directories and `include` lines exist on the host. Then, if the source file is ready and no symlink of that name exists yet:

~~~bash
sudo ln -s /etc/nginx/sites-available/app.example.test \
  /etc/nginx/sites-enabled/app.example.test

sudo nginx -t
sudo systemctl reload nginx
~~~

**Reload only after `nginx -t` succeeds.** Each line above is a distinct step whose outcome must be checked; in scripts, abort immediately if the test exits non-zero.

To confirm the symlink points correctly:

~~~bash
ls -l /etc/nginx/sites-enabled/
readlink -f /etc/nginx/sites-enabled/app.example.test
~~~

The path from `readlink -f` must resolve to the intended source file. If the target does not exist or was mistyped, it becomes a **broken symlink**, and Nginx may fail to read the config file during `nginx -t`.

### Disabling a Site While Preserving Its Config

After confirming the exact symlink to disable:

~~~bash
ls -l /etc/nginx/sites-enabled/app.example.test
sudo rm /etc/nginx/sites-enabled/app.example.test
sudo nginx -t
sudo systemctl reload nginx
~~~

`rm` in this example deletes only the **symlink entry** in `sites-enabled` if it truly is a symlink; it does not delete the target file. Before running it, confirm it is not a regular file created by someone else and that you are targeting the right service. In production, ensure traffic handling is planned, because disabling a site can route requests to the default server or make the site unreachable.

**Filename warning:** If `nginx.conf` uses `sites-enabled/*`, filenames like `site.conf.backup`, `site.disabled`, or `site~` still match `*` and **get loaded**. Move backups outside the included directory if you do not want them active; renaming extensions alone is insufficient to "disable a site" under a `*` pattern.

### Can sites-available Be Skipped?

Yes. If configurations are saved directly as regular files in `sites-enabled`, Nginx still loads them via `include`. However, when a team adopts the symlink convention, following it cleanly separates "stored definitions" from "active sites." You do not have to create these two folders on every machine.

## 5. RHEL, Fedora, Rocky Linux, and conf.d-Style Packaging

On many Nginx packages from **RHEL/Fedora** repositories, the typical layout is:

~~~text
/etc/nginx/
├── nginx.conf
├── conf.d/
│   ├── app.example.test.conf
│   └── api.example.test.conf
└── ...
~~~

In this model, `nginx.conf` usually contains:

~~~nginx
http {
    include /etc/nginx/conf.d/*.conf;
}
~~~

Virtual host files are placed directly in `conf.d`, for example:

~~~nginx
# /etc/nginx/conf.d/app.example.test.conf
server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

With `*.conf` loading:

- Creating `app.example.test.conf` inside the included directory makes it eligible to be loaded on **Nginx's next configuration read**; no symlink to `sites-enabled` is needed.
- Files named `app.example.test.conf.disabled` or `app.example.test.bak` **do not match** `*.conf`, unless another `include` loads them.
- A file named `backup.conf` **still matches** the pattern and will be read, despite "backup" in its name.
- Config saved to disk takes effect only after Nginx successfully starts/reloads. It does not immediately alter workers currently serving requests.

It is completely normal for an RHEL/Fedora machine **not to have `sites-available`**. Do not create folders from an Ubuntu guide and assume Nginx will read them automatically. If you want the two-folder convention, the administrator must explicitly organize it and add matching `include` directives; it is a configuration choice, not a requirement.

**Note:** some packages, releases, and operator-customized setups may have both `conf.d` and `sites-enabled`. Final conclusions must always rest on the `nginx.conf` actually used by the instance.

## 6. Official nginx.org Packages, Containers, and Other Installations

From the same Nginx source code, different packagers produce different layouts:

| Deployment type | Common convention | What to verify yourself |
| --- | --- | --- |
| **Debian/Ubuntu packaged Nginx** | `sites-available`, `sites-enabled`; often also `conf.d/*.conf` | Are both groups included? Is the `default` file currently enabled? |
| **RHEL/Fedora repository Nginx and derivatives** | `*.conf` files inside `conf.d` | Which pattern does `nginx.conf` include? Where is the default virtual host? |
| **Official nginx.org packages** | Typically `nginx.conf` and `conf.d/*.conf`, depending on package/platform | Do not infer layout from OS alone: inspect the installed package. |
| **Official container Nginx images** | Typically `/etc/nginx/nginx.conf` including `/etc/nginx/conf.d/*.conf`, with sample `default.conf` | What does the specific image/tag contain, and which bind mounts/volumes override files? |
| **Built from source, custom builds, Helm charts, or automation** | May use custom paths and layouts, including a single consolidated file | `nginx -V`, startup command, templates, and actual `include` directives. |

### Containers: Does Missing sites-enabled Mean Missing Features?

No. In a typical Nginx container image, you can mount a site config file to a path such as:

~~~text
/etc/nginx/conf.d/app.conf
~~~

If `nginx.conf` already includes `/etc/nginx/conf.d/*.conf` inside `http`, Nginx reads it normally. Having or lacking `sites-enabled` **has zero effect** on reverse proxying, TLS, or load balancing capabilities.

However, inspect the image's **default file**, such as `/etc/nginx/conf.d/default.conf`. Adding a new file to `conf.d` does not delete or disable the default virtual host; requests with unmatched hostnames may still be handled by an unexpected default server. Depending on your deployment model, replace the default file with an intentional configuration or manage `default_server` explicitly.

A container may also **not run systemd**. Applying changes then depends on container management: reload Nginx inside the running process when appropriate, or redeploy the container per your platform workflow. Do not blindly run `systemctl reload nginx` if systemd is not the environment's service manager.

### When Using Auto-Generated Configurations

With container orchestration, configuration management, or image builds, files in `conf.d` may be **rendered from templates**. Editing directly inside a running container often does not survive container replacement. Identify the **managed configuration source** before editing: host file, bind mount, ConfigMap, or build/deployment template.

## 7. Verifying Exactly Which Files Nginx Loads

You cannot confirm "which directory is active" simply by running `ls`. The best check is inspecting the **effective configuration parsed by Nginx from its entry file**.

### Step 1: Check Syntax and Combined Configuration

~~~bash
sudo nginx -t
sudo nginx -T
~~~

These two commands serve different purposes:

| Command | Effect |
| --- | --- |
| `nginx -t` | Validates config and certain referenced resources; returns success/failure exit code. |
| `nginx -T` | Validates and prints config contents from files loaded via `include`, typically annotated with source filenames. |

`nginx -T` output may contain markers like:

~~~text
# configuration file /etc/nginx/nginx.conf:
...
# configuration file /etc/nginx/conf.d/app.example.test.conf:
...
# configuration file /etc/nginx/sites-enabled/store:
...
~~~

This is **illustrative output** only. If `sites-enabled/store` does not appear in the printed output, verify there is a matching `include`, that the symlink exists, and that its target is valid.

**Security:** `nginx -T` can print sensitive details if embedded directly in config files (such as auth strings or tokens). Share only reviewed and redacted output; never post raw output to public channels.

### Step 2: Match Running Nginx Against Tested Nginx

~~~bash
nginx -V
systemctl cat nginx.service
systemctl status nginx.service --no-pager
~~~

`nginx -V` shows compile options and default config paths. `systemctl cat` shows the command executed by the service. If multiple Nginx versions, containers, or services using custom `-c` flags exist, `sudo nginx -T` is not guaranteed to inspect the **same** configuration used by the traffic-serving instance. Match the executable, `-c`, `-p`, and environment.

### Step 3: Inspect Symlinks and Filenames

~~~bash
ls -l /etc/nginx/sites-enabled/
ls -l /etc/nginx/conf.d/
~~~

Run commands only for directories that actually exist in your environment. Check symlinks specifically:

~~~bash
readlink -f /etc/nginx/sites-enabled/app.example.test
~~~

Do not rely on filenames alone: `sites-available/app.example.test` might not be loaded, whereas `conf.d/app.conf` might be loaded; or both could be loaded and conflict.

### Step 4: Test Requests with a Specific Host

When a virtual host listens on port 80 and Nginx runs locally:

~~~bash
curl -i -H 'Host: app.example.test' http://127.0.0.1/
~~~

If Nginx serves HTTPS, setting only the `Host` header is insufficient to test the name used for TLS SNI. Put the proper domain in the URL and map the test IP if needed:

~~~bash
curl -i --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/
~~~

The HTTPS example requires a port 443 listener and a certificate trusted by the test machine. Passing `nginx -t` does not prove the certificate matches the domain, backends are up, or the site returns expected content.

## 8. Proper Context: What Belongs in sites or conf.d?

Nginx has multiple **configuration contexts**. That is why a file can be loaded yet still fail with `"directive is not allowed here"`.

~~~mermaid
flowchart TD
    MAIN["main (nginx.conf)"] --> EVENTS["events { ... }"]
    MAIN --> HTTP["http { ... }"]
    HTTP --> UP["upstream { ... }"]
    HTTP --> SERVER["server { ... }"]
    SERVER --> LOC["location /api/ { ... }"]
    HTTP --> INC["include conf.d/*.conf"]
    HTTP --> INC2["include sites-enabled/*"]
    INC -. "Contents inserted into http" .-> HTTP
    INC2 -. "Contents inserted into http" .-> HTTP
~~~

| Directive or construct | Context usually required | Example purpose |
| --- | --- | --- |
| `worker_processes` | `main` | Number of Nginx workers. |
| `events { ... }` | `main` | Event processing settings. |
| `worker_connections` | `events` | Max configured connections per worker. |
| `log_format` | `http` | HTTP access log format. |
| `upstream { ... }` | `http` | Backend pool for load balancing. |
| `proxy_cache_path` | `http` | Cache zone definition and disk path. |
| `limit_req_zone` | `http` | State zone for rate limiting. |
| HTTP `server { ... }` | `http` | Virtual host listening and serving HTTP/HTTPS. |
| `server_name` | HTTP `server` | Hostnames served by the virtual server. |
| `location { ... }` | HTTP `server` (or valid nested cases) | URI matching and handling rules. |
| `proxy_pass` | Module-supported HTTP proxy contexts, typically `location` | Forward HTTP requests to backend. |
| `ssl_certificate` | HTTP `server` or `http` in valid setups | TLS certificate. |

For instance, if `/etc/nginx/conf.d/app.conf` is included inside `http`, the following is **wrong**:

~~~nginx
# Wrong when this file is already included inside http { ... }
http {
    server {
        listen 80;
        server_name app.example.test;
    }
}
~~~

The error here is **nesting `http` inside `http`**. A valid configuration in that included file starts directly with `server { ... }`:

~~~nginx
# Correct when included inside http { ... }
server {
    listen 80;
    server_name app.example.test;

    location / {
        return 200 "Hello from app.example.test\n";
    }
}
~~~

Some setups add `stream { ... }` in `main` context to proxy TCP/UDP, but you must **never** assume `conf.d/*.conf` files already included inside `http` can hold `stream` configuration. For gRPC, HTTP/2 proxying, WebSocket, or HTTP reverse proxying, always observe the valid context for each directive and module.

### Distinguishing Virtual Host Files from Reusable Snippets

A file in `sites-available` or `conf.d` typically holds a **complete** `server` or `upstream`. A small snippet may hold only directives meant for a `location`, for example:

~~~nginx
# /etc/nginx/snippets/proxy_headers.conf
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

That snippet is valid only when included where `proxy_set_header` is allowed, such as:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    location /api/ {
        include /etc/nginx/snippets/proxy_headers.conf;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

If `proxy_headers.conf` were placed directly in a folder auto-included by `http`, its contents might violate expectations or unintentionally affect every site. Separating snippets into a dedicated directory and including them in the **right context** avoids errors and keeps policies intentional.

## 9. Migrating Between Both Layouts Without Conflicts

Suppose a host currently has both lines inside `http`:

~~~nginx
include /etc/nginx/conf.d/*.conf;
include /etc/nginx/sites-enabled/*;
~~~

Operations wants to standardize `app.example.test` under one convention.

**It is critical to know how many definitions of the same site are currently loaded.** Having `app.example.test.conf` in `conf.d` and symlink `sites-enabled/app.example.test` simultaneously can cause both files to define the same `server_name` and `listen` pair. Nginx may emit **`conflicting server name ... ignored`**, causing one definition not to be used as expected. More severe conflicts (such as duplicate `default_server` on the same address/port) cause config validation to fail.

### Safe Rollout Steps

1. Confirm loaded config paths via `nginx -T` and check for duplicate site definitions.
2. Pick **one management location** for the site: either a `*.conf` file in `conf.d`, or a file in `sites-available` with a symlink in `sites-enabled`.
3. Stage the new configuration alongside steps preventing both definitions from loading simultaneously. When replacing files, coordinate updates cleanly so no duplicate window occurs.
4. Run `sudo nginx -t`; read both **warnings** and **errors**, not just the exit code.
5. Once clean, run `sudo systemctl reload nginx` in systemd environments, then verify real requests and logs.
6. Store backups outside directories matched by wildcard includes so disabled configs are never accidentally reloaded.

You do not need to "migrate everything to sites-enabled" just because a tutorial uses it. Picking one consistent convention makes automation, reviews, and troubleshooting predictable.

## 10. Common Errors Related to Configuration Directories

| Symptom | Possible cause | Check/remediation |
| --- | --- | --- |
| Created file in `sites-available` but site does not work | Missing symlink in `sites-enabled` or no include pointing there | Check `nginx.conf`, `nginx -T`, symlink list. |
| Created `/etc/nginx/sites-enabled` on a `conf.d`-only install, still not loaded | Folder name has no special meaning; no `include` line | Put config in an included path or add an explicit include. |
| Nginx fails reading symlink | Symlink points to nonexistent or unreadable target | `ls -l`, `readlink -f`, check file permissions and path. |
| "Disabled site" by renaming `app` to `app.disabled` in `sites-enabled`, yet still active | `*` wildcard still matches every name | Remove the symlink from the included directory. |
| `conf.d/app.conf.bak` is not loaded | `*.conf` matches only names ending in `.conf` | Name/place inside matching pattern to enable; expected if meant as backup. |
| `conf.d/backup.conf` causes conflicts | `.conf` suffix still causes backup to load | Move backups outside included folders. |
| `"http" directive is not allowed here` | File included inside `http` contains `http { ... }` | Remove `http` wrapper or fix include site. |
| `"location" directive is not allowed here` | `location` placed directly in `http` | Move `location` inside a valid HTTP `server`. |
| `conflicting server name ... ignored` | Multiple conflicting `server_name` on the same `listen` | Use `nginx -T` to locate duplicate loaded sites/definitions. |
| Request lands on default page instead of new site | `Host`/SNI/`listen` mismatch; default virtual server handles request | Verify `server_name`, `listen`, `default_server`, test with real hostname. |
| `nginx -t` passes yet `502 Bad Gateway` | Nginx loaded config, but backend is unreachable or failing | Check `proxy_pass`, upstream connectivity, and error log. |
| Edited file but reload shows no change | Edited wrong instance, file not included, reload failed, or cache served stale data | Verify unit, `nginx -T`, journal/error log, bypass cache. |
| Container Nginx lacks `sites-available` | Image uses `conf.d` or another config source | Inspect `nginx.conf` inside the exact container/tag. |

### `default_server` and Default Site Pitfalls

For a given `listen` combination, Nginx has one default virtual server; it can be specified explicitly with `default_server`. **Deleting the `sites-enabled/default` symlink** on Debian/Ubuntu does not guarantee unmatched hostnames will be rejected. If no explicit default virtual server remains, Nginx still selects a default server for that address/port by its own rules.

If you need an explicit policy for unrecognized hostnames, configure a dedicated default server; do not rely on filename ordering for security decisions. With HTTPS, certificates and TLS SNI during the handshake must also be accounted for before HTTP request handling.

### Duplicate Upstream or Zone Errors

Two separate config files might declare the same `upstream app_backend { ... }` name or incompatible shared zones. If both are included, configuration errors result. As configurations expand to caching (`proxy_cache_path`), rate limiting (`limit_req_zone`), and upstream zones (`zone`), define **one declaration location** and **reference locations**. Directories only organize files; they do not resolve name collisions.

## 11. Practice Lab: Two Layouts, Same Reverse Proxy Result

Goal: configure `app.example.test` to forward requests to backend `127.0.0.1:3000`, using one of the two layouts. Practice on a lab host with Nginx installed, a valid `http` config, and a backend serving HTTP on port 3000.

### Shared Site Configuration

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    access_log /var/log/nginx/app-access.log;
    error_log /var/log/nginx/app-error.log warn;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

**Option A — host includes `sites-enabled/*`:**

- Save the snippet above to `/etc/nginx/sites-available/app.example.test`.
- Create symlink `/etc/nginx/sites-enabled/app.example.test` pointing to the source file.
- Verify `nginx -T` displays `sites-enabled/app.example.test` with the right config.

**Option B — host includes `conf.d/*.conf`:**

- Save the snippet above to `/etc/nginx/conf.d/app.example.test.conf`.
- No `sites-enabled` symlink is needed if that convention is unused.
- Verify `nginx -T` displays `conf.d/app.example.test.conf`.

**Pick one option; do not deploy both simultaneously** for the same site if both paths are included.

Then test:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
curl -i -H 'Host: app.example.test' http://127.0.0.1/
~~~

`systemctl` applies only if Nginx is managed by systemd. In all cases, **reload only when `nginx -t` passes**, and confirm Nginx actually listens on port 80 at the test address.

If you receive HTTP `502`, test the backend directly:

~~~bash
curl -i http://127.0.0.1:3000/
~~~

If the backend does not respond, the issue is connectivity to the application or the application itself, not choosing `sites-enabled` vs `conf.d`. If a different page is returned, check `server_name`, `Host`, port, and the default virtual host.

### Extended Scenarios

When a site needs multiple backends, you can place `upstream app_backend { ... }` in the same site file or in a shared declarations file included **once** inside `http`. When TLS is needed, put `listen 443 ssl`, `ssl_certificate`, and `ssl_certificate_key` in the matching `server`. For rate limiting, define `limit_req_zone` in `http` and apply `limit_req` in `server`/`location`. With caching, WebSocket, or gRPC, the directives change, while the principle of **configuration included in the right place** remains unchanged.

What must remain invariant is: **only one valid configuration set is loaded by Nginx for the running instance**, followed by live request verification.

## 12. Self-Check

1. Does Nginx automatically load every file in `sites-available` simply because the directory exists?
2. On a machine with only `conf.d` and no `sites-enabled`, is it mandatory to create Debian-style directories to configure virtual hosts?
3. If `nginx.conf` has `include /etc/nginx/sites-enabled/*;`, does renaming symlink `app` to `app.disabled` disable the site?
4. If `nginx.conf` has `include /etc/nginx/conf.d/*.conf;`, is `app.conf.bak` loaded? What about `old-backup.conf`?
5. Why can putting an entire `http { ... }` block inside `conf.d/app.conf` cause an error?
6. When `nginx -t` succeeds but requests to `app.example.test` still hit the default page, what should you inspect?
7. When using a Docker image with `default.conf` and adding `api.conf`, does Nginx automatically disable `default.conf`?
8. Why can declaring `app.example.test` in both `sites-enabled` and `conf.d` trigger errors or warnings?
9. Which command inspects the files Nginx **actually** loads, and why shouldn't the entire output be shared carelessly?
10. If a service specifies a config file via `-c`, should you assume `nginx -T` reads the same file used by that service?

**Suggested answers:**

1. No; an `include` path or other reference is required.
2. No; use `*.conf` files under the existing layout if included properly.
3. Not necessarily; `*` still matches `app.disabled`.
4. `app.conf.bak` does not match `*.conf`; `old-backup.conf` does match.
5. Because a file already included inside `http` cannot contain a nested `http` block.
6. Check `listen`, `Host`/`:authority`, `server_name`, default virtual server, and SNI if using HTTPS.
7. No; every file matching the include can still be loaded.
8. Because Nginx may load two conflicting definitions sharing `listen`/`server_name` or other components.
9. `nginx -T`; output may expose sensitive data from configuration files.
10. No; match the actual startup command and `-c`/`-p` options of the instance.

The golden rule when managing Nginx configs is **tracing `nginx.conf → include → loaded files → directive context`**. `sites-available`, `sites-enabled`, and `conf.d` are simply organizational conventions for managing that chain. Once you know exactly what Nginx reads, you can apply virtual host, reverse proxy, TLS, and upstream knowledge across distributions without depending on directory names from any particular tutorial.
