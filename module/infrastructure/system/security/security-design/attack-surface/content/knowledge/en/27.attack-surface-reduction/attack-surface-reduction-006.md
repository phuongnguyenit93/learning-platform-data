# Restrict network exposure

Within module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, this lesson belongs to the chapter **Attack surface reduction**. It covers how to reduce the number of systems, ports, protocols, and network paths reachable externally or from unnecessary zones. Every network-accessible service is a potential entry point. Limiting exposure reduces the likelihood of scanning, exploitation, lateral movement, and unauthorized access to critical assets.

## 1. What is network exposure?

**Network exposure** is the degree to which an asset or service can be reached over a network, considering connection sources, addresses, ports, protocols, routes, and access policies. A service may be exposed publicly to the Internet, opened only within an internal network, restricted to a specific subnet or workload, or accessible solely through a controlled administrative channel.

Exposure is not determined solely by whether a host has a public or private address. A service using a private address can still be accessed by many internal workloads if routing and firewalls are overly permissive. A public endpoint may be protected by a gateway and authentication, yet still warrants evaluation on whether it truly needs to be public.

Common sources of network exposure include:

- TCP/UDP listeners, management ports, debug interfaces, and default services.
- Public IPs, load balancers, NAT, port forwarding, and Internet routes.
- API gateways, reverse proxies, ingress controllers, and webhook endpoints.
- Security groups, firewall rules, network ACLs, and Kubernetes NetworkPolicies.
- SSH, RDP, database consoles, orchestration dashboards, and control planes.
- Egress from workloads to the Internet, cloud services, or partner networks.
- IPv4, IPv6, DNS records, subdomains, and temporary endpoints.

The objective is exposing only services and connection paths required for business operations, with explicit allowed sources and permissions.

## 2. Why restrict exposure?

Attackers typically begin by discovering reachable addresses, ports, services, and versions. A service that does not need public exposure yet remains open can disclose information, allow password guessing, enable vulnerability exploitation, or act as a pivot into the internal network.

| Unnecessary exposure | Risk |
|---|---|
| SSH/RDP open to the entire Internet | Password guessing, management service exploitation, or abuse of leaked credentials |
| Broadly open database listener | Direct data access or database engine exploitation attempts |
| Public admin dashboard | Takeover of administrative accounts and system configuration changes |
| Public debug or metrics ports | Leakage of stack traces, environment variables, topology, or operational data |
| Overly broad east-west traffic | Compromised workloads can move laterally to other services |
| Unrestricted egress | Malware or compromised services can contact C2 and exfiltrate data |
| IPv6 lacking parity with IPv4 policies | Bypass of firewalls or rules applied solely to IPv4 |
| Unrevoked DNS and legacy endpoints | Unowned resources remain accessible or susceptible to takeover |

Reducing exposure does not replace authentication, authorization, patching, or monitoring. It serves as a layer that shrinks entry paths and limits reachability when a component is compromised.

## 3. Inventorying assets and network listeners

Before modifying firewalls, know which services are listening, who owns them, and which flows are required. Combine cloud inventories, load balancer configurations, DNS, firewalls, service discovery, Kubernetes, host agents, and authorized scan results to determine actual exposure.

For each endpoint or listener, record:

| Field | Content |
|---|---|
| Asset / service | Name of asset and service owning the listener |
| Address and family | Public/private IP, hostname, IPv4/IPv6 |
| Protocol and port | TCP, UDP, HTTP(S), SSH, or other protocol |
| Exposure zone | Internet, partner, corporate, application, data, or management |
| Allowed sources | CIDRs, security groups, identities, or workloads allowed to connect |
| Destination | Receiving service, process, pod, host, or database |
| Business purpose | Reason it must remain open and accountable owner |
| Authentication | Authentication mechanisms at network and application layers |
| Owner and review date | Accountable owner and most recent review date |
| Evidence | Rules, routes, listeners, DNS records, and verification results |

Pay special attention to temporary assets such as preview environments, test servers, container services, old load balancers, and public IPs still attached to inactive resources. Such assets are often missed when provisioning and teardown workflows omit inventory updates.

## 4. Designing network zones and allowed flows

Segment the network by function and asset sensitivity. A reference model includes an Internet/edge zone, application zone, data zone, and management zone. Open only required flows between zones.

```mermaid
flowchart TB
    I[Internet] -->|HTTPS 443| E[Edge / WAF / Load balancer]
    E -->|Required APIs only| A[Application subnet]
    A -->|DB port from app identity| D[(Database subnet)]
    M[Admin via ZTNA / VPN / Bastion] -->|Authenticated management| G[Management plane]
    G -->|Restricted ports and sources| A
    G -->|Approved admin privileges| D
```

In this model, the Internet does not connect directly to the database. Only the edge receives public HTTPS; applications accept traffic only from the edge or approved services; databases accept connections only from workloads requiring access. Management channels traverse a dedicated path with strong authentication, auditing, and restricted privileges.

