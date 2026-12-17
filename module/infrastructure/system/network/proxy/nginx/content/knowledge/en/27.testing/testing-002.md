# Checking Syntax, Modules, and Merged Configuration Before Running

A single standalone Nginx file can look valid while the entire service still fails to start because an include file is missing, a directive sits in the wrong context, a dynamic module does not exist, or a certificate is unreadable. Real-world configurations are typically assembled from multiple files and multiple inheritance layers; therefore, checking an isolated snippet is not enough to confirm Nginx can load the intended configuration.

Before reloading or starting Nginx, you need to identify the exact binary used by the service, inspect its version and modules, run configuration checks with the right prefix and main file, and then read all included content to review contexts, virtual hosts, locations, upstreams, and related directives. The two most important commands are **nginx -t** to test the configuration and **nginx -T** to test while printing the configuration along with included files. The **nginx -V** command helps determine the binary's version and build parameters.

This lesson walks through the pre-flight verification workflow, distinguishes what each command proves, verifies static and dynamic modules, reads the merged configuration, identifies common errors, and builds a checklist suitable for Nginx running on a host or inside containers.

## 1. Why Must the Entire Configuration Be Checked?

Nginx reads configuration from the main file and files loaded via the **include** directive. A typical configuration may contain:

- The main file with main, events, and http contexts.
- Files declaring upstreams and maps.
- Virtual hosts in sites or conf.d directories.
- Shared snippets for TLS, proxy headers, and security headers.
- Configurations for caching, logging, rate limiting, and monitoring.
- Dynamic modules loaded from separate library files.
- Certificate files, private keys, MIME types, resolvers, or runtime paths.

An error in any dependency can prevent Nginx from loading the configuration. For example:

- An include file does not exist or has wrong read permissions.
- A directive is placed in an unsupported context.
- A module was not built or not loaded.
- A dynamic module is incompatible with the Nginx binary.
- Two server blocks declare conflicting listen/default server settings.
- A certificate or private key cannot be opened.
- A directive argument is invalid for the running version.
- Relative paths resolve from a different prefix than expected.

Pre-flight checks catch configuration errors before they impact traffic. However, syntax checking does not replace functional testing: a syntactically valid configuration can still route requests to the wrong backend, return the wrong content, or leak data via caching.

## 2. Distinguishing Nginx Check Commands

| Command | Information provided | When to use |
|---|---|---|
| **nginx -v** | Prints Nginx version | Identify binary version |
| **nginx -V** | Prints version and build/configure arguments | Check modules, build options, and default prefix |
| **nginx -t** | Checks syntax and attempts to open referenced files | Confirm configuration can be loaded at test level |
| **nginx -T** | Performs the same check as -t and prints the read configuration including included files | Review merged configuration and locate failing files |
| **nginx -q** | Suppresses non-error messages during configuration testing | Use in scripts needing concise output |

### 2.1. Checking Version with nginx -v

~~~bash
nginx -v
~~~

The command usually prints the version to standard error. Example:

~~~text
nginx version: nginx/1.26.x
~~~

Values are illustrative only. The version must be cross-checked against support policies, directives in use, and the target environment's binary.

### 2.2. Checking Build Options with nginx -V

~~~bash
nginx -V 2>&1
~~~

This command displays the version, compiler, and configure arguments used at build time. Look for flags such as:

- **--with-http_ssl_module:** builds the HTTP TLS/SSL module.
- **--with-http_stub_status_module:** builds the stub_status status module.
- **--with-stream:** builds the stream module.
- **--with-stream_ssl_module:** builds TLS support for stream if the stream module is built accordingly.
- **--with-compat:** enables compatibility for certain dynamic modules under matching conditions.
- **--add-module** or **--add-dynamic-module:** indicates additional modules built from source.

This output is evidence of the invoked binary's build options. It does not by itself prove that all dynamic modules are successfully loaded in the running configuration. To verify that, inspect `load_module` directives and run `nginx -t`.

### 2.3. Checking Configuration with nginx -t

~~~bash
sudo nginx -t
~~~

A successful result typically looks like:

~~~text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
~~~

On failure, Nginx usually reports the file, line, and cause. Example:

~~~text
nginx: [emerg] unknown directive "stub_status" in /etc/nginx/conf.d/status.conf:8
nginx: configuration file /etc/nginx/nginx.conf test failed
~~~

