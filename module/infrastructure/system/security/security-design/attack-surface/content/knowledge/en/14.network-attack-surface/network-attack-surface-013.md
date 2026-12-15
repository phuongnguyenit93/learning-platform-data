# Network Policy

A network policy is a set of rules defining which sources are permitted to connect to which destinations, in which direction, over which protocols and ports, and under what conditions. Policies can be enforced at firewalls, cloud security groups, network ACLs, hosts, container platforms, Kubernetes, or service meshes. The goal is to constrain connectivity to necessary paths among users, workloads, services, and network zones while minimizing unintended access if a component is compromised.

In the network attack surface, network policies translate connectivity diagrams into controls that can be deployed, verified, and monitored. Without explicit policies, subnets or workloads often connect far more broadly than required. A flaw in a public application can then open a path to databases, caches, management endpoints, or other internal services.

Network policies do not replace application authentication and authorization. Network policy governs whether a connection can traverse the network; service identity determines which workload is calling; authorization determines what the caller may do. All three layers must work together to limit lateral movement and out-of-scope data access.

## 1. Objectives and scope of network policies

A sound policy answers:

- Which sources need to connect?
- Which destinations need to accept connections?
- Is traffic flowing as ingress or egress?
- Which protocols and ports are required?
- Which business or operational function does the connection serve?
- Are callers identified by IP, subnet, workload identity, namespace, service account, or other attributes?
- At which layer is the policy enforced, and through which paths could it be bypassed?
- Who owns the rule, who approves it, and when must it be reviewed?

Network policies apply across multiple scopes:

| Scope | Examples | Purpose |
|---|---|---|
| Network zone | User, application, database, management subnets | Isolate zones by trust level |
| Host | Firewalls on servers or VMs | Restrict connections to processes on the host |
| Cloud resource | Security groups, network ACLs, firewall policies | Control traffic across resources and subnets |
| Container | Container platform network policies | Restrict traffic between containers or pods |
| Kubernetes workload | NetworkPolicies by pod and namespace | Control east-west and north-south cluster traffic |
| Service mesh | Inter-service authorization and traffic policies | Enforce controls at service/application protocol layers |

Clearly document which policy acts as the primary enforcement source. A rule in documentation or a manifest has no real effect unless the controller, CNI, firewall, or router actually enforces it.

## 2. Flow modeling and trust boundaries

Before writing rules, map data and connectivity flows. Segmenting by role and sensitivity clarifies where boundaries belong.

Common zones:

- **Internet/edge:** users, partners, and public network traffic.
- **DMZ/ingress:** CDNs, WAFs, reverse proxies, ingress gateways, and load balancers.
- **Application:** frontends, APIs, and business-logic workloads.
- **Data:** databases, caches, search, and object storage endpoints.
- **Management:** SSH/RDP, control planes, deployment agents, and admin interfaces.
- **Observability:** metrics, logging, tracing, and monitoring collectors.
- **Shared services:** DNS, identity providers, time services, message brokers, and secrets services.

Each flow must specify source, destination, direction, protocol, port, identity, data, and purpose. For instance, an API workload in the application zone connects over TCP to the database service on the database port; the database has no reason to accept direct connections from user subnets or the Internet.

Avoid segmenting solely by physical location or CIDR. Workloads sharing a subnet can hold different trust levels. Conversely, services in different subnets may legitimately communicate when governed by explicit identities and policies. Segment around function, data, privilege levels, and attack paths.

## 3. Ingress and egress policies

Network policies typically govern two directions:

- **Ingress:** traffic entering a workload, host, subnet, or service.
- **Egress:** traffic leaving a workload toward another destination.

Ingress controls limit who can reach a service. Egress controls stop workloads from making arbitrary connections to the Internet, internal networks, or sensitive services.

Examples:

| Workload | Required ingress | Required egress |
|---|---|---|
| Web frontend | From ingress/load balancer | APIs, DNS, required services |
| API service | From frontend or API gateway | Databases, identity providers, message brokers |
| Database | From approved API workloads | Backup, monitoring, or replication |
| Monitoring agent | From collectors or control plane per design | Monitoring backend |
| Management service | From admin network or bastion | Required identity, logging, and control planes |

Never focus solely on ingress. A compromised workload can use egress to fetch tools, exfiltrate data, or probe sibling services. Egress allowlists constrain outbound paths and generate clear anomaly signals.

