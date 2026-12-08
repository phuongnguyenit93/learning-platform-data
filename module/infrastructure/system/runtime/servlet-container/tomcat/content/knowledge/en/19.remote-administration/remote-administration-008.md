# Securing Remote JMX with Authentication, Encryption, and Network Restrictions

Apache Tomcat runs inside a Java process, allowing operators to observe extensive Tomcat and JVM state via **Java Management Extensions (JMX)**: HTTP connection counts, request counts, thread pools, sessions, datasources, heap, garbage collection, and application-registered MBeans. JMX is useful for remote monitoring and troubleshooting, yet it also opens a **sensitive administrative surface**. A sufficiently privileged JMX connection can read internal properties, alter configuration through writable MBeans, invoke operations, or affect process behavior.

This lesson aims to secure **remote JMX** through three mutually irreplaceable layers: **authentication and authorization**, **transport encryption**, and **network restrictions**. Enabling JMX just to connect from JConsole and leaving the management port publicly reachable is a severe security mistake.

This lesson belongs to the **Remote Administration** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, framed in production Tomcat operations: behind reverse proxies, across multiple instances, with configs under `CATALINA_BASE`, and monitoring systems collecting metrics without implicitly holding full server control. Configurations below are illustrative examples and must be verified against **the running JDK/JVM vendor, Tomcat version, platform, and network topology**.

## 1. What Is JMX and Why Is It Sensitive?

JMX defines a management model built around **MBeans (Managed Beans)**. MBeans expose readable attributes, writable attributes, operations, and notifications. Tomcat publishes MBeans for components such as Connector, ThreadPool, GlobalRequestProcessor, Context, Manager, and DataSource; the JVM also exposes MBeans for memory, garbage collection, threads, and the operating system.

Capabilities you may encounter:

- Reading request counts, errors, bytes processed, and processing times.
- Inspecting thread pools, heap, GC, class loading, and sessions.
- Viewing certain Tomcat configurations and states.
- Invoking operations or writing attributes if exposed by an MBean and permitted to the principal.
- Reading application/framework MBeans, which may contain internal data or expose business operations.

**Not every MBean is read-only.** Specifically, an account with JMX `readwrite` access can exert far greater impact than viewing a dashboard. Even a `readonly` account can read sensitive data if an MBean exposes improper attributes. Therefore, JMX must be treated as a dedicated **management plane**, never a public customer-facing API.

### Local JMX vs. Remote JMX

The JDK typically provides local management mechanisms for tools running on the same host with matching OS privileges. The remote management agent is configured separately so tools on other machines can connect over the network.

Do not conflate these mechanisms:

| Mechanism | Typical Connection | Access Control |
|---|---|---|
| Local JMX via attach/local transport | Admin tool on the same host | OS permissions and JVM attach capability |
| Remote JMX via JDK RMI | JConsole, VisualVM, or monitoring agent to JMX/RMI ports | JMX authentication, access file, TLS, firewall |
| Tomcat Manager JMX Proxy Servlet | HTTP(S) endpoint in Manager app, if installed/enabled | Tomcat Manager roles, HTTPS, network, and app policies |
| Java Flight Recorder or other diagnostics | JDK tooling, files, or agents | Tool-specific mechanisms and permissions |

This lesson focuses primarily on the **JVM's remote JMX/RMI management agent**. Tomcat Manager JMX Proxy Servlet is a **different** management surface that is not automatically secured merely by protecting RMI ports.

## 2. Remote JMX Architecture Using RMI

The JDK's default remote JMX relies on **Java RMI**. Clients do not necessarily conduct all communication over the single port an operator assumes is "the JMX port."

~~~mermaid
sequenceDiagram
    participant C as JConsole / Monitoring client
    participant FW as Firewall / Network ACL
    participant R as RMI Registry :9010
    participant S as JMX RMI Server :9011
    C->>FW: Connect host:9010
    FW->>R: Look up name jmxrmi
    R-->>C: Stub containing server's RMI endpoint
    C->>FW: Connect to endpoint in stub
    FW->>S: Admin traffic over TLS/RMI
    S-->>C: MBean data / operation result
~~~

In this illustrative example, the registry uses port 9010 and the RMI connector uses port 9011. By default, when only the registry port is configured, the backend RMI endpoint **may pick a dynamic port**, breaking connections after lookup succeeds and complicating firewall rules.

Common JDK management agent properties:

| JVM Property | Purpose |
|---|---|
| `com.sun.management.jmxremote` | Enables the JDK management mechanism per configuration context |
| `com.sun.management.jmxremote.port` | Remote JMX/RMI registry port |
| `com.sun.management.jmxremote.rmi.port` | Pins the RMI connector server port, avoiding random ports |
| `java.rmi.server.hostname` | Hostname/IP advertised inside the RMI stub to clients |
| `com.sun.management.jmxremote.authenticate` | Enables JMX authentication requirement |
| `com.sun.management.jmxremote.password.file` | File containing credentials per JDK password-file model |
| `com.sun.management.jmxremote.access.file` | File specifying read/write permissions per role |
| `com.sun.management.jmxremote.ssl` | Enables TLS for remote JMX connections per JDK support |
| `com.sun.management.jmxremote.ssl.need.client.auth` | Requires client certificates when using mTLS-capable TLS |
| `com.sun.management.jmxremote.registry.ssl` | Protects the RMI registry itself with TLS where supported by JDK/client |

