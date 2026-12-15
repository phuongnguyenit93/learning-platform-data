# Administrative Protocols and Business Protocols

Within the same network infrastructure, packets can serve very different purposes: an operations engineer logging into a device to modify settings, or an application processing a customer order. Both rely on standard network protocols, yet requirements for **who may access, what actions are allowed, which paths traffic takes, and how events are logged** differ sharply.

Within **SECURITY_NETWORK_SECURITY**, distinguishing administrative protocols from business protocols guides secure network design: segmentation, firewall rules, VPNs, connection authentication, IDS/IPS monitoring, and traffic analysis. The same principles apply when managing DNS, wireless networks, and cloud resources.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish administrative protocols, business protocols, and supporting infrastructure protocols by **actual operational purpose**.
- Relate these protocols to the OSI/TCP-IP models and recognize common default ports.
- Define paths, connection termination points, identities, and least privilege for administrative vs. business traffic.
- Build an inter-zone access matrix, including flows that must be denied.
- Explain why using HTTPS, VPN, or TLS does not automatically make a connection trustworthy.
- Choose logging, traffic analysis, and boundary-testing approaches during rollout or incident investigation.

## 2. Classify by Function, Not Port Number Alone

### 2.1. Administrative Protocols

**Administrative protocols** are used to inspect, configure, operate, or control systems and devices. Examples:

- Administrators use **SSH** to log into servers or network appliances.
- Controllers use **NETCONF over SSH** or **RESTCONF over HTTPS** to read and update device configurations.
- Monitoring systems use **SNMP** to poll metrics or receive alerts from devices.
- Support staff use **RDP** to remotely administer authorized Windows hosts.
- Operations platforms ingest **syslog**, security events, and telemetry across network zones.

These protocols can grant configuration control, expose sensitive internals, or impact the entire infrastructure. Accordingly, administrative traffic typically demands dedicated access zones, strong identity, granular authorization, session auditing, and tight source restrictions.

### 2.2. Business Protocols

**Business protocols** carry requests and data required for an organization's products or operations. Examples:

- **HTTPS** serves websites, REST APIs, mobile apps, or service-to-service calls.
- **gRPC over HTTP/2** handles remote procedure calls between services.
- **PostgreSQL wire protocol** and other database protocols serve business data queries.
- **AMQP** connects message producers and consumers via a message broker.
- **MQTT** streams telemetry from sensors to processing backends, common in IoT.
- **SMTP** delivers workflow emails such as transaction confirmations.

These protocols need dedicated policies for user/service authentication, business-object authorization, data protection, error handling, and anti-abuse controls.

### 2.3. Supporting Infrastructure Protocols and Services

Not all traffic falls neatly into one of those two buckets. **DNS** resolves names, **DHCP** leases network settings, **NTP** synchronizes clocks, and **syslog** ships logs. They support broad operations and often sit across critical security boundaries.

Another group is **control-plane protocols**, such as OSPF or BGP, which exchange routing state. They govern how packets are forwarded without being synonymous with device administration via SSH/NETCONF. Separating these groups avoids confusing routing flows, management flows, and application data flows.

> **Classification rule:** Ask "What action does this connection perform, and on which resource?" before asking "Which protocol or port does it use?" HTTPS on port 443 could be a customer storefront, an internal API, or an admin control panel.

## 3. Position in the OSI Model

The OSI model offers a multi-layer lens for inspecting a connection. It helps place safeguards at the right layer, though OSI itself does not label services as "administrative" or "business."

| OSI Layer | Examples | Security Questions to Ask |
| --- | --- | --- |
| L7 – Application | SSH, HTTP(S), SNMP, SMTP, MQTT, database protocols | Are the commands, API calls, data, and app permissions valid? |
| L6 – Presentation | Encryption, formatting, data encoding; often embedded in modern protocols | Is data encrypted and parsed safely? |
| L5 – Session | Establishing and maintaining logical sessions; not always a distinct layer in TCP/IP | Which identity owns the session, and how does it expire or get revoked? |
| L4 – Transport | TCP, UDP, QUIC over UDP | Who is allowed to initiate connections to which service port? |
| L3 – Network | IPv4/IPv6, routing, IPsec where deployed | Do subnets or workloads have routes and permission across boundaries? |
| L2 – Data Link | Ethernet, VLANs, Wi-Fi, link access controls | Are link domains properly separated and network access authenticated? |
| L1 – Physical | Cabling, radio waves, physical ports | Are there physical access or rogue plug-in risks? |

In practical TCP/IP stacks, HTTP, SSH, SNMP, and similar application protocols are grouped under the **application layer**; TLS is not a rigid, standalone OSI layer. Layer classification aids reasoning, while exact enforcement points depend on technology.