Account for both connection initiation and return traffic. Stateful firewalls normally track and permit return traffic for established sessions automatically. Stateless ACLs or firewalls require explicit rules for both directions and ephemeral port ranges per platform mechanics.

## 4. Default deny and allowlists

Default deny drops traffic lacking an explicit permit rule. This approach makes policies easier to reason about and prevents newly deployed services from automatically inheriting broad network access.

Design workflow:

1. Identify legitimate flows from applications, dependencies, and operations.
2. Record source, destination, protocol, port, direction, and owner.
3. Start with default-deny policies at the appropriate scope.
4. Add minimal allow rules for verified flows.
5. Account for DNS, health checks, monitoring, backups, and foundational dependencies.
6. Test from both permitted and unauthorized sources.
7. Monitor deny logs to catch overlooked dependencies.
8. Review and remove temporary or obsolete rules.

Roll out default deny incrementally by zone or workload with a transition plan. Applying it abruptly at wide scale can break DNS, identity, monitoring, backups, or critical operations. Gather flow evidence, test in staging, and deploy in stages with rollback readiness.

Allowlists must be granular. Rules allowing "any source in private CIDR to any port" are overly broad. When identity-based selectors are unavailable, scope tightly by subnet, security group, interface, protocol, and port based on verified need.

## 5. Components of a network rule

Maintainable rules carry enough metadata to explain why they exist and how to verify them.

| Field | Description |
|---|---|
| Rule ID | Unique identifier |
| Direction | Ingress or egress |
| Source | IP, CIDR, subnet, security group, namespace, pod, or service identity |
| Destination | Target resource, workload, subnet, or service |
| Protocol | TCP, UDP, ICMP, or supported protocol |
| Port | Single port, port range, or required port set |
| Action | Allow, deny, or behavior per platform evaluation order |
| Environment | Production, staging, development, or sandbox |
| Purpose | Business or operational flow served |
| Owner | Accountable team |
| Approver | Approving person or role |
| Expiration | Expiration timestamp for temporary exceptions |
| Evidence | Ticket, flow log, diagram, or supporting docs |
| Review date | Most recent review date |

Not all platforms evaluate rule precedence identically. Some firewalls evaluate sequentially (first-match or policy objects), cloud security groups often aggregate permissive rules on a resource, network ACLs evaluate ordered stateless rules, and some policies are additive. Confirm the exact semantics of the enforcement engine before concluding whether an allow or deny rule takes effect.

## 6. Stateful and stateless filtering

Stateful firewalls track connection state and can automatically permit return packets belonging to an established session. Stateless filtering evaluates every packet independently against rules without maintaining full session state.

| Characteristic | Stateful | Stateless |
|---|---|---|
| Connection tracking | Maintains state tables or equivalents | Does not track session state |
| Return traffic | Normally permitted for open sessions | Requires explicit rules for return direction |
| Rule management | Simpler for bidirectional flows | Must define both directions and ephemeral ports |
| Resources | Incurs state-table memory/CPU overhead | Less session-state dependency |
| Config risks | Session timeouts and state handling | Missing return rules or overly wide port ranges |

Security groups on many cloud platforms behave statefully, while network ACLs often operate statelessly; verify exact behavior in platform documentation. Never apply one cloud provider's assumptions blindly to every firewall or appliance.

For stateless rules, understand client ephemeral source ports, return traffic, and how operating systems allocate ephemeral ports. Avoid opening wide port ranges whenever architecture and platform docs support narrower bounds.

## 7. Network policies in the cloud

Cloud network policies encompass security groups, network ACLs, route tables, cloud firewalls, private endpoint policies, and policies tied to load balancers or network interfaces.

These layers serve distinct roles:

- **Security groups:** typically attached to interfaces or resources, governing ingress/egress by source, destination, protocol, and port.
- **Network ACLs:** typically applied at subnets, often stateless with ordered rule evaluation.
- **Cloud firewalls:** enforce centralized policies across boundaries or inspection points.
- **Route tables:** dictate packet paths; having a route does not imply policies permit traffic.
- **Private endpoint policies:** restrict which consumers or resources can use private service links.
- **Load balancer policies:** govern listeners, backends, and forwarding paths to services.

