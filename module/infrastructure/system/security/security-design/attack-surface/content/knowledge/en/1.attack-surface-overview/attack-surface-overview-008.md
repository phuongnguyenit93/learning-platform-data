# Internal Attack Surface

A system may be well protected at the Internet gateway yet still expose many internal access points: service-to-service APIs, administrative interfaces, operational servers, workload identities, CI/CD systems, secret vaults, management networks, databases, and support tools. When an internal account, device, or workload is compromised, these points can become pathways to expand privileges, move laterally, access data, or disrupt the system.

The **internal attack surface** is the collection of assets, interfaces, services, identities, protocols, configurations, and access paths that can be impacted from network zones or access contexts inside the organization. The scope includes components not public on the Internet yet reachable from VPNs, office networks, management networks, cloud VPCs/VNets, Kubernetes clusters, service meshes, or authenticated workloads.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, assessing the internal attack surface determines what can be accessed once an initial boundary is crossed. The goal is to map assets and east-west flows, define trust boundaries, uncover excess access permissions, constrain lateral movement, prioritize hardening, and track changes inside the internal environment.

## 1. What Is the Internal Attack Surface?

The internal attack surface is not synonymous with "private network" or "resources with private IP addresses." It describes the points where an actor can interact with the system in an internal context, including:

- Application services accepting connections solely from internal networks.
- APIs between microservices or across business systems.
- Administrative interfaces, bastions, jump hosts, and operational systems.
- Directories, identity providers, DNS, DHCP, PKI, and shared infrastructure services.
- Databases, message brokers, caches, object storage, and backup systems.
- Control planes for cloud, container platforms, Kubernetes, and service meshes.
- CI/CD runners, artifact registries, source control, and release signing systems.
- Service accounts, workload identities, secret stores, and machine-to-machine certificates.
- Monitoring, logging, EDR, vulnerability management tools, and security configurations.
- VPN connections, peering, private links, partner connections, and branch office networks.

A service without a public address can still be impacted by VPN users, compromised devices, other workloads on the same network, overly privileged technical accounts, or an intermediary service permitted to call it.

### Distinguishing External and Internal Attack Surfaces

| Aspect | External attack surface | Internal attack surface |
|---|---|---|
| Starting point | Internet or external networks | Corporate network, workloads, VPN, cloud network, or internal accounts |
| Common assets | Websites, public APIs, DNS, VPN gateways, email gateways | Internal APIs, admin consoles, databases, directories, CI/CD, management planes |
| Identities | Internet users, customers, partners | Employees, administrators, service accounts, workloads, vendors |
| Primary boundaries | Perimeter, public edge, gateways | Segmentation, identity boundaries, workload boundaries, management planes |
| Notable risks | Initial access, exploitation of public services | Lateral movement, privilege escalation, abuse of internal trust |
| Evidence | DNS, certificates, public scans, gateway logs | CMDB/cloud inventory, IAM, flow logs, service catalogs, audit logs |

The two scopes are interconnected. A public entry point can lead to internal services; a leaked internal account can open multiple administrative interfaces. Therefore, trace paths across boundaries rather than evaluating each network in isolation.

## 2. Why Internal Environments Still Carry Risk

Internal networks are often built so components communicate quickly and conveniently. Over time, access rights expand due to new projects, temporary integrations, migrations, or staffing changes. When one point in the network is compromised, broad implicit trust helps an actor reach additional assets.

Common root causes include:

- **Implicit trust:** permitting connections merely because the source resides in a subnet or VPN.
- **Flat networks:** multiple critical systems sharing network zones that permit broad communication.
- **Excessive privilege:** user or workload accounts holding permissions beyond their tasks.
- **Shared credentials:** multiple machines or services sharing a single technical account.
- **Unmanaged interfaces:** admin ports, debug endpoints, or legacy services missing from catalogs.
- **Weak east-west controls:** traffic between servers insufficiently segmented or monitored.
- **Stale access:** permissions of former employees, contractors, or retired workloads left unrevoked.
- **Shadow services:** test services, temporary VMs, or self-deployed apps existing outside catalogs.
- **Control-plane exposure:** cloud, cluster, or backup management interfaces reachable from broad zones.
- **Dependency trust:** internal services trusting data, headers, or identities forwarded by other services without verification.

