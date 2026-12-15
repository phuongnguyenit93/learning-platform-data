# Points Where Data Can Be Accessed

In an application, data can exit through many places: web screens, APIs, downloadable files, database queries, shared URLs, backups, logs, administrative tools, or third-party services. Each such place can become a point that users, other systems, or attackers use to read, copy, modify, or expose data.

To protect an application, all those interaction points must be viewed as part of the **attack surface**. The attack surface is not only open network ports. It includes assets, interfaces, identities, access permissions, data flows, cloud configurations, networks, deployment pipelines, and components in the software supply chain. An access point may be intentionally designed, such as a customer-facing API; or it may appear unintentionally, such as a public storage bucket, a still-active test endpoint, or an overly privileged service account.

This lesson guides you through identifying where data can be accessed, mapping entry points and paths to data, evaluating trust boundaries, and prioritizing mitigations by risk level.

## Learning Objectives

After this lesson, you will be able to:

- Explain the relationships between assets, attack surface, entry points, data access points, trust boundaries, and attack paths.
- Catalog assets and interfaces that can read, write, export, or transmit data.
- Trace a data flow from its entry point to storage locations and generated copies.
- Uncover hidden access points in cloud, identity, network, administrative systems, and the supply chain.
- Estimate remediation priority based on exploitability, data sensitivity, and business impact.
- Propose measures to shrink the attack surface and methods to verify their effectiveness.

## 1. Concepts to Distinguish

An **asset** is a valuable component needing protection: customer data, credentials, applications, APIs, servers, cloud accounts, encryption keys, deployment pipelines, or vendor services.

The **attack surface** is the set of points, features, configurations, and relationships through which an actor can interact with a system or affect assets. This surface changes when endpoints are added, new permissions granted, network connections opened, vendors integrated, or deployment methods altered.

An **entry point** is where an actor starts interacting with the system. Examples: login page, API gateway, VPN gateway, webhook, SSH, admin interface, cloud service endpoint, or CI/CD runner.

A **data access point** is where data is read, written, queried, downloaded, exported, synchronized, or forwarded. Examples: an API returning user profiles, a CSV export feature, a file download URL, a reporting query, backups, logs containing sensitive data, or object storage read permissions.

A **trust boundary** is where data or requests cross from a zone with one trust level to a zone with another trust level. Examples: from the Internet into the application network, from frontend to backend, from one tenant to another, from a user account to a service account, or from an internal system to a vendor.

An **attack path** is a sequence of steps an actor can combine to reach a goal. A single endpoint may carry low risk, but when combined with weak authentication, overly broad permissions, and a public storage repository, it can form a path to critical data.

These concepts are related but not synonymous. An entry point might not return data directly yet allow taking control of a service. A data access point might sit behind multiple authentication layers and not be exposed to the Internet. An asset can have multiple access points, and a single access point can lead to multiple assets.

## 2. Viewing the Attack Surface Across Layers

When inventorying, consider at least the following layers. Scanning only servers and network ports will miss many critical access paths.

| Layer | Examples of entry points or data access points | Questions to ask |
|---|---|---|
| Applications and interfaces | Web, mobile, admin pages, search, file upload, report export | Who can use the feature? Is returned data properly scoped to the user? |
| APIs and integrations | REST, GraphQL, gRPC, webhooks, OAuth callbacks, partner APIs | Which endpoints are public? Are permissions checked per object and per field? |
| Identity and sessions | Login, SSO, tokens, refresh tokens, API keys, service accounts | Which identities can access? Where are permissions granted and when do they expire? |
| Infrastructure and network | Load balancers, VPN, bastion, SSH, admin ports, service mesh | Which components can connect to which components? Are there unintended direct access paths? |
| Cloud and storage | Object storage, databases, snapshots, backups, secret manager, metadata service | Which resources are reachable publicly or via federated roles? |
| Development and deployment | Git repositories, package registries, CI/CD, build runners, artifacts, container images | Who can modify code or artifacts running in production? Where do secrets pass through? |
| Operations and third parties | Logs, APM, support systems, data warehouses, SaaS, vendors | What data is copied here? Who externally can read or export data? |

An often-overlooked area is **internal access paths**. Endpoints intended solely for private networks can still be exploited if an internal server, account, or workload is compromised. Thus, "not public on the Internet" does not mean "outside the attack surface."

## 3. Starting with Scope and Asset Inventory

Before searching for access points, define the system under examination and the protection objectives.

The scope should clearly state:

- Applications, environments, and versions under review: production, staging, development, or sandbox.
- Relevant tenants, cloud regions, cloud accounts, network clusters, and DNS domains.
- Types of data to protect: personal data, account records, payment data, trade secrets, operational logs, or credentials.
- Dependent systems: identity providers, payment gateways, email services, source repositories, analytics systems, and support platforms.
- What is out of scope and the rationale for exclusion.

Next, build an asset catalog. Each asset should have a stable identifier, owner, environment, location, criticality, data types, and primary dependencies. Use multiple sources to cross-reference, such as infrastructure-as-code configurations, cloud resource lists, DNS, API gateways, CMDBs, repositories, pipelines, and architecture documentation. No single inventory source should be treated as complete.

For example, a "customer reporting" service may consist of a frontend, API, processing queue, database, object storage, worker, service account, internal dashboard, and data copies in a data warehouse. Recording only the application name will miss the underlying assets and access paths.

A useful asset record may include:

| Field | Information to record |
|---|---|
| Asset ID | Unique identifier for referencing in diagrams and findings |
| Name and type | API, database, bucket, workload, account, repository... |
| Owner | Team responsible for operations and risk remediation |
| Environment and location | Production/staging; corresponding account, region, or cluster |
| Data | Types of data stored, processed, or transmitted through the asset |
| Criticality | Impact if the asset is exposed, modified, or disrupted |
| Relationships | Calling systems, dependencies, and recipients of copies |
| Access points | Endpoints, protocols, roles, admin ports, or data export paths |
| Evidence | Configuration source, inspection date, and verifier |

## 4. Identifying Where Data Can Be Accessed

For each asset, find every way data can be read or moved. Do not only ask "which endpoints return data?"; also ask "who can call the endpoint?", "with what permissions is the data fetched?", and "after retrieval, where can the data go?".

### 4.1. Applications and APIs

Inventory data read and export operations, not just URLs. For example:

- Viewing profiles, transaction history, member lists, or configuration details.
- Searching, filtering, paginating, and downloading results.
- Exporting CSVs, PDFs, reports, or data copies.
- Previewing files, generating share links, or obtaining file download URLs.
- Admin APIs, internal endpoints, GraphQL queries, and subscriptions.
- Webhooks or callbacks capable of sending data to another destination.

For each operation, record the method, endpoint, accepted identity types, returned data, object scope, access limits, and logging mechanism. Check permissions at the object and attribute levels. Successful user login does not mean the user is allowed to read every record or every field.

For instance, an API has an endpoint to look up orders by ID. If the backend only verifies that the caller is logged in without checking whether the order belongs to the caller's tenant, a user can swap order IDs and read someone else's data. This is an object-level access control flaw, commonly called BOLA/IDOR.

### 4.2. Identities and Permissions

A data access point is often determined more by identity than by network location. Inventory:

- User accounts, groups, roles, and administrative privileges.
- Service accounts, workload identities, managed identities, and federated roles.
- API keys, access tokens, refresh tokens, certificates, and SSH keys.
- Impersonation or role-switching rights, cross-account access rights, and emergency support access.
- How credentials are issued, renewed, revoked, and rotated.

For each identity, determine accessible resources, allowed operations, access conditions, and lifetimes. Look for broad read permissions like "read all buckets," permissions to list all databases, rights to impersonate admin roles, or credentials lacking a clear owner.

### 4.3. Cloud, Storage, and Data Copies

Data frequently appears in many places beyond the primary database:

- Buckets or containers holding uploaded files, exports, reports, and logs.
- Snapshots, backups, regional replicas, recovery copies, and VM images.
- Data lakes, data warehouses, caches, search indices, and queues.
- Secret managers, certificate stores, and key management services.
- Temporary files, container-mounted volumes, and shared directories.

Verify access policies at both layers: resource permissions and permissions of the identity calling the resource. Inspect public access settings, ACLs, bucket policies, network policies, encryption, retention periods, and signed URL generation mechanisms. Signed URLs can grant access for a window of time; constrain their lifetime, target object, allowed operations, and distribution.

### 4.4. Operations, Logs, and Support Tools

Logs, traces, crash dumps, support tickets, session recordings, and dashboards can contain data that the primary application protected. Examples: tokens in URLs, emails, phone numbers, request payloads, customer details, or SQL queries.

Check who has permission to view, search, export, and share this data. Determine retention periods, sensitive data masking, and where data is forwarded. An observability tool accessed by many internal users or vendors remains a data access point that requires management.

### 4.5. Supply Chain and Deployment Pipelines

