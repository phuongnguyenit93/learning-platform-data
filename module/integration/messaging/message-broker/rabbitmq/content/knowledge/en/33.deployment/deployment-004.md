# DNS, Hostnames, and Addresses Clients Can Actually Reach

## 1. Context: The Broker Is Running, So Why Can't the Application Connect?

A team deploys RabbitMQ across three machines: `mq-1`, `mq-2`, and `mq-3`. `rabbitmqctl cluster_status` shows all three nodes. Inside the broker container, `rabbitmq-diagnostics ping` succeeds. Yet `Order Service`, running on a laptop or in another Kubernetes namespace, keeps reporting:

```text
java.net.UnknownHostException: rabbitmq
java.net.ConnectException: Connection refused
com.rabbitmq.client.AuthenticationFailureException: ACCESS_REFUSED
javax.net.ssl.SSLHandshakeException: No subject alternative DNS name matching ...
```

These four errors occur at **four distinct layers**: DNS, TCP/listener connectivity, AMQP authentication, and TLS identity verification. A healthy broker inside the cluster does not prove the path from the **client process** to the right AMQP endpoint works.

This lesson belongs to the **Deployment** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. The module focuses on building asynchronous messaging systems with exchanges, queues, bindings, routing, and Java/Spring AMQP, along with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

**After this lesson, you will be able to:**

1. Distinguish **OS hostname**, **Erlang nodename**, **broker listen address**, and **the hostname/port an AMQP client must use**.
2. Identify when to use `localhost`, a Docker Compose service name, Kubernetes Service DNS, a headless Service, an FQDN, or a load balancer.
3. Explain `UnknownHostException`, `Connection refused`, `timeout`, `ACCESS_REFUSED`, and TLS hostname verification errors.
4. Configure Java Client and Spring Boot/Spring AMQP to hit the right endpoint with a reconnect plan when nodes change.
5. Design sensible DNS/TLS/NetworkPolicy/health checks for multi-node and multi-system environments.
6. Execute a preflight checklist, run real tests from the client runtime, and write a runbook for deploying/changing broker addresses.

## 2. Four Names/Addresses Commonly Confused

| Concept | Example | Who Uses It? | Not Synonymous With |
| --- | --- | --- | --- |
| **OS hostname** | `mq-1` | OS, DNS, admin tools | Public AMQP endpoint for all clients |
| **Erlang/RabbitMQ nodename** | `rabbit@mq-1` or `rabbit@mq-1.internal.example` | RabbitMQ nodes and Erlang CLI/distribution | RabbitMQ username or AMQP connection URI |
| **Listener bind address** | `0.0.0.0:5672`, `10.0.0.12:5671` | Broker opening socket on interface/port | Hostname resolvable by remote clients |
| **Client-facing hostname/endpoint** | `amqp.internal.example:5671` | Java Client, Spring AMQP, load balancer, app DNS | Required to equal the queue leader's nodename |
| **Broker management endpoint** | `https://mq-admin.internal.example:15671` | Operators, Management API/UI if plugin enabled | AMQP endpoint for publish/consume |

For example, one node might have:

```text
OS hostname:               mq-1
RabbitMQ nodename:         rabbit@mq-1.internal.example
AMQP listener (on node):   0.0.0.0:5672
TLS listener (on node):    0.0.0.0:5671
Service DNS for Java:      orders-mq.internal.example
External Load Balancer:    orders-mq.internal.example:5671
Management API:            mq-admin.internal.example:15671
```

These values may relate, yet **do not have to match**. `0.0.0.0` means binding the socket on all appropriate IPv4 interfaces; it is **not** a hostname clients connect to. `rabbit@mq-1...` is a cluster node identity, **not** `spring.rabbitmq.host`.

### No Kafka-Style `advertised.listeners` for AMQP 0-9-1

RabbitMQ does not require a Java AMQP 0-9-1 client to discover all cluster nodes from the broker and switch hosts via a Kafka-style `advertised.listeners` setting. Clients connect to the **address configured in the application**, a list of addresses, or a proxy/LB. When a node fails, reconnecting to another node requires **actual network reachability**, suitable address/resilience settings, and recovery handling.

The RabbitMQ broker routes publishes/consumes from whichever node the client connected to toward where the queue leader sits in the cluster. Hence a Java client **does not necessarily** need to know the leader's nodename; it only needs one healthy endpoint with access to the right vhost while the cluster continues serving that queue.

## 3. Path Map from Application to RabbitMQ

```mermaid
flowchart LR
    A["Spring Boot / Java app"] --> DNS["Client environment's DNS resolver"]
    DNS --> E["Client-facing endpoint: amqp.internal.example:5671"]
    E --> LB["TCP Load Balancer / Service"]
    LB --> N1["Broker mq-1"]
    LB --> N2["Broker mq-2"]
    LB --> N3["Broker mq-3"]
    N1 <--> N2
    N2 <--> N3
    N1 <--> N3
    N2 --> Q["Quorum queue leader/member(s)"]
```

The diagram shows **three independent planes**:

1. **DNS:** from where the client runs, the service name must resolve to a routable address.
2. **TCP/TLS/AMQP:** ports, firewalls, listeners, certificates, and user/vhost must match.
3. **Cluster/queue:** broker nodes must reach one another and the target queue must have a healthy leader/majority.

A TCP health check only proves the second plane at socket level; it does not ensure a quorum queue has majority, bindings are correct, or consumers processed messages.

## 4. DNS Resolution Depends on Where the Client Lives

The name `rabbitmq` has no global meaning. In Docker Compose, it may be a service DNS name **existing only inside the Compose network**. In Kubernetes, `rabbitmq.default.svc.cluster.local` may exist **only inside cluster DNS**. On a dev laptop, `localhost` points to **the client's own machine/network namespace**, not a remote broker.

| Where Is the Client? | Where Is the Broker? | Typically Appropriate Name/Address | Common Mistake |
| --- | --- | --- | --- |
| App directly on broker host | Same host, listener allows loopback | `localhost:5672` (lab) | Using `localhost` from another host |
| App container in same Docker Compose network | `rabbitmq` container | `rabbitmq:5672` | Using `localhost` inside app container |
| App on host reaching containerized broker with published ports | Docker host | `localhost:5672` if port mapped | Using service name `rabbitmq` from host lacking internal DNS |
| App Pod in Kubernetes | RabbitMQ via ClusterIP Service | `rabbitmq.<ns>.svc.cluster.local:5672` | Using Pod IP instead of stable Service DNS |
| RabbitMQ Pod finding StatefulSet peers | Dedicated headless Service | Per-pod DNS name if deployment/operator designs so | Using client-facing LB as Erlang nodename |
| App outside Kubernetes | Broker inside Kubernetes | Private/public FQDN to LoadBalancer/TCP ingress/proxy | Using `*.svc.cluster.local` from outside cluster without DNS/routing |
| App on another VPN | Internal broker | Private FQDN with proper DNS/routing/ACLs | Name resolves to private IP unroutable from client network |

**Verify DNS from the exact runtime where the Java process runs.** `nslookup` working on your laptop does not prove `getent hosts` works inside the application Pod. Containers, VMs, Pods, and hosts can have different DNS servers, search domains, network policies, and split-horizon DNS.

### 4.1. FQDN, Short Name, CNAME, A/AAAA

- **FQDNs** like `mq-1.internal.example` provide stable identification across networks with different search suffixes.
- **Short names** like `mq-1` only resolve if DNS suffixes or host mappings are configured.
- **A records** map hostname → IPv4; **AAAA records** → IPv6. If DNS returns IPv6 while listeners/networks only support IPv4, clients may try unusable addresses before falling back.
- **CNAMEs** create service aliases pointing to canonical names; they do not guarantee the target IP is healthy or that TLS certificates match.
- **DNS TTL** governs suggested caching duration, yet JVMs, container runtimes, OS resolvers, and proxies cache separately. Never treat a low TTL as an instant traffic-cutover guarantee.

