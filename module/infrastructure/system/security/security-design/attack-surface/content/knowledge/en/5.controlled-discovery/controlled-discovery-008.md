# Non-standard port review: reviewing non-standard service ports

A server may provide a website on port 443, yet also open port 8443 for an administrative interface, 9000 for an internal API, or a high port configured by an application. These ports may be a valid part of the architecture, or they may be a forgotten test service, an exposed administrative interface, or an unrecorded change. Checking only familiar ports such as 22, 80, and 443 can cause security teams to miss critical exposure points.

**Non-standard port review** is a scoped review activity aimed at discovering, identifying, verifying, and evaluating services listening on ports outside standard configurations or mismatching the system baseline. The goal is to understand which ports are open, which services use them, who owns them, why connectivity is needed, and who can reach them. Results are used to update the attack surface inventory, detect unapproved services, and reduce risky exposure points.

In the `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE` module, port review is part of controlled discovery. It complements inventorying assets, entry points, network boundaries, identities, and attack paths. A non-standard port is not automatically a vulnerability; a service running on a familiar port is not inherently safe either. Evaluate the service, access permissions, configuration, and asset context.

## 1. Network ports, protocols, and services

A port is an identifier used in TCP or UDP communication to distinguish service endpoints on an IP address. A port is always tied to a transport protocol: TCP/443 and UDP/443 are two distinct endpoints, despite sharing the same port number. Some protocols such as ICMP do not use the concept of TCP/UDP ports.

Port ranges are classified by IANA as follows:

| Range | Common name | Description |
|---|---|---|
| 0–1023 | System Ports / Well-Known Ports | System ports, typically associated with common protocols |
| 1024–49151 | User Ports / Registered Ports | Ports registered for applications or services |
| 49152–65535 | Dynamic / Private Ports | Range commonly used for dynamic or ephemeral ports |

Range classification does not indicate whether a service is secure. Applications may run on registered or dynamic ports; operating systems and software may also use different ephemeral port ranges depending on the platform. In this lesson, **non-standard port** primarily means a port not expected under the baseline of the asset, server role, or organizational network design. For example, a production web server unexpectedly listening on TCP/5000 may require investigation even though 5000 is not in a special port range.

Four concepts must be distinguished:

| Concept | Meaning | Example |
|---|---|---|
| **Port** | Endpoint identified by IP address, protocol, and port number | `192.0.2.10/TCP/8443` |
| **Service** | Software or function handling connections | Web server, SSH daemon, database listener |
| **Listener** | Process or socket waiting for incoming connections | Web process listening on `0.0.0.0:8443` |
| **Exposure** | Ability of an actor or network zone to reach the endpoint | Port open only on loopback, inside a VPC, or on the Internet |

A port listening on `127.0.0.1` has a different reachability scope than a port bound on all network interfaces. A firewall rule allowing connections to a port also does not guarantee the service is reachable if no route, load balancer, or listener exists. Conversely, an internal port may be reachable from another workload even if not exposed on the Internet.

## 2. Why review non-standard ports?

Services outside the baseline are often missed in periodic inventories. Common causes include:

- Developers enabling debug ports, metrics, or test interfaces and forgetting to disable them in production.
- A product using an alternate port to avoid conflicts with another service while firewall docs and inventory remain un-updated.
- A newly installed application opening listeners or creating network rules outside the change process.
- Admin, database, message broker, or dashboard ports intended for internal use yet exposed to broad subnets or the Internet.
- Containers, Kubernetes Services, NodePorts, Ingresses, or load balancers publishing additional ports unknown to operations teams.
- Legacy services continuing to run after an application was migrated or replaced.
- NAT, port forwarding, reverse proxies, or tunnels making an internal port reachable from another location.

Reviewing non-standard ports helps uncover gaps between intended architecture and actual state. It also helps find unowned entry points, exposed administrative paths, and services that need to enter scoped security testing.

## 3. Signals to watch for during review

Certain port groups often require close verification because they can provide privileged access or sensitive operational information. Port numbers are merely an initial clue; a service cannot be concluded solely from a port number.

| Service group | Common example ports | What to review |
|---|---|---|
| Alternate web & app interfaces | 8080, 8000, 8443, 9443 | Admin pages, APIs, test environments, TLS, and authentication |
| Databases | 1433, 1521, 3306, 5432, 6379, 27017 | Permitted source scope, authentication, encryption, and accessible data |
| Remote administration | 22, 2222, 3389, 5900 | Identities, MFA, access sources, bastions, and session logging |
| Caches and message brokers | 5672, 5671, 9092, 11211 | Client auth, encryption, topic/queue permissions, and network segmentation |
| Metrics, debug, and dashboards | 3000, 5000, 5601, 9090, 9100 | Whether internal info, debug endpoints, or admin functions are exposed |
| Custom services | Application- or vendor-defined ports | Owner, protocol, configuration, business need, and access scope |

