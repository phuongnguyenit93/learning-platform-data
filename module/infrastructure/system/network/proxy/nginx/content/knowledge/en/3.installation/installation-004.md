# Reading `nginx -v` and `nginx -V` to Identify Version, Paths, and Modules

In the **Installation** chapter of the **NETWORK_PROXY_NGINX** module, the two commands `nginx -v` and `nginx -V` are the very first verification step after installing Nginx or before diagnosing a non-working configuration. They help answer three questions: **which Nginx version is being invoked, what default paths was the binary compiled with, and which modules/build options are available?**

This is a foundational skill when configuring Nginx as a web server or reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; it is equally useful when deploying caching, WebSocket, gRPC, access control, rate limiting, logging, and investigating errors between the proxy and backends.

**Learning outcomes:** After this lesson, you will be able to run both commands properly, interpret their outputs, look up default paths, recognize static/dynamic modules, and distinguish **binary capabilities** from **features enabled in the running configuration**.

## 1. Why Inspect the Binary Before Editing Configuration?

Even under the same Nginx name, installations can differ in:

- **Version:** operating systems, container images, or self-compiled builds may package different versions.
- **Paths:** one machine stores configurations at `/etc/nginx/nginx.conf`, while another may use `/usr/local/nginx/conf/nginx.conf`.
- **Modules:** some features are built into the binary, while others must be enabled at build time or loaded from dynamic module files.
- **Launch method:** the command in `PATH` might not be the binary that the service or container is actually using.

For example, a `listen 443 ssl;` configuration may report an unrecognized `ssl` parameter if the binary lacks HTTP SSL support. Similarly, a `stream { ... }` configuration may fail to run if the stream module is neither built in nor loaded. Before modifying multiple files, you need to know **which exact binary** and **which capabilities** are being tested.

Core takeaway: **`nginx -V` describes how the Nginx binary was compiled; it does not by itself prove the current configuration uses those features.**

## 2. Running `nginx -v` and `nginx -V`

### 2.1. `nginx -v`: Viewing the Short Version

On Linux or Unix:

```bash
nginx -v
```

Illustrative example output:

```text
nginx version: nginx/1.x.y
```

`1.x.y` is only an illustrative placeholder, **not a verified current version**. Use the number your machine actually prints.

This command is useful for quickly recording the version in installation logs, comparing two machines, or checking minimum requirements for a feature. It **does not display** compile-time paths or the list of build options.

### 2.2. `nginx -V`: Viewing Full Build Information

```bash
nginx -V
```

The **uppercase `V`** is crucial. The full output typically contains:

1. The version line `nginx version: nginx/...`.
2. Compiler and TLS library information if the build includes related support.
3. Lines describing TLS/SNI support where applicable to the build.
4. The `configure arguments: ...` line listing the options used during compilation.

A **simulated example for reading practice only**, not representing any specific installed package:

```text
nginx version: nginx/1.x.y
built by gcc 12.x
built with OpenSSL 3.x
TLS SNI support enabled
configure arguments: --prefix=/usr/share/nginx --sbin-path=/usr/sbin/nginx --modules-path=/usr/lib/nginx/modules --conf-path=/etc/nginx/nginx.conf --error-log-path=/var/log/nginx/error.log --http-log-path=/var/log/nginx/access.log --pid-path=/run/nginx.pid --with-http_ssl_module --with-http_v2_module --with-http_realip_module --with-http_stub_status_module --with-stream=dynamic --with-compat
```

Not every build prints all the same lines or uses the same order, compiler, paths, or TLS library. The most valuable section for identifying paths and modules is **`configure arguments`**.

### 2.3. Output May Go to `stderr`

Nginx typically writes `-v` and `-V` output to **standard error (stderr)**. Therefore:

```bash
nginx -V > nginx-build.txt
```

may create a file without the lines you expect, even though the command ran normally. When piping output to filtering tools, use:

```bash
nginx -V 2>&1
nginx -V 2>&1 | grep -- '--with-http_ssl_module'
```

