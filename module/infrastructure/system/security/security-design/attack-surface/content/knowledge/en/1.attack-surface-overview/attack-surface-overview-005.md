# Attack Surface and Attack Vectors

## Learning Objectives

After this lesson, you will be able to explain what an *attack surface* and an *attack vector* are, distinguish them from weaknesses and attack paths, and outline the key exposure points of a system encompassing applications, APIs, identities, networks, cloud infrastructure, and the software supply chain. You will also know how to use asset maps, entry points, data flows, and trust boundaries to prioritize risk reduction.

## 1. What Is an Attack Surface?

An **attack surface** is the collection of points through which an actor can interact with a system and potentially affect its security. These points may allow sending data, invoking features, logging in, modifying configurations, deploying code, or accessing resources. They may be reachable from the Internet, from an internal network, from partners, from a user account, or through a component in the supply chain.

The attack surface is more than a list of servers or open network ports. It includes:

- **Reachable assets:** websites, APIs, servers, containers, cloud workloads, databases, storage repositories, network devices, and management services.
- **Identities and permissions:** user accounts, admin accounts, service accounts, workload identities, API keys, tokens, and federated permissions across cloud accounts.
- **Interfaces and entry points:** forms, endpoints, webhooks, VPN gateways, admin interfaces, OAuth flows, support channels, and deployment pipeline interfaces.
- **Data flows and integrations:** data entering, exiting, processed by, or transmitted between services; connections to vendors and third-party systems.
- **Trust boundaries:** where data, identities, or permissions cross into a domain with a different trust level, such as from the Internet into a private network, from one tenant to another, or from a build pipeline into the production environment.

A system may have few servers yet still possess a large attack surface if many APIs are exposed publicly, many identities hold broad permissions, many external integrations exist, and many deployment paths can alter production. Conversely, a service with many components can still reduce exposure if entry points are restricted, permissions are narrowed, and domains are well separated.

Therefore, when evaluating an attack surface, the useful question is not just "How many points are there?" but also "Who can reach each point, what does that point allow doing, which assets does it connect to, and what would the consequences be if it is abused?".

## 2. What Is an Attack Vector?

An **attack vector** is the method or means an actor uses to reach, exploit a weakness, or gain unauthorized access. A vector describes the pathway or technique used in a specific attack scenario.

Examples include:

- **Phishing and credential theft:** tricking users into entering passwords or approving logins, then using the hijacked accounts.
- **Credential stuffing:** testing credentials leaked from other services on a login portal lacking adequate throttling or protections.
- **Injection:** sending specially crafted data to an endpoint to alter queries or commands executed by the application.
- **SSRF:** causing a server-side service to send requests to destinations normal users cannot reach, potentially including internal services or cloud metadata.
- **API or token abuse:** using leaked tokens, overly broad scopes, or incomplete authorization checks to invoke functionality or read data outside allowed limits.
- **Supply chain exploitation:** introducing malicious components into dependencies, images, artifacts, or build/deploy processes trusted by the system.
- **Lateral movement:** after gaining an initial foothold, leveraging connections and permissions between machines or services to advance toward higher-value assets.

A single vector can traverse multiple points on the attack surface. Conversely, the same entry point can be targeted by multiple different vectors. For instance, a login API can be targeted via credential stuffing, abuse of account recovery flows, or exploitation of authentication flaws. Thus, inventorying the attack surface and analyzing attack vectors are related activities that answer two different questions.

## 3. Distinguishing Related Concepts

The terms below frequently appear together in threat modeling and security assessments:

| Concept | Meaning | Example |
|---|---|---|
| Asset | A component or data needing protection | Payment API, customer database, cloud account |
| Attack surface | The set of points that can be reached or impacted | Public API endpoints, admin portals, workload roles, CI/CD pipelines |
| Entry point | A specific point allowing interaction with the system | `/login` endpoint, event-receiving webhook, VPN gateway |
| Weakness / vulnerability | A design, implementation, or configuration flaw that can be exploited | Missing object-level authorization check, outdated library, unintended public bucket |
| Attack vector | The method used to exploit or infiltrate | Token theft, injection, phishing, dependency compromise |
| Attack path | A sequence of steps connecting a starting point to a target | Account compromise → obtain token → call internal API → access data |
| Threat | An actor or scenario capable of causing harm | External attacker, compromised internal account, compromised vendor |

