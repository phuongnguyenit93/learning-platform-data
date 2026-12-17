# Authentication, Encryption, and Access Control for Remote Daemons

## Learning Objectives and Context

Within the **Host Protection** chapter of module `DEVSECOPS_CONTAINER_SECURITY`, this lesson guides securing **remote container daemon** administrative channels, using Docker Engine (`dockerd`) and the Docker Engine API as primary examples. This is a critical trust boundary: the daemon manages containers, images, networks, and volumes, and typically runs with very high privileges on the host. An improperly exposed API over the network can turn a remote management flaw into a node-wide incident, impacting co-located workloads and data.

The module addresses container security end-to-end: **image design and build → vulnerability scanning, SBOM → distribution/registry → workload deployment → Linux privilege limits, secrets, Pod/Kubernetes policies → runtime monitoring and incident response**. Securing the daemon management channel links all stages: a pipeline with clean images yet leaked daemon control credentials can still be used to swap workloads; properly signed images do not prevent someone holding daemon control from launching containers with unauthorized host mounts or privileges.

After this lesson, learners can:

1. Explain why the Docker Engine API is a **high-privilege administrative surface**, distinct from HTTP ports served by applications inside containers, and map boundaries across client, network, daemon, and host.
2. Distinguish daemon access via **Unix socket**, **SSH**, and **TCP with mutual TLS (mTLS)**; accurately define authentication, encryption, and authorization.
3. Design a restricted remote access path using a management network, bastion/VPN, firewalls, individual identities, certificate lifecycles, and least privilege.
4. Analyze `dockerd` configurations, Docker CLI, Docker contexts, TLS certificates/CAs, hostname verification, and misconfigurations such as unencrypted TCP ports or shared client keys.
5. Build a positive/negative test matrix proving authorized clients connect, unauthorized clients are blocked, and administrative actions are audited.
6. Establish CI/CD controls, secrets protection, monitoring, authorization, rotation, drift remediation, and response playbooks when a daemon endpoint or credential is exposed.

**Key message:** **transport encryption does not equal authorization**, and **authenticating a client does not mean the client is read-only**. You must simultaneously design *who can reach the endpoint*, *how identity is verified*, *which operations the daemon allows*, and *what evidence proves controls remain active*.

## 1. What Kind of Asset Is a Remote Daemon?

### 1.1. Docker Engine Consists of Client, Daemon, and Managed Objects

The Docker CLI is the **client**. `dockerd` is the **daemon** accepting management commands through an API, typically via a Unix socket on Linux. When configured to listen on a TCP address, the same administrative API can be invoked from remote machines. The container runtime and kernel execute daemon-requested operations within active privilege scopes and controls.

```mermaid
flowchart LR
    ADMIN[Admin workstation / approved CI] -->|SSH or mTLS over management network| NET[Firewall / VPN / bastion]
    NET -->|Traffic allowed only for needed source/dest| API[Docker Engine API / dockerd]
    API --> IMG[Image / registry pull]
    API --> CT[Containers / mounts / devices]
    API --> NW[Networks / ports]
    API --> VOL[Volumes / filesystem]
    CT --> HOST[Host kernel and resources]
    VOL --> HOST
    UNTRUST[Out-of-scope clients] -.->|Must be blocked| NET
```

This diagram shows trust boundaries: **networking only gates who can reach the endpoint**, while SSH/TLS verify session identities; only the daemon or a supported authorization layer decides which API operations execute. A user who SSHes into a host and holds Docker socket permissions can effectively control the daemon; they do not merely hold "container viewing rights."

### 1.2. Why Do Docker Daemon Privileges Often Nearly Equal Host Administration?

On a common **rootful** Docker Engine Linux setup, the daemon runs with high system privileges. A client with full daemon control can create/modify containers and specify mounts, devices, namespaces, networks, and privileged settings. Those capabilities can heavily impact the host unless constrained. Therefore, Docker Engine API access must not be treated like ordinary application permissions.

Factors that alter blast radius: whether the daemon runs **rootless**, whether a Docker authorization plugin/proxy restricts API operations, user namespaces, runtime policies, mount/device restrictions, host hardening, and workload types. A rootless daemon narrows the daemon's own host privileges compared to rootful, yet a client controlling a rootless daemon still wields significant control over resources and data belonging to the user owning that daemon.

**Do not conflate these layers:**

| Layer | Question to Answer | Example | What It Does Not Guarantee |
| --- | --- | --- | --- |
| **Endpoint reachability** | Can the client connect to the port or socket? | Firewall allows only bastion to TCP 2376 | Does not verify who the client is without authentication |
| **Authentication** | Does client/daemon prove identity via a trusted mechanism? | SSH keys with host-key verification; mTLS client certificate | Does not automatically enforce narrow per-user API authorization |
| **Transport encryption & integrity** | Are command payloads and responses protected in transit? | SSH transport; verified TLS | Does not stop an authenticated yet compromised client |
| **Authorization** | Which specific operations may that identity perform? | User/socket permissions, Docker authorization plugin, policy gateway | Default Docker daemon privileges can be very broad |
| **Logging & traceability** (*auditability*) | Who did what, where, when, and with what impact? | SSH auth logs, API policy logs, Docker events, SIEM | Missing logs or logs lacking owners cannot support response |

### 1.3. Distinguishing the Docker Daemon from Other Management Points

The Docker Engine TCP API is neither a **container's public application port** nor the Docker Hub/registry API. Registry access allows pushing/pulling images within registry credential scopes, whereas daemon access controls running images and host interactions. The Kubernetes API server, kubelet, and CRI sockets also carry high administrative privilege, yet use **distinct protocols, authentication mechanisms, and policies**; never copy a Docker Engine TLS template verbatim onto kubelet or `containerd`.

In Kubernetes using `containerd`/`CRI-O` without Docker Engine, protect the **corresponding CRI/kubelet endpoints**; the underlying principles—restricting networks, sockets, identities, permissions, and monitoring—still apply. This lesson uses Docker Engine as its primary example, without assuming every Kubernetes node runs `dockerd` or `/var/run/docker.sock`.

## 2. Daemon Access Surfaces and Preference Order

| Channel | Common Address / Usage | Default or Required Protection | Primary Risk |
| --- | --- | --- | --- |
| **Unix domain socket** | `/var/run/docker.sock` on rootful Linux Docker | File permissions, user/group, host policy; no open network port | Any process with socket rights may wield broad Docker daemon privileges |
| **SSH transport** | Docker context `ssh://user@host` | SSH server & host-key verification, user auth, SSH ingress limits | SSH user with socket rights still controls Docker; stolen SSH key or session impacts host |
| **TCP with mTLS** | `tcp://engine.internal.example:2376` (conventional port, not mandatory) | Server cert, client cert, CA trust, TLS verification, firewall | Stolen client cert grants broad API access; no built-in per-action RBAC |
| **Unencrypted / unauthenticated TCP** | E.g., risky config `tcp://0.0.0.0:2375` | Should not be used for remote management | Anyone reaching the port can send admin commands; traffic lacks TLS protection |
| **Proxy / API gateway** | Proxy in front of Docker API with endpoint/method allowlist | mTLS/SSH auth or equivalent, proxy policies, auditing | Flawed proxy filtering can leave bypass paths to native socket/API; many sensitive APIs exist |

Ports **2375/2376** are conventional defaults for unencrypted/TLS Docker APIs; **never treat port numbers as proof of security**. A daemon on `2376` remains insecure if TLS is misconfigured/unverified; another port could also serve the Docker API. Inspect live listeners and actual configuration.

### 2.1. Preferred Default Model

- For local administration: **keep the daemon on a Unix socket**, restricting who has socket access.
- For human remote administration: consider **Docker contexts over SSH**, avoiding opening an extra Docker TCP listener; manage SSH host keys, identities, and socket rights tightly.
- For machine-to-machine integrations requiring the Docker Engine TCP API: enforce **mutual TLS (mTLS)**, bind only to a management IP, enforce firewalls/bastions/VPNs, rotate credentials, and monitor API activity.
- For CI jobs that only build images: prefer controlled builder architectures/services; **never grant production Docker daemon privileges** to untrusted builds or PRs by default.

