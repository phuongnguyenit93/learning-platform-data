# Network Isolation for Protocol Ports, Console, JMX, and Jolokia

> **Chapter:** Security  
> **Scope:** Apache ActiveMQ Classic and Apache ActiveMQ Artemis. This lesson focuses on **network boundaries** across four surfaces: protocol listeners, web console, Java Management Extensions (**JMX**), and the Jolokia HTTP API. Examples include broker XML, Docker Compose, Kubernetes NetworkPolicy, access verification, and operational runbooks. Authentication, authorization, and TLS are covered as needed to demonstrate that **network isolation cannot replace identity and permission controls**.

A broker might accept JMS messages strictly on an application network while exposing its admin console or JMX/Jolokia endpoint to the Internet. This misconfiguration is not fixed by merely adding a producer username/password: an attacker can probe administrative functions, read sensitive metadata, alter queues, or disrupt processing if gaps remain at the console/management layer.

The goal of this lesson is not "close every port," but to **grant the right connectivity path to the right principal**: applications reach only the required protocol endpoints; SREs/automation reach the management plane via a controlled channel; external clients never see the console, JMX, or Jolokia. All examples use **simulated lab addresses, ports, and domains** that must be adapted to your real topology.

## 1. Inventory Network Surfaces Before Writing Firewall Rules

The ports below are **common defaults or illustrative values**, **not mandatory configurations** across all Classic/Artemis versions. Which ports actually listen depends on listeners, bootstrap settings, JVM flags, plugins, and deployment.

| Surface | Common Protocol/Endpoint | Purpose | Permitted Principals |
|---|---|---|---|
| **JMS/Message protocol** | Core/OpenWire over TCP, e.g., **61616** | Producers, consumers, broker clients | Approved application workloads / integration gateways only |
| **AMQP 1.0** | TCP/TLS, often **5672** when configured separately | AMQP applications | Authorized AMQP clients only |
| **STOMP/MQTT** | STOMP **61613**, MQTT **1883** when enabled | Corresponding protocol clients | Required sources only; disable if unused |
| **WebSocket messaging** | WS/WSS listener or reverse proxy | Authorized web/protocol clients | Designed gateway/browser domains only, TLS/WSS |
| **Web console** | HTTP(S), often **8161** | Hawtio/Artemis Console or Classic web console | SRE/operators via VPN, bastion, or port-forward |
| **Jolokia** | HTTP(S) endpoint in web console or standalone agent | REST bridge to JMX/MBeans | Authorized management/monitoring systems only |
| **Remote JMX** | RMI registry and RMI connector ports configured by JVM, e.g., **1099** | MBean monitoring, admin operations | Management hosts or local attach only |

**Jolokia is not automatically "another JMS port."** In many installations, Jolokia runs **inside the web container serving the console**, sharing the HTTP(S) listener (e.g., 8161) while having its own **URL path and permission policy**. If run as a standalone Jolokia JVM agent, it may open a **dedicated port**: include that port in your asset inventory as well.

**Remote JMX likewise does not mean TCP 1099 alone.** With JMX/RMI, the RMI registry is one endpoint; the stub may point to a **different RMI server port**, sometimes dynamic. Opening only 1099 without pinning/identifying the RMI server port can cause registry login to succeed while the JMX connection fails.

### 1.1. Four Trust Zones to Separate

~~~mermaid
flowchart LR
    EXT["Internet / untrusted network"]
    APP["Application workloads<br/>producer / consumer"]
    OPS["Operator / SRE<br/>VPN + bastion"]
    MON["Monitoring service<br/>least privilege"]
    P["Broker protocol listener<br/>61616 private"]
    WEB["Console + Jolokia<br/>8161 management only"]
    JMX["Remote JMX/RMI<br/>if truly enabled"]
    EXT -. "DENY" .-> P
    EXT -. "DENY" .-> WEB
    EXT -. "DENY" .-> JMX
    APP -->|"ALLOW protocol"| P
    OPS -->|"ALLOW via protected path"| WEB
    OPS -->|"ALLOW only if needed"| JMX
    MON -->|"Scoped management access"| WEB
~~~

These are **logical trust zones**, not necessarily four separate VLANs. They can be implemented with security groups, firewalls, Kubernetes NetworkPolicy, service mesh authorization, or bastion routing. What matters is that **actual traffic paths obey the allow matrix**, including from another container/pod or host inside the same private network.

### 1.2. Least-Exposure Principles

