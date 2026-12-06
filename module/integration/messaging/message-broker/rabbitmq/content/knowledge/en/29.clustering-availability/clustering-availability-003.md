# Erlang Cookie and Inter-Node Authentication

> **Chapter:** Clustering and Availability  
> **Scope:** RabbitMQ clusters running on Linux, Docker, Kubernetes, or Windows; covering Erlang distribution, shared secret (Erlang cookie), node naming and network configuration, file permissions, inter-node TLS, troubleshooting, and secret management/rotation procedures. Relates to Java/Spring AMQP to distinguish application connection security from internal cluster security.

## 1. Scenario: Three RabbitMQ Nodes Cannot Form a Cluster

An order-processing system has three RabbitMQ nodes `rabbit@rmq1`, `rabbit@rmq2`, `rabbit@rmq3`. Every node starts and AMQP port `5672` accepts connections from the Java application, yet clustering operations or `rabbitmqctl cluster_status` fail with:

```text
TCP connection succeeded but Erlang distribution failed
Authentication failed ... please check the Erlang cookie
```

This error is not caused by AMQP user passwords, vhosts, or queue permissions. RabbitMQ is built on **Erlang/OTP**; RabbitMQ nodes and most command-line tools communicate using the **Erlang distribution protocol**. That protocol includes an authentication step between Erlang nodes based on the **Erlang cookie**: a shared secret string that all parties must know.

If one node starts with an auto-generated random cookie while the other two use an automation-provisioned cookie, all three brokers can serve AMQP independently yet **cannot authenticate each other to form a cluster**.

### Learning Objectives

After this lesson, learners will be able to:

1. Describe what the Erlang cookie is and when RabbitMQ uses it.
2. Distinguish the node/CLI cookie from AMQP usernames/passwords, TLS certificates, and `configure/write/read` permissions.
3. Locate the cookie on Linux, Docker/Kubernetes, and Windows, along with ownership/permission requirements.
4. Provision **one secure cookie per cluster** from a secret store without hard-coding it in source code.
5. Explain why matching cookies **are not enough** for clustering: node names, DNS, EPMD, distribution ports, and TLS must also be compatible.
6. Use diagnostic commands that do not expose the cookie to pinpoint why CLI/cluster authentication fails.
7. Plan cookie rotation upon compromise without causing split cluster state or data loss.
8. Design test cases for failover, file permissions, network connectivity, and Java/Spring AMQP applications.

## 2. Distinguishing Three Connection and Authentication Layers

A RabbitMQ deployment typically involves three connection groups:

| Connection | Example | Primary auth mechanism | Does the Erlang cookie apply? |
| --- | --- | --- | --- |
| **Application → broker** | `RabbitTemplate` publishing to an exchange, `@RabbitListener` consuming a queue | AMQP SASL username/password, OAuth token, or TLS client certificate as configured | **No** |
| **Node → node** | `rabbit@rmq2` communicating with `rabbit@rmq1` | Erlang distribution with **shared cookie**; optionally hardened with TLS | **Yes** |
| **CLI → RabbitMQ node** | `rabbitmqctl`, `rabbitmq-diagnostics`, `rabbitmq-queues` | Erlang distribution with cookie, exact node name/network, and TLS if enabled | **Yes** |
| **HTTP Management API** | Browser, `rabbitmqadmin` | HTTP authentication/authorization per management config | **Does not use the cookie** for HTTP API |

Spring Boot example:

```yaml
spring:
  rabbitmq:
    addresses: rmq1.internal:5671,rmq2.internal:5671,rmq3.internal:5671
    virtual-host: orders
    username: orders_producer
    password: ${RABBITMQ_APP_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
```

`spring.rabbitmq.username/password` are **application-to-AMQP-listener** credentials, **not the Erlang cookie**. Changing them will not fix two RabbitMQ nodes failing to authenticate each other; conversely, changing the cookie does not alter AMQP users.

### Distinguishing the Cookie from Other Security Components

- **Erlang cookie:** shared secret used by Erlang distribution to authenticate peers/CLIs.
- **AMQP password:** authenticates a user/service account inside RabbitMQ; governed by vhost permissions.
- **Client TLS (`5671`):** encrypts and authenticates the application → broker channel.
- **Inter-node distribution TLS:** encrypts and verifies peers on the Erlang distribution channel between nodes and CLIs.
- **mTLS certificates:** certificate-based authentication on flows where enabled.
- **Quorum queue replication:** ensures data safety by majority, **not** a substitute for inter-node authentication.

The cookie only proves the other side knows the same shared secret; it **does not grant fine-grained authorization** per queue, vhost, or node role.

## 3. How Does Erlang Distribution Authenticate Using the Cookie?

Conceptually:

1. Node A needs to contact node B, e.g., `rabbit@rmq2`.
2. A resolves B's hostname and queries **EPMD** (Erlang Port Mapper Daemon) on B for its distribution port.
3. A connects to B's Erlang distribution listener.
4. During the authentication challenge/response handshake, both sides prove possession of **the same cookie**, rather than using AMQP username/password.
5. Only after authentication and protocol checks succeed do the Erlang nodes establish a distribution link.

```mermaid
sequenceDiagram
    participant A as rabbit@rmq1
    participant DNS as DNS / hostname resolver
    participant E as EPMD on rmq2:4369
    participant B as rabbit@rmq2:25672
    A->>DNS: Resolve rmq2
    DNS-->>A: IP of rmq2
    A->>E: Ask distribution port for node rabbit
    E-->>A: Distribution port
    A->>B: Establish distribution connection
    A<->>B: Erlang cookie challenge/response
    alt Cookie and protocol compatible
        B-->>A: Peer accepted
    else Wrong cookie or incompatible mode
        B-->>A: Authentication/protocol failed
    end
```