These are **JVM management agent** properties, not HTTP/AJP Connector attributes in Tomcat's `server.xml`. Exact values, defaults, and behaviors must be verified against the running JDK documentation.

### Pinned Ports and the RMI Stub

Two common operational failures:

1. The firewall allows only 9010, so clients find the registry yet fail connecting to the RMI server on another port.
2. The registry returns a stub containing a hostname/IP the client cannot route or resolve—such as an internal container hostname, post-NAT IP, or the server's localhost.

The fix is pinning the RMI port, advertising an address routable along the client's path, and testing across the real network/tunnel. **Never open all firewall ports** just because JMX fails.

With NAT, Kubernetes, SSH tunnels, or load balancers, ensure the stub's advertised address remains valid for clients. A successful TCP connect to 9010 **does not prove remote JMX works**.

## 3. Remote JMX Risk Model

| Risk | Cause | Impact |
|---|---|---|
| JMX port exposed to Internet | Bound to all interfaces, broad security group | Port scanning, service enumeration, auth brute-forcing |
| Authentication disabled | `authenticate=false` | Any network-reachable client accesses MBeans without proving identity |
| Unencrypted transport | `ssl=false` on untrusted networks | Credentials and management traffic exposed to eavesdropping/tampering |
| Weak password or leaked file | Misconfigured file ACLs, committed secrets | Takeover of monitoring/admin accounts |
| Over-broad `readwrite` rights | Monitoring account holds MBean mutation rights | Unintended operational changes or abuse |
| Incomplete registry/RMI port config | Dynamic RMI port, bad stub host | Temptation to open firewalls broadly or flaky connections |
| Unverified certificates | Client skips trust/hostname checks | Risk of connecting to spoofed endpoints |
| Port collision across Tomcat instances | Multiple JVMs on one host share ports | Startup failures or monitoring the wrong JVM |
| MBean leaks sensitive data | Application registers sensitive MBeans | Secret/config leakage even via `readonly` accounts |
| Uncontrolled HTTP JMX Proxy | Manager holds strong roles, exposed publicly | Management plane attacks over HTTP |

**Three independent defense layers**:

- *Authentication/authorization:* who is permitted to read or manipulate MBeans?
- *Encryption/identity:* is traffic protected in transit and does the client verify the server?
- *Network isolation:* which hosts/accounts/networks can open connections to the endpoint?

Missing any layer substantially increases risk. Firewalls do not replace passwords; TLS does not prove write authorization; authentication does not stop sniffing over unencrypted links.

## 4. Principles for Choosing Safe Access Patterns

Before enabling remote JMX, confirm whether the system genuinely needs **external MBean access** or only metrics. For routine monitoring, a controlled local exporter/agent pushing metrics over a secure channel reduces how many clients need direct JMX access.

Implementation options:

1. **Prefer private management networks:** allow JMX only from approved collectors/bastions, never public.
2. **Enable JMX authentication and restrict roles:** monitoring accounts hold `readonly` only; `readwrite` is separate and approval-gated.
3. **Enable TLS for JMX/RMI:** provision certificates, keystores/truststores, and hostname/chain checks; if the registry is unencrypted, evaluate risk and protect the registry path.
4. **Pin all required ports:** configure both registry and RMI server ports for minimal firewall rules.
5. **Apply bidirectional firewalls/ACLs:** allow only required management sources per destination/port and environment.
6. **For ad hoc access:** use VPN, bastion, or appropriate SSH tunnels while still accounting for RMI stub endpoints.
7. **Monitor and audit:** track who connects, from where, failed logins, or anomalous invocations; avoid logging secrets.

Do not place JMX behind a Kubernetes HTTP Ingress or ordinary HTTP reverse proxy simply because it uses TCP: JMX/RMI **is not HTTP** and uses its own registry/stub mechanics.

## 5. Enabling Remote JMX in Tomcat: Illustrative Configuration

When Tomcat runs via `catalina.sh` on Linux, JVM options typically belong in **`CATALINA_OPTS`** inside the specific `CATALINA_BASE`'s `setenv.sh`. Never dump every flag into `JAVA_OPTS` indiscriminately: `JAVA_OPTS` also applies to stop commands and helper tools, which can accidentally open management ports or cause port conflicts between JVMs. Under systemd, Windows Services, or containers, configuration placement depends on the service wrapper or entrypoint.

Example allowing an instance to listen on an **internal management network**; addresses, ports, and paths are placeholders:

~~~bash
# CATALINA_BASE/bin/setenv.sh, dedicated to this Tomcat process
# Requires preparing valid TLS keystores and auth files beforehand.
CATALINA_OPTS="$CATALINA_OPTS \
  -Dcom.sun.management.jmxremote \
  -Dcom.sun.management.jmxremote.port=9010 \
  -Dcom.sun.management.jmxremote.rmi.port=9011 \
  -Dcom.sun.management.jmxremote.authenticate=true \
  -Dcom.sun.management.jmxremote.password.file=/etc/tomcat/jmx/jmxremote.password \
  -Dcom.sun.management.jmxremote.access.file=/etc/tomcat/jmx/jmxremote.access \
  -Dcom.sun.management.jmxremote.ssl=true \
  -Djavax.net.ssl.keyStore=/etc/tomcat/jmx/server.p12 \
  -Djavax.net.ssl.keyStoreType=PKCS12 \
  -Djava.rmi.server.hostname=jmx-tomcat-01.mgmt.example"
