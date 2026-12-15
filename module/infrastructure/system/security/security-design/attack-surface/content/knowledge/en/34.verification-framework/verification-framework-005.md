# Non-standard port review

## Learning objectives

After completing this lesson, you can:

- Explain network ports, listeners, transport protocols, and why services may use non-default ports.
- Distinguish non-standard ports from unauthorized services or misconfigurations.
- Inventory TCP/UDP listeners and map ports to processes, containers, services, endpoints, and owners.
- Determine exposure across host firewalls, network firewalls, NAT, load balancers, cloud security groups, and IPv6.
- Assess risks of unclear-purpose ports, administrative ports, legacy services, and unprotected protocols.
- Build a safe workflow for verification, access narrowing, testing, and exception management.

## 1. What is non-standard port review?

A network service typically listens on a well-known port—for example, HTTPS usually uses TCP 443 or SSH usually uses TCP 22. However, applications may be configured to run on different ports due to deployment constraints, multiple instances on the same host, reverse proxies, testing environments, compatibility, or vendor design.

**Non-standard port review** is the process of inventorying and evaluating ports in use that differ from default ports or differ from the approved baseline. The goal is not to automatically treat unfamiliar ports as malicious, but to determine:

- Which port and transport protocol are listening?
- Which process, service, container, or workload owns the listener?
- Who can connect, from where, and over which network path?
- Does the service have a valid business purpose, owner, and security configuration?
- Does the port accidentally expose administrative, debug, database, or legacy services?
- How can that port be closed, restricted, replaced, or monitored?

Within the SECURITY_SECURITY_DESIGN_ATTACK_SURFACE module, non-standard ports must connect to the asset inventory, entry points, data flows, trust boundaries, and attack paths. An undocumented yet reachable port may be an overlooked entry point; a non-default port under strict controls may be a valid configuration.

## 2. Network ports and transport protocols

A port is a logical identifier helping the operating system route traffic to a socket or application. TCP and UDP have separate port spaces; the same TCP and UDP port numbers can serve two different services.

### 2.1 Port ranges

Under the common IANA classification:

| Range | Name | Meaning |
|---|---|---|
| 0–1023 | System / well-known ports | Ports commonly tied to popular services with widespread conventions. |
| 1024–49151 | User / registered ports | Ports registered or commonly used by applications and products. |
| 49152–65535 | Dynamic / private ports | Commonly used for dynamic connections or ephemeral ports; actual selection depends on the OS. |

A port number falling in the registered range does not prove the running application is the correspondingly registered service. Likewise, a service can run on a port differing from popular convention. Always verify the actual process, protocol, and purpose rather than inferring solely from the port number.

### 2.2 TCP, UDP, and other transports

- **TCP:** connection-oriented with session state; many application and administrative services use TCP.
- **UDP:** connectionless compared to TCP; commonly used for DNS, NTP, streaming, discovery, and several modern transport protocols.
- **QUIC:** runs over UDP and is commonly used for HTTP/3; checking TCP alone can miss QUIC endpoints.
- **SCTP or other transports:** may appear in specialized environments; identify according to actual architecture.

A service may open the same port number on both TCP and UDP, or have an IPv4 listener without an IPv6 listener. The inventory must record protocol, address family, bind address, and listener state.

## 3. Non-standard ports do not equal unauthorized ports

Legitimate scenarios:

- Multiple instances of the same application running on different ports behind a reverse proxy.
- APIs or admin consoles using dedicated ports on internal networks.
- Service meshes, sidecars, metrics endpoints, or health checks using dedicated ports.
- Legacy applications or vendor products with custom-configured ports.
- Staging environments needing separation from production.
- Load balancers or container platforms mapping external ports to different internal ports.

Suspicious scenarios:

- Listeners without owners or documentation.
- Administrative, database, debug, or metrics ports exposed to inappropriate networks.
- Services no longer in use while the process keeps running.
- Overly broad firewall rules or ports left public due to temporary changes.
- Services using unencrypted protocols or weak authentication.
- New ports appearing after deployment without a change record.
- Internal ports reachable from the Internet, partners, or unrelated workloads.

Assessment must rely on purpose, exposure, permissions, and evidence. Do not close a port solely because the port number is uncommon; hasty changes can disrupt services or break dependencies.

## 4. Why review non-standard ports?

### 4.1 Increased entry points and discoverability

Every listener can create an additional connection reception point. If unmanaged, listeners may go unpatched, unmonitored, or excluded from security testing.