Their relationship can be pictured as follows: an asset needing protection has reachability points; the collection of these points forms the attack surface. A point may contain a weakness. An actor selects a vector to exploit the weakness and chains multiple steps into an attack path to achieve a goal.

```mermaid
flowchart LR
    A[Asset to protect] --> B[Attack surface]
    B --> C[Entry point]
    C --> D[Weakness]
    D --> E[Attack vector]
    E --> F[Attack path]
    F --> G[Impact]
    H[Controls: authentication, authorization, segmentation, monitoring] -. reduce likelihood or impact .-> C
    H -.-> D
    H -.-> F
```

This diagram is a simplified representation. In practice, one asset has multiple entry points, one vector can leverage multiple weaknesses, and an attack path can branch or combine multiple identities, services, and trust domains.

## 4. Domains That Commonly Form the Attack Surface

### 4.1. Applications and User Interfaces

An application's attack surface includes websites, mobile apps, forms, file upload features, login flows, administrative functions, and connection protocols such as WebSockets. Inventory rarely used features, legacy endpoints, still-reachable test environments, and interfaces hidden only in the UI.

Questions to ask:

- Which functions can unauthenticated users invoke?
- Is authorization checked server-side for every operation and every data object?
- Are uploaded data restricted in type and size and processed in an appropriate environment?
- Are debug, admin, or test functions unintentionally exposed publicly?
- Is input data validated in context and output properly encoded?

### 4.2. APIs and Integrations

APIs expand connectivity between applications, partners, and internal services. Each API should be examined by endpoint, HTTP method, version, authentication mechanism, scope, rate limits, and returned data types. Never assume an API is safe simply because it lacks a browser interface.

Commonly missed points include legacy API versions, internal endpoints exposed through gateways, webhooks missing signature verification, API keys embedded in source code, overly broad OAuth redirect URIs, and access permissions not scoped by tenant or object. Clearly document callers, receivers, transmitted data, and how credentials are revoked when integrations end.

### 4.3. Identity and Access

Identities are a critical part of the attack surface because valid credentials can unlock numerous resources. Inventory scope should cover user accounts, privileged accounts, service accounts, workload identities, access keys, session tokens, vendor accounts, and identity federation relationships.

Risk increases when accounts lack clear owners, permissions persist longer than needed, tokens have long lifetimes, administrative privileges are broadly assigned, or multi-factor authentication is not enforced for sensitive flows. During assessment, examine provisioning, usage, rotation, and identity revocation.

### 4.4. Cloud Infrastructure and Application Runtime Platforms

In the cloud, the attack surface includes public resources, management consoles, network configurations, object storage, databases, virtual machines, containers, Kubernetes, serverless functions, secret stores, and metadata services. A single misconfiguration can expose data or create a path from a low-criticality workload to high-privilege resources.

Review public access permissions, security groups, firewall rules, IAM policies, service accounts, cross-account or cross-project permissions, storage settings, secrets attached to workloads, and control plane accessibility. For containers and Kubernetes, also inspect the API server, registries, images, admission policies, service accounts, and inter-namespace connectivity.

### 4.5. Networks and Cross-Domain Connectivity

The network surface includes DNS, Internet-facing addresses and services, admin ports, VPNs, site-to-site connections, peering, ingress/egress, service meshes, and east-west traffic between workloads. A service not exposed to the Internet can still be reached from the internal network or from a compromised workload.

Network analysis needs to clarify which sources can connect to which destinations, over which protocols and ports, whether service-level identity is verified or relies solely on network location, and where a compromised point can pivot. Network segmentation limits paths, but must be paired with per-service authentication and authorization.

### 4.6. Software Supply Chain

