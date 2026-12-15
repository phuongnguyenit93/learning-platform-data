# Cloud Project: Inventorying and Protecting Cloud Resource Boundaries

A cloud project is a logical unit used to organize resources, access permissions, APIs, configurations, and costs in a cloud environment. In Google Cloud, a project is a concrete object under an organization or folder; services such as Compute Engine, Cloud Storage, BigQuery, and Cloud Run are typically created and managed within a project scope. Other platforms have comparable concepts that are not identical: AWS uses accounts as a primary administrative boundary and can organize workloads using OUs/VPCs; Azure uses subscriptions, management groups, and resource groups. When designing an attack surface model, understand the model of the specific provider in use rather than treating these units as interchangeable.

A project is an important part of the **cloud attack surface** because it aggregates many assets accessible via the control plane and data plane. A project can contain virtual machines, containers, serverless services, databases, storage buckets, service accounts, networks, firewall rules, APIs, secrets, encryption keys, log sinks, and IAM configurations. An overly broad IAM permission or a public resource can create an entry path from the Internet to data or workloads. A compromised service identity can also move laterally to other resources if cross-project permissions are not constrained.

Within the `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE` module, a cloud project must be treated as an inventory and governance unit with a clear owner, purpose, environment, trust boundary, and lifecycle. The goal is to know which projects exist, what assets they hold, who has permissions, which services are enabled, which network paths are open, what data is stored, and how projects connect to one another to prioritize hardening by risk.

## 1. What is a cloud project?

A cloud project is typically a logical management zone for grouping resources serving an application, product, team, or environment. In Google Cloud, each project has a unique project ID, project number, and display name. Resources created in a project can inherit part of their policies from an organization or folder above, while also having dedicated policies at the project and resource levels.

Projects commonly help organize:

- **Resource management:** grouping compute, storage, database, network, serverless, and platform services by purpose.
- **Identity and permission management:** assigning IAM roles to users, groups, service accounts, or other principals at project and resource scopes.
- **API/service management:** enabling or disabling APIs required for workloads.
- **Cost and quota tracking:** linking billing, quotas, budgets, and classification labels.
- **Environment separation:** separating development, staging, production, or data residency zones as needed.
- **Audit control:** aggregating administrative, data access, and resource activity logs.

A project is not automatically a completely independent sandbox. It can still share an organization, billing account, identity provider, network, DNS, key management, CI/CD, log sinks, or platform services with other projects. Someone with permissions at the organization/folder level can affect multiple projects. A service account in project A can be granted permissions on resources in project B. Therefore, both internal project boundaries and external project links must be evaluated.

## 2. Projects in the cloud hierarchy

In Google Cloud, a common organizational model looks like:

```mermaid
flowchart TD
    Org["Organization"] --> FolderA["Folder: Business unit / domain"]
    Org --> FolderB["Folder: Shared services"]
    FolderA --> Prod["Project: production"]
    FolderA --> Stage["Project: staging"]
    FolderA --> Dev["Project: development"]
    FolderB --> Network["Project: network hub"]
    FolderB --> Security["Project: security and logging"]
    Prod --> Resources1["Compute / Storage / Database / IAM"]
    Stage --> Resources2["Test workloads and data"]
    Dev --> Resources3["Developer workloads"]
```

Policies can be inherited from the organization down to folders, projects, and certain policy-supporting resources. A permission or policy at a higher level can affect multiple child projects. Conversely, resource-level policies may supplement or restrict behavior depending on the provider's mechanisms.

### 2.1. Equivalent units on other platforms

| Provider | Common management units | Key points when designing boundaries |
|---|---|---|
| Google Cloud | Organization → Folder → Project → Resource | Project is the common unit for organization, IAM, API enablement, and billing; policies can inherit from higher levels |
| AWS | Organization → OU → Account → Resource | Account is a strong administrative boundary; IAM, SCPs, VPCs, and resource policies each play distinct roles |
| Microsoft Azure | Management group → Subscription → Resource group → Resource | Subscription is a key governance/billing scope; resource groups primarily group resources by lifecycle |

Do not directly equate a Google Cloud project to an Azure resource group or an AWS VPC. Compare by objective: IAM scope, billing, quotas, networking, policy inheritance, auditing, and blast radius.

### 2.2. Inheritance boundaries and higher-level permissions