### 4.2 Sensitive services exposed

Databases, caches, message brokers, admin consoles, metrics, or remote management can be configured on non-default ports. If firewalls block only a handful of common ports, services on other ports can be missed.

### 4.3 Inconsistent network controls

Rules might cover only IPv4, TCP, or a single load balancer. A service may still be reachable via IPv6, UDP, host ports, NAT, VPN, bastions, or secondary interfaces.

### 4.4 Blind spots in monitoring and response

SOCs or monitoring tools may track only standard ports. A new listener on a different port may go unclassified, reducing detection and investigation capability.

### 4.5 Difficult lifecycle management

Temporary ports may linger after migrations, experiments, or troubleshooting. When owners change, services can lose accountability and become technical debt.

## 5. Inventorying listeners and service mapping

Review begins with the actual state on hosts and platforms, not just firewall documentation.

### 5.1 Fields to collect

| Field | Content |
|---|---|
| Asset ID | Host, VM, node, container, pod, appliance, or cloud resource. |
| Address family | IPv4, IPv6, or internal socket. |
| Bind address | Loopback, private interface, public interface, or wildcard. |
| Transport | TCP, UDP, QUIC, or other transport. |
| Port | Local port number and externally exposed port if applicable. |
| Process/service | Process name, PID, service unit, image, or workload. |
| Protocol/application | HTTP, HTTPS, SSH, database protocol, custom protocol, or unknown. |
| Owner | Technical owner and business owner. |
| Purpose | Purpose, consumers, and dependencies. |
| Exposure | Local, internal, partner, management, or public. |
| Controls | Firewall, security group, authentication, TLS, monitoring, and rate limits. |
| Evidence | Observation timestamp, data source, command/API result, and change record. |
| Decision | Keep, restrict, migrate, monitor, or remove. |

### 5.2 Identifying the process owning a port

On Linux, read-only tools commonly used to inspect sockets and processes:

~~~bash
ss -lntup
ss -lnup
lsof -nP -i
~~~

On Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
Get-Process -Id <PID>
~~~

These commands require appropriate privileges to display full process details. Results may vary by point in time and namespace. For containers or Kubernetes, cross-reference host sockets, container ports, pod ports, Services, Ingresses, and node ports; a listener inside a container is not necessarily exposed externally.

### 5.3 Identifying services from multiple pieces of evidence

Do not identify a service solely by port number or banner. Combine:

- Process executable, command line, service manager, and package.
- Container image, pod metadata, deployment manifest, and owner labels.
- Application configuration, service catalog, and IaC.
- Protocol handshake or service response within safe limits.
- Firewall logs, flow logs, load balancer listeners, and network telemetry.
- Consumers, dependencies, and change records.

If a service cannot be identified, mark it unknown and investigate the owner. Do not send arbitrary payloads or perform aggressive fingerprinting on production solely for identification.

## 6. Determining reachability paths and exposure

A listener can only be reached through permitted network paths. Trace from source to destination across layers:

1. DNS or service discovery publishing the hostname.
2. Public IP, private IP, IPv6, or internal address.
3. Internet gateway, NAT, VPN, peering, or transit route.
4. Firewall, security group, network ACL, and host firewall.
5. Load balancer, reverse proxy, ingress, or API gateway.
6. Node, host, container, pod, and process listener.

~~~mermaid
flowchart LR
    A[Internet / Partner / User zone] --> B[Edge firewall / Cloud security group]
    B --> C[Load balancer / NAT / Proxy]
    C --> D[Host or node]
    D --> E[Non-standard listener]
    E --> F[Application / Data / Admin service]
    G[Management network] --> H[Bastion]
    H --> E
~~~

The diagram illustrates the layers to check. A rule at the edge is insufficient if host firewalls, IPv6, or internal paths still allow unintended connections.

### 6.1 Bind addresses and wildcard listeners

- Listeners on loopback generally accept only local connections, though proxies or local processes able to call them still require review.
- Listeners on private interfaces restrict by interface; routing and firewalls still require verification.
- Listeners on public interfaces can accept Internet connections if network paths allow.
- Binding to wildcard addresses can listen across multiple interfaces; check both IPv4 and IPv6.

Do not conclude a listener is safe simply because the displayed address is private. A broad internal network or VPN/peering links may allow many actors to reach it.

### 6.2 NAT, port mapping, and load balancers

A public port can be mapped to a different backend port. For example, a load balancer accepts TCP 443 and forwards to application port 8443. Record frontend port, backend port, protocol, health checks, source ranges, and policies.

