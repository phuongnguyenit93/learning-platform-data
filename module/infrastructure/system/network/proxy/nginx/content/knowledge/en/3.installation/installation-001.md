# Choosing a Practice Environment: Linux, Virtual Machine, or Container

In the **Installation** chapter of the `NETWORK_PROXY_NGINX` module, the goal is to set up an environment where you can install, configure, test-run, and troubleshoot **Nginx** before diving into virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, rate limiting, and logging. A good lab must allow you to observe the **client → Nginx → backend** request flow, edit configurations, and induce controlled errors to learn how to resolve them.

There are three common ways to practice: **installing directly on Linux**, **installing in a Linux virtual machine**, and **running Nginx in a container**. All three can achieve the same technical goals, but they differ in administrative privileges, networking models, isolation, how configurations are persisted, and environment reproducibility.

This lesson helps learners choose the right environment and self-verify whether that environment is ready for learning Nginx. The sample commands below use Ubuntu/Debian, Nginx, and Docker Compose; for other distributions or runtimes, adjust according to the available tools.

## 1. Objectives and Completion Criteria

After this lesson, learners will be able to:

1. Explain the differences between native Linux, virtual machines (VMs), and containers at the kernel, networking, and filesystem levels.
2. Choose an environment based on the personal host OS, machine resources, isolation requirements, and planned practice exercises.
3. Identify addresses and ports at each hop: **client machine, host machine, VM/container, and backend**.
4. Run Nginx, send requests with `curl`, view the active configuration, and read logs.
5. Prepare persistent storage to edit `nginx.conf`, TLS certificates, and log files without losing them when restarting a container.
6. Troubleshoot initial issues such as port conflicts, incorrect port mappings, unresolvable hostnames, and unreachable upstreams.

**Minimum completion criteria:** successfully send a request from the learning machine to Nginx, receive an HTTP response, read Nginx logs, identify where configuration files are stored, and know how to restart/reload after making configuration changes.

## 2. Understanding the Four Layers of an Nginx Lab

Regardless of which approach you take, first separate the four roles:

| Role | Meaning | Example |
| --- | --- | --- |
| **Client** | Process sending the HTTP request | Browser, `curl`, Postman |
| **Host** | Physical machine / OS controlling the lab environment | Linux, Windows, or macOS laptop |
| **Nginx** | Process receiving requests, serving static content, or proxying to backends | `nginx` on a VM, host, or container |
| **Backend** | Application/process to which Nginx forwards requests | API running on port `9000`, `backend:80` container |

When inspecting a reverse proxy system, you must know three pieces of information at each hop: **destination address, destination port, and protocol** (HTTP, HTTPS, WebSocket, gRPC). "Being able to reach Nginx" does not automatically mean "Nginx can reach the backend."

Routing example:

```mermaid
flowchart LR
    C["Client: browser / curl"] -->| "HTTP to host:8080" | H["Host / published port"]
    H -->| "Forwarded to Nginx:80" | N["Nginx"]
    N -->| "proxy_pass to backend:80" | B["Backend"]
    N -. "access/error log" .-> L["Observation & troubleshooting"]
```

The diagram is a general example for a VM with port forwarding or a container with port publishing. When running natively on Linux, the `host:8080 → Nginx:80` forwarding hop may not exist; the client connects directly to the port Nginx is listening on.

### Three Forms of Isolation

- **Native Linux**: Nginx runs as a process of the current Linux operating system. It uses the host's kernel, IP address, network namespace, and filesystem, unless the administrator configures separate isolation.
- **Virtual Machine (VM)**: a hypervisor creates a virtual computer running **its own kernel and operating system**. The VM has its own network interfaces, processes, filesystem, and services. The host accesses the VM via NAT, port forwarding, bridged networking, or an appropriate virtual network.
- **Container**: the Nginx process runs with **a kernel shared from the Linux host / container VM** but is isolated by mechanisms such as namespaces and cgroups. A container has its own filesystem, ports, and internal DNS. Docker Desktop on Windows/macOS uses an intermediate Linux environment to run Linux containers; therefore, you should not assume containers use the Windows/macOS kernel directly.

