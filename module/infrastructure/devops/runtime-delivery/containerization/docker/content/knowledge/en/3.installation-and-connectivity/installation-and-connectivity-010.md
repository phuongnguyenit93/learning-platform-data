# Configuring Proxies, DNS, and Certificates for Image Pulls

When running `docker pull nginx:stable-alpine`, Docker must contact a registry to resolve the manifest and download image layers. On a home network, this usually works with no extra setup. Inside corporate networks, traffic may have to pass through an **HTTP/HTTPS proxy**, use **internal DNS**, or trust an **organization CA certificate**. A single misconfigured layer can break image pulls even when a web browser reaches the Internet fine.

This lesson focuses on connectivity and image pulling in the Docker module: identifying **which process initiates the request**, properly configuring **Docker Engine or Docker Desktop**, verifying DNS and TLS, and systematically diagnosing errors from real signals. This knowledge also underlies building with Dockerfiles/BuildKit, running Compose, and publishing images securely through private registries.

## Learning Objectives

After this lesson, you will be able to:

- Trace the path of a `docker pull` from the CLI through the Docker daemon to the registry and authentication services.
- Distinguish proxy settings for the **daemon pulling images**, the **Docker CLI**, **containers**, and **builds**.
- Configure proxies on Linux Docker Engine and Docker Desktop, using `NO_PROXY` properly for internal registries.
- Check DNS on the host/daemon and inside containers, and know when `"dns"` in `daemon.json` does or does not help.
- Configure trusted CA certificates for private registries and distinguish server certs, CA certs, and client certs.
- Systematically troubleshoot `no such host`, `proxyconnect`, `x509`, `401/403`, and timeout errors.

## 1. Understanding the Connection Path During Image Pulls

Docker CLI commands go to the **Docker daemon** targeted by the current context. For standard `docker pull` operations, the daemon fetches the image from the registry directly or via a proxy. With Docker Desktop, this daemon runs inside the Desktop-managed environment; with a remote Docker Engine, the daemon may live on a completely different host from your terminal.

```mermaid
flowchart LR
    A["Terminal: docker pull"] --> B["Docker CLI"]
    B -->|"Docker Engine API"| D["Docker daemon"]
    D -->|"DNS and TCP/TLS"| P{"Proxy used?"}
    P -->|"Yes"| X["Corporate proxy"]
    P -->|"No"| R["HTTPS Registry"]
    X --> R
    R --> T["Auth service / manifest / layers"]
    T --> D
```

For a registry like Docker Hub, pulling may span multiple domains and endpoints: token/auth endpoints, registry APIs, blob storage, or CDNs serving layers. Thus, being able to open one website in a browser **does not** prove the entire image pull path is permitted through firewalls or proxies.

Components to keep distinct:

| Configuration location | Primary effect | Directly fixes `docker pull`? |
| --- | --- | --- |
| **Docker daemon proxy** | Outbound connections from daemon to registries and related endpoints | **Yes**, if the daemon failed to traverse the proxy |
| **Docker Desktop – Containers proxy** | Desktop image pull path; may also govern container outbound traffic depending on features | **Yes**, for Docker Desktop |
| **User terminal proxy vars** | `curl` and tools invoked directly inside the shell | **Not guaranteed**, since the daemon is a separate process |
| **`~/.docker/config.json` → `proxies`** | Proxy variables injected into new containers and build steps | **No**, this does not configure the daemon's own proxy |
| **DNS on host/VM running daemon** | Resolves proxy or registry names that the daemon connects to | **Yes**, if the daemon cannot resolve hostnames |
| **Docker Engine `"dns"` setting** | Default DNS injected into created **containers** | **Usually no**, when DNS fails in the daemon during pull |
| **Daemon/registry certificate trust store** | TLS verification against registries or HTTPS-inspecting proxies | **Yes**, when the failure is certificate validation |

First diagnostic rule: **determine whether the failing command is `docker pull`, `docker build`, or network traffic inside a running container**. Each scenario may require configuring a different layer.

### Checking Context Before Editing Configuration

