# Cluster Member Discovery and Channel Protection

When a Java web application runs on multiple Apache Tomcat nodes behind a load balancer, enabling session replication takes more than adding a `<Cluster>` element. Nodes must **know who their peers are**, **deliver messages to the right addresses**, **detect departed members**, and **protect communication channels** from network faults or unauthorized access. Checking only the webapp over the HTTP Connector and declaring "the cluster works" can mask silent session-sync failures—until a node dies and users lose their state.

Tomcat uses **Apache Tribes** as the communication layer for `SimpleTcpCluster`. Tribes provides membership services to discover peers, senders/receivers to transmit messages, and an interceptor chain to inspect, filter, or adjust messages. Two key membership modes are **multicast discovery** via `McastService` and **static membership over TCP** via `StaticMembershipService`. In security-sensitive environments, static membership paired with **TLS PSK** or a genuinely trusted private network establishes clear communication boundaries.

This lesson belongs to the **Clustering and Availability** chapter of the Apache Tomcat architecture and operations module. It references **Tomcat 10.1.62 (November 2026)** documentation for modern TLS capabilities, covering discovery, heartbeats, member identity, failure detection, sender/receiver setup, trust boundaries, TLS PSK configuration, migration, troubleshooting, labs, and production checklists.

> **Principle:** Sharing a multicast address, `domain`, or application name **is not authentication**. Cluster Receiver and membership traffic must be restricted to authorized peers. On untrusted networks, never run plaintext clusters; choose private networks/VPN/IPsec or TLS PSK per your Tomcat version and test handshake failure cases too.

## 1. Why Is Member Discovery Needed?

Suppose `shop.war` runs on A, B, and C. When A updates an `HttpSession`, the Session Manager needs to know which members should receive the state. When B dies or C joins, the member list must update promptly.

~~~mermaid
flowchart TD
    L["Load balancer"] --> A["Tomcat A"]
    L --> B["Tomcat B"]
    L --> C["Tomcat C"]
    A <-->|"Tribes cluster channel"| B
    A <-->|"Tribes cluster channel"| C
    B <-->|"Tribes cluster channel"| C
    A --> DB["Shared database"]
    B --> DB
    C --> DB
~~~

| Component | Responsibility |
|---|---|
| Load balancer | Picks a node for HTTP requests and checks readiness |
| Membership | Tracks which nodes currently belong to the group |
| Sender/Receiver | Transports cluster messages between JVMs |
| Session Manager | Emits and applies session state/deltas |
| Interceptors | Checks membership, sends asynchronously, filters groups, collects metrics |
| Observability | Measures send errors, member flapping, and state recovery |

**LB readiness 200 does not prove session replication is healthy.** A node may serve HTTP cleanly while unable to communicate with peers.

## 2. Apache Tribes Architecture

~~~mermaid
flowchart TD
    C["SimpleTcpCluster"] --> M["Manager: DeltaManager/BackupManager"]
    C --> V["ReplicationValve"]
    C --> G["GroupChannel"]
    G --> MB["Membership"]
    G --> I["Interceptor chain"]
    G --> S["Sender / Transport"]
    G --> R["Receiver"]
    MB --> P["Known members"]
    S --> N["Peer Receiver"]
    N --> R
~~~

- `SimpleTcpCluster` coordinates cluster replication.
- `GroupChannel` is the Tribes communication layer.
- `Membership` emits node join/disappear notifications and maintains the member list.
- `Sender` manages outbound connections; `Receiver` accepts inbound messages.
- `Interceptor` processes messages and membership in XML declaration order.
- `ReplicationValve` and the Session Manager determine when state replicates.

`<Cluster>` can sit inside `<Engine>` or `<Host>`. Placement determines which virtual hosts/contexts share the messaging channel; decide based on deployment architecture.

## 3. Membership Traffic vs. Replication Traffic

With traditional multicast:

~~~text
Membership (UDP):
  A, B, C --> multicast 228.0.0.4:45564

Replication data (TCP):
  A Sender --> B/C Receiver ports
  B Sender --> A/C Receiver ports
~~~

**Multicast** announces presence and supports member discovery; actual session payloads travel mainly over the Receiver/Sender TCP channel. Thus successful UDP multicast does not guarantee TCP session replication works.

| Port Type | Example | Purpose |
|---|---|---|
| HTTPS ingress | 443/tcp | Client to reverse proxy |
| Tomcat HTTP Connector | 8080/tcp | Proxy to web application |
| Mcast group | 45564/udp | Heartbeat membership when using `McastService` |
| Tribes Receiver | 4000/5000 tcp | Default/configured cluster messages |
| Tribes secure Receiver | 5443/tcp (example) | Cluster TLS PSK data channel |
| JMX | Service-specific | Monitoring, not replication |

Port numbers distinguish concepts only. `Receiver.autoBind` may select a different port if enabled; static peer lists and firewalls must match the **actual** listening ports.

## 4. `McastService`: Dynamic Discovery Over UDP

Tomcat provides `org.apache.catalina.tribes.membership.McastService`, sending periodic heartbeats to an IPv4 multicast group. Nodes sharing the same address/port discover one another when the network permits multicast.

~~~mermaid
sequenceDiagram
    participant A as Tomcat A
    participant G as Multicast group
    participant B as Tomcat B
    A->>G: Heartbeat
    G-->>B: A's heartbeat
    B->>B: Add/refresh member A
    B->>A: Send session updates via Receiver
    Note over A: Crash or network partition
    B->>B: No heartbeat past dropTime
    B->>B: Suspect; optional TCP failure check
~~~

| Attribute | Tomcat 10.1 Docs Default | Role |
|---|---|---|
| `address` | `228.0.0.4` | Multicast group |
| `port` | `45564` | UDP group port |
| `frequency` | `500 ms` | Heartbeat send interval |
| `dropTime` | `3000 ms` | Missing-heartbeat threshold before suspecting loss |
| `bind` | Network interface/bind address | Selects NIC for multicast |
| `domain` | Configured value | Logical grouping, not authentication |
| `ttl` | JVM/network-dependent | Multicast hop limit |
| `recoveryEnabled` | `true` | Assists recovering failed multicast sockets |

### 4.1. Multicast Fragment in a Lab Network

~~~xml
<Membership className="org.apache.catalina.tribes.membership.McastService"
            address="228.0.0.4"
            port="45564"
            frequency="500"
            dropTime="3000"
            bind="10.10.20.11"
            domain="shop-lab" />
~~~

This fragment belongs **inside `Channel`**, not as a full `server.xml`. Nodes B and C use their corresponding bind addresses. In many cloud/Kubernetes infrastructures, multicast is disabled or blocked, so never assume this works everywhere.

### 4.2. Multicast Is Not Security

Group addresses and `domain` do not authenticate heartbeat senders or encrypt membership traffic. Another workload on the network with multicast access can pollute member views. Use network isolation/ACLs; when enabling a TLS data channel, prefer static membership because **multicast discovery remains plaintext even when the replication Channel uses TLS**.

