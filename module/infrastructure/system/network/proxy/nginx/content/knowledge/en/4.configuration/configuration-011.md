# Checking Syntax with nginx -t and Viewing Combined Configuration with nginx -T

## 1. Objectives and Usage Scenarios

Nginx can serve as a web server, reverse proxy, TLS/HTTPS termination point, and load balancer in front of applications. Real systems usually split configuration across multiple files: a main file declaring process, HTTP, and module settings; child files defining virtual hosts with `server`, URL routes with `location`, backend pools with `upstream`, caching, WebSocket, gRPC, rate limiting, access control, and logging.

When making a small edit—such as switching `proxy_pass` from backend A to backend B—the change can fail for many reasons: a missing `;`, mismatched curly braces, a directive in the wrong context, an uninstalled module's directive, an unincluded `include` file, or an operator accidentally testing a different Nginx instance's config.

Two essential commands in this workflow are:

- **`nginx -t`**: validates configuration syntax and attempts to open files referenced by Nginx during validation.
- **`nginx -T`**: performs the same validation as `-t` and prints the main configuration file along with all files loaded via `include`.

This lesson belongs to the **Configuration** chapter of the **NETWORK_PROXY_NGINX** module. After finishing, readers can explain the difference between the two flags, trace errors by line number and file path, audit `include` chains, diagnose why a virtual host does not appear, and design a safe verification workflow before reloading Nginx.

## 2. Nginx Configuration Is a Tree of Contexts and Include Files

### 2.1. Two-File System Example

Suppose a lab environment uses `/etc/nginx/nginx.conf` as its main file:

