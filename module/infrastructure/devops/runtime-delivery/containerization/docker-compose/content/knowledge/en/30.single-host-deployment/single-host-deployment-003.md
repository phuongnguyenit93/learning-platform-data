# Configuring Reverse Proxy, TLS, and Appropriate Administrative Access Points

## Lesson Objectives

After this lesson, you will be able to:

- Explain the role of a reverse proxy in a Docker Compose stack running on a **single Docker host**: receiving HTTP(S), routing by hostname/path, TLS termination, and forwarding requests to backends.
- Distinguish IP addresses/ports **published by Docker on the host** from **listening ports inside containers** and **service DNS on Compose networks**.
- Design around the principle that **only the reverse proxy is public**, while applications, databases, caches, and admin endpoints have only appropriate network access.
- Set up automatic HTTPS with Caddy, understand DNS, ACME, port 80/443, certificate storage, and renewal requirements, and distinguish local CA certificates from public certificates.
- Separate the data plane and management plane: when to use host loopback, SSH tunnels, VPN, SSO/MFA, mTLS, and why never to publish the Docker socket or Caddy admin API.
- Build a hands-on stack with Caddy + Nginx site + static admin UI using three purpose-built override files: testing local HTTPS, intentionally opening loopback admin, and deploying publicly on a single host when conditions are met.
- Validate configurations using `docker compose config`, `ps`, `port`, `logs`, `exec`, `curl`, and Caddy validation; troubleshoot 502s, DNS errors, redirects, trust chains, and certificate renewals.
- Manage image versions, restart policies, Compose networks, backups, healthchecks, secrets, firewalls, updates, and rollbacks to reduce risks when a single host fails.

This lesson belongs to the **Single-Host Deployment** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module focuses on Docker Compose for declaring/operating multi-container applications with services, networks, volumes, environment variables, and healthchecks; building reproducible dev or integration test stacks; and handling dependencies, secrets, persistent data, and runtime issues. This lesson applies those skills to publishing a web application on a single host **without accidentally exposing admin or data ports**.

**Core principle:** HTTPS protects the connection to the proxy; it does **not** automatically authenticate administrators, does not encrypt the proxy → backend hop if HTTP is used, and does not block access to other published host ports. Separate end-user privileges and paths from administrative paths.

## 1. Single-Host Layout: Who Goes Where?

A typical deployment looks like:

```text
                    Client / Internet
                           |
                 DNS app.example.com
                           |
                  TCP 443 (and 80)
                           |
                    Firewall / NAT
                           |
┌──────────────────────── DOCKER HOST ───────────────────────────┐
│                                                               │
│      Docker host published ports (public variant only)        │
│                  80/tcp, 443/tcp                              │
│                         |                                     │
│                         v                                     │
│                +-------------------+                          │
│                | Caddy : proxy     |                          │
│                | TLS + routing     |                          │
│                +-------------------+                          │
│                         |  app_net                             │
│                         v                                     │
│                +-------------------+                          │
│                | Nginx : site      |                          │
│                | HTTP internal :80 |                          │
│                +-------------------+                          │
│                                                               │
│                +-------------------+                          │
│                | admin_ui          | <-- via ops_net only      │
│                +-------------------+                          │
│                         ^                                     │
│                         | optional: host 127.0.0.1:18081      │
└─────────────────────────+─────────────────────────────────────┘
                          ^
                Authenticated SSH tunnel/VPN
                          |
                    Operator laptop
```

### 1.1. Three Access Zones

| Zone | Function | Examples | Desired Access Path |
| --- | --- | --- | --- |
| **Public/data plane** | Serves end-user requests. | `https://app.example.com` | HTTP→HTTPS and HTTPS only through reverse proxy, properly configured firewall. |
| **Application backend** | Business logic and data access. | `site:80`, `db:5432` | Docker service DNS on appropriate networks; do not publish host ports directly. |
| **Management/control plane** | SSH, admin UI, metrics, proxy config, backups, debugging. | Admin dashboard, Docker socket, Caddy admin API. | Restricted access, strong identity/authorization, auditing. |

Network segmentation reduces the attack surface, though it **is not an absolute boundary**: host administrators, containers sharing a network, or special network policies may still allow access. Beyond networks, configure authentication, file permissions, secret handling, and host firewalls.

### 1.2. Reverse Proxy vs. Forward Proxy vs. API Gateway

A reverse proxy receives requests on behalf of backends:

```text
Client -> https://app.example.com -> Caddy -> http://site:80
Client -> https://api.example.com -> Caddy -> http://api:8080
```

It can route by domain/path, support WebSockets, and load balance across eligible upstreams. However, a basic reverse proxy **does not automatically replace** API authentication, WAF, rate limiting, data backups, or a multi-host scheduler.

An API gateway can add API policies, quotas, OAuth, transformations, and telemetry; do not assume all of these features come automatically just by putting a reverse proxy in front.

### 1.3. Single-Host Has Clear Limits

Docker Compose operates services on a single Docker Engine within this lesson's scope; it does not inherently provide HA/failover across multiple machines. If the host or disk fails, the proxy and backend can go down together. External components such as DNS, routers, CGNAT, cloud firewalls, domain registrars, ACME CAs, and backup storage must still be managed separately.

## 2. Distinguishing Host Ports, Container Ports, and DNS in Compose

### 2.1. One Request Passes Through Four Different Addresses

Simplified model example:

```yaml
services:
  proxy:
    image: caddy:2-alpine
    ports:
      - "443:443"
    networks: [app_net]

  site:
    image: nginx:stable-alpine
    networks: [app_net]

networks:
  app_net:
```

This configuration is **incomplete for serving an app** because it lacks a Caddyfile, yet illustrates the differences:

- `app.example.com` is the public hostname; DNS must point to the host running the proxy.
- `HOST_PUBLIC_IP:443` is the host machine port published by Docker.
- `proxy:443` is the TLS listener **inside the Caddy container**.
- `site:80` is the backend address via Docker service DNS on `app_net`; Caddy forwards the request at the HTTP layer.

Even if the backend declares no `ports`, the proxy can still connect to `site:80` when both containers share a network and the backend listens on the right container interface.

### 2.2. Do Not Publish Every Service

On a single host, only the proxy should publish ports required for external traffic:

```yaml
services:
  proxy:
    ports:
      - "80:80"
      - "443:443"

  site:
    # Do not declare ports for the backend.

  db:
    # Do not declare ports for PostgreSQL.
```

The YAML snippet is an **illustrative example**, not a runnable Compose file because it omits image/config fields. Backends and databases communicate via DNS service names, such as `site:80` and `db:5432`. `expose` or Dockerfile `EXPOSE` only documents internal ports and **is not** a firewall between containers; on the same Docker network, a service can connect to any listening port on a peer even if `expose` is omitted.

### 2.3. Two Different Meanings of `0.0.0.0`

A Node/Python server listens on `0.0.0.0:8080` **inside the container** so another proxy container can connect over the Docker network. However, Compose:

```yaml
ports:
  - "0.0.0.0:8080:8080"
```

instructs Docker to publish the port on **all IPv4 host interfaces** under typical configurations. Do not conflate these two contexts. `127.0.0.1` inside a container is that container's own loopback, not the Docker host's or proxy container's loopback.

For a public reverse proxy, publishing host ports 80/443 is intentional. For databases, admin panels, or debuggers, never use host-wide published ports as a "quick fix" for connectivity errors.

### 2.4. Networks Do Not Need to Match Host Interfaces

