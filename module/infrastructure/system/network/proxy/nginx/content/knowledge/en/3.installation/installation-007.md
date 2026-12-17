# Starting, Stopping, and Inspecting the Service via `systemd`

## 1. Objectives and Context

When deploying Nginx on a Linux machine using **`systemd`**, administrators must know how to start the service, stop it intentionally, reload configurations, and verify that Nginx is actually serving requests. Performing these operations properly is especially important for a reverse proxy: the Nginx process might be running while the backend is failing, the port is not open, or virtual hosts/TLS are misconfigured.

This lesson belongs to the **Installation** chapter of the **NETWORK_PROXY_NGINX** module. After this lesson, learners will be able to manage the Nginx service lifecycle before practicing web servers, virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, rate limiting, access control, and logging.

Upon completing this lesson, learners should be able to:

1. Distinguish **current running state** from **automatic startup configuration on boot**.
2. Use `systemctl` to `start`, `stop`, `restart`, `reload`, `enable`, and `disable` for their intended purposes.
3. Validate Nginx syntax before loading configuration and verify results after the operation.
4. Read `systemctl status`, `journalctl`, error logs, and inspect ports/HTTP to locate root causes of issues.
5. Explain why `active (running)` does not guarantee websites or upstreams are working normally.

**Scope of application:** the illustrative commands target Linux machines with `systemd` as the service manager and Nginx installed as `nginx.service`. Many common Linux distributions follow this convention, though unit names, config paths, and unit details may vary by package. Minimal containers or environments running Nginx directly generally do not run `systemd` as PID 1; in those environments, use the corresponding process management mechanism.

## 2. How Do `systemd` and the Nginx Service Relate?

**`systemd`** is the init and service management system across many Linux distributions. The `systemctl` tool sends requests to `systemd` to control a **unit**, in this lesson the service unit `nginx.service`.

~~~mermaid
flowchart TB
    O["Operator"] -->|"systemctl start / stop / reload"| S["systemd - service manager"]
    S -->|"Manages lifecycle"| N["nginx.service"]
    N --> M["Nginx master process"]
    M --> W1["Worker 1"]
    M --> W2["Worker 2"]
    W1 --> B["Backend / static files"]
    W2 --> B
    O -->|"nginx -t"| C["Validate Nginx config files"]
    O -->|"curl, ss"| H["Verify actual ports and HTTP"]
~~~

In the standard Nginx model, the **master process** manages workers; workers handle most connections. `systemd` monitors the service based on the unit file and performs start, stop, or reload actions according to `ExecStart`, `ExecStop`, `ExecReload`, or equivalent mechanisms defined by the unit.

Three components carry distinct responsibilities:

| Component | Primary Responsibility | Example |
| --- | --- | --- |
| **`systemd`** | Manages service unit lifecycle and state | `systemctl restart nginx` |
| **Nginx** | Reads configuration, listens on ports, handles HTTP/TLS and reverse proxying | `nginx -t`, `server { ... }` |
| **Client/Backend** | Sends requests or handles proxied requests | `curl` sending requests; app on port 3000 |

`systemctl reload nginx` asks the **service manager** to execute the Nginx unit's reload mechanism; `nginx -s reload` sends a control signal directly via Nginx's own mechanism. In practice exercises on a `systemd` machine, prefer `systemctl` to stay consistent with the OS-managed service.

### What Is a Unit File?

A unit file describes how `systemd` operates a service. Inspect the actual definition with:

~~~bash
systemctl cat nginx.service
~~~

For a typical service, you may see sections like:

~~~ini
[Unit]
Description=nginx - high performance web server
After=network.target

[Service]
Type=forking
ExecStartPre=/usr/sbin/nginx -t
ExecStart=/usr/sbin/nginx
ExecReload=/bin/kill -s HUP $MAINPID

[Install]
WantedBy=multi-user.target
~~~

**This is a structural example for comprehension, not a standard unit file applicable to all distros.** Packages may differ in `Type`, binary path, PID file, and reload command. Do not copy this example to overwrite a real unit without first inspecting the installed unit.

- `[Unit]` describes the service, ordering, and dependencies.
- `[Service]` describes how to start, stop, reload, and track the process.
- `[Install]` provides information for `enable` during system boot.