Not every internal connection is dangerous. The question is whether connections, permissions, and data flows are purpose-defined, bounded to need, and monitored with evidence.

## 3. Defining Scope and Actor Perspectives

The internal attack surface varies by actor position and identity. An office user, admin workstation, production workload, vendor account, and cloud administrator see different sets of assets.

When starting an assessment, specify:

- **Access source:** office network, VPN, bastion, cloud subnet, cluster, endpoint, or partner connection.
- **Identity:** user, group, service account, workload identity, service principal, or vendor identity.
- **Device/workload:** managed device, server, container, runner, or external device.
- **Current permissions:** roles, group memberships, network policies, security groups, and resource permissions.
- **Targets:** assets, data, or functions requiring protection.
- **Time scope:** current state, change window, or specific environment.
- **Testing conditions:** systems authorized for observation, load levels, and impact limits.

### Perspectives to Model

| Perspective | Question |
|---|---|
| Regular employee | Which applications, file shares, printers, portals, and APIs can they access? |
| Administrator | Which directories, endpoints, clouds, networks, and backups can they manage? |
| Compromised workload | Which services can the workload's identity call, secrets can it read, or storage can it access? |
| CI/CD runner | Which source, secrets, and artifacts can the runner fetch, and which environments can it deploy to? |
| Vendor/partner | To which assets and time windows are external connections restricted? |
| Emergency account | Which control planes can it access, and what monitoring procedures apply? |

Never assume an actor can access everything simply because they are "on the network." Use policies, routes, firewalls, IAM, and connectivity evidence to determine actual permissions.

## 4. Common Internal Zones and Assets

### 4.1. User and Office Networks

Include workstations, corporate Wi-Fi, printers, file shares, internal applications, DNS, and support services. Areas to check include segmentation between user devices and servers, file share permissions, remote administration protocols, and connectivity to sensitive zones.

### 4.2. Server and Application Networks

Include internal web tiers, application servers, APIs, workers, message brokers, caches, and databases. Map east-west communications, determining which services may call which services and which identities are used.

### 4.3. Administration and Operations Zones

Include bastions, privileged access workstations, endpoint management systems, hypervisors, network management, backup consoles, logging, and monitoring. This is a high-impact zone because it can manage or observe many other assets.

### 4.4. Cloud and Container Platforms

Include VPCs/VNets, subnets, private endpoints, internal load balancers, Kubernetes API, control planes, nodes, pods, service meshes, and cloud management APIs. Check both network policies and IAM; a workload might lack direct network paths yet still invoke the control plane via authorized APIs.

### 4.5. Identity and Foundational Services

Include Active Directory or directory services, SSO, MFA, federation, PKI, DNS, DHCP, NTP, secrets managers, and certificate authorities. These services often act as shared dependencies across many systems and warrant priority protection.

### 4.6. Supply Chain and Deployment

Include source control, build runners, package registries, artifact repositories, container registries, signing services, deployment controllers, and release management. Permissions in these systems can directly impact code running in production.

## 5. Mapping East-West Flows

East-west traffic is traffic between systems or workloads inside an environment. It differs from north-south traffic traveling between internal and external environments.

Examples:

- Web service calling an application API.
- Application service accessing a database.
- Worker receiving messages from a broker and writing to object storage.
- Kubernetes workload calling internal DNS, secrets service, and cloud APIs.
- CI/CD runner downloading artifacts and deploying to a cluster.
- Monitoring agent sending logs and metrics to a centralized platform.

### Illustrative Internal Flow Diagram

~~~~mermaid
flowchart LR
    U["User device"] --> A["Internal application"]
    A --> B["API / service layer"]
    B --> D["Database"]
    B --> Q["Message broker"]
    Q --> W["Worker"]
    W --> O["Object storage"]
    P["Admin workstation"] --> J["Bastion / management plane"]
    J --> I["IAM / directory"]
    J --> C["Cloud / cluster control plane"]
    C --> B
    M["Monitoring / logging"] <-- A
    M <-- B
    M <-- W
    classDef user fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef platform fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class U,P user
    class A,B,D,Q,W,O,J,I,C,M platform
