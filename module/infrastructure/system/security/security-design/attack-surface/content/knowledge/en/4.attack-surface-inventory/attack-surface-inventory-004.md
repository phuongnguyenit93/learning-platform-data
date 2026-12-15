# Port Inventory

A port inventory is a structured catalog of network ports and services in use or potentially reachable within an environment. In attack surface management, it helps answer: which hosts or workloads are listening on which ports, which protocols are used, which service stands behind each port, who owns it, which sources can connect, and whether opening the port serves a legitimate purpose.

Port inventorying is not just running a scanning tool and saving a list of port numbers. A port listening on a host is not necessarily reachable from external networks; a firewall allowing a port does not prove a service is running; a service can be exposed through a load balancer or NAT even when the backend process listens only on a private address. Therefore, data from hosts, containers, the cloud control plane, firewalls, load balancers, DNS, and approved network checks must be combined.

The objective is to maintain an accurate picture of network communication points, identify unnecessary or unexpectedly exposed services, understand access flows, and prioritize hardening based on reachability and impact. A port inventory is a component of the attack surface inventory and must link to assets, owners, identities, data, and service dependencies.

## 1. What Are Network Ports and What Does a Port Inventory Record?

In TCP and UDP, a port number is a 16-bit value used to distinguish service endpoints on an IP address. Port values range from 0 to 65535. A network connection is typically identified by the IP address, transport protocol, and port number at each end. For example, a server may provide HTTPS over TCP port 443 and a DNS service may accept queries over UDP port 53; DNS can also use TCP in certain situations.

A port inventory must describe more than port numbers. A useful record shows:

- The asset or network address owning the endpoint.
- Transport protocol, port number, and observed status.
- The process, container, or service expected to be using the port.
- The bind address or interface on which the service listens.
- Allowed source networks and actual destination.
- Exposure mechanisms through firewalls, NAT, load balancers, ingress, or gateways.
- Owner, purpose, environment, criticality, and associated data.
- Discovery source, observation timestamp, and verification evidence.

Distinguish three concepts:

1. **Listening port:** a port on which a process or service is listening on a host or network namespace.
2. **Reachable port:** a port that can be reached from a specific network source, accounting for routing, firewalls, security groups, NAT, and other control layers.
3. **Exposed service:** an actual service usable through an entry point, which may sit behind a reverse proxy, load balancer, API gateway, or forwarding appliance.

These three concepts are related but not synonymous. A service bound only to loopback may not accept direct connections from network interfaces; a port listening on all interfaces may still be blocked by a firewall; a non-public backend port may be reachable indirectly through a load balancer.

## 2. Distinguishing TCP, UDP, and Other Protocols

A port inventory must record the protocol because the same port number in TCP and UDP represents two distinct endpoints. Never store `53` without specifying TCP or UDP.

| Protocol | Characteristics | Example Uses |
|---|---|---|
| TCP | Connection-oriented with reliable delivery and ordering | HTTPS, SSH, SMTP, databases |
| UDP | Connectionless compared to TCP; applications handle reliability themselves when needed | DNS queries, DHCP, NTP, some voice/video services |
| SCTP | Transport protocol supporting multi-streaming and multi-homing within an association | Some telecommunications and signaling systems |
| ICMP/ICMPv6 | Network control messages; does not use TCP/UDP port numbers | Ping, routing error reporting, and Path MTU Discovery |

In many enterprise environments, TCP and UDP are the two primary groups to inventory. However, do not conclude a host has no open services merely because a tool checks only TCP. UDP, SCTP, ICMP, and other IP protocols can create their own communication surface. For non-port protocols, manage them in the corresponding protocol catalog, network rules, and access flows.

### Port Number Ranges

IANA categorizes TCP/UDP port ranges commonly referenced as follows:

| Range | Name | Meaning |
|---|---|---|
| 0–1023 | System/Well-Known Ports | Common system ports, typically associated with standard services |
| 1024–49151 | User/Registered Ports | Ports registered for applications or services |
| 49152–65535 | Dynamic/Private Ports | Range commonly used for dynamic or ephemeral ports |

This is an IANA classification convention; operating systems and applications may configure different actual ephemeral port ranges. A port in the high range is not inherently dangerous, and well-known ports such as 22, 80, or 443 are not inherently safe. Risk depends on the service, version, configuration, authentication, permissions, and reachability.