If you edit a `systemd` **unit file** or drop-in, run `sudo systemctl daemon-reload` so `systemd` re-reads the unit definition; this operation is **different** from reloading `nginx.conf`. In this lesson, operators primarily edit Nginx configurations and then run `nginx -t` and `systemctl reload nginx`.

## 3. Checking Whether Nginx Is Managed by `systemd`

Open a terminal on the Linux machine where Nginx is installed. You can verify basic information in order:

~~~bash
# Does systemd recognize the service unit?
systemctl status nginx.service --no-pager

# Inspect the base unit along with any drop-ins.
systemctl cat nginx.service

# Check the Nginx version found via PATH.
nginx -v
~~~

If the Nginx binary is not in the current user's `PATH`, the last command may report not found; this is **not sufficient** to conclude Nginx is not installed. Inspect the unit to find the actual executable path.

Example excerpt of `systemctl status nginx` output while the service is running:

~~~text
● nginx.service - A high performance web server and reverse proxy server
     Loaded: loaded (.../nginx.service; enabled; ...)
     Active: active (running) since ...
   Main PID: 1234 (nginx)
      Tasks: ...
     CGroup: ...
             ├─1234 nginx: master process ...
             ├─1235 nginx: worker process
             └─1236 nginx: worker process
~~~

Interpretation:

- **Loaded: loaded**: `systemd` loaded the unit definition successfully.
- **enabled** on the `Loaded` line: the unit is configured to participate in autostart per install dependencies; this does not confirm it is currently running.
- **Active: active (running)**: `systemd` considers the service running at the time of inspection.
- **Main PID**: the main process tracked by `systemd`. In common Nginx master/worker setups, this is usually the master.
- **CGroup**: the process group associated with the unit by `systemd`.

Displayed lines depend on `systemd` version, distribution, and unit configuration. States may also be `inactive (dead)`, `activating`, `deactivating`, or `failed`.

### Two Different Questions: Running Now vs. Autostart at Boot?

~~~bash
systemctl is-active nginx.service
systemctl is-enabled nginx.service
~~~

| Question | Command | Common Outputs |
| --- | --- | --- |
| Is Nginx **currently running**? | `systemctl is-active nginx` | `active`, `inactive`, `failed`, or other states. |
| Is Nginx **enabled for autostart**? | `systemctl is-enabled nginx` | `enabled`, `disabled`, `static`, `masked`, or other states. |

A service can be **active yet disabled**: it was started manually, while its enable configuration does not instruct it to start automatically on the next boot. Conversely, an **enabled yet inactive** service may be configured for autostart but is currently stopped or failed to start.

You can directly view useful diagnostic properties:

~~~bash
systemctl show nginx.service \
  -p LoadState -p ActiveState -p SubState \
  -p UnitFileState -p MainPID -p Result \
  -p ExecStart -p ExecReload
~~~

Do not infer that Nginx is serving websites solely from a single `active` line: service state only reflects process management.

## 4. Essential `systemctl` Operations

The following commands usually require administrative privileges because they alter service state. Use `sudo` if your account has appropriate permissions.

| Command | Effect | When to Use |
| --- | --- | --- |
| `sudo systemctl start nginx` | Requests starting the service if not running. | Begin serving Nginx. |
| `sudo systemctl stop nginx` | Requests stopping the service. | Planned maintenance or stopping service. |
| `sudo systemctl restart nginx` | Stops and starts the service again. | Need to recreate processes, accepting disruption. |
| `sudo systemctl reload nginx` | Asks Nginx to reload configuration using the unit's reload mechanism. | Apply configuration changes aiming to preserve existing connections. |
| `sudo systemctl enable nginx` | Enables autostart per the unit's install configuration. | Want Nginx activated on appropriate boots. |
| `sudo systemctl disable nginx` | Removes autostart configuration created by enable. | Do not want the unit to auto-run via that enable mechanism. |
| `sudo systemctl enable --now nginx` | Enables and simultaneously starts immediately. | After initial installation and config check. |
| `systemctl status nginx --no-pager` | View service status, PID, and recent log snippets. | Quick check. |
| `sudo systemctl reset-failed nginx` | Clears recorded failed state, if any. | After fixing the root cause and wanting to clear error state. |

**Distinguish three easily confused pairs:**

