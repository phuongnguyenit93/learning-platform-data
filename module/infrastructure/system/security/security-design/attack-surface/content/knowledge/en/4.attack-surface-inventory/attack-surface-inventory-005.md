# Protocol Inventory

Protocol inventorying is the activity of identifying, recording, and managing the protocols used to transmit information among users, applications, servers, network devices, cloud workloads, and external services. The inventory must show which protocols are used, where, by which components, through which ports or endpoints, and with what versions and security configurations.

In attack surface governance, an open port is only an initial signal. To understand the attack surface, one must determine what protocol the underlying service speaks, whether the protocol is approved, what data traverses it, and which parties can initiate connections. For example, TCP port 443 is commonly used for HTTPS but can serve another protocol; relying solely on port numbers is insufficient to determine the service or protection level.

Protocol inventorying helps detect outdated protocols, unencrypted data transmission, exposed administrative services, weak TLS configurations, undocumented communications, and abnormal connections between trust zones. Results must be linked to assets, owners, data flows, and change processes to prioritize hardening.

## 1. What Is a Protocol and Why Inventory It?

A protocol is a set of rules governing how systems establish connections, exchange messages, authenticate, control flow, and terminate communication sessions. A real-world connection typically uses multiple protocol layers together.

For example, when a browser accesses a web application, the process may include:

1. DNS resolves the domain name to a target address.
2. IP routes packets toward the target network.
3. TCP establishes a transport connection, or QUIC uses UDP in HTTP/3.
4. TLS protects the transport channel and authenticates the server.
5. HTTP exchanges requests and responses at the application layer.

Each layer has distinct characteristics and risks. DNS can reveal service names; IP and routing define connectivity scope; TCP or UDP defines transport behavior; TLS determines data protection in transit; HTTP governs how the application handles requests. A useful inventory must describe sufficient context rather than merely recording a port number.

Protocol inventorying supports these goals:

- Identifying active protocols on each asset and network segment.
- Determining approved protocols, protocols requiring exceptions, and prohibited protocols.
- Detecting legacy versions, weak algorithms, or unencrypted connections.
- Understanding communication flows among clients, servers, internal services, and third parties.
- Identifying administrative protocols reachable from inappropriate zones.
- Supporting network segmentation, firewall policies, hardening, and scoped testing.
- Providing evidence during incident investigations or change reviews.

## 2. Scope of a Protocol Inventory

The inventory should not be limited to common Internet protocols. Depending on the architecture, consider these categories:

| Category | Examples | Items of Interest |
|---|---|---|
| Addressing and routing | IPv4, IPv6, ICMP, routing protocols | Address scope, routability, control messages, and network boundaries |
| Name resolution and network config | DNS, DHCP, NTP | Answer sources, integrity, time synchronization, and spoofing potential |
| Transport | TCP, UDP, SCTP, QUIC | Connection setup, state, timeouts, and service surface |
| Web and API | HTTP, HTTPS, HTTP/2, HTTP/3, WebSocket, gRPC | Version, authentication, encryption, routes, and exchanged data |
| File transfer and sharing | SFTP, FTPS, FTP, SMB, NFS | Encryption, access permissions, version, and sharing scope |
| Administration and monitoring | SSH, RDP, SNMP, WinRM, VNC | Who is permitted to administer, access sources, authentication, and auditing |
| Database and messaging | PostgreSQL protocol, MySQL protocol, TDS, AMQP, MQTT, Kafka protocol | Clients, brokers or databases, encryption, authentication, and permissions |
| Email and collaboration | SMTP, IMAP, POP3, SIP | Relays, authentication, session protection, and data |
| Identity and federation | LDAP, LDAPS, Kerberos, RADIUS, TACACS+ | Trust relationships, authentication, authorization, and credential protection |
| Tunnel security | IPsec, WireGuard, OpenVPN, TLS VPN | Peers, algorithms, advertised routes, and connected network scope |
| Cluster and internal services | Kubernetes API, etcd, service mesh protocols | Administrative scope, workload identities, and control plane segmentation |