**The cookie is not a TLS key:** although the protocol avoids transmitting the raw cookie like a plaintext AMQP password, standard Erlang distribution **does not encrypt all traffic**. If inter-node traffic crosses an untrusted network, configure **distribution TLS** and firewalls per RabbitMQ guidance.

### The Cookie Is a Highly Sensitive Shared Secret

RabbitMQ uses **the same cookie across all members of a cluster**. Any process holding the valid cookie, reachability to the distribution port, and a compatible Erlang environment can authenticate at the **Erlang distribution layer**, which carries broad control capabilities. Therefore treat the cookie as a **high-privilege secret**, not merely a "password to join a cluster."

Never reuse the same cookie across development, staging, and production. Reuse expands the attack surface: a less-hardened environment could leak the shared secret of a critical one.

## 4. Cookie Format and Three Vital Rules

Per RabbitMQ documentation, an Erlang cookie is an **alphanumeric** string up to **255 characters** long. In practice, generate a **high-entropy random string**, such as 64 hex characters created by a CSPRNG, and distribute it to all cluster members.

| Rule | Reason |
| --- | --- |
| **Identical across all nodes of the same cluster** | Peers need the same shared secret to authenticate |
| **Different across independent clusters** | Limits blast radius if one environment is compromised |
| **Never exposed in logs, Git, shell history, or images** | The cookie grants privileged access to Erlang distribution |
| **File readable only by its owner** | Reduces risk of other users/containers reading the cookie |
| **Stable across restarts and pod replacements** | A node restarting with a different cookie cannot rejoin the cluster |
| **CLI has the right cookie** | `rabbitmqctl` spawns a temporary Erlang node to talk to the broker |

Never pick a guessable word like `rabbitmq` or copy a sample secret from documentation. Never let nodes auto-generate cookies independently hoping they will synchronize with peers.

### Auto-Generated Cookies When No File Exists

If the Erlang VM cannot find a cookie file at the effective user's location, it may generate a random cookie at node startup. This is convenient for **a single learning broker**, but dangerous for a cluster:

```text
rmq1 -> cookie X (auto-generated)
rmq2 -> cookie Y (auto-generated)
rmq3 -> cookie Z (auto-generated)

Broker processes can run individually.
Inter-node authentication: X != Y != Z -> failure.
```

The solution is to **provision the cookie before first startup** from a single secret source in your deployment; never edit it casually once nodes hold data.

## 5. Cookie Locations on Linux/Unix and CLI Tools

On Linux/Unix, common paths are:

| Process | Effective user | Common path |
| --- | --- | --- |
| RabbitMQ server | `rabbitmq` | `/var/lib/rabbitmq/.erlang.cookie` |
| CLI run as `rabbitmq` | `rabbitmq` | `/var/lib/rabbitmq/.erlang.cookie` |
| CLI run as user `alice` | `alice` | `/home/alice/.erlang.cookie` |
| CLI run as `root` | `root` | `/root/.erlang.cookie` |

These are **typical defaults**, not mandatory across all images or deployments. When the service's home directory changes, Erlang looks elsewhere. A command run via `sudo` may also use a different home than the service account.

### Checking Without Exposing the Cookie

```bash
# Run on a test node with appropriate privileges:
rabbitmq-diagnostics erlang_cookie_sources

# Inspect where the RabbitMQ service file is typically stored:
sudo ls -l /var/lib/rabbitmq/.erlang.cookie
sudo stat /var/lib/rabbitmq/.erlang.cookie

# Run a CLI command as the rabbitmq effective user:
sudo -u rabbitmq rabbitmq-diagnostics ping
```

`erlang_cookie_sources` reports the file path used by the **CLI**, the effective user, home directory, and any override sources. It **does not print the raw cookie**. Read its output to verify whether the CLI is reading from a different account's cookie than the server.

**Never run `cat /var/lib/rabbitmq/.erlang.cookie` to paste the cookie into tickets or CI logs.** Nor should you ask someone else to send cookie contents in chat for troubleshooting.

### UNIX Ownership and Permissions

Common requirement: file owned by the RabbitMQ user with mode `0600` (owner read/write only). Example commands **only on managed test hosts**:

```bash
sudo chown rabbitmq:rabbitmq /var/lib/rabbitmq/.erlang.cookie
sudo chmod 600 /var/lib/rabbitmq/.erlang.cookie
sudo stat -c '%U %G %a %n' /var/lib/rabbitmq/.erlang.cookie
```

If owned by root and unreadable by RabbitMQ, the node may fail to start or use the wrong cookie source. If permissions are `0644`, other users may read the secret and Erlang can reject overly permissive files. Grant only minimal permissions.

**Only adjust permissions when you know the file belongs to the target node.** Never overwrite an active file or alter cookie contents on a running cluster member to try your luck.

## 6. Provisioning the Cookie Securely Before Building the Cluster

The authoritative source should be an **approved secret manager, orchestrator secret, or provisioning system**. Sample workflow:

1. Generate the cookie using a CSPRNG **once per cluster**.
2. Store it in a secret store with ACLs and auditing, never in a repository or Spring `application.yml`.
3. Provision the exact same value to the path/source used by all RabbitMQ nodes **before startup**.
4. Set strict ownership and file permissions; verify the file contains no unexpected characters or trailing whitespace.
5. Verify every node uses the same secret version without printing contents to logs.
6. Ensure CLI automation also has secure access to the cookie.
7. Start the cluster and verify membership via CLI.

Example of **generating a new secret on a secure provisioning host**, rather than independently on each node:

```bash
# CSPRNG generating 64 hex characters. Run ONCE per cluster.
# Illustrative example; store the output directly in a secret store.
umask 077
openssl rand -hex 32
```

**In production, never print secrets to stdout.** Use your secret manager's API to handle bytes directly. The command above illustrates entropy/length, **not a complete runbook**.

### Provisioning the File via Protected Automation

If a configuration agent receives the secret securely at `/run/secrets/rabbitmq-cookie`:

```bash
# Agent fetched the secret over a secure channel; source file has restricted ACLs.
sudo install -o rabbitmq -g rabbitmq -m 0600 \
  /run/secrets/rabbitmq-cookie \
  /var/lib/rabbitmq/.erlang.cookie

# Verify owner/mode without reading contents:
sudo stat -c '%U:%G %a %n' /var/lib/rabbitmq/.erlang.cookie
```

Perform these steps **before starting a new node for the first time** or per an approved rotation procedure. Deployment accounts need rights to write the destination file, while AMQP application users **do not** need access to view the cookie.

### Why Avoid Passing the Cookie on the Command Line?

Passing the secret via flags like `--erlang-cookie ...` or Erlang runtime `-setcookie ...` can expose the secret in process lists, shell history, or deployment logs. RabbitMQ notes these are the **least secure options** and should not be used by default.

Likewise, environment variables can leak via pod specs, crash reports, or config-monitoring systems if poorly managed; use controlled secret injection and restrict who can inspect process environments.

## 7. Docker: The Cookie Is Part of Deployment Configuration

Community RabbitMQ Docker images support the `RABBITMQ_ERLANG_COOKIE` environment variable to set the cookie. When running multiple containers in one cluster, **every container must receive the same secret**; containers in other clusters must use different secrets.

Conceptual Docker Compose configuration for **one test node**, injected by an orchestrator/secret store with no hard-coded value:

```yaml
services:
  rmq1:
    image: rabbitmq:4-management
    hostname: rmq1
    environment:
      RABBITMQ_NODENAME: rabbit@rmq1
      RABBITMQ_ERLANG_COOKIE: ${RABBITMQ_ERLANG_COOKIE:?set-securely}
    volumes:
      - rmq1_data:/var/lib/rabbitmq
    networks:
      - rmq_internal

volumes:
  rmq1_data:

networks:
  rmq_internal:
    internal: true
```

This is **not a complete cluster**: you must run additional nodes with distinct nodenames/DNS, the same cookie, peer discovery or join configuration, and appropriate network/port rules. Do not copy directly to production; pin specific image versions, manage secrets, volumes, and health checks per your platform.

**Common volume issue:** a new container receives a new cookie, while the `/var/lib/rabbitmq` volume retains the old cookie. If the image/entrypoint does not overwrite the file as expected, the effective cookie may **differ from the new secret**. Inspect each node directly and follow your specific image/operator behavior; never delete volumes just to "make errors go away."

### File-Mounted Secrets Beat Manifest Exposure

You can mount a secret to a separate file and use controlled init/provisioning logic to copy it to the cookie path with mode `0600`, unreadable by other containers. However, **the image entrypoint may manage the cookie file itself**; mounting read-only at the target path while the entrypoint tries to write it can fail startup. Test end-to-end with your exact image/version.

## 8. Kubernetes: Same Secret and Stable Identity Across All Pods

In Kubernetes, RabbitMQ clusters commonly run via **StatefulSet** or the **RabbitMQ Cluster Operator** to obtain stable pod names, DNS, and persistent volumes.

```mermaid
flowchart TB
    S[(Secret store / Kubernetes Secret)] --> P0["rabbitmq-0 (cookie C)"]
    S --> P1["rabbitmq-1 (cookie C)"]
    S --> P2["rabbitmq-2 (cookie C)"]
    P0 <-->|Erlang distribution| P1
    P1 <-->|Erlang distribution| P2
    P0 <-->|Erlang distribution| P2
```

In a self-managed model (not a complete manifest), pods can read the same Kubernetes Secret:

```yaml
# Pod template fragment, not a full StatefulSet.
spec:
  containers:
    - name: rabbitmq
      image: rabbitmq:4-management
      env:
        - name: RABBITMQ_ERLANG_COOKIE
          valueFrom:
            secretKeyRef:
              name: rabbitmq-cluster-cookie
              key: cookie
```

**Never commit cookie values into manifests.** Kubernetes Secrets require least-privilege RBAC, encryption at rest per policy, auditing, and restricted `get/list/watch` access on secrets. Never confuse base64 encoding with encryption.

If using the **RabbitMQ Cluster Operator**, let the operator manage the secrets, identities, and cluster lifecycle within its scope; do not manually override Secrets or environment variables owned by the operator. In real operator deployments, verify how credentials/cookies are managed and rotated according to your **operator version**.

### Conditions Not Solved by the Cookie

- `RABBITMQ_NODENAME` must be unique, typically using the pod's FQDN.
- Pod DNS and headless Service must resolve stably before the broker starts.
- `RABBITMQ_USE_LONGNAME=true` if using FQDNs/long node names.
- Nodes must reach each other on EPMD/distribution ports per network policy.
- PVCs must not be mismatched when pods reschedule.
- Peer discovery or cluster formation must be configured separately.
- Networking must be stable enough for quorum queue/metadata replication.

A pod with the right cookie whose hostname resolves to an old pod still cannot join the cluster. Never "fix" it by deleting data from a pod holding a quorum queue member without assessing the impact.

## 9. Windows: Service Account vs. CLI User Cookies

On Windows, RabbitMQ can run under a **Windows service account**. A CLI invoked from an administrator's interactive session may look for the cookie in a **different profile folder**, causing the node to run normally while `rabbitmqctl.bat` fails authentication.

Common locations:

| Process | Common location |
| --- | --- |
| RabbitMQ Windows service running as system profile | `C:\Windows\System32\config\systemprofile\.erlang.cookie` |
| Interactive user CLI | `%USERPROFILE%\.erlang.cookie` |
| Other Windows configurations | Per `HOMEDRIVE`/`HOMEPATH` or the service's actual profile |

Exact paths depend on account, Erlang version, and service environment. Consult the RabbitMQ Windows guide for your version to confirm paths; **do not assume all cookie files live in one profile**.

Example diagnostic commands:

```powershell
rabbitmq-diagnostics.bat erlang_cookie_sources
rabbitmq-diagnostics.bat ping
rabbitmqctl.bat cluster_status
```

If the interactive user CLI uses a different cookie than the broker service, **synchronize the correct secret** per an approved procedure, applying Windows ACLs restricted strictly to required identities. Never make the file world-readable or copy it into a shared folder as a quick workaround.

## 10. Node Names and DNS: Same Cookie Can Still Fail to Connect

RabbitMQ node names follow `prefix@hostname`:

```text
rabbit@rmq1
rabbit@rmq2
rabbit@rmq3

or with long names:
rabbit@rmq1.messaging.svc.cluster.local
rabbit@rmq2.messaging.svc.cluster.local
rabbit@rmq3.messaging.svc.cluster.local
```

Members must use **unique node names**, hostnames resolvable **from every node**, and uniform **short names** or **long names**.

Example environment settings for FQDNs:

```bash
export RABBITMQ_NODENAME='rabbit@rmq1.messaging.svc.cluster.local'
export RABBITMQ_USE_LONGNAME=true
```

When invoking CLIs against long-named nodes, also run the CLI in longnames mode (e.g., `--longnames` or `RABBITMQ_USE_LONGNAME=true` per tool).

**Never rename a node just to fix a cookie mismatch.** Changing a node name once data and membership exist can require separate migration/cluster recovery steps. First verify DNS, exact running node names, and cookie sources.

### Checking Node Names and Hostname Resolution

```bash
# From a test admin environment:
rabbitmqctl cluster_status
rabbitmq-diagnostics resolve_hostname rmq2
rabbitmq-diagnostics resolver_info

# Check OS DNS on the corresponding host:
getent hosts rmq2
```

Some `rabbitmq-diagnostics` commands depend on version and flags; run `rabbitmq-diagnostics help <command>` to verify. Simply being able to `ping` an IP does not mean Erlang can resolve the node name. Check DNS search paths, shortname/longname mode, and Erlang's hostname resolver.

## 11. EPMD, Distribution Port, and Firewalls

When an Erlang node connects to a peer, it contacts EPMD and then connects to the Erlang distribution listener.

| Common port | Function | Direction / scope |
| --- | --- | --- |
| **4369/TCP** | EPMD on target node | Only from cluster nodes and authorized CLI hosts |
| **25672/TCP** | Default Erlang distribution server port | Only between peers and trusted CLI admin hosts |
| **35672–35682/TCP** | Default CLI distribution client port range | Per actual admin topology/connection direction |
| **5672/TCP** | Plaintext AMQP client | Authorized apps/infrastructure only; prefer TLS where required |
| **5671/TCP** | AMQPS TLS client | Authorized apps/infrastructure only |
| **15672/TCP** | Management UI/API when plugin enabled | Restricted to management network |
| **6000–6500/TCP** | RabbitMQ Streams replication when using Streams | Only when required by workload/protocol |

The default distribution port usually equals **AMQP listener port + 20000**, so `5672 + 20000 = 25672`. It can be changed via `RABBITMQ_DIST_PORT` or distribution listener config. A large share of `nodedown` errors stem from DNS, firewalls, wrong ports, or inconsistent cookie/TLS modes.

```mermaid
flowchart LR
    N1[rabbit@rmq1] -->|EPMD 4369| E2[EPMD rmq2]
    E2 -->|Port discovery| N1
    N1 -->|Distribution 25672| N2[rabbit@rmq2]
    C[Approved CLI host] -->|4369 / distribution| N2
    APP[Spring AMQP] -->|AMQP 5671| N2
```

**Never expose `4369`/`25672` to the public Internet.** The cookie is a high-impact shared secret; firewall/NetworkPolicy restrictions on source IP/subnet are mandatory defense-in-depth even with a strong cookie.

### Checking EPMD

```bash
# Run on the node host in a lab:
epmd -names

# Expected example:
# epmd: up and running on port 4369 with data:
# name rabbit at port 25672
```

If EPMD returns the right port yet Erlang distribution authentication still fails, check cookies, short/long names, TLS, and runtime config; **do not assume the firewall is the sole suspect**.

## 12. Creating a Cluster: The Cookie Is Necessary, Not a Join Action

A RabbitMQ node sharing its peer's cookie **does not automatically become a cluster member** just by seeing peers on the network. The cluster still needs a **cluster formation / peer discovery** mechanism or a supported join command.

```mermaid
flowchart TD
    C[Same Erlang cookie on all nodes] --> DNS{Node names / DNS valid?}
    DNS -->|No| F1[Cluster cannot form]
    DNS -->|Yes| NET{EPMD + distribution reachable?}
    NET -->|No| F2[Cluster cannot form]
    NET -->|Yes| TLS{Distribution TLS modes compatible?}
    TLS -->|No| F3[Protocol/handshake failure]
    TLS -->|Yes| JOIN{Peer discovery or join_cluster?}
    JOIN -->|Not configured| SOLO[Standalone RabbitMQ nodes]
    JOIN -->|Configured| CL[(Cluster membership)]
```

### Manual Join Is Only for Labs or Documented Recovery

Per official guidance for RabbitMQ **4.1 and above**, a **fresh node with no data to preserve** can join a cluster:

```bash
# Only on fresh node rmq2 eligible to join:
rabbitmqctl join_cluster rabbit@rmq1

# Verify from an authorized admin node:
rabbitmqctl cluster_status
```

Older versions may require different `stop_app`/`reset`/`start_app` steps. **Never copy old procedures onto a newer version or vice versa** without reading the matching documentation.

**Data warning:** joining a node that already contains data into another cluster can discard or conflict with existing data state. `reset` is a **destructive** operation; **never use `reset` to fix a cookie mismatch** if the node holds queues, quorum replicas, or metadata worth keeping. Production should use automated peer discovery and an appropriate operator.

