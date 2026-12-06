# Connecting to a Remote Daemon via Authenticated SSH or TLS

A DevOps team runs Docker Engine on a dedicated Linux server, while an administrator uses a laptop to inspect containers, images, networks, and volumes. Typing `docker ps` on the laptop shows only containers **on the Docker Engine the CLI currently points to**, not necessarily the production host. One team member wants "fast remote control" by having the Docker daemon listen on TCP with wide-open firewall rules; another uses SSH yet ignores host-key warnings. Both approaches can hand Docker administrative privileges to the wrong actor.

To manage Docker Engine remotely, operators typically choose **one of two authenticated transport paths**:

1. **SSH:** The Docker CLI connects to the remote machine over SSH, verifying the server via its **host key** and the user via SSH key/credentials; the SSH session forwards Docker Engine API traffic to the Docker socket on the host. In most cases, **no `dockerd` TCP port needs to be opened**.
2. **Mutual TLS (mTLS):** The Docker daemon actively exposes the Engine API over TCP with TLS; the client **verifies the server certificate** and the daemon **verifies the client certificate** signed by a trusted CA. Certificates, expiration, issuance authority, and firewalls must be tightly managed.

This lesson belongs to the **Docker Engine Operations** chapter of the Docker module covering Engine, images, containers, networks, volumes, Dockerfiles, BuildKit, Compose, resource controls, supply-chain security, and operational troubleshooting. The emphasis is **configuring and verifying authenticated remote daemon connections**, rather than merely getting `docker ps` to run.

**Objectives:** Understand the Docker client–daemon flow; know when to choose SSH vs. mTLS; configure `docker context` without mixing up hosts; recognize root-equivalent privileges when accessing the Docker API; operate Compose/builds/volumes against the right host; complete a safe read-only lab; and diagnose SSH/TLS errors without disabling authentication.

> **Security principle:** The Docker Engine API is a **highly privileged control plane**. An encrypted channel alone is not enough: you must authenticate both sides properly, restrict which users/apps may connect, manage keys/certificates, isolate the network, and verify target scope before any write operation.

## 1. Where Do the Docker Client and Daemon Actually Live?

### 1.1. Control Architecture

The Docker CLI is a **client**; `dockerd` is the **daemon** process handling the Engine API to create/remove containers, mount volumes, build/pull images, configure networks, and more. The Docker Compose plugin also uses the Docker Engine API to manage service stacks.

~~~mermaid
flowchart LR
    USER["Operator"] --> CLI["Laptop: docker CLI<br/>docker compose plugin"]
    CLI -->|"Local socket"| LOCAL["Local Docker Engine<br/>or Desktop VM/WSL"]
    CLI -->|"Authenticated SSH"| SSH["SSH daemon on remote host"]
    SSH --> SOCK["Docker Engine Unix socket"]
    CLI -->|"TCP + authenticated mTLS"| TLS["dockerd TCP listener<br/>management network only"]
    SOCK --> REMOTE["Docker Engine on remote host"]
    TLS --> REMOTE
    REMOTE --> C["Containers / images / networks / volumes"]
~~~

When the Docker CLI and daemon share the same Linux machine, the client usually connects via Unix socket:

~~~text
unix:///var/run/docker.sock
~~~

On Docker Desktop, the client connects to an Engine running inside a Linux VM or WSL via Desktop's integration layer. Thus **"Docker on my laptop" does not mean containers run directly on the Windows/macOS kernel**.

For remote machines, select the endpoint using a **Docker context**, `--host`/`-H` flag, or connection environment variables. When the endpoint changes, **the entire set of containers, images, networks, volumes, ports, and logs your commands act upon changes too**.

### 1.2. What Runs on the Client vs. What Runs on the Engine?

| Component | Primary execution location | Examples |
|---|---|---|
| Parsing `docker`/`docker compose` commands | Laptop/client | Selecting context, reading multiple Compose files, variable interpolation |
| Engine API | Target Docker daemon | `docker ps`, container creation, `inspect`, `logs` |
| Container processes | Daemon host/VM | Java application running inside a container |
| Image store | Daemon host/VM or associated image store | `docker images`, pulls, layers |
| Named volumes | Storage managed by target daemon | `docker volume ls`, database data |
| Bind mounts | Filesystem seen from the **daemon host** | `-v /srv/data:/data` |
| Published ports | Network interfaces of the **daemon host** | `-p 127.0.0.1:18080:8080` |
| Build context | Client/build frontend source transferred to builder per config | `docker build .`, Compose `build.context` |
| Build execution | Selected builder (local, remote, containerized...) | BuildKit/Buildx driver |

Running `docker --context remote-lab run ...` does not launch a container on your laptop simply because you typed it on your laptop.

### 1.3. Why Is This a Security Topic?

If an attacker controls a rootful Docker API without tight controls, they can launch containers with host mounts, read sensitive data, run privileged processes, or manipulate other resources. Access to the Docker daemon **is generally equivalent to very high administrative privileges on the host**.

That is why you must never expose an unauthenticated Docker TCP API to the Internet or treat client private keys as harmless config files.

## 2. Threat Model for Remote Engine Connections

Distinguish three control layers:

1. **Server authentication:** verify the client is talking to the **right host/daemon** (SSH host key or TLS server certificate).
2. **Client authentication:** the daemon accepts commands only from **authorized users/tools** (SSH user/key + socket permissions, or TLS client certificate).
3. **Authorization and scope limits:** control **which APIs** an authenticated identity may call, on which host, and when; plus firewalls, auditing, host isolation, and approval workflows.

~~~mermaid
flowchart TD
    USER["Docker CLI client"] --> AUTH1{"Right server?"}
    AUTH1 -->|"No"| STOP["STOP: suspected spoofing/MITM"]
    AUTH1 -->|"Yes"| AUTH2{"Client authenticated?"}
    AUTH2 -->|"No"| STOP
    AUTH2 -->|"Yes"| AUTHZ{"Authorized to access Engine?"}
    AUTHZ -->|"No"| STOP
    AUTHZ -->|"Yes"| API["Engine API: very high privileges"]
    API --> RUNTIME["Container / host resources"]
~~~

| Threat | Common mistake | Countermeasure |
|---|---|---|
| Eavesdropping / endpoint spoofing | Plaintext TCP, verification disabled | SSH with host key or mTLS with CA/SAN |
| Unauthorized access | Opening TCP API to all IPs, shared keys | Firewall/VPN and individual identities |
| Credential theft | Storing SSH private keys / client TLS keys in repos or CI logs | Secret stores, strict file permissions, rotation |
| Rogue server | Ignoring host-key warnings or accepting arbitrary certs | Verify fingerprints/chains out-of-band |
| Authenticated client with excessive privileges | Every client cert has full Docker privileges | Restrict cert issuance; add policy/authorization layer |
| Typing on production host by mistake | Relying on a switched default context | Pass explicit `--context`; preflight Engine name |
| Overwriting/deleting data | `compose down --volumes` on remote host | Runbooks, reviews, backups, two-person approval |
| Loss of audit trail | Shared SSH accounts, shared certs | Individual identities, auditing, credential TTLs |

**SSH/TLS protects the transport and authenticates endpoints**, yet **does not automatically restrict which Docker commands can run**. On a standard rootful Docker daemon, anyone able to reach the socket/API effectively holds root-equivalent host control.