The ports in this table are common examples, not an exhaustive list or definitive identification rule. Services can run on other ports, ports can serve multiple protocols, and a port may be forwarded to another service via NAT or proxy.

Signals that should be placed on an investigation list include:

- Ports listening on public interfaces while baseline allows only private access.
- Admin or database services accepting connections from broader source ranges than needed.
- Listeners without an owner or documented purpose.
- New ports appearing after a change without a corresponding ticket or IaC configuration.
- Debug, metrics, or health endpoints disclosing config details, versions, internal paths, or operational data.
- Ports open in production that are permitted only in development or staging.
- A port unused per logs yet remaining open without justification for retention.

## 4. Preparing a controlled review

Before collecting data or running active scans, clearly define scope. Controlled discovery avoids service disruption and ensures results can be attributed to the right assets.

### 4.1. Defining scope and execution authorization

Specify:

- In-scope assets, hostnames, IPv4/IPv6 addresses, subnets, cloud accounts, and environments.
- Excluded address ranges, services, or devices.
- Protocols and port ranges permitted for testing.
- Source address of the discovery host so operations teams recognize it in logs.
- Time window, rate limits, and stop conditions if signs of impact appear.
- Approvers, operational contacts, and handling plan if a service behaves abnormally.

Scan only assets owned by the organization or covered by explicit authorization. Do not infer testing permission from the fact that a host or port is reachable over the Internet. If scope involves vendors or partners, confirm exact assets and testing rights beforehand.

### 4.2. Collecting the baseline before scanning

The baseline describes expected ports and services for each asset role. For example:

| Asset role | Expected service | Expected access scope |
|---|---|---|
| Public reverse proxy | HTTPS/TCP 443 | Internet to load balancer or proxy |
| Web application | Internal HTTPS/TCP 8443 or designated port | Only from authorized proxies or workloads |
| Production database | Configured database port | Only from production backend groups needing access |
| Administrative bastion | SSH/TCP 22 or approved alternate port | Only from management network and appropriate identities |
| Metrics collector | Configured metrics port | Only from authorized monitoring systems |

Baselines should come from architecture, CMDB, IaC, deployment configs, firewalls/security groups, and service owners. Record approved exceptions, expiration dates, and accountable individuals. If no baseline exists, mark results as needing verification rather than automatically concluding every unfamiliar port is unauthorized.

## 5. Collecting evidence: combining passive and active sources

There is no need to start with a full-port scan. Passive sources and host configurations typically identify most review targets with lower impact.

### 5.1. Passive sources and configuration data

Useful sources include:

- Cloud asset inventory, firewalls, security groups, network ACLs, load balancers, and NAT gateways.
- Flow logs, firewall logs, proxy logs, and network telemetry to identify actual connections.
- IaC, Kubernetes manifests, Helm charts, container configs, and deployment pipelines.
- CMDB, application catalogs, network diagrams, and change records.
- Service configurations, process tables, and socket listeners on managed hosts.

On Linux, administrators can inspect TCP/UDP listeners using a read-only command:

```bash
sudo ss -lntup
```

On Windows, listening TCP connections and UDP endpoints can be viewed:

```powershell
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
```

Host-level results show local sockets and processes, yet do not by themselves prove the port is reachable from another network. Reconcile with bind addresses, routes, host firewalls, network firewalls, NAT, and load balancers.

### 5.2. Scoped active discovery

When authorized, port scanning tools can verify endpoints from designated network vantage points. Start with ports requiring verification or an approved application port list. Expand scope only with justification and an appropriate testing window.

The example below illustrates checking TCP on a test machine in the TEST-NET-1 documentation range. Replace the address with an in-scope approved hostname/IP before running:

```bash
nmap -sT -sV --version-light -p 8080,8443,9000,9443,10000 --reason --max-rate 20 -oA nonstandard-port-review 192.0.2.10
```

Key options explained:

- `-sT`: uses TCP connect scan.
- `-sV --version-light`: attempts service identification with lightweight version probing.
- `-p`: specifies ports to check.
- `--reason`: displays why the tool classified a port state.
- `--max-rate 20`: caps maximum probe rate per the example configuration.
- `-oA`: saves results in multiple formats for reconciliation.

