# Restricting Management Ports, HTTP API, and Inter-Node Network Traffic

> **Chapter:** Security  
> **Scope:** RabbitMQ AMQP 0-9-1, Management UI/HTTP API, Erlang inter-node connections, Java/Spring AMQP, firewalls, and Kubernetes. Port numbers listed below are **defaults**; verify your actual configuration before deploying.

## 1. The Problem: The Broker Runs Fine, Yet the Attack Surface Is Too Wide

A system runs a three-node RabbitMQ cluster (`rabbit-1`, `rabbit-2`, `rabbit-3`). The Order Service connects over AMQP, operations uses the Management UI, Prometheus scrapes metrics, and nodes exchange data to maintain the cluster and quorum queues.

To troubleshoot a network issue quickly, a team opens every RabbitMQ port to the Internet or lets every host inside the VPC reach every node. The system works, yet trades off three serious risks:

1. **Unauthorized access to management ports:** The Management UI and HTTP API can inspect and—with sufficient privileges—modify queues, exchanges, users, policies, messages, and operational settings.
2. **Exposed cluster communication:** Erlang distribution and EPMD are not designed as public services. Exposing these ports gives attackers a direct path toward node-control mechanisms.
3. **Inaccurate firewall rules:** Accidentally blocking inter-node ports or CLI ports breaks cluster formation, causes network partitions, or hampers incident recovery.

This lesson explains applying **least privilege at the network layer**, complementing authentication, authorization, TLS, and reliability features such as publisher confirms, consumer acknowledgements, and quorum queues.

**Learning Objectives:**

- Distinguish AMQP, HTTP API, metrics, EPMD, and Erlang distribution ports.
- Design a source–destination–port matrix by network role, allowing only strictly required flows.
- Restrict the Management UI/HTTP API via bind addresses, HTTPS, private networks, proxies, and RBAC.
- Explain how the CLI's client-side port range `35672–35682` **differs** from the server distribution port `25672`.
- Control cookies/TLS for node-to-node communication without breaking the cluster via firewall rules.
- Observe, run positive/negative tests, and roll out network policy changes safely.

## 2. Four Network Planes of RabbitMQ

A RabbitMQ cluster does not expose a single "RabbitMQ port." You must separate four planes:

| Plane | Connection Source | Destination | Role |
| --- | --- | --- | --- |
| **Data plane** | Java/Spring AMQP, publishers, consumers | AMQP listener | Publishing, consuming, publisher confirms, acknowledgements |
| **Management plane** | Admin browsers, `rabbitmqadmin`, automation | Management UI and HTTP API | Administration, observation, declaring or modifying resources |
| **Cluster/control plane** | Other RabbitMQ nodes, authorized CLI tools | EPMD and Erlang distribution | Node discovery, inter-node RPC, cluster state, distributed operations |
| **Monitoring plane** | Prometheus / monitoring agents | Metrics endpoint | Metrics scraping; not a publish/consume channel |

```mermaid
flowchart LR
    subgraph APP["Application Network"]
      A["Java / Spring AMQP"]
    end
    subgraph OPS["Management Network"]
      B["Admin via VPN / bastion"]
      C["Prometheus"]
    end
    subgraph CLUSTER["Private Cluster Subnet"]
      N1["rabbit-1"]
      N2["rabbit-2"]
      N3["rabbit-3"]
    end
    A -->|"5671/TLS or internal 5672"| N1
    B -->|"15671/HTTPS via proxy"| N1
    C -->|"15692 dedicated metrics"| N2
    N1 <-->|"4369 and 25672"| N2
    N2 <-->|"4369 and 25672"| N3
    N1 <-->|"4369 and 25672"| N3
```

This is a logical diagram; real clusters typically place a private load balancer or node list in front of applications while routing monitoring and management through separate endpoints. **Never** put all paths behind a single public load balancer/ingress just because they belong to RabbitMQ.

## 3. Port Reference Table

Common default ports in modern RabbitMQ deployments:

| Default TCP Port | Component | Sources That **Should** Be Allowed | Needs Public Internet? |
| --- | --- | --- | --- |
| `5672` | Plaintext AMQP 0-9-1/1.0 | Trusted apps inside a private network if TLS is not yet enabled | **No** |
| `5671` | AMQP over TLS (when configured) | Applications over controlled networks | Normally **no**, even with TLS |
| `15672` | Management UI and HTTP API over HTTP | Localhost / private admin network only if still enabled | **No** |
| `15671` | Management UI and HTTP API over HTTPS (when configured) | Admin VPN/bastion/trusted reverse proxy | **No**; restrict by source |
| `4369` | Erlang Port Mapper Daemon (`epmd`) | Cluster peer nodes and explicitly authorized CLI hosts | **No** |
| `25672` | Erlang distribution listener (node-to-node and CLI) | Cluster peer nodes and approved CLI hosts | **No** |
| `35672–35682` | **CLI client-side local port range** (default) | Used by CLI processes opening distribution sessions | Not a set of server ports to expose publicly |
| `15692` | Prometheus HTTP metrics (if plugin enabled) | Prometheus or monitoring agents | **No** |
| `15691` | Prometheus TLS metrics (when configured) | Approved monitoring collectors | **No** |
| `5552/5551` | RabbitMQ Stream protocol plain/TLS (if enabled) | Specific Stream clients | **No** |
| `6000–6500` | Stream replication between nodes when using streams | Relevant cluster nodes | **No** |
| `1883/8883` | MQTT plain/TLS (if plugin enabled) | Authorized MQTT clients | Only after dedicated ingress and auth design |
| `61613/61614` | STOMP plain/TLS (if plugin enabled) | Authorized STOMP clients | Only if genuinely needed and secured |

