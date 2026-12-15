# Attack Surface and Vulnerabilities

## Learning Objectives

After this lesson, you will be able to:

- Explain attack surface, vulnerability, attack vector, exposure, and attack path; distinguish these concepts during risk assessment.
- List components that form the attack surface of applications, APIs, cloud infrastructure, identities, networks, and the software supply chain.
- Map assets, entry points, data flows, trust boundaries, and plausible attack paths.
- Prioritize mitigations based on reachability, exploitability, privileges a weakness could yield, and business impact.
- Define appropriate testing scope and track changes to the attack surface over time.

## 1. What Is an Attack Surface?

An **attack surface** is the collection of points, interfaces, components, and flows through which an external or internal actor can interact with a system, send data in, extract data, or influence system behavior. These points can be exploited directly, abused with legitimate permissions, or become links in an attack chain.

For a web application, the attack surface may include public domains, login pages, API endpoints, file upload features, session cookies, application servers, databases, file storage, service accounts, deployment pipelines, and external vendor services. For a cloud platform, the surface also includes network configurations, admin portals, IAM roles and policies, storage buckets, workloads, metadata services, secret stores, and connections between accounts or projects.

An attack surface is not a static list. It changes when teams add endpoints, open a network port, grant new permissions, connect SaaS tools, deploy a new version, alter cloud configurations, or introduce a new library into a product. A decommissioned asset that still has DNS pointing to it, valid certificates, or a still-running service can also continue creating exposure points.

The attack surface can be understood through three questions:

1. **What needs protection?** Which assets, data, identities, services, and processes hold value?
2. **How can they be interacted with?** Which entry points, interfaces, protocols, accounts, and flows connect to those assets?
3. **From an interaction point, where can one reach?** Which permissions, dependencies, and trust boundaries could allow an actor to advance further?

## 2. Distinguishing Attack Surface from Vulnerability and Related Concepts

These concepts are closely related but describe different aspects of risk.

| Concept | Meaning | Example |
|---|---|---|
| Attack surface | The totality of interaction points and paths that can be impacted | A public API, admin page, IAM role, CI/CD pipeline, and file storage |
| Vulnerability | A weakness in design, code, configuration, or process that can be exploited to affect security | API enforcing incomplete access control checks; storage bucket unintentionally configured as public |
| Attack vector | The method or means used to reach or exploit a weakness | Sending requests via an API, using leaked credentials, leveraging a vulnerable dependency |
| Exposure | The degree to which an asset or weakness can be reached under actual conditions | Endpoint reachable from the Internet; admin portal reachable only via VPN; internal service with no path from untrusted zones |
| Threat | An actor or event capable of causing harm to the system | External attacker, compromised internal account, compromised vendor |
| Attack path | A chain of points and relationships through which an actor can move from an access point to an asset or target | File upload endpoint → file processing service → overly privileged service account → data store |
| Risk | The likelihood and severity of consequences from a harmful scenario | A public API with an authorization flaw allowing customer data to be read |

A **vulnerability** can exist without currently being exploitable from the outside, such as a vulnerable component residing in an isolated network with no calling path to it. Conversely, a point on the **attack surface** may contain no known vulnerabilities yet still require management: a login endpoint is a valid interaction point, yet it can face password guessing, account recovery abuse, or weak rate-limiting configurations.

Therefore, vulnerability counts do not fully represent the size or danger of an attack surface. A critical authorization flaw on a public API may matter far more than multiple low-impact misconfigurations in an unreachable environment. Accurate assessment must combine weaknesses with reachability, dependency relationships, attainable privileges, and asset value.

## 3. Component Groups Forming the Attack Surface

### 3.1. Applications and User Interfaces

Common points include login, registration, password reset pages, forms, search features, file uploads and downloads, webhooks, admin interfaces, data export features, and mobile app endpoints. Input can originate from browsers, mobile apps, partner integrations, or other services.

When building the list, record rarely used interfaces, legacy endpoints, still-active API versions, and features visible only to specific user groups. A link not appearing in the UI does not mean the corresponding endpoint cannot be called.

### 3.2. APIs and Integrations

APIs expand the attack surface through endpoints, HTTP methods, parameters, schemas, authentication mechanisms, object-level authorization, rate limits, and webhooks. Internal APIs must also be reviewed if they can be invoked via other workloads or across a shared network connection.