`2>&1` merges stderr into stdout so all output flows through the pipeline. `grep` not finding a specific string returns exit code 1; that only means the string did not appear in the searched text, not necessarily that the entire feature does not exist.

**Tip:** to view each `--...` option faster on a Linux machine with `tr` and `grep`:

```bash
nginx -V 2>&1 | tr ' ' '\n' | grep '^--'
```

Splitting by spaces like this is only suitable for quick reading: options like `--with-cc-opt='...'` can contain spaces and get split into multiple fragments. When exact evidence is needed, save or read the **entire `configure arguments` line**.

### 2.4. Table Distinguishing Common Flags

| Command | Information Provided | Question It Helps Answer |
|---|---|---|
| `nginx -v` | Short version string | What version is the invoked binary? |
| `nginx -V` | Version, compiler/libraries, and build options | What default paths and module options does the binary have? |
| `nginx -h` or `nginx -?` | Command-line flag help | How to use `-c`, `-p`, `-t`, `-T`…? |
| `nginx -t` | Validates configuration and ability to open referenced files | Is the selected configuration valid? |
| `nginx -T` | Validates and prints the loaded configuration per current paths/arguments | Which configuration files does Nginx actually read? |

`nginx -T` can print configurations containing sensitive values such as tokens or connection details; share only reviewed copies with sensitive information redacted.

## 3. Finding the Exact Binary Being Inspected

When you type `nginx`, the shell looks for a program in `PATH`. If multiple Nginx installations exist on the machine, the version you check may differ from the version running in the service.

On Linux:

```bash
command -v nginx
nginx -v
nginx -V 2>&1
```

For example, `command -v nginx` returns `/usr/sbin/nginx`: this is **the command path found by the shell**, which does not by itself prove `systemd` or a container is running the same binary.

If you have permissions to inspect a service managed by `systemd`:

```bash
systemctl show -p ExecStart nginx
```

Compare the binary path in `ExecStart` against the path returned by `command -v nginx`. On Linux with `/proc`, you can identify the executable of a running Nginx process by inspecting the `/proc/<pid>/exe` symlink for the chosen PID. If the two binaries differ, run `-v` or `-V` using **the absolute path of the running binary**.

For containers, inspect **inside the corresponding container**, for example:

```bash
docker exec <container_name> nginx -V
```

This is sample syntax; replace `<container_name>` with the actual container name. The version on the host may be completely unrelated to Nginx inside the image.

On Windows (PowerShell), Nginx might not be in `PATH`; when running from the directory containing the executable:

```powershell
.\nginx.exe -v
.\nginx.exe -V 2>&1
Get-Command nginx.exe
```

`Get-Command` checks the command resolved by PowerShell. When verifying configuration for another running process or service, still cross-check the exact binary path that process or service uses.

## 4. Reading Default Paths in `configure arguments`

`nginx -V` output typically includes path arguments. These are **compile-time defaults**, so they must be read alongside the actual startup command and configuration.

| Option | Role | Illustrative Example |
|---|---|---|
| `--prefix` | Root directory used to resolve certain relative paths in Nginx | `/usr/share/nginx` |
| `--sbin-path` | Nginx binary path per build/install config | `/usr/sbin/nginx` |
| `--conf-path` | Default main configuration file path | `/etc/nginx/nginx.conf` |
| `--modules-path` | Directory where dynamic module files are installed at build/install time | `/usr/lib/nginx/modules` |
| `--error-log-path` | Default error log destination when not otherwise specified | `/var/log/nginx/error.log` |
| `--http-log-path` | Default HTTP access log destination | `/var/log/nginx/access.log` |
| `--pid-path` | Default PID file location | `/run/nginx.pid` |
| `--http-proxy-temp-path` | Temporary file location used by HTTP proxy when needed | Path recorded in the build |

The paths above are **illustrative only**. Distro packages, container images, and self-compiled builds can vary significantly.