## 5. `StaticMembershipService`: Explicit Peer List

`org.apache.catalina.tribes.membership.StaticMembershipService` uses TCP to manage and check preconfigured members.

| Criterion | `McastService` | `StaticMembershipService` |
|---|---|---|
| Discovery | UDP multicast | TCP to known peer list |
| Multicast network | Required | Not required |
| Node joins | Auto-discovers same group | Requires updating peer lists/deployment configs |
| Operability | Simple where network supports it | Easier to control allowlisted endpoints |
| Built-in security | None | None: still needs ACLs/TLS/trusted network |
| Pairing with Channel TLS | Discovery stays unencrypted | Recommended in modern Tomcat docs |

### 5.1. Node A Fragment (Without TLS Yet)

~~~xml
<Membership className="org.apache.catalina.tribes.membership.StaticMembershipService"
            connectTimeout="500"
            expirationTime="5000"
            rpcTimeout="3000">
    <LocalMember className="org.apache.catalina.tribes.membership.StaticMember"
                 domain="shop-staging"
                 uniqueId="{0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}"/>
    <Member className="org.apache.catalina.tribes.membership.StaticMember"
            host="10.10.20.12"
            port="5000"
            securePort="-1"
            domain="shop-staging"
            uniqueId="{16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31}"/>
</Membership>
~~~

- Node B needs matching local/peer entries with its own unique IDs.
- `LocalMember` may be omitted if all members, including local, are listed and Tomcat auto-identifies the local member.
- `securePort=-1` here means no secure receiver port is declared yet.
- `domain` is only a logical group; it is not an access key.
- `uniqueId` must be 16 bytes and unique per member.
- `host`/`port` must be reachable addresses, not arbitrary labels.

### 5.2. `channelStartOptions`

Tomcat requires `SimpleTcpCluster.channelStartOptions` to remain **15** (default `Channel.DEFAULT`) when using `StaticMembershipService`. Never disable membership startup flags to "strip multicast" if you selected the static service; all Channel components must initialize properly.

## 6. `StaticMembershipInterceptor` vs. `StaticMembershipService`

Tomcat also provides `org.apache.catalina.tribes.group.interceptors.StaticMembershipInterceptor`, adding static peers **in the interceptor chain** rather than solely via `Membership className=StaticMembershipService`.

Per documentation, this interceptor sits **after** `TcpFailureDetector` when used, e.g.:

~~~xml
<Interceptor className="org.apache.catalina.tribes.group.interceptors.TcpFailureDetector"/>
<Interceptor className="org.apache.catalina.tribes.group.interceptors.StaticMembershipInterceptor">
    <LocalMember className="org.apache.catalina.tribes.membership.StaticMember"
                 domain="shop-staging"
                 uniqueId="{0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}"/>
    <Member className="org.apache.catalina.tribes.membership.StaticMember"
            host="10.10.20.12"
            port="5000"
            securePort="-1"
            domain="shop-staging"
            uniqueId="{16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31}"/>
</Interceptor>
~~~

This is a fragment only. **Do not confuse `StaticMembershipInterceptor` with `StaticMembershipService`.** When mixing static and dynamic discovery in legacy configs, test duplicate identities, host/port mismatches, and behavior against your exact Tomcat release changelog.

## 7. `Receiver` and `Sender`: Cluster Data Endpoints

`Receiver` listens for cluster messages; it is not an HTTP Connector. Example:

~~~xml
<Receiver className="org.apache.catalina.tribes.transport.nio.NioReceiver"
          address="10.10.20.11"
          port="5000"
          autoBind="1"
          maxThreads="8"/>
~~~

| Attribute | Meaning |
|---|---|
| `address` | NIC/IP dedicated to cluster traffic |
| `port` | Cluster receiver TCP port |
| `autoBind` | Range to try alternate ports if primary port is busy |
| `securePort` | TLS-enabled receiver port when configured |
| `maxThreads` | Thread pool receiving cluster messages; not the Servlet worker pool |

Typical `Sender`:

~~~xml
<Sender className="org.apache.catalina.tribes.transport.ReplicationTransmitter">
    <Transport className="org.apache.catalina.tribes.transport.nio.PooledParallelSender"/>
</Sender>
~~~

`Sender` transmits to multiple peers and manages connection pools and timeouts. Verify network paths **bidirectionally**. Node A reaching B does not guarantee B can reach A if firewalls/routes/NAT are asymmetric.

### 7.1. Actual Bound Port Can Differ from Configured Port

If `Receiver` binds another port via `autoBind`, static `Member` definitions or firewalls pointing at the old port will fail. Depending on Tomcat version, JMX exposes `boundPort`/`boundSecurePort` showing actual bound ports. When ACLs require fixed ports, configure and verify them explicitly.

### 7.2. Never Expose `Receiver` to the Internet

`Receiver` accepts serialized session data. Restrict ingress sources to authorized cluster peers and bind internal interfaces. A private IP alone is insufficient if untrusted workloads share the subnet.

## 8. `TcpFailureDetector` and Dead-Node Detection Timeouts

`org.apache.catalina.tribes.group.interceptors.TcpFailureDetector` verifies suspected lost-heartbeat nodes via TCP to cut false positives.

~~~text
Heartbeat missing > dropTime
              |
              v
       Mark member suspect
              |
              v
          TCP check
           /    \
       Alive    Failed
        |         |
   Keep member  Report disappearance
~~~

| Config / Metric | Purpose |
|---|---|
| `McastService.frequency` | Heartbeat interval |
| `McastService.dropTime` | Suspect timeout threshold |
| `StaticMembershipService.connectTimeout` | TCP connect timeout |
| `StaticMembershipService.expirationTime` | Freshness threshold |
| `TcpFailureDetector.connectTimeout` | TCP verification timeout |
| LB health interval/threshold | Detects HTTP backend unreadiness |

**Membership failure detection differs from LB failover timing.** Even if `memberDisappeared` fires in 3 seconds, session recovery still depends on replication state, LB detection, client retries, and app compatibility.

In modern secure Channels, `TcpFailureDetector` does not send test messages the same way non-TLS setups do; avoid relying on `performSendTest` from old examples to assume member verification is authenticated.

### 8.1. False Positives

GC stop-the-world pauses, CPU throttling, multicast packet loss, network jitter, firewall states, or receiver saturation can all cause member flapping. Tune from measurements—never drop `dropTime` aggressively just to look good on RTO spreadsheets.

## 9. Interceptor Chain and Ordering

Tribes processes outbound messages in declaration order and inbound messages in reverse order.

~~~text
Outbound:
  App -> Interceptor 1 -> Interceptor 2 -> Transport

Inbound:
  Transport -> Interceptor 2 -> Interceptor 1 -> App
~~~

Common interceptors:

- `TcpFailureDetector`: verifies suspected members.
- `MessageDispatchInterceptor`: asynchronous send queue.
- `ThroughputInterceptor`: throughput metrics/logging per config.
- `DomainFilterInterceptor`: filters members by logical domain.
- `StaticMembershipInterceptor`: adds static members via the interceptor chain.