~~~~

This is a conceptual diagram, not the structure of a specific system. When applying it, replace elements with verified services, subnets, identities, and dependencies; record allowed, observed, and blocked connections.

### Record for Each Flow

- Source and destination assets.
- Source identity and destination identity.
- Protocol, port, API operation, or message topic.
- Connection direction and intermediary components.
- Network zones and trust boundaries crossed.
- Data types and classification levels.
- Authentication, authorization, and encryption.
- Business purpose and owners on both sides.
- Logs/flow records used for verification.

A diagram showing only network paths is insufficient. Add identities and permissions because the same connection path can allow different actions depending on tokens, roles, or resource policies.

## 6. Internal Trust Boundaries

A trust boundary is a point where data, identities, or permissions cross from one trust domain to another. Boundaries can lie between office and server networks, between tenants, between namespaces, between control plane and workloads, or between internal apps and vendors.

Examples:

- User devices to server networks.
- Vendor VPN to support subnets.
- Production workloads to secrets managers.
- One Kubernetes namespace to another namespace.
- Application services to databases.
- CI/CD runners to deployment control planes.
- Project cloud accounts to organization management accounts.
- Logging systems to SIEM platforms.

### Do Not Equate Network Location with Trust

A request from a private IP is not inherently trustworthy. A workload inside the same VPC can be compromised; a VPN account can be stolen; a service account can be misused. Trust must be grounded in verified identity, least privilege, device/workload posture, and access context.

### Questions at Each Boundary

1. Which identities are permitted to cross?
2. Is there mutual authentication between both sides?
3. Are permissions checked at the gateway or at the target service?
4. Are protocols, ports, methods, or operations restricted?
5. What data is allowed across and does it require encryption?
6. Are inputs and schemas validated on the receiving side?
7. Are connections and actions logged for investigation?
8. If one side is compromised, which paths could be abused next?

## 7. Internal Services and APIs

Internal APIs are often built assuming callers belong to the same organization or network. This assumption can create overly broad permissions or missing authentication in service-to-service calls.

Areas to review:

- Do APIs require service-to-service authentication?
- Are service identities dedicated per workload and per environment?
- Do tokens enforce appropriate audience, scope, issuer, and lifetime?
- Does authorization check resource, tenant, and action at the target?
- Are debug, health, metrics, or admin APIs open to broad networks?
- Are internal APIs cataloged and assigned owners?
- Do gateways and backends enforce consistent policies?
- Are there legacy endpoints or unmanaged versions?
- Are request headers, metadata, and data from upstream services validated?

### Service-to-Service Identity

Prefer workload identities, mTLS, or short-lived tokens supported by the platform. Avoid sharing one long-lived API key across multiple services. When a workload is compromised, dedicated credentials limit scope and support precise revocation.

### Internal APIs Still Need Authorization

Network policies determine only whether a connection can be established. They do not prove the caller is permitted to read a record, alter order status, or access a specific tenant. Target services must still enforce authorization per function, object, and property.

## 8. Identities, Permissions, and Escalation Paths

The internal attack surface is tightly coupled with the identity attack surface. A user or workload may hold direct permissions, group permissions, inherited permissions, or the ability to grant themselves new permissions.

Areas to inspect:

- Administrative groups and nested groups.
- Local administrator rights on endpoints/servers.
- Service accounts with permissions to read secrets or access multiple databases.
- Cloud roles with permissions to assign roles, edit policies, or create credentials.
- Kubernetes service accounts with permissions to access the API server or secrets.
- CI/CD identities with permissions to edit pipelines, artifacts, or deployments.
- Vendor accounts with broad permissions or no expiration date.
- Inactive accounts retaining permissions.
- Break-glass rights and emergency usage procedures.

### Constructing Attack Paths