### 4.1. `--prefix` Differs from `--conf-path`

Suppose the output shows:

```text
--prefix=/usr/share/nginx
--conf-path=/etc/nginx/nginx.conf
```

Here, the default main configuration file is `/etc/nginx/nginx.conf`, **not** `/usr/share/nginx/conf/nginx.conf`. Do not concatenate `prefix + /conf/nginx.conf` when an absolute `--conf-path` is already defined.

When Nginx uses relative paths, how they resolve depends on the directive and context. In some cases they tie to the prefix, while relative paths in `include` and specific configurations must be checked according to their own rules; do not guess solely from filenames.

### 4.2. Startup Flags Can Override Defaults

Nginx supports parameters such as:

```bash
nginx -p /opt/my-nginx/ -c conf/nginx.conf -t
```

Here `-p` sets the runtime prefix, `-c` specifies the main configuration file, and `-t` tests the configuration instead of starting. Therefore, **`--conf-path` in `-V` is not necessarily the file loaded by a particular service** if the service passes `-c`.

Nginx also supports `-g` to pass global directives from the command line; a service or container entrypoint may use it. Directives inside config files can also override default log/PID paths.

To verify the actual setup:

1. Identify the binary invoked by the service/container.
2. Check startup parameters, especially `-p`, `-c`, and `-g`.
3. Run configuration tests with the exact binary and required flags.
4. Check `include`, `load_module`, and path directives in the configuration that Nginx actually loads.

### 4.3. Distinguishing Module Paths from Config Paths

`--modules-path` indicates where dynamic modules are installed per the build, but **it neither lists which modules are present in the directory nor indicates whether they are loaded**. A `.so` file installed on disk still needs to be loaded in configuration when it is a dynamic module.

Common examples:

```nginx
# Illustrative example in the main configuration context:
load_module /usr/lib/nginx/modules/ngx_stream_module.so;
```

Actual filenames, paths, and packaging depend on the Nginx build. The `load_module` directive must be placed in the **main context** (outside blocks like `events` and `http`). If using a relative path for `load_module`, you must account for how Nginx resolves paths from the prefix; do not assume `--modules-path` acts as an automatic search directory for all relative paths.

## 5. Identifying Modules and Features from `nginx -V`

### 5.1. Reading `--with-...` Flags

Nginx has modules compiled in by default and optional modules selected at build time. `--with-...` flags typically indicate an **optional feature included in the build**.

| Possible Flag | Associated Functionality | Practice Relevance |
|---|---|---|
| `--with-http_ssl_module` | TLS/SSL support for HTTP | HTTPS config, `listen 443 ssl` |
| `--with-http_v2_module` | HTTP/2 support | Client HTTP/2 connections when configured |
| `--with-http_v3_module` | HTTP/3/QUIC support in suitable builds | Deploying HTTP/3 |
| `--with-http_realip_module` | Extracts original client IP from trusted headers/proxies | Logging, IP-based limits, behind a proxy |
| `--with-http_stub_status_module` | Provides basic connection status metrics | Monitoring active/reading/writing/waiting |
| `--with-http_auth_request_module` | Authentication/authorization via subrequest | Access control via auth service |
| `--with-stream` or `--with-stream=dynamic` | TCP/UDP proxying at the stream layer | Proxying non-HTTP services |
| `--with-stream_ssl_module` | TLS support in stream context, when stream exists | TLS for TCP proxy |
| `--with-compat` | Dynamic module compatibility in matching build conditions | Packaging/loading certain dynamic modules |

Having **`--with-http_ssl_module`** indicates HTTP TLS support in the build; it **does not prove** a certificate exists, port 443 is open, or `ssl` is set in a `server` block.

Having **`--with-stream=dynamic`** indicates the stream module was built as a **dynamic module**; it is not enough to confirm the module file is installed on the machine or loaded at runtime.