For example, an L3/L4 firewall can block TCP 22 from the Internet. However, if both an admin API and a business API use HTTPS on 443, inspecting IPs and ports alone cannot identify the **user, endpoint, and action**. That requires gateways, identity authentication, L7 authorization, and application logging.

## 4. Common Administrative Protocols

Ports in this table are **common defaults**, not mandatory rules across all systems. Services may listen on custom ports or sit behind proxies.

| Protocol / Service | Common Transport & Port | Purpose | Recommended Controls |
| --- | --- | --- | --- |
| SSH | TCP 22 | CLI access, command execution, file transfer via SFTP | Keys or strong auth; source limits; logging; access via bastion where appropriate |
| NETCONF over SSH | TCP 830 | Read/modify device configuration using data models | Machine/admin identity, operation-level authz, change auditing |
| RESTCONF | HTTPS, typically TCP 443 | Manage device config/state via API | Valid TLS, authentication, resource authorization, API logs |
| SNMP | Typically UDP 161 (poll), UDP 162 (trap) | Collect metrics, status, and event alerts | Prefer SNMPv3 with authentication and encryption (authPriv) |
| RDP | Commonly TCP/UDP 3389 | Remote desktop control of Windows hosts | Controlled access channel, NLA/strong auth, restricted user groups |
| WinRM | Commonly HTTP 5985 or HTTPS 5986 | Remote Windows administration | Strong authentication, prefer protected channel, source restrictions |
| Syslog | UDP 514; syslog over TLS typically TCP 6514 | Ship event logs to central collector | Transport encryption, receiver authentication where supported, source limits, storage governance |

**Note on SNMP:** SNMPv1/v2c use *community strings* and lack protection comparable to SNMPv3 authPriv. Changing a community string does not replace encryption. If legacy versions must remain temporarily, isolate transport paths and tightly restrict allowed sources while planning upgrades.

**Note on syslog:** Syslog transports operational/observability logs without granting device control. Log flows normally run **device → log collector**, whereas SNMP polling runs **monitoring → device**. Reversing the allowed direction breaks monitoring or opens unnecessary access.

## 5. Common Business Protocols

| Protocol / Service | Common Transport & Port | Business Examples | Recommended Controls |
| --- | --- | --- | --- |
| HTTPS | HTTP/1.1 or HTTP/2 over TLS on TCP 443; HTTP/3 over QUIC/UDP 443 | Web, REST APIs, payments, internal services | Properly configured TLS, authentication, per-request authorization, API anti-abuse |
| gRPC | Commonly over HTTP/2, often TLS/TCP 443 or custom port | Internal service calls | Workload identity, mTLS where appropriate, method-level authorization |
| PostgreSQL | Default TCP 5432 | Application database queries | Permit only authorized app hosts; TLS if needed; least-privilege DB accounts/SQL rights |
| MySQL | Default TCP 3306 | Application reads/writes | Source restrictions, protected connections, in-DB privilege separation |
| AMQP 0-9-1 | TCP 5672; over TLS typically 5671 | Order queues, event publishing | TLS, per-service accounts, queue/exchange publish/consume permissions |
| MQTT | TCP 1883; over TLS typically 8883 | Devices streaming sensor telemetry | Device authentication, encryption, topic-level publish/subscribe permissions |
| SMTP | TCP 25 server-to-server; 587 submission; 465 implicit TLS submission | Confirmation emails, system alerts | Prevent unauthorized relay, authenticate at submission, encrypt per policy |

Some protocols serve **both purposes** depending on context. HTTPS can front a firewall admin UI; SSH/SFTP can drive a governed business file-exchange pipeline; MQTT can carry both sensor telemetry and device control commands. Classification must weigh calling account, target resource, privilege level, and exact operation.

Never infer "TCP 443 is safe" or "a TLS-protected protocol needs no other controls." TLS mainly secures transport and authenticates endpoints per configuration; it **never decides** whose orders a user may view or whether an API may alter device configs.

## 6. Separating Admin and Business Flows in Network Architecture

Consider an enterprise running an e-commerce app and infrastructure management systems. Zones serve distinct roles:

- **Public/DMZ:** reverse proxies, web gateways, public ingress endpoints.
- **Application:** APIs and order-processing services.
- **Data:** business databases.
- **Management:** bastions, management platforms, monitoring servers, orchestrators.
- **Network devices:** managed firewalls, switches, routers, and Wi-Fi gear.