VMs generally provide stronger and more intuitive OS-level isolation; containers are lightweight, fast to start, and easy to declare. Actual security levels also depend on privilege, filesystem, network configuration, and platform policies.

## 3. Quick Decision Matrix

| Criterion | Native Linux | Linux Virtual Machine | Container |
| --- | --- | --- | --- |
| **Best suited for** | Learning Linux service operations, `systemd`, real Nginx configuration on host | Learning as on a dedicated server, testing network changes and rolling back | Quickly testing multiple configurations, recreating labs, running a proxy with multiple backends |
| **Host OS** | Linux | Windows, macOS, or Linux with a hypervisor | Linux or Windows/macOS with a compatible runtime |
| **Dedicated kernel for lab** | No | Yes | No; uses the Linux kernel of the container runtime environment |
| **Lab setup/teardown time** | Depends on machine; package install is usually fast | Slower because a full OS must be installed | Usually fast once images and runtime are available |
| **Impact on host** | Higher: ports, packages, and system services are shared | Usually well isolated per VM | Mostly inside the container, though published ports/volumes still touch the host |
| **Persistent configuration** | Files on host, typically in `/etc/nginx` | Files inside VM disk/snapshots | Files in bind mounts/volumes or image; files only in the container's writable layer are easily lost when replacing the container |
| **Networking to understand** | Host IP, firewall, bind address | NAT, bridged, port forwarding, guest firewall | Port publishing, Docker network, service-name DNS |
| **Common debugging** | `systemctl`, `journalctl`, `nginx -t` | Same as native Linux, plus VM network layer | `docker compose logs`, `docker compose exec`, `docker inspect` |
| **Relative resource overhead** | No extra OS needed | Higher due to running an additional OS | Usually lighter than a full Linux VM |
| **Common pitfalls** | Port 80/443 conflicts, file write permissions | Unreachable guest, changing IP | Confusing `localhost`, port mapping, volume permissions |

There is no single "best" option for every exercise. If the immediate goal is practicing `server`, `location`, `proxy_pass` syntax, and checking responses, **containers usually have the advantage of fast reproducibility**. If you also want to learn `systemctl`, package managers, and Linux system logs, **native Linux or a VM** aligns more closely with traditional server administration.

### Choosing by Practical Scenario

- **Already using Linux on your laptop and able to manage system services:** choose native Linux if you do not mind using host ports and configurations. If you prefer keeping your personal environment cleaner, use containers.
- **Using Windows/macOS and wanting to learn Nginx alongside Linux commands:** use an Ubuntu/Debian VM or Docker Desktop; on Windows, WSL2 can provide a Linux practice environment. Support for `systemd` in WSL depends on the version/distro configuration.
- **Need the same lab to run across multiple machines:** prefer Docker Compose along with configuration files stored in the exercise directory.
- **Want to test routing to multiple backends, reverse proxy, WebSocket, gRPC, caching:** containers with multiple services on the same network are usually convenient.
- **Want to simulate firewalls, server IPs, network interfaces, or OS upgrade procedures:** a VM is more suitable.
- **Want to practice a production-like environment close to a dedicated Linux server:** a VM or Linux server helps observe the service manager workflow; containers remain appropriate if production itself uses containers.

## 4. Minimum Requirements Before Installation

An Nginx lab does not require a powerful machine. For a simple setup, refer to:

| Component | Initial Suggestion |
| --- | --- |
| CPU | 1–2 vCPUs for a small VM; for containers, depends on host |
| RAM | Around 1–2 GiB for a minimal Linux VM; more if running desktop/backends |
| Disk space | Around 8–16 GiB for a minimal VM; containers need space for images and logs |
| Network | Able to download packages/images; access loopback and lab ports from client |
| Tools | Terminal, `curl`, text editor, permissions to install software |
| Version management | Store configuration files in a dedicated directory; know the running Nginx version |