This message indicates the directive is unrecognized in the tested binary. The module may not be built, may not be loaded, or the directive may be misspelled. Check `nginx -V` and `load_module` configuration before fixing.

**nginx -t does not reload or restart Nginx.** It is a validation step. Only after it succeeds and necessary reviews are complete should you reload per the deployment procedure.

### 2.4. Printing Included Configuration with nginx -T

~~~bash
sudo nginx -T
~~~

This command tests the configuration and prints the files read, typically with a file header marker before each file's contents. This lets you identify which file a directive comes from and read the contents of included files.

Understand its limitation: **nginx -T does not produce a configuration fully normalized for all inheritance semantics**. It prints configuration contents after processing includes, so the reviewer must still understand Nginx contexts, ordering, inheritance rules, and matching to determine which directive applies to a specific request.

The output of `nginx -T` may contain internal hostnames, certificate paths, authentication settings, or sensitive information. Do not post the entire output into tickets, public chats, or unprotected CI logs. Extract only what is needed and redact secrets.

## 3. Identifying the Exact Binary and Config File Used by the Service

A host can have multiple Nginx binaries installed: an OS package binary, a custom-built binary, a binary inside a container, or a binary at a custom path. The `nginx` command in your shell may not be the binary the service is running.

### 3.1. Identifying the Binary in the Shell

~~~bash
command -v nginx
nginx -v
nginx -V 2>&1
~~~

On Linux, you can check further:

~~~bash
readlink -f "$(command -v nginx)"
~~~

If the result is `/usr/sbin/nginx`, use that exact path when testing. If the shell invokes `/usr/local/nginx/sbin/nginx` while systemd runs `/usr/sbin/nginx`, check results may differ from the configuration the service actually loads.

### 3.2. Inspecting the systemd Unit

~~~bash
systemctl cat nginx
systemctl show nginx -p ExecStart -p ExecReload -p Environment
systemctl status nginx
~~~

Identify:

- The binary invoked in `ExecStart`.
- Whether the config file is specified via `-c`.
- Whether the prefix is specified via `-p`.
- Whether environment variables or wrapper scripts affect how it runs.
- Which signal or command `ExecReload` sends.

Then run checks using the corresponding binary, prefix, and config file. Example:

~~~bash
sudo /usr/sbin/nginx -t -p /etc/nginx/ -c nginx.conf
sudo /usr/sbin/nginx -T -p /etc/nginx/ -c nginx.conf
~~~

Replace paths with the unit's actual values. If the service runs via a wrapper or extra global flags, reproduce all relevant arguments when testing.

### 3.3. Checking Inside Containers

If Nginx runs in Docker, run commands inside the exact container:

~~~bash
docker exec nginx-proxy nginx -v
docker exec nginx-proxy nginx -V 2>&1
docker exec nginx-proxy nginx -t
docker exec nginx-proxy nginx -T
~~~

The name **nginx-proxy** is an example; replace it with the actual container. Testing on the host is insufficient if binaries, include files, or modules exist only inside the image/container.

With Kubernetes, you can check inside the running container:

~~~bash
kubectl exec deploy/nginx-proxy -c nginx -- nginx -t
kubectl exec deploy/nginx-proxy -c nginx -- nginx -V
~~~

Deployment and container names must match the actual manifest. If a Pod has multiple replicas, verify the right Pods/replicas being deployed; do not assume all replicas share the same file mounts or image digest.

## 4. Understanding Contexts and Include Structure

Nginx uses contexts to define where directives are allowed and their scope of application. An included file is read as content at the location of the `include` directive, so the context of an included file is the context where it is loaded.

### 4.1. Main Contexts

| Context | Example directives | Role |
|---|---|---|
| Main | worker_processes, error_log, pid, load_module | Process-level configuration |
| Events | worker_connections, use | Connection handling configuration |
| HTTP | upstream, map, log_format, proxy_cache_path, limit_req_zone | Shared HTTP configuration |
| Server | listen, server_name, access_log, ssl_certificate | Virtual host |
| Location | root, alias, proxy_pass, limit_req, add_header | Specific URI handling |
| Stream | server, upstream, proxy_pass in TCP/UDP | Transport-layer proxy when stream module is present |