~~~mermaid
flowchart TB
    U["Customers / Internet"] -->|"HTTPS:443"| W["Public/DMZ: Web gateway"]
    W -->|"HTTPS API:8443"| A["Application: Order API"]
    A -->|"PostgreSQL:5432"| D[("Data: Order DB")]

    O["Operations Staff"] -->|"VPN / ZTNA + MFA"| B["Management: Bastion"]
    B -->|"SSH:22 / NETCONF:830"| N["Router / Switch / Firewall"]
    B -->|"SSH:22 (per role)"| S["Application Servers"]
    N -->|"Syslog TLS:6514"| L["Management: Log collector"]
    M["Management: Monitoring"] -->|"SNMPv3:161"| N
~~~

The diagram depicts **approved logical flows**, not a requirement that every box be a separate physical appliance. In practice, firewalls, ACLs, security groups, routing, and workload controls collaborate to enforce policy.

Business flows travel from gateway to API and database. Admin paths start from an operations identity, pass through a hardened access point, and reach only authorized hosts or devices. Co-locating an API and an SSH daemon on the same server **does not mean** API clients may SSH into that host.

### 6.1. Example Allow/Deny Flow Matrix

| Initiating Source | Destination | Protocol / Port | Decision | Conditions |
| --- | --- | --- | --- | --- |
| External customer | Web gateway | HTTPS / TCP 443 (or HTTP/3 if supported) | Allow | Published public endpoints, L7 API controls |
| Web gateway | Order API | HTTPS / TCP 8443 | Conditional allow | Service authentication, only required APIs |
| Order API | Order DB | PostgreSQL / TCP 5432 | Conditional allow | Identified API source; DB account has business-only privileges |
| Authorized ops staff | Admin access point | Configured VPN/ZTNA | Conditional allow | MFA, identity, and device posture per policy |
| Bastion | Authorized router/switch | SSH / TCP 22, NETCONF / TCP 830 | Conditional allow | Session recorded, role-appropriate account privileges |
| Monitoring | Monitored device | SNMPv3 / UDP 161 | Conditional allow | Monitoring account only, SNMPv3 authPriv |
| Network device | Log collector | Syslog over TLS / TCP 6514 | Conditional allow | Approved collector only; protected transport |
| Internet | Network device / bastion | SSH, RDP, NETCONF | Deny | Admin interfaces not publicly exposed |
| Web gateway / API | Network device | SSH, SNMP, NETCONF | Default deny | No business justification |
| Internet / DMZ | Order DB | Database protocols | Deny | No bypassing the application tier |

The matrix specifies **connection initiation direction**. On stateful firewalls, return packets for valid sessions are handled via connection state. Protocols opening secondary connections or custom callbacks must be modeled by actual behavior rather than assuming arbitrary bidirectional initiation.

### 6.2. Illustrative Policy Model

The YAML below is a **vendor-neutral policy description**, not a config file to load directly onto a firewall:

~~~yaml
defaultAction: deny
flows:
  - id: customer-web
    source: public-clients
    destination: dmz/web-gateway
    protocol: tcp
    port: 443
    purpose: business
    action: allow

  - id: web-to-order-api
    source: dmz/web-gateway
    destination: app/order-api
    protocol: tcp
    port: 8443
    purpose: business
    requirements: [service-authentication, api-authorization]
    action: allow

  - id: bastion-to-network-device
    source: management/bastion
    destination: network-devices/approved-targets
    protocol: tcp
    port: 22
    purpose: administration
    requirements: [strong-authentication, least-privilege, session-audit]
    action: allow

  - id: monitoring-to-network-device
    source: management/monitoring
    destination: network-devices/approved-targets
    protocol: udp
    port: 161
    purpose: monitoring
    requirements: [snmpv3-auth-priv]
    action: allow
~~~

**A port is a network filter condition, not proof of function.** When implementing, map labels to real IPs, workload identities, or policy objects; verify routing paths; and enforce authentication/authorization inside the target application or device.

## 7. Securing Administrative Protocols

### 7.1. Use Dedicated, Controlled Management Paths

Separate administrative access from business user paths using management VLANs/subnets, bastions, VPN or ZTNA, dedicated security groups, host firewalls, and centralized authentication. Only authorized identities and devices should reach management interfaces.

**Out-of-band management** uses an independent path isolated from production service networks, helpful during infrastructure outages. However, an isolated management network still requires authentication, authorization, and monitoring; physical separation does not make it automatically secure.

### 7.2. Authentication, Authorization, and Privilege Management

- Enforce MFA on administrative entry points where possible; avoid shared accounts and tie actions to individual operators.
- Prefer SSH keys or strong auth mechanisms; protect keys and credentials, and revoke immediately when access ends.
- Scope commands, target device groups, and configuration permissions to job duties; limit root/superuser logins.
- Protect certificates, API keys, and automation controller secrets; never store them in source code or logs.
- Record change requests, acting accounts, timestamps, target devices, and task outcomes.