For each flow, specify source, destination, protocol, port, workload identity, purpose, and owner. Avoid `any-to-any` rules or opening an entire subnet when only one service needs connectivity. Use security groups or workload identities as sources when supported by the platform, because IP addresses can change with autoscaling.

## 5. Restricting Internet ingress

### Expose only necessary endpoints

Place public services behind an appropriate load balancer, reverse proxy, WAF, or API gateway. Publish only required hostnames and ports. Administrative, debug, metrics, and database interfaces should stay on private networks or be accessed via controlled management channels.

Do not assign public IPs to workloads without a clear requirement. Use private subnets and controlled routing for backends. When public endpoints are required, specify allowed request types, size limits, timeouts, rate limits, and enforce application-layer authentication.

### Default deny and source allowlists

Firewall policies should default to denying undeclared traffic. Allow only required sources and ports. For administrative access, prefer ZTNA, VPN, or bastions enforcing MFA, auditing, and per-user privileges. If IP allowlists are used, manage address ranges with owners and review expiries; avoid unmanaged temporary ranges.

### Close default listeners and services

Disable unused services, remove debug ports, restrict binding to loopback or required interfaces, and ensure containers do not publish unintended ports. Inspect both listening processes and network rules: closing a firewall while keeping redundant services active creates risk if rules later change.

## 6. Restricting internal and east-west traffic

An internal network does not mean every workload is trustworthy. If a web server is compromised, attackers may attempt connecting to databases, caches, message brokers, metadata endpoints, or the control plane. East-west segmentation reduces lateral movement.

Measures include:

- Segmenting subnets, security groups, or network segments by role and sensitivity.
- Using Kubernetes NetworkPolicies to restrict pod-to-pod traffic by namespace, label, and port where supported by the CNI.
- Allowing only verified service accounts or workload identities to call required services.
- Restricting administrative ports and control protocols across zones.
- Separating dev, test, staging, and production environments; disallow cross-environment connections by default.
- Restricting access to metadata services and control planes from workloads that do not need them.

Network policy is one layer of control. Services still require peer authentication, resource-level authorization, and application-layer data protection. Do not rely solely on IP addresses as proof of identity.

## 7. Controlling egress and outbound traffic

Egress is traffic initiated from a system or workload outward. Without restrictions, a compromised workload can download payloads, contact command-and-control servers, exfiltrate sensitive data, or invoke unauthorized APIs.

Design egress by purpose:

- Allow workloads to reach only required services and hostnames.
- Use centralized egress gateways, proxies, or firewalls to enforce policy and log traffic.
- Restrict DNS resolvers, monitor anomalous queries, and prevent arbitrary DNS server access where appropriate.
- Block connections to loopback, link-local, metadata endpoints, and unauthorized internal networks.
- Separate permissions among dependency downloads, telemetry shipping, partner API calls, and general Internet access.
- Monitor anomalous outbound traffic by destination, port, duration, volume, or frequency.

If the application fetches user-supplied URLs, enforce SSRF controls at both application and network layers. Hostname allowlists must combine post-DNS-resolution IP checks, safe redirect handling, scheme/port restrictions, timeouts, and blocking internal addresses. Egress policies mitigate impact if application checks are bypassed.

## 8. Protecting IPv4, IPv6, DNS, and cloud services

Never assume IPv4 rules automatically cover IPv6. Inventory both address families, route tables, security groups, network ACLs, host firewalls, and listeners. If IPv6 is unused, disable or restrict it per platform policy; if used, apply parity rules and test independently.

Review public and internal DNS records: A, AAAA, CNAME, wildcards, legacy records, and subdomains pointing to deleted resources. When retiring services, revoke associated records, certificates, listeners, and public IPs. Avoid leaving hostnames pointing to unmanaged services.

In the cloud, inspect simultaneously:

- Public IPs and public access configurations of load balancers, VMs, container services, and databases.
- Security groups, firewall rules, network ACLs, route tables, NAT gateways, and peering.
- Private endpoints, service endpoints, and cross-account/project access.
- Kubernetes ingresses, service types, node ports, host networks, and CNI policies.
- Metadata services, control planes, management consoles, and auto-provisioned endpoints.

Configurations can be reopened by autoscaling, deployment manifests, or Infrastructure as Code. Therefore, update the managed configuration source rather than making manual changes solely on a single instance.

## 9. Remote administrative access and control plane

Administrative access can lead to altering firewalls, routes, secrets, workloads, or data. Avoid making SSH, RDP, database consoles, hypervisor dashboards, or Kubernetes APIs public without exceptional justification and controls.

Management channel design should include:

- Approved ZTNA, VPN, or bastions as centralized entry points.
- MFA and individual identities; avoid shared accounts.
- Temporary or just-in-time access for sensitive operations.
- Session recording, command logging, or audit events per policy.
- Source, destination, and port restrictions; separate administrative channels from application traffic.
- Offboarding procedures to revoke access when staff or contractors finish assignments.

Protect the control plane as a high-value asset. Permit only approved pipelines and operators to access management APIs; protect credentials, certificates, and control endpoints with dedicated policies.

## 10. Example: reducing exposure of a web application

