# Application boundary

The application boundary defines which systems, components, data, and identities fall within the scope requiring protection during security design. This boundary helps teams answer three foundational questions: what makes up the application, what can interact with it, and where assumptions about trust or control change.

In security design, scope does not stop at a web interface or the source code of a single service. An application can depend on APIs, databases, identity services, cloud accounts, networks, CI/CD pipelines, source repositories, image registries, SaaS providers, and external integrations. Those components can open access paths to data or operational control over the application. Therefore, both direct assets and security-impacting dependencies must be mapped.

This lesson presents how to define the application boundary, inventory assets and entry points, describe data flows, identify trust boundaries, analyze attack paths, scope testing, and track changes to the attack surface.

## 1. Application boundary and attack surface

**Application boundary** is the logical and operational scope of an application or service. It includes the components that the organization owns, manages, or is responsible for protecting, along with external dependencies that can affect system security.

**Attack surface** is the set of points, interfaces, configurations, identities, and interaction paths through which an actor can impact the system. Direct entry points can be API endpoints, login pages, webhooks, or administrative portals. Service accounts, IAM permissions, network ports, and deployment processes can expand the attack surface or create paths between assets. Dependencies and libraries pulled into builds can also introduce risk to the application, even when they are not direct entry points.

These two concepts are related but not identical:

- The boundary indicates what belongs to the system scope and related trust zones.
- The attack surface indicates the paths through which the system can be affected.
- An attack path describes the chain of steps an actor can traverse to achieve a goal, such as reading sensitive data or taking over deployment permissions.

Do not equate the application boundary with a VPC, a subnet, a repository, or a process. A system can span multiple cloud accounts, network zones, clusters, identity services, and vendors. Conversely, a single cloud account can host multiple applications with different owners and sensitivity levels.

When defining scope, examine at least the following layers:

| Layer | Components to identify | Security questions |
|---|---|---|
| Service and business logic | Applications, functions, tenants, critical business flows | Which functions need protection and who is accountable? |
| Execution | Web servers, APIs, workers, containers, serverless functions, background jobs | Which code handles requests and under what privileges does it run? |
| Network | DNS, CDN, WAF, load balancers, subnets, firewalls, VPNs, service meshes | Which components can connect to which components? |
| Identity | Users, groups, roles, service accounts, workload identities, identity providers | Who or what is authenticated, and what are they permitted to do? |
| Data | Databases, object storage, caches, logs, backups, data exports | What data is stored, transmitted, transformed, and shared? |
| Cloud and operations | Accounts, subscriptions, projects, control planes, secret stores, admin consoles | Who has permission to change configurations or resources? |
| Supply chain | Repositories, dependencies, build runners, artifacts, image registries, pipelines | Which components can introduce code or configuration into runtime environments? |
| External dependencies | IdP, email, payments, analytics, partner APIs, support services | If a dependency is compromised or unavailable, what is the impact? |

A dependency outside direct administrative control must still appear on the diagram. The team may not control the vendor's infrastructure, yet still must determine what data is sent there, what access permissions are granted, the authentication mechanism, and the impact if the integration account is compromised.

## 2. How to define scope

Start from the service and the business flows to protect, then trace the components that execute them. This approach avoids overlooking background workers, service accounts, data copies, or deployment processes simply because they do not appear on UI diagrams.

### Step 1: Identify objectives and owners

Document who the application serves, which business workflows it handles, which environments are used, and which team is responsible for operations. Identify both the technical owner and the data owner if those roles differ.

Clarify:

- Service name and primary functions.
- Environments: development, test, staging, production.
- Tenants or user groups served.
- High-criticality data and business operations.
- Teams owning application, cloud, identity, network, and integrations.
- Support or administrative channels able to access the system.

### Step 2: Trace execution paths

Follow a real request from entry into the system to completion. For a login operation, for example, identify which endpoint the browser calls, which service the gateway forwards to, how the application exchanges messages with the IdP, where sessions or tokens are stored, and which system receives logs.

Repeat for other key flows: reading data, uploading files, exporting reports, processing webhooks, background tasks, and administrative actions. Different execution paths may traverse different components or privileges.