If UDP checks are needed, perform them separately, starting with a small approved port set and low rate. UDP states are often harder to distinguish than TCP because many services do not reply to non-conforming probes. Do not interpret `open|filtered` as definitive proof that a service is active.

Scanning all 65,535 TCP/UDP ports can generate heavy traffic, trigger alerts, or impact fragile devices. Expand to broad ranges only when scope, purpose, window, and rate limits have been agreed upon. For sensitive systems or industrial equipment, prioritize configuration and log sources before considering active probes.

### 5.3. Interpreting scan results properly

Common scanner states:

| State | Interpretation | Next action |
|---|---|---|
| `open` | A service accepted connections on the tested protocol/port | Identify service, verify owner and access scope |
| `closed` | Target host replied, but no application accepted connections at test time | Compare with baseline and re-verify if results conflict |
| `filtered` | A filter or network device prevented the tool from determining state | Check firewalls, routing, and scan source; do not conclude port is closed |
| `open|filtered` | Insufficient response to distinguish open from filtered, common in UDP | Reconcile configurations and logs; use a more suitable check if permitted |
| `unfiltered` | Port is reachable, but tool could not determine open vs. closed | Use supplementary verification within permitted scope |

Results reflect the specific scanner perspective, protocol, timestamp, and network path. Scans from the Internet, VPN, and application subnet can differ. A non-responding port does not prove non-existence; a firewall may be filtering or permitting only a specific source.

## 6. Service identification and purpose verification

When an open port outside the baseline is found, the next step is accurately identifying the service. Do not rely solely on port numbers or banners because applications can use alternate ports, banners can be altered, and reverse proxies can mask backend services.

Corroborate multiple pieces of evidence:

1. **Protocol and response:** confirm TCP or UDP, application protocol, and basic response behavior.
2. **Host process and configuration:** check which PID owns the socket, binary, service unit, container, or listener config.
3. **Certificates and TLS:** check hostname, expiration, issuer, and TLS config when the service uses TLS.
4. **Architecture and routing:** check whether the port sits behind a load balancer, NAT, ingress controller, reverse proxy, or service mesh.
5. **Owner and business need:** ask operations or application teams about function, users, and why the port must exist.
6. **Logs and change config:** determine when the listener appeared, who changed it, and whether a matching deployment ticket exists.

For Kubernetes, reconcile `containerPort`, `Service` type, `nodePort`, `hostPort`, Ingress/Gateway, and NetworkPolicy. Declaring `containerPort` in a manifest does not automatically expose the port externally. `NodePort` or `LoadBalancer` can create access paths different from container ports; verify actual paths and policies.

For cloud, a port may be opened by security groups, firewall policies, load balancer listeners, or auto-generated rules. Inspect both resource-level and network-level configs to know which sources are allowed access.

## 7. Risk assessment and remediation prioritization

Do not rank risk solely because a port has a high number or differs from default ports. A custom port restricted to an administrative network may be appropriate; a standard HTTPS port open to the entire Internet leading to an admin dashboard can still be high risk.

Evaluate each finding against these factors:

- **Reachability:** Internet, partner network, user network, application subnet, or loopback only?
- **Service type:** web, database, admin, debug, metrics, message broker, or custom service?
- **Identity and privileges:** does it require authentication, MFA, client certificates, or role-based access?
- **Data and function:** can the service read sensitive data, modify configuration, or perform privileged actions?
- **Protective configuration:** are TLS, source restrictions, rate limits, network segmentation, logging, and application controls adequate?
- **Software posture:** version, patches, default configurations, and known vulnerabilities.
- **Necessity:** does the port serve a current need, have an owner, and hold approval?
- **Blast radius:** can other assets, identities, or environments be reached from this service?

For instance, an unauthenticated metrics dashboard bound only to loopback and accessed via an authenticated admin proxy has a different context than a dashboard bound to all interfaces and open to the Internet. Evaluate the entire access path and controls, not just the service name.

## 8. Finding documentation template

Each out-of-baseline port needs a record sufficient for re-verification and routing to the proper owner:

| Field | Content |
|---|---|
| Asset ID | Host, workload, or service identifier |
| Endpoint | IP/hostname, protocol, port, and bind interface if known |
| Location | Account/project, region, subnet, environment, and network zone |
| Discovery result | Status, timestamp, vantage point, and tool/version |
| Service identification | Service name, process, version, and identification confidence |
| Baseline | Expected ports, rationale, and approved exceptions |
| Exposure | Reachable sources, related firewalls/rules, NAT, LB, or proxies |
| Owner | Technical team, business owner, and approver |
| Assessment | Potentially affected data/functions, priority, and rationale |
| Handling | Retain, restrict sources, reconfigure, disable service, or investigate further |
| Evidence | Scan results, configs, logs, tickets, and re-verification date |