When a user is assigned a role at the organization or folder level, permissions can inherit down to projects beneath that level. This is convenient for centralized administration but can make permissions broader than intended. A high-level administrative role can allow modifying IAM, networks, or resources across multiple environments.

When reviewing, examine:

- Which principals have permissions at the organization, folder, and project levels?
- Are roles assigned directly or inherited?
- Are there nested groups or service identities granted permissions via groups?
- Which policies can override, supplement, or constrain lower-level policies?
- Are any production projects located inside folders with overly broad access?
- Are changes at higher levels audited and reviewed before application?

Do not inspect only an individual project's IAM policy. Reading only project-level policies misses inherited permissions from organizations/folders or permissions arriving via groups and identity federation.

## 3. A project is not the sole isolation boundary

Separating workloads into dedicated projects helps limit permissions, costs, and administrative scope, but does not automatically guarantee network or data isolation. Projects can link via shared VPCs, VPC peering, private service connections, service account impersonation, bucket policies, KMS keys, DNS, CI/CD, or service perimeters.

One project can be affected by another via the following paths:

- A service account from project A is granted roles on project B.
- Project A has permission to impersonate a privileged service account in project B.
- Workloads in two projects share a network or subnet.
- A bucket/database in project B permits access by a principal from project A.
- A KMS key in project A encrypts project B's data and the key policy is overly broad.
- A deployment pipeline has permissions across multiple projects and pipeline credentials leak.
- A log sink or dataset export transfers sensitive data to a project with broad access.
- Shared DNS, proxies, or egress gateways allow workloads to reach unintended services.

Therefore, model each project as a node in an asset and trust-relationship graph. Edges connecting projects may be IAM bindings, network routes, shared services, data access, key usage, or deployment authority.

## 4. Inventorying assets in a cloud project

The inventory should reflect running resources, stored resources, control plane configurations, and external links. Inventorying only VMs or containers misses numerous entry points such as API gateways, public buckets, service account keys, snapshots, secrets, or database endpoints.

### 4.1. Asset categories to discover

| Category | Example assets | Security questions |
|---|---|---|
| Compute | VMs, instance groups, container clusters, serverless, functions, batch jobs | Does it have a public IP? Which image? Which service identity? How are metadata endpoints and startup scripts configured? |
| Network | VPC, subnets, routes, firewalls/security groups, load balancers, NAT, peering | Who can connect? Where does egress go? Are there proxy or firewall bypass paths? |
| Storage | Object buckets, file shares, disks, snapshots, backups | Public access? Encryption? Retention? Cross-project permissions? |
| Database/data | SQL/NoSQL, warehouses, caches, queues, streams | Public endpoint? IAM/database auth? Data classification? Backups and exports? |
| Identity | Users, groups, service accounts, role bindings, workload identity | Owner? Least privilege? Static keys? Impersonation? |
| API/platform | API enablement, gateways, managed services, endpoints | Which APIs are unnecessary? Auth, quotas, endpoint exposure, and service agents? |
| Secret/key | Secret managers, KMS keys, certificates, signing keys | Who reads/decrypts? Rotation? Are key admins separated from data admins? |
| Logging/security | Audit logs, log sinks, alerts, security findings, posture policies | Are logs complete? Who can modify/delete? Are they sent to another project? |
| Deployment | IaC state, CI/CD runners, artifact registries, images, release identities | Which projects does the pipeline have permissions on? Do artifacts have provenance? |
| Governance | Billing, quotas, labels, budgets, organization policies | Owner? Environment? Limits? Is a policy baseline enforced? |

### 4.2. Project-level inventory fields

| Field | Content to record |
|---|---|
| Project ID/number | Unique identifier of the project |
| Display name | Human-readable name; do not use in place of ID |
| Organization/folder | Position in the hierarchy |
| Business owner | Business unit responsible |
| Technical owner | Operating team and technical lead |
| Environment | Development, test, staging, production, or sandbox |
| Purpose/data classification | Purpose, data types, and sensitivity level |
| Billing/quota | Billing account, budget, quotas, and alerts |
| Region/residency | Regions, zones, and data residency requirements |
| Enabled APIs | Enabled services/APIs and rationale |
| IAM summary | Principals, roles, inheritance sources, and special privileges |
| Network exposure | Public IPs, listeners, firewalls, peering, egress, and shared networks |
| Data assets | Buckets, databases, disks, snapshots, backups, and owners |
| Workload identity | Service accounts, federation, keys, and workload mapping |
| Secrets/keys | Secret manager and KMS references, owners, rotation |
| Logging | Audit, sinks, retention, alerts, and log admin permissions |
| External links | Other projects, SaaS, partners, CI/CD, and shared services |
| Lifecycle | Created, active, suspended, pending deletion, or archived |
| Evidence/review | Data sources, verification date, findings, and remediation |

