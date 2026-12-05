# Isolating Management Endpoints and Applying Library Patches

A system using **RabbitMQ and Spring AMQP** typically has two very different communication paths: the **messaging path** where `RabbitTemplate` sends and `@RabbitListener` receives, and the **administration/monitoring path** used to operate the broker. Exposing the Management UI or HTTP API to the Internet alongside the application lets unauthorized actors enumerate configuration, view queue state, or—with a sufficiently privileged account—alter topology, purge messages, or close connections. Even after locking down administrative access, leaving the broker or Java libraries on vulnerable versions introduces its own risks.

This lesson belongs to the **Security** chapter of the **SPRING_AMQP** module. We will practice **isolating management endpoints**, configuring TLS and least privilege, distinguishing Management API, Prometheus metrics, and Spring Boot Actuator, and building an **inventory – assess – patch – test – deploy – monitor** workflow for RabbitMQ, Erlang/OTP, Spring AMQP, and related libraries. The ultimate goal is protecting exchange/queue/binding routing, delivery confirmations, retries, dead-lettering, and transactions of asynchronous applications.

## 1. Identifying the Exact Endpoints That Need Protection

RabbitMQ exposes multiple protocols and ports. The Management UI/HTTP API is **not** the port used to send or consume AMQP messages.

| Surface | Common port | Who needs access? | Risk if over-exposed |
|---|---:|---|---|
| Non-TLS AMQP 0-9-1 and AMQP 1.0 | `5672` | Producer/consumer apps if permitted by policy | Eavesdropping/tampering on message path without TLS or ACLs |
| AMQP over TLS | `5671` | Authorized Spring AMQP applications | Wrong certificates, broken trust chain, shared accounts |
| **RabbitMQ Management UI + HTTP API** | **`15672` (HTTP)** | Authorized operators and automation | Exposes configuration, administrative actions, altering queues/exchanges |
| Management over HTTPS | **`15671`** *when TLS listener configured* | Admins via VPN/bastion/identity proxy | TLS does not replace authentication or authorization |
| `rabbitmq_prometheus` HTTP metrics | **`15692`** when plugin enabled | Monitoring/scraper systems | Leaks topology, operational metrics, and resource metadata |
| Prometheus metrics over TLS | `15691` when configured | Authorized monitoring/scrapers | Invalid certificates or metrics exposure |
| Erlang distribution / EPMD | e.g. `25672` / `4369` | RabbitMQ nodes and required internal tooling | Exposes clustering and internal control plane |
| Spring Boot Actuator | App management port, often app HTTP if not split | Health checks/monitoring/ops | `/actuator/env`, `/actuator/heapdump`, or sensitive endpoints if misconfigured |

These ports are **common defaults**, not mandatory constants. RabbitMQ lets you change listener ports and interfaces; container runtimes, reverse proxies, and Kubernetes Services can also remap ports. Before writing firewall rules, always inspect active listeners with `rabbitmq-diagnostics -s listeners`.

~~~mermaid
flowchart LR
    APP["Spring service"] -->|"AMQPS 5671"| BROKER["RabbitMQ broker"]
    OPS["Admin via VPN / bastion"] -->|"HTTPS 15671"| MGT["Management UI + HTTP API"]
    OBS["Internal Prometheus"] -->|"Metrics 15692 or TLS"| MET["Prometheus exporter"]
    BROKER --- MGT
    BROKER --- MET
    INTERNET["Untrusted Internet"] -.->|"Block at firewall / ingress"| MGT
    INTERNET -.->|"Block"| MET
~~~

**Key point:** the same `rabbitmq_management` plugin serves **both the web UI and the HTTP API**. Blocking the HTML UI while leaving `/api/*` public is not endpoint isolation. Conversely, the Prometheus endpoint normally runs on a **separate port**, so blocking `15672` does not mean `15692` is protected.

## 2. Threat Model and Defense-in-Depth Principles

Suppose an attacker or compromised internal host reaches the Management API. Depending on the compromised account's permissions, they could harvest metadata about virtual hosts, queues, and connections, publish/consume on certain resources, or disrupt message flows via whatever operations those permissions allow. Private payloads, backlog counts, and inter-service relationships can all be sensitive.

Never stake everything on one strong password. Apply layered defenses:

1. **Reduce attack surface:** if Management API is unnecessary in an environment, consider disabling the plugin; where needed, enable it only for legitimate operator/automation access.
2. **Network isolation:** allow only trusted administrative sources to reach management listeners; separate them from public ingress and customer networks.
3. **Transport encryption:** use HTTPS/TLS directly or behind a secured admin proxy; verify certificates and hostnames.
4. **Authentication and authorization:** role-specific accounts, scoped vhost permissions, and appropriate management tags; never make producer/consumer accounts admins.
5. **Patching and inventory:** broker, Erlang, plugins, Java runtime, Spring, and libraries all require update lifecycles.
6. **Observability and response:** collect access/error logs and monitor anomalous logins, admin actions, topology changes, and queue spikes.