## 3. Common Preflight: Which Hosts Are You Authorized to Manage?

Before establishing a connection, operators must be granted access on the **right environment**. Labs should use only training hosts or dedicated Engines—never real production for testing.

### 3.1. Prerequisites Checklist

- Official DNS name/IP and **hostname** of the target admin machine, not from unverified chat messages.
- Provisioned SSH user or client certificate issued through approved workflows.
- Confirmed **Docker daemon operational permissions**, not just Linux SSH login.
- Target Engine is properly maintained: patched, logged, backed up, network-isolated.
- Clear knowledge of whether the host is native Linux, Docker Desktop VM/WSL, or a dedicated remote builder.
- Policy-compliant network access via VPN/bastion/firewall.
- Clarity on which **read-only** commands are permitted; creating/deleting containers, volumes, or networks requires separate authorization.
- Never store keys/certs in Docker images, Compose files, Slack, public tickets, or source repositories.
- Escalation contact available if an SSH fingerprint or TLS certificate mismatches.

### 3.2. Start with Local Commands to Avoid Confusion

~~~bash
docker context ls
docker context show
docker version
~~~

`docker context ls` lists contexts saved **on the client**; `docker context show` reports the currently selected context. However, environment variables or CLI flags can override the effective endpoint, so on critical environments **specify `--context` explicitly and verify server output**.

Check Docker-controlling variables in Bash:

~~~bash
printf 'DOCKER_HOST=%s\n' "$DOCKER_HOST"
printf 'DOCKER_CONTEXT=%s\n' "$DOCKER_CONTEXT"
~~~

If these variables hold unexpected values, do not mix `-H` and `--context` by guesswork. Clean up your lab environment or specify contexts strictly per your organization's standards.

## 4. SSH: Tunneling the Docker Engine API Over an Authenticated Session

### 4.1. SSH Connection Flow

~~~mermaid
sequenceDiagram
    participant U as Docker CLI on laptop
    participant S as SSH server on remote
    participant D as Remote Docker CLI/daemon socket
    U->>S: Connect SSH, verify host key
    S-->>U: Host identity confirmed by client
    U->>S: Authenticate user via SSH key/credential
    S->>D: Forward Docker API via remote docker CLI
    D-->>S: Engine API response
    S-->>U: Response over encrypted SSH channel
~~~

In standard Docker CLI SSH setups, an endpoint like `ssh://user@host` uses SSH to tunnel the Docker API; the **remote host typically needs the Docker CLI installed**, and that user must have permission to access the Docker Engine socket. The Docker CLI may invoke mechanisms like `docker system dial-stdio` on the remote side.

Key advantage: **no extra TCP port needs to be opened on `dockerd`**. SSH runs on your organization's managed port and leverages existing key management, host-key verification, bastion/`ProxyJump`, MFA, and SSH policies.

### 4.2. SSH Does Not Grant Docker Permissions Automatically

A successful SSH login only proves the SSH identity is allowed to log in and run commands. For `docker ps` over SSH to work, the remote user must also access the Docker daemon, typically via Unix socket `/var/run/docker.sock`.

A user in the `docker` group on standard rootful Linux holds **extremely high privileges, nearly equivalent to host root**. **Never add every developer to the `docker` group just to "fix permission denied."** Grant access only to personnel/automation responsible for Engine administration with matching controls.

With Rootless Docker or restricted user namespaces, socket paths, ownership, and privilege scopes differ. Follow your organization's managed configuration rather than assuming a rootless socket sits at `/var/run/docker.sock`.

## 5. Setting Up SSH Identity and Host-Key Verification Properly

### 5.1. Use a Dedicated SSH Identity for Administrative Environments

For a lab host `docker-lab.example.net` and granted user `deploy`, generate a dedicated key:

~~~bash
# Create ONLY if the key path does NOT exist yet and access is authorized.
ssh-keygen -t ed25519 \
  -f "$HOME/.ssh/id_ed25519_docker_lab" \
  -C "docker-lab-management"
~~~

This is a **client-side sample command**, unnecessary if your organization issues SSH keys/certificates or uses SSO/bastions. Never overwrite existing keys; protect private keys with passphrases and proper secret/agent management.

The public key is provisioned for the **exact remote user** via approved IAM processes. Never use lesson examples as an excuse to edit `authorized_keys` or grant Docker access on unassigned hosts.

### 5.2. Verify Host Keys Out-of-Band

On the first SSH connection, the client asks whether to trust the host's fingerprint. Operators must verify the fingerprint through a trusted channel such as a CMDB, IT admin, or provisioning record—**never type `yes` blindly just because the IP looks familiar**.

If the client prints:

~~~text
WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!
~~~

**Stop and investigate.** The host may have been rebuilt, keys rotated legitimately, DNS changed, or a man-in-the-middle attack may be occurring. Never fix this with `StrictHostKeyChecking=no` or by wiping `known_hosts` and reconnecting unverified.

### 5.3. Create Clear SSH Aliases on the Client

**Suggested config example**, not a file to commit into a repository:

~~~sshconfig
Host docker-lab
    HostName docker-lab.example.net
    User deploy
    IdentityFile ~/.ssh/id_ed25519_docker_lab
    IdentitiesOnly yes
    StrictHostKeyChecking yes
    ForwardAgent no
~~~

`Host docker-lab` is the alias used by the Docker CLI. `IdentityFile` is the **private key path on the client**, not a file inside a container. Hostname and user are placeholders; substitute verified, authorized values.

Never enable SSH agent forwarding by default for Docker management hosts. If `ProxyJump` through a bastion is needed, configure it in organization-managed SSH config without disabling verification or spraying keys across hosts.

### 5.4. Verify SSH and Remote Docker Permissions

~~~bash
# Run only after being granted access on the lab host.
ssh -o BatchMode=yes docker-lab 'hostname'
ssh -o BatchMode=yes docker-lab 'command -v docker'
ssh -o BatchMode=yes docker-lab 'docker version'
~~~

These three commands create no containers. The third requires the remote Docker CLI and socket permissions. If SSH works yet `docker version` fails on permissions, that is a **Docker socket authorization** issue, not a host-key error.

Never automatically prepend `sudo` to all commands through a Docker context; use proper organizational access controls. Docker SSH endpoints expect to invoke the remote CLI directly as supported, not prompt for interactive `sudo` passwords on every API request.

## 6. Docker Context Over SSH: Preferred Approach for Multi-Host Operations

### 6.1. Create a Clearly Named Context

On the laptop running Docker CLI:

~~~bash
docker context create docker-lab-ssh \
  --description "Authorized Docker Engine training host over SSH" \
  --docker "host=ssh://docker-lab"
~~~

This saves the context on the **client**, referencing the `docker-lab` alias in SSH config. It **creates no containers**, changes no `dockerd` config, and opens no new TCP ports.

Without an alias:

~~~bash
# Syntax reference; do not create without host authorization.
docker context create example-remote \
  --docker "host=ssh://deploy@docker-lab.example.net"
~~~

If SSH uses a custom port, manage port details in `~/.ssh/config` so both Docker CLI and SSH commands behave consistently.

### 6.2. Verify the Right Remote Engine with Read-Only Commands

~~~bash
docker context ls
docker context inspect docker-lab-ssh

docker --context docker-lab-ssh version
docker --context docker-lab-ssh info \
  --format 'name={{.Name}} serverVersion={{.ServerVersion}}'
