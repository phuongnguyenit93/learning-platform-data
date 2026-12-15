# Reduce protocol surface

## Learning objectives

After this lesson, you will be able to:

- Explain the protocol surface and how protocols, ports, endpoints, services, and trust boundaries relate.
- Inventory protocols in use across networks, applications, cloud, devices, management systems, and service flows.
- Identify protocols, versions, methods, cipher suites, and features that are no longer needed or fail security requirements.
- Shrink entry points by disabling redundant services, narrowing access scope, and standardizing secure configurations.
- Control negotiation, downgrades, authentication, encryption, and network segmentation.
- Plan changes, verify compatibility, monitor, and prevent weak protocols from returning.

## 1. What is the protocol surface?

A protocol defines how components establish connections, exchange messages, authenticate, negotiate parameters, and terminate sessions. A system's protocol surface comprises all protocols, versions, methods, ports, endpoints, listeners, and communication features the system accepts.

Examples of the protocol surface:

- HTTP/HTTPS and the HTTP versions supported by a web server or API gateway.
- TLS and the negotiated versions, cipher suites, extensions, or authentication mechanisms.
- SSH, RDP, WinRM, and server management protocols.
- DNS, DHCP, NTP, SNMP, and infrastructure services.
- SMB, NFS, FTP/SFTP, and file transfer protocols.
- PostgreSQL, MySQL, Redis, MongoDB, and data access protocols.
- AMQP, MQTT, Kafka protocol, gRPC, and messaging or RPC protocols.
- Kubernetes API, container runtime APIs, service meshes, and control protocols.

Every enabled protocol creates another way for a subject to connect, submit data, or interact with a component. A service can open multiple ports, support multiple protocol versions, and expose more features than actually required. Redundant options increase the code paths to defend, configurations to maintain, and likelihood of weak protocols surviving.

**Reduce protocol surface** is the process of identifying genuinely required protocols, removing or disabling unneeded ones, narrowing where they are permitted, and applying secure configurations to the remainder. The goal is reducing entry points and abuse potential while keeping approved business flows stable.

Within module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, protocol surface reduction must tie into asset inventories, entry points, data flows, trust boundaries, and attack paths. An open port is merely the initial signal; determine the underlying service, allowed callers, exchanged data, and privileges granted by the protocol.

## 2. Distinguishing protocols, ports, and services

These three concepts are related yet distinct:

| Component | Meaning | Examples |
|---|---|---|
| Protocol | Rules for message exchange and session state. | HTTPS, SSH, DNS, PostgreSQL protocol. |
| Port | Logical identifier enabling OS or network devices to demultiplex traffic to apps. | TCP 443, TCP 22, UDP 53. |
| Service/listener | Process or component accepting and handling connections. | Web server, SSH daemon, DNS resolver, database listener. |
| Endpoint | Specific address or interface used by clients. | `https://api.example.test/v1/orders`, internal socket, or broker endpoint. |
| Version/feature | Variants or capabilities two peers can negotiate. | TLS 1.2/1.3, HTTP methods, SSH algorithms. |

One port can be used by different services across addresses or times; one service can listen on multiple interfaces and ports. Closing a port on a firewall does not necessarily shut down the listener. Conversely, stopping a listener does not guarantee network rules have been narrowed. Inspect host, network, and application layers together.

An HTTP endpoint is likewise more than a port. It can expose multiple paths, methods, content types, API versions, and authentication schemes. Protocol surface reduction includes eliminating unneeded endpoints, methods, or features at the application layer.

## 3. Why reduce the protocol surface?

Redundant protocols and services increase risk in several ways:

- **Increased reachability:** each listener or endpoint can become an entry point from another network zone.
- **Increased complexity:** multiple versions and features make consistent configuration, testing, and patching difficult.
- **Retention of outdated mechanisms:** legacy protocols may lack strong authentication, adequate encryption, or downgrade protection.
- **Expanded reconnaissance:** unneeded services leak banners, versions, OS details, or network layouts.
- **Pivot paths:** management or data services can grant access to other assets if compromised.
- **Higher configuration drift risk:** auxiliary listeners, debug endpoints, or protocol fallbacks get missed during updates.
- **Complicated monitoring:** extra protocols and paths increase log volume, alerts, and exceptions to manage.