Integrations with payment, identity, CRM, analytics, or partner systems add data flows and credentials. Determine who can call the integration, what data is sent out, what scope tokens hold, how permissions are revoked, and how the system behaves when a vendor experiences an incident.

### 3.3. Network and Cloud Infrastructure

Components to inventory include domains and DNS, IP addresses, load balancers, CDNs, firewalls, security groups, VPNs, admin ports, containers, Kubernetes clusters, virtual machines, serverless functions, databases, message brokers, and storage. Routing configurations, lateral connections between networks, and Internet access permissions all affect reachability.

A resource without a public address can still lie on an attack path if a public workload is permitted to call it. Conversely, a resource with a public address that has tight access restrictions has a different exposure profile than one open to all sources. Evaluate actual connection paths rather than relying merely on "public" or "private" labels.

### 3.4. Identity and Access

Identities form a key part of the attack surface because valid permissions can be used to access data or execute sensitive actions. This scope covers user accounts, admin accounts, service accounts, workload identities, API keys, tokens, certificates, single sign-on mechanisms, MFA, provisioning and revocation workflows, and trust relationships between tenants or cloud accounts.

Examine both direct and inherited permissions, temporary permissions, third-party application permissions, and credentials lacking clear owners. An overly privileged service account can turn a minor flaw in a workload into an incident affecting multiple systems.

### 3.5. Data and Data Flows

Data can pass through browsers, API gateways, business services, queues, databases, file stores, analytics systems, backups, and vendors. Every time data crosses a component or administrative boundary, it requires examination.

Record data types, sensitivity levels, storage locations, processing locations, transmission destinations, retention periods, and identities with read or write permissions. Data export flows are frequently overlooked: downloadable reports, logs, backups, telemetry, and data copies sent to third parties can also contain sensitive information.

### 3.6. Software Supply Chain and Operational Processes

The attack surface also resides in source code, packages and container images, registries, build tools, CI/CD runners, artifacts, secret stores, developer accounts, configuration management systems, and release workflows. A pipeline with production deployment permissions is a high-value asset, even if it serves no direct user requests.

External dependencies, pipeline actions or plugins, base images, and vendor tools can all impact the trustworthiness of released software. Track artifact provenance, runner permissions, secret protection, and the ability to verify changes prior to deployment.

## 4. Entry Points, Trust Boundaries, and Attack Paths

### 4.1. Entry Points

An entry point is where an actor or external system can initiate interaction with the scope under assessment. Examples: a public hostname, API endpoint, VPN gateway, admin page, webhook, federated account, customer support channel, or pipeline receiving source code changes.

For each entry point, identify:

- Who or which component can use the entry point: Internet, employees, partners, internal workloads, or administrators.
- Protocol and interaction method: HTTPS, SSH, database protocol, queue message, admin interface, or API.
- Authentication and authorization mechanisms: whether login is required, how identity is verified, and whether authorization is enforced at the function level or per-object level.
- Types of data accepted or returned, size and rate limits, and error handling behavior.
- Owner, environment, criticality level, and operational status of the entry point.

### 4.2. Trust Boundaries

A trust boundary is where data, commands, or identities cross from a domain with one trust level, control authority, or security policy to another. Examples: from the Internet into the application network, from frontend to backend, from workload to cloud service, from one tenant to another, or from a build pipeline into production.

Boundaries do not necessarily align with network boundaries. Two services within the same VPC can still belong to different privilege domains. Nor does a request passing through an API gateway automatically become trustworthy; the backend must still authenticate identity, check permissions, and validate data within its own context.

When drawing boundaries, specify the conditions required to cross them: authentication, approval, schema validation, authorization checks, encryption, network policies, signature verification, or change controls. Simply marking "trusted" without stating protective mechanisms creates a false sense of security.

### 4.3. Attack Paths

An attack path is a chain of access points and relationships enabling an actor to progress from an initial position to an asset or target. A path can span multiple services, identities, and trust boundaries. Attack paths often emerge from combining multiple individual weaknesses or configurations.

Architectural-level example:

~~~text
External user
       |
       v
Public file upload API
       |
       v
File processing service
       |
       v
Service account with broad read permissions
       |
       v
Customer data storage repository
~~~