### Verify the Cluster Instead of Guessing

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics status
rabbitmq-diagnostics ping
```

`cluster_status` must list the exact expected members; `ping` only indicates a local/target node responds. Even after successful clustering, **quorum queue replica counts** and data availability must be checked separately.

## 13. The CLI Is Also a Temporary Erlang Node

When you invoke `rabbitmqctl`, the tool starts a temporary Erlang node to connect to the target RabbitMQ node. Therefore:

- The CLI must use the right cookie.
- The CLI must resolve the target node name accurately and use matching short/longname mode.
- The CLI must be able to reach EPMD/the distribution port.
- If **distribution TLS** is enabled, the CLI must also be configured for TLS—not just the server nodes.
- The user running the CLI may have a different `$HOME` than the RabbitMQ service account.

### An Ordered Diagnostic Approach

1. Identify the user running the CLI and which cookie path it will use.
2. Verify the file exists, is readable, and permissions are not overly broad.
3. Verify the exact target node name `rabbit@hostname`.
4. Check DNS from the CLI host to the target node.
5. Check EPMD and distribution port reachability from the admin subnet.
6. Verify the CLI's TLS mode matches the node.
7. Only after those pass, investigate a cookie value mismatch through secure procedures.

Example:

```bash
whoami
rabbitmq-diagnostics erlang_cookie_sources
rabbitmq-diagnostics -n rabbit@rmq1 ping
rabbitmqctl -n rabbit@rmq1 cluster_status
```

Depending on the environment, `sudo rabbitmqctl` can change the effective home/cookie file. Prefer running as the authorized service user, or provision the cookie to the CLI identity securely; never pass secrets via `--erlang-cookie` as it risks leaking them.

### Common Error Messages

```text
epmd reports node 'rabbit' running on port 25672
TCP connection succeeded but Erlang distribution failed
Authentication failed ... please check the Erlang cookie
```

This is a strong indicator of a **cookie mismatch or protocol/authentication failure**, though node names and TLS still need checking. Some versions log `Invalid challenge reply` or `Connection attempt from disallowed node` when a peer presents a different cookie.

## 14. When Cookies Mismatch: Safe Troubleshooting

Never solve this by grabbing the secret from node A and pasting it into `--erlang-cookie` on machine B. Distinguish among **wrong file**, **wrong value**, **wrong permissions**, and **wrong environment**.

| Symptom | Hypothesis | Safe check |
| --- | --- | --- |
| CLI `ping` fails while node handles AMQP | CLI user reads a different cookie than server | `erlang_cookie_sources`, effective home, owner/mode |
| Two new nodes fail to join | Different cookies or missing peer discovery | Check secret versions and join/cluster logs |
| Log `Invalid challenge reply` | Peer using wrong cookie | Compare secret identity/metadata in secret store; do not log values |
| `TCP connection succeeded but distribution failed` | Cookie mismatch or wrong TLS/longname | Check cookie, TLS mode, and nodename |
| `epmd` returns no node name | Broker not started or EPMD/distribution issue | `epmd -names`, listener logs, network |
| `nodedown` from another subnet | DNS/firewall/TLS/EPMD | Check resolution and ports in the right direction |
| Node startup fails reporting cookie file inaccessible | Wrong permissions/ownership/volume mount | `stat`, user ID, container securityContext |
| Node restarts and fails to rejoin | New secret differs from previously used cookie | Check secret rollout, PVC, entrypoint |
| CLI as root fails, CLI as rabbitmq passes | Two different home/cookie files | Run as proper user, distribute CLI credentials securely |
| Network partition after update | Unsynchronized cookie/TLS/node config | Rollout plan, compare config versions and peer health |

### Comparing Cookies Without Exposing Values

Prefer **secret manager metadata**: verify all nodes reference the same approved secret object/version. If actual files must be compared, perform the comparison **inside a secured environment** and output only **match/mismatch**, never printing the raw cookie, persistent secret hashes, or files to public log systems.

In security incidents, a cookie copy or secret hash pasted into a ticket or public chat can persist outside protected boundaries. Never attach cookie files to bug reports.

## 15. Cookies Do Not Encrypt Connections: Inter-Node TLS

The Erlang cookie only handles **authentication** for Erlang distribution. In clusters operating on networks requiring strong protection, RabbitMQ supports **TLS for inter-node and CLI communication**.

### Two Separate TLS Streams

```mermaid
flowchart TB
    J[Java / Spring AMQP] -->|AMQPS listener TLS, typically 5671| R1[Node rmq1]
    R1 <-->|Erlang distribution TLS| R2[Node rmq2]
    R2 <-->|Erlang distribution TLS| R3[Node rmq3]
    ADMIN[Trusted CLI] -->|Erlang distribution TLS| R1
```

Configuring `listeners.ssl.default` or `spring.rabbitmq.ssl.enabled=true` protects the **AMQP client link**, **not inter-node RabbitMQ traffic**. Inter-node TLS requires dedicated Erlang runtime settings, certificates/CAs, and matching CLI configuration.

### Directional Configuration for Inter-Node TLS

RabbitMQ documents enabling Erlang distribution TLS using the runtime flag `-proto_dist inet_tls`, TLS options, or a centralized config file.

**Illustrative config-variable example** (paths/CAs/certs are valid only once actually provisioned):

```bash
# /etc/rabbitmq/rabbitmq-env.conf — variables below illustrate the concept.
SERVER_ADDITIONAL_ERL_ARGS="-proto_dist inet_tls -ssl_dist_optfile /etc/rabbitmq/inter_node_tls.config"