The supply chain includes source repositories, developer accounts, dependency management systems, registries, build processes, artifacts, code signing systems, CI/CD pipelines, and software vendors. A pipeline with production deployment permissions is a high-impact point, even though it serves no end users directly.

Determine who can edit code or pipeline configurations, where dependencies are sourced from, whether artifacts are checked for provenance and integrity, whether secrets leak into logs or environment variables, and whether deployment permissions are constrained by repository, environment, and approvers. Inventorying SBOMs, pinning dependency versions, verifying signatures, and protecting release branches help reduce risk in this domain.

## 5. Using Data Flows and Trust Boundaries to Find Exposure Points

An asset list alone does not show how data moves through the system. Diagram data flows from source to destination, marking where data is received, validated, transformed, stored, shared, and deleted. For each flow, record:

1. **Source and destination:** which user, partner, device, service, or data store sends and receives the information?
2. **Data type:** public data, internal data, personal data, trade secrets, or credentials?
3. **Protocol and protection mechanisms:** through which channel does data travel, and are encryption, authentication, and integrity checks applied?
4. **Identities and permissions:** which component executes the operation, at what scope are permissions granted, and on whose behalf can it act?
5. **Trust boundaries:** at which points does data or authority cross from one domain to another, such as from the Internet into the backend or from a customer tenant into a shared service?

A **trust boundary** is where the system must re-verify assumptions regarding origin, identity, permissions, or trustworthiness of data. Never assume data is safe simply because it arrives from an internal network, from a service within the same organization, or from an approved vendor. Each boundary crossing needs appropriate controls, such as authentication, authorization, schema validation, size limits, encryption, and logging.

For example, an application receiving webhooks from a partner and writing data to internal systems has at least two notable boundaries: from the partner into the public endpoint and from the endpoint into an internal queue or processing service. If the webhook checks only IP addresses without verifying signatures and replay protection, spoofed data can travel deep into the processing flow. If the webhook worker holds write permissions across all database tables, an early-stage flaw can create greater impact than necessary.

## 6. Mapping the Attack Surface

A useful map must link assets with entry points, identities, data flows, trust boundaries, and owners. It can be executed in the following steps:

### Step 1: Inventory Assets and Owners

Collect data from CMDBs, DNS, cloud inventories, IaC configurations, API gateways, source control systems, registries, SBOMs, and operational logs. Reconcile configuration data with actually running assets to find orphaned or unmanaged resources.

For each asset, record minimally an identifier, asset type, environment, owner, criticality, processed data types, deployment location, operational status, and primary dependencies. Clearly label assets as Internet-facing, internal-only, partner-facing, or build/deploy-only.

### Step 2: Identify Entry Points and Reachability

Enumerate endpoints, network ports, admin interfaces, login mechanisms, webhooks, partner connections, APIs, serverless triggers, and deployment paths. For each point, record who can reach it, from which network, what identity is required, what operations are permitted, and whether rate limiting exists.

Active discovery such as port scanning or endpoint testing must remain within approved scope, with clear limits on targets, timing, and intensity. Start with configuration data sources and passive observation before conducting active checks.

### Step 3: Map Data Flows and Trust Boundaries

Connect entry points to processing services, data stores, and external systems. Mark where authentication and authorization occur, where sensitive data travels, where privileges are elevated, and where crossings from one domain to another can occur. Verify that the model on paper matches actual configurations and traffic.

### Step 4: Model Attack Paths

Put yourself in the shoes of an actor with specific capabilities: an unauthenticated outsider, a normal user, a vendor account, or a compromised workload. From that starting point, trace feasible steps to critical assets. Each step must have explicit conditions, such as needing credentials, an authorization flaw, or a network connection.

Example of a hypothetical attack path:

```text
Public API endpoint
    → object-level authorization flaw
    → read another tenant's data
    → obtain integration credentials stored in returned data
    → access internal service using integration permissions
    → reach sensitive data store
```

This path demonstrates that risk can arise from combining multiple weaknesses and chained permissions. Patching only the initial endpoint may be insufficient if the integration token remains overly broad or the internal service fails to verify identity and permissions independently.

### Step 5: Verify and Maintain the Map