### 2.2. Why Is a Socket Mount an Indirect Remote Access Path?

A container mounting `/var/run/docker.sock` can call the daemon API from inside; if that container serves external requests or runs third-party code, it becomes a **relay path from external actors through the application to the Docker daemon**. No daemon TCP port needs to be open. Daemon hardening reviews must cover **local socket rights, bind mounts, and remote endpoints**, not just scanning ports 2375/2376.

Similarly, adding a user to the `docker` group on rootful Docker grants very broad privileges over the daemon. Never consider "the user isn't root" safe enough if they belong to a group with write access to the Docker socket. Use dedicated SSH accounts and consider **narrower workflow-level mechanisms** when the task is only deploying or viewing status.

## 3. Threat Model: Attack Paths Against Remote Daemon Privileges

### 3.1. Key Actors and Assets

| Actor / Initial Access | Path to Daemon | Potentially Impacted Assets | Conditions to Verify |
| --- | --- | --- | --- |
| Unauthenticated network actor | Exposed Docker TCP API port | Containers, images, volumes, filesystem/host per daemon rights | Is the API listening? Is source routable/reachable? Are authn/TLS enforced? |
| Adversary with stolen SSH key | SSH into socket-authorized account | Node, workloads, and daemon-accessible credentials | Host-key/user auth, group/socket permissions, MFA/bastion, session policy |
| Holder of mTLS client private key | Calls TCP API from reachable source | Docker operations per daemon rights or authorizer | Cert valid? CA trust? Network ACL? Authz? |
| Untrusted contributor / CI job | Leaked Docker context/credentials inside runner | Image releases, deployments, build host | Secret injection, runner isolation, socket mounts, token/cert scope |
| Compromised container process | Mounted Docker socket or internal proxy | Daemon and co-located workloads | Can container read/write socket? Does proxy enforce authz? |
| Internal operator | SSH account, client certificate, jump host | Erroneous or unauthorized admin operations | Actor attribution, peer identity, change approval, authorization |

### 3.2. Conditional Threat Scenarios

**T-DAEMON-01 — Unauthenticated TCP API:** An external machine can route to an unprotected Docker Engine TCP API. If the daemon accepts unauthenticated admin requests, the actor can issue unauthorized operations. **Core condition:** listener exists and is reachable without strong authn/authorization; an open port alone does not prove the entire chain.

**T-DAEMON-02 — Stolen mTLS Client Credential:** A client private key and certificate are copied from a laptop or CI runner. If the endpoint still trusts the cert, traffic passes ACLs, and no API policy restricts actions, the actor can invoke the Docker API. A CA-signed certificate **does not inherently restrict a client to read-only access**.

**T-DAEMON-03 — Broken SSH Trust:** Operators use `ssh://` while disabling host-key verification, connect to the wrong host, or lose an SSH account. An actor can spoof or abuse the management channel depending on context. SSH encrypts traffic, yet **cannot fix misplaced host trust** or stolen login keys.

**T-DAEMON-04 — Over-Privileged CI Runner:** A pipeline running untrusted PRs holds a Docker socket/context or client key with access to a production daemon. An actor modifies build scripts/jobs to instruct the daemon outside build scope. Verify workflow permissions, secret exposure, runner isolation, and deployment rights on that endpoint.

**T-DAEMON-05 — Socket Mounted in Application:** A public-facing API runs in a container with a Docker socket bind mount. If the app suffers RCE, the actor calls the Docker Engine API using socket rights. This risk exists **even with zero TCP listeners open**.

**T-DAEMON-06 — Encryption Without Authorization:** A client gets a valid certificate meant solely for monitoring yet connects directly to a rootful Docker API. Without an authorization layer, that cert permits API operations beyond its intended purpose. Consequences depend on daemon mode and any active authorizers.

```mermaid
flowchart TD
    ACT[Actor / foothold] --> ENTRY{Entry point}
    ENTRY -->|Unprotected TCP| TCP[Docker Engine TCP API]
    ENTRY -->|Stolen mTLS cert| CERT[Client trusted by daemon]
    ENTRY -->|SSH account| SSH[SSH + Docker socket rights]
    ENTRY -->|RCE + socket mount| SOCK[Docker Unix socket]
    TCP --> AUTH{Do authn + network + authz block?}
    CERT --> AUTH
    SSH --> AUTH
    SOCK --> AUTH
    AUTH -->|Yes, per policy| DENY[Restrict action / deny]
    AUTH -->|No or overly broad| API[Daemon executes API operation]
    API --> HOST[Container / volume / host impact]
```

During threat modeling, mark claims as **Confirmed**, **Assumed**, or **Unknown**. A hypothetical scenario becomes a confirmed finding only once initial access, reachability, authentication, API invocation ability, and impact conditions are verified by valid checks.

## 4. SSH Option: Remote Management Without Opening Docker TCP API

The Docker CLI supports talking to a daemon on another machine over **SSH transport**. The user authenticates to the SSH server; the local Docker CLI tunnels over SSH to the remote Docker socket/daemon per system configuration. No Docker Engine TCP listener needs to be opened on the node.

### 4.1. Connection Model

```mermaid
sequenceDiagram
    participant O as Admin workstation
    participant S as SSH server on host
    participant D as Unix socket / Docker daemon
    O->>S: SSH: verify host key + authenticate user
    S->>D: SSH user must be authorized for Docker socket
    D-->>S: Docker API response
    S-->>O: Result over encrypted SSH channel
```

SSH protects data **in transit over the network** and checks host/user identities per configuration. Yet **permissions on the remote Docker socket remain decisive**: if the user holds full daemon access, permitted client commands wield matching scope. Never add users to the `docker` group merely so they can view container status; that grants sweeping control on a rootful daemon.

### 4.2. Docker Context Over SSH

Illustrative example using a placeholder domain and an authorized admin user:

```bash
# Creates context only; does not modify the remote daemon.
docker context create engine-admin-ssh \
  --docker "host=ssh://docker-ops@engine.internal.example"

# Send a read-only metadata request to the approved endpoint.
docker --context engine-admin-ssh version

# Check contexts known to Docker client; do not post sensitive info to chat/tickets.
docker context ls
```

`docker-ops` and `engine.internal.example` are placeholders. Run only when authorized to manage that host, after verifying the SSH host key and confirming the remote user may access the Docker socket. Client/remote daemon must support the context setup. **Never switch the default context globally across shells or pipelines** where staging commands might accidentally hit production; pass `--context` explicitly for critical admin commands.

### 4.3. Required SSH Controls

| Area | Defensive Practice | Verification Question |
| --- | --- | --- |
| **Host-key verification** | Trust verified host keys via out-of-band channels; manage `known_hosts` and rotation | Does the client reject unknown or unexpectedly changed host keys? |
| **Login identity** | Individual accounts per human/automation, managed SSH keys, MFA/bastion as applicable | Do logs identify the specific person or job? |
| **Socket permissions** | Grant only to users genuinely needing daemon control; audit `docker` group, `sudo`, indirect paths | Can the user launch containers or mount the host filesystem? |
| **Network source** | SSH accepts connections only from approved VPN/bastion/management subnets | Can machines outside management networks reach the SSH port? |
| **Auditing** | Retain SSH auth logs, session metadata, and Docker management events per policy | Can we tell who connected and changed which workload? |
| **Endpoints/workstations** | Protect private keys, agents, and laptops/runners; restrict agent forwarding | Can an untrusted job access the SSH agent or keys? |

**Avoid configs that disable host authentication**, such as disabling host-key checks for convenience. If a machine legitimately rotates its host key after a rebuild, verify and update trust via change control rather than blindly bypassing warnings. Also, never equate SSH user authentication with per-API-operation RBAC inside the Docker daemon.

### 4.4. Can SSH Replace mTLS Everywhere?

No. SSH is convenient for human operators and Docker contexts where SSH governance is mature. However, systems integrating directly with the **Engine HTTP API** may not support SSH transport, or machine-to-machine workflows may require certificate-based connections. In those cases, TCP mTLS is an option, provided it ships alongside PKI governance, firewalls, and authorization controls. Choose based on **actual protocol requirements**, not a belief that mTLS is "always stronger than SSH" or vice versa.