### Step 3: Identify control boundaries

For each component, determine who can:

- Deploy or modify code and configurations.
- Create, modify, or delete resources.
- Grant permissions to users or workloads.
- Read secrets, data, or logs.
- Modify DNS, certificates, firewalls, or network policies.
- Approve and publish artifacts.
- Administer third-party integration accounts.

A critical boundary often emerges where administrative authority transfers from one team to another, from one cloud account to another, or from organization-managed systems to vendor-operated services.

### Step 4: Write a scope statement

A scope statement should be concrete enough for another person to understand what the application includes and which dependencies must be evaluated. For example:

> The customer portal includes the web frontend, API gateway, account and order services, background task workers, transactional database, object storage, federated login system, production cloud account, and release pipeline. Vendor-operated payment and email services are outside the team's administrative control but belong to the dependency diagram because they receive data and messages from the application. Staging and production environments are managed separately and must be inventoried independently.

This statement must be tailored to the actual architecture. Do not place a component in scope solely because its name resembles the application; nor omit a component solely because another team or vendor operates it.

## 3. Asset inventory

Asset inventory is the foundation for knowing what the system contains and who is responsible for protecting it. The asset list should be reconciled from multiple sources: cloud inventory, IaC configurations, API gateway, DNS, container platforms, IAM systems, repositories, CI/CD, CMDB, and integration lists. A single source rarely reflects all active assets accurately.

Each asset record should contain attributes suited to the asset type:

| Attribute | Meaning |
|---|---|
| Identifier and type | Unique name, asset type such as API, database, bucket, role, or pipeline |
| Owner | Team or individual responsible for operations and incident handling |
| Environment and location | Development, staging, production; account, project, region, or cluster |
| Criticality | Impact if the asset is disclosed, modified, disrupted, or lost |
| Data | Types of data stored or processed, classification level, and retention requirements |
| Exposure | Public, private, internal-only, partner-facing, or control-plane-only |
| Identities and permissions | Users, roles, service accounts, and accessible permissions |
| Dependencies | Callers, callees, and related external services |
| Safeguards | Authentication, authorization, encryption, logging, backups, network restrictions |
| Verification source | Tool or system providing the inventory data |
| Verification timestamp | Last time accuracy and operational status were checked |

Example of an abbreviated record:

| Asset | Owner | Environment | Exposure | Critical data or permissions |
|---|---|---|---|---|
| Orders API | Commerce Team | Production | Internet via gateway | Order details; read and update order permissions |
| Transactional database | Data Platform Team | Production | Private network | Customer and transaction data |
| Deployment role | Platform Team | Production | Cloud control plane | Permission to update workloads |
| Invoice object storage | Commerce Team | Production | Private, accessed via app | Invoice files and personal information |
| Build runner | Developer Platform Team | CI | Connected to repository and registry | Build tokens, artifacts, and release permissions |

Not every asset has a public endpoint. A role with deployment privileges, a runner with long-lived tokens, or a bucket holding data copies can create major risk even without accepting direct Internet connections.

Distinguish an asset from its copies or representations. An API may appear in the API gateway, service catalog, and architecture docs; link those records with a consistent identifier to avoid double-counting or omissions.

## 4. Identifying entry points

An entry point is where data, commands, identities, or configurations enter the system. Entry points can be public, internal, administrative-only, or automatically triggered by another system.

| Entry point group | Examples | Questions to verify |
|---|---|---|
| User interfaces | Website, mobile app, login page | Is input authenticated, validated, and rate-limited? |
| APIs | REST, GraphQL, gRPC, internal endpoints | Are authentication, object-level authorization, and schema validation enforced? |
| Event integrations | Webhooks, message queues, event buses | Are source verification, anti-replay, and malformed-message handling present? |
| Files and data imports | Uploads, CSV imports, batch jobs | Are file types, sizes, content, and access permissions validated? |
| Administration | Admin console, SSH, bastion, cloud console | Who can access, from which devices or networks, and are actions logged? |
| Identity | SSO, OAuth/OIDC callbacks, SCIM, password reset | Are redirect URIs, tokens, sessions, and account lifecycles controlled? |
| Infrastructure | DNS, load balancers, firewalls, Kubernetes API | Who can alter configuration or open new access paths? |
| Supply chain | Git push, pull requests, build runners, registries | Who can introduce code or artifacts into releases? |
| Service connections | Service-to-service, VPN, peering, private endpoints | How are workload identities and inter-service permissions verified? |