An actor can reach data by altering software or the runtime environment rather than calling data APIs directly. Therefore, examine:

- Repository write rights, branch protection, and change approval workflows.
- Rights to publish packages, container images, and artifacts.
- CI/CD runners, secrets used by pipelines, and deployment permissions.
- Dependencies, plugins, actions, base images, and code download sources.
- Access permissions of maintenance vendors or support teams.

If a pipeline can deploy code to production and the workload has permission to read the database, pipeline write rights can become an indirect path to data. Include this relationship in attack path diagrams.

## 5. Tracing Data Flows and Trust Boundaries

An endpoint catalog shows where data can be obtained. A data flow diagram shows how data arrives there, which components it traverses, and where it is copied.

For each flow, record:

1. **Source:** the user, system, device, or vendor sending data.
2. **Entry point:** the receiving interface, API, webhook, network port, or queue.
3. **Processing:** authentication, authorization, normalization, transformation, filtering, and business logic.
4. **Destination:** database, object storage, cache, search index, data warehouse, or external service.
5. **Execution identity:** which user, service account, or workload identity performs the operation.
6. **Copies and outputs:** logs, exports, backups, notifications, reports, or data sent to partners.
7. **Trust boundaries:** where data changes management domains, network domains, tenants, or ownership.

Diagrams must illustrate data direction and control points. A diagram showing only service boxes without arrows, identities, and trust boundaries is difficult to use for risk assessment.

The example below illustrates a common flow. This is a conceptual model; actual architectures must be verified against the system under examination.

~~~mermaid
flowchart LR
    U["User"] -->|HTTPS, login session| W["Web frontend"]
    W -->|Access token, HTTPS| A["API gateway"]
    A -->|Authenticated identity| S["Business service"]
    S -->|Tenant-scoped query| D[("Database")]
    S -->|Generate time-limited download URL| O[("Object storage")]
    S -->|Filtered events| Q["Queue"]
    Q --> P["Processing worker"]
    P --> R[("Data warehouse")]
    S --> L["Logs and observability system"]
    CI["CI/CD and artifacts"] -->|Deploy| S
    I["Identity provider"] -->|Token or login confirmation| A
~~~

In the diagram, ask for every arrow: who initiates it, which protocol is used, which identity is used, what data passes through, is it encrypted, where are permissions checked, and is activity logged?

Pay particular attention to boundaries:

- Internet to public or private cloud zones.
- Untrusted frontends or devices to backend.
- One tenant to another tenant.
- End users to support or administrative roles.
- Application workloads to databases, storage, or secret managers.
- Staging environments to production.
- Internal systems to SaaS or external vendors.

Trust boundaries do not necessarily align with network boundaries. Two services in the same VPC can still have different privilege and trust levels. Conversely, two components in different cloud accounts can share a federated identity and thus form a common access path.

## 6. Chaining Points into Attack Paths

Once you have an asset catalog, entry points, and data flows, examine sequences of steps that could lead to critical assets. Start from a reachable point and trace the relationships:

- What actions does the entry point allow the actor to perform?
- Which identity does that action create or use?
- Which services or resources can that identity call or read?
- Which boundaries does the data cross?
- Are there controls preventing cross-tenant access, privilege escalation, or data export?
- If a component is compromised, how can subsequent components be affected?

Example of a data access path to verify:

1. A user logs into the application with a valid account.
2. The API accepts a record ID sent by the client.
3. The backend validates the session but does not check whether the record belongs to the caller's tenant.
4. The API returns sensitive record data.
5. The full request and response contents are written verbatim into the logging system.
6. Operations teams and observability vendors can search or export logs.

In this example, at least two points need remediation: object-level authorization at the API and limiting sensitive data in logs. If you only fix the endpoint while ignoring logs, copied data can still continue to be accessed.

Another example starts in the supply chain: an account with pipeline edit rights can alter a deployment step; the pipeline uses credentials with storage read rights; the deployed workload can access data in the bucket. The attack path must therefore show the repository, pipeline, credentials, workload, and storage rather than recording only the bucket as an asset.

## 7. Risk Prioritization and Selecting Mitigations

Not all access points carry the same level of risk. Prioritize based on reachability, control weakness, data value, and impact if exploited.

An internal 1-to-5 scale can be used for each factor:

- **Exposure:** public Internet, partner, internal network, or only controlled workloads.
- **Data sensitivity:** public data, internal data, confidential data, or specially regulated data.
- **Reachable privileges:** reading a single record, bulk reading, writing/modifying data, or administrative privileges.
- **Exploitability:** missing controls, misconfigurations, weak authentication, long-lived credentials, or easily combined paths.
- **Impact scope:** one user, one tenant, multiple tenants, or the entire system.
- **Detectability:** whether useful logs, alerts, and traceability exist.

A simple screening method is multiplying exposure, data sensitivity, and impact scope, then using exploitability and detectability to adjust remediation order. This is an internal prioritization tool, not a mathematical probability or universal risk score. Document scoring criteria and rationale so teams can compare consistently.

| Scenario | Suggested priority | Rationale |
|---|---|---|
| Bucket containing customer data allows public access | Critical | Sensitive data can be read directly from outside |
| API returns data by ID without ownership verification | High | Valid users can read data outside their scope |
| Internal dashboard contains logs with active valid tokens | High | Logs can become a source of credentials for further access |
| Staging endpoint without real data, isolated with no permissions to production | Medium or lower | Lower impact scope, though isolation still needs verification |
| Read-only public documentation containing no sensitive data | Low | Limited security impact if intentional |

After prioritizing, select measures based on root cause:

**Shrink the surface:** remove unneeded endpoints, accounts, network ports, buckets, export features, or integrations; turn off sample services and legacy environments; restrict network sources; close default access.

**Strengthen authentication and authorization:** apply strong authentication for sensitive operations; use least privilege; enforce authorization per object, tenant, and data field; restrict service account permissions; prefer short-lived, revocable credentials.

**Protect data:** classify data; encrypt in transit and at rest; restrict shared URLs; mask data in logs; minimize copies; enforce retention limits; control exports and bulk downloads.

**Harden cloud and networks:** use deny-by-default policies; segment networks; restrict control plane access; review public access and cross-account roles; protect metadata services; manage secrets centrally.

**Protect the supply chain:** restrict repository and pipeline write rights; require reviews for sensitive changes; control artifact sources; scan dependencies and images; separate build permissions from deploy permissions; avoid putting long-lived secrets in logs or source code.

**Increase detectability:** log access to sensitive data, permission changes, creation of shared URLs, large exports, and anomalous access; centralize logs with access control; set behavioral alerts; verify traceability from events to identities and assets.

## 8. Practical Example: Reviewing a Report Download Feature

Suppose an application has a feature to download transaction reports as CSV. Rather than checking only the download URL, trace the entire process:

| Step | Component | What to verify |
|---|---|---|
| 1 | User and login session | Authenticated identity, active session, and correct tenant |
| 2 | Report request API | Check permission to generate reports and data scope |
| 3 | Reporting service | Query restricts tenant, time range, and record count |
| 4 | Queue and worker | Worker identity has least privilege; messages contain no unnecessary secrets |
| 5 | Object storage | Files stored privately with retention limits and restricted read permissions |
| 6 | Download URL | Issued only to the rightful recipient, exact file, short lifetime, and read-only action |
| 7 | Logs and audit | Do not log CSV content or tokens; creator and downloader are traceable |
| 8 | Cleanup | Temporary files and copies deleted per policy |

Scenarios for testing within approved scope:

- User A attempts to request a report belonging to tenant B.
- A user without export permission attempts to call the API directly instead of using the UI.
- Whether an expired or revoked download URL remains usable.
- Whether a user can re-download someone else's report by changing the file identifier.
- Whether the report includes data fields beyond business necessity.
- Whether logs, traces, and support systems store report content or tokens.
- Whether the worker can read buckets or databases outside report processing scope.

Only execute testing in authorized environments and on authorized data. Use test accounts and test data to verify permissions, record minimal evidence, and avoid exporting real data unnecessarily.

## 9. Sample Data Access Point Registry

The following table can be used to track access points. Each row should represent a specific operation or access path; avoid lumping an entire API or entire bucket into a single row if they have different permissions.

| Field | Example content |
|---|---|
| Access point ID | AP-REPORT-01 |
| Target asset | Reporting service and reports bucket |
| Entry point | Report generation API |
| Operation | Read transactions within tenant scope and generate CSV |
| Actor | Logged-in user |
| Execution identity | User; worker uses workload identity |
| Data | Transaction ID, timestamp, amount |
| Trust boundaries | Client → API; worker → object storage |
| Current controls | Authentication, tenant check, time-limited signed URL, audit log |
| Exposure | Public API; private bucket |
| Owner | Application team |
| Evidence and review date | Authorization tests, storage policy, audit logs; verification date |
| Risk and actions | Example: cap record count, shorten URL lifetime |