On a Java client, establishing a new connection resolves the hostname at connect time; **an already-open TCP connection does not migrate to a new IP when a DNS record changes**. Switching endpoints for active connections requires planned drain/reconnect/rolling restarts.

### 4.2. Node Names: Use Shortnames or Longnames Consistently

RabbitMQ nodenames follow `rabbit@hostname`. Where FQDNs are used, teams can choose longnames:

```text
rabbit@mq-1.internal.example
rabbit@mq-2.internal.example
rabbit@mq-3.internal.example
```

Nodes and CLI tools must agree on **shortname/longname** mode, hostname resolution, and the Erlang cookie. Longname setups typically require `RABBITMQ_USE_LONGNAME=true` and matching nodenames per version/packaging. Verify with `rabbitmq-diagnostics status` and `rabbitmqctl cluster_status`.

**Never rename the hostname/nodename of a node holding data** just to tidy up DNS or change addressing. Node identity is bound to metadata/storage/cluster membership; arbitrary renames can prevent the broker from recognizing prior state or make it appear as a blank node. Follow version/Operator-supported node replacement or migration procedures.

## 5. Listeners, Ports, Firewalls, and NAT: Valid DNS Can Still Fail to Connect

RabbitMQ needs an appropriate listener and network paths letting clients reach it. Common default ports:

| Port | Protocol / Function | Who Accesses | Warning |
| --- | --- | --- | --- |
| `5672/TCP` | Plaintext AMQP 0-9-1 in common configs | Java/Spring clients in labs or policy-approved trusted networks | Never pass plaintext credentials over untrusted networks |
| `5671/TCP` | AMQP over TLS if TLS listener enabled | Java/Spring AMQPS clients | DNS name/SAN/CA/hostname verification must match |
| `15672/TCP` | Management HTTP if plugin and listener enabled | UI/HTTP API | Not an AMQP port; restrict accounts and network |
| `15671/TCP` | Management HTTPS when HTTPS listener configured | UI/HTTP API over TLS | Not automatically enabled just because `5671` works |
| `15692/TCP` | Prometheus plugin HTTP metrics if enabled | Prometheus scraper | Never expose casually to the Internet |
| `5552/TCP` | Default RabbitMQ Stream protocol when enabled | Stream clients | Not AMQP 0-9-1 |
| `4369/TCP` | EPMD for Erlang node discovery | RabbitMQ peers/CLI | **Never** open publicly to "fix client 5672 errors" |
| `25672/TCP` | Common RabbitMQ Erlang distribution port | Cluster peers/CLI | Configurable; belongs on internal cluster network |

These ports are **common values, not guaranteed defaults in every deployment**. Read actual listeners from the node:

```bash
rabbitmq-diagnostics listeners
rabbitmq-diagnostics status
```

On a broker with `listeners.tcp.default = 5672`, an illustrative `rabbitmq.conf` snippet:

```ini
# Example for lab/private network; production requires TLS/firewall policies.
listeners.tcp.default = 5672
```

For TLS, **configure the TLS listener and certificates** per your RabbitMQ version—do not just change the Java port from 5672 to 5671. When placing AMQP behind a proxy, clarify whether TLS terminates at the proxy or passes through to the broker; that affects certificate hostnames, client truststores, and client identity visibility.

### 5.1. Three Address Layers on One Connection

```text
App configured target:   orders-mq.internal.example:5671
DNS returns:             10.20.30.10
Load Balancer VIP:       10.20.30.10:5671
Broker backend:          10.20.4.21:5671 (mq-1)
Erlang node identity:    rabbit@mq-1.internal.example
```

The app **does not configure** `rabbit@mq-1.internal.example` to publish. It needs TCP/TLS to `orders-mq.internal.example:5671`. If the VIP routes to the right backend yet a security group blocks 5671, DNS still succeeds. If the LB forwards to a backend with the wrong certificate or no TLS listener, TCP opens yet the TLS handshake fails.

### 5.2. NAT and Port Mapping Do Not Change Inside the Container

When Docker uses `ports: ["127.0.0.1:5673:5672"]`:

- The **host** connects to `127.0.0.1:5673`.
- **Other containers on the same Docker network** use `rabbitmq:5672`.
- `5673` is the host-side published port; **inside the container the broker still listens on `5672`**.
- Machines outside the host **cannot** reach a port bound to the Docker host's `127.0.0.1`; remote access requires a proper ingress/listener and firewall policy.

Avoid using `host.docker.internal`, `localhost`, or host IPs out of habit without checking where the client process runs. Those names behave differently across Docker Desktop, Linux, and network modes.

## 6. Docker Compose: Service Names Only Work on the Right Network

Small example with RabbitMQ and a Java service sharing a Compose network. **Lab-only** `compose.yaml`:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: mq-lab
    environment:
      RABBITMQ_DEFAULT_USER: ${RABBITMQ_USER:?required}
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_PASSWORD:?required}
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

  orders:
    image: example/orders-service:local
    depends_on:
      rabbitmq:
        condition: service_healthy
    environment:
      SPRING_RABBITMQ_HOST: rabbitmq
      SPRING_RABBITMQ_PORT: "5672"
      SPRING_RABBITMQ_USERNAME: ${RABBITMQ_USER:?required}
      SPRING_RABBITMQ_PASSWORD: ${RABBITMQ_PASSWORD:?required}

volumes:
  rabbitmq-data:
```

On the default Compose network, `orders` resolves `rabbitmq` even though the broker container has `hostname: mq-lab`. The **Docker Compose service name** is the right target for containers in the same network. When running `Order Service` directly on the host instead of in Compose, configure `localhost:5672` per the host port mapping above, not `rabbitmq:5672`.

Notes:

- `rabbitmq:4-management` only illustrates an image family; production should **pin a tested version/digest**, volumes, monitoring, TLS, and update policies. Never treat moving tags as immutable deployment sources.
- `RABBITMQ_DEFAULT_USER/PASS` serve **initial bootstrap** of a fresh broker. Changing env vars against a volume that already holds data **does not update** existing user passwords; credential rotation requires a separate workflow.
- Never commit `.env` files containing real passwords, even with Compose `${...}` syntax. Secret stores, CI variables, and Docker host permissions still require protection.
- `depends_on: condition: service_healthy` waits for the broker process health signal, yet **does not** guarantee topology, users/vhosts, quorum, or business flows are ready. Applications still need safe reconnect/retry logic.
- Never alter `hostname`/volumes of a broker holding data just for DNS convenience; RabbitMQ nodenames and state must be managed consistently.

### 6.1. Inspecting from the Right Container

```bash
# Service name rabbitmq should resolve from the orders container.
docker compose exec orders getent hosts rabbitmq

# Inspect which AMQP listeners the broker opened.
docker compose exec rabbitmq rabbitmq-diagnostics listeners