**Not all ports are open automatically**: `15672` exists only when the management plugin is enabled, `15671` only when HTTPS is configured, `15692` requires the Prometheus plugin, and protocol ports depend on their plugins. Inventory **actual active listeners** instead of opening every port listed in a reference table.

Ports can also change by configuration. For example, changing `RABBITMQ_NODE_PORT` from `5672` typically shifts the default distribution port to `RABBITMQ_NODE_PORT + 20000`; `RABBITMQ_DIST_PORT` can explicitly override the distribution port. Use defaults only as a **hypothesis**, not as proof of a running cluster's configuration.

## 4. Allowlist Matrix: Who Should Reach What?

For a cluster in a private subnet with Spring apps in an application subnet:

| Source | Destination | TCP Destination | Purpose | Decision |
| --- | --- | --- | --- | --- |
| Application pods/VMs | RabbitMQ private listener | `5671` (preferred) | Publish/consume | **ALLOW** from application list |
| Application pods/VMs | Management UI/API | `15672/15671` | Not needed for AMQP messaging | **DENY** by default |
| Admin VPN/bastion | Private management endpoint | `15671` | HTTPS UI/API access | **ALLOW** with RBAC/TLS |
| Direct Internet | Broker management endpoint | `15672/15671` | No default need | **DENY** |
| Cluster node A | Nodes B, C | `4369` and `25672` (or actual port) | EPMD + Erlang distribution | **ALLOW** by peer IP/identity |
| Direct Internet | EPMD/distribution | `4369/25672` | No public rationale | **DENY** |
| Operator CLI host | Target managed node | `4369/25672`, as needed | `rabbitmqctl`/`rabbitmq-diagnostics` | Only from bastion/admin host |
| Prometheus | Metrics endpoint | `15692` or TLS `15691` | Scrape metrics | **ALLOW** by source |
| Any host | Unused plugin listeners | Plugin-specific | Not needed | **DENY** and disable plugin/listener |

This table represents **destination ingress rules**. With stateful firewalls, return packets for permitted connections normally pass automatically; with deny-all egress policies (especially in Kubernetes), add **matching egress rules** and allow DNS/peer discovery. Never open ports on only one node and assume cluster traffic is bidirectional.

**Golden rule:** Never open `0–65535` because the CLI hits a connection failure; identify the exact distribution server port, return-traffic rules, CLI source range, and active config. Likewise, never open `4369` and `25672` publicly just to view the Management UI.

## 5. Ports 15672 and 15671: One HTTP API System

The RabbitMQ Management Plugin exposes **two surfaces on the same HTTP server**:

- **Management UI:** web interface for administration, statistics, and inspecting queues/exchanges/connections.
- **HTTP API:** REST endpoints such as `/api/overview`, `/api/queues`, `/api/whoami`, plus endpoints to modify queues/permissions/policies per privileges.

The UI calls the HTTP API under the hood. **Blocking only the UI path on a reverse proxy while leaving `/api/**` directly reachable is not security.** Similarly, if HTTPS on `15671` is enabled while HTTP `15672` remains reachable by untrusted clients, attackers can use the unencrypted port or bypass the proxy.

The Management API **is not an AMQP port**: Spring AMQP publishers/consumers connect to `5672/5671`, not sending `basic.publish` through `15672`. Although the HTTP API offers publish/get endpoints for administrative use, it is not an application data plane.

**Why restrict it strictly?** With a privileged principal, the HTTP API can create/delete queues, alter bindings, users, and policies, import/export definitions, and sometimes interact with messages. Plain HTTP GETs expose topology and operational metadata, while state-changing methods can disrupt data. Never place the Management UI/API on a public URL relying solely on passwords.

## 6. Step One: Restrict the Interface the Management Listener Binds To

RabbitMQ supports `management.tcp.ip` and `management.tcp.port`. On a host running a local reverse proxy or SSH tunnel **on the same host**, bind the HTTP listener to loopback only.

Example `rabbitmq.conf` for a **test environment or single-host proxy architecture**:

```ini
# HTTP UI/API accepts connections only from the same host.
management.tcp.ip = 127.0.0.1
management.tcp.port = 15672
```

Connecting to `http://127.0.0.1:15672` from the **broker host itself** (or a process sharing its network namespace) reaches the UI/API; remote hosts cannot connect directly via the broker's private/public IP on this IPv4 listener.

**Limitations of this setting:**

1. In Docker/Kubernetes, `127.0.0.1` is the **container/pod/network namespace** loopback, not your laptop's loopback or another ingress controller's loopback. Design the proxy–broker topology before binding.
2. If **IPv6** or other listeners exist, changing only IPv4 `management.tcp.ip` does not guarantee all endpoints are closed. Inspect the actual listener list.
3. Host firewalls/security groups remain necessary: bind addresses restrict sockets, while firewalls restrict sources and network segments.
4. Behind a load balancer, service mesh, or port-forward, trace where TLS terminates, where users authenticate, and who can reach upstream sockets.