## 5. mTLS Option: Mutual Identity Verification via Certificates

### 5.1. What mTLS Protects

**TLS** encrypts commands and responses in transit, ensures integrity, and lets the client verify server identity via certificate. **Mutual TLS (mTLS)** adds **daemon enforcement and verification of a client certificate**, typically signed by a CA trusted by the daemon.

```mermaid
sequenceDiagram
    participant C as Docker client / automation
    participant N as Management network with ACL
    participant D as Docker daemon TLS endpoint
    C->>N: TCP to approved IP/port
    N->>D: Forward only valid source connections
    D-->>C: Server certificate + TLS handshake
    Note over C: Verify CA, SAN/hostname, cert validity
    C-->>D: Client certificate + proof of private key possession
    Note over D: Verify CA, validity, and TLS client auth rules
    C->>D: Docker Engine API over encrypted channel
    D-->>C: API response
```

These checks succeed only when **configuration, TLS version, certificates, and networking** align. **Missing or untrusted certificates** must be rejected; rejection may occur during the TLS handshake or upon HTTP request depending on TLS/client implementation.

### 5.2. PKI Artifacts to Distinguish Carefully

| Artifact | Used By | Role | Protection Requirement |
| --- | --- | --- | --- |
| **CA certificate** | Client and/or daemon per model | Defines trust anchors for verifying certificates | Distribute only to trusting parties; govern CA changes |
| **CA private key** | Certificate issuing system, never routine daemons/clients | Signs server/client certificates | Protect inside PKI/HSM or equivalent governance; **never place on Docker nodes or regular CI jobs** |
| **Server certificate + private key** | Daemon | Proves server identity; serves TLS | Server cert has SAN matching client-used DNS/IP and proper EKU; key readable only by daemon |
| **Client certificate + private key** | Operator or automation | Proves client identity to daemon | Per-identity lifecycle; never share private keys across teams/jobs |
| **Certificate inventory** | PKI/Security/Platform | Expiration, owner, serial, fingerprint, trust chain, change history | Track rotation and key incidents without exposing private keys |

**Server certificate:** For endpoint `engine.internal.example`, the certificate must include a matching DNS SAN; if clients connect directly by IP, include a matching IP SAN. **Client certificate:** Should include client authentication attributes, be issued from a dedicated trust anchor, and have scoped usage; in standard configs, **Extended Key Usage** `serverAuth`/`clientAuth` must match each role. Never rely solely on Common Name (CN), as modern hostname verification uses SAN.

### 5.3. Encryption Does Not Solve Authorization

Configuring Docker Engine client certificate verification via `--tlsverify` proves a client holds a certificate signed by a trusted CA, yet **does not automatically grant `GET-only` access to User A and deploy access to User B**. On a rootful daemon lacking extra authorization, a valid mTLS client typically wields broad API privileges. Therefore:

- Separate **CAs or certificate scopes** by environment and trust domain when feasible. Avoid letting a single org-wide CA issue certs that production daemons trust as admin clients.
- Issue client certs to **specific identities** with expirations, inventory, secure key storage, and rotation/revocation plans; never copy one `cert.pem`/`key.pem` across laptops and CI.
- Where narrow roles/actions are needed, consider a **Docker authorization plugin**, a narrow business-API management service, or a properly engineered proxy/gateway; test bypass paths before trusting policies.
- Never expect a firewall to distinguish `docker container ls` from container creation: firewalls see network connections, not Docker API intent.

### 5.4. Example Daemon Configuration with IP-Restricted TLS Listener

The example below illustrates relevant fields in Docker Engine Linux configuration. Addresses and filenames are **hypothetical**; corresponding files/certs **must be generated and issued by your organization's PKI workflow**. Never copy verbatim onto a live host.

```json
{
  "hosts": [
    "unix:///var/run/docker.sock",
    "tcp://10.20.30.10:2376"
  ],
  "tlsverify": true,
  "tlscacert": "/etc/docker/pki/daemon-client-ca.pem",
  "tlscert": "/etc/docker/pki/daemon-server.pem",
  "tlskey": "/etc/docker/pki/daemon-server-key.pem"
}
```

Explanation:

1. `tcp://10.20.30.10:2376` **binds only to a specific management IP** on the host rather than all interfaces. This is still not a firewall; if other networks route to that IP, connections can still arrive.
2. `tlsverify: true` enforces Docker daemon certificate verification, including requiring client certificates signed by the daemon's trusted CA on the TLS endpoint.
3. `tlscacert` is the CA certificate used by the daemon to verify peers, not the server private key. `tlscert`/`tlskey` are the server's certificate and private key pair.
4. `unix:///var/run/docker.sock` continues serving local management consumers via Unix socket; socket permissions must be reviewed **separately**—never assume it is safe just because TCP uses TLS.

**Critical configuration warning:** Docker launched by systemd may already receive `-H fd://` or another `--host` flag from its service unit. Setting `hosts` in `daemon.json` alongside `-H` on the command line can **conflict and prevent the daemon from starting**. Inspect live service configuration, pick **one supported listener configuration source**, test in staging, prepare rollback, and deploy within approved maintenance windows. Do not edit production files or restart the daemon merely from reading this sample.

`10.20.30.10` is solely an example private IP; production requires an actual management-network IP isolated from workload networks, with firewalls allowing only approved sources. If deploying `dockerd` via CLI flags instead of `daemon.json`, keep `--host`, `--tlsverify`, `--tlscacert`, `--tlscert`, and `--tlskey` consistent without conflicting sources.

### 5.5. Docker CLI Verifying the Server and Presenting Client Credentials

On a client workstation provisioned with an identity-specific certificate bundle:

```bash
# Example for an authorized Linux shell; never run in untrusted CI jobs.
export DOCKER_HOST=tcp://engine.internal.example:2376
export DOCKER_TLS_VERIFY=1
export DOCKER_CERT_PATH="$HOME/.docker/engine-admin-mtls"

# Read-only API metadata check to confirm connectivity.
docker version
```

Inside `DOCKER_CERT_PATH`, the Docker CLI expects matching certificate filenames such as `ca.pem`, `cert.pem`, and `key.pem`. `DOCKER_TLS_VERIFY=1` instructs the client to verify the TLS server; **never disable server certificate verification** to work around CA or hostname errors. Never store private keys in image layers, Git, build logs, tickets, or CI artifacts. In environments using multiple Docker contexts/env vars, verify actual CLI/context/config precedence; running `docker version` alone does not prove the **intended** endpoint was chosen if the environment changed.

### 5.6. Certificate Lifecycle Governance

A secure mTLS deployment requires ongoing lifecycle management, not just initial issuance:

1. **Issuance:** PKI issues server certs with exact SANs and client certs scoped to purpose/principal, using keys kept in protected storage by their owner; never distribute the CA private key to nodes or runners.
2. **Distribution:** server private keys readable only by the responsible daemon/service account; client keys kept on approved devices/secret managers. Enforce tight file ACLs/modes (e.g., private key readable only by its owner where supported).
3. **Expiry monitoring:** alert ahead of expiration with enough lead time to rotate both client and server certs; record serial, fingerprint, and cert owner.
4. **Rotation:** prepare new certs, verify trust chains and SANs, transition clients cleanly, update servers with rollback paths; when rotating CAs, design overlapping trust windows supported by daemon/clients.
5. **Compromise revocation:** never assume Docker Engine enforces full **CRL/OCSP and per-certificate authorization** merely from `tlsverify`. Verify actual revocation capabilities of your TLS/runtime stack; for urgent response, tighten ACLs, swap trusted CAs/certs, replace certs, and purge compromised keys.
6. **Post-change testing:** valid certs connect; expired, wrong-CA, or missing certs are rejected; mismatched hostnames are caught by clients; archive evidence and owner.

### 5.7. Verifying Certificates in a Test Environment

Checks that **do not alter the daemon**:

```bash
# Inspect SANs, validity dates, and purpose on an authorized machine.
openssl x509 -in server.pem -noout -text
openssl x509 -in client.pem -noout -text

# Verify server certificate against expected CA and hostname.
openssl verify -CAfile server-ca.pem \
  -purpose sslserver -verify_hostname engine.internal.example server.pem

# Verify client certificate against daemon's trust anchor.
openssl verify -CAfile daemon-client-ca.pem \
  -purpose sslclient client.pem
```

These commands verify **certificate files on disk**, not that the daemon loaded them or the network is secure. Results can depend on OpenSSL version and available intermediate chains; against an organizational PKI, compare with the actual trust chain. **Never print private keys in reports**, and avoid diagnostic commands that might dump key contents into logs.

## 6. Network Access Restriction: Narrowing Who Can Reach the Daemon

Even an mTLS endpoint needs a **network allowlist**. Never make the Docker Engine API Internet-facing merely because certificates are required. An attacker holding a stolen cert or exploiting a TLS/runtime bug faces far greater friction if blocked upfront by management-network boundaries and layered controls.

### 6.1. Designing a Dedicated Management Access Path

```mermaid
flowchart LR
    USER[Operator] --> VPN[Monitored VPN / bastion]
    CI[Approved release job] --> RUNNER[Runner in management network]
    VPN --> FW[Firewall / ACL with allowlist]
    RUNNER --> FW
    FW -->|Exact source + IP + port only| ENGINE[Docker daemon mTLS listener]
    PUBLIC[Internet / untrusted app subnet] -.->|DENY| FW
    ENGINE --> LOG[Security / audit telemetry]
```

Real-world networks may use VPNs, private links, bastions, or identity-aware access systems; the core rule is **never let arbitrary workloads/subnets reach the daemon**. If the same host runs public-facing services, also assess routes from container networks to the host's management address—not solely ingress from the Internet.

### 6.2. Source–Destination–Action Matrix

| Source | Target / Protocol | Recommended Decision | Rationale and Verification |
| --- | --- | --- | --- |
| Admin laptop on VPN | Bastion SSH | Allow for approved identities/networks | Host key/user auth, session logs, and Docker socket rights |
| Approved bastion | Docker host TCP 2376 if required | Allow with strict source limit + mTLS | Test both firewall and client cert |
| Trusted release runner | Target environment's Docker daemon | Only if workflow needs API; dedicated route/credential | Untrusted PRs must not reach this endpoint |
| Application Pods / untrusted subnet | Docker Engine management endpoint | Default Deny | Positive/negative flow tests via CNI/host firewall |
| Public Internet | Docker Engine TCP listener | Deny | Confirm no accidental public ingress, NAT, or load balancer |
| Non-management machines | Host SSH/2376 | Deny | Test connection attempts from disallowed sources in lab |
| App on same host | `/var/run/docker.sock` | Deny unless explicitly approved | Check socket mounts, users/groups, service privileges |

**Combined exposure-reduction techniques:** bind daemon to management interface/IP instead of `0.0.0.0`; enforce host and network firewalls; configure security groups/VPC ACLs; separate admin subnets from app subnets; apply workload outbound policies; never port-forward the Docker API through a public proxy lacking equivalent policy. On cloud VMs, also check public IPs, load balancers, NAT, or management agents that might expose paths invisible inside `dockerd` config.

### 6.3. Non-Standard Ports Are Not Authentication

Changing `2375` to `4243` or a random port only changes how the endpoint is found. It **adds no TLS, verifies no client identity, and restricts no API operations**. Nor is a `127.0.0.1:2375` TCP listener unconditionally safe: local host processes, accidental tunnels/port-forwards, or workloads sharing the host network namespace can still reach it.

Whenever the Docker TCP API is unnecessary, **the strongest surface reduction is not opening any TCP listener**. Keep a managed Unix socket for local administration, and consider controlled SSH transport for remote administration.

### 6.4. Checking Listeners on an Authorized Host

Examples of **read-only** commands on a test Linux host or via official ops channels:

```bash
# Confirm open TCP listeners and owning processes.
ss -lntp

# View Docker systemd unit configuration (if using systemd).
systemctl cat docker

# Retrieve Docker daemon runtime info within granted observation privileges.
docker info
```

`ss -lntp` may require elevated privileges to show all process names; if unavailable, rely on approved inventory systems. `docker info` requires daemon access and **does not necessarily reveal whether TCP TLS listeners are properly protected**; cross-check service configs, network policies, and negative tests. Never read or swap keys in production just to verify config. **Do not restart `dockerd`** during investigation, as doing so can disrupt management operations or workloads depending on system mode.

## 7. API Authorization: Successful Authentication Does Not Mean Do Anything

### 7.1. Default Limits of the Docker Engine API

In standard rootful Docker setups, a client with full Engine API access can perform many dangerous administrative actions. Docker Engine does not inherently map each mTLS client cert to a per-container/per-volume CRUD allowlist. If a team needs a role like "view container status without creating, deleting, modifying, or mounting the host filesystem," you must **engineer an actual authorization layer**.

| Business Need | Avoid Granting | Lower-Privilege Alternative |
| --- | --- | --- |
| Dashboard needing health/metrics | Full Docker Engine API | Controlled metrics/exporter endpoint, aggregated data, or dedicated read-only service |
| Developer viewing app logs | Direct production daemon access | Logging platform scoped by project/tenant |
| CI building images | Production host Docker socket | Isolated builder, build identity, and repo-scoped registry push |
| Release job deploying | Shared full daemon API across environments | Controlled deploy controller/service with environment-specific credentials |
| Platform admin maintaining nodes | Team-wide shared private key | Individual identities, SSH/bastion or dedicated client certs; audit, change approval |
| Runtime sensor needing metadata | Unrestricted privileged socket mount | Platform-managed observability channel, least-privilege exporter/agent |

### 7.2. Docker Authorization Plugins and Proxies

Docker supports **authorization plugins** to evaluate API requests against custom policies. A custom management proxy can also expose narrow business APIs, yet must be rigorously reviewed: the Docker API has many resources, methods, endpoint variants, and indirect effects. Blocking only `/containers/create` strings in URLs without evaluating remaining permissions **is insufficient** to ensure clients cannot spawn workloads or impact the host.

When using these controls:

1. **Block bypasses:** clients must not reach the raw Unix socket, raw TCP listener, or alternate endpoints bypassing the proxy/plugin.
2. **Default deny:** allow only required API operations; inspect HTTP methods, paths, query parameters, request bodies, and resource relationships as supported by the tool.
3. **Bind to verified identity:** base authorization decisions on authenticated identity, never an untrusted HTTP header.
4. **Test indirect impacts:** modifying containers, images, volumes, networks, exec, copy/attach, or plugins can cause unintended reach; understand actual API semantics.
5. **Fail safely:** if the authorizer/proxy goes down, enforce fail-closed on critical operations alongside controlled recovery procedures.
6. **Independent logs:** store access decision audits and runtime effects off-host when risk warrants.

**Note:** Relying solely on Docker events does not replace authorization; events show effects, yet do not reliably log **who called which API**, authorization decisions, or request payloads. When identity-attributed auditing is required, log and correlate identities at the SSH/mTLS/proxy/authorizer layer alongside daemon events.

### 7.3. Unix Socket Permissions and the `docker` Group

Unix sockets are protected primarily by filesystem ownership/permissions and host policies. Members of a group authorized to use a rootful Docker socket often hold privileges roughly equivalent to host administration. Commonly missed risks:

- Adding a CI account to the `docker` group to build on a node running production workloads.
- Mounting the Docker socket into monitoring containers or public UIs just to "check status."
- Granting socket access via overly broad ACLs, bind mounts, or unexpected shared volumes.
- Sharing one Docker-capable SSH user across all staff and bots, erasing individual accountability.
- Treating a rootless Docker daemon as harmless: clients can still alter/delete that daemon user's resources or disrupt sibling jobs under the same user.

For workloads genuinely needing container management, separate nodes, accounts, and daemons along trust boundaries; avoid granting production Docker daemon rights for minor tasks.