```bash
docker context ls
docker context show
docker version
docker info
```

Inspect the **Server** section of `docker version` and **Server** details in `docker info`. If the CLI targets a remote daemon, editing proxy/DNS/CA settings on your laptop will not alter that daemon's pull path. In CI environments, individual runners or builders may maintain independent network configs.

## 2. Configuring Proxies for Docker Engine on Linux

Suppose an organization mandates that all Internet traffic routes through `http://proxy.corp.example:3128`, while private registry `registry.corp.example` must be reached directly. `*.corp.example` addresses in this lesson are **examples**—replace them with real names from your network team.

### Method A – Configuring in `daemon.json`

On modern Linux Docker Engine installations, the preferred approach is declaring `proxies` in daemon configuration. The default path for a **rootful** daemon is `/etc/docker/daemon.json`:

```json
{
  "proxies": {
    "http-proxy": "http://proxy.corp.example:3128",
    "https-proxy": "http://proxy.corp.example:3128",
    "no-proxy": "localhost,127.0.0.1,registry.corp.example,.svc.corp.example"
  }
}
```

Explanation:

- `http-proxy` and `https-proxy` specify proxies per request scheme. An **HTTPS_PROXY** URL often starts with `http://` when it is an HTTP proxy supporting `CONNECT` tunneling to HTTPS servers.
- `no-proxy` lists hosts/addresses that **bypass the proxy**. `registry.corp.example` matches that host; `.svc.corp.example` matches subdomains per Docker's matching rules.
- If `daemon.json` already contains settings, **merge these keys into the existing JSON**. Never overwrite the entire file just to add proxy keys; invalid JSON or conflicting startup flags can prevent the daemon from starting.

After reviewing changes and planning for the impact of restarting Docker:

```bash
sudo systemctl restart docker
docker info
docker pull alpine:3.21
```

`systemctl restart docker` can disrupt containers/services on the host depending on restart policies and environment setup. Follow your system's change procedure rather than running it abruptly in production.

For **rootless** Docker Engine, the default configuration path is `~/.config/docker/daemon.json` (or `$XDG_CONFIG_HOME/docker/daemon.json` if set), and the daemon is normally managed via `systemctl --user`. Confirm the active daemon mode before editing.

> **Docker Desktop note:** `proxies` inside `daemon.json` is **not** the way to configure Docker Desktop proxies. Desktop manages proxy settings through its Settings UI.

### Method B – Setting Environment Variables on the systemd Service

Some setups or Engine versions use environment variables passed to `dockerd`. Example drop-in `/etc/systemd/system/docker.service.d/http-proxy.conf`:

```ini
[Service]
Environment="HTTP_PROXY=http://proxy.corp.example:3128"
Environment="HTTPS_PROXY=http://proxy.corp.example:3128"
Environment="NO_PROXY=localhost,127.0.0.1,registry.corp.example,.svc.corp.example"
```

After creating or editing the drop-in and reviewing changes:

```bash
sudo systemctl daemon-reload
sudo systemctl restart docker
sudo systemctl show --property=Environment docker
```

Docker Engine prioritizes `proxies` in `daemon.json` over systemd environment variables. Avoid setting conflicting values in both places, which makes it harder to tell which setting takes effect.

For a rootless daemon using a systemd user service, the drop-in path is typically `~/.config/systemd/user/docker.service.d/`, managed with `systemctl --user daemon-reload` and `systemctl --user restart docker`.

**Authenticated proxy security:** if a proxy URL embeds a username/password, credentials may appear in config files, process environments, inspection commands, or logs. Use organization-approved credential mechanisms, restrict file read permissions, and never paste raw credential-bearing output into tickets or shared docs.

### Verifying Effectiveness

Once configured, test from the target daemon with a small image:

```bash
docker pull alpine:3.21
docker image inspect alpine:3.21
```

A successful pull proves networking, TLS, authentication, and blob retrieval worked for that image. It **does not** guarantee every private registry or auxiliary hostname is permitted.

## 3. Configuring Proxies on Docker Desktop