| Scenario | Preventive measure | How to verify |
|---|---|---|
| `15672` exposed directly to Internet | Private subnet, firewall, no public LoadBalancer/Ingress | Test from unauthorized network: connection fails |
| Compromised admin account | Least privilege, secret rotation, SSO/proxy where supported, access logs | Audit users and permissions; drill revocation |
| Plaintext HTTP on untrusted network | HTTPS/TLS, VPN/bastion, certificate validation | Clients use HTTPS only; HTTP path blocked by policy |
| Prometheus endpoint world-readable | Allow only monitoring scrapers; enable auth/TLS as appropriate | Test outside monitoring network cannot reach metrics |
| Outdated Spring client | BOM/lockfile, SCA scans, test patches in CI | Inspect resolved dependencies and CVE reports |
| New Broker/Erlang patches available | Track advisories and compatibility matrix, controlled rollout | Confirm post-deploy versions and cluster health |
| Actor able to purge/delete queues | Withhold broad admin privileges from applications | Logging in with app credentials cannot call dangerous APIs |

## 3. Isolating Management UI and HTTP API at the Network Layer

### 3.1. Choosing a Dedicated Management Architecture

A manageable production layout:

~~~text
Internet
    |
    +--> Public API / business load balancer
    |          |
    |          +--> Spring application --> AMQPS --> RabbitMQ
    |
    +--X--> RabbitMQ Management UI / HTTP API

VPN / Zero Trust access / bastion
    |
    +--> Admin reverse proxy (MFA, audit, IP policy)
               |
               +--> Private RabbitMQ Management HTTPS

Prometheus private network --> Metrics endpoint
~~~

Place RabbitMQ in a **private subnet**, restricting traffic by source and port in firewalls/security groups. On Kubernetes, avoid creating public `NodePort` or `LoadBalancer` Services for management unless explicitly designed and security-reviewed. A `ClusterIP` Service only restricts external publishing; **internal pods can still call it** unless restricted by NetworkPolicies.

A clean traffic split:

- Spring producers/consumers only need the AMQP port (TLS preferred), never the management HTTP API.
- Admins/bastions can reach Management HTTPS based on authorized identity and time-bound access.
- Monitoring only scrapes required metrics using a separate identity.
- Cluster nodes need RabbitMQ/Erlang internal ports; never accidentally block inter-node traffic when writing NetworkPolicies.

### 3.2. Binding Specific Interfaces in `rabbitmq.conf`

For single-host setups or administration via SSH tunnel/bastion, you can bind HTTP management strictly to loopback:

~~~ini
# rabbitmq.conf — suitable for local admin / SSH tunnel
management.tcp.ip = 127.0.0.1
management.tcp.port = 15672
~~~

HTTP requests from other machines cannot reach a loopback listener directly. When remote administration from a private network over TLS is needed, configure an HTTPS listener with certificates:

~~~ini
# rabbitmq.conf — example internal admin HTTPS listener
management.ssl.port = 15671
management.ssl.ip = 10.10.20.15
management.ssl.cacertfile = /etc/rabbitmq/tls/ca.pem
management.ssl.certfile = /etc/rabbitmq/tls/server.pem
management.ssl.keyfile = /etc/rabbitmq/tls/server-key.pem

# If keeping HTTP, restrict to localhost and block at firewall.
management.tcp.ip = 127.0.0.1
management.tcp.port = 15672
~~~

IP `10.10.20.15` and certificate paths are **examples only**; replace them to match your system's interfaces and secret mounts. Configuring HTTPS **does not automatically disable the HTTP listener**. After editing, re-check both HTTP and HTTPS via `rabbitmq-diagnostics -s listeners` and scan ports from both trusted and untrusted networks.

If fronting with a reverse proxy, protect the **entire** UI and HTTP API—including paths like `/api/queues`, `/api/connections`, and state-mutating methods. Relying solely on CORS or hiding web UI buttons is not a sufficient ACL.

### 3.3. Kubernetes `NetworkPolicy`: Open Only Necessary Paths

A selective illustration for the `messaging` namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: rabbitmq-allow-required-ingress
  namespace: messaging