1. **Deny by default**, permitting only required sources, destinations, ports, and protocols.
2. **Disable unused protocol listeners**; never leave AMQP, MQTT, STOMP, and WebSocket all open simply because the distribution includes them.
3. **Bind to appropriate interfaces** rather than all interfaces where possible; verify actual host/pod IPs.
4. **Console, Jolokia, and JMX do not share application access rights**: a workload allowed to send JMS is not automatically allowed to administer the broker.
5. **TLS/mTLS and ACLs remain mandatory** where needed: a private subnet does not authenticate principals on its own.
6. **Separate read and mutating permissions** across monitoring, operations, and support.
7. **Test from both allowed and denied locations**; reading "localhost" in one config line does not prove a proxy or port mapping isn't publishing it externally.
8. **Observe connections and changes** with audit logs, firewall logs, management access logs, and configuration inventories.

## 2. Design an Access Matrix Before Editing Broker Config

Sample matrix for a production environment:

| Source | Target | Transport/Port | Policy |
|---|---|---|---|
| **orders-service** | Artemis Orders | Core/TLS **61617** (example) | **ALLOW** over private network; auth + TLS |
| **billing-worker** | Artemis Billing | Core/TLS **61617** (example) | **ALLOW** by matching SG/namespace |
| **orders-service** | Broker console **8161** | HTTP(S) admin | **DENY** |
| **billing-worker** | JMX **1099** | RMI management | **DENY** |
| **Internet** | Any broker protocol/console/JMX | All ports | **DENY** |
| **SRE bastion/VPN** | Console **8161** | HTTPS or secure tunnel | **ALLOW** with identity/RBAC |
| **Approved monitoring agent** | Jolokia/management endpoint | Dedicated HTTPS | **ALLOW** read-only/scoped |
| **SRE via local attach** | Local broker JVM | No remote JMX TCP needed | **PREFER** where applicable |

**Ports 61617/8161/1099 are illustrative numbers.** If your system uses 61616 for Core + TLS, or routes multiple protocols through the same Netty acceptor, adjust matrix values based on **actual configuration** and account inventory.

### 2.1. Why "Private IP" Alone Is Not Enough

A broker listening on **10.40.10.12:61616** does not prevent other hosts in the same VPC/VNet from reaching it. If a security group allows all of **10.0.0.0/8**, a compromised service in an unrelated subnet can probe the broker. Private zones must segment by **workload identity, subnet, namespace, and source security group**, not just "lacks a public IP."

A broker running in Kubernetes behind a **ClusterIP Service** is likewise not inherently isolated: any pod with cluster routing can attempt connections unless **NetworkPolicy/CNI/authorization** actually restricts it.

## 3. Isolating ActiveMQ Classic Protocol Ports

Classic normally configures network listeners in **conf/activemq.xml** under **transportConnectors**. Each connector opens a transport/protocol endpoint; the active list varies by broker instance and version.

Example exposing OpenWire only on an application-network interface:

~~~xml
<!-- Fragment inside <broker> of Classic activemq.xml -->
<transportConnectors>
    <transportConnector
        name="openwire-private"
        uri="tcp://10.40.10.12:61616"/>
</transportConnectors>
~~~

In this example, **10.40.10.12 must be an IP assigned to the host**. Binding to a non-existent IP causes the listener to fail. If the host has separate management and application interfaces, bind OpenWire to the **application interface**, then pair it with firewalls/security groups allowing only approved workloads.

**Binding to 10.40.10.12 does not encrypt traffic.** TCP in this example is plaintext. Across untrusted networks or when traffic-protection policy requires it, use a **TLS connector** configured with proper keystores/truststores, hostname verification, and roles/credentials. Classic typically uses the corresponding SSL transport such as **ssl://...**; do not change only the URI while omitting TLS setup.

### 3.1. Do Not Enable Protocols Just Because Sample Configs Include Them

Other connectors may appear in Classic sample files:

~~~xml
<!-- Illustrates the existence of separate connectors only;
     DO NOT add these lines without corresponding clients. -->
<transportConnector name="stomp" uri="stomp://10.40.10.12:61613"/>
<transportConnector name="mqtt" uri="mqtt://10.40.10.12:1883"/>
~~~

Every additional open port adds an authentication, parser, and resource-limit surface. If applications only use OpenWire, **STOMP/MQTT/WebSocket are unnecessary**. If multiple protocols are needed, apply network policies per **specific client source**, never a wildcard across all workloads.

### 3.2. Broker Protocol Ports and Web Console Are Configured Separately

Editing **transportConnectors** in `activemq.xml` **does not close the Jetty web console**. Likewise, disabling the web console **does not stop JMS listeners**. These are two distinct planes requiring separate management.

A Classic deployment may use **Jetty** configured via **conf/jetty.xml** and related files. Never grep only for **61616** and conclude no management ports remain open.

## 4. Isolating ActiveMQ Artemis Netty Acceptors

Artemis declares protocol endpoints via **acceptors** in **broker.xml**. A single Netty acceptor can serve **one or multiple protocols**; if multiple protocols share one port, a firewall **cannot distinguish** protocols by port number alone.

Example opening **Core protocol** only on a private IP:

~~~xml
<!-- Fragment inside <acceptors> of Artemis broker.xml -->
<acceptors>
    <acceptor name="app-core">tcp://10.40.10.22:61616?protocols=CORE</acceptor>
</acceptors>
~~~

**Deployment notes:**

- **10.40.10.22** must exist in the broker's network namespace.
- **protocols=CORE** restricts protocols handled by the acceptor per corresponding Artemis config.
- If AMQP clients genuinely exist, consider a **dedicated acceptor** for AMQP on a different private port with per-source ACLs; avoid defaulting to multi-protocol on port 61616.
- If TLS is required, configure **sslEnabled**, certificates/truststores, and client policies per Artemis version; never treat private TCP as encrypted.
- Acceptor parameter syntax and protocol support depend on broker/client versions; inspect server logs after restart/reload.

### 4.1. Why Separating Acceptors Helps Segment Access

Compare two designs:

~~~text
Design 1:
  0.0.0.0:61616 -> CORE + AMQP + STOMP + MQTT + OPENWIRE
  -> a single network allowlist must cover all protocols

Design 2:
  private-a:61616 -> CORE, Java workers only
  private-b:5672  -> AMQP, AMQP gateway only
  MQTT/STOMP not configured if unneeded
~~~

Design 2 lets firewalls/security groups attach rules by **port and client group**, though it **does not replace** queue/address role authorization. Even if a client reaches the CORE listener, if its account may only consume one queue, the broker must still enforce that permission.

### 4.2. Is Binding 0.0.0.0 Inside Containers Always Wrong?

No. In Docker/Kubernetes, a broker sometimes needs to bind **0.0.0.0 inside the container/pod** so Services or port mappings can forward connections. Danger arises when simultaneously:

- Publishing host ports to **0.0.0.0 across all node interfaces**;
- Creating a public LoadBalancer/NodePort/Ingress;
- Lacking security groups/NetworkPolicy;
- Binding Console/Jolokia on all interfaces as well.

Distinguish the **bind address inside the container** from the **published address at the host/cloud edge**. Verify both layers instead of blindly applying a "bind everything to 127.0.0.1" rule that breaks legitimate pod-to-pod connectivity.

## 5. Web Console: Separating the Admin Path from the JMS Path

The web console provides observability and sometimes state-mutating broker operations: inspecting queues, messages, connections, producers/consumers, and invoking admin actions via MBeans or APIs. Therefore the console belongs in the **management zone**, never sharing an allowlist with application producers.

### 5.1. ActiveMQ Classic: Checking the Jetty Web Endpoint

Classic commonly hosts its Jetty console on port **8161**, configured in **jetty.xml** or related files. In some distributions, a **WebConsolePort** bean sets host and port:

~~~xml
<!-- Illustrative fragment in Classic conf/jetty.xml;
     verify actual structure for your running version. -->
<bean id="jettyPort"
      class="org.apache.activemq.web.WebConsolePort"
      init-method="start">
    <property name="host" value="127.0.0.1"/>
    <property name="port" value="8161"/>
</bean>
~~~

If your Classic instance uses a different Jetty configuration, edit the **active connector** rather than creating a duplicate bean. After changes, check listening sockets and test from an external host.

**Binding 127.0.0.1** works well when operators connect via **SSH port-forward/bastion** or local access. If the console must serve within a private operations subnet, bind a dedicated management interface and enforce HTTPS + firewalls + identity controls; **no public IP is needed**.

### 5.2. ActiveMQ Artemis: Console Usually Lives in Web Bootstrap

An Artemis instance usually has **etc/bootstrap.xml** declaring the web server/console. Illustrative structure:

~~~xml
<!-- bootstrap.xml fragment; in real deployments preserve
     the <app .../> entries and rest of the instance-generated file. -->
<web bind="http://127.0.0.1:8161" path="web">
    <!-- Preserve existing instance console/branding/plugins apps -->
</web>
~~~

The key setting is the **bind** attribute on the **web endpoint**, **not the CORE acceptor in `broker.xml`**. Never overwrite all of `bootstrap.xml` with this fragment: the current version's console may require pre-declared apps/branding/plugins.

For remote administration, use **TLS on a management network, a hardened reverse proxy, or a controlled tunnel**. If keeping HTTP on loopback with an SSH tunnel, traffic between operator and host is protected by SSH; never expose loopback HTTP through a public reverse proxy.

### 5.3. Console Authentication Is Not Enough to Skip Firewalls

Even when a login page demands username/password:

- Pre-auth endpoints still accept traffic, remaining exposed to DoS and web-stack vulnerabilities.
- Session cookies, CSRF, route misconfigurations, and plugins remain attack surfaces.
- One leaked operator credential should never grant access from anywhere on the Internet.
- **Admin**, **browse/read**, and **monitoring** privileges should be separated per broker capabilities and version.
- Access logs must record who accessed, from where, and what they did, without logging passwords/tokens.