In this example, separately evaluate input validation on the API, how the service processes files, permissions of the service account, and access policies on the data store. If the service account holds write permissions only to a temporary storage zone, the impact of an incident in the processing service can be significantly constrained.

When analyzing an attack path, do not only ask "what vulnerabilities exist?"—also ask "where does this point connect?", "which identity is used?", "which permissions are inherited?", and "what controls block the next step?". This uncovers high-risk paths that reviewing individual assets in isolation can miss.

## 5. Mapping the Attack Surface

A useful map must link assets to entry points, owners, data flows, identities, trust boundaries, and controls. A standalone asset list is a starting point; it does not yet show how far an asset can be reached or affected.

### Step 1: Define Scope and Objectives

Finalize the systems, environments, tenants, cloud accounts, DNS domains, API groups, and deployment pipelines in scope. Clearly state components managed by partners or vendors, out-of-scope areas, and accountable points of contact. Identify critical business assets such as customer data, credentials, transactions, identity services, or administrative functions.

### Step 2: Inventory Assets from Authoritative Sources

Cross-reference multiple sources to reduce blind spots:

- Internal asset and owner catalogs, if available.
- Cloud inventories, infrastructure-as-code (IaC) configurations, cloud accounts, and projects.
- DNS, TLS certificates, load balancers, CDNs, firewalls, and network configurations.
- API gateways, API documentation, webhook configurations, and routing logs.
- Repositories, dependency manifests, container registries, and CI/CD pipelines.
- Identity providers, role lists, service accounts, keys, and OAuth applications.
- Approved inventory or security scan results.

Associate each asset with an owner, environment, criticality, operational status, management location, and last verification date. Specifically review unowned assets, legacy hostnames, forgotten test environments, and services created by other teams.

### Step 3: Enumerate Entry Points and Reachability

For each asset, identify interactive interfaces and sources able to reach them. Clearly classify Internet, corporate network, VPN, workload network, tenant, or partner access. Record authentication requirements, authorization mechanisms, and access restrictions. Do not infer that an endpoint does not exist simply because it does not appear in UI documentation.

### Step 4: Map Data Flows and Trust Boundaries

Trace data from origin to storage, processing, sharing, and deletion. For each arrow, record source, destination, protocol, data type, identity used, and applied controls. Mark where data crosses administrative domains, where privileges are elevated, or where sensitive data is decrypted.

### Step 5: Identify Notable Attack Paths

Connect entry points to services, identities, and data stores they can affect. Look for overly broad permission relationships, unauthenticated paths, unnecessary lateral connections, shared secrets, and external dependencies holding deployment permissions. Evaluate abuse scenarios involving legitimate accounts, not just exploitation from the Internet.

### Step 6: Verify and Maintain the Map

Reconcile the map against actual configurations and asset owners. Record timestamps, data sources, and confidence levels for each finding. Establish processes to update when architecture, deployments, DNS, IAM permissions, integrations, or dependencies change. An unverified legacy map can be dangerous because it creates false assumptions about scope.

### Example Minimal Inventory Table

| Field | Information to record |
|---|---|
| Asset ID and name | Stable identifier, service or resource name |
| Asset type | API, workload, database, identity, storage, pipeline, SaaS… |
| Owner | Responsible team or role |
| Environment | Production, staging, development, or other environment |
| Entry point | Hostname, endpoint, port, webhook, account, or trigger |
| Reachability | Internet, VPN, internal network, specific workload, partner |
| Data and permissions | Processed data, calling identity, and permission scope |
| Trust boundaries | Domains the asset communicates with or transfers data across |
| Controls | Authentication, authorization, network policy, encryption, logging… |
| Status | Active, pending retirement, retired; last verification date |

Abbreviated example records:

| Asset | Entry point and reachability | Permissions / data | Controls to verify |
|---|---|---|---|
| Customer API | api.example.test, HTTPS, Internet | Customer tokens; profile data | Token authentication, per-profile authorization, rate limit, audit log |
| File worker | Internal queue; only authorized workloads can publish | Reads temp files; writes object storage | Least-privilege service account, file type validation, resource limits |
| Deployment pipeline | Trigger from repository and release approval | Production deployment permissions | Branch protection, approval, short-lived secrets, runner controls |

The `.test` domain in the example is illustrative only, not a real system.

