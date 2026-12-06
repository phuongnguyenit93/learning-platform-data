# Preparing the Environment and Working with the Container Engine

## Connecting to a Remote Engine over SSH or TLS and Securing the Daemon API

Container engines typically expose an API for clients to create, run, stop, and manage containers. On the same host, clients can connect to the daemon's Unix socket. When managing an engine on another server, the client must go through an authenticated and protected communication channel. Two common approaches are tunneling the API over SSH or enabling TLS with mutual certificate authentication between client and daemon.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. Connecting to a remote engine is part of that workflow: it allows interacting with deployment servers without opening an interactive login session for every container management command. Because the daemon has authority to control processes and resources on the host, protecting the API access path is a critical security requirement.

### 1. Understanding the Path of a Request to the Daemon

A container engine typically consists of a client, a daemon, and a runtime. The client sends requests through the API; the daemon validates requests, manages images, networks, volumes, and container lifecycles, and invokes a lower-level runtime to create container processes. In Docker Engine, the `docker` client normally communicates with the `dockerd` daemon via a local Unix socket, such as `/var/run/docker.sock` on Linux.

When connecting remotely, the API remains the daemon's API. SSH or TLS protects the transport channel and authenticates the peer. They do not alter the privileges that a valid request can exercise on the daemon.

```mermaid
flowchart LR
    C[Docker CLI or management tool] --> T{Connection channel}
    T -->|SSH| S[SSH server on host]
    T -->|TLS mutual authentication| A[TCP API with TLS]
    S --> U[Daemon Unix socket]
    A --> D[Docker daemon]
    U --> D
    D --> R[Container runtime]
    R --> P[Container process]
```

Three scopes can be distinguished:

- **Transport channel:** SSH or TLS protects data in transit and authenticates peers via their respective mechanisms.
- **Daemon access:** the SSH account, Unix socket permissions, or client certificate determines who can send requests to the API.
- **Request privileges:** the daemon and any additional authorization mechanisms determine which operations are permitted. For a daemon running as root, API control typically equates to very high administrative privilege on the host.

### 2. Why Must the Daemon API Be Strictly Protected?

The daemon API does more than read container information. Anyone with control over the daemon can typically create new containers, mount the host filesystem, access devices, read volume data, alter networking, or run privileged processes. Consequently, an exposed API endpoint can lead to host compromise.

Docker Engine usually provides a local Unix socket and can be configured to listen on TCP. TCP port `2375` is conventionally used for unencrypted API access, while `2376` is conventionally used for TLS-encrypted API access. Port numbers are merely conventions; simply changing the port number does not create security.

Never expose an unencrypted API on a network. If a client can reach an unauthenticated TCP endpoint, an attacker can impersonate a client and send commands controlling the daemon. Even when using TLS, the endpoint still needs to be restricted by a firewall or dedicated management network, and client certificates must be managed as high-privilege credentials.

### 3. Connecting to a Remote Engine over SSH

With an SSH connection, the Docker client uses SSH to open a channel to the server and then forwards the API stream to the daemon on that server. The API does not need to be exposed on a separate TCP port. SSH provides encryption, server authentication via host keys, and user authentication via keys or other organization-approved SSH mechanisms.

#### 3.1. Prerequisites

On the client machine:

- A Docker CLI compatible with the target daemon and an OpenSSH client.
- An SSH account on the server along with a private key or granted authentication method.
- The server's host key verified and its accurate fingerprint stored in `known_hosts`.

On the server:

- An active SSH server permitting only required connection sources.
- Docker CLI present to provide the `docker system dial-stdio` command invoked by the Docker client over SSH.
- The SSH account having permission to access the appropriate daemon socket. For a rootful Docker daemon, membership in the `docker` group generally equates to root privilege on the host; treat this permission as administrative privilege.

If using rootless Docker, the daemon runs under the user account and the socket typically resides at `/run/user/UID/docker.sock`. This socket path can be specified in the SSH address if supported by the client version and deployment setup.