**Never place console/Jolokia behind the same public Ingress used by web applications** simply because the reverse proxy already terminates TLS.

## 6. JMX: Prefer Local by Default; Remote Must Manage RMI Too

JMX exposes read and sometimes administrative actions via MBeans. Certain operations directly impact queues and the broker, so **JMX is not a harmless monitoring endpoint**.

### 6.1. Local JMX vs. Remote JMX

**Local attach/JMX:** tools running on the same host/namespace as the JVM use local JVM attach when permitted. No JMX/RMI endpoint needs to be exposed on the application network.

**Remote JMX:** the JVM opens a remote management agent. You must manage all of the following together:

- Port for the **RMI registry/JMX connector**.
- Port of the **RMI server endpoint** that clients are directed to.
- **Hostname/IP embedded in the RMI stub**, which must be resolvable and routable from management clients.
- TLS, authentication, MBean permissions, firewalls, certificates, and credential storage.

If there is no genuine need for remote JMX, **do not enable remote JMX**. Use a scoped management API or metrics exporter over an isolated channel instead of opening RMI.

### 6.2. Why "Port 1099 Is Open Yet JConsole Still Fails"?

~~~mermaid
sequenceDiagram
    participant J as JConsole / JMX client
    participant R as RMI registry
    participant S as RMI server endpoint
    J->>R: Connect registry port 1099
    R-->>J: Return RMI stub: hostname + server port
    J->>S: Connect per stub
    Note over J,S: If server port is dynamic/blocked or hostname wrong -> fail
~~~

**Allowing only 1099 in the firewall is insufficient** if the server port is different or the stub hostname is unreachable. A properly engineered remote JMX setup **pins the RMI port**, restricts management paths, and enables authentication and TLS.

Example **JVM system properties** to coordinate when remote JMX is approved:

~~~properties
# Template identifying configuration surface, NOT a copy-paste
# production set of JVM flags.
-Dcom.sun.management.jmxremote
-Dcom.sun.management.jmxremote.port=1099
-Dcom.sun.management.jmxremote.rmi.port=1099
-Dcom.sun.management.jmxremote.authenticate=true
-Dcom.sun.management.jmxremote.ssl=true
-Dcom.sun.management.jmxremote.password.file=/etc/mq/jmxremote.password
-Dcom.sun.management.jmxremote.access.file=/etc/mq/jmxremote.access
-Djavax.net.ssl.keyStore=/etc/mq/jmx-server.p12
-Djavax.net.ssl.keyStoreType=PKCS12
-Djava.rmi.server.hostname=10.40.20.10
~~~

**Mandatory before enabling:** strict ownership and permissions on password/access files, keystore with valid certificate/private key and secure keystore password delivery, client CA trust, RMI hostname matching the management interface, and firewall rules permitting only SRE sources. Never place passwords in documentation, process command lines, source control, or URLs.

If using the **same port for registry and RMI server**, verify exact behavior on your deployed JDK/JVM. If using two ports, open **both**, and **only from the management subnet**. Firewalls do not replace TLS/authentication.

### 6.3. Risk of Opening Remote JMX on All Interfaces

**`java.rmi.server.hostname`** sets the address advertised in the RMI stub; it **does not automatically restrict the server socket bind to that interface**. Inspect active listeners with OS tools, verify firewall policies, and test from forbidden sources. A connection might fail at authentication while the port remains exposed to an unintended network.

For containerized/pod brokers, if remote JMX is required, you must also account for **pod IP/host IP, NAT, Kubernetes Services, and RMI stub routing**. Because of this complexity, Kubernetes environments should generally prefer a **least-privilege metrics agent/exporter** or management tunnel over exposing remote JMX broadly.

### 6.4. JMX and Broker Authorization Are Two Separate Layers

A JMS account allowed to send messages to a queue is not automatically permitted to invoke **MBean administrative operations**. Verify **JMX/Jolokia authorization** and broker management mechanisms. In Artemis, management can also be accessed via **management messages/addresses** over the broker protocol if the user holds the corresponding permission: **closing web/JMX does not substitute for securing the management API over JMS ports**.

## 7. Jolokia: REST Management Often Sharing the Web Port

Jolokia exposes JMX capabilities over HTTP(S), commonly under a path of the web console/Hawtio. It can let clients read attributes and invoke operations depending on security policy, version, and application permissions.

**Two statements must never be conflated:**

- "Remote JMX/RMI is closed" **does not mean Jolokia is closed**.
- "Jolokia lives under `/console` or `/api`" **does not mean the endpoint is read-only**.

### 7.1. Locating the Actual Deployed Endpoint