## 6. Risk Assessment and Prioritization

Not all points in the attack surface carry equal risk. Evaluate at least five factors:

1. **Weakness severity:** can the flaw expose data, modify data, hijack accounts, execute unauthorized actions, or cause disruption?
2. **Reachability:** can the weakness be reached from the Internet, from an internal network, from another tenant, or only from a highly restricted workload?
3. **Exploitability:** what special permissions or conditions are required, are protective controls active, and is there evidence of real-world exploitation?
4. **Privileges and blast radius:** if exploited, which data can the actor access, how high can they escalate, which services can they pivot to, or how many customers are affected?
5. **Business value and resilience:** is the asset critical to operations, data protection obligations, or service recovery capability?

The following directional formula can be used for discussion and ranking:

~~~text
Remediation Priority ≈ Exploitability × Exposure × Business Impact
~~~

This is a qualitative model to support decision-making, not an exact probability calculation. Security teams must document assumptions and evidence. CVSS scores or scanner severity labels are useful inputs, but do not replace verifying actual reachability, effective permissions, and impact in the specific architecture.

For example, a library with a high-severity alert used only inside an isolated build tool, excluded from production artifacts and unreachable from the running system, might be prioritized below a medium-severity authorization flaw on a public API handling customer profiles. If that library resides in a runner holding production release rights or can be triggered via a pipeline, the priority must be re-evaluated.

When organizing work, separate into three groups:

- **Remediate immediately:** actively exploited weaknesses, public assets with critical risk, leaked credentials, or direct paths to sensitive data/privileged accounts.
- **Schedule with a deadline:** verified weaknesses with constrained exploitation prerequisites, critical assets with compensating controls, or configurations requiring changes via release pipelines.
- **Monitor and reduce over time:** low-impact weaknesses, assets pending retirement, or issues needing additional evidence; these still require an owner and review date.

Every risk acceptance decision needs an accountable person, rationale, impact scope, compensating controls, and review deadline. "No alerts seen" is not evidence that an asset is secure.

## 7. Reducing the Attack Surface and Remediating Vulnerabilities

Reducing the attack surface means giving the system fewer unnecessary interaction points, limiting reachability, and shrinking privileges reachable by a compromised point. Remediating vulnerabilities means fixing or mitigating a specific weakness. The two activities complement each other.

### 7.1. Remove or Narrow Unnecessary Entry Points

- Retire unused services, endpoints, accounts, and environments; revoke related DNS, certificates, keys, and permissions per procedure.
- Move administrative interfaces to management networks or controlled access mechanisms; restrict access sources and require strong authentication.
- Disable ports, protocols, debug features, and legacy endpoints not needed for operations.
- Scope APIs by client, tenant, function, and intended use; retire end-of-life API versions on an announced schedule.
- Review outbound connections so workloads call only genuinely required services.

### 7.2. Strengthen Authentication and Authorization

- Enforce MFA for high-privilege accounts and sensitive access flows.
- Apply least privilege to users, service accounts, workload identities, and pipelines.
- Enforce server-side authorization per function and per object; do not rely solely on hidden UI buttons.
- Use appropriately time-bound credentials supporting revocation and rotation; avoid long-lived keys shared across multiple services.
- Review inherited roles, trust policies, cross-account permissions, and third-party application rights.

### 7.3. Protect Data and Processing Flows

- Validate data at trust boundaries; inspect schema, size, format, and usage context.
- Encrypt data in transit and at rest; manage keys separately from the protected data.
- Minimize data collection and retention; restrict read, export, sharing, and backup permissions.
- Avoid writing tokens, passwords, keys, or sensitive data into logs, error messages, and artifacts.
- Separate file upload zones, processing zones, and primary data stores; constrain permissions and resources at each step.

### 7.4. Harden Cloud, Networks, and Workloads

- Apply security groups, firewalls, and network policies permitting only necessary flows.
- Separate development, staging, and production environments; control access paths and identities across environments.
- Enable appropriate security configurations for storage, databases, containers, clusters, and management services.
- Update operating systems, runtimes, container images, and dependencies according to risk level.
- Restrict workload permissions and access to metadata or secrets; do not grant account-wide admin permissions to an ordinary business service.

### 7.5. Protect the Supply Chain and Release Processes