~~~nginx
# /etc/nginx/nginx.conf
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream app_backend {
        server 127.0.0.1:9000;
        keepalive 16;
    }

    include /etc/nginx/conf.d/*.conf;
}
~~~

The second file is `/etc/nginx/conf.d/app.conf`:

~~~nginx
# /etc/nginx/conf.d/app.conf
server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/app-access.log;

    location /api/ {
        proxy_pass http://app_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /static/ {
        root /srv/www;
        try_files $uri =404;
    }
}
~~~

The parsed configuration tree can be pictured as:

~~~text
nginx.conf
├── worker_processes
├── events { ... }
└── http {
      ├── upstream app_backend { ... }
      └── include /etc/nginx/conf.d/*.conf
                 └── app.conf
                     └── server {
                           ├── listen / server_name
                           ├── location /api/      -> app_backend
                           └── location /static/   -> /srv/www/...
                        }
   }
~~~

Even though `server` resides in a separate file, it **still sits inside the `http` context** because of where `include` appears. Loading that same file inside `events` triggers a context error. `include` organizes contents across files; it never creates or changes contexts.

Paths and ports in this example are for practice only; adjust them to your deployment environment. `/static/logo.png` corresponds to `/srv/www/static/logo.png` under `root /srv/www;` in this sample.

### 2.2. "Combined Configuration" Is Not a Normalized Configuration

When running `nginx -T`, Nginx prints each file's contents preceded by a source marker, such as:

~~~text
# configuration file /etc/nginx/nginx.conf:
worker_processes auto;
...
    include /etc/nginx/conf.d/*.conf;
...
# configuration file /etc/nginx/conf.d/app.conf:
server {
    listen 8080;
    ...
}
~~~

The `...` ellipses represent omitted lines for readability. Real output includes the full contents of loaded files, not just those snippets.

"Combined" here means **viewing the main file and all included files in a single output**. `nginx -T` does not emit a flattened file with `include` lines expanded inline, inherited values precomputed, or `location` blocks sorted. To know which `server` and `location` actually handle a request, you still must apply Nginx's virtual host selection, location precedence, and rewrite/proxy rules.

## 3. Validating with `nginx -t`

### 3.1. Running the Command

On Linux:

~~~bash
sudo nginx -t
~~~

Typical success output:

~~~text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
~~~

Where:

- `syntax is ok`: the parser understood the configuration structure and present directives for the active binary/modules.
- `test is successful`: Nginx completed all `-t` validation checks, including attempting to open referenced files required by the test phase.

Exact wording may vary slightly across packages. The process exit code is useful in scripts: **0 indicates success, non-zero indicates failure**. In a shell:

~~~bash
sudo nginx -t
echo $?
~~~

Run `echo $?` immediately afterward because the shell updates it after every command. In pipelines using `|`, the default exit status belongs to the last command in the pipeline; when checking Nginx's exact exit code in automation, run it directly or enable `pipefail` in a supporting shell.

### 3.2. Types of Errors Detected

| Issue category | Example | Why it fails |
|---|---|---|
| Syntax error | Missing `;`, missing `}` | Parser cannot parse structure |
| Context error | `location` outside an appropriate `server` | Directive is disallowed at that position |
| Unknown directive | `brotli on;` when Brotli module is missing | Binary does not recognize directive |
| Invalid parameter | Wrong value type for a directive | Parameter check or parser catches error |
| Conflicting declarations | Duplicate upstream/zone/listener definitions | Violates configuration rules |
| Referenced file issue | Include file, certificate, or key cannot be opened/read | Cannot complete required test step |
| Other initialization errors | Depends on module, resource, and version | Build detects failure during test pass |

Note: `-t` attempts to open certain referenced files, **not verify the existence and read permissions of every file future requests might access**. For example, `root /srv/www;` passes even if a specific image file does not yet exist.

### 3.3. What `-t` Does Not Guarantee

A configuration passing `nginx -t` can still fail when serving live traffic:

- The backend behind `proxy_pass` is down, a firewall blocks connections, or upstream returns 502/504.
- `server_name` and `listen` are valid, yet requests land on a different default virtual host than expected.
- Two valid `proxy_pass` variants forward different URIs, causing the application to return 404.
- TLS certificates are readable, yet hostname/SNI, trust chain, or expiration fail client checks.
- Cache HIT/MISS rules, WebSocket upgrades, gRPC, or `limit_req` behave differently from requirements.
- Actual static files are missing, worker permissions forbid reading, or storage is slow.
- The service has not been reloaded, since `-t` **only checks files on disk** without pushing them to running workers.

Therefore, `nginx -t` is a pre-deployment baseline check that must be paired with live request tests and log/metric inspection after reload.

## 4. Viewing Loaded Configuration with `nginx -T`

### 4.1. Using Uppercase T

~~~bash
sudo nginx -T
~~~

`-T` first runs the same check as `-t`, then dumps the loaded files. Check results/errors typically go to stderr, while configuration contents go to stdout. In an interactive terminal, both streams appear together.

To page through output:

~~~bash
sudo nginx -T 2>&1 | less
~~~

To quickly locate virtual hosts or proxy routes:

~~~bash
sudo nginx -T 2>&1 | grep -nE 'configuration file|include |server_name|upstream |proxy_pass'
~~~

`grep` prints only matching lines, so inspect surrounding lines to see which `location` and `server` own a given `proxy_pass`. When `nginx -T` fails while piped through `grep`, the pipeline exit code can mislead; in automation, run `nginx -t` separately or handle pipeline exit codes properly.

### 4.2. Finding Why a File Is Not Loaded

Suppose a team created `/etc/nginx/conf.d/new-app.conf.disabled` to stage a virtual host, and validation succeeds yet traffic shows no change. If the main file only has:

~~~nginx
include /etc/nginx/conf.d/*.conf;
~~~

then `new-app.conf.disabled` **does not match** `*.conf`. The file stays unloaded even though `nginx -t` passes.

How to investigate:

1. Run `nginx -T` on the exact host/container.
2. Search for marker `# configuration file ...new-app...`.
3. If absent, inspect the `include` chain and whether the filename matches the glob.
4. If present, inspect `server`, `listen`, `server_name`, TLS, and `location`.
5. Confirm the service was reloaded before testing runtime behavior.

An `include` glob matching zero files may emit no error; never assume a new site is loaded simply because `syntax is ok`.

### 4.3. Pitfalls When Reading Dumps

- **Wrong file:** on hosts with multiple Nginx binaries or containers, `nginx -T` may be reading a different configuration tree.
- **Wrong timing:** the dump reflects files on disk when the command ran; active workers may still be serving configuration from before the last reload.
- **Wrong inheritance:** a directive in `http` may apply to `server`/`location` unless overridden or subject to module exceptions; the dump does not precompute effective values.
- **Wrong precedence:** multiple `location` blocks may match a request; declaration order in the file does not always decide the final route.
- **Secret exposure:** dumps can include tokens, auth headers, internal paths, or sensitive strings written directly in config files.

`nginx -T` output is **neither a live memory snapshot of master/workers** nor a full request-routing simulator.

### 4.4. Keeping `-T` Output Secure

Because it may expose sensitive data, avoid posting dumps to public tickets, Git commits, or widely readable CI/CD logs. When saving a copy for review, apply tight permissions and strip secrets before sharing.

Example saving to a file with restricted default permissions in Bash on Linux:

~~~bash
umask 077
sudo nginx -T > nginx-config-review.txt 2> nginx-test.log
~~~

Subtle detail: `sudo` applies to the `nginx` process, while file creation via `>` is performed by the invoking shell. `umask 077` restricts newly created shell files to the owner (subject to filesystem and policy). Use an authorized directory, verify permissions, and delete the dump once no longer needed.

## 5. Verifying the Right Nginx Binary, Main File, and Prefix

### 5.1. Identify the Binary and Default Paths

~~~bash
nginx -v
nginx -V 2>&1
~~~

`nginx -v` shows version. `nginx -V` adds build details such as `--prefix`, `--conf-path`, `--modules-path`, and compiled modules. Depending on packaging, the main file may not live at `/etc/nginx/nginx.conf`.

Do not rely solely on `which nginx` to determine which binary the service runs: a host can simultaneously carry an OS package Nginx, a custom build, or a containerized binary. Cross-check the running process command line, service unit, and application config.

### 5.2. Options `-c` and `-p`

~~~bash
sudo nginx -t -c /etc/nginx/nginx.conf
sudo nginx -T -c /etc/nginx/nginx.conf

# Lab example with dedicated prefix and main file.
nginx -t -p /opt/nginx-lab/ -c conf/nginx.conf
~~~

- `-c <file>`: selects the main configuration file.
- `-p <prefix>`: selects the Nginx path prefix, affecting how relative paths are resolved under corresponding rules.
- Some relative paths in directives follow specific module/context resolution rules; use absolute paths whenever clarity matters.

**Must stay consistent:** use the exact same binary, prefix, and configuration file when testing, reloading, and operating. Testing one file and reloading a service pointing to another provides zero guarantee.

### 5.3. Checking Configuration Inside a Container

For a Docker container named `nginx-proxy`:

~~~bash
docker exec nginx-proxy nginx -t
docker exec nginx-proxy nginx -T
~~~

Both commands inspect files and the binary **inside the container**, where volume mounts, permissions, modules, and paths can differ from the host. Across multiple replicas, ensure configuration artifacts are tested and deployed consistently. Passing in one container does not speak for other replicas if images, volumes, or environments differ.

## 6. Editing, Validating, and Reloading Workflow

When modifying reverse proxies or virtual hosts, follow this sequence:

1. **Define scope:** which site, `server`, `location`, or `upstream` needs changing; which file holds it.
2. **Edit cleanly:** preserve rollback ability; avoid changing unrelated sections simultaneously.
3. **Run `nginx -t`:** require exit code 0; if it fails, fix the exact cause.
4. **Run `nginx -T` when needed:** verify included files and new lines truly appear in the config to be loaded.
5. **Reload the service:** use the proper process manager, such as `sudo systemctl reload nginx` on systemd or `sudo nginx -s reload` when managed directly via Nginx signals.
6. **Verify runtime:** check service health, `error_log`, HTTP/HTTPS responses, backends, access logs, and latency metrics.
7. **Roll back per deployment procedure** if live behavior breaks, then re-verify after recovery.

Example commands on a Linux host with systemd:

~~~bash
sudo nginx -t
sudo nginx -T 2>&1 | less

# Reload only after configuration and diff have been reviewed.
sudo systemctl reload nginx

systemctl status nginx
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/api/health
~~~

`nginx -t` **never reloads automatically**. `systemctl reload nginx` does not replace real request testing either, because reload behavior depends on the service unit, and the service may stay up while routes fail. Nginx normally minimizes disruption during reload by spawning new workers and letting old workers finish in-flight connections, yet that does not guarantee "zero disruption under all conditions."

## 7. Analyzing Typical `nginx -t` Errors

### 7.1. Missing Semicolon

Invalid configuration:

~~~nginx
http {
    server {
        listen 8080;
        server_name app.example.test
        location / {
            return 200 "ok";
        }
    }
}
~~~

`server_name` is missing `;`. The parser may report:

~~~text
nginx: [emerg] directive "server_name" is not terminated by ";" ...
~~~

This is an illustrative error format; the reported line number can trail the missing character. Fix it to `server_name app.example.test;` and re-run `nginx -t`.

### 7.2. Placing HTTP `server` Inside `events`

Invalid configuration:

~~~nginx
events {
    worker_connections 1024;
    server {
        listen 8080;
    }
}
~~~

This can produce:

~~~text
"server" directive is not allowed here
~~~

In this lesson, HTTP `server` belongs inside `http`, for example:

~~~nginx
events {
    worker_connections 1024;
}

http {
    server {
        listen 8080;
    }
}
~~~

Do not guess context from a directive name alone: Nginx has many modules, and some directive names appear across different contexts.

### 7.3. Missing Module or Nonexistent Feature

A configuration containing `brotli on;` on a binary lacking that module can produce:

~~~text
unknown directive "brotli"
~~~

Check version-specific documentation, `nginx -V`, dynamic module status, and OSS/Plus packaging. Do not load modules from untrusted sources or assume an `include` alone grants features the binary does not provide.

### 7.4. Unable to Open File or TLS Error

Illustrative messages:

~~~text
open() "/etc/nginx/conf.d/site.conf" failed (2: No such file or directory)
cannot load certificate "/etc/nginx/tls/example.crt" ...
~~~

Check paths, permissions, symlinks, mounts, certificate format, and cert/key pairing. Never "fix" permissions by making private keys world-readable. Some files are verified at parse time, yet you must still test TLS connections with real hostnames and SNI after reload.

### 7.5. Test Succeeds Yet Returns 502

The following configuration is syntactically valid:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

If nothing listens on port `9000`, `nginx -t` still passes. When clients request `/api/`, Nginx logs a connection error and returns `502 Bad Gateway`.

Investigate this with `error_log`, upstream connectivity, firewalls, DNS (if applicable), timeouts, and backend status. For upstream hostnames, DNS resolution timing varies by config style, `resolver`, variables, and version; do not assume `-t` catches all DNS failures.

### 7.6. Quick Lookup Table

| Symptom | Suspect | How to handle |
|---|---|---|
| `unexpected "}"` or `unexpected end of file` | Missing/extra braces | Inspect blocks near the reported line |
| `directive ... not terminated by ";"` | Missing `;` | Check the directive immediately before where the parser stopped |
| `directive ... not allowed here` | Wrong context | Check `http` → `server` → `location` |
| `unknown directive` | Typo, missing module, different edition | Check build info and documentation |
| `open() ... failed` | Wrong path/permissions/mount | Verify file, include, permissions |
| `duplicate ...` | Duplicate names or same content included twice | Inspect files and markers in `nginx -T` |
| `-t` passes, wrong site served | `listen`, `server_name`, or not reloaded | Test with exact Host/SNI and check default server |
| `-t` passes, backend returns 502/504 | Upstream connectivity or timeout | Read logs, test backend directly |

## 8. Two Logical Mistakes `-t` Will Not Catch

### 8.1. Valid Virtual Host Yet Requests Hit Another Server

~~~nginx
server {
    listen 8080 default_server;
    server_name _;
    return 404;
}

server {
    listen 8080;
    server_name api.example.test;

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Both `server` blocks are valid. Requests with `Host: other.example.test` hit the default server and get 404; syntax testing reports no errors. Use `nginx -T` to inspect `listen`/`server_name` blocks on the same port, then test:

~~~bash
curl -i -H 'Host: api.example.test' http://127.0.0.1:8080/
curl -i -H 'Host: other.example.test' http://127.0.0.1:8080/
~~~

With HTTPS, virtual host selection also involves SNI. When a server listens on 443 with a trusted certificate, test with:

~~~bash
curl -v --resolve api.example.test:443:127.0.0.1 https://api.example.test/
~~~

`--resolve` routes the hostname to the test IP **without disabling certificate verification**.

### 8.2. Trailing `/` on `proxy_pass` Changes the Path

Both configurations are valid:

~~~nginx
# A: proxy_pass has no URI part.
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

~~~nginx
# B: proxy_pass has URI part "/".
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

For `GET /api/users` in this simple case, A forwards `/api/users`, whereas B replaces prefix `/api/` with `/` and forwards `/users`. Rewrites, regex `location`s, variables in `proxy_pass`, and normalized URIs follow additional rules. `nginx -T` shows the loaded config; only testing against the backend confirms the exact URI received.

## 9. Auditing Other Features with `nginx -T`

| Feature | Key directives to locate | Additional verification tests |
|---|---|---|
| Reverse proxy / load balancing | `upstream`, `server`, `proxy_pass`, timeouts | Call endpoints, check which node receives traffic, test backend failure |
| TLS/HTTPS | `listen ... ssl`, `ssl_certificate`, `ssl_certificate_key` | Verify cert chain, hostname/SNI, TLS handshake |
| WebSocket | `proxy_http_version`, `Upgrade`/`Connection` headers, timeouts | Upgrade handshake and bidirectional data transfer |
| gRPC | `grpc_pass`, compatible listener/HTTP2 setup | gRPC client real RPC call and check status/trailers |
| Cache | `proxy_cache_path`, `proxy_cache`, `proxy_cache_key` | Verify HIT/MISS/BYPASS and privacy policies |
| Rate limiting | `limit_req_zone`, `limit_req`, `limit_conn` | Generate keyed load and observe burst/status |
| Access control | `allow`/`deny`, `auth_basic`, `auth_request` if used | Requests across different roles/IPs |
| Logging | `log_format`, `access_log`, `error_log` | Confirm logs actually write, right format and permissions |

Seeing a directive in the dump does not prove the feature works properly. Conversely, not seeing a directive could reflect defaults, another mechanism, or handling in an external tier in front of Nginx.

## 10. Automating Validation in CI/CD

A reliable pipeline uses the same binary, modules, and file tree as the deployment target:

~~~text
Edit .conf files
        |
        v
Prepare matching image/binary + include files
        |
        v
     nginx -t --------> error: fail pipeline, read stderr
        |
      success
        v
Inspect nginx -T when auditing files/sites/routes
        |
        v
Test HTTP/TLS/upstreams in staging
        |
        v
Deploy/reload and monitor runtime
~~~

Minimal Bash script:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

nginx -t -c /etc/nginx/nginx.conf

# Request testing and deployment steps run via your dedicated workflow.
# Dump nginx -T only where logs and sensitive data are properly controlled.
~~~

`set -euo pipefail` is **Bash** syntax, not Nginx syntax; other shells may not behave identically. Testing on a build machine and running production on different Nginx versions can produce mismatches in modules, paths, permissions, or build options. Tie validation results to the exact artifact/image being deployed.

## 11. Practice Exercises

### Exercise 1 — Find the Error

~~~nginx
events {
    worker_connections 1024;
}
http {
    server {
        listen 8080
        server_name demo.example.test;
        location / {
            return 200 "hello";
        }
    }
}
~~~

**Question:** what error will `nginx -t` report? **Hint:** missing `;` after `listen 8080`. Fix that line and re-test before reloading.

### Exercise 2 — Why Does the New Host Not Appear?

The main file has `include /etc/nginx/conf.d/*.conf;`, yet the team saved the config at `/etc/nginx/conf.d/payment.conf.off`. `nginx -t` passes, and requests still hit the old site.

**Hint:** the glob does not match the new filename; `nginx -T` shows no marker for that file. Rename the file or adjust the include, re-test, and reload. Then verify Host/port with real requests.

### Exercise 3 — Backend Down Yet Test Stays Green

`proxy_pass http://127.0.0.1:9999;` is validly declared, though nothing listens on `9999`.

**Question:** how does `nginx -t`'s result differ from the HTTP response? **Hint:** config test still passes; client requests can receive 502. Check the backend and Nginx logs.

### Exercise 4 — Distinguish Dump from Runtime

A colleague says: "`nginx -T` printed `location /new/`, so workers are already serving `/new/` with the new config."

**Hint:** not necessarily. The dump reflects files read when the command ran; workers may not have reloaded yet. Verify reload completion and live requests post-deployment.

### Exercise 5 — Design an HTTPS Checklist

The team just added `secure.example.test` on port 443. **Task:** list at least five verification steps.

**Suggested answer:** verify exact binary/config file; run `nginx -t`; inspect `nginx -T` for include, `server_name`, port 443 listener, and cert paths; perform controlled reload; test TLS with valid SNI/hostname; check error log, status codes, and response times.

## 12. Takeaways

1. **`nginx -t`** validates syntax along with file-open/initialization checks supported by test mode; its exit code is a crucial automation signal.
2. **`nginx -T`** validates and prints the main file and included files, helping diagnose missing configs, duplicate loads, or environment drift.
3. **Valid configuration does not guarantee correct operation.** `server_name`, `location`, backends, TLS, WebSocket, gRPC, caching, and rate limits must be tested with live traffic.
4. **A dump is not necessarily the running configuration** if files changed without a reload; always verify changes after reloading.
5. **Protect `-T` output** because it may expose tokens, internal paths, and sensitive values embedded in configuration files.

The workflow for Nginx web servers and reverse proxies: **validate with `nginx -t` → audit with `nginx -T` when needed → controlled reload → test endpoints, read logs, and monitor metrics**. This forms the foundation for verifiably changing virtual hosts, upstreams, TLS/HTTPS, and extended features.
