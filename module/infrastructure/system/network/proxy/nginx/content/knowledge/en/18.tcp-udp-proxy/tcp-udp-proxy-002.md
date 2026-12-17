# Checking and Loading the Stream Module Before Configuration

## 1. Why Check the Stream Module First?

Nginx is commonly used as a web server or HTTP reverse proxy. When forwarding non-HTTP protocols, such as raw TCP or UDP, Nginx needs the **Stream module**.

Distinguish between two cases:

- **HTTP reverse proxy:** Nginx understands the request line, headers, URI, and status, and handles them with `server`, `location`, and `proxy_set_header`.
- **Transport-layer TCP/UDP proxy:** Nginx forwards TCP streams or UDP datagrams between client and backend. It does not process URIs or HTTP headers the way the HTTP module does.

The Stream module provides the `stream { ... }` context, TCP/UDP upstreams, and directives such as `listen`, `proxy_pass`, `proxy_connect_timeout`, and `proxy_timeout`. However, this module is **not always compiled or loaded by default** in the running Nginx installation.

If you write a `stream` block when the module is unavailable, `nginx -t` may report:

```text
unknown directive "stream"
```

This is typically a sign that the Stream module has not been loaded or the binary lacks it. You must identify the running binary, how the module is provided, and where to load it before adding TCP/UDP configuration.

This lesson belongs to the **TCP/UDP Proxy** chapter of the `NETWORK_PROXY_NGINX` module. The module covers practicing Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, while extending into caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing issues in front of backends.

### Learning Objectives

After this lesson, you can:

1. Distinguish HTTP proxying from TCP/UDP proxying in the Stream module.
2. Check the version, build arguments, and module path of the running Nginx.
3. Identify whether the Stream module is statically compiled or provided as a dynamic module.
4. Install the correct module package matching the system's repository and Nginx version.
5. Load the module with `load_module` in the proper main context.
6. Place the `stream` block at the right configuration level, alongside `http`.
7. Validate configuration with `nginx -t` before reloading.
8. Recognize missing module, wrong path, ABI incompatibility, and wrong context errors.
9. Create a minimal stream configuration to forward TCP and UDP.

## 2. What Does the Stream Module Do and How Does It Differ from the HTTP Module?

Nginx can accept HTTP connections at the application layer or forward TCP/UDP at the transport layer:

```text
HTTP reverse proxy
Client -- HTTP request --> Nginx http{} -- HTTP request --> Web app
                              │
                              ├─ server_name
                              ├─ location /api/
                              ├─ proxy_set_header
                              └─ proxy_read_timeout

Stream proxy
Client -- TCP/UDP data --> Nginx stream{} -- TCP/UDP data --> Service
                              │
                              ├─ listen
                              ├─ upstream
                              ├─ proxy_pass
                              └─ proxy_timeout
```

| Characteristic | HTTP module | Stream module |
|---|---|---|
| Primary protocol layer | HTTP application layer | TCP/UDP transport layer |
| Configuration block | `http { ... }` | `stream { ... }` |
| Common routing | `server_name`, `location`, URI | Address/port and certain preread metadata |
| Forwarding | `proxy_pass http://...` or `https://...` | `proxy_pass backend_name;` |
| HTTP headers | Can read and modify | Does not process HTTP headers as an HTTP proxy |
| URI-based routing | Yes | Not via HTTP location mechanisms |
| Raw TCP service | Not the purpose of HTTP proxy | Yes |
| UDP service | Not the purpose of HTTP proxy | Yes |

For example, if Nginx receives `GET /orders` and forwards it to an HTTP application, use the HTTP module. If Nginx forwards TCP connections to PostgreSQL, SSH, or a custom TCP service, the Stream module is a better fit. If DNS over UDP needs proxying, the Stream module can handle that as well.

**The Stream module is not needed for every `proxy_pass` configuration.** `proxy_pass http://app;` inside `location` is an HTTP proxy module feature. The Stream module is needed when configuring a `stream` block to proxy TCP/UDP.

### 2.1. Stream is not a second HTTP server

Inside `stream`, a `server` typically declares a listening port and target backend:

```nginx
stream {
    upstream tcp_service {
        server 127.0.0.1:9000;
    }

    server {
        listen 9001;
        proxy_pass tcp_service;
    }
}
```