An illustrative record in YAML format:

~~~yaml
access_point_id: AP-REPORT-01
asset: customer-report-service
entry_point:
  type: https_api
  operation: create_report
actor:
  type: authenticated_user
data:
  classification: confidential
  categories:
    - transaction_id
    - transaction_timestamp
    - amount
destination:
  type: private_object_storage
identity:
  request_identity: end_user
  processing_identity: workload_identity
trust_boundaries:
  - client_to_api
  - worker_to_object_storage
controls:
  - tenant_authorization
  - private_storage
  - short_lived_download_url
  - audit_event
owner: application-team
review:
  status: needs_verification
  evidence: []
~~~

Values in the example illustrate structure only. When used in real projects, replace with verified asset names, identities, owners, and evidence.

## 10. Maintaining the Attack Surface Map

The attack surface changes continuously. A one-time inventory reflects only the state at the time it was performed. Update when:

- Adding or removing endpoints, features, domains, network ports, or integrations.
- Creating new cloud accounts, roles, service accounts, buckets, databases, or workloads.
- Modifying permissions, access policies, public access settings, or authentication mechanisms.
- Adding dependencies, packages, images, pipelines, runners, or vendors.
- Moving data, creating copies, or changing log or backup storage locations.
- Changing tenants, data models, or boundaries between environments.

Combine automated inventorying with owner verification. Tools can discover cloud resources, DNS, endpoints, dependencies, and permissions; operations teams must confirm purpose, data, business flows, and necessity. Each finding should have a source, timestamp, responsible person, and remediation status.

Metrics that can be tracked include:

- Percentage of critical assets with owners and data classification.
- Percentage of data access points with verified authorization controls.
- Number of public endpoints, accounts, and resources lacking business justification.
- Number of identities with overly broad permissions or credentials of unclear ownership.
- Remediation time for high-priority findings.
- Percentage of infrastructure and pipeline changes reflected in the map.
- Percentage of sensitive data flows with audit logs and appropriate retention limits.

Metrics must connect to action. For example, a drop in public endpoints does not by itself prove the system is safer if remaining endpoints still return data beyond authorized scope. Measure both control coverage and authorization test results.

## 11. Common Mistakes

**Scanning only network ports.** This misses APIs, export features, cloud permissions, federated identities, logs, and pipelines. Combine infrastructure inventorying with data flow and permission analysis.

**Looking only at public access paths.** Internal accounts, workloads, and vendors can also read data. Examine internal and inter-system access paths as well.

**Treating successful login as sufficient.** Authentication establishes identity; authorization determines what that identity may do on which resources. Check permissions per object and per operation.

**Ignoring data copies.** Exports, backups, caches, logs, and data warehouses may have weaker policies than primary storage. Trace data to every destination and copy.

**Failing to record execution identities.** A user's request may be processed by a worker using a service account with broad permissions. Distinguish the initiator, execution identity, and resource-owning identity.

**Treating architecture diagrams as configuration evidence.** Diagrams show intended design; policies, running configurations, and tests show actual state. Record sources and verification dates.

**Failing to update after changes.** A new endpoint or new permission can create an unreviewed data access path. Integrate attack surface checks into design, review, and deployment processes.

## 12. Applicable Review Process

A basic review cycle can follow this sequence:

1. Finalize systems, environments, data, and inspection scope.
2. Gather the asset catalog from cloud, DNS, repositories, deployment configurations, and system owners.
3. Enumerate entry points and operations capable of reading, writing, exporting, or transferring data.
4. Associate each point with actors, identities, permissions, protocols, target assets, and relevant data.
5. Diagram data flows and mark trust boundaries, copies, and third-party systems.
6. Chain points into attack paths that could lead to critical data or privileges.
7. Verify controls via configurations and testing within approved scope.
8. Prioritize, assign owners, set deadlines, and define remediation measures.
9. Retest after fixes and integrate map updates into change processes.

Minimum outputs of a review cycle should include an asset catalog, a list of data access points, flow and trust boundary diagrams, notable attack paths, an owned risk register, and verification evidence. These outputs help development, security, infrastructure, and operations teams share a unified model.

## Conclusion

To reduce the attack surface, you must first know from where data and permissions can be accessed. Inventory assets, find every entry point and data read/write/export point, trace flows across trust boundaries, and chain them into plausible attack paths. When the map is updated alongside changes in applications, cloud, identities, networks, and the supply chain, organizations can prioritize hardening in the right places, test within clear scope, and detect new access paths early.