The list above is a starting point, not an exhaustive or default list for every environment. The inventory must reflect what actually exists in the architecture. A protocol absent from the sample list still needs recording if the system uses it.

### 2.1. Distinguishing Protocol, Port, and Service

These three concepts are related but not synonymous:

- **Protocol:** rules for exchanging data, e.g., HTTP, SSH, DNS, or PostgreSQL wire protocol.
- **Port:** logical endpoint identifier at the transport layer, e.g., TCP 443 or UDP 53.
- **Service:** the program or function listening and handling connections, e.g., API gateway, SSH daemon, or DNS resolver.

A service may use a non-standard port; multiple protocols may share the same port; a port may be tunneled or proxied to another service. Therefore, record the verified protocol, transport, port, endpoint, and owning service.

Do not guess protocols solely from port numbers. Banners, handshakes, service configurations, logs, and telemetry provide better evidence, though each source has limitations. When evidence is insufficient, mark the status as unknown and continue verification within authorized scope.

## 3. Identifying Protocols in Use

An accurate inventory combines declared data with runtime observation. Common sources include:

- **Asset configurations:** OS configurations, listeners, firewalls, load balancers, ingress, proxies, and service meshes.
- **Infrastructure as Code:** declared security groups, network ACLs, routes, gateways, listeners, and policies.
- **Cloud control plane:** network resources, managed services, endpoints, private links, and flow logs.
- **CMDB and service catalog:** declared owners, environments, purposes, and dependencies.
- **Application configurations:** protocol bindings, TLS settings, database connections, message brokers, and API gateways.
- **Logs and telemetry:** network flows, DNS queries, proxy logs, firewall events, load balancer logs, and service mesh telemetry.
- **Network observation:** packet capture or handshake analysis within approved scope.
- **Discovery scanning:** checking hosts, ports, and services within authorized address ranges under agreed rate and impact limits.

Each source answers a different question. IaC describes desired state; flow logs show observed connection flows; packet capture can clarify the actual protocol but reflects only the collection window and vantage point; the service catalog describes purpose and owner but may be outdated. Cross-check sources to reduce blind spots.

### 3.1. Combining Active and Passive Discovery

Passive discovery observes logs, flows, configurations, and existing traffic without actively sending new connections to targets. This method is useful in sensitive production environments and can detect periodic or intermittent flows.

Active discovery sends probes or checks to assets to determine ports and services. It can uncover listeners that do not generate regular traffic, but requires explicit scope, timing, rate, and approvers. Some OT devices, legacy equipment, or sensitive services can be disrupted by unsuitable probes.

Active and passive results should be tagged with source, timestamp, and confidence level. Observing no traffic should not be treated as conclusive proof that a protocol is no longer in use.

## 4. Normalizing and Profiling Protocols

Protocol names can be recorded in different ways. For example, one team writes HTTPS, another writes HTTP over TLS, while monitoring logs only TLS. Before comparing, normalize names, protocol layers, transports, and versions.

A minimal protocol record should contain:

| Field | Purpose |
|---|---|
| Asset ID | Links to the asset owning the connection |
| Source and destination | Hosts, workloads, subnets, or service identifiers at both ends |
| Direction | Inbound, outbound, or east-west |
| Protocol stack | Application, security, transport, and network protocols when identified |
| Transport and port | TCP, UDP, or other transport; source/destination ports if needed |
| Version | Protocol version or TLS, SSH, SMB, SNMP version |
| Endpoint | Hostname, listener, service, or interface |
| Purpose | Business or technical reason for the flow |
| Data classification | Type of data transmitted |
| Authentication | Peer or client authentication mechanism |
| Encryption | Whether encrypted; relevant version and configuration |
| Owner | Teams responsible for both ends or the flow |
| Approval status | Approved, exception, prohibited, or unknown |
| Evidence | Configuration source, logs, flow records, or verification results |
| Last observed | Most recent observation timestamp |
| Review date | Next scheduled review date |

Not every field can be known immediately. Recording `unknown` or unverified is better than filling in assumptions. For critical flows, record both source and destination owners since accountability may span two different teams.