Do not put `location /...`, `server_name`, or `proxy_set_header` inside a stream server block. Those directives belong to the HTTP context. Stream configuration works with TCP/UDP connections and transport data.

## 3. Verify the Right Nginx Binary Before Checking the Module

A host can have multiple Nginx installations: one from the OS repository, one from the official Nginx repository, or one compiled from source. The `nginx` command in PATH is not necessarily the binary the service is running.

First, inspect the binary and version:

```bash
which nginx
nginx -v
nginx -V 2>&1
```

- `which nginx` shows the binary path found by the shell on Linux.
- `nginx -v` prints the version.
- `nginx -V` prints the version along with configure/build arguments; detailed output is usually written to stderr, so the example redirects `2>&1` to read it together.

On systemd-based systems, you can check which binary/configuration the service invokes:

```bash
systemctl show nginx -p ExecStart
systemctl status nginx
```

Service names and launch methods vary by installation. If Nginx runs inside a container, inspect the binary and configuration files **inside the right container**, not just the binary on the host.

### 3.1. Look for Stream module indicators in configure arguments

In the `nginx -V` output, watch for:

```text
--with-stream
--with-stream=dynamic
--modules-path=/usr/lib/nginx/modules
```

Two main ways the Stream module is built:

| Configure argument | Meaning |
|---|---|
| `--with-stream` | Stream module compiled into the Nginx binary (static) |
| `--with-stream=dynamic` | Stream module compiled as a dynamic module, usually `ngx_stream_module.so` |
| No stream option | Binary may lack the Stream module; still check whether the package/vendor supplies it separately |

If the module is statically compiled, Nginx already understands `stream` and **no `load_module`** is needed for it. If the module is dynamic, a matching shared object file is needed and must be loaded before using the `stream` directive.

**Do not rely on a single configure argument line alone.** Some vendors package dynamic modules separately; additionally verify installed packages, module files, module-loading config files, and the actual binary used by the service.

### 3.2. What is modules-path?

The `--modules-path` parameter shows the build's dynamic module directory. For example:

```text
--modules-path=/usr/lib/nginx/modules
```

Another distribution might use `/usr/lib64/nginx/modules` or another path. Do not copy a path from another machine without checking the current machine.

You can inspect the loaded Nginx configuration:

```bash
sudo nginx -T
```

`nginx -T` tests and prints the entire configuration read by Nginx, including included files and `load_module` lines if present. It helps find out whether the package already loads modules via include files. This command **does not replace `nginx -V`**: the two commands answer two different questions.

## 4. Static Module vs. Dynamic Module

### 4.1. Statically compiled module

If Nginx was built with `--with-stream`, the Stream module is embedded in the binary. Example configuration without a `load_module` line:

```nginx
events {
    worker_connections 1024;
}

http {
    # Existing HTTP configuration.
}

stream {
    # TCP/UDP configuration.
}
```

In that case, adding `load_module modules/ngx_stream_module.so;` unnecessarily can cause duplicate module loading errors or missing file errors. Check the build status before adding it.

### 4.2. Dynamically compiled module

If the module was built with `--with-stream=dynamic`, Nginx produces a dynamic module file, typically named `ngx_stream_module.so`.

Nginx must load that module with the `load_module` directive before using the `stream` block:

```nginx
load_module modules/ngx_stream_module.so;

events {
    worker_connections 1024;
}

http {
    # Existing HTTP configuration.
}

stream {
    # TCP/UDP configuration.
}
```

The `load_module` directive belongs in the **main context** (the top-most context), not inside `http`, `server`, `location`, or inside `stream`.

Relative paths like `modules/ngx_stream_module.so` resolve relative to Nginx's prefix. If unsure of the prefix/modules path, use the absolute path provided by the installed package, or check `--prefix` and `--modules-path` in `nginx -V`.

### 4.3. Packages may load the module automatically

Many distributions package dynamic modules separately and create configuration files that automatically load them. On some Debian/Ubuntu systems, the package name may be `libnginx-mod-stream`; on other repositories or operating systems, it might be `nginx-mod-stream`, `nginx-module-stream`, or a vendor-specific name.

Reference package search commands:

```bash
# Debian/Ubuntu:
apt-cache search nginx | grep -i stream

# RHEL/Rocky/Alma or DNF-based systems:
dnf search nginx | grep -i stream
```