# From host (matching port mapping in example).
curl --fail --silent --show-error http://127.0.0.1:15672/
```

`getent` may **not be installed** in minimal/distroless images; use `nslookup`, a Java diagnostic, or an authorized debug container instead. `curl` against the Management HTTP port can return a response/redirect/auth challenge depending on broker/plugins; a login page appearing **does not** prove AMQP handshakes or publish permissions work.

If the `orders` container is unavailable (demo image unbuilt), use an authorized debug container on the **same network** rather than inferring internal DNS from the host. Never pass passwords in URLs or screenshot commands when testing the Management API.

## 7. Kubernetes: Client Service DNS vs. Per-Member Peer DNS

Kubernetes involves two independent needs:

1. **Client discovery:** a Service representing eligible RabbitMQ Pods receiving AMQP connections.
2. **Peer discovery/identity stability:** stable per-Pod/StatefulSet addresses so RabbitMQ nodes can locate and identify one another.

Assume namespace `messaging` and three Pods `mq-0`, `mq-1`, `mq-2`. A client-facing DNS name might be:

```text
rabbitmq-amqp.messaging.svc.cluster.local
```

An individual Pod's DNS name in a StatefulSet/headless Service **might** be:

```text
mq-0.rabbitmq-nodes.messaging.svc.cluster.local
mq-1.rabbitmq-nodes.messaging.svc.cluster.local
mq-2.rabbitmq-nodes.messaging.svc.cluster.local
```

Those Pod FQDNs hold only if the **StatefulSet name, `serviceName`, headless Service, and DNS** match. Kubernetes namespaces, search paths, and endpoint readiness also affect whether DNS records appear.

### 7.1. Sample Service for AMQP Clients

```yaml
apiVersion: v1
kind: Service
metadata:
  name: rabbitmq-amqp
  namespace: messaging
spec:
  type: ClusterIP
  selector:
    app: rabbitmq
  ports:
    - name: amqps
      port: 5671
      targetPort: 5671
      protocol: TCP
```

This example **does not deploy RabbitMQ**, create a StatefulSet, enable a TLS listener, or check quorum. It only defines an AMQPS Service targeting Pods with label `app: rabbitmq` on port `5671`. If Pods lack a TLS listener, connections still fail even with valid DNS/Service.

### 7.2. Headless Service for Per-Pod Identification

```yaml
apiVersion: v1
kind: Service
metadata:
  name: rabbitmq-nodes
  namespace: messaging
spec:
  clusterIP: None
  selector:
    app: rabbitmq
  ports:
    - name: epmd
      port: 4369
      targetPort: 4369
    - name: distribution
      port: 25672
      targetPort: 25672
```

This only **illustrates the headless DNS mechanism** giving each Pod a discoverable address; it is not a complete cluster deployment manifest. RabbitMQ peer discovery/operators may require **different** configurations—service labels, readiness policies, security, TLS, DNS records, and startup behavior. When using the **RabbitMQ Cluster Operator**, let the operator manage Services/StatefulSets/peer discovery via its supported API; never hand-edit them expecting reconciliation to preserve your edits.

**Do not point application clients at the headless peer Service just because it returns multiple Pod IPs.** Clients could hit an unready Pod or stale IP; client-facing Services/LBs and health policies must stay separate. Internally, RabbitMQ peer discovery has special bootstrap needs, so **peer readiness** does not always match **client-traffic readiness**.

### 7.3. Pods in Other Namespaces and Machines Outside the Cluster

From a Pod in the same namespace, `rabbitmq-amqp` may resolve via Kubernetes search suffixes; across namespaces, use at least `rabbitmq-amqp.messaging` or FQDN `rabbitmq-amqp.messaging.svc.cluster.local`.

A process **outside Kubernetes** usually cannot reach a ClusterIP or private `*.svc.cluster.local`. Connecting from a corporate network or another cloud requires a `LoadBalancer` Service, VPN/private routing, TCP ingress/controller, or managed proxy; client-facing DNS must resolve to an **address actually reachable** from the client's network.

**Never expose Management, Erlang distribution, or plaintext AMQP to the public Internet.** Every endpoint needs TLS, authentication, least-privilege permissions, firewalls/NetworkPolicies, and policy-compliant auditing.

## 8. Spring Boot / Spring AMQP: Configuring Connection Addresses Correctly

Spring Boot exposes `spring.rabbitmq.*` properties for RabbitMQ AMQP 0-9-1. Pick **one** suitable pattern:

### 8.1. Single Stable Endpoint via Service or Load Balancer

Suppose RabbitMQ serves AMQP over TLS on `rabbitmq-amqp.messaging.svc.cluster.local:5671`:

```yaml
# application.yml for a Spring Boot 3.x application.
spring:
  rabbitmq:
    host: rabbitmq-amqp.messaging.svc.cluster.local
    port: 5671
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    connection-timeout: 10s
    requested-heartbeat: 30s
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Prerequisites: the broker/backend has vhost `orders`, TLS listener is configured, client trusts the corresponding CA, and the TLS certificate is valid for **the hostname used to connect**. `verify-hostname: true` is critical; **never disable it to mask a hostname/certificate mismatch**.

In real deployments:

- `RABBITMQ_USERNAME`/`RABBITMQ_PASSWORD` must come from a secret store/injection.
- `connection-timeout` governs connection establishment per client/library semantics; it is not a business-processing SLA.
- Heartbeats help detect dead connections at the AMQP layer; they cannot make a quorum-less queue available.
- `mandatory`/returns and publisher confirms clarify publish outcomes, yet **do not** prove the consumer committed business work.
- If `spring.rabbitmq.addresses` is also set, it can take precedence over `host`/`port`; inspect effective configuration rather than reading a single file.

### 8.2. Multiple Node Addresses for Connection/Recovery

Where Java clients can directly reach individual broker nodes, Spring Boot can use:

```yaml
spring:
  rabbitmq:
    addresses: "mq-1.internal.example:5671,mq-2.internal.example:5671,mq-3.internal.example:5671"
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
```

The `addresses` list tells the connection factory **which endpoints to try when opening/reconnecting**. It does not open three simultaneous active connections for one `RabbitTemplate`, does not locate queue leaders, and does not sync clients with `rabbitmqctl cluster_status`.

Each address in this list must:

1. Have a DNS record resolvable from the **application runtime**.
2. Have an AMQPS listener and trusted TLS certificate valid for **that hostname** (or valid TLS termination).
3. Have network routes/firewalls permitting TCP to port 5671.
4. Belong to the same expected RabbitMQ cluster/vhost/schema; never mix two independent clusters in one list as though they were one cluster.

When using a stable TCP load balancer, single `host`/`port` is simpler; if using a node list, test your Spring AMQP/Java Client version's behavior when one address fails or DNS/IPs change.

### 8.3. Common Misconfigurations That Cause Failures

| Configuration | Symptom | Explanation |
| --- | --- | --- |
| `host: localhost` inside a Pod | `Connection refused` or connects to wrong local service | `localhost` is **that Pod/container's** network namespace, not RabbitMQ in another Pod |
| `host: rabbitmq` on a VM outside Docker | `UnknownHostException` | Docker service DNS does not exist in the VM's DNS |
| `host: rabbitmq-amqp.messaging.svc.cluster.local` on laptop without cluster DNS | `UnknownHostException` | `svc.cluster.local` generally exists only inside Kubernetes DNS |
| `addresses` listing unroutable private node IPs | Timeouts on one or more attempts | Clients need **reachability**, not just cluster member names |
| SSL enabled while broker only listens on `5672` plaintext | TLS handshake failure/connection reset | Client speaks TLS to a plaintext port |
| SSL disabled while client connects to `5671` TLS | Handshake/protocol error | Protocol mismatch between client and broker |
| Vhost `/` in app while queues live in `orders` | Queue "not found" or access errors | Vhosts are isolated logical spaces |
| `addresses` retains decommissioned node | Slow reconnects or higher failure rate | Update config/address list and roll clients |

**Never embed username/password in an AMQP URI** when separate properties are available, unless secret references/encoding/redaction are strictly handled. URIs frequently leak credentials into stack traces, logs, process arguments, or dashboards.

## 9. RabbitMQ Java Client: Selecting Addresses and Testing Connectivity