### 4.1. Example Record

~~~json
{
  "flow_id": "orders-to-db-prod",
  "source_asset": "orders-api-prod",
  "destination_asset": "orders-db-prod",
  "direction": "east-west",
  "application_protocol": "PostgreSQL",
  "security_protocol": "TLS",
  "transport": "TCP",
  "destination_port": 5432,
  "environment": "production",
  "purpose": "read-and-write-order-records",
  "data_classification": "confidential",
  "authentication": "database-service-identity",
  "encryption": "TLS with certificate validation",
  "approval_status": "approved",
  "owner": "team-orders",
  "evidence": ["cloud-flow-log", "database-config"],
  "last_observed": "2026-11-28T08:30:00Z"
}
~~~

This is an illustrative record, not a connection configuration to copy. Do not place passwords, tokens, private keys, or real data payloads in the inventory. Record only the credential type and where credentials are managed.

## 5. Evaluating Protocol Exposure and Risk

A protocol is not automatically dangerous simply because it is common or old. Risk depends on version, configuration, deployment, data, identity, location, and reachability. Protocols must be evaluated in the context of the asset and communication flow.

Key evaluation dimensions:

- **Exposure:** is the protocol open to the Internet, partners, user networks, management networks, or only specific workloads?
- **Version and support status:** is the version still vendor-supported and receiving security updates?
- **Encryption and integrity:** is data protected in transit? Are peers authenticated properly?
- **Authentication:** does it use default credentials, weak passwords, long-lived shared secrets, or insecure mechanisms?
- **Authorization:** do accounts or peers hold permissions exceeding the flow's needs?
- **Data:** does the protocol carry public info, internal data, sensitive data, or credentials?
- **Abuse potential:** can it be abused for scanning, relaying, spoofing, brute force, amplification, or lateral movement?
- **Monitoring capability:** are logs and telemetry sufficient to detect abnormal connections?
- **Dependencies:** are legacy devices, partners, or applications forcing retention of the protocol?

Examples requiring attention:

| Protocol or Configuration | Common Risks | Remediation Direction |
|---|---|---|
| Telnet, unencrypted FTP | Credentials and data can be read in transit | Replace with SSH or encrypted file transfer methods |
| Unprotected HTTP | Content and credentials can be observed or modified | Use HTTPS and appropriate TLS configuration |
| Legacy SSL or TLS versions | Outdated algorithms and mechanisms can weaken the channel | Disable unacceptable versions; use current TLS configurations |
| SSH version 1 or weak configs | Legacy mechanisms, weak algorithms, or unsuitable authentication | Use SSH version 2, supported algorithms, and key management |
| SNMPv1/v2c | Community strings do not provide protection equivalent to modern authentication and encryption | Prefer SNMPv3 with appropriate authentication and privacy |
| SMBv1 | Legacy protocol with a history of weaknesses and propagation risks | Eliminate where possible; strictly isolate if dependencies remain |
| Widely exposed RDP or VNC | Remote management points prone to scanning or credential attacks | Restrict sources, use gateways/VPN or appropriate privileged access and MFA |
| Uncontrolled DNS | Can be abused for spoofing, tunneling, or information leakage | Separate resolvers, control queries, enable logging, and authenticate where appropriate |

The table above provides review guidance, not a conclusion that every deployment of a protocol carries identical risk. Verify actual configurations and compatibility requirements before making changes.

## 6. Inventorying TLS and Transport Protection Configurations

TLS commonly protects HTTPS, APIs, database connections, message brokers, and many other channels. Simply recording "TLS" is not enough. The inventory should capture negotiated versions, certificates, peer authentication, and cryptographic policies at the necessary level of detail.

Items to verify:

- Permitted TLS versions and actually negotiated versions.
- Accepted cipher suites and key exchange groups.
- Certificate chains, hostname validation, expiration, and renewal mechanisms.
- Whether mutual TLS is required for service-to-service or partner flows.
- Whether clients verify server certificates or bypass validation errors.
- Whether HTTP-to-HTTPS redirection and appropriate downgrade protections exist.
- Whether TLS termination occurs at the CDN, load balancer, gateway, or backend; whether the downstream segment is protected.
- How certificate private keys are stored, permissioned, and rotated.