A Docker Compose network named `app_net` lets the proxy and backend talk over internal DNS; it does not create public DNS or open host ports. Isolating `ops_net` for the admin UI only helps if **the proxy is not attached to ops_net** and admin has no public route. Other sources on the host may still have access depending on Docker runtime/security policy.

References: [Docker Compose Networking](https://docs.docker.com/compose/how-tos/networking/) and [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/).

## 3. TLS and Caddy Automatic HTTPS

### 3.1. Which Hop Does TLS Termination Protect?

Common pattern:

```text
Browser --- HTTPS/TLS ---> Caddy --- HTTP ---> site:80
```

Caddy handles the handshake, certificate, private key, and HTTPS redirects. The hop from Caddy to the backend is HTTP over the Docker network, not end-to-end TLS. If compliance strictly requires encryption on every hop, the proxy must speak HTTPS to the backend and **verify** the chain/hostname; never use `tls_insecure_skip_verify` to skip certificate checks.

### 3.2. Public Certificate Issuance via ACME Requires Conditions

When a Caddyfile includes a hostname like:

```caddyfile
app.example.com {
    reverse_proxy site:80
}
```

Caddy can automatically obtain and renew public certificates via ACME when conditions are met:

1. You **own/control the domain** and DNS `A`/`AAAA` records point to publicly reachable IPv4/IPv6 addresses. Do not leave stale `AAAA` records if IPv6 is not configured.
2. Ports 80/tcp and/or 443/tcp can reach the host/proxy according to the challenge type used; standard deployments open both 80 and 443 for redirects and ACME HTTP-01/TLS-ALPN-01.
3. Routers/NAT/security groups/firewalls/ISPs do not block the path; no CGNAT or upstream mechanism prevents challenges from reaching the proxy.
4. Caddy can bind 80/443 and reach the CA over the network.
5. `/data` inside the Caddy container is **writable and persistent**, not wiped on each deploy; it stores ACME accounts, certificates, and private keys.
6. Clock, DNS, rate limits, and server policies do not cause failures. For DNS-01/wildcards, a matching DNS provider plugin, credentials, and different policies are needed; the default Caddy image does not include every provider module.

`curl https://app.example.com` only succeeds when both TLS and the backend + DNS are working. Certificate issuance alone does not mean the `site` service is healthy.

Source: [Caddy Automatic HTTPS](https://caddyserver.com/docs/automatic-https).

### 3.3. Local HTTPS Uses a Private CA, Not a Public Certificate

For `localhost`, Caddy can issue certificates from an internal CA it manages. The host machine **does not automatically trust** Caddy's CA inside the container.

In the lab, the check:

```bash
curl --resolve localhost:8443:127.0.0.1 \
  --insecure https://localhost:8443/
```

uses `--insecure`/`-k` solely to **observe local HTTPS working** when the host has not trusted the local CA yet. That flag **disables TLS verification** and must never appear in production API clients, real readiness checks, or pipelines claiming to validate public certificates.

To verify securely locally, trust the root CA through a policy-approved channel. Never expose Caddy's local CA private key; backups and private keys must be protected as sensitive secrets.

### 3.4. A Certificate Does Not Automatically Grant Admin Rights

`https://admin.example.com` with a valid certificate is still a public endpoint **if it lacks access control**. TLS authenticates the server and protects traffic in transit; it does **not** verify a user's business permissions. Real admin panels need SSO/OIDC + MFA, mTLS, or VPN/ZTNA/bastion depending on sensitivity, plus authorization and auditing.

### 3.5. HTTP/3, HSTS, and Upstream HTTPS

- TCP 443 suffices for standard HTTP/1.1 and HTTP/2 HTTPS. HTTP/3 needs UDP 443 where supported by configs/clients and host firewalls.
- HSTS can force browsers to require HTTPS even after a rollback; enable it only after confirming all domains/subdomains have stable HTTPS.
- HTTPS from Caddy to backends requires a valid trust chain and matching TLS SNI/hostname; do not bypass certificate verification.
- When behind a CDN/LB, clarify where TLS terminates, which proxies are trusted, and how forwarding headers are handled.

References: [Caddy reverse_proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy) and [Caddy Caddyfile options](https://caddyserver.com/docs/caddyfile/options).

## 4. Administrative Access Points: Never Share the Public Route

### 4.1. Sensitive Endpoints That Should Not Be Public

| Endpoint | Example | Risk |
| --- | --- | --- |
| **Caddy admin API** | Default `localhost:2019` **inside the Caddy container**. | Can read/modify proxy configuration. |
| **Docker socket/API** | `/var/run/docker.sock` or daemon TCP. | Controls containers/host with very high privileges. |
| **App admin/dashboard** | Order management, job queue, monitoring UI. | Exposes internal data and admin actions. |
| **DB/cache** | `db:5432`, `redis:6379`. | Data read/write access, impacts availability. |
| **Debug protocols** | Node inspector 9229, debugpy 5678, JDWP 5005. | Can allow code execution inside the process. |
| **Metrics** | `/metrics`, admin health endpoints. | Leaks metadata, topology, sometimes credentials. |

Enabling TLS for the website does not compensate for publishing an unauthenticated admin port.

### 4.2. Managing Caddy's API Inside the Container

Caddy exposes its admin API by default at `localhost:2019`, which is **the Caddy container's loopback**. Do not publish port 2019 to the host/LAN/Internet, and never mount the Docker socket into the proxy container just for configuration.

In this lesson's lab, the Caddyfile contains:

```caddyfile
{
    admin off
}
```

`admin off` disables the Caddy admin API completely. This eliminates a sensitive management endpoint; in exchange, **you cannot hot-reload via the API**. After editing configs, validate syntax and recreate the proxy via Compose. If a real environment needs live reloads, keep the API strictly on container loopback for authorized local tooling; still never publish it publicly.

Source: [Caddy API](https://caddyserver.com/docs/api).

### 4.3. Options for Admin Access

| Approach | When to Use | Additional Requirements |
| --- | --- | --- |
| No published admin ports | CLI, backup/deploy/ops tasks without a UI. | Least-privilege SSH/Docker credentials, auditing. |
| Host `127.0.0.1:18081` + SSH local forward | One operator needs to open an admin UI from a laptop. | Proper SSH keys/MFA, authenticated admin app, close tunnel afterward. |
| VPN/ZTNA + SSO/MFA | Multiple admins accessing regularly. | Private network, identity policy, TLS/PKI, ACL/audit. |
| Public admin route | Exceptional cases with architecture approval. | Strong authn, authz, proxy policy, rate limits, monitoring, threat model; avoid if unneeded. |

The lab has only a **fake static HTML admin page with no login**, so it is opened only over host loopback on a trusted dev machine. Do not conclude from the lab that host loopback alone is safe for production admin panels.

### 4.4. Practical Limits of Loopback Host Binding

```yaml
ports:
  - "127.0.0.1:18081:80"
```

This normally publishes only on IPv4 host loopback, yet:

- Local processes on the **Docker host** can still connect.
- Containers on the same Docker network as admin can still reach the internal admin port.
- Remote Docker context: loopback belongs to the **daemon host**, not the laptop running the CLI.
- Docker Engine **prior to 28.0.0** has a caveat where hosts on the same L2 segment could reach localhost-published ports in certain setups; keep Engine updated and check firewalls/networking.
- Direct routing, host networking, proxies, or VM setups can alter boundaries from what you expect.

You need application authentication, Docker host access control, and network management—never treat `127.0.0.1` as a standalone security layer.

Source: [Docker port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/).

### 4.5. SSH Tunnel to Open Admin UI on a Remote Server

Suppose the Docker daemon runs on server B and `admin_ui` is published on host B **only** at `127.0.0.1:18081`. From laptop A, an authorized operator can run:

```bash
ssh -N \
  -L 127.0.0.1:18081:127.0.0.1:18081 \
  operator@remote-docker-host
```

Then the browser on **laptop A** opens `http://127.0.0.1:18081/`.

Here:

- The `127.0.0.1:18081` listener on the left of `-L` is on the **laptop**.
- The target `127.0.0.1:18081` is then dialed by the SSH server **on host B**.
- SSH local forwarding must be permitted by server policy, using properly authorized accounts/keys.
- The tunnel encrypts the A→B hop, though a real admin panel still requires authentication, authorization, and auditing.
- Close the tunnel when finished; never change the admin mapping to `18081:80` to expose it on all interfaces.

## 5. Splitting Compose Files by Access Scope

To prevent `docker compose up` from accidentally publishing public or admin ports, omit `ports` from the base file. Instead, define a single proxy service and select host mappings with explicit overrides.

```text
single-host-edge-lab/
├── compose.yaml                  # base: publishes no host ports
├── compose.local.yaml            # local HTTPS, host 127.0.0.1:8443
├── compose.admin-local.yaml      # fake admin, host 127.0.0.1:18081
├── compose.public.yaml           # public template, host TCP 80/443
├── caddy/
│   └── Caddyfile
├── site/
│   └── index.html
└── admin/
    └── index.html
```

| Mode | File Set Used | Host Port Scope |
| --- | --- | --- |
| Base | `-f compose.yaml` | No ports published. |
| Local HTTPS | `-f compose.yaml -f compose.local.yaml` | Only `127.0.0.1:8443:443`. |
| Local + temporary admin | Add `-f compose.admin-local.yaml` | Adds `127.0.0.1:18081:80`. |
| Public (only when approved) | `-f compose.yaml -f compose.public.yaml` | Host TCP 80 and 443; **does not** expose admin. |

**Important merge behavior:** `ports` is a sequence with uniqueness rules, not a simple replacement where the later file overwrites the earlier one. If you combine local and public overrides, mappings with different host IPs/host ports **can coexist**; do not assume the public file removes the local mapping. Always inspect `docker compose ... config` output using the **exact file set used at runtime**.

Never put sensitive port mappings in an auto-loaded `compose.override.yaml`, because someone could accidentally activate them just by running `docker compose up`. `profiles` toggle entire services, **not** individual `ports` fields on the same service; for proxy ports, `-f` is clearer.

Sources: [Docker Compose merge](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) and [Profiles](https://docs.docker.com/compose/how-tos/profiles/).

## 6. Lab: Local Caddy HTTPS, Nginx Backend, and Network-Isolated Admin UI

### 6.1. Prerequisites

- Working Docker Engine/Desktop with Linux containers and Compose plugin.
- Ability to pull `caddy:2-alpine` and `nginx:stable-alpine`.
- Host ports `8443` and `18081` are free; Docker context points to a trusted dev/lab environment.
- No public DNS, SSH server, passwords, public certificates, or cloud firewalls are needed for the local part.
- Create all directories and files before starting because bind mounts use `create_host_path: false`.

The lab uses **fake** HTML content with no real admin actions or credentials. It is not a complete production admin template.

### 6.2. `compose.yaml` File

```yaml
name: single-host-edge-lab

services:
  proxy:
    image: caddy:2-alpine
    environment:
      SITE_ADDRESS: ${SITE_ADDRESS:-localhost}
    volumes:
      - type: bind
        source: ./caddy
        target: /etc/caddy
        read_only: true
        bind:
          create_host_path: false
      - caddy_data:/data
      - caddy_config:/config
    depends_on:
      - site
    networks:
      - app_net
    restart: unless-stopped

  site:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
    networks:
      - app_net
    restart: unless-stopped

  admin_ui:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./admin
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
    networks:
      - ops_net
    restart: unless-stopped

networks:
  app_net:
  ops_net:

volumes:
  caddy_data:
  caddy_config:
```

**Design explanation:**

1. The base file has no `ports`, so running base alone creates no host entry points via Docker port publishing.
2. Caddy and the Nginx site share `app_net`, allowing Caddy to reach `site:80`.
3. `admin_ui` belongs only to `ops_net`; the proxy cannot reach it via Compose DNS on `app_net` in this lab setup.
4. `SITE_ADDRESS` is an environment variable for Caddy, interpolated by Compose with default `localhost`. It is the site serving hostname, **not** a secret.
5. `caddy_data` stores certificates and ACME data; `caddy_config` stores image config/autosave state. Do not delete during production updates.
6. The `./caddy` directory is bind-mounted read-only as a directory at `/etc/caddy` rather than mounting a single Caddyfile: this avoids editor inode-replacement pitfalls where containers miss saved edits.
7. `restart: unless-stopped` restarts containers on daemon restarts or unexpected exits per policy, though it **does not** provide host HA or prove app health.
8. `depends_on` only orders container startup; it does not guarantee Nginx is ready when Caddy starts, so a brief 502 at startup is still possible.

### 6.3. `caddy/Caddyfile` File

```caddyfile
{
    admin off
}

{$SITE_ADDRESS} {
    encode zstd gzip
    reverse_proxy site:80

    log {
        output stdout
        format console
    }
}
```

- `{$SITE_ADDRESS}` is **Caddyfile** environment substitution syntax. Caddy reads `SITE_ADDRESS=localhost` in local mode, or a real domain in public mode.
- Caddy automatic HTTPS generates a local cert for `localhost`; no public domain required.
- `reverse_proxy site:80` calls Nginx via Docker service DNS.
- `encode` enables client-negotiated compression; `log` writes access logs to stdout for `docker compose logs`.
- `admin off` disables the Caddy admin API on port 2019, meaning Caddyfile edits require validating and recreating the proxy instead of reloading via API.
- Avoid logging `Authorization`, cookies, request bodies, or private data without a policy.

### 6.4. Two Static HTML Files

`site/index.html`:

```html
<!doctype html>
<html lang="en">
  <head><meta charset="utf-8"><title>Public lab</title></head>
  <body>
    <h1>PUBLIC_SITE_OK</h1>
    <p>Nginx is reached through Caddy reverse proxy.</p>
  </body>
</html>
```

`admin/index.html`:

```html
<!doctype html>
<html lang="en">
  <head><meta charset="utf-8"><title>Admin lab</title></head>
  <body>
    <h1>LOCAL_ADMIN_LAB_ONLY</h1>
    <p>Static fake admin page. No credentials or private data.</p>
  </body>
</html>
```

This admin page has **no authentication**, serving only to illustrate boundaries locally. A real admin panel requires SSO/MFA, authorization, network controls, and auditing; never expose it publicly merely because a reverse proxy is in place.

### 6.5. `compose.local.yaml` File

```yaml
services:
  proxy:
    ports:
      - "127.0.0.1:8443:443"
```

`8443` is the host port; `443` is the container port. When connecting to `https://localhost:8443`, Caddy still serves TLS on `443` inside the container. You do not need to publish port 80 in the local lab; even if Caddy sets up HTTP redirects on container port 80, it does not expose host port `8080`.

### 6.6. `compose.admin-local.yaml` File

```yaml
services:
  admin_ui:
    ports:
      - "127.0.0.1:18081:80"
```

Do not load this file automatically in local mode. Include it explicitly only when an operator needs to view the fake admin page and the host is safe. Never use on a shared runner or public host holding real data.

### 6.7. `compose.public.yaml` File (Deployment Template, Not Run by Default)

```yaml
services:
  proxy:
    ports:
      - "80:80"
      - "443:443"
      # If HTTP/3 is desired and firewall supports it:
      # - "443:443/udp"
```

The `80:80` and `443:443` mappings **intentionally publish on all host interfaces under standard configs**, to be used only after domain, firewall, NAT, and deployment authorization are verified. **Do not** combine with `compose.local.yaml` when switching to public; both sets of ports could end up active together.

### 6.8. Step 1 — Inspect Merged Config

From the lab directory:

```bash
docker context show
docker compose version

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  config
```

Verify:

- `proxy.ports` has exactly one mapping `127.0.0.1:8443:443`.
- `site.ports` and `admin_ui.ports` are not published in local mode.
- `SITE_ADDRESS` is `localhost`.
- `proxy` and `site` share `app_net`, while admin is only on `ops_net`.
- Volumes `caddy_data` and `caddy_config` exist, and bind source directories exist and are read-only.

`config --quiet` **does not test actual connectivity**. If the merged config reveals unintended public/admin ports, stop before `up` and check `-f` flags, `COMPOSE_FILE`, and environment variables.

### 6.9. Step 2 — Start Caddy and Site

```bash
docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  up -d

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  ps

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  logs --tail=80 proxy
```

Expect three containers running and proxy publishing `127.0.0.1:8443`. `admin_ui` has no host port. Caddy will create its local CA/cert on the named volume. `up -d` reporting start success is **not enough** to conclude the TLS site is ready; test HTTPS.

### 6.10. Step 3 — Validate Caddyfile and Test HTTPS

Inside the running proxy container:

```bash
docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  exec -T proxy \
  caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
```

This command does not require exposing the Caddy admin API. Because `admin off` is set, applying config edits requires recreating the proxy. Validate only checks configuration, not upstream health.

Test from the host **in the local lab**:

```bash
curl --fail --silent --show-error \
  --resolve localhost:8443:127.0.0.1 \
  --insecure \
  https://localhost:8443/
```

Expected HTML contains:

```text
PUBLIC_SITE_OK
```

PowerShell:

```powershell
curl.exe --fail --silent --show-error --resolve localhost:8443:127.0.0.1 --insecure https://localhost:8443/
```

**Use `--insecure` only because the local CA is not yet trusted.** For a production site with a public certificate, clients must verify TLS normally; never use `-k` to fabricate a "green" check.

### 6.11. Step 4 — Verify Admin Is Not Published

```bash
docker compose -f compose.yaml -f compose.local.yaml ps
docker compose -f compose.yaml -f compose.local.yaml config
```

Expect `admin_ui` to have no `18081:80` mapping. `curl --max-time 2 http://127.0.0.1:18081/` will typically be refused **if no other process holds that port**, yet you must still inspect `ps`/`config` to confirm the project does not publish admin. A lone TCP test does not prove whether the listener is the admin service or another process.

### 6.12. Step 5 — Intentionally Enable Loopback Admin

```bash
docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  -f compose.admin-local.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  -f compose.admin-local.yaml \
  up -d

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  -f compose.admin-local.yaml \
  ps
```

`admin_ui` now publishes `127.0.0.1:18081:80`. Check from the right host:

```bash
curl --fail --silent --show-error http://127.0.0.1:18081/
```

Expect HTML containing `LOCAL_ADMIN_LAB_ONLY`.

If the daemon runs on remote server B, this port is on **host B's** loopback, not the operator's laptop. Use an SSH tunnel as shown in section 4.5 rather than exposing all interfaces "for convenience."

### 6.13. Step 6 — Disable Admin Port After the Lab Session

For the lab, the straightforward approach is:

```bash
docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  -f compose.admin-local.yaml \
  down

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  up -d

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  ps
```

Now the project no longer publishes the admin port. In production, `down` causes downtime, so choose a service-level rollout/recreation or an alternative admin access path. **Simply closing the browser or SSH tunnel does not remove the port mapping.**

### 6.14. Step 7 — Verify Certificate Persistence Across Recreation

With named volumes retained:

```bash
docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  up -d --force-recreate proxy

docker compose \
  -f compose.yaml \
  -f compose.local.yaml \
  logs --tail=60 proxy
```

Caddy can reuse CA/cert material stored in `caddy_data` when using the same project, volume, and context. If the volume is lost, a new local CA can break clients trusting the old CA; with public CAs, re-issuance and rate limits can be triggered.

**Never run `down -v` in deployments holding certificates or data you need to keep.**

### 6.15. Step 8 — Clean Up Lab Without Accidentally Deleting Certificates

```bash
docker compose -f compose.yaml -f compose.local.yaml down
```

By default, `down` preserves named volumes `caddy_data` and `caddy_config`. Only when the project is a **completely disposable lab** and you have verified the Docker context/project:

```bash
# WARNING: deletes named volumes/certs of this lab.
docker compose -f compose.yaml -f compose.local.yaml down -v
```

Do not use `docker volume prune` or `docker system prune --volumes` on a daemon shared by multiple projects to clean up one lab. In production, back up certificate storage and application volumes per policy.

## 7. Moving to a Public Domain: Prerequisites Before Opening 80/443

The local lab requires no domain or public certificate. To deploy an application for Internet users, **you must control the Docker host, DNS, NAT/firewall, and a real domain**. Do not use the public file set as a harmless experiment on a shared machine.

### 7.1. Checklist Before Switching to `compose.public.yaml`

| Component | What Must Be Verified |
| --- | --- |
| Domain | You control the domain; the public site hostname is a real domain, not a placeholder. |
| DNS | `A` points to the public IPv4; `AAAA` exists only if IPv6 actually reaches the host/proxy. |
| Networking | Ports 80/tcp and 443/tcp route through cloud firewall/router/NAT to the Docker host; not blocked by CGNAT or ISP for the ACME challenge type. |
| Host ports | No Apache/Nginx or another Compose project already binds 80/443. |
| Caddyfile | `{$SITE_ADDRESS}` receives the desired public hostname; not inadvertently set to `http://`. |
| Certificate storage | Volume `caddy_data` is mounted writable and persistent, with proper backup/restore. |
| Backend | `site` is running and listening on container port 80; Caddy has a network path to `site:80`. |
| Admin | `admin_ui` has no host port or public route; Docker socket, Caddy admin API, database, and debuggers are not public. |
| Secrets | No passwords/tokens/private keys in YAML, logs, image layers, or HTML files. |
| Rollback | Prior image/release, data backups, and approved change window are ready. |

### 7.2. Set the Real Domain Variable

Base Compose contains:

```yaml
environment:
  SITE_ADDRESS: ${SITE_ADDRESS:-localhost}
```

The public file set uses the **same Caddyfile** but needs the real hostname supplied. In Bash:

```bash
# Example hostname; replace with a domain you own.
export SITE_ADDRESS="app.your-real-domain.tld"

docker compose \
  -f compose.yaml \
  -f compose.public.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.public.yaml \
  config
```

In PowerShell:

```powershell
$env:SITE_ADDRESS = "app.your-real-domain.tld"
docker compose -f compose.yaml -f compose.public.yaml config --quiet
```

**Do not run public ACME against a placeholder.** `app.your-real-domain.tld` above merely marks where an authorized DNS name belongs.

You can use `--env-file` for non-sensitive deployment variables, though `.env` is not a secret vault. Caddyfile `{$SITE_ADDRESS}` reads the **Caddy process** environment, whereas `${SITE_ADDRESS:-localhost}` is interpolated by **Docker Compose** before container creation. Those two syntaxes resolve at different stages.

### 7.3. Review Merged Ports Before Publishing

`compose.public.yaml` contains:

```yaml
services:
  proxy:
    ports:
      - "80:80"
      - "443:443"
```

Run only this file set:

```bash
docker compose -f compose.yaml -f compose.public.yaml config
```

Output must show **only proxy** with published ports 80/443; `site` and `admin_ui` have no host mappings. **Do not** combine `compose.admin-local.yaml` or `compose.local.yaml` into an unintended public deployment.

If HTTP/3 is desired, evaluate publishing `443:443/udp` and opening UDP in the firewall; TCP 443 continues serving HTTP/1.1 and HTTP/2 HTTPS. Open only the protocols actually needed.

### 7.4. Conditional Deployment Sequence

A single-host runbook:

```text
Review image versions and Docker context
      ↓
Verify DNS A/AAAA, firewall/NAT, port ownership
      ↓
Review Caddyfile, SITE_ADDRESS, and merged config
      ↓
Back up application volumes and certificate storage
      ↓
Pull/build approved images
      ↓
Compose up -d with explicit public file set
      ↓
Check proxy logs, TLS, redirect, HTTP backend
      ↓
Monitor host, errors, cert renewal, and admin exposure
      ↓
Save release manifest, ready for rollback
```

Example commands **to run only on an authorized host/domain**:

```bash
docker compose -f compose.yaml -f compose.public.yaml config --quiet

docker compose -f compose.yaml -f compose.public.yaml pull

docker compose -f compose.yaml -f compose.public.yaml up -d

docker compose -f compose.yaml -f compose.public.yaml ps

docker compose -f compose.yaml -f compose.public.yaml \
  logs --tail=100 proxy
```

`up -d` does not guarantee backend readiness or zero downtime; when images or configs change, Compose can recreate containers. Do not treat this as a zero-downtime single-host deployment.

### 7.5. Verify Public TLS Without Disabling Verification

On a machine with a trusted CA trust store:

```bash
curl --fail --silent --show-error --head \
  https://app.your-real-domain.tld/

curl --head http://app.your-real-domain.tld/
```

After replacing the placeholder, HTTPS must validate both the certificate chain and hostname. HTTP should normally redirect to HTTPS when Caddy Automatic HTTPS works and 80/tcp reaches the proxy. If Caddy does not redirect, check the site address, redirect settings, port 80, and any CDN/LB in front.

Additional tool when OpenSSL is present:

```bash
openssl s_client \
  -connect app.your-real-domain.tld:443 \
  -servername app.your-real-domain.tld \
  -verify_return_error
```

`-servername` supplies TLS SNI. Never use `curl -k` to declare a production rollout successful; it hides hostname, trust, and chain errors.

### 7.6. When Behind a CDN or Load Balancer

```text
Browser -- TLS --> CDN/LB -- TLS or HTTP --> Caddy -- HTTP --> site
```

Clarify:

1. TLS termination at each hop; is encryption from the CDN/LB to the origin mandatory?
2. Who preserves `X-Forwarded-For` and `X-Forwarded-Proto`; which proxies are trusted?
3. Does the CDN/NAT pass ACME challenges to Caddy, or is DNS-01 needed?
4. Does the host firewall restrict origin ingress to approved IP ranges?
5. Which headers does the app rely on for external URLs, schemes, cookies, and redirects?

By default, Caddy sets/augments `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host` and does not trust sensitive values from arbitrary incoming requests to prevent spoofing. When Caddy sits behind a genuinely trusted proxy, specify `trusted_proxies` with **exact CIDRs** for that proxy; do not trust all private ranges simply because Docker uses bridge IPs.

Source: [Caddy reverse_proxy headers](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy).

## 8. Checking from DNS to Backend: Passing TLS Does Not Mean the App Is Healthy

### 8.1. Distinct Failure Layers

```text
1. Does DNS hostname -> public IP resolve accurately?
2. Do host firewall/router/NAT allow TCP 443/80?
3. Does Docker mapping -> Caddy container work?
4. Does Caddy have a valid cert and TLS handshake?
5. Does Caddyfile have the right hostname/route/path?
6. Does Caddy resolve DNS service `site` over `app_net`?
7. Is the `site` process listening on the right interface/port?
8. Are the app/database/volumes/secrets ready?
9. Does the response have the expected content, status, and access control?
```

**TLS 200 is not backend 200.** Caddy with a valid certificate can still return 502 when Nginx or the API is unready. Conversely, the backend may be healthy while clients fail due to DNS/TLS/firewall.

### 8.2. Reading Logs Properly and Limiting Sensitive Data

```bash
docker compose -f compose.yaml -f compose.local.yaml ps

docker compose -f compose.yaml -f compose.local.yaml \
  logs --tail=100 proxy

docker compose -f compose.yaml -f compose.local.yaml \
  logs --tail=100 site
```

Proxy logs help classify ACME/TLS, hostname/routing, and upstream failures. Backend logs reveal startup, disk, auth, and application errors.

In production, pass `-f compose.public.yaml` accurately. Do not leave verbose debug logging running indefinitely; access logs can contain URLs, query strings, IPs, and cookie metadata. Apply retention, redaction, access control, and rotation per policy.

### 8.3. `depends_on` and Readiness

In base Compose, `proxy.depends_on: [site]` only ensures the `site` container is started before `proxy` in standard Compose starts; it **does not prove** Nginx or the app is ready. Transient 502s at startup can result.

If a real project needs readiness waiting, add a `healthcheck` probing an appropriate endpoint, then use:

```yaml
services:
  proxy:
    depends_on:
      site:
        condition: service_healthy
```

This is a **healthcheck dependency pattern**, usable only when `site` has a valid healthcheck for its image and endpoint. Do not substitute `sleep 30` for readiness. `service_healthy` at startup also **does not provide HA or runtime retries** if `site` drops later.

### 8.4. Metrics to Monitor on a Single Host

| Group | Metrics to Track |
| --- | --- |
| Users | HTTPS availability, 4xx/5xx error rate, P95/P99 latency. |
| Proxy | Upstream dial errors, TLS handshake failures, ACME renewals/cert expiry. |
| Backend | Health state, throughput, DB/cache connectivity, application errors. |
| Host | CPU/memory/OOM, disk free/inodes, network saturation, daemon uptime. |
| Storage | Caddy `/data`, app/db named volumes, logs, and backups. |
| Security | Firewall changes, admin port mappings, auth failures, certificate/key access. |
| Deploy | Image tags/digests, config commits, timestamps, and rollback test results. |

`docker compose logs` aids investigation but does not replace long-term monitoring/alerting. On a single host, include **off-host checks** to detect when both the proxy and host exporter go down together.

## 9. Protecting Secrets, Docker Socket, and Certificate Storage

### 9.1. Static Reverse Proxies Do Not Need the Docker Socket

The lab uses `reverse_proxy site:80` via service DNS. Do not mount the Docker socket just so Caddy can "see containers":

```yaml
# DO NOT use just for static proxy routing:
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```

The Docker socket/API grants extensive container and host control. If dynamic discovery is ever needed, evaluate the threat model, specific API permissions, and a reviewed socket proxy tool rather than copying short internet snippets by default.

### 9.2. Secret Files and `*_FILE` Variables Are Not Universal

Conceptual example:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

`example/api:1.0` is a hypothetical image. Compose provides the secret file, yet **only if the API code explicitly reads `DB_PASSWORD_FILE`** will it use that content. Never hard-code tokens in YAML, Caddyfiles, or Dockerfile `ARG/ENV`. Production requires protecting the secret manager, host files, CI permissions, and logs.

### 9.3. Caddy's `/data` Directory Holds Sensitive Information

In the lab:

```yaml
volumes:
  - caddy_data:/data
  - caddy_config:/config
```

`/data` can hold the ACME account, private keys, local CA, and certificates. It requires:

- A persistent named volume matching the right Docker project/context.
- Appropriate read/write permissions for the Caddy process, never attached to untrusted services.
- Encrypted backup/restore with verified permissions and recoverability.
- Preservation during recreations; never run `down -v` to "restart."
- Monitoring of disk space, access controls, renewal failures, and CA trust shifts if data is lost.

`/config` can hold image-specific state/autosave data; do not assume it is safe to expose publicly.

### 9.4. Attack Surface Reduction Checklist

- Expose only 80/443 on the proxy; keep DB/cache/admin/debuggers/Docker API private.
- Keep proxy/backend on `app_net`, management on separate `ops_net`, with no public routing to admin.
- Avoid `privileged: true`, `network_mode: host`, or Docker socket mounts unless strictly justified.
- Bind-mount Caddyfile/HTML read-only, with cert named volumes writable and backed up.
- Pin image versions/digests, patch CVEs, and control image/registry sources.
- Keep passwords out of Compose YAML, Caddyfiles, and logs.
- Real admin panels require authorization, SSO/MFA, network access policies, and auditing.
- Host firewall/NAT, Docker Engine/Compose updates, and public port mapping checks are mandatory.

**Website TLS does not block a mistakenly published database or debugger port.**

## 10. Configuration Changes, Rollback, and Downtime

### 10.1. Lab Image Tags Differ from Pinned Releases

Tags like `caddy:2-alpine` and `nginx:stable-alpine` are convenient for learning but can shift across pulls. Production should pin tested versions/digests, record Compose/Caddyfile commits, and save deployment manifests.

### 10.2. With `admin off`, How Do You Reload Configuration?

`admin off` disables the API, so `caddy reload` over the admin endpoint no longer works. Procedure:

1. Review the new Caddyfile.
2. Validate using the Caddy CLI/container before applying.
3. Back up config/certificate state per policy.
4. Recreate the proxy container via Compose to apply changes.
5. Verify DNS/HTTPS, host ports, backend readiness, and logs.
6. If errors occur, roll back to a known-good Caddyfile/image **without deleting the certificate volume**.

In the lab:

```bash
docker compose -f compose.yaml -f compose.local.yaml \
  exec -T proxy \
  caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile

docker compose -f compose.yaml -f compose.local.yaml \
  up -d --force-recreate proxy
```

Recreating the proxy on a **single host** can cause dropped connections/downtime. Do not promise zero downtime unless the architecture has active redundancy or an appropriate reload/rollout strategy.

### 10.3. Backend Rollouts and Data

When the backend image/config changes, `up -d` may recreate the backend. The proxy will return 502 while no healthy upstream exists. Use healthchecks, graceful shutdown, bounded retries/timeouts, backward-compatible releases, and maintenance plans.

Database migrations/seeds need dedicated jobs and rollback plans. Never roll back a breaking schema change simply by reverting the backend image. Never scale stateful PostgreSQL/Redis like stateless services sharing one data directory.

### 10.4. Do Not Use `down -v` as a Rollback

| Changed Component | Controlled Recovery | What Must Be Preserved |
| --- | --- | --- |
| Caddyfile | Restore prior version, validate, and safely recreate/reload. | Host ports, DNS, cert volumes, and admin policies. |
| Caddy image | Redeploy tested digest/version. | Storage compatibility, private keys, Caddyfile syntax. |
| Backend image | Deploy prior version or hotfix. | DB schema/data, volumes, session compatibility. |
| DNS/firewall | Restore audited record/policy. | Avoid inadvertently opening admin or sensitive ports. |
| TLS data | Restore consistent backup if volume lost. | CA trust, certificate private keys, ACME account. |

`docker compose down -v` can wipe both the certificate volume and app data; **it is not a rollback tool**.

## 11. Common Errors and Investigation Sequence

| Symptom | Common Causes | Checks |
| --- | --- | --- |
| `127.0.0.1:8443` refused in lab | Proxy not started, wrong `-f`, host port occupied, wrong context. | `config`, `ps`, `logs proxy`, and `port proxy 443`. |
| Caddy returns 502 | Nginx site unready, wrong `site:80`, proxy/backend on different networks. | Proxy/site logs, Compose networks, backend listener. |
| Proxy logs `no such host` | Wrong service name or not sharing a Docker network. | `config --services`, `networks` in merged model. |
| Proxy logs `connection refused` to backend | Backend not listening or bound only to `127.0.0.1` inside container. | App logs/readiness and container listener. |
| Local HTTPS warns untrusted cert | Caddy uses internal CA untrusted by host. | Lab uses scoped `curl -k` or properly trusts CA per policy. |
| Public ACME fails to issue cert | Wrong DNS A/AAAA, firewall/NAT/CGNAT, CA rate limit, storage error. | Public DNS, 80/443 reachability, Caddy logs. |
| Production only works with `curl -k` | `-k` masks wrong certificate chain/hostname/trust. | Remove `-k`, check cert/SNI and CA trust. |
| HTTP does not redirect to HTTPS | Port 80 not reaching proxy or site address is HTTP-only. | Host port 80, Caddyfile, logs, CDN config. |
| Redirect loop | CDN/LB/app misinterprets external scheme and `X-Forwarded-Proto`. | Check TLS at every hop and trusted proxy headers. |
| Host 80/443 occupied | Apache/Nginx or another project. | Daemon-wide `docker ps`, host listener/port owner. |
| Caddyfile edited, app unchanged | `admin off`, Caddy not recreated, or single-file bind edit. | Validate and recreate; use directory bind mount. |
| Caddy fails writing certs | `/data` read-only, wrong UID/GID, disk/inode/quota full. | `inspect .Mounts`, volume ownership, logs, disk free. |
| Cert changes every deploy | Different project/volume or `down -v` wipes cert data. | Project/context, `docker compose volumes`, and backups. |
| Admin exposed on Internet | Wrong `ports`, override/public route, or network/firewall. | Stop exposure, revoke credentials if needed, check merged config. |
| Remote laptop cannot reach admin port | Loopback is on the remote daemon host, not the laptop. | SSH tunnel/VPN, host port, and permissions. |
| Wrong client IP in logs | CDN/LB ahead of Caddy, forwarding headers/trust misconfigured. | Trusted CIDRs, `X-Forwarded-For` handling. |
| `up -d` passes, website fails | Startup does not prove readiness/app health. | Healthchecks, HTTP tests, app logs. |
| 404 Page | Wrong hostname/path or wrong static directory bind mount. | Caddy routes, `/usr/share/nginx/html`, and mount source. |
| HTTP/3 not working | UDP 443 blocked/unpublished or unsupported client. | UDP firewall, Compose ports, TCP HTTPS still works. |
| Host unreachable / disk full | Single point of failure, oversized logs/backups/volumes. | Off-host monitoring, disk free, service restarts. |

## 12. Real-World Scenarios: Reasoning by Access Boundaries

### 12.1. Case A — HTTPS Works, Yet Users Receive 502

**Context:** Domain has a valid certificate, Caddy returns 502 when accessing the page.

**Signs:** TLS handshake succeeds, but Caddy logs show upstream connection errors to `site:80`.

**What not to do:** Delete the cert volume, change `SITE_ADDRESS`, or add `ports: ["8080:8080"]` to the backend to "bring it up."

**How to investigate:** `docker compose ps`, backend logs, config networks, and process listeners. Verify the service actually listens on port 80/8080 on the container interface and Caddyfile uses the right service DNS. Wait for backend health and retry. If the app depends on DB/schema, check application-layer dependencies.

**Lesson:** HTTPS/TLS and HTTP proxy-to-backend are **two separate hops** and must be diagnosed individually.

### 12.2. Case B — Accidentally Exposing Admin via an Override

**Context:** The base file has no `ports` for `admin_ui`, yet a developer combines `compose.admin-local.yaml` and `compose.public.yaml` on an Internet-facing host.

**Signs:** Merged `config` shows `18081:80` or `127.0.0.1:18081:80`; operator thought only 80/443 were exposed.

**Action:** Inspect `config` and `ps` with the **exact file set**; remove the admin override from the public deployment, reapply the config, and verify the port is no longer published. If actually exposed, inspect access logs and revoke credentials/sessions per policy.

**Lesson:** Override files are not a security boundary; always review the **effective config** before and after `up`.

### 12.3. Case C — Laptop Cannot Reach Admin Loopback on Server

**Context:** Docker Engine runs on a remote server, admin is bound to `127.0.0.1:18081`, and the operator on a laptop runs `curl http://127.0.0.1:18081` and gets connection refused.

**Analysis:** That is the laptop's localhost, **not** the remote server. Do not change Compose to `18081:80` to open all interfaces.

**Solution:** Use an authorized SSH tunnel or VPN/ZTNA, then access the forwarded laptop loopback port. Real admin panels still require application authentication even over an SSH tunnel.

### 12.4. Case D — Caddy Issues a New Local Cert After Every Deploy

**Context:** After every rollout, browsers that trusted the local CA warn that the cert is untrusted. `down -v` was added to a cleanup script.

**Analysis:** `down -v` can delete `caddy_data` and the local CA/private key material; the next run generates a new CA/cert. Public domains could also re-request certs and hit CA rate limits.

**Solution:** Remove volume deletion from rollouts, check Docker context/project name, restore `/data` from backup if appropriate, and protect private keys. Delete the CA only on **disposable labs** when loss of trust state is accepted.

### 12.5. Case E — DNS A Record Is Correct, Yet Public HTTPS Fails to Reach Host

**Context:** `A` record points to the right IPv4, yet some clients or the CA cannot connect.

**Possibilities:** Stale `AAAA` record pointing to an old IPv6; router not forwarding 443; host firewall blocking; wrong cloud security group; CGNAT; or CDN not forwarding requests to Caddy.

**Solution:** Test DNS externally and check each network layer, verify exact IP/protocol, and avoid disabling TLS verification or changing app ports when the real issue is networking.

### 12.6. Case F — Backend Generates URLs/Redirects Pointing to HTTP

**Context:** Browsers visit HTTPS through Caddy, yet the backend app redirects to `http://app.example.com/login`, causing redirect loops or broken `Secure` cookies.

**Possibilities:** The app is unaware of the external scheme because TLS terminated at Caddy; it is not reading or trusting `X-Forwarded-Proto` from the controlled proxy. If Caddy sits behind a CDN/LB, there is another proxy hop.

**Solution:** Configure the right HTTPS external/base URL in the app, trust proxy headers per **framework rules and exact trusted hops**, and never blindly trust client-supplied `X-Forwarded-Proto` headers. Check cookie flags, redirects, and CORS/CSRF per policy.

### 12.7. Case G — Attaching Both Proxy and Admin to the Same Network

**Context:** To "fix admin DNS," an operator attaches `proxy` to `ops_net` and adds a Caddy route to `admin_ui:80`.

**Risk:** From then on, Caddy has a network path to admin; a bad routing rule or overly broad host matcher can expose admin at the public doorway.

**Solution:** Define the use case first: for internal admin access, use SSH/VPN/SSO; do not connect/route admin to a public proxy just for convenience. If traffic must traverse a reverse proxy, implement a reviewed zero-trust/authn/authz architecture tested from outside.

## 13. Self-Assessment Exercises

### Question 1 — Path of a Request

Caddy has host mapping `443:443` and Caddyfile `reverse_proxy site:80`. Why does `site` not need `ports: ["80:80"]`?

**Answer:** Clients dial Docker host TCP 443; Docker routes to Caddy container 443; Caddy connects to `site:80` over the Docker network using service DNS. `ports` is needed only to publish a service to the **host**. Omitting `ports` does not stop containers on the same network from communicating internally.

### Question 2 — Wrong `localhost`

Caddyfile uses `reverse_proxy localhost:80`, while Nginx runs in a separate `site` container.

**Answer:** `localhost` inside Caddy refers to the Caddy container itself, not Nginx. Use `site:80` and ensure both containers share `app_net`.

### Question 3 — Does TLS Termination Encrypt Traffic to the Backend?

Browsers connect via HTTPS → Caddy; Caddy uses `reverse_proxy site:80`.

**Answer:** The browser→Caddy hop is TLS-encrypted, while Caddy→site uses HTTP over the Docker network. If encryption across every hop is required, configure HTTPS to the upstream and verify certificates/trust chains; never use `tls_insecure_skip_verify` as a shortcut.

### Question 4 — Why Does `curl -k` Work While Production Remains Broken?

`curl -k https://app.example.com` returns 200, while browsers report an invalid certificate.

**Answer:** `-k` skips certificate validation and **does not prove** public CA/hostname/chain validity. Check DNS, SNI, cert SAN/chain, expiry, and CA trust; omit `-k` during production acceptance testing.

### Question 5 — Is a Local Caddy Certificate Publicly Trusted?

Caddyfile only contains `localhost { ... }`, and `curl -k` over `8443` succeeds.

**Answer:** Caddy can generate certs from an internal CA; other hosts/browsers do not automatically trust that CA. This is a local lab, not a public ACME cert. To trust locally, distribute the root CA through proper channels; never expose the local CA private key publicly.

### Question 6 — Should an Admin Dashboard Be Public Once HTTPS Is Enabled?

`admin.example.com` has a valid certificate, but the admin page has no login.

**Answer:** No. TLS only protects the transport channel, not administrative authorization. Keep admin on a private network, using SSO/MFA/authorization and VPN/ZTNA/SSH per risk level.

### Question 7 — Which Port Should Caddy's Admin API Publish?

`localhost:2019` is Caddy's default admin API. Is `ports: ["2019:2019"]` needed to run the proxy in Docker?

**Answer:** No. A static Caddy reverse proxy only needs service DNS and a Caddyfile; Caddy's admin API holds high configuration privileges and must not be published. In the lab we use `admin off` and recreate after config edits.

### Question 8 — Why Is `127.0.0.1:18081:80` No Substitute for MFA?

**Answer:** Other processes on the host can still connect, and paths depend on Docker Engine/backend/networking. Loopback reduces external exposure, **not replacing authentication, authorization**, or auditing for real admins.

### Question 9 — Remote Docker Engine

A developer runs Docker CLI on a laptop while the daemon lives on a server. Where does `ports: ["127.0.0.1:18081:80"]` open the port?

**Answer:** On the **server running the Docker daemon**, not on the laptop. Use controlled SSH local forwarding or VPN to access it, rather than switching to `0.0.0.0`.

### Question 10 — Do Override Files "Overwrite" `ports`?

`compose.local.yaml` publishes `127.0.0.1:8443:443`, while `compose.public.yaml` publishes `443:443`. Combining both—will the local mapping definitely be removed?

**Answer:** No. `ports` merges via uniqueness rules; both mappings can coexist or conflict. Use **one** explicit mode and inspect `config` output before `up`.

### Question 11 — Losing the CA After `down -v`

After `down -v` cleanup, a new local cert triggers browser warnings again.

**Answer:** `down -v` can delete Caddy's `/data` named volume, wiping CA/cert material. In production, use `down`/recreate per procedure and back up volumes; never wipe cert storage to "fix TLS."

### Question 12 — Is Caddy 502 a Certificate Error?

Browsers complete TLS to `https://...` yet receive HTTP status 502.

**Answer:** The TLS handshake succeeded; 502 usually means the reverse proxy cannot reach the upstream or the backend is unhealthy. Inspect Caddy logs, Docker networks, `site:80`, process listeners, and readiness—do not start by deleting certificates.

### Question 13 — Incomplete IPv6

DNS `A` points to the right host, while `AAAA` points to an old IP.

**Answer:** IPv6 clients/CAs may hit the wrong endpoint. Fix or remove invalid `AAAA` records or configure IPv6 end-to-end; verify DNS externally and check firewalls.

### Question 14 — Admin and Proxy Sharing a Network

An operator attaches `proxy` to `ops_net` and adds an unauthenticated `/admin/*` route.

**Answer:** The proxy now has a path to the management service; if routed publicly, external users can reach admin. Separate networks/routes and enforce identity policies; never treat hard-to-guess URLs as security.

### Question 15 — Does Enabling `restart: unless-stopped` Provide HA?

Docker restarts the proxy container when its process crashes. Can the system be considered highly available?

**Answer:** No. The single Docker host, disk, network, and Docker daemon remain single points of failure. You need backups, off-host monitoring, disaster recovery, and multiple hosts/load balancing for true HA.

### Question 16 — CDN Forwarding Headers

The app receives wrong or spoofed `X-Forwarded-For` values through a CDN/LB in front of Caddy.

**Answer:** Define the list of **genuinely trusted** proxy CIDRs, configure `trusted_proxies`, and handle headers across every hop while blocking the CDN from passing untrusted client headers. Never trust all private networks by default.

### Question 17 — Does Local Admin UI Need a Route on Caddy?

In the lab, `admin_ui` is on `ops_net` while Caddy is only on `app_net`. For temporary operator access, must you add a Caddy route to `admin_ui:80`?

**Answer:** No. Use `compose.admin-local.yaml` to separately publish `127.0.0.1:18081` on the host (in the lab), or an SSH tunnel remotely. Never mix management traffic into the public proxy merely for convenience.

### Question 18 — Source Config Edited, Yet Caddy Behavior Unchanged

Caddyfile is bind-mounted read-only with `admin off`. A developer edits the host file, but requests still follow the old route.

**Answer:** Caddy runs with the previously loaded config; `admin off` prevents hot reloads via the admin API. Validate the new file and recreate the proxy with `up -d --force-recreate proxy` during an acceptable downtime window. Do not remove the cert named volume.

## 14. Checklist Before Deploying or Exposing Management Endpoints

| Question | Passing Criterion |
| --- | --- |
| **Correct Docker context and project?** | Verified actual host/daemon, name, `-f` file set, and effective config. |
| **Minimal public ports?** | Only reverse proxy has TCP 80/443 when qualified; backend/DB/cache/admin not public. |
| **DNS accurate?** | Real domain, A/AAAA, NAT, and firewall verified externally. |
| **Caddyfile valid?** | Hostname/site address, `site:80` route, no admin route, and `admin off`/private API. |
| **TLS proper?** | Trusted cert and valid hostname, proper redirects; never relying on `curl -k`. |
| **Cert storage persistent?** | `/data` writable, persistent named volume, backups/private keys protected. |
| **Backend ready?** | Healthchecks and real requests pass, not just `up -d` exit 0. |
| **Networks segmented?** | Proxy/site share `app_net`, admin isolated on `ops_net`, no unauthorized cross-routes/networks. |
| **Admin authenticated?** | App authn/authz, MFA/SSO/mTLS or VPN/ZTNA/bastion per policy. |
| **Remote access proper?** | Host loopback is on daemon host; authorized SSH tunnel/VPN, never open all interfaces. |
| **Secrets managed?** | Excluded from YAML/Caddyfile/logs/images; clear file permissions / secret manager. |
| **Images versioned?** | Pinned releases/digests, controlled registry sources and rollback artifacts. |
| **Logs and monitoring?** | Proxy/backend/host metrics, TLS renewal alerts, external availability checks. |
| **Backups and DR?** | Backups of certs/DB/app volumes, tested restores, known actual RPO/RTO. |
| **Changes reversible?** | Routes/TLS tested, scheduled window, owner, and downtime plan in place. |

### 14.1. Practical Summary

After completing the lab, you should be able to verify:

```text
Base:
  No published host ports

Local:
  https://localhost:8443/ -> Caddy TLS -> Nginx site
  admin_ui has NO host port

Local + admin override:
  http://127.0.0.1:18081/ -> fake admin UI
  Caddy still does not route to admin

Public (only after approval):
  https://<REAL_DOMAIN>/ -> Caddy public cert -> site:80
  admin_ui not public, no Caddy admin API host port
```

If any check fails, investigate via **Docker context → merged Compose config → ports/networks → proxy logs/TLS → backend logs/readiness** before opening additional host ports or deleting volumes. Strong TLS on a reverse proxy will never rescue an unintentionally exposed administrative path.

## 15. References

- [Caddy — Automatic HTTPS](https://caddyserver.com/docs/automatic-https) — local/internal CA, public ACME certificates, HTTP redirects, DNS, and ports.
- [Caddy — Reverse proxy quick-start](https://caddyserver.com/docs/quick-starts/reverse-proxy) — Caddyfile syntax and HTTPS front end.
- [Caddy — reverse_proxy directive](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy) — upstreams, HTTPS transport, forwarding headers/trusted proxies, and routing.
- [Caddy — Caddyfile global options](https://caddyserver.com/docs/caddyfile/options) — `admin off`, `trusted_proxies`, TLS/HTTP options.
- [Caddy — Administration API](https://caddyserver.com/docs/api) — default `localhost:2019` admin API and privilege scope.
- [Docker Official Image — Caddy](https://hub.docker.com/_/caddy) — image, `/data`/`/config` volumes, and Caddyfile.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/) — `ports`, `depends_on`, `restart`, `secrets`, `read_only`.
- [Docker Docs — Compose networks](https://docs.docker.com/reference/compose-file/networks/) — top-level networks and isolation.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — service DNS and internal container ports.
- [Docker Docs — Port publishing](https://docs.docker.com/engine/network/port-publishing/) — host bind IP, port exposure, and localhost caveats prior to Engine 28.0.0.
- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — overrides and `ports` merge risks.
- [Docker Docs — Compose profiles](https://docs.docker.com/compose/how-tos/profiles/) — profiles toggle services, not individual fields.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) — named volumes, persistent data, external volumes.
- [Docker Docs — Use secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/) — supplying secrets to containers instead of embedding in YAML.
- [Docker Docs — Control startup order](https://docs.docker.com/compose/how-tos/startup-order/) — service_started/healthy, limits of depends_on.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — inspecting merged models and interpolation.
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/) — container status and host port mappings.
- [Docker Docs — docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/) — checking published host ports.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — `down` semantics and `-v` volume deletion impact.
- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/) — protecting Docker API/socket from unauthorized access.
- [Let's Encrypt — Challenge types](https://letsencrypt.org/docs/challenge-types/) — HTTP-01, DNS-01, TLS-ALPN-01, and certificate issuance prerequisites.
