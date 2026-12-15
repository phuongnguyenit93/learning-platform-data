# Security Group

## Lesson Objectives

After this lesson, you will be able to explain security groups in cloud environments and their role in constraining inbound and outbound network flows; read, classify, and evaluate ingress/egress rules; identify overly permissive configurations such as `0.0.0.0/0`, `::/0`, public management ports, or unnecessary outbound permissions; and design segmentation aligned with workloads, identities, and business flows. You will also learn how to manage permissions to modify security groups, inspect actual network paths, detect drift, monitor flow logs, and conduct testing within approved scope.

## 1. What is a security group?

A **security group** is a cloud-layer network traffic control mechanism attached to resources or network interfaces to specify which connection types are allowed in or out. Depending on the provider, this mechanism may be called a security group, network security group, or cloud firewall policy; attachment models, rule ordering, and semantics can vary.

Security groups are commonly used to:

- Restrict allowed sources connecting to virtual machines, load balancers, databases, or workloads.
- Restrict allowed destinations to which workloads can initiate outbound connections.
- Separate traffic across web, application, data, and management tiers.
- Permit communication between defined workload groups.
- Reduce lateral movement capability if a resource is compromised.
- Enforce network baselines for production, staging, and development environments.

A security group does not replace overall network security. It typically operates alongside route tables, subnets, network ACLs, host firewalls, load balancers, WAFs, proxies, private endpoints, and identity policies. A rule allowing traffic is merely one condition along the path; routes, listeners, DNS, other firewalls, and application policies still determine whether a connection succeeds and an action is permitted.

## 2. Ingress and egress rules

Security groups typically describe two traffic directions:

- **Ingress:** connections entering the protected resource. Rules define permitted sources, protocols, and ports.
- **Egress:** connections initiated by the resource going outbound. Rules define permitted destinations, protocols, and ports.

Example of a three-tier architecture:

```mermaid
flowchart LR
    U[Internet clients] -->|HTTPS 443| LB[Public load balancer]
    LB -->|App port| APP[Application instances]
    APP -->|Database port| DB[(Private database)]
    APP -->|HTTPS allowlist| EXT[Approved external APIs]
```

Rules can be described conceptually as follows:

| Security group | Direction | Source/destination | Protocol/port | Purpose |
|---|---|---|---|---|
| `sg-public-lb` | Ingress | Internet per product requirement | TCP 443 | Receive HTTPS from clients |
| `sg-app` | Ingress | `sg-public-lb` | TCP 8080 | Accept traffic solely from load balancer |
| `sg-db` | Ingress | `sg-app` | TCP 5432 | Allow only app to access database |
| `sg-app` | Egress | Approved API providers | TCP 443 | Call external services |

This is an illustrative model. Ports, sources, destinations, and security group references must match the actual architecture. Never open databases to the Internet merely so applications can connect conveniently.

## 3. Stateful filtering and provider semantics

Many popular cloud security groups are **stateful**: when a connection is permitted, return traffic for that connection is accepted automatically based on connection state. This differs from certain stateless network ACLs, where rules must be configured for both outbound and return directions.

For example, if an app instance initiates a connection to a database on TCP 5432 and egress/ingress rules allow that connection, return traffic for the established connection is typically handled via connection state. You do not need to open a broad ingress rule from the database back to the app just to permit responses.

However, verify the semantics of the platform in use:

- AWS Security Groups are stateful and follow an allow-only model; there are no separate deny rules inside security groups.
- Azure Network Security Groups have prioritized allow/deny rules and track connection state.
- Google Cloud VPC firewall rules have their own semantics and scopes, including hierarchical firewall policies.
- Network ACLs or subnet/host firewalls may have different semantics from security groups.

Do not copy configurations across providers without checking state handling, rule priority, implicit deny, explicit deny, and scope of application. Policies that look identical in a UI can behave differently in the data plane.

### 3.1. Allow and deny