export CATALINA_OPTS
~~~

**This is not a standalone runnable configuration.** Operators must also provision a valid server certificate and private key inside the keystore, supply the **keystore password** through a secret mechanism supported by the JDK/vendor and startup tooling, prepare account/ACL files, and enforce firewalls. Never place keystore passwords directly into examples, command lines, tickets, Git, or world-readable files. If the keystore fails to load or the certificate is invalid, JMX may fail to initialize or clients will fail TLS handshakes.

To **restrict the JVM bind address**, some JDK versions support `com.sun.management.jmxremote.host`; verify which endpoints it governs and vendor support. **`java.rmi.server.hostname` sets only the address advertised in the RMI stub, not a firewall or guarantee that the socket binds solely to that interface.** Always maintain network policies/firewalls and verify actual sockets on the host.

### Avoiding Instance and Port Mix-Ups

When a host runs multiple Tomcat instances:

- Each JVM needs its own registry/RMI port pair if sharing a network namespace.
- Edit the exact instance's `CATALINA_BASE`, not the shared `CATALINA_HOME`.
- MBeans from each instance must map to the right instance in dashboards.
- Inspect exit/startup logs if processes fail to boot due to port collisions or bad credential file permissions.

JMX activates at JVM startup via the management agent; editing `setenv.sh` and reloading a web application **does not reload** agent options. JVM flag changes normally require restarting the instance safely and re-verifying sockets/TLS.

## 6. Authentication: Password File and Access File

The JDK management agent supports **file-based authentication** using two separate files:

1. A password file mapping role names to passwords, e.g., `monitorRole` and `controlRole`.
2. An access file specifying `readonly` or `readwrite` for each role.

**Illustrative contents—never use these placeholders as passwords:**

~~~text
# /etc/tomcat/jmx/jmxremote.password
monitorRole <secret-generated-in-secret-manager>
controlRole <different-strong-secret>
~~~

~~~text
# /etc/tomcat/jmx/jmxremote.access
monitorRole readonly
controlRole readwrite
~~~

Replace placeholders with secrets provisioned via a secure process. Never commit password files to Git, share them in chat/tickets, bundle them in WARs, or copy real values out of production.

Authorization rules:

- Routine monitoring accounts need **`readonly`** only.
- `readwrite` accounts belong strictly to humans or tools genuinely invoking state-changing operations.
- Separate accounts across monitoring systems when independent traceability and rotation are needed.
- Never share JMX credentials with application logins or Tomcat Manager accounts.
- Audit sensitive MBeans; `readonly` does not guarantee every attribute is secret-free.

### Filesystem Permissions Are Part of Authentication

The JDK management agent enforces strict permissions on the password file: on many JDK/Unix setups, the agent refuses to start if group/others can read it. The JVM runtime user must be able to read it, while unrelated users must not.

Example on Linux where Tomcat runs under OS account `tomcat`:

~~~bash
# Run by an authorized administrator after files are safely created.
chown tomcat:tomcat /etc/tomcat/jmx/jmxremote.password
chmod 600 /etc/tomcat/jmx/jmxremote.password

chown tomcat:tomcat /etc/tomcat/jmx/jmxremote.access
chmod 600 /etc/tomcat/jmx/jmxremote.access

chmod 700 /etc/tomcat/jmx
~~~

Adapt paths, owner, and group to your environment. If the directory also holds keystores, ensure the Tomcat account can read the server key while other accounts cannot. On Windows, apply NTFS ACLs per JDK/vendor policy instead of `chmod`.

An audit question to answer: **who can read the JMX password file and server TLS private key?** If multiple users have shell access on the host, restricting ports to the management network alone will not prevent secrets from leaking off the filesystem.

### When Using Non-File Authentication

JMX connectors support extensibility via authenticators, JAAS, or vendor integrations depending on the JVM/agent. When using external providers, verify how principals map to MBean privileges, rotation, account locking, and auditing. Never simply drop a JAAS name into config assuming file-based access semantics remain unchanged once the auth mechanism changes.

## 7. Encryption: TLS, Truststores, and Certificates

TLS protects the **confidentiality and integrity** of management traffic over the network while letting clients verify they reached the intended server. Enabling SSL/TLS on a regular HTTP reverse proxy **does not encrypt remote JMX/RMI** because it uses a different protocol.

In the JDK management agent, `com.sun.management.jmxremote.ssl=true` enforces TLS on the configured remote JMX connection. Proper operation requires:

- **Server keystore** containing the management endpoint's private key and certificate.
- **Certificate SAN/hostname** matching the endpoint clients connect to, backed by a trusted chain.
- **Client truststore** or CA trust source recognized by clients.
- **Keystore password/secret** managed via the environment's secure provisioning tooling.
- **Protocols and cipher suites** excluding weak versions per JDK and organizational policy.
- **Expiration monitoring and rotation** before certificates lapse.