Never set `management.tcp.ip = 0.0.0.0` in environments reachable from public networks without dedicated external controls: that binds every IPv4 interface, not "internal only."

## 7. Step Two: HTTPS for Management and Controlling Remaining HTTP Paths

For remote administration, prefer **HTTPS** with a trusted certificate and an endpoint inside a **private management network**. Example:

```ini
# Keep HTTP on loopback for a local proxy (only if genuinely needed).
management.tcp.ip   = 127.0.0.1
management.tcp.port = 15672

# HTTPS serves the private management network; IP is illustrative.
management.ssl.ip       = 10.20.0.11
management.ssl.port     = 15671
management.ssl.cacertfile = /etc/rabbitmq/tls/ca.pem
management.ssl.certfile   = /etc/rabbitmq/tls/rabbit-1.pem
management.ssl.keyfile    = /etc/rabbitmq/tls/rabbit-1-key.pem
```

This example targets an illustrative node `10.20.0.11`; each node needs its own IP/certificate/DNS SAN. Restrict private key read permissions and never commit cert keys or key passwords to Git.

If your organization requires client certificates on the management plane, configure `management.ssl.verify = verify_peer` and `management.ssl.fail_if_no_peer_cert = true` with the right CA. **mTLS works only when both client and server are configured properly**; TLS client certificate verification does not automatically grant the `administrator` tag inside RabbitMQ.

**Easy operational oversight:** Enabling HTTPS **does not automatically disable HTTP**. RabbitMQ can listen on `15671` and `15672` simultaneously. Inspect live listeners and block/disable unencrypted HTTP rather than assuming HTTP disappeared simply because browsers visit the HTTPS URL.

With a TLS-terminating reverse proxy:

```text
Admin VPN -> HTTPS 443 (proxy)
                         |
                         +-> HTTP 15672 (loopback/protected private segment only)
                             -> RabbitMQ management
```

The proxy → RabbitMQ HTTP leg **must never cross an untrusted network**. If the proxy runs on a separate host, consider HTTPS/mTLS upstream as well or strong network isolation. The reverse proxy should enforce source allowlists, rate limits, session timeouts, access logging, and auth without removing RabbitMQ's own RBAC.

## 8. Step Three: Authentication, Authorization, and HTTP API Restrictions

Accessing the HTTP API requires authentication and appropriate rights. In the Management Plugin, **user tags** govern UI/API capability tiers; they **differ** from per-vhost `configure/write/read` resource permissions.

| Typical Tag | Core Capabilities | Cautions |
| --- | --- | --- |
| No management tag | Cannot use Management UI/API as a management user | Can still access AMQP per resource ACLs |
| `management` | View/manage resources within user's vhost permissions; view relevant stats | Does not grant cluster-wide admin |
| `policymaker` | Includes `management` plus managing policies/parameters in permitted vhosts | Changing policies alters TTL/DLX and message flows |
| `monitoring` | Broader visibility including node/cluster info | Operational metadata is still sensitive and needs protection |
| `administrator` | Broad admin over users, vhosts, permissions, and related settings | Grant only to controlled admins/automation |

Never use an `administrator` account for read-only dashboards or daily Spring AMQP services. Separate responsibilities cleanly:

- **Applications:** AMQP connections on `5671` with only `write/read` on exact exchanges/queues.
- **Monitoring:** minimal-privilege accounts or auth mechanisms; prefer the dedicated Prometheus metrics endpoint.
- **Routine operations:** `management`/`monitoring` as needed, never default admin.
- **Topology/policy changes:** dedicated service accounts, audited jobs, and time-bounded privileges.
- **Emergency admin:** break-glass accounts stored in a vault, protected by MFA/SSO on the access layer, with access alerts.

Basic HTTP auth sends credentials **Base64-encoded**, not encrypted. Always enforce TLS across untrusted paths and never put passwords in URLs or logs. The Management Plugin also supports OAuth 2.0/SSO depending on version and configuration; token/role mapping still requires careful design.

**Securing HTTP endpoints is not just filtering HTTP methods:** reverse proxies must not treat `GET = harmless` and `POST = dangerous` as a substitute for ACLs. Read APIs leak metadata, while authorized mutating APIs alter messages and clusters. Enforce RabbitMQ RBAC alongside proxy controls.

## 9. Safe CLI Examples for Inspecting the HTTP API

Using a **monitoring-only** account against a lab environment, private HTTPS endpoint, and internal CA:

```bash
# curl -u takes only the username and prompts interactively for the password.
# Never put USER:PASSWORD in command lines or CI log variables.
curl --fail --silent --show-error \
  --cacert /path/to/management-ca.pem \
  -u ops-monitor \
  https://rabbitmq-mgmt.internal.example:15671/api/whoami

curl --fail --silent --show-error \
  --cacert /path/to/management-ca.pem \
  -u ops-monitor \
  https://rabbitmq-mgmt.internal.example:15671/api/overview
```