For each entry point, record at least:

1. Who or which system can call the entry point?
2. From where and over which protocol is the entry point reachable?
3. What are the authentication and authorization mechanisms?
4. What data or commands are accepted?
5. Which component processes it next?
6. Are there limits on rate, size, duration, and retry attempts?
7. Where are errors and sensitive activities logged?
8. Who owns the entry point and who is permitted to change it?

Pay particular attention to rarely used entry points. Legacy admin endpoints, partner webhooks, debug ports, older API versions, or data import jobs may still be active even if they no longer appear in product documentation. Seeing no recent traffic does not prove an entry point has been safely retired.

## 5. Describing data flows

A data flow diagram shows where data originates, which components it passes through, where it lands, and which trust boundaries it crosses. This diagram helps identify where to inspect authentication, authorization, encryption, data filtering, and logging.

For each flow, record:

- **Source:** user, system, service, or data store sending the data.
- **Destination:** component receiving or storing the data.
- **Data:** data type, sensitivity, and expected volume.
- **Protocol:** HTTPS, gRPC, message queue, database connection, or management protocol.
- **Identity:** principal used and how identity is verified.
- **Permissions:** actions permitted on the destination.
- **Transformations:** how data is validated, normalized, encrypted, decrypted, or combined.
- **Retention and deletion:** how long data persists and whether copies exist in logs, caches, or backups.
- **Boundaries:** whether the flow crosses trust zones or external providers.

A data flow can be represented concisely as follows:

~~~text
User
  -> HTTPS
  -> API Gateway
  -> Order Service
  -> Database connection via workload identity
  -> Transactional Database

Order Service
  -> Transaction creation API
  -> Payment Provider

Payment Provider
  -> Signed webhook
  -> API Gateway
~~~

Diagrams must also depict outbound data flows. Leakage risks often arise when applications send data to analytics tools, support systems, email services, log stores, or partner APIs without clear rules on data purpose and scope.

Do not place real secrets, tokens, personal information, or production data into diagrams or examples. Describe only the data types and access mechanisms at the necessary level.

## 6. Identifying trust boundaries

A **trust boundary** is the point where data, commands, or identities move from a zone with one set of security assumptions to a zone with different assumptions. When crossing a boundary, the receiving system must re-verify appropriate security conditions.

A trust boundary is not necessarily a network boundary. Two workloads in the same subnet can belong to different privilege domains because they use different identities, data, or owners. An external service may connect over a private endpoint yet remain administratively independent. A logged-in internal account is likewise not implicitly permitted to read all data.

Examples of trust zones:

| Zone | Examples | What to verify when crossing the boundary |
|---|---|---|
| Untrusted | Internet, user devices, public networks | Authentication, input validation, traffic limits, and abuse prevention |
| Edge | CDN, WAF, API gateway, reverse proxy | Trusted headers, TLS, routing, size and rate limits |
| Application | Frontend, API, worker | User identity, function-level and object-level permissions |
| Data | Database, cache, object storage, backup | Least privilege, encryption, tenant isolation, and export controls |
| Administration | Cloud console, IAM, Kubernetes control plane | MFA, temporary privileges, approvals, and audit logs |
| Supply chain | Repository, build runner, registry, artifact signing system | Write permissions, dependency checks, artifact integrity, and release provenance |
| Provider | IdP, payment, email, SaaS | Token scope, message verification, shared data, and contractual responsibilities |

At each boundary, apply appropriate controls:

- Authenticate identities and senders using verifiable mechanisms.
- Authorize at the receiving component; do not rely solely on the request arriving over an internal network.
- Validate data by schema, type, size, format, and usage context.
- Encrypt data in transit and at rest according to sensitivity.
- Limit rate, quantity, processing time, and resource consumption.
- Separate privileges across users, services, environments, and tenants.
- Log sufficiently for investigation while avoiding logging unnecessary tokens, secrets, or sensitive data.
- Fail safely on errors, avoiding exposing internal details or falling back to overly permissive states.