Java Client 5.x example opening a connection to one of three nodes using TLS and the system's default trust manager. File `RabbitConnectionCheck.java`:

```java
package example.deployment;

import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.List;
import java.util.concurrent.TimeoutException;
import javax.net.ssl.SSLContext;

public final class RabbitConnectionCheck {
    private RabbitConnectionCheck() {}

    public static void main(String[] args)
            throws IOException, TimeoutException, GeneralSecurityException {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUsername(requireEnv("RABBITMQ_USERNAME"));
        factory.setPassword(requireEnv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("orders");
        factory.setConnectionTimeout(10_000);
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        // System truststore must trust the CA that signed the broker/LB cert.
        factory.useSslProtocol(SSLContext.getDefault());
        factory.enableHostnameVerification();

        List<Address> endpoints = List.of(
                new Address("mq-1.internal.example", 5671),
                new Address("mq-2.internal.example", 5671),
                new Address("mq-3.internal.example", 5671)
        );

        Connection connection =
                factory.newConnection(endpoints, "deployment-connectivity-check");
        try {
            System.out.println("AMQP connection established");
            // Test exchanges/queues/permissions and business flows separately.
        } finally {
            connection.close();
        }
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }
}
```

**How to read this example:**

- `ConnectionFactory.newConnection(endpoints, ...)` picks one available endpoint per Java Client/version behavior and connects; it does **not** open three connections to publish three copies of every message.
- `SSLContext.getDefault()` uses JVM default trust configuration; if the broker uses a private CA, provide a proper truststore—never use "trust all certificates" in production.
- `enableHostnameVerification()` requires the TLS peer certificate name to match the client-connected hostname; all three backend names must be covered by certificates/chains if accessed directly.
- `automaticRecovery` recovers connections/topology within client capabilities, yet **does not automatically replay unconfirmed publishes**. Applications must handle unknown outcomes, bounded retries, and idempotency.
- A successful connection only proves DNS/TCP/TLS/AMQP auth/vhost at connection level. An account may connect yet lack `write` on an exchange or `read` on a queue.

If using an LB named `orders-mq.internal.example` instead of three node endpoints, replace `endpoints` with a single `Address("orders-mq.internal.example", 5671)`; certificates must match the LB name when TLS terminates or passes through appropriately. Never disable hostname verification to bypass `No subject alternative DNS name`.

### 9.1. Java DNS Caching and Reconnect

The JVM can cache DNS lookups per security properties/runtime settings. When records change, open connections keep using old sockets; new connections can still be affected by JVM, OS/resolver, and proxy DNS caches.

In dynamic infrastructure:

- Use a stable FQDN via Service/LB whenever possible.
- Ensure **reconnection logic** actually opens a fresh connection rather than pinning a cached IP literal.
- Verify effective DNS/cache TTL in your exact JVM and infrastructure before tuning; never apply a blanket "RabbitMQ standard TTL" to every app.
- Coordinate rollouts/connection draining when changing backends.
- Never hardcode Pod IPs or container IPs in Java code.

### 9.2. TLS Certificates Validate Against the Connected Name

A certificate containing only SAN `DNS:mq-1.internal.example` is **not** automatically valid when clients connect to `orders-mq.internal.example`. When using a load balancer hostname, you must:

1. Issue a certificate for the **LB name** at the TLS termination point; or
2. Configure backend certificates matching the client-verified hostname under TLS pass-through; or
3. Design TLS proxy/forwarding and trust chains per approved security architecture.

Certificate Common Name (CN) is not a substitute for SAN in modern TLS stacks. Never rely on a CN-only certificate hoping every Java Client accepts it; always use SANs and proper hostname verification.

## 10. Load Balancers: TCP Availability Is Not Queue Availability

A TCP LB typically exposes one stable hostname/VIP and distributes **new connections** across healthy RabbitMQ nodes. It does not load-balance **individual messages** over an open connection because AMQP clients keep long-lived connections/channels.

```mermaid
flowchart LR
    APP["Spring Boot publisher"] --> DNS["orders-mq.internal.example"]
    DNS --> LB["TCP load balancer :5671"]
    LB --> M1["mq-1 :5671"]
    LB --> M2["mq-2 :5671"]
    LB --> M3["mq-3 :5671"]
    M1 --- M2
    M2 --- M3
    M1 --- M3
```

### 10.1. TCP Health Checks Only Verify Part of the Stack

| Check | What It Proves | What It Does **Not** Prove |
| --- | --- | --- |
| DNS returns a record | Name resolved by resolver | IP reachable, TLS valid, broker healthy |
| TCP connect to 5671 succeeds | Socket listener/proxy accepts connections | TLS handshake, user/vhost/queue readiness |
| TLS handshake & hostname verification | Certificate and TLS channel valid | AMQP auth/permissions or queue quorum |
| AMQP connection/open to vhost | Username/password/vhost accepted | Exchanges/queues/bindings and business routing right |
| Publish + correlated confirm/return | Broker accepted publish per contract | Consumer/DB side effect committed |
| Consume + business processing/ACK | End-to-end processing path works | All other cluster queues have majority |

If a quorum queue loses majority while broker nodes still accept TCP, the LB can keep sending connections to them. **Do not call a TCP check "application-ready".** Add queue-specific/application health checks and alerting, while being careful not to let the LB pull every node out of rotation merely because one business queue has an issue.

### 10.2. Draining During Single-Node Maintenance

During planned maintenance:

1. Remove the backend node from receiving **new connections** or put it into LB drain mode.
2. Observe existing AMQP connections; they can stay open indefinitely, so LB drain alone **does not** mean traffic stopped.
3. Use your RabbitMQ version's maintenance/drain mechanism and shift queue leaders/replicas per queue type if needed.
4. Let publishers finish in-flight confirms where possible, consumers finish unacked deliveries, and apps prepare to reconnect.
5. When closing old connections, do so cleanly: consumer redelivery and unknown publisher confirm outcomes can still happen.
6. Confirm clients actually reconnected to another node, publish/consume still works, and backlog stays within SLO.

**Never remove a RabbitMQ node from the cluster solely because the LB stopped sending new connections to it.** Cluster membership, quorum queue members, and stream replicas must be handled before decommissioning a node.

## 11. Layered Diagnostic Procedure, Starting from the Client

"Cannot connect to RabbitMQ" must be diagnosed layer by layer. **Never** start with `rabbitmqctl reset`, deleting volumes, recreating the cluster, or rotating credentials before locating the failing layer.

### Layer 1 — Does the Name Resolve from Where the Client Runs?

In a Linux container/Pod with suitable tools:

```bash
getent hosts orders-mq.internal.example

# Depending on image, nslookup or dig may be available.
nslookup orders-mq.internal.example
```

On Windows PowerShell:

```powershell
Resolve-DnsName orders-mq.internal.example
```

Output should match the environment's expected IP/VIP. If DNS returns multiple A/AAAA records, check every address against real backends/infrastructure. `UnknownHostException` typically points to failed hostname resolution or DNS failure; always test inside the **client's process namespace**, not just on your laptop.

### Layer 2 — Is There a TCP Route to the Right Port?

In Linux images with `nc`:

```bash
nc -vz orders-mq.internal.example 5671
```

On Windows:

```powershell
Test-NetConnection orders-mq.internal.example -Port 5671
```

If DNS works yet TCP times out, check network routes, VPNs, firewalls, security groups, Kubernetes NetworkPolicies, Services/Endpoints, and LB backends. If **connection refused**, check IP/port, whether the broker listener is enabled, and whether the proxy/LB has listening backends.

**TCP connect succeeding does not prove AMQP works:** another HTTP/TLS listener could be on that port, or a proxy may accept connections before discovering backends are down.