Package names, repositories, and versions depend on the Nginx installation source. Install the module from the **same repository/vendor and version branch** as the running binary. Avoid downloading random `.so` files from the Internet and copying them into the modules directory.

After installation, check module-enabled configuration files:

```bash
sudo nginx -T 2>&1 | grep -nE 'load_module|modules-enabled|stream'
```

If the package already added `load_module` and the main config already includes that file, do not declare it a second time.

## 5. Loading a Dynamic Module in the Right Context

### 5.1. General nginx.conf structure

A typical Nginx configuration file has top-level contexts such as `events`, `http`, and `stream`. `load_module` also sits at the top level:

```nginx
# Main context:
load_module /usr/lib/nginx/modules/ngx_stream_module.so;

events {
    worker_connections 2048;
}

http {
    # HTTP servers, locations, HTTP upstreams...
}

stream {
    # TCP/UDP servers and stream upstreams...
}
```

The path in the example is illustrative. Replace it with the actual module file location on your machine.

If the module is auto-included by the package, the main file might look like this:

```nginx
# Main context:
include /etc/nginx/modules-enabled/*.conf;

events {
    worker_connections 2048;
}

http {
    # ...
}
```

A file inside `modules-enabled` might contain:

```nginx
load_module modules/ngx_stream_module.so;
```

The key requirement is that this include statement must be placed in the **main context**. If placed inside `http`, the included file's contents cannot use `load_module` in a valid context.

### 5.2. Do not load the module twice

Common mistakes:

- Manually adding `load_module` even though the package already created a module-loading file.
- Declaring two different paths that point to the same module.
- Having a static module and attempting to load a dynamic copy of the same module.
- Including a module-enabled file twice.

Nginx may report an error similar to:

```text
module "ngx_stream_module" is already loaded
```

The fix is to locate every place where the module is loaded in included configurations and keep **one loading mechanism** matching how the module is provided. Do not bulk-delete package-managed files without knowing their role.

### 5.3. Module must be binary-compatible

A dynamic module is not an arbitrary plugin file. It must be built compatibly with the running Nginx version and build configuration. If a module comes from a different repository package or another Nginx binary, symbol/ABI errors can occur on load.

Symptoms:

```text
dlopen() ".../ngx_stream_module.so" failed
undefined symbol: ...
module is not binary compatible
```

When encountering this error:

1. Confirm which Nginx binary the service uses.
2. Confirm the binary's version and vendor/package.
3. Confirm the module package comes from the same source and compatible version.
4. Confirm the path, file read permissions, and system dependencies.
5. Reinstall the matching module package from the appropriate repository if needed.

Do not resolve it by renaming `.so` files or copying modules from another version.

## 6. Where to Place the stream Block?

`stream` is a top-level context, at the same level as `http` and `events`:

```nginx
events {
    worker_connections 2048;
}

http {
    server {
        listen 80;
        server_name web.example.test;

        location / {
            return 200 "HTTP module\n";
        }
    }
}

stream {
    upstream tcp_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 9001;
        proxy_pass tcp_backend;
    }
}
```

Do not place `stream` inside `http` or inside an HTTP `server`. Doing so causes Nginx to report:

```text
"stream" directive is not allowed here
```

Likewise, if `stream` is not loaded, Nginx may report `unknown directive "stream"` even when the block is placed in the right position.

### 6.1. Including separate stream files

Stream configuration can be organized into separate files:

```nginx
stream {
    include /etc/nginx/stream-conf.d/*.conf;
}
```

Files inside the included directory must contain directives valid inside the stream context, such as `upstream` and `server`, without wrapping them in another `stream` block.

Example `/etc/nginx/stream-conf.d/tcp-proxy.conf`:

```nginx
upstream app_tcp {
    server 127.0.0.1:9000;
}

server {
    listen 9001;
    proxy_pass app_tcp;
}
```

Splitting files makes managing multiple TCP/UDP services easier, but only do so if the main config actually includes that directory. Do not assume every package creates a `stream-conf.d` directory by default.

## 7. Testing Configuration and Enabling Safely

Once the module is loaded and the stream configuration is added, verify in order:

### Step 1 — Check version/build

```bash
nginx -V 2>&1
```

Confirm the version, configure arguments, modules path, and binary in use.

### Step 2 — Inspect included configuration

```bash
sudo nginx -T
```

