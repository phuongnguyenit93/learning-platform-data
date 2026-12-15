# New port monitoring

## Objectives

A new network port can appear when a service starts listening, a container publishes a port, a load balancer adds a listener, a firewall changes a rule, or a workload moves to a different subnet. Such changes can create new access paths to administrative services, databases, APIs, or internal protocols. If a port is opened unexpectedly, a service may become reachable from the Internet or from a lower-trust network zone.

New port monitoring is the continuous activity of tracking active ports and listeners, comparing runtime state against approved network configurations, and verifying changes to services, access sources, and exposure levels. The goal is early detection of new ports, ports with expanded access scope, unowned services, and network rules that expand the attack surface.

After this lesson, learners will be able to:

- Distinguish listening ports, listeners, services, and traffic-allowing rules.
- Build a port baseline by asset, protocol, environment, and network zone.
- Collect signals from hosts, containers, cloud, firewalls, load balancers, and Kubernetes.
- Assess risk based on service, exposure, access sources, and associated permissions.
- Design alerts, safe verification, drift handling, and effectiveness metrics.

## 1. Network ports and the attack surface

A network port is a logical identifier in a transport protocol, typically TCP or UDP, that helps the operating system route traffic to the appropriate application or service. A port configured in a firewall does not necessarily have a listening service; conversely, a process may listen on a host yet remain unreachable from external networks without routing paths and allow rules.

Evaluating a port requires examining the entire path:

1. Which process or container has a socket listening on which address and port.
2. Which sources the host firewall or network policy permits to connect.
3. Whether subnets, route tables, security groups, ACLs, and gateways forward the traffic.
4. Whether a load balancer, ingress, or proxy has a corresponding listener and backend.
5. How the target service enforces authentication, authorization, and encryption.

Do not equate "port open" with "exploitable service." A port is only one signal. Actual risk depends on the service, version, configuration, permissions, data, reachability, and control layers.

## 2. Scope of ports to monitor

Monitoring must cover public, partner, internal, and management ports, as well as listeners existing only within cloud or container environments. Common changes include:

| Change type | Example | Risk to review |
|---|---|---|
| New host listener | Process begins binding TCP 8080 | New service may be reachable from an unexpected network |
| Container published port | Container port 8080 mapped to host 0.0.0.0:8080 | Internal service exposed to the host or Internet |
| Cloud security group | Inbound TCP 22 added from a broad source range | Opens administrative access path |
| Firewall/NACL | Allow TCP/UDP rule added | Alters network boundaries and paths |
| Load balancer listener | TCP 8443 or UDP listener added | Exposes a new service at the edge |
| Kubernetes Service/Ingress | New NodePort or LoadBalancer | Opens node ports or creates a public endpoint |
| Service mesh | Port and policy changes between workloads | Alters service-to-service flows |
| UDP protocols | DNS, syslog, or media services opened | Easily missed if monitoring only TCP |
| Bind address | Changed from 127.0.0.1 to 0.0.0.0 | Expands reachability without changing port number |

Monitor changes in bind addresses and source ranges as well, not just port numbers. Port 8443 bound only to loopback carries a very different meaning from the same port bound to all interfaces and permitted from the Internet.

## 3. Establishing a port baseline

A baseline must describe the approved state for each asset and environment. A minimum record includes:

| Field | Purpose |
|---|---|
| Asset ID/hostname | Identifies the host, workload, or device |
| Environment/account/region | Deployment location and management scope |
| Protocol/port | TCP, UDP, or related protocol and port number |
| Bind address | Loopback, specific interface address, or wildcard |
| Process/service | Process, container, service, or workload name |
| Exposure | Internet, partner, internal, management, or isolated |
| Allowed source | Permitted CIDR, security group, identity, or network zone |
| Network path | Firewall, security group, route, LB, ingress, and policy |
| Owner/purpose | Responsible team and business reason requiring the port |
| Lifecycle/approval | Active, temporary, deprecated, change ID, and expiry |
| Evidence | Collection timestamp, data source, and verification result |

The baseline must separate desired state from observed state. Desired state comes from reviewed configuration; observed state comes from sockets, flow logs, firewalls, and the control plane. Do not automatically turn every newly detected port into a valid port.

For temporary ports used in migrations or troubleshooting, record the approver, permitted sources, expiration time, and automatic closure mechanism. Ports lacking a purpose, owner, or expiry require review.

## 4. Monitoring signal sources

Combine telemetry across hosts, workloads, and network layers:

| Source | Signal | Blind spots |
|---|---|---|
| Host socket/process inventory | New process binding address/port, PID, and executable | Snapshots may miss short-lived listeners |
| EDR/host telemetry | Process start, network bind, and connections | Requires checking agent coverage and collection privileges |
| Host firewall | New or modified allow/deny rules | Does not fully show network/cloud-layer rules |
| Cloud audit/config | Security group, NACL, firewall, listener, and route changes | Must cover all accounts, regions, and subscriptions |
| VPC/VNet flow logs | Connections to ports, source/destination, and actions | Sees only traffic traversing collection points; does not prove a service is listening |
| Load balancer/proxy | Listeners, frontend ports, backend mappings | May obscure actual backend ports |
| Container runtime | Port mappings, host network, and processes inside containers | Short-lived workloads may be missed if collection is slow |
| Kubernetes API/audit | Service types, NodePort, LoadBalancer, ingresses, and policies | Must cover clusters and namespaces |
| Authorized network scanner | Ports reachable from specific vantage points | Results depend on scan source, timing, and network policies |
| CMDB/config repository | Expected configuration and owner | May diverge from runtime state |