Docker Desktop on macOS, Windows, and Linux provides **Settings → Resources → Proxies** (exact labels/groups may vary by version). Current Docker Desktop documentation distinguishes:

- **Docker Desktop proxy:** used for Desktop application traffic, CLI, and extensions; may act as a fallback for pulls if Containers proxy is unconfigured.
- **Containers proxy:** used for `docker image pull` / Compose pulls; depending on administrative features, may also govern outbound container traffic.

Modes typically include **system proxy**, **direct/no proxy**, or **manual** configuration; some setups support PAC files specified by network admins.

Procedure:

1. Open Docker Desktop Settings and locate **Proxies**.
2. Verify corporate proxy policy: host/port, authentication scheme, PAC URL, and proxy bypass entries.
3. Configure **Containers proxy** so image pulls traverse the proper path; inspect Docker Desktop proxy as needed.
4. Apply changes as prompted and test `docker pull alpine:3.21`.
5. If OS CA certificates or registry cert folders were just updated, restart Docker Desktop if needed so its internal environment reloads trust material.

**Do not manually edit proxy configs inside Docker Desktop's internal VM** to work around pull errors: manual edits can be overwritten by Desktop and are unsupported. For VPN, PAC, or integrated auth proxies, follow organizational policy and capabilities supported by your Desktop version.

## 4. Separating Daemon Proxy from Build and Container Proxies

A classic failure is `docker pull` working, yet a Dockerfile stopping at `RUN apt-get update` or `RUN npm ci`. Here the daemon pulled the base image successfully, but **commands executing inside the build environment** cannot reach package repositories.

Client-side proxy defaults for new containers and builds from the Docker CLI can be set in `~/.docker/config.json`:

```json
{
  "proxies": {
    "default": {
      "httpProxy": "http://proxy.corp.example:3128",
      "httpsProxy": "http://proxy.corp.example:3128",
      "noProxy": "localhost,127.0.0.1,registry.corp.example,.svc.corp.example"
    }
  }
}
```

The Docker CLI uses these fields to inject proxy environment variables into **new containers** and predefined proxy build arguments into **new builds**. This **does not** configure `dockerd`'s own proxy; no daemon restart is required after editing client config, though existing containers do not retroactively update.

You can pass them temporarily at runtime:

```bash
docker run --rm -e HTTP_PROXY=http://proxy.corp.example:3128 \
  -e HTTPS_PROXY=http://proxy.corp.example:3128 alpine:3.21 env
```

This checks that **environment variables reached the container**, not live network connectivity. For Docker Build:

```bash
docker build \
  --build-arg HTTP_PROXY=http://proxy.corp.example:3128 \
  --build-arg HTTPS_PROXY=http://proxy.corp.example:3128 \
  -t demo-proxy:dev .
```

Docker supports predefined proxy build arguments automatically. Never hardcode a proxy address with `ENV HTTP_PROXY=...` inside a Dockerfile, since production may use a different proxy and the value remains baked into the image. If proxy URLs include credentials, handle them under secret policies and avoid leaking them into layers, logs, or build history.

### With BuildKit and Buildx

BuildKit executes builds and can run with the default driver or inside a separate container/remote builder. **Fetching base images** belongs to the active builder, whereas **running `RUN curl`/`RUN npm`** belongs to the build step's runtime environment. Sometimes the primary daemon's proxy or CA works while an alternate builder still fails.

```bash
docker buildx ls
docker buildx inspect
```

If the builder uses the `docker-container` driver or runs remotely, check where that builder actually routes network traffic and which certificate store it reads. Do not assume fixing proxy settings in a terminal or local daemon fixes every builder.

Quick classification table:

| Symptom | Where to check first |
| --- | --- |
| `docker pull` fails to fetch base image | Daemon/Desktop, proxy, DNS, CA, registry |
| `docker pull` succeeds, `docker build` fails at `FROM` | BuildKit/Buildx builder, builder network and trust store |
| `FROM` succeeds, `RUN apk add` or `npm ci` fails | Proxy/DNS/CA **inside the build step**, package repository |
| Container runs, yet cannot call external HTTPS APIs | Proxy/DNS/CA **of the container or application**, firewall |
| `docker login` rejected | Credentials, registry access permissions, tokens, auth policy |