A helpful rule is never to forward trust solely because a component sits behind a firewall. Each service must verify the caller's identity and authorization for the specific action. This is especially important in microservices architectures, where many services share a network yet hold different data access privileges.

## 7. Attack path analysis

Asset and entry point diagrams show which components exist; attack path analysis shows how they can combine into chains of risk.

A system can be modeled as a graph:

- **Nodes:** assets, identities, entry points, data, or trust zones.
- **Edges:** network connections, API call permissions, IAM permissions, data flows, deployment capabilities, or dependency relationships.
- **Starting points:** positions an actor can reach, such as a user account, public endpoint, or compromised dependency.
- **Targets:** assets or actions to protect, such as customer data, production secrets, or cloud administrative rights.

An example attack path could be:

1. An attacker compromises a developer account via leaked credentials.
2. The account has write access to a repository or can modify pipeline configuration.
3. The pipeline uses a runner with permissions to publish production artifacts.
4. A malicious artifact is pushed to the image registry and deployed.
5. The workload runs with permissions to read unnecessary secrets.
6. The secret grants access to the database containing customer data.

Not every step is easy to execute. The purpose of the model is to discover privilege relationships and dependencies whereby an initial weakness can lead to major impact. Each edge must be verified with actual configurations and evidence rather than assuming two components can access each other merely because they sit next to each other on a diagram.

### Prioritizing attack paths

Evaluate an attack path according to the following factors:

| Factor | Question |
|---|---|
| Reachability | Can the actor start from the Internet, a regular account, an internal network, or is admin privilege required? |
| Exploitability | Is there a known weakness, misconfiguration, or abusable workflow? |
| Privileges gained | Does the next step allow reading, modifying, deploying, or escalating further permissions? |
| Target sensitivity | How critical is the data or privilege held by the final asset? |
| Blast radius | How many systems, tenants, or environments can a single account or workload affect? |
| Detectability | Is the activity logged, alerted, and investigated in time? |
| Existing controls | Which controls currently block or constrain the path? |

A qualitative 1-to-5 scale can be used for likelihood and impact. Scores only help structure discussion; clearly record assumptions and evidence, and do not treat the result as an exact probability. An attack path can receive high priority if it leads to highly sensitive data or broad administrative rights, even when the starting point is not easily reachable.

When addressing risk, look for ways to sever attack paths at one or more edges:

- Remove entry points that are no longer needed.
- Narrow repository write permissions and pipeline modification rights.
- Use ephemeral runners isolated by project and environment.
- Use workload identities and short-lived tokens instead of long-lived secrets.
- Sign artifacts and verify provenance prior to deployment.
- Restrict secret read access per workload.
- Segment networks and enforce inter-service access policies.
- Improve detection of permission changes, deployments, and data access.

Prioritize controls that block multiple attack paths or sharply reduce blast radius. However, never rely on a single control; layers of authentication, authorization, segmentation, data protection, and monitoring must reinforce one another.

## 8. Scoping security testing

A solid boundary map helps define a testing scope that can be executed safely and deliver value. The testing scope must be documented in writing before starting, especially when production, real data, or third-party systems are involved.

A scope description should state:

| Item | What to specify |
|---|---|
| Targets | Applications, APIs, accounts, domains, tenants, or environments permitted for testing |
| Entry points | Hostnames, endpoints, interfaces, webhooks, or authentication flows in scope |
| Test identities | Accounts, roles, permissions, and tenants provisioned for testing |
| Permitted techniques | Configuration checks, authorization testing, authentication testing, controlled fuzzing, or penetration testing |
| Limits | Request rate, data size, execution window, and resource limits |
| Data | Permitted test data and rules for handling sensitive data |
| Excluded actions | Data deletion, simulated ransomware, service disruption, out-of-scope data access, or unauthorized production changes |
| Third parties | Vendor systems requiring separate permission before testing |
| Coordination | Testing window, contacts, emergency stop procedures, and finding reporting methods |