Some security groups like AWS use allow-only rules; traffic matching no allowed rule is implicitly denied. On platforms with deny rules and priorities, rule order can determine the outcome. Understand clearly:

- Is there an implicit deny?
- Is there an explicit deny and does deny override allow?
- Which rules are inherited from organization, project, subnet, or NIC levels?
- Are default rules added automatically by the platform?
- When multiple security groups attach to one interface, how are permissions combined?

In AWS, multiple security groups attached to the same network interface generally form the union of allow rules; an allow rule in any group can open a flow. Never assume a second group negates a rule in the first group. On other providers, check actual semantics and effective rules.

## 4. Distinguishing security groups from other network control layers

| Component | Common scope | Role |
|---|---|---|
| Security group | Network interface, resource, or workload | Controls inbound/outbound traffic via resource-attached rules |
| Network ACL | Subnet or network boundary | Controls traffic at the subnet layer; may be stateless with ordered rules |
| Route table | Subnet/network | Determines next hops and traffic paths |
| Host firewall | Operating system or workload | Controls traffic inside the machine/host |
| WAF | HTTP(S) application layer | Inspects web requests and blocks application-layer attack patterns |
| Load balancer policy | Listener/backend | Controls listeners, TLS, backend pools, and health checks |
| Proxy/egress gateway | Outbound flows | Controls destinations, identities, protocols, and logging |
| IAM/resource policy | Control plane or service | Determines which principals can alter or access resources |

Security groups do not understand HTTP paths, user identities, or request contents. Allowing TCP 443 merely permits network connections to that port; applications still require authentication, authorization, WAFs, or appropriate policies.

## 5. What resources do security groups attach to?

Depending on the cloud service, security groups can attach directly to network interfaces (ENI/NIC), virtual machines, load balancers, databases, network-attached functions, or service endpoints. Some managed services abstract interfaces and apply security groups at a different layer.

When inventorying, know:

- Security group ID and display name.
- Account/subscription/project and region.
- Associated VPC/VNet/network and subnets.
- Resources or network interfaces currently attached to the group.
- How many resources share the group?
- Is the group attached alongside other groups?
- Are there service-managed or controller-created attachments?
- Owner, environment, and business purpose.

Do not rely solely on group names such as `web-prod` to understand scope. Names can be outdated or misleading; verify actual attachments and effective rules. A group shared across multiple resource types can cause opening a rule for one service to inadvertently expose other services.

## 6. Reading and analyzing a rule

A rule typically contains:

- Direction: ingress or egress.
- Protocol: TCP, UDP, ICMP, or all/any depending on platform.
- Port or port range: permitted destination port or range.
- Source/destination: CIDR, prefix list, service tag, security group reference, or network object.
- Description/comment: rationale and purpose.
- Priority or rule ID if supported by the platform.
- Owner, ticket, expiration, and environment.

Example rule for review:

```yaml
security_group: sg-app-prod
direction: ingress
protocol: tcp
port: 8080
source:
  security_group: sg-public-lb
purpose: application traffic from approved load balancer
owner: platform-team
environment: production
```

This example uses a security group reference instead of permitting an entire subnet or the Internet. Group references operate only within provider-supported scopes and conditions; verify VPC/VNet, peering, account, region, and attachment types.

### 6.1. Source/destination CIDRs

CIDR notation defines an IP address range. Broad ranges such as `0.0.0.0/0` and `::/0` generally mean all IPv4 or IPv6 addresses respectively. Attached to management or database ports, they can make resources reachable from the Internet if other network layers permit.

When reviewing CIDRs:

- Check both IPv4 and IPv6.
- Confirm addresses genuinely belong to management or partner networks.
- Avoid using ranges wider than necessary.
- Check whether ranges shift across VPNs, NATs, or providers.
- Record owners and expirations for temporary exceptions.
- Never treat private CIDRs as unconditionally trusted; internal networks can also be compromised.

### 6.2. Security group references