These numbers are **reference baselines** for small lessons, not mandatory specs or production sizing. Low-spec machines can practice Nginx on a headless Linux server; VMs with a desktop GUI or many backend containers will require more resources.

Prepare a checklist note recording:

```text
Host OS           : Windows / macOS / Linux
Nginx environment : Native / VM / Container
Client address    : 127.0.0.1 or another machine's IP
Access port       : 8080 (HTTP lab), 8443 (HTTPS lab later)
Nginx port inside environment: 80 or 8080
Sample backend    : 127.0.0.1:9000 or backend:80
Config directory  : /etc/nginx/... or ./nginx/...
Log location      : /var/log/nginx/... or docker compose logs
```

Clearly note the port **on the client side** and the port **Nginx listens on**. They may differ when using port mapping.

> **Lab safety scope:** prefer binding practice ports to `127.0.0.1` on the host so they are only accessible from the learning machine. Do not expose test pages, API keys, or self-signed certificates to the Internet. If you need to practice access from another machine, open ports intentionally and configure the firewall.

## 5. Option A — Nginx Running Natively on Linux

This approach is suitable when you have Ubuntu/Debian (physical machine or an existing Linux environment) and want to understand how Nginx is managed as a system service.

### Step A1. Identify the Machine and Check Ports

On Linux:

```bash
cat /etc/os-release
uname -m
command -v curl
ss -ltn
```

- `/etc/os-release` identifies the distribution, helping you choose the right package manager.
- `uname -m` shows the CPU architecture to avoid using the wrong package/binary.
- `ss -ltn` lists listening TCP ports; check whether any other software is using `:80` or `:443`.

If `curl` or `ss` is missing, install them via the appropriate package manager; `ss` is typically part of the `iproute2` package on Debian/Ubuntu.

### Step A2. Install Nginx on Debian/Ubuntu

```bash
sudo apt update
sudo apt install -y nginx curl
nginx -v
sudo nginx -t
```

These commands use packages from the distribution's repositories. Depending on the distribution, the version and compiled modules may differ from those on the Nginx website. If you want to check the build options/modules of the running binary:

```bash
nginx -V 2>&1
```

On Fedora/RHEL and compatible systems using DNF, the install command is typically `sudo dnf install nginx` (you may need to enable the appropriate repository), followed by managing the service similarly when `systemd` is available. Do not mix repository paths or instructions from one distro onto another.

### Step A3. Start and Send Requests

On Linux systems with `systemd`:

```bash
sudo systemctl enable --now nginx
sudo systemctl status nginx --no-pager
curl -I http://127.0.0.1/
```

A freshly installed configuration usually returns `HTTP/1.1 200 OK` for the default page, though the response depends on the package, configuration, and actual state. If you get another status code, check `curl -i http://127.0.0.1/` and the logs before concluding the installation failed.

When editing configuration, test syntax and then reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

`reload` instructs Nginx to load the new configuration and typically keeps active connections open while transitioning workers; `restart` stops and starts the service, which can cause more disruption. In environments not running `systemd` (some WSL setups/containers), use that environment's process management mechanism; do not assume `systemctl` always works.

### Step A4. Know Where to Find Configs and Logs

Common locations on Debian/Ubuntu:

| Resource | Common Location |
| --- | --- |
| Main configuration file | `/etc/nginx/nginx.conf` |
| Additional config directory | `/etc/nginx/conf.d/` |
| Virtual hosts per Debian/Ubuntu packaging | `/etc/nginx/sites-available/` and `sites-enabled/` |
| Access/error logs on host | `/var/log/nginx/access.log`, `/var/log/nginx/error.log` |
| Default web content | Depends on distro/package, commonly `/var/www/html` on Ubuntu/Debian |

Do not guess that a file is loaded by Nginx just because the file exists. Use `sudo nginx -T` to inspect the **effective configuration after `include` directives**; the output may contain key paths and sensitive details, so do not share it verbatim in public places.