**Order is not cosmetic.** Reordering changes message handling and failure checks. With modern TLS PSK, do not add `EncryptInterceptor` to the stack.

### 9.1. `DomainFilter` Is Not Authentication

`DomainFilterInterceptor.domain` filters by logical domain string—it does not verify who is speaking. Isolate production and staging at the network and identity/secret layers, not just by renaming `domain`.

## 10. Threat Model: Cluster Messages Are Sensitive Data

Session replication can carry serialized objects, auth state, user preferences, and PII. Separate network security from session consistency.

| Risk | Consequence | Control |
|---|---|---|
| Eavesdropping | Exposed serialized session data | Trusted network or TLS PSK |
| Message injection/tampering | Corrupted state, untrusted deserialization risk | Peer allowlists, integrity, hardened nodes |
| Rogue member | Membership noise, misdirected state | Static membership + ACLs/TLS |
| Flood/DoS | Exhausted Receiver CPU, sockets, logs | Firewalls, segmentation, rate/capacity controls |
| Leaked PSK | Attacker accesses secure channel if reachable | Secret management, rotation, incident response |
| Compromised valid member | Peer can inject malicious data | Host hardening, least privilege, patching |
| Staging accidentally joins production | Data leaks, broken membership | Network isolation, explicit peer lists |

Never rely solely on private IPs to declare every node trusted; neighboring workloads on an overly open subnet can still connect.

### 10.1. Defense in Depth

- Permit only approved peers to connect to Receiver/membership ports.
- Never expose cluster channels via public ingress or the Internet.
- Protect secrets/configs and alert on peer list changes.
- Monitor join/disappear events and TLS handshake failures.
- Separate staging and production via network policies, not just `domain`.
- For high-security environments, test negative cases (peer missing key, unauthorized source IP).

## 11. Trusted Networks: LAN, VPN, and IPsec

Tomcat recommends running clusters on secure networks—dedicated private LANs, VPNs, or IPsec; where the underlying network cannot be trusted, modern Tomcat supports Channel TLS PSK.

| Model | Advantage | Limitation |
|---|---|---|
| Private LAN + ACL | Low latency, straightforward on tight infra | Still requires host/network isolation |
| VPN | Protects traffic across subnets | Tunnel failures, MTU, key lifecycle |
| IPsec | Network-layer protection | Complex routing/config |
| Tribes TLS PSK | Confidentiality/integrity on cluster data channel | Runtime/key dependent; does not stop DoS |

Example logical policy:

~~~text
Tomcat A 10.10.20.11 <-> Tomcat B 10.10.20.12

Allow: A -> B TCP 5443, B -> A TCP 5443
Deny:  Internet -> A/B cluster ports
Deny:  Staging -> Production cluster ports
Deny:  Unrelated workloads -> A/B cluster ports
~~~

If a plaintext Receiver port still exists, block or restrict it strictly away from untrusted sources. **TLS does not replace firewalls.**

## 12. Tomcat 10.1.62: TLS PSK on Apache Tribes

Tomcat 10.1.62 documentation describes **TLS with a pre-shared key (PSK)** for `GroupChannel`. Key requirements:

1. OpenSSL-FFM support (Java 22+ and OpenSSL) **or Tomcat Native 1.2.17+**, per that release's docs.
2. On every member: `Channel secure="true"`.
3. Matching `pskIdentity` and `pskKey` across members.
4. `pskKey` is a sufficiently random hex-encoded secret.
5. Each `Receiver` defines `securePort`.
6. Each static `Member` declares the peer's matching `securePort`.
7. Prefer static membership: multicast discovery remains **plaintext** even when Channel TLS is enabled.
8. If the runtime lacks TLS support, Channel startup must fail rather than silently falling back to plaintext.

**Tribes TLS does not use JSSE** in current docs; HTTPS Connector or `SSLHostConfig` settings do not protect session replication.

| Attribute | Role |
|---|---|
| `Channel.secure` | Enables TLS-PSK when runtime supports it |
| `Channel.pskIdentity` | PSK identity; must match across peers |
| `Channel.pskKey` | Hex shared secret; must be kept confidential |
| `Channel.pskProtocol` | `TLSv1.2` or `TLSv1.3` (default `TLSv1.3`) |
| `Channel.pskDigest` | `SHA256`/`SHA384` for TLS 1.3 |
| `Receiver.securePort` | Local member's TLS cluster port |
| `Member.securePort` | Remote member's TLS port |

### 12.1. The `"secure"` Naming Trap

`<Channel secure="true">` enables TLS. By contrast, `SimpleTcpCluster.channelSendOptions="secure"` (flag 16) is documented as **not implemented**. Never cite that send-option flag as proof of encrypted cluster traffic.

### 12.2. PSK Requirements

A 32-byte random key encoded as 64 hex characters provides ample entropy for 256-bit ciphers; generate it with a cryptographic RNG and guard it like any credential. Never paste real keys into Markdown, Git, tickets, startup logs, or public CLI arguments. Configure `pskKey` only via approved secret-injection/property mechanisms supported by your Tomcat deployment.

## 13. Combining Static Membership and a Secure Channel

Two-node model:

~~~mermaid
flowchart LR
    A["Tomcat A 10.10.20.11"] <-->|"Tribes TLS PSK TCP 5443"| B["Tomcat B 10.10.20.12"]
    A --> M1["Static peer B"]
    B --> M2["Static peer A"]
~~~

Both nodes share the same PSK, yet keep distinct `LocalMember.uniqueId` values. Each lists accurate peers, binds its Receiver to a private IP, and opens `securePort` for peers. Unused TCP/UDP ports are blocked by firewalls.

### 13.1. Illustrative `Channel` Fragment on Node A

~~~xml
<Channel className="org.apache.catalina.tribes.group.GroupChannel"
         secure="true"
         pskProtocol="TLSv1.3"
         pskIdentity="shop-staging-psk"
         pskKey="REPLACE_WITH_64_RANDOM_HEX_CHARACTERS">
    <!-- Membership, Sender, Receiver, and Interceptors
         must be defined as shown below. -->
</Channel>
~~~

**Do not deploy this fragment verbatim**: `pskKey` is an intentionally invalid placeholder that must come from an approved secret store. `Channel` must sit inside a complete `SimpleTcpCluster`, and Node B must use compatible secure Channel and PSK settings.

## 14. Static Members and Secure Receiver: Per-Node Configuration

The prior section introduced `Channel secure="true"` and PSK. The following fragments show **additional components inside the same `Channel`** across two lab Tomcats. Never copy fragments blindly into production; place them inside `SimpleTcpCluster` with provisioned secrets.

**Node A:**

~~~xml
<Membership className="org.apache.catalina.tribes.membership.StaticMembershipService">
    <LocalMember className="org.apache.catalina.tribes.membership.StaticMember"
                 domain="shop-staging"
                 uniqueId="{0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}"/>
    <Member className="org.apache.catalina.tribes.membership.StaticMember"
            host="10.10.20.12" port="5000" securePort="5443"
            domain="shop-staging"
            uniqueId="{16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31}"/>