## 8. Daemon Channels in CI/CD and the Software Supply Chain

CI frequently needs a remote daemon to build or test images. Yet **building an image and administering a production host are two distinct privileges**, so never share credentials or endpoints simply because the Docker CLI supports both.

### 8.1. Separating Workflow Trust Boundaries

```mermaid
flowchart LR
    PR[Untrusted PR / source] --> CHECK[Low-privilege CI checks]
    CHECK --> BUILD[Isolated builder without production credentials]
    BUILD --> SCAN[Scan + SBOM + policy gate]
    SCAN --> RELEASE[Trusted release identity]
    RELEASE --> REGISTRY[Push-scoped registry, image digest]
    REGISTRY --> DEPLOY[Policy-enforced deploy service / controller]
    DEPLOY --> HOST[Target daemon or orchestrator]
    CHECK -. Must not be granted access .-> HOST
```

A workflow processing untrusted PRs executes contributor Dockerfiles or build scripts. If that runner holds a rootful Docker socket, production SSH key, or admin mTLS client cert, an actor can abuse the build environment itself. Therefore:

- **Untrusted PR jobs:** never inject certificates, private keys, SSH agents, or production-scoped tokens; never mount production Docker sockets.
- **Build isolation:** use dedicated/rootless builders per platform support, short-lived runners, and tenant isolation; protect cache, registry token, and host mount access.
- **Release:** only post-approval, post-gate release jobs receive deployment credentials; use environment-scoped, short-lived machine identities never stored in images or pipeline logs.
- **Deployment:** prefer higher-level APIs/controllers scoped to business actions rather than handing the entire Docker Engine API to release scripts where supported.
- **Image trust:** bind SBOMs, scan results, provenance, signatures, and deploy decisions to the exact same digest; prevent daemon users from running unapproved images outside release workflows.

### 8.2. Protecting Daemon Administration Secrets

| Secret / Artifact | Avoid | Replace With |
| --- | --- | --- |
| SSH private key | Committing to Git, baking into Dockerfile/layers, sharing across all repos | Secret manager / workload identity or per-job SSH credential, scrubbed from logs |
| mTLS client private key | Sending via chat/email/tickets, copying into images or shared caches | Individual certs per bot/person; controlled file or secret mounts |
| CA private key | Copying onto Docker hosts for daemon "verification" | Keep inside PKI; distribute only the CA **certificate** to verifying parties |
| Docker context / env | Setting production context as default for all steps, letting untrusted jobs override `DOCKER_HOST` | Explicitly specify endpoints, verify targets, withhold secrets from steps that don't need them |
| Registry token | Reusing registry push tokens with Docker daemon privileges | Separate identities scoped per repo/environment and action |
| Logs / debug output | Printing `key.pem`, traces with credentials, raw unredacted connection headers | Mask secrets, restrict log access, trim retention, test for leaks |

Even a certificate **without its private key** can expose internal identities, trust scopes, or topology; avoid broadcasting cert inventories/chains indiscriminately if treated as sensitive. Still, primary confidentiality protection targets **private keys, tokens, and their issuance/usage channels**.

### 8.3. Secure Defaults for Pipeline Management Channels

Embed recurring checks into pipeline/config reviews: Docker daemons open no unlisted TCP listeners; TCP listeners enforce TLS verification; server certs match SAN/CA; client credentials are withheld from untrusted jobs; Docker sockets never mount into app containers; production endpoints appear only in trusted release jobs; all listener, policy, or CA edits require review and SecOps notification.

**Never treat a `PASS` image scan result as proof a remote daemon is secure.** Image scanners cannot see host firewalls, SSH group memberships, Docker API endpoints, or misissued private keys.

## 9. Translating the Threat Model into Testable Security Requirements

| Threat | Actionable Requirement | Positive Test | Negative Test | Evidence / Owner |
| --- | --- | --- | --- | --- |
| `T-DAEMON-01`: unauthenticated TCP API | `SEC-DAEMON-01`: daemon must not open remote management TCP lacking TLS/client auth | Valid mTLS client reaches approved endpoint | Client without cert or unencrypted TCP cannot call API | Docker listeners, TLS config, results; Platform |
| `T-DAEMON-02`: leaked client key | `SEC-PKI-01`: per-identity client certs with expiry/rotation/recovery | Valid cert works; logs record identity | Wrong-CA/expired/invalid cert is rejected | PKI inventory, test results; Security |
| `T-DAEMON-03`: broken SSH trust | `SEC-SSH-01`: SSH endpoints enforce host-key verification and individual accounts | Connection to trusted host key succeeds | Unknown host key blocked by client in lab | SSH client/server logs; IT/Platform |
| `T-DAEMON-04`: over-privileged CI | `SEC-CI-01`: PR jobs have no credentials or network paths to production daemons | Approved release job invokes target service | PR job cannot use prod Docker credentials/socket | CI secret mapping, runner ACLs; DevOps |
| `T-DAEMON-05`: socket mount | `SEC-SOCK-01`: apps/collectors cannot mount Docker socket outside time-bound exceptions | App runs via approved API/telemetry | Policy rejects unauthorized socket mounts | Manifests/inventory/admission; Platform |
| `T-DAEMON-06`: over-scoped admin client | `SEC-AUTHZ-01`: clients perform only needed actions via supported authorization layer | Approved command succeeds | Mutating/unauthorized commands denied | Authz plugin/proxy logs, test runs; Platform/SecOps |
| Overly broad management network | `SEC-NET-01`: management allowed only from allowlisted sources/subnets | Admin on VPN/bastion connects | Hosts outside subnet cannot reach listener | Firewall/security groups, flow tests; Network |
| Missing forensic trail | `SEC-AUDIT-01`: daemon changes record actor/time/resource | Test admin action correlates to event | Dropped logs or unowned pipeline triggers ops alert | SSH/mTLS/proxy logs, SIEM; SecOps |

Every row is a **sample requirement**, not an assertion of current compliance. Close requirements only with test results covering exact environment, daemon version, policy revision, identity, and execution date. In production networks, never run intrusive exploits or launch privileged containers to prove risk; use authorized test environments and read-only API checks to verify connectivity.

## 10. Layered Verification: Endpoints, TLS, Identity, API Authorization, and Audit

To prove a remote Docker daemon is protected, design **positive tests** (allowed behavior succeeds) and **negative tests** (forbidden behavior fails for the intended control reason). A connection failing because a service is stopped **does not prove** firewalls or mTLS are enforcing policy. Conversely, `/_ping` returning `OK` with a valid cert proves only one request path works, not that the client is restricted on other APIs.

### 10.1. Test Organization Rules

1. Execute against **authorized lab/staging daemons**, never probing endpoints outside administrative scope.
2. Pin **environment details**: FQDN/IP, port, source subnet, daemon/runtime version, firewall revision, server/client cert serials/fingerprints, and identity.
3. Record `expected` and `observed` per layer: no route, TCP blocked, TLS handshake failure, authn failure, HTTP request denied by policy, or API response success.
4. Use **low-impact endpoints/actions** like `/_ping` or `docker version` when testing channels. For dangerous authorization tests, use simulated environments or policy test harnesses rather than arbitrarily deleting/altering live containers.
5. Cross-check logs at **the enforcement point**: firewall/flows, SSH server, daemon TLS, proxy/authz, CI, and runtime events.

### 10.2. Example mTLS Check via Harmless Read Request

Assume test host `engine.internal.example` enforces mTLS on port 2376 with properly issued CA and client certificates. **Authenticated** test:

```bash
# Run only against an authorized lab endpoint.
# _ping is a simple informational request that creates/deletes no containers.
curl --fail --silent --show-error --max-time 5 \
  --cacert ./server-ca.pem \
  --cert ./approved-client.pem \
  --key ./approved-client-key.pem \
  https://engine.internal.example:2376/_ping
```

**Expected:** valid response (typically `OK`) if the service is up, certificate/trust chain/hostname match, firewalls allow traffic, and the daemon accepts the client identity. On failure, isolate whether DNS, TCP, certificates, TLS handshake, or daemon API failed before blaming policy.