```bash
sudo nginx -t
sudo journalctl -u nginx -n 50 --no-pager
sudo tail -n 50 /var/log/nginx/error.log
```

Some packages/distros use different log locations, or configure logs to be sent to syslog. Read the `access_log` and `error_log` directives to confirm the location.

### Strengths and Limitations of Native Linux

Native helps you clearly learn **file permissions, processes, ports, systemd, package upgrades, and firewalls**. In return, configuration errors or additional software installations can affect services and ports in use on your personal machine. When testing multiple independent Nginx instances, you must manage binaries, configs, PIDs, and ports to avoid conflicts.

## 6. Option B — Nginx on a Linux Virtual Machine

A virtual machine provides a Linux guest with its own network and filesystem. This is a suitable choice if your main machine is Windows/macOS, or if you want to easily **snapshot/restore** when testing broken configurations.

### Step B1. Create the VM

You can use a hypervisor supported by your OS (for example VirtualBox, VMware, or Hyper-V depending on the platform), create an Ubuntu Server / Debian Server VM, and allocate the reference resources from Section 4. Verify CPU virtualization is enabled if required by the hypervisor. Install SSH tools if you want to administer it from the host terminal.

Inside the Linux VM, run **steps A1–A4** again to install Nginx. The main difference lies in the **network path from the host into the VM**.

### Step B2. Choose the VM Networking Mode

| Mode | How It Works | When to Use |
| --- | --- | --- |
| **NAT** | Guest typically reaches the Internet via the hypervisor's NAT; the host does not automatically have inbound access to all guest ports | Isolated lab, prioritizing safety |
| **NAT + port forwarding** | Maps a host port to a guest address/port | Want to open `localhost:8080` on the host to view the guest Nginx |
| **Bridged** | VM joins the LAN as an independent device, receiving an IP on the appropriate network | Want to test calling the VM from another device on the LAN, when network policy allows |
| **Host-only** | Network between host and VM (and corresponding VMs); Internet access depends on configuration | Want to test internal communication while limiting LAN exposure |

Example of a VM running Nginx on guest `:80`, using NAT + port forwarding:

```text
Browser on host
  http://127.0.0.1:8080/
             │
             ▼
Hypervisor: host TCP 8080 → guest TCP 80
             │
             ▼
Linux VM: Nginx listen 80
```

You must configure port forwarding in the hypervisor; this is not an automatic feature created when installing Nginx. On some platforms you must select the right interface/guest IP. If testing from another machine on the LAN, a mapping bound to host loopback will not allow that machine to connect; you must intentionally design routing, binding, and firewall rules.

### Step B3. Verify from Inside the VM and from the Host

Inside the VM:

```bash
sudo nginx -t
curl -I http://127.0.0.1/
ip -br addr
ss -ltn
```

On the host (after setting up TCP 8080 → guest 80 port forwarding):

```bash
curl -I http://127.0.0.1:8080/
```

If **it succeeds inside the VM but the host cannot reach it**, check port forwarding, guest address, network adapter, guest/host firewalls, and whether the host port is already occupied. Do not rush to edit `location` or `proxy_pass` when requests have not even reached Nginx yet.

### Snapshots and Lab Workflow

Take a snapshot once the VM has Linux installed and Nginx working properly. After each series of experiments (TLS, caching, load balancing), you can take a new snapshot. Snapshots help revert to a known-good lab state; they do not replace backups of important data and can consume additional disk space.

## 7. Option C — Nginx in a Docker Container

Containers are well-suited for spinning up Nginx and multiple backends on a single laptop. When running Docker Compose, services are typically connected via a private network and can discover each other by **service name**. This is a convenient way to test `proxy_pass`, `upstream`, and backend failure scenarios.

**Prerequisites:** a working Docker Engine with the Docker Compose plugin, or Docker Desktop with Linux containers. Verify:

```bash
docker version
docker compose version
```