To enforce **mutual TLS (mTLS)**, configure the agent to require client certificates alongside a server truststore verifying client CAs/certs. Commonly used properties:

~~~text
com.sun.management.jmxremote.ssl=true
com.sun.management.jmxremote.ssl.need.client.auth=true
~~~

Requiring client certificates **does not automatically replace** username/password authentication and the JMX access file. Clarify the identity model: mTLS provides transport-level client verification, while MBean read/write rights follow the agent's JMX authorization configuration. Do not disable `authenticate=true` solely because mTLS is enabled without an audited replacement authorization model.

### Is the RMI Registry Encrypted?

This detail is often overlooked: JMX RMI involves both **registry lookup** and **connecting to the RMI server**. Enabling TLS on the JMX connector does not automatically encrypt registry lookups unless configured explicitly.

Some JDKs support:

~~~text
com.sun.management.jmxremote.registry.ssl=true
~~~

This option requires clients to support TLS connections to the RMI registry; JConsole/VisualVM and JDK versions may need extra flags or compatible client socket factories. **Never flip one property and assume the entire connection path is encrypted without real testing.** If the environment lacks registry TLS support, confine the registry port to a private network and/or wrap the entire path inside an encrypted VPN/SSH tunnel while assessing risk per security policy.

### Never Disable Certificate Verification to Fix Connection Errors

Errors like `certificate_unknown`, `PKIX path building failed`, hostname mismatches, or handshake failures usually stem from CA, SAN, truststore, or TLS policy issues. Fix the trust chain, hostname, or issued certificate—never deploy trust-all mechanisms as a permanent workaround.

If a monitoring agent configures its own truststore, verify both **the client process's truststore** and **the Tomcat JVM's keystore**: both sides play distinct roles. Under mTLS, each side may need its own key material and trust in the peer's CA.

## 8. Network Restrictions: Open Only to Authorized Management Systems

Even with authentication and TLS enabled, JMX/RMI ports should remain on a **private network**, with no public IP or open Internet ingress. Attackers need no login to scan service versions, exhaust connections, or probe implementation bugs.

Recommended topology:

~~~text
Internet / Public clients
        |
        v
CDN / Reverse Proxy -- HTTPS --> Tomcat HTTP Connector :8080
        |
        X  No route to JMX ports

Monitoring/VPN/Bastion (10.20.0.50)
        |
        |  TCP 9010 (registry), 9011 (RMI server)
        |  + TLS, JMX authentication
        v
Tomcat JVM on management network (10.20.0.11)
~~~

Example firewall policy:

| Source | Destination | Port/Protocol | Policy |
|---|---|---|---|
| Monitoring collector `10.20.0.50/32` | Tomcat management IP | TCP 9010 | ALLOW |
| Monitoring collector `10.20.0.50/32` | Tomcat management IP | TCP 9011 | ALLOW |
| Approved bastion or VPN subnet | Tomcat management IP | TCP 9010, 9011 | ALLOW as needed |
| Other application networks | Tomcat management IP | TCP 9010, 9011 | DENY |
| Internet / public subnets | Tomcat management IP | TCP 9010, 9011 | DENY |

Addresses in the table are internal network examples. In practice:

- Apply **default deny** to JMX ports across both IPv4 and IPv6 if dual-stacked.
- Verify rules across host firewalls, cloud security groups, container network policies, and VPN/bastion paths.
- Never rely solely on bind address; network policy is an independent defense layer.
- Each Tomcat instance should accept connections only from its required management sources.
- If collectors have dynamic IPs, use managed network groups/identities instead of opening wide subnets.
- Restrict SSH/bastion to authorized users with MFA, auditing, and bounded session lifetimes.

If another service on the same host can connect to localhost, **binding to loopback does not isolate co-located processes**. OS permissions and trust among workloads sharing a network namespace remain critical.

### Specific Rules for Containers and Kubernetes

In Kubernetes, Service/Pod IPs and advertised RMI hostnames can change on rescheduling. A JMX endpoint inside a Pod:

1. Must never be exposed via a public LoadBalancer/Ingress by default.
2. Should be monitored by a controlled sidecar/local exporter or dedicated management path.
3. Requires network policies permitting only collectors/bastions.
4. Must map the RMI stub to an address/port reachable in the real topology.
5. Must distinguish **JVM port**, `containerPort`, Service port, and the address returned by the RMI registry.

Kubernetes HTTP Ingresses generally do not understand Java RMI; even with L4 proxies, both endpoints and stub addresses must be handled cleanly. Many teams prefer local exporters to avoid traversing NAT/overlay networks with raw remote JMX.

## 9. Access via VPN or SSH Tunnel

For ad hoc checks from an operator's laptop, never open JMX to the Internet just to run JConsole. Use a **VPN/bastion** or SSH tunnel, while keeping authentication and end-to-end TLS active per policy.

### Why Is Tunneling JMX Harder Than Tunneling HTTP?

For HTTP, forwarding one port usually suffices. For JMX/RMI, the client queries the registry and receives a stub pointing to the RMI server. If the stub advertises `10.20.0.11:9011` while the laptop tunnels only `127.0.0.1:9010`, the client may try connecting directly to `10.20.0.11:9011` and fail.

