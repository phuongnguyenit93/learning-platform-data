# Intersections of trust zones

In a network system, public servers, internal applications, databases, and management systems rarely share the same trust level. They are placed in different **trust zones** to restrict who can connect to which resources. However, a system functions only when certain data flows are permitted from one zone to another. The places where those flows meet a trust boundary are **trust-zone intersections**.

This is a core topic of network security modeling: segmentation, firewalls, VPNs, access controls, traffic monitoring, and defense in depth all depend on accurately identifying these intersections. Good design lets services exchange required data while limiting an attacker's ability to move laterally if one zone is compromised.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish trust zones, trust boundaries, and intersections between zones.
- Identify intersections across multi-tier systems, internal networks, partner interconnects, and cloud environments.
- Trace a connection flow across boundaries and determine where security policies must be enforced.
- Build a least-privilege access matrix across network zones, including flows that must be denied.
- Analyze risks when a device or service connects to multiple trust zones.
- Propose tests and monitoring to detect paths crossing boundaries without authorization.

## 2. What are trust zones, boundaries, and intersections?

### 2.1. Trust zone

A **trust zone** is a collection of resources managed under roughly uniform trust assumptions and protection requirements. Zoning may reflect data sensitivity, system role, intended callers, or exposure to the Internet.

For example, an enterprise may define:

| Trust zone | Typical resources | Security characteristics |
| --- | --- | --- |
| Internet / Untrusted | External users, unmanaged networks | Never trust connection sources by default |
| DMZ (buffer zone) | Reverse proxies, web gateways, public services | Accepts external connections; restricted access into internal networks |
| Application zone | APIs, business-logic services | Accepts connections only from designated components |
| Data zone | Databases, sensitive data stores | Tightly restricts sources, ports, and access identities |
| Management zone | Bastions, admin systems, operations tools | Privileged access requiring strong auth and activity logging |

A trust zone is a **policy concept**, not strictly a 1-to-1 match with a VLAN, subnet, or physical appliance. One subnet can be subdivided via host or workload policies; conversely, several subnets may belong to one zone if they genuinely share protection requirements. A zone label like "internal" never proves every host inside is safe.

### 2.2. Trust boundary

A **trust boundary** is where a connection or request crosses from the scope of one set of assumptions/policies into another. At this point, an access decision must evaluate source, destination, service, identity, device posture, or other appropriate conditions.

For instance, a request moving from a reverse proxy in the DMZ to an API in the application zone must be re-evaluated under the application zone's policy, even though the reverse proxy legitimately received the request from the Internet. Passing one firewall once does not grant implicit access to all downstream zones.

### 2.3. Zone intersection

A **trust-zone intersection** is where zones exchange traffic, share service dependencies, or connect through a shared component. Two situations commonly arise in network design:

1. **Flows crossing a boundary:** data travels from zone A to zone B through a firewall, gateway, proxy, API gateway, VPN gateway, service mesh, or another policy enforcement point.
2. **Components spanning multiple zones:** a bastion, multi-homed server, shared DNS service, or hybrid link bridging on-premises and cloud communicates with multiple zones.

An intersection **does not mean merging trust levels**. A service permitted to talk to two zones does not imply those two zones may communicate directly with each other. Whenever a component connects multiple zones, explicitly define which traffic it may forward and who may use it.

> **Core principle:** Every crossing of a trust boundary is a separate access decision. Permission from A to B and from B to C does not automatically grant permission from A to C.

## 3. Illustration: multi-tier web system

Consider a system with a public interface, business API, database, and dedicated management path.

```mermaid
flowchart LR
    I["Internet / External users"] -->|HTTPS 443| E{"Entry point / WAF"}
    E --> P["DMZ: Reverse proxy"]
    P -->|HTTPS 8443| F1{"DMZ → App policy"}
    F1 --> A["Application zone: API"]
    A -->|TCP 5432| F2{"App → Data policy"}
    F2 --> D[("Data zone: PostgreSQL")]
    M["Management zone: Bastion"] -->|Controlled SSH 22| F3{"Admin policy"}
    F3 --> A
```

In this diagram, each diamond represents a **logical policy enforcement point**. In practice, these may be physical firewalls, virtual firewalls, security groups, ACLs, host firewalls, or a multi-layer combination. A separate appliance at every diamond is not required.

A legitimate request proceeds as follows:

1. External users connect over HTTPS to the public entry point. The gateway accepts only published services and applies controls such as rate limiting and web request inspection.
2. The DMZ reverse proxy forwards requests to the API over the permitted service port. At the DMZ → Application boundary, only the designated proxy may call the designated API; mutual TLS (*mTLS*) can authenticate both services.
3. The API executes business logic and queries the database over an allowed connection from the application zone to the data zone. The database account holds only permissions needed for business operations.
4. Responses return over established sessions. With a *stateful firewall*, return traffic for an established connection can be permitted without opening new inbound initiation rules in the reverse direction.
5. Administrators reach systems via the bastion and dedicated identity controls. Administrative access never derives from public user API permissions.

If the reverse proxy is compromised, an attacker **must not** be able to connect directly to PostgreSQL. Network segmentation must block DMZ → Data; meanwhile, the application and database must still validate requests because an attacker may try abusing the permitted DMZ → Application flow itself.

## 4. Designing policy at intersections

### 4.1. Define flows, not just zone names

A policy stating "DMZ may access internal network" is too broad because it omits which hosts, which services, and what business justification. Instead, specify at least: **source, destination, initiation direction, protocol/port, purpose, extra conditions, and action**.

Assume the example zones are addressed as follows:

| Zone | Illustrative range | Component |
| --- | --- | --- |
| DMZ | `172.16.10.0/24` | Reverse proxy `172.16.10.10` |
| Application | `10.20.20.0/24` | API `10.20.20.15` |
| Data | `10.20.30.0/24` | PostgreSQL `10.20.30.5` |
| Management | `10.20.99.0/24` | Bastion `10.20.99.10` |

These ranges are for study only; production deployments must use the real address plan and service identities.

### 4.2. Access flow matrix

| Initiating source | Destination | Service | Decision | Justification |
| --- | --- | --- | --- | --- |
| Internet | DMZ reverse proxy | TCP 443 | Allow | Expose HTTPS to users |
| DMZ reverse proxy | API | TCP 8443 | Conditional allow | Only proxy may call designated API; verify service identity |
| API | PostgreSQL | TCP 5432 | Conditional allow | Only authorized app account and operations |
| Admin bastion | API host | TCP 22 | Conditional allow | Approved admin sessions only, strong auth, logged |
| Internet | PostgreSQL | Any service | Deny | Database is not public |
| DMZ reverse proxy | PostgreSQL | Any service | Deny | Prevent bypassing the API tier |
| DMZ | Management zone | Any undeclared service | Deny | Block paths from exposed zone into management |
| Other source–destination pairs | Any | Any | Default deny | Open only verified business flows |

"Conditional allow" rows require **multiple control layers**: the firewall governs network connectivity; app auth or mTLS verifies identity; API and database authorization restrict operations. Opening `TCP 8443` on a firewall does not authenticate users or enforce business permissions.

### 4.3. Illustrative policy representation

The YAML below is a **descriptive policy model**, not configuration syntax to load directly into a specific firewall product:

```yaml
defaultAction: deny
rules:
  - name: public-to-reverse-proxy
    source: internet
    destination: dmz/reverse-proxy
    service: tcp/443
    action: allow

  - name: reverse-proxy-to-api
    source: dmz/reverse-proxy
    destination: application/api
    service: tcp/8443
    action: allow
    applicationControls: [mutual-tls, api-authorization]

  - name: api-to-database
    source: application/api
    destination: data/postgresql
    service: tcp/5432
    action: allow
    applicationControls: [database-authentication, least-privilege-role]

  - name: bastion-to-api-host
    source: management/bastion
    destination: application/api-host
    service: tcp/22
    action: allow
    applicationControls: [strong-admin-authentication, session-audit]
```

When translating this model into operational config, map `source` and `destination` to real objects, ensure enforcement sits on the traffic path, clarify return-connection handling, and verify rules in both directions according to the technology used.

## 5. Common intersection patterns

### 5.1. Internet – DMZ – application network

This is the classic **north–south** pattern (between external environments and internal systems). Intersections are typically edge firewalls, WAFs, reverse proxies, or load balancers. Public components should see only the internal services strictly needed. Never use an "allow all" rule from the entire DMZ to the application zone, because one compromised DMZ host becomes an attack pivot.

### 5.2. Between internal zones