- `start` changes running state **right now**; `enable` changes autostart behavior **in the future**. `enable` alone is not equivalent to `start`.
- `stop` halts the service **right now**; `disable` removes autostart configuration but **does not stop** a running service.
- `reload` attempts to apply new config via Nginx's reload mechanism; `restart` reinitializes the service lifecycle and may drop active connections.

`systemctl mask nginx` prevents the unit from being started via `systemd` more strongly than `disable`. Use it only when genuinely needing to block startup; unmask with `sudo systemctl unmask nginx`. This is unnecessary in routine Nginx management.

## 5. First-Time Nginx Startup Workflow

Assume Nginx was installed from a distro package, `nginx.service` exists, and the machine has permissions for the listening ports.

### Step 1: Validate Configuration Before Running

~~~bash
sudo nginx -t
~~~

Example on success:

~~~text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
~~~

`nginx -t` validates syntax and attempts to open required configuration resources. A configuration may be syntactically valid yet fail in practice, e.g., the backend is not running or requests do not match the desired virtual host. Thus `-t` is a **prerequisite before loading configuration**, while runtime verification happens in later steps.

The default configuration path depends on packaging. If the unit runs Nginx with custom `-c` or `-p` flags, ensure your test command checks the exact config set used by the unit.

### Step 2: Start the Service

~~~bash
sudo systemctl start nginx.service
~~~

The command printing nothing on success is normal. Then verify:

~~~bash
systemctl is-active nginx.service
systemctl status nginx.service --no-pager
~~~

If `is-active` returns `active`, `systemd` confirms the service is active. If `start` errors, preserve the error message to diagnose with `journalctl` and error logs; do not blindly retry starting repeatedly.

### Step 3: Enable Autostart If Appropriate

~~~bash
sudo systemctl enable nginx.service
systemctl is-enabled nginx.service
~~~

To both enable autostart and start an inactive service immediately, use:

~~~bash
sudo systemctl enable --now nginx.service
~~~

When managing production servers, follow the system's deployment policies and operational permissions; do not enable the service independently if the platform/container uses another startup mechanism.

### Step 4: Check Listening Ports

~~~bash
sudo ss -ltnp
~~~

In the output, look for sockets configured in Nginx, such as `0.0.0.0:80`, `[::]:80`, `0.0.0.0:443`, or `127.0.0.1:8080`. Not every Nginx installation listens on both 80 and 443; this depends on `listen` directives across virtual hosts.

Flag meanings:

- `-l`: show listening sockets.
- `-t`: TCP; most HTTP/1.1, HTTP/2 over TCP, and HTTPS over TCP examples use this.
- `-n`: do not resolve names to hostnames.
- `-p`: show associated processes when privileges allow.

If testing HTTP/3/QUIC, also inspect UDP, e.g., `sudo ss -lunp` for corresponding UDP listeners. `ss` inspects sockets **on the machine**; it does not prove external firewalls or networks permit access.

### Step 5: Send a Real HTTP Request

If a virtual host is listening on port 80 locally:

~~~bash
curl -i http://127.0.0.1/
~~~

Receiving `200 OK`, `301`, or `302` can be valid behavior depending on configuration. `404` also proves an HTTP response occurred, though the content/path may not match expectations. `Connection refused` suggests no process is listening on the tested address/port, or a connection-layer issue exists.

If Nginx distinguishes virtual hosts by hostname, send the request with the right domain name:

~~~bash
curl -i -H "Host: app.example.test" http://127.0.0.1/
~~~

For HTTPS, certificate selection typically depends on **TLS SNI**, so setting only the `Host` header is insufficient. To test a domain pointing to localhost while keeping the hostname for TLS:

~~~bash
curl -i --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/
~~~

The HTTPS command requires Nginx to listen on port 443 with a valid certificate for `app.example.test`, trusted by the test machine. `.test` names are illustrative only; if using self-signed test certificates, configure an appropriate test trust store rather than disabling TLS verification in operational workflows.

## 6. Reloading Nginx Configuration Safely

A common change is editing `server_name`, `location`, `proxy_pass`, `upstream`, TLS settings, or rate limits. Normally, to apply these changes while minimizing the risk of cutting active connections, follow **validate → reload → verify**.