Do not infer permission to test merely because an endpoint is reachable. Domain ownership, cloud administration, and authorization to test vendor systems may belong to different organizations or teams.

When discovering a path that crosses beyond the agreed scope, stop at the point necessary to preserve evidence, do not continue accessing unauthorized data or assets, and report according to the coordination procedure. Reports should describe safe reproduction conditions, potential impact, affected assets, and remediation measures.

## 9. Tracking changes in the attack surface

The attack surface changes when applications are released, APIs are added, network ports are opened, new permissions are granted, vendors change, or new dependencies enter builds. An inventory is only accurate at the moment it is created; an update process is needed to keep the map reflective of the running system.

Useful signal sources include:

- Cloud inventories and audit logs to detect new resources, permission changes, and public configurations.
- IaC and deployment outputs to reconcile desired state against actual state.
- API gateways, DNS, certificate inventories, and WAFs to detect new endpoints or hostnames.
- IAM and SSO systems to detect new roles, service accounts, tokens, and identity federations.
- Kubernetes, container platforms, and runtime inventories to detect new workloads or services.
- CI/CD, repositories, package registries, and SBOMs to track supply chain changes.
- Data systems and logs to identify new data stores, data export flows, or data copies.
- Vendor and integration lists to track tokens, permissions, and shared data scopes.

Update the map when events occur such as:

1. Creating or deleting services, APIs, buckets, databases, clusters, or cloud accounts.
2. Adding hostnames, public endpoints, network ports, or partner connections.
3. Changing roles, policies, service accounts, secrets, or login mechanisms.
4. Adding dependencies, base images, build runners, or release steps.
5. Changing data types, processing purposes, storage locations, or retention periods.
6. Changing environments, regions, providers, or owners.
7. Discovering unowned assets, configuration drift, or anomalous activity.

Automating collection reduces latency, yet an owner must still be responsible for handling discrepancies. For example, when a new bucket is detected, the process should identify the owner, data, access permissions, and reason for creating the bucket; simply recording the resource name is insufficient.

Several operational metrics can be tracked:

- Percentage of critical assets with identified owners and environments.
- Number of public entry points lacking an owner or appropriate authentication controls.
- Number of privileged permissions lacking business justification or past expiration.
- Time from asset change until the map is updated.
- Number of assets of unknown origin or drifting from approved configuration.
- Number of remaining high-priority attack paths and time to remediate.

Metrics must reflect management quality and not incentivize teams to hide assets or hastily close entry points to hit numeric targets. A removed endpoint must be verified to have no remaining legitimate dependencies using it.

## 10. Example: defining boundaries for a customer portal

Suppose a customer portal allows logging in, viewing orders, downloading invoices, and receiving payment status. The system uses a web frontend, API gateway, order service, database, object storage, IdP, deployment pipeline, and payment provider.

Overview diagram:

~~~mermaid
flowchart LR
    U[Internet user] -->|HTTPS| EDGE[CDN / WAF]
    EDGE --> GW[API Gateway]
    GW --> APP[Order service]
    APP -->|Workload identity| DB[(Transactional database)]
    APP -->|Restricted read permission| OBJ[(Invoice object storage)]
    U -->|Login| IDP[Identity provider]
    IDP -->|Token / assertion| APP
    APP -->|Create transaction API| PAY[Payment provider]
    PAY -->|Signed & verified webhook| GW
    DEV[Developer] --> REPO[Repository]
    REPO --> CI[CI/CD runner]
    CI --> REG[Image registry]
    REG -->|Verified artifact| APP
    CI --> CLOUD[Cloud control plane]
    CLOUD --> APP
~~~

The diagram highlights multiple boundaries to examine:

- Internet users enter the edge via CDN/WAF and API gateway.
- Tokens from the IdP enter the application; the application must verify issuer, audience, expiration, and appropriate permissions.
- The order service accesses the database and object storage using dedicated workload identities.
- Events from the payment provider enter via webhook; signature, timestamp, and replay potential must be verified.
- Repository, runner, registry, and cloud control plane form the supply chain capable of altering code running in production.