### Layer 3 — TLS Handshake and Certificate Hostname

From a host with OpenSSL:

```bash
openssl s_client \
  -connect orders-mq.internal.example:5671 \
  -servername orders-mq.internal.example \
  -verify_hostname orders-mq.internal.example \
  -CAfile /path/to/ca.pem
```

This is a **TLS check tool**, not an authenticated AMQP client. Verify a trusted certificate chain, SAN containing the hostname, validity period, issuer, and permitted ciphers/TLS versions. With an internal CA, `-CAfile` must point to the approved CA cert; never disable hostname verification or use trust-all.

If an LB terminates TLS and connects plaintext or TLS to backends, check **both hops** per your infrastructure diagram. The LB cert may match `orders-mq.internal.example` while the LB → broker hop still fails or violates policy.

### Layer 4 — Are Broker Listeners and AMQP Auth Working?

On an authorized broker node:

```bash
rabbitmq-diagnostics listeners
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

From the client, open a real AMQP connection via Java/Spring or an **authorized** test client using the exact username/password/vhost. Distinguish outcomes:

- **TLS succeeds, AMQP auth refused:** check user, secret version, virtual host, auth backend, and loopback restrictions.
- **AMQP connection succeeds, publish fails:** check `write` permissions, exchange existence, routing keys/bindings, queue types, and topology owner.
- **AMQP connection succeeds, consumer receives nothing:** check `read` permissions, queue name/vhost, consumer counts, backlog, bindings, and availability/quorum.
- **One broker node connects yet queues fail:** cluster membership and quorum queue voting members may be unhealthy; app health checks must look beyond TCP.

### Layer 5 — Verify Business Outcome, Do Not Stop at Connect

Using a test event with a unique `eventId`:

1. Publish to the target exchange/routing key with `messageId` and `correlationId`.
2. Observe publisher confirm and returned messages (if mandatory).
3. Verify the consumer reads from the target queue, not a queue in the wrong vhost.
4. Verify business processing/commit and consumer acknowledgement per contract.
5. Inspect retries, DLQ, queue ready/unacked counts, and end-to-end latency.

When testing near production, **never emit fake data with real business side effects**. Use a dedicated test namespace/vhost/queue or a clearly marked, explicitly supported synthetic flow.

## 12. Non-Destructive Docker/Kubernetes Inspection Commands

### 12.1. Docker Compose

```bash
# View service/port mappings and process states.
docker compose ps

# View broker listeners and identity.
docker compose exec rabbitmq rabbitmq-diagnostics listeners
docker compose exec rabbitmq rabbitmq-diagnostics status

# If the orders service has getent installed:
docker compose exec orders getent hosts rabbitmq
```

If an app container sits in a different Compose project/network, `rabbitmq` may not resolve. Check **network attachments** and project service DNS rather than hardcoding container IPs.

### 12.2. Kubernetes Services, EndpointSlices, and Pods

Commands assume namespace `messaging` with Service `rabbitmq-amqp` and RabbitMQ Pods labeled `app=rabbitmq`:

```bash
kubectl -n messaging get svc rabbitmq-amqp
kubectl -n messaging describe svc rabbitmq-amqp
kubectl -n messaging get endpointslices \
  -l kubernetes.io/service-name=rabbitmq-amqp
kubectl -n messaging get pods -l app=rabbitmq -o wide
kubectl -n messaging get networkpolicy
```

If a Service resolves yet has **no ready endpoints**, kube-proxy/LBs have no valid backends. Check readiness, selector labels, Pod status, and operator config. A Pod with an open port lacking quorum can still pass a TCP health probe; design readiness policies around application needs.

From a hypothetical app Pod in namespace `orders`:

```bash
kubectl -n orders exec deploy/orders -- \
  getent hosts rabbitmq-amqp.messaging.svc.cluster.local
```

This is a sample command—run it only if deployment `orders` exists and the image includes `getent`. For distroless/minimal images, use an **organization-approved debugging method** (such as an ephemeral debug container) instead of altering production images just to add network utilities.

Kubernetes NetworkPolicies can block both egress from `orders` and ingress into RabbitMQ Pods in `messaging`. Confirm with your actual CNI/network platform that policies are enforced and traffic flows rather than assuming a YAML rule alone guarantees behavior.

## 13. Common Errors and How to Distinguish Them

| Symptom | Probable Cause | Investigation / Fix |
| --- | --- | --- |
| `java.net.UnknownHostException: rabbitmq` | Docker Compose name absent in process DNS | Check host context; use Service/LB FQDN outside Compose |
| `UnknownHostException` for `*.svc.cluster.local` from laptop | No cluster DNS/split DNS | Use approved external endpoint via VPN/LB |
| DNS resolves to stale IP | JVM/OS/resolver TTL/cache or un-updated record | Check authoritative DNS and runtime DNS, new connections, DNS cache |
| DNS returns right VIP, connect times out | Firewall, NetworkPolicy, routing, VPN, or LB down | Test TCP from client, Service/EndpointSlices, security rules |
| `Connection refused` on `localhost:5672` in app container | No broker listener inside that container | Use Compose service name or Kubernetes Service DNS |
| Host maps `5673` yet internal service tries `5673` | Confusing host port with container port | Use `rabbitmq:5672` from containers on same network |
| TCP succeeds, TLS handshake fails | Wrong protocol/port, untrusted CA, expired cert, or SNI/SAN mismatch | Check TLS mode, CA, `openssl s_client`, and client hostname |
| `No subject alternative DNS name matching` | Client uses alias/LB name missing from cert SAN | Issue certificate for connected name or align FQDN; never disable verification |
| `ACCESS_REFUSED - Login was refused` | Wrong user/password/vhost, missing account, `guest` loopback restriction, auth backend | Verify secret/backend/vhost; never print passwords to logs |
| `NOT_ALLOWED - access to vhost refused` | Account lacks permission on target vhost | Check user permissions and environment vhost |
| Connection opens, `basic.publish` rejected | User lacks write permission, missing exchange, or bad topology | Check permissions/write/exchange/routing |
| `RabbitAdmin` fails declaring queue | Runtime account lacks configure, mismatched queue args | Separate topology provisioning or fix mismatch; never grant admin |
| Spring connects to host different from `application.yml` | `addresses`, env vars, or ConfigMap/Secret overrides property | Check **effective configuration** safely without exposing passwords |
| LB keeps routing to unready Pod | Missing readiness/EndpointSlice/selector condition | Check readiness/health policy and broker/app SLOs |
| Client stays on old IP after DNS change | Long-lived TCP connections do not auto-migrate; JVM/proxy DNS cache | Drain/reconnect/rolling rollout; verify connection endpoints |
| `cluster_status` healthy yet Java cannot connect | Node internal network healthy while client DNS/firewall/credentials fail | Debug from client process across layers 1–5 |
| Deleting Pod breaks quorum queue | Queue lacks voting members, leader/recovery issue | Check queue placement/quorum health before blaming DNS |
| Management UI works yet AMQP fails | Different plugins/listeners/ports | Check AMQP listener separately; never point Java AMQP at 15672 |
| Java tries IPv6 and times out | DNS AAAA record, routing, IPv4-only listener | Align DNS records/socket bind/IPv6 support; avoid blindly hardcoding IPv4 |
| Broker runs on new host with changed nodename | Data volume/nodename mismatch, broken peer resolution | Use operator/node-replacement playbook; never reset production state |

### Distinguishing HTTP 403 vs. AMQP Errors

Management API uses its own authorization/tags/permissions on management resources. A user able to log into the Management UI may still **lack `write` permission** on the target exchange; a valid AMQP user likewise does not automatically have Management UI access. Check per protocol and role rather than copying administrator rights to every service.

## 14. Changing DNS, Hostnames, or Nodes: Zero-Disruption Cutover Plan

Suppose Java services currently connect to `amqp-old.internal.example:5671` and need to move to `orders-mq.internal.example:5671`. You cannot simply flip DNS and declare all connections migrated: AMQP uses persistent TCP connections, and DNS caching plus load balancers can preserve old sessions.

### 14.1. Before the Change: Capture Baseline

1. Clarify the **scope**: changing a client-facing alias, replacing an LB, swapping a backend node, or migrating to a new RabbitMQ cluster? Those four carry very different blast radii.
2. Inspect cluster status, quorum/stream replicas, queue leaders, memory/disk alarms, and publisher/consumer backlogs.
3. Inventory all applications, batch jobs, scripts, monitoring agents, and integrations using the old hostname.
4. Test DNS from every client environment, network routes, port listeners, TLS cert SANs, and secrets/vhosts/permissions.
5. Check DNS TTL/caching on resolvers and JVMs, LB connection draining, retry budgets, and expected connection lifetimes.
6. Prepare rollback targets, monitoring windows, owners, and confirm-latency/error-rate alerts.

### 14.2. Switching a Client-Facing Alias

Sample workflow when both endpoints are valid:

```mermaid
flowchart TD
    A["Configure new hostname + cert SAN"] --> B["Verify DNS resolves from clients"]
    B --> C["Test TCP + TLS + AMQP login"]
    C --> D["Canary Spring Boot/Java on new endpoint"]
    D --> E{"Publish/consume/confirm healthy?"}
    E -->|No| F["Halt rollout, investigate & roll back canary"]
    E -->|Yes| G["Rolling rollout for remaining clients"]
    G --> H["Drain connections still on old endpoint"]
    H --> I{"Zero clients left on old endpoint?"}
    I -->|Not yet| J["Audit batch jobs, stale configs, DNS caches"]
    J --> H
    I -->|Done| K["Retire old alias/backend per approval"]