An attack path describes the chain of conditions enabling progression from an initial point to critical assets. Conceptual example:

1. A user workstation is compromised.
2. The user account has permission to read a file share containing configs.
3. The config leaks credentials of a service account.
4. The service account has permission to call an internal API.
5. The API permits reading data from a business system.

Each step must be verified with permissions, configurations, and evidence; do not assume reachability simply because two assets share a network.

## 9. Management Planes and Administrative Interfaces

The management plane can control more assets than the data plane. Examples include cloud consoles/APIs, Kubernetes control planes, hypervisor managers, network controllers, endpoint management, backup consoles, and identity management systems.

Risk rises if:

- Administrative interfaces are reachable from user networks or the Internet.
- Admin accounts are used routinely for non-privileged tasks.
- MFA or step-up authentication is not required for critical operations.
- One identity holds admin rights across multiple unrelated environments.
- Admin APIs lack rate limiting or auditing.
- Backup, EDR, or logging admins can disable controls without alerting.
- Vendor accounts hold persistent admin privileges.

Measures:

- Place the management plane in a dedicated access zone.
- Use privileged access workstations, bastions, or PAM where appropriate.
- Separate admin identities from daily-use identities.
- Grant JIT/JEA privileges scoped to resources.
- Require strong authentication for sensitive actions.
- Record independent audit events and alert when security policies change.
- Ensure independent recovery procedures if central management systems fail.

## 10. Shared Infrastructure and Risk Concentration Points

Some internal services serve foundational roles across many systems. When compromised or misconfigured, impact can spread widely.

| Shared service | Potential impact | Priority controls |
|---|---|---|
| Directory/identity provider | Accounts, groups, authentication, and federation | MFA, tiering, privileged access, audit |
| DNS | Routing and service name resolution | Zone access control, logging, change review |
| PKI/certificate authority | Issuing certificates and machine identities | Protect CA keys, issuance policy, revocation |
| Secrets manager | Supplying credentials to workloads | Identity-based access, scope, audit, and rotation |
| Backup platform | Restoring or deleting data copies | Separation of duties, immutable backups, MFA, and audit |
| Source control/CI/CD | Code modifications and deployments | Branch protection, runner isolation, secret scoping |
| Artifact/container registry | Supplying packages and images | Access control, signing, provenance, and scanning |
| Logging/SIEM | Visibility and investigation | Admin separation, retention protection, and alerting |
| Endpoint management/EDR | Managing devices and defenses | Role separation, tamper protection, and audit |
| Network controller | Modifying routes, firewalls, and segmentation | Management isolation, approval, and change logs |

Prioritize services with broad permissions, heavy dependencies, or potential to degrade multiple control layers simultaneously. Maintain independent fallback and recovery plans for foundational components.

## 11. Network Segmentation and Limiting Lateral Movement

Segmentation divides environments into zones with distinct communication policies. The goal is not merely organizing subnets, but restricting paths between asset groups to business needs.

### Ways to Segment

- **Network segmentation:** VLANs, subnets, routes, firewalls, security groups, and network ACLs.
- **Microsegmentation:** policies at the workload, host, or identity level.
- **Kubernetes segmentation:** namespaces, NetworkPolicy, service accounts, and service mesh policies.
- **Cloud segmentation:** VPCs/VNets, subnets, security groups, private endpoints, and organization boundaries.
- **Identity segmentation:** separating admin accounts, workload identities, and tenants.
- **Data segmentation:** access rights per database, schema, bucket, record, and classification.

### Designing Around Required Flows

1. Identify services that genuinely need to communicate.
2. Document required protocols, ports, methods, or operations.
3. Identify caller identity and destination resource.
4. Deny flows lacking purpose or owners.
5. Separate user, server, database, management, backup, and build/deploy zones.
6. Check IPv4, IPv6, private endpoints, and proxy paths.
7. Monitor flow logs and policy hits to spot unintended flows.
8. Review exceptions periodically and after architectural changes.

Do not base segmentation merely on "internal" or "trusted" labels. A service might need to call a database without needing access to management APIs; a runner might deploy into a specific namespace without needing cluster-wide admin rights.