Not every legacy protocol can be disabled immediately. Systems may require compatibility with legacy devices or partners. In such cases, document exact subjects, purpose, expiry, network scope, and compensating controls. Exceptions require an accountable owner and review date.

## 4. Inventorying the protocol surface

You cannot reduce what the team does not know exists. Start by building an inventory from multiple sources:

1. **Asset inventory:** servers, VMs, containers, pods, network devices, load balancers, databases, brokers, SaaS, and cloud endpoints.
2. **Declared configuration:** firewalls, security groups, network ACLs, Kubernetes Services/Ingresses, service meshes, reverse proxies, web servers, and IaC.
3. **Runtime observation:** host listeners, network flows, scoped authorized scans, DNS records, load balancer targets, and application telemetry.
4. **Operational records:** service catalogs, CMDBs, owners, network diagrams, runbooks, integration contracts, and vendor requirements.
5. **Flow inspection:** which clients connect to which services, across which network zones, using which protocols/versions, and exchanging what data types.

### Protocol inventory template

| Field | Content to record |
|---|---|
| Asset/service | Name, ID, environment, owner, and criticality. |
| Listener/endpoint | IP, hostname, interface, port, path, or socket. |
| Protocol/version | Protocol, version, and enabled features. |
| Transport | TCP, UDP, QUIC, Unix socket, or equivalent. |
| Source/consumer | Subjects or network zones allowed to connect. |
| Destination | Receiving service, API, data store, or control plane. |
| Authentication | Client/server identity verification and credential management. |
| Protection | TLS, mTLS, message signing, encryption, or other protections. |
| Data/function | Data types and executable actions. |
| Business need | Reason the protocol must exist and dependent systems. |
| Exposure | Public, partner, internal, management, or loopback. |
| Decision | Keep, restrict, upgrade, replace, or disable. |
| Evidence | Configuration, flow logs, inspection results, and observation timestamps. |

### Combining declared configurations and live traffic

Firewall rules state what traffic is permitted; flow logs state what traffic was observed. Both sources answer different questions. An open rule with zero traffic remains a potential entry point. Absence of traffic over a short period does not prove a service lacks dependencies.

Before disabling a protocol, check business cycles, scheduled tasks, backups, failover, DR, partner integrations, and emergency admin access. Use an observation window long enough to span critical cycles and confirm with owners.

## 5. Process for reducing the protocol surface

Follow a repeatable cycle:

1. **Discover:** collect listeners, endpoints, protocol versions, network rules, and connection flows.
2. **Assign ownership:** identify technical and business owners for each protocol.
3. **Verify need:** identify consumers, data, actions, and dependent contracts.
4. **Assess risk:** examine exposure, version, authentication, encryption, privileges, and attack path potential.
5. **Choose decision:** keep, narrow, upgrade, replace, or disable.
6. **Design change:** update host, firewall, proxy, application, cloud configs, and documentation.
7. **Test:** verify compatibility, functionality, failover, monitoring, and rollback readiness.
8. **Roll out in stages:** start in test environments or small groups, monitor errors, and expand once criteria pass.
9. **Verify post-change:** inspect listeners, run scoped scans, check flow logs, and run negative tests from unauthorized sources.
10. **Maintain:** codify decisions into baselines, IaC, change reviews, and drift detection.

```mermaid
flowchart TD
    A[Inventory listeners and endpoints] --> B[Reconcile flows and owners]
    B --> C{Business need exists?}
    C -- No --> D[Disable service or endpoint]
    C -- Yes --> E{Version and config meet requirements?}
    E -- No --> F[Upgrade or replace]
    E -- Yes --> G[Retain with minimal scope]
    D --> H[Test and verify]
    F --> H
    G --> H
    H --> I[Baseline, monitoring and periodic review]
```

## 6. Eliminating unnecessary protocols and services

Prioritize removing components lacking owners or demonstrable need:

- Disable unused listeners, daemons, modules, and services.
- Remove sample services, test endpoints, debug listeners, and unneeded management UIs.
- Close ports on host and network firewalls after verifying dependencies.
- Retire legacy file transfer or admin protocols once approved replacements are in place.
- Restrict bind addresses to required interfaces; avoid listening on all interfaces unnecessarily.
- Remove unused routes, ingresses, load balancer listeners, and DNS records.
- Remove expired protocol fallbacks or compatibility modes.
- Avoid installing extra services purely for operational convenience when a controlled management channel suffices.

For example, if an application server does not need incoming SMB connections, verify no shares, backup agents, or operational procedures depend on it. Then shut down the service, narrow firewalls, inspect listeners, and verify remaining tasks still work. Blocking only the TCP port at the firewall while leaving the service running preserves configuration risk, wastes resources, and causes confusion during future reviews.

### Managing administrative services

SSH, RDP, WinRM, admin consoles, and control plane APIs usually hold elevated privileges. Ensure:

- Access is permitted solely from bastions, VPNs, or controlled management networks.
- Individual identities, MFA, or appropriate strong authentication are enforced.
- Unnecessary logins, shared accounts, and weak auth methods are disabled.
- Admin groups are restricted, actions audited, and sessions monitored.
- Just-in-time access is used where suitable and revoked upon completion.
- Management channels are separated from application and user traffic.

## 7. Eliminating weak protocol versions and features

A service may need a protocol without needing all legacy versions or features. Review:

- End-of-support versions or versions with known weaknesses.
- Weak cipher suites, key-exchange algorithms, signatures, or hashes.
- Anonymous/guest modes and legacy authentication mechanisms.
- Unneeded compression or extensions that introduce additional risk.
- Uncontrolled downgrade negotiation and fallback.
- Unused HTTP methods, content types, or API versions.
- Management, debug, or discovery features unneeded in production.

Do not choose settings solely by a "latest" label. Consult current standards, client/library/device compatibility, and protocol requirements. Verify configuration on both server and client, as one side can still negotiate weak parameters if the other allows them.

### TLS and transport channel protection

- Prefer supported TLS versions per organizational and platform baselines.
- Disable deprecated SSL and TLS versions per current policy.
- Remove weak cipher suites and insecure options; use maintained crypto libraries.
- Verify certificates, hostnames, chains, and expiries client-side.
- Manage certificate lifecycles, private keys, and rotation workflows.
- Use mTLS when mutual authentication of workloads or partners is required; restrict trust stores and accepted identities.
- Never bypass certificate validation in production to fix connection errors.
- Monitor handshake failures, negotiated versions, and configuration changes.

TLS protects the transport channel according to verified configs and identities; it does not replace API authorization or post-decryption data protection.

## 8. Reducing protocol surface by layer

### 8.1 HTTP, HTTPS, and APIs

- Publish only needed hostnames, listeners, and paths.
- Redirect or retire cleartext HTTP per a structured plan; avoid creating redirect loops or breaking valid callbacks.
- Enable only required HTTP methods per route; reject unsupported methods.
- Remove legacy, debug, verbose health, or admin APIs from public ingresses.
- Use API gateways or reverse proxies to enforce paths, methods, content types, body sizes, and rate limits.
- Configure CORS strictly for required origins; CORS never replaces authentication or authorization.
- Define API versions and sunset dates; do not retain legacy endpoints indefinitely.
- Protect forwarded headers and trust only designated proxies.

### 8.2 SSH, RDP, and WinRM

- Restrict access sources via network policies or firewalls.
- Disable outdated protocol versions and auth methods per baseline.
- Enforce keys or strong authentication, credential lifecycle management, and MFA where supported.
- Restrict port forwarding, clipboard, drive redirection, or sharing features based on operational need.
- Enable auditing, session limits, and anomalous access monitoring.
- Never expose management interfaces directly to the Internet when a secure dedicated management channel exists.

### 8.3 DNS, NTP, and SNMP

- Allow resolvers and authoritative DNS to accept queries per role; disable open recursion unless operating a public resolver.
- Restrict zone transfers to authorized secondary servers and protect record edits.
- Use approved NTP sources; protect configs and monitor clock drift.
- Prefer SNMPv3 with proper authentication and privacy; disable weak SNMP versions where devices support alternatives.
- Restrict management subnets, communities, or credentials; never expose network device management interfaces to user networks.

### 8.4 SMB, NFS, and file transfer protocols