In a **strictly local-access model on the Tomcat host itself**, you can configure (where JDK-supported):

~~~text
com.sun.management.jmxremote.port=9010
com.sun.management.jmxremote.rmi.port=9011
com.sun.management.jmxremote.host=127.0.0.1
java.rmi.server.hostname=127.0.0.1
~~~

Once both registry and RMI server bind exclusively to loopback and the stub advertises loopback, the laptop can forward both ports:

~~~bash
ssh -N \
  -L 9010:127.0.0.1:9010 \
  -L 9011:127.0.0.1:9011 \
  ops@tomcat-management-host
~~~

The laptop's JMX client then connects to **`localhost:9010`**. Example JMX service URL:

~~~text
service:jmx:rmi:///jndi/rmi://127.0.0.1:9010/jmxrmi
~~~

This is the minimal model: the SSH server runs on the same host as Tomcat, local ports are free, and network/ACLs permit tunneling. If SSH terminates at a separate bastion, redesign `-L` destinations, advertised addresses, and bastion-to-Tomcat paths accordingly.

**Important:** verify `com.sun.management.jmxremote.host` is supported and actually constrains listening interfaces in your JDK; never set `java.rmi.server.hostname` alone assuming other interfaces are closed. Verify actual sockets and firewalls. If clients on the management network must connect directly, advertise an address routable on that network instead of `127.0.0.1`.

### Does an SSH Tunnel Replace TLS?

SSH encrypts traffic **inside the tunnel**. However, if the far end of the tunnel hops across an untrusted network to another host, unencrypted segments may remain. End-to-end TLS on JMX verifies server identity independently of the tunnel. The preferred safe design is **TLS + JMX authentication + network restrictions**, with VPN/SSH adding a controlled access path.

In isolated test labs, operators sometimes disable SSL inside a secured SSH tunnel; never turn that exception into a production default or use it where direct access paths are not blocked.

## 10. Server-Side Configuration Verification

After changing JVM options, verify **the live process's effective values** rather than just reading `setenv.sh` or manifests. Method:

1. Identify the PID of the target Tomcat instance and its `CATALINA_BASE`.
2. Inspect startup logs for password-file, permission, keystore/TLS, or port-binding errors.
3. Check which IPs the JMX/RMI ports are actually LISTENing on.
4. Compare process command lines/JVM properties against intended config, while keeping any secrets out of outputs.
5. Test from both an allowed host and a denied host.
6. Test authentication and MBean authorization using two separate roles.
7. Verify TLS/certificates from a trusted JMX client.

On Linux, read-only reference commands:

~~~bash
ps -efww | grep '[o]rg.apache.catalina.startup.Bootstrap'
ss -lntp
~~~

With JVM permissions:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.system_properties
~~~

Replace `<pid>` with the actual PID; both `jcmd` commands can expose **sensitive system properties** if secrets were mistakenly passed on the command line. Run only over authorized admin channels and never paste raw output into tickets or chat. When summarizing results, report only necessary fields such as ports, SSL/auth on/off, and bind addresses—never keystore passwords.

### Distinguishing LISTEN from Actual Reachability and Auth

Seeing TCP 9010/9011 in `LISTEN` state **only proves the JVM/process is listening**. It does not verify:

- Whether firewalls block the Internet.
- Whether TLS handshakes succeed and clients trust the certificate.
- Whether JMX accounts authenticate properly.
- Whether clients can follow the RMI registry to the JMX RMI server.
- Whether `readonly` users are actually blocked from write operations.

Acceptance testing must run **from a real client** across the real network path, completing authentication, reads, and negative authorization tests—never stopping at a successful port scan.

## 11. Verifying with JConsole or a Monitoring Client

With the JDK's JConsole, administrators can connect via an RMI service URL or `host:port` depending on the tool. To test via service URL:

~~~text
service:jmx:rmi:///jndi/rmi://jmx-tomcat-01.mgmt.example:9010/jmxrmi
~~~

Over an SSH tunnel with advertised address `127.0.0.1`, the service URL uses `127.0.0.1:9010`. Supply username/password via the UI or a controlled secret provider; **never put passwords in URLs, shell history, or command-line arguments**.

For TLS:

- The client tool must have a truststore containing the CA that issued the JMX server's certificate.
- Both the connection hostname and server-advertised hostname must match the network path and identity validation rules.
- If the server requires mTLS, the client needs a matching certificate/private key and the server must trust the client's CA.
- If the RMI registry also requires TLS, the client must support registry SSL or compatible socket factory settings.

Different JConsole/VisualVM/plugin versions behave differently. For instance, a client might connect when the registry skips TLS yet fail secure-registry lookup without extra config. That is a client compatibility issue, **not a reason to disable JMX auth or open ports publicly**.

### Positive and Negative Test Scenarios