</Membership>

<Receiver className="org.apache.catalina.tribes.transport.nio.NioReceiver"
          address="10.10.20.11"
          port="5000"
          autoBind="1"
          securePort="5443"
          maxThreads="8"/>
~~~

**Node B:** uses identical `pskIdentity` and `pskKey`, with local `uniqueId` `{16,...,31}`, peer `uniqueId` `{0,...,15}`, `Receiver.address` `10.10.20.12`, and `Member.host` `10.10.20.11`. Both nodes set `Receiver.securePort=5443`.

Checklist:

1. Bind address actually exists on the node's NIC.
2. Firewall restricts the secure port solely to peers.
3. If plaintext port 5000 still listens, block it from all untrusted sources.
4. `Member.port` and `Member.securePort` match the peer's `Receiver`.
5. `uniqueId` values never collide; `domain` matches, though never treated as auth.
6. `channelStartOptions=15` when using `StaticMembershipService`.
7. `Sender`/`Transport`, `ReplicationValve`, and Session Manager are properly placed in the full config.

## 15. Interceptors, Versions, and Compatibility

Some legacy deployments still use `EncryptInterceptor` to encrypt replication. **Tomcat 10.1.62 marks `EncryptInterceptor` deprecated and advises against it for protecting cluster traffic.** Modern deployments should use Channel TLS PSK with a compatible runtime, or a trusted private/VPN/IPsec network.

Per the migration guide, Tomcat 10.1.56 altered `EncryptInterceptor`'s data structure; upgrading across that boundary may require stopping and restarting all members together rather than performing a standard rolling upgrade.

Specifically:

- Never copy legacy `EncryptInterceptor` examples into new clusters.
- Never treat AES/GCM in a legacy interceptor as a complete answer to trust/DoS threats.
- Peers must run compatible versions, protocols, and serialization formats.
- Never mix plaintext and TLS PSK nodes expecting them to "auto-negotiate."
- Review changelogs and compatibility notes before rolling cluster upgrades.

## 16. Secret Management and PSK Rotation

A PSK is a **shared secret** across all members. When every node shares one key, compromising one node exposes the entire cluster's key.

Safe rotation workflow:

1. Generate the new key using a cryptographic random generator in an approved environment.
2. Store it in a secret manager with least-privilege read access; never commit to Git.
3. Verify which property substitution/secret injection mechanism `Channel` **actually supports**; never assume Tomcat reads arbitrary environment variables automatically.
4. Plan synchronized updates across members since old and new keys do not interoperate; absent supported dual-key handling, schedule a maintenance window or separate migration topology.
5. Validate in a lab, confirming member joins and session replication.
6. Rotate production per runbook while watching member views and session loss.
7. Revoke the old key and scrub backups/logs containing secrets per policy.
8. If key exposure is suspected, treat it as a security incident and investigate node compromise—do not merely rotate the PSK string.

Example key generation **on an authorized operator workstation**, keeping output out of docs/tickets:

~~~bash
# Run locally on a managed secure device.
# Output is a secret: never paste into chat/git/logs.
openssl rand -hex 32
~~~

`pskIdentity` is not a secret replacing `pskKey`; keep both synchronized per contract.

## 17. What Does TLS PSK Protect—and What Does It Not?

When properly configured on a supported runtime, Channel TLS PSK provides encryption and integrity for the data channel. Still, a cluster is not **unconditionally secure**.

| Protection | Assessment |
|---|---|
| Confidentiality/integrity on TLS channel | Primary goal of TLS PSK |
| Access restricted to key holders | PSK proves shared-key possession, not per-node certificate identity |
| Plaintext multicast discovery | Not protected by TLS data channel |
| Compromised host already holding PSK | TLS cannot stop a compromised authorized peer |
| Flooding/DoS, SYN/resource exhaustion | Requires firewalls/segmentation/capacity controls |
| Session replication conflicts or RPO | TLS does not turn session updates into durable transactions |
| Network path to plaintext receiver | Must be blocked by ACLs; enabling TLS does not replace network policy |

### 17.1. Security and Availability Are Distinct Properties

Valid TLS can still break cluster availability via key mismatches, clock/runtime issues, unbound sockets, or full sender queues. Conversely, a plaintext cluster may replicate cleanly in a lab while failing production security standards.

Verify **secure transport health**, **member health**, **replication success**, and **user-facing session continuity** independently.

## 18. Containers/Cloud: Cluster Members with Changing Addresses

On static VMs, keeping `Member.host=10.10.20.12` stable is straightforward. In orchestrators:

- Pod/instance IPs change across restarts and replacements.
- Replica counts shift via autoscaling.
- UDP multicast is often unsupported by overlay networks.
- Service DNS may resolve multiple endpoints rather than a single fixed member identity.
- Rolling deploys run two incompatible session-serialization versions concurrently.
- Default `NetworkPolicy` may block east-west cluster ports.

### 18.1. Define an Explicit Discovery Policy

Three typical approaches:

1. **Static nodes:** stable peer list managed via configuration.
2. **`StaticMembershipService` + automation:** deployment automation renders updated peer lists for the topology; manage restarts/reconfigs intentionally rather than assuming Tomcat polls DNS continuously.
3. **Dynamic membership:** only where network multicast is supported and trust boundaries fit.

If node-independent session storage is desired, consider an external session store with explicit integration rather than forcing Tribes all-to-all onto rapidly churning container topologies. That is an architectural trade-off—not a claim that Tomcat clusters cannot run in containers.

### 18.2. Kubernetes Deployment Checklist Example

- Use stable Pod/Stateful identities or a controller managing peer lists.
- Create discovery records scoped strictly to the target namespace/cluster.
- Never assume a headless Service automatically configures Tribes membership.
- Open `NetworkPolicy` strictly for peer-to-peer ports; never route Tribes through public Ingress.
- Never embed PSKs in unprotected ConfigMaps; use Secret management and RBAC.
- If cluster TLS needs native libraries, verify they exist inside the container image.
- Test scale-up, scale-down, rescheduling, and key rotation.
- Monitor Cluster membership separately from Kubernetes `Ready`.

## 19. Member Identity, IP, Port, and Topology Consistency

Every member needs a clearly defined identity:

~~~text
Member A
  domain=shop-prod
  uniqueId=16-byte stable identifier
  address=private address on replication NIC
  port=plain receiver (if configured)
  securePort=TLS receiver
~~~

A single typo can point two entries at one node or assign identical `uniqueId` values to two instances.

### 19.1. Dangerous Configurations

- Cloning VM/container images with a baked static `uniqueId` reused on every node.
- Peer lists holding stale hostnames/IPs after instance replacement.
- `Receiver` `autoBind` picking a new port while `Member.port` keeps the old one.
- A peer accidentally joining the production `domain` while running a staging WAR.
- A and B holding mismatched PSKs after an unsynchronized rotation.
- Network policy allowing `securePort` while blocking required static membership control traffic.
- Dynamic and static discovery double-counting one node as two members due to mismatched identity fields.