Do not store secret values, private keys, tokens, or sensitive data contents in the inventory. Use resource IDs, policy-compliant principal emails/IDs, key versions, secret references, and links to authoritative management systems.

## 5. Project creation and lifecycle management

A new project represents a change in the attack surface. If users can create projects independently without owners, billing, logging, or baseline policies, unmonitored resources (shadow cloud) can emerge. Experimental projects can also end up holding real data, public endpoints, or over-privileged service accounts.

### 5.1. Controlled project creation process

Before creation, define:

- Business purpose and expected workloads.
- Business owner, technical owner, and on-call operations team.
- Environment and data sensitivity level.
- Appropriate organization/folder or account/subscription.
- Billing, budget, quotas, and cost alerts.
- Regions and data residency requirements.
- Baseline IAM, network, logging, encryption, and policies.
- Permitted APIs/services to enable.
- Projects/shared services requiring linkage.
- Lifespan or project closure criteria.

Create projects via reviewed IaC processes or workflows so baselines apply consistently. If a project is created via the console, an automated post-creation check must supplement missing labels, logging, owners, and policies.

### 5.2. Naming and labels

Project names and labels aid search, classification, and automation. Conventions such as `product-env-region-purpose` may be used, but never include secrets or personal data in names.

Useful labels may include:

- `owner` or `team`.
- `environment`.
- `application` or `service`.
- `cost-center`.
- `data-classification`.
- `managed-by` (e.g., Terraform or platform team).
- `expiry-date` or `review-date` for time-limited sandboxes.

Labels are not an authorization mechanism. Do not rely on user-modifiable labels as sole evidence to decide access rights or data partitioning. Protect permissions to modify labels and verify metadata at trusted sources.

### 5.3. Closing projects and handling remaining resources

When a workload ends, do not simply delete the project immediately. Before closing:

1. Confirm owner and closure approval.
2. Identify data, backups, snapshots, keys, logs, and retention requirements to preserve.
3. Revoke service accounts, API keys, federation trusts, and cross-project permissions.
4. Remove unneeded public endpoints, DNS, routes, and peering.
5. Migrate authorized-for-retention data to a destination with an owner.
6. Check pipelines, scheduled jobs, and external integrations still referencing the project.
7. Disable unnecessary APIs and services, then suspend/delete per provider procedures.
8. Update the inventory, billing, and project closure evidence.

Deleted or suspended projects may have recovery windows and billing behaviors that vary by provider. Monitor actual state and do not assume all associated resources are deleted immediately.

## 6. Project-level IAM

IAM determines which user or workload can perform actions on resources. Projects are a common scope for assigning roles, though permissions can come from organizations/folders, groups, service accounts, resource policies, or federation.

### 6.1. Distinguishing principals, roles, and resources

- **Principal:** user, group, service account, workload identity, external identity, or service agent.
- **Role:** a collection of permitted permissions.
- **Resource:** a project or specific resource to which a policy applies.
- **Binding/policy:** links a principal to a role at a given scope.

A project-wide binding can grant permissions across many child resources. Prefer resource-level roles when a workload only needs access to a specific bucket, secret, or database. However, inspect both inherited policies and individual resource policies.

### 6.2. Least privilege and overly broad roles

Avoid assigning broad administrative roles such as Owner/Editor or equivalents to users, CI runners, or workloads that only need specific operations. Create custom roles or use narrow predefined roles by function, if supported by the platform and backed by a review process.

Principles:

- Grant permissions to groups rather than directly to many individual users if appropriate for the operating model.
- Separate administrative privileges for IAM, networking, data, billing, and auditing.
- Separate application deployment privileges from organization administration privileges.
- Avoid using personal human principals for automated workloads.
- Review wildcard principals, domain-wide grants, and bindings for `allUsers`/`allAuthenticatedUsers` or equivalents.
- Use IAM conditions when needing to restrict resources, time, or context; test actual policy evaluation.
- Revoke permissions of personnel, vendors, and pipelines when assignments end.

### 6.3. Service accounts and workload identity