## 5. DNS: Resolving Names in the Right Place

DNS translates names like `registry.corp.example` or `proxy.corp.example` into IP addresses. First identify **which process performs the lookup**.

When pulling without a proxy, the daemon or pull worker must resolve the target registry hostname. When using an HTTP proxy, the daemon first resolves the proxy itself; resolving the registry hostname may occur on the proxy depending on protocol and deployment. In corporate split-DNS environments, internal names may resolve only over VPN or corporate DNS servers.

### Checking DNS on the Daemon Host

On a standalone Linux host running the daemon directly:

```bash
getent hosts proxy.corp.example
getent hosts registry.corp.example
cat /etc/resolv.conf
```

If the host uses `systemd-resolved`, inspect per-interface DNS configuration:

```bash
resolvectl status
```

These commands are **read-only diagnostics**. If the daemon runs inside a Docker Desktop VM or on a remote host, laptop host DNS is **not necessarily** what the daemon uses. Check DNS, VPN, firewall, and proxy settings inside the daemon/VM environment itself.

### Distinguishing Container DNS

Docker typically derives container DNS from host settings. On user-defined networks, Docker provides an embedded DNS server at `127.0.0.11` and forwards external lookups; on the default bridge, `resolv.conf` generation can differ.

Example setting DNS **specifically for one container**:

```bash
docker run --rm --dns 10.20.0.53 alpine:3.21 \
  cat /etc/resolv.conf
```

`10.20.0.53` is an illustrative internal DNS IP. Testing resolution with tools like `nslookup` requires an image containing those tools and already pullable. You can pass `--dns` per container or set `"dns"` in `daemon.json` for newly created containers:

```json
{
  "dns": ["10.20.0.53", "10.20.0.54"]
}
```

In `compose.yaml`, per-service DNS can be declared as:

```yaml
services:
  api:
    image: alpine:3.21
    command: ["sh", "-c", "cat /etc/resolv.conf"]
    dns:
      - 10.20.0.53
```

These examples **configure container DNS**, useful when apps or `RUN` steps resolve internal names, yet they are **not the primary fix** for daemon `docker pull` errors. If `docker pull` says `lookup ... no such host`, inspect the daemon's resolver, proxy DNS, and host networking first.

### VPN and IPv6 Considerations

When using a VPN, internal DNS names may resolve on the host yet fail to propagate into Docker Desktop's environment as expected. DNS may also return IPv6 records where IPv6 routing is unavailable, causing timeouts. Docker Desktop provides networking modes and DNS filtering options on supported platforms; consult your version's Network settings and corporate VPN policy instead of blindly switching DNS to public resolvers.

Replacing internal DNS with `8.8.8.8` or `1.1.1.1` can break internal registry/proxy hostname resolution and violate corporate network policies.

## 6. TLS and Certificates: Why Does Docker Report `x509`?

HTTPS secures transport with TLS. When contacting `https://registry.corp.example`, Docker validates the server certificate against trusted CAs, hostname, validity period, and verification rules. Corporate proxies may also perform TLS inspection using an internal CA; in that case, whichever component opens the connection must trust that corporate CA.

Three distinct certificate artifacts:

| Artifact | Purpose | Where it normally lives |
| --- | --- | --- |
| **Registry TLS server certificate** | Lets clients verify the registry's identity | Configured on the registry or load balancer |
| **CA certificate (`ca.crt`)** | Adds a trusted certificate authority | OS/daemon trust store or registry cert directory |
| **Client certificate + private key** | Authenticates the **client to the registry** when mutual TLS is required | `client.cert` and `client.key`, strictly protected |

An error like:

```text
x509: certificate signed by unknown authority
```

typically means the connecting component cannot find a matching trusted CA for the certificate chain presented. However, other TLS errors occur too: hostname mismatch, expired certificates, or skewed host clocks. Do not assume every TLS failure is fixed by dropping in a CA file.