#### 3.2. Configuring SSH

Example configuration in `~/.ssh/config` on the client machine:

```sshconfig
Host engine-prod
    HostName engine.example.net
    User docker-ops
    IdentityFile ~/.ssh/id_ed25519_engine
    IdentitiesOnly yes
    StrictHostKeyChecking yes
    UserKnownHostsFile ~/.ssh/known_hosts
```

`engine.example.net`, the username, and the key path are illustrative values. Before connecting for the first time, verify the host key fingerprint over a trusted channel. Never disable host key checking to bypass connection warnings.

Create a Docker context using SSH:

```bash
docker context create engine-prod \
  --description "Production engine over SSH" \
  --docker "host=ssh://docker-ops@engine.example.net"

# List configured contexts
docker context ls

# Inspect context details
docker context inspect engine-prod

# Send requests to the remote engine without changing default context
docker --context engine-prod info
docker --context engine-prod ps
```

The Docker client reads host settings from SSH config when applicable. Another option is setting the environment variable directly:

```bash
export DOCKER_HOST=ssh://docker-ops@engine.example.net
docker info
```

For a rootless daemon, the socket path can be included in the SSH address in the format supported by the client, for example:

```bash
docker context create engine-rootless \
  --docker "host=ssh://app-ops@engine.example.net/run/user/1001/docker.sock"
```

The actual socket address depends on the UID and rootless configuration on the server. Confirm the path and permissions before creating the context.

#### 3.3. Verification and Operations

After creating the context, verify the target before performing impactful actions:

```bash
docker context ls
docker context inspect engine-prod
docker --context engine-prod version
docker --context engine-prod info
```

`docker context use engine-prod` switches the default context for subsequent commands of the current user. If you frequently manage multiple environments, passing `docker --context engine-prod ...` per command makes the target explicit and reduces the risk of running commands against production by mistake. You can return to the local context with `docker context use default`.

SSH is convenient when the organization already maintains SSH infrastructure, wants centralized key and login policies, or wants to avoid opening daemon API ports on the network. Still, SSH access must be managed carefully: users able to control a rootful daemon can gain root-equivalent access. Issue dedicated accounts, restrict source access, revoke keys upon personnel changes, and consider a rootless engine when suitable for the workload.

### 4. Connecting to a Remote Engine over TLS

TLS is suitable when clients need to connect directly to the daemon API over TCP, such as from a CI system or management host on a private network. With mutual authentication (mutual TLS, mTLS), the daemon presents a server certificate for the client to verify, and the client presents a certificate for the daemon to verify the client's identity.

The certificate model typically includes:

| Component | Role |
|---|---|
| CA (Certificate Authority) | Signs and manages trusted certificates for the daemon and clients |
| Server certificate | Proves the daemon's identity; SAN must match the hostname or address the client uses to connect |
| Server private key | Lets the daemon prove ownership of the server certificate; must be protected on the host |
| Client certificate | Proves the client's identity to the daemon |
| Client private key | Lets the client prove ownership of the client certificate; must be protected on the client machine |
| CA certificate on client | Enables the client to verify the server certificate |
| CA certificate on daemon | Enables the daemon to verify client certificates |

Do not reuse a server certificate as a client certificate unless explicitly designed for it. Issue separate certificates according to role, lifetime, and revocation policy; only the trusted CA should sign certificates authorized to connect to the daemon.

#### 4.1. Preparing Certificates

The PKI workflow can be performed using an internal CA or the organization's certificate issuance service:

1. Create or use a protected CA. The CA private key should be stored in a properly access-controlled system, not kept on the host running the daemon.
2. Generate a private key and certificate signing request for the daemon. The server certificate must have a Subject Alternative Name (SAN) matching the DNS name or IP used by clients.
3. Generate separate private keys and client certificates for each user, CI machine, or workload that needs access.
4. Distribute the CA certificate to both sides to verify the peer's certificate.
5. Install private keys and certificates in the proper locations with restricted file read permissions. Private keys must never be placed in images, source repositories, or logs.
6. Verify validity periods, trust chains, certificate usage extensions, and revocation capability before enabling the endpoint.