On Windows PowerShell, invoke `curl.exe` to avoid PowerShell's `curl` alias. These `curl` commands are read-only API checks; they **do not** configure RBAC or create users. In CI, use a secret store or token/credential mechanism rather than interactive prompts.

When querying endpoints targeting the default vhost `/`, URL-encode the slash in the path as `%2F`. Ensure reverse proxies preserve path encoding cleanly instead of decoding/rewriting paths and targeting the wrong vhost.

### 9.1. What Should Be Logged?

Log **timestamps, source IP, HTTP method, sanitized path, status, request ID, and principal**, while never logging:

- Authorization headers, passwords, session cookies, bearer tokens.
- Message payloads containing PII or sensitive business data.
- Full definitions exports in public logs.
- Certificate private keys or Erlang cookies.

Never assume RabbitMQ logs every HTTP API request automatically: the Management Plugin has optional access logging, and reverse proxies often provide stronger auditing. Verify enabling logs does not expose sensitive headers or bodies.

## 10. Ports 4369 and 25672: Inter-Node Communication

A RabbitMQ cluster relies on Erlang distribution for inter-node communication. Two key components are:

1. **`epmd` on TCP 4369:** helper daemon mapping Erlang node names to their distribution ports.
2. **RabbitMQ's distribution listener:** defaults to `25672`, serving Erlang distribution between cluster nodes and authorized remote CLI tools.

When a node uses the default AMQP port `5672`, its distribution port defaults to `5672 + 20000 = 25672`. This can be overridden via `RABBITMQ_DIST_PORT` or `distribution.listener.port_range.min/max`, which must match firewall rules and peer/CLI discovery.

```mermaid
sequenceDiagram
    participant A as rabbit-1
    participant E as epmd on rabbit-2:4369
    participant B as rabbit-2:25672
    A->>E: Query distribution port of rabbit-2
    E-->>A: Return actual distribution port
    A->>B: Open Erlang distribution connection
    Note over A,B: Cookie / TLS if configured
    B-->>A: Cluster RPC / protocol traffic
```

This shows port discovery rather than per-message quorum queue overhead. Distribution connections are long-lived and re-established after failures.

**Inter-node traffic is bidirectional:** when nodes A, B, and C form a cluster, network policies must allow peer nodes to reach **each other's distribution server ports** and `epmd` as designed. Allowing A → B while blocking B → A can cause asymmetric connections or partitions. On stateful firewalls, allow return traffic for permitted sessions.

## 11. CLI Port Range 35672–35682 Is Not 11 Public Broker Ports

A common mistake is seeing `35672–35682` in port lists and opening those ports **inbound from the Internet to the RabbitMQ server**.

RabbitMQ CLI tools like `rabbitmqctl` and `rabbitmq-diagnostics` act as **Erlang distribution clients**. By default they use a **client-side** port range calculated as server distribution port `+ 10000` through `+ 10010`. That range serves the CLI process—it **does not mean the broker listens on 11 ports for publishers/consumers**.

```text
CLI host (CLI-side distribution port in range 35672..35682)
    |
    |  connects to epmd/server distribution on RabbitMQ node
    v
RabbitMQ node:4369  +  RabbitMQ node:25672
```

Key considerations:

- For remote CLI management, account for CLI → node connections, return flows, and egress policy on the CLI host; strict firewalls may care about CLI source/process ports.
- Adjust the CLI range via `RABBITMQ_CTL_DIST_PORT_MIN` and `RABBITMQ_CTL_DIST_PORT_MAX`. Restricting to a single port can break **concurrent CLI invocations**.
- Prefer running CLI commands **locally on the broker host/pod via authorized admin channels** when appropriate instead of opening `4369/25672` across an entire workstation subnet.
- Never confuse the CLI port range with HTTPS Management API `15671`; they are distinct protocols and auth models.

If remote CLI is not used, do not expose distribution ports to unnecessary operator machines. Use a controlled tunnel/bastion for the HTTP API or audited `kubectl exec`/SSH procedures for node diagnostics.

## 12. The Erlang Cookie Is an Authentication Secret, Not Traffic Encryption

RabbitMQ nodes and CLI tools use a shared **Erlang cookie** to authenticate distribution links. Nodes joining a cluster must share matching cookies, and CLI tools communicating with a node need the matching cookie as well.

Required practices:

- Store the cookie in a secret manager or a strictly permissioned file readable only by RabbitMQ/admin processes.
- Provision cookies consistently across cluster nodes before they join.
- Never commit cookies into source repos, public Docker images, or CI logs.
- Treat a leaked cookie as a severe security incident, as it grants privileged node/CLI control wherever distribution ports are reachable.

**What the cookie does not do:** it **does not encrypt** inter-node traffic. To prevent eavesdropping or tampering on internal networks, enable TLS for Erlang distribution per RabbitMQ documentation alongside network segmentation.

## 13. Encrypting Inter-Node and CLI Traffic with TLS

RabbitMQ maintains dedicated guidance on **Securing Cluster (Inter-node) and CLI Tool Communication with TLS**. This is **separate** from AMQP TLS listener `5671` and Management HTTPS `15671`:

| Connection | TLS Protection | Certificates / Setup |
| --- | --- | --- |
| App ↔ RabbitMQ | AMQP TLS listener `5671` | Broker and Java/Spring AMQP clients |
| Admin ↔ Management | Management HTTPS `15671` or TLS proxy | Management UI/API and admin clients |
| Node ↔ node | **Erlang distribution TLS** | All nodes and Erlang runtimes |
| CLI ↔ node | CLI must also use matching distribution TLS | CLI host and RabbitMQ nodes |
| Prometheus ↔ metrics | Prometheus HTTPS `15691` or TLS over protected network | Monitoring agents and metrics listener |

Enabling distribution TLS involves Erlang runtime settings such as `-proto_dist inet_tls` and CA/cert/key paths passed via runtime flags. Every cluster node must agree on the mode, and **CLI tools** must match; a plain-distribution CLI cannot connect to a TLS-enforced node.

This is a **cluster infrastructure** change requiring planned rollout, not a three-line Spring Boot tweak. Before deploying:

1. Issue certificates with valid SANs/hostnames for **every node** and required CLI hosts.
2. Synchronize CAs, peer verification, validity periods, and rotation policies.
3. Test on a separate cluster (including restarts/failovers) before modifying production.
4. Confirm Erlang distribution TLS is actually active rather than merely checking AMQP TLS.
5. Keep `4369/25672` and actual distribution ports **strictly inside trusted subnets**, even with TLS enabled.

**Never disable TLS peer verification** to fix hostname/certificate errors in production. Fix the certificates/DNS/trust store and verify with proper rotation drills.

## 14. The Metrics Endpoint Is Not a Management API

The RabbitMQ Prometheus Plugin exposes its own metrics endpoint, typically `15692` (HTTP) or `15691` (TLS if configured). It is separate from the Management Plugin's `15672/15671`.

Benefits of separation:

- Prometheus needs no `administrator` account merely to scrape metrics.
- Network allowlists can permit **only** monitoring IPs/namespaces.
- Grafana/browsers do not need direct access to RabbitMQ's HTTP API to render dashboards.
- Time-series metrics suit Prometheus/Grafana far better than continuously polling broad HTTP APIs like `/api/queues`.

**Metrics are still not "safe to make public."** Metric labels can reveal queue names, vhosts, throughput, and system architecture. Keep the endpoint on private networks or behind TLS/auth as deployed, and verify the plugin and listener bindings directly.

If monitoring lives in a separate subnet, allow `15692` **only** from Prometheus/collectors instead of opening `15672` to that source.

## 15. Sample Kubernetes NetworkPolicy: Separating App, Admin, Cluster, and Monitoring

This is an **illustrative learning example**—never apply directly to production without checking actual labels, CNI behavior, NetworkPolicy egress rules, and ports.

Assumptions:
- RabbitMQ pods carry label `app: rabbitmq` in namespace `messaging`.
- Application namespace carries `network-role: apps`.
- Admin namespace carries `network-role: ops` with proxy pods labeled `role: rabbit-admin`.
- Monitoring namespace carries `network-role: monitoring`.
- Peer nodes are RabbitMQ pods in the same namespace with matching labels.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: rabbitmq-ingress-restricted
  namespace: messaging
spec:
  podSelector:
    matchLabels:
      app: rabbitmq
  policyTypes:
    - Ingress
  ingress:
    # AMQP TLS from applications.
    - from:
        - namespaceSelector:
            matchLabels:
              network-role: apps
      ports:
        - protocol: TCP
          port: 5671

    # HTTPS management only from the authorized admin proxy.
    - from:
        - namespaceSelector:
            matchLabels:
              network-role: ops
          podSelector:
            matchLabels:
              role: rabbit-admin
      ports:
        - protocol: TCP
          port: 15671

    # Erlang distribution/EPMD between RabbitMQ pods.
    - from:
        - podSelector:
            matchLabels:
              app: rabbitmq
      ports:
        - protocol: TCP
          port: 4369
        - protocol: TCP
          port: 25672

    # Monitoring from dedicated namespace.
    - from:
        - namespaceSelector:
            matchLabels:
              network-role: monitoring
      ports:
        - protocol: TCP
          port: 15692
```

**Reading the YAML accurately:**

- The policy selects RabbitMQ pods and restricts **ingress** to them per the rules above.
- The peer rule uses a standalone `podSelector`, matching RabbitMQ pods **in the same namespace**.
- A rule combining `namespaceSelector` and `podSelector` in the **same list item** acts as a logical AND, targeting the specific admin proxy.
- Namespace labels are **assumptions**; apply and verify real labels before deploying.
- Kubernetes NetworkPolicy alone does not guarantee blocking all `hostNetwork`, hostPort, node, or load-balancer paths; verify your CNI and deployment setup.
- If egress is denied in the `messaging` namespace, add egress rules for **peer nodes**, EPMD/distribution, DNS/peer discovery, required dependencies, and return flows per CNI behavior. This sample covers ingress only.
- If using Stream replication or custom distribution ports, update the allowlist. If AMQP TLS `5671` is not enabled yet, allowing only `5671` will break apps; enable the TLS listener first.

Never create a public `Service type=LoadBalancer` on `4369/25672` for cluster discovery. Cluster traffic belongs on internal endpoints with stable private IPs/DNS.

## 16. Verifying Listeners, Network Paths, and Permissions Before and After Changes

### 16.1. Directly on a RabbitMQ Node

Read-only status checks (non-mutating):

```bash
rabbitmq-diagnostics -s listeners