Features included in **default modules** do not necessarily show up as `--with-...` flags. For instance, common HTTP builds include HTTP proxying, `location`, HTTP upstreams, caching mechanisms, request rate-limiting directives, and several other modules without separate `--with` flags for each feature. Therefore, **the absence of `--with-http_proxy_module` does not mean `proxy_pass` is missing**.

Conversely, a flag like `--without-http_proxy_module` indicates the default HTTP proxy module was excluded from the build. You must also read `--without-...` flags to avoid wrong conclusions.

### 5.2. Static Modules, Dynamic Modules, and Third-Party Modules

- **Static module:** linked directly into the Nginx executable at build time. No separate `load_module` step.
- **Dynamic module:** compiled into a shared object (usually a `.so` file on Linux), which must exist on disk and be loaded via `load_module`.
- **Third-party module:** can be built statically or dynamically depending on the build; `--add-module=...` and `--add-dynamic-module=...` flags can indicate external module sources added at compile time.

You might encounter:

```text
--with-stream=dynamic
--with-compat
--add-dynamic-module=/build/custom_module
```

Looking at `nginx -V` alone still **does not give you the full list of dynamic modules installed and loaded at runtime**. You must inspect the modules directory, `load_module` lines in the config, and `nginx -t` output.

Also understand that `--add-dynamic-module=/build/custom_module` reflects the **source code path at build time**; it is not the path where a `.so` file must reside on the running machine.

### 5.3. Features Without an Obvious Dedicated Flag

| Requirement | Reasonable Verification Method |
|---|---|
| HTTP reverse proxy, `proxy_pass` | Check for exclusion flags like `--without-http_proxy_module` and verify with config/test on the exact binary |
| HTTP `upstream` load balancing | Check actual `http`/`upstream` config and algorithm syntax; do not just look for `--with-upstream` |
| HTTP caching | Check directives like `proxy_cache_path`, `proxy_cache`, and cache zone configuration |
| WebSocket proxy | Check HTTP proxy support, Upgrade/Connection headers, and timeout config; there is no standard `--with-websocket_module` flag to look for |
| gRPC proxy | Check compatible version and `grpc_pass` directive, HTTP/2/TLS settings where applicable; do not infer from a generic `--with-grpc` flag |
| Rate/access limiting | Read `limit_req`, `limit_conn`, `allow`/`deny` configs, related modules, and scope |
| Access log/error log | Inspect `log_format`, `access_log`, `error_log` along with default paths |
| HTTP/2, HTTP/3 | Check build flags and protocol/listener configs; having the module does not mean clients are using that protocol |

Do not generalize the flag list of **one specific distribution** to all operating systems. When needing certainty that a directive works, combine version checks, built/loaded modules, and **testing the config against the target binary**.

## 6. Reading Compiler, OpenSSL, and TLS Information

`nginx -V` may also print lines like:

```text
built by gcc 12.x
built with OpenSSL 3.x
TLS SNI support enabled
```

Meanings:

- **`built by ...`:** the compiler/toolchain used to create the binary; helpful when investigating compatibility issues or custom builds.
- **`built with OpenSSL ...`:** the library version used when compiling TLS support.
- **`running with OpenSSL ...`:** if present, shows the OpenSSL version used at runtime; on some systems this may differ from the build-time version.
- **`TLS SNI support enabled`:** reflects SNI support; does not guarantee an HTTPS virtual host is configured correctly.

Parameters like `--with-cc-opt=...` and `--with-ld-opt=...` provide compiler/linker flags, mainly useful for investigating builds, hardening, or linked libraries. Parameters like `--with-openssl=...` refer to the OpenSSL source used during compilation; **do not mistake that path for where site certificates are stored**.

When troubleshooting HTTPS, you must also inspect certificates, private keys, `listen ... ssl`, `server_name`, TLS protocols, listening ports, and client connectivity. Reading `nginx -V` alone is never enough to conclude HTTPS is working.

## 7. Step-by-Step Practical Verification Workflow

Suppose you just installed Nginx to forward requests to two backends on ports 9001 and 9002, and plan to enable HTTPS and logging.