docker --context docker-lab-ssh ps
~~~

`docker context inspect` shows endpoint/context configuration; `docker --context ... info` confirms you **queried the server-side daemon**, and `ps` lists containers on that Engine.

Expected output shows the lab Engine name provided by your admin. If the name differs from expectations, **stop before running any state-changing command**.

### 6.3. Select Context Per Command Instead of Changing Defaults

~~~bash
docker --context docker-lab-ssh ps
docker --context default ps
~~~

These two commands can return **completely different** container sets. Passing `--context` explicitly prevents a terminal from unexpectedly mutating remote production later.

`docker context use docker-lab-ssh` changes the default client context; use it only when you understand the effect on all subsequent commands. In critical operational scripts, pass `--context` explicitly on every command and verify the target at the top of the pipeline.

### 6.4. Using an SSH Endpoint Without Creating a Context

~~~bash
docker -H ssh://docker-lab ps
~~~

This works as a one-off invocation if your Docker CLI supports SSH endpoints as expected. It is handy for quick checks yet easy to lose track of in scripts; across multiple environments, prefer clearly named, governed contexts.

**Never mix `-H` and `--context` in the same command.** Pick one approach and verify the target to avoid hitting the wrong endpoint.

## 7. Advanced SSH: Bastions, `ProxyJump`, and Key Governance

### 7.1. When the Remote Engine Has No Direct Public SSH

In many organizations, Docker hosts do not accept direct SSH from the Internet, only via a bastion/VPN. OpenSSH supports `ProxyJump`:

~~~sshconfig
Host docker-lab
    HostName docker-lab.internal.example.net
    User deploy
    Port 22
    ProxyJump ssh-bastion.example.net
    IdentityFile ~/.ssh/id_ed25519_docker_lab
    IdentitiesOnly yes
    StrictHostKeyChecking yes
    ForwardAgent no
~~~

With this setup, a Docker context with `host=ssh://docker-lab` uses the SSH-managed path directly. Verify **both the bastion and target host keys**, enforce permissions, and audit per policy. Some enterprise SSH/multiplexing methods require extra config; never disable security checks just to get a Docker context working.

### 7.2. Protecting Private Keys and Lifetimes

- Issue **individual** identities per person or automation; never share private keys.
- Use SSH agents/passphrases, short-lived certificates, or secret managers per policy.
- Never put private keys in Dockerfiles, image layers, app bind mounts, or Compose env vars.
- Never commit `~/.ssh` or keys to repos; beware of `COPY . .` in build contexts.
- On lost devices or staff offboarding, revoke remote access, disable accounts/keys, and review logs.
- When rotating SSH keys or host keys, update and verify fingerprints with control.
- Enable audit logging on bastions/hosts to attribute sessions rather than relying solely on container logs.

### 7.3. SSH `ControlMaster` and Connection Reuse

The Docker CLI can open multiple rapid SSH connections for API calls. SSH multiplexing/`ControlMaster` reduces latency in some environments, yet requires policies on control socket paths, file permissions, connection idle timeouts, locking, and account isolation.

Never enable unrestricted connection sharing on shared machines; an open SSH control socket can let other users hijack sessions. Performance is always secondary to host identity and access control.

## 8. Mutual TLS: A Different Model from SSH

### 8.1. Plain TLS vs. mTLS

**TLS** encrypts the channel and lets the client verify the server. **Mutual TLS (mTLS)** also requires the **server to verify the client certificate**. For the Docker Engine API, mTLS ensures both sides confirm they are communicating with trusted identities.

~~~mermaid
sequenceDiagram
    participant C as Docker CLI + client cert/key
    participant D as dockerd TCP + server cert/key
    participant CA as Trust anchors / CA
    C->>D: TLS ClientHello to host:2376
    D-->>C: Server certificate
    C->>CA: Verify CA, hostname/SAN, validity
    CA-->>C: Server identity valid or rejected
    D->>C: Request client certificate
    C-->>D: Client certificate + proof of private-key possession
    D->>CA: Verify certificate against CA/policy
    CA-->>D: Client identity valid or rejected
    C->>D: Docker Engine API over TLS
    D-->>C: API response
~~~

This diagram shows **security semantics**, not the exact message sequence of every TLS version. The private key is never "sent to the server"; the handshake proves possession without transmitting the private key.

### 8.2. Ports 2376 and 2375

- `2376` is the **conventional TCP port** for TLS-protected Docker daemon APIs.
- `2375` is commonly seen in **unencrypted TCP** examples and is dangerous if exposed remotely.
- **Port numbers alone do not make a connection secure:** a service on 2376 can still misconfigure TLS, and a service on another port can still enforce TLS.

**Never deploy a rootful Docker daemon listening on `tcp://0.0.0.0:2375` unprotected.** An unauthenticated public Engine API hands host control to anyone who can reach it.

### 8.3. When Is mTLS Appropriate?

mTLS fits when:

- An automation/CD runner connects to multiple Engines over a dedicated management network.
- Mature CA/certificate/rotation management and firewalls are already in place.
- A TCP endpoint protected by client identity is required.
- SSH is incompatible with the organization's supported architecture/agent model.
- Policy mandates TLS-layer mutual authentication.

SSH is usually simpler for teams already running SSH/VPN, especially since `dockerd` needs no extra TCP listener. **Do not pick mTLS just to avoid managing SSH keys:** mTLS trades SSH key management for CA, certificate issuance, private keys, expiry, and revocation management.

## 9. Issuing and Checking mTLS Certificates

### 9.1. Required Components

| Component | Where does it live? | Role |
|---|---|---|
| **CA certificate** | Client and/or daemon per trust direction | Verifies certificate chains/signatures |
| **CA private key** | Dedicated protected CA/HSM/secret store | **Signs** certificates; never placed on Docker hosts or laptops |
| **Server certificate** | Host running `dockerd` | Proves daemon identity; must match DNS/IP in SAN |
| **Server private key** | On daemon host, restricted permissions | Proves possession of server cert |
| **Client certificate** | Docker CLI client or CD runner | Proves client identity to daemon |
| **Client private key** | Authorized client only | High-privilege credential; strictly protected |

In a **role-separated CA** model, clients and daemons can trust different CAs for peer verification; not every cert has to come from one CA. Your PKI team must document exact chains and trust policies.

### 9.2. Server SAN Must Match the Client Endpoint

If Docker CLI connects to:

~~~text
tcp://docker-lab.example.net:2376
~~~

then the server certificate must include a matching `subjectAltName`, such as DNS name `docker-lab.example.net`. If connecting by IP, the SAN must include that IP per verifier rules.

Never work around `x509: certificate is valid for ... not ...` by dropping `--tlsverify` or setting `skip-tls-verify=true`. Fix DNS/SAN/certs or the endpoint to match the approved identity.

### 9.3. Client Certificate Issuance Rules

- Every automation/operator must have an **individual identity** that can be revoked and audited.
- Generate/store private keys in managed environments; avoid copying them into container runtimes.
- Set appropriate certificate profiles/EKUs for client authentication.
- Use short lifetimes with automated renewal before expiry.
- Never reuse test-environment client certificates against production unless explicitly permitted by policy.
- Never share CA private keys via email or bundle them inside Docker context backups.