If the commands do not work, install or start Docker for your operating system before continuing. On Windows, open a PowerShell terminal or a terminal inside WSL depending on how Docker is integrated; on the networking side, Docker Desktop still runs a Linux engine underneath.

### Step C1. Build a Lab with an Nginx Proxy and a Real Backend

Create a dedicated learning directory **outside other people's module source code**, for example `nginx-lab/`:

```text
nginx-lab/
├── compose.yaml
├── proxy.conf
└── backend/
    └── index.html
```

Contents of `backend/index.html`:

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Backend</title></head>
  <body><h1>Backend OK</h1><p>Response tu backend</p></body>
</html>
```

Contents of `proxy.conf`, mounted into `/etc/nginx/conf.d/default.conf` of the proxy container:

```nginx
upstream demo_backend {
    server backend:80;
}

server {
    listen 80;
    server_name _;

    access_log /dev/stdout;
    error_log  /dev/stderr warn;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_pass http://demo_backend;
    }
}
```

Contents of `compose.yaml`:

```yaml
services:
  proxy:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./proxy.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      - backend

  backend:
    image: nginx:stable-alpine
    volumes:
      - ./backend/index.html:/usr/share/nginx/html/index.html:ro
```

This is a minimal lab with **two Nginx processes in two separate containers**: `proxy` receives requests from the client, while `backend` simply serves content to simulate an application. In later lessons, the backend can be replaced with a Node.js, Java, Go, or Python application or a gRPC/WebSocket service. There is no need to publish the backend port because the proxy uses the internal Compose network to call `backend:80`.

Here `depends_on` only instructs Compose to create/start `backend` before `proxy` in order; it **does not guarantee the backend is ready to serve requests**. In real applications, proper health checks and fault-tolerance strategies are needed.

### Step C2. Start and Verify

From the `nginx-lab/` directory containing `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps
curl -i http://127.0.0.1:8080/
```

Expected result: HTTP 200, with `Backend OK` in the body. On Windows PowerShell, you can use `curl.exe -i http://127.0.0.1:8080/` to ensure you invoke the `curl` executable rather than the shell alias.

Test the two hops separately:

```bash
# From inside the proxy container itself, call backend via Compose service DNS.
docker compose exec proxy wget -qO- http://backend:80/

# From the host, call the published port of the proxy.
curl -i http://127.0.0.1:8080/
```

Alpine images typically include `wget` via BusyBox; if using a different image, choose an available tool accordingly. These two checks answer two different questions: "Can the proxy container see the backend?" and "Can the host/client see the proxy?".

### Step C3. Edit Config, Validate, and Reload

After editing `proxy.conf` on the host:

```bash
docker compose exec proxy nginx -t
docker compose exec proxy nginx -s reload
docker compose logs --tail=100 proxy
```

**Do not use `systemctl reload nginx` inside this container**: the container runs the Nginx process managed directly by Docker, not a full init system. If `nginx -t` fails, fix the file and re-test before reloading.

To inspect the configuration currently being read by Nginx:

```bash
docker compose exec proxy nginx -T
```

To stop and remove the containers/networks created by Compose:

```bash
docker compose down
```

The bind-mounted files (`proxy.conf`, `backend/index.html`) remain on the host and can be started again with `docker compose up -d`. Avoid running bulk volume/image deletion commands without first identifying which data needs to be kept.

### Step C4. Understand the Three Different "localhost" Contexts

This is the most common mistake when learning proxying in containers:

```text
HOST (learning machine)
  127.0.0.1:8080  ──publish──▶  CONTAINER proxy:80
                                    |
                                    | http://backend:80
                                    ▼
                                CONTAINER backend:80
```

- **`127.0.0.1` on the host** points to the host itself.
- **`127.0.0.1` inside the proxy container** points to the proxy container itself.
- **`backend` inside the proxy container** is the Compose service name resolved by the Compose network DNS to the backend; on the host, this name usually does not resolve automatically.