Look for `load_module`, include files, and the `stream` block. Note that the output may contain internal details; do not post it verbatim in public places.

### Step 3 — Check syntax and module loading

```bash
sudo nginx -t
```

`nginx -t` validates the configuration and loads declared dynamic modules. If a module is missing, incompatible, or a directive is in the wrong context, the command must fail with an error. This command does not verify whether the backend port is open or whether the service returns valid data.

### Step 4 — Reload after test succeeds

```bash
sudo systemctl reload nginx
```

Or use `sudo nginx -s reload` depending on the current process manager. Only reload after `nginx -t` succeeds. If the service does not use systemd, use the reload mechanism appropriate for your installation.

### Step 5 — Verify listeners

```bash
sudo ss -lntup
```

Look for the TCP/UDP port declared by the stream server. If the listener does not appear, check loaded configuration, port bind permissions, port conflicts, and service logs.

### Step 6 — Test the actual protocol

Use an appropriate client: `nc`/`socat` for TCP, `nc -u`/`socat` for UDP, or a protocol-specific client. Passing syntax checks does not prove the backend handles the protocol properly.

## 8. Minimal TCP Stream Configuration Once the Module Is Ready

Example proxying a TCP service from port 19001 to backend 19000:

```nginx
stream {
    upstream tcp_echo_pool {
        server 127.0.0.1:19000;
    }

    server {
        listen 127.0.0.1:19001;
        proxy_pass tcp_echo_pool;

        proxy_connect_timeout 3s;
        proxy_timeout 30s;
    }
}
```

Explanation:

- `upstream tcp_echo_pool` names the TCP backend group.
- `server 127.0.0.1:19000` is the target service address.
- `listen 127.0.0.1:19001` opens a TCP listening port on loopback.
- `proxy_pass tcp_echo_pool` forwards connections to the group.
- `proxy_connect_timeout` limits the time to establish the upstream connection.
- `proxy_timeout` limits the interval between successive read/write operations in the stream session; it is not a fixed total connection deadline.

In the Stream module, `proxy_pass` takes an upstream name or target address without an `http://` scheme. This configuration does not read HTTP paths or headers.

### 8.1. TCP load balancing

You can add multiple backends:

```nginx
stream {
    upstream tcp_app_pool {
        least_conn;
        server 10.0.0.11:9000;
        server 10.0.0.12:9000;
        server 10.0.0.13:9000;
    }

    server {
        listen 9001;
        proxy_pass tcp_app_pool;
    }
}
```

A TCP connection is pinned to one backend peer for the lifetime of the connection. Nginx does not distribute individual bytes or messages within the same connection across different backends. When a client creates a new TCP connection, Nginx selects a new peer.

## 9. Minimal UDP Stream Configuration

UDP does not establish a TCP connection. The Stream module still maintains a logical proxy session based on client/endpoint information to match request datagrams with upstream replies for a configured period.

Example forwarding UDP from port 19054 to a test backend service on port 19053:

```nginx
stream {
    upstream udp_backend {
        server 127.0.0.1:19053;
    }

    server {
        listen 127.0.0.1:19054 udp;
        proxy_pass udp_backend;

        proxy_timeout 5s;
    }
}
```

The `udp` keyword in `listen` is required for Nginx to open a UDP socket. Without `udp`, the listener defaults to TCP.

### 9.1. UDP sessions and timeouts

Because UDP lacks a TCP handshake, Nginx must maintain proxy session state for a period of time. `proxy_timeout` in stream controls the interval between read/write operations; when no qualifying activity occurs within that period, the session can be closed.

For DNS, gaming apps, or telemetry, timeouts must be based on datagram cadence and expected response times. Setting it too short can close the session before the reply arrives; setting it too long can hold state and resources unnecessarily.

### 9.2. DNS uses both TCP and UDP

DNS commonly uses UDP for standard queries and TCP in certain cases such as large responses or zone transfers. You can configure both TCP and UDP listeners on the same port:

```nginx
stream {
    upstream dns_backend {
        server 10.0.0.53:53;
    }

    server {
        listen 53 udp;
        proxy_pass dns_backend;
        proxy_timeout 5s;
    }

    server {
        listen 53;
        proxy_pass dns_backend;
        proxy_timeout 30s;
    }
}
```