A service account is an identity for an application or workload. A service account can be granted permissions in the current project or another project. If a workload is compromised, an attacker can use the service account's permissions to read data, create resources, or move laterally.

Recommendations:

- Create separate service accounts per workload or privilege boundary.
- Grant only the permissions needed for that function.
- Use workload identity/federation or short-lived credential issuance mechanisms instead of static keys whenever possible.
- Restrict who can impersonate or mint tokens for a service account.
- Do not grant broad key-creation or IAM management permissions to the workload itself.
- Control service accounts attached to VMs, containers, functions, and pipelines.
- Delete unused service accounts after verifying dependencies.
- Monitor token usage and abnormal IAM changes.

### 6.4. Service account keys and static credentials

Long-lived JSON keys or private keys can be copied from workstations, repositories, images, artifacts, logs, or backups. Without rapid revocation mechanisms, leaks can create long-lasting access backdoors.

Prioritize short-lived credentials. If static keys are strictly required:

- Assign an owner, purpose, workload, and review/expiry date.
- Store in a secret manager and restrict read access.
- Never commit to repositories or embed into container images.
- Rotate via a process that verifies consumers.
- Revoke immediately upon suspected exposure and review performed activities.
- Restrict permissions to create, download, and manage keys at the organization/project level.

Do not store key contents in inventories or logs. Store only key IDs, fingerprints, statuses, and secret references.

## 7. Project network exposure

A project can contain VPCs, subnets, routes, firewall rules, load balancers, NATs, VPNs, peering, private service access, and public endpoints. A new project can inadvertently create public IPs, open management ports, or connect to shared networks.

### 7.1. Public IPs and listeners

Inventory every resource with a public IP or public endpoint: VMs, load balancers, managed databases, Kubernetes control planes, API gateways, serverless services, and storage website endpoints. For each endpoint, record owner, port, protocol, auth, TLS, WAF/rate limit, and rationale for public exposure.

Do not treat the absence of a public IP as proof that a resource cannot be reached. Services can have provider-managed public DNS endpoints, private service endpoints, or access via proxies/gateways.

### 7.2. Firewalls, routes, and egress

Review inbound and outbound separately:

- Inbound: source, destination, port, protocol, target tag/identity, and rule priority.
- East-west: subnets, VPCs, peering, shared networks, service meshes, and private endpoints.
- Egress: destination, port, DNS, proxies, NAT, and reachability to metadata/internal services.
- Management: SSH/RDP, admin APIs, Kubernetes APIs, database consoles, and control endpoints.

Avoid `0.0.0.0/0` or `::/0` rules for management ports and data services without clear justification. Use identity-aware access, bastions/session managers, or managed VPNs where appropriate. IPv4 and IPv6 must be reviewed in parallel.

### 7.3. Cross-project networking

Shared VPCs, VPC peering, transit gateways, VPNs, and private service connections can create access paths between projects or accounts. Draw a network graph showing subnets, routes, CIDR overlaps, firewall policies, DNS, and service endpoints. Do not assume peering automatically provides firewall policies or application-level segmentation.

Check:

- Which project holds permissions to manage the host/shared network?
- Which workload service projects can attach to shared subnets?
- Are there unintended transitive routes?
- Are there CIDR overlaps or route conflicts?
- Does DNS allow resolving internal hostnames from unrelated projects?
- Are private endpoints overly permissive or bypassing application authentication?
- Are network policies consistent with workload identities?

## 8. Storage, databases, and data in projects

Cloud projects can hold primary data, copies, snapshots, backups, exports, and caches. Copies are often overlooked during access reviews.

### 8.1. Object storage

Inspect bucket/container policies, public access, uniform access modes if supported by the platform, legacy ACLs, signed URLs, retention, versioning, lifecycle, and cross-project grants. Do not inspect only bucket-level policies; objects may have individual ACLs or permissions depending on the service.

Signed URLs are temporary credentials. Restrict duration, method, object, and permissions; avoid logging URLs in logs or analytics. If leaked, anyone holding the URL can access within its signed scope and lifetime.

### 8.2. Databases and data warehouses

Record public/private endpoints, auth modes, database users, IAM integration, encryption, backups, exports, and network allowlists. Database accounts should not be shared with service accounts holding project admin permissions. Separate query, schema migration, backup, and admin permissions.

For data warehouses, inspect dataset/table permissions, authorized views, external tables, export destinations, query job identities, and permissions to read results. Data can leak via exports or temporary datasets even if the primary database is protected.