| Scenario | Expected Outcome |
|---|---|
| Client from allowed monitor host, valid cert, valid `readonly` role | Connects and reads permitted MBeans |
| Wrong password | Authentication fails; no MBeans visible |
| `readonly` role tries writing attribute/invoking write op | Denied per JMX agent policy |
| Approved `readwrite` role executes harmless op in test env | Succeeds strictly per policy and MBean rights |
| Client untrusts CA or cert has wrong name/expired | TLS/identity verification fails |
| Client lacks certificate when server enforces mTLS | Mutual TLS handshake fails |
| Client outside network allowlist | Cannot connect to management ports |
| Registry port reachable yet RMI port blocked | Lookup may succeed; MBean connection fails |
| Client reaches port yet stub advertises unroutable address | Registry connects; subsequent RMI step fails |

**Never run risky write operations on production Tomcat just to test `readwrite`.** In test environments, pick a non-destructive MBean or an approved test MBean. In production, verify policy files, run negative `readonly` checks, and audit in an equivalent staging environment.

### Do Not Use `curl` to Test JMX/RMI

JMX/RMI is not HTTP, so running `curl` against port 9010 does not verify protocol operation. TCP checks prove socket reachability only; a **real JMX client** is needed to perform registry lookup, TLS handshake, authentication, and MBean operations.

## 12. Separating Monitoring from Change Operations

Periodic metrics collection rarely requires write privileges. Granting `readwrite` to every collector means a collector misconfiguration or compromise can impact many JVMs.

Reference privilege model:

| Subject | JMX Privilege | Network Path | Additional Controls |
|---|---|---|---|
| Monitoring collector | `readonly` | Only collector IP/namespace to JMX ports | Dedicated credentials, rotation, restricted dashboards |
| On-call SRE investigating incidents | `readonly` per session/bastion | Audited VPN or SSH tunnel | MFA, time-bounded access |
| Configuration change team | `readwrite` only when truly required | Role-restricted management network | Approval, action logging, rollback |
| Public web apps | No JMX access | No route to JMX | Separate management plane |
| External partners | None by default | No JMX access | Consider exporting filtered metrics instead |

Readable MBeans also require review. An application MBean might inadvertently expose JDBC URLs containing credentials, environment variables, or tenant data. JDK access files generally enforce **coarse global read/write roles** rather than fine-grained per-attribute app policies. When attribute/MBean filtering is required, choose connectors, exporters, or management proxies capable of filtering data, and audit MBean schemas.

### Using a Local Exporter When Only Metrics Are Needed

For Prometheus/Grafana setups, a JMX exporter running as a Java agent or local process can scrape MBeans and expose a filtered metric set. This eliminates opening remote JMX ports broadly to every dashboard.

However, the exporter's HTTP endpoint **is itself an endpoint** needing protection if carrying internal data: restrict bind/sources, apply TLS/auth at the appropriate layer, and export only needed metrics. Never turn every JMX attribute into a public metric.

## 13. Tomcat Manager JMX Proxy and `JmxRemoteLifecycleListener`

Tomcat documentation covers **JMX Proxy Servlet** inside the Manager app and an optional **JMX Remote Lifecycle Listener** in extras or version-specific mechanisms.

### Tomcat Manager's JMX Proxy Servlet

The Manager application can expose an HTTP interface to look up MBeans, read attributes, or invoke operations via JMX Proxy Servlet under the appropriate Manager role (typically `manager-jmx`). This **is not the same endpoint** as the JDK RMI registry/JMX connector.

Operational consequences:

- Disabling or firewalling JMX/RMI ports **does not close the Manager HTTP path** if Manager stays installed and open.
- Protect Manager separately with HTTPS, proper auth/roles, network limits, and auditing.
- Never grant `manager-jmx` broadly just so a monitoring tool can read a few counters.
- Never expose `/manager/jmxproxy` URLs to the Internet or put passwords in URLs/query strings.

If Manager/JMX Proxy Servlet is unneeded in production, disable or omit unused management surfaces per Tomcat deployment procedures.

### `JmxRemoteLifecycleListener`

Some Tomcat setups use a listener supporting remote JMX with custom port/bind controls. Availability, package/class names, attributes, and installation depend on the Tomcat version/extras. Never copy an old listener snippet expecting it to exist in every Tomcat build.

When using a listener or custom JMX connector:

1. Identify which listener/agent actually opens ports.
2. Verify whether it enforces authentication and SSL identically to JDK management agent properties.
3. Confirm actual ports, advertised endpoints, RMI registry, and firewalls.
4. Avoid unintentionally enabling multiple remote JMX connectors simultaneously.
5. Run positive/negative auth and TLS tests against the **running** connector.

**JMX security must be evaluated per actual management endpoint**, not merely by checking a property name in documentation.

## 14. Layered Connection Error Diagnosis