The two listeners use two different transports despite sharing the port number. Ensure Nginx has permission to bind port 53 and no other DNS service occupies those sockets. In production, consider access restrictions, capacity, logging, and fault tolerance of the DNS backend.

## 10. Extended Stream Modules Are Not Automatically Available

The stream core module provides TCP/UDP proxying. Certain additional TLS features require corresponding modules:

| Module | Purpose | Common configure option |
|---|---|---|
| `ngx_stream_ssl_module` | TLS termination for stream connections and stream SSL directives | `--with-stream_ssl_module` |
| `ngx_stream_ssl_preread_module` | Reads certain TLS ClientHello fields such as SNI without terminating TLS | `--with-stream_ssl_preread_module` |
| `ngx_stream_realip_module` | Changes client address from trusted headers/protocol in stream | `--with-stream_realip_module` |

Do not infer that loading `ngx_stream_module.so` means all the extended modules above were built. Packages/vendors may bundle different capabilities; check the corresponding documentation and build options.

### 10.1. TLS termination in stream

If the Stream SSL module is present, Nginx can accept TLS on a stream listener:

```nginx
stream {
    server {
        listen 8443 ssl;

        ssl_certificate     /etc/nginx/tls/service.crt;
        ssl_certificate_key /etc/nginx/tls/service.key;

        proxy_pass 127.0.0.1:9000;
    }
}
```

This is a TCP proxy that terminates TLS at Nginx and forwards data to the backend. It differs from HTTP TLS termination because Nginx does not process HTTP URIs/headers inside the stream context.

### 10.2. TLS preread and SNI-based routing

If the Stream SSL preread module is present, Nginx can read SNI in ClientHello to select a backend without decrypting TLS:

```nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        app-a.example.test app_a;
        app-b.example.test app_b;
        default             fallback;
    }

    upstream app_a {
        server 10.0.0.11:443;
    }

    upstream app_b {
        server 10.0.0.12:443;
    }

    upstream fallback {
        server 10.0.0.13:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_backend;
    }
}
```

This configuration only reads ClientHello metadata and forwards TCP/TLS intact. Nginx does not verify backend server certificates in the HTTP proxy model in this example; the TLS client connects directly to the final backend. This is an extended feature, not a prerequisite for basic TCP/UDP proxying.

## 11. Common Errors When Checking and Loading the Stream Module

| Message / Symptom | Possible cause | Resolution |
|---|---|---|
| `unknown directive "stream"` | Stream module not built/loaded or running a different binary | Check `nginx -V`, package, `load_module`, and service binary |
| `"stream" directive is not allowed here` | `stream` placed inside `http` or `server` | Move `stream` to the main context alongside `http` |
| `unknown directive "load_module"` | Binary too old or build does not support dynamic module loading | Check version/build; use suitable package/build |
| `dlopen() ... cannot open shared object file` | Wrong path, package not installed, or missing read permissions | Check modules path, file, and permissions |
| `undefined symbol` | Module incompatible with binary/ABI or missing dependency | Use a module from the same vendor/version/build |
| `module ... is already loaded` | Package already loaded the module and config loads it again | Locate include/duplicate `load_module` and keep one mechanism |
| `unknown directive "proxy_pass"` in stream | Wrong context or missing Stream proxy module/incorrect build | Verify stream block and module package |
| `listen ... udp` fails to bind | Port occupied by another service or insufficient permissions | Check `ss -lntup`, port, and permissions |
| `nginx -t` succeeds but connections fail | Backend not running, firewall, or wrong protocol | Test backend directly and inspect error log |
| TCP works but UDP does not | Missing `udp`, backend does not support UDP, or unsuitable timeout | Check UDP listener and datagram path |

### Diagnostic Workflow

1. Run `which nginx` and `nginx -V` to confirm binary/version/build.
2. Check module packages, module files, and modules path.
3. Use `nginx -T` to locate `load_module`, includes, and the `stream` block.
4. Run `nginx -t`; read the first error and fix the root cause.
5. After tests pass, reload Nginx via the service manager.
6. Use `ss -lntup` to confirm TCP/UDP listeners.
7. Test from a client using the matching protocol tool and check the error log.
8. If module loading fails, verify version/vendor/ABI before modifying stream configuration.

**Do not modify application settings to fix a module error.** If Nginx does not recognize the `stream` directive yet, the fault lies in the build/module loading or context, not in the TCP/UDP backend.