| Product/Deployment Type | Where Jolokia Typically Lives | What to Verify |
|---|---|---|
| **Classic web console/Jetty** | HTTP(S) endpoint under the web app, commonly **/api/jolokia/** | Exact version URL path/context, auth, and Jetty bind |
| **Artemis Console/Hawtio** | Jolokia endpoint sharing the console web server; path varies by release | Specific path, app deployment, realm/RBAC |
| **Standalone Jolokia agent** | May open a separate HTTP(S) listener | Port, bind, policy, auth/TLS, and owner |

**Never hardcode a Jolokia URL from an old guide** and open ports just to "make the request work." First inspect the current web application configuration and check listeners/routes **in an authorized environment**.

### 7.2. Isolation at Two Layers: Network and API Permissions

**Network layer:** permit only authorized SRE/monitoring sources to the web endpoint. When console and Jolokia share a port, **an L4 firewall cannot open Jolokia for monitoring while blocking the console by path**. To separate permissions by HTTP path, use a reverse proxy/gateway with authentication, authorization, and exact allowlists; proxy configuration risks must be tested.

**Application layer:** enable and verify:

- Authentication/role-based authorization on console/Jolokia per version.
- Policies/restrictors for allowed MBeans, operations, and attributes.
- Read-only monitoring identities separated from operator/admin identities.
- Strict CORS/Origin controls; never use unconditional **`allow-origin *`**.
- CSRF/session protection when browser UIs are involved, with proper cookie/security headers.
- HTTP request size/rate limits and access logs; never dump credentials or sensitive message payloads to logs.

**Data exposed via MBeans can be sensitive**: destination names, broker addresses, connection metadata, and some message contents. Never treat "read attributes only" as needing no authorization.

### 7.3. Controlled Jolokia Functional Testing

From an authorized management host:

~~~bash
# Example probe against a Classic path verified in deployment.
# Inspects HTTP status/headers only; sends no state-changing operation.
curl --silent --show-error --include \
  --max-time 3 "https://mq-admin.example.internal/api/jolokia/"

# For Artemis, use the actual URL path from current console config.
# If bound to loopback via SSH port-forward, access local 127.0.0.1.
~~~

Depending on policy, an **unauthenticated** request should return **401/403**, redirect to login, or be blocked by the reverse proxy; **never treat a 200 response containing admin data as a passing security check**. To prove a monitoring role is truly read-only, use a narrow test account and invoke a prepared **non-destructive** operation in a sandbox—never run queue purge/move on production.

**Important:** **`mq-admin.example.internal`** is a simulated name, not a real target to call. Never run probes against infrastructure you do not own or manage.

## 8. Docker/Compose: Host Bind Differs from Container Bind

A common mistake: the broker inside a container listens on **0.0.0.0:61616**, and Docker publishes **61616:61616** across all host interfaces—or publishes **8161:8161** for the console too.

### 8.1. Safe Port Mapping for Local Labs

~~~yaml
services:
  artemis:
    image: "your-approved-artemis-image:version"
    # Environment variables/volumes depend on your organization's image.
    ports:
      - "127.0.0.1:61616:61616"
      - "127.0.0.1:8161:8161"
    networks:
      - messaging-private

networks:
  messaging-private:
    driver: bridge
~~~

**This is a mapping example only**, not a full Compose file for launching an arbitrary image. It publishes both ports on the **host loopback** rather than all interfaces. For port mapping to work, the service inside the container must bind to an interface reachable from the Docker bridge, typically **0.0.0.0 inside the container**. If the broker binds only **127.0.0.1 inside the container**, host port publishing may not reach it.

**Do not conclude the console is fully protected because of this.** Containers on the same network can still reach internal ports; bridge networks and Docker host access must be controlled. Loopback host mapping also does not stop processes **on the host itself** from connecting, and host networking modes have different semantics.

### 8.2. Multi-Container Deployments on a Shared Network

If a Java service container needs Artemis, Compose can use service name **artemis:61616** on the private network **without publishing 61616 to the host**. For the console, prefer not publishing it at all, or publishing only on host loopback when operationally required. Never add **`privileged`**, **`network_mode: host`**, or wildcard port mappings to fix an uninvestigated DNS/connection issue.

## 9. Kubernetes: Internal Services and NetworkPolicy Allowlists

**Service type ClusterIP** only means no public LoadBalancer/NodePort is created by default. It does not stop other pods in the cluster from calling the broker Service/pod IP. **NetworkPolicy** filters pod traffic and only takes effect when **supported and enforced by the CNI/network implementation**.

### 9.1. Exposing Only Protocol Ports via ClusterIP

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: artemis-orders
  namespace: messaging
spec:
  type: ClusterIP
  selector:
    app: artemis-orders
  ports:
    - name: core
      protocol: TCP
      port: 61616
      targetPort: 61616
~~~

This Service **does not expose the web console/JMX** via Service ports. However, the pod may still listen on other ports; NetworkPolicy/host firewalls and direct pod-network checks are required. Omitting 8161 from the Service **is not enough** to prove 8161 cannot be reached via pod IP.

### 9.2. Policy Allowing Only Orders Workers to Core Port

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-broker-ingress
  namespace: messaging
spec:
  podSelector:
    matchLabels:
      app: artemis-orders
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: app-workloads
          podSelector:
            matchLabels:
              app: orders-worker
      ports:
        - protocol: TCP
          port: 61616
~~~

**Semantics explained:**

- Policy selects **pods `app=artemis-orders`** in namespace **messaging**.
- Only traffic to **TCP 61616** from pods **`app=orders-worker`** in namespace **app-workloads** is permitted by this policy.
- **`namespaceSelector` and `podSelector` inside the same `from` item** form an **AND**: both namespace and pod labels must match.
- Other ingress to the broker pod is denied **unless another policy allows it**. NetworkPolicies have **additive allow semantics**; another policy might open 8161, so inspect **all effective policies**.
- The policy above restricts only **Ingress** to the broker pod. It **does not govern egress** from the broker or app pods; write corresponding egress policies if outbound isolation is required.
- Kubernetes NetworkPolicy is not JMS authentication/authorization; broker usernames/permissions must still be configured.

If using custom namespace labels instead of the standard **`kubernetes.io/metadata.name`**, verify the namespace actually carries that label. Also verify the CNI enforces NetworkPolicy so you do not apply YAML successfully while traffic remains unfiltered.

### 9.3. How Should Console/Jolokia Be Accessed in Kubernetes?

Prefer an admin path governed by **RBAC, Kubernetes API audit, VPN/bastion, or private ingress**. For example, with granted port-forward permissions:

~~~bash
# Run on an admin workstation with kubectl and appropriate RBAC rights.
kubectl -n messaging port-forward pod/artemis-orders-0 8161:8161
~~~

The operator then opens **`http://127.0.0.1:8161/`** or the appropriate console path locally, provided the broker web server in the pod listens on that port. **Port-forwarding via the Kubernetes API does not replace console authentication.** **`pods/portforward`** permissions can open an administrative path even without an exposed Service, so they must be restricted and audited.

In many environments, **pod names are dynamic** or pods are not ready; substitute the actual pod name. Never turn on a public Ingress simply because port-forward permissions haven't been granted yet.

## 10. Verifying Networks Beyond Configuration Files

After changing bindings, firewalls, or NetworkPolicies, always verify from **three vantage points**: on the broker, from an allowed application, and from a forbidden host/pod.

### 10.1. Inspecting Listening Sockets on the Broker Host (Linux)

~~~bash
# On the broker host/namespace, list active listeners.
ss -lntp

# Filter specific example ports as needed:
ss -lntp | grep -E '61616|61617|8161|1099'
~~~

Read the **local address** of each listener:

~~~text
127.0.0.1:8161     -> loopback only in that network namespace
10.40.10.22:61616  -> selected private interface
0.0.0.0:61616      -> all IPv4 interfaces in that namespace
[::]:8161          -> IPv6 wildcard (dual-stack semantics depend on OS)
~~~

Check **both IPv4 and IPv6**. Closing an IPv4 listener while leaving the service listening on **`[::]`** can still leave unintended access open. On Windows, use **`Get-NetTCPConnection`** or equivalent tools following the same principle of checking local address + owning process.

### 10.2. Testing Connectivity from an Allowed Source

From an allowlisted application pod:

~~~bash
# Simple TCP probe; does not prove JMS auth.
nc -vz -w 3 artemis-orders.messaging.svc.cluster.local 61616
~~~

After the TCP probe, use an **actual Java/JMS client** with proper TLS/auth to run a **send/receive on a test queue**, with timeouts and no business side effects. An "open" TCP port does not prove Core/OpenWire/AMQP authentication, authorization, or TLS handshakes work.

### 10.3. Testing from a Forbidden Source

From a pod lacking the **`orders-worker`** label, or an unauthorized ops host:

~~~bash
nc -vz -w 3 artemis-orders.messaging.svc.cluster.local 61616
nc -vz -w 3 artemis-orders.messaging.svc.cluster.local 8161
~~~

**Expectation:** connections are blocked/refused/timed out per policy and network stack. If TCP 8161 opens, investigate **other NetworkPolicies, direct pod IP paths, `hostNetwork`, Services/Ingress/LBs, sidecars, IPv6, and firewalls**. An **HTTP 401 Unauthorized** response proves authentication works, **not** network isolation: the web port is still reachable from a source that should be blocked.

**Never run these probes against systems you do not administer.** In production, coordinate timing and scope because firewall logs/IDS may record probes.

### 10.4. Testing from the Management Zone

From an authorized SRE bastion, verify console/Jolokia over the proper TLS/tunnel and identity; test a bounded **read-only operation**. If remote JMX is genuinely enabled, verify:

- Registry port opens only to approved sources.
- RMI server port is pinned and reachable from the management zone.
- Hostname in the stub is resolvable.
- TLS and authentication work with valid credentials.
- An unauthorized source **cannot** reach registry/RMI ports.
- A monitoring-only account lacks permission to alter/delete messages.

Never use queue purge/remove operations as a production authorization test.

## 11. Bypass Paths Commonly Overlooked

### 11.1. Web Console Closed, Yet Jolokia Remains Reachable

A separate Jolokia agent or another reverse proxy route may exist. Inspect **every HTTP listener** on the JVM/web container, not just the HTML UI. Conversely, blocking only `/console` while leaving `/api/jolokia` open can still allow remote MBean invocation.

### 11.2. Remote JMX Closed, Yet Core Management Remains Over-Permitted

Artemis supports management over authorized broker channels. If a producer account holds overly broad roles, it can access management functions even without a JMX port. Network segmentation cannot replace **broker security settings and management authorization**.

### 11.3. Restricting Only Public IPs While Forgetting Internal Lateral Movement

A compromised container workload can probe the broker on the private network if allowlists are too wide. Enforce **workload identity and least-privilege destinations**; monitor unusual connection sources, connection spikes, and unexpected management queries.

### 11.4. Reverse Proxy/WebSockets Opening Uninventoried Paths

WebSocket messaging via a WSS proxy is a **protocol endpoint**, not the console. Manage allowed domains/origins, TLS, authentication, rate limits, and protocol Upgrade handling; never place console/Jolokia under the same proxy location just for "config convenience."

### 11.5. Opening the JMX Registry While Forgetting the RMI Stub

Symptom: client connects to port 1099 yet JConsole times out. Inspect **`rmi.port`, hostname, NAT/TLS, and firewall rules for the server endpoint**; never disable authentication or SSL to fix routing errors.

### 11.6. Broker Configured to Bind Localhost While Host Port Is Exposed Elsewhere

Typical cases: a reverse proxy exposes the endpoint to the Internet; a service mesh gateway routes to the web port; `kubectl port-forward` has broad RBAC; or a container binds wildcard internally while Docker publishes wildcard on the host. Tests must trace **source to target end-to-end**, not just read one `broker.xml` file.

## 12. Runbook for Changing Ports and Access Rules

Network changes can break producers/consumers or expose the admin plane. Recommended sequence:

1. **Inventory current state:** broker identity, version, listener addresses, protocols, container ports, host ports, Services/Ingress/LBs, JMX flags, console/Jolokia paths, security groups.
2. **Classify required access sources:** producers/consumers, inter-broker connectors, metrics agents, SRE, and automation. Every source needs an owner and business justification.
3. **Build explicit allowlists:** source identity/subnet, target IP/service, port, TLS mode, authentication, and expiration date for temporary access.
4. **Update broker config:** enable only required listeners/protocols; separate management web/JMX from application networks.
5. **Update security groups/firewalls/NetworkPolicy:** deny admin ports from apps/public and allow exact protocols from exact workloads.
6. **Verify TLS, credentials, and authorization:** a successful TCP connection does not equate to valid access.
7. **Canary:** verify a test producer/consumer, an SRE operator, and a forbidden source; review audit/firewall logs.
8. **Monitor rollout:** connection errors, auth failures, TLS failures, queue lag, reconnect storms, DLQs, and per-broker health.
9. **Planned rollback:** restore essential application access **without exposing 8161/JMX publicly** as an emergency shortcut.
10. **Record final state:** listener inventory, effective policies, positive/negative test results, owners, and access review schedule.

### 12.1. Acceptance Table

| Test | Source | Target | Expected |
|---|---|---|---|
| **T1** | Orders app with right identity | Orders Core port | TCP + TLS/JMS auth + queue operation succeed |
| **T2** | Non-allowlisted app | Orders Core port | **Network DENY** |
| **T3** | Orders app | Console/Jolokia | **Network DENY** |
| **T4** | Internet/guest zone | Console/JMX/Jolokia | **Network DENY** |
| **T5** | SRE from bastion/VPN | Console via tunnel/HTTPS | Valid auth and operator permissions |
| **T6** | Monitoring principal | Jolokia/MBean read-only | Granted metrics readable; mutations denied |
| **T7** | Unauthorized host | RMI registry + server port | **Network DENY** |
| **T8** | Broker after restart | Socket/Ingress/NetPolicy inventory | No unexpected listeners/routes |
| **T9** | App during transient JMS path loss | Broker protocol | Bounded timeout/retry, no infinite stall |
| **T10** | Operator via K8s API | RBAC-gated port-forward | Only authorized users can open admin tunnels |

A test showing only **HTTP 401 from the Internet** on the console **fails T4**: Internet traffic still reached the web stack. Governance requires **blocking at the network layer first**, then enforcing auth/TLS as the next defense layer.

## 13. Applied Labs

### Lab A — Distinguishing Four Surfaces on One Broker

Prepare a Classic or Artemis sandbox. List all listening ports using OS tools, and match them to transport connectors/acceptors, web bootstrap/Jetty, JVM JMX flags, and Jolokia deployment. Label each port **DATA**, **WEB MANAGEMENT**, **JMX**, or **OTHER**.

**Pass:** do not confuse 8161 with a JMS connector, do not miss the RMI server endpoint, and do not assume Jolokia always has its own port.

### Lab B — Blocking the Console from the Application Subnet

Allow a JMS client to connect cleanly to Core/OpenWire while blocking **8161** from the same source. Inspect network firewall logs and test from the SRE management zone over the approved path.

**Pass:** messaging continues working; application clients cannot reach console/Jolokia even if they know the URL.

### Lab C — Classic Transport Binding

In a multi-interface lab, configure Classic `transportConnector` to listen only on the private app interface and verify with **`ss -lntp`**, a positive JMS client test, and a negative probe from another interface. Remember Jetty console is a separate listener.

**Pass:** service listens only on the intended interface; console does not automatically open alongside `transportConnector`.

### Lab D — Artemis Core Acceptor and Protocol Whitelist

Configure a Core-only Artemis acceptor in `broker.xml`, set up a Java JMS Core client, and test. Using an unauthorized AMQP test client against that endpoint, verify the broker does not accept that protocol as a valid connection. Do not treat a TCP probe as proof that a protocol is allowed.

**Pass:** protocol whitelist is verified with an actual application client, not just port checks.

### Lab E — Kubernetes Default-Deny for Broker Pods

Apply the NetworkPolicy from Section 9 in a sandbox namespace with an enforcing CNI. Test from an **`orders-worker`**-labeled pod and a non-allowlisted pod. Then verify whether any other policy inadvertently permits **8161**.

**Pass:** only the intended source reaches TCP 61616; other sources are blocked; effective policies are documented.

### Lab F — JMX over RMI and Wrong Hostname

In an isolated lab, configure remote JMX with TLS/auth and explicit ports. Intentionally set **`java.rmi.server.hostname`** to an unreachable address and observe the client reaching the registry yet failing on the stub connection. Fix the hostname and pin the RMI port while keeping firewalls restricted to management sources.

**Pass:** explains both JMX/RMI hops and never disables security just to make a connection succeed.

### Lab G — Jolokia Read-Only Identity

On a sandbox console with verified URL, create a read-only principal with an appropriate MBean policy; test reading a harmless attribute and verify a mutating operation is denied without touching real data. Verify unauthorized clients from the application subnet are blocked at the network layer.

**Pass:** two independent defense layers exist: **network allowlist** and **read-only authorization**.

## 14. Security Review Checklist

- [ ] Inventoried all actual **protocol listeners, web consoles, Jolokia agents, and remote JMX/RMI ports**.
- [ ] Enabled only protocols with real clients; avoided overly broad multi-protocol acceptors/connectors.
- [ ] Zero console/Jolokia/remote JMX endpoints exposed to the public Internet.
- [ ] Application sources reach only required **messaging ports**, with no network path to the management plane.
- [ ] Classic web console checked in **Jetty config**, not confused with `activemq.xml` `transportConnector`.
- [ ] Artemis web console checked in **`bootstrap.xml`**, not confused with `broker.xml` Netty acceptors.
- [ ] Where remote JMX exists, verified **registry port, RMI server port, stub hostname, TLS, and authentication**.
- [ ] Checked Jolokia whether sharing the console HTTP listener or running as a standalone agent; path/policy verified.
- [ ] Never relied on HTTP 401 as proof of network isolation; never used wildcard CORS.
- [ ] Broker JMS/management roles authorized separately; private IPs do not replace authentication and authorization.
- [ ] In Docker, verified **container bind address** separately from **host published interface**.
- [ ] In Kubernetes, Services are ClusterIP and NetworkPolicies are enforced by the CNI, accounting for additive allow policies.
- [ ] Checked IPv4/IPv6, reverse proxies, `hostNetwork`, NodePort/LoadBalancer, and port-forward RBAC.
- [ ] Protected secrets, truststores, keystores, and management access logs; never logged credentials.
- [ ] Tested positive paths from allowed workloads, negative paths from forbidden sources, and management paths from bastions.
- [ ] Assigned owners, audit trails, allowlist review schedules, and rollback plans that never expose admin surfaces publicly.

**Conclusion:** Securing ActiveMQ Classic and Artemis does not stop at a JMS username. **Protocol ports** must accept only authorized applications, **console and Jolokia** belong in a dedicated web management zone, and **remote JMX** (if enabled) must govern registry, RMI endpoint, and identity together. Combine **listener binding, firewalls/security groups, Kubernetes NetworkPolicy, TLS, and broker authorization**, then verify real connectivity from both **authorized and forbidden sources**. That minimizes management-plane exposure while keeping producers and consumers operating reliably.