Maintain a single source of truth for topology: IDs, DNS/IPs, active versions, expected secure ports, and secret generations.

## 20. Membership Health Is Not LB Readiness

This scenario occurs frequently:

~~~text
Tomcat A /health/ready -> HTTP 200
Tomcat B /health/ready -> HTTP 200

Yet A <-> B cluster link is severed
=> LB keeps routing requests normally.
=> Session updates fail to replicate.
=> B lacks recent state when A crashes unexpectedly.
~~~

| Signal | Question Answered |
|---|---|
| LB TCP check | Is the Connector accepting connections? |
| HTTP readiness | Can the app serve new requests per contract? |
| Tribes membership | Does the node see peers and join/leave events? |
| Receiver/Sender health | Are messages actually flowing? |
| Session replication tests | Can state written on A be read on B? |
| End-to-end failover probe | Does the user workflow survive failover? |

### 20.1. Why Not Collapse Everything into One Liveness Probe?

If A's liveness fails solely because B lost its replication link, the orchestrator restarts A and destroys even more sessions. Readiness should reflect request-serving policy, while liveness must avoid depending heavily on remote peers where it could trigger a restart storm.

Define degraded modes clearly: should traffic still be accepted, should session-mutating requests be shed, or should users be asked to re-authenticate per policy?

## 21. Replication ACKs and RPO Are Not the Same Concept

`SimpleTcpCluster.channelSendOptions` lets you choose send semantics:

| Option | General Meaning |
|---|---|
| `asynchronous` (8, docs default) | Queues and sends separately; risks out-of-order delivery or lost updates on crash |
| `use_ack` (2) | Waits for message receipt ACK |
| `synchronized_ack` (4, requires `use_ack`) | ACKs after the receiver processes the message per contract |
| `secure` (16) | **Not implemented**; not a TLS switch |

Balance request latency, throughput, and tolerable session-loss windows. `use_ack`/`synchronized_ack` **do not guarantee** a session update hit a durable transaction store, nor can they rescue an in-flight request when a JVM dies.

### 21.1. Questions to Test

- Right after a session-updating request returns 200, does node B hold the new copy?
- If A is killed immediately after returning the response, what state does B read?
- If peer B stops ACKing, how do requests on A behave?
- If A and B lose connectivity for 5 seconds and recover, what happens to state?
- Under concurrent requests on the same session, do lost updates occur?

Determine RPO strictly by testing your deployed Session Manager and send options.

## 22. Relationship with `DeltaManager` and `BackupManager`

Membership feeds the Session Manager, yet does not prove the Session Manager is enabled or succeeding.

- `DeltaManager` replicates session state to known members; with larger node counts, serialization and network fan-out grow.
- `BackupManager` distributes primary/backup pairs across members; backup placement and membership churn matter greatly.
- `<distributable/>` in the webapp signals distributed session capability—**it does not build a cluster**.
- Session attributes must be serializable with compatible class versions across nodes.
- Deep mutations inside mutable session objects without calling `setAttribute` may bypass delta replication depending on Manager semantics.
- Session replication never substitutes for persisting payment/order transactions in a durable database.

### 22.1. When Membership Views Break, What Happens to Session Continuity?

| Membership Error | Likely Consequence |
|---|---|
| B missing from A's view | A skips sending updates to B |
| C seen as duplicate | Duplicate sends or corrupted member state |
| Member A flaps continuously | Replication/recovery thrashing or instability |
| Wrong `domain`/`uniqueId` | Joins wrong group or mis-maps members |
| B receives bytes yet fails deserialization | State ignored even though TCP link is healthy |
| Sender queue full | Replication lags/drops per policy, hurting RPO |

Never stop debugging at "TCP connected"; prove a session marker updated on A can be read on B.

## 23. Security of Session Payloads and Java Serialization

Clusters ship serialized application object graphs. A malicious, incompatible, or oversized object can cause read/write faults, heap pressure, or data security incidents.

Controls:

- Connect only **trusted peers**; never let Receivers accept arbitrary workloads.
- Patch Tomcat/JDK and serialization libraries per security policy.
- Never store passwords, tokens, credentials, or needless payloads in `HttpSession`.
- Cap session size and mutation frequency.
- Use simple `Serializable` DTOs compatible across rolling versions.
- Monitor logs for deserialization exceptions, missing classes, and version mismatches.
- Never mistake TLS for validation of serialized session contents/semantics.
- Keep critical business data in databases/stores with proper transactions and idempotency.

### 23.1. Avoid Leaks via Logs and Packet Captures

Heartbeat/replication logs and packet captures can expose peer IPs, session IDs, serialized state, and other metadata. Capture packets only in authorized labs/private networks, store files under strict ACLs with short retention, and never post raw captures in public tickets or chats.

## 24. Monitoring and JMX for Clusters

`GroupChannel` and components expose JMX MBeans when `jmxEnabled=true`, depending on version and config. ObjectNames can vary across nodes; never hard-code unverified JMX paths.

| Signal | Purpose |
|---|---|
| Member count and expected peer IDs | Does the cluster see all nodes? |
| Member joined/disappeared events | Detects flapping or rollouts |
| Receiver listen/bound ports | Bound to expected NIC/port? |
| Sender connect failures/timeouts | Egress/firewall/DNS issues |
| Replication messages sent/received | Is data actually flowing? |
| Async dispatch queue/overflow | Backpressure and delayed-update risk |
| TLS handshake failures | Key mismatches, missing runtime support, rogue peers |
| Session replication/deserialization errors | Is state being applied cleanly? |
| JVM CPU/GC/thread counts | Bottlenecks starving heartbeats |
| LB health/readiness | Receiving HTTP requests? |
| Synthetic session failover | Real end-to-end state continuity |

Depending on Tomcat release and exporters, not every metric ships with a fixed name out of the box. Validate dashboards against actual MBeans, collectors, and units.

### 24.1. Suggested Structured Log Event

~~~json
{
  "timestamp": "2026-11-28T14:00:00Z",
  "service": "shop-tomcat",
  "node": "tomcat-b",
  "event": "cluster_member_disappeared",
  "peer": "tomcat-a",
  "member_domain": "shop-prod",
  "reason_category": "heartbeat_timeout"
}
~~~

Never log `pskKey`, raw session cookies, serialized state, or auth headers. Correlate events with JVM GC, network, and load balancer logs by timestamp.

## 25. Investigating "HTTP Is Healthy Yet Cluster Nodes Don't See Each Other"

Start from simple boundaries:

1. Check Tomcat logs for Channel startup and cluster errors.
2. Verify whether `McastService` or `StaticMembershipService` is actually active.
3. Confirm `Receiver` bound the expected NIC/port.
4. Verify peer hostnames/IPs, `domain`, `uniqueId`, and `securePort`.
5. Confirm **bidirectional** firewall/`NetworkPolicy` ingress and egress.
6. For multicast, verify the network allows the UDP group and port; never assume Kubernetes supports multicast.
7. For TLS, check OpenSSL-FFM/Tomcat Native availability, PSK identity/key/protocol, and handshake logs.
8. Verify members run compatible versions and configs.
9. Inspect JMX member views and sender/receiver metrics.
10. Create a sanitized session marker and test real replication.