```

**Why canary?** Because DNS resolution succeeding does not prove every backend's certificate matches the new name. A broker can accept TCP/TLS and login yet fail on user/vhost or topology. The canary should exercise **a test-ID publish/consume** or approved synthetic checks.

### 14.3. Replacing a Backend Node Instead of Changing the Public Alias

If `orders-mq.internal.example` points to an LB and you are replacing `mq-3` with `mq-4`, **keeping client DNS unchanged** is usually simpler:

1. Provision the new node with valid hostname/nodename, data volume, and RabbitMQ/Erlang versions.
2. Join via your version/operator peer discovery workflow.
3. Verify queue members/replicas and availability after adding the node.
4. Add the new node to the LB backend pool once listener/TLS/AMQP health passes.
5. Drain the old node, shifting queue members/leaders and client connections cleanly.
6. Remove old cluster membership per RabbitMQ runbook—never arbitrarily `reset` a node holding needed data.
7. Audit DNS, monitoring targets, network allowlists, and cert lifecycles.

This is a **node replacement operation**, not a simple "DNS record update." Skipping queue replication and membership handling can break quorum even while users resolve the LB hostname fine.

### 14.4. Rollback If the New Endpoint Fails

- **DNS/route/TLS failure before canary:** keep the old endpoint, fix config, do not roll all clients.
- **Canary connects yet publish fails:** check `write` permissions and exchange/vhost/queue bindings; revert canary to the old endpoint if healthy and policy allows.
- **Reconnect storm during rollout:** slow rollout cadence, enforce bounded backoff/jitter, inspect DNS caching, LB health, and cluster resources.
- **Old endpoint already decommissioned:** never blindly bring back the old node from stale volumes or reset the cluster by guesswork. Follow an approved recovery plan; if standing up a new endpoint, provision identity/certs/queue placement properly.

During rollback, **unconfirmed publishes** remain a hazard. Never switch endpoints and retry messages under brand-new IDs; preserve logical `eventId` and rely on consumer idempotency for duplicates.

## 15. Cross-Network Connectivity and Multiple Clusters

Not every system using RabbitMQ needs to share **cluster membership**. When a service in Region B must talk to RabbitMQ in Region A over a WAN, evaluate:

| Model | When Suitable | What Must Be Ensured |
| --- | --- | --- |
| **Client B connects to Broker A over private DNS/VPN** | One workload depends on Broker A and latency is acceptable | Private DNS, TLS, firewalls, retries, cross-region outages and backlogs |
| **Client B uses Cluster A's LB** | Need stable endpoint across Node A changes | LB TCP health/drain, SAN hostname, queue availability, reconnects |
| **Dedicated cluster per region, connected via Shovel/Federation/bridge** | Fault isolation and cross-system event flows | Directional routing, at-least-once/idempotency, retry/DLQ, WAN capacity |
| **One RabbitMQ cluster stretched over WAN** | Only after rigorous review of RTT/partitions/quorum and version docs | Network stability, majority, replication, operational blast radius; rarely the default |

**Never put addresses from two independent clusters into one `spring.rabbitmq.addresses` list** for automatic application "failover." Identical vhost names across two clusters do not mean identical message data, queues, or consumer state; a random reconnect would route publishers into a separate system lacking a replication contract.

### 15.1. Split-Horizon DNS and Access Control

One name `orders-mq.example` might resolve to private IPs inside a VPN and public IPs externally under split-horizon DNS. That can be valid, provided you:

- Verify DNS views **from every network** and routes to the matching listeners.
- Ensure TLS SANs/trust chains match the hostname across views.
- Prevent test clients from accidentally hitting production due to colliding short names.
- Isolate vhosts/user credentials by environment, enforcing `configure/write/read` permissions.
- Test DNS/proxy failover and real JVM caching.

Across multi-namespace/multi-account setups, **keep FQDNs and environments unambiguous** so generic short names like `rabbitmq` never cause apps to publish into the wrong cluster. Publishing to the wrong environment can be far worse than an obvious `Connection refused`.

## 16. Security in DNS and Client Endpoint Design

### 16.1. Least-Privilege Access Paths

- Expose AMQP listeners only to networks applications need; WAN/public paths require TLS and firewall/LB controls.
- Management API, Prometheus endpoint, EPMD/Erlang distribution, and AMQP are **distinct attack surfaces**. Never expose them all under one rule.
- Use dedicated per-app/per-vhost service accounts; never use `guest` remotely. The default `guest` loopback restriction should not be disabled to work around auth failures.
- Scope `read`/`write`/`configure` permissions strictly by queue/exchange name, separating topology provisioning from runtime.
- Store secrets in a secret manager/Kubernetes Secret with RBAC/encryption/rotation; never hardcode passwords in Docker images, Java sources, or logs.
- Keep the **Erlang cookie** separate from AMQP passwords; never place the cookie in Spring Boot configs.

### 16.2. TLS and Hostname Validation

| Goal | Proper Design | Anti-Pattern |
| --- | --- | --- |
| Verify authentic server | Certificate SAN matches client-connected hostname; CA trusted | Disabling `verify-hostname` or trusting all certificates |
| Protect data in transit | TLS listener with valid cipher/protocol policy | Running plaintext AMQP over Internet just because `5672` is open |
| Safe backend swaps | Compatible certs/LB/SNI ready before DNS/endpoint change | Pointing a `CNAME` to a backend lacking matching SAN |
| Restrict permissions | App/vhost-scoped users, least-privilege broker ACLs | Sharing one admin credential for publishers and consumers |
| Isolate environments | Distinct hostnames, DNS views, secrets, and vhosts | Ambiguous `rabbitmq` name with no inventory |

Always verify **hostname validation using the actual Java Client or Spring AMQP** in addition to OpenSSL, because the JVM truststore/hostname verifier may differ from OpenSSL's CA bundle. A passing OpenSSL handshake does not guarantee the JVM has the right CA.

### 16.3. Prevent Credential Leakage in Connection Error Logs

Structured logs may record service, endpoint hostname, port, vhost, environment, error class, and correlation ID; **never** log:

- `amqp://user:password@host` URIs containing credentials.
- Unredacted Spring `Environment` dumps or raw config blocks.
- PEM private keys, client cert keys, Erlang cookies, or access tokens.
- Message bodies carrying sensitive business data solely to "test connectivity."