# If Erlang Port Mapper Daemon is on the host:
epmd -names

# Linux: inspect listening sockets.
ss -lntp
```

`rabbitmq-diagnostics -s listeners` reports which ports and interfaces the current node listens on (AMQP, HTTP API, metrics, etc.). `epmd -names` shows the Erlang node names and distribution ports registered with epmd, e.g., `rabbit at port 25672`.

**Checking one node is insufficient**: nodes in a cluster can differ in plugins, bind interfaces, TLS, and ports. Behind a load balancer, inspect listeners and network policies on **every backend node**.

### 16.2. From Allowed and Disallowed Sources

Verify both directions:

| Check | Source | Target | Expected |
| --- | --- | --- | --- |
| Management HTTPS | Bastion/admin VPN | `15671` | TCP/TLS succeeds; auth and RBAC enforced |
| Management HTTP | Unauthorized host | `15672` | Connection blocked/refused |
| HTTP API with limited rights | Authorized admin | `/api/whoami` or `/api/overview` | Sees only permitted data |
| HTTP API from app account | Application subnet | `15671` | Blocked at network layer without relying on password |
| AMQP TLS | Application pod | `5671` | AMQP + TLS succeeds |
| EPMD/distribution | Node A | Node B `4369/25672` | Inter-node communication succeeds |
| EPMD/distribution | User network | `4369/25672` | Unreachable |
| Prometheus metrics | Monitoring agent | `15692` | Scrapes metrics cleanly |
| Prometheus metrics | Host outside monitoring | `15692` | Unreachable |

**Read-only HTTP API check from an authorized host:**

```bash
# curl prompts for password rather than embedding it on the command line.
curl --fail --silent --show-error \
  --cacert /path/to/management-ca.pem \
  -u ops-monitor \
  https://rabbitmq-mgmt.internal.example:15671/api/whoami
```

You do not need `nmap` scanning all of production to complete this check. Test connectivity to **explicitly approved endpoints** within operational scope and watch firewall logs. If a negative check returns HTTP 401/403 instead of failing at TCP, the port is **still network-reachable** even though auth/authz rejected the request. Never confuse the two layers.

### 16.3. Spring AMQP on the Application Side

In Spring Boot, the AMQP connection is configured independently:

```yaml
spring:
  rabbitmq:
    # Illustrative internal endpoint of a private load balancer.
    host: rabbitmq-amqp.internal.example
    port: 5671
    virtual-host: prod.orders
    ssl:
      enabled: true
    connection-timeout: 5s
    requested-heartbeat: 30s