### 8.3. Disks, snapshots, and backups

Snapshots and backups often hold data equivalent to the source. Identify who can create, read, copy, export, share, or restore them. Restrict restore permissions because restoring a snapshot into another project can create an uncontrolled data copy. Inspect encryption keys and backup retention.

## 9. Compute, metadata services, and runtime identity

VMs, containers, and serverless workloads typically have attached identities for calling cloud services. If a workload is compromised, the metadata service or credential endpoint can supply tokens for the runtime-attached service account.

Points to check:

- Service accounts/managed identities attached to workloads.
- Identity permissions in the current project and other projects.
- Metadata service configuration and protections for requests to metadata endpoints.
- Whether the workload can access overly broad token scopes.
- Whether startup scripts, instance templates, user data, and environment variables contain secrets.
- Whether container images, packages, extensions, and runtimes are kept updated.
- Whether VMs/instances have public IPs, management ports, or broad egress.
- Whether workloads can access filesystems, sockets, or host resources beyond need.
- Whether serverless ingress/egress and authentication policies are constrained.

Do not place service account keys into images or startup scripts. Use a secret manager and workload identity; grant secret read permissions only to required workloads. If multiple workloads share one service account, one compromised workload gains the permissions of all others.

## 10. Enabled APIs and services in projects

In Google Cloud, many services require enabling an API in the project before use. Enabled APIs can create service agents, endpoints, quotas, and new configuration surfaces. Enabling an API does not necessarily make an endpoint public immediately, but it allows related resources/services to be created and requires management.

Review:

- List of enabled APIs/services and requesting owners.
- Which APIs are unused or were enabled for testing.
- Which service agents were created and what permissions were automatically granted.
- How API endpoints handle public/private access, auth, and quotas.
- Whether any admin or debug APIs are unexpectedly open.
- Whether billing/quota alerts are sufficient to detect abuse.
- Whether service usage changes are audited and reviewed.

Do not disable an API merely because its name looks unfamiliar. A managed service may depend on underlying platform APIs or service agents. Verify dependencies and owners before making changes.

Example commands to read information in the Google Cloud CLI (replace the placeholder with an authorized project ID):

```bash
gcloud projects describe PROJECT_ID
gcloud projects get-iam-policy PROJECT_ID
gcloud services list --enabled --project=PROJECT_ID
gcloud compute firewall-rules list --project=PROJECT_ID
```

These commands only read metadata/policies within existing permissions; output may not include all inherited policies or all managed services. Combine with organization/folder policies, resource inventories, and appropriate audit interfaces. Do not run commands against projects outside your assigned scope.

## 11. Secrets, encryption, and Cloud KMS

Secret managers and KMS are high-privilege assets because they control credentials and the ability to decrypt data. A project may store secrets for workloads in another project or use keys from a centralized project.

Principles:

- Use a secret manager instead of hardcoding credentials in code, images, user data, or IaC variable files.
- Grant secret access per secret/version and workload identity where supported by the platform.
- Separate key usage permissions (encrypt/decrypt) from key and policy administration permissions.
- Control who can create, rotate, disable, destroy, or modify IAM on keys.
- Enable auditing for secret access and key operations per data requirements.
- Use key rotation/versioning and credential revocation procedures.
- Identify which keys protect buckets, databases, disks, backups, or other projects.
- Inspect key deletion schedules, retention, and recovery capabilities.

Encryption at rest does not replace IAM or network controls. If a principal has permission to read data via a service, they can receive plaintext per their granted permissions. Conversely, an improper key policy can render data undecryptable or allow unintended principals.

## 12. Logging, auditing, and change detection

Projects require sufficient telemetry to know who created, modified, read, or deleted resources and data. Do not merely turn on default logging and consider it complete; determine log types, storage destinations, read/delete permissions, and retention.

### 12.1. Critical log categories

- **Admin activity:** resource creation/deletion, IAM changes, firewalls, routes, API enablement, keys, and policies.
- **Data access:** data reads/writes on audit-supporting services; may require explicit enablement and incur costs.
- **System/event logs:** platform operations, errors, health, and runtime events.
- **Network telemetry:** flow logs, firewall logs, DNS queries, load balancer access, and egress.
- **Workload logs:** applications, containers, functions, jobs, and deployments.
- **Security findings:** detections of public exposure, credentials, malware, misconfigurations, or anomalous behavior.