If connection fails due to hostname issues, log hostname/port/exception type—never dump the full TLS connection URI with secrets.

## 17. Deployment Test Matrix: From DNS to Business Flow

Run simulated fault tests in **isolated lab/staging environments**, avoiding accidental network cuts or broker outages in production. For LB/DNS tests, prepare rollbacks and measure real TTL/caching behavior.

| Case | Simulation / Action | Expected Verification |
| --- | --- | --- |
| **T1 — `localhost` in right context** | Java on host, RabbitMQ container publishes `127.0.0.1:5672` to host | Connects over host-mapped port while lab broker runs |
| **T2 — `localhost` in wrong context** | Java in another container using `localhost:5672` | Fails as expected; fixed using Compose service name |
| **T3 — Compose DNS** | `orders` container resolves `rabbitmq` | DNS returns broker container IP and AMQP connects |
| **T4 — Compose host-port** | Use `127.0.0.1:5672` from Docker host in example | Host reaches broker; remote clients cannot hit loopback bind |
| **T5 — Kubernetes Service DNS** | `orders` Pod resolves `rabbitmq-amqp.messaging.svc.cluster.local` | Valid Service record; EndpointSlices have ready backends and TCP reachable |
| **T6 — Missing Service endpoints** | Lab Service selector matches no Pod labels | DNS exists yet connection fails; not blamed on RabbitMQ auth |
| **T7 — Cross-namespace DNS** | Pod in `orders` accesses Service in `messaging` | Uses namespace-qualified/FQDN name instead of wrong short name |
| **T8 — Outside-cluster DNS** | Laptop without cluster DNS tries `*.svc.cluster.local` | Recognizes DNS scope; uses approved private LB/VPN/proxy |
| **T9 — TCP blocked** | Block AMQPS port in lab network | DNS still resolves; connect timeout/refused classified accurately |
| **T10 — Wrong port/protocol** | Java SSL hits 5672 plaintext or non-SSL hits 5671 | TLS/AMQP handshake fails; align listener and client mode |
| **T11 — TLS SAN mismatch** | Connect via LB alias missing from cert SAN | Java hostname verification rejects; security not disabled to pass |
| **T12 — Untrusted CA** | JVM truststore lacks broker CA | TLS fails; install valid trust chain and retest |
| **T13 — Wrong vhost/credentials** | Account valid on vhost A rejected on vhost B | Separate login/vhost permissions from DNS/TCP failure |
| **T14 — Login works, publish denied** | User lacks `write` on test exchange | Connection opens, channel/publish rejected; connect alone not counted as success |
| **T15 — Unbound queue** | Mandatory publish to test exchange with unbound routing key | Receives returned outcome per contract; confirm ACK not mistaken for delivery |
| **T16 — One LB backend dropped** | Stop lab node or drain backend from LB | New connections hit healthy backends, existing ones recover per client; track unknown confirms |
| **T17 — DNS record updated** | In lab, switch endpoint alias to new LB | New connections reach new target; existing connections not expected to auto-migrate |
| **T18 — JVM DNS caching** | Change record while app runs in lab | Record effective cache/reconnect behavior, not just authoritative TTL |
| **T19 — Node hostname rename** | *Plan only on dummy data*; simulate node replacement per playbook | Distinguish reconfiguring client endpoints from changing RabbitMQ nodename/storage state |
| **T20 — Quorum unavailable** | In test cluster, break majority of a quorum queue | AMQP connect may succeed while publish/consume on that queue stalls |
| **T21 — Client reconnect + duplicate** | Drop connection while publisher confirm is pending | Retry preserves logical `eventId`; idempotent consumer; unknown not assumed unpublished |
| **T22 — Rolling endpoint rollout** | Shift canary then all replicas to new endpoint | Metrics/errors within bounds, old connections drained, rollback tested |

### 17.1. Wait for Real State, Not Arbitrary Sleeps

When writing Java/Spring AMQP integration tests using Testcontainers or a lab cluster, assert against **observable conditions**, such as:

- DNS check: resolver returns routable hostname/IP from the app runtime.
- AMQP check: test account connects to vhost; test publish is confirmed and unreturned.
- Consumer check: unique `eventId` is processed and committed by the consumer per contract.
- Failover check: after dropping a lab backend, a **new connection** works on another backend while timeout/unknown handling is verified.

Pseudocode using Awaitility to await a business outcome (not a drop-in standalone test):

```java
String eventId = UUID.randomUUID().toString();
publisher.publish(eventId); // test publisher sends into test topology

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() ->
        assertThat(processedEventRepository.existsByEventId(eventId))
            .isTrue());
```

`UUID`, `Duration`, `await`, `assertThat`, `publisher`, and repository require your test project's imports/dependencies and setup. **Broker ACK or confirm cannot be inferred** from a repository check alone; keep separate assertions at each boundary as needed.

### 17.2. Post-Scenario Report Template

```text
Scenario ID / time window:
Client environment / namespace / container:
Client configured host / port / SSL enabled:
DNS answer (redact sensitive infrastructure detail if needed):
Network route / TCP connectivity:
TLS SAN / CA / hostname verification outcome:
AMQP virtual-host / account role (never record password):
Broker listener / backend selected:
RabbitMQ cluster status / quorum queue status:
Publish confirm / returned / consume/business outcome:
Reconnect attempts / latency / errors / DLQ:
Rollback action / final status:
```

Do not put sensitive internal IPs/names into public reports if organizational policy restricts them. In production, diagnostic tools should run from a specifically authorized debug Pod rather than running broad scans across unrelated networks.

## 18. Hands-On Exercises

### Exercise A — Three Processes, Three Meanings of `localhost`

Suppose RabbitMQ runs in Docker container `rabbitmq` with port 5672 mapped to host `127.0.0.1:5673`. A Java app runs in three places: (1) directly on the Docker host, (2) another container **on the same Compose network**, (3) a separate VM. Pick the right address:

| Client | Suggested Address | Reason |
| --- | --- | --- |
| On Docker host | `127.0.0.1:5673` | Uses published host port |
| Container on same Compose network | `rabbitmq:5672` | Docker service DNS to container port |
| Separate VM | Needs a securely published network endpoint (usually private LB/VPN), not the VM's `localhost` | Host bound loopback only, unreachable from VM |

**Practice:** use `getent`/`nslookup` and a Java connection check from each runtime. Confirm errors can arise at DNS, TCP, or auth—never stop at `docker compose ps`.

### Exercise B — Kubernetes DNS and Services

In Kubernetes lab namespace `messaging`:

1. Provision RabbitMQ via a supported Operator/deployment.
2. Identify the client-facing Service and headless Service (if using StatefulSet/peer discovery).
3. List full DNS names of the Service, individual nodes/Pods, and the Service IP type.
4. From an app Pod in another namespace, verify DNS, TCP, TLS, and AMQP with a test account.
5. Apply a temporary `NetworkPolicy` in the lab namespace to observe DNS succeeding while TCP is blocked.
6. Restore the proper rule and confirm the app connects and publishes/consumes with confirm/ACK.