## 12. Cloud, Containers, and Service Mesh

### Cloud Networks

Evaluate VPC/VNet peering, transit gateways, route tables, security groups, network ACLs, private endpoints, and hybrid connections. Look for overlapping or overly broad paths between accounts/projects. Verify whether internal resources are exposed via load balancers, private links, or temporary rules.

### Kubernetes

Inventory clusters, namespaces, nodes, services, internal ingresses, API server, service accounts, secrets, and controllers. Check RBAC permissions, NetworkPolicy, admission control, and whether workloads can access metadata or the control plane. Namespaces are not automatically security boundaries unless network and identity policies constrain them.

### Service Mesh

A service mesh can provide mTLS, service identities, and inter-workload policies. Verify enforcement is genuinely enabled across workloads, identity mappings are accurate, and policies lack overly permissive default rules. mTLS encrypts and authenticates peers at the connection layer, but does not replace API-layer authorization.

### Workload Identity

Each workload should have a dedicated identity, short-lived credentials, and minimal scope. Avoid mounting a shared admin credential into multiple pods or containers. When a workload is deleted, revoke corresponding bindings and credentials.

## 13. CI/CD and the Path from Source Code to Production

CI/CD forms part of the internal attack surface because runners, pipelines, and deployment controllers typically access source code, secrets, registries, and production environments.

Points to inventory:

- Repositories, branch protections, and merge permissions.
- Build runners, executors, images, and host access permissions.
- Secrets supplied to pipelines and scope of individual jobs.
- Artifact registries, container registries, and package mirrors.
- Signing keys, provenance, and artifact verification processes.
- Deployment identities, cluster roles, and cloud permissions.
- Approval gates, change records, and rollbacks.
- Webhook triggers and external integrations.

Measures:

- Separate build identities from deploy identities.
- Use ephemeral runners or isolate runners by trust level.
- Do not supply production secrets to build jobs that do not need them.
- Restrict which environments and resources pipelines can deploy to.
- Protect branches, workflow files, and artifacts.
- Verify artifact provenance and signatures before deployment.
- Log audit trails for pipeline, secret, and deployment changes.

## 14. Remote Access, VPN, and Vendors

VPNs typically place users or devices inside an internal network zone. If policies grant overly broad access, a single leaked credential can open paths to many systems.

Evaluate:

- VPN profiles and authorized groups.
- MFA, posture checks, and device health status.
- Split tunneling, assigned routes, and DNS.
- Access permissions by user, role, and application.
- Bastions or jump hosts for administrative operations.
- Session timeouts, allowed devices, and logging.
- Vendor rights, expiration dates, internal sponsors, and termination workflows.
- Direct reachability from VPN to databases or management planes.

Prefer application-level access or ZTNA where suited to the architecture. Whether using VPN or ZTNA, every service still needs authentication, authorization, and context checks; joining a network does not imply permission to access all resources.

## 15. Internal Discovery and Inventorying

Inventories must combine configuration sources, identity sources, and operational evidence. No single source reflects complete state.

### Data Sources

- CMDBs and service catalogs.
- Cloud asset inventories and network configurations.
- Directories, IAM, SSO, and PAM.
- DNS, DHCP, IPAM, and certificate inventories.
- Firewalls, routers, load balancers, and flow logs.
- Kubernetes APIs, cluster inventories, and service meshes.
- EDR, endpoint management, and vulnerability management.
- CI/CD, source control, artifact registries, and deployment logs.
- Databases, message brokers, storage, and backup catalogs.
- Application logs, tracing, and service dependency maps.

### Reconciling Three Perspectives

| Perspective | What it shows | Limitation |
|---|---|---|
| Declared/configured | Assets and flows declared in configuration | May contain stale or inactive configs |
| Observed/runtime | Actual observed assets and connections | May miss infrequent or blocked flows |
| Authorized/identity | Which identities hold permissions to access assets and actions | Does not prove network paths or services are active |

Combine all three to spot discrepancies: configured flows never used, live connections missing from catalogs, permissions persisting without owners, or active assets unmanaged.