### 12.2. Protecting logs

- Ship critical logs to a dedicated security/logging project or a controlled SIEM system.
- Separate permissions for log generation, log reading, sink modification, and log deletion.
- Restrict project owner permissions to delete or alter audit destinations per organizational design.
- Use appropriate retention and protect log archives/buckets.
- Audit changes to log sinks, exclusions, retention, and export destinations.
- Redact tokens, secrets, personal data, and unnecessary payloads.
- Synchronize clocks and use request/correlation IDs to link activities.

Signals requiring alerts:

- Broad IAM bindings or changes to privileged principals.
- Service account key creation or expanded impersonation permissions.
- New public buckets, firewall rules, or endpoints.
- Disabling auditing, altering sinks, reducing retention, or deleting logs.
- Enabling new APIs, creating new projects, or changing billing.
- Changes to KMS key policies or secret access.
- Workloads accessing projects/regions/resources outside baseline.
- Unusual creation or sharing of snapshots/exports/backups.

## 13. Project IaC, CI/CD, and supply chain

Cloud projects are frequently created and updated via Terraform, Pulumi, Cloud Deployment Manager, Bicep, CloudFormation, or internal pipelines. IaC helps standardize configurations, but state, provider credentials, pipeline runners, and artifacts also become part of the attack surface.

Reviews should check:

- IaC repositories, shared modules, and version pinning.
- Whether state files contain secrets or sensitive metadata; whether state backends have proper IAM and encryption.
- How many projects and environments CI/CD identities have permissions across.
- Whether pull requests enforce reviews, policy-as-code, plan approvals, and separation of duties.
- Whether runners have unnecessary access to the Internet, metadata services, or secrets.
- Whether artifacts/images have provenance, signatures, and registry access policies.
- Whether pipelines can alter IAM, firewalls, log sinks, or KMS policies without approval.
- Whether credentials are issued short-lived via federation instead of static keys.
- How drift between IaC and actual configurations is detected and handled.

Do not treat repository configurations as the sole source of truth. Resources can be created manually, inherited policies can change, and drift can cause actual configurations to diverge from IaC. Reconcile against cloud inventories and audit logs.

## 14. Cross-project trust and lateral movement paths

An attacker often seeks to expand privileges from the first compromised resource. In the cloud, lateral movement paths can traverse IAM, service account impersonation, shared networks, storage policies, KMS, pipelines, or logging systems.

Example relationship graph:

```mermaid
flowchart LR
    CompromisedVM["Compromised VM\nProject A"] --> SA["Service account A"]
    SA -->|Impersonate| AdminSA["Service account B"]
    AdminSA --> ProjectB["Project B resources"]
    CompromisedVM --> SharedNet["Shared VPC / peering"]
    SharedNet --> InternalAPI["Internal API\nProject C"]
    Pipeline["CI/CD identity"] --> ProjectA
    Pipeline --> ProjectB
    ProjectB --> KMS["Central KMS / secrets"]
```

When reviewing cross-project trust, list:

- Which project's principals are granted permissions in which other projects?
- Who has permissions to impersonate service accounts or mint tokens?
- Which service accounts are attached to highly exposed workloads?
- Which projects share networks, subnets, DNS, proxies, or egress gateways?
- Do resource policies of buckets/databases/secrets/keys include external principals?
- Which pipelines can deploy or change policies across multiple projects?
- Do log/data exports flow to projects with broad access permissions?

Prioritize removing unnecessary bindings, separating service identities, reducing impersonation permissions, restricting networks, and using service perimeters or equivalent policies where appropriate. Service perimeters can reduce certain data access paths across trust zones but do not replace IAM and network policies.

## 15. Typical attack paths

### 15.1. Public VM with an over-privileged service account

A VM has a public IP and open SSH. The workload runs under a service account with permissions to read buckets and impersonate other service accounts. If the VM is compromised, an attacker can retrieve tokens from the runtime identity and access other data or projects.

Reduce risk by closing public SSH, using access gateways, reducing service account permissions, constraining metadata credentials, updating images, restricting egress, and monitoring token usage.

### 15.2. Public bucket containing exports

The primary database is protected, but an export job writes objects to a bucket with a public policy. Data leaks via URLs or storage endpoints.

Control using platform uniform access/public access prevention, narrow bucket policies, short-lived signed URLs, checking export destinations, and alerting on policy changes.

### 15.3. CI/CD identity with multi-project admin permissions