```

This configuration **does not enable management TLS** or Erlang distribution TLS. In production, verify CA trust, hostname verification, certificate chains, and Spring Boot SSL properties for your exact version without disabling server identity checks. Application code needs no access to `15672` merely because it uses `RabbitTemplate` or `@RabbitListener`.

Publisher confirms, consumer acknowledgements, retries, and dead-lettering all operate over the established AMQP connection; none of them justify opening management ports to application pods.

## 17. Deploying Firewalls Safely Without Causing a Network Partition

Never apply a deny-all firewall policy across a production cluster before inventorying ports and testing for partitions. Practical sequence:

1. **Inventory:** record RabbitMQ versions, enabled plugins, active listeners, node names, IPs/subnets, Erlang distribution ports, CLI hosts, client endpoints, Prometheus endpoints, proxies/LBs, and both IPv4/IPv6.
2. **Traffic model:** build a source–destination–port matrix with rule owners. Account for Kubernetes DNS, peer discovery, NAT, `hostNetwork`, and service meshes.
3. **Preserve a safe admin path:** ensure bastion/console/`kubectl exec` recovery access works before restricting APIs/CLI so you never lock yourself out.
4. **Enable TLS before enforcing TLS-only ports:** verify AMQP TLS `5671` and Management HTTPS `15671` before blocking plain ports currently in use.
5. **Verify all inter-node paths:** verify `4369` and actual distribution ports bidirectionally across the right sources. For quorum queues, verify leader/follower health and message flow.
6. **Phased rollout:** apply to staging or a small node subset first with a clear rollback plan for network rules and SSL configs.
7. **End-to-end smoke test:** publish with confirms, consume/ACK, and check queue/quorum health; this proves real service recovery, not just open sockets.
8. **Negative tests:** from disallowed sources, prove `15672/15671`, `4369/25672`, and `15692` are unreachable.
9. **Post-change monitoring:** watch node disconnects, net splits, repeated connection retries, blocked connections, HTTP 401/403/5xx, TLS handshake failures, metrics scrape failures, and queue backlogs.
10. **Audit:** record timestamp, change ID, rules, sources/destinations, test results, owner, and rollback steps. Never log cookies, private keys, or Authorization headers.

### Why Worry About Cluster Partitions?

If firewall rules interrupt Erlang distribution, nodes can lose contact, leader elections can fail, and cluster coordination breaks down. Quorum queues depending on a quorum may temporarily refuse operations when a majority of replicas cannot communicate. Consumers disconnect, publisher confirms time out, and requeues/redeliveries spike.

**Never assume "node process running" = "healthy cluster."** Verify cluster membership, net splits, queue leaders, publisher confirms, consumer ACKs, and latency after changes.

If remote CLI ports are closed during an incident, remote `rabbitmqctl` checks can fail even while AMQP clients stay up. Establish approved local/bastion admin access before locking down production firewalls.

## 18. Common Mistakes

| Anti-Pattern | Consequence | Replacement |
| --- | --- | --- |
| Exposing `15672` publicly as "just a status page" | Leaks topology and exposes management APIs | Private VPN/bastion, HTTPS, RBAC |
| Enabling HTTPS while leaving HTTP `15672` open on all interfaces | Leaves unencrypted/proxy-bypass access open | Bind loopback or block HTTP at firewall; verify listeners |
| Letting every app pod call the HTTP API | Expands attack surface and resource-mutation risk | Apps use only AMQP `5671/5672` |
| Using `administrator` for read-only exporters/automation | Excessive privileges; bigger blast radius on leak | Dedicated accounts with minimal tags/ACLs |
| Opening `4369/25672` to the Internet for cluster joins | Exposes Erlang distribution | Restrict to cluster peer CIDRs and approved CLI hosts |
| Blocking `4369/25672` between nodes because "apps don't use them" | Cluster loses communication; quorum fails | Bidirectional node-to-node rules |
| Mistaking `35672–35682` for management server ports | Wrong firewall rules | Distinguish CLI-side ports from server distribution |
| Assuming Erlang cookie encrypts inter-node traffic | Inter-node traffic readable on wire | Distribution TLS + network segmentation + secret cookie |
| Pointing Grafana directly at public `15672` | Exposes management and metadata | Private Prometheus metrics `15692` and dedicated dashboards |
| Seeing HTTP 403 and concluding firewall blocked it | TCP still reaches endpoint; only app authz denied it | Test network/TLS/auth from untrusted sources |
| Ignoring IPv6 or secondary listeners | Ports remain exposed on other interfaces | Inventory `listeners`/OS sockets across all nodes |
| Opening cluster ports in one direction only | Network partitions or join failures | Check source/destination matrix + egress/return flows |

## 19. Hands-On Practice in an Isolated Lab

Run only on local RabbitMQ / test containers. Never alter firewall rules, TLS, or ports on clusters serving other users.

### Exercise A — Do Not Publish Management on All Host Interfaces

Start a test container binding ports **strictly to the host loopback**:

```bash
docker run --rm -d --name rabbit-net-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  rabbitmq:4-management