**Question:** If a Service has a DNS name yet EndpointSlices show zero ready backends, what should an operator inspect first? Why shouldn't you try to fix it by changing the Erlang cookie?

### Exercise C — TLS Certificates for DNS Aliases

Assume clients connect to `amqp.internal.example`, yet the broker cert only lists SAN `mq-1.internal.example`. Outline at least two valid designs: TLS termination at the LB with a cert for `amqp.internal.example`, or backend certificates containing a SAN covering the client-connected hostname under TLS pass-through. Prove it using `openssl s_client` and Java hostname verification; **never disable hostname verification**.

### Exercise D — Zero-Data-Loss DNS Cutover

In a lab, deploy `amqp-old.internal.example` and `orders-mq.internal.example` pointing to two endpoints sharing compatible topology/state per your test architecture. Plan:

1. Canary Spring Boot on the new hostname and confirm connectivity/TLS/auth/vhost.
2. Publish a unique `eventId`, observing publisher confirms/returns.
3. Verify consumer processing and commit; watch ready/unacked and DLQ.
4. Perform a rolling rollout while monitoring reconnects; do not expect old TCP connections to migrate on DNS TTL.
5. On error, roll back the canary/rollout batch; keep logical event IDs for deduplication.
6. Retire the old endpoint only after inventory shows zero remaining clients/jobs depending on it.

**Note:** If the two endpoints actually belong to **two independent clusters**, you must plan message/state synchronization or migration—never just flip DNS and assume queues are shared.

### Exercise E — Classifying Seven Error Messages

Match each error to the first cause layer to inspect:

1. `UnknownHostException` → DNS/resolver.
2. `Connection refused` → TCP listener/port/backend.
3. `Connect timed out` → network route/firewall/LB.
4. `SSLHandshakeException`/SAN mismatch → TLS/certificate hostname.
5. `ACCESS_REFUSED` → AMQP authentication/authorization.
6. `PRECONDITION_FAILED` on queue redeclare → queue arguments/type/topology, not DNS.
7. Publisher confirm timeout while TCP stays open → broker/queue/replication/load or uncertain network/connection; inspect pending confirms and queue availability.

Explain why changing `spring.rabbitmq.host` or printing passwords to logs fails to solve these properly.

## 19. Pre-Production Checklist for RabbitMQ Endpoints

### DNS and Networking

- [ ] Diagram documents where clients run, where brokers run, DNS servers/zones, and FQDNs used.
- [ ] OS hostname, Erlang nodename, listener bind address, and client endpoint explicitly documented **without role confusion**.
- [ ] RabbitMQ node names resolvable/stable per cluster peer discovery rules.
- [ ] Client-facing DNS resolves properly **from the client process runtime**, not just an operator laptop.
- [ ] Kubernetes/Compose service names used only inside their valid network/namespace scopes.
- [ ] TCP routes, listener ports, firewalls/security groups/NetworkPolicies, and LB backend readiness verified.
- [ ] IPv4/IPv6, CNAME/A/AAAA records, caching, and search suffixes tested with the real JVM.
- [ ] No hardcoded Pod/container IPs in application code when a stable Service/LB exists.

### TLS, Credentials, and Protocol

- [ ] AMQP TCP vs. AMQPS explicitly chosen; matching broker listener actually exists.
- [ ] Client TLS verifies hostname and trusts CA; SAN covers the configured hostname.
- [ ] If behind proxy/LB, TLS termination/pass-through point and backend-hop security are clear.
- [ ] AMQP accounts, vhosts, and `configure/write/read` permissions follow least privilege.
- [ ] Secrets kept out of Git, command-line URLs, and logs; Erlang cookie kept separate from client passwords.
- [ ] Management API, Prometheus, and EPMD/distribution ports restricted to required networks only.

### Availability and Operations

- [ ] RabbitMQ nodes running with zero unexpected resource alarms or partitions.
- [ ] Critical quorum queues have healthy leaders/majority/replicas, not just TCP health.
- [ ] Load balancer tested for new connections, failover, and draining old connections.
- [ ] Java/Spring AMQP reconnect uses endpoint lists/LBs without expecting DNS TTL to move live connections.
- [ ] Publisher confirms, mandatory returns, consumer ACKs, idempotency, and retry/DLQ verified across failover.
- [ ] Monitoring tracks connection errors, auth/TLS failures, reconnect churn, queue ready/unacked, DLQ, and p99 latency.
- [ ] Runbooks ready for DNS/backend/node swaps, canaries, rollbacks, and recovering unknown-outcome messages.
- [ ] Nodes never decommissioned solely because they were removed from the LB; cluster/quorum/stream state follows its own procedure.

## 20. Self-Assessment Questions

1. How do OS hostname, RabbitMQ nodename, listener bind address, and AMQP client hostname differ?
2. Why isn't `0.0.0.0:5672` a hostname a Java client should connect to?
3. Why can Spring Boot connect to `rabbitmq:5672` inside Docker Compose yet throw `UnknownHostException` when run on the host?
4. Does `localhost` inside a Kubernetes Pod point to a RabbitMQ broker in another Pod or that Pod itself?
5. What is the difference between host-mapped port `5673` and container port `5672`?
6. Why is `rabbitmq-amqp.messaging.svc.cluster.local` usually unreachable directly from a laptop outside Kubernetes?
7. How do a Kubernetes ClusterIP Service and a headless Service serve two different DNS purposes?
8. If a Service DNS name resolves yet has zero ready EndpointSlices, what happens?
9. Does a Java client automatically discover full cluster membership from `rabbitmqctl cluster_status` or an `advertised.listeners` setting?
10. Does `spring.rabbitmq.addresses` mean one `RabbitTemplate` opens three connections simultaneously?
11. Why must you never mix addresses of two independent RabbitMQ clusters into one failover list as if they shared data?
12. Is enabling `spring.rabbitmq.ssl.enabled` sufficient if the broker has not enabled a TLS listener?
13. Is a TLS certificate with SAN `mq-1.internal.example` automatically valid for alias `amqp.internal.example`?
14. Why must you never disable hostname verification simply to bypass `SSLHandshakeException`?
15. When a DNS record changes, why do existing AMQP connections keep talking to the old IP?
16. Does a passing RabbitMQ TCP LB health check prove a quorum queue has majority?
17. Why can a user log into RabbitMQ yet still be rejected publishing to a specific exchange?
18. How does the `guest` loopback restriction affect clients connecting from another container or VM?
19. If a three-node cluster is healthy yet an app in another VLAN times out, which layers should you inspect?
20. When decommissioning a broker node, why must queue replicas/leaders be handled before removing it from the cluster?
21. During failover, if a publisher hasn't received a confirm yet, can it conclude the broker never received the message?
22. During a DNS alias cutover, what evidence is needed before retiring the old endpoint?
23. Why does verifying Management UI login not replace an AMQP publish/consume test?
24. What risks come with changing the nodename of a RabbitMQ node that already holds persistent data?
25. Which checks must run **from the exact client runtime** rather than an operator's workstation?

**Completion criteria:** learners accurately distinguish DNS scope, OS hostname, RabbitMQ Erlang nodename, listener address, and client-facing AMQP endpoint; configure Spring Boot/Java Client to reach brokers via Docker Compose, Kubernetes Services, or TCP Load Balancers; verify TLS SAN/CA and username/vhost/permissions; diagnose and isolate DNS → TCP → TLS → AMQP → queue/business errors; and establish safe endpoint cutover, drain, reconnect, and rollback procedures. A deployment is only considered successful when the **real client runtime actually publishes/consumes on the right queue and confirms business outcomes**, not merely when `cluster_status` or the Management UI reports healthy.