Therefore, in the proxy container's `proxy_pass`, do not use `http://127.0.0.1:80` to call the backend container: that address loops back to the proxy itself. Use `http://backend:80` as in the example. If you need to proxy to a backend running **on the host**, the mechanism for reaching the host differs between Linux Engine and Docker Desktop; do not assume `host.docker.internal` is always available across all installations.

### Step C5. What Do Containers Keep and What Do They Lose?

An image is a template for creating containers; a container has a writable filesystem layer. When replacing a container, edits made **only inside the container** can be lost. Use:

- **Bind mounts** for `proxy.conf`, `nginx.conf`, learning certificates, and static content you want to track with Git. In the example, `:ro` is mounted so the container cannot arbitrarily modify source files.
- **Named volumes** or intentional bind mounts for cache/application data that needs to persist. Caches can be intentionally cleared during testing; distinguish cache from critical data.
- **Container logs** via `docker compose logs`; the official Nginx image typically configures access/error logs to stdout/stderr, but if you change `access_log` or `error_log` to custom file paths, you must check where logs are written.

On hosts using SELinux, bind mounts may require appropriate security label policies (such as `:z`/`:Z` mount options if supported by the environment). Do not fix permission errors by running `chmod 777` on everything; inspect UIDs, file read permissions, SELinux context, and mount paths.

## 8. Choosing Networking and Ports Aligned with Learning Goals

Port mapping only translates addresses/ports on the data plane; it **does not modify Nginx's `listen` directive**. In the Compose file above, `"127.0.0.1:8080:80"` means Docker publishes TCP port 8080 on the host loopback to TCP port 80 inside the proxy container.

| Environment | Client Calls | Nginx Actually Listens On | Component Delivering Requests to Nginx |
| --- | --- | --- | --- |
| Native Linux, default | `http://127.0.0.1:80/` | `listen 80` on host | Host TCP stack |
| VM NAT with port forward | `http://127.0.0.1:8080/` on host | `listen 80` in guest | Hypervisor NAT/port forwarding |
| Bridged VM | `http://VM_IP:80/` | `listen 80` in guest | Routing/LAN and firewall |
| Docker Compose example | `http://127.0.0.1:8080/` | `listen 80` in proxy container | Docker port publishing |

To run HTTPS in the lab, you can reserve `8443` on the host/VM to map to `443` on Nginx, then configure certificates and TLS in Nginx. If HTTP/2 or gRPC needs to be tested, determine the protocol used **on both hops**: client → Nginx and Nginx → backend. Merely opening a port or naming a file `.crt` does not automatically enable TLS/HTTP2.

### Working with Virtual Hosts

When learning `server_name`, you can use test domains such as `api.nginx.lab.test` or `static.nginx.lab.test`. Domains under `.test` are reserved for testing; you should not expect public DNS to resolve them.

If you want to test `Host`-based routing without editing the hosts file:

```bash
curl -i -H "Host: api.nginx.lab.test" http://127.0.0.1:8080/
```

If you also need to test HTTPS with domain-based SNI (after properly configuring TLS), use:

```bash
curl --resolve api.nginx.lab.test:8443:127.0.0.1   https://api.nginx.lab.test:8443/
```

`--resolve` forces curl to use a specific IP while preserving the hostname in the URL to send SNI/Host; the certificate must be valid and trusted for that hostname. If using a self-signed certificate, configure a trusted CA for the learning environment or use `--cacert` with the corresponding certificate/CA. The `-k` flag to skip certificate verification should only be used temporarily to isolate issues, never as a security configuration approach.

## 9. Which Environment Is Most Convenient for Each Nginx Feature?