Test **without presenting a client certificate**:

```bash
# Negative test: no client cert; must be rejected if mTLS is enforced.
curl --verbose --max-time 5 \
  --cacert ./server-ca.pem \
  https://engine.internal.example:2376/_ping
```

If mTLS is genuinely enforced, this request **must not receive a successful API response as a valid admin client**. Exact failure symptoms may be a TLS alert, handshake failure, or connection reset depending on the TLS stack—do not require one fixed HTTP status code. If re-tested from an **unlisted network** and TCP fails to connect, that proves the network layer blocked the source, **not directly that the daemon rejected the certificate**. Test both layers separately.

**Never use `curl -k` / `--insecure` or `DOCKER_TLS_VERIFY=0`** to force a failing TLS test to pass. Disabling verification exposes clients to spoofing and defeats server authentication. To test wrong-CA, expired, or wrong-hostname certs, use PKI/lab test artifacts rather than someone else's private keys or unauthorized endpoints.

### 10.3. Verifying SSH Host-Key Checking

Positive test: SSH Docker context to approved hostname and account with host key in trust store; `docker --context engine-admin-ssh version` succeeds.

Negative test: in a lab SSH environment, present a host key **mismatched** from what the client trusts and verify the client refuses to connect. Never disable `StrictHostKeyChecking` to pass tests, and never spoof production hosts. Evidence must include host-key verification outcomes, SSH auth logs, and Docker API events linked to the specific user/automation identity.

### 10.4. End-to-End Verification Matrix

| Test ID | Condition | Expected Outcome | Evidence Source |
| --- | --- | --- | --- |
| `VER-NET-POS` | Admin workstation on approved subnet | Reaches endpoint via approved protocol | Firewall flow/log + client result |
| `VER-NET-NEG` | Machine outside allowlist | Cannot reach daemon TCP/SSH | Network ACL/security group and flow result |
| `VER-TLS-POS` | Valid server CA, valid client cert | TLS verified and `_ping` succeeds | CLI/curl result, cert serial, daemon metadata |
| `VER-TLS-NOCLIENT` | No client certificate sent | Cannot invoke management API | TLS handshake/daemon outcome |
| `VER-TLS-BADCA` | Client cert signed by untrusted CA | Daemon rejects client | TLS error and trust policy revision |
| `VER-TLS-BADHOST` | Server cert mismatches hostname | Verifying client rejects endpoint | Client TLS verification output |
| `VER-SSH-HOSTKEY` | Unapproved changed host key | SSH client rejects connection | SSH logs and `known_hosts` policy |
| `VER-AUTHZ-POS` | Status-only client (via policy gateway) | Permitted API call succeeds | Authz decision + identity + request metadata |
| `VER-AUTHZ-NEG` | Same client requests out-of-role action in lab harness | Action denied with zero runtime impact | Authz decision + Docker events cross-check |
| `VER-SOCK-NEG` | Non-exempt app requests Docker socket mount | Admission/config policy rejects workload | Pod/manifest policy output and owner |
| `VER-AUDIT` | Approved test operation | Actor, target, timestamp, and outcome identified | Correlated SSH/mTLS/proxy + daemon events |
| `VER-ROTATION` | Switch to new client certificate | New credential works; revoked credential rejected per design | PKI change, trust config, negative tests |

**Never mark all tests PASS merely because `/_ping` succeeded once.** Network, certificate, and authorization settings can drift independently. When a layer cannot be tested due to missing access, mark `INCONCLUSIVE`, assign an owner and due date, and never assume safety.

## 11. Safe Operations: Inventory, Drift, Changes, and Recoverability

### 11.1. Minimum Daemon Configuration Profile

An operational inventory for reviews and incidents should capture:

| Field | Example Managed Content | Purpose |
| --- | --- | --- |
| `daemon_id / host` | Machine ID, service owner, environment | Know the exact host requiring protection |
| `listener` | `unix:///var/run/docker.sock`, management IP and TLS port if any | Detect unexpected new listeners |
| `network_policy` | Allowed sources, firewall/security group revision | Know who can reach the endpoint |
| `authn_method` | SSH or mTLS, CA/host-key trust | Distinguish authentication paths |
| `client_identity` | User/bot, certificate serial/fingerprint, or SSH account | Lifecycle and accountability tracking |
| `authorization` | Daemon access path, plugin/proxy policy revision | Confirm narrow permissions vs. full admin |
| `socket_access` | Group/user permissions, socket mounts/consumers | Lock down local and indirect paths |
| `change_owner` | Platform/Security + review cadence | Know who responds to drift or expiring certs |
| `audit_destination` | SSH/daemon/authz logs, SIEM/S3 per policy | Investigate and prove changes |
| `recovery` | Approved rollback commands/paths, out-of-band console | Avoid locking yourself out during TLS/SSH edits |

Never store private keys, passwords, or tokens inside inventory records. Certificate fingerprints/serials aid auditing, though internal metadata still needs appropriate access controls. In multi-node fleets, inventory per node and environment; a clean staging config does not prove production has no stray listeners.

### 11.2. Drift Signals to Detect

- Appearance of `tcp://0.0.0.0:<port>` or new undesigned TCP listeners.
- Docker service changing `tlsverify`/`tlscacert`/server cert outside change control, or switching from SSH-only to TCP.
- Firewalls/security groups opening app subnets or the Internet, or new routes bypassing bastions.
- Expired, lost, shared, or out-of-domain-CA client certs, or unapproved additions to CA trust bundles.
- New users added to the `docker` group, granted daemon-controlling `sudo`, or new workloads mounting the Docker socket.
- Docker context/CI variable changes pointing release jobs to the wrong environment's daemon.
- Authorization plugin/proxy going down, failing open, or bypassed via native sockets/ports.
- Audit logs disabled/dropped, losing actor attribution, or retention failing policy.

### 11.3. Embedding Checks into CI/IaC/GitOps for Host Config

When host config is managed via Infrastructure as Code or configuration management, review listeners, firewall allowlists, users/groups, client cert policies, and secret references before rollout. Test in staging to avoid conflicts between `daemon.json` and systemd startup flags. Deploy to production inside change windows only after config and negative tests pass.

Workflows must retain an **independent recovery path**: if swapping server certs/CAs breaks Docker CLI connectivity, platform engineers still need authorized out-of-band console/bastion access per policy. Never keep a shared emergency admin password on a wiki as a "rescue path."

### 11.4. Monitoring Certificates and Endpoint Health

Useful metrics include remaining certificate validity; client TLS handshake rejection rates by reason; unlisted daemon TCP listeners; SSH accounts with socket rights; unowned client certs; overdue exceptions; deploy jobs holding production daemon credentials; and time from alert to isolation. Metrics require a **denominator/scope**: "100% of daemons use TLS" is meaningless if inventory misses a host exposing an unauthenticated TCP API.

Do not page every TLS handshake failure as an intrusion. Expired certs or SAN mismatches right after rotation may be configuration issues, whereas sustained connection attempts from unfamiliar subnets alongside firewall edits demand security investigation. Maintain triage runbooks and clear alert owners.

## 12. Incident Response When a Daemon Endpoint or Credential Is Exposed

### 12.1. Distinguishing Incident Types

**Scenario A — Unprotected TCP endpoint appears:** Inventory detects the Docker Engine API listening on an unexpected interface. No evidence of caller abuse yet, yet **potential risk is high**; rapidly isolate network sources, collect audit/config evidence, and determine exposure duration.

**Scenario B — mTLS client private key leaked:** A client cert/key bundle is found in CI artifacts or on a compromised laptop. Assume the credential could be used **within its trust scope and network reach** until proven otherwise; swap trust or credentials appropriately, check daemons trusting that cert, and assess actual revocation capability.

**Scenario C — SSH identity abused:** An account with Docker socket rights logs in anomalously over SSH. Inspect SSH host/user auth logs, connections, keys/agents, Docker events, and workload changes rather than revoking one SSH key and assuming the node is untouched.