**Important:** Docker Engine TLS client authentication **does not provide granular per-API-endpoint RBAC**. Any valid client cert trusted by the daemon can carry broad Docker API power; control cert issuance and add an authorization plugin/proxy if granular permissions are required.

### 9.4. Check Certificate Metadata Before Using

In a client environment holding **public certificate files** issued by PKI:

~~~bash
openssl x509 -in ./server-cert.pem \
  -noout -subject -issuer -dates -ext subjectAltName

openssl x509 -in ./client-cert.pem \
  -noout -subject -issuer -dates
~~~

These commands only read certificates and never transmit private keys. Verify **issuer, validity, hostname/SAN, and CA policy** through trusted sources. OpenSSL must support the relevant flags. Inspecting certificate metadata **does not replace** TLS handshakes and policy verification.

## 10. Daemon Side: Enabling Authenticated mTLS and Restricting Listeners

### 10.1. Configuring `dockerd` Is a Host-Level Change

Unlike creating a Docker context on a laptop, configuring `dockerd` can require OS admin rights, modifying systemd services, firewalls, certificate management, and restarting the daemon. Mistakes can **sever access to the host**, disrupt workloads, or expose the API.

**Do not apply these daemon changes directly in production.** They illustrate requirements and help prepare admin-approved runbooks.

### 10.2. Logical Config Example Binding to a Management Address

~~~json
{
  "hosts": [
    "unix:///var/run/docker.sock",
    "tcp://10.20.30.40:2376"
  ],
  "tlsverify": true,
  "tlscacert": "/etc/docker/pki/ca.pem",
  "tlscert": "/etc/docker/pki/server-cert.pem",
  "tlskey": "/etc/docker/pki/server-key.pem"
}
~~~

**This is a structural `daemon.json` example, not to be used verbatim.** `10.20.30.40` is an illustrative address; it must be an actual IP on the daemon host's management interface, firewalled to approved source IPs/segments.

On Linux hosts where **systemd** starts Docker, the existing unit may already pass `-H fd://` or other listen flags. Declaring `hosts` in `daemon.json` can **conflict with startup flags**, stopping Docker from booting. Administrators must inspect how the daemon launches, configure proper systemd overrides, and test before applying.

Never delete the local socket or edit units blindly: internal services, Docker Desktop, and host maintenance tools may rely on the existing endpoint.

### 10.3. Securing the Listener Beyond TLS

A hardened setup also requires:

- Binding only to the **management network**, never all interfaces by default.
- Firewall allowlists restricted to approved bastion, VPN, and CD runner IPs/CIDRs.
- Network segmentation, IDS/monitoring, and infrastructure connection limits.
- Protecting the server private key with strict owner/mode; keeping CA private keys off the host.
- Verifying TLS cert chains, SANs, EKUs, and expiry dates.
- Enforcing **client** authentication in mTLS; never use server-only TLS when client verification is intended.
- Host logging/auditing and key rotation/revocation procedures.
- Console/SSH recovery plans if daemon config breaks.

**Never assume a VPN alone replaces client authentication.** VPN/firewalls control network reachability, while mTLS controls identity; the two layers complement each other.

### 10.4. Never Disable Verification for a "Quick Test"

Settings to avoid on remote admin paths:

~~~text
tcp://0.0.0.0:2375              # Unprotected TCP API — DO NOT deploy
--tls=false                     # Never use to bypass cert errors
--tlsverify=false               # Never use to bypass hostname/CA mismatches
skip-tls-verify=true            # Never use in critical remote contexts
~~~

This is an **anti-pattern list**, not commands to run. If mTLS fails, **stop** and fix the certificate/CA/firewall properly rather than exposing a plaintext daemon.

## 11. Client Side: Creating an Authenticated mTLS Context

### 11.1. Create a Context with Endpoint and TLS Material

Suppose an admin provisioned three **client-side files** in a protected location:

~~~text
/private/docker-mtls/ca.pem
/private/docker-mtls/client-cert.pem
/private/docker-mtls/client-key.pem
~~~

Create the context:

~~~bash
# RUN ONLY with an authorized lab host, real certs, and real paths.
docker context create docker-lab-mtls \
  --description "Authorized lab Engine over mutually authenticated TLS" \
  --docker "host=tcp://docker-lab.example.net:2376,ca=/private/docker-mtls/ca.pem,cert=/private/docker-mtls/client-cert.pem,key=/private/docker-mtls/client-key.pem"
~~~

A Docker context stores endpoint info and references TLS material. **Treat the Docker CLI config directory and context exports as sensitive data**, since they can contain or reference client authentication material.

Avoid ambiguous relative key paths in CI. On Windows, key paths and PowerShell quoting differ from Bash; use organization-supplied paths and verify the tool accepts the format.

### 11.2. Read-Only Checks After Creation

~~~bash
docker context ls
docker context inspect docker-lab-mtls

docker --context docker-lab-mtls version
docker --context docker-lab-mtls info \
  --format 'name={{.Name}} serverVersion={{.ServerVersion}}'
docker --context docker-lab-mtls ps
~~~

**Read the Engine name and endpoint carefully** to confirm the right remote host before any write commands. In some setups, `docker context inspect` or context exports may contain sensitive metadata/material; never paste raw output into public logs or tickets.

### 11.3. Using TLS Environment Variables for One-Off Tasks

Some workflows use variables instead of contexts:

~~~bash
# Illustrative only: directory must contain ca.pem, cert.pem, and key.pem per CLI.
export DOCKER_HOST="tcp://docker-lab.example.net:2376"
export DOCKER_TLS_VERIFY="1"
export DOCKER_CERT_PATH="/private/docker-mtls"

docker version
~~~

In traditional config mode, Docker CLI expects `ca.pem`, `cert.pem`, and `key.pem` inside `DOCKER_CERT_PATH`. If provisioned filenames differ, pass explicit TLS flags or use a configured context.

**Watch out for lingering variables:** these `export`s affect subsequent Docker commands in the same shell. After a Bash lab test:

~~~bash
unset DOCKER_HOST DOCKER_TLS_VERIFY DOCKER_CERT_PATH
~~~

In PowerShell, environment variables use `$env:...` with their own cleanup rules. In CI, scope variables to the **specific job/step** so they never leak into other jobs.

### 11.4. Direct TLS Flags

~~~bash
# Read-only metadata PATTERN, only after valid client cert/key and CA are issued.
docker --tlsverify \
  --tlscacert=/private/docker-mtls/ca.pem \
  --tlscert=/private/docker-mtls/client-cert.pem \
  --tlskey=/private/docker-mtls/client-key.pem \
  -H tcp://docker-lab.example.net:2376 \
  version
~~~

`--tlsverify` enforces server verification per trust settings. **Server-side configuration** must also require and verify client certificates; enabling TLS on the client alone does not prove mTLS is enforced on the server.

### 11.5. Private Key File Permissions

Client private keys must sit in a secret store or a path with restricted permissions. On Unix environments where the user owns the key file, enforce permissions per organizational policy:

~~~bash
# Example on a Linux/macOS client if authorized to manage this file.
chmod 600 /private/docker-mtls/client-key.pem
~~~

Never run `chmod` on placeholder paths. On Windows, ACLs/DPAPI/secret storage follow different mechanics; Unix mode bits do not replace NTFS permissions.

## 12. Comparing SSH and mTLS to Choose the Right Architecture