## 12. Lab: Inspecting the Stream Module and Running a Loopback TCP/UDP Proxy

The lab below checks the module first, then adds stream configuration. The commands are guidelines for Linux; they were not executed in a live environment while authoring this lesson.

### 12.1. Check the binary

```bash
which nginx
nginx -v
nginx -V 2>&1
sudo nginx -T
```

Verify one of two conditions:

- The binary has `--with-stream` (static), or
- A matching dynamic stream module exists, the module file is present, and it is loaded via `load_module` or package-managed configuration.

If absent, look up the package matching the installed Nginx repository/version and install the corresponding module. Do not proceed to add `stream { ... }` while the module is not ready.

### 12.2. Prepare a TCP echo backend

Open a first terminal and start a simple TCP echo server with `socat`:

```bash
socat -v TCP-LISTEN:19000,bind=127.0.0.1,reuseaddr,fork SYSTEM:'cat'
```

If `socat` is not installed, install it from the OS repository or use an equivalent test TCP echo server. The backend binds only to loopback to limit the lab scope.

### 12.3. Configure the TCP stream proxy

Place the following block in Nginx's main context (not inside `http`). If a `stream` block already exists, add the upstream/server into the existing block instead of creating a duplicate block:

```nginx
stream {
    upstream lab_tcp_backend {
        server 127.0.0.1:19000;
    }

    server {
        listen 127.0.0.1:19001;
        proxy_pass lab_tcp_backend;

        proxy_connect_timeout 3s;
        proxy_timeout 30s;
    }
}
```

Test and reload:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -lntp | grep -E ':19000|:19001'
```

### 12.4. Test TCP

In another terminal:

```bash
printf 'hello over tcp\n' | nc -w 2 127.0.0.1 19001
```

Expect the echo backend to return the content. Options vary by `nc` version; if your netcat uses different flags, check `nc --help` or use an equivalent TCP client. You can connect directly to 19000 first to confirm the backend, then test through 19001.

### 12.5. Prepare a UDP echo backend

Open another terminal:

```bash
socat -v UDP-RECVFROM:19053,bind=127.0.0.1,fork SYSTEM:'cat'
```

This command creates a backend that receives UDP datagrams and echoes data back in the lab environment. Exact `socat` behavior may vary by version; if no response is received, test the backend directly before blaming Nginx.

### 12.6. Configure the UDP stream proxy

Add the UDP server to the existing `stream` block:

```nginx
upstream lab_udp_backend {
    server 127.0.0.1:19053;
}

server {
    listen 127.0.0.1:19054 udp;
    proxy_pass lab_udp_backend;
    proxy_timeout 5s;
}
```

Validate and reload after adding the configuration:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -lunp | grep -E ':19053|:19054'
```

### 12.7. Test UDP

You can send a datagram through Nginx with `socat`:

```bash
printf 'hello over udp\n' | socat -T2 - UDP:127.0.0.1:19054
```

If the client sees no response, check in order: whether the UDP backend echoes properly, whether Nginx has a UDP listener, whether a firewall or port conflict exists, and whether the timeout is long enough for the reply. UDP has no handshake, so actual request/response datagrams must be tested.

### 12.8. Clean up the lab

Stop both `socat` processes with `Ctrl+C`. Remove only the lab configuration from the `stream` block, run `nginx -t`, and reload once valid. Stop or remove only processes/files you created for the lab; do not modify or delete out-of-scope production configs.

## 13. Self-Check Exercises

### Exercise 1 — When is stream needed?

You need to reverse proxy an HTTP API at `/api/orders`. Is the Stream module required?

**Answer:** No. The HTTP proxy module and `location` handle this case. The Stream module is for transport-layer TCP/UDP proxying.

### Exercise 2 — Recognizing a static module

`nginx -V` includes `--with-stream`. Do you need to add `load_module modules/ngx_stream_module.so;`?

**Answer:** No, if that is the binary actually running and the Stream module is statically compiled. Do not load a duplicate dynamic module.

### Exercise 3 — Recognizing a dynamic module

The build has `--with-stream=dynamic`. What must be done before using `stream { ... }`?

**Answer:** Ensure the version/build-matched module file exists and is loaded with `load_module` in the main context or via an included package-managed configuration.

### Exercise 4 — Placing load_module