### 25.1. Read-Only Commands in Lab/Linux

~~~bash
# Inspect listening TCP ports (requires appropriate privileges).
ss -lntp

# Inspect UDP sockets if using McastService.
ss -lunp

# Check network route to a peer without modifying configuration.
ip route get 10.10.20.12
~~~

Follow environment diagnostics policies. `ss` proves a socket is bound—it does not prove peers are authorized, TLS handshakes succeed, or sessions replicate.

### 25.2. When Suspecting ACLs

Test from the exact source node to the exact destination secure port. A successful TCP probe proves reachability, not a valid TLS PSK handshake. Never inject raw handcrafted cluster packets at a `Receiver` to "test"; use lab Tomcat members and application-level session probes.

## 26. Symptom → Possible Cause Table

| Symptom | Possible Cause | Check |
|---|---|---|
| No members discovered | Multicast unsupported, wrong static list | Membership class, UDP/TCP reachability |
| A sees B, B does not see A | Asymmetric firewall/routing, mismatched peer config | Bidirectional ACLs, hostnames/ports |
| Duplicate member appears after each restart | `uniqueId`/host/port mismatch, mixed discovery | Member definitions, versions, logs |
| Member flapping | GC pauses, packet loss, overly tight timeouts | GC/network/heartbeat distributions |
| TLS Channel startup fails | Missing OpenSSL/Tomcat Native, bad PSK/protocol | Native runtime, Channel config |
| Repeated TLS handshake failures | PSK identity/key mismatch, wrong peer | Secret generation, ACLs, releases |
| Secure Channel works, multicast logs noisy | Plaintext dynamic discovery / untrusted join attempts | Switch to static, restrict multicast |
| HTTP readiness passes, failover loses sessions | Replication disabled or Session Manager broken | Replication tests, manager, serialization |
| Session state diverges across nodes | Pending updates, ordering/concurrency | Send options, app mutation semantics |
| Low replication throughput | Serialization, queues, receiver CPU/network | Message bytes, queues, JVM CPU |
| Updates take seconds to reach peers | Async queue/backpressure | Queue metrics, load profile |
| Receiver port drifts | `autoBind` picked a different port | `boundPort`, peer config |
| Newly joined node lacks sessions | State transfer incomplete, incompatible classes | Manager logs, warm-up/readiness |
| Cluster stops communicating after upgrade | Protocol/serialization/version mismatch | Release notes and migration plan |

## 27. Specific Alerts for Unauthorized Members

In a TLS/static architecture, suspicious signals include:

- Connections to a secure `Receiver` from IPs outside the peer allowlist.
- Unexplained spikes in PSK handshake failures.
- Members joining with identities absent from inventory.
- Unexpected staging nodes/domains appearing in production.
- Unapproved PSK or peer list modifications without a change record.
- Plaintext Receiver ports scanned or hit from external sources.

Initial response: preserve redacted logs, isolate unauthorized network paths per incident runbook, assess host/secret exposure, and evaluate impacted session state. Never disable entire production networks unilaterally without authorization if doing so could trigger a severe outage.

## 28. Lab Exercise: Topology and Objectives

**Goal:** prove a Tomcat cluster discovers/verifies members, transmits session state on the right ports, handles failures, and—under TLS PSK—rejects peers lacking the key. Run only in approved lab/staging environments.

~~~text
           Test client / Browser
                   |
               HTTPS LB
                   |
          +--------+--------+
          |                 |
      Tomcat A          Tomcat B
      10.10.20.11       10.10.20.12
      /shop             /shop
      secure 5443       secure 5443
          |                 |
          +-- Tribes TLS ---+
~~~

Preparation:

- Two Tomcat 10.1 instances at matching patch levels and compatible JDKs.
- Required Native/OpenSSL TLS support when testing a secure Channel.
- Lab WAR with `<distributable/>` and `Serializable` session attributes.
- One endpoint to write/update a synthetic marker in the session and one to read it back.
- Non-public network, peer-only firewalls, synthetic user data.
- Config snapshots and rollback/stop procedures.
- Logs/JMX for membership, receiver, sender, and session replication.
- No production databases, production credentials, or external third-party services.

### 28.1. PASS Criteria

| Behavior | Criterion |
|---|---|
| Membership | A sees B and B sees A within observation window |
| Addresses | Peers talk to actual bound receiver IPs/ports |
| Replication | Marker updated on A is readable on B |
| Member removal | B's departure is logged without crashing A |
| Member rejoin | B's return is detected; state recovers per Manager |
| TLS PSK | Secure mode works with matching key; wrong key is rejected |
| Isolation | Non-allowlisted hosts have no path to cluster ports |
| LB | Routes by health policy; membership not confused with HTTP readiness |
| Safety | Zero secrets/session IDs leaked in logs/captures |

### 28.2. Reproducibility Notes

Record Tomcat/JDK versions, native libraries, network namespaces, effective cluster XML config, PSK generation ID (never the key), WAR version, session manager, timeouts, and test timestamps.

## 29. Lab 1: Discovery on a Trusted Lab Network

To understand basic mechanics before TLS:

1. Enable `SimpleTcpCluster` on A and B with a replication-capable Manager.
2. Run `McastService` on a multicast-capable lab network, or choose `StaticMembershipService` if multicast is unavailable.
3. For `McastService`, set identical `address/port/domain` on both nodes and bind the proper NIC.
4. For `StaticMembershipService`, configure exact peer lists, unique IDs, and receiver ports for A/B.
5. Start A, then B; record member join times and member counts.
6. Create a safe session marker on A.
7. Read the marker on B via a controlled direct test path or LB routing.
8. Stop B; observe `memberDisappeared` and verify A keeps serving.
9. Start B; observe `memberAdded` and state transfer/recovery.
10. Never conclude security is sound simply because session replication works.

Never test multicast discovery on public subnets. When using static membership, verify `channelStartOptions=15`.

### 29.1. Verifying Session State

Use a lab-only random marker rather than logging raw `JSESSIONID`. Sending a follow-up request to B with A's session cookie may require an LB routing override in the lab; restrict endpoint access and expose only simple attributes.

### 29.2. Results to Record

~~~text
Start A -> member count:
Start B -> A sees B after:
A -> B marker visible after:
Stop B -> memberDisappeared after:
Restart B -> memberAdded after:
Observed receiver bound ports:
Any replication / serialization errors:
~~~

## 30. Lab 2: Enabling TLS PSK and Testing Mismatched Keys

Run only when your runtime **genuinely** includes OpenSSL-FFM (Java 22+ and OpenSSL) or a supported Tomcat Native version, with static peer lists and `securePort` configured on each node.