Evaluate routing and filtering together. Traffic succeeds only when a valid route exists and every control layer along the path permits it. A broad allow rule at one layer might not expose a service if another layer blocks it; conversely, adding a route or peering connection can suddenly make a stale rule dangerous.

Cloud policy reviews must cover IPv4 and IPv6, cross-account access, peering, transit gateways, VPNs, NAT, public endpoints, and service-managed auto-generated rules. Never inspect only the console; reconcile IaC, API exports, and live runtime state.

## 8. NetworkPolicy in Kubernetes

Kubernetes `NetworkPolicy` is an API resource controlling traffic to and from selected pods within a namespace. Enforcement requires a network plugin (CNI) that supports `NetworkPolicy`. Creating a manifest provides zero filtering if the cluster runs an unsupported CNI or enforcement is misconfigured.

Key semantics:

- `NetworkPolicy` is namespaced and selects pods via `podSelector`.
- `policyTypes` specifies ingress, egress, or both.
- Once a pod is isolated for a direction, only traffic explicitly allowed by matching `NetworkPolicy` rules is permitted in that direction.
- Allow rules across multiple `NetworkPolicy` objects affecting the same pod combine additively; one policy cannot override another with a deny.
- `podSelector` and `namespaceSelector` inside the same peer entry combine via logical AND.
- Standard `NetworkPolicy` provides no ordered deny precedence like traditional firewalls; allow rules are additive.
- Standard `NetworkPolicy` filters primarily by pod, namespace, IP block, protocol, and port; it does not natively provide FQDN or full L7 semantics.

Example default-deny ingress and egress for all pods in a namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: app
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

This policy selects every pod in namespace `app` and isolates both directions. Because no allow rules are declared, new inbound and outbound connections for those pods are blocked, subject to platform-specific behaviors or traffic outside `NetworkPolicy` scope.

Example allowing API pods to accept traffic from the frontend namespace and connect to database pods:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-traffic
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: frontend
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: database
      ports:
        - protocol: TCP
          port: 5432
~~~

Inside each peer item above, `namespaceSelector` and `podSelector` sit in the same element, so both must match. Adjust labels, namespaces, and ports to match the live cluster. If the API also needs DNS, an identity provider, telemetry, or other dependencies, add matching egress rules.

## 9. DNS and foundational dependencies

Enabling default-deny egress can strip workloads of DNS resolution. Applications cannot reach services by hostname without access to the configured resolver.

Verify:

- Which resolver pods, hosts, or VMs use.
- Whether DNS runs over UDP, TCP, or both.
- Which namespace, subnet, or network zone hosts the resolver.
- Whether DNS proxies, node-local caches, or service mesh DNS interception exist.
- Whether DNS queries exit the cluster to external resolvers.
- Whether domain restrictions or query logging are required.

Standard Kubernetes `NetworkPolicy` typically opens rules to DNS pods by label and port, though exact labels and topologies vary per cluster. Some CNIs offer extended FQDN policies, which are non-portable across standard `NetworkPolicy`. Verify how the CNI handles DNS, resolved IPs, caching, and IP shifts.

Beyond DNS, default-deny egress impacts identity providers, secret managers, time services, logging, metrics, backups, package registries, and cloud metadata endpoints. Map every dependency from actual flows and open only required targets.

## 10. Network policies and service identity

IPs and subnets represent only a transient network location. In autoscaling, container, and cloud environments, addresses churn rapidly. Purely IP-based policies are hard to maintain and risk granting rights to unrelated workloads when IPs are recycled.

Where platforms support it, pair network policies with workload identities:

- Service accounts or workload identities.
- mTLS between services.
- Certificates or SPIFFE-like identities per architecture.
- Security group references or resource selectors.
- Authorization policies by service, namespace, or workload attributes.
- Audience- and scope-restricted tokens for target services.

Network policy restricts connections from unneeded sources. Service identity authenticates callers. Authorization policies restrict operations and resources. Never let one layer completely replace the others.

For sensitive services, enforce both an approved network path and a valid service identity. This limits impact if an authorized host or pod is compromised.

## 11. Egress control and limiting outbound connections

Egress policies restrict where workloads can initiate outbound connections. This is critical for mitigating command-and-control channels, exfiltration, and lateral movement.

Destination categories to classify:

- Internal APIs and databases.
- Identity providers, secrets services, and key management.
- DNS and time services.
- Package registries, container registries, and artifact repositories.
- SaaS or partner APIs.
- Telemetry, logging, and monitoring.
- Business-approved Internet destinations.
- Cloud metadata endpoints or control planes.

Never grant workloads open Internet egress when only specific services are required. For destinations with changing IPs, consider egress proxies, service gateways, FQDN-aware firewalls, or platform equivalents. Evaluate DNS resolution and TLS hostname validation to avoid permitting unintended destinations.

Avoid static IP allowlists without automated update pipelines when providers rotate IP ranges. Conversely, allowing an entire provider root domain can be overly permissive. Match control granularity to platform capabilities and workload sensitivity.

## 12. Ports, protocols, and application-layer policies

Network-layer policies rely on IP, protocol, and port. Those attributes do not prove which application actually runs on the port. Services can run on non-standard ports, tunnel traffic, or multiplex protocols over a single connection.

When finer control is needed, layer on:

- L7 policies by HTTP method, host, path, or header.
- Service mesh authorization by service identity and operation.
- API gateway policies by route, scope, or consumer.
- Database proxies or broker ACLs by user, schema, topic, or action.
- TLS inspection only when supported by appropriate architecture, authorization, and requirements.

Never treat port 443 as inherently safe traffic just because it usually carries HTTPS. Workloads can connect to vastly different services over port 443. Pair destination policies with identity, TLS certificates, and application authorization.

Operational protocols like ICMP also deserve deliberate policy. Blocking all ICMP breaks path MTU discovery and troubleshooting; permitting it broadly leaks info or aids reconnaissance. Specify required ICMP types rather than applying blanket rules blindly.

## 13. Precedence, overlap, and policy semantics

Different platforms resolve rules differently:

- Firewalls may evaluate by explicit order, first-match, or policy objects.
- Cloud security groups commonly merge allow rules attached to a resource.
- Network ACLs use ordered stateless rules.
- Kubernetes `NetworkPolicy` sums allow rules per direction.
- Service meshes enforce deny/allow precedence per implementation.

Consequently, policies cannot simply be copied verbatim across platforms. Document engine semantics, default behavior when no rule matches, duplicate rule handling, stateful return traffic, and multi-layer interactions.

When reviewing a policy set, determine the **effective policy**: the net outcome combining security groups, firewalls, routes, network policies, host firewalls, and service mesh policies. Inspecting a single rule in isolation cannot tell whether a flow is permitted.

## 14. Rule sprawl, exceptions, and policy lifecycle

Rule sprawl occurs as policies accumulate duplicate, overly broad, ownerless, or obsolete rules. Over time, temporary exceptions calcify into permanent access.

Every rule needs:

- Business or operational purpose and flow.
- Accountable owner.
- Exact sources and destinations.
- Protocol, port, and direction.
- Expiration if temporary.
- Evidence of need and approval.
- Review date and revocation criteria.

Lifecycle workflow:

1. Connection request initiated by the application owner.
2. Network and security teams verify flow, data, and source/destination.
3. Rule checked against least-privilege baselines.
4. Change reviewed and deployed via IaC or change process.
5. Testing verifies both allowed and denied flows.
6. Telemetry monitored post-deployment.
7. Rule reviewed periodically or when owners, workloads, or architectures change.
8. Obsolete rules revoked with retained evidence.

Emergency rules require an owner, short expiration, and post-incident review. Never let emergency changes turn into permanent exceptions.

## 15. Infrastructure as Code and drift control

Network policies should be managed so they can be reviewed, version-controlled, and reproducibly deployed. Infrastructure as Code (IaC) tracks changes and reduces inconsistent manual edits.

Practices to adopt:

- Store policies in access-controlled repositories.
- Review diffs prior to applying.
- Use standardized modules or templates featuring default deny and minimal rules.
- Validate schemas and policy semantics in CI.
- Flag overly broad CIDRs or ports automatically.
- Reconcile runtime state against declarative configurations.
- Detect out-of-band modifications.
- Separate secrets and credentials from policy files.
- Maintain rollbacks and workflows for handling breaking policy deployments.

IaC does not automatically ensure policies are secure. A flawed template can replicate overly broad rules across every environment. Pair with policy-as-code or automated checks catching wildcards, public exposure, management ports, and ownerless exceptions.