### 6.1. Linux Docker Engine: Adding a CA for a Private Registry

When a rootful Docker Engine needs to trust the CA for `registry.corp.example` on default HTTPS port 443, the standard directory layout is:

```text
/etc/docker/certs.d/
└── registry.corp.example/
    └── ca.crt
```

If the registry is accessed on a non-default port, such as `registry.corp.example:5000`, the folder name must match **both hostname and port**:

```text
/etc/docker/certs.d/
└── registry.corp.example:5000/
    ├── ca.crt
    ├── client.cert
    └── client.key
```

Here, `client.cert` and `client.key` are **needed only if** the registry enforces mTLS. For registries needing only server verification via CA, do not generate or place client keys.

Notes:

- The CA file must be in the expected format, usually PEM, issued and verified by your security/infra team.
- Docker distinguishes `.crt` for CA certificates and `.cert` for client certificates; using the wrong extension can cause Docker to misinterpret the file.
- For an HTTPS registry on port 443 accessed without a port suffix, name the folder without `:443`, matching the registry host used in `docker login`/`docker pull`.
- For rootless Docker Engine, registry cert directories usually reside under `$XDG_CONFIG_HOME/docker/certs.d` (default `~/.config/docker/certs.d`) rather than the rootful daemon's path.
- After updating certificates per system procedure, restart the daemon if required to reload trust stores, then test pulling from that registry.

Verification example:

```bash
docker login registry.corp.example
docker pull registry.corp.example/team/api:1.0.0
```

These commands succeed only if the registry exists, your account has permission, and that image/tag exists. Never fabricate self-signed CAs or default to `insecure-registries` as a shortcut.

### 6.2. Docker Desktop: Host Trust Store and Desktop Mechanisms

For Docker Desktop running Linux containers on Windows/macOS, configuration differs from direct Linux Engine installs:

- Import the **organization-verified root CA** into the host OS trusted certificate store per administrative procedure. Docker Desktop propagates/uses trusted certificates from the host.
- For registry-specific certs, Docker docs describe `~/.docker/certs.d/<registry-host>[:port]/` **on the host**; Docker Desktop syncs it into its managed Linux environment.
- After updating OS trust stores or `certs.d` files, restarting Docker Desktop may be required to reload them.
- Never edit `/etc/docker/certs.d` directly inside Docker Desktop's managed VM.

Trust store paths and tooling differ across Windows, macOS, Linux Desktop, and Windows container mode. On corporate-managed devices, follow OS CA installation instructions and Docker Desktop docs for your platform.

### 6.3. Build Steps and App HTTPS Use Different Trust Stores

Suppose `docker pull` succeeds, yet a Dockerfile fails:

```dockerfile
FROM alpine:3.21
RUN wget https://packages.corp.example/index.json
```

`wget` running inside the build step needs the CA inside the **build environment**. A daemon CA used to verify the registry is not automatically injected into images. Likewise, Node.js, Java, or Python runtimes may maintain separate CA trust stores from the OS.

Configure the **build/application trust store** according to the runtime and base image, distribute CAs safely, and avoid leaking private keys or restricted secrets into images. When using a standalone Buildx builder (`docker-container`, remote builder), also verify the builder's own CA store for fetching base images.

### 6.4. Never Disable TLS Verification as a "Fix"

Adding `insecure-registries` or skipping certificate checks strips standard registry identity verification. This introduces image spoofing risks, especially across release pipelines and supply chains.

Always fix the root cause: DNS/hostname, trusted CA, TLS chain, system clock, approved MITM proxy trust, and access rights. For isolated lab registries without HTTPS, evaluate risk and policy explicitly—never carry insecure settings into corporate environments.

## 7. Diagnostic Workflow When `docker pull` Fails

Diagnose systematically from the daemon location down through network layers:

```mermaid
flowchart TD
    A["docker pull fails"] --> B{"Can reach Docker daemon?"}
    B -->|"No"| C["Check context, socket, Desktop/Engine service"]
    B -->|"Yes"| D{"DNS / no such host error?"}
    D -->|"Yes"| E["Check daemon/VM DNS, proxy name, and VPN"]
    D -->|"No"| F{"proxyconnect / HTTP 407 error?"}
    F -->|"Yes"| G["Check proxy address, auth, NO_PROXY"]
    F -->|"No"| H{"x509 / TLS error?"}
    H -->|"Yes"| I["Check CA, hostname, chain, clock, TLS proxy"]
    H -->|"No"| J{"HTTP 401 / 403 / 429?"}
    J -->|"Yes"| K["Check login, permissions, token, rate limit"]
    J -->|"No"| L["Check timeout, firewall, CDN, DNS, routing"]
    E --> M["Retry and record results"]
    G --> M
    I --> M
    K --> M
    L --> M
```

### 7.1. Safe Fact-Gathering Commands

First inspect context and daemon:

```bash
docker context show
docker version
docker info
```

On a Linux host running the daemon directly:

```bash
getent hosts registry-1.docker.io
getent hosts proxy.corp.example
curl -I https://registry-1.docker.io/v2/
```

Against a registry API, an **`401 Unauthorized` response carrying an auth challenge header** after TLS succeeds is often **normal behavior**; it confirms the endpoint is reachable, though not yet that you have pull permissions. Host `curl` results can differ from the daemon if proxy, CA, or endpoint settings differ.

Next, test pulling a minimal image:

```bash
docker pull alpine:3.21
```

For private registries, substitute a hostname and image your account **is authorized** to read. Never use `curl -k` or `--insecure` to claim a production connection is healthy: those flags skip TLS verification and hide real certificate issues.

### 7.2. Error and Cause Verification Matrix

| Error message / symptom | Common cause group | Next check |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | Wrong context, stopped daemon/VM, missing socket permission | `docker version`, `docker context ls`, Docker Desktop status / `systemctl status docker` |
| `lookup registry...: no such host` | Daemon DNS cannot resolve registry/proxy, VPN down, or split-horizon DNS | Hostname, daemon/VM resolver, VPN, `NO_PROXY` |
| `proxyconnect tcp: ...` | Proxy unreachable or proxy hostname fails resolution | Proxy host/port, proxy DNS, route/firewall |
| HTTP `407 Proxy Authentication Required` | Proxy requires auth, invalid token/credentials | Proxy auth scheme and org-supported proxy settings |
| `x509: certificate signed by unknown authority` | Registry CA or TLS-inspecting proxy CA not trusted | Cert chain, CA location, daemon/builder trust store |
| Wrong certificate hostname or expired cert | Registry serves wrong cert, SNI mismatch, expired cert, or host clock skew | URL hostname, certificate SANs, system clock |
| HTTP `401 Unauthorized` pulling private image | Not logged in, expired token, or missing permission | `docker login`, namespace, repository read permissions |
| HTTP `403 Forbidden` | Registry/proxy/firewall policy denies access | Permissions, policy, allowlist, server logs |
| HTTP `429 Too Many Requests` | Registry rate limit reached | Rate-limit/login status, controlled retry, approved cache/mirror |
| `i/o timeout` / `TLS handshake timeout` | Slow/blocked network path, firewall, proxy, DNS, or auxiliary endpoint | Reachability to registry, auth service, layer CDN, VPN |
| `manifest unknown` / `no matching manifest for linux/...` | Wrong tag or missing CPU architecture variant | Image name, tag, platform architecture |

No single setting fixes every failure: a resolved domain can still be blocked by a firewall; a trusted CA can still hit `403`; reaching Docker Hub does not guarantee an internal private registry works.

## 8. Real-World Scenario: Corporate Proxy and Private Registry

Suppose a DevOps team operates in this network setup:

- Laptops reach the Internet via proxy `proxy.corp.example:3128`.
- Private registry `registry.corp.example` resolves via corporate DNS and is reached directly over VPN.
- The private registry's HTTPS certificate is issued by the organization's CA.
- CI runners run Linux Docker Engine, while developers run Docker Desktop.