~~~mermaid
flowchart TD
    A["Modify Nginx configuration"] --> B["sudo nginx -t"]
    B --> C{"Check succeeded?"}
    C -->|"No"| D["Read error, fix config, re-check"]
    D --> B
    C -->|"Yes"| E["sudo systemctl reload nginx"]
    E --> F["systemctl status + journalctl"]
    F --> G["curl correct host, path, protocol"]
    G --> H{"Working properly?"}
    H -->|"Yes"| I["Apply complete"]
    H -->|"No"| J["Inspect logs and recent changes"]
~~~

### Recommended Workflow

~~~bash
# 1. Validate configuration.
sudo nginx -t

# 2. Reload only when the check above succeeds.
sudo systemctl reload nginx.service

# 3. Check service status.
systemctl status nginx.service --no-pager

# 4. View recent system messages.
sudo journalctl -u nginx.service -n 50 --no-pager

# 5. Re-test the actual endpoint.
curl -i http://127.0.0.1/
~~~

The commands above represent **sequential conditional steps**; do not copy-paste them blindly without checking the exit code of `nginx -t`. In automated scripts, halt the pipeline if config validation fails.

### What Does Reload Do to Active Connections?

In Nginx's normal mechanism, the master receives the reload signal, validates the new configuration, and spawns new workers if valid. Old workers can continue finishing in-flight requests or connections during graceful shutdown. Thus reload typically reduces disruption compared to restart.

However, **"zero-disruption reload" is not an absolute guarantee**. Long-lived connections such as WebSockets, HTTP/2, gRPC streaming, or large data transfers can be affected by old workers exiting and configured timeouts, including `worker_shutdown_timeout`. Additionally, if backend targets, certificates, or network configs change, new requests may behave differently immediately after reload.

Check whether your actual unit supports reload:

~~~bash
systemctl show nginx.service -p ExecReload
systemctl cat nginx.service
~~~

If `systemd` reports the unit cannot reload, inspect the unit definition and the packaging's workflow; do not assume every arbitrary service supports `reload`.

### When to Use Restart?

`sudo systemctl restart nginx` is appropriate when the entire service needs reinitialization under a prepared procedure, such as binary/infrastructure updates requiring a restart or when the service is in a state that cannot apply a reload as expected. Restart can close open connections, so weigh traffic and availability requirements.

`restart` does not fix invalid configurations. If the new config is invalid or a port is occupied, restarting can leave Nginx stopped and unable to come back up. That is why you must **validate configuration first** and restart only when genuinely needed.

## 7. Stopping, Restarting, and Controlling Autostart

### Intentionally Stopping the Service

~~~bash
sudo systemctl stop nginx.service
systemctl is-active nginx.service
~~~

Upon successful stop, status usually transitions to `inactive`. However, the unit may remain `enabled`; on next boot the system may still start Nginx per its current install configuration.

Stopping the service on a public-facing reverse proxy prevents clients from connecting through Nginx's ports unless another routing layer takes over. Active long-lived connections may be impacted. Therefore, manual stops must align with maintenance windows or traffic-draining plans.

### Starting Again

~~~bash
sudo systemctl start nginx.service
systemctl is-active nginx.service
~~~

### Restarting

~~~bash
sudo nginx -t
sudo systemctl restart nginx.service
systemctl status nginx.service --no-pager
~~~

If the service previously `failed`, after fixing the root cause you can use `reset-failed` to clear the recorded failure state. `reset-failed` **does not fix config files and does not automatically start the service**.

### Disabling Autostart

~~~bash
sudo systemctl disable nginx.service
systemctl is-enabled nginx.service
~~~

`disable` is not equivalent to `stop`. If you want to both stop the current service and remove autostart, either run the steps explicitly or use `sudo systemctl disable --now nginx.service` on `systemd` versions supporting this option. Confirm the impact before running on a machine serving traffic.

## 8. Reading Logs to Understand Why Start or Reload Failed

Two log groups must be distinguished:

1. **Service manager logs**: show which commands `systemd` executed, startup/failure progress, and messages sent to the journal. Query with `journalctl`.
2. **Nginx logs**: the error log records Nginx issues; the access log records requests as configured. Log locations depend on configuration, e.g., `/var/log/nginx/error.log` and `/var/log/nginx/access.log` in many packages.

### Inspecting the Nginx Unit Journal

~~~bash
# Most recent entries related to the unit.
sudo journalctl -u nginx.service -n 100 --no-pager

# View only from the current boot.
sudo journalctl -u nginx.service -b --no-pager