Port forwarding on routers, firewalls, or container runtimes can expose services not fully reflected in host inventories. Cross-reference NAT configurations with actual listeners to avoid missed access paths.

### 6.3 IPv4, IPv6, and UDP

Check both required address families and transports. A policy applied only to IPv4 may leave an IPv6 listener open; a TCP-only scan may miss UDP or QUIC. Do not assume IPv4 rules automatically equate to IPv6 rules.

## 7. Assessing necessity and risk

For each non-standard port, ask:

- Does the service have a clear business purpose?
- Has the owner confirmed and retained accountability?
- Are there active consumers or is it a leftover configuration?
- Can it bind to loopback or a private interface instead of wildcard/public?
- Are connection sources restricted by subnet, identity, or workload?
- Are strong authentication and proper authorization enforced?
- Is the transport encrypted with certificate verification where needed?
- Are the service, runtime, and libraries patched?
- Do logs and alerts cover the listener and access behavior?
- Is there a safer alternative or a standard port via a gateway?

### Reference decision matrix

| Condition | Handling direction |
|---|---|
| Owner, purpose, and consumers exist; controls are strong | Keep, record baseline, and monitor changes. |
| Valid need exists, but exposure is too broad | Narrow bind address, source range, routes, or identity. |
| Valid service, but protocol/configuration is weak | Upgrade, add TLS/authentication, or front with a gateway. |
| Unclear owner or purpose | Place in verification queue, increase monitoring, and set remediation deadline. |
| No remaining dependencies and owner-confirmed | Plan listener shutdown, rule removal, and post-change verification. |
| Signs of unintended public exposure | Prioritize containment per approved process and preserve evidence. |

## 8. Reviewing by environment

### 8.1 Hosts and operating systems

- Reconcile listeners with service managers, packages, and processes.
- Check autostart services, scheduled tasks, and auxiliary daemons.
- Verify host firewalls alongside bind addresses.
- Remove unused services via the change process; do not merely stop processes temporarily if services will auto-restart.
- Check application-created sockets and ports opened by agents/monitoring.

### 8.2 Cloud

- Check security groups, network ACLs, route tables, load balancers, and public IPs.
- Reconcile frontend/backend ports, target groups, health checks, and listener rules.
- Check IPv6, internet gateways, NAT gateways, and peering.
- Review cloud-managed services, database endpoints, caches, and control planes.
- Verify changes using cloud audit logs and IaC; detect rules opened manually outside the source of truth.

### 8.3 Containers and Kubernetes

- Distinguish containerPort, hostPort, NodePort, Service port, and targetPort.
- Check Ingress/Gateway, LoadBalancer Services, and host networking.
- Verify NetworkPolicies and service mesh authorization.
- Check debug ports, metrics ports, admin endpoints, and sidecar listeners.
- Reconcile manifests with runtime; declared configurations may differ from running state.

### 8.4 Network appliances and management systems

- Review SSH, HTTPS management, SNMP, management APIs, and consoles.
- Allow access only from management networks, bastions, or approved identities.
- Disable unneeded management interfaces and restrict weak protocols.
- Audit configuration changes and administrative sessions.
- Do not share management listener access scope with user networks without justification.

### 8.5 Applications and data services

- Identify ports for APIs, databases, caches, brokers, search engines, and metrics.
- Check authentication, TLS, roles, and network allowlists.
- Restrict listeners to required consumers.
- Separate management, replication, metrics, and application traffic when architecture supports it.
- Do not expose administrative interfaces or data protocols merely for debugging convenience.

## 9. Administrative ports and sensitive services

Some services may run on non-standard ports yet carry high privileges or sensitive data. Pay special attention to:

- Remote administration and remote shells.
- Database listeners and management consoles.
- Unauthenticated caches or message brokers.
- Metrics, tracing, profiling, and debug endpoints.
- Container runtimes, orchestration APIs, and control planes.
- Backup, replication, and storage management.
- Service discovery, configuration servers, and secret-related endpoints.

Do not rely on changing ports to protect a service. Security by obscurity does not replace authentication, authorization, encryption, segmentation, and logging. If a service requires administrative access, restrict sources and principals; if unneeded, shut down the listener.

## 10. Safe, scoped testing

### 10.1 Verifying from configurations

Prefer low-impact sources: process lists, socket inventories, IaC, firewall rules, cloud APIs, container manifests, service catalogs, and audit logs. These sources identify ports without generating large volumes of active connections.

### 10.2 Reachability testing