**On Linux CI**, operators verify the Docker daemon uses the right proxy, add the private registry to `NO_PROXY`, configure corporate DNS on the host, and place the trusted CA in the daemon/registry trust directory. If BuildKit runs in a separate builder, check the builder too.

**On Docker Desktop laptops**, developers configure Docker Desktop's **Containers proxy**, bypass the internal registry, ensure VPN/DNS connectivity, and install the approved CA into the host trust store. Never copy CI's `/etc/docker/daemon.json` verbatim into Docker Desktop's VM.

**Inside application containers**, if a service makes HTTPS calls to internal APIs, the app runtime also needs its own proxy, DNS, and CA trust setup—independent of the daemon's ability to pull images.

Once both environments pull `registry.corp.example/team/api:1.0.0`, record the digest and verify the image platform to confirm both places use the exact same release artifact, not merely the same tag.

## 9. Controlled Practice

Perform this exercise in a development or test CI environment. Do not mock a proxy if your current environment does not use one.

**Step 1 – Trace the path.** Identify which daemon Docker connects to via `docker context show` and `docker info`. Note whether it is direct Docker Engine, Docker Desktop, or a remote daemon.

**Step 2 – Check whether a proxy is used.** On Linux Engine, inspect `daemon.json` and service config with appropriate permissions. On Docker Desktop, inspect Settings → Proxies, especially the pull proxy setting. Never print real credentials in reports.

**Step 3 – Test resolution and connectivity.** Check registry/proxy DNS on the daemon host or via VM/backend admin tools. Run `docker pull alpine:3.21`. Record full error output if it fails.

**Step 4 – Test a private registry (if provided).** Verify hostname/port, CA, access permissions, and `docker login`. Pull an image you have read access to. On TLS errors, identify which component checks the certificate before altering any trust store.

**Step 5 – Distinguish pull errors from build errors.** With a Dockerfile containing `FROM alpine:3.21` and a `RUN` command hitting an approved package repo, determine whether failures occur at `FROM` or `RUN`, then fix configuration at the exact layer.

**Self-check questions:**

1. Why might setting `HTTPS_PROXY` in your terminal fail to fix `docker pull`?
2. Does `"dns": ["10.20.0.53"]` in `daemon.json` primarily affect the daemon pulling from registries or newly created containers?
3. How does `x509: certificate signed by unknown authority` differ from `401 Unauthorized`?
4. Why must `NO_PROXY` include a private registry reached directly over VPN?
5. Why can `docker pull` succeed while `RUN npm ci` in a Dockerfile still lacks Internet access?
6. Why shouldn't `insecure-registries` be enabled to quickly bypass a production CA error?

**Guiding answers:** (1) The shell and daemon are separate processes with separate configs; (2) primarily container DNS; (3) x509 is TLS identity verification, whereas 401 is HTTP-layer auth/authorization; (4) so internal requests do not route mistakenly through the proxy; (5) build steps run in a different network/proxy/CA environment; (6) it disables registry identity validation, exposing builds to spoofed images.

## Official Documentation for Configuration Reference

Docker options and UI screens vary across versions, so verify official guidance before applying changes in production infrastructure:

- [Docker Docs – Daemon proxy configuration](https://docs.docker.com/engine/daemon/proxy/)
- [Docker Docs – Configure Docker CLI proxy for containers and builds](https://docs.docker.com/engine/cli/proxy/)
- [Docker Docs – Docker Desktop Settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/)
- [Docker Docs – Networking and DNS](https://docs.docker.com/engine/network/)
- [Docker Docs – Verify repository client with certificates](https://docs.docker.com/engine/security/certificates/)
- [Docker Docs – Use CA certificates with Docker](https://docs.docker.com/engine/network/ca-certs/)

Image pulling operates reliably when **the daemon/builder targets the right registry, resolves required endpoints, routes through the right proxy path, and validates TLS before checking image permissions**. Each step must be diagnosed in the exact process and environment performing it; container or terminal settings do not automatically configure the daemon.