# View entries starting from a specific timestamp.
sudo journalctl -u nginx.service --since "2026-12-06 09:00:00" --no-pager

# Follow new entries while troubleshooting; stop with Ctrl+C.
sudo journalctl -fu nginx.service
~~~

The timestamp in `--since` is an **example**: replace it with the actual failure time and verify the machine's timezone. The journal does not necessarily contain all Nginx access logs or error logs, since Nginx commonly writes logs to separate files per configuration.

### Inspecting the Error Log

If Nginx uses the common default log path on Linux:

~~~bash
sudo tail -n 100 /var/log/nginx/error.log
~~~

If the file does not exist, do not create an empty file and assume the system is broken. Look up the `error_log` directive in the actually loaded configuration. You can view the entire configuration after Nginx merges `include` files using:

~~~bash
sudo nginx -T
~~~

`nginx -T` both validates and prints the read configuration; **the output may contain secrets embedded in the configuration**, such as tokens or credentials. Run/export output only in environments with appropriate permissions and never paste it verbatim in public spaces.

### Interpreting Error Messages by Layer

| Symptom | Layer to Inspect | Approach |
| --- | --- | --- |
| `Failed to start nginx.service` in journal | `systemd` / startup workflow | Inspect the specific error after the message, exit code, and `nginx -t` output. |
| `unknown directive`, `unexpected "}"` | Nginx configuration syntax | Use the file/line location returned by `nginx -t` to fix it. |
| `bind() ... failed (98: Address already in use)` | Sockets and listening ports | Check what occupies the IP/port via `ss`; inspect duplicate `listen` directives. |
| `cannot load certificate` or private key error | TLS files, permissions, or format | Verify certificate/key files and appropriate read permissions. |
| `permission denied` | File, directory, port permissions, security policy | Check worker permissions, cache/log directories, and SELinux/AppArmor where applicable. |
| HTTP `502 Bad Gateway` | Nginx ↔ upstream communication | Check whether backend is running and reachable from the Nginx host/container. |
| HTTP `404` or unexpected site | Virtual host, `location`, `root`, `proxy_pass` | Inspect `Host`, `server_name`, paths, and routing rules. |

Error numbers on other operating systems may not match Linux's `98`. The meaning of the specific error message matters more than memorizing a numeric code.

## 9. Systematic Step-by-Step Troubleshooting

When seeing "Nginx isn't working," determine at which step the failure occurs: service, socket, HTTP routing, TLS, or backend.

~~~mermaid
flowchart TD
    A["Client cannot reach website"] --> B{"systemctl is-active nginx?"}
    B -->|"Not active"| C["nginx -t, systemctl status, journalctl -u nginx"]
    B -->|"Active"| D{"ss shows right address/port?"}
    D -->|"No"| E["Check listen, port conflicts, permissions/config"]
    D -->|"Yes"| F{"curl localhost with right Host/SNI?"}
    F -->|"No"| G["Inspect Nginx error log, TLS, virtual host"]
    F -->|"Yes"| H{"Reachable from external machine?"}
    H -->|"No"| I["Check firewall, network, DNS, CDN/LB"]
    H -->|"Yes but API errors"| J["Check upstream, backend, proxy logs"]
~~~

### Case A: `Unit nginx.service could not be found`

**Possibilities:** Nginx is not installed as a service unit on this machine; the unit has a different name; or you are in a container not running `systemd`.

**Checks:**

~~~bash
systemctl list-unit-files nginx.service
systemctl list-units --all nginx.service
ps -p 1 -o comm=
~~~

If PID 1 is not `systemd` in the current environment, `systemctl` may return bus/system manager errors. Do not try creating a new unit just to make the command work when Nginx is actually managed by a container runtime or another process supervisor. If `systemd` is present, review the distribution's Nginx packaging setup.

### Case B: Nginx Reports `failed` on `start`

~~~bash
sudo nginx -t
systemctl status nginx.service --no-pager
sudo journalctl -u nginx.service -b -n 100 --no-pager
sudo ss -ltnp
~~~

Common causes:

- Syntax errors or referencing non-existent certificate files.
- Port 80/443 already occupied by another process.
- Improper file/log/cache permissions or OS security policies.
- Unit invokes a different binary or config path than you expected.