spec:
  podSelector:
    matchLabels:
      app: rabbitmq
  policyTypes:
    - Ingress
  ingress:
    # Applications allowed to open AMQPS connections.
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: applications
          podSelector:
            matchLabels:
              rabbitmq-access: client
      ports:
        - protocol: TCP
          port: 5671
    # Management HTTPS port strictly for internal admin gateway.
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-admin
      ports:
        - protocol: TCP
          port: 15671
    # Metrics solely for Prometheus in the monitoring namespace.
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
      ports:
        - protocol: TCP
          port: 15692
    # Internal RabbitMQ pod-to-pod communication in the same namespace.
    - from:
        - podSelector:
            matchLabels:
              app: rabbitmq
      ports:
        - protocol: TCP
          port: 25672
        - protocol: TCP
          port: 4369
~~~

**This is a reference configuration, not a copy-paste production manifest.** `app` labels, namespaces, and ports must match your RabbitMQ Operator, Services, and actual setup; deployments may require extra node-to-node, plugin, and operator ports. `NetworkPolicy` requires a **CNI that enforces policies**; if the cluster does not enforce them, manifests sit in Kubernetes without blocking traffic. `NetworkPolicy` rules selecting the same pod are **additive**, so another policy allowing all ingress defeats isolation.

Before applying:

1. Inventory **in-cluster** traffic, health probes, and RabbitMQ Operator control paths.
2. Use staging with production-matching namespaces/labels; test producers, consumers, admin access, Prometheus, and node-to-node traffic.
3. Verify **unauthorized** sources cannot reach `15671`, `15672`, or `15692`.
4. Deploy to production only with a rollback plan, cluster health dashboards, and break-glass access.

## 4. Authentication and Authorization: Administration Never Uses App Accounts

### 4.1. Management Tags Differ from Vhost Permissions

RabbitMQ enforces access via **user authentication**, **virtual host permissions**, and **management user tags**. A user with a UI-access tag still needs appropriate resource/virtual host permissions to execute corresponding actions. Conversely, AMQP users that publish/consume normally **do not need** any management tags at all.

| Identity group | Required permissions | Should not be granted |
|---|---|---|
| `orders-producer` | Dedicated vhost access, `write` to permitted exchange, plus `configure/read` only if truly required | `administrator` tag, purge/delete rights, or all vhosts |
| `orders-consumer` | `read` on target queue, minimal app permissions | User admin, policy changes, granting permissions to others |
| `metrics-scraper` | Read-only metrics or appropriate `monitoring` rights | Admin, publish, or queue mutation if unneeded |
| `operator` | Specific administrative privileges through a secure gateway | Sharing credentials with apps or automation |
| `deployment-automation` | `configure` scoped strictly to deployed topology | Permanent wildcard admin account when narrower scope works |

Common tags include `management`, `monitoring`, `policymaker`, and `administrator`, each granting different UI/API capabilities. Never assign `administrator` just so a script can call `/api/overview`. Verify **both tags and `configure/write/read` permissions** after creating accounts.

Example CLI checks in an authorized environment:

~~~bash
# Run on an authorized node/management host.
rabbitmqctl list_users
rabbitmqctl list_vhosts
rabbitmqctl list_permissions -p orders
rabbitmqctl list_user_permissions orders-producer
~~~

Example least-privilege permission grant (regex is illustrative; verify against your topology):

~~~bash
# User already created through the organization's secret management process.
# Grant no management tags to this account.
rabbitmqctl set_permissions -p orders orders-producer \
  '^$' '^orders\.events\.x$' '^$'
~~~

`set_permissions` takes arguments in the order **configure, write, read**. Above, the producer can only `write` to exchange `orders.events.x` and has no regex-matched configure/read permissions. For apps needing `RabbitAdmin` to self-declare exchanges/queues/bindings, grant matching configure permissions or **separate the topology-deployment account** from regular runtime messaging accounts.

**Caution:** RabbitMQ permissions are regexes over **resource names**, not a business-aware IAM engine. A `.*` regex grants overly broad access. On topic exchanges, you may also need **topic permissions** to restrict routing keys rather than relying solely on exchange regexes.

### 4.2. Never Use `guest` or Default Passwords

RabbitMQ restricts the `guest` user to loopback logins by default. **Never set `loopback_users = none` to expose `guest` remotely** as a "connection fix" in production. Create dedicated accounts with strong random secrets, restrict vhosts, rotate secrets, and revoke old accounts. Admin accounts should use centralized authentication/proxies and MFA where supported.

For Spring Boot apps, credentials must come from a secret manager, access-controlled Kubernetes Secrets, workload identity, or secure environment variables; never commit real passwords in `application.yml`, Java source, Dockerfiles, or CI logs.

Example app using AMQPS and a dedicated vhost:

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq.internal.example
    port: 5671
    virtual-host: orders
    ssl:
      enabled: true
  # username/password loaded from secret manager or secure environment variables.
~~~

Verify TLS/trust store and hostname verification settings for your Spring Boot/Spring AMQP version; `ssl.enabled=true` **does not by itself prove** CAs are properly trusted or hostnames are verified per policy.