### Step 1: Confirm the Command and Version

```bash
command -v nginx
nginx -v 2>&1
```

Record the executable path from the first command and the version from the second. If you are inside a container or on a server running multiple Nginx instances, cross-check the running executable path as in Section 3.

### Step 2: Collect Build Information

```bash
nginx -V 2>&1
```

From the `configure arguments` line, record:

- `--prefix`, `--conf-path`, `--modules-path`;
- `--error-log-path`, `--http-log-path`, `--pid-path` if present;
- `--with-http_ssl_module` if preparing to configure HTTPS;
- HTTP/2, HTTP/3, stream, or other module flags needed for the exercise.

If the output omits a specific path option, check the documentation/build defaults rather than assuming paths from another distro.

### Step 3: Verify the Selected Configuration

```bash
nginx -t
```

Example when valid:

```text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

This is an **illustrative example**. The actual two lines depend on the path and installation. `nginx -t` validates syntax and accessibility of required files, yet **it does not verify that backends 9001/9002 can serve requests** or prove an HTTPS website works end-to-end.

If the service uses `-c` or `-p`, you must test using the exact set of parameters the service uses. Only then inspect the configuration inside `server`, `location`, `proxy_pass`, and `upstream`.

### Step 4: Check Dynamic Modules When Needed

If `nginx -V` contains:

```text
--with-stream=dynamic
```

you must also verify that the stream module file is installed in the right place and loaded. Illustrated on a system with an example module path:

```nginx
load_module /usr/lib/nginx/modules/ngx_stream_module.so;

events {
    worker_connections 1024;
}