Fix the root cause indicated in logs, re-verify, and only then `start` or `restart`. Avoid killing another process solely because a port is busy; identify what service it is and who owns it first.

### Case C: `active (running)` Yet HTTP Access Fails

First determine where Nginx is listening:

~~~bash
sudo ss -ltnp
~~~

Next, test directly from the machine running Nginx using the right address, port, and virtual host:

~~~bash
curl -v -H "Host: app.example.test" http://127.0.0.1:8080/
~~~

If local works while external fails, inspect DNS, OS firewall, platform firewall/security groups, NAT, or load balancer. If local returns the wrong content, inspect `server` and `location` blocks. If local returns `502`, inspect the backend. Do not assume every access failure is a `systemd` issue.

### Case D: Nginx Runs Yet Reverse Proxy Returns `502`

Example:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

A request to port 8080 can be accepted by Nginx successfully yet fail to forward to `127.0.0.1:3000` if the backend is not listening. In that case `systemctl is-active nginx` will still return `active`.

Test from the exact environment running Nginx:

~~~bash
curl -i http://127.0.0.1:3000/
sudo tail -n 100 /var/log/nginx/error.log
~~~

`127.0.0.1` inside an Nginx container is **that container's own loopback**, not the backend container's loopback. For backends located in another container or host, use an address reachable from Nginx and configure `proxy_pass` accordingly.

### Case E: Reload Succeeded Yet Changes Have No Effect

Check sequentially:

1. Did you edit the exact file included in the configuration used by the unit?
2. Did `sudo nginx -t` validate the right config path/prefix of the running instance?
3. Did `systemctl reload nginx` return an error or log a warning in the journal/error log?
4. Is the client actually sending the expected hostname, scheme (HTTP/HTTPS), port, and path?
5. Is the stale result coming from browser cache, CDN, or proxy cache instead of the new configuration?

`nginx -T` and `systemctl cat nginx.service` help reconcile Nginx configuration with how the unit is launched. For changes affecting caching, WebSocket, or gRPC, test with the appropriate request type; a simple GET is insufficient to confirm the entire system.

## 10. Practical Example: Starting and Verifying a Reverse Proxy Virtual Host

In a lab environment with `systemd` and Nginx installed, suppose an internal app serves HTTP on `127.0.0.1:3000`. You want Nginx to listen on `127.0.0.1:8080` for testing before moving to a public configuration.

The snippet below illustrates a **`server` block** placed inside the `http` context (for example, a file included by `http`). Include paths vary by distribution; add it only to a valid location in the existing config, and do not overwrite system files indiscriminately.

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name lab.example.test;

    access_log /var/log/nginx/lab-access.log;
    error_log  /var/log/nginx/lab-error.log warn;

    location /health-nginx {
        default_type text/plain;
        return 200 "nginx is serving requests\n";
    }

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Here `/health-nginx` is an endpoint answered directly by Nginx, while `/api/` is forwarded to the backend. This distinguishes Nginx running from the backend not being ready. To verify end-to-end application readiness, test backend endpoints too, not just `/health-nginx`.

### Execution Steps

**1. Check configuration syntax:**

~~~bash
sudo nginx -t
~~~

**2. Start Nginx if stopped, or reload if running:**

~~~bash
# Run only the command matching the current state.
sudo systemctl start nginx.service

# If the service is already running and you just edited valid config:
sudo systemctl reload nginx.service
~~~

These two commands represent two **alternative situations**; you do not need to run both. Never reload if `nginx -t` fails.

**3. Verify service and ports:**

~~~bash
systemctl is-active nginx.service
sudo ss -ltnp
~~~

Look for listener `127.0.0.1:8080` in `ss` output.

**4. Test Nginx's own endpoint:**

~~~bash
curl -i -H "Host: lab.example.test" \
  http://127.0.0.1:8080/health-nginx
~~~

Expected result when properly configured:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
...

nginx is serving requests
~~~

The `...` line represents other headers that may appear, not verbatim valid HTTP content.

**5. Test reverse proxying to the backend:**

~~~bash
curl -i -H "Host: lab.example.test" \
  http://127.0.0.1:8080/api/health
~~~

If the backend has `/api/health` and is running normally, the response is determined by the backend. If the backend is not listening or unreachable, Nginx may return `502`. If the backend returns `404`, that may indicate the endpoint does not exist rather than Nginx being stopped.