Connections across the application zone, data zone, identity services, and monitoring systems are generally viewed as **east–west**. They may never cross the Internet perimeter firewall yet still demand segmentation. For instance, an analytics service reading aggregated data should not have a network path or credentials permitting direct writes to the transactional database.

### 5.3. Employee or partner VPNs

A VPN builds a protected transport channel, yet **does not make a remote device fully trustworthy**. The VPN termination point is where external traffic meets internal access policies. Authorize by user group, device posture, and target system; partner accounts should reach only the exact contracted services. Verify both network routes and application authentication behind the VPN.

### 5.4. On-premises – cloud – multiple VPCs/VNets

Site-to-site VPNs, dedicated circuits, cloud transit gateways, peering, and routing hubs can join many zones. Having a **route** does not mean having **access permission**: route tables govern forwarding reachability, while firewalls, security groups, network ACLs, and control points decide which flows pass. Understand each platform's mechanics so a central hub does not inadvertently expose sensitive data zones to a partner network.

### 5.5. Shared services and multi-homed hosts

DNS, identity providers, logging, monitoring, and bastions often serve multiple zones. These are **high-blast-radius** assets if compromised. Harden admin accounts and UIs, restrict source connections, separate operational privileges, and prevent servers from acting as unintended transit routers.

For example, a host with two NICs attached to the DMZ and data zone risks creating a firewall-bypass path if IP forwarding is enabled or an unrestricted proxy runs on it. Eliminate unnecessary dual-homing; if unavoidable, restrict forwarding services, harden both interfaces, isolate processes, and log all flows thoroughly.

## 6. Risks at intersections and mitigations

| Risk | Scenario | Safeguards |
| --- | --- | --- |
| Transitive trust | Partner reaches bastion and implicitly accesses every subnet | Per-target policies at each zone crossing; time-bound least privilege |
| Overly broad rules | `DMZ → Internal: any/any` | Allowlist by workload, port, and purpose; default deny |
| Control-point bypass | Dual-homed host, side route, or rogue tunnel bridging two zones | Inventory paths, audit routing and host firewalls, disable unauthorized forwarding |
| Overlapping CIDRs / NAT | Two networks share CIDRs; logs show only post-NAT IPs | Clear routing design, pre/post-NAT correlation, add user and service identity |
| Compromised shared service | DNS, bastion, or admin account serving multiple zones | Separate privileges, MFA, hardening, patching, session monitoring, redundancy |
| Encrypted traffic opacity | Legitimate HTTPS connection carries malicious requests | Verify identity, API behavior, flow metadata, app logs; authorized inspection where permitted |
| Out-of-process config drift | Overly permissive temporary rule never revoked | Change control, exception expiry, periodic reviews, drift detection |
| Intersection overload or outage | Central firewall/gateway goes down | Redundancy and failover tests; define behavior when policy systems are unreachable |

Network segmentation shrinks the **blast radius**, yet cannot replace authentication, authorization, data protection, patching, or intrusion monitoring. Attackers can still abuse permitted flows — such as sending malicious requests to an API from a compromised reverse proxy.

## 7. Combining trust zones with Zero Trust

In traditional security models, network location was sometimes treated as the primary trust signal: "inside the LAN, therefore allowed." The **Zero Trust** approach requires never granting access solely because a request originates from an internal network or VPN. Access decisions must rely on identity, resource permissions, device posture, session risk, and verifiable signals.

This does not make trust zones obsolete. The two approaches complement each other:

- **Trust zones and microsegmentation** constrain reachable network paths, narrowing the attack surface.
- **Identity and resource controls** govern who or which service may perform which action, even when network reachability is permitted.
- **Continuous monitoring** detects behavior deviating from expectations and adjusts access as risk changes.

For example, permitting an API to reach PostgreSQL on TCP 5432 does not mean every app account may read all tables. Network policy, database credentials, and SQL permissions are independent decisions jointly protecting a critical intersection.

## 8. Process for analyzing and protecting intersections

When designing a new system or reviewing an existing one, work sequentially:

1. **Inventory assets and data:** identify public services, business apps, sensitive data, management components, and third parties.
2. **Map zones and paths:** mark subnets, workloads, gateways, VPN/cloud paths, shared services, and management channels. Look for side paths, direct links, or multi-homed hosts.
3. **Build the required flow matrix:** specify initiating source, destination, protocol/port, business owner, and access conditions. Review any flow lacking clear justification before permitting it.
4. **Bind controls to each boundary:** place firewalls/ACLs/security groups on the path, paired with service auth, application authorization, admin MFA, and appropriate transport encryption.
5. **Test permitted and prohibited flows:** verify initiation direction, return paths, NAT cases, and failover paths. Specifically test **DMZ → Data** and **Internet → Data** to prove they are blocked.
6. **Log and monitor:** collect allow/deny events at control points, auth logs, and app logs; correlate by timestamp, source/dest, and service identity to spot unusual chains.
7. **Review changes:** compare live config against the approved matrix, expire old exceptions, and update whenever adding apps, partners, or paths.

The goal is not a diagram that merely says "firewall," but **test evidence** proving required flows work and unauthorized paths are stopped at the right boundaries.

### Testing example in an authorized environment

For the multi-tier system in section 3, operations teams can build this test suite:

| Test origin | Test target | Expected outcome |
| --- | --- | --- |
| External Internet client | HTTPS reverse proxy `:443` | Connects cleanly with valid TLS cert |
| Reverse proxy | API `10.20.20.15:8443` | Succeeds only with valid service identity |
| Reverse proxy | PostgreSQL `10.20.30.5:5432` | Connection rejected or unreachable |
| Authorized API | PostgreSQL `10.20.30.5:5432` | Connects and executes scoped SQL operations |
| Any DMZ host | Bastion `10.20.99.10:22` | Unreachable |

Execute tests only on authorized systems using properly scoped test accounts. If a prohibited test connects, inspect actual routing and active policies rather than reading only one intended firewall rule.

## 9. Analysis scenario: DMZ compromised

Suppose an attacker gains control of reverse proxy `172.16.10.10` and tries to steal data from PostgreSQL `10.20.30.5`.

**Step 1: Attempt direct database access.** The attacker opens a connection from the DMZ to port 5432. The DMZ → Data policy drops it, cutting off direct database access.

**Step 2: Attempt to abuse the permitted path.** The reverse proxy can still call API `10.20.20.15:8443`. If the API lacks proper authorization or accepts arbitrary queries, the attacker could extract data through the API despite having no direct PostgreSQL path. That is why mTLS/service auth, per-request authorization, operation limits, and anomaly monitoring are required.

**Step 3: Attempt to pivot to management.** The DMZ → Management rule blocks direct connections to the bastion. In parallel, DMZ service accounts hold zero admin privileges over the API or database.

**Step 4: Investigate and contain.** Blocked connection events, abnormal API volume, access logs, and service identities reveal the scope. Operations can isolate the affected proxy, rotate related credentials, restore service, and audit boundary-crossing flows during the incident window.

The lesson of this scenario is: **blocking unauthorized connections between zones stops one attack path, while securing permitted flows stops the next**.

## 10. Self-check questions

1. A server has two NICs, one in the DMZ and one in the data zone. Why is this a high-risk intersection even with a firewall between the two subnets?
2. If the application zone can access the data zone, why does Internet → application zone not mean Internet → data zone is allowed?
3. When a partner connects over a VPN, what minimum details are needed to decide access to an internal API?
4. Why can't a firewall rule allowing TCP 443 replace API authentication and authorization?
5. In the section 3 diagram, what *negative test* would you run to confirm data cannot be reached directly from the DMZ?

**Reference answers:** (1) The server may forward or proxy traffic, bypassing the intended enforcement path; (2) each boundary has its own policy and trust is non-transitive; (3) partner identity/context, target resource, required service, business permissions, and device posture if applicable; (4) port 443 is just the transport channel — requests inside can still be unauthorized; (5) attempt a connection from DMZ to `10.20.30.5:5432` and verify it is blocked with matching logs.

## 11. Takeaways for secure network design

- **Zones define control scope; intersections are where access must be proven.** Never trust a request solely because it came from another zone.
- **Allow exact business flows and default-deny everything else.** Every exception needs a source, destination, justification, and owner.
- **Control network paths, identities, and applications together.** Segmentation limits lateral movement, yet cannot eliminate abuse of permitted flows.
- **Inventory less-visible intersections too:** VPNs, shared services, cloud gateways, multi-homed hosts, and backup links.
- **Test and monitor live traffic.** Configs on a diagram matter only when real network flows traverse the intended enforcement points.