- Disable legacy SMB versions and guest access per baseline.
- Restrict shares, exports, client subnets, and file permissions.
- Never use unencrypted FTP for sensitive data; select approved alternatives like SFTP or equivalent protected transfer mechanisms.
- Restrict service accounts and read/write rights by directory.
- Verify signing, encryption, and authentication per protocol version and system capability.
- Isolate storage networks from user and Internet-facing networks.

### 8.5 Databases, caches, and message brokers

- Bind listeners to required internal interfaces; restrict connection sources.
- Enable appropriate authentication and TLS; disable anonymous or unauthenticated access.
- Use separate roles for applications, migrations, backups, and operations.
- Enable only needed extensions, commands, admin APIs, or protocol features.
- Scope topics, queues, databases, and namespaces by principal.
- Protect control ports, JMX, metrics endpoints, and management consoles.
- Disable legacy protocols or endpoints once consumers migrate.

### 8.6 Containers, Kubernetes, and service meshes

- Expose only needed Services, Ingresses, Gateways, and ports.
- Avoid `hostNetwork` or `hostPort` without explicit justification.
- Restrict Kubernetes APIs and dashboards to management networks/identities.
- Use NetworkPolicies or equivalents to constrain east-west traffic.
- Restrict ports and protocols in service meshes; avoid exposing sidecar admin interfaces.
- Use mTLS between workloads when verifying service identity, while still enforcing service- and resource-level authorization.
- Monitor new ports appearing in manifests or images.

## 9. Network segmentation and trust boundaries

Effective protocol reduction requires controlling who can invoke the protocol. An internal service can still be reached from a compromised workload if the network is overly flat.

Segment by role and trust tier:

- Public ingress reaches solely gateways or services designed for Internet traffic.
- Application tier communicates with data tier solely via needed protocols and ports.
- Management plane occupies a dedicated access zone and uses dedicated admin identities.
- Backups, monitoring, and logging accept connections solely from approved principals or agents.
- Workloads across different tenants or namespaces have restricted east-west traffic.
- Egress reaches solely required dependencies, APIs, and external endpoints; monitor DNS and anomalous outbound connections.

```mermaid
flowchart TB
    I[Internet] --> P[Public ingress / API gateway]
    P --> A[Application zone]
    A --> D[Data zone]
    M[Management network] --> S[Admin services]
    A --> O[Approved external services]
    A -.->|Not permitted| M
    I -.->|Not permitted| D
```

This diagram illustrates the principle only. In real deployments, inspect routes, firewalls, security groups, network policies, proxies, identities, and listeners together. A permissive network rule can nullify disabling an application endpoint if another service on the same port or host remains reachable.

## 10. Protocol downgrades and negotiation

Many protocols negotiate versions, ciphers, compression, or features between client and server. If weak fallbacks are allowed, attackers can force peers into choosing less secure options.

Principles:

1. Define permitted versions and algorithms per baseline.
2. Disable fallback to retired versions or mechanisms.
3. Enable protocol- and library-level downgrade protections where available.
4. Never allow clients to ignore certificate validation or authentication errors to proceed.
5. Check negotiation on both client and server; check whether reverse proxies or load balancers alter policies.
6. Log handshake failures and negotiated versions to spot anomalous clients or servers.
7. Test compatibility with valid clients before retiring old versions.

If a legacy client must remain supported, isolate that flow on a dedicated endpoint or gateway, restricting source, identity, data, and expiration. Avoid weakening system-wide configuration to accommodate one un-upgraded client.

## 11. Practical example: reducing an API's protocol surface

An API service listens on cleartext HTTP on a public port, HTTPS on another port, exposes a debug endpoint, allows superfluous HTTP methods, and retains an old API version for a retired client.

Remediation process:

1. Use inventories and flow logs to identify clients, paths, methods, and timestamps per endpoint.
2. Confirm the business owner of the legacy API and the last valid request timestamp.
3. Migrate active clients onto HTTPS and supported API versions.
4. Restrict HTTP methods per route; reject unnecessary methods.
5. Remove the debug endpoint from production deployments and confirm no auxiliary listeners remain.
6. Place the old API version into sunset, notify consumers, and monitor compatibility errors.
7. After the deadline, disable the old route, update gateway policies, and delete configurations from IaC.
8. Test from the Internet, internal networks, and consumer identities; confirm only approved endpoints remain reachable.