Reconcile the map against cloud configurations, network rules, API lists, IAM permissions, authentication logs, and deployment data. Record data sources, inspection timestamps, verifiers, and confidence levels for each finding. Flag assets lacking identified owners or unverified reachability for follow-up.

## 7. Prioritizing Attack Surface Reduction

Not every exposure point carries the same level of risk. A well-protected public service port may carry less risk than an overly privileged service account with administrative rights that receives little monitoring. Prioritize by reachability, exploitability, privileges provided by the point, sensitivity of underlying assets, and impact on business operations.

| Prioritization factor | Assessment question |
|---|---|
| Exposure level | Can this point be accessed from the Internet, partners, internal networks, or only from a specific workload? |
| Exploitability | Are there known weaknesses, misconfigurations, abusable credentials, or ineffective controls? |
| Privileges and scope | If compromised, how far does this point allow reading, modifying, deleting, deploying, or granting further permissions? |
| Asset value | Does the underlying asset hold sensitive data, critical functions, or major customer impact? |
| Lateral movement potential | Does this point have connections or permissions to advance to other systems, tenants, or environments? |
| Detectability | Is anomalous activity logged, alerted on, and investigated promptly? |

A qualitative low, medium, high scale can be used for each factor to establish remediation order. If the organization uses numerical scores, publish the calculation method and validate results with expert judgment; an aggregate number does not replace understanding actual attack paths. CVSS is helpful for evaluating vulnerability severity, but does not by itself fully reflect exposure, chained permissions, and asset importance in a specific environment.

Common attack surface reduction measures include:

- **Remove unnecessary points:** turn off unused endpoints, ports, accounts, test environments, and integrations; delete orphaned resources after confirming dependencies.
- **Restrict reachability:** tighten network rules, use private endpoints where appropriate, restrict webhook caller sources, and expose only features genuinely required.
- **Harden identities:** enable MFA for sensitive access, prefer short-lived workload identities, rotate and revoke tokens, apply least privilege, and review permissions periodically.
- **Protect applications and APIs:** check server-side authorization per object and operation, validate input data, enforce rate limits, manage sessions, and handle errors safely.
- **Segment and limit lateral movement:** separate environments, tenants, and workloads; restrict service account permissions; require authentication between services.
- **Protect the supply chain:** control pipeline modification rights, manage secrets, pin and verify dependencies, inspect artifacts, and protect branches and release workflows.
- **Increase detectability:** log access and permission changes, monitor anomalous behavior, synchronize clocks, and ensure logs are protected against tampering.

WAFs, firewalls, or vulnerability scanners can help reduce risk, but they do not replace fixing authorization bugs, narrowing identity permissions, or removing unnecessary connection paths. Every control should map to a specific exposure point or step in an attack path.

## 8. Synthesis Example: An E-Commerce Application

Suppose a system comprises a website, backend API, payment service, order database, cloud storage, and CI/CD pipeline. The table below illustrates linking the attack surface with vectors, consequences, and control measures.

| Asset / entry point | Plausible vector | Potential consequence | Mitigation direction |
|---|---|---|---|
| Order lookup API | Exploiting object-level authorization flaw | Viewing other customers' orders | Enforce object-level authorization; test tenant isolation |
| Login portal | Credential stuffing or phishing | Compromising customer or employee accounts | Appropriate MFA, login attempt limits, anomalous behavior detection |
| Payment webhook | Spoofing or replaying events | Corrupting payment status updates | Verify signature, timestamp, and nonce; idempotent processing |
| Cloud storage | Abusing public access configuration | Exposing invoices or customer files | Block public access by default; audit permissions and access logs |
| Backend service account | Leaked token or overly broad permissions | Accessing data beyond functional need | Narrow scopes, use short-lived credentials, rotate, and monitor |
| CI/CD pipeline | Account compromise or pipeline tampering | Releasing malicious code to production | MFA, branch protection, approval controls, and artifact verification |