## 5. Prometheus Metrics and Spring Boot Actuator Are Two Separate Surfaces

### 5.1. RabbitMQ Prometheus Endpoint

The `rabbitmq_prometheus` plugin opens its own HTTP port, usually `15692`. Not every system needs the Management UI to scrape metrics; headless deployments can run the Prometheus plugin without enabling/exposing the Management UI.

~~~ini
# rabbitmq.conf — example only when collector accesses over a private network
prometheus.tcp.port = 15692
prometheus.tcp.ip = 10.10.20.15

# Enable HTTP authentication if required by deployment policy:
prometheus.authentication.enabled = true
~~~

**Prometheus endpoint authentication is optional**, so never assume the endpoint demands a password by default. Even with auth enabled, use firewalls/NetworkPolicies to allow only trusted scrapers. Configure TLS or a sidecar proxy if metrics traverse untrusted networks. A metrics endpoint can leak queue names, cluster state, load, and business-inference signals.

### 5.2. Actuator Belongs to the Spring Application, Not RabbitMQ Management

Spring Boot Actuator typically serves `/actuator/*` on the **application's** HTTP port, outside RabbitMQ's `15672`. A Spring service might lock down RabbitMQ Management completely yet accidentally expose `/actuator/env` or `/actuator/heapdump`.

Expose only truly needed endpoints:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
  endpoint:
    health:
      show-details: never
~~~

If `micrometer-registry-prometheus` is not deployed or the `prometheus` endpoint is unavailable, omit it from `include`. For public-facing apps, **never rely solely on the `include` list**: enforce Spring Security, network policies, or a dedicated management port when supported. Health details may need tighter visibility for probes; publicly exposed endpoints must never print internal addresses, queue names, DB settings, or sensitive environment variables.

**Important Spring Boot note:** if an application defines its own `SecurityFilterChain`, Actuator security auto-configuration may yield to your custom security config. You must explicitly write rules protecting Actuator endpoints; never assume "having the Spring Security dependency automatically locks down sensitive endpoints."

## 6. Applying Patches: Identifying All Dependency Layers

Vulnerabilities can live in the **broker**, **Erlang runtime**, **plugins**, **Java client libraries**, **Spring Framework/Spring AMQP**, or the **base image/JDK**. Upgrading `spring-rabbit` without updating the broker—or upgrading RabbitMQ while leaving an outdated Java client—still leaves gaps.

| Component to inventory | Examples | Update sources |
|---|---|---|
| RabbitMQ Server | Binary or `rabbitmq` OCI image | RabbitMQ release notes, security advisories, and supported branches |
| Erlang/OTP | Runtime required by RabbitMQ | RabbitMQ ↔ Erlang compatibility matrix and Erlang patches |
| RabbitMQ plugins | `rabbitmq_management`, `rabbitmq_prometheus`, external plugins | Server-bundled versions or plugin vendors |
| Spring AMQP | `spring-rabbit`, `spring-amqp` | Spring AMQP release notes and BOM |
| AMQP 0-9-1 Java Client | `com.rabbitmq:amqp-client` | RabbitMQ Java Client release notes/advisories |
| AMQP 1.0 / Streams when used | `spring-rabbitmq-client`, `spring-amqp-client`, `spring-rabbit-stream`, native clients | Corresponding release notes and dependency graphs |
| Spring Boot/Framework | `spring-boot-starter-amqp`, Spring Framework, Spring Security | Spring BOM, Spring Security advisories |
| Serialization & HTTP | Jackson, plus HTTP/Netty libs if pulled in | SCA tools, project advisories, and patches |
| Runtime & platform | JDK, OS base image, OpenSSL, ingress/proxies | Vendor advisories and image scanning |

**Library patching must inspect resolved dependencies**, not only directly declared ones. A CVE can affect a transitive JAR whose version differs from `pom.xml`; adding an unvetted version override can break compatibility with the Spring Boot BOM.

When reading an advisory, distinguish **affected versions**, **exploitability under current config**, **available patches**, **restart requirements**, and **supported upgrade paths**. Never declare a system safe just because dependency scans show zero CVEs: an exposed Management API misconfiguration remains risky even when all packages are up to date.

## 7. Patch Management Workflow for Spring AMQP and Java Client

### 7.1. Inventorying Actually Running Dependencies

Maven example:

~~~bash
# Find dependencies pulled in by Spring AMQP and RabbitMQ Java Client.
mvn dependency:tree \
  -Dincludes=org.springframework.amqp:*,com.rabbitmq:amqp-client

# Inspect all resolved dependencies and build plugins/JDK.
mvn dependency:tree
~~~

Gradle example:

~~~bash
# Check the actual amqp-client version on the runtime classpath.
./gradlew dependencyInsight \
  --dependency amqp-client \
  --configuration runtimeClasspath