A client connection typically uses a temporary source port to connect to a service's destination port. Temporary source ports appear in sockets or flow logs but are not necessarily services to add to a listener catalog. When analyzing, distinguish destination ports providing services from source ports allocated by the OS for outbound connections.

## 3. Defining Port Inventory Scope

Before collecting data, clearly define the assets and networks in scope. A port inventory may apply to a single host, an application cluster, a cloud account, a subnet, an environment, or the entire organization. The scope must include relevant connectivity boundaries to avoid missing exposure points at intermediate layers.

Asset groups to consider:

- Physical servers, virtual machines, bare metal, and network appliances.
- Containers, pods, Kubernetes services, ingresses, and node ports.
- Serverless functions, managed runtimes, and platform services with endpoints.
- Load balancers, reverse proxies, API gateways, WAFs, and ingress controllers.
- Firewalls, NAT gateways, VPN concentrators, bastions, and remote management appliances.
- Databases, caches, message brokers, queues, search services, and telemetry systems.
- Internal services, administrative endpoints, monitoring, backups, and operational tools.
- Vendor or partner assets with connections into the organization's environment.

The inspection scope should specify:

| Scope Component | Examples to Define |
|---|---|
| Unit and owner | Application team, platform team, network team, and approving contact |
| Environment | Production, staging, development, sandbox, disaster recovery |
| Assets | Hostname, IP, resource ID, cluster, namespace, load balancer |
| Network ranges | Approved CIDR, VPC/VNet, subnet, VLAN, or network zone |
| Vantage point | From the Internet, VPN, internal network, application subnet, or admin point |
| Protocols | TCP, UDP, and other IP protocols to examine |
| Timing | Schedule, testing window, and traffic limits |
| Exclusions | Third-party systems, sensitive appliances, or assets not yet authorized for testing |

Results from one vantage point only show reachability from that location. A port blocked from the Internet may still be open from the internal network; a port intended only for administration may be reachable via VPN or bastion. For critical assets, check from approved representative network zones.

## 4. Data Sources for a Port Inventory

No single source always reflects all ports accurately. Combine configuration data, host state, and network observations for reconciliation.

| Source | Information Collectible | Limitations to Understand |
|---|---|---|
| Operating system | Listening sockets, PIDs, processes, bind addresses | Reflects only the queried host or network namespace |
| Container runtime/Kubernetes | Container port, service port, targetPort, nodePort, ingress | Port declaration does not prove the app is listening or reachable |
| Cloud control plane | Security groups, firewall rules, load balancer listeners, NAT, endpoints | Allowing configuration does not prove a backend service is active |
| Firewalls and network devices | Source/destination rules, protocol, port, NAT, and routing | Rules may not reflect actual paths if other routes or policies are missing |
| DNS and certificate inventory | Hostnames, records, certificates, and endpoint links | A DNS record does not prove a port is open or a service is active |
| Flow logs and network telemetry | Actual connections, source, destination, protocol, port, timestamp | Sees only traffic passing collection points within log retention |
| Approved scanners | Port status from test vantage point, service fingerprints | May be affected by firewalls, rate limits, or scanner configuration |
| CMDB and service catalog | Owner, purpose, application, environment, and dependencies | Manual information may lag behind actual state |

Identify authoritative sources for each field. For example, the OS is a good source for confirming binding processes; the cloud control plane shows configured listeners and policies; measurements from a defined network show reachability from that vantage point. Store source and timestamp for every observation to explain discrepancies.

### Checking on the Host

On Linux, the `ss` command can display listening sockets:

```bash
sudo ss -lntup
```

Here, `-l` filters listening sockets, `-n` shows numeric values instead of name resolution, `-t` selects TCP, `-u` selects UDP, and `-p` shows processes when permissions allow. Run it in the correct host or network namespace; containers may have a different view from the host.

On Windows PowerShell, TCP listeners can be viewed with:

```powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

For UDP endpoints:

```powershell
Get-NetUDPEndpoint |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

To identify the process on Windows, match the PID with `Get-Process -Id <PID>`. On Linux, `ss -p` or equivalent system tools can show process details. Querying requires appropriate privileges; missing PID details do not mean no service exists.

### Checking from a Network Perspective

Network scanners verify whether ports are reachable from a specific point. The example below is strictly for a host within an approved testing scope:

```bash
nmap -sT -sV -p 22,80,443 192.0.2.10
```

This command illustrates checking TCP connections and service identification on the three specified ports. `192.0.2.10` belongs to the documentation range and must be replaced with an authorized test address. UDP checking is usually slower and may yield indeterminate results because services do not respond; run it only when in scope with appropriate limits. Do not scan network ranges or third-party assets without explicit approval.