Suppose an application consists of a frontend, API, worker, database, and admin dashboard. Initially, the VMs, database, and dashboard all had public IPs, and multiple ports were open to the entire Internet for operational convenience.

Redesign steps:

1. Keep only the public load balancer at the edge with HTTPS 443.
2. Place the API, worker, and database in private subnets; remove public IPs from these workloads.
3. Allow only the load balancer to connect to the API on the defined application port.
4. Allow only the required API and worker to connect to the database on the database port; workers do not need direct Internet access.
5. Move the admin dashboard to the management network requiring ZTNA/VPN plus MFA.
6. Set up an egress gateway so the API calls only approved external services and workers reach only required queues and storage.
7. Update IaC, routes, DNS, and security policies; then retest external public exposure and internal flows across every zone.

Conceptual policy example:

```text
INGRESS:
  internet -> edge-load-balancer : TCP/443 ALLOW
  edge-load-balancer -> api      : TCP/8443 ALLOW
  admin-ztna -> management       : approved ports ALLOW
  any -> database                : DENY

EAST_WEST:
  api -> database                : TCP/5432 ALLOW
  worker -> database             : TCP/5432 ALLOW (only required tables/role)
  api -> queue                   : broker port ALLOW
  worker -> queue                : broker port ALLOW
  other workload -> database    : DENY

EGRESS:
  api -> approved-provider       : TCP/443 ALLOW
  worker -> internet             : DENY
  any -> metadata endpoint       : DENY unless explicitly required
  other outbound                 : DENY by default
```

This is an illustrative example, not a ready-to-apply configuration. Ports, sources, destinations, and egress needs must be verified against actual architecture. If workers need to fetch artifacts or call external services, grant a scoped flow rather than broad Internet access.

## 11. Deploying changes and avoiding disruptions

Changing network policies can disrupt valid services. Before applying changes, collect a traffic baseline, identify dependencies, owners, and business flows. Test policies in audit/observation mode or staging if supported by the platform. Roll out per workload group, monitor connection errors, and maintain a controlled rollback plan.

Never keep temporary rules indefinitely. Every exception requires a reason, owner, specific source/destination/port, compensating controls, and expiration date. When services change, delete unneeded rules and update flow diagrams.

Manage configurations in Infrastructure as Code and review changes like code. Use policy-as-code to detect unapproved `0.0.0.0/0` or `::/0` rules, public databases, public administrative ports, and unrestricted egress. Alert on drift when actual configurations diverge from desired state.

## 12. Testing and monitoring network exposure

Test from multiple vantage points: Internet, corporate network, application subnets, data subnets, and management networks. Scenarios to verify:

1. Perform scoped scans of authorized addresses and hostnames to confirm only approved public listeners appear.
2. Attempt accessing databases, caches, brokers, and dashboards from the Internet; connections must be blocked.
3. Attempt east-west access from unrelated workloads; network policies and authorization must deny it.
4. Verify SSH/RDP and control planes are accessible solely via approved management channels.
5. Verify IPv4 and IPv6 enforce parity policies with no overlooked listeners or routes.
6. Verify legacy DNS records, public IPs, load balancers, and endpoints after service removal.
7. Test egress to unauthorized hostnames, ports, and IPs; confirm DNS and proxy policies are enforced.
8. Simulate a compromised workload in a test environment and assess connectivity to other systems.
9. Modify IaC or deployment manifests to open out-of-policy ports; pipelines must warn or block.
10. Audit expired exceptions and detect configuration drift.

Track metrics such as public listener count, overly broad rule count, unowned public IPs, denied connections, anomalous egress, security group changes, and exception resolution time. Combine flow logs, firewall logs, DNS logs, cloud audits, and inventories to pinpoint source, destination, port, principal, and timestamp.

## 13. Checklist for restricting network exposure

- [ ] Inventoried listeners, hostnames, IPs, protocols, ports, and owners.
- [ ] Only services with clear business justification are public.
- [ ] Databases, caches, brokers, dashboards, and control planes reside in appropriate zones.
- [ ] Ingress enforces default deny and allowlists required sources/destinations/ports.
- [ ] East-west traffic is segmented by workload and sensitivity.
- [ ] Egress is restricted per requirement; SSRF and metadata endpoint controls are in place.
- [ ] IPv4, IPv6, DNS, routes, and public IPs are inventoried consistently.
- [ ] Administrative access uses dedicated channels, MFA, auditing, and restricted privileges.
- [ ] Firewalls and network policies are managed via IaC/policy-as-code.
- [ ] Exceptions have owner, reason, expiry, and compensating controls.
- [ ] External and cross-zone testing confirms policies are actually enforced.
- [ ] Monitoring covers changes, drift, new listeners, and anomalous traffic.

## Conclusion

Reduce network exposure by knowing precisely which services are listening, who needs access, and which flows serve the business. Minimal public exposure, default deny, internal traffic segmentation, egress restriction, and protected management channels narrow entry points and limit lateral movement. Cross-zone testing alongside IaC-managed configurations sustains this posture as systems evolve.