./gradlew dependencies --configuration runtimeClasspath
~~~

These are **reference commands for learners**, not scripts executed during lesson generation. In real pipelines, also generate an **SBOM** (such as CycloneDX/SPDX) alongside artifacts, because scanning a single source file does not prove what actually got packaged into the container image.

Metadata to record:

- Resolved `spring-boot`, `spring-rabbit`, `spring-amqp`, and `amqp-client` versions.
- Java version, base image, and artifact/container digest.
- Runtime libraries such as Jackson, Reactor, Netty, `spring-rabbit-stream`, or ProtonJ2 if used.
- Broker plugins and configuration tied to actually enabled messaging features.
- Advisory ID, severity, impact scope, and remediation decision.

### 7.2. Prefer Supported BOMs and Patch Releases

For Spring Boot apps, manage versions through the **Spring Boot dependency management/BOM** of a supported release whenever possible. When updating a specific dependency, review release notes and compatibility instead of pinning arbitrary higher versions across modules.

Example Maven principle:

~~~xml
<!-- Spring Boot BOM imported/managed by the project.
     Do not hardcode spring-rabbit and amqp-client versions arbitrarily
     without assessing Spring Boot/Spring AMQP compatibility. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Decision workflow:

1. Determine whether the advisory affects your resolved version.
2. Look for a **patch within a supported branch** before jumping major versions.
3. Check Java/JDK and Spring Framework requirements of the target release.
4. Update BOM/lockfile and re-run SCA against **resolved dependencies**.
5. Test publisher confirms/returns, listener ACK/NACK, retry/DLX, JSON converters, and recovery.
6. Run a canary before broad rollout; monitor errors with clear rollback criteria.

**Never treat "the build compiles" as proof a patch is safe.** A version bump can compile cleanly yet alter converters, exception classification, TLS connections, retry semantics, or listener container behavior at runtime.

### 7.3. Example Verification Tests After Patching

An integration test suite should verify:

- `RabbitTemplate` publishes successfully and receives publisher confirm ACKs when exchanges/bindings are valid.
- Publishing with an unbound routing key is still caught by **mandatory returns** instead of mistaking confirm ACKs for queue arrival.
- `@RabbitListener` ACKs only after business transactions commit; failures follow the designed retry/DLX path.
- When the connection drops between publish and confirm, the app **does not delete outbox records** on timeout; retries reuse the same `eventId` and consumers detect duplicates.
- When a consumer dies after DB commit but before ACK, the broker redelivers; the unique-`eventId` inbox blocks duplicate business effects.
- After version upgrades, TLS connections still validate trust chains and never fall back to skipping certificate verification.

If using async `CompletableFuture`/`Mono` listeners or batch listeners, add dedicated tests for **late completion, pre-Future exceptions, and batch retries**. Those paths can shift subtly across framework upgrades in ways unit tests miss.

## 8. RabbitMQ Server Patching: Don't Overlook Erlang and Upgrade Paths

RabbitMQ runs on **Erlang/OTP**. Each RabbitMQ release has a dedicated Erlang compatibility matrix; an Erlang version that is too old or too new for the target release can break startup, TLS, clustering, or runtime behavior. Treat broker upgrades as a system change across **RabbitMQ + Erlang + plugins + config + cluster data**.

### 8.1. Safe Version Planning

Before picking a patch:

1. Identify your **current RabbitMQ release series**, node versions, and Erlang/OTP version using admin tools.
2. Read **RabbitMQ release notes**, security advisories, and the target version's **Erlang Version Requirements** table.
3. For upgrades across release series, inspect **version upgradability** tables and feature flags. Never assume you can jump across arbitrary branches via rolling upgrade.
4. Check compatibility of third-party plugins, tooling, and operators in use.
5. Evaluate queue types—classic, quorum, stream—checking replication, leader/quorum state, queue sync, and disk/memory alarms.
6. Plan backups, restore drills, maintenance windows, and rollbacks per the recommended upgrade path.

Example **read-only inspection commands**:

~~~bash
rabbitmq-diagnostics -s listeners
rabbitmqctl status
rabbitmqctl cluster_status
rabbitmqctl list_feature_flags
rabbitmq-plugins list -e
~~~

These commands require admin privileges on the target node. **Never paste raw `rabbitmqctl status` output** or debug logs into public channels: they can reveal paths, node names, internal metadata, or operational details.

### 8.2. Rolling Upgrades Along Supported Paths

In clusters eligible for rolling upgrades, the typical flow is:

~~~mermaid
flowchart TB
    PLAN["Pick patch and verify compatibility"] --> BACKUP["Test backup/restore and check cluster"]
    BACKUP --> DRAIN["Drain traffic from target node"]
    DRAIN --> NODE["Upgrade one node + Erlang/plugins if needed"]
    NODE --> JOIN["Node starts, rejoins, syncs data"]
    JOIN --> VERIFY{"Cluster healthy, zero alarms?"}
    VERIFY -->|Yes| MORE{"More nodes to upgrade?"}
    MORE -->|Yes| DRAIN
    MORE -->|No| FLAGS["Finalize feature flags and monitor"]
    VERIFY -->|No| STOP["Halt rollout, troubleshoot or rollback per plan"]
~~~

Follow the **rolling upgrade guide for your exact version**; never assume sequential node restarts are safe for every topology. Small clusters, under-replicated queues, or degraded quorums cannot upgrade "zero-downtime" merely by restarting nodes one by one.

Across minor/major upgrades, **data format or feature-flag changes** may make downgrading to the old binary unsafe. Test backup restoration ahead of time; sometimes **blue/green or migration** strategies are required instead of in-place downgrades.

### 8.3. During Broker Restarts, Messages Can Redeliver

While upgrading nodes, Spring AMQP clients may lose connections or channels. For publisher confirms, in-flight sends without results have **uncertain outcomes**; for consumers, deliveries whose ACKs did not reach the broker can **redeliver** after recovery.

~~~text
Spring producer --publish e42--> RabbitMQ node
          X connection closes before confirm
          |
          +--> retry e42 from outbox (same eventId)
                       |
                 Consumer may see e42 twice

Consumer processes e42 --DB COMMIT--> X connection drops before ACK
          |
          +--> broker redelivers e42
                       |
                 Unique eventId inbox blocks duplicate processing
~~~

Therefore, safe broker patching requires **publisher confirms + returns, durable queues/topology, outboxes where needed, idempotent consumers, and bounded retries**. Never treat a successful reconnect as proof no messages were lost or duplicated.

## 9. Cross-Layer Patching Plan: From Detection to Rollout

An operational workflow can follow these steps:

| Step | Required output | Acceptance criterion |
|---|---|---|
| 1. Detect | CVE/advisory list, SBOM, image, broker, and plugin scans | Exact affected components and versions identified |
| 2. Assess | Impact severity, reachable attack surface, data classification | Assigned priority and owner |
| 3. Immediate mitigation | Lock down management ingress, rotate credentials, restrict users, disable unused features | Risk reduced prior to restart/patch |
| 4. Select patch | Target version, release notes, compatibility matrix, dependency BOM | Meets Java/Erlang/cluster requirements |
| 5. Test | Integration tests, fault injection, permission/TLS, and data checks | Preserves ACK/retry/idempotency correctness |
| 6. Deploy | Canary, rolling/blue-green where supported | Clear alerts and rollback triggers |
| 7. Verify | New versions, listener ports, metrics, logs, CVE re-scan | No unauthorized public exposure; healthy message flow |
| 8. Close | Change record, updated SBOM, runbooks, updated inventory | Technical evidence and sign-off recorded |

### Patch Cadence and Prioritization

No single fixed schedule fits every organization. Vulnerabilities **under active exploitation**, affecting Internet-facing components, or carrying critical impact require expedited handling via emergency processes. Less severe security updates still need regular scheduled evaluation.

Remember to **account for business lead times**: a patch requiring a RabbitMQ cluster restart may need a maintenance window, yet that is never an excuse to skip interim mitigations (tightening management exposure, rotating credentials, or updating firewall rules).

### Rollback Is More Than Reverting an Image Tag

Every rollback plan must answer:

- Can the old binary, Erlang runtime, and plugins read post-upgrade data and configuration?
- Have feature flags or internal schemas already changed?
- Could queue data, quorum replicas, or stream retention break when moving nodes backward?
- Are producers/consumers holding in-flight work or retries across the downgrade?
- Has restoring definitions, secrets, certificates, and topology been rehearsed in staging?

If no supported downgrade path exists, choose **roll-forward** or restore from a verified backup per plan instead of blindly rolling back a live production cluster.

## 10. Post-Deployment Security and Reliability Tests

Do not test only "Management UI returns 200 to an admin". Test **unauthorized** sources too, and verify messaging stays intact across broker node restarts.