Common filenames in Docker examples are `ca.pem`, `cert.pem`, and `key.pem`. Filenames are merely tool conventions; what matters is that contents, trust chain, SANs, key usage purposes, and file permissions are accurate.

#### 4.2. Configuring the Daemon to Listen on TCP with TLS

Example `/etc/docker/daemon.json` configuration on Linux:

```json
{
  "hosts": [
    "unix:///var/run/docker.sock",
    "tcp://192.0.2.10:2376"
  ],
  "tls": true,
  "tlsverify": true,
  "tlscacert": "/etc/docker/pki/ca.pem",
  "tlscert": "/etc/docker/pki/server-cert.pem",
  "tlskey": "/etc/docker/pki/server-key.pem"
}
```

The address `192.0.2.10` is a documentation example address; replace it with the host's actual management interface address. This configuration keeps the local Unix socket and adds a TCP listener on a specific address, avoiding binding to all interfaces unnecessarily. `tlsverify` requires the daemon to verify client certificates; the client must likewise verify the server certificate against the corresponding CA.

Before applying, check how the daemon is started. If the systemd unit or drop-in already passes `-H`/`--host`, setting `hosts` in `daemon.json` can conflict with command-line flags and prevent the daemon from starting. Choose a single place to manage listener configuration, inspect the current configuration, and consult documentation for your engine version. Certificate paths must exist and the private key must be readable by the daemon.

After updating the configuration, restart the daemon during an appropriate maintenance window and verify service status, startup logs, the local socket, and the TCP listener. Restarting the daemon can affect workloads depending on `live-restore` settings and engine version; plan operations before applying to traffic-serving systems.

#### 4.3. Connecting from a Client Using TLS

With the Docker CLI, TLS details can be passed directly:

```bash
docker \
  --host=tcp://engine.example.net:2376 \
  --tlsverify \
  --tlscacert="$HOME/.docker/pki/ca.pem" \
  --tlscert="$HOME/.docker/pki/client-cert.pem" \
  --tlskey="$HOME/.docker/pki/client-key.pem" \
  info
```

Or create a context to reuse the configuration:

```bash
docker context create engine-tls \
  --description "Remote engine with mutual TLS" \
  --docker "host=tcp://engine.example.net:2376,ca=$HOME/.docker/pki/ca.pem,cert=$HOME/.docker/pki/client-cert.pem,key=$HOME/.docker/pki/client-key.pem"

docker --context engine-tls version
docker --context engine-tls info
```

Client-side certificate paths are paths on the machine running the Docker CLI. Ensure `engine.example.net` is listed in the server certificate's SAN. If connecting by IP, the certificate must contain the corresponding IP SAN. Never disable certificate verification to bypass hostname or CA errors; fix the SAN, CA chain, or endpoint configuration instead.

Corresponding environment variables can be used when needed:

```bash
export DOCKER_HOST=tcp://engine.example.net:2376
export DOCKER_TLS_VERIFY=1
export DOCKER_CERT_PATH="$HOME/.docker/pki"
docker info
```

A certificate directory following this convention typically contains `ca.pem`, `cert.pem`, and `key.pem`. Avoid mixing multiple endpoint selection mechanisms in the same shell session without verifying precedence. Docker context, `DOCKER_CONTEXT`, `DOCKER_HOST`, and CLI flags can change the connection target; verify the active context before running administrative commands.

### 5. SSH vs. TLS: Which Connection Method Should You Choose?

| Criterion | SSH | TLS with client authentication |
|---|---|---|
| Transport channel | API tunneled over an SSH session | API sent directly over TCP/TLS |
| Authentication | SSH host key and user account/key | Server certificate and client certificate |
| Required infrastructure | SSH server and SSH account policies | CA, certificate issuance/revocation, and TLS listener on daemon |
| Exposed API port | No separate TCP API port needed if using SSH only | Must open TLS port, typically 2376, within a controlled network |
| Automation integration | Uses SSH keys or organizational SSH mechanisms | Uses dedicated client certificates for workloads or CI machines |
| Identity management | Per SSH account and key | Per certificate, CA, and PKI lifecycle |
| Privilege risk | Accounts with daemon socket access can control the daemon | Accepted client certificates can control the daemon according to granted API permissions |