**Scenario D — App mounting the socket is compromised:** A web API is suspected of RCE inside a container holding a Docker socket mount. Expand investigation beyond the Pod: daemon operations, images, volumes, node filesystem, credentials, and co-located workloads may all be affected.

### 12.2. Phased Playbook

| Phase | Controlled Actions | Evidence / Exit Criteria |
| --- | --- | --- |
| **Confirm & triage** | Check listeners, host/environment, account/cert serial, reachability, and audit data | Distinguish misconfiguration from confirmed API invocation |
| **Contain** | Within authority, block rogue network paths, disable suspected SSH/credentials, halt suspect deploy jobs | Unauthorized path closed while keeping rescue admin path intact |
| **Preserve evidence** | Capture service configs, network flows, SSH/TLS/proxy logs, CI/registry events, image digests, Docker events, node/runtime telemetry | Timeline and scope established; avoid wiping logs or leaking private keys |
| **Determine impact** | Correlate credential validity window against API operations, container/volume/mount edits, secret access, co-located workloads | Know what actor did and which assets stay trustworthy vs. need replacement |
| **Revoke & recover identity** | Per platform capability: rotate client keys/cert trust/CA, SSH keys, registry/CI credentials, fix users/sockets/ACLs | Old cert or account rejected via verified negative tests |
| **Rebuild host/workloads** | From verified artifacts/images; if node compromise suspected, process node & credentials per IR | Host/daemon/workloads back to verified baseline, not just app restart |
| **Re-verify** | Re-run `VER-NET`, `VER-TLS`, `VER-SSH`, `VER-AUTHZ`, socket inventory, and audit checks | Fresh evidence tagged with policy revision, environment, and owner |
| **Lessons learned** | Update threat model, IaC controls, incident playbook, CI secret policy, rotation schedule | Preventive actions assigned with owners and due dates |

**Important:** A rootful daemon allows powerful host actions. If unintended actions occurred, closing the TCP listener or swapping certificates alone **does not prove the host is clean**; assess persistence, image/runtime tampering, and credential leaks within authorized investigative scope. At the same time, never assume root compromise solely from a single failed TLS handshake.

### 12.3. Designing Verified Rotation Without Locking Out Legitimate Access

Rotating server certs/CAs or SSH host keys requires schedules, client inventories, and recovery plans. Before cutting old trust, confirm authorized clients received new trust, notify owners, and capture positive test evidence. After the transition window, **remove old trust** and run negative tests proving old credentials no longer work. If your daemon config cannot revoke an individual client cert directly, use effective alternatives such as swapping the trust bundle/CA, tightening firewalls, or routing through a policy-enforcing identity gateway rather than claiming revocation merely because a file was deleted from a compromised laptop.

## 13. Capstone Exercise: Securing the Docker Daemon of a Release System

### 13.1. Context and Input Data

A platform team operates three Linux Docker Engine machines across `dev`, `staging`, and `prod`. Apps receive Internet traffic via reverse proxies. CI builds images, attaches SBOMs, scans for vulnerabilities, and pushes to a private registry; a release workflow deploys containers to the target host. The team uses Docker contexts on laptops and runners.

Initial discovery provides **assumptions needing verification**, not confirmed audit findings:

| ID | Initial Observation / Assumption | Questions to Investigate |
| --- | --- | --- |
| `F1` | Legacy docs list one server as `tcp://0.0.0.0:2375` | Does that listener still exist? Which networks reach it? Is TLS really absent? |
| `F2` | Admin workstations share one `docker-admin` account | Can real humans be attributed? How broad are Docker socket rights? |
| `F3` | Build runners hold `client.pem`/`key.pem` for a daemon | Which environment is the cert for? Can PR jobs read it? Is it shared with prod? |
| `F4` | Production docs note a TCP 2376 listener | Is `tlsverify` enabled with client cert checks? Does server cert have valid SANs? |
| `F5` | Firewall has a rule allowing "internal network" | Can app subnets reach the daemon? Are there public/NAT paths? |
| `F6` | An exporter inspects containers via a mounted Docker socket | Can it move to a read-only metrics API/service? What daemon rights does it hold? |
| `F7` | No alerts exist for `dockerd` listener changes or expiring certs | Who owns receiving and responding to alerts? |

**Exercise objective:** design a security improvement plan that preserves the release workflow. Do not apply changes directly to live production servers in the scenario. Run all check commands on **authorized lab systems**, marking unverified data as `Unknown`.

### 13.2. Learner Tasks

1. Draw trust boundaries: developer laptops, VPN/bastion, CI runners, private registry, Docker daemon, Unix socket, container workloads, and host filesystem.
2. Author at least **four threat scenarios** specifying actor, initial access, preconditions, path to daemon, assets, consequences, and confidence level. Distinguish network attack paths from mounted Unix socket paths.
3. For each environment, choose **SSH**, **mTLS**, or **no remote daemon API**; justify via actual workflow, PKI ops capacity, socket permissions, and application needs.
4. Design a **network allowlist matrix** by source, destination, port, environment, and owner. Never allow an entire app subnet simply because it resides inside the VPC.
5. Define a client credential issuance workflow: owner, CA, SAN/EKU, expiry, storage, rotation, incident revocation, and why shared client keys are forbidden.
6. Draft an authorization policy: who needs full daemon admin, who only metrics/logs, which CI jobs only build/push registry, and where a proxy/authorization plugin or higher-level API belongs.
7. Propose removing the exporter's socket mount; if temporarily blocked, document an exception with scope, owner, duration, compensating controls, and replacement plan.
8. Design at least **eight tests**: network allow/deny, mTLS with/without client cert, server hostname mismatch, SSH host-key mismatch, authorized/unauthorized API operations, rotation, and audit correlation.
9. Build a rollout plan covering inventory, staging, approved config backups, avoiding systemd/`daemon.json` conflicts, testing, canary, and independent recovery paths.
10. Write a response playbook for a leaked release runner `client-key.pem`; detail immediate actions, hosts to investigate, and how to prove revocation.

### 13.3. Target Architecture Suggestions (Reference Design)

- **`dev` host:** if local-only admin suffices, keep Unix socket with restricted host rights; if remote human admin is needed, use SSH contexts with individual accounts over the management network.
- **`staging` host:** use SSH or mTLS over management subnet with dedicated certs and test records mirroring production without sharing private keys.
- **`prod` host:** never open unauthenticated TCP. If the release system requires the HTTP Docker Engine API, enforce mTLS, bind listener solely to management IP, restrict firewall sources, govern certs, and add authorization/controlled deployment workflows. If SSH CLI suffices, prefer opening no Docker TCP listener.
- **CI untrusted PRs:** grant no production Docker socket, SSH agent/keys, mTLS credentials, or routes to production APIs. Build in isolated builders; only trusted release jobs deploy per policy.
- **Monitoring:** collect logs/metrics through permissioned observability pipelines; never mount rootful sockets into web UIs or public apps merely for status.
- **Auditing:** centralize SSH/mTLS/authorization connection logs, deploy jobs, and daemon events; correlate actor, image digest, host, and timestamp; alert on new listeners, expiring certs, and failed rotations.

These choices are **architectural suggestions**, not verified configurations of a live system. Confirm permissions, software/runtime versions, and tests in your exact environment.

### 13.4. Sample Engineering Ticket for One Requirement

```text
Requirement ID: SEC-DAEMON-01
Title: Remove unprotected Docker TCP API and enforce authenticated access
Threat IDs: T-DAEMON-01, T-DAEMON-02
Scope: production Docker Engine hosts
Implementation owner: Platform Engineering
Reviewer: Security Engineering

Requirement:
  Production Docker Engine MUST NOT accept unauthenticated or
  unencrypted remote management API requests. If TCP is required,
  it MUST be restricted to the approved management network and
  enforce TLS server verification and client certificate authentication.

Positive acceptance:
  Approved client from the management subnet can query /_ping
  over verified mTLS. A trusted release job can execute its approved
  deployment workflow through the intended authorization path.

Negative acceptance:
  Unapproved network source cannot reach the endpoint.
  Client without a valid certificate cannot query the Engine API.
  Client with an untrusted certificate cannot authenticate.
  Client with a certificate but no role for an operation is denied
  by the configured authorization service, if that role exists.

Evidence:
  Listener inventory, firewall revision, cert identity/serial,
  policy/authorizer revision, positive and negative test results,
  daemon/SSH/proxy logs, timestamp and reviewer approval.

Residual risk:
  Compromise of a trusted high-privilege client or deployment
  controller may still lead to host impact; monitor and rotate.

Status: OPEN - awaiting verified test evidence
```