| Scenario | Safe verification method | Expected outcome |
|---|---|---|
| Unauthorized Internet source to `15672` | Test connection from a controlled host outside allowlist | Management HTTP unreachable |
| Unauthorized source to `15671` | Attempt connection to management HTTPS | Blocked at network/proxy layer |
| Admin via valid gateway | Access HTTPS with authorized admin account | Succeeds with TLS and expected auth flow |
| App user opens Management UI | Log in using producer/consumer credentials | Lacks management tags / UI permissions |
| Monitoring user calls queue-mutating API | Run permission check in test environment | Rejected; topology untouched |
| Prometheus scrapes from monitoring namespace | Request `/metrics` using monitoring identity | Succeeds with configured auth/TLS |
| App pod tries unauthorized `15692` access | Test under staging `NetworkPolicy` | Blocked while app AMQPS keeps working |
| Sensitive Spring Actuator endpoints | Probe `/actuator/env`, `/actuator/beans` from public network | Not exposed or blocked/protected |
| TLS certificate hostname mismatch | Connect with standard trust config, verification enabled | Connection rejected; no plaintext fallback |
| Publisher receives valid ACK | Publish to valid exchange/routing key | Correlated confirm succeeds with no return |
| Unroutable publish | Send to unbound test routing key with `mandatory` | Receives return; not marked published |
| Connection cut before confirm | Fault injection in staging | Outbox keeps pending state; retries with same `eventId` |
| Consumer commits DB then loses ACK | Fault injection in staging | Redelivery possible; inbox enforces single side effect |
| Upgrade one broker node | Canary/rolling in test cluster | Node rejoins with intact quorum and zero alarms |
| Upgrade Java client/Spring AMQP | Listener and converter integration suite | No regression in ACK/NACK, retry, DLQ, TLS, or recovery |
| Re-scan new artifacts | SCA on resolved dependencies and image digest | Target advisory resolved with no unacceptable new findings |

### 10.1. Practical Verification Steps

On an authorized RabbitMQ host:

~~~bash
# List actually open ports and interfaces.
rabbitmq-diagnostics -s listeners

# Node and cluster status.
rabbitmqctl status
rabbitmqctl cluster_status

# Inspect accounts and permissions.
rabbitmqctl list_users
rabbitmqctl list_permissions -p orders
~~~

From an authorized admin workstation, test the internal HTTPS URL via browser or HTTP client. From an organization-managed host **outside the allowlist**, perform controlled connection tests to restricted ports; the expected result is **no connectivity**. Never scan arbitrary addresses outside authorized scope.

On Kubernetes, verify simultaneously:

- Does the Service use `ClusterIP`, or was a public `LoadBalancer`/`NodePort` created accidentally?
- Does any Ingress controller route a public hostname to Management UI/API?
- Do multiple `NetworkPolicy` rules selecting the pod combine to create an unintended wide allow?
- Do pod labels, namespace labels, and ports match policies, and does the CNI enforce them?
- Do cluster links among RabbitMQ pods, the RabbitMQ Operator, and readiness probes still work?

### 10.2. Post-Patch Metrics and Alerts

Watch these signals for regressions after patching:

| Signal | Why it matters |
|---|---|
| Broker version / Erlang version / plugin inventory | Confirms every node runs the intended release |
| Connection errors, TLS handshake failures, auth failures | Catches incompatible clients or unauthorized attempts |
| Reconnect / channel close counts | Reveals rollout disruption and recovery errors |
| Queue `ready` and `unacked`, consumer count | Detects backlogs after restarts |
| Publisher confirms pending/timeout/NACK and returns | Flags uncertain publish outcomes or broken routing |
| Redeliveries, retries, DLQ depth | Reveals duplicates and poison messages post-rollout |
| Disk/memory alarms, quorum status, stream replica health | Detects cluster instability or missing replicas |
| Management API logins/HTTP errors and topology changes | Catches abnormal administrative activity |
| SCA findings and time-to-patch | Tracks security debt and advisory SLAs |

Never emit usernames/passwords, authorization headers, cookies, or PII payloads into metrics or log aggregation. Logs need separate retention and access controls.

## 11. Incident Response Playbook: When the Management API Is Exposed

Suppose a security scan finds `https://rabbit-admin.example.com` unintentionally exposed publicly. Respond by **cutting access immediately**, preserving evidence, and verifying business impact:

1. **Confirm scope:** which endpoint is public, which Service/Ingress/LB/firewall exposed it, and are the HTTP API or metrics also exposed?
2. **Block public access:** tighten network rules, remove public routes, or place behind an authorized gateway while keeping emergency admin access functional.
3. **Revoke and rotate affected credentials:** separate app vs. admin accounts, review permissions and tokens; avoid blindly disabling service accounts actively processing messages without a plan.
4. **Preserve logs/evidence:** collect access/auth logs and topology change history where available, storing them in access-controlled storage.
5. **Assess impact:** diff definitions, exchanges/queues/bindings, vhost permissions, policies, queue depths, and DLQs/parked messages against baselines.
6. **Patch software and config:** resolve relevant advisories and roll out fixes via canary/rolling procedures.
7. **Monitor recovery:** verify publisher confirms, consumer ACKs/redeliveries, backlogs, retries, and outboxes; reconcile data consistency by event ID.
8. **Close incident:** write a postmortem, update ingress review checks, and add alerts whenever a management Service gets exposed publicly.