If authorized, test from representative in-scope vantage points:

- Legitimate sources can connect to required ports.
- Unauthorized sources are denied.
- Results match published IPv4/IPv6 and TCP/UDP specs.
- Load balancers and backends enforce the intended policy consistently.
- Results can be correlated with firewall/flow logs.

Active scans must restrict hosts, ports, rates, timing, and methods. Do not scan broad address ranges or third-party assets simply because they sit near the target.

### 10.3 Example controlled check commands

The following commands only illustrate read-only checks on organization-managed machines or scopes:

~~~bash
ss -lntup
ss -lnup
~~~

~~~powershell
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
~~~

If network scanning is needed, obtain separate approval for exact targets and test windows. Record scope, rate limits, and results; do not use scans as sole proof to establish service owners or purposes.

## 11. Practical example: internal application on port 8443

An administrative application runs on TCP 8443. The inventory lists only HTTPS 443 at the load balancer, yet an internal host scan detects a listener on 8443 bound to the wildcard address.

Review workflow:

1. Identify PID, process, service unit, and owner of the listener.
2. Check load balancer configuration: whether 443 forwards to 8443.
3. Determine whether listener 8443 is reachable from user subnets, VPN, partners, or the Internet.
4. Verify the application enforces appropriate authentication, authorization, and TLS.
5. Identify legitimate consumers and dependencies; ask the owner why it binds to wildcard.
6. If only the load balancer needs access, narrow the bind address or host firewall to that source.
7. Verify legitimate access via 443 still works and direct access from unauthorized sources is denied.
8. Update service catalog, IaC, firewall baseline, and monitoring.

Do not shut down the listener before verifying backend dependencies. The goal is to eliminate direct reachability, not break legitimate serving flows.

## 12. Practical example: discovering an out-of-baseline UDP port

A node has a UDP listener absent from documentation. Previous TCP checks missed this service.

- Identify the process or container owning the socket.
- Inspect the protocol, configuration, and expected consumers.
- Cross-check flow logs, firewalls, and network policies.
- Determine whether the listener binds on IPv4, IPv6, or both.
- Check whether the service is valid discovery, telemetry, or an application protocol.
- If unneeded, confirm owners and dependencies before shutting down.
- If legitimate, update the inventory and restrict access sources.

Do not send arbitrary datagrams or payloads of unknown impact to identify services in production. Prefer configuration and telemetry; run controlled protocol probes only when permitted.

## 13. Change management and drift

Non-standard port review is not a one-time activity. Listeners can appear after deployments, package installations, container image updates, cloud rule openings, or troubleshooting.

Embed controls into the lifecycle:

- Require declaring port/protocol, owner, purpose, and consumers in the service catalog or deployment manifest.
- Check IaC and policies before creating listeners or opening rules.
- Review changes to firewalls, security groups, load balancers, ingresses, and port mappings.
- Detect new listeners or listeners changing bind addresses.
- Alert on new public ports, administrative ports from unusual sources, and ownerless services.
- Periodically re-confirm exceptions, consumers, and expiration dates.
- When decommissioning, remove related listeners, port mappings, firewall rules, DNS, and monitoring exceptions.

An allowlisted change still requires audit logging. Do not suppress alerts merely because a pipeline or team frequently opens ports; credentials or automation can be abused.

## 14. Evidence and review reporting

Each conclusion should include:

- Asset ID, hostname, environment, and owner.
- Local port, externally exposed port, transport, and address family.
- Bind address, process/service, protocol, and observation timestamp.
- Source/destination zones, firewall rules, NAT, or load balancer mappings.
- Consumers, business purpose, and dependencies.
- Authentication, encryption, authorization, and logging controls.
- Evidence from configurations, APIs, flow logs, or reachability checks.
- Decision to keep/restrict/migrate/remove and rationale.
- Action owner, deadline, and verification criteria.

Avoid storing credentials, sensitive payloads, or unnecessary application data. If a service cannot be identified, record status unknown and confidence level rather than guessing the service name.

## 15. Testing and post-change verification