| Symptom | Primary Hypothesis | Priority Check |
|---|---|---|
| JConsole sees port 9010 closed | Agent disabled, wrong JVM/`CATALINA_BASE`, port conflict | Startup logs, JVM properties, `ss`/`netstat` |
| Connects to 9010 yet times out after registry lookup | Dynamic RMI server port or 9011 blocked by firewall | `com.sun.management.jmxremote.rmi.port`, ACLs on both ports |
| Client tries unreachable IP/host | RMI stub advertises wrong address | `java.rmi.server.hostname`, DNS/NAT/tunnel |
| Valid username/password in file yet rejected | Wrong file loaded, encoding/perm error, credentials not reloaded | File path, service user, startup logs, rotation |
| `readonly` reads yet `invoke` write fails | Properly restricted permissions or operation needs write | Access file, operation type; do not blindly escalate |
| SSL handshake failure | Cert/CA/truststore/cipher/TLS version mismatch | Controlled JDK TLS logs, cert validity and SAN |
| Client fails registry lookup after enabling registry SSL | Client lacks secure registry support or wrong socket factory | Client JDK/plugin and SSL registry config |
| Intermittent success across nodes | Differing firewalls/configs/ports/credentials, wrong node | Cross-check inventory and each instance |
| Enabling JMX prevents Tomcat startup | Password file permissions, port collision, bad TLS keystore | Startup exceptions and JVM stderr |
| Monitoring shows wrong instance | Wrong port, NAT/Service routing, dashboard labels | PID, instance ID, `CATALINA_BASE`, MBeans |
| Metrics persist after closing JMX | Cached metrics or exporter reading another source | Timestamps and actual scrape pipeline |

### Distinguishing Error Types

**Connection refused** usually suggests no process is listening on that IP/port, though a firewall `REJECT` can look identical. **Timeout** usually indicates dropped packets, broken routing, or an unresponsive RMI step. **Authentication failed** means the protocol progressed deeper, though TLS/client-cert validity must still be confirmed. **Access denied** after login can mean `readonly` authorization is working as intended.

Never change firewalls, SSL, credentials, and hostnames all at once and lose track of what fixed it. Test layer by layer: socket → registry → RMI server → TLS → authentication → authorization → MBean operation.

## 15. Case Study 1: Registry Port Open Yet JConsole Times Out

**Context:** an SRE opens VPN and reaches Tomcat port 9010 via TCP. JConsole still reports unable to connect. Networking suggests opening all TCP ports to the host.

**Observations:**

- Port 9010 is LISTENing and registry lookup responds.
- Firewall allows only port 9010.
- JVM has not pinned `com.sun.management.jmxremote.rmi.port`.
- RMI stub points to a random JVM-assigned port.

**Root cause:** remote JMX/RMI is at least two steps. The registry returns a second endpoint unreachable by the client; port-scanning the registry does not prove RMI server reachability.

**Remediation:**

1. Pick a fixed RMI server port, e.g., 9011, compatible with the JDK/protocol handler.
2. Open only TCP 9010 and 9011 from approved collector/admin subnets, never all TCP ports.
3. Verify `java.rmi.server.hostname` advertises a name/IP routable by clients.
4. Restart the target Tomcat instance per runbook; verify listening ports and active TLS/auth.
5. Use a real JMX client to read a `readonly` MBean rather than checking TCP reachability alone.
6. Confirm unauthorized sources remain blocked.

**Lesson:** JMX failures after registry lookup are typically an **RMI topology problem**, never a valid excuse to open wide firewall rules.

## 16. Case Study 2: Collector Needs Metrics Yet Holds `readwrite`

**Context:** a legacy monitoring setup uses `controlRole` because during initial setup an SRE granted high privileges to connect quickly. The account sits in collector config readable by many staff.

**Risk:** if the credentials or collector are compromised, an attacker can invoke operations or mutate attributes across exposed MBeans. Even with TLS and firewalls restricted to the collector, over-privilege creates a vulnerability inside a trusted principal.

**Remediation:**

1. Inventory the exact MBeans/attributes needed by dashboards.
2. Provision a dedicated `monitorRole` credential and switch the collector to `readonly`.
3. Secure password files, access files, and collector secrets in protected storage.
4. Confirm metric reads succeed, then verify write operations are denied in a test environment.
5. Revoke the old `readwrite` credential, rotate secrets, and restrict human access to break-glass workflows.
6. Watch for failed auth events after rotation to catch collectors still using old credentials.

**Lesson:** encryption and network ACLs do not fix over-privilege. **Least privilege** is an independent control layer.

## 17. Case Study 3: JMX Port Accidentally Opened to Public Internet

**Context:** a deployment alters a security group, making TCP 9010/9011 reachable from the Internet even though JMX has TLS and authentication enabled.

### Immediate Actions

1. **Close the unintended network exposure** in the security group/firewall and verify from outside the management network.
2. Determine the exposure window, affected instances/ports, and JVM/agent versions.
3. Inspect firewall/VPC flow logs, bastions, agents, and monitoring for anomalies; recognize JMX logging gaps if auditing was absent.
4. If credential leak or unauthorized usage is suspected, rotate JMX passwords and related secrets, and check for altered MBeans or configs.
5. Check the JVM and apps for anomalies: threads, MBean state, child processes, outbound connections, modified files, or config changes.
6. Restore least-privilege policies and add alerts if management ports ever become public again.
7. Document the incident and re-test all three layers: auth, TLS, and network ACLs.

Never dismiss the event as harmless simply because JMX requires a password. Evaluate runtime vulnerabilities, brute force, credential reuse, DoS, and TLS misconfigurations. Escalate response proportionally to organizational policy and evidence gathered.

## 18. Long-Term Operations: Provisioning, Rotation, and Revocation

JMX security is an ongoing operational lifecycle, not a one-time JVM flag addition:

### Provisioning New Instances