| Criterion | SSH Docker context | TCP with mTLS |
|---|---|---|
| Transport channel | Encrypted SSH, authenticated user + host key | Encrypted TLS, server cert and client cert |
| Ports to open | SSH service per policy | `dockerd` TCP listener, usually 2376 |
| Docker socket | Remote user needs access to local Engine socket | Daemon validates client cert before API |
| Identity management | SSH users/keys/certs/SSO, bastion | PKI/CA, client/server certs, key rotation |
| Server verification | `known_hosts`, fingerprint/host CA | CA chain, SAN, certificate validity |
| Best fit | Manual admin, teams with existing SSH/VPN | Multi-host automation/CD with mature PKI and network policy |
| Docker API authorization | No built-in fine-grained RBAC | No built-in fine-grained RBAC |
| Common risks | Host-key bypass, overly broad `docker` group, shared keys | CA/key leaks, SAN mismatch, open TCP listener |
| Network protection | Firewall/VPN/bastion, SSH restrictions | Firewall/VPN, management IP bind, and client auth |
| Rotating/revoking credentials | Revoke SSH key/user/cert | Revoke/rotate trust-policy client cert/CA |
| Compose operations | Uses right context on client | Uses right context on client |

**Guiding recommendation:** for a handful of Linux admin hosts in teams with secure SSH, **prefer SSH contexts** because no Docker TCP API needs to be opened. For multi-host automation requiring PKI/trust policies, **mTLS fits well** if you have solid cert and firewall operations. Base the choice on real architecture, never "which takes fewer commands."

## 13. Why Is Daemon Access Usually Equivalent to Root Access?

### 13.1. The `docker` Group and Unix Socket

On rootful Linux Docker Engine, the daemon normally runs with high privileges managing host containers and mounts. A user with Docker socket access can launch containers configured to bypass many restrictions of an ordinary shell account.

Therefore:

- **The `docker` group is not a harmless "viewer" group.**
- Grant socket access only to trusted admins and automation.
- Never mount `/var/run/docker.sock` into web apps/containers unnecessarily.
- Never expose a remote Docker daemon as a shared public service to all developers over the Internet.
- Even a valid TLS client cert carries high power on a rootful daemon; **mTLS is authentication only, not granular authorization policy**.

### 13.2. What If You Need Separate Read vs. Write Access?

The Docker Engine API offers many privileged operations. If your organization needs:

- Group A to view status only.
- Group B to deploy only one service.
- Group C to administer the whole host.

handing the same Docker socket or CA client cert to every group **does not create RBAC**. Design a constrained control layer: supported authorization plugins, tightly controlled API proxies, CI/CD deployment services, or orchestration platforms with built-in RBAC.

Never rely on a client-side wrapper script to prevent users from calling the Docker API directly if they still hold raw socket/cert access.

### 13.3. Rootless Docker and Risk-Reduction Scope

Rootless Docker reduces daemon privileges on the host compared to rootful mode, yet:

- The user/daemon still controls all resources owned by that account.
- Certain network/storage/runtime features have different constraints.
- Socket endpoints, login/service lifecycles, and remote SSH patterns can differ.
- Rootless does not make it safe to expose a public Docker API.

Read the matching version's rootless documentation and deploy under approved security policies.

## 14. Docker Compose Over a Remote Context: Differences That Cause Incidents

### 14.1. Docker Compose Uses the Selected Engine

~~~bash
# Read-only; creates no containers.
docker --context docker-lab-ssh compose ps
docker --context docker-lab-ssh compose config
~~~

`docker compose config` resolves much of the model **on the client** (Compose files, env vars, merges); `compose ps` queries the daemon to inspect containers in the selected context.

When deploying, Compose creates containers/volumes/networks **on the remote Docker Engine**, not on the CLI machine. Client-side env interpolation sources may differ from environment variables on the remote host.

### 14.2. Bind Mounts Belong to the **Daemon Host's** Filesystem

Compose example:

~~~yaml
services:
  api:
    image: approved-api-image:version
    volumes:
      - type: bind
        source: /srv/api/config
        target: /run/config
        read_only: true
~~~

`/srv/api/config` must exist with appropriate permissions **on the host running the Docker daemon**, not necessarily on your laptop. Creating this folder only on your laptop will not make it visible to the remote Engine.

Relative bind paths in Compose have limitations/different interpretations when the runtime is remote; avoid relying on `./config` for remote targets without verifying supported behavior. Provision remote paths through managed infrastructure, use named volumes/configs/secrets per platform, and inspect `docker inspect .Mounts`.

**Never mount `/:/host` to work around path errors**; that exposes the entire host filesystem.

### 14.3. Port Publishing Happens on the Remote Host

~~~yaml
services:
  api:
    image: approved-api-image:version
    ports:
      - "127.0.0.1:18080:8080"
~~~

`127.0.0.1` in port publishing is the **daemon host's loopback**, not your laptop's loopback. Therefore:

~~~bash
curl http://127.0.0.1:18080/
~~~

on your laptop **will not reach the remote API**. If SSH port forwarding is authorized, create a dedicated tunnel from your laptop:

~~~bash
# Use only when authorized to access the remote lab app.
ssh -N -L 18080:127.0.0.1:18080 docker-lab
~~~

This keeps an SSH tunnel forwarding local `127.0.0.1:18080` to `127.0.0.1:18080` on the remote SSH host. Ensure the local port is free; if the SSH bastion/host differs from the Docker Engine host, configure routing/tunnels to match your topology.

Never switch to `0.0.0.0:18080` in production just so your laptop can reach it; design firewalls, ingress, and application TLS properly.

### 14.4. Image Store and Build Context Differ from Bind Mounts

- `docker --context docker-lab-ssh images` lists the **remote** image store, not laptop images.
- `docker build .` or Compose `build.context` sends the **build context from the client** to the selected builder/Engine; the builder may live elsewhere depending on Buildx driver.
- `.dockerignore` remains essential to avoid shipping secrets and junk files from the client.
- BuildKit `RUN --mount=type=secret` and runtime secrets must be scoped to the builder/Engine; never bake tokens into layers.
- Images built locally on the laptop **do not appear** on the remote Engine just by sharing a tag; push/pull approved artifacts via a registry or build on an appropriate builder.
- Runtime bind mounts **must always be interpreted on the daemon host's filesystem**, not where the build context originated.

### 14.5. Paths and Data to Review Before Deploying

| Input | From which machine? | Control point |
|---|---|---|
| `compose.yaml` | Client invoking Compose | `-f` files, env interpolation, project name |
| `Dockerfile`/build context | Client/build frontend per config | `.dockerignore`, secret mounts, source integrity |
| Bind mount `/srv/data` | Remote daemon host | Host path, UID/GID, SELinux/AppArmor, backups |
| Named volume | Remote Engine storage | Production data; do not delete during cleanup |
| `ports` | Remote host | Firewall/ingress and address binding |
| Container logs | Remote Engine logging driver | Retention, permissions, log backend |
| Client SSH/TLS keys | Laptop/CD runner | Secret store, rotation, never inside images |
| Runtime secrets | App deployment mechanism | Do not confuse client auth keys with app secrets |

## 15. Docker Context, `DOCKER_HOST`, and Dangerous Commands on the Wrong Engine

### 15.1. Confirm the Endpoint Before Every State-Changing Action

A helpful habit:

~~~bash
docker context ls

docker --context docker-lab-ssh info \
  --format 'engine={{.Name}} operatingSystem={{.OperatingSystem}}'
docker --context docker-lab-ssh ps
docker --context docker-lab-ssh volume ls
~~~

`volume ls` only lists volumes without deleting data. Still, output may contain internal workload names; never post logs publicly.

If the Engine identity mismatches your environment record, **stop**. Never proceed assuming "production is probably the same."

### 15.2. Be Careful When Switching the Default Context

~~~bash
# Changes client default; use only when intended:
docker context use docker-lab-ssh
~~~

From then on, commands omitting `--context` hit the remote host. This is a classic source of incidents when operators habitually type `docker rm` or `docker compose down` thinking they are targeting local.

To reduce risk:

- Name contexts with clear environment/owner identifiers; avoid vague names like `remote1` or `test`.
- Write `docker --context TARGET ...` in runbooks and pipelines.
- Never leave a production context set as default on a machine used for casual experimentation.
- Never import someone else's exported context containing credentials.
- Require extra confirmation and authorization for destructive commands like deleting volumes/images.

### 15.3. Docker Context and Environment Precedence

Ways to configure the Docker CLI endpoint include:

~~~text
docker --context NAME ...
docker -H ENDPOINT ...
DOCKER_CONTEXT=NAME
DOCKER_HOST=ENDPOINT
client-stored default context
~~~

Which takes effect depends on CLI flags and precedence rules. `DOCKER_CONTEXT` can override `DOCKER_HOST` per Docker CLI rules; `--context` is explicit for that invocation. **Never set multiple sources simultaneously expecting Docker to guess your intent.**

In CI, pick **one** endpoint and print the **non-sensitive** Engine name before running any host-modifying commands.

### 15.4. Never Use Cleanup Commands to Test Connectivity

Commands like:

~~~text
docker system prune -a --volumes
docker volume rm ...
docker compose down --volumes
docker container rm -f ...
~~~

mutate data/workloads **on the selected Engine**. They are not connectivity checks and must never be used to test SSH/TLS. Initial probes should always be `version`, `info`, and `ps`.

## 16. Lab A — Read-Only SSH Connection to a Lab Engine

**Objective:** Execute read-only operations over an SSH context and verify the real endpoint. This lab creates no images, containers, or volumes and changes no firewall/daemon configs.

**Prerequisites:** Your organization provides lab host `docker-lab.example.net`, user `deploy` is authorized to access the daemon, host-key fingerprint is verified, Docker CLI/SSH are on the client, and Docker CLI is on the remote host. **If no lab host exists, study the syntax only; never point commands at a random public host.**

### 16.1. Verify Host Over SSH

~~~bash
ssh -o BatchMode=yes docker-lab 'hostname'
ssh -o BatchMode=yes docker-lab 'docker version'
~~~

`BatchMode=yes` fails immediately if interactive passwords/passphrases are required and missing from the agent. If your system uses interactive SSO/MFA, follow admin-provided methods; **never disable authentication just to make a script run**.

### 16.2. Create the Context

~~~bash
docker context create docker-lab-ssh \
  --docker "host=ssh://docker-lab"
docker context inspect docker-lab-ssh
~~~

If a context with the same name exists, **do not overwrite it** without checking where it points. Pick a separate lab name if needed. Never delete others' contexts.

### 16.3. Query the Endpoint from the Client

~~~bash
docker --context docker-lab-ssh version
docker --context docker-lab-ssh info \
  --format 'name={{.Name}}'
docker --context docker-lab-ssh ps --format \
  'table {{.Names}}\t{{.Image}}\t{{.Status}}'
docker --context docker-lab-ssh network ls
~~~

**Expected meaning:** the CLI returns the Docker server version/name and objects belonging to the remote lab. An empty `ps` list is normal if the remote Engine has no containers yet; no need to create containers just to prove connectivity.

### 16.4. Compare Local and Remote

~~~bash
docker --context default info --format 'local-name={{.Name}}'
docker --context docker-lab-ssh info --format 'remote-name={{.Name}}'
~~~

If the local Docker Engine is stopped, the first command may error; that does not break remote SSH connectivity. Compare Engine names **against CMDB/host records**, not just container counts.

### 16.5. Clean Up Client Config (If Created Only for Lab)

~~~bash
# Delete only the lab context you created once no longer needed.
docker context rm docker-lab-ssh
~~~

Removing a Docker context on the client **does not delete containers/volumes/networks on the remote Engine**. Never confuse `context rm` with `docker system prune`.

## 17. Lab B — Practicing mTLS Without Touching a Production Daemon

**Objective:** Understand certificate verification, create a client context when an admin has configured a lab server, and run read-only commands. Never open a TCP listener on production, and never generate demo CAs/keys granting full rootful daemon access.

### 17.1. Inputs Provided by the Lab Environment

~~~text
Remote Engine DNS:   docker-lab.example.net
Remote API endpoint: tcp://docker-lab.example.net:2376
CA certificate:      managed client path
Client cert:         managed client path
Client private key:  protected path, never print contents
Server TLS SAN:      includes DNS docker-lab.example.net
Firewall:            only management subnet permitted
Daemon:              tlsverify and client-cert validation confirmed by admin
~~~

If any prerequisite is missing, **stop at theoretical review**. Never substitute an unauthenticated server.

### 17.2. Inspect Certificate Metadata

~~~bash
openssl x509 -in /private/docker-mtls/ca.pem \
  -noout -subject -issuer -dates

openssl x509 -in /private/docker-mtls/client-cert.pem \
  -noout -subject -issuer -dates
~~~

Use real paths once certs exist. If a cert is expired or has an unknown issuer, do not create a context until PKI verifies it.

### 17.3. Create mTLS Context and Read-Only Queries

~~~bash
docker context create docker-lab-mtls \
  --docker "host=tcp://docker-lab.example.net:2376,ca=/private/docker-mtls/ca.pem,cert=/private/docker-mtls/client-cert.pem,key=/private/docker-mtls/client-key.pem"

docker --context docker-lab-mtls version
docker --context docker-lab-mtls info \
  --format 'name={{.Name}}'
docker --context docker-lab-mtls ps
~~~

**Expected:** TLS handshake succeeds and the server authenticates the client, returning server version/name. This proves **connectivity and API access**, not that the entire host is hardened.

### 17.4. Clean Up Lab Context

~~~bash
# Delete only the test context you created when no longer needed.
docker context rm docker-lab-mtls
~~~

Deleting a local context **does not replace** revoking exposed certificates or keys. Revocation follows PKI/CA and daemon trust mechanisms.

## 18. Lab C — Negative Diagnostics Without Weakening Security

The following scenarios are **simulated failures** to practice triage. Never alter production firewalls/certs/`known_hosts`, and never disable authentication to force a command to succeed.

### 18.1. Simulated Error Messages