Investigate drift thoroughly: manual edits might reflect valid incident response or unauthorized tampering. Check audit logs, change tickets, and deployment history before reverting to baseline.

## 16. Testing network policies

Testing must prove policies are enforced in the data plane, not merely accepted by manifests or control-plane APIs.

Test categories:

1. **Allowed flows:** legitimate sources reach intended services and ports.
2. **Denied flows:** unauthorized sources cannot connect.
3. **Ingress/egress:** verify both directions independently.
4. **Return traffic:** confirm stateful or stateless behavior matches design.
5. **DNS and dependencies:** workloads still reach approved foundational services.
6. **IPv4/IPv6:** policies enforce across every active address family.
7. **Segmentation:** workloads in other zones or namespaces cannot reach out-of-scope targets.
8. **Identity:** connections from allowed network sources with wrong identities are still rejected at the service layer.
9. **Policy overlap:** verify effective policy when multiple rules or policies combine.
10. **Failover and scaling:** newly scaled endpoints or pods receive matching policies.
11. **Bypass paths:** inspect node ports, host networking, direct backends, VPNs, and alternate routes.
12. **Performance:** assess latency, connection tracking, and rule overhead under load.

Run tests in approved environments, sources, targets, and windows. Use safe test workloads or endpoints; never generate traffic capable of disrupting production. Document source, destination, protocol, port, policy version, timestamp, and outcome.

## 17. Troubleshooting when policies block legitimate traffic

A failed connection may stem from routing, DNS, firewalls, security groups, network ACLs, Kubernetes `NetworkPolicy`, service mesh, host firewalls, or the application itself. Trace along the path instead of immediately widening rules.

Troubleshooting sequence:

1. Confirm hostname resolves to the expected address.
2. Confirm the service listens on the right interface and port.
3. Verify routes from source to destination and return path.
4. Check firewalls, security groups, and network ACLs at every layer.
5. Check `NetworkPolicy` selectors and `policyTypes` in Kubernetes.
6. Confirm the CNI or plugin supports and actively enforces the policy.
7. Check service mesh, mTLS, and authorization policies.
8. Check host firewalls and process logs.
9. Verify the application is not rejecting the request after network connection succeeds.
10. Use flow logs or packet metadata to pinpoint the exact drop point.

Never troubleshoot by opening full CIDRs or all ports. Pinpoint the blocking layer, add a minimal owned rule, and re-run negative tests afterward.

## 18. Logging, monitoring, and anomaly detection

Network policy monitoring must track both configuration changes and live traffic.

Events to record:

- Allow/deny rules created, edited, or deleted.
- Broadening of CIDRs, ports, or protocols.
- Policies switching from default deny to broad allow.
- Security group, route, peering, or `NetworkPolicy` changes.
- New workloads appearing or selectors matching broader pod sets.
- Connections from unusual source zones.
- Egress to unapproved domains, IPs, or ASNs.
- Spikes in denies, connection timeouts, or resets.
- Listeners or endpoints appearing outside baselines.
- Expired temporary rules remaining active.

Logs should include rule ID, policy version, source/destination, protocol, port, workload identity if available, action, timestamp, and request/flow identifier. Avoid logging payloads or credentials. Flow logs provide network metadata only; correlate with application logs and identity audits to understand callers and business actions.

## 19. Network policy management metrics

Use these metrics to track coverage and policy quality:

- **Ingress/egress policy coverage rate:** percentage of workloads protected per baseline.
- **Owned flow rate:** percentage of allowed connections with documented purpose and owner.
- **Overbroad rule count:** rules permitting full CIDRs, all ports, or all protocols without justification.
- **Expired or unused rule count:** candidates for verified removal.
- **IaC policy coverage rate:** reflects reviewability and reproducibility.
- **Policy drift count:** runtime changes diverging from declarative configs.
- **Data-plane allow/deny test coverage:** measures real enforcement verification.
- **Controlled egress rate:** workloads connecting strictly to required destinations.
- **Request and exception turnaround time:** balances security with operational velocity.
- **Incidents from overbroad or misblocking policies:** measures design effectiveness.
- **Rule owner and review-date compliance:** tracks governance hygiene.

Do not optimize solely for deleting rules or maximizing default-deny percentages. Overly rigid policies ignoring dependencies cause outages; broad policies with owners can still carry severe risk. Measure coverage, least privilege, operability, and test results together.