docker exec rabbit-net-lab rabbitmq-diagnostics -s listeners
```

Docker publishing `127.0.0.1:15672` on the **host** differs from configuring `management.tcp.ip=127.0.0.1` **inside the container**. This illustrates reducing external host exposure for testing, not a production management setup. If the host runs custom Docker bridge/network rules, verify actual firewall behavior as well.

**Pass criteria:** Host does not expose `15672` on all interfaces; RabbitMQ still shows the management listener inside the container.

### Exercise B — Classify Listeners and Plugins

1. Run `rabbitmq-diagnostics -s listeners`.
2. Record bind address, port, protocol, and plugin for every listener.
3. Compare `5672` vs. `15672`: attempt connecting an AMQP client to `15672` and explain the protocol mismatch.
4. Check why `15671` or `15692` are absent if unconfigured.

**Pass criteria:** Maintain an **observed** listener table rather than opening ports from a generic default list.

### Exercise C — Build a Traffic Matrix for Three Nodes

1. Diagram a three-node cluster, two app groups, one bastion, and one Prometheus server.
2. Specify permitted sources for `5671`, `15671`, `15692`, `4369`, and `25672`.
3. Distinguish server distribution `25672` from the CLI-side range `35672–35682`.
4. Include peer discovery/DNS flows and egress considerations.

**Pass criteria:** Zero public paths to inter-node ports and zero blocked node-to-node flows.

### Exercise D — Management HTTPS and RBAC

On a test cluster with valid TLS certs:

1. Configure `management.ssl.port`, CA, cert, and key.
2. Enable the HTTPS listener on a private subnet.
3. Create a restricted monitoring/management account without `administrator`.
4. From the approved bastion, call `GET /api/whoami` over HTTPS with a trusted CA.
5. From the app subnet, verify the management endpoint is blocked at the network layer.
6. Verify whether plain HTTP `15672` is still listening.

**Pass criteria:** HTTPS works cleanly, accounts are minimal, and no public HTTP path remains.

### Exercise E — Detect and Fix Cluster Connectivity Failures

In a **test cluster**:

1. Collect `epmd -names` and `rabbitmq-diagnostics -s listeners` on each node.
2. Simulate blocking `25672` **in the lab only** and observe cluster health and logs.
3. Restore the rule, checking membership, quorum queues, and app connections.
4. Compare symptoms with an HTTP API permission error; avoid confusing network partitions with HTTP 401.

**Pass criteria:** Identify required inter-node ports and prepare a rollback plan before applying changes.

### Exercise F — Monitoring Without Admin Rights

1. Enable `rabbitmq_prometheus` on the test broker if applicable.
2. Inspect metrics listener `15692`.
3. Restrict access so only Prometheus or authorized agents reach this port.
4. Confirm Grafana can plot Prometheus metrics without needing an `administrator` API account.
5. Verify disallowed sources cannot reach the metrics endpoint.

**Pass criteria:** Monitoring plane separated from management plane; endpoint not public.

### Exercise G — Kubernetes Ingress Policy

1. Copy the sample NetworkPolicy into an approved lab manifest.
2. Substitute exact labels, namespaces, and ports.
3. Verify app TLS succeeds, admin HTTPS proxy works, Erlang peers connect, and Prometheus scrapes cleanly.
4. From an unauthorized pod, confirm Management/metrics/distribution are unreachable.
5. If applying deny-all egress, add required DNS and peer egress rules and re-test.

**Pass criteria:** Rules permit required flows, deny untrusted sources, and keep the cluster intact.

### Exercise H — Incident After a Firewall Change

Suppose a rule edit causes `rabbit-2` to leave the cluster while apps still connect to `5671` on `rabbit-1`, yet publisher confirms start timing out:

1. List checks in order: listeners, `4369`, actual distribution port, peer DNS, cookie, distribution TLS.
2. Check quorum availability, node membership, queue leaders, and net splits.
3. Propose rolling back the network rule before resetting/deleting queues.
4. Explain why purging queues or increasing retries endlessly will not "fix" a port block.

**Pass criteria:** Distinguish AMQP client paths from node-to-node paths without destroying data to work around network issues.

## 20. Production Readiness Checklist

- [ ] Management UI/HTTP API has no uncontrolled public endpoint.
- [ ] HTTP `15672` is disabled externally or bound to loopback/private + blocked by network rules.
- [ ] HTTPS `15671` uses valid certificates, hostname verification, and private admin access.
- [ ] HTTP API uses dedicated principals and minimal tags/ACLs; never `administrator` for normal apps.
- [ ] Secrets, tokens, cookies, and private keys never appear in logs, repos, or public CI commands.
- [ ] Apps can reach only the target AMQP listener; TLS enabled where required.
- [ ] Peer nodes can exchange `4369` and actual distribution ports; never exposed to the Internet.
- [ ] CLI-side range `35672–35682` is properly understood; remote CLI runs only from admin hosts.
- [ ] Erlang cookie managed as a secret; inter-node TLS evaluated if network encryption is required.
- [ ] Prometheus endpoint restricted to monitoring subnets; metrics never exposed publicly.
- [ ] Unused plugin listeners disabled or blocked.
- [ ] IPv4, IPv6, container port mappings, LBs, and Kubernetes NetworkPolicies all audited.
- [ ] Tested from both permitted and forbidden sources, not just HTTP status codes.
- [ ] Verified quorum/cluster health and publish → consume flow after rollout.
- [ ] Owner, change record, alert metrics, and message-preserving rollback plan documented.

## 21. Self-Check Questions

1. Why is `15672` not the port used by `RabbitTemplate.convertAndSend`?
2. Do the Management UI and HTTP API share the same listener? Why is blocking only the UI while leaving `/api` open insecure?
3. If you enable `15671`, is `15672` guaranteed to turn off automatically?
4. How does `management.tcp.ip=127.0.0.1` differ from simply visiting `http://localhost:15672` in a browser?
5. Which component listens on port `4369`?
6. How is the default distribution port `25672` derived from the AMQP port?
7. Is `35672–35682` a range of broker AMQP ports or CLI-side ports?
8. Why must node A and node B allow bidirectional communication per policy?
9. What does the Erlang cookie protect, and what does it **not** protect?
10. Does Spring AMQP TLS on `5671` encrypt Erlang distribution between nodes?
11. Why does an HTTP 403 from an untrusted source **not** prove the firewall blocked it?
12. When should the HTTP API sit behind a VPN/bastion/TLS reverse proxy?
13. Is the `monitoring` tag equivalent to `administrator`? Why avoid admin for dashboards?
14. How does the `management` user tag differ from `configure/write/read` on a vhost?
15. Why should Prometheus scrape `15692` instead of needing an admin account polling `/api/queues`?
16. Is an ingress-only Kubernetes NetworkPolicy sufficient if the namespace enforces deny-all egress?
17. If IPv4 management binds only to loopback, what else must be checked regarding IPv6 and other listeners?
18. If applications open AMQP connections cleanly yet quorum queues stall on publishes, which paths should you check?
19. Why is opening `4369/25672` to the entire Internet to run CLI commands wrong?
20. When altering firewall rules on a production cluster, what should rollback and smoke tests cover?

## References

- [RabbitMQ — Networking and Port Access](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Management Plugin, UI, HTTP API, TLS and Tags](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Clustering, Node Names and Ports](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Securing Inter-node and CLI Tool Communication with TLS](https://www.rabbitmq.com/docs/clustering-ssl)
- [RabbitMQ — TLS Support for Client Connections](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Authentication and Authorisation](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Prometheus Plugin](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [Spring Boot — RabbitMQ AMQP Configuration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