| Test case | Objective | Expected result |
|---|---|---|
| Listener inventory | Confirm active processes and listening ports. | Matches service catalog or yields findings to verify. |
| IPv4/IPv6 | Check both address families. | No listeners or access paths outside baseline. |
| TCP/UDP | Verify intended transports. | Only required transports are exposed. |
| Source restriction | Test from permitted and unpermitted zones. | Positive path works; negative path is denied. |
| NAT/LB mapping | Reconcile frontend and backend ports. | Accurate mapping with no unintended backend bypass. |
| Container exposure | Inspect hostPort, NodePort, Ingress, and Service. | Only needed endpoints are exposed. |
| Authentication/TLS | Verify service controls. | Connections authenticate and enforce baseline protection. |
| Drift detection | Add a test listener or rule in a test environment. | System detects, assigns owner, and generates an alert. |
| Decommission | Shut down service per change plan. | Redundant listeners, mappings, and rules are removed; valid dependencies keep running. |

Post-change testing must include both positive and negative cases. A port ceasing to respond from one source does not prove the listener was disabled; verify both host state and related network paths.

## 16. Common mistakes

| Mistake | Why it is dangerous | How to improve |
|---|---|---|
| Treating every non-standard port as malicious | May disrupt legitimate applications. | Verify owner, purpose, and dependencies before making changes. |
| Treating port changes as a security measure | Services can still be discovered and exploited. | Use authentication, authorization, TLS, and segmentation. |
| Scanning only TCP/IPv4 | Misses UDP, QUIC, or IPv6. | Inventory all transports and address families completely. |
| Checking only firewall rules | Misses actual processes and NAT/LB paths. | Cross-check host listeners, cloud configs, mappings, and flow logs. |
| Checking only host listeners | May miss public mappings or service meshes. | Trace the full path from source to backend. |
| Relying on banners to assign services | Banners can be wrong, hidden, or spoofed. | Combine process, config, owner, and protocol evidence. |
| Closing ports without checking dependencies | May break backups, monitoring, or integrations. | Verify consumers and test per change plan. |
| Neglecting temporary exceptions | Open ports can persist indefinitely. | Attach owner, expiry, review, and drift alerts. |

## 17. Non-standard port review checklist

- [ ] TCP/UDP listeners and address families are inventoried on in-scope assets.
- [ ] Bind addresses, processes, services, containers, and owners are identified.
- [ ] Local ports are reconciled with frontend/backend ports, NAT, and load balancers.
- [ ] IPv4, IPv6, UDP, QUIC, and relevant network paths are checked where applicable.
- [ ] Each port has a confirmed business purpose, consumers, and dependencies.
- [ ] Administrative, database, debug, metrics, and control plane ports are separately protected.
- [ ] Source ranges, identities, authentication, TLS, and authorization are appropriate.
- [ ] No ownerless listeners or port mappings are unintentionally exposed publicly.
- [ ] Changes are recorded in IaC/service catalog and audited.
- [ ] Exceptions have approvers, owners, scope, and expiration dates.
- [ ] Positive/negative reachability tests are executed and host states verified.
- [ ] Redundant listeners/rules are decommissioned with verification.

## 18. Self-check

**Scenario 1:** An internal application uses TCP 8443 instead of 443. Can you conclude this is high risk and close the port immediately?

**Suggested answer:** No. Determine the service, owner, consumers, mapping, exposure, authentication, and TLS. If the port serves only valid backends, keep it while restricting sources and recording the baseline. If unneeded, plan decommissioning after checking dependencies.

**Scenario 2:** The firewall permits only TCP 443 from the Internet. Can you conclude no other public services exist?

**Suggested answer:** Not yet. Check UDP, IPv6, NAT, load balancers, host firewalls, cloud security groups, and other interfaces. A rule at one layer does not prove all access paths are closed.

**Scenario 3:** A UDP listener is absent from the inventory. What should the first step be?

**Suggested answer:** Identify the owning process/container and owner using read-only sources, cross-check configurations and flow logs, then determine purpose and consumers. Do not send arbitrary payloads or shut down the service before understanding dependencies and scope.

**Applied exercise:** Select an organization-managed test host or namespace. Collect TCP/UDP listeners, identifying processes, bind addresses, IPv4/IPv6, owners, and consumers. Reconcile host firewalls with network/cloud policies and port mappings. Pick one non-standard port, formulate a keep/restrict/remove decision, design positive/negative tests, stop criteria, and evidence to save. Execute only within authorized scope.

## Conclusion

Non-standard port review uncovers listeners and access paths not fully reflected in baselines. Verify port numbers alongside transports, processes, bind addresses, owners, consumers, and full network paths through firewalls, NAT, load balancers, cloud, and containers. Non-default ports are not inherently dangerous, but ports with unclear purpose or improper public exposure can become overlooked entry points. Decisions to keep, restrict, or remove must rely on evidence, dependencies, scoped testing, and continuous drift monitoring.