Some clouds allow using another security group as a source or destination. This expresses workload-to-workload relationships more cleanly than static CIDRs. For example, a database accepts TCP 5432 only from the application's group.

However, a group reference does not guarantee a workload is authorized at the application layer. If an unrelated interface is attached to that same app group, it inherits the network permissions. Protect attach/detach permissions and review actual resources using that group.

### 6.3. Prefix lists and service tags

Prefix lists or service tags can represent IP ranges of cloud services or providers. They reduce manual CIDR updates but can expand per provider-managed lists. Know which services/regions the list covers, whether it updates automatically, and whether the workload genuinely needs that entire scope.

### 6.4. Ports and protocols

Never use `all traffic` when only a single port is needed. Inspect port ranges, protocol numbers, ICMP types/codes, and non-TCP/UDP protocols. For certain services, dynamic or ephemeral ports must be understood by connection direction and stateful behavior; never open wide ranges bidirectionally just to work around connection errors.

## 7. Ingress exposure and sensitive ports

Ingress rules determine which resources are reachable from outside or other networks. Ports requiring careful review include:

- SSH (commonly TCP 22) and RDP (commonly TCP 3389).
- Databases such as PostgreSQL, MySQL, SQL Server, Redis, or corresponding management ports.
- Kubernetes API servers, control planes, or management dashboards.
- Monitoring, metrics, debug, profilers, and admin consoles.
- Remote management agents, file sharing, and service discovery.
- Internal application ports not designed to be public.

No fixed port list covers every system. Inventory actual listening services and compare them against ingress rules. An uncommon port can still be an administration port or sensitive service.

### 7.1. Remote administration

Avoid opening SSH/RDP directly to the entire Internet. Prefer VPNs, bastions, zero-trust access gateways, cloud-native session management, or private management networks. If exceptions exist, restrict sources, require MFA/strong identities, log audits, bound duration, and assign owners.

### 7.2. Databases and the data plane

Databases generally do not need public ingress. Allow only defined application tiers or data processing workloads. Combine security groups with database authentication, TLS, database grants, and network segmentation. An app-to-db allow rule does not replace user/tenant checks inside the application.

### 7.3. Load balancers and backends

In architectures with public load balancers, backend instances should accept traffic from the load balancer's security group or equivalent controlled source. Do not retain rules allowing the entire Internet into backends just because instances were once accessed directly.

Health checks, management endpoints, and traffic from other services may require dedicated rules. Document purpose and source to avoid opening an entire subnet when only one specific flow is needed.

## 8. Egress rules and restricting outbound connections

Many environments start with permissive default egress. This is convenient for installing packages, calling APIs, and updating systems, yet increases the ability of a compromised workload to exfiltrate data or connect to unneeded services.

Review egress using these questions:

- Which destinations does the workload need to call to perform its function?
- Can private endpoints or service endpoints be used?
- Should traffic transit a centralized egress proxy or firewall?
- Are fixed destinations, prefix lists, or service tags available?
- Are there connections to metadata services, control planes, or management networks?
- Can egress be restricted by workload identity and purpose?
- Are logs and owners assigned for each flow?

Do not enforce an overly tight egress allowlist without understanding dependencies; doing so can break systems and spawn unmanaged broad exceptions. Start with an inventory, observe traffic, classify destinations, roll out by environment, and maintain a rollback path.

## 9. Segmenting workloads with security groups

Good segmentation reflects business flows rather than merely splitting by subnet or environment. For example:

- Public load balancers accept only HTTPS from clients.
- Application tier accepts only application ports from load balancers.
- Workers accept traffic only from required queues/services.
- Databases accept connections only from application identities.
- Management plane accepts connections only from VPNs or access gateways.
- Monitoring agents send telemetry only to approved collectors.

### 9.1. Avoiding overly broad shared groups

A security group named `internal` attached to many VMs, databases, and workers erases boundaries between tiers. Adding a rule for one workload grants that access to every other attached resource as well.