**6. Check logs when errors occur:**

~~~bash
sudo journalctl -u nginx.service -n 30 --no-pager
sudo tail -n 30 /var/log/nginx/lab-error.log
sudo tail -n 30 /var/log/nginx/lab-access.log
~~~

Compare timestamps and requests to determine whether the fault occurred at system startup, the proxy layer, or the backend.

### Adjustments When Adding TLS, Upstream, WebSocket, and gRPC

As the lab evolves into a realistic reverse proxy:

- For **TLS/HTTPS**, add `listen 443 ssl`, certificates, and keys; after reloading, verify TLS SNI, certificates, and HTTP.
- For **upstream/load balancing**, verifying Nginx starts is only the first step; confirm each backend can receive requests and appropriate health/failure states work.
- For **WebSocket** or **gRPC streaming**, test long-lived requests and behavior during reloads/restarts, not only short GET endpoints.
- For **caching**, access control, or rate limiting, cross-check logs to see whether requests were served from cache, rejected by Nginx, or passed to the backend.

All scenarios follow the same operational rule: **validate config → apply appropriate `systemd` action → check service → verify actual protocol/endpoint → read logs if discrepancies appear**.

## 11. Cheat Sheet and Self-Check Quiz

### Quick Operations Table

| Goal | Recommended Command |
| --- | --- |
| Check whether Nginx is running | `systemctl is-active nginx` |
| View service status and PID | `systemctl status nginx --no-pager` |
| Check whether autostart is enabled | `systemctl is-enabled nginx` |
| Validate config before applying | `sudo nginx -t` |
| Start service | `sudo systemctl start nginx` |
| Reload configuration | `sudo systemctl reload nginx` |
| Restart entire service | `sudo systemctl restart nginx` |
| Stop service | `sudo systemctl stop nginx` |
| Enable autostart and start immediately | `sudo systemctl enable --now nginx` |
| Read `systemd` logs | `sudo journalctl -u nginx -b -n 100 --no-pager` |
| View service definition | `systemctl cat nginx.service` |
| Inspect TCP ports | `sudo ss -ltnp` |
| Test HTTP response | `curl -i http://127.0.0.1/` |

### Questions

1. Nginx is `active (running)` yet `is-enabled` returns `disabled`. Is this contradictory? If the machine reboots, what might happen?
2. After editing `proxy_pass`, which two steps should you run before and immediately when applying the change to minimize disruption risk?
3. How does `systemctl reload nginx` differ from `systemctl daemon-reload`?
4. Why can `systemctl is-active nginx` return `active` while clients still receive HTTP `502`?
5. If `curl http://127.0.0.1/` returns the default page while the real domain returns an error, what is the next diagnostic step?
6. When Nginx is `enable`d, does `systemctl stop nginx` automatically turn off enable?
7. When `nginx -t` reports an invalid configuration, should you run `restart` to "try making it work"?
8. After updating the `nginx.service` unit file via an approved administrative mechanism, what action is required for `systemd` to reload **the unit definition**?

**Answer hints:**

1. Not contradictory: `active` reflects current running state, while `disabled` reflects autostart configuration. After reboot, Nginx may not start via the enable mechanism, though it could still be triggered by another dependency.
2. Validate with `sudo nginx -t`; if it passes, run `sudo systemctl reload nginx` and verify status/endpoints immediately afterward.
3. `reload nginx` reloads application configuration per the unit's mechanism; `daemon-reload` makes `systemd` re-read unit files/drop-ins.
4. Nginx may be running yet unable to connect to the backend, or the backend returns an invalid response.
5. Test the request with the right `Host`, `server_name`, `listen`, and for HTTPS, SNI/certificate.
6. No: `stop` and `enable`/`disable` are two independent state dimensions.
7. No. Fix the error and re-validate before applying changes; restarting may bring down the currently working service.
8. Run `sudo systemctl daemon-reload`, inspect the unit, and then perform the appropriate start/restart/reload action for the change being applied.

A well-operated Nginx service needs both **healthy process state** and **correct request-serving behavior**. `systemctl` answers questions about service lifecycle; `nginx -t`, `ss`, `curl`, and logs help verify configuration, listening ports, virtual hosts, and backend connectivity. Using them in the right order is the foundation for deploying and operating Nginx reliably.