## 16. Controlled Discovery and Verification

Internal discovery requires explicit scope, sources, timing, and impact limits. Just because a system sits inside an internal network does not mean every check is permitted.

Recommended process:

1. Confirm in-scope network ranges, accounts, subscriptions, clusters, tenants, and applications.
2. Identify discovery sources and identities used for observation.
3. Prioritize reading configurations, inventories, flow logs, and service catalogs.
4. Reconcile DNS, IPAM, routes, firewalls, and asset owners.
5. Verify service endpoints using approved low-impact methods.
6. Reconcile service-to-service identities and IAM permissions.
7. Verify east-west flows have documented purposes and logs.
8. Identify access paths to management planes, secrets, and backups.
9. Record results, timestamps, sources, and confidence levels.
10. Hand off findings to owners and track remediation.

For active testing, use test accounts, test workloads, and agreed windows. Avoid broad scanning or high-load testing on production systems without explicit approval. Never attempt privilege bypass against real data; verify policies via configurations, test harnesses, or synthetic resources.

## 17. Internal Attack Paths and Prioritization

Not all internal assets carry identical risk. Prioritize based on reachability, privilege levels, data sensitivity, business impact, and the number of paths leading to the asset.

### Evaluation Factors

- **Reachability:** from which zones or identities can the asset be reached?
- **Privilege:** can callers read, modify, delete, grant permissions, or alter policies?
- **Exposure:** are there admin interfaces, debug endpoints, or legacy protocols?
- **Dependency:** how many services or systems depend on the asset?
- **Data sensitivity:** what data does the asset store or process?
- **Control strength:** are authentication, segmentation, encryption, and monitoring effective?
- **Path length:** how many steps lie between a realistic starting point and critical assets?
- **Recovery:** are backups, rollbacks, and restoration capabilities independent?

### Prioritization Examples

| Finding | Potential impact | Remediation priority |
|---|---|---|
| Workload identity holding Owner role across an entire cloud project | A compromised workload can modify numerous resources | High |
| Internal admin console reachable from user network | Expands access paths to the control plane | High |
| CI runner sharing production secrets | Untrusted code or jobs can harvest credentials | High |
| Unowned legacy file share containing sensitive data | Uncontrolled access and retention | Medium to high depending on data |
| Inactive test service still retaining routes | Redundant access point hard to manage | Based on reachability and privileges |
| Verified narrow-scoped flow between two services | Risk bounded by design | Monitor and review periodically |

An attack path requires evidence for every edge: permissions, routes, dependencies, or policies. Do not assign high severity simply because a chain looks plausible on a diagram.

## 18. Layered Mitigations

| Layer | Key measures |
|---|---|
| Asset management | Inventory, owners, classification, lifecycle, and periodic discovery |
| Network | Segmentation, deny-by-default, egress control, and flow monitoring |
| Identity | Unique identities, MFA, JIT, least privilege, and credential rotation |
| Application/API | Authentication, object-level authorization, schema validation, and rate limits |
| Workload | Hardened images, patching, runtime isolation, and workload identities |
| Data | Classification, encryption, access policies, backup isolation, and retention |
| Management plane | Admin networks, bastion/PAM, step-up auth, and auditing |
| CI/CD | Runner isolation, secret scoping, signed artifacts, and deployment approvals |
| Monitoring | Centralized logs, flow logs, EDR, alerts, and incident response |
| Governance | Owners, exception expiration, change reviews, and periodic access reviews |

### Zero Trust as a Design Principle

Zero Trust does not mean ignoring networks or trusting no one. It requires explicitly verifying identity, device, workload, context, and permissions for every access request, while bounding scope and assuming a component can be compromised.

Practical principles:

- Never grant trust solely based on network location.
- Authenticate and authorize close to the protected resource.
- Grant least privilege for only the required duration.
- Separate zones with different risk profiles.
- Continuously log and evaluate access signals.
- Reduce blast radius when an identity or workload is compromised.

## 19. Managing Internal Exceptions and Changes