Separate groups by function, sensitivity, environment, and required flow. Avoid creating one group per individual resource if that makes policies unmanageable; pick boundaries small enough for permissions to be explainable and reviewable.

### 9.2. Controlling both directions

Stateful filtering lets return traffic of established connections work without broad reverse rules. However, new connections initiated by another workload still require explicit permission. Model who initiates connections, who receives them, and destination ports; never assume an ingress rule authorizes all bidirectional communication.

### 9.3. Environments and tenants

Production, staging, development, and tenants have different trust levels. Never share a group carrying production permissions with test workloads. In multi-tenant setups, security groups typically provide infrastructure segmentation; tenant-level authorization is still needed in applications, databases, and storage.

## 10. IPv4, IPv6, and alternative network paths

A policy governing only IPv4 can miss IPv6. If resources have IPv6 addresses or IPv6 routes, review `::/0` rules, IPv6 subnets, route tables, firewalls, and corresponding logs.

Check:

- Do security groups maintain separate IPv4 and IPv6 rules?
- Do resources hold public IPv6 addresses or global unicast addresses?
- Are there IPv6 routes to Internet gateways or egress-only gateways?
- Do host firewalls and monitoring cover both address families?
- Does DNS return AAAA records and do clients prefer IPv6?
- Do peering, transit gateways, or other VPNs bypass intended policies?

Do not assume removing public IPv4 makes a resource private. Inspect every interface, address family, and actual route.

## 11. Security groups and cloud service access paths

Cloud services may be accessed via public endpoints, private endpoints, service endpoints, peering, or network gateways. Security groups control part of the path, while resource policies, IAM, and DNS also play a role.

For example, a workload permitted to connect to object storage via a private endpoint still needs an IAM policy restricting buckets/containers and objects. Conversely, a resource policy permitting principal access does not mean the network path is properly constrained.

When reviewing:

- Inspect public access settings and private endpoints.
- Reconcile security groups against routes, endpoint policies, and resource policies.
- Determine whether DNS names resolve to public or private addresses.
- Check whether peering/transit routes widen reachability.
- Verify whether service-managed interfaces or endpoints have their own security groups.
- Never treat private IPs as sole proof of safe access.

## 12. Security group admin privileges in the control plane

Security groups are network configurations, yet who can create, edit, delete, or attach groups is also part of the attack surface. A principal able to alter rules can open management ports, allow outbound traffic to arbitrary destinations, or attach high-privilege groups to other interfaces.

Permissions to inventory:

- Creating, modifying, and deleting security groups or rules.
- Attaching/detaching groups from network interfaces or resources.
- Modifying subnets, route tables, network ACLs, or public IPs.
- Creating peering, transit gateways, VPNs, or private endpoints.
- Altering organization policies, tags, permission boundaries, or roles.
- Running automation/pipelines with permissions to update network policies.

Apply least privilege by account/project, region, environment, and resource. Separate permissions to request changes, review/approve, and deploy when risk warrants. Protect pipelines and service accounts; never give a bot permission to modify all security groups just because it updates one specific group.

### 12.1. Tags and ownership

Tags like `Environment`, `Owner`, `Application`, `DataClassification`, and `ManagedBy` aid inventorying and policy automation. Yet tags are trustworthy only when modification rights are controlled and rules are verified. Never use user-editable tags as the sole basis for granting network permissions.

### 12.2. Auditing control-plane changes

Record principal, action, security group ID, rule ID, resource attachment, before/after values, timestamp, source IP, request ID, and ticket/change reference. Alert when rules widen scope, production groups change, or sensitive groups attach to new resources.

## 13. IaC, policy as code, and configuration drift

Security groups should be managed via IaC or a change process that can be reviewed, versioned, and audited. This enables comparing desired state with actual state and detecting manual modifications.

Controls:

- Define rules in modules/templates with owners.
- Review pull requests for changes opening ports, CIDRs, or destinations.
- Use policy-as-code to block dangerous rules such as management ports open to the entire Internet.
- Inspect both IPv4 and IPv6.
- Separate modules and state by environment/account where appropriate.
- Never store secrets in IaC state or plan artifacts outside protective controls.
- Periodically reconcile cloud state against the source of truth.
- Record exceptions with owners, rationale, and expiry dates.
- Detect resources or rules created outside IaC.

### 13.1. Drift

Drift occurs when actual configuration diverges from the approved baseline. Causes include console edits, external automation, incident response, compromised accounts, or pipeline bugs.

Do not automatically delete every rule diverging from baseline without understanding impact. Classify drift, identify owners, inspect change records, and decide whether to revert or update the source of truth. For dangerous rules actively exposing resources, emergency remediation under incident/change management may be necessary.

### 13.2. Default security groups

The default security group of a VPC/VNet/project may attach automatically to resources or be referenced by legacy configs. Inspect default rules and whether resources actively use that group. Do not assume default groups are always safe or always prohibited; define appropriate settings per provider and architecture. Maintain an explicit baseline and restrict unintended usage.

## 14. Common misconfigurations and risk scenarios

| Issue | Potential impact | Remediation |
|---|---|---|
| SSH/RDP open to `0.0.0.0/0` or `::/0` | Scanning and attacks against management services | VPN/bastion/access gateway, source allowlists, and MFA |
| Database ports publicly open | Data exposure or database attacks | Allow only application tiers or private workloads |
| Egress permitting all destinations | SSRF, exfiltration, or C2 channels | Default-deny/allowlists per workload and proxies |
| Shared group across multiple tiers | Loss of segmentation, expanded blast radius | Split groups by function and flow |
| Overly broad rule source CIDRs | Unneeded systems can reach target | Narrow CIDRs or use group references |
| Uncontrolled IPv6 | Bypasses IPv4 rules | Inventory and enforce equivalent rules/routes |
| High-privilege group wrongly attached to interface | New resources inherit unneeded access | Control attach permissions and audit |
| Rules lacking owners/descriptions | Unknown purpose and hard to clean up | Assign owners, purposes, tickets, and expirations |
| Admin APIs able to edit all groups | Broad network changes if compromised | Least privilege and separation of duties |
| IaC and cloud state out of sync | Out-of-baseline rules persist | Drift detection and owner-driven remediation |
| Opening all protocols/ports | Increases exploitation and lateral movement risk | Specify required protocols/ports |
| Temporary rules never expiring | Exceptions become permanent configurations | TTLs, expiry alerts, and periodic reviews |

## 15. Controlled security group testing

Testing requires explicit scope: cloud account/subscription/project, region, VPC/VNet, resource, security group, environment, test source, and test destination. Never alter production rules, open Internet ports, or scan out-of-scope addresses without explicit approval.

Reference process:

1. **Confirm scope:** record cloud account, region, network, group ID, resource attachments, and owner.
2. **Gather configurations:** read ingress/egress rules, rule IDs, sources/destinations, protocols, ports, and tags.
3. **Inspect attachments:** identify every interface/resource using the group and other groups attached alongside it.
4. **Inspect effective paths:** cross-check routes, subnets, NACLs, firewalls, load balancers, host firewalls, and actual listeners.
5. **Assess exposure:** locate broad CIDRs, sensitive ports, all-traffic rules, IPv6, and unowned rules.
6. **Verify segmentation:** confirm app-to-db or service-to-service allows only needed sources.
7. **Inspect egress:** reconcile actual destinations with dependency inventories and policies.
8. **Inspect control plane:** review IAM permissions, automation, and audit logs for group modifications.
9. **Verify allow/deny:** use test resources and organization-controlled sources/destinations; never generate out-of-scope connections.
10. **Check drift:** compare IaC against cloud state and classify discrepancies.
11. **Retest:** verify updated rules, attachments, and effective paths post-remediation.