A pipeline runner uses a static key with administrative permissions across development and production. If the repository or runner is compromised, an attacker can alter IAM, spin up workloads, or extract production data.

Separate identities by environment, use federation/short-lived tokens, limit deployment permissions, require approvals for production, and audit all permission changes.

### 15.4. Overly broad folder-inherited permissions

A developer group is granted a broad role at a folder containing both staging and production. Even if the production project has no direct bindings, group members still inherit permissions.

Review policies at every level, separate folders by administrative boundary, and use separate groups for production. Verify effective permissions using the provider's policy analysis tools.

## 16. Security baseline for new projects

A baseline can be tailored to risk level and platform requirements:

| Domain | Recommended baseline |
|---|---|
| Ownership | Has business owner, technical owner, purpose, and expiry/review date |
| Hierarchy | Placed in appropriate organization/folder/account/subscription; policy inheritance understood |
| IAM | Least privilege, group-based access, no broad admin roles granted by default |
| Workload identity | Separate identity per workload; prefer short-lived credentials/federation |
| Service account keys | Restrict static key creation; control download, rotation, and revocation |
| Network | No public management ports; firewall/egress allowlists; inspect IPv4 and IPv6 |
| Storage/data | Public access prevention where appropriate; encryption, retention, and backup policies |
| API/services | Enable only required APIs; monitor service agents and quotas |
| Secrets/KMS | Secret manager, separate key usage/admin, auditing, and rotation |
| Logging | Admin audit, data access per requirement, network/workload telemetry, and separate log export |
| Compute | Updated images, controlled metadata/workload identity, no secrets in startup data |
| CI/CD | Federation, plan review, separation of duties, and artifact provenance |
| Governance | Labels, budgets, quotas, policy-as-code, and drift detection |
| Lifecycle | Processes for project creation, review, suspension, archiving, and deletion |

Baselines should be implemented via policy-as-code or automated workflows whenever possible. Exceptions require an owner, rationale, scope, expiration date, and compensating controls.

## 17. Controlled cloud project review process

A review can proceed in the following sequence:

1. **Confirm scope:** project IDs, organizations/folders, accounts/subscriptions, regions, and environments authorized for review.
2. **Verify ownership:** business owner, technical owner, purpose, data, and lifecycle.
3. **Collect inventory:** compute, network, storage, database, APIs, IAM, secrets, KMS, logs, CI/CD, and managed resources.
4. **Read inherited policies:** inspect organization/folder/account-level policies, project IAM, and resource policies.
5. **Inspect public exposure:** endpoints, IPs, listeners, buckets, databases, management ports, and public services.
6. **Model the network:** routes, firewalls, peering, shared VPCs, egress, DNS, and origin paths.
7. **Inspect workload identities:** service accounts, keys, impersonation, metadata access, and cross-project roles.
8. **Inspect data protection:** encryption, KMS, secrets, backups, snapshots, exports, and retention.
9. **Inspect the control plane:** API enablement, admin endpoints, project creation, billing, quotas, and policy changes.
10. **Inspect telemetry:** audit coverage, log sinks, retention, access controls, and alerts.
11. **Model attack paths:** connect public entries, identities, networks, data, and administrative privileges to determine blast radius.
12. **Prioritize remediation:** address public exposure and privileged permissions first, followed by drift, telemetry, and hygiene.
13. **Re-verify:** inspect configurations post-change, update the inventory, and save redacted evidence.

Perform active testing only on projects and resources within approved scope. Prioritize metadata-reading APIs, policy analyzers, cloud security posture tools, and staging. Do not attempt to access real data, modify IAM, delete resources, or generate heavy load without approval and a recovery plan.

## 18. Example: separating production and development projects

An application development team has one project shared between development and production. Developers need to create VMs, enable APIs, inspect logs, and test databases. For operational convenience, the team was granted a broad Editor role on the project. Production workloads also use a service account with permissions to read multiple buckets in the project.

A review shows the test environment and production share the same IAM boundary, network, and data. A leaked developer credential could impact production or customer data.

Improved design:

- Create separate projects for development, staging, and production, placed in appropriate folders.
- Assign developer groups necessary permissions in development; grant production only task-scoped deploy/operations permissions.
- Use separate service accounts for each workload and environment.
- Separate networks, subnets, firewalls, databases, and storage by trust boundary.
- Do not copy production data to development without masking or approval.
- Use short-lived pipeline identities; separate build, deploy, and administrative permissions.
- Ship audit logs to a separate logging/security project with restricted deletion permissions.
- Apply baselines for APIs, secrets, KMS, budgets, quotas, and public exposure.
- Review cross-project bindings and impersonation permissions.
- Periodically compare the inventory against IaC to detect manually created resources.