## 20. Example: restricting API-to-database connections

A system places a frontend, API, and database in three network zones. Prior to review, the firewall permitted the entire application CIDR and management CIDR to reach the database port.

The team identifies legitimate flows:

- Frontend connects solely to the API over HTTPS.
- API connects to the database on the verified service port.
- Monitoring collector reads metrics from a restricted endpoint.
- Admins connect via bastion and administrative authentication.
- The database never connects directly to the frontend or the Internet.

Implementation steps:

1. Create an API ingress rule permitting traffic solely from the ingress gateway.
2. Create API egress rules targeting the database and explicit dependencies like DNS/identity.
3. Restrict database ingress strictly to authorized API workloads and monitoring.
4. Block unneeded database egress, retaining only backups, replication, and monitoring per design.
5. Enforce service-to-service authentication and TLS for sensitive connections.
6. Manage rules in IaC with assigned owners and review dates.
7. Test valid API connections alongside negative tests from frontend, user subnets, and unauthorized workloads.
8. Monitor flow logs post-deployment and update the inventory.

The intended outcome is uninterrupted API functionality while unnecessary sources can no longer open direct connections to the database.

## 21. Common mistakes

- **Permitting entire private networks:** conflating private addressing with trusted networks.
- **Enforcing ingress only:** ignoring egress and exfiltration paths.
- **Omitting default deny:** new workloads automatically inherit broad connectivity.
- **Confusing routes with permissions:** having a route does not permit traffic, and every layer must be checked.
- **Misunderstanding stateful/stateless behavior:** missing return traffic or opening overly wide ephemeral port ranges.
- **Assuming Kubernetes `NetworkPolicy` has deny precedence:** overlooking additive allow-rule semantics.
- **Failing to verify the CNI:** manifests exist while the data plane performs zero filtering.
- **Forgetting DNS and foundational dependencies:** default deny breaks workloads.
- **Relying purely on IPs:** ignoring workload identities and address churn.
- **Treating port 443 as trusted:** failing to verify actual services and destinations.
- **Letting temporary rules persist long-term:** causes policy sprawl.
- **Testing manifests only:** failing to verify live connections in the data plane.
- **Widening rules while troubleshooting:** masks root causes and expands exposure.
- **Ignoring IPv6 or bypass paths:** leaves out-of-baseline access paths open.

## 22. Practical checklist

When designing or reviewing network policies, verify:

- [ ] Are important flows mapped with source, destination, direction, protocol, port, and purpose?
- [ ] Are network zones classified by function, data, and privilege level?
- [ ] Are ingress and egress evaluated independently?
- [ ] Is default deny applied at appropriate scopes with structured rollout plans?
- [ ] Do allow rules restrict sources, destinations, protocols, and ports to least privilege?
- [ ] Are stateful/stateless semantics and return traffic handled accurately?
- [ ] Are cloud security groups, network ACLs, routes, firewalls, and private endpoint policies evaluated together?
- [ ] Are Kubernetes `NetworkPolicy` CNI support, selectors, and semantics verified?
- [ ] Do DNS, identity, secrets, monitoring, backups, and foundational dependencies have required rules?
- [ ] Is egress to the Internet and external services controlled?
- [ ] Are network policies paired with service identity, mTLS, and authorization where appropriate?
- [ ] Have IPv4, IPv6, node traffic, `hostNetwork`, and bypass paths been reviewed?
- [ ] Does every rule carry an owner, purpose, approver, evidence, and review date?
- [ ] Do temporary rules have expirations and revocation workflows?
- [ ] Are policies managed via IaC with diff reviews and drift detection?
- [ ] Are both allowed and denied flows tested in the data plane?
- [ ] Do logs capture metadata needed for investigation and alert on changes or anomalies?
- [ ] Does troubleshooting follow procedures avoiding arbitrary rule widening?
- [ ] Are inventories and flow diagrams updated when services or architectures change?

Network policy is a foundational control layer of the network attack surface because it dictates which workloads and zones can exchange data. When policies reflect verified flows, enforce scoped default deny, restrict both ingress and egress, pair with service identity, maintain clear ownership, and undergo data-plane verification, organizations eliminate redundant paths, constrain lateral movement, and preserve essential system communications.