- Track direct and transitive dependencies; evaluate provenance, versions, licenses, and security advisories.
- Protect repositories, release branches, developer accounts, and CI/CD configurations.
- Restrict runner permissions, segregate runners by trust level, and prevent production secrets from appearing in jobs that do not need them.
- Verify artifacts and build provenance; require appropriate approvals before deploying sensitive changes.
- Maintain procedures to revoke tokens, keys, and artifacts when a supply chain incident is detected.

WAFs, API gateways, scanners, and intrusion detection systems can add protective layers, but do not replace fixing root causes, enforcing proper authorization, and reducing permissions. A front-end filter cannot guarantee all internal call paths are safe.

## 8. Scoped Testing of the Attack Surface

Testing should be grounded in the asset map and risk objectives. Before execution, document in writing the systems, hostnames, IPs, APIs, tenants, environments, timing, test types, rate limits, permitted data, and incident points of contact. Test only assets within approved scope.

Activities that can be coordinated include:

| Activity | Question to answer | Typically appropriate scope |
|---|---|---|
| Inventory and configuration review | Are any assets, ports, services, or permissions exposed unexpectedly? | DNS, cloud inventory, network policies, IAM, storage, and IaC configurations |
| SAST and code review | Does code contain input handling, authentication, authorization, or secret management bugs? | Repositories and code tied to sensitive flows |
| DAST / API testing | Does the running application return unsafe responses or miss authorization checks? | Designated endpoints and environments; appropriate test accounts |
| SCA and image inspection | Do dependencies or images contain known vulnerabilities? | Manifests, lockfiles, artifacts, and released container images |
| IaC and cloud posture checks | Do deployment configs unintentionally open permissions or create public resources? | In-scope IaC modules, cloud accounts, and projects |
| Penetration testing | Can weaknesses be combined into impactful attack paths? | Pre-approved scenarios, targets, and boundaries |
| Authorization and business logic testing | Can users or tenants act on data outside their permissions? | Defined test roles, tenants, and test objects |

Prioritize testing public entry points, sensitive data flows, administrative functions, privileged identities, broadly permissioned integrations, and connections between trust zones. For production, enforce rate limits, test accounts, rollback plans, and kill-switches if unexpected impact occurs.

Test results should link to asset ID, entry point, vulnerability, attack path, evidence, impact level, owner, remediation action, and retest verification status. A report containing only a CVE list without stating affected assets or reachability paths hinders prioritization.

## 9. Tracking Attack Surface Changes

Because the attack surface changes continuously, periodic inventorying must combine with event-driven change detection. Events worth tracking include:

- New hostnames, IPs, certificates, ports, or endpoints appearing.
- New APIs, API versions, webhooks, or integrations enabled.
- Cloud resources switching from private to public, or changes to security groups, routes, and storage policies.
- Roles, trust policies, service accounts, tokens, or application permissions expanded.
- Changes to dependencies, container images, build actions, runners, or pipelines.
- New data flows, new data types, or new vendors added.
- Unowned, un-updated, or long-idle assets.

Checks can be embedded into development and operations workflows:

1. When creating or modifying infrastructure, compare before-and-after configurations; require approval when opening public access or granting sensitive permissions.
2. In CI/CD, check dependencies, images, IaC, secrets, and release configurations against organizational policies.
3. Periodically reconcile DNS, cloud inventories, API gateways, IdPs, and asset catalogs to uncover drift.
4. Assign every finding an owner and remediation deadline; re-verify after changes deploy.
5. Update maps and test scenarios when architecture or data flows change.

Metrics that help track trends include:

- Percentage of assets with an owner and recent verification date.
- Number of new public entry points, approved versus unclassified.
- Number of accounts or workloads with permissions exceeding defined needs.
- Mean time from detection to closure or mitigation of high-priority vulnerabilities.
- Percentage of findings re-verified after remediation.
- Number of legacy, unowned, or unneeded assets remaining reachable.

Metrics require stable definitions and scope. For instance, a decrease in endpoint count does not necessarily mean reduced risk if remaining endpoints hold broader privileges or concentrate more data.

## 10. Synthesis Example: Customer Profile Management SaaS Application

Suppose a SaaS application has this architecture: users access the frontend via a CDN; the frontend calls an API gateway; the API uses an identity service; business services read and write to a database and object storage; a worker processes files from a queue; a CI/CD pipeline deploys the services; an external vendor receives payment events.