Separating projects reduces the blast radius of a credential or misconfiguration, but shared links must still be controlled. If developers still have permission to impersonate production service accounts or a shared network permits access to the database, the effective boundary remains weak.

## 19. Testing and verification checklist

Execute in a test project or via approved read/inspection actions:

| Case | Expected outcome |
|---|---|
| Project without owner or purpose | Detected and assigned an owner before long-term operation |
| User needing only read access granted broad admin role | Detected and role narrowed |
| Permissions inherited from folder/organization | Surfaced during effective access review |
| Service account with no remaining consumers | Investigated and revoked after verifying dependencies |
| Workload using static key without owner | Replaced with short-lived identity or placed under control plan |
| Unnecessary public IP/management port | Closed or source-restricted per policy |
| Unintended public bucket/object | Detected and public access restricted |
| Public database endpoint | Has auth, TLS, allowlist, and approved rationale; closed if unneeded |
| Broad cross-project IAM or impersonation | Detected and restricted per workload |
| Unused API | Dependencies verified before disabling |
| Audit log or sink disabled/modified | Triggers alert and independent audit |
| Unintended shared snapshot/export/backup | Detected and permissions narrowed |
| CI/CD identity with overly broad production access | Separated and permissions constrained |
| Overlooked IPv6 or secondary endpoint | Inventoried with equivalent policies |
| End-of-life project | Credentials, networks, data, and resources handled per closure process |

Record project ID, resource ID, principal, policy version, timestamp, and outcome. Do not save secrets or sensitive data in reports. For resolved findings, record before/after configurations in a safe format and re-verification evidence.

## 20. Common mistakes

- **Treating a project as a completely isolated sandbox:** projects can share higher-level IAM, networks, identities, keys, and pipelines.
- **Reading only project-level IAM policies:** misses inherited permissions and resource policies.
- **Granting Owner/Editor to everyone and every workload:** increases blast radius when credentials leak.
- **Sharing one service account across multiple workloads:** hard to selectively revoke and accumulates excessive permissions.
- **Storing service account keys in repositories or images:** creates long-lived credentials that are easy to copy.
- **Inventorying only VMs:** misses buckets, snapshots, databases, APIs, secrets, keys, serverless, and log sinks.
- **Trusting labels as policies:** labels can be altered and do not replace IAM/network controls.
- **Assuming a private network is enough:** internal workloads can still be compromised or access cross-project resources.
- **Not reviewing IPv6 and managed endpoints:** misses public paths outside IPv4 firewalls.
- **Enabling APIs without monitoring service agents/quotas:** creates extra permissions and services outside the inventory.
- **Protecting primary databases while forgetting exports/snapshots:** data copies may have weaker policies.
- **Trusting only IaC:** misses manually created resources and runtime drift.
- **Granting CI/CD administrative permissions across multiple environments:** turns the pipeline into a choke point capable of impacting the entire cloud.
- **Centralizing logs with overly broad delete permissions:** an attacker can erase tracks alongside modified resources.
- **Lacking a project closure process:** leaves DNS, keys, roles, endpoints, and costs behind after a workload ends.

## 21. Self-check

1. What is a cloud project and how does it differ from an account, subscription, resource group, or VPC?
2. Why does a project not automatically create a complete isolation boundary?
3. How can IAM permissions inherited from an organization/folder alter a project's effective access?
4. Why do per-workload service accounts and short-lived credentials help reduce blast radius?
5. What cross-project paths can permit lateral movement?
6. Why must an inventory cover snapshots, backups, exports, secrets, KMS, and log sinks rather than just compute?
7. What baseline should a new project have before onboarding production workloads?
8. How can a CI/CD identity become an attack path into multiple projects?
9. When closing a project, which dependencies and credentials need to be addressed?

When you can answer these questions, you can inventory a project across assets, identities, networks, data, and administrative privileges; read policies across the entire hierarchy; uncover cross-project links; and prioritize hardening by attack paths and blast radius. Effective cloud project management requires tracking both current configurations and the lifecycle of creating, modifying, linking, and closing resources to reduce the cloud attack surface over time.