- Record instance name, `CATALINA_BASE`, JDK vendor/version, registry/RMI ports, bind address, and advertised hostname.
- Identify the management network and exact authorized monitoring hosts.
- Provision role-specific credentials; files readable only by the Tomcat account.
- Issue TLS server certificates with matching SANs; prepare client chains/truststores.
- Enforce default-deny firewalls across IPv4/IPv6.
- Run an acceptance matrix with both permitted and blocked clients.
- Record the endpoint and owner in inventory without storing passwords there.

### Secret and Certificate Rotation

- Track certificate expiration via secret/certificate management rather than waiting for JConsole errors.
- Schedule JMX credential and keystore rotations, coordinating client updates to avoid monitoring blind spots.
- Verify whether the JDK management agent reloads credentials/certificates dynamically or requires a process restart; never assume overwriting a file takes effect immediately.
- Post-rotation, verify new credentials work, old credentials fail, and metrics still flow.
- Keep a controlled rollback plan without leaving old credentials active indefinitely.

### Revoking Access

When staff or collectors no longer require access:

1. Revoke VPN/bastion/network identities or source allowlists.
2. Remove/rotate JMX credentials and update access files per active enforcement mechanism.
3. Verify existing sessions are closed or new rights have taken effect.
4. Check logs for anomalous access and update inventory.

If changes require a JVM restart, schedule it to avoid disrupting production traffic; JMX maintenance must never cause uncontrolled peak-hour restarts.

### When Disabling Remote JMX

If remote JMX is no longer needed:

- Remove remote management agent properties from startup configs for the target instance.
- Restart per runbook when needed and verify ports are no longer LISTENing.
- Close firewall rules for registry/RMI ports.
- Revoke JMX-only credentials/certificates.
- Verify no other listener, agent, or Manager JMX Proxy remains open.

Never turn off critical monitoring before an alternative is ready; migrate to a secured local exporter or telemetry pipeline.

## 19. Hardening Checklist Before Enabling Remote JMX

1. Confirm remote JMX is truly needed; if only metrics are needed, consider a local exporter.
2. Identify the exact JVM/Tomcat instance, `CATALINA_BASE`, and source of JVM options.
3. Never open JMX/RMI publicly; use a management subnet, VPN, or bastion.
4. Pin both registry port and RMI server port using JDK-supported properties.
5. Set a routable advertised hostname/IP; never confuse `java.rmi.server.hostname` with bind/firewalls.
6. Verify which interfaces the process actually LISTENs on and permitted network paths.
7. Enable `authenticate=true`, use protected password/JAAS configs, and strong role-unique passwords.
8. Grant `readonly` to collectors; isolate `readwrite` and restrict MBean access.
9. Enable TLS on the JMX connector with valid server certificates/truststores.
10. Decide whether the RMI registry uses TLS and verify clients support secure registries.
11. For mTLS, verify both client certificates and bidirectional trust chains.
12. Keep keys/passwords out of WARs, Git, public CLI outputs, and unprotected logs.
13. Check file owners/permissions and OS ACLs, including directories containing secrets.
14. Positive test: valid clients can read expected read-only MBeans.
15. Negative tests: bad credentials, untrusted certs, `readonly` write attempts blocked, off-allowlist sources blocked.
16. Verify clients complete both registry lookup and RMI server connection, not just port scans.
17. Separately audit Manager JMX Proxy Servlet or extra JMX listeners if installed.
18. Monitor anomalous auth activity, cert expiration, newly exposed ports, and collector disconnects.
19. Maintain runbooks for rotation, revocation, restarts, rollback, and incident response.
20. Re-review after JDK, Tomcat, service wrapper, monitoring client, or network topology upgrades.

## 20. References

- Oracle Java Management Extensions (JMX) Technology: https://docs.oracle.com/javase/8/docs/technotes/guides/jmx/
- Oracle Java Management and Monitoring (JMX remote management agent): https://docs.oracle.com/javase/8/docs/technotes/guides/management/agent.html
- OpenJDK/JDK monitoring and management docs for your exact JDK branch: https://docs.oracle.com/en/java/javase/21/management/
- Apache Tomcat 10.1 Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 Manager App How-To (JMX Proxy Servlet and roles): https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Apache Tomcat 10.1 Security Considerations: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Apache Tomcat SSL/TLS Configuration: https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html

These links help reference the JMX/JDK model and Tomcat management surfaces. For remote JMX, prioritize **documentation from your active JVM/JDK vendor**, since `com.sun.management.*` properties belong to the JVM management agent and are not universally standardized APIs across all JVMs. Also verify your environment's Tomcat version, security updates, and startup mechanism before deploying.

## Conclusion

**Remote JMX is access to Tomcat/JVM's management plane, not a harmless metrics port.** A secure design combines **JMX authentication and least-privilege authorization**, **TLS with verified certificates and truststores**, and **network restrictions limiting access to approved management clients**. Because remote JMX typically uses an RMI registry plus an RMI server, understand both ports, the stub's advertised address, and traversal across firewalls/VPNs/tunnels. Finally, test both allowed and denied paths from real clients, manage certificates/credentials throughout their lifecycle, and separately audit other administrative endpoints like Tomcat Manager JMX Proxy. Consider JMX protected only when operational evidence confirms **no one outside the approved scope can connect or perform unauthorized operations**.