From this table, the security team can construct a concrete attack path rather than treating items in isolation. For instance, if the API has an authorization bug and the backend uses a service account permitted to read all order data, priority must evaluate both points together. Fixing API authorization checks, narrowing the service account's permissions, and adding anomalous access alerts breaks the path across multiple layers.

## 9. Scoped Testing and Change Tracking

An attack surface map is valuable only when verified and kept current. For each test engagement, define beforehand in-scope assets, environments, test accounts, permitted techniques, rate limits, execution schedule, and incident contacts. Testing should demonstrate whether controls are effective while avoiding accessing or affecting out-of-scope data and systems.

A useful testing cycle is:

1. Select an exposure point or attack path based on priority and define the hypothesis to test.
2. Choose testing techniques aligned with approved scope, favoring test data and low-impact operations.
3. Collect evidence on exploitation prerequisites, attainable privileges, and controls that blocked or detected the behavior.
4. Record impact level, owner, remediation actions, and post-fix verification method.
5. Retest to confirm the attack path is blocked and no new exposure points were introduced.

Update the map when changes create or remove access points: releasing new APIs, changing DNS or ingress, adding accounts and roles, opening network connections, creating buckets, modifying pipelines, adding dependencies, integrating vendors, migrating environments, or altering data flows. Checks for IaC configurations, cloud permissions, secrets, dependencies, and new endpoints can be integrated into CI/CD to catch unexpected changes early.

Metrics that help track trends include:

- Number of Internet-facing assets lacking an owner or verification.
- Number of unneeded endpoints, admin ports, and integrations.
- Number of privileged identities, long-lived tokens, or permissions exceeding job requirements.
- Number of out-of-policy public configuration findings and mean time to remediate.
- Percentage of critical assets with documented data flows, trust boundaries, and owners.
- Time from when a new exposure point appears to when it is detected and evaluated.

Do not optimize metrics by mechanically cutting point counts. The objective is to reduce compromise likelihood and limit impact if a point is exploited, while maintaining necessary business capabilities.

## 10. Common Misconceptions

- **"Port scanning alone reveals the attack surface."** Port scanning sees only part of the network surface at the time of inspection. It does not automatically uncover identity permissions, API logic, data flows, pipelines, or third-party integrations.
- **"Not exposed to the Internet means safe."** Internal accounts, workloads, VPNs, and partner services can still be compromised or abused. Authenticate and authorize at every boundary.
- **"Attack surface and attack vector are the same."** The surface describes points that can be reached; vectors describe methods used to exploit or infiltrate through those points.
- **"Hiding an endpoint secures the endpoint."** Not displaying a button or path in the UI does not stop someone from calling the API directly. Permissions must be checked server-side.
- **"A single inventory is enough."** Assets, permissions, and connections change with every deployment. Maps need owners, data sources, and update schedules.
- **"Having security tools means no need to reduce permissions."** Detective and preventive tools are only one layer of control. Least privilege and connection limits reduce blast radius when another layer fails.

## 11. Quick Review Checklist

When evaluating a system, check whether the team can answer the following questions:

- [ ] Is there a list of active assets, environments, owners, and criticality levels?
- [ ] Have entry points from the Internet, internal networks, partners, identities, and pipelines been identified?
- [ ] Is it known who or which component can reach each point and what they are permitted to do?
- [ ] Have data flows, data classifications, and trust boundaries been mapped?
- [ ] Have IAM permissions, service accounts, tokens, secrets, and privileged accounts been reviewed?
- [ ] Have legacy APIs, webhooks, public cloud resources, and east-west connections been examined?
- [ ] Have paths from starting points to critical assets been modeled?
- [ ] Has remediation been prioritized by reachability, exploitability, privileges, and impact?
- [ ] Have scope, limits, and evidence requirements for testing been defined?
- [ ] Is there a mechanism to detect changes and update the map after every deployment?

## Conclusion

The attack surface indicates which points of a system can be reached or impacted; attack vectors indicate how actors can exploit those points. By combining asset inventories with entry points, identities, data flows, trust boundaries, and attack paths, teams can recognize risks in context, prioritize hardening in the right places, test within clear boundaries, and catch changes that expand system exposure early.