Each source must have an owner, frequency, retention, reliability, and health status. Alert when a critical source stops sending data because missing telemetry can create a larger blind spot than an individual change.

## 5. Detecting port changes

Normalize data for accurate comparison. An event should include asset, protocol, port, bind address, process/service, source scope, destination scope, environment, and timestamp. Correlate multiple sources to distinguish an actively listening port from a port merely permitted in a firewall.

Reconciliation workflow:

1. Collect socket, process, network rule, and listener states.
2. Normalize IP addresses, CIDRs, protocols, ports, and workload identifiers.
3. Map listeners to processes or backend services where evidence exists.
4. Compare observed state against the approved baseline.
5. Classify as added, removed, bind-address-changed, source-scope-expanded, or listener-remapped.
6. Enrich with owner, vulnerability, exposure, identity, and data classification.
7. Generate alerts by risk level and link change records.

Example diff:

```text
Asset: app-prod-17
Environment: production

ADDED       TCP 0.0.0.0:8080  process=admin-console
FIREWALL    source=10.20.0.0/16 -> 0.0.0.0/0
SERVICE     admin-console  owner=unknown
BASELINE    no approved listener on TCP/8080
```

This event exhibits multiple high-priority indicators: listener bound to all interfaces, access sources widened to all addresses, and an unowned administrative service. Operations must verify configuration, change records, and network paths before deciding to block or isolate.

Monitor closed ports as well. A port removed from a security group may remain permitted by another firewall; a process may keep listening; or orchestration may recreate a listener. Close alerts only after actual state is verified across all relevant layers.

## 6. Assessing the risk of a new port

Do not use port numbers as the sole basis. Common ports are not inherently safe, and uncommon ports are not inherently dangerous. Assess across dimensions:

| Dimension | Questions |
|---|---|
| Service identity | Which process is listening? Does it match the expected service? |
| Bind address | Loopback only, internal interface, or all interfaces? |
| Exposure | Is it reachable from the Internet, partners, user networks, or other workloads? |
| Source scope | Is the permitted CIDR or security group broader than needed? |
| Authentication | Does the service authenticate callers and protect credentials? |
| Authorization | Are permissions enforced at the service and target resources? |
| Encryption | Does the protocol protect data in transit and authenticate peers? |
| Vulnerability | Does the service/version have known vulnerabilities or weak configurations? |
| Privilege | With what OS or cloud privileges does the process run? |
| Data/function | What sensitive data or administrative functions does the service handle? |
| Ownership | Are owner, change record, purpose, and expiry defined? |

Assign high priority when a new port opens to the Internet or untrusted zones, points to administrative/database services, runs with elevated privileges, handles sensitive data, uses unencrypted protocols, or lacks an owner. Internal ports still require assessment if they can be reached from a compromised workload.

## 7. Alerting and triage

A useful alert should contain:

- Asset, environment, account/region, and service owner.
- Protocol, port, bind address, process, and container/workload identity.
- Before/after network rules, permitted sources, and related paths.
- Detection time, telemetry source, and confidence.
- Baseline and related change records or commits.
- Exposure, permissions, data, and priority level.
- Safe verification guidance and recommended actions.

Triage workflow:

1. Confirm whether the port and listener exist in the current state.
2. Identify the actual process/service, owner, and business purpose.
3. Locate the change record, pipeline, cloud audit, or admin action that introduced the change.
4. Inspect bind addresses, source scope, routes, firewalls, and listeners across layers.
5. Evaluate authentication, authorization, encryption, version, and data.
6. Choose an action: approve and update baseline; restrict sources; shut down listener; or handle as an incident per process.
7. Verify post-action and retain evidence.

If the change is legitimate, update the baseline once review completes. If unapproved, assign an owner and remediation deadline. For public ports with direct exploitation risk, apply containment procedures under proper authority while preserving necessary configurations and evidence.

## 8. Safe checking and verification

Prefer passive verification from configuration and telemetry. When active verification is needed, check only in-scope assets using approved scan sources. Predefine source addresses, rate limits, timing, protocols, and stop conditions. Avoid broad scans or sending payloads to production services unnecessarily.

Verification steps may include:

- Reading socket/process inventory from agents or managed hosts.
- Inspecting firewall/security group rules and route tables from the control plane.
- Reconciling listeners at load balancers, ingresses, and service meshes.
- Checking flow logs to identify actual connecting sources.
- Attempting a lightweight connection from a permitted source point to confirm access scope.
- Verifying from a non-permitted source point that connections are blocked, if permitted by the test plan.