# The CLI must also use TLS distribution:
RABBITMQ_CTL_ERL_ARGS="-proto_dist inet_tls -ssl_dist_optfile /etc/rabbitmq/inter_node_tls.config"
```

In some Erlang/OTP versions or installation layouts, paths to Erlang's `ssl` application and extra certificate parameters are required. `inter_node_tls.config` must follow **the exact inter-node TLS docs for your RabbitMQ/Erlang version**; those two lines alone **do not constitute a complete TLS deployment**.

Checks to perform:

1. Certificates/keys securely provisioned to every node and authorized CLI host.
2. Trusted CA bundle, unexpired certificates, and hostname/identity verification matching policy.
3. All nodes use the same distribution TLS mode and compatible settings.
4. CLIs also enable TLS distribution; otherwise `rabbitmqctl` can fail even with the right cookie.
5. EPMD/distribution ports remain restricted to private networks/allowlists; TLS does not replace firewalls.
6. Enable logging/alerts for TLS handshake failures, expiration, and node disconnects.
7. Maintain a tested rolling deployment plan; switching nodes piecemeal from plaintext to TLS can break cluster communication.

### Authentication Is Not Granular Authorization

Even with distribution TLS/mTLS, **the cookie must still match** per Erlang distribution requirements. TLS adds confidentiality, integrity, and peer verification as configured; it does not replace cluster membership or RabbitMQ policy permissions.

## 16. When to Rotate the Cookie? Risks and Lifecycle

Times to consider rotation:

- The cookie leaked in Git, logs, CI artifacts, shell history, or out-of-scope backups.
- An unauthorized person gained access to the secret.
- Staging accidentally shared the same secret as production.
- Organizational policy mandates periodic rotation and an approved runbook exists.
- The secret store/credential-provisioning pipeline was compromised.

**Rotating the cookie rotates the entire cluster's shared secret**, not an independent per-node action like rotating an AMQP password.

### Why Not Rotate Node-by-Node Haphazardly?

```text
Initial:
rmq1 = C1, rmq2 = C1, rmq3 = C1   -> able to communicate

One node changes first:
rmq1 = C2, rmq2 = C1, rmq3 = C1   -> rmq1 can lose peer connectivity

Uncontrolled change:
some nodes = C2, remaining = C1   -> cluster disrupted
```

Some Erlang/cookie setups have runtime-specific details; **never assume a zero-downtime rolling strategy is always feasible**. Without a compatible, tested procedure for your exact RabbitMQ/Erlang/operator version, plan a **potentially disruptive maintenance window** coordinated cluster-wide.

### Controlled Rotation Procedure (Runbook Framework)

1. **Define scope:** which cluster, node names, queue types, quorum members, CLI automation, deployment controllers, and cookie storage locations.
2. **Capture baseline:** `cluster_status`, replica health, queues, backlog, publisher confirm/consumer ACK rates; confirm no active network partition and healthy broker quorums.
3. **Protect data:** verify backups/DR, ensure producers/consumers have outbox/idempotency; prepare traffic-drain/throttling plans.
4. **Generate new secret:** once for the entire cluster, stored in the secret manager with a distinct version and minimal access.
5. **Test on equivalent staging:** covering CLI, node restarts, quorum recovery, producers/consumers, and automation.
6. **Coordinate the change:** if no supported rolling process exists, stop RabbitMQ nodes via a tested **controlled shutdown procedure**, preserve data/PVCs, and update the cookie on **all nodes and CLI identities**.
7. **Restart uniformly:** do not run two groups with differing cookies concurrently; follow version-specific startup/quorum recovery procedures.
8. **Verify:** all nodes hold the right secret version, node names, distribution authentication, CLI access, and queue replica health.
9. **Restore traffic:** monitor reconnects, publisher confirms, consumer ACK/retry/DLQ, and ensure no duplicate business effects.
10. **Close incident:** revoke the old secret from unnecessary locations, restrict access, sanitize logs/backups holding the exposed secret per policy, and record an audit trail.

**Never run `rabbitmqctl reset`, `forget_cluster_node`, or delete PVCs just to "sync cookies."** Those operations alter membership/data and can destroy quorum replicas; they are not how you update a shared secret.

### If the Cookie Was Severely Compromised

Alongside rotation, restrict distribution ports to authorized network ranges, audit access to nodes/containers, inspect logs, and assess whether attackers accessed Erlang distribution. Rotating the cookie **does not automatically undo** actions already taken with the old credential.

## 17. How Does the Cookie Relate to Quorum Queues and HA?

Quorum queues rely on consensus/replication across members. If inter-node authentication fails, replicas cannot communicate normally, impacting leader election, replication, and availability.

```mermaid
flowchart TD
    S[3-node quorum queue, 3 replicas] --> OK{Node-to-node communication healthy?}
    OK -->|3/3 or 2/3 majority| M[Can usually operate with quorum]
    OK -->|Only 1/3| Q[No majority for normal commits]
    BAD[Cookie mismatch / network / TLS failure] --> OK
```

With a three-replica quorum queue:

- Losing communication with **one** replica can leave a `2/3` majority.
- Losing communication with **two** replicas loses majority; new writes cannot commit normally.
- A node sharing the same cookie **does not prove** a queue has a replica on that node.
- A healthy `cluster_status` **does not automatically prove** publisher confirms, queue replication, or business idempotency are all healthy.
- After cookie changes or cluster restarts, operators must verify **quorum membership and online replica counts**, not merely `Running` processes.

**The cookie is a security/operational prerequisite for inter-node links, not a data-safety guarantee.** End-to-end message protection still requires publisher confirms, timely consumer ACKs, DLQ/retry, and idempotency in Java/Spring AMQP.

## 18. Java/Spring AMQP: Applications Do Not Need the Cookie

Java applications connect to a broker endpoint (or list of endpoints) via the messaging protocol. They **do not participate in Erlang distribution** and need no permission to read `.erlang.cookie`.

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                orderId);
    }
}
```

With Spring Boot, configure vhost/user/AMQPS appropriately and supply multiple endpoints as needed:

```yaml
spring:
  rabbitmq:
    addresses: rmq1.example.net:5671,rmq2.example.net:5671,rmq3.example.net:5671
    virtual-host: orders
    username: orders_service
    password: ${RABBITMQ_APP_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

These properties **do not** select an Erlang cookie. If an app can still connect to rmq1 while rmq1 is isolated from the cluster due to wrong cookie/TLS/DNS, quorum queue operations may time out or fail. Inspect **both cluster health** and Java AMQP errors.

### Difference Between Publisher Confirms and Cluster Authentication

| Signal | What does it prove? | What does it NOT prove? |
| --- | --- | --- |
| TCP `5671` connects | Client reachability/TLS works | Erlang distribution between nodes works |
| AMQP login succeeds | User/password, OAuth, or cert accepted by broker | CLI cookie is right |
| `rabbitmqctl cluster_status` shows all members | One CLI command can talk to cluster and see membership | All quorum queues have majority |
| Publisher confirm ACK | Broker accepted publish responsibility per queue semantics | Consumer finished processing |
| Consumer ACK | Delivery acknowledged at the broker | Exactly-once business side effects |

Sound operational design monitors network, cluster distribution, queues, and business delivery simultaneously.

## 19. Test Matrix for Erlang Cookie and Inter-Node Auth

All tests must run on a recoverable **lab cluster**, never taking down live production nodes.

| Scenario | How to reproduce | Expected outcome |
| --- | --- | --- |
| Same cookie on three nodes | Provision same secret version | Peers authenticate; cluster formation succeeds if DNS/ports/peer discovery are right |
| New node with different cookie | Provision wrong secret to fresh dataless node | Join rejected; cannot act as cluster peer |
| CLI user with different cookie | Run CLI as user using another file | CLI Erlang distribution fails; AMQP user logins unaffected |
| Cookie file `0644` | Lab overly broad permissions | Node/CLI may error or fail security baseline audit |
| Unreadable cookie file | Lab wrong ACL/owner | Startup/CLI auth fails until permissions fixed |
| EPMD blocked | Block `4369` in lab | Peer discovery/CLI cannot resolve port |
| Distribution port blocked | Block `25672` in lab | Node cannot establish distribution connection |
| DNS short/longname mismatch | Wrong nodename while keeping cookie | Cannot identify/connect to peer properly |
| TLS mode mismatch | Node A distribution TLS, B plaintext | Handshake fails despite matching cookie |
| CLI not using distribution TLS | Server TLS enabled | CLI fails until configured for matching TLS |
| Pod restarts with changed cookie | Restart test pod with different secret | Node fails to reconnect as expected |
| Same cookie but not joined | No peer discovery configured | Standalone nodes; `cluster_status` lacks members |
| One node disconnected | Kill node per approved scenario | Assess quorum availability; do not infer data safety from cookie alone |
| Coordinated cookie rotation | Apply tested maintenance runbook | Nodes/CLI re-authenticate; queue health and workload verified |
| Cookie leaked in artifact | Simulate incident without real secret | Verify alerting, response, and revocation process |

**Never test a bad cookie on a node holding important data and then `reset` when it fails to join.** Use a disposable lab cluster or approved snapshots.

## 20. Hands-On Lab: Three Nodes with Secret-Manager-Provisioned Cookie

**Context:** build a RabbitMQ cluster in a lab network with three nodes `rmq1`, `rmq2`, `rmq3`; learners must demonstrate the cookie is a shared secret, the CLI uses the same secret, and the cookie is only one prerequisite of cluster formation.

### Part A — Preparation

1. Provision three VMs or containers on a private internal network; verify bidirectional hostname resolution.
2. Name the nodes `rabbit@rmq1`, `rabbit@rmq2`, `rabbit@rmq3`.
3. Generate **one** secure cookie in a secret manager, recording version and owner.
4. Provision the cookie to all three nodes before startup, mode `0600` and owned by RabbitMQ on Linux.
5. Grant automation/CLI least-privilege access to the right cookie.
6. Open `4369`/distribution port only between nodes and authorized admin hosts.

### Part B — Verification and Cluster Creation

1. Start nodes and check `rabbitmq-diagnostics erlang_cookie_sources` from the CLI host.
2. Use `epmd -names` to verify node distribution listeners.
3. Configure peer discovery or manual join **only on fresh nodes** per your RabbitMQ version.
4. Run `rabbitmqctl cluster_status` to confirm all three members.
5. Ensure no secrets appear in terminal output/CI logs.

### Part C — Negative Test: Cookie Mismatch

1. Create a **fresh fourth test node with no data** and give it a different cookie.
2. Attempt to connect/join the cluster; record **error codes**, never raw cookies.
3. Identify why authentication failed.
4. Stop the fourth test node; provision the right cluster secret, verify file permissions, and restart as planned.
5. If using manual join, re-run only on a node **holding no data to preserve**.
6. Verify the new node joins once DNS, ports, and peer discovery/join are correct.

### Part D — CLI and TLS

1. Run `rabbitmq-diagnostics erlang_cookie_sources` as a user lacking the right cookie.
2. Try `rabbitmq-diagnostics ping` and verify it fails.
3. Re-run under an identity with the proper cookie and permissions.
4. Enable distribution TLS on **another test cluster or controlled maintenance window**, configuring CAs/certs and the CLI.
5. Test a TLS mismatch, then restore compatible configuration.
6. Document that AMQPS TLS and distribution TLS are two separate channels.

### Part E — Impact on Java/Spring AMQP

1. Configure a Spring Boot app to connect via AMQP credentials without giving it the cookie.
2. Publish events with `messageId` and wait for correlated confirms; consumer ACKs after processing.
3. Inject an inter-node failure in the lab and observe cluster health, queue replication/majority, and publish outcomes.
4. Demonstrate that valid AMQP user/password cannot fix an Erlang distribution failure.
5. When the cluster recovers, reconcile confirmed messages, consumer processing, and any duplicate side effects.

### Pass Criteria

- Same secure cookie provisioned to all nodes with correct file owner/mode.
- Node names/DNS and EPMD/distribution ports match.
- CLI uses the right cookie and distribution TLS mode.
- Cluster formation genuinely succeeds (not merely individual nodes starting).
- Cookie mismatch diagnosed without exposing secrets or deleting data.
- If TLS applies, peer/CLI links are secured and verified.
- Java/Spring AMQP app runs with its own credentials without using the cookie.
- Accurate statement of limits: the cookie alone does not guarantee replication, availability, or exactly-once delivery.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking the cookie is the `guest` or AMQP user password | Diagnosing the wrong layer | Separate Erlang distribution from SASL AMQP |
| Letting each node generate its own cookie then clustering | Different values | Provision one cookie prior to startup |
| Assuming identical cookies imply auto-join | Standalone nodes | Configure peer discovery or `join_cluster` |
| Sharing the same cookie between staging and production | Larger blast radius on leak | Unique secret per cluster/trust boundary |
| Setting cookie file to mode `0644` | Secret leak or rejection | Owner-only `0600` |
| Service runs as a different user than provisioned cookie path | Cannot find/read file | Check effective home and file permissions |
| `sudo rabbitmqctl` fails while `sudo -u rabbitmq` passes | Different CLI home/cookie | Run with proper identity and distribute CLI credentials securely |
| Pasting raw cookie into issues/logs or `--erlang-cookie` | Secret leak | Diagnose via source metadata and sanitized logs |
| Opening only `5672`/`5671` | AMQP works but nodes won't cluster | Permit EPMD/distribution on internal network |
| Exposing `4369`/`25672` to the Internet | Exposed Erlang distribution attack surface | NetworkPolicy/firewall allowlists |
| Using FQDNs while CLI runs in shortname mode | Cannot connect to right node | Consistent `RABBITMQ_USE_LONGNAME` / `--longnames` |
| Right cookie but mismatched TLS modes | Handshake fails | Align server + CLI distribution TLS |
| Enabling AMQPS and thinking inter-node TLS is active | Inter-node traffic unencrypted | Configure `inet_tls` separately |
| Rotating cookie on one running node | Lost inter-node communication | Synchronized rotation per runbook |
| Rotating K8s secret while forgetting old cookie on PVC | Restarted pod fails to rejoin | Check effective cookie per image/operator |
| Running `reset` to fix cookie errors | Can wipe metadata/queue replicas | Fix secret source/permissions, never reset data |
| Checking only `cluster_status` to claim fault tolerance | Queue replica counts may differ | Inspect quorum queue membership |
| Rotating AMQP password after cookie leak | Erlang distribution secret still exposed | Run incident response and rotate the cookie |
| Copying cookie into Docker image | Secret travels with image/registry | Runtime secret injection with strict ACLs |

## 22. Self-Check Questions

1. Which connections use the Erlang cookie and which do not?
2. Why does `RabbitTemplate` not need to know `.erlang.cookie`?
3. Which CLI tools normally need the cookie, and which tools (HTTP API clients) do not?
4. Why is sharing the same cookie **necessary** but not **sufficient** for successful cluster formation?
5. What roles do ports `4369` and `25672` typically play?
6. Why should Erlang distribution ports never be exposed to public networks?
7. Does the cookie encrypt all inter-node traffic?
8. When must `-proto_dist inet_tls` be configured, and why must the CLI also change config?
9. On Linux, how can the server's cookie path differ from the file a CLI user looks up?
10. What does `rabbitmq-diagnostics erlang_cookie_sources` tell you? Does it print the raw cookie?
11. Why are mode `0600` and file ownership important?
12. What conditions allow a RabbitMQ Pod to reconnect after restart?
13. When using FQDNs, what does `RABBITMQ_USE_LONGNAME` control?
14. Why can changing the cookie on a single node inside a cluster cause an outage?
15. Why should you avoid using `rabbitmqctl reset` to "fix cookie mismatch"?
16. Does a three-node cluster sharing a cookie automatically give every quorum queue three replicas?
17. If an AMQP app logs in fine while `rabbitmqctl` reports `Invalid challenge reply`, what should you check first?
18. When the Erlang cookie leaks, why is changing AMQP user passwords insufficient?
19. How do you test and distinguish cookie mismatch from network/TLS failures?
20. Why are publisher confirms and idempotency still needed even when Erlang distribution authenticates cleanly?

## 23. Takeaways

**The Erlang cookie is Erlang distribution's shared secret**, used by RabbitMQ nodes and most CLI tools to authenticate one another. It is **completely separate** from AMQP usernames/passwords, OAuth tokens, TLS certificates, virtual host permissions, and routing rules.

For a cluster to operate securely, all members must use the same cookie provisioned from a secret store, readable only by its owner, stable across restarts, and unique per cluster. Yet **a matching cookie alone is not enough**: node names, DNS, EPMD, distribution ports, join/peer-discovery mechanics, and TLS modes must all align. Nor does the cookie **encrypt** inter-node links: use firewalls, distribution TLS, and least-privilege administration to protect this surface.

When encountering `Invalid challenge reply` or `Erlang distribution failed`, troubleshoot systematically rather than pasting cookies or resetting nodes. When rotation is required, coordinate changes **cluster-wide**, verify quorum/data safety, and maintain a recovery plan. In Java/Spring AMQP applications, continue configuring dedicated AMQP credentials alongside publisher confirms, consumer ACKs, retry/DLQ, and idempotency to safeguard business workflows.

## References

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Command Line Tools and Erlang Cookie](https://www.rabbitmq.com/docs/cli)
- [RabbitMQ — Networking and EPMD](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Securing Cluster and CLI Connections with TLS](https://www.rabbitmq.com/docs/clustering-ssl)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Cluster Formation and Peer Discovery](https://www.rabbitmq.com/docs/cluster-formation)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Windows Installation](https://www.rabbitmq.com/docs/install-windows)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