Illustrative example:

| Field | Value |
|---|---|
| Endpoint | `app-prod-01 / TCP / 8443` |
| Result | `open` from internal user subnet |
| Service | Application admin web console, identification verified via host configuration |
| Baseline | Console accessible only from admin subnet via bastion |
| Exposure | Firewall allows the entire internal CIDR |
| Owner | Application Platform team |
| Priority | High because admin interface holds configuration-change privileges |
| Handling direction | Restrict sources to admin network, enforce strong auth, and re-verify |

Names and addresses in this example are solely to illustrate documentation. In real reports, use identifiers, results, and evidence collected from authorized assets.

## 9. Remediation and post-change verification

After confirming a port is unnecessary or exposed outside scope, choose appropriate measures:

1. **Remove unnecessary listeners:** disable the service or configure the application not to bind on unused interfaces.
2. **Restrict sources and destinations:** adjust firewalls, security groups, network ACLs, NetworkPolicies, or gateway rules to allow only necessary business flows.
3. **Route admin services through proper access paths:** use bastions, VPNs, or authenticated, logged access proxies.
4. **Protect retained services:** enable authentication, TLS, authorization, patch software, and disable debug or sensitive endpoints.
5. **Update source-of-truth configs:** fix IaC, manifests, templates, pipelines, or docs so the listener does not reappear on the next deployment.
6. **Verify from relevant perspectives:** retest from permitted and non-permitted networks; confirm legitimate flows still work.
7. **Update inventory and exceptions:** record new status, evidence, owner, and next review date.

Do not close ports blindly. A port may serve health checks, data sync, partner integrations, or critical functions. Before disabling, confirm dependencies and impact; if purpose is unclear, record the owner and investigate via change processes.

## 10. Continuous monitoring and preventing out-of-baseline ports from returning

A one-time review reflects only state at test time. New ports can appear when installing software, deploying containers, changing security groups, adding load balancer listeners, or enabling admin features. Combine periodic discovery with configuration change monitoring.

Events that should trigger a review:

- New servers or workloads created, role-changed, or environment-moved.
- New applications installed or port bindings changed.
- Firewalls, security groups, route tables, NAT, or load balancers updated.
- Kubernetes Services, Ingresses, Gateways, NodePorts, or NetworkPolicies modified.
- Added VPNs, peering, partner connections, or admin access paths.
- New listeners, unowned services, or ports mismatching baseline detected.

Trackable metrics include out-of-baseline listener count, unapproved public port count, percentage of ports with verified service and owner, overdue exception count, remediation time for high-risk exposed ports, and percentage of findings re-verified post-remediation. Distinguish port counts from service counts and access path counts; one service can have multiple ports or access paths.

## 11. Common pitfalls

- **Scanning only common ports:** misses custom ports, high ports, and UDP.
- **Assuming high ports are dangerous:** port numbers do not indicate risk without knowing the service and access scope.
- **Assuming non-standard ports are definitely malicious:** they may be legitimate configs requiring documentation and approval.
- **Equating open ports with exploitable services:** software, version, configuration, authentication, and context must be identified.
- **Equating `filtered` with `closed`:** filtered results do not prove a service does not exist.
- **Checking only TCP:** misses UDP or other protocol services.
- **Scanning from only one location:** misses differences between Internet, VPN, admin network, and application subnets.
- **Ignoring IPv6, NAT, and proxies:** can miss access paths not shown in simple IPv4 diagrams.
- **Failing to update baselines:** discovery results cannot distinguish valid changes from anomalous ports.
- **Not verifying after closing ports:** listeners or rules may be automatically recreated during the next deployment.

## 12. Self-check

1. Why does `TCP/8443` not by itself indicate whether the running service is HTTPS, an admin interface, or a custom app?
2. Is a port reporting `filtered` sufficient basis to conclude the service is turned off? What additional sources need reconciliation?
3. When a listener binds only to `127.0.0.1`, how does that affect reachability from other networks?
4. Why is it necessary to check both TCP and UDP, as well as multiple network vantage points?
5. When discovering an out-of-baseline admin port, what evidence must be gathered before proposing access restriction or disabling the service?

Once you can answer these questions, you can perform a clearly scoped non-standard port review, identify services using multiple evidence sources, accurately assess access paths, and hand findings off to owners for handling. Results must feed back into the inventory and baseline so subsequent changes can be detected, explained, and controlled.