## 5. Interpreting Port States Correctly

Scan results typically describe port status from the scanner's vantage point. Do not interpret that state as an absolute conclusion about the entire environment's configuration.

| Common State | Practical Meaning | Handling in Inventory |
|---|---|---|
| Open | An application accepts connections or responds appropriately on the port from the test vantage point | Record endpoint, identified service, test vantage point, and timestamp |
| Closed | Host responds, but no application is listening on that port at the time of testing | Record observation; do not conclude the port will remain closed permanently |
| Filtered | Scanner cannot determine state due to filtering or lack of expected response | Keep status indeterminate and check firewalls/routes from other sources |
| Open\|Filtered (UDP) | Insufficient response to distinguish an open service from filtered packets | Reconcile against host configs, logs, or an approved safe application check |
| Unfiltered | Reachable, but certain scan methods cannot tell if an application is listening | Combine with host data and service checks |

With UDP, many services do not respond to an invalid probe packet. An `open|filtered` result therefore proves neither that the port is open nor that a firewall is blocking it. Reconcile using host state, logs, or an approved safe application check.

Port status can change over time due to service restarts, autoscaling, deployments, firewall updates, or IP address reuse. Always save `observed_at`, source, and vantage point. When evaluating trends, compare observations made with the same scope and method.

## 6. Understanding Bind Addresses and Reachability

The bind address indicates which interface or address on the server a service listens on. This is critical information for interpreting exposure.

| Bind Address | Common Interpretation |
|---|---|
| `127.0.0.1` | IPv4 loopback; normally accepts connections only from the same host |
| `::1` | IPv6 loopback; normally accepts connections only from the same host |
| `0.0.0.0` | Listens on all local IPv4 addresses of the network namespace |
| `::` | Listens on all local IPv6 addresses; dual-stack behavior depends on OS and socket configuration |
| Specific IP address | Listens on the designated interface or address |

Binding to `0.0.0.0` or `::` does not automatically mean the service is exposed to the Internet. Reachability also depends on routable addresses, firewalls, security groups, NAT, proxies, and other control layers. Conversely, binding to a private address is insufficient to conclude a service cannot be accessed from another network zone.

When determining exposure, trace the path from source to service:

1. Which addresses and ports does the host or workload have listeners on?
2. Which interface or network namespace owns the listener?
3. Is the destination address routable from the test source?
4. Which sources do firewalls, security groups, network policies, and ACLs permit?
5. Do NAT, load balancers, ingress, or reverse proxies forward to the backend port?
6. Does the service have appropriate authentication, authorization, and access limits?

The key is evaluating the complete access path. A backend service without a public IP can still serve Internet users through a public load balancer; the inventory should link the public listener to the target group and backend port.

## 7. Designing a Schema for the Port Inventory

Each record should represent a specific endpoint or a specific rule/access path. If a service listens on multiple addresses or protocols, store separate endpoints or a sufficiently clear relational model to avoid losing detail.

| Field Group | Suggested Fields | Purpose |
|---|---|---|
| Identification | Port record ID, asset ID, endpoint ID | Link records to assets and endpoints |
| Protocol | Transport protocol, port number | Distinguish TCP, UDP, and other protocols |
| Listener | Bind address, interface, namespace, process/PID | Identify where the service is listening |
| Service | Service name, process, product, version, banner/fingerprint | Understand the function and technology behind the port |
| Access path | Source zone/CIDR, destination, firewall rule, NAT/LB mapping | Identify who can connect and through which layers |
| Status | Listening, reachable, filtered, closed, unknown | Distinguish host observations from network observations |
| Environment | Production, staging, development, region, subnet | Place the port in proper context |
| Accountability | Service owner, technical owner, operations contact | Assign reviews and remediation |
| Purpose | Business purpose, approved/exception status | Determine whether the port is necessary |
| Controls | Authentication, TLS, segmentation, logging, rate limit | Record relevant protective measures |
| Evidence | Source, scanner vantage point, observed_at, scan ID | Traceability and freshness assessment |

Example record for an HTTPS service:

```yaml
port_record_id: web-orders-prod-tcp-443
asset_id: orders-api-prod
environment: production
endpoint:
  address: 10.20.4.15
  bind_address: 0.0.0.0
  transport: tcp
  port: 443
listener:
  service: orders-api
  process: orders-api
  version: "4.8.2"
exposure:
  reachable_from: internet
  public_frontend: orders-public-lb
  backend_mapping: tcp-443-to-tcp-8443
controls:
  tls: required
  authentication: oauth2
  logging: enabled
ownership:
  service_owner: commerce-platform
  operations_team: platform-oncall
approval:
  status: approved
  review_date: 2026-11-28
discovery:
  host_source: os-socket-inventory
  network_source: approved-external-scan
  observed_at: 2026-11-28T09:00:00Z
```

Values are illustrative only. Do not store secrets, tokens, or credentials in the port inventory. If a service is exposed through a load balancer, record the link between the frontend listener and backend mapping rather than recording only a single port.

## 8. Mapping Ports to Services and Owners

A port number often suggests a service, but it does not prove what service is actually running. For example, TCP 443 is commonly used for HTTPS, yet may carry another protocol; an HTTPS application may also run on a custom port. Therefore, use process info, application configurations, service discovery, or validly collected banners/fingerprints to verify.

The port inventory should link ports to:

- **Service catalog:** service name, business purpose, environment, and criticality.
- **Asset inventory:** host, VM, container, pod, load balancer, or managed service.
- **Ownership:** business owner, technical owner, and operations team.
- **Configuration as Code:** declaration source for listeners, firewalls, ingress, or service ports.
- **Change record:** ticket or pull request approving opening, closing, or modifying the port.
- **Dependency map:** callers, backends, databases, brokers, and downstream services.

If no owner is found, mark `owner_unknown`, record the discovery source, and assign a contact to verify. Do not automatically assign ownership based on hostname, VM creator, or subnet-owning team without confirming accountability for the service.

## 9. Port Inventorying in Cloud, Containers, and Kubernetes

In modern infrastructure, ports may be mapped across multiple layers. A port inventory that reads only socket state inside containers will not fully reflect how services are exposed.

### Cloud and Load Balancers

Inspect load balancer listeners, target groups, health checks, security groups, network ACLs, firewalls, route tables, NAT, and private endpoints. Distinguish frontend listeners from backend ports. For example, a load balancer may accept HTTPS on TCP 443 and forward to the application on TCP 8443. Inventorying only backend ports can miss Internet entry points; inventorying only port 443 can obscure which backend receives the traffic.

### Containers

Distinguish:

- The port on which the process listens inside the container.
- The port declared in the image or manifest.
- The port published to the host.
- The port used by a service or proxy to forward traffic.

An `EXPOSE` directive in an image does not automatically open a port to the network. Check runtime configuration, network mode, published ports, host firewall, and actual access paths.

### Kubernetes

Fields commonly requiring reconciliation:

- `containerPort`: port declared for the container; the declaration alone does not guarantee a process is listening.
- `Service.port`: port exposed by the Kubernetes Service.
- `targetPort`: destination port on the pod.
- `nodePort`: port opened on nodes for corresponding Service types.
- `Ingress` or Gateway listener: point receiving HTTP/HTTPS or supported protocol traffic.
- `NetworkPolicy`: rules permitting or restricting flows between pods/namespaces.

A `ClusterIP` Service is normally reachable only inside the cluster per network configuration; `NodePort` or `LoadBalancer` can extend reachability to nodes or external networks. Actual results also depend on CNI, cloud integration, firewalls, and cluster configuration. Link services, ingresses, pods, nodes, and cloud listeners to see the full path.

## 10. Assessing Risk of Ports and Services

Risk should not be assessed solely from port numbers. The same port can serve different services with different protections and impacts. Combine reachability, function, version, authentication, permissions, and asset value.

| Factor | Assessment Question |
|---|---|
| Exposure | Is the port reachable from the Internet, internal network, VPN, or only designated workloads? |
| Service identity | Which process uses the port? Are version and configuration verified? |
| Authentication | Does the service require authentication? Are there administrative interfaces or anonymous access? |
| Authorization | Are callers restricted by action, object, and tenant? |
| Data sensitivity | Does the service process public, internal, or sensitive data? |
| Privilege | With which OS, cloud, or database permissions does the service run? |
| Vulnerability | Does the version have known vulnerabilities or is it end-of-support? |
| Segmentation | From which network zones is the port reachable? Is egress restricted? |
| Monitoring | Are connection logs, anomaly alerts, and a receiving owner present? |
| Business need | Is the port still necessary and approved? |

Cases generally needing prioritization:

- Public administrative or remote access ports lacking proper access controls.
- Databases, caches, message brokers, or control interfaces unexpectedly exposed to the Internet.
- Unauthenticated services or services using default credentials.
- Ports with unknown owners, unknown purpose, or no longer in use.
- Legacy services, unsupported versions, or services with critical vulnerabilities.
- Internal ports reachable from many unnecessary zones while running with broad permissions.

A public port 443 may be acceptable if it is an approved application frontend with appropriate controls. An internal-only administrative port can still pose high risk if many workstations or untrusted workloads can reach it. Assessment must be context-based.

## 11. Remediating Unnecessary or Mis-exposed Ports

When an unnecessary port is found, verify purpose and dependencies before closing it. Stopping a listener or deleting a firewall rule too hastily can disrupt services, health checks, replication, or operational flows.

Recommended remediation workflow:

1. Verify asset, process, service, and owner.
2. Reconcile against service catalog, IaC, firewall rules, load balancers, and change records.
3. Identify callers, source networks, run schedules, health checks, and related dependencies.
4. Confirm whether the port is still needed; if so, define minimal access sources.
5. Prepare an approved change, deployment plan, and rollback plan.
6. Close the listener or restrict access sources; update policies at the appropriate layers.
7. Re-test from the host and relevant network vantage points, verifying the application still works.
8. Update the inventory, approval status, and post-change evidence.

Prioritize removing unused listeners, narrowing source scope, isolating administrative interfaces, using private endpoints, and applying segmentation. If a port must remain open, protect the underlying service with strong authentication, least privilege, encryption, patching, and appropriate logging.

## 12. Scoped Port Inventory Testing

Checking ports can affect availability or generate abnormal traffic. Before scanning, clearly define testing authorization, assets, traffic sources, and limits.

A test plan should record:

- Objective: verifying listeners, checking exposure, reconciling firewalls, or finding undeclared services.
- Authorized list of IPs, hostnames, resource IDs, subnets, and environments.
- Protocols and ports to check; rationale for scope selection.
- Scanner placement: Internet, VPN, application subnet, or management network.
- Timing, rate, concurrency, and impact limits.
- Excluded systems, sensitive appliances, and third-party services.
- Contacts, stop conditions, and handling of unexpected findings.
- Result storage, information protection, and evidence retention period.

Combine methods:

1. **Host-based discovery:** collect sockets, PIDs, processes, bind addresses, and network namespaces.
2. **Configuration review:** inspect firewalls, security groups, load balancers, NAT, ingress, and NetworkPolicies.
3. **Network observation:** check from approved zones to determine reachability.
4. **Service verification:** correlate processes, configurations, and fingerprints to identify the actual service.
5. **Change validation:** compare results before and after closing or restricting ports.

Do not treat a single scan as complete proof for the entire environment. Scanners may miss assets that are shut down, blocked, active only on schedules, or reachable only from a different network. Document observation limits so readers understand the results.

## 13. Tracking Changes and Maintaining the Inventory

A port inventory quickly becomes outdated if collected only once. New deployments can create listeners; a firewall rule can open additional sources; autoscaling can create instances; a load balancer can add targets; a test service can be left behind after a project ends.

Events to monitor:

- Newly created listeners, port mappings, or service endpoints.
- Changes to firewalls, security groups, network ACLs, or NetworkPolicies.
- Changes to load balancers, ingress, NAT, public IPs, or DNS mappings.
- Changes to container images, Kubernetes Services, NodePorts, or Gateway listeners.
- New processes starting to listen on sensitive ports.
- Services shutting down while firewall rules or public mappings persist.
- Ports opened temporarily whose exceptions have expired.
- Changes in service owner, environment, or purpose.

For Infrastructure as Code, inspect listener and network rule changes in pull requests, paired with policy-as-code to detect administrative or database ports opened beyond scope. For manually configured assets, use cloud audit logs, network configuration management, and host telemetry. Combine event-driven monitoring with periodic synchronization to catch missed events.

Every new finding should be reconciled with the existing inventory. If an unapproved port appears, open a request to verify owner and purpose. If a listener disappears, confirm the service was retired or moved before marking it closed; a single scan receiving no response is insufficient to prove the port was removed.

## 14. Port Inventory Tracking Metrics

Metrics should tell teams their observation coverage, exposure levels, and remediation effectiveness.