stream {
    upstream tcp_backend {
        server 127.0.0.1:9001;
    }

    server {
        listen 8081;
        proxy_pass tcp_backend;
    }
}
```

This example is for **TCP stream**, not an HTTP `location`. The `.so` file and stream support must actually exist. Place `load_module` at the main level; `stream`, `http`, and `events` blocks also belong at the main level. You do not need to enable `stream` just to do HTTP reverse proxying.

### Step 5: Save Reproducible Verification Notes

A brief record in operational documentation should include:

```text
Environment: which machine/container
Inspected binary: full path
Nginx version: output from -v
Build: configure arguments portion from -V
Startup config: main config path and -p/-c/-g flags if any
Syntax check: nginx -t pass/fail
Required features: TLS, HTTP/2, stream, logging...
```

For configurations using `include` files, knowing `--conf-path` alone is not enough. You must identify **the main configuration file and all included files** before editing.

## 8. Analyzing Common Error Scenarios

### Scenario A: `--with-stream=dynamic` Is Present, but Nginx Reports `unknown directive "stream"`

**Correct reasoning:** the module was built dynamically but may not be installed or loaded yet, or the command is checking a different binary. Inspect `ngx_stream_module.so`, the `load_module` directive in the main context, and run `nginx -t` using the exact executable.

If the message is `"stream" directive is not allowed here`, that is usually a **wrong context**, such as placing `stream` inside `http`. The two errors must not be handled the same way.

### Scenario B: HTTPS Is Needed, but Output Lacks `--with-http_ssl_module`

**Reasoning:** the build may lack the optional HTTP SSL module. Check the exact binary and full output. If the build truly lacks support, select a package/build containing the module; merely adding `listen 443 ssl` to the config file will not create TLS capability.

Even when the SSL module is present, certificate path errors or mismatched keys still need to be resolved in config/deployment.

### Scenario C: `nginx -V` Shows a Different Config Path Than the File You Are Editing

**Example:** build output reads `--conf-path=/etc/nginx/nginx.conf`, but the service launches with `-c /opt/site/nginx.conf`. In that case, the file the service uses is the one specified by `-c`. Cross-check `ExecStart`, container entrypoint, or the corresponding launch mechanism.

Do not conclude Nginx is ignoring changes just because the build prints a different path; verify which config path is selected at runtime.

### Scenario D: `nginx -v` on the Host Differs from the Version Logged in the Container

The host and container likely contain **two separate binaries**. Run the command directly inside the container and verify the image/tag as well as the executable. Updating the binary on the host does not automatically change Nginx inside a running container.

### Scenario E: `nginx -V` Prints the Version, but `nginx -T` Fails

`-V` primarily reads build metadata; `-T` must read and validate the configuration. Thus this happens completely normally when a config file has syntax errors, missing include files, missing certificates, or improper permissions. Read the specific error message from `-T`/`-t`.

### Scenario F: `grep` Does Not Find `--with-http_proxy_module`, Leading to Thinking Reverse Proxy Is Missing

The mistake is that many Nginx HTTP modules are **built by default**. Check `--without-...` flags as well, confirm the right version, and test `proxy_pass` syntax in a valid configuration. Do not use the absence of a `--with-...` flag to prove a feature was removed.

## 9. Practice Exercise: Reading Sample Output

Given the simulated output:

```text
nginx version: nginx/1.x.y
built with OpenSSL 3.x
configure arguments: --prefix=/opt/nginx --sbin-path=/opt/nginx/sbin/nginx --conf-path=/opt/nginx/config/main.conf --modules-path=/opt/nginx/modules --error-log-path=/var/log/nginx/error.log --with-http_ssl_module --with-http_stub_status_module --with-stream=dynamic --without-http_rewrite_module
```

Answer for yourself:

1. What is the **default** configuration path? Is that guaranteed to be the file the service uses?
2. Is the binary capable of supporting TLS/HTTPS for HTTP? Does that guarantee port 443 is already open?
3. From `--with-stream=dynamic`, can you immediately state `stream { }` works right away?
4. What does `--without-http_rewrite_module` indicate?
5. When needing basic connection stats via `stub_status`, are all conditions met to reach the endpoint yet?

**Answers with explanations:**

1. The default is `/opt/nginx/config/main.conf`. The service can still override it via `-c`.
2. Yes, HTTP SSL module support is included in the build. We do not yet know if TLS is configured, certificates exist, or a port 443 listener is active.
3. Not yet. You must verify the dynamic module file and `load_module`.
4. The default HTTP rewrite module was excluded from this binary per those build options. Directives belonging to that module may not be usable.
5. Not yet. The `stub_status` module is built in, but you still need to configure a `location` containing `stub_status;` and appropriate access permissions.

### Quick Test in Your Environment

Run in order:

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
```

Record the version, the three paths `--prefix` / `--conf-path` / `--modules-path`, HTTP SSL support status, and configuration test result. If the first command returns `command not found`, check installation and `PATH`; if you already know the absolute path, run the executable from that path.

## 10. Review Questions

**1. How do `nginx -v` and `nginx -V` differ?**  
`-v` provides the short version; `-V` additionally displays build metadata and compile-time configuration arguments.

**2. Why is `--conf-path` insufficient to know which file a service uses?**  
The service may start with `-c`, `-p`, and `-g`, or the main file may `include` many other files.

**3. Does having `--with-http_ssl_module` mean the website already serves HTTPS?**  
No. It only proves HTTP SSL capability exists in the binary; HTTPS actually working still depends on listener config, certificates, networking, and clients.

**4. Does having `--with-stream=dynamic` mean the stream module is already loaded?**  
No. The corresponding shared object and a valid `load_module` directive are still required.

**5. Why does not seeing a `--with-...` flag not necessarily mean a feature is missing?**  
Many modules are built by default and need no separate `--with` flag. Check `--without` flags, how modules are built/loaded, and test the actual configuration.

---

**Operational takeaway:** start by identifying **the right binary**, use `nginx -v` to learn **the version**, use `nginx -V` to learn **default paths and build options**, and then combine startup parameters with `nginx -t`/`nginx -T` to verify **the active configuration**. That is the reliable verification chain before troubleshooting HTTPS, reverse proxying, streams, caching, logging, or backend integration.