An encrypted SSH connection can still cause severe damage if a privileged account is compromised. Encryption protects the transport; **authorization and auditing** govern actions taken over that channel.

### 7.3. Attack Surface Reduction

Disable unused management services; never expose SSH, RDP, or admin UIs directly to the Internet without strict justification and matching controls. Prefer modern protocols and auth modes, apply patches, restrict source IPs, and avoid leaving legacy and modern management protocols enabled side by side unnecessarily.

For Wi-Fi, traffic on guest SSIDs must be isolated from AP/controller management interfaces. In cloud environments, protect **cloud management APIs** with IAM, strong authentication, resource-level authorization, activity logs, and organizational policies. Because cloud control APIs are often HTTPS-reachable over the Internet, a private management subnet alone **cannot** govern full cloud administrative privileges.

## 8. Securing Business Protocols

### 8.1. Application-Layer Authentication and Authorization

In an order API, a client's ability to establish HTTPS to the server does not entitle it to view or edit someone else's orders. Applications must authenticate callers and check **permissions per resource and action**. Internal services also need distinct identities; a host inside the application zone must never be implicitly trusted.

For databases, application accounts should carry only required privileges, use protected connections, and never run daily business workloads as DB admins. For message brokers, restrict publish/subscribe rights per queue, topic, or business scope.

### 8.2. Data Protection and Anti-Abuse

Prefer TLS with strict endpoint verification, certificate lifecycle management, and hardened cipher settings. Enforce request rate and size limits; validate input, keep secrets out of logs, and monitor auth/authz failures. Deploy WAF or API protection where appropriate while keeping core business logic checks inside the application.

For UDP-based or long-lived protocols like MQTT, enforce resource caps, session governance, per-device credentials, and device-compromise containment. These controls complement firewalls and IDS/IPS.

### 8.3. Segmentation Between Business Services

Do not open the entire application zone to the data zone. Allow only workloads needing DB access to reach exact target IPs and ports, while the DB verifies identity and permissions. **Microsegmentation** governs east–west traffic between workloads, even within the same virtual network or cluster.

## 9. Traffic Analysis and Monitoring Across Both Groups

To evaluate any connection, identify **who initiated it, target, protocol, timestamp, and intended purpose**. Common telemetry sources include flow logs, firewall logs, VPN/ZTNA logs, DNS logs, IDS/IPS alerts, auth logs, and application logs.

| Observed Indicator | Possible Interpretation | Additional Verification |
|---|---|---|
| Web server initiates TCP 22 to multiple network devices | Possible admin-path scanning or misconfiguration | Check allowlisted flows, source identity, firewall logs |
| Repeated SSH failures from user subnet to bastion | Mistyped passwords, broken automation, or brute force | Inspect account, source IP, MFA, timestamps |
| Monitoring suddenly polls SNMP on unfamiliar devices | Monitoring config change or credential abuse | Compare asset inventory, change calendar, UDP 161 targets |
| Order API triggers sudden spike in DB queries | Real traffic surge, app bug, or API abuse | Correlate API logs, DB metrics, DB user, query patterns |
| Large surge in outbound HTTPS data | Legitimate transfer or data exfiltration | Identify destination service, identity, volume, app behavior |
| Network appliance stops shipping logs to collector | Link/config fault or log tampering | Check collector health, routes, certs, local device logs |

Port numbers offer **coarse filtering**, never conclusive traffic classification: TCP 443 could be an admin API, business API, or another app; traffic may traverse NAT, proxies, or encryption. IDS/IPS and analysts must combine metadata, identities, asset context, and L7 logs to cut false positives.

### Example Packet-Analysis Filters

In Wireshark, these display filters help inspect **authorized captures**:

~~~text
tcp.port == 22
tcp.port == 830
udp.port == 161 || udp.port == 162
tcp.port == 5432
tcp.port == 443 || udp.port == 443
~~~

These are port-based filters, **not reliable identifiers of protocol or intent**. For instance, TLS hides request content; verifying what admin command ran or which API resource changed requires reading endpoint logs. On production infrastructure, packet capture must follow authorized scope and data-protection policies.

## 10. Risk Analysis Scenarios

### 10.1. Compromised Application Server

Suppose an attacker exploits an API inside the application zone and attempts SSH connections to routers and databases.

**Path to routers:** app → network management policies must deny SSH, NETCONF, SNMP, and admin protocols unless explicitly justified. IDS/IPS or flow logs can alert when an app server contacts management ports unexpectedly.