Can `load_module` be placed inside `http`?

**Answer:** No. This directive belongs in the main context, at the top level of the configuration.

### Exercise 5 — Placing stream

Can `stream` be placed inside `http`?

**Answer:** No. `stream` and `http` are two sibling top-level contexts.

### Exercise 6 — Why unknown directive?

Nginx reports `unknown directive "stream"`. What are the first two groups of causes to check?

**Answer:** The Stream module is missing/unloaded, or Nginx is running a different binary/configuration than the one you inspected. Also confirm the right context once the module is ready.

### Exercise 7 — TCP or UDP?

You need to proxy DNS for both UDP and TCP queries. Can the same port 53 be used?

**Answer:** Yes, by declaring two separate stream servers: one `listen 53 udp;` and one `listen 53;` (TCP default), with appropriate backends.

### Exercise 8 — HTTP headers in stream

Can `proxy_set_header Host $host;` be used inside a stream server?

**Answer:** No. That is an HTTP proxy directive. Stream proxies do not process HTTP headers this way.

### Exercise 9 — Does nginx -t verify the backend?

Does a successful `nginx -t` prove the TCP backend is listening and returning valid data?

**Answer:** No. It validates the configuration and module loading. You need a protocol client tool to test the actual connection/backend.

### Exercise 10 — ABI mismatch

The module file exists, yet Nginx reports `undefined symbol` or binary incompatibility. What should you do?

**Answer:** Verify that the module package matches the vendor/version/build of the service binary; install the matching module from the corresponding repository. Do not rename files or use a module from another Nginx version.

## 14. Checklist Before Writing Production TCP/UDP Configuration

- [ ] Verified the exact Nginx binary the service runs.
- [ ] Checked version and build options with `nginx -V`.
- [ ] Identified whether the Stream module is static or dynamic.
- [ ] If dynamic, the module package/file matches version, vendor, and ABI.
- [ ] `load_module` appears only once and sits in the main context if needed.
- [ ] `stream` sits alongside `http`, not nested in an HTTP server.
- [ ] Stream include files are included from the right context.
- [ ] TCP listeners omit `udp`; UDP listeners explicitly specify `udp`.
- [ ] Backend address/port and firewall rules are verified.
- [ ] Timeouts and connection limits fit the protocol/workload.
- [ ] Optional stream SSL/SSL preread modules are verified if used.
- [ ] `nginx -t` passes before reload.
- [ ] Listeners are verified via `ss` and protocol-appropriate client tests.
- [ ] Logging/monitoring, access controls, and a rollback procedure are in place.

## 15. Summary and References

- The Stream module provides transport-layer TCP/UDP proxying; the HTTP proxy module continues to handle URIs, headers, and HTTP semantics.
- The module can be statically compiled with `--with-stream` or built dynamically with `--with-stream=dynamic`. Installation method and package names depend on the vendor/repository.
- Dynamic modules must be loaded with `load_module` in the main context, be compatible with the running binary, and not be loaded twice.
- `stream { ... }` is a top-level context, sibling to `http { ... }`. Included files must be loaded from the matching context.
- `nginx -V` checks build/version; `nginx -T` inspects included configurations; `nginx -t` checks syntax and module loading.
- TCP listeners use the default `listen`; UDP listeners must declare `udp`. Live testing is needed after reloading.
- TLS termination and SNI preread in stream require separate extension modules; they are not included by default just because the Stream core module is loaded.

Official documentation:

- [Nginx — ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html): `stream` context, listeners, upstreams, and core directives.
- [Nginx — ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html): TCP/UDP proxying, timeouts, and upstream connections.
- [Nginx — Building nginx from Sources](https://nginx.org/en/docs/configure.html): build options such as `--with-stream` and `--with-stream=dynamic`.
- [Nginx — load_module](https://nginx.org/en/docs/ngx_core_module.html#load_module): loading dynamic modules in the main context.
- [Nginx — ngx_stream_ssl_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html): TLS in stream.
- [Nginx — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html): reading SNI/ALPN without terminating TLS.

Before writing any TCP/UDP configuration, answer three questions: **Does the running Nginx binary have the Stream module, how is the module loaded, and is the stream block placed in the right context?** Once these three conditions are verified, testing listeners and backends becomes meaningful; if the module is missing or the context is wrong, downstream proxy configuration cannot work.