1. Provision a fresh PSK from the lab secret store without printing the key to logs.
2. Set `Channel.secure=true` and identical `pskIdentity`/`pskKey`.
3. Configure matching `Receiver.securePort` and `Member.securePort`.
4. Restrict source/destination ACLs to A↔B only.
5. Start nodes and verify Channel startup, membership, and session marker replication.
6. Verify actual secure transport via Tomcat logs/runtime, peer connections, and tests with/without PSK; never treat "TCP port open" as proof of TLS.
7. In the isolated lab, change B's key to **a different key** and restart B.
8. Expect B to fail establishing a TLS cluster connection; clear errors should appear with zero silent fallback to plaintext.
9. Restore the matching key and confirm membership/state continuity return.
10. Save redacted test evidence and clean up lab keys and temporary configs.

### 30.1. Do Not Expect a Generic TLS Client Without PSK to Succeed

A plain `openssl s_client -connect` without proper PSK/protocol options may fail even while Tomcat's secure Channel works; that does not mean the cluster is broken. Prefer member-to-member tests and protocol-aware diagnostics.

### 30.2. Inspecting the Discovery Control Plane

If attempting TLS + `McastService`, remember multicast heartbeats **still travel in plaintext**. In a lab you may observe traffic types, though never capture/post raw packets containing application data. Production should prefer static membership and network isolation per documentation.

### 30.3. Testing Key Rotation

Suppose A holds PSK generation 1 and B holds generation 2: the two members may fail to connect. Document downtime/availability risks in the key-rotation runbook. Never perform ad-hoc rolling key swaps on a shared-PSK cluster without a documented compatible mechanism.

## 31. Lab 3: Simulating Packet Loss and Network Partitions

Run only in labs where you have permission to alter networking; never cut production or shared networks.

Scenarios:

| Fault Injection | Observation |
|---|---|
| Block UDP multicast between A/B | `McastService` drops heartbeats; TCP checks help distinguish |
| Block TCP `securePort` one-way | Sender failures, asymmetric replication loss |
| Block TCP `securePort` both ways | Members cannot exchange state |
| Inject lab network delay / GC pause | False positives/flapping and queueing |
| Restart `Receiver` on a different port | Static member config goes stale |
| Alter `uniqueId` or `domain` | Membership view mismatch |
| Stop peer abruptly | Detection and recovery timeline |
| Back up the receiver | Queue/CPU latency and session update lag |

Measure:

- Member views before/after.
- Detection and rejoin durations.
- Session replication error rates.
- Queued/failed messages.
- End-to-end marker/RPO behavior.
- HTTP readiness and LB routing independently of member views.
- CPU, GC, network drops, and Tomcat logs.

### 31.1. Never Derive RTO from Heartbeat Frequency

RTO must be measured from when a node stops serving until clients succeed again—encompassing LB detection, routing, session rehydration, and client retries. `frequency=500` does not mean a 500 ms RTO.

## 32. Production Diagnostic Runbook

### Before Changing Configuration

1. Identify exact running cluster versions and Session Manager.
2. Pull approved peer/domain/unique IDs/ports without copying raw secrets.
3. Document topology and expected peer count.
4. Verify inter-peer network ACLs and native TLS availability.
5. Capture baseline member/replication metrics, LB readiness, and session continuity.
6. Prepare a change window/rollback; never edit all nodes simultaneously without testing.

### When a Member Disappears

1. Check Host/JVM liveness and HTTP readiness separately.
2. Check `memberDisappeared`/failure detection logs with timestamps.
3. Verify `Receiver` bindings and static peer `host`/`securePort`/`uniqueId`.
4. Check network/firewalls/DNS/cgroup/GC pauses.
5. With TLS, inspect handshake error categories, PSK generation, and runtime support.
6. Check replication queues/errors and session freshness.
7. Separate "lost membership" from "node lost HTTP availability."
8. Assess user impact, login failures, session loss, and RTO/RPO.
9. Never enable cluster-wide debug logging or raw packet captures containing session data without approval.

### During Recovery

1. Restore compatible network paths/secrets/configs.
2. Confirm bidirectional member views.
3. Run a synthetic session state check on the recovered node.
4. Confirm no duplicate members or growing queues remain.
5. Gradually re-enable LB traffic once health and capacity check out.
6. Monitor session failures, p99, and replication lag.
7. Record root cause, change logs, alert tuning, and regression tests.

## 33. Performance: Membership Is Not Free

Cluster channels consume extra CPU, network, sockets, threads, and heap allocations. Under heavy Session Manager updates, throughput can be limited by serialization, peer count, replication strategy, or sender queues.

### 33.1. Quick Illustrative Bandwidth Estimate

Suppose:

~~~text
600 session updates/second across cluster
Average serialized payload: 12 KiB/update
Sent to 2 peers in fan-out model

Outbound raw bytes/s ~ 600 x 12 KiB x 2
                     = 14,400 KiB/s
                     ~ 14.1 MiB/s

Excludes protocol overhead, retransmits,
TLS, membership traffic, GC, and burst peaks.
~~~

This is illustrative only. `BackupManager`, `DeltaManager`, `channelSendOptions`, compression/fragmentation, and topology yield very different real totals.

### 33.2. Bottlenecks to Watch

- Oversized or continuously mutated session attributes.
- High serialization/deserialization CPU.
- Saturated Receiver thread pools.
- Growing Sender pool / `MessageDispatchInterceptor` queues.
- TCP packet loss/retransmits or TLS overhead.
- A slow node A remaining inside cluster membership.
- Replication sharing NICs with database, backup, or logging traffic.
- GC pauses delaying heartbeats and causing member flapping.

Never raise the HTTP Connector's `maxThreads` to fix cluster receiver saturation. They are separate thread pools requiring independent tuning.

## 34. Cluster Deployment Anti-Patterns

| Anti-Pattern | Consequence | Replace With |
|---|---|---|
| Using multicast on untrusted networks | Member spoofing / unprotected traffic | Static + TLS or trusted private network |
| Treating `domain` as a password | Unauthorized members can still connect | ACLs + peer identity/PSK |
| Exposing Receiver port publicly | Expanded attack surface | Private interface binding + firewalls |
| Setting `channelSendOptions="secure"` for "encryption" | Unimplemented flag; false sense of security | `Channel.secure=true` + TLS PSK requirements |
| Copying legacy `EncryptInterceptor` | Deprecation and migration risks | Modern Channel TLS |
| Reusing the same `uniqueId` on all nodes | Broken member views | Unique ID per node |
| Static lists with un-updated ephemeral IPs | Stale peers, silent replication loss | Peer-list controller / stable endpoints |
| Checking only LB health | Replication can fail silently | Channel/JMX + synthetic state probes |
| Skipping key rotation | One leaked secret compromises whole cluster | Secret lifecycle / rotation plan |
| Overly aggressive timeouts | Member flapping / false positives | Tuning from GC/network metrics |
| Treating ACKs as durable commits | False RPO/consistency expectations | State recovery tests, durable DB for business state |
| Logging raw session IDs / PSKs / captures | Customer data exposure | Redaction/allowlists and tight access controls |