TLS 1.2 and TLS 1.3 are typically the modern versions deployed, though specific selections must follow organizational security baselines and compatibility requirements. Legacy versions should not be enabled broadly just to accommodate an unmanaged client; identify the client, owner, and upgrade plan.

Distinguish termination encryption from end-to-end encryption. If TLS terminates at a load balancer and traffic continues in plaintext to the backend, data can still be observed on the internal network. Internal networks must also be evaluated against trust boundaries, especially when hosting multiple tenants or disparate workloads.

## 7. Classifying Status and Managing Exceptions

The inventory should distinguish approval status from observed status. A flow may be active yet unapproved; an approved protocol may not appear during an observation window.

Statuses that can be used:

- **Approved:** protocol and flow confirmed for a specific purpose, asset, and scope.
- **Approved with exception:** temporarily allowed with conditions, owner, compensating controls, and expiration date.
- **Prohibited:** disallowed by organizational baseline or policy.
- **Unknown:** purpose, owner, or approval status not yet determined.
- **Retired:** flow or protocol revoked with verification evidence.

Exceptions must state the reason, scope, related assets, data, accepted risk, mitigating controls, approver, and expiration date. For instance, a legacy appliance supporting only an unencrypted administrative protocol might receive a short-term exception inside an isolated network with restrictive ACLs, jump-host access, and additional monitoring. Exceptions must have a replacement plan rather than becoming permanent states with no oversight.

When a prohibited or unknown protocol is detected, verify before acting. It may be legitimate traffic lacking documentation, or a misdeployed service. If the protocol creates dangerous exposure, prioritize restriction via approved change or incident response workflows.

## 8. Linking Protocol Inventory to Network Segmentation

An inventory is useful only when it translates into control decisions. Data on sources, destinations, protocols, ports, owners, and purposes can build or review firewall policies, security groups, network ACLs, Kubernetes NetworkPolicies, and service mesh authorization.

A network rule should reflect a specific communication need:

- Which source needs to connect?
- Which destination needs to receive connections?
- Which protocol and port are truly required?
- Is the connection unidirectional or bidirectional?
- Is workload authentication or application-layer encryption needed?
- Which owner confirms the requirement?
- When must it be reviewed or expire?

Avoid overly broad rules such as allowing all protocols from a large subnet to an entire server network without approved justification. Where possible, apply allowlists by service and required flow. Temporary rules should have expiration dates and automated reviews.

Do not turn the inventory into a rigid port list applied uniformly to every environment. A port may be used differently across platforms; base decisions on verified configurations and protocols. Also examine east-west traffic between workloads, as not all risks originate from the Internet.

## 9. Maintaining the Inventory Through Changes

A protocol inventory quickly goes stale if built only once. Every network change, application deployment, new integration, TLS update, or device upgrade can introduce new protocols or flows.

Update the inventory when:

- Creating or deleting assets, listeners, endpoints, or network interfaces.
- Opening or closing ports, or changing firewalls, routes, or security groups.
- Adding integrations, partners, APIs, databases, or message brokers.
- Changing protocol versions, TLS policies, certificates, or ciphers.
- Changing peer identities, authentication methods, or permissions.
- Moving workloads across cloud accounts, subnets, clusters, or zones.
- Decommissioning services, replacing devices, or revoking connections.

Periodically reconcile declared configurations, operational logs, and discovery data to find discrepancies. Classify changes into New, Changed, Removed, Unchanged, or Unknown. Mark `Removed` only with revocation evidence or verification from a trusted source; a log source stopping data delivery does not prove a flow has disappeared.

Critical assets and high-exposure flows should update near real-time upon events. Low-risk flows can be reviewed periodically. Cadence must reflect rate of change, data sensitivity, and consequences of an outdated inventory.

## 10. Process for Handling Abnormal Protocol Findings

When a new, unapproved, or weakly configured protocol is detected, apply this process:

1. **Record evidence:** timestamp, discovery source, source, destination, transport, port, protocol, and confidence level.
2. **Identify assets:** link both endpoints to the service catalog, cloud resources, owners, and environment.
3. **Verify:** check the actual protocol, purpose, consumers, and whether this is legitimate traffic.
4. **Assess risk:** examine exposure, data, authentication, encryption, version, and lateral movement potential.
5. **Select controls:** update records, restrict sources, disable listeners, upgrade versions, enable encryption, or create a time-bound exception.
6. **Coordinate changes:** assess impact on applications, devices, partners, and dependent services.
7. **Verify post-remediation:** confirm configurations, flows, and actual reachability have changed as intended.
8. **Update inventory:** record new status, owner, evidence, review deadline, and final decision.

If findings indicate intrusion activity or potential credential compromise, transition to incident response. The inventory supports investigation by showing legitimate flows, permitted protocols, and abnormal connections requiring inspection.

## 11. Example: Detecting an Unapproved Administrative Protocol

A production application server shows RDP connections from a user subnet. Per architecture, the server should accept administrative connections only from a jump host in the management network. Firewall flow logs show repeated RDP connections established, yet this flow is absent from the catalog.

The operations and security teams execute:

- Identify the server, source subnet, timestamps, and involved accounts.
- Cross-check firewall rules, RDP configuration, and authentication logs.
- Verify which team created the rule and whether a temporary support request existed.
- Assess what data or administrative permissions the connection could reach.
- If no valid need exists, restrict RDP to the jump host, revoke the broad rule, and review involved credentials.
- If a temporary need exists, document an exception with owner, expiration, allowed sources, and monitoring.
- Re-check flow logs and configurations after remediation; update the inventory and evidence.

The key takeaway is that detection is not merely "port 3389 open". Teams must understand the actual protocol, connection source, destination, accountable owner, and business rationale to choose the right action.

## 12. Protocol Inventory Quality Metrics

Track the following metrics:

- **Protocol coverage:** percentage of critical assets or segments with verified protocol data.
- **Flow ownership rate:** active flows with identified source and destination owners.
- **Approved flow rate:** observed flows matching approved status or valid exceptions.
- **Outdated protocol count:** flows using unacceptable versions or configurations.
- **Unencrypted protocol count:** flows transmitting sensitive data without appropriate protection.
- **Time to detect new protocols:** from when a flow appears to when the inventory records it.
- **Time to resolve unknown or prohibited findings:** from detection to verification and remediation.
- **Overdue exception rate:** exceptions not closed or validly renewed past expiration.
- **Reviewed network rule rate:** rules tied to flows confirmed as still required.

Analyze by environment, criticality, network zone, and data type. An increase in protocol count may reflect better observability; inspect coverage, evidence quality, and remaining high-risk flows together.

## 13. Practical Checklist

When creating or reviewing a protocol inventory, check:

- [ ] Are source assets, destination assets, and owners at both ends identified?
- [ ] Are application protocols, security protocols, transport, and ports recorded where identifiable?
- [ ] Are actual protocols distinguished from guesses based on port numbers?
- [ ] Are versions and configurations for TLS/SSH/SNMP or relevant protocols recorded?
- [ ] Are inbound, outbound, and east-west flows identified?
- [ ] Are business purpose and transmitted data types recorded?
- [ ] Are peer authentication, encryption, and certificate verification checked where appropriate?
- [ ] Is the protocol approved or covered by an exception with a clear deadline?
- [ ] Are evidence source, observation timestamp, and confidence level recorded for each entry?
- [ ] Are network rules restricted by source, destination, and actual need?
- [ ] Do retired flows have revocation evidence and no remaining dependencies?
- [ ] Is the inventory updated when configurations or architectures change?

A protocol inventory provides visibility into how assets actually communicate. By recording protocols, versions, transports, endpoints, owners, data, and approval states, organizations can uncover unintended connections, reduce outdated protocols, and build segmentation policies grounded in verified needs. Maintaining the inventory alongside change processes keeps the attack surface controlled across inbound, outbound, and east-west flows.