| Component | Interaction point | Critical asset or permission | What to verify |
|---|---|---|---|
| CDN and frontend | Public hostname, static content | User sessions and API call flows | TLS, security headers, private data caching, origin configuration |
| API gateway | HTTPS endpoints | Tokens, functions, and profile data | Authentication, tenant-scoped authorization, rate limits, and logs |
| Identity provider | Login, callbacks, account recovery | Identities and sessions | MFA, redirect URIs, token lifetimes, session revocation |
| Business service | Requests from gateway and internal workloads | Profile read/write permissions | Server-side authorization, tenant isolation, input validation |
| Database | Connections from authorized services | Profiles and transaction data | Network policies, per-service permissions, encryption, and backups |
| File worker and object storage | Queues, storage APIs | Customer files and service account permissions | File isolation, least privilege, retention limits, and content checks |
| CI/CD | Repository triggers, release approvals | Production deployment permissions and secrets | Branch protection, runners, short-lived secrets, provenance, and approvals |
| Payment vendor | Webhooks and integration APIs | Transaction events, integration credentials | Webhook signature verification, replay protection, token scope, and revocation procedures |

Paths to inspect include:

- Requests from the Internet pass through the CDN and API gateway to the business service; verify per-profile authorization to prevent cross-tenant access.
- Files are sent to the API, placed in a queue, and processed by the worker; restrict formats, resources, worker permissions, and where files can be written.
- Code changes pass through the repository and pipeline to production; protect change sources, runners, secrets, and deployment permissions.
- Webhooks from the vendor enter the system; verify origin, signature, timestamp, and event uniqueness before updating transaction status.

Suppose the review discovers that the worker has read permission across all object storage despite needing only write access to an isolated area. Narrowing this permission can significantly reduce blast radius if the worker is compromised. If concurrently the public API lacks tenant-scoped authorization checks, the API flaw must receive high priority because it has a direct path to customer data. Both findings must be addressed based on evidence and impact, not merely alert counts.

## 11. Common Mistakes

- **Inventorying only public assets:** overlooking identities, pipelines, internal services, SaaS, data export flows, and trust relationships.
- **Equating attack surface with a CVE list:** missing valid entry points, permission configurations, and multi-component attack paths.
- **Assuming internal networks are trustworthy:** failing to verify identity and permissions at each service, enabling lateral movement when one workload is compromised.
- **Testing only the UI:** missing legacy endpoints, APIs unlinked in the UI, and features callable via direct requests.
- **Relying solely on scanning tools:** scanners can miss business flows, tenant permissions, out-of-scope assets, or runtime-only configurations.
- **Failing to assign owners:** findings persist without accountable people or remediation deadlines.
- **Failing to update after deployments:** maps quickly go stale when adding cloud resources, endpoints, permissions, or integrations.
- **Using a single control for every boundary:** gateways or WAFs do not replace backend authorization checks, workload controls, and data protection.

## 12. Review Checklist

- [ ] System scope, environments, tenants, and owners have been defined.
- [ ] Application, API, cloud, network, identity, data, and supply chain assets have been inventoried.
- [ ] Each critical asset has clear entry points, reachability, and operational status.
- [ ] Sensitive data flows and trust boundaries have been documented.
- [ ] Accounts, service accounts, tokens, and associated permissions have been reviewed.
- [ ] Notable attack paths have been analyzed by privileges and impact.
- [ ] Vulnerabilities are prioritized by exploitability, exposure, and business impact.
- [ ] Unnecessary entry points and permissions have been narrowed or scheduled for remediation.
- [ ] Scope, boundaries, and evidence of testing activities have been recorded.
- [ ] Changes to DNS, APIs, cloud, IAM, dependencies, and pipelines have tracking mechanisms.
- [ ] Findings have owners, deadlines, remediation status, and retest verification results.

## Conclusion

The attack surface describes where a system can be interacted with; vulnerabilities describe weaknesses that can be exploited in a component or process. Effective security assessment connects these two perspectives with exposure, trust boundaries, identities, data flows, and attack paths. When the asset map is maintained alongside risk prioritization, scoped testing, and change tracking, teams can focus hardening on points most likely to cause major impact.