Structure example:

~~~nginx
worker_processes auto;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    include mime.types;
    default_type application/octet-stream;

    upstream app_backend {
        server 127.0.0.1:3000;
    }

    server {
        listen 80;
        server_name app.example.com;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
~~~

HTTP `upstream` directives must reside in the `http` context; HTTP `server` resides in `http`; `location` resides in `server` or other appropriate contexts. If you place `upstream` inside `location` or `worker_connections` inside `http`, `nginx -t` will report a context error.

### 4.2. Include Files Must Match the Context

Main file example:

~~~nginx
events {
    worker_connections 2048;
}

http {
    include conf.d/upstreams.conf;
    include sites/*.conf;
}
~~~

File **conf.d/upstreams.conf** contains:

~~~nginx
upstream app_backend {
    server 127.0.0.1:3000;
}
~~~

File **sites/app.example.com.conf** contains:

~~~nginx
server {
    listen 80;
    server_name app.example.com;

    location / {
        proxy_pass http://app_backend;
    }
}
~~~

Both files are included inside the `http` context, so the directives inside them must be valid in that context.

Do not include a file containing an `http` block inside another `http` block. Do not include a file containing a `server` block in `main` or `events`. When splitting configuration across multiple files, document the expected context of each file in its name or repository documentation.

### 4.3. Include Ordering and Conflicts

Files are included at the exact position of the `include` directive. Therefore, include order can affect configuration, especially when using:

- Directives that can be declared multiple times.
- `map` variables and `upstream` blocks referenced elsewhere.
- Directives at the same level with inheritance or override rules.
- Multiple server block files listening on the same address and port.
- Duplicate default servers or `server_name` entries.

Do not rely on wildcard file ordering as a hidden precedence mechanism. If order matters, declare explicit includes or design the configuration so it does not depend on file order.

For directives with inheritance rules, you cannot determine behavior simply by finding the last occurrence. For example, `access_log` and `error_log` have their own inheritance rules; `proxy_set_header` is conditionally inherited; `add_header` follows context inheritance rules. Read the documentation for the specific directive and inspect the context containing it.

## 5. Checking Static and Dynamic Modules

A directive only works if the module providing it is built into the binary or properly loaded.

### 5.1. Static Modules

Static modules are linked into the binary at build time. If the build includes the corresponding module, its directives can be used without `load_module`.

For example, if the binary is built with the HTTP SSL module, the configuration can use directives such as `ssl_certificate` in an HTTPS server. If the module is absent, `nginx -t` may report `unknown directive`.

Check:

~~~bash
nginx -V 2>&1
~~~

Look for the corresponding build flag such as `--with-http_ssl_module` or `--with-http_stub_status_module`.

Do not confuse module names with directives. For example, **ngx_http_stub_status_module** is the module name, whereas **stub_status** is the directive used in configuration.

### 5.2. Dynamic Modules

Dynamic modules are built as separate libraries and loaded via the **load_module** directive in the `main` context before any directives from the module are used.

Illustrative example:

~~~nginx
load_module modules/ngx_http_example_module.so;

worker_processes auto;

events {
    worker_connections 2048;
}

http {
    # HTTP configuration
}
~~~

The filename `ngx_http_example_module.so` is only a placeholder. Replace it with an actual module installed and compatible with the running binary.

Points to verify:

- The dynamic module library file exists at the declared path.
- The user/process has read permissions on the file and required library dependencies.
- The module is built for a compatible Nginx version.
- ABI and build options match; `--with-compat` supports certain cases, not guaranteed compatibility for every module.
- The `load_module` directive resides in the `main` context.
- The module is loaded before the configuration uses the module's directives.

If a module fails to load, Nginx may report file not found, inability to open shared library, or module binary incompatibility. Do not fix this by copying an arbitrary `.so` file into the modules directory. Install the proper package or build the module through a controlled process.

### 5.3. Verifying Which Modules Are Loaded

`nginx -V` shows build options, not a complete list of dynamic modules loaded at runtime. Combine:

1. Reading `load_module` directives in `nginx -T`.
2. Checking library files and access permissions.
3. Checking package/module versions.
4. Running `nginx -t` to have the binary actually load the modules and parse directives.
5. Reading error output if a module or dependency is invalid.

A module installed on disk without `load_module` in the configuration is not necessarily loaded. Conversely, a `load_module` line pointing to a missing library file will still fail the check.

## 6. Reading Merged Configuration with nginx -T

### 6.1. Finding Directive Sources

Run:

~~~bash
sudo nginx -T
~~~

The output usually contains a header per file, helping determine:

- Which main file is being read.
- Which files are included.
- The actual contents of server blocks.
- Directives defined at `http`, `server`, or `location` level.
- Whether an include file was loaded or not.

When output is long, you can write it to a permission-protected temporary file and search by directive or hostname. Example:

~~~bash
umask 077
dump_file="$(mktemp /tmp/nginx-config-dump.XXXXXX)"
sudo nginx -T > "$dump_file" 2>&1
grep -n "server_name app.example.com" "$dump_file"
grep -n "proxy_pass" "$dump_file"
~~~

Temporary files can contain sensitive data; restrict read permissions and delete them per policy after inspection. Do not push full dumps into logging systems or public shares.

### 6.2. Inspecting Virtual Hosts and Listeners

When reviewing server blocks, check:

- Do any server blocks use overlapping listen addresses/ports unexpectedly?
- Is the default server selected properly?
- Do `server_name` directives overlap or cover unintended hostnames?
- Are IPv4 and IPv6 declared appropriately?
- Do HTTP and HTTPS share consistent redirect/host policies?
- Do certificates and SNI match the hostnames?

Nginx can select the default server for an address/port when Host matches no `server_name`. A syntactically valid configuration can still route requests to an unintended default server.

### 6.3. Checking Location Matching

Read locations together rather than looking only at the location just edited. Common pattern:

~~~nginx
location = /health {
    return 200 "ok\n";
}

location ^~ /assets/ {
    root /srv/www;
}

location ~* \.(css|js|png)$ {
    expires 1h;
}

location / {
    proxy_pass http://app_backend;
}
~~~

Determine:

- Does an exact match apply to the URI under test?
- Which location is chosen as the longest prefix?
- Does `^~` stop regex evaluation per matching rules?
- Which regex location could be selected?
- Do internal redirects or rewrites send the request to another location?
- Does `proxy_pass` have a URI suffix, and how does the URI sent upstream change?

`nginx -T` shows loaded locations, but does not simulate requests to indicate which location will be chosen. Review matching rules and test with representative requests.

### 6.4. Checking Upstreams and Dependencies

Read all upstream groups and where they are referenced:

- Is the upstream name declared earlier or within valid configuration scope?
- Do IP addresses, ports, or hostnames match the environment?
- Are any peers duplicated or unexpectedly marked backup/down?
- Is a `resolver` needed if dynamic hostnames are used?
- Are timeouts and retries appropriate for the request type?
- Is the backend actually listening and reachable from Nginx?

`nginx -t` does not open connections to every upstream to verify they are up. After configuration passes syntax checks, use curl, health checks, or smoke tests to verify actual connectivity.

## 7. Checking Referenced Files and Permissions

`nginx -t` can catch many files that cannot be opened during configuration testing, such as:

- TLS certificates and private keys.
- Access logs and error logs.
- Include files.
- Map files or MIME types.
- Password or authentication files.
- Dynamic modules.

However, passing the check does not prove every file will remain present or readable by all workers at runtime. Check owner, permissions, mounts, and security policies.

### 7.1. Certificates and Private Keys

Example:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.com.key;
}
~~~

Verify:

- Files exist on the actual host/container.
- The Nginx master has permission to read the private key.
- Certificate and key match.
- Certificate chain is complete as required.
- Validity dates and hostnames are appropriate.
- Mount paths inside the container are right.

Do not print private keys to the terminal or pipeline logs. If you need to inspect certificates, use tools that display public metadata only and protect key file permissions.

### 7.2. Includes and Relative Paths

Relative paths are resolved relative to Nginx's prefix, not necessarily the shell's current working directory. When using `-p` or `-c`, resolution may differ from default invocations.

Example:

~~~bash
sudo nginx -t -p /etc/nginx/ -c nginx.conf
~~~

In the configuration:

~~~nginx
include conf.d/*.conf;
~~~

Nginx searches for files relative to the prefix and corresponding path. If the prefix is set differently, files may not be found or another configuration may be loaded. Always use the service's exact prefix.

### 7.3. File and Directory Permissions

Inspect path components:

~~~bash
namei -l /etc/nginx/tls/app.example.com.key
stat /etc/nginx/nginx.conf
stat /etc/nginx/tls/app.example.com.crt
~~~

File read permissions also depend on the master process user, worker user, groups, ACLs, and security mechanisms such as SELinux or AppArmor. Do not relax private key permissions to world-readable just to make `nginx -t` pass. Fix ownership/group or policies following least privilege.

## 8. Pre-Start or Pre-Reload Verification Workflow

A repeatable workflow:

1. Identify the exact host/container and Nginx binary that will run.
2. Record the version using `nginx -v`.
3. Inspect build options using `nginx -V`.
4. Confirm the main file, prefix, and service flags.
5. Review the diff or prepared configuration changes.
6. Run `nginx -t` using the exact binary, prefix, and main file.
7. Run `nginx -T` to review included files and merged configuration contents.
8. Verify modules, certificates, file paths, and access permissions.
9. Verify virtual host, location, upstream, and security policy logic.
10. Run smoke tests in a staging/test environment.
11. Only when all relevant checks pass, reload or start per the deployment procedure.
12. After reloading, check status, logs, and live requests.

### 8.1. Example Pre-Reload Check on Linux

~~~bash
NGINX_BIN="/usr/sbin/nginx"
NGINX_PREFIX="/etc/nginx/"
NGINX_CONF="nginx.conf"

sudo "$NGINX_BIN" -v
sudo "$NGINX_BIN" -V 2>&1
sudo "$NGINX_BIN" -t -p "$NGINX_PREFIX" -c "$NGINX_CONF"
sudo "$NGINX_BIN" -T -p "$NGINX_PREFIX" -c "$NGINX_CONF"
~~~

Variables are examples only. Replace them with the binary, prefix, and config file the service actually uses. `-T` can print sensitive content; protect the output.

After checks and review complete, reload:

~~~bash
sudo systemctl reload nginx
~~~

Then verify:

~~~bash
sudo systemctl status nginx
sudo journalctl -u nginx -n 100 --no-pager
curl -i -H 'Host: app.example.com' http://127.0.0.1/
~~~

If using HTTPS, also verify certificate and SNI:

~~~bash
curl -i --resolve app.example.com:443:127.0.0.1 \
  https://app.example.com/
~~~

`nginx -t` succeeding only means the configuration passed load-time validation. Smoke tests verify a specific request flow; additional tests are needed for changed features such as WebSocket, gRPC, caching, or access control.

## 9. Common Configuration Check Errors

| Message or symptom | Possible cause | Remediation |
|---|---|---|
| **unknown directive** | Missing/unloaded module, misspelled directive, or unsupported version | Check `nginx -V`, `load_module`, and version documentation |
| **directive is not allowed here** | Directive placed in wrong context | Move directive into the appropriate main/http/server/location |
| **unexpected end of file** | Missing brace or truncated include file | Read file and check block pairs |
| **open() failed (2: No such file or directory)** | Missing include file, certificate, or log path | Check paths relative to actual prefix |
| **Permission denied** | Nginx user lacks read/write access to file | Check owner, group, ACL, SELinux/AppArmor |
| **cannot load module** | Missing dynamic module, missing dependency, or incompatibility | Check `.so` file, package, ABI, and build profile |
| **duplicate listen options** | Server blocks have conflicting listen options | Review server blocks on the same address/port |
| **conflicting server name** | Hostname declared in multiple server blocks on same listener | Determine which virtual host owns the hostname |
| **host not found in upstream** | Upstream hostname cannot resolve at config load or resolver unsuitable | Check DNS, resolver, and runtime environment |
| `nginx -t` passes but returns 502 | Backend unreachable or connection refused | Check network, port, backend, and error log |
| `nginx -t` passes but wrong virtual host | Valid syntax but Host/listen/default server differs from expectation | Test with Host/SNI requests and inspect server selection |
| `nginx -T` missing expected file | Testing wrong binary, prefix, or main file; include not loaded | Check service arguments and include paths |

### 9.1. Distinguishing Configuration Errors from Runtime Errors

**Configuration errors** are usually caught by `nginx -t`: invalid syntax, invalid directives, missing modules, or unopenable referenced files.

**Runtime errors** may only appear under traffic: backend refusing connections, DNS changes, upstream timeouts, certificate chains incompatible with clients, runtime resource permissions, or unexpected location logic.

One passing `nginx -t` is not proof that the whole system works. After loading a configuration, you must inspect logs, metrics, and real requests.

## 10. Practice Exercise: Checking a Multi-File Configuration Before Running

**Scenario:** An Nginx reverse proxy has a main file, separate upstreams, separate virtual hosts, and a dynamic module. Before reloading, the operations team must confirm the right binary is used, the module loads, includes are complete, and routes are configured properly.

**Steps:**

1. Identify the binary and config file used by the service with `command -v`, `systemctl cat`, and `systemctl show`.
2. Run `nginx -v` and `nginx -V`; record the version, build flags, and required modules.
3. Read the main file to identify contexts and `include` directives.
4. Verify included files exist under the service's prefix.
5. Check `load_module` directives in the `main` context, `.so` files, and dependencies.
6. Run `nginx -t` using the exact binary, prefix, and main file.
7. Run `nginx -T`; locate `server_name`, `listen`, `location`, `upstream`, and `proxy_pass`.
8. Review location matching rules, default server, URI forwarding, timeouts, and retries.
9. Verify certificates, keys, log files, access permissions, and external dependencies.
10. In staging, send requests with the proper Host and SNI; confirm route, status, and backend.
11. If WebSocket, gRPC, caching, or access control changed, run corresponding smoke tests.
12. Only after checks pass, perform the reload; inspect error logs and test requests post-reload.
13. Save check results alongside the commit/release ID and binary version.

Example main file:

~~~nginx
load_module modules/ngx_http_example_module.so;

worker_processes auto;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    include mime.types;
    default_type application/octet-stream;

    include conf.d/upstreams.conf;
    include sites/*.conf;
}
~~~

Example upstream file:

~~~nginx
upstream app_backend {
    server 127.0.0.1:3000;
    server 127.0.0.1:3001;
}
~~~

Example virtual host:

~~~nginx
server {
    listen 80;
    server_name app.example.com;

    location = /health {
        access_log off;
        return 200 "ok\n";
    }

    location /api/ {
        proxy_pass http://app_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
~~~

In the example, the dynamic module filename is illustrative only and must be replaced with an actually built module. If no module is needed, omit the `load_module` line. MIME types, upstream, and virtual host files must exist in the proper locations relative to the prefix. Run `nginx -t` before reloading; do not copy illustrative configs to production without adjusting hostnames, upstreams, modules, and paths.

**Completion Criteria:**

- Distinguish `nginx -v`, `nginx -V`, `nginx -t`, and `nginx -T`.
- Identify the exact binary, prefix, and config file of the service.
- Explain static modules and dynamic modules.
- Verify `load_module`, library files, and compatibility.
- Read included files and the contexts containing them.
- Review virtual hosts, location matching, and upstreams from the merged config.
- Distinguish configuration errors from runtime errors.
- Protect `nginx -T` output and private key information.
- Reload only after required checks and smoke tests pass.

## 11. Self-Check Questions

1. How does `nginx -t` differ from `nginx -T`?
2. What does `nginx -V` help determine about modules and build options?
3. Why must you use the exact binary that systemd or the container is running?
4. In which context is an `include` directive processed?
5. Why should an include file containing a `server` block not be loaded in the `main` context?
6. How do static modules differ from dynamic modules in how they are loaded?
7. In which context is `load_module` allowed?
8. Does `nginx -T` provide a configuration completely normalized by inheritance rules?
9. Why can `nginx -t` succeed yet still return 502 under traffic?
10. What sensitive information might appear in `nginx -T` output?
11. When Kubernetes or Docker runs Nginx, why check from inside the exact container?
12. What needs to be checked before reloading a new configuration?

Pre-flight configuration checking requires confirming the exact binary, prefix, main file, required modules, and all included content. Use `nginx -V` to understand the build, `nginx -t` to validate loadability, and `nginx -T` to review the read configuration files. Then verify virtual host, location, upstream, and dependency logic with appropriate smoke tests. Only reload once the configuration passes checks and post-load results can be verified.