SSH is often convenient for administrators and environments already standardized on SSH. Mutual TLS suits automated systems needing direct API access alongside certificate lifecycle management. Both approaches require restricting daemon privileges and network scope; transport encryption alone does not provide fine-grained per-operation authorization.

### 6. Securing the Daemon API in Depth

#### 6.1. Expose Only Necessary Endpoints

- Keep the Unix socket for local operations if a TCP API is not required.
- When remote access is required, prefer SSH or mutual TLS.
- Do not listen on `0.0.0.0` if only a single management interface is needed; bind to the appropriate private network address.
- Use firewalls or security groups to allow access to the TLS port only from identified admin hosts, VPNs, or CI subnets.
- Never expose the Docker API directly to the Internet and never use unencrypted TCP ports.
- Separate management networks from application networks when architecture permits.

#### 6.2. Minimize Privileges of Connected Identities

Access to a rootful Docker socket usually equates to root privilege because a user can instruct the daemon to create containers that access the host filesystem. Adding users to the `docker` group is not a low-risk permission model. Grant socket access to a small number of administrative accounts, audit group membership periodically, and revoke access when no longer needed.

For workloads or teams needing isolated privileges, consider rootless Docker so the daemon and containers run under an unprivileged user scope. Rootless reduces some impact if the daemon or a container is compromised, though you must still protect the user account, socket, network, and data accessible to that account.

If API-level authorization is needed, evaluate an authorization plugin or a controlled management layer in front of the daemon. mTLS only authenticates the client based on a certificate; if the daemon accepts a client certificate, that alone does not restrict the client to read-only commands. Allow/deny policies must be designed and tested separately.

#### 6.3. Key and Certificate Management

- Store SSH private keys and TLS client private keys in a secret store or protected key management system; restrict filesystem read permissions.
- Do not share a single private key across multiple users or multiple automation systems when separate identities can be issued.
- Set appropriate certificate lifetimes, monitor expiration dates, and automate secure renewal workflows.
- Maintain a revocation procedure if a client machine is lost, a key is compromised, or an account leaves the organization.
- Protect the CA private key; compromise of the CA allows forging certificates trusted by daemons.
- Never write private keys, tokens, or authentication material into logs, tickets, or source repositories.

#### 6.4. Limit API Surface and Monitor Access

Enable the API endpoint only on required network interfaces. Keep the engine updated for security patches and monitor advisories for the running version. If an authorization plugin or reverse proxy governs the API, ensure policies do not inadvertently allow endpoints that create privileged containers, mount host paths, or access sensitive data.

Collect daemon logs, SSH logs, authentication events, and administrative audit trails. Monitor anomalous changes such as privileged container creation, host path mounts, newly published ports, or network modifications. Correlate logs with user identity, client machine, timestamp, and target environment to aid investigation.

### 7. Testing Connectivity and Troubleshooting Errors

When unable to connect, troubleshoot layer by layer rather than changing multiple settings at once:

| Symptom | Possible cause | How to check |
|---|---|---|
| SSH reports `Permission denied` | Wrong user, key rejected, or SSH policy denial | Check SSH config, key file permissions, authorized keys, and server auth logs |
| SSH connects but Docker reports socket error | SSH account lacks socket permission or daemon is not running | Check socket permissions, daemon status, and rootless socket path if applicable |
| Remote `docker` command not found | Docker CLI is missing from PATH in the SSH session | Install compatible CLI or fix PATH for non-interactive login environments |
| TCP timeout | Wrong address/port, firewall blocking, or daemon not listening | Check host listeners, routing, and firewall rules |
| TLS reports unknown CA | Client does not trust the CA signing the server cert, or daemon does not trust the client CA | Verify the right CA is on the right side along with the full certificate chain |
| TLS reports hostname mismatch | SAN does not match the hostname/IP being connected to | Use the matching name or reissue the server certificate with accurate SANs |
| TLS reports certificate expired | Certificate expired or system clock is skewed | Check validity dates, system clock, and renewal workflow |
| TLS handshake rejected | Missing client certificate, mismatched key, or daemon does not trust client CA | Check `cert`, `key`, CA, and daemon logs |
| Connection succeeds but operation is denied | Identity lacks permission or an authorization plugin blocked it | Check authorization policy and plugin logs |
| Command runs on the wrong engine | Context or environment variable points to wrong endpoint | Check `docker context ls`, `docker context inspect`, and related environment variables |

A practical verification sequence:

1. Confirm the hostname, address, port, and context used by the client.
2. Verify network connectivity and firewalls from the exact client machine.
3. If using SSH, verify host key, account, key, and socket permissions on the server.
4. If using TLS, inspect expiration, SANs, CA chain, certificate/private key pair, and handshake logs.
5. Once connected, run `docker version` and `docker info` to confirm the target daemon and client/server compatibility.
6. Test API authorization only after confirming connection to the intended daemon.

Never fix TLS errors by disabling certificate verification or fix SSH errors by ignoring host keys. Those actions strip away identity protection and can cause the client to send administrative privileges to an imposter server.

### 8. Deployment Example: CI Machine Managing a Production Engine

Suppose a CI machine needs to build images and deploy to a Docker Engine on a management network. The team has two options:

**SSH option:** create a dedicated account on the server, issue an SSH key to the CI machine, verify the host key, restrict access sources, and create an `engine-prod` context using an `ssh://` address. If the daemon is rootful, this account holds root-equivalent privileges; treat it as an administrative credential, store it in the CI secret store, and restrict which pipelines may use it.

**TLS option:** issue a dedicated client certificate for the CI machine, configure the daemon to listen on a private address on the TLS port, install a server certificate with accurate SANs, and allow only the CI subnet through the firewall. The CI machine stores the CA, client certificate, and private key in its secret store; jobs load them only for the required duration and clean temporary workspaces afterward.

In both cases, the pipeline should select the context explicitly in each command, verify the daemon via `docker info`, and deploy tested images pinned by version or digest. Remote administrative permissions should be separated from permissions for reading logs or viewing status whenever workflows can use a separate read-only API or observability system.

### 9. Checklist Before Putting Remote Connections into Use

- [ ] Identified the endpoint, host, and network interface on which the daemon must listen.
- [ ] Selected SSH or mutual TLS aligned with how the organization manages identities and automation.
- [ ] Verified SSH host keys or SANs and trust chains of the TLS server certificate.
- [ ] Protected private keys, restricted file permissions, and established renewal/revocation procedures.
- [ ] Restricted access sources via firewall, VPN, or dedicated management network.
- [ ] Verified no unencrypted daemon API is exposed on the network.
- [ ] Audited socket permissions, `docker` group members, SSH accounts, and client certificates.
- [ ] Considered rootless engine or an authorization plugin where privilege reduction is needed.
- [ ] Confirmed context and endpoint prior to commands affecting production.
- [ ] Configured logging, monitoring, and incident procedures for compromised keys or certificates.

### 10. Principles to Remember

SSH and TLS are two ways to protect the connection path to the daemon API. SSH leverages account authentication and host keys; mutual TLS uses certificates for two-way authentication when clients connect directly over TCP. Either choice must be paired with daemon permission controls, network restrictions, key management, and monitoring.

The most important principle is that daemon control can equate to host administrative privilege. Therefore, grant access only to necessary identities, protect endpoints with authenticated channels, restrict where connections can originate, verify the target context before acting, and maintain credential revocation workflows. Applied alongside image build, distribution, and deployment workflows, these practices let teams manage remote engines while keeping risks to hosts and workloads under control.