Never automatically purge queues or delete vhosts as post-incident "cleanup". Those actions destroy business data and recovery paths. Assess root cause, evidence, and recovery plans before mutating broker state.

## 12. Common Misconceptions

| Misconception | Reality |
|---|---|
| "A password makes a public Management UI safe." | Authentication is one layer; network isolation, TLS, least privilege, and patching are still needed |
| "Blocking the UI also blocks the HTTP API." | You must verify all `/api/*` routes on the listener |
| "Disabling `15672` closes the entire monitoring surface." | Prometheus, HTTPS management, Actuator, and node ports are separate surfaces |
| "Using HTTPS removes the need for authorization." | TLS protects transit; it does not replace identity or authorization |
| "A publish-only user needs the `administrator` tag." | Producers/consumers usually only need scoped vhost permissions |
| "A management tag grants permissions on all queues." | User tags and `configure/write/read` permissions are separate layers |
| "If `guest` is blocked remotely, just set `loopback_users = none`." | Opening default `guest` remotely with well-known credentials is a severe risk |
| "Having a `NetworkPolicy` guarantees traffic is blocked." | The CNI must enforce policies, and additive policies can reopen access |
| "Only the broker needs patching." | Erlang, plugins, Spring, Java clients, runtimes, and images all have CVEs |
| "Changing a version in POM means the library is patched." | Check resolved dependencies, BOMs, final artifacts, and CVE scans |
| "Rolling restarts never create duplicates." | Unconfirmed publishes and unacked deliveries can repeat when connections close |
| "Updating an image means you can roll back anytime." | Upgrade paths, feature flags, and data formats can make downgrades unsafe |
| "Unit tests mocking `RabbitTemplate` are enough." | TLS, confirms, redelivery, clustering, and routing require integration tests |

## 13. Pre-Production Security and Patching Checklist

1. **Network surface:** inventory all real listeners; Management UI/API and metrics are not unintentionally public.
2. **Admin access:** only via VPN/bastion/identity proxy or controlled private network; TLS enabled, certs verified, and audited.
3. **Accounts:** separate app, monitoring, automation, and admin users; manage secrets and rotate regularly.
4. **Permissions:** grant exact vhost and `configure/write/read` regexes; avoid broad `.*` unless genuinely required.
5. **Metrics/Actuator:** restrict scraper sources and Actuator endpoints; never expose `env`, heap dumps, config, or secrets.
6. **Version inventory:** maintain SBOMs covering RabbitMQ, Erlang, plugins, Spring AMQP, Java client, JDK, and base images.
7. **Advisories:** evaluate affected versions, supported patches, and urgency by reachable exposure.
8. **Compatibility:** verify RabbitMQ↔Erlang matrices, Spring Boot BOMs, and upgrade/feature-flag paths.
9. **Testing:** verify confirms/returns, retry/DLX, DB commit/ACK, duplicates, SSL, and auth in staging.
10. **Deployment:** follow canary/rolling plans with verified backups/restores and clear halt criteria.
11. **Post-deploy:** verify all nodes and JARs resolve to target versions with zero unauthorized management exposure.
12. **Observability:** alert on authentication failures, unusual management access, confirm timeouts, redeliveries, DLQs, and cluster alarms.

### Official Version-Specific References

- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): UI/HTTP API, HTTP/HTTPS listeners, tags, and configuration.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): AMQP, management, metrics, and cluster ports.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): authentication, vhost permissions, and `guest` restrictions.
- [RabbitMQ — Prometheus Monitoring](https://www.rabbitmq.com/docs/prometheus): metrics ports, authentication, TLS, and Prometheus integration.
- [RabbitMQ — Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang): RabbitMQ/Erlang compatibility matrix.
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade): upgrade strategies, supported paths, and cluster notes.
- [RabbitMQ — Rolling Upgrade](https://www.rabbitmq.com/docs/rolling-upgrade): checking feature flags, per-node steps, and post-upgrade recovery.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoints, exposure, and securing with Spring Security.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): send/receive APIs, publisher confirms, listeners, and version-specific features.

**Conclusion:** Securing Spring AMQP means far more than setting a RabbitMQ password. **Isolate Management UI/HTTP API and metrics from networks that do not need them**, enforce per-account and per-vhost least privilege, and lock down TLS and application Actuator endpoints. In parallel, maintain a disciplined **dependency inventory – advisory tracking – patching – connection/ACK/retry testing – safe rollout – verification** cycle across the broker, Erlang, and the entire Java stack. Combining defense in depth with controlled patching keeps message processing both resilient against unauthorized access and reliable across upgrades and incidents.