**Preserve when migrating to other issue trackers:** control objective, scope, owner, per-layer policy, positive/negative tests, evidence sources, and residual risk. Filing a ticket does not mean the endpoint is secured yet.

### 13.5. Grading Rubric for the Exercise

| Criterion | Meets Expectations When |
| --- | --- |
| **Trust boundaries** | Covers client, network, daemon, socket, host, CI, and registry; never confuses Docker API with app HTTP |
| **Privilege assessment** | Recognizes rootful daemon power; distinguishes reachability, authn, encryption, authz, and audit |
| **Channel protection** | Chooses SSH/mTLS per workflow; verifies hostname/host keys; bans plaintext remote TCP |
| **Key protection** | Private keys excluded from images/Git/untrusted jobs; defines inventory/rotation/revocation |
| **Network restriction** | Routes and ports limited to management sources; out-of-allowlist tests fail for the right reason |
| **Authorization** | Never calls a client cert read-only without an authorizer; scopes privileges to tasks |
| **Bidirectional testing** | Includes allow tests, deny tests, and traceable audits; marks `INCONCLUSIVE` when evidence lacks |
| **Operations** | Includes rollout/rollback, drift detection, owners, rescue access, and incident playbook |

## 14. Common Mistakes and How to Avoid Them

| Mistake | Why It Creates Risk | Fix |
| --- | --- | --- |
| "API listens on port 2376 so it definitely uses TLS." | Port numbers are conventions, not configuration proof | Check `dockerd` options, TLS handshake, and negative auth tests |
| "TLS alone is enough; no firewall needed." | Leaked certs or misconfigs leave the endpoint exposed to attacks | Bind management IP and allowlist sources; check routes from app subnets |
| "A valid client cert only grants Docker view access." | mTLS authenticates; Docker API has no built-in per-cert CRUD split | Use an authorizer/gateway or narrow service API and test actions |
| "Disable verification to get past cert errors." | Clients can connect to rogue servers, losing peer authentication | Fix CA/SAN/hostname, rotation, and DNS; never use `--insecure` |
| "Just put a password on the Docker web UI." | Native sockets/APIs remain reachable via alternate paths | Close bypass paths; enforce authorization where the API executes |
| "SSH is encrypted, so share user `docker` across the team." | Destroys individual attribution and opens broad host privileges | Individual human/automation accounts, audits, minimal socket rights |
| "Port 2375 is closed so the Docker socket is safe." | Containers or local processes mounting the socket can still invoke the daemon | Audit socket owner/ACLs, bind mounts, runners, and workload privileges |
| "Rootless Docker needs no API controls." | Clients still control daemon user resources and can expose data | Maintain socket/TLS/SSH, network, identity, and audit protections |
| "Image scanned clean so give CI Docker host rights." | Scanners do not assess daemon privileges, sockets, or leaked keys | Separate CI build/release, isolated builders, minimal secrets |
| "Sharing one client key across automation is easier." | Cannot revoke/correlate individually on compromise; large blast radius | Dedicated certs per bot/environment, expiry, inventory, rotation |
| "Swapping the CA file guarantees a leaked cert is revoked." | Clients/daemons may still trust old CAs; revocation varies by stack | Verify active trust, coordinate rollout/retirement, run negative tests |
| "No Docker events means nobody called the API." | Events are not a complete HTTP API or caller-identity log | Combine SSH/mTLS/authz logs, network flows, and runtime audits |
| "`tlsverify` is in `daemon.json` so the daemon enforces it." | Startup flags can conflict; daemon may run different config or be down | Review systemd/flags, listeners, daemon metadata, and runtime tests |
| "A localhost listener cannot be reached by anyone else." | Local processes, tunnels, or host-networked workloads can still connect | Control local access/tunnels, prefer Unix sockets, close unneeded TCP |
| "Just block public Internet; the internal network is trusted." | CI, workloads, and user laptops on internal networks hold distinct trust levels | Segment subnets, enforce source/dest ACLs, identities, and functions |
| "If a key leaks, just delete the container." | Credentials remain reusable and the node may already be altered | Revoke trust/credentials, investigate host, rebuild from trusted sources |

## 15. Checklist for Design Reviews, Implementation, and Periodic Audits

- [ ] Every Docker daemon has a documented owner, environment, rootful/rootless mode, listener inventory, and management method.
- [ ] Zero **unauthenticated/unencrypted** administrative Docker Engine TCP APIs exist on unauthorized network paths.
- [ ] When TCP API is unneeded, daemons use only Unix sockets or controlled SSH management.
- [ ] When TCP is required, listeners bind only to management IPs and enforce mTLS with valid server/client certs, SAN/CA trust, and `tlsverify`.
- [ ] Firewalls/network ACLs enforce source–destination–port rules; tested from both allowed and disallowed networks.
- [ ] Port 2376, cert presence, or TLS handshakes alone are never treated as API authorization proof.
- [ ] Audited Unix socket rights, `docker` group, `sudo`, socket mounts, runtime proxies, and indirect access paths.
- [ ] SSH host-key verification is never bypassed; accounts, MFA/bastion, and SSH agents/keys are identity-governed.
- [ ] CA private keys stay inside PKI; server/client private keys have owners, secret storage, file permissions, expiry, and rotation schedules.
- [ ] Server certs have matching endpoint SANs; client certs carry proper auth purposes and per-identity issuance.
- [ ] Client key exposure playbook exists, covering actual revocation capability and negative tests proving old credentials fail.
- [ ] When read-only or restricted ops are required, an authorizer/proxy/service API blocks bypasses to native daemon APIs/sockets.
- [ ] Untrusted CI/PR jobs receive zero production credentials, SSH agents, Docker sockets, or management network paths.
- [ ] Build and release use separate identities; provenance/SBOM/scans/signatures bind to digests; release jobs hold only needed daemon rights.
- [ ] Negative tests cover missing/bad client certs, server hostname mismatch, disallowed networks, bad SSH host keys, and out-of-role API calls.
- [ ] Tests record `environment`, `identity`, `policy_revision`, `expected`, `observed`, `timestamp`, `owner`, and evidence links; failures without root cause never pass.
- [ ] Audits correlate SSH/mTLS/authz identities with admin actions and container changes; logs are protected and owned.
- [ ] Alerts fire on new listeners, firewall drift, expiring certs, unowned client credentials, unapproved socket mounts, and `dockerd` config edits.
- [ ] Before editing daemon config, checked systemd `-H` vs. `daemon.json` conflicts, prepared canary/maintenance plan, and verified independent recovery path.
- [ ] IR playbooks cover network isolation, evidence preservation, key/CA rotation, node/workload triage, trusted image recovery, and re-verification.
- [ ] Threat model is updated whenever CI/runners, registries, SSH/PKI, Docker versions, firewalls, host topology, or socket rights change.

## Conclusion

**Securing a remote daemon means protecting a high-privilege administrative interface**, not merely turning on HTTPS on a TCP port. Secure design begins by **reducing exposure**: do not open Docker TCP APIs unless necessary; govern local sockets; choose SSH with host-key verification where fitting or well-governed mTLS when an HTTP API is mandatory. Follow by **constraining networks, identities, and allowed operations**, separating CI builds from releases, protecting private keys, monitoring daemons/nodes, and rehearsing credential leaks.

In `DEVSECOPS_CONTAINER_SECURITY`, risk is considered mitigated only once requirements are **verified in target environments**: authorized users connect and perform scoped tasks; disallowed networks, missing certs, or excess privileges are blocked; changes are traceable; certs rotate; and incidents trigger node-scope response. **Authentication, encryption, and access restriction must operate together**, tested regularly and updated as container infrastructure evolves.