| Module Topic | Native Linux | Linux VM | Container/Compose | What Needs to Be Prepared |
| --- | --- | --- | --- | --- |
| Virtual hosts, `location`, URL rewrite | Very suitable | Very suitable | Very suitable | Multiple `Host` values and test routes |
| `upstream`, load balancing | Multiple backend processes/ports | Multiple VMs/processes if needed | Multiple easily declared services | Two backends returning distinct IDs |
| TLS/HTTPS | Needs certs, ports, file permissions | Similar, plus NAT/firewall | Mount certs, publish 8443:443 | Hostname, CA, SNI, TLS termination point |
| HTTP caching | Observe cache files on disk | Observe inside guest | Mount volume if cache persistence is needed | Cache key, TTL, HIT/MISS testing |
| WebSocket | Supported | Supported | Supported | WebSocket backend, Upgrade headers, idle timeout |
| gRPC | Supported if built properly | Supported if built properly | Supported if image/build supports it | HTTP/2, `grpc_pass`, TLS/ALPN when used |
| Rate limiting | `limit_req` on host | Same as host | Same as host; note IP/NAT | Client identification, sending burst requests to measure 429/503 per config |
| Logging/troubleshooting | `journalctl` + log files | Same as host, plus guest networking | `docker compose logs` + container exec | Request ID, upstream status, timings |
| Access control | File/TLS/auth config | Config and VM firewall | Proxy config + Docker network policy | Understanding real IP, client identity, trust zones |

**Remember:** Nginx can provide reverse proxying, load balancing, gRPC proxying, caching, access control, and rate limiting depending on build/config. Containers or VMs do not provide those features on their own; they only provide the execution environment. For certain features like active health checking or complex gateway policies, availability also depends on the Nginx version and specific product/module in use.

## 10. Initial Troubleshooting Workflow

A common mistake is immediately editing `proxy_pass` whenever a page is unreachable. Identify which layer the request has actually reached.

### Step 1. Is Nginx Running and Listening on the Right Port?

Linux/VM:

```bash
sudo nginx -t
sudo systemctl status nginx --no-pager
ss -ltn
curl -v http://127.0.0.1/
```

Docker:

```bash
docker compose ps
docker compose logs --tail=100 proxy
docker compose exec proxy nginx -t
curl -v http://127.0.0.1:8080/
```

`systemctl` above applies only to environments with `systemd`. If no response appears, investigate in order: process not running, Nginx not listening on that port, port already occupied by another program, incorrect mapping/NAT, or firewall blocking.

### Step 2. Can the Proxy See the Backend Yet?

In the Compose lab:

```bash
docker compose exec proxy wget -qO- http://backend:80/
```

If reaching the backend directly from the proxy container succeeds but the client receives 502, check `proxy_pass`, host/path, upstream protocol, port, and logs. If the command fails, check the backend service, internal Compose DNS, and networking between the two containers.

### Step 3. Distinguish Common Errors

| Symptom | Possible Cause | Verification |
| --- | --- | --- |
| `curl: (7) Failed to connect` / connection refused | No process listening at IP:port, wrong mapping | `ss -ltn`, `docker compose ps`, NAT settings |
| Connection timeout | Firewall, routing, bind address, VM NAT/bridged | Test from the right origin, check guest/host firewall |
| HTTP `404` | Wrong `location`, `Host`, backend route, rewrite | `curl -i -H 'Host: ...'` and access log |
| HTTP `403` | File permissions, directory index, or access policy | Error log and file read permissions |
| HTTP `502` | Cannot connect to upstream, wrong port/protocol, backend closed prematurely | Error log; try calling backend from proxy |
| HTTP `504` | Upstream responded too slowly / timed out | Request duration, `proxy_*_timeout`, backend logs |
| Changes not visible after reload | Edited wrong file, unmounted volume, config not included | `nginx -T` and `docker compose config` |
| Cannot bind `:80` | Insufficient privileges, container lacks required capability, port occupied | Startup logs, `ss`, map to 8080 if appropriate |
| HTTPS certificate error | Wrong hostname/SNI, missing trust chain, self-signed certificate | Check hostname, certificate chain, CA source |

HTTP status codes do not always definitively identify which layer generated the error. Compare the **client response, Nginx access/error logs, and backend logs** to determine at which hop the failure occurred.