## 35. Pre-Production Checklist

### Topology and Membership

- [ ] Explicitly confirmed whether `McastService`, `StaticMembershipService`, or `StaticMembershipInterceptor` is active.
- [ ] Every member has accurate `host`/`port`/`domain`/`uniqueId`; `uniqueId` is globally unique.
- [ ] Static service sets `channelStartOptions=15`.
- [ ] Multi-NIC nodes bind the right private replication interface.
- [ ] Peer lists are managed with the deployment lifecycle to avoid stale addresses.
- [ ] If multicast: network permits UDP group and multicast does not cross trust boundaries.
- [ ] If static: **bidirectional** TCP reachability verified.
- [ ] Monitoring tracks member counts, joins/leaves, flapping, and actual bound ports.

### Channel Protection

- [ ] Cluster ports are never public or open to unrelated workloads.
- [ ] Network ACLs/`NetworkPolicy`/security groups reviewed and tested.
- [ ] If using TLS: runtime provides compatible OpenSSL-FFM or Tomcat Native.
- [ ] `Channel secure=true` and `pskIdentity`/`pskKey` match across peers.
- [ ] `Receiver.securePort` and `Member.securePort` align.
- [ ] Secrets protected; never stored plaintext in repos/logs/tickets.
- [ ] Negative tests verify bad keys and unauthorized peers are rejected.
- [ ] Deprecated `EncryptInterceptor` avoided for new setups.
- [ ] `channelSendOptions` `secure` flag not mistaken for TLS.
- [ ] Plans exist for PSK rotation and protocol/JDK/native library upgrades.

### Sessions and Availability

- [ ] App runs compatible versions with an active Session Manager.
- [ ] Session attributes serialize/deserialize cleanly.
- [ ] Replication timing and potential RPO windows understood.
- [ ] Critical transactions never stored solely in `HttpSession`.
- [ ] Readiness/LB health kept independent from membership/replication health.
- [ ] Synthetic session continuity tests run after membership changes.
- [ ] N-1 capacity and failover tested under representative load.
- [ ] Procedures defined for network partitions, flapping, and recovery.
- [ ] Runbooks, canary, rollback, owners, and alerts in place.

## 36. Case Study: HTTP Healthy Yet Session Failover Fails

**Context:** A two-node Tomcat cluster runs `/shop` with sticky `JSESSIONID` routing and Session Manager replication. After a network policy update, users access node A normally. When A restarts suddenly, users shift to B yet lose their carts and sessions.

### 36.1. Initial Hypothesis

Operations first suspected broken LB routing because HTTP readiness stayed green. However, logs showed:

~~~text
A readiness: 200
B readiness: 200
Cluster A -> B: connection timeout to securePort
A membership: B missing / inconsistent view
A session update: no successful transfer confirmation
~~~

These lines are **simulated logs**, not verbatim Tomcat output. Actual diagnostics must inspect your specific logger/version output.

### 36.2. Analysis

1. HTTP Connectors on A/B were healthy, proving each node could serve requests locally.
2. The network policy allowed ingress↔Tomcat yet omitted **A↔B secure Receiver TCP**.
3. Cluster membership and data messages could not traverse, leaving state trapped on A.
4. When A died, the LB shifted HTTP traffic to B as designed.
5. B lacked the recent session state and failed to preserve carts/auth.

### 36.3. Remediation and Acceptance

- Added reviewed A↔B firewall rules for the exact ports and scopes.
- Verified TLS handshakes, membership views, and session replication.
- Ran a synthetic marker test and killed A in lab/staging.
- Confirmed B read back the marker and authentication state.
- Measured failover duration, errors, p99, and RPO window.
- Added an alert firing if replication health drops while HTTP readiness stays OK.

**Takeaway:** LB routing, membership, secure transport, and session continuity are four separate checks. One green layer does not prove the rest work.

## 37. Expected Learning Outcomes

Learners should be able to:

1. Describe the architecture of `SimpleTcpCluster`, `GroupChannel`, Membership, Sender/Receiver, and the interceptor chain.
2. Contrast UDP multicast discovery against static TCP membership.
3. Explain `frequency`, `dropTime`, `expirationTime`, and `TcpFailureDetector`.
4. Author static peer lists with accurate hosts, ports, domains, and unique IDs.
5. Differentiate `StaticMembershipService` from `StaticMembershipInterceptor`.
6. Explain why `domain`, multicast addresses, and private IPs are not authentication.
7. State Tomcat 10.1.62 TLS PSK prerequisites: native/OpenSSL support, `Channel` `secure`, PSK, and `securePort`.
8. Avoid misconfiguring `channelSendOptions=secure` and deprecated `EncryptInterceptor`.
9. Design network ACLs, secret lifecycles, and key rotation plans.
10. Separate LB readiness, cluster membership, replication transport, and session availability.
11. Diagnose member flapping, receiver port mismatches, key mismatches, and network partitions.
12. Measure replication cost, RPO risks, and N-1 failover.
13. Run a lab with positive/negative tests verifying secure channels and member state.
14. Write runbooks, checklists, and rollback plans for cluster changes.

**Conclusion:** A reliable Tomcat cluster requires **accurate membership**, **protected communication channels**, **genuinely synchronized session state**, and **measurable detection/recovery workflows**. Seeing nodes return HTTP 200 or share a multicast group is never sufficient proof of security or high availability.

## References

- [Apache Tomcat 10.1 — Cluster Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster.html): cluster security, TLS PSK prerequisites, send options, and Channel startup.
- [Apache Tomcat 10.1 — Cluster Membership](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-membership.html): `McastService`, `StaticMembershipService`, member attributes, and heartbeat timeouts.
- [Apache Tomcat 10.1 — Cluster Channel](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-channel.html): `GroupChannel` `secure`, `pskKey`/`pskIdentity`, TLS providers, Sender/Receiver.
- [Apache Tomcat 10.1 — Cluster Receiver](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-receiver.html): Receiver address, port, `autoBind`, `securePort`, worker threads.
- [Apache Tomcat 10.1 — Cluster Sender](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-sender.html): transport, connection pools, send timeouts.
- [Apache Tomcat 10.1 — Cluster Interceptor](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-interceptor.html): interceptor ordering, `StaticMembershipInterceptor`, failure detector, and `EncryptInterceptor`.
- [Apache Tomcat 10.1 — Clustering How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html): configuring and verifying session replication.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): trusted networks, TLS, deprecated `EncryptInterceptor`.
- [Apache Tomcat 10.1 — Migration Guide](https://tomcat.apache.org/migration-10.1.html): compatibility changes, `EncryptInterceptor` notes from 10.1.56.
- [Apache Tomcat 10.1 — Changelog](https://tomcat.apache.org/tomcat-10.1-doc/changelog.html): member identity, receiver bound ports, and cluster behavior updates across releases.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): `HttpSession`, lifecycle, and distributed servlet applications.