One attack path of concern is a compromised developer account being used to modify the pipeline and publish an unwanted image. If the runner has broad privileges, long-lived tokens, or workloads can read all secrets, the impact can reach the transactional database.

Mitigations include requiring MFA and least-privilege write access for repositories, approvals for sensitive pipeline changes, runner isolation, short-lived tokens, image signing and verification, per-workload secret authorization, and deployment change audit logs. Both direct API access paths and administrative paths capable of changing the application must be tested.

Inventory output for this example should link each asset to its owner, environment, data, entry points, authorized identities, and dependent components. When adding a new API or granting a new permission to a runner, the team can immediately identify which parts of the diagram and risk assessment need updating.

## 11. Application boundary verification checklist

Before using the map to make design or testing decisions, confirm:

- [ ] Scope clearly states functions, environments, owners, and critical data.
- [ ] Application, infrastructure, identity, data, and supply chain assets are inventoried.
- [ ] External dependencies are recorded along with shared data and permissions.
- [ ] Public, internal, administrative, and automated entry points are identified.
- [ ] Data flows show source, destination, data type, protocol, and identity.
- [ ] Trust boundaries are marked where control or security assumptions change.
- [ ] Permissions across users, workloads, environments, and tenants are described.
- [ ] Attack paths to critical data and privileges are analyzed.
- [ ] Risks are ranked based on reachability, impact, and evidence.
- [ ] Testing scope, limits, and coordination contacts are agreed upon.
- [ ] Data sources and processes exist to detect new assets or permissions.
- [ ] Each critical asset has an owner and most recent verification timestamp.

## 12. Common mistakes

**Drawing only network boundaries.** Firewalls and subnets do not fully describe IAM permissions, workload identities, data sent to SaaS, or pipeline modification capabilities. Combine network diagrams with identity, data, and operational diagrams.

**Inventorying only running components.** Repositories, build runners, registries, IaC, administrative accounts, and backups can impact production even without directly serving user requests. Include them in the dependency map.

**Treating the internal network as trusted.** An internal workload can be compromised or misconfigured. Services receiving requests must still verify the caller's identity and permissions.

**Ignoring outbound data.** Flows sent to analytics, support, email, or partner systems can create additional data copies and additional places needing access control.

**Lumping all environments into one scope.** Staging may use copied data, different secrets, or different deployment permissions than production. Inventory and assess each environment individually.

**Recording only known entry points.** Legacy APIs, secondary hostnames, webhooks, administrative endpoints, and debug ports may still be active. Reconcile documentation against DNS, gateway, cloud, and runtime data.

**Not assigning asset owners.** When accountability is unclear, security findings are easily ignored. Every critical asset needs a team to receive and act on changes.

**Treating diagrams as static documents.** Architecture and permissions change continuously. Tie map updates to release, infrastructure change, and permission provisioning processes.

## 13. Expected outputs

A high-quality application boundary definition effort should produce outputs usable in design and operations:

1. **Scope statement:** objectives, functions, environments, owners, and relevant dependencies.
2. **Asset catalog:** assets, locations, data, exposure levels, identities, and accountable owners.
3. **Entry point list:** interfaces, APIs, webhooks, administrative portals, deployment channels, and service connections.
4. **Data flow diagram:** sources, destinations, data types, protocols, and retention locations.
5. **Trust boundary map:** trust zones, handoff points, and controls at each boundary.
6. **Prioritized attack path list:** starting points, intermediate steps, targets, evidence, and mitigations.
7. **Testing scope:** permitted targets, limits, test data, and coordination contacts.
8. **Change tracking process:** signal sources, handlers, review cadence, and status verification methods.

These outputs must link to one another. An entry point should lead to the asset handling it; assets should link to data flows and authorized identities; trust boundaries should point to corresponding controls; attack paths should reference relevant assets and permissions. When these links are maintained, the team can assess the security impact of an architectural or access change without rebuilding their entire understanding of the system.

Defining the application boundary is continuous work. Whenever assets, entry points, data flows, identities, or dependencies change, the map must be updated and related attack paths re-evaluated. This serves as the basis for prioritizing hardening, executing scoped testing, and tracking the attack surface over time.