Use cloud configuration exports, policy scanners, flow logs, and staging test workloads. You do not need to open public ports to prove a rule is risky; CIDRs, attachments, and routes can be verified from configuration data. When connectivity tests are needed, use two organization-owned test resources.

## 16. Monitoring and network telemetry

Security group reviews are not one-time config checks. Observe actual traffic and control-plane changes.

Telemetry sources may include:

- Cloud audit trails for rule creation/modification/deletion/association/disassociation.
- VPC/VNet flow logs or network flow records.
- Firewall, NAT, proxy, and load balancer logs.
- Cloud configuration history or resource change feeds.
- IaC plan/state diffs and policy-as-code results.
- Host firewall and endpoint detection telemetry.
- Kubernetes/CNI network policy logs if groups apply to nodes/pods.

Signals to watch:

- New rules opening sensitive ports to broad CIDRs.
- New egress to the Internet or unowned destinations.
- High-privilege security groups attached to new interfaces.
- Deleted rules altering network segmentation.
- Default groups or shared groups used outside baseline.
- Actual traffic diverging from dependency inventories.
- A resource receiving traffic from unexpected sources.
- Temporary rules overdue or lacking owners.
- Security group edits outside pipelines or change windows.

Flow logs show connection metadata observed at the logging point; they do not necessarily prove an application processed a request successfully or authorized it. Combine flow logs with application logs, identities, and control-plane audits when investigating.

## 17. Security group incident response

When unauthorized rule widening or anomalous resource access is discovered:

1. Identify the group, rule, resource attachments, modifying principal, and timestamp.
2. Reconcile change records, IaC, audit trails, and owners.
3. Determine resources, ports, sources/destinations, and data potentially impacted.
4. Consider narrowing or revoking the rule per response procedures, avoiding unintended disruption to essential flows.
5. Inspect other groups attached to the same interface and alternative network paths.
6. Revoke credentials or sessions if signs of unauthorized access exist.
7. Preserve flow logs, application logs, and cloud audit evidence.
8. Verify rules are enforced in the data plane with no remaining bypass paths via IPv6, peering, or other public endpoints.
9. Update IaC/source of truth and add detections to prevent recurrence.
10. Record owner, impact, exposure duration, and retest outcomes.

Do not merely delete a rule in the console and declare the incident closed. Automation may recreate the rule; another group may still permit traffic; or the resource may remain public via another route.

## 18. Example: security groups for a three-tier application

A cloud-hosted SaaS app uses a public load balancer, application instances, and a private database. The team designs three groups:

| Group | Ingress | Egress | Purpose |
|---|---|---|---|
| `sg-edge-prod` | TCP 443 from clients per requirement | Backend app port and needed health/telemetry services | Public entry point |
| `sg-app-prod` | App port from `sg-edge-prod` | Database port to `sg-data-prod`, approved APIs, and telemetry | Business processing |
| `sg-data-prod` | Database port from `sg-app-prod` | Approved management/backup flows | Data storage |

SSH/RDP are not directly exposed. Administration uses an access gateway or session management via a separate management network. The database has no public IP and accepts no ingress from the Internet. App egress is inventoried against required API providers and private services.

During review, the team discovers an old group `sg-internal` still attached to the database permitting broad ports from the entire VPC. They verify attachments, dependencies, and flow logs, then split database rules by application group and retire the old group under a change plan. They also uncover uncontrolled IPv6 rules on a dual-stack interface and add equivalent policies.

Post-change, the team verifies from test workloads that the load balancer reaches the app, the app reaches the database, out-of-scope workloads are blocked, and administration works only via the access gateway. IaC, audit logs, and flow logs are reconciled to confirm actual state.

## 19. Monitoring security group changes

Security groups evolve when creating services, adding subnets, changing load balancers, opening integrations, deploying containers, or updating architectures. Every change needs a rationale, owner, environment, and expiration if it is an exception.

Track:

- New or modified ingress/egress rules or source/destination changes.
- Expanded port ranges or protocols.
- Changes to `0.0.0.0/0`, `::/0`, or prefix lists.
- Security groups attached to/detached from interfaces or resources.
- Rules added to shared groups.
- Changes to public IPs, routes, peering, NAT, or private endpoints.
- IAM principals granted permissions to edit or attach security groups.
- IaC drift and resources created outside pipelines.
- Expired temporary exceptions not yet revoked.
- New traffic flows not matching the inventory.

Metrics may include:

- Percentage of security groups with owner, purpose, and environment tags.
- Count of sensitive ingress rules open to public CIDRs.
- Count of `all traffic` egress rules lacking justification.
- Count of resources sharing groups outside baseline.
- Count of groups/rules lacking attachments or owners.
- Count of unverified drifts.
- Count of control-plane changes outside IaC/change processes.
- Mean time to remediate high-risk rules.
- Percentage of critical network flows with flow logs and owners.

## 20. Common misconceptions

- **"Security groups replace firewalls and WAFs."** They generally govern network flows; WAFs and application authorization handle different layers.
- **"Private IP means unreachable from outside."** Peering, VPNs, transit routes, or proxies can create access paths.
- **"A group named internal is always safe."** Inspect rules and every resource attached to the group.
- **"An open ingress rule means return traffic needs a reverse rule."** With stateful security groups, return traffic for established connections is typically handled via connection state; verify exact semantics per provider.
- **"A deny rule in one group blocks an allow in another."** In allow-only models like AWS SGs, there are no deny rules to override; multiple groups combine allow permissions.
- **"Only IPv4 needs checking."** IPv6 can create independent access paths.
- **"Security group references guarantee application identity."** They represent network membership; services still need authorization.
- **"NAT gateways block unwanted outbound traffic."** NATs do not automatically enforce application- or hostname-level allowlists.
- **"Rules existing in IaC mean runtime is accurate."** Console edits, automation, and drift can cause cloud state to diverge from source of truth.
- **"Deleting a rule closes the attack path."** Other groups, other routes, or other public endpoints may continue allowing traffic.

## 21. Security group review checklist

- [ ] Inventoried security groups, accounts/projects, regions, networks, and owners?
- [ ] Identified all resources/network interfaces attached to each group?
- [ ] Checked co-attached groups and rule combination semantics?
- [ ] Does ingress allow only necessary sources, protocols, and ports?
- [ ] Is egress constrained by appropriate destinations and purposes?
- [ ] Are any management or database rules open to `0.0.0.0/0` or `::/0`?
- [ ] Have IPv4 and IPv6 been reviewed concurrently?
- [ ] Do CIDRs, wildcards, prefix lists, and service tags have clear owners/scopes?
- [ ] Are security group references grounded in controlled groups and valid attachments?
- [ ] Are any groups overly shared across web, app, database, or environments?
- [ ] Have actual paths been reconciled against routes, NACLs, firewalls, proxies, and listeners?
- [ ] Have public/private endpoints, peering, VPNs, and NAT been reviewed?
- [ ] Do IAM permissions to create/edit/attach groups enforce least privilege and auditing?
- [ ] Are IaC, policy-as-code, and drift detection enforced?
- [ ] Do temporary rules have owners, rationale, and expiry dates?
- [ ] Are flow logs and control-plane audits sufficient for investigation?
- [ ] Do allow/deny tests use resources and endpoints within approved scope?
- [ ] Post-remediation, have data plane, attachments, IPv6, and bypass paths been verified?

## Conclusion

Security groups constrain inbound and outbound network paths for cloud resources, yet effectiveness depends on actual rules, attachments, routes, and administrative permissions. By inventorying by workload, analyzing ingress/egress, narrowing CIDRs and ports, separating groups by business flow, controlling IPv4/IPv6, protecting modification rights, managing via IaC, and reconciling flow logs, teams reduce service exposure, curb lateral movement, and better contain the impact when a cloud resource is compromised.