```mermaid
flowchart TD
    A[Inventory endpoints, methods, clients] --> B[Classify needs and owners]
    B --> C[Migrate clients to HTTPS/new API version]
    C --> D[Restrict methods and paths]
    D --> E[Sunset legacy and debug endpoints]
    E --> F[Deploy updated config]
    F --> G[Negative tests and error monitoring]
    G --> H[Remove redundant rules, routes and listeners]
```

Do not delete routes simply because no traffic appeared in one day. Verify periodic jobs, batches, partners, DR, and low-activity consumers before disabling. Keep a rollback plan during transition and set clear exit criteria for exceptions.

## 12. Practical example: narrowing administrative protocols

A server cluster requires SSH solely from a bastion, yet management ports are open to the entire internal network range. Some servers also run RDP despite no Windows operations team using it.

- Identify hosts, owners, OSes, admin accounts, and actual access schedules.
- Check whether automation, backups, monitoring, or emergency support rely on RDP or broad network sources.
- Disable RDP on hosts that do not need it; on hosts requiring RDP, restrict sources and enforce strong authentication.
- Narrow SSH ingress to the bastion or management subnet; use individual identities and auditing.
- Disable weak SSH authentication methods per baseline; manage keys and rotation.
- Test valid access from the bastion and verify denied access from user networks/Internet.
- Verify host listeners, firewall rules, and logs post-change.

Narrowing source access reduces reachability without replacing identity protection. The bastion itself must be hardened, monitored, and granted least privilege.

## 13. Managing compatibility and change

Disabling protocols can disrupt integrations, legacy devices, background jobs, or recovery workflows. Change management should cover:

- Confirmed list of consumers and owners.
- Client/server versions and compatibility posture.
- Testing windows and rollout schedules.
- Success criteria: valid traffic succeeds, invalid traffic is rejected, handshake errors stay within threshold.
- Notification and sunset plans for partners or users.
- Bounded rollback and approver.
- Exceptions specifying network, identity, data scope, and expiry date.
- Updated service catalogs, flow diagrams, baselines, and IaC.

Do not preserve weak protocols indefinitely for an unidentified client. Track down the owner, measure usage, announce upgrade timelines, and enforce clear deadlines. If temporarily unavoidable, isolate that client in a dedicated zone with heightened monitoring.

## 14. Post-reduction testing and verification

Testing must validate the new state in both configuration and live behavior:

| Check | Question | Expected evidence |
|---|---|---|
| Listener inventory | Are redundant services or ports still listening? | Host inspection results and service inventory. |
| Network reachability | Can unauthorized sources still connect? | Test results from approved network zones and flow logs. |
| Protocol negotiation | Can clients pick banned versions or algorithms? | Handshake tests and server/client configs. |
| Authentication | Are unauthenticated or weak-credential connections accepted? | Negative tests and audit logs. |
| Endpoint/method | Do removed routes or methods still respond? | API tests, gateway logs, and route configs. |
| Business compatibility | Do valid consumers continue operating? | Integration tests, error rates, and owner sign-off. |
| Drift | Can configs reopen via deploys or manual edits? | IaC/policy checks and drift alerts. |

Scanning from a single vantage point cannot prove all paths are closed. Test across representative zones such as Internet, user networks, application subnets, and management networks within approved scope. Combine scans with listener and network policy inspection.

## 15. Monitoring and sustaining a minimal protocol surface

Post-reduction, monitor for changes that reintroduce or expand protocols:

- New listeners or ports appearing on hosts, containers, pods, or cloud load balancers.
- Security groups, firewalls, ingresses, or network policies expanding.
- New endpoints, HTTP methods, API versions, or debug routes published.
- Changes to TLS versions, cipher suites, certificates, or trust stores.
- Admin services receiving connections from outside baseline sources.
- New DNS records, service discovery entries, or public IPs created.
- Rising protocol negotiation errors or clients repeatedly requesting fallbacks.
- IaC, image, package, or service config edits re-enabling listeners.