| Metric | Meaning |
|---|---|
| Percentage of in-scope assets with fresh port inventory data | Measures coverage and freshness |
| Count of listeners unmapped to a service or owner | Identifies endpoints with unclear accountability |
| Count of unapproved public ports | Tracks unexpected exposure |
| Count of administrative ports reachable from unnecessary zones | Tracks administrative access risk |
| Count of unsupported services or services with critical vulnerabilities | Measures technical risk of services |
| Count of inactive ports still permitted by policy | Identifies redundant rules |
| Time from discovery to owner assignment | Measures coordination efficiency |
| Time to remediate unexpectedly exposed ports | Measures attack surface reduction effectiveness |
| Percentage of port exceptions reviewed on time | Measures exception governance quality |

Each metric needs a clear definition, denominator, scope, data source, and measurement cadence. Do not set a target to minimize port counts at all costs; some ports are required for business operations. The objective is to eliminate or restrict unnecessary ports and ensure every critical communication point has an owner and appropriate controls.

## 15. Practical Example: Finding an Unexpectedly Exposed Admin Service

A security team inspects a cloud production environment from an Internet vantage point and discovers an administrative endpoint on TCP 8443. The CMDB lists only application HTTPS port 443. The team correlates DNS, load balancer listeners, target groups, security groups, and host sockets to confirm endpoint 8443 forwards to an admin interface on the application server.

Verification shows the listener was created during an earlier test change. The security group rule permits broader sources than expected; the admin interface uses authentication but is not on the approved public endpoint list. The owner confirms direct Internet access is unnecessary.

| Finding | Meaning | Action |
|---|---|---|
| TCP 8443 missing from inventory | Unrecorded communication point | Add record, owner, and discovery source |
| Load balancer forwards to host port 8443 | Backend reachable via frontend | Record frontend/backend mapping and access path |
| Rule permits overly broad sources | Reachability larger than needed | Restrict sources to approved administrative zones |
| Admin interface does not need public access | Unintended public exposure | Remove public listener and verify alternative management path |
| Test change never revoked | Incomplete exception lifecycle | Add expiration date and post-change verification |

The team works with the owner to update the configuration, verifies Internet access no longer succeeds, and confirms management via VPN still works. Afterward, the inventory is updated with status, evidence, change record, and alerts for new listeners on administrative ports.

## 16. Common Mistakes

- **Storing only port numbers:** lacking protocol, bind address, asset, service, and owner prevents proper endpoint assessment.
- **Equating listeners with exposure:** ignoring firewalls, routing, NAT, load balancers, and caller vantage points.
- **Equating firewall allow rules with running services:** an allow policy does not prove a process is accepting connections.
- **Scanning only TCP:** omitting UDP and non-port protocols when relevant to scope.
- **Assigning service names by port number without verification:** applications may run on custom ports or use different protocols.
- **Failing to distinguish source and destination ports:** adding client ephemeral ports into the listener catalog.
- **Ignoring IPv6:** checking only IPv4 can miss IPv6 reachability paths.
- **Treating `0.0.0.0` as Internet-facing:** an all-interface bind describes only the local listener; network paths must be verified.
- **Scanning without scope or limits:** can impact devices and services outside the target scope.
- **Failing to update after deployments:** the inventory quickly ceases to reflect environment state.

## 17. Port Inventory Implementation Checklist

- [ ] Asset scope, subnets, environments, and testing vantage points are defined.
- [ ] TCP, UDP, and relevant protocols are included.
- [ ] Listeners are collected from appropriate hosts, containers, or network namespaces.
- [ ] Bind addresses, interfaces, ports, and processes/services are recorded.
- [ ] Firewalls, security groups, NAT, load balancers, ingress, and network policies are reconciled.
- [ ] Listening, reachable, filtered, and unknown states are distinguished.
- [ ] Frontend ports are linked to backend mappings and owners.
- [ ] Every critical port has a purpose, owner, and approval status.
- [ ] Admin, database, cache, and broker ports receive dedicated exposure reviews.
- [ ] Services are verified by configuration or appropriate fingerprinting, not solely by port number.
- [ ] Scanning plans specify scope, timing, limits, and stop conditions.
- [ ] Changes to listeners, firewalls, and load balancers are tracked.
- [ ] Unnecessary ports are closed or restricted after verifying dependencies.
- [ ] Post-remediation results are re-verified and the inventory is updated.

An effective port inventory must combine host listeners with network access paths and the actual services behind the ports. When every endpoint has a protocol, owner, purpose, exposure, evidence, and change history, security teams can detect unnecessary ports, restrict access paths, and maintain an attack surface aligned with operational needs.