### Step 4. Distinguish "No Logs" from "Logs Elsewhere"

If logs are empty, the request may not have reached Nginx, access logging may be disabled, logs may be written to stdout/stderr instead of a file, or you may be inspecting the wrong Nginx instance. Check with:

```bash
# Linux/VM: use appropriate read permissions.
sudo nginx -T

# Container: inspect config, then inspect service stdout/stderr.
docker compose exec proxy nginx -T
docker compose logs --tail=100 proxy
```

Avoid sharing full configurations when they contain secrets, certificates, or internal information. Lab logs should also be scrubbed of tokens/cookies if real data is used during testing.

## 11. Three Mini Exercises to Confirm You Chose the Right Environment

**Exercise 1 — Reach Nginx from the client.** Record the address/port the client uses, the port Nginx actually listens on, and where port mapping takes place. Verify with `curl -i`, confirming both the response and access log. On a NAT VM, run tests both inside the guest and on the host; on Docker, test from both inside the container and the host.

**Exercise 2 — Change the virtual host or backend content.** In the Compose lab, update `backend/index.html` to say "Backend version 2", call `http://127.0.0.1:8080/` again, and confirm the response changes through the proxy. Then modify a valid directive in `proxy.conf`, run `nginx -t`, and reload. This proves you know which files are persistent and which files Nginx actually uses.

**Exercise 3 — Intentionally break the upstream and fix it.** In Compose, pause the backend with `docker compose stop backend`; call the proxy and observe the upstream connection error (typically 502 or a related error depending on connection state), and inspect `docker compose logs proxy`. Then recover with `docker compose start backend` and test again. This is the core diagnostic loop before learning load balancing and health checks.

### Quick Self-Check

1. Why does `localhost:80` inside the Nginx container usually not point to the backend container?
2. When a VM returns HTTP 200 from inside the guest but the host reports connection refused on `localhost:8080`, which layers should you check?
3. How does a `:ro` bind mount differ from editing a configuration file directly inside a container?
4. Why does `docker compose up -d` succeeding not prove that the backend is ready to serve?
5. If you want to test gRPC/HTTP2 and TLS, is mapping `8443:443` alone sufficient?

**Answer hints:** (1) loopback belongs to the proxy container's network namespace; (2) port forwarding, correct IP/port, firewall, and whether another process on the host occupies the port; (3) the source file persists on the host and is mounted read-only, whereas edits in the container's writable layer are easily lost when replacing the container; (4) startup order does not equal readiness; (5) not yet—you also need appropriate Nginx/TLS/HTTP2 configuration and matching upstream protocol settings.

## 12. Readiness Checklist for Upcoming Nginx Lessons

- [ ] Chosen **native Linux, VM, or container** and understood why it fits your goals.
- [ ] Nginx starts and `nginx -t` reports valid syntax.
- [ ] Client sends requests to the right IP:port and receives HTTP responses.
- [ ] Identified `listen`, port forwarding/publishing (if any), and DNS/Host headers.
- [ ] Have at least one backend to test `proxy_pass` and know how to call the backend directly from where Nginx runs.
- [ ] Can read access/error logs and inspect the effective configuration.
- [ ] Test configuration files live where they can be persisted, edited, and restored.
- [ ] Lab ports are preferably bound to loopback, without exposing test data/certificates to the Internet.
- [ ] Know the commands to start, reload, stop, and reset the lab to its initial state.

Once these items are checked off, your environment is ready to practice virtual hosts, `location`, upstream, TLS, WebSocket, gRPC, caching, rate limiting, and access control in the upcoming lessons.

---

**Key takeaway:** Choose your environment based on **what you want to observe**. Native Linux highlights Nginx as a system service; a VM provides a dedicated Linux environment and server networking practice; containers offer a declarative, reproducible, and shareable lab for Nginx and backends. Whichever option you choose, always pinpoint the exact IP, port, protocol, config location, and log destination at every hop of the request.