Logs should capture timestamp, asset, source, destination, protocol, observed version if visible, principal, connection outcome, and relevant policy. Avoid logging unneeded payloads or secrets. Define alert thresholds based on service baselines and behavior.

Trackable metrics include unowned listener count, out-of-baseline protocol/version count, public port count, legacy endpoints still receiving traffic, expiring exception count, and time from drift detection to resolution.

## 16. Common mistakes

| Mistake | Why it is dangerous | Improvement |
|---|---|---|
| Closing ports solely on firewalls | Listeners keep running and may be reachable via other network paths. | Inspect and shut down services while narrowing network rules. |
| Disabling protocols without dependency checks | Can break backups, monitoring, DR, or partner integrations. | Inventory consumers, owners, cycles, and test before disabling. |
| Testing solely from the Internet | Weak protocols can still be abused from internal networks. | Test across multiple trust zones and east-west traffic. |
| Retaining all versions for compatibility | Weak clients can force servers to negotiate insecure settings. | Sunset versions, split legacy endpoints, and bound exceptions. |
| Using TLS without certificate validation | Encrypted channels still let clients trust spoofed servers. | Enforce hostname/chain validation and manage trust stores. |
| Assuming internal protocols are always safe | Internal workloads can be compromised or spoofed. | Authenticate workloads, authorize actions, and segment networks. |
| Forgetting admin and metrics endpoints | Auxiliary listeners can leak info or grant high privileges. | Inventory management, health, metrics, and debug interfaces too. |
| Omitting changes from IaC | Weak configurations return on the next deploy. | Update source of truth, baselines, and drift detection. |

## 17. Checklist for reviewing protocol surface reduction

- [ ] Inventoried protocols, versions, listeners, ports, endpoints, and owners.
- [ ] Reconciled declared configurations with observed traffic and business dependencies.
- [ ] Removed unnecessary services, listeners, routes, methods, and features.
- [ ] Administrative protocols are reachable solely from approved networks and identities.
- [ ] Weak versions, algorithms, and auth mechanisms are removed per baseline.
- [ ] TLS and certificates are validated on client/server as required.
- [ ] Negotiation and downgrade fallbacks have explicit policies.
- [ ] Ingress, egress, and east-west traffic are restricted to required flows.
- [ ] Legacy API versions and endpoints have sunset plans and owners.
- [ ] Compatibility exceptions have scope, compensating controls, and expiries.
- [ ] Tested listeners, reachability, handshakes, authentication, and business compatibility.
- [ ] Baselines/IaC and drift monitoring prevent weak configs from returning.

## 18. Self-check

**Scenario 1:** A server has zero traffic on TCP 23 for 30 days. Can Telnet be disabled immediately?

**Suggested answer:** Confirm with the owner, automation, legacy devices, scheduled jobs, DR, and rare cycles first. If no valid need exists, disable the listener, remove the service if appropriate, narrow firewalls, and verify post-change.

**Scenario 2:** An API uses HTTPS exclusively, yet the client ignores certificate errors. Is the channel properly protected?

**Suggested answer:** No. Encryption without verifying server identity lets clients establish channels with spoofed endpoints. Enforce hostname, certificate chain, and trust store validation, rejecting verification failures.

**Scenario 3:** A system must retain a legacy protocol version for one partner. What is an appropriate way to reduce risk?

**Suggested answer:** Isolate a dedicated endpoint or gateway, restrict partner source and identity, allow solely required data/functions, increase monitoring, and set a sunset deadline. Never downgrade system-wide configuration to support one client.

**Applied exercise:** Pick a web service, admin host, or microservice cluster. Inventory at least ten protocols, listeners, endpoints, or negotiation features. For each, record owner, source networks, data, version, authentication, rationale, and usage evidence. Select three redundant or weak items, draft a removal/upgrade plan, design positive and negative tests, and specify alerts to detect their return.

## Conclusion

Reducing the protocol surface starts with knowing precisely what the system listens on and accepts. By disabling redundant services, narrowing access sources, upgrading versions, governing negotiation, and segmenting flows, organizations eliminate entry points and constrain reachable attack paths. Every change must rest on usage evidence, undergo testing with valid consumers, and be sustained via baselines, IaC, and drift monitoring.