**Path to DB:** the API may still be permitted TCP 5432 for business work. Thus, firewalls alone do not remove risk; DB accounts need least privilege, the API must enforce authorization, and anomalous queries must be monitored.

**Lesson:** one compromised host can pivot toward both admin and business paths; each path needs separate network boundaries and identity/action controls.

### 10.2. Stolen Operations Account

An account authorized to SSH into servers or alter firewall rules poses major risk even when business networks are segmented. Mitigate with MFA, role-based access, individual accounts, recorded sessions, just-in-time privilege limits, and rapid revocation. Sensitive changes may require operational peer approval.

### 10.3. Accidentally Exposed Admin Interface

A deployment team might open TCP 443 from the Internet to an admin UI simply because "it uses HTTPS." Detect this by inventorying TLS termination points, hostnames, API routes, system owners, and access policies; test whether management endpoints are reachable outside approved boundaries. Remediate by restricting admin access by identity and source while keeping business endpoints public.

## 11. Design and Configuration Verification Process

Use this process when building systems or reviewing changes:

1. **Inventory services:** list actual protocols, ports, target hosts, callers/workloads, data, and privilege levels. Never classify solely by port name.
2. **Tag functions:** label each flow as business, administrative, observability/infrastructure, or control plane. Split permissions by action for dual-use protocols.
3. **Map trust zones:** mark public, DMZ, application, data, management, network devices, and intersections including VPN/cloud.
4. **Build allow/deny matrix:** open only necessary paths, recording owner and purpose; enforce default-deny for unlisted flows.
5. **Verify enforcement points:** confirm network routes traverse firewalls/security groups/host firewalls as designed; also verify L7 auth and authz.
6. **Positive testing:** confirm legitimate business flows, authorized admin access, monitoring, and log shipping work.
7. **Negative testing:** within authorized test scope, attempt forbidden admin ports from business hosts, and direct DB or admin access from outside.
8. **Observe and audit:** retain allow/deny, auth, and admin action logs; verify alerts on unexpected paths; review stale rules and temporary exceptions.

Example test cases for Section 6's architecture:

| Scenario | Expected Outcome |
| --- | --- |
| Customer accesses HTTPS web gateway | Succeeds for valid requests |
| Web gateway calls business API with valid identity | Succeeds within granted permissions |
| Unprivileged staff attempts SSH to router | Denied and logged for review |
| Order API attempts NETCONF to network device | Blocked as unpermitted flow |
| Monitoring sends valid SNMPv3 query to managed device | Returns authorized metrics |
| Network device ships syslog over TLS to collector | Collector receives events over protected channel |
| Internet connects directly to DB or internal server SSH | Denied |

If a test fails, isolate whether the cause lies in routing, firewall, certificates, authentication, authorization, or the application. **TCP connection success** does not mean **the action is authorized**; conversely, a network drop does not prove the backend app is securely configured.

## 12. Self-Check Questions

1. A system uses HTTPS 443 for both a public website and a device admin portal. Why can't port numbers determine policy?
2. Do SNMP polling and syslog forwarding share the same connection initiation direction? If not, how does that affect firewall rules?
3. Why restrict SSH from the application zone to network devices even if the app needs Internet access to serve customers?
4. An API has valid TLS and TCP 443 open in the firewall. What controls are still needed to stop users from reading each other's data?
5. In the cloud, why is IAM control over resource-management APIs needed even with a dedicated management network?
6. Should DNS and BGP traffic both be labeled device-management protocols? Explain each protocol's function.

**Answer hints:** (1) L7 functions, identities, and permissions differ; (2) SNMP polling runs monitoring → device UDP 161, while syslog normally runs device → collector; (3) limits lateral movement and infrastructure tampering if an app host is compromised; (4) user auth, object-level authz, API controls, and logging; (5) cloud management APIs rely on cloud identity/policy and can be reached outside internal network paths; (6) DNS provides name resolution, BGP is a control-plane routing protocol—distinct from SSH/NETCONF administration.

## 13. Key Takeaways

- **Purpose and privilege level** determine whether a flow is administrative or business; port numbers are just one technical signal.
- **Management networks need protection independent of service networks.** Identity control, authorization, and admin auditing are central.
- **Business protocols also need defense in depth.** Firewalls, TLS, service auth, and object-level checks protect different layers of the same connection.
- **Accurate traffic classification aids anomaly detection.** For instance, a web server contacting switch NETCONF ports signals an issue to investigate.
- **OSI helps ask the right questions at each layer.** Concluding security requires combining network path, port, identity, application action, and live observational evidence.