A scan result of "closed" reflects only observations from that source and time. A firewall may block the scanner while still allowing another source; UDP may not respond even when the service is active. Note method limitations and combine with configuration/runtime data.

## 9. Lifecycle and drift control

Every approved port requires a purpose, owner, source range, expiry, and closure mechanism. For temporary changes, use expiring rules or automated reminder tickets. When migrations or troubleshooting finish, verify that listeners and rules are removed across every layer.

Integrate port reviews into pull requests and change management:

- Analyze IaC diffs to detect new inbound rules, listeners, and port mappings.
- Require owners to explain the service, access sources, and reason for opening the port.
- Review administrative and database ports under dedicated policies.
- Block rules expanding from narrow CIDRs to the entire Internet without approval.
- Reconcile runtime state after deployment to catch configuration mismatches.

Periodically reconcile baselines, cloud configs, host sockets, and flow logs. When a port is no longer used, confirm consumers have migrated before removing it. Do not retain a listener simply because no one knows who uses it; identify the owner and make an explicit lifecycle decision.

## 10. Example: new administrative port in a cluster

A team deploys an internal administrative tool on Kubernetes. A new Service is created with `type: NodePort`, opening a port on cluster nodes to incoming connections. The manifest has no approval ticket, and existing network policies allow traffic from multiple subnets.

The monitoring system correlates Kubernetes audit events, service inventory, and flow logs. The alert highlights namespace, service account, NodePort, node pool, access sources, and an unidentified owner. The team verifies the tool only requires access from the management network. They convert the service to an appropriate private model, restrict network policies to management sources, add authentication and logging, and retest from both the management network and an unauthorized source zone.

After verification, the team updates the baseline, owner, and change record, and adds a pipeline policy to detect new NodePorts or public LoadBalancers outside an approved list. The example shows that port monitoring must observe orchestration and network policies as well, because a service can be exposed without manually changing host configurations.

## 11. Operational metrics

Track metrics with clear denominators and scopes:

| Metric | Meaning |
|---|---|
| Asset port coverage | Percentage of critical hosts/workloads with up-to-date port inventories |
| Approved listener ratio | Percentage of active listeners matching the approved baseline |
| Unapproved port count | Number of new ports/listeners lacking an owner or change record |
| Public exposure drift | Number of changes opening ports from internal/partner to the Internet |
| Detection latency | Time from when a port appears to when it is detected |
| Triage/remediation time | Time to confirm and resolve unwanted changes |
| Overdue temporary rules | Number of expired temporary rules not yet closed or renewed |
| Telemetry health | Percentage of host/cloud/network sources reporting on time |

Review both false-positive alerts and missed changes. If an environment has incomplete inventory, do not compare its unapproved port count with a well-covered environment without noting the gap. Sample closed events to ensure verification evidence exists.

## 12. Common mistakes

- **Scanning only TCP:** misses UDP and specialized listeners. Combine host, cloud, and protocol-appropriate telemetry.
- **Monitoring only security groups:** misses listening processes, host firewalls, container mappings, and proxy listeners.
- **Monitoring only port numbers:** misses changes in bind addresses, source CIDRs, or backend services.
- **Treating an open port as a vulnerability:** overstates risk without knowing the service and exposure. Verify processes, permissions, and network paths.
- **Treating internal ports as safe:** ignores risk from compromised workloads. Check identity and segmentation.
- **Ignoring temporary ports:** troubleshooting rules can persist longer than intended. Attach expiries and automated reminders.
- **Closing alerts based on a single scan result:** results depend on source and timing. Reconcile across multiple layers.
- **Not monitoring agent/log health:** lost data lets changes go undetected. Create alerts for telemetry sources that stop reporting.
- **Not assigning owners:** no one decides whether a port is necessary. Link asset inventory and the service catalog.

## 13. New port monitoring checklist

- [ ] Identify in-scope hosts, cloud accounts, regions, clusters, subnets, and devices.
- [ ] Collect TCP/UDP listeners, bind addresses, processes, and workload identities.
- [ ] Collect firewalls, security groups, NACLs, routes, LBs, ingresses, and network policies.
- [ ] Link each port to a service, owner, purpose, exposure, and permitted sources.
- [ ] Establish an approved baseline with clear versions/timestamps.
- [ ] Detect new ports/listeners, bind-address changes, and source-scope expansions.
- [ ] Correlate events with change records, cloud audits, and runtime telemetry.
- [ ] Prioritize public, administrative, database, unencrypted, or unowned ports.
- [ ] Configure alerts for expired temporary rules and disrupted telemetry sources.
- [ ] Verify changes via multiple sources and safe in-scope checks.
- [ ] Close unneeded listeners/rules and verify across all layers.
- [ ] Track coverage, exposure drift, detection latency, and remediation time.

## Conclusion

New port monitoring detects when services begin listening or when network paths allowing access are expanded. An effective program combines socket/runtime state with firewalls, the cloud control plane, containers, Kubernetes, and flow logs; evaluates services, bind addresses, exposure, access sources, and owners; and verifies and resolves changes based on risk. Approved baselines, expiring temporary rules, and periodic drift checks help limit unnecessary ports in the attack surface.