Internal flows are often opened for a project, migration, or incident support. Without expiration dates, temporary exceptions become permanent access paths.

Every exception should record:

- Business owner and technical owner.
- Source, destination, protocol/port, or API operation.
- Identity and permission scope.
- Justification and required duration.
- Compensating controls and monitoring method.
- Approver and change/ticket ID.
- Review date and revocation criteria.

When modifying subnets, routes, peering, IAM, clusters, service accounts, pipelines, or service endpoints, update inventories and re-evaluate related attack paths. Do not merely update diagrams; verify actual policies and owners.

## 20. Applied Example: Assessing Access Paths to an Internal Database

An order management system has a web tier, API service, worker, and database inside a cloud VPC. Initially, the team permitted the entire application subnet to connect to the database because workloads shared the same environment.

During internal mapping, the team identified:

| Source | Destination | Current rationale | Assessment |
|---|---|---|---|
| Web tier | API service | Business requests | Needed; restrict ports and service identity |
| API service | Database | Read/write orders | Needed; explicitly scope database/schema |
| Worker | Database | Read job status | Needs only specific tables and operations |
| CI runner | Database | Used in certain tests | Does not need direct production access |
| Admin workstation | Database | Controlled maintenance | Only via bastion/PAM and approved windows |
| Monitoring | Database | Collect metrics | Metric read-only rights only; do not use DBA account |

The team narrowed security groups by specific source/destination, created separate identities for API and worker, separated metric permissions from data permissions, removed direct access from CI runners, and required admin access via bastion. Flow logs verified no unintended connections remained.

In staging tests, the team verified the API kept working, the worker accessed only required schemas, and the monitoring account could not read business data. The inventory was updated with owners, flows, identities, policies, evidence, and review dates.

This example shows an application subnet should not be treated as a single identity. Each workload requires permissions and communication paths aligned with its task.

## 21. Metrics for Managing the Internal Attack Surface

Metrics useful for tracking progress:

- Number of internal assets with owners and classification.
- Percentage of services/APIs cataloged and runtime-verified.
- Number of east-west flows lacking owners or business purpose.
- Percentage of workloads using dedicated identities and least privilege.
- Count of standing admin privileges vs. JIT privilege ratio.
- Number of direct access paths to the management plane.
- Number of inactive or expired accounts/service accounts.
- Percentage of network zones with flow logging and policy reviews.
- Number of overdue segmentation exceptions.
- Time to remediate unneeded connections or permissions.
- Number of verified and remediated attack paths to critical assets.

Clearly define denominators, scope, and timing. For instance, the count of unowned east-west flows is meaningful only if inventories and telemetry cover critical network zones.

## 22. Self-Check List

Before considering the internal attack surface managed, check:

1. Does the scope cover user, server, management, cloud, container, and partner networks?
2. Have assets, endpoints, services, identities, and owners been inventoried?
3. Do east-west flows specify source, destination, protocol, identity, and purpose?
4. Are trust boundaries defined by identity and permissions, not just IP/subnet?
5. Do internal APIs enforce proper authentication, authorization, and schema validation?
6. Is the management plane isolated and monitored?
7. Do service accounts and workload identities have least privilege, owners, and clear lifecycles?
8. Are CI/CD, artifact registries, and deployment identities included in attack paths?
9. Does network segmentation restrict flows to business need and are they verified with flow logs?
10. Do VPN, vendor, and remote connections have defined scope, expiration, and device controls?
11. Are DNS, directories, PKI, secrets, backups, and logging protected as critical foundational services?
12. Does controlled discovery have defined scope, windows, sources, and impact limits?
13. Do attack paths to critical data or control planes have evidence for each step?
14. Do exceptions and changes have owners, approvals, expiration, and review dates?
15. Are metrics, alerts, and response procedures in place if an internal point is compromised?

If any question cannot be answered yet, record the asset, network zone, identity, flow, or data source requiring verification and the accountable person. A useful internal attack surface inventory must show, from a specific position and identity, which assets can be reached, via which paths, with which permissions, and which controls limit impact when an internal component is compromised.