| Hypothetical error | Check first | What NOT to do |
|---|---|---|
| `Permission denied (publickey)` | SSH user/key/agent, Bastion IAM, admin-managed `authorized_keys` | Use an unowned shared key |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | Fingerprint via trusted channel, check DNS/host rebuild | `StrictHostKeyChecking=no` |
| `docker: command not found` on remote | Remote Docker CLI PATH/install | Copy random binary from unverified URL |
| `permission denied /var/run/docker.sock` | Unix socket ACL/user authz policy | Add everyone to `docker` group |
| `connect: connection refused` on TLS port | Listener, firewall, bound IP, service status | Open 2375 plaintext |
| `x509: certificate signed by unknown authority` | Exact CA chain/trust store | Drop `--tlsverify` |
| `x509: certificate is valid for X, not Y` | DNS and server SAN | Disable hostname verification |
| `certificate has expired` | CA/PKI rotation/system clock | Set host clock backward to bypass expiry |
| TLS handshake/client cert rejected | Client cert/key/EKU/issuer and daemon `tlsverify` | Allow unauthenticated clients without certs |
| `docker compose ps` empty | Context/project name/service labels | Assume "containers vanished" and delete networks |
| `bind source path does not exist` | **Remote** host filesystem | Mount host root or randomly create prod paths |
| Published port unreachable from laptop | Port belongs to remote host/loopback/firewall | Switch to `0.0.0.0` without review |

### 18.2. SSH Connection Investigation Sequence

1. Check hostname/alias and DNS resolution.
2. Verify SSH host-key fingerprint; never skip warnings.
3. Verify authorized user/key/agent/MFA/`ProxyJump`.
4. Verify remote Docker CLI exists and `docker version` runs over SSH.
5. Verify the user actually has Engine socket permissions, beyond SSH login.
6. Check Docker context endpoint and Engine server name.
7. Check client/remote Docker CLI versions on protocol/API errors.
8. Save log/process evidence **without private keys**.

### 18.3. mTLS Connection Investigation Sequence

1. Verify DNS/IP/firewall/VPN and listener on the **right management interface/port**.
2. Verify daemon enforces `tlsverify` and client authentication.
3. Verify server cert chain and SAN matching the hostname.
4. Verify client cert/key pair matches and issuer/EKU/expiry are valid.
5. Verify CA trust in the right direction; never trust a cert blindly copied from an unverified server.
6. Verify system clocks and PKI CRL/revocation/trust policies as supported.
7. Verify context holds the right endpoint/cert paths, private key permissions, and no conflicting `DOCKER_*` env vars.
8. If handshake succeeds yet API rejects, inspect daemon authorization plugins/permissions.
9. Never fix with plaintext, `skip-tls-verify`, or wildcard full-privilege certs.

### 18.4. Commonly Misdiagnosed Issue: TLS Connects Yet Shows No Images

If `docker --context remote-mtls images` returns a different list than your laptop, the connection is likely **working properly** and the **remote Engine simply has its own image store**. Pull approved artifacts from the registry or build/push/load per workflow; never alter TLS over missing images.

## 19. Logging, Auditing, Key Rotation, and Access Monitoring

### 19.1. What to Monitor?

For SSH connections:

- SSH login successes/failures by user/host/bastion.
- Host-key change events with documented reasons.
- Users/keys authorized to manage Docker Engine.
- Access reviews during team transfers or offboarding.
- Signs of scripts creating containers/volumes outside change windows.

For mTLS:

- Expiring certificates, issuer/subject/SAN, and identity inventory.
- Client cert issuance/revocation/CA changes.
- TLS handshake/API access failures in available logs.
- Network connections to the management TCP listener.
- Context exports or secret distributions risking client key exposure.
- Deployment system policy enforcement and audit trails.

**Never rely on application container `docker logs` as a complete audit log for the Docker daemon API.** Maintain logging/auditing across hosts, bastions, CI/CD, proxy/authz layers, and enterprise platforms.

### 19.2. Key/Cert Rotation Can Be Disruptive

A controlled rotation should:

1. Identify identities, hosts, and users/systems relying on the old credential.
2. Issue the new identity per policy and test in a lab environment.
3. Update trust stores/cert distributions without breaking admin access.
4. Migrate clients/bastions/CD runners to the new credential.
5. Verify Docker server identity, health, and API permissions.
6. Revoke the old credential and hunt down unmanaged copies.
7. Update inventory/audit trails and configure new expiry alerts.

In mTLS, **revoking a cert** is rarely just "deleting a file on a laptop": effective revocation depends on daemon CA/trust verification and trust/CRL/rotation mechanisms. Follow a clear runbook, which may require reloading/restarting the daemon depending on configuration. Never promise a certificate loses access the instant a local context is deleted.

### 19.3. Protect Docker Context Exports and CI Artifacts

A Docker context export or backup of `~/.docker` can contain endpoints and TLS material. Treat them as **sensitive configuration**; never publish to public artifact stores. In CI, use secret managers/credential injection rather than baking client private keys into images, repos, or logs.

Likewise, a CD runner's SSH identity should never be reused across every host. Scope per environment, rotate, and audit.

## 20. Responding When Remote Docker API Exposure Is Suspected

An attack on the Docker Engine control plane can impact **all containers, images, volumes, secrets, and networks**. Warning signs:

- Docker TCP listener unexpectedly exposed on an unintended interface.
- Exposed SSH keys/TLS client certs or logins from unfamiliar sources.
- Unexpected new containers, strange host mounts, mining processes, or abnormal egress.
- Images/tags modified outside pipelines, or privileged containers appearing.
- Volumes or Docker sockets accessed outside approved workflows.
- Daemon/access logs showing commands outside change windows.

### 20.1. Controlled Incident Sequence

1. **Identify and isolate access sources**, e.g., disable keys/certs and tighten management ACLs per emergency procedures.
2. **Preserve trusted admin access** for investigation; never lock yourself out of all SSH/TLS before out-of-band recovery is ready.
3. **Preserve evidence:** Docker metadata, host logs, bastion logs, CI/registry audits, network telemetry.
4. **Assess blast radius** across host filesystems, container secrets, volumes, registry credentials, and co-located workloads.
5. **Rotate potentially exposed credentials**, not just one app's password.
6. **Rebuild/restore the Engine/host** from trusted baselines and artifacts if compromise is confirmed, rather than merely deleting one suspicious container.
7. **Verify post-recovery:** endpoints bound only to right networks, valid SSH host keys/TLS certs, zero unauthorized clients.
8. **Review security policies** and identity onboarding/offboarding procedures.

Never run `docker system prune -a --volumes` as a first response; it can destroy data and forensic evidence. Never assume deleting a context on your laptop closes an exposed Docker API on the server.

## 21. Pre-Enablement Checklist for Remote Docker Engine Access

### 21.1. For SSH

- [ ] Endpoint/host DNS and host-key fingerprint verified out-of-band.
- [ ] Individual SSH user/key issued, with passphrase/agent/MFA where applicable.
- [ ] No `StrictHostKeyChecking=no` or unnecessary `ForwardAgent yes`.
- [ ] Remote Docker CLI, Engine socket permissions, and Docker version verified.
- [ ] `docker` group/socket access treated as high privilege and formally approved.
- [ ] SSH reachable only via management network/VPN/bastion with auditing.
- [ ] Docker contexts clearly named without mixing lab/staging/production.

### 21.2. For mTLS

- [ ] `dockerd` listener bound only to management interface with accurate firewall allowlists.
- [ ] Both TLS **and client certificate verification** enabled on the server.
- [ ] Server cert SAN matches the DNS/IP used by clients.
- [ ] CA/trust anchors distributed over authenticated channels.
- [ ] Client certs carry individual identities, proper EKU/expiry, and scoped permissions.
- [ ] Server/client private keys protected; CA private key kept off application hosts.
- [ ] No public plaintext TCP Docker API; no skip-verify flags.
- [ ] Rotation/revocation and recovery workflows exist if daemon config fails.
- [ ] If RBAC is required, an authorization layer supplements mTLS.

### 21.3. Before Any State-Changing Command

- [ ] Verified active context and `docker info .Name` of the right host.
- [ ] Confirmed which host owns the Buildx builder, image store, volumes, and bind sources.
- [ ] Checked exact Compose files, project name, profiles, and runtime env.
- [ ] Approved published ports/network scope; local ports not confused with remote.
- [ ] Never passed SSH/TLS secrets into container runtimes or committed to source/logs.
- [ ] Volume/data protection and rollback plans verified.
- [ ] Destructive commands have approval/audit and narrow single-service/project scope.
- [ ] Emergency contact and out-of-band recovery path available if connection drops.

## 22. Synthesis Exercise and Self-Assessment

**Scenario:** A team deploys a Java API and PostgreSQL with Docker Compose on a remote Docker Engine. An operator uses a Windows laptop with Docker Desktop. The Linux Engine has an internal SSH endpoint via a bastion; another CD team wants mTLS. The stack uses a named database volume, a host config bind mount `/srv/api/config`, and a digest-pinned Java image. During deployment, a developer sees `docker compose ps` empty even though production dashboards show running containers, and `curl localhost:18080` on the laptop fails to reach the API. Someone proposes opening `0.0.0.0:2375` as a "quick connectivity fix." Another wants to disable TLS verification due to a hostname mismatch error.

### 22.1. Practical Tasks

| Step | Evidence to produce | Question |
|---|---|---|
| 1 | Diagram Docker CLI → SSH/mTLS → daemon → containers/volumes | Why does the laptop lack the same container/image store? |
| 2 | Check `docker context ls`, `--context`, `DOCKER_HOST` | Why might `compose ps` query the wrong Engine/project? |
| 3 | Verify SSH host fingerprint | Why never disable `StrictHostKeyChecking`? |
| 4 | Check remote user and socket permissions | Does SSH login automatically grant Docker control? |
| 5 | Create lab SSH context and test `version/info/ps` | Which commands are read-only? |
| 6 | Design CA/server SAN/client cert for mTLS | Why does port 2376 not guarantee TLS by itself? |
| 7 | Inspect cert and spot SAN mismatch | What safe fix replaces skip-verify? |
| 8 | Analyze `/srv/api/config` and named volume | Which host owns those paths/data? |
| 9 | Analyze `127.0.0.1:18080:8080` on remote | Why can't the laptop hit it via `localhost` directly? |
| 10 | Examine remote images and Buildx builders | Why doesn't a local build appear in the remote Engine? |
| 11 | Draft policy for SSH users / TLS client certs | Why do Docker sockets/mTLS lack built-in RBAC? |
| 12 | Write rotation/incident runbook | What must be revoked if a client private key leaks? |
| 13 | Rebut the TCP 2375 plaintext proposal | What are the host/volume/secret risks? |
| 14 | Build pre-deploy/rollback checklist | How to prevent `compose down --volumes` hitting production? |

### 22.2. Self-Check Questions

- **Does the Docker CLI always act on the laptop's Docker Engine?** No; it depends on the active context/host endpoint.
- **Does `ssh://user@host` require `dockerd` to open TCP port 2376?** Usually no; SSH forwards the API to the Engine socket.
- **Is a successful SSH login enough to control the Engine?** No; the remote user still needs socket/daemon permissions.
- **What is the risk of `docker` group access on rootful Linux?** Usually near-equivalent to host root privileges.
- **Why verify the SSH host key?** Prevents connecting to the wrong server or MITM attacks.
- **Is disabling `StrictHostKeyChecking` the right fix for a host-key warning?** No; verify the fingerprint and why the key changed.
- **How do TLS and mTLS differ?** mTLS authenticates both server and client via certificates.
- **Does port 2376 automatically guarantee an encrypted, authenticated endpoint?** No; `tlsverify`, certificates, and firewalls must be properly configured.
- **Is `tcp://0.0.0.0:2375` acceptable for managing Docker over the Internet?** No; plaintext/unauthenticated Docker APIs are a critical vulnerability.
- **Is a valid client cert automatically restricted to `docker ps` only?** No; an additional authorization layer/policy is needed.
- **What should you do when the server cert SAN mismatches DNS?** Fix the certificate/endpoint and verify per policy; never disable verification.
- **Does `docker context create` launch a remote Docker daemon?** No; it only saves endpoint config on the client.
- **Can `docker --context remote ps` differ from `docker ps`?** Yes, because they query different Engines.
- **Does bind mount `/srv/api/config` belong to the laptop or daemon host?** The filesystem seen by the daemon host.
- **Is published port `127.0.0.1` on remote the laptop's `localhost`?** No.
- **Is build context `.` the same as runtime bind mount `.`?** No; build context is sent to the builder, while bind mounts source from the daemon host.
- **Does `docker compose config` verify certs, publishers, or image signatures?** No; it primarily resolves the Compose model.
- **Does deleting a Docker context delete production volumes?** No; deleting client config leaves Engine resources untouched.
- **If a client TLS key leaks, is deleting it from your laptop enough?** No; revoke/rotate trust and credentials per PKI/daemon policy.
- **What is the ultimate goal when operating remote Engines?** Connect to the **right daemon**, authenticate **both sides**, restrict **authorized users and networks**, govern **identities/audits/rollbacks**, and never expose a privileged API.

**Conclusion:** **Remote Docker daemon connections must authenticate and protect both the control channel and peer identities.** With SSH, rely on host-key verification, authorized users/keys, and explicit Docker contexts without opening a Docker TCP API. With mTLS, the daemon must verify client certs, the client must verify server CA/SAN, and the listener must be locked down by firewalls/VPNs. Both paths still grant vast Docker API power: enforce IAM, key management, auditing, scoped commands, and Engine verification before touching containers, images, networks, or volumes. For Compose, always remember that **bind mounts and published ports live on the remote host**, not on the laptop typing the commands.

## Official References

- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): connecting to Docker Engine via SSH or TLS and protecting the socket.
- [Docker Docs — Configure remote access for Docker daemon](https://docs.docker.com/engine/daemon/remote-access/): configuring Engine listeners and systemd/`daemon.json` caveats.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): creating, listing, selecting, and inspecting contexts.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): daemon attack surface, sockets, and security boundaries.
- [Docker Docs — Docker daemon authorization](https://docs.docker.com/engine/security/authorization/): authorization mechanisms beyond connection authentication.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): non-root daemons/containers and related limitations.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): bind sources existing on the daemon host and remote caveats.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service networking and port publishing.
- [OpenSSH manual — ssh_config](https://man.openbsd.org/ssh_config): host-key verification, identities, `ProxyJump`, and agent forwarding.
- [Docker Docs — Buildx builders](https://docs.docker.com/build/builders/): where builders execute and their relationship with Docker Engine.

Flag names, socket locations, systemd mechanics, and TLS/SSH capabilities vary by Docker Engine/CLI version, platform, and organizational policy. In real deployments, **verify versions, endpoints, DNS/SAN, socket permissions, certificate management, and firewalls against documentation matching your target environment**. Never trade away host identity or client verification just to make a Docker command pass